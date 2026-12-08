from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ops_console"))

from chart_data import (  # noqa: E402
    latest_run_dataset_chart,
    localize_timestamp,
    localize_timestamp_series,
)


def test_latest_run_chart_excludes_older_run_totals():
    runs = pd.DataFrame([
        {
            "etl_run_id": "older",
            "started_at": pd.Timestamp("2026-12-06T10:00:00Z"),
            "dataset_name": "movies",
            "rows_read": 4803,
            "rows_accepted": 4803,
            "rows_rejected": 0,
        },
        {
            "etl_run_id": "latest",
            "started_at": pd.Timestamp("2026-12-07T10:00:00Z"),
            "dataset_name": "movies",
            "rows_read": 4803,
            "rows_accepted": 4802,
            "rows_rejected": 1,
        },
        {
            "etl_run_id": "latest",
            "started_at": pd.Timestamp("2026-12-07T10:00:00Z"),
            "dataset_name": "credits",
            "rows_read": 4803,
            "rows_accepted": 4803,
            "rows_rejected": 0,
        },
    ])

    run_id, chart = latest_run_dataset_chart(runs)

    assert run_id == "latest"
    assert chart.loc["movies"].to_dict() == {
        "Đọc từ nguồn": 4803,
        "Nạp vào Stage": 4802,
        "Cách ly": 1,
    }
    assert chart.loc["credits"].to_dict() == {
        "Đọc từ nguồn": 4803,
        "Nạp vào Stage": 4803,
        "Cách ly": 0,
    }


def test_latest_run_chart_handles_no_runs():
    run_id, chart = latest_run_dataset_chart(pd.DataFrame())

    assert run_id is None
    assert chart.empty


def test_dashboard_timestamps_show_vietnam_local_time():
    utc = pd.Timestamp("2026-12-07T10:00:00Z")
    local = localize_timestamp(utc)
    series = localize_timestamp_series(pd.Series([utc]))

    assert local == pd.Timestamp("2026-12-07T17:00:00+07:00")
    assert series.iloc[0] == local
