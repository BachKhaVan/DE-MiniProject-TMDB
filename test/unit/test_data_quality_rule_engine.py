from pathlib import Path
import json
import sys

import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mage_pipeline"))

from utils.data_quality_rule_engine import (  # noqa: E402
    DataQualityMetadataError,
    decode_accepted_frame,
    execute_rule_engine,
    load_metadata,
)


def test_dq01_load_validate_metadata():
    metadata = load_metadata()
    assert metadata["metadata_schema_version"] == "1.0"


def test_dq02_default_movies_and_dates():
    frame = pd.DataFrame([
        {"id": 1, "title": "A", "release_date": "2020-01-01"},
        {"id": 1, "title": "A", "release_date": "2020-01-01"},
        {"id": 2, "title": "B", "release_date": "bad"},
        {"id": None, "title": "C", "release_date": "2021-01-01"},
    ])
    result = execute_rule_engine(frame, "movies")
    assert result.stats["rows_read"] == 4
    assert result.stats["rows_accepted"] == 2
    assert result.stats["rows_rejected"] == 2
    assert result.accepted.iloc[1]["release_date"] is pd.NaT or pd.isna(
        result.accepted.iloc[1]["release_date"]
    )


def test_dq03_default_credits():
    frame = pd.DataFrame([
        {"movie_id": 1, "title": "A", "cast": "[]", "crew": "[]"},
        {"movie_id": 1, "title": "A", "cast": "[]", "crew": "[]"},
        {"movie_id": None, "title": "B", "cast": "[]", "crew": "[]"},
    ])
    result = execute_rule_engine(frame, "credits")
    assert len(result.accepted) == 1
    assert result.stats["rows_rejected"] == 2


