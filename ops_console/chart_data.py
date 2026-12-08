from __future__ import annotations

import pandas as pd

DASHBOARD_TIMEZONE = "Asia/Ho_Chi_Minh"


def localize_timestamp(value: object) -> pd.Timestamp:
    return pd.to_datetime(value, utc=True).tz_convert(DASHBOARD_TIMEZONE)


def localize_timestamp_series(values: pd.Series) -> pd.Series:
    return pd.to_datetime(values, utc=True).dt.tz_convert(DASHBOARD_TIMEZONE)


def latest_run_dataset_chart(runs: pd.DataFrame) -> tuple[object | None, pd.DataFrame]:
    if runs.empty:
        return None, pd.DataFrame()

    latest_run = (
        runs.drop_duplicates(subset=["etl_run_id"])
        .sort_values("started_at", ascending=False, na_position="last")
        .iloc[0]
    )
    run_id = latest_run["etl_run_id"]
    latest_rows = runs[
        (runs["etl_run_id"] == run_id) & runs["dataset_name"].notna()
    ]
    if latest_rows.empty:
        return run_id, pd.DataFrame()

    chart = (
        latest_rows
        .groupby("dataset_name")[["rows_read", "rows_accepted", "rows_rejected"]]
        .sum()
        .fillna(0)
        .rename(columns={
            "rows_read": "Đọc từ nguồn",
            "rows_accepted": "Nạp vào Stage",
            "rows_rejected": "Cách ly",
        })
    )
    return run_id, chart
