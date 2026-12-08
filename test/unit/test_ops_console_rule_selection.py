from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ops_console"))

import database  # noqa: E402
import rule_advisor  # noqa: E402
from mage_pipeline.utils.data_quality_rule_engine import load_metadata  # noqa: E402


def test_saved_draft_can_be_loaded_into_advisor(tmp_path, monkeypatch):
    metadata = load_metadata()
    draft = next(
        rule for rule in metadata["datasets"]["movies"]["rules"]
        if rule["rule_id"] == "MOVIES_RELEASE_DATE_REQUIRED"
    ).copy()
    draft.update({
        "rule_id": "MOVIES_AI_RECOVERY",
        "version": 1,
        "enabled": False,
        "approval_status": "DRAFT",
        "created_at": "2026-12-07T10:00:00+00:00",
    })
    metadata["datasets"]["movies"]["rules"].append(draft)
    metadata_path = tmp_path / "data_quality_rules.yaml"
    metadata_path.write_text(
        yaml.safe_dump(metadata, sort_keys=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(rule_advisor, "METADATA_PATH", metadata_path)
    monkeypatch.setattr(rule_advisor, "profile_sample", lambda dataset: {
        "rows": 1,
        "columns": 1,
        "exact_duplicate_rows": 0,
        "dtypes": {"id": "int64"},
        "null_counts": {"id": 0},
        "sample": [{"id": 1}],
    })
    monkeypatch.setattr(database, "query", lambda sql, params=(): pd.DataFrame())
    monkeypatch.setattr(database, "record_rule_change", lambda **kwargs: None)

    app = AppTest.from_file(str(ROOT / "ops_console" / "app.py")).run()
    options = app.selectbox(key="saved_rule_selection").options
    assert any("MOVIES_AI_RECOVERY" in option for option in options)

    selector = app.selectbox(key="saved_rule_selection")
    selector.select(next(option for option in options if "MOVIES_AI_RECOVERY" in option))
    app.run()
    app.button(key="load_saved_rule").click().run()

    assert not app.exception
    assert any("MOVIES_AI_RECOVERY" in info.value for info in app.info)
    assert any(button.label == "Xác nhận đã kiểm tra" for button in app.button)

    app.button(key="validate_saved_rule").click().run()
    assert not app.exception
    assert any("Quy tắc đã được xác nhận là VALIDATED." in success.value for success in app.success)
    assert any(button.label == "Phê duyệt và kích hoạt" for button in app.button)

    app.button(key="approve_saved_rule").click().run()
    assert not app.exception
    assert any("Đã phê duyệt và kích hoạt quy tắc." in success.value for success in app.success)
