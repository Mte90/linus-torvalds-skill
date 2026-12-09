"""Tests for the Synthetic Patch Exam section inside scripts/render_cross.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from scripts import render_cross

MINIMAL_CELL = {"ds": 0.5, "total_results": 1, "hits": [], "matches_a_bug": 0}
SCAN_FIRST = (
    "error: no codebase eval results at {path}. Run the scan first: python3 scripts/run_eval.py "
    '(it writes {path}; see docs/pipeline.md, "Evaluation").\n'
)


def render(tmp_path: Path, **options: object) -> str:
    out = tmp_path / "cross_matrix.md"
    render_cross.render_markdown({("m1", "s1"): MINIMAL_CELL}, ["m1"], [], out, **options)
    return out.read_text(encoding="utf-8")


def test_section_ends_immediately_before_limitations(tmp_path: Path) -> None:
    content = render(
        tmp_path, synthetic_section=["## Synthetic Patch Exam", "", "body line", "last line"]
    )

    lines = content.split("\n")
    assert lines[lines.index("## Limitations") - 1] == "last line"


def test_notice_replaces_a_missing_section(tmp_path: Path) -> None:
    content = render(tmp_path)

    assert render_cross.NOTICE in content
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
        render_cross.main()

    assert exc.value.code == 1
    assert capsys.readouterr().err == SCAN_FIRST.format(path=missing)
    assert not out.exists()


def test_main_hands_the_synthetic_results_path_to_the_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[Path, list[str]]] = []
    monkeypatch.setattr(
        render_cross,
        "render_synthetic_section",
        lambda path, order: seen.append((path, order)) or ["## Synthetic Patch Exam", "marker"],
    )
    out = tmp_path / "cross_matrix.md"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "render_cross.py",
            "--results",
            str(tmp_path / "none.jsonl"),
            "--cross-results",
            str(tmp_path / "none.jsonl"),
            "--diffs",
            str(tmp_path / "none.jsonl"),
            "--synthetic-results",
            str(tmp_path / "synthetic.jsonl"),
            "--out",
            str(out),
        ],
    )

    render_cross.main()

    assert seen == [(tmp_path / "synthetic.jsonl", render_cross.MODELS)]
    content = out.read_text(encoding="utf-8")
    assert content.index("marker") < content.index("## Limitations")
