from __future__ import annotations

import copy
import hashlib
import json
from io import StringIO
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uuid

import pandas as pd
import yaml


SUPPORTED_OPERATORS = {
    "IS_NOT_NULL",
    "IS_NULL",
    "NOT_EMPTY",
    "AND",
    "OR",
    "PARSE_DATETIME",
    "DEDUPLICATE",
    "TRIM_WHITESPACE",
}
ALLOWED_FAILURE_ACTIONS = {"WARNING_KEEP", "QUARANTINE", "FAIL_PIPELINE"}
ALLOWED_SUCCESS_ACTIONS = {"KEEP", "NORMALIZE_KEEP"}


class DataQualityMetadataError(ValueError):
    pass


@dataclass
class RuleExecutionResult:
    accepted: pd.DataFrame
    rejected: list[dict[str, Any]]
    stats: dict[str, int]
    rule_results: list[dict[str, Any]]
    rule_versions: dict[str, int]
    rule_set_hash: str
    dataset: str
    etl_run_id: str

    def envelope(self, run_context: dict[str, str] | None = None) -> pd.DataFrame:
        payload = {
            "accepted_json": self.accepted.to_json(
                orient="table",
                date_format="iso",
                date_unit="ns",
                index=False,
            ),
            "rejected": self.rejected,
            "stats": self.stats,
            "rule_results": self.rule_results,
            "rule_versions": self.rule_versions,
            "rule_set_hash": self.rule_set_hash,
            "dataset": self.dataset,
            "etl_run_id": self.etl_run_id,
        }
        if run_context is not None:
            payload["run_context"] = run_context
        serialized = json.dumps(payload, ensure_ascii=False)
        return pd.DataFrame({"__dq_envelope_json": [serialized]})


def decode_accepted_frame(payload: dict[str, Any]) -> pd.DataFrame:
    if "accepted_json" in payload:
        return pd.read_json(StringIO(payload["accepted_json"]), orient="table")
    accepted = payload.get("accepted")
    if isinstance(accepted, pd.DataFrame):
        return accepted
    raise DataQualityMetadataError("Rule Engine envelope khong co accepted DataFrame hop le.")


def metadata_path() -> Path:
    return Path(__file__).resolve().parents[1] / "metadata" / "data_quality_rules.yaml"


