"""Data loading and grouping helpers for cross-model evaluation matrices.

This module contains functions for loading, grouping, and computing metrics
for cross-model evaluation results. It extracts the data-processing logic
from scripts/render_cross.py into a focused, testable module.
"""

from collections import defaultdict
from typing import Any

from torvalds_skill.matching import (  # noqa: E402
    finding_identity,
    match_finding_to_bug,
)
from torvalds_skill.severity import GROUND_TRUTH_SEVERITIES as SEVERITY_ORDER  # noqa: E402

# Noise threshold for DS comparisons (used in overview note and verdict)
DS_NOISE_THRESHOLD = 0.03

# Derive severity ranking from shared SEVERITY_ORDER
SEVERITY_RANKING = {name: i for i, name in enumerate(SEVERITY_ORDER)}


def _benchmark_to_diff_records(bugs: list[dict]) -> list[dict]:
    """Convert benchmark bugs into synthetic diff-records for compute_cell_metrics.

    Each bug becomes a record with id, file, bugs=[bug], expected='findings'
    so the renderer's matching logic works unchanged.
    """
    return [
        {
            "id": bug.get("id", f"SC-{i}"),
            "file": bug.get("file", "unknown"),
            "bugs": [bug],
            "expected": "findings",
        }
        for i, bug in enumerate(bugs)
    ]


def group_results_by_pairing(results: list[dict]) -> dict[tuple[str, str], list[dict]]:
    """Group results by (model, skill) pairing.

    For diagonal records (no skill field), skill defaults to model.
    For cross records, skill is explicitly set.
    For baseline records, skill is "none".
    """
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for result in results:
        model = result.get("model", "unknown")
        skill = result.get("skill", model)
        grouped[(model, skill)].append(result)
    return dict(grouped)


def latest_records(results: list[dict]) -> list[dict]:
    """Keep only the newest record per (model, skill, rep).

    Eval runners append a fresh record when a cell is redone, so the file can
    hold several generations of the same cell. Averaging them would mix eras
    (different judge models, different prompt versions); the newest record is
    the live one, matching the runner's resume semantics.
    """
    latest_index: dict[tuple[str, str, int], int] = {}
    for index, result in enumerate(results):
        key = (
            result.get("model", "unknown"),
            result.get("skill", "none"),
            int(result.get("rep", 0)),
        )
        latest_index[key] = index
    return [
        result
        for index, result in enumerate(results)
        if latest_index[
            (
                result.get("model", "unknown"),
                result.get("skill", "none"),
                int(result.get("rep", 0)),
            )
        ]
        == index
    ]


def is_baseline_record(result: dict) -> bool:
    """Check if a result record is a baseline record (skill == "none")."""
    return result.get("skill") == "none"


