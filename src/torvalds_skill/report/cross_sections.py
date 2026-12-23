"""Section renderers for the cross-model evaluation matrix report.

Each function renders one report section and returns its markdown lines.
``render_markdown`` in ``cross_render`` calls them in a fixed order, so
the assembled report stays byte-stable. The shared matrix-wide statistics
live in ``MatrixStats``, computed once by ``compute_matrix_stats``.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from torvalds_skill.provenance import EvalProvenance
from torvalds_skill.provenance import banner as provenance_banner
from torvalds_skill.report.cross_data import DS_NOISE_THRESHOLD


def times(count: int, singular: str, plural_form: str | None = None) -> str:
    return singular if count == 1 else (plural_form or singular + "s")


def findings_breakdown(bugs: int, reported: int, dups: int, wrong: int) -> str:
    """Spell out what a cell's findings turned into, so no glossary lookup is needed."""
    parts = [f"{bugs} matched a real bug"]
    if dups:
        parts.append(f"{dups} {times(dups, 'was', 'were')} a duplicate")
    if wrong:
        parts.append(f"{wrong} matched nothing")
    return f"{reported} findings: " + ", ".join(parts)


def cell_stats(
    cell_data: dict[tuple[str, str], dict[str, Any]], model: str, skill: str
) -> tuple[int, int, int, int, float, float]:
    """Return (bugs found, findings, duplicates, false alarms, DS, judge) for one cell."""
    metrics = cell_data.get((model, skill), {})
    return (
        metrics.get("matches_a_bug", 0),
        metrics.get("total_findings", 0),
        metrics.get("duplicate_findings", 0),
        metrics.get("unmatched", 0),
        metrics.get("ds", 0.0),
        metrics.get("judge_mean", 0.0),
    )


@dataclass(frozen=True)
class MatrixStats:
    """Precomputed matrix-wide statistics shared by the report sections."""

    buggy_count: int
    clean_count: int
    refuse_count: int
    total_bugs_ground_truth: int
    max_reps: int
    best_pair: tuple[str, str, int] | None
    best_ds_pair: tuple[str, str, float] | None
    best_judge_pair: tuple[str, str, float] | None
    model_bug_counts: dict[str, set[str]]
    skill_bug_counts: dict[str, set[str]]
    best_skill_per_model: dict[str, list[tuple[str, float]]]
    model_exclusive: dict[str, set[str]]
    skill_exclusive: dict[str, set[str]]
    model_rarity: dict[str, float]
    skill_rarity: dict[str, float]
    bug_finders: dict[str, list[str]]
    num_models: int
    full_consensus_count: int
    sole_count: int
    missed_count: int
    skill_impact_data: list[tuple[str, float | None, float | None]]
    best_models_list: list[str]
    best_skills_list: list[str]
    best_model_bugs: int
    best_skill_bugs: int


