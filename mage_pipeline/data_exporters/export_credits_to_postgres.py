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
    try:
        with Postgres.with_config(ConfigFileLoader(config_path, 'default')) as loader:
            loader.export(df, 'stage', 'stg_tmdb_credits', index=False, if_exists='replace')
        record_run(
            repo_path, envelope, 'tmdb_ingestion', 'FULL',
            'SUCCESS', started_at, 'tmdb_5000_credits.csv',
        )
    except Exception as exc:
        record_run(
            repo_path, envelope, 'tmdb_ingestion', 'FULL',
            'FAILED', started_at, 'tmdb_5000_credits.csv',
            error_message=str(exc),
        )
        raise