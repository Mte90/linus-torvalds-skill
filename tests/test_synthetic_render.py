"""Tests for the Synthetic Patch Exam section renderer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from torvalds_skill.report import synthetic_render as section

CASES = ("R17", "P42", "Q63", "Q64")
ORDER = ["m1", "m2", "m3"]
MATRIX_HEADING = "### Score Matrix (correct answers, false positives in brackets)"


def record(
    model: str,
    skill: str,
    case: str,
    grade: str | None,
    status: str = "ok",
    false_positives: int = 0,
    evidence: str = "quotes the answer",
) -> dict[str, Any]:
    judge = (
        None
        if status != "ok"
        else {
            "model": "judge",
            "grade": grade,
            "false_positives": false_positives,
            "evidence": evidence,
        }
    )
    return {
        "model": model,
        "skill": skill,
        "case": case,
        "prompt_sha256": "prompt-hash",
        "skill_sha256": None if skill == "none" else f"{skill}skillsha0123456789",
        "backend": "api",
        "status": status,
        "answer": "text" if status == "ok" else None,
        "error": None if status == "ok" else "boom",
        "elapsed_seconds": 1.0,
        "usage": None,
        "codex": None,
        "judge": judge,
        "timestamp": "t",
    }


def pair(model: str, skill: str, *grades: str | None) -> list[dict[str, Any]]:
    """Four records, one per case, for a reviewer-and-skill pair."""
    return [record(model, skill, case, grade) for case, grade in zip(CASES, grades, strict=True)]


def results_file(tmp_path: Path, records: list[dict[str, Any]]) -> Path:
    path = tmp_path / "results.jsonl"
    path.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
    return path


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def rows_after(lines: list[str], heading: str, count: int) -> list[list[str]]:
    """Return the first ``count`` data rows of the table that follows a heading."""
    start = lines.index(heading)
    return [cells(line) for line in lines[start + 4 : start + 4 + count]]


def test_missing_file_gives_the_notice(tmp_path: Path) -> None:
    assert section.render_synthetic_section(tmp_path / "absent.jsonl") == [
        section.HEADING,
        "",
        section.NOTICE,
        "",
    ]


def test_malformed_record_names_the_file_and_line(tmp_path: Path) -> None:
    path = tmp_path / "results.jsonl"
    path.write_text('{"model": "m1"}\nnot json\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"results\.jsonl:2"):
        section.load_records(path)


def test_last_record_of_a_cell_wins() -> None:
    first = record("m1", "none", "R17", "miss")
    last = record("m1", "none", "R17", "full")
    assert section.latest_records([first, last]) == {("m1", "none", "R17"): last}


def test_cell_metrics_counts_every_outcome() -> None:
    records = [
        record("m1", "s", "R17", "full", false_positives=1),
        record("m1", "s", "P42", "clean"),
        record("m1", "s", "Q63", "partial"),
        record("m1", "s", "Q64", "false_positive", false_positives=2),
        record("m1", "s", "R17", "miss"),
        record("m1", "s", "R17", None, status="failed"),
        record("m1", "s", "P42", None),
    ]
    assert section.cell_metrics(records) == {
        "judged": 5,
        "correct": 2,
        "partial": 1,
        "miss": 1,
        "false_positive": 1,
        "unavailable": 1,
        "unjudged": 1,
        "false_positives": 3,
    }


def test_matrix_cells_count_every_case_and_carry_the_model_name(tmp_path: Path) -> None:
    path = results_file(
        tmp_path,
        [
            record("m1", "m2", "R17", "full", false_positives=1),
            record("m1", "m2", "P42", "full"),
            record("m1", "m2", "Q63", "miss"),
            record("m1", "m2", "Q64", "clean"),
            *pair("m1", "none", "full", "miss", "miss", "clean"),
        ],
    )

    lines = section.render_synthetic_section(path, ORDER)

    start = lines.index(MATRIX_HEADING)
    assert cells(lines[start + 2]) == ["Reviewer model", "m2", "none", "Mean"]
    assert rows_after(lines, MATRIX_HEADING, 1) == [["m1", "3/4 [1]", "2/4 [0]", "75.0%"]]


def test_matrix_marks_a_pair_without_records(tmp_path: Path) -> None:
    path = results_file(
        tmp_path,
        pair("m1", "m2", "full", "full", "full", "clean")
        + pair("m2", "none", "miss", "miss", "miss", "clean"),
    )

    lines = section.render_synthetic_section(path, ORDER)

    assert rows_after(lines, MATRIX_HEADING, 2) == [
        ["m1", "4/4 [0]", "—", "100.0%"],
        ["m2", "—", "1/4 [0]", "—"],
    ]


def test_per_skill_mean_covers_the_no_skill_column(tmp_path: Path) -> None:
    path = results_file(
        tmp_path,
        pair("m1", "m2", "full", "full", "full", "clean")
        + pair("m2", "m2", "full", "miss", "miss", "clean")
        + pair("m1", "none", "full", "full", "full", "clean")
        + pair("m2", "none", "miss", "miss", "miss", "false_positive"),
    )

    lines = section.render_synthetic_section(path, ORDER)

    heading = "### Per Skill Mean"
    assert cells(lines[lines.index(heading) + 2]) == ["Skill", "Mean correct", "Reviewers"]
    assert rows_after(lines, heading, 2) == [["m2", "75.0%", "2"], ["none", "50.0%", "2"]]


def test_best_skill_uses_all_cases_and_the_first_skill_on_a_tie(tmp_path: Path) -> None:
    path = results_file(
        tmp_path,
        pair("m1", "m2", "full", "full", "miss", "clean")
        + pair("m1", "m3", "full", "miss", "full", "clean")
        + pair("m1", "none", "full", "miss", "miss", "clean")
        + pair("m2", "m3", "full", "full", "full", "clean")
        + pair("m2", "m2", "full", "full", "full", "clean")
        + pair("m2", "none", "full", "full", "full", "clean"),
    )

    lines = section.render_synthetic_section(path, ORDER)

    heading = "### Best Skill per Model"
    assert cells(lines[lines.index(heading) + 2]) == [
        "Reviewer model",
        "Best skill",
        "Score",
        "No-skill score",
        "Difference",
    ]
    assert rows_after(lines, heading, 2) == [
        ["m1", "m2", "3/4 [0]", "2/4 [0]", "+1"],
        ["m2", "m2", "4/4 [0]", "4/4 [0]", "+0"],
    ]


def test_reviewer_without_skill_results_has_no_best_skill(tmp_path: Path) -> None:
    path = results_file(tmp_path, pair("m9", "none", "full", "miss", "miss", "clean"))

    lines = section.render_synthetic_section(path, ORDER)

    assert rows_after(lines, "### Best Skill per Model", 1) == [["m9", "—", "—", "2/4 [0]", "—"]]


def test_answers_table_marks_unavailable_and_unjudged_rows(tmp_path: Path) -> None:
    path = results_file(
        tmp_path,
        [
            record("m1", "m2", "R17", "full", evidence='says "a|b"'),
            record("m1", "m2", "P42", None, status="failed"),
            record("m1", "none", "Q64", None),
        ],
    )

    lines = section.render_synthetic_section(path, ORDER)

    start = lines.index("### Answers")
    assert lines[start + 3 : start + 6] == [
        "| m1 | m2 | P42 | unavailable | — | — |",
        '| m1 | m2 | R17 | full | 0 | says "a\\|b" |',
        "| m1 | none | Q64 | unjudged | — | — |",
    ]


def test_order_follows_the_cross_matrix_with_extras_last(tmp_path: Path) -> None:
    path = results_file(
        tmp_path,
        pair("zz", "m2", "full", "full", "full", "clean")
        + pair("m2", "none", "full", "full", "full", "clean"),
    )

    lines = section.render_synthetic_section(path, ["m2", "m1"])

    assert [row[0] for row in rows_after(lines, MATRIX_HEADING, 2)] == ["m2", "zz"]


def test_provenance_names_judge_backend_and_skill_hashes(tmp_path: Path) -> None:
    path = results_file(tmp_path, pair("m1", "m2", "full", "full", "full", "clean"))

    lines = section.render_synthetic_section(path, ORDER)

    provenance = next(line for line in lines if line.startswith("Provenance:"))
    assert provenance == (
        "Provenance: Judge: judge. Backend: api. Skills: `m2` at `m2skillsha01`. Cells: 4."
    )


def test_every_table_has_consistent_column_counts(tmp_path: Path) -> None:
    records = pair("m1", "m2", "full", "full", "full", "clean") + pair(
        "m1", "none", "full", None, None, None
    )

    lines = section.render_synthetic_section(results_file(tmp_path, records), ORDER)

    widths = []
    current: list[int] = []
    for line in lines:
        if line.startswith("|"):
            # An escaped pipe inside a cell is text, not a separator.
            current.append(line.replace("\\|", "").count("|") - 1)
        elif current:
            widths.append(current)
            current = []
    assert len(widths) == 4
    assert all(len(set(table_widths)) == 1 for table_widths in widths)


def test_section_starts_with_the_heading_and_explains_the_exam(tmp_path: Path) -> None:
    lines = section.render_synthetic_section(
        results_file(tmp_path, pair("m1", "none", "full", "full", "full", "clean")), ORDER
    )

    assert lines[0] == "## Synthetic Patch Exam"
    assert "smoke test" in lines[2]
    assert lines[-1] == ""