def compute_matrix_stats(
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    diff_records: list[dict[str, Any]],
) -> MatrixStats:
    """Compute every matrix-wide statistic the report sections share."""
    # Dataset composition counts (also used by the glossary)
    buggy_count = sum(1 for r in diff_records if r.get("expected") == "findings")
    clean_count = sum(1 for r in diff_records if r.get("expected") == "no-findings")
    refuse_count = sum(1 for r in diff_records if r.get("expected") == "refuse-to-conclude")

    max_reps = max((cell.get("reps", 1) for cell in cell_data.values()), default=1)

    # Plain-language verdict inputs (computed up-front from the whole matrix)
    total_bugs_ground_truth = buggy_count  # Plan B: buggy diffs only
    best_pair: tuple[str, str, int] | None = None
    best_ds_pair: tuple[str, str, float] | None = None
    best_judge_pair: tuple[str, str, float] | None = None
    model_bug_counts: dict[str, set[str]] = defaultdict(set)
    skill_bug_counts: dict[str, set[str]] = defaultdict(set)
    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        hits = metrics.get("hits", [])
        model_bug_counts[model].update(hits)
        skill_bug_counts[skill].update(hits)
        tp = len(hits)
        if best_pair is None or tp > best_pair[2]:
            best_pair = (model, skill, tp)
        ds = metrics.get("ds", 0.0)
        if best_ds_pair is None or ds > best_ds_pair[2]:
            best_ds_pair = (model, skill, ds)
        jm = metrics.get("judge_mean", 0.0)
        if best_judge_pair is None or jm > best_judge_pair[2]:
            best_judge_pair = (model, skill, jm)

    # Best skill per model: highest-DS skill for each model (native or cross) - TIE-AWARE
    best_skill_per_model: dict[str, list[tuple[str, float]]] = {}
    for model in all_models:
        best_ds: float = -1.0
        tied_skills: list[str] = []
        for skill in all_models:
            cell = cell_data.get((model, skill))
            if not cell or cell.get("total_results", 0) == 0:
                continue
            ds = cell.get("ds", 0.0)
            if ds > best_ds:
                best_ds = ds
                tied_skills = [skill]
            elif ds == best_ds:
                tied_skills.append(skill)
        if tied_skills:
            best_skill_per_model[model] = [(s, best_ds) for s in tied_skills]

    # Exclusive bug counts: bugs found by this skill/model and no other
    model_exclusive: dict[str, set[str]] = {}
    for m, bugs in model_bug_counts.items():
        others = set().union(*(b for m2, b in model_bug_counts.items() if m2 != m))
        model_exclusive[m] = bugs - others

    skill_exclusive: dict[str, set[str]] = {}
    for s, bugs in skill_bug_counts.items():
        others = set().union(*(b for s2, b in skill_bug_counts.items() if s2 != s))
        skill_exclusive[s] = bugs - others

    # Rarity-weighted score: sum of 1/(finder count) for each bug found.
    # Bugs found by fewer models are worth more, rewarding rare discoveries.
    # Normalized by total ground-truth bugs to keep range 0–1.
    bug_finder_count: dict[str, int] = defaultdict(int)
    for bugs in model_bug_counts.values():
        for bug in bugs:
            bug_finder_count[bug] += 1
    model_rarity: dict[str, float] = {}
    for m, bugs in model_bug_counts.items():
        score = sum(1.0 / bug_finder_count[b] for b in bugs if bug_finder_count[b] > 0)
        model_rarity[m] = score / total_bugs_ground_truth if total_bugs_ground_truth > 0 else 0.0
    skill_rarity: dict[str, float] = {}
    for s, bugs in skill_bug_counts.items():
        score = sum(1.0 / bug_finder_count[b] for b in bugs if bug_finder_count[b] > 0)
        skill_rarity[s] = score / total_bugs_ground_truth if total_bugs_ground_truth > 0 else 0.0

    # Consensus summary for verdict
    bug_finders: dict[str, list[str]] = {}
    for model, bugs in model_bug_counts.items():
        for bug in bugs:
            bug_finders.setdefault(bug, []).append(model)
    num_models = len(all_models)
    full_consensus_count = sum(1 for models in bug_finders.values() if len(models) == num_models)
    sole_count = sum(1 for models in bug_finders.values() if len(models) == 1)
    missed_count = total_bugs_ground_truth - len(bug_finders)

    # Native pairing advantage summary for verdict. Structured, so the verdict can
    # summarise the pattern once instead of repeating one line per model.
    skill_impact_data: list[tuple[str, float | None, float | None]] = []
    for model in all_models:
        native = cell_data.get((model, model))
        native_ds = native.get("ds", 0.0) if native and native.get("total_results", 0) > 0 else None
        cross_dss = []
        for skill in all_models:
            if skill == model:
                continue
            cell = cell_data.get((model, skill))
            if cell and cell.get("total_results", 0) > 0:
                cross_dss.append(cell.get("ds", 0.0))
        cross_mean = sum(cross_dss) / len(cross_dss) if cross_dss else None
        if native_ds is None and cross_mean is None:
            continue
        skill_impact_data.append((model, native_ds, cross_mean))

    # Tie-aware: collect all models/skills tied at max bug count
    best_model_bugs = -1
    best_models_list: list[str] = []
    best_skill_bugs = -1
    best_skills_list: list[str] = []
    if best_pair:
        for model, bugs in model_bug_counts.items():
            if len(bugs) > best_model_bugs:
                best_model_bugs = len(bugs)
                best_models_list = [model]
            elif len(bugs) == best_model_bugs:
                best_models_list.append(model)

        for skill, bugs in skill_bug_counts.items():
            if len(bugs) > best_skill_bugs:
                best_skill_bugs = len(bugs)
                best_skills_list = [skill]
            elif len(bugs) == best_skill_bugs:
                best_skills_list.append(skill)

    return MatrixStats(
        buggy_count=buggy_count,
        clean_count=clean_count,
        refuse_count=refuse_count,
        total_bugs_ground_truth=total_bugs_ground_truth,
        max_reps=max_reps,
        best_pair=best_pair,
        best_ds_pair=best_ds_pair,
        best_judge_pair=best_judge_pair,
        model_bug_counts=model_bug_counts,
        skill_bug_counts=skill_bug_counts,
        best_skill_per_model=best_skill_per_model,
        model_exclusive=model_exclusive,
        skill_exclusive=skill_exclusive,
        model_rarity=model_rarity,
        skill_rarity=skill_rarity,
        bug_finders=bug_finders,
        num_models=num_models,
        full_consensus_count=full_consensus_count,
        sole_count=sole_count,
        missed_count=missed_count,
        skill_impact_data=skill_impact_data,
        best_models_list=best_models_list,
        best_skills_list=best_skills_list,
        best_model_bugs=best_model_bugs,
        best_skill_bugs=best_skill_bugs,
    )


