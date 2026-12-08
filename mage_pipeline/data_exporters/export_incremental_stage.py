from mage_ai.settings.repo import get_repo_path
from mage_ai.io.config import ConfigFileLoader
from mage_ai.io.postgres import Postgres
from pandas import DataFrame
from os import path
from datetime import datetime, timezone
import sys

if 'data_exporter' not in globals():
    from mage_ai.data_preparation.decorators import data_exporter

@data_exporter
def export_data_to_postgres(df: DataFrame, **kwargs) -> None:
    repo_path = get_repo_path()
    if repo_path not in sys.path:
        sys.path.insert(0, repo_path)
    from utils.control_audit import unwrap_envelope, record_run

    df, envelope = unwrap_envelope(df)
    started_at = datetime.now(timezone.utc)
    config_path = path.join(get_repo_path(), 'io_config.yaml')
    lset_before = None
    cet_time = datetime.now(timezone.utc)
    try:
        with Postgres.with_config(ConfigFileLoader(config_path, 'default')) as loader:
            watermark = loader.load("""
                SELECT lset
                FROM control.etl_watermark
                WHERE pipeline_name = 'tmdb_incremental'
            """)
            if watermark.empty:
                raise RuntimeError("Khong tim thay watermark tmdb_incremental truoc khi export.")
            lset_before = watermark.iloc[0]['lset']
            loader.execute('''
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.table_constraints
                        WHERE table_name = 'stg_tmdb_movies' AND constraint_type = 'PRIMARY KEY'
                    ) THEN
                        ALTER TABLE stage.stg_tmdb_movies ADD PRIMARY KEY (id);
                    END IF;
                END $$;
            ''')
            loader.export(
                df,
                'stage',
                'stg_tmdb_movies',
                index=False,
                if_exists='append',
                unique_conflict_method='UPDATE',
                unique_constraints=['id']
            )
        record_run(
            repo_path, envelope, 'tmdb_incremental', 'INCREMENTAL',
            'SUCCESS', started_at, 'tmdb_new_batch.csv',
            lset_before=lset_before, lset_after=cet_time,
        )
    except Exception as exc:
        record_run(
            repo_path, envelope, 'tmdb_incremental', 'INCREMENTAL',
            'FAILED', started_at, 'tmdb_new_batch.csv',
            lset_before=lset_before,
            error_message=str(exc),
        )
        raise