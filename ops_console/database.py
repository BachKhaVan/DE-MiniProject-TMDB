from __future__ import annotations

import os
import re
from pathlib import Path

import pandas as pd
import psycopg
import yaml


def config_path() -> Path:
    override = os.getenv("TMDB_OPS_IO_CONFIG")
    if override:
        return Path(override)
    repo = Path(__file__).resolve().parents[1]
    return repo / "mage_pipeline" / "io_config.yaml"


def connect() -> psycopg.Connection:
    path = config_path()
    if not path.is_file():
        raise RuntimeError("Không tìm thấy io_config.yaml của Mage.")
    config = yaml.safe_load(path.read_text(encoding="utf-8"))["default"]
    return psycopg.connect(
        host=config["POSTGRES_HOST"],
        port=int(config["POSTGRES_PORT"]),
        dbname=config["POSTGRES_DBNAME"],
        user=config["POSTGRES_USER"],
        password=config["POSTGRES_PASSWORD"],
        connect_timeout=int(config.get("POSTGRES_CONNECT_TIMEOUT", 10)),
    )


def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    statement = sql.strip()
    if not re.match(r"^(SELECT|WITH)\b", statement, flags=re.IGNORECASE):
        raise ValueError("Ops Console chỉ cho phép truy vấn chỉ đọc (SELECT).")
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '10s'")
            cur.execute(statement, params)
            if cur.description is None:
                return pd.DataFrame()
            columns = [column.name for column in cur.description]
            return pd.DataFrame(cur.fetchall(), columns=columns)


def record_rule_change(
    *,
    rule_id: str,
    old_version: int | None,
    new_version: int,
    old_status: str | None,
    new_status: str,
    changed_by: str,
    change_reason: str,
) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO control.etl_rule_change_audit (
                rule_id, old_version, new_version, old_status, new_status,
                changed_by, change_reason
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                rule_id,
                old_version,
                new_version,
                old_status,
                new_status,
                changed_by,
                change_reason,
            ),
        )