def render_header_about(
    stats: MatrixStats,
    codebase_mode: bool,
    diff_records: list[dict[str, Any]],
    eval_provenance: EvalProvenance,
) -> list[str]:
    """Render the report header and the About-this-report section."""
    lines: list[str] = []

    # Header: each fact stated exactly once
    lines.append("# Cross-Model Evaluation Matrix\n")
    if codebase_mode:
        lines.append(
            f"Source: full SmallChat review ([data/eval/eval_results_codebase.jsonl](data/eval/eval_results_codebase.jsonl)) scored against "
            f"{len(diff_records)} ground-truth bugs from [benchmark.jsonl](data/eval/benchmark.jsonl).\n"
        )
    else:
        lines.append(
            "Diagonal data from `data/eval/eval_results.jsonl`, cross-data from `data/eval/eval_results_cross.jsonl`.\n"
        )
        lines.append(
            f"Dataset: {len(diff_records)} diff scenarios = {stats.buggy_count} buggy, {stats.clean_count} clean "
            f"(no findings expected), {stats.refuse_count} refuse-to-conclude (correct answer is uncertainty).\n"
        )
    lines.append(
        "Judge: GLM5.3, a fixed external model applied at generation time (`--judge-model`). "
        "It also reviews here, so judge scores may carry self-preference.\n"
    )
    lines.append(provenance_banner(eval_provenance) + "\n")

    # About this report
    lines.append("## About this report\n")
    if codebase_mode:
        lines.append(
            "This report answers: **which model+skill combination detects bugs best?** "
            "It is a cross-model evaluation on the real SmallChat codebase "
            "(43 ground-truth bugs).\n"
        )
    else:
        lines.append(
            "This report answers: **which model+skill combination detects bugs best?** "
            "It is a cross-model evaluation on 45 synthetic diffs.\n"
        )
    lines.append(
        "Three roles are at play:\n\n"
        "1. **Reviewer model** — the model that reads the code and produces findings. "
        "It determines *which* bugs are found and drives the true-positive count.\n"
        "2. **Skill** — the prompt/skill applied to the reviewer. It influences precision "
        "(false-positive rate) but rarely changes which bugs are detected.\n"
        "3. **Judge model** — scores the *quality* of each review on four axes "
        "(accuracy, prioritization, justification, actionability). The judge does **not** "
        "affect the Detection Score, true positives, recall, or precision. "
        "It can be disabled with `--no-judge`.\n\n"
        "A pairing is written `A × B`: reviewer model `A` reads the code using the skill "
        "written by `B`. `A × A` is the native pairing. "
        "For baseline-vs-skill analysis (does the skill help or hurt each model?), see "
        "[report/comparison.md](report/comparison.md).\n"
    )
    lines.append(
        "The report ends with a Synthetic Patch Exam section, described in "
        "[docs/pipeline.md](docs/pipeline.md).\n"
    )
    return lines


