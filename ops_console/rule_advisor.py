from __future__ import annotations

import copy
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


REPO = Path(__file__).resolve().parents[1]
METADATA_PATH = REPO / "mage_pipeline" / "metadata" / "data_quality_rules.yaml"
sys.path.insert(0, str(REPO))

from mage_pipeline.utils.data_quality_rule_engine import (  # noqa: E402
    DataQualityMetadataError,
    load_metadata,
    validate_metadata,
)


def list_saved_rules(
    dataset: str | None = None,
    statuses: set[str] | None = None,
) -> list[dict[str, Any]]:
    metadata = load_metadata(METADATA_PATH)
    if dataset is not None and dataset not in metadata["datasets"]:
        raise DataQualityMetadataError("Tập dữ liệu không hợp lệ.")

    rules = [
        copy.deepcopy(rule)
        for dataset_name, config in metadata["datasets"].items()
        if dataset is None or dataset_name == dataset
        for rule in config["rules"]
        if statuses is None or rule["approval_status"] in statuses
    ]

    def created_at_timestamp(rule: dict[str, Any]) -> float:
        value = rule.get("created_at")
        if not value:
            return float("-inf")
        try:
            created_at = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return float("-inf")
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return created_at.timestamp()

    return sorted(
        rules,
        key=lambda rule: (created_at_timestamp(rule), rule["rule_id"]),
        reverse=True,
    )


def data_profile(dataset: str) -> dict[str, Any]:
    source = "tmdb_5000_movies.csv" if dataset == "movies" else "tmdb_5000_credits.csv"
    frame = pd.read_csv(REPO / "data" / "raw" / source)
    profile = {
        "rows": len(frame),
        "columns": len(frame.columns),
        "dtypes": {column: str(dtype) for column, dtype in frame.dtypes.items()},
        "null_counts": frame.isna().sum().astype(int).to_dict(),
        "exact_duplicate_rows": int(frame.duplicated(keep=False).sum()),
    }
    if dataset == "movies" and "release_date" in frame.columns:
        parsed = pd.to_datetime(frame["release_date"], errors="coerce")
        provided = frame["release_date"].notna() & frame["release_date"].astype(str).str.strip().ne("")
        profile["invalid_release_dates"] = int((provided & parsed.isna()).sum())
    return profile


def profile_sample(dataset: str) -> dict[str, Any]:
    profile = data_profile(dataset)
    source = "tmdb_5000_movies.csv" if dataset == "movies" else "tmdb_5000_credits.csv"
    frame = pd.read_csv(REPO / "data" / "raw" / source)
    fields = ["id", "title", "release_date"] if dataset == "movies" else ["movie_id", "title"]
    fields = [field for field in fields if field in frame.columns]
    profile["sample"] = frame[fields].head(5).fillna("").to_dict(orient="records")
    return profile


def _request_llm(prompt: str) -> str:
    from ai_assistant.llm import LLMError, _generate, is_configured

    if not is_configured():
        raise DataQualityMetadataError(
            "Chưa cấu hình LLM_PROVIDER/GROQ_API_KEY hoặc GEMINI_API_KEY trong môi trường local."
        )
    try:
        return _generate(
            prompt,
            system_instruction=(
                "Bạn là cố vấn quy tắc chất lượng dữ liệu bằng AI. Chỉ đề xuất một rule Metadata JSON; "
                "không viết Python, SQL, shell hoặc expression tùy ý. Chỉ dùng các operator "
                "IS_NOT_NULL, IS_NULL, NOT_EMPTY, AND, OR, PARSE_DATETIME, DEDUPLICATE, "
                "TRIM_WHITESPACE. Rule bắt buộc enabled=false và approval_status=DRAFT. "
                "expression phải là JSON object, version và priority phải là số nguyên, "
                "fields phải là danh sách và parameters phải là object. "
                "Trả về JSON object gồm rule và explanation; explanation, description "
                "và rationale phải viết bằng tiếng Việt, ngắn gọn và dễ hiểu."
            ),
            temperature=0.0,
            json_mode=True,
        )
    except LLMError as exc:
        raise DataQualityMetadataError(f"LLM không tạo được rule: {exc}") from exc


