from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from mage_ai.io.config import ConfigFileLoader
from mage_ai.io.postgres import Postgres
from utils.data_quality_rule_engine import decode_accepted_frame
from utils.run_context import normalize_run_context


def postgres_loader(repo_path: str | Path) -> Postgres:
    config_path = Path(repo_path) / "io_config.yaml"
    if not config_path.is_file():
        raise RuntimeError(f"Khong tim thay io_config.yaml tai {config_path}")
    return Postgres.with_config(ConfigFileLoader(str(config_path), "default"))


def unwrap_envelope(payload: Any) -> tuple[Any, dict[str, Any]]:
    if isinstance(payload, pd.DataFrame) and "__dq_envelope_json" in payload.columns:
        if len(payload) != 1:
            raise RuntimeError("Rule Engine DataFrame envelope phai co dung mot dong.")
        serialized = payload["__dq_envelope_json"].iloc[0]
        if not isinstance(serialized, str):
            raise RuntimeError("Rule Engine DataFrame envelope phai chua JSON string.")
        try:
            payload = json.loads(serialized)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Rule Engine DataFrame envelope khong phai JSON hop le.") from exc
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Rule Engine output string khong phai JSON envelope hop le.") from exc
    if isinstance(payload, dict) and "accepted" in payload:
        return decode_accepted_frame(payload), payload
    if isinstance(payload, dict) and "accepted_json" in payload:
        return decode_accepted_frame(payload), payload
    return payload, {}