def render_verdict(
    stats: MatrixStats,
    cell_data: dict[tuple[str, str], dict[str, Any]],
    codebase_mode: bool,
) -> list[str]:
    """Render the plain-language verdict section (skipped when no cell has data)."""
    best_pair = stats.best_pair
    if best_pair is None:
        return []
    total_bugs_ground_truth = stats.total_bugs_ground_truth

    verdict: list[str] = ["## Verdict", ""]
    verdict.append(
        "A **pairing** is one reviewer model plus one skill, written `A × B`: reviewer `A` "
        "reads the code using the skill written by `B`. `A × A` is the **native** pairing, "
        "where a model uses its own skill."
    )
    best_tp, best_reported, best_dups, best_fp, _, _ = cell_stats(
        cell_data, best_pair[0], best_pair[1]
    )

    verdict += ["", "**Most bugs found**", ""]
    verdict.append(
        f"- `{best_pair[0]}` × `{best_pair[1]}` — **{best_tp} of "
        f"{total_bugs_ground_truth}** real bugs. {findings_breakdown(best_tp, best_reported, best_dups, best_fp).capitalize()}."
    )

    verdict += ["", "**Cleanest review (Detection Score)**", ""]
    verdict.append(
        "Detection Score weighs bugs found against findings that were not bugs, so a "
        "review that buries real bugs in noise scores lower than its bug count suggests."
    )
    verdict.append("")
    if stats.best_ds_pair:
        ds_tp, ds_reported, ds_dups, ds_fp, ds_val, _ = cell_stats(
            cell_data, stats.best_ds_pair[0], stats.best_ds_pair[1]
        )
        native = " *(native)*" if stats.best_ds_pair[0] == stats.best_ds_pair[1] else ""
        verdict.append(
            f"- Highest: `{stats.best_ds_pair[0]}` × `{stats.best_ds_pair[1]}`{native} — "
            f"{ds_val:.2f}, from {findings_breakdown(ds_tp, ds_reported, ds_dups, ds_fp)}."
        )
        if stats.best_ds_pair[:2] != best_pair[:2]:
            penalty = (
                "those extra findings are mostly not bugs"
                if best_fp * 2 > best_reported
                else "it pays for the extra bugs with more wrong findings"
            )
            verdict.append(
                f"- The bug-count leader lands lower ({findings_breakdown(best_tp, best_reported, best_dups, best_fp)}) "
                f"because {penalty}."
            )

    verdict += ["", "**Best-written review (judge score)**", ""]
    verdict.append(
        "A separate judge model (GLM5.3) rates the write-up for clarity, prioritisation, "
        "justification and actionability. It never checks whether a finding is a real bug, "
        "so a well-argued review of nothing scores well."
    )
    verdict.append("")
    if stats.best_judge_pair:
        judge_tp, _, _, _, _, judge_val = cell_stats(
            cell_data, stats.best_judge_pair[0], stats.best_judge_pair[1]
        )
        native = " *(native)*" if stats.best_judge_pair[0] == stats.best_judge_pair[1] else ""
        verdict.append(
            f"- Highest: `{stats.best_judge_pair[0]}` × `{stats.best_judge_pair[1]}`{native} — "
            f"{judge_val:.1f}/2, while finding {judge_tp} of "
            f"{total_bugs_ground_truth} real bugs."
        )

    pair_crit: dict[tuple[str, str], int] = {}
    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        pair_crit[(model, skill)] = metrics.get("severity_counts", {}).get("reject", 0)
    best_crit_val = max(pair_crit.values()) if pair_crit else 0
    best_crit_pairs = [p for p, v in pair_crit.items() if v == best_crit_val]
    if best_crit_val > 0:
        verdict += ["", "**Most serious bugs**", ""]
        verdict.append(
            "Serious bugs are the ones marked `reject`-severity: a reviewer would block a "
            "merge over them."
        )
        verdict.append("")
        by_model: dict[str, list[str]] = defaultdict(list)
        for model, skill in best_crit_pairs:
            by_model[model].append(skill)
        groups = "; ".join(
            f"`{m}` × {{{', '.join(f'`{s}`' for s in skills)}}}" for m, skills in by_model.items()
        )
        verdict.append(
            f"- Tied at **{best_crit_val}** {times(best_crit_val, 'bug')} across "
            f"{len(best_crit_pairs)} {times(len(best_crit_pairs), 'pairing')} — {groups}."
        )

    verdict += ["", "**Across the whole matrix**", ""]
    if stats.best_models_list:
        model_str = ", ".join(f"`{m}`" for m in stats.best_models_list)
        coverage_pct = (
            stats.best_model_bugs / total_bugs_ground_truth * 100
            if total_bugs_ground_truth > 0
            else 0
        )
        verdict.append(
            f"- Best reviewer, counting every bug it found with any of its skills: "
            f"{model_str} — **{stats.best_model_bugs} of {total_bugs_ground_truth}** "
            f"({coverage_pct:.0f}%). This rewards breadth, so a noisy reviewer can win here."
        )
    if stats.best_skills_list:
        skill_str = ", ".join(f"`{s}`" for s in stats.best_skills_list)
        coverage_pct = (
            stats.best_skill_bugs / total_bugs_ground_truth * 100
            if total_bugs_ground_truth > 0
            else 0
        )
        verdict.append(
            f"- Best skill, counting every bug any reviewer found while using it: "
            f"{skill_str} — **{stats.best_skill_bugs} of {total_bugs_ground_truth}** "
            f"({coverage_pct:.0f}%)."
        )
    verdict.append(
        f"- Consensus over {stats.num_models} models: {stats.full_consensus_count} "
        f"{times(stats.full_consensus_count, 'bug')} found by all of them (easy to spot), "
        f"{stats.sole_count} by exactly one (contestable), {stats.missed_count} by none."
    )

    verdict += ["", "**Native skill or a borrowed one**", ""]
    verdict.append(
        "Delta = the model's own skill minus the average of its three borrowed skills. "
        "Negative means borrowing another model's skill scored better."
    )
    verdict.append("")
    comparable = [
        (m, n, c) for m, n, c in stats.skill_impact_data if n is not None and c is not None
    ]
    cross_better = [t for t in comparable if t[1] - t[2] < -0.01]
    native_better = [t for t in comparable if t[1] - t[2] > 0.01]
    if comparable and len(cross_better) == len(comparable) and not native_better:
        widest = max(cross_better, key=lambda t: t[2] - t[1])
        verdict.append(
            f"- Borrowed skills beat the native one for all {len(comparable)} models. "
            f"Widest gap: `{widest[0]}` — own skill {widest[1]:.2f} vs borrowed "
            f"{widest[2]:.2f}."
        )
    elif comparable and len(native_better) == len(comparable) and not cross_better:
        verdict.append(
            f"- The model's own skill beats every borrowed one, for all {len(comparable)} models."
        )
    elif comparable:
        verdict.append(
            f"- Own skill wins for {len(native_better)} of {len(comparable)} models, "
            f"a borrowed skill for {len(cross_better)}."
        )

    native_best = sum(
        1
        for model, skill_list in stats.best_skill_per_model.items()
        if any(s == model for s, _ in skill_list)
    )
    cross_best = len(stats.best_skill_per_model) - native_best
    verdict.append(
        f"- Best skill per model: {native_best} of {len(stats.best_skill_per_model)} "
        f"{times(len(stats.best_skill_per_model), 'model')} do best with their own skill, "
        f"{cross_best} with a borrowed one."
    )

    granularity = (
        f"{total_bugs_ground_truth} bugs is a small sample: one extra bug moves Detection "
        f"Score by about {1 / total_bugs_ground_truth:.2f}, so gaps under ~0.05 are ties."
        if total_bugs_ground_truth > 0
        else "Ground-truth bug list is empty, so every score here is zero."
    )
    same_data = (
        "Both reports use the same codebase."
        if codebase_mode
        else "The two reports use different datasets, so do not compare numbers across them."
    )
    verdict += ["", f"**How much to trust this:** {granularity}"]
    verdict += [
        "",
        f"Baseline-vs-skill (does a skill help or hurt a model at all?) is in "
        f"[report/comparison.md](report/comparison.md). {same_data}",
    ]
    return ["\n".join(verdict) + "\n"]