def _parse_llm_response(response: str) -> dict[str, Any]:
    text = response.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[:-3].strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        try:
            payload = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise DataQualityMetadataError("LLM trả về JSON/YAML không hợp lệ.") from exc
    if not isinstance(payload, dict):
        raise DataQualityMetadataError("Phản hồi LLM phải là JSON object chứa rule.")
    if "rule" in payload:
        if not isinstance(payload["rule"], dict):
            raise DataQualityMetadataError("Phản hồi LLM phải có object 'rule'.")
        parsed_rule = copy.deepcopy(payload["rule"])
        explanation = payload.get("explanation", "")
    elif {"rule_id", "dataset", "expression"}.issubset(payload):
        parsed_rule = {
            key: value for key, value in payload.items() if key != "explanation"
        }
        explanation = payload.get("explanation", "")
    else:
        raise DataQualityMetadataError(
            "Phản hồi LLM phải có object 'rule' hoặc các trường rule gốc."
        )

    if explanation == "" and isinstance(parsed_rule.get("rationale"), str):
        explanation = parsed_rule["rationale"]

    for field in ("version", "priority"):
        value = parsed_rule.get(field)
        if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]*", value.strip()):
            parsed_rule[field] = int(value)

    expression = parsed_rule.get("expression")
    if isinstance(expression, str):
        match = re.fullmatch(
            r"(IS_NOT_NULL|IS_NULL|NOT_EMPTY|TRIM_WHITESPACE|PARSE_DATETIME)"
            r"\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)",
            expression.strip(),
            flags=re.IGNORECASE,
        )
        if match is None:
            raise DataQualityMetadataError(
                "Expression dạng chuỗi chỉ hỗ trợ operator(field) trong danh sách cho phép."
            )
        parsed_rule["expression"] = {
            "operator": match.group(1).upper(),
            "field": match.group(2),
        }

    return {"rule": parsed_rule, "explanation": explanation}


def generate_rule_yaml(dataset: str, request: str) -> tuple[dict[str, Any], str]:
    if dataset not in {"movies", "credits"}:
        raise DataQualityMetadataError("Tập dữ liệu này không được hỗ trợ.")
    if not request.strip():
        raise DataQualityMetadataError("Vui lòng mô tả yêu cầu chất lượng dữ liệu.")

    profile = profile_sample(dataset)
    prompt = json.dumps(
        {
            "dataset": dataset,
            "business_request": request,
            "data_profile": profile,
            "required_rule_fields": [
                "rule_id", "rule_code", "version", "enabled", "approval_status",
                "priority", "dataset", "fields", "expression", "parameters",
                "severity", "on_success", "on_failure", "expected_type",
                "description", "rationale",
            ],
            "allowed_failure_actions": ["WARNING_KEEP", "QUARANTINE", "FAIL_PIPELINE"],
            "allowed_success_actions": ["KEEP", "NORMALIZE_KEEP"],
        },
        ensure_ascii=False,
    )
    payload = _parse_llm_response(_request_llm(prompt))
    rule = copy.deepcopy(payload["rule"])
    if rule.get("dataset") != dataset:
        raise DataQualityMetadataError("Dataset do LLM đề xuất không khớp với dataset đã chọn.")
    rule["enabled"] = False
    rule["approval_status"] = "DRAFT"
    rule["created_by"] = "Cố vấn quy tắc AI"
    rule["created_at"] = datetime.now(timezone.utc).isoformat()
    rule["approved_by"] = None
    rule["approved_at"] = None
    explanation = payload.get("explanation", "")
    if not isinstance(explanation, str):
        raise DataQualityMetadataError("Phần giải thích từ LLM phải là chuỗi.")
    return rule, explanation