def load_metadata(path: str | Path | None = None) -> dict[str, Any]:
    meta_path = Path(path) if path else metadata_path()
    if not meta_path.is_file():
        raise DataQualityMetadataError(f"Khong tim thay metadata: {meta_path}")
    try:
        data = yaml.safe_load(meta_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise DataQualityMetadataError(f"YAML metadata khong hop le: {exc}") from exc
    validate_metadata(data)
    return data


def validate_metadata(metadata: dict[str, Any]) -> None:
    if not isinstance(metadata, dict):
        raise DataQualityMetadataError("Metadata phai la object")
    if metadata.get("metadata_schema_version") != "1.0":
        raise DataQualityMetadataError("metadata_schema_version phai la '1.0'")
    datasets = metadata.get("datasets")
    if not isinstance(datasets, dict):
        raise DataQualityMetadataError("datasets phai la object")
    seen: set[str] = set()
    for dataset, config in datasets.items():
        if not isinstance(config, dict) or not isinstance(config.get("rules"), list):
            raise DataQualityMetadataError(f"Dataset '{dataset}' khong co danh sach rules")
        for rule in config["rules"]:
            if not isinstance(rule, dict):
                raise DataQualityMetadataError(f"Rule trong dataset '{dataset}' phai la object")
            rule_id = rule.get("rule_id")
            if not isinstance(rule_id, str) or not rule_id:
                raise DataQualityMetadataError("Moi rule can co rule_id")
            if rule_id in seen:
                raise DataQualityMetadataError(f"rule_id trung lap: {rule_id}")
            seen.add(rule_id)
            required = ("version", "enabled", "approval_status", "priority", "dataset",
                        "fields", "expression", "severity", "on_success", "on_failure",
                        "expected_type", "description", "rationale")
            missing = [key for key in required if key not in rule]
            if missing:
                raise DataQualityMetadataError(f"Rule {rule_id} thieu truong: {', '.join(missing)}")
            if rule["dataset"] != dataset:
                raise DataQualityMetadataError(f"Rule {rule_id} co dataset khong khop")
            if not isinstance(rule["version"], int) or rule["version"] < 1:
                raise DataQualityMetadataError(f"Rule {rule_id} co version khong hop le")
            if not isinstance(rule["priority"], int):
                raise DataQualityMetadataError(f"Rule {rule_id} co priority khong hop le")
            if not isinstance(rule["enabled"], bool):
                raise DataQualityMetadataError(f"Rule {rule_id} enabled phai la boolean")
            if not isinstance(rule["fields"], list) or not all(
                isinstance(field, str) for field in rule["fields"]
            ):
                raise DataQualityMetadataError(f"Rule {rule_id} fields phai la danh sach chuoi")
            if rule["on_failure"] not in ALLOWED_FAILURE_ACTIONS:
                raise DataQualityMetadataError(f"Rule {rule_id} co on_failure khong ho tro")
            if rule["on_success"] not in ALLOWED_SUCCESS_ACTIONS:
                raise DataQualityMetadataError(f"Rule {rule_id} co on_success khong ho tro")
            if rule["approval_status"] not in {
                "DRAFT", "VALIDATED", "APPROVED", "ACTIVE", "DISABLED", "RETIRED"
            }:
                raise DataQualityMetadataError(f"Rule {rule_id} co approval_status khong ho tro")
            if rule["enabled"] and rule["approval_status"] != "ACTIVE":
                raise DataQualityMetadataError(f"Rule enabled {rule_id} phai co approval_status ACTIVE")
            if not isinstance(rule.get("parameters", {}), dict):
                raise DataQualityMetadataError(f"Rule {rule_id} parameters phai la object")
            expression = copy.deepcopy(rule["expression"])
            parameters = rule.get("parameters", {})
            if expression.get("operator") == "DEDUPLICATE":
                expression.setdefault("scope", parameters.get("scope", "FULL_ROW"))
                expression.setdefault("keep", parameters.get("keep", "FIRST"))
            elif expression.get("operator") == "PARSE_DATETIME":
                expression.setdefault("parameters", parameters)
            validate_expression(expression, rule_id)


def validate_expression(expression: dict[str, Any], rule_id: str) -> None:
    if not isinstance(expression, dict):
        raise DataQualityMetadataError(f"Expression cua {rule_id} phai la object")
    operator = expression.get("operator")
    if operator not in SUPPORTED_OPERATORS:
        raise DataQualityMetadataError(
            f"Rule {rule_id} dung operator khong ho tro: {operator}. "
            "Khong the thuc thi operator nay."
        )
    if operator in {"AND", "OR"}:
        operands = expression.get("operands")
        if not isinstance(operands, list) or not operands:
            raise DataQualityMetadataError(f"Rule {rule_id}: AND/OR can operands")
        for operand in operands:
            validate_expression(operand, rule_id)
    elif operator == "DEDUPLICATE":
        if expression.get("scope", "FULL_ROW") != "FULL_ROW":
            raise DataQualityMetadataError(f"Rule {rule_id}: chi ho tro scope FULL_ROW")
        if expression.get("keep", "FIRST") not in {"FIRST", "LAST"}:
            raise DataQualityMetadataError(f"Rule {rule_id}: keep chi ho tro FIRST hoac LAST")
    elif operator == "PARSE_DATETIME":
        if not expression.get("field"):
            raise DataQualityMetadataError(f"Rule {rule_id}: PARSE_DATETIME can field")
        parameters = expression.get("parameters", {})
        if not isinstance(parameters, dict):
            raise DataQualityMetadataError(f"Rule {rule_id}: PARSE_DATETIME parameters phai la object")
        if str(parameters.get("errors", "COERCE")).upper() not in {"COERCE", "RAISE"}:
            raise DataQualityMetadataError(f"Rule {rule_id}: errors chi ho tro COERCE hoac RAISE")
        if parameters.get("target_type", "datetime") != "datetime":
            raise DataQualityMetadataError(f"Rule {rule_id}: target_type chi ho tro datetime")
        date_format = parameters.get("format", "AUTO")
        if date_format != "AUTO" and not isinstance(date_format, str):
            raise DataQualityMetadataError(f"Rule {rule_id}: format phai la chuoi hoac AUTO")
    elif "field" not in expression:
        raise DataQualityMetadataError(f"Rule {rule_id}: operator {operator} can field")


def rule_set_hash(metadata: dict[str, Any]) -> str:
    serialized = yaml.safe_dump(metadata, sort_keys=True, allow_unicode=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _is_not_empty(series: pd.Series) -> pd.Series:
    if pd.api.types.is_string_dtype(series.dtype):
        return series.notna() & series.astype(str).str.strip().ne("")
    return series.notna()


def evaluate_expression(expression: dict[str, Any], frame: pd.DataFrame) -> pd.Series:
    operator = expression["operator"]
    if operator == "AND":
        result = pd.Series(True, index=frame.index)
        for operand in expression["operands"]:
            result &= evaluate_expression(operand, frame)
        return result
    if operator == "OR":
        result = pd.Series(False, index=frame.index)
        for operand in expression["operands"]:
            result |= evaluate_expression(operand, frame)
        return result
    field = expression.get("field")
    if field not in frame.columns:
        raise DataQualityMetadataError(f"Thieu field bat buoc trong du lieu: {field}")
    series = frame[field]
    if operator == "IS_NOT_NULL":
        return series.notna()
    if operator == "IS_NULL":
        return series.isna()
    if operator == "NOT_EMPTY":
        return _is_not_empty(series)
    if operator == "TRIM_WHITESPACE":
        return pd.Series(True, index=frame.index)
    if operator == "PARSE_DATETIME":
        return pd.Series(True, index=frame.index)
    raise DataQualityMetadataError(f"Operator khong ho tro trong evaluator: {operator}")


def _normalize_expression(
    frame: pd.DataFrame,
    expression: dict[str, Any],
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    operator = expression["operator"]
    normalized = pd.Series(False, index=frame.index)
    if operator == "TRIM_WHITESPACE":
        field = expression["field"]
        if field not in frame.columns:
            raise DataQualityMetadataError(f"Thieu field bat buoc trong du lieu: {field}")
        before = frame[field].copy()
        frame[field] = frame[field].apply(
            lambda value: value.strip() if isinstance(value, str) else value
        )
        normalized = before.map(lambda value: value if isinstance(value, str) else None) != frame[
            field
        ].map(lambda value: value if isinstance(value, str) else None)
        passed = pd.Series(True, index=frame.index)
    elif operator == "PARSE_DATETIME":
        field = expression["field"]
        if field not in frame.columns:
            raise DataQualityMetadataError(f"Thieu field bat buoc trong du lieu: {field}")
        before = frame[field].copy()
        params = expression.get("parameters") or {}
        errors = "coerce" if str(params.get("errors", "COERCE")).upper() == "COERCE" else "raise"
        date_format = params.get("format", "AUTO")
        format_option = {} if date_format == "AUTO" else {"format": date_format}
        frame[field] = pd.to_datetime(frame[field], errors=errors, **format_option)
        normalized = before.map(lambda value: str(value) if pd.notna(value) else None) != frame[
            field
        ].map(
            lambda x: str(x) if pd.notna(x) else None
        )
        passed = frame[field].notna()
    else:
        raise DataQualityMetadataError(f"Operator khong phai normalization: {operator}")
    return frame, normalized, passed


def _json_safe(value: Any) -> Any:
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.isoformat()
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        return _json_safe(value.item())
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if value.__class__.__name__ == "Decimal":
        return str(value)
    if isinstance(value, float) and pd.isna(value):
        return None
    return value


def execute_rule_engine(
    data: pd.DataFrame,
    dataset: str,
    metadata_path: str | Path | None = None,
    source_file: str = "",
    etl_run_id: str | None = None,
) -> RuleExecutionResult:
    metadata = load_metadata(metadata_path)
    if dataset not in metadata["datasets"]:
        raise DataQualityMetadataError(f"Dataset khong ton tai trong metadata: {dataset}")
    if not isinstance(data, pd.DataFrame):
        raise DataQualityMetadataError("Input cua Rule Engine phai la pandas DataFrame")

    frame = data.copy(deep=True).reset_index(drop=True)
    run_id = etl_run_id or str(uuid.uuid4())
    rules = [
        rule for rule in metadata["datasets"][dataset]["rules"]
        if rule["enabled"] is True and rule["approval_status"] == "ACTIVE"
    ]
    rules.sort(key=lambda rule: (int(rule["priority"]), rule["rule_id"]))

    raw_records = [
        {str(key): _json_safe(value) for key, value in row.items()}
        for row in frame.to_dict(orient="records")
    ]

    rule_results: list[dict[str, Any]] = []
    quarantined_positions: set[Any] = set()
    rejected: list[dict[str, Any]] = []
    violations_by_index: dict[Any, list[dict[str, Any]]] = {}
    normalized_indexes: set[Any] = set()
    warned_indexes: set[Any] = set()

    for rule in rules:
        expression = copy.deepcopy(rule["expression"])
        operator = expression["operator"]
        parameters = rule.get("parameters", {})
        if operator == "DEDUPLICATE":
            expression.setdefault("scope", parameters.get("scope", "FULL_ROW"))
            expression.setdefault("keep", parameters.get("keep", "FIRST"))
        elif operator == "PARSE_DATETIME":
            expression.setdefault("parameters", parameters)
        before_count = len(frame)
        changed_count = 0
        if operator == "DEDUPLICATE":
            keep = expression.get("keep", "FIRST").lower()
            duplicates = frame.duplicated(keep=keep)
            duplicate_indexes = set(frame.index[duplicates])
            passed = ~duplicates
            failed_indexes = duplicate_indexes
        elif operator in {"PARSE_DATETIME", "TRIM_WHITESPACE"}:
            frame, changed, passed = _normalize_expression(frame, expression)
            normalized_indexes.update(frame.index[changed.reindex(frame.index, fill_value=False)])
            changed_count = int(changed.sum())
            failed_indexes = set(frame.index[~passed.reindex(frame.index, fill_value=False)])
        else:
            passed = evaluate_expression(expression, frame)
            failed_indexes = set(frame.index[~passed.reindex(frame.index, fill_value=False)])

        action = rule["on_failure"]
        if failed_indexes:
            field = expression.get("field") or rule["fields"]
            reason = (
                "Duplicate FULL_ROW"
                if operator == "DEDUPLICATE"
                else f"{operator} failed for {field}"
            )
            for index in failed_indexes:
                violations_by_index.setdefault(index, []).append({
                    "rule_id": rule["rule_id"],
                    "rule_version": rule["version"],
                    "severity": rule["severity"],
                    "reason": reason,
                })
        if action == "QUARANTINE":
            quarantined_positions.update(failed_indexes)
            if operator == "DEDUPLICATE" and failed_indexes:
                frame = frame.loc[~frame.index.isin(failed_indexes)].copy()
        elif action == "WARNING_KEEP":
            warned_indexes.update(failed_indexes)
        elif action == "FAIL_PIPELINE":
            if failed_indexes:
                raise DataQualityMetadataError(
                    f"Rule {rule['rule_id']} FAIL_PIPELINE: {len(failed_indexes)} dong vi pham"
                )

        checked = before_count
        failed_count = len(failed_indexes)
        normalized_count = changed_count
        warned_count = len(failed_indexes) if action == "WARNING_KEEP" else 0
        rejected_count = failed_count if action == "QUARANTINE" else 0
        rule_results.append({
            "rule_id": rule["rule_id"],
            "rule_version": rule["version"],
            "checked_rows": checked,
            "passed_rows": checked - failed_count,
            "failed_rows": failed_count,
            "normalized_rows": normalized_count,
            "warned_rows": warned_count,
            "rejected_rows": rejected_count,
            "executed_at": datetime.now(timezone.utc).isoformat(),
        })

    frame = frame.loc[~frame.index.isin(quarantined_positions)].copy()

    for index in sorted(quarantined_positions):
        violations = violations_by_index.get(index, [])
        raw = raw_records[index]
        business_key = {}
        for field in ("id", "movie_id", "title"):
            if field in raw:
                business_key[field] = raw[field]
        rejected.append({
            "dataset": dataset,
            "source_file": source_file,
            "source_row_number": index + 2,
            "business_key": business_key,
            "raw_record": raw,
            "violations": violations,
            "rejected_at": datetime.now(timezone.utc).isoformat(),
            "etl_run_id": run_id,
        })

    unique_rejected_indexes = set(quarantined_positions)
    accepted_count = len(frame)
    rejected_count = len(unique_rejected_indexes)
    stats = {
        "rows_read": len(raw_records),
        "rows_accepted": accepted_count,
        "rows_rejected": rejected_count,
        "rows_normalized": len(normalized_indexes),
        "rows_warned": len(warned_indexes),
    }
    if stats["rows_read"] != stats["rows_accepted"] + stats["rows_rejected"]:
        raise DataQualityMetadataError("Doi chieu rows_read != rows_accepted + rows_rejected")

    rule_versions = {
        rule["rule_id"]: rule["version"]
        for rule in rules
    }
    return RuleExecutionResult(
        accepted=frame,
        rejected=rejected,
        stats=stats,
        rule_results=rule_results,
        rule_versions=rule_versions,
        rule_set_hash=rule_set_hash(metadata),
        dataset=dataset,
        etl_run_id=run_id,
    )