def test_dq09_disabled_required_date_is_kept(tmp_path):
    metadata = load_metadata()
    rule = metadata["datasets"]["movies"]["rules"]
    required = next(item for item in rule if item["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED")
    assert required["enabled"] is False
    frame = pd.DataFrame([{"id": 380097, "title": "America Is Still the Place", "release_date": None}])
    result = execute_rule_engine(frame, "movies")
    assert len(result.accepted) == 1


def test_dq09_active_rule_changes_result_without_transformer_change(tmp_path):
    metadata = load_metadata()
    required = next(
        rule for rule in metadata["datasets"]["movies"]["rules"]
        if rule["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    )
    required["enabled"] = True
    required["approval_status"] = "ACTIVE"
    path = tmp_path / "active.yaml"
    path.write_text(yaml.safe_dump(metadata, sort_keys=False), encoding="utf-8")
    frame = pd.DataFrame([
        {"id": 380097, "title": "America Is Still the Place", "release_date": None},
        {"id": 2, "title": "A", "release_date": "2020-01-02"},
    ])

    result = execute_rule_engine(frame, "movies", path)

    assert result.accepted["id"].tolist() == [2]
    assert result.stats["rows_read"] == 2
    assert result.stats["rows_accepted"] == 1
    assert result.stats["rows_rejected"] == 1
    assert result.rejected[0]["raw_record"]["id"] == 380097
    required_violation = next(
        violation for violation in result.rejected[0]["violations"]
        if violation["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    )
    assert required_violation["rule_version"] == required["version"]


def test_parse_datetime_parameters_change_output(tmp_path):
    metadata = load_metadata()
    rule = next(
        item for item in metadata["datasets"]["movies"]["rules"]
        if item["rule_id"] == "MOVIES_RELEASE_DATE_PARSE"
    )
    rule["expression"]["parameters"]["format"] = "%d-%m-%Y"
    rule["parameters"]["format"] = "%d-%m-%Y"
    path = tmp_path / "format.yaml"
    path.write_text(yaml.safe_dump(metadata, sort_keys=False), encoding="utf-8")

    result = execute_rule_engine(
        pd.DataFrame([{"id": 1, "title": "A", "release_date": "31-12-2020"}]),
        "movies",
        path,
    )

    assert result.accepted.iloc[0]["release_date"] == pd.Timestamp("2020-12-31")


def test_warning_rows_are_unique_across_rules(tmp_path):
    metadata = load_metadata()
    warning_rule = {
        "rule_id": "MOVIES_TITLE_NOT_EMPTY",
        "rule_code": "TITLE_NOT_EMPTY",
        "version": 1,
        "enabled": True,
        "approval_status": "ACTIVE",
        "priority": 50,
        "dataset": "movies",
        "fields": ["title"],
        "expression": {"operator": "NOT_EMPTY", "field": "title"},
        "parameters": {},
        "severity": "WARNING",
        "on_success": "KEEP",
        "on_failure": "WARNING_KEEP",
        "expected_type": "string",
        "description": "Title must not be empty.",
        "rationale": "Test unique warning reconciliation.",
    }
    release_rule = {
        **warning_rule,
        "rule_id": "MOVIES_OVERVIEW_NOT_EMPTY",
        "rule_code": "OVERVIEW_NOT_EMPTY",
        "fields": ["overview"],
        "expression": {"operator": "NOT_EMPTY", "field": "overview"},
    }
    metadata["datasets"]["movies"]["rules"].extend([warning_rule, release_rule])
    path = tmp_path / "warnings.yaml"
    path.write_text(yaml.safe_dump(metadata, sort_keys=False), encoding="utf-8")

    result = execute_rule_engine(
        pd.DataFrame([{
            "id": 1, "title": "", "overview": "", "release_date": "2020-01-01",
        }]),
        "movies",
        path,
    )

    assert result.stats["rows_warned"] == 1
    assert result.stats["rows_accepted"] == 1
    assert result.stats["rows_rejected"] == 0


def test_multiple_failed_rules_quarantine_once_with_all_violations(tmp_path):
    metadata = load_metadata()
    rule = {
        "rule_id": "MOVIES_OVERVIEW_REQUIRED",
        "rule_code": "REQUIRED_OVERVIEW",
        "version": 3,
        "enabled": True,
        "approval_status": "ACTIVE",
        "priority": 40,
        "dataset": "movies",
        "fields": ["overview"],
        "expression": {"operator": "IS_NOT_NULL", "field": "overview"},
        "parameters": {},
        "severity": "ERROR",
        "on_success": "KEEP",
        "on_failure": "QUARANTINE",
        "expected_type": "string",
        "description": "Overview required.",
        "rationale": "Test multi-rule quarantine.",
    }
    metadata["datasets"]["movies"]["rules"].append(rule)
    path = tmp_path / "multi.yaml"
    path.write_text(yaml.safe_dump(metadata, sort_keys=False), encoding="utf-8")

    result = execute_rule_engine(
        pd.DataFrame([{
            "id": 1, "title": None, "overview": None, "release_date": None,
        }]),
        "movies",
        path,
    )

    assert result.stats["rows_rejected"] == 1
    assert len(result.rejected) == 1
    violation_ids = {item["rule_id"] for item in result.rejected[0]["violations"]}
    assert {"MOVIES_REQUIRED_ID_TITLE", "MOVIES_OVERVIEW_REQUIRED"} <= violation_ids


def test_dq13_invalid_operator_rejected(tmp_path):
    metadata = load_metadata()
    rule = metadata["datasets"]["movies"]["rules"][0]
    rule["expression"] = {"operator": "EVAL", "field": "id"}
    path = tmp_path / "bad.yaml"
    import yaml
    path.write_text(yaml.safe_dump(metadata), encoding="utf-8")
    with pytest.raises(DataQualityMetadataError):
        execute_rule_engine(pd.DataFrame({"id": [1]}), "movies", path)


def test_dq17_missing_column_fails():
    frame = pd.DataFrame({"title": ["A"]})
    with pytest.raises(DataQualityMetadataError, match="Thieu field"):
        execute_rule_engine(frame, "movies")


def test_empty_frame_preserves_source_columns():
    frame = pd.DataFrame(columns=["id", "title", "release_date"])
    result = execute_rule_engine(frame, "movies")
    assert result.accepted.empty
    assert list(result.accepted.columns) == list(frame.columns)
    assert result.stats == {
        "rows_read": 0,
        "rows_accepted": 0,
        "rows_rejected": 0,
        "rows_normalized": 0,
        "rows_warned": 0,
    }


def test_accepted_frame_contains_only_source_columns():
    source = pd.DataFrame([{
        "id": 1, "title": "A", "release_date": "2020-01-01",
    }])
    result = execute_rule_engine(source, "movies")
    assert list(result.accepted.columns) == list(source.columns)
    assert not any(column.startswith("__dq_") for column in result.accepted.columns)


def test_serialized_envelope_round_trips_datetime_nulls():
    result = execute_rule_engine(
        pd.DataFrame([
            {"id": 1, "title": "A", "release_date": "2020-01-01"},
            {"id": 2, "title": "B", "release_date": "bad-date"},
        ]),
        "movies",
    )
    envelope_frame = result.envelope()
    assert list(envelope_frame.columns) == ["__dq_envelope_json"]
    envelope = json.loads(envelope_frame["__dq_envelope_json"].iloc[0])
    decoded = decode_accepted_frame(envelope)
    assert not isinstance(envelope["accepted_json"], pd.DataFrame)
    assert decoded["release_date"].iloc[0] == pd.Timestamp("2020-01-01")
    assert pd.isna(decoded["release_date"].iloc[1])


def test_dq18_rejected_count_unique_records():
    frame = pd.DataFrame([
        {"id": None, "title": None, "release_date": None},
    ])
    result = execute_rule_engine(frame, "movies")
    assert result.stats["rows_rejected"] == 1
    assert len(result.rejected) == 1
