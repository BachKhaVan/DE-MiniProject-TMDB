import sys
from pathlib import Path

import pandas as pd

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
    from utils.run_context import extract_run_context

    run_context = extract_run_context(args)
    result = execute_rule_engine(
        data,
        dataset='credits',
        source_file='tmdb_5000_credits.csv',
        etl_run_id=run_context["etl_run_id"],
    )
    print(
        "Data Quality credits:",
        result.stats,
        "rule_set_hash=" + result.rule_set_hash,
    )
    return result.envelope(run_context=run_context)