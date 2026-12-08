import pandas as pd
from mage_ai.settings.repo import get_repo_path
from mage_ai.io.config import ConfigFileLoader
from mage_ai.io.postgres import Postgres
from os import path
from datetime import datetime, timezone

if 'data_exporter' not in globals():
    from mage_ai.data_preparation.decorators import data_exporter

@data_exporter
def update_watermark_in_postgres(*args, **kwargs) -> None:
    config_path = path.join(get_repo_path(), 'io_config.yaml')
    with Postgres.with_config(ConfigFileLoader(config_path, 'default')) as loader:
        run = loader.load("""
            SELECT lset_after
            FROM control.etl_runs
            WHERE pipeline_name = 'tmdb_incremental'
              AND load_type = 'INCREMENTAL'
              AND status = 'SUCCESS'
              AND lset_after IS NOT NULL
            ORDER BY finished_at DESC
            LIMIT 1
        """)
        if run.empty:
            raise RuntimeError(
                "Khong cap nhat watermark: khong co incremental export SUCCESS duoc audit."
            )
        cet_time = run.iloc[0]['lset_after']
        if pd.isna(cet_time):
            cet_time = kwargs.get('execution_date', datetime.now(timezone.utc))
        df = pd.DataFrame([{
            'pipeline_name': 'tmdb_incremental',
            'lset': cet_time
        }])
        loader.export(
            df,
            'control',
            'etl_watermark',
            index=False,
            if_exists='append',
            unique_conflict_method='UPDATE',       # Ghi đè cập nhật mốc thời gian mới nhất
            unique_constraints=['pipeline_name']   # Đối chiếu bằng tên pipeline
        )