def validate_rule(rule: dict[str, Any]) -> dict[str, Any]:
    metadata = load_metadata(METADATA_PATH)
    candidate = copy.deepcopy(metadata)
    dataset = rule.get("dataset")
    if dataset not in candidate["datasets"]:
        raise DataQualityMetadataError("Tập dữ liệu không hợp lệ.")

    proposed = copy.deepcopy(rule)
    proposed["enabled"] = False
    proposed["approval_status"] = "VALIDATED"
    rules = candidate["datasets"][dataset]["rules"]
    existing_index = next(
        (index for index, item in enumerate(rules) if item["rule_id"] == proposed.get("rule_id")),
        None,
    )
    if existing_index is None:
        rules.append(proposed)
    else:
        existing = rules[existing_index]
        if existing["enabled"]:
            raise DataQualityMetadataError(
                "Không thể tạo bản nháp thay thế rule ACTIVE; hãy dùng rule_id/version mới."
            )
        proposed["version"] = max(int(proposed.get("version", 1)), int(existing["version"]) + 1)
        rules[existing_index] = proposed
    validate_metadata(candidate)
    return proposed


def _write_with_audit(
    metadata: dict[str, Any],
    old_metadata: dict[str, Any],
    *,
    rule_id: str,
    old_version: int | None,
    new_version: int,
    old_status: str | None,
    new_status: str,
    changed_by: str,
    reason: str,
) -> None:
    atomic_write_metadata(metadata)
    try:
        from database import record_rule_change

        record_rule_change(
            rule_id=rule_id,
            old_version=old_version,
            new_version=new_version,
            old_status=old_status,
            new_status=new_status,
            changed_by=changed_by,
            change_reason=reason,
        )
    except Exception as audit_error:
        try:
            atomic_write_metadata(old_metadata)
        except Exception as rollback_error:
            raise RuntimeError(
                "Metadata đã cập nhật nhưng ghi audit và hoàn tác đều thất bại."
            ) from rollback_error
        raise RuntimeError(
            "Không ghi được audit thay đổi rule; Metadata đã được hoàn tác."
        ) from audit_error


def save_draft(
    rule: dict[str, Any],
    changed_by: str = "Cố vấn quy tắc AI",
    reason: str = "Lưu bản nháp",
) -> dict[str, Any]:
    metadata = load_metadata(METADATA_PATH)
    old_metadata = copy.deepcopy(metadata)
    dataset = rule.get("dataset")
    if dataset not in metadata["datasets"]:
        raise DataQualityMetadataError("Tập dữ liệu không hợp lệ.")
    rules = metadata["datasets"][dataset]["rules"]
    proposed = copy.deepcopy(rule)
    proposed["enabled"] = False
    proposed["approval_status"] = "DRAFT"
    existing_index = next(
        (index for index, item in enumerate(rules) if item["rule_id"] == proposed.get("rule_id")),
        None,
    )
    old_version = None
    old_status = None
    if existing_index is None:
        proposed["version"] = max(int(proposed.get("version", 1)), 1)
        rules.append(proposed)
    else:
        existing = rules[existing_index]
        if existing["enabled"]:
            raise DataQualityMetadataError(
                "Không thể ghi đè rule ACTIVE; hãy tạo phiên bản rule với rule_id mới."
            )
        old_version = int(existing["version"])
        old_status = existing["approval_status"]
        proposed["version"] = max(int(proposed.get("version", 1)), old_version + 1)
        rules[existing_index] = proposed
    validate_metadata(metadata)
    _write_with_audit(
        metadata,
        old_metadata,
        rule_id=proposed["rule_id"],
        old_version=old_version,
        new_version=proposed["version"],
        old_status=old_status,
        new_status="DRAFT",
        changed_by=changed_by,
        reason=reason,
    )
    return copy.deepcopy(proposed)