def separate_baseline_from_skills(
    results: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Separate baseline records (skill=="none") from skill records.

    Returns:
        (baseline_results, skill_results) - baseline records first, then skill records
    """
    baseline = [r for r in results if is_baseline_record(r)]
    skills = [r for r in results if not is_baseline_record(r)]
    return baseline, skills


def match_finding_to_diff_bug(finding: dict, diff_record: dict) -> dict | None:
    """Return the matched ground-truth bug dict for a diff record, or None.

    Bugs inherit their file from the parent diff record; the shared matcher
    enforces the ±5 line tolerance.
    """
    return match_finding_to_bug(finding, diff_record.get("bugs", []), diff_record.get("file", ""))


def compute_cell_metrics(results: list[dict], diff_records: list[dict]) -> dict[str, Any]:
    """Compute metrics for a single (model, skill) cell.

    Also captures the matched bug identifiers with their severity and category
    so the renderer can produce per-severity and per-category rankings.
    """
    empty = {
        "precision": 0.0,
        "recall": 0.0,
        "ds": 0.0,
        "refusal_rate": 0.0,
        "judge_accuracy": 0.0,
        "judge_prioritization": 0.0,
        "judge_justification": 0.0,
        "judge_actionability": 0.0,
        "judge_mean": 0.0,
        "total_results": 0,
        "total_findings": 0,
        "judge_scored": 0,
        "judge_errored": 0,
        "matches_a_bug": 0,
        "unmatched": 0,
        "duplicate_findings": 0,
        "hits": [],
        "matched_bugs": [],
        "severity_counts": {},
        "category_counts": {},
        "misses": [r["id"] for r in diff_records],
    }
    if not results or not diff_records:
        return empty

    matched_diff_ids: set[str] = set()
    matched_bugs: list[dict[str, Any]] = []
    severity_counts: dict[str, int] = defaultdict(int)
    category_counts: dict[str, int] = defaultdict(int)
    # Repetitions re-run the same diff, so the same finding recurs across reps.
    # Deduplicating keeps precision and the severity/category rankings measuring
    # distinct findings instead of how many times a diff happened to be re-run.
    seen_findings: set[tuple[Any, ...]] = set()
    # (diff_id, bug line) pairs already credited to a finding, so a second finding
    # pointing at the same bug is classified as a duplicate rather than a new hit.
    claimed_bugs: set[tuple[Any, Any]] = set()
    matches_a_bug = 0
    unmatched_findings = 0
    duplicate_findings = 0
    # Findings whose judge scores succeeded vs failed (judge_error); the sets
    # hold the same deduplicated identity keys as seen_findings.
    judge_scored_keys: set[Any] = set()
    judge_errored_keys: set[Any] = set()
    score_sums = {
        "accuracy": 0.0,
        "prioritization": 0.0,
        "justification": 0.0,
        "actionability": 0.0,
    }
    score_counts = {"accuracy": 0, "prioritization": 0, "justification": 0, "actionability": 0}
    refusal_count = 0

    for result in results:
        findings = result.get("findings", [])

        if not findings or result.get("refused", False):
            refusal_count += 1

        scores = result.get("scores", {})
        for score_key in score_sums:
            if score_key in scores and scores[score_key] is not None:
                score_sums[score_key] += scores[score_key]
                score_counts[score_key] += 1

        for finding in findings:
            for diff_record in diff_records:
                matched_bug = match_finding_to_diff_bug(finding, diff_record)
                if matched_bug is None:
                    continue
                diff_id = diff_record.get("id")
                bug_line = matched_bug.get("line")  # type: ignore[assignment]
                finding_key = finding_identity(finding, diff_id if diff_id else "")
                if finding_key in seen_findings:
                    duplicate_findings += 1
                    break
                seen_findings.add(finding_key)
                if finding.get("scores", {}).get("judge_error"):
                    judge_errored_keys.add(finding_key)
                else:
                    judge_scored_keys.add(finding_key)
                # Two findings can legitimately match the same bug (adjacent lines);
                # only the first is a hit, the rest are duplicates.
                claim = (diff_id or "", bug_line)  # type: ignore[assignment]
                if claim in claimed_bugs:
                    duplicate_findings += 1
                    break
                claimed_bugs.add(claim)
                matches_a_bug += 1
                if diff_id:
                    matched_diff_ids.add(diff_id)
                bug_entry = {
                    "diff_id": diff_id,
                    "line": matched_bug.get("line"),
                    "severity": matched_bug.get("severity", "unknown"),
                    "category": matched_bug.get("category", "unknown"),
                    "description": matched_bug.get("description", ""),
                }
                matched_bugs.append(bug_entry)
                severity_counts[bug_entry["severity"]] += 1
                category_counts[bug_entry["category"]] += 1
                break
            else:
                unmatched_key = finding_identity(finding, None)
                if unmatched_key not in seen_findings:
                    seen_findings.add(unmatched_key)
                    unmatched_findings += 1
                    if finding.get("scores", {}).get("judge_error"):
                        judge_errored_keys.add(unmatched_key)
                    else:
                        judge_scored_keys.add(unmatched_key)

    hits = sorted(matched_diff_ids)
    misses = sorted([r["id"] for r in diff_records if r.get("id") not in matched_diff_ids])

    total_findings = len(seen_findings)
    precision = len(hits) / total_findings if total_findings > 0 else 0.0
    # Plan B: recall denominator = buggy diffs only (expected == "findings")
    # Plan B: recall denominator = buggy diffs only (expected == "findings")
    buggy_count = sum(1 for r in diff_records if r.get("expected") == "findings")
    recall = len(hits) / buggy_count if buggy_count > 0 else 0.0
    ds = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    refusal_rate = refusal_count / len(results) if results else 0.0

    judge_accuracy = (
        score_sums["accuracy"] / score_counts["accuracy"] if score_counts["accuracy"] > 0 else 0.0
    )
    judge_prioritization = (
        score_sums["prioritization"] / score_counts["prioritization"]
        if score_counts["prioritization"] > 0
        else 0.0
    )
    judge_justification = (
        score_sums["justification"] / score_counts["justification"]
        if score_counts["justification"] > 0
        else 0.0
    )
    judge_actionability = (
        score_sums["actionability"] / score_counts["actionability"]
        if score_counts["actionability"] > 0
        else 0.0
    )
    judge_mean = (
        judge_accuracy + judge_prioritization + judge_justification + judge_actionability
    ) / 4.0

    return {
        "precision": precision,
        "recall": recall,
        "ds": ds,
        "refusal_rate": refusal_rate,
        "matches_a_bug": matches_a_bug,
        "unmatched": unmatched_findings,
        "duplicate_findings": duplicate_findings,
        "judge_accuracy": judge_accuracy,
        "judge_prioritization": judge_prioritization,
        "judge_justification": judge_justification,
        "judge_actionability": judge_actionability,
        "judge_mean": judge_mean,
        "total_findings": total_findings,
        "judge_scored": len(judge_scored_keys),
        "judge_errored": len(judge_errored_keys),
        "total_results": len(results),
        "reps": len({r.get("rep", 0) for r in results}),
        "hits": hits,
        "matched_bugs": matched_bugs,
        "severity_counts": dict(severity_counts),
        "category_counts": dict(category_counts),
        "misses": misses,
    }


def compute_marginal_means(
    cell_data: dict[tuple[str, str], dict[str, Any]], all_models: list[str]
) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    """Compute row means (per model) and column means (per skill).

    Args:
        cell_data: Dict mapping (model, skill) -> metrics dict
        all_models: List of all model/skill names (models and skills share the same set)

    Returns:
        (model_means, skill_means) where each maps name -> {ds, judge_mean, refusal_rate}
    """
    # Derive all unique skills from cell_data (they may differ from all_models in test fixtures)
    all_skills = sorted(set(s for (m, s) in cell_data.keys()))

    model_sums: dict[str, dict[str, float]] = {
        m: {"ds": 0.0, "judge_mean": 0.0, "refusal_rate": 0.0} for m in all_models
    }
    model_counts: dict[str, int] = {m: 0 for m in all_models}
    skill_sums: dict[str, dict[str, float]] = {
        s: {"ds": 0.0, "judge_mean": 0.0, "refusal_rate": 0.0} for s in all_skills
    }
    skill_counts: dict[str, int] = {s: 0 for s in all_skills}

    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        ds = metrics.get("ds", 0.0)
        judge = metrics.get("judge_mean", 0.0)
        refusal = metrics.get("refusal_rate", 0.0)

        model_sums[model]["ds"] += ds
        model_sums[model]["judge_mean"] += judge
        model_sums[model]["refusal_rate"] += refusal
        model_counts[model] += 1

        skill_sums[skill]["ds"] += ds
        skill_sums[skill]["judge_mean"] += judge
        skill_sums[skill]["refusal_rate"] += refusal
        skill_counts[skill] += 1

    model_means = {}
    for model in all_models:
        count = model_counts[model]
        if count > 0:
            model_means[model] = {
                "ds": model_sums[model]["ds"] / count,
                "judge_mean": model_sums[model]["judge_mean"] / count,
                "refusal_rate": model_sums[model]["refusal_rate"] / count,
            }
        else:
            model_means[model] = {"ds": 0.0, "judge_mean": 0.0, "refusal_rate": 0.0}

    skill_means = {}
    for skill in all_skills:
        count = skill_counts[skill]
        if count > 0:
            skill_means[skill] = {
                "ds": skill_sums[skill]["ds"] / count,
                "judge_mean": skill_sums[skill]["judge_mean"] / count,
                "refusal_rate": skill_sums[skill]["refusal_rate"] / count,
            }
        else:
            skill_means[skill] = {"ds": 0.0, "judge_mean": 0.0, "refusal_rate": 0.0}

    # Add missing models/skills with zero values
    for model in all_models:
        if model not in model_means:
            model_means[model] = {"ds": 0.0, "judge_mean": 0.0, "refusal_rate": 0.0}
    for skill in all_models:
        if skill not in skill_means:
            skill_means[skill] = {"ds": 0.0, "judge_mean": 0.0, "refusal_rate": 0.0}

    return model_means, skill_means


def rank_by_verdict(means: dict[str, dict[str, float]]) -> list[tuple[str, float, float, float]]:
    """Rank items by Detection Score (desc), tiebreak by judge mean (desc), then refusal (asc)."""
    items = [
        (name, data["ds"], data["judge_mean"], data["refusal_rate"]) for name, data in means.items()
    ]
    items.sort(key=lambda x: (-x[1], -x[2], x[3]))
    return items


def collect_unmatched_findings(
    all_results: list[dict], diff_records: list[dict]
) -> tuple[list[dict], dict[tuple[str, str], int]]:
    """Collect findings that match NO ground-truth bug.

    Matches findings against diff_records directly (same logic as compute_cell_metrics),
    NOT via diff_id lookup. This ensures the unmatched count equals the pairing table's
    unmatched value. Baseline records (skill=="none") are excluded so the list lines
    up 1:1 with the "Bugs Found per Pairing" table.
    """
    unmatched: list[dict] = []
    counts: dict[tuple[str, str], int] = defaultdict(int)

    for result in all_results:
        # Skip baseline records to match the pairing table
        if is_baseline_record(result):
            continue

        model = result.get("model", "unknown")
        skill = result.get("skill", model)
        findings = result.get("findings", [])

        for finding in findings:
            # Match against all diff_records (same logic as compute_cell_metrics)
            matched: dict | None = None
            for diff_record in diff_records:
                matched = match_finding_to_diff_bug(finding, diff_record)
                if matched is not None:
                    break

            if matched is None:
                file_path = finding.get("file", "unknown")
                line = finding.get("line")
                severity = finding.get("severity", "unknown")
                issue = (finding.get("issue") or "")[:100]
                if not issue.strip() or issue.strip() == "no issue described":
                    continue
                unmatched.append(
                    {
                        "diff_id": result.get("diff_id", "unknown"),
                        "model": model,
                        "skill": skill,
                        "file": file_path,
                        "line": line,
                        "severity": severity,
                        "issue": issue,
                    }
                )
                counts[(model, skill)] += 1

    return unmatched, dict(counts)


def collect_cross_only_discoveries(
    all_results: list[dict], diff_records: list[dict]
) -> tuple[dict[str, list[dict]], dict[str, int]]:
    """Find bugs matched only when cross-applying skills (not by native pair)."""
    diff_lookup = {d["id"]: d for d in diff_records}
    matched_bugs_by_cell: dict[tuple[str, str, str], set[str]] = defaultdict(set)

    for result in all_results:
        diff_id = result.get("diff_id", "unknown")
        model = result.get("model", "unknown")
        skill = result.get("skill", model)
        findings = result.get("findings", [])

        diff_record = diff_lookup.get(diff_id, {})
        bugs = diff_record.get("bugs", [])

        for finding in findings:
            matched = match_finding_to_bug(finding, bugs, diff_record.get("file", ""))
            if matched:
                bug_desc = matched.get("description", "unknown")
                matched_bugs_by_cell[(diff_id, model, skill)].add(bug_desc)

    discoveries_by_diff: dict[str, list[dict]] = defaultdict(list)
    counts_by_skill: dict[str, int] = defaultdict(int)

    all_bug_matches: dict[str, set[str]] = defaultdict(set)
    for (diff_id, _model, _skill), bugs in matched_bugs_by_cell.items():
        all_bug_matches[diff_id].update(bugs)

    for diff_id, _all_bugs in all_bug_matches.items():
        native_matched: set[str] = set()
        for (d, model, skill), bugs in matched_bugs_by_cell.items():
            if d == diff_id and model == skill:
                native_matched.update(bugs)

        for (d, model, skill), bugs in matched_bugs_by_cell.items():
            if d != diff_id:
                continue
            if model == skill:
                continue
            cross_only_bugs = bugs - native_matched
            for bug_desc in cross_only_bugs:
                discoveries_by_diff[diff_id].append(
                    {
                        "bug_desc": bug_desc[:80],
                        "found_by_model": model,
                        "found_by_skill": skill,
                    }
                )
                counts_by_skill[skill] += 1

    return dict(discoveries_by_diff), dict(counts_by_skill)


def metrics_total(cell_data: dict, key: tuple[str, str]) -> int:
    """Total distinct findings for a cell, or 0 when the cell is missing."""
    cell = cell_data.get(key, {})  # type: ignore[return-value]
    return cell.get("total_findings", 0) if cell else 0
