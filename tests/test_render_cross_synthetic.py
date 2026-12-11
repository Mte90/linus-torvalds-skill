"""Tests for the Synthetic Patch Exam section inside scripts/render_cross.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from torvalds_skill.report.cross_main import MODELS
from torvalds_skill.report.cross_main import main as cross_main_main
from torvalds_skill.report.cross_render import render_markdown
from torvalds_skill.report.synthetic_render import NOTICE

MINIMAL_CELL = {"ds": 0.5, "total_results": 1, "hits": [], "matches_a_bug": 0}
SCAN_FIRST = (
    "error: no codebase eval results at {path}. Run the scan first: python3 scripts/run_eval.py "
    '(it writes {path}; see docs/pipeline.md, "Evaluation").\n'
)


def render(tmp_path: Path, **options: object) -> str:
    out = tmp_path / "cross_matrix.md"
    render_markdown({("m1", "s1"): MINIMAL_CELL}, ["m1"], [], out, **options)
    return out.read_text(encoding="utf-8")


def test_section_ends_immediately_before_limitations(tmp_path: Path) -> None:
    content = render(
        tmp_path, synthetic_section=["## Synthetic Patch Exam", "", "body line", "last line"]
    )

    lines = content.split("\n")
    assert lines[lines.index("## Limitations") - 1] == "last line"


def test_notice_replaces_a_missing_section(tmp_path: Path) -> None:
    content = render(tmp_path)

    assert NOTICE in content
    assert content.index("## Synthetic Patch Exam") < content.index("## Limitations")


@pytest.mark.parametrize("results_file", [None, ""])
def test_scan_first_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, results_file, capsys):
    missing = tmp_path / "eval_results_codebase.jsonl"
    if results_file is not None:
        missing.write_text(results_file, encoding="utf-8")
    out = tmp_path / "cross_matrix.md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "render_cross.py",
            "--codebase",
            "--codebase-results",
            str(missing),
            "--benchmark",
            str(tmp_path / "benchmark.jsonl"),
            "--out",
            str(out),
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cross_main_main()

    assert exc.value.code == 1
    assert capsys.readouterr().err == SCAN_FIRST.format(path=missing)
    assert not out.exists()


def test_main_hands_the_synthetic_results_path_to_the_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[Path, list[str]]] = []

    def mock_render(path, order):
        seen.append((path, order))
        return ["## Synthetic Patch Exam", "marker"]

    # Create minimal valid results files with proper structure
    create = tmp_path / "none.jsonl"
    create.write_text("""{"model": "m1", "skill": "m1", "diff_id": "D1", "findings": [], "scores": {}}
{"model": "m2", "skill": "m2", "diff_id": "D2", "findings": [], "scores": {}}
""")

    diffs = tmp_path / "diffs.jsonl"
    diffs.write_text("""{"id": "D1", "file": "test.c", "bugs": [], "expected": "no-findings"}
{"id": "D2", "file": "test.c", "bugs": [], "expected": "no-findings"}
""")

    # Mock sys.argv
    old_argv = sys.argv
    sys.argv = [
        "render_cross.py",
        "--results",
        str(create),
        "--cross-results",
        str(create),
        "--diffs",
        str(diffs),
        "--synthetic-results",
        str(tmp_path / "synthetic.jsonl"),
        "--out",
        str(tmp_path / "cross_matrix.md"),
    ]

    try:
        # Patch the render_synthetic_section call inside main
        from torvalds_skill.report import cross_main

        original_render = cross_main.render_synthetic_section
        cross_main.render_synthetic_section = mock_render
        try:
            cross_main.main()
        finally:
            cross_main.render_synthetic_section = original_render
    finally:
        sys.argv = old_argv

    assert seen == [(tmp_path / "synthetic.jsonl", MODELS)]
    content = (tmp_path / "cross_matrix.md").read_text(encoding="utf-8")
    assert content.index("marker") < content.index("## Limitations")
