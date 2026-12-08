import sys
import uuid
from pathlib import Path

if 'transformer' not in globals():
    from mage_ai.data_preparation.decorators import transformer


@transformer
def transform(data, *args, **kwargs):
    try:
        from mage_ai.settings.repo import get_repo_path
    except ImportError:
        repo_path = Path(__file__).resolve().parents[1]
    else:
        repo_path = Path(get_repo_path())
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))
    from utils.data_quality_rule_engine import execute_rule_engine

    run_id = kwargs.get('etl_run_id') or str(uuid.uuid4())
    result = execute_rule_engine(
        data,
        dataset='movies',
        source_file='tmdb_new_batch.csv',
        etl_run_id=run_id,
    )
    print("Data Quality incremental batch:", result.stats)
    return result.envelope()
