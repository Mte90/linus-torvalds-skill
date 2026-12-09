"""Render the Synthetic Patch Exam section of report/cross_matrix.md.

Reads ``data/synthetic_review/results.jsonl``, written by ``synthetic_review.py``, and returns
the markdown lines that ``scripts/render_cross.py`` inserts before its Limitations section.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

Cell = tuple[str, str, str]  # (reviewer model, skill variant, case id)
NO_SKILL = "none"
CORRECT_GRADES = ("full", "clean")
ALL_GRADES = ("full", "partial", "miss", "clean", "false_positive")
MISSING = "—"
HEADING = "## Synthetic Patch Exam"
NOTICE = (
    "No synthetic exam results yet. Run `python3 scripts/run_pipeline.py --stage synthetic` "
    "(see docs/pipeline.md)."
)
INTRO = (
    "Four short Python patches, each with a stated contract, are reviewed by every model twice: "
    "with no skill and with each skill variant. Two patches carry a seeded regression, one "
    "carried a defect found during the experiment, and one is a clean control. A judge model "
    "grades every answer against the key. One answer per cell, so this is a smoke test and not "
    "a replacement for the SmallChat matrix above."
)


def load_records(path: Path) -> list[dict[str, Any]]:
    """Return the records of a results file; a missing file gives an empty list."""
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as error:
            raise ValueError(f"malformed record at {path}:{number}: {error}") from error
    return records


def latest_records(records: list[dict[str, Any]]) -> dict[Cell, dict[str, Any]]:
    """Keep the last record of each cell, in file order."""
    latest: dict[Cell, dict[str, Any]] = {}
    for record in records:
        latest[(record["model"], record["skill"], record["case"])] = record
    return latest


def cell_metrics(records: list[dict[str, Any]]) -> dict[str, int]:
    """Count outcomes over the records of one (reviewer model, skill) pair."""
    metrics = {
        "judged": 0,
        "correct": 0,
        "partial": 0,
        "miss": 0,
        "false_positive": 0,
        "unavailable": 0,
        "unjudged": 0,
        "false_positives": 0,
    }
    for record in records:
        if record.get("status") != "ok":
            metrics["unavailable"] += 1
            continue
        judge = record.get("judge") or {}
        grade = judge.get("grade")
        if grade not in ALL_GRADES:
            metrics["unjudged"] += 1
            continue
        metrics["judged"] += 1
        metrics["false_positives"] += judge.get("false_positives") or 0
        if grade in CORRECT_GRADES:
            metrics["correct"] += 1
        else:
            metrics[grade] += 1
    return metrics


def pair_scores(latest: dict[Cell, dict[str, Any]]) -> dict[tuple[str, str], dict[str, int]]:
    """Return correct count, case count and false positives for every reviewer-and-skill pair."""
    scores: dict[tuple[str, str], dict[str, int]] = {}
    for model, skill, _ in latest:
        if (model, skill) in scores:
            continue
        records = [record for cell, record in latest.items() if cell[:2] == (model, skill)]
        metrics = cell_metrics(records)
        scores[(model, skill)] = {
            "correct": metrics["correct"],
            "cases": len(records),
            "false_positives": metrics["false_positives"],
        }
    return scores


def _ordered(names: set[str], model_order: list[str]) -> list[str]:
    """Names in the cross-matrix order first, the rest sorted."""
    return [name for name in model_order if name in names] + sorted(names - set(model_order))


def _ratios(
    scores: dict[tuple[str, str], dict[str, int]], pairs: list[tuple[str, str]]
) -> list[float]:
    """Correct-over-cases for every pair that has records."""
    return [scores[pair]["correct"] / scores[pair]["cases"] for pair in pairs if pair in scores]


def _cell(score: dict[str, int] | None) -> str:
    if score is None:
        return MISSING
    return f"{score['correct']}/{score['cases']} [{score['false_positives']}]"


def _mean(ratios: list[float]) -> str:
    return f"{sum(ratios) / len(ratios):.1%}" if ratios else MISSING


def _provenance(latest: dict[Cell, dict[str, Any]]) -> str:
    judges = sorted(
        {
            record["judge"]["model"]
            for record in latest.values()
            if (record.get("judge") or {}).get("grade") in ALL_GRADES
        }
    )
    backends = sorted({str(record.get("backend")) for record in latest.values()})
    skills = sorted(
        {
            (str(record["skill"]), str(record.get("skill_sha256"))[:12])
            for record in latest.values()
            if record.get("skill_sha256")
        }
    )
    skill_text = ", ".join(f"`{skill}` at `{prefix}`" for skill, prefix in skills)
    return (
        f"Judge: {', '.join(judges) or MISSING}. Backend: {', '.join(backends) or MISSING}. "
        f"Skills: {skill_text or MISSING}. Cells: {len(latest)}."
    )


def _score_matrix(
    reviewers: list[str],
    columns: list[str],
    scores: dict[tuple[str, str], dict[str, int]],
) -> list[str]:
    lines = [
        "### Score Matrix (correct answers, false positives in brackets)",
        "",
        "| Reviewer model | " + " | ".join(columns) + " | Mean |",
        "|" + "---|" * (len(columns) + 2),
    ]
    for model in reviewers:
        cells = [_cell(scores.get((model, skill))) for skill in columns]
        # The mean summarises the skill columns only; the no-skill column is the baseline.
        ratios = _ratios(scores, [(model, skill) for skill in columns if skill != NO_SKILL])
        lines.append("| " + " | ".join([model, *cells, _mean(ratios)]) + " |")
    return lines


def _skill_means(
    reviewers: list[str], columns: list[str], scores: dict[tuple[str, str], dict[str, int]]
) -> list[str]:
    lines = ["", "### Per Skill Mean", "", "| Skill | Mean correct | Reviewers |", "|---|---|---|"]
    for skill in columns:
        ratios = _ratios(scores, [(model, skill) for model in reviewers])
        lines.append(f"| {skill} | {_mean(ratios)} | {len(ratios)} |")
    return lines


def _best_skill(
    reviewers: list[str],
    columns: list[str],
    scores: dict[tuple[str, str], dict[str, int]],
) -> list[str]:
    lines = [
        "",
        "### Best Skill per Model",
        "",
        "| Reviewer model | Best skill | Score | No-skill score | Difference |",
        "|---|---|---|---|---|",
    ]
    for model in reviewers:
        candidates = [skill for skill in columns if skill != NO_SKILL and (model, skill) in scores]
        baseline = scores.get((model, NO_SKILL))
        if not candidates:
            lines.append(f"| {model} | {MISSING} | {MISSING} | {_cell(baseline)} | {MISSING} |")
            continue
        # Columns come in matrix order, so max keeps the first skill among tied ratios.
        best = max(
            candidates,
            key=lambda skill: scores[(model, skill)]["correct"] / scores[(model, skill)]["cases"],
        )
        difference = (
            f"{scores[(model, best)]['correct'] - baseline['correct']:+d}" if baseline else MISSING
        )
        lines.append(
            f"| {model} | {best} | {_cell(scores[(model, best)])} | {_cell(baseline)} | {difference} |"
        )
    return lines


def _answers(
    latest: dict[Cell, dict[str, Any]], reviewers: list[str], columns: list[str]
) -> list[str]:
    lines = [
        "### Answers",
        "| Reviewer model | Skill | Case | Grade | False positives | Judge evidence |",
        "|---|---|---|---|---|---|",
    ]
    rank = {name: index for index, name in enumerate([*reviewers, *columns])}

    def sort_key(cell: Cell) -> tuple[int, int, str]:
        return rank[cell[0]], rank.get(cell[1], len(rank)), cell[2]

    for (model, skill, case), record in sorted(latest.items(), key=lambda item: sort_key(item[0])):
        judge = record.get("judge") or {}
        grade = judge.get("grade")
        if record.get("status") != "ok":
            grade_text, false_positives, evidence = "unavailable", MISSING, MISSING
        elif grade not in ALL_GRADES:
            grade_text, false_positives, evidence = "unjudged", MISSING, MISSING
        else:
            grade_text = grade
            false_positives = str(judge.get("false_positives") or 0)
            evidence = str(judge.get("evidence") or MISSING).replace("|", "\\|")
        lines.append(
            f"| {model} | {skill} | {case} | {grade_text} | {false_positives} | {evidence} |"
        )
    return lines


def render_synthetic_section(results_path: Path, model_order: list[str] | None = None) -> list[str]:
    """Return the Synthetic Patch Exam section, or the notice when no record exists yet."""
    order = model_order or []
    latest = latest_records(load_records(results_path))
    if not latest:
        return [HEADING, "", NOTICE, ""]
    scores = pair_scores(latest)
    reviewers = _ordered({model for model, _ in scores}, order)
    columns = _ordered({skill for _, skill in scores}, order)
    return [
        HEADING,
        "",
        INTRO,
        "",
        f"Provenance: {_provenance(latest)}",
        "",
        *_score_matrix(reviewers, columns, scores),
        *_skill_means(reviewers, columns, scores),
        *_best_skill(reviewers, columns, scores),
        "",
        *_answers(latest, reviewers, columns),
        "",
    ]
