import copy
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ops_console"))

import database  # noqa: E402
import rule_advisor  # noqa: E402
from mage_pipeline.utils.data_quality_rule_engine import (  # noqa: E402
    DataQualityMetadataError,
    load_metadata,
)


def valid_release_rule():
    return {
        "rule_id": "MOVIES_RELEASE_DATE_REQUIRED",
        "rule_code": "REQUIRED_DATE",
        "version": 1,
        "enabled": False,
        "approval_status": "DRAFT",
        "priority": 40,
        "dataset": "movies",
        "fields": ["release_date"],
        "expression": {"operator": "IS_NOT_NULL", "field": "release_date"},
        "parameters": {"required": True},
        "severity": "ERROR",
        "on_success": "KEEP",
        "on_failure": "QUARANTINE",
        "expected_type": "datetime",
        "description": "Require valid release date.",
        "rationale": "Business rule from user request.",
    }


def test_llm_response_creates_disabled_draft(monkeypatch):
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {
        "rows": 2, "columns": 3, "sample": [{"id": 1}],
    })
    monkeypatch.setattr(
        rule_advisor,
        "_request_llm",
        lambda prompt: json.dumps({
            "rule": valid_release_rule(),
            "explanation": "Require release_date.",
        }),
    )

    rule, explanation = rule_advisor.generate_rule_yaml(
        "movies", "Phim cần có ngày phát hành.",
    )

    assert rule["enabled"] is False
    assert rule["approval_status"] == "DRAFT"
    assert rule["expression"]["operator"] == "IS_NOT_NULL"
    assert explanation == "Require release_date."


def test_llm_response_accepts_direct_rule_object(monkeypatch):
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {
        "rows": 2, "columns": 3, "sample": [{"id": 1}],
    })
    monkeypatch.setattr(
        rule_advisor,
        "_request_llm",
        lambda prompt: json.dumps(valid_release_rule()),
    )

    rule, explanation = rule_advisor.generate_rule_yaml(
        "movies", "Phim can co ngay phat hanh.",
    )

    assert rule["enabled"] is False
    assert rule["approval_status"] == "DRAFT"
    assert rule["expression"]["operator"] == "IS_NOT_NULL"
    assert explanation == rule["rationale"]


def test_llm_response_normalizes_safe_operator_field_shorthand(monkeypatch):
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {
        "rows": 2, "columns": 3, "sample": [{"id": 1}],
    })
    rule = valid_release_rule()
    rule["expression"] = "NOT_EMPTY(title)"
    monkeypatch.setattr(rule_advisor, "_request_llm", lambda prompt: json.dumps(rule))

    suggested, _ = rule_advisor.generate_rule_yaml("movies", "Require a title.")

    assert suggested["expression"] == {
        "operator": "NOT_EMPTY",
        "field": "title",
    }


def test_llm_response_normalizes_numeric_metadata_strings(monkeypatch):
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {
        "rows": 2, "columns": 3, "sample": [{"id": 1}],
    })
    rule = valid_release_rule()
    rule["version"] = "1"
    rule["priority"] = "40"
    monkeypatch.setattr(rule_advisor, "_request_llm", lambda prompt: json.dumps(rule))

    suggested, _ = rule_advisor.generate_rule_yaml("movies", "Require a release date.")

    assert suggested["version"] == 1
    assert suggested["priority"] == 40


def test_list_saved_rules_filters_and_sorts_newest_first(tmp_path, monkeypatch):
    metadata = load_metadata()
    older = valid_release_rule()
    older.update({
        "rule_id": "MOVIES_AI_OLDER",
        "created_at": "2026-12-06T10:00:00+00:00",
    })
    newer = valid_release_rule()
    newer.update({
        "rule_id": "MOVIES_AI_NEWER",
        "approval_status": "VALIDATED",
        "created_at": "2026-12-07T10:00:00+00:00",
    })
    metadata["datasets"]["movies"]["rules"].extend([older, newer])
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(metadata, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(rule_advisor, "METADATA_PATH", path)

    rules = rule_advisor.list_saved_rules(
        "movies",
        statuses={"DRAFT", "VALIDATED"},
    )

    assert [rule["rule_id"] for rule in rules] == [
        "MOVIES_AI_NEWER",
        "MOVIES_AI_OLDER",
    ]


def test_llm_response_rejects_unsupported_expression_shorthand(monkeypatch):
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {"rows": 1})
    rule = valid_release_rule()
    rule["expression"] = "RUN_PYTHON(title)"
    monkeypatch.setattr(rule_advisor, "_request_llm", lambda prompt: json.dumps(rule))

    with pytest.raises(DataQualityMetadataError, match="operator\\(field\\)"):
        rule_advisor.generate_rule_yaml("movies", "Require a title.")


