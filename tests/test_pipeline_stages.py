"""Tests for the stage list of scripts/run_pipeline.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dry_run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "run_pipeline.py"), "--dry-run", *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


def test_synthetic_stage_runs_the_exam() -> None:
    result = dry_run("--stage", "synthetic")

    assert result.returncode == 0
    assert "[DRY-RUN] python3 src/torvalds_skill/report/synthetic_review.py" in result.stdout


def test_cross_stage_renders_the_cross_matrix() -> None:
    result = dry_run("--stage", "cross")

    assert result.returncode == 0
    assert "[DRY-RUN] python3 scripts/render_cross.py --codebase" in result.stdout


def test_stages_run_in_pipeline_order() -> None:
    lines = dry_run().stdout.splitlines()

    position = {
        stage: next(i for i, line in enumerate(lines) if line == f"📝 Stage: {stage}")
        for stage in ("comparison", "synthetic", "cross", "stats")
    }
    assert position["comparison"] < position["synthetic"] < position["cross"] < position["stats"]


def test_unknown_stage_is_rejected() -> None:
    result = dry_run("--stage", "no-such-stage")

    assert result.returncode != 0
    assert "invalid choice" in result.stderr