def render_overview_matrix(
    stats: MatrixStats,
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    baseline_cell_data: dict[str, dict[str, Any]] | None,
    has_baseline: bool,
    codebase_mode: bool,
) -> list[str]:
    """Render the Overview Matrix (Detection Score per pairing)."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Overview Matrix\n")
    lines.append(
        "Rows = skill applied to the reviewer; columns = reviewer model. Each cell shows Detection "
        "Score (DS). `*(native)*` marks diagonal pairings (model == skill). The highest DS in the "
        "matrix is shown in **bold** with a ★.\n"
    )
    run_note = (
        f"{stats.max_reps} run{'s' if stats.max_reps != 1 else ''} per cell"
        if stats.max_reps > 1
        else "1 run per cell"
    )
    if codebase_mode:
        lines.append(
            f"**Note**: n={stats.buggy_count} ground-truth bugs, {run_note}; intra-skill Detection Score "
            f"differences of ~{DS_NOISE_THRESHOLD} are not significant.\n"
        )
    else:
        lines.append(
            f"**Note**: n=45 scenarios (25 buggy), {run_note}; intra-skill Detection Score "
            f"differences of ~{DS_NOISE_THRESHOLD} are not significant.\n"
        )

    # Best DS across all cells — highlighted with ★ in the Overview Matrix
    best_ds_value = -1.0
    for (_model, _skill), cell in cell_data.items():
        if cell.get("total_results", 0) == 0:
            continue
        ds = cell.get("ds", 0.0)
        if ds > best_ds_value:
            best_ds_value = ds

    header = "| Skill \\\\ Model |"
    for model in all_models:
        header += f" {model} |"
    lines.append(header)

    separator = "|" + "---|" * (len(all_models) + 1)
    lines.append(separator)

    for skill in all_models:
        row = f"| **{skill}** |"
        for model in all_models:
            metrics = cell_data.get((model, skill))
            if metrics and metrics["total_results"] > 0:
                ds = metrics.get("ds", 0.0)
                ds_str = f"DS={ds:.2f}"
                native_marker = " *(native)*" if model == skill else ""
                is_best = best_ds_value >= 0 and abs(ds - best_ds_value) < 1e-9
                cell_text = f"{ds_str}{native_marker}"
                if is_best:
                    cell_text = f"**{cell_text} ★**"
                row += f" {cell_text} |"
            else:
                row += " — |"
        lines.append(row)

    # Baseline row (No skill)
    if has_baseline and baseline_cell_data:
        row = "| **No skill (baseline)** |"
        for model in all_models:
            metrics = baseline_cell_data.get(model)
            if metrics and metrics["total_results"] > 0:
                ds_str = f"DS={metrics.get('ds', 0):.2f}"
                row += f" {ds_str} |"
            else:
                row += " — |"
        lines.append(row)

    lines.append("\n")
    return lines


def render_judge_matrix(
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    baseline_cell_data: dict[str, dict[str, Any]] | None,
    has_baseline: bool,
) -> list[str]:
    """Render the Judge Score Matrix (J, 0-2 scale)."""
    lines: list[str] = []
    lines.append("### Judge Score Matrix (J, 0-2 scale)\n")
    lines.append(
        "Rows = skill applied, columns = reviewer model. Judge scores only (J, 0–2 scale). "
        "The highest J in the matrix is shown in **bold** with a ★. "
        "Note: J does not affect DS. `(n/m)` = findings scored by the judge / findings "
        "reported for that pairing; a low n/m means judge calls failed and those "
        "findings count as 0 in J.\n"
    )

    # Best J across all cells
    best_j_value = -1.0
    for (_model, _skill), cell in cell_data.items():
        if cell.get("total_results", 0) == 0:
            continue
        j = cell.get("judge_mean", 0.0)
        if j > best_j_value:
            best_j_value = j

    header = "| Skill \\\\ Model |"
    for model in all_models:
        header += f" {model} |"
    lines.append(header)

    separator = "|" + "---|" * (len(all_models) + 1)
    lines.append(separator)

    for skill in all_models:
        row = f"| **{skill}** |"
        for model in all_models:
            metrics = cell_data.get((model, skill))
            if metrics and metrics["total_results"] > 0:
                j = metrics.get("judge_mean", 0.0)
                scored = metrics.get("judge_scored", 0)
                errored = metrics.get("judge_errored", 0)
                total = scored + errored
                coverage = f" ({scored}/{total})" if total > 0 else ""
                j_str = f"J={j:.1f}/2{coverage}"
                native_marker = " *(native)*" if model == skill else ""
                is_best = best_j_value >= 0 and abs(j - best_j_value) < 1e-9
                cell_text = f"{j_str}{native_marker}"
                if is_best:
                    cell_text = f"**{cell_text} ★**"
                row += f" {cell_text} |"
            else:
                row += " — |"
        lines.append(row)

    # Baseline row (No skill) for Judge Score Matrix
    if has_baseline and baseline_cell_data:
        row = "| **No skill (baseline)** |"
        for model in all_models:
            metrics = baseline_cell_data.get(model)
            if metrics and metrics["total_results"] > 0:
                scored = metrics.get("judge_scored", 0)
                errored = metrics.get("judge_errored", 0)
                coverage = f" ({scored}/{scored + errored})" if scored + errored > 0 else ""
                j_str = f"J={metrics.get('judge_mean', 0):.1f}/2{coverage}"
                row += f" {j_str} |"
            else:
                row += " — |"
        lines.append(row)

    lines.append("\n")
    return lines


def render_matrix_footnotes(
    unmatched: list[dict[str, Any]] | None,
    codebase_mode: bool,
) -> list[str]:
    """Render the DS/J footnote and the unlocatable-findings note."""
    lines: list[str] = []
    lines.append(
        "*DS = Detection Score (precision-weighted recall). J = Judge Score (0–2 quality rating by GLM5.3). "
        "Cells use `reviewer × skill` notation. Bold ★ marks the best Detection Score.*\n"
    )

    if codebase_mode and unmatched:
        unlocated = sum(1 for finding in unmatched if finding.get("line") is None)
        if unlocated:
            lines.append(
                f"**Unlocatable findings**: {unlocated} finding(s) in this run cite no line number. "
                "They cannot be matched against a ground-truth bug and are counted as false "
                "positives.\n"
            )
    return lines


def render_precision_matrix(
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    baseline_cell_data: dict[str, dict[str, Any]] | None,
    has_baseline: bool,
) -> list[str]:
    """Render the Precision Matrix."""
    lines: list[str] = []
    lines.append("## Precision Matrix\n")
    lines.append(
        "Rows = skill applied, columns = reviewing model. Fraction of reported findings "
        "that matched a real bug — higher is better; low values flag noisy reviewers.\n"
    )
    lines.append("| Skill \\\\ Model | " + " | ".join(all_models) + " |")
    lines.append("|" + "---|" * (len(all_models) + 1))
    for skill in all_models:
        row = f"| {skill} |"
        for model in all_models:
            metrics = cell_data.get((model, skill))
            if metrics and metrics["total_results"] > 0 and "precision" in metrics:
                row += f" {metrics['precision']:.2f} |"
            else:
                row += " — |"
        lines.append(row)

    # Baseline row (No skill)
    if has_baseline and baseline_cell_data:
        row = "| No skill (baseline) |"
        for model in all_models:
            metrics = baseline_cell_data.get(model)
            if metrics and metrics["total_results"] > 0 and "precision" in metrics:
                row += f" {metrics['precision']:.2f} |"
            else:
                row += " — |"
        lines.append(row)
    lines.append("\n")
    return lines


def render_recall_matrix(
    stats: MatrixStats,
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    baseline_cell_data: dict[str, dict[str, Any]] | None,
    has_baseline: bool,
    codebase_mode: bool,
) -> list[str]:
    """Render the Recall Matrix."""
    lines: list[str] = []
    lines.append("## Recall Matrix\n")
    lines.append(
        "Rows = skill applied, columns = reviewing model. Matched findings per "
        + ("ground-truth bug" if codebase_mode else "buggy diff scenario")
        + f" ({stats.buggy_count} ground-truth bugs) — higher is better.\n"
    )
    lines.append("| Skill \\\\ Model | " + " | ".join(all_models) + " |")
    lines.append("|" + "---|" * (len(all_models) + 1))
    for skill in all_models:
        row = f"| {skill} |"
        for model in all_models:
            metrics = cell_data.get((model, skill))
            if metrics and metrics["total_results"] > 0 and "recall" in metrics:
                row += f" {metrics['recall']:.2f} |"
            else:
                row += " — |"
        lines.append(row)

    # Baseline row (No skill)
    if has_baseline and baseline_cell_data:
        row = "| No skill (baseline) |"
        for model in all_models:
            metrics = baseline_cell_data.get(model)
            if metrics and metrics["total_results"] > 0 and "recall" in metrics:
                row += f" {metrics['recall']:.2f} |"
            else:
                row += " — |"
        lines.append(row)
    lines.append("\n")
    return lines


def render_native_ranking(
    stats: MatrixStats,
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
) -> list[str]:
    """Render the Native Pairing Ranking (model == skill, diagonal cells only)."""
    lines: list[str] = []
    native_rows: list[tuple[str, float, int, float, float]] = []
    for model in all_models:
        metrics = cell_data.get((model, model))
        if metrics and metrics.get("total_results", 0) > 0:
            native_rows.append(
                (
                    model,
                    metrics.get("ds", 0.0),
                    len(metrics.get("hits", [])),
                    metrics.get("refusal_rate", 0.0),
                    metrics.get("judge_mean", 0.0),
                )
            )
    if native_rows:
        native_rows.sort(key=lambda x: x[1], reverse=True)
        lines.append("## Native Pairing Ranking (model == skill)\n")
        lines.append("Diagonal cells only — each model using its own skill.\n")
        lines.append("| Model | Detection Score | Bugs Found | Judge Score |")
        lines.append("|-------|-----------------|------------|-------------|")
        for model, ds, bugs, _ref, judge in native_rows:
            lines.append(
                f"| {model} | {ds:.2f} | {bugs}/{stats.total_bugs_ground_truth} | {judge:.1f}/2 |"
            )
        lines.append("")
    return lines


def render_best_pairing(
    cell_data: dict[tuple[str, str], dict[str, Any]],
) -> list[str]:
    """Render the Best Pairing by Metric section (tie-aware)."""
    lines: list[str] = []
    lines.append("## Best Pairing by Metric\n")
    lines.append("The best pairing(s) for each headline metric (ties shown).\n")

    # Best Detection Score (tie-aware)
    best_ds_val = -1.0
    best_ds_pairs: list[tuple[str, str]] = []
    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        ds = metrics.get("ds", 0.0)
        if ds > best_ds_val:
            best_ds_val = ds
            best_ds_pairs = [(model, skill)]
        elif ds == best_ds_val:
            best_ds_pairs.append((model, skill))

    # Best Judge Score (tie-aware)
    best_judge_val = -1.0
    best_judge_pairs: list[tuple[str, str]] = []
    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        jm = metrics.get("judge_mean", 0.0)
        if jm > best_judge_val:
            best_judge_val = jm
            best_judge_pairs = [(model, skill)]
        elif jm == best_judge_val:
            best_judge_pairs.append((model, skill))

    if best_ds_pairs:
        if len(best_ds_pairs) == 1:
            model, skill = best_ds_pairs[0]
            native = " *(native)*" if model == skill else ""
            lines.append(
                f"- **Best Detection Score**: {model} × {skill}{native} (DS={best_ds_val:.2f})\n"
            )
        else:
            pair_strs = [f"{m} × {s}" for m, s in best_ds_pairs]
            lines.append(
                f"- **Best Detection Score** (tie): {', '.join(pair_strs)} (DS={best_ds_val:.2f})\n"
            )
    if best_judge_pairs:
        if len(best_judge_pairs) == 1:
            model, skill = best_judge_pairs[0]
            native = " *(native)*" if model == skill else ""
            lines.append(
                f"- **Best Judge Score**: {model} × {skill}{native} (J={best_judge_val:.1f}/2)\n"
            )
        else:
            pair_strs = [f"{m} × {s}" for m, s in best_judge_pairs]
            lines.append(
                f"- **Best Judge Score** (tie): {', '.join(pair_strs)} (J={best_judge_val:.1f}/2)\n"
            )
    return lines