def validate_saved_rule(
    rule_id: str,
    dataset: str,
    changed_by: str,
    reason: str,
) -> None:
    metadata = load_metadata(METADATA_PATH)
    old_metadata = copy.deepcopy(metadata)
    rules = metadata["datasets"][dataset]["rules"]
    rule = next((item for item in rules if item["rule_id"] == rule_id), None)
    if rule is None or rule["approval_status"] != "DRAFT" or rule["enabled"]:
        raise DataQualityMetadataError(
            "Chỉ có thể kiểm tra rule DRAFT đang ở trạng thái tắt."
        )
    old_version = int(rule["version"])
    validate_metadata(metadata)
    old_status = rule["approval_status"]
    rule["approval_status"] = "VALIDATED"
    rule["validated_by"] = changed_by
    rule["validated_at"] = datetime.now(timezone.utc).isoformat()
    rule["change_reason"] = reason
    validate_metadata(metadata)
    _write_with_audit(
        metadata,
        old_metadata,
        rule_id=rule_id,
        old_version=old_version,
        new_version=int(rule["version"]),
        old_status=old_status,
        new_status="VALIDATED",
        changed_by=changed_by,
        reason=reason,
    )


def atomic_write_metadata(metadata: dict[str, Any]) -> None:
    validate_metadata(metadata)
    temporary = METADATA_PATH.with_suffix(".yaml.tmp")
    temporary.write_text(
        yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    temporary.replace(METADATA_PATH)


def approve_rule(rule_id: str, dataset: str, changed_by: str, reason: str) -> None:
    metadata = load_metadata(METADATA_PATH)
    old_metadata = copy.deepcopy(metadata)
    rules = metadata["datasets"][dataset]["rules"]
    rule = next((item for item in rules if item["rule_id"] == rule_id), None)
    if rule is None:
        raise DataQualityMetadataError("Không tìm thấy rule.")
    if rule["approval_status"] != "VALIDATED":
        raise DataQualityMetadataError("Rule phải được kiểm tra trước khi phê duyệt.")
    old_version = int(rule["version"])
    old_status = rule["approval_status"]
    rule["enabled"] = True
    rule["approval_status"] = "ACTIVE"
    rule["approved_by"] = changed_by
    rule["approved_at"] = datetime.now(timezone.utc).isoformat()
    rule["change_reason"] = reason
    validate_metadata(metadata)
    _write_with_audit(
        metadata,
        old_metadata,
        rule_id=rule_id,
        old_version=old_version,
        new_version=int(rule["version"]),
        old_status=old_status,
        new_status="ACTIVE",
        changed_by=changed_by,
        reason=reason,
    )


def disable_rule(rule_id: str, dataset: str, changed_by: str, reason: str) -> None:
    metadata = load_metadata(METADATA_PATH)
    old_metadata = copy.deepcopy(metadata)
    rule = next(
        (item for item in metadata["datasets"][dataset]["rules"] if item["rule_id"] == rule_id),
        None,
    )
    if rule is None:
        raise DataQualityMetadataError("Không tìm thấy rule.")
    if not rule["enabled"] or rule["approval_status"] != "ACTIVE":
        raise DataQualityMetadataError("Rule không ở trạng thái ACTIVE.")
    old_version = int(rule["version"])
    old_status = rule["approval_status"]
    rule["enabled"] = False
    rule["approval_status"] = "DISABLED"
    rule["changed_by"] = changed_by
    rule["changed_at"] = datetime.now(timezone.utc).isoformat()
    rule["change_reason"] = reason
    validate_metadata(metadata)
    _write_with_audit(
        metadata,
        old_metadata,
        rule_id=rule_id,
        old_version=old_version,
        new_version=int(rule["version"]),
        old_status=old_status,
        new_status="DISABLED",
        changed_by=changed_by,
        reason=reason,
    )
