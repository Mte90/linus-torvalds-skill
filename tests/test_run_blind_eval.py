"""Regression tests for the blind-eval sharding logic.

Historical bug: running run_blind_eval.py without --shard left shard_index as
None, so the filter `patch_idx % shard_count != shard_index` rejected every
patch and the script exited 0 with "Done: 0/N" — a silent no-op.
"""

import pytest

from scripts.run_blind_eval import resolve_shard


def test_no_shard_spec_runs_everything():
    # Regression: the default used to be (None, 1), which skipped all patches.
    assert resolve_shard(None) == (0, 1)


def test_empty_shard_spec_runs_everything():
    assert resolve_shard("") == (0, 1)


def test_shard_spec_parses():
    assert resolve_shard("1/4") == (1, 4)
    assert resolve_shard("0/2") == (0, 2)


def test_invalid_shard_spec_exits():
    with pytest.raises(SystemExit) as exc:
        resolve_shard("4/4")
    assert exc.value.code == 1
    with pytest.raises(SystemExit):
        resolve_shard("2/1")


def test_full_run_filter_admits_all_patches():
    shard_index, shard_count = resolve_shard(None)
    admitted = [i for i in range(11) if i % shard_count == shard_index]
    assert admitted == list(range(11))