def record_run(
    repo_path: str | Path,
    envelope: dict[str, Any],
    pipeline_name: str,
    load_type: str,
    status: str,
    started_at: datetime,
    source_name: str,
    error_message: str | None = None,
    lset_before: datetime | None = None,
    lset_after: datetime | None = None,
) -> None:
    run_id = envelope.get("etl_run_id")
    if not run_id:
        raise RuntimeError("Khong co etl_run_id trong Rule Engine result.")
    run_context = envelope.get("run_context")
    if run_context is not None:
        normalized_context = normalize_run_context(run_context)
        if normalized_context["etl_run_id"] != run_id:
            raise RuntimeError("etl_run_id trong envelope khong khop Mage run context.")
        started_at = datetime.fromisoformat(normalized_context["started_at"])
    stats = envelope.get("stats", {})
    finished_at = datetime.now(timezone.utc)
    duration_ms = int((finished_at - started_at).total_seconds() * 1000)
    with postgres_loader(repo_path) as loader:
        with loader.conn:
            loader.execute(
                """
                INSERT INTO control.etl_runs (
                    etl_run_id, mage_pipeline_run_id, pipeline_name, load_type, status,
                    started_at, finished_at, duration_ms, source_name, lset_before,
                    lset_after, cet, rule_set_hash, error_message
                ) VALUES (
                    %(run_id)s, NULL, %(pipeline_name)s, %(load_type)s, %(status)s,
                    %(started_at)s, %(finished_at)s, %(duration_ms)s, %(source_name)s,
                    %(lset_before)s, %(lset_after)s, %(cet)s, %(rule_set_hash)s, %(error_message)s
                )
                ON CONFLICT (etl_run_id) DO UPDATE SET
                    status = CASE
                        WHEN control.etl_runs.status = 'FAILED'
                          OR EXCLUDED.status = 'FAILED' THEN 'FAILED'
                        ELSE EXCLUDED.status
                    END,
                    started_at = LEAST(control.etl_runs.started_at, EXCLUDED.started_at),
                    finished_at = GREATEST(
                        control.etl_runs.finished_at, EXCLUDED.finished_at
                    ),
                    duration_ms = GREATEST(
                        0,
                        (
                            EXTRACT(EPOCH FROM (
                                GREATEST(
                                    control.etl_runs.finished_at,
                                    EXCLUDED.finished_at
                                ) - LEAST(
                                    control.etl_runs.started_at,
                                    EXCLUDED.started_at
                                )
                            )) * 1000
                        )::bigint
                    ),
                    source_name = CASE
                        WHEN control.etl_runs.source_name = EXCLUDED.source_name
                            THEN control.etl_runs.source_name
                        ELSE 'multiple datasets'
                    END,
                    rule_set_hash = CASE
                        WHEN control.etl_runs.rule_set_hash = EXCLUDED.rule_set_hash
                            THEN control.etl_runs.rule_set_hash
                        ELSE NULL
                    END,
                    lset_before = EXCLUDED.lset_before,
                    lset_after = EXCLUDED.lset_after,
                    cet = EXCLUDED.cet,
                    error_message = CASE
                        WHEN EXCLUDED.status = 'FAILED' THEN EXCLUDED.error_message
                        ELSE control.etl_runs.error_message
                    END
                """,
                run_id=run_id,
                pipeline_name=pipeline_name,
                load_type=load_type,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                source_name=source_name,
                lset_before=lset_before,
                lset_after=lset_after,
                cet=datetime.now(timezone.utc),
                rule_set_hash=envelope.get("rule_set_hash"),
                error_message=error_message,
            )
            if not envelope:
                return

            loader.execute(
                """
                INSERT INTO control.etl_dataset_stats (
                    etl_run_id, dataset_name, source_file, rows_read, rows_accepted,
                    rows_rejected, rows_normalized, rows_warned
                ) VALUES (
                    %(run_id)s, %(dataset)s, %(source_file)s, %(rows_read)s, %(rows_accepted)s,
                    %(rows_rejected)s, %(rows_normalized)s, %(rows_warned)s
                )
                ON CONFLICT (etl_run_id, dataset_name) DO UPDATE SET
                    source_file = EXCLUDED.source_file,
                    rows_read = EXCLUDED.rows_read,
                    rows_accepted = EXCLUDED.rows_accepted,
                    rows_rejected = EXCLUDED.rows_rejected,
                    rows_normalized = EXCLUDED.rows_normalized,
                    rows_warned = EXCLUDED.rows_warned
                """,
                run_id=run_id,
                dataset=envelope.get("dataset"),
                source_file=source_name,
                rows_read=stats.get("rows_read", 0),
                rows_accepted=stats.get("rows_accepted", 0),
                rows_rejected=stats.get("rows_rejected", 0),
                rows_normalized=stats.get("rows_normalized", 0),
                rows_warned=stats.get("rows_warned", 0),
            )
            for rule in envelope.get("rule_results", []):
                loader.execute(
                    """
                    INSERT INTO control.etl_rule_results (
                        etl_run_id, dataset_name, rule_id, rule_version, checked_rows,
                        passed_rows, failed_rows, normalized_rows, warned_rows, rejected_rows
                    ) VALUES (
                        %(run_id)s, %(dataset)s, %(rule_id)s, %(rule_version)s, %(checked_rows)s,
                        %(passed_rows)s, %(failed_rows)s, %(normalized_rows)s, %(warned_rows)s,
                        %(rejected_rows)s
                    )
                    ON CONFLICT (etl_run_id, dataset_name, rule_id, rule_version) DO UPDATE SET
                        checked_rows = EXCLUDED.checked_rows,
                        passed_rows = EXCLUDED.passed_rows,
                        failed_rows = EXCLUDED.failed_rows,
                        normalized_rows = EXCLUDED.normalized_rows,
                        warned_rows = EXCLUDED.warned_rows,
                        rejected_rows = EXCLUDED.rejected_rows
                    """,
                    run_id=run_id,
                    dataset=envelope.get("dataset"),
                    rule_id=rule["rule_id"],
                    rule_version=rule["rule_version"],
                    checked_rows=rule["checked_rows"],
                    passed_rows=rule["passed_rows"],
                    failed_rows=rule["failed_rows"],
                    normalized_rows=rule["normalized_rows"],
                    warned_rows=rule["warned_rows"],
                    rejected_rows=rule["rejected_rows"],
                )
            for reject in envelope.get("rejected", []):
                loader.execute(
                    """
                    INSERT INTO control.etl_rejects (
                        etl_run_id, dataset_name, source_file, source_row_number,
                        business_key, raw_record, violations
                    ) VALUES (
                        %(run_id)s, %(dataset)s, %(source_file)s, %(source_row_number)s,
                        %(business_key)s::jsonb, %(raw_record)s::jsonb, %(violations)s::jsonb
                    )
                    """,
                    run_id=run_id,
                    dataset=reject["dataset"],
                    source_file=reject["source_file"],
                    source_row_number=reject.get("source_row_number"),
                    business_key=json.dumps(reject["business_key"], ensure_ascii=False),
                    raw_record=json.dumps(reject["raw_record"], ensure_ascii=False),
                    violations=json.dumps(reject.get("violations", []), ensure_ascii=False),
                )
