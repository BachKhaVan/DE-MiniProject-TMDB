from datetime import datetime
import json
from pathlib import Path
import runpy
import sys
from uuid import UUID

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mage_pipeline"))

from utils.run_context import extract_run_context


def test_extract_run_context_requires_one_timezone_aware_context():
    with pytest.raises(RuntimeError, match="dung mot Mage run context"):
        extract_run_context(())

    with pytest.raises(RuntimeError, match="phai co timezone"):
        extract_run_context(({
            "etl_run_id": "shared-run",
            "started_at": "2026-12-07T10:00:00",
        },))


def test_context_loader_creates_a_unique_id_and_utc_start_time():
    namespace = runpy.run_path(
        str(ROOT / "mage_pipeline" / "data_loaders" / "create_etl_run_context.py"),
        init_globals={"data_loader": lambda function: function},
    )

    context = namespace["load_data"]()

    assert str(UUID(context["etl_run_id"])) == context["etl_run_id"]
    started_at = datetime.fromisoformat(context["started_at"])
    assert started_at.tzinfo is not None
    assert started_at.utcoffset().total_seconds() == 0


def test_movies_and_credits_transformers_keep_the_same_run_context():
    context = {
        "etl_run_id": "shared-run",
        "started_at": "2026-12-07T10:00:00+07:00",
    }
    cases = (
        (
            "clean_movies_data.py",
            pd.DataFrame([{"id": 380097, "title": "Movie", "release_date": None}]),
        ),
        (
            "clean_credits_data.py",
            pd.DataFrame([{
                "movie_id": 380097,
                "title": "Movie",
                "cast": "[]",
                "crew": "[]",
            }]),
        ),
    )

    for filename, data in cases:
        namespace = runpy.run_path(
            str(ROOT / "mage_pipeline" / "transformers" / filename),
            init_globals={"transformer": lambda function: function},
        )
        result = namespace["transform"](data, context)
        payload = json.loads(result["__dq_envelope_json"].iloc[0])
        assert payload["etl_run_id"] == "shared-run"
        assert payload["run_context"]["started_at"] == "2026-12-07T03:00:00+00:00"