def test_invalid_llm_json_is_rejected(monkeypatch):
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {"rows": 1})
    monkeypatch.setattr(rule_advisor, "_request_llm", lambda prompt: "not json")
    with pytest.raises(DataQualityMetadataError, match="rule"):
        rule_advisor.generate_rule_yaml("movies", "Require a release date.")


def test_unsupported_llm_operator_fails_validation(tmp_path, monkeypatch):
    path = tmp_path / "rules.yaml"
    path.write_text(
        yaml.safe_dump(load_metadata(), sort_keys=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(rule_advisor, "METADATA_PATH", path)
    rule = valid_release_rule()
    rule["expression"] = {"operator": "RUN_PYTHON", "field": "release_date"}
    with pytest.raises(DataQualityMetadataError, match="khong ho tro"):
        rule_advisor.validate_rule(rule)


def test_draft_approve_disable_are_audited_and_versioned(tmp_path, monkeypatch):
    path = tmp_path / "rules.yaml"
    path.write_text(
        yaml.safe_dump(load_metadata(), sort_keys=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(rule_advisor, "METADATA_PATH", path)
    changes = []
    monkeypatch.setattr(database, "record_rule_change", lambda **kwargs: changes.append(kwargs))

    validated = rule_advisor.validate_rule(valid_release_rule())
    assert validated["version"] == 2
    saved_draft = rule_advisor.save_draft(validated, "reviewer", "Create draft")
    assert saved_draft["approval_status"] == "DRAFT"
    assert saved_draft["enabled"] is False
    assert saved_draft["version"] == 2
    draft = next(
        item for item in rule_advisor.load_metadata(path)["datasets"]["movies"]["rules"]
        if item["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    )
    assert draft["approval_status"] == "DRAFT"
    assert draft["enabled"] is False

    rule_advisor.validate_saved_rule(
        "MOVIES_RELEASE_DATE_REQUIRED", "movies", "reviewer", "Validate draft",
    )
    validated_saved = next(
        item for item in rule_advisor.load_metadata(path)["datasets"]["movies"]["rules"]
        if item["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    )
    assert validated_saved["approval_status"] == "VALIDATED"

    rule_advisor.approve_rule(
        "MOVIES_RELEASE_DATE_REQUIRED", "movies", "reviewer", "Approved",
    )
    active = next(
        item for item in rule_advisor.load_metadata(path)["datasets"]["movies"]["rules"]
        if item["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    )
    assert active["approval_status"] == "ACTIVE"
    assert active["enabled"] is True
    assert active["version"] == 2

    rule_advisor.disable_rule(
        "MOVIES_RELEASE_DATE_REQUIRED", "movies", "reviewer", "Disable test",
    )
    disabled = next(
        item for item in rule_advisor.load_metadata(path)["datasets"]["movies"]["rules"]
        if item["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    )
    assert disabled["approval_status"] == "DISABLED"
    assert disabled["enabled"] is False
    assert disabled["changed_by"] == "reviewer"
    assert len(changes) == 4
    assert [row["new_status"] for row in changes] == [
        "DRAFT", "VALIDATED", "ACTIVE", "DISABLED",
    ]


def test_audit_failure_rolls_back_metadata(tmp_path, monkeypatch):
    path = tmp_path / "rules.yaml"
    original = load_metadata()
    path.write_text(yaml.safe_dump(original, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(rule_advisor, "METADATA_PATH", path)
    monkeypatch.setattr(
        database,
        "record_rule_change",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("audit unavailable")),
    )

    with pytest.raises(RuntimeError, match="Metadata đã được hoàn tác"):
        rule_advisor.save_draft(valid_release_rule(), "reviewer", "Create draft")

    assert rule_advisor.load_metadata(path) == original


def test_dashboard_query_blocks_write_statements(monkeypatch):
    monkeypatch.setattr(
        database,
        "connect",
        lambda: (_ for _ in ()).throw(AssertionError("must reject before connecting")),
    )
    with pytest.raises(ValueError, match="chỉ cho phép"):
        database.query("DELETE FROM control.etl_runs")
