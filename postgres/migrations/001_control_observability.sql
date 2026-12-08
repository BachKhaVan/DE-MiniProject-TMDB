CREATE SCHEMA IF NOT EXISTS control;

CREATE TABLE IF NOT EXISTS control.etl_runs (
    etl_run_id text PRIMARY KEY,
    mage_pipeline_run_id text,
    pipeline_name text NOT NULL,
    load_type text NOT NULL,
    status text NOT NULL CHECK (status IN ('RUNNING','SUCCESS','FAILED')),
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    duration_ms bigint,
    source_name text,
    lset_before timestamptz,
    lset_after timestamptz,
    cet timestamptz,
    rule_set_version text,
    rule_set_hash text,
    error_message text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_etl_runs_pipeline_started ON control.etl_runs(pipeline_name, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_etl_runs_status ON control.etl_runs(status);

CREATE TABLE IF NOT EXISTS control.etl_dataset_stats (
    etl_run_id text NOT NULL REFERENCES control.etl_runs(etl_run_id) ON DELETE CASCADE,
    dataset_name text NOT NULL,
    source_file text,
    rows_read bigint NOT NULL DEFAULT 0,
    rows_accepted bigint NOT NULL DEFAULT 0,
    rows_rejected bigint NOT NULL DEFAULT 0,
    rows_normalized bigint NOT NULL DEFAULT 0,
    rows_warned bigint NOT NULL DEFAULT 0,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (etl_run_id, dataset_name),
    CHECK (rows_read = rows_accepted + rows_rejected)
);

CREATE TABLE IF NOT EXISTS control.etl_rule_results (
    etl_run_id text NOT NULL REFERENCES control.etl_runs(etl_run_id) ON DELETE CASCADE,
    dataset_name text NOT NULL,
    rule_id text NOT NULL,
    rule_version integer NOT NULL,
    checked_rows bigint NOT NULL DEFAULT 0,
    passed_rows bigint NOT NULL DEFAULT 0,
    failed_rows bigint NOT NULL DEFAULT 0,
    normalized_rows bigint NOT NULL DEFAULT 0,
    warned_rows bigint NOT NULL DEFAULT 0,
    rejected_rows bigint NOT NULL DEFAULT 0,
    executed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (etl_run_id, dataset_name, rule_id, rule_version)
);
CREATE INDEX IF NOT EXISTS idx_etl_rule_results_rule ON control.etl_rule_results(rule_id, rule_version);

CREATE TABLE IF NOT EXISTS control.etl_rejects (
    reject_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    etl_run_id text NOT NULL REFERENCES control.etl_runs(etl_run_id) ON DELETE CASCADE,
    dataset_name text NOT NULL,
    source_file text,
    source_row_number integer,
    business_key jsonb,
    raw_record jsonb NOT NULL,
    violations jsonb NOT NULL,
    rejected_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_etl_rejects_run ON control.etl_rejects(etl_run_id);
CREATE INDEX IF NOT EXISTS idx_etl_rejects_dataset ON control.etl_rejects(dataset_name, rejected_at DESC);

CREATE TABLE IF NOT EXISTS control.etl_rule_change_audit (
    change_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rule_id text NOT NULL,
    old_version integer,
    new_version integer,
    old_status text,
    new_status text,
    changed_by text,
    change_reason text,
    changed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_etl_rule_change_rule ON control.etl_rule_change_audit(rule_id, changed_at DESC);
