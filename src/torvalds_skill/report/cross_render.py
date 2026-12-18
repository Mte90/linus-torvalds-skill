"""Markdown rendering entry point for cross-model evaluation matrices.

``render_markdown`` orchestrates the per-section renderers: the early
sections live in ``cross_sections``, the late sections here. The
signature is preserved for backward compatibility with callers and tests.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from torvalds_skill.mermaid_charts import grouped_bar_chart
from torvalds_skill.provenance import EvalProvenance
from torvalds_skill.provenance import limitation as provenance_limitation
from torvalds_skill.report.cross_data import SEVERITY_RANKING, metrics_total
from torvalds_skill.report.cross_sections import (
    MatrixStats,
    compute_matrix_stats,
    render_best_pairing,
    render_header_about,
    render_judge_matrix,
    render_matrix_footnotes,
    render_native_ranking,
    render_overview_matrix,
    render_precision_matrix,
    render_recall_matrix,
    render_verdict,
)
from torvalds_skill.report.markdown_toc import insert_toc
from torvalds_skill.report.synthetic_render import (
    HEADING,
    NOTICE,
)
from torvalds_skill.severity import GROUND_TRUTH_SEVERITIES as SEVERITY_ORDER


def render_marginal_analysis(
    stats: MatrixStats,
    model_ranked: list[tuple[str, float, float, float]] | None,
    skill_ranked: list[tuple[str, float, float, float]] | None,
) -> list[str]:
    """Render the Marginal Analysis section with rankings and charts."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Marginal Analysis\n")
    lines.append(
        "Row means (per reviewing model across skills) and column means (per skill across models).\n"
    )

    if model_ranked:
        best_model, best_model_ds, best_judge, _ = model_ranked[0]
        lines.append(
            f"**Best Model**: {best_model} (row-mean DS={best_model_ds:.2f}, judge={best_judge:.1f})\n"
        )

    if skill_ranked:
        best_skill, best_skill_ds, best_judge, _ = skill_ranked[0]
        lines.append(
            f"**Best Skill**: {best_skill} (column-mean DS={best_skill_ds:.2f}, judge={best_judge:.1f})\n"
        )

    lines.append("\n### Model Rankings (by row-mean Detection Score)\n")

    # Mermaid chart: row-mean DS per model as a headline above the detail table.
    if model_ranked:
        lines.append(
            grouped_bar_chart(
                "Row-mean Detection Score per model",
                "DS",
                [model for model, _ds, _judge, _refusal in model_ranked],
                [
                    (
                        "row-mean DS",
                        [round(ds, 3) for _model, ds, _judge, _refusal in model_ranked],
                    )
                ],
                y_max=1.0,
                colors=["#1f77b4"],
            )
        )
        lines.append("")

    lines.append("| Rank | Model | Detection Score | Judge Mean | Rarity Score |")
    lines.append("|------|-------|-----------------|------------|--------------|")
    for rank, (model, ds, judge, _refusal) in enumerate(model_ranked or [], 1):
        rarity = stats.model_rarity.get(model, 0.0)
        lines.append(f"| {rank} | {model} | {ds:.2f} | {judge:.1f} | {rarity:.2f} |")

    lines.append("\n### Skill Rankings (by column-mean Detection Score)\n")

    # Mermaid chart: column-mean DS per skill — the twin of the model chart.
    if skill_ranked:
        lines.append(
            grouped_bar_chart(
                "Column-mean Detection Score per skill",
                "DS",
                [skill for skill, _ds, _judge, _refusal in skill_ranked],
                [
                    (
                        "column-mean DS",
                        [round(ds, 3) for _skill, ds, _judge, _refusal in skill_ranked],
                    )
                ],
                y_max=1.0,
                colors=["#2ca02c"],
            )
        )
        lines.append("")
    lines.append("| Rank | Skill | Detection Score | Judge Mean | Rarity Score |")
    lines.append("|------|-------|-----------------|------------|--------------|")
    for rank, (skill, ds, judge, _refusal) in enumerate(skill_ranked or [], 1):
        rarity = stats.skill_rarity.get(skill, 0.0)
        lines.append(f"| {rank} | {skill} | {ds:.2f} | {judge:.1f} | {rarity:.2f} |")
    return lines


def render_bug_discovery(
    stats: MatrixStats,
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    diff_records: list[dict[str, Any]],
) -> list[str]:
    """Render the Bug Discovery Ranking section with severity and category tables."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Bug Discovery Ranking\n")
    lines.append(
        "How many ground-truth bugs each pairing, model, and skill actually found, "
        "broken down by severity and category. Raw counts — no precision penalty.\n"
    )
    total_bugs = stats.buggy_count  # Plan B: buggy diffs only
    lines.append(f"Ground-truth bugs: **{total_bugs}**\n")

    lines.append("### Bugs Found per Pairing (findings classified)\n")
    lines.append("| Model | Skill | TP | Duplicates | Unmatched | Total findings |")
    lines.append("|-------|-------|----|------------|-----------|----------------|")
    pair_tp: list[tuple[str, str, int, int, int]] = []
    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        pair_tp.append(
            (
                model,
                skill,
                len(metrics.get("hits", [])),
                metrics.get("duplicate_findings", 0),
                metrics.get("unmatched", 0),
            )
        )
    pair_tp.sort(key=lambda x: -x[2])
    for model, skill, tp, dup, cell_unmatched in pair_tp:
        native = " *(native)*" if model == skill else ""
        total_f = metrics_total(cell_data, (model, skill))
        lines.append(f"| {model} | {skill}{native} | {tp} | {dup} | {cell_unmatched} | {total_f} |")

    lines.append("\n### Bugs Found per Model and per Skill\n")
    lines.append("| Group | Name | Total Found | Coverage | Exclusive |")
    lines.append("|-------|------|-------------|----------|-----------|")
    model_hits: dict[str, set[str]] = defaultdict(set)
    for (model, _skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) > 0:
            model_hits[model].update(metrics.get("hits", []))
    # Model rows first (sorted by Total Found desc)
    for model, hits_set in sorted(model_hits.items(), key=lambda x: -len(x[1])):
        pct = len(hits_set) / total_bugs * 100 if total_bugs > 0 else 0
        excl = len(stats.model_exclusive.get(model, set()))
        lines.append(f"| Model | {model} | {len(hits_set)} | {pct:.0f}% | {excl} |")

    skill_hits: dict[str, set[str]] = defaultdict(set)
    for (_model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) > 0:
            skill_hits[skill].update(metrics.get("hits", []))
    # Skill rows second (sorted by Total Found desc)
    for skill, hits_set in sorted(skill_hits.items(), key=lambda x: -len(x[1])):
        pct = len(hits_set) / total_bugs * 100 if total_bugs > 0 else 0
        excl = len(stats.skill_exclusive.get(skill, set()))
        lines.append(f"| Skill | {skill} | {len(hits_set)} | {pct:.0f}% | {excl} |")

    # Mermaid charts: distinct ground-truth bugs found per model / per skill.
    model_bug_counts = sorted(((m, len(h)) for m, h in model_hits.items()), key=lambda x: -x[1])
    if model_bug_counts:
        lines.append("")
        lines.append(
            grouped_bar_chart(
                "Distinct ground-truth bugs found per model",
                "Bugs",
                [m for m, _c in model_bug_counts],
                [("bugs", [c for _m, c in model_bug_counts])],
                colors=["#f57c00"],
            )
        )
    skill_bug_counts = sorted(((s, len(h)) for s, h in skill_hits.items()), key=lambda x: -x[1])
    if skill_bug_counts:
        lines.append("")
        lines.append(
            grouped_bar_chart(
                "Distinct ground-truth bugs found per skill",
                "Bugs",
                [s for s, _c in skill_bug_counts],
                [("bugs", [c for _s, c in skill_bug_counts])],
                colors=["#2ca02c"],
            )
        )

    lines.append("\n### Bugs Found by Only One Model\n")
    bug_finders = stats.bug_finders
    sole_discoveries = {bug: models[0] for bug, models in bug_finders.items() if len(models) == 1}
    if sole_discoveries:
        lines.append("| Bug ID | Found Only By |")
        lines.append("|--------|---------------|")
        for bug, model in sorted(sole_discoveries.items()):
            lines.append(f"| {bug} | {model} |")
    else:
        lines.append(
            "No bugs found by only one model — every discovered bug was found by at least two models.\n"
        )

    # Severity Ranking - distinct bugs from diff_records (ground truth)
    lines.append("\n### Bugs Found by Severity (distinct from ground truth)\n")
    # Compute distinct bugs from diff_records, not sum across cells
    severity_totals: dict[str, int] = defaultdict(int)
    for diff_record in diff_records:
        for bug in diff_record.get("bugs", []):
            sev = bug.get("severity", "unknown")
            severity_totals[sev] += 1
    if severity_totals:
        lines.append("| Severity | Ground Truth |")
        lines.append("|----------|--------------|")
        ordered_sev = sorted(
            severity_totals.items(),
            key=lambda x: (
                SEVERITY_ORDER.index(x[0]) if x[0] in SEVERITY_ORDER else len(SEVERITY_ORDER),
                -x[1],
            ),
        )
        for sev, count in ordered_sev:
            lines.append(f"| {sev} | {count} |")
    else:
        lines.append("No severity data available.\n")

    lines.append("\n### Severity Breakdown per Model and per Skill\n")
    model_severity: dict[str, dict[str, int]] = {
        m: {s: 0 for s in SEVERITY_ORDER} for m in model_hits
    }
    for (model, _skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        for sev, count in metrics.get("severity_counts", {}).items():
            if sev in model_severity.get(model, {}):
                model_severity[model][sev] += count
    # Model table
    lines.append("#### Per Model (rows = reviewing model)\n")
    lines.append("| Group | Name | " + " | ".join(SEVERITY_ORDER) + " | Total |")
    lines.append("|-------|------|" + "|".join(["-------"] * len(SEVERITY_ORDER)) + "|-------|")
    for model in sorted(model_hits.keys()):
        row = f"| model | {model} |"
        total = 0
        for sev in SEVERITY_ORDER:
            count = model_severity[model][sev]
            total += count
            row += f" {count} |"
        row += f" {total} |"
        lines.append(row)

    # Skill table
    lines.append("")
    lines.append("#### Per Skill (rows = skill variant)\n")
    skill_severity: dict[str, dict[str, int]] = {
        s: {sev: 0 for sev in SEVERITY_ORDER} for s in skill_hits
    }
    for (_model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        for sev, count in metrics.get("severity_counts", {}).items():
            if sev in skill_severity.get(skill, {}):
                skill_severity[skill][sev] += count
    lines.append("| Group | Name | " + " | ".join(SEVERITY_ORDER) + " | Total |")
    lines.append("|-------|------|" + "|".join(["-------"] * len(SEVERITY_ORDER)) + "|-------|")
    for skill in sorted(skill_hits.keys()):
        row = f"| skill | {skill} |"
        total = 0
        for sev in SEVERITY_ORDER:
            count = skill_severity[skill][sev]
            total += count
            row += f" {count} |"
        row += f" {total} |"
        lines.append(row)

    lines.append("\n### Severity Breakdown per Pairing\n")
    lines.append(
        "Critical (`reject`) bug counts for each (model, skill) cell. "
        "Higher is better for critical-bug detection.\n"
    )
    pair_crit: dict[tuple[str, str], int] = {}
    pair_total: dict[tuple[str, str], int] = {}
    for (model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        sc = metrics.get("severity_counts", {})
        pair_crit[(model, skill)] = sc.get("reject", 0)
        pair_total[(model, skill)] = sum(sc.values())
    if pair_crit:
        lines.append("| Model | Skill | reject | total |")
        lines.append("|-------|-------|--------|-------|")
        ranked = sorted(
            pair_crit.items(),
            key=lambda x: (-x[1], -pair_total.get(x[0], 0)),
        )
        for (model, skill), crit in ranked:
            native = " *(native)*" if model == skill else ""
            lines.append(f"| {model}{native} | {skill} | {crit} | {pair_total[(model, skill)]} |")
    else:
        lines.append("No per-pairing severity data available.\n")

    # Category Ranking - distinct bugs from diff_records (ground truth)
    lines.append("\n### Bugs Found by Category (distinct from ground truth)\n")
    # Compute distinct bugs from diff_records, not sum across cells
    category_totals: dict[str, int] = defaultdict(int)
    for diff_record in diff_records:
        for bug in diff_record.get("bugs", []):
            cat = bug.get("category", "unknown")
            category_totals[cat] += 1
    if category_totals:
        lines.append("| Category | Ground Truth |")
        lines.append("|----------|--------------|")
        # Sort descending by count, then alphabetically for ties
        for cat, count in sorted(category_totals.items(), key=lambda x: (-x[1], x[0])):
            lines.append(f"| {cat} | {count} |")
    else:
        lines.append("No category data available.\n")

    lines.append("\n### Category Breakdown per Model and per Skill\n")
    all_categories = sorted(category_totals.keys())
    model_category: dict[str, dict[str, int]] = {
        m: {c: 0 for c in all_categories} for m in model_hits
    }
    for (model, _skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        for cat, count in metrics.get("category_counts", {}).items():
            if cat in model_category.get(model, {}):
                model_category[model][cat] += count
    # Model table
    lines.append("#### Per Model (rows = reviewing model)\n")
    lines.append("| Group | Name | " + " | ".join(all_categories) + " | Total |")
    lines.append("|-------|------|" + "|".join(["-------"] * len(all_categories)) + "|-------|")
    for model in sorted(model_hits.keys()):
        row = f"| model | {model} |"
        total = 0
        for cat in all_categories:
            count = model_category[model][cat]
            total += count
            row += f" {count} |"
        row += f" {total} |"
        lines.append(row)

    # Skill table
    lines.append("")
    lines.append("#### Per Skill (rows = skill variant)\n")
    skill_category: dict[str, dict[str, int]] = {
        s: {c: 0 for c in all_categories} for s in skill_hits
    }
    for (_model, skill), metrics in cell_data.items():
        if metrics.get("total_results", 0) == 0:
            continue
        for cat, count in metrics.get("category_counts", {}).items():
            if cat in skill_category.get(skill, {}):
                skill_category[skill][cat] += count
    lines.append("| Group | Name | " + " | ".join(all_categories) + " | Total |")
    lines.append("|-------|------|" + "|".join(["-------"] * len(all_categories)) + "|-------|")
    for skill in sorted(skill_hits.keys()):
        row = f"| skill | {skill} |"
        total = 0
        for cat in all_categories:
            count = skill_category[skill][cat]
            total += count
            row += f" {count} |"
        row += f" {total} |"
        lines.append(row)
    return lines


def render_new_bug_candidates(
    unmatched: list[dict[str, Any]] | None,
    unmatched_counts: dict[tuple[str, str], int] | None,
) -> list[str]:
    """Render the New Bug Candidates section (findings matching no ground-truth bug)."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## New Bug Candidates\n")
    lines.append(
        "Findings that match NO ground-truth bug — candidates for ground-truth expansion (require human triage).\n"
    )

    if unmatched:
        assert unmatched_counts is not None, "unmatched findings require unmatched_counts"
        # One row per source location: the same finding shows up in many cells and
        # sometimes with two different severities, which repeats the line needlessly.
        grouped_unmatched: dict[str, dict[str, Any]] = {}
        for u in unmatched:
            issue = (u["issue"] or "").strip()
            if (
                not issue
                or issue.lower() == "no issue described"
                or re.match(r"^no .*issues? found", issue, re.IGNORECASE)
            ):
                continue
            loc = f"{u['file']}:{u['line']}" if u["line"] else u["file"]
            rank = SEVERITY_RANKING.get(u["severity"], 99)
            entry = grouped_unmatched.get(loc)
            if entry is None:
                grouped_unmatched[loc] = {
                    "severity": u["severity"],
                    "rank": rank,
                    "issue": issue[:100],
                    "count": 1,
                }
                continue
            entry["count"] = int(entry["count"]) + 1
            if rank < int(entry["rank"]):
                entry["rank"] = rank
                entry["severity"] = u["severity"]
                entry["issue"] = issue[:100]

        # Sort by cell count descending, then severity, then location
        sorted_locs = sorted(
            grouped_unmatched,
            key=lambda loc: (
                -int(grouped_unmatched[loc]["count"]),
                int(grouped_unmatched[loc]["rank"]),
                loc,
            ),
        )

        lines.append("| File:Line | Severity | Issue | Reported by |")
        lines.append("|-----------|----------|-------|-------------|")
        for loc in sorted_locs:
            entry = grouped_unmatched[loc]
            lines.append(
                f"| {loc} | {entry['severity']} | {entry['issue']} | "
                f"{int(entry['count'])} cell(s) |"
            )

        lines.append("\n### Unmatched Count by Pairing\n")
        for (model, skill), count in sorted(unmatched_counts.items(), key=lambda x: -x[1]):
            lines.append(f"- {model}×{skill}: {count} unmatched")
        lines.append(
            "\n*Note: High unmatched rates may indicate hallucinated findings rather than new bugs.*\n"
        )
    else:
        lines.append("No unmatched findings.\n")
    return lines


def render_cross_only(
    cross_only: dict[str, list[dict[str, Any]]] | None,
    cross_only_counts: dict[str, int] | None,
) -> list[str]:
    """Render the Cross-Only Discoveries section."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Cross-Only Discoveries\n")
    lines.append("Bugs found only when cross-applying skills (not by native pair).\n")

    if cross_only:
        assert cross_only_counts is not None, "cross-only discoveries require cross_only_counts"
        for diff_id, discoveries in sorted(cross_only.items()):
            lines.append(f"\n### Diff {diff_id}\n")
            for disc in discoveries:
                lines.append(
                    f"- {disc['bug_desc']} — found by {disc['found_by_model']}×{disc['found_by_skill']}\n"
                )

        lines.append("\n### Cross-Only Count by Skill\n")
        for skill, count in sorted(cross_only_counts.items(), key=lambda x: -x[1]):
            lines.append(f"- {skill}: {count} cross-only discoveries")
    else:
        lines.append("No cross-only discoveries.\n")
    return lines


def render_consensus(
    stats: MatrixStats,
    diff_records: list[dict[str, Any]],
) -> list[str]:
    """Render the Consensus Analysis section."""
    total_bugs_ground_truth = stats.total_bugs_ground_truth
    bug_finders = stats.bug_finders
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Consensus Analysis\n")
    lines.append(
        "For each ground-truth bug, how many of the four reviewing models found it "
        "(union across all skills). Full consensus = 4/4.\n"
    )
    # Reuse bug_finders computed earlier
    finder_counts = {bug: len(models) for bug, models in bug_finders.items()}
    consensus_buckets: dict[int, list[str]] = defaultdict(list)
    for bug, count in finder_counts.items():
        consensus_buckets[count].append(bug)
    total_gt = total_bugs_ground_truth if total_bugs_ground_truth > 0 else 1
    lines.append("| Finders | Bugs Found | % of Ground Truth |")
    lines.append("|---------|-------------|--------------------|")
    for count in range(4, 0, -1):
        bugs = consensus_buckets.get(count, [])
        pct = len(bugs) / total_gt * 100
        lines.append(f"| {count}/4 models | {len(bugs)} | {pct:.0f}% |")
    missed = total_bugs_ground_truth - len(finder_counts)
    missed_pct = missed / total_gt * 100 if total_gt > 0 else 0
    lines.append(f"| 0/4 models (missed) | {missed} | {missed_pct:.0f}% |")
    lines.append("")

    # Build a lookup from bug_id to its metadata for detailed listings
    bug_meta: dict[str, dict[str, Any]] = {}
    for dr in diff_records:
        for b in dr.get("bugs", []):
            bid = b.get("id", dr.get("id", ""))
            if bid:
                bug_meta[bid] = b

    # Detailed bug listings per consensus bucket
    lines.append("### Bug Details by Consensus\n")
    for count in range(4, 0, -1):
        bugs = sorted(consensus_buckets.get(count, []))
        if not bugs:
            continue
        label = {
            4: "Full Consensus (4/4 models)",
            3: "Three Models (3/4)",
            2: "Two Models (2/4)",
            1: "Sole Discovery (1/4 model)",
        }[count]
        lines.append(f"#### {label}\n")
        if count == 1:
            lines.append("| Bug ID | File | Severity | Category | Description | Found By |")
            lines.append("|--------|------|----------|----------|-------------|-----------|")
            for bug in bugs:
                meta = bug_meta.get(bug, {})
                finder = bug_finders.get(bug, ["?"])[0]
                lines.append(
                    f"| {bug} | {meta.get('file', '?')} | {meta.get('severity', '?')} "
                    f"| {meta.get('category', '?')} | {meta.get('description', '?')} | {finder} |"
                )
        else:
            lines.append("| Bug ID | File | Severity | Category | Description | Found By |")
            lines.append("|--------|------|----------|----------|-------------|-----------|")
            for bug in bugs:
                meta = bug_meta.get(bug, {})
                finders_str = ", ".join(sorted(bug_finders.get(bug, [])))
                lines.append(
                    f"| {bug} | {meta.get('file', '?')} | {meta.get('severity', '?')} "
                    f"| {meta.get('category', '?')} | {meta.get('description', '?')} | {finders_str} |"
                )
        lines.append("")

    if missed > 0:
        found_bug_ids = set(finder_counts.keys())
        all_bug_ids = {
            b.get("id", dr.get("id", "")) for dr in diff_records for b in dr.get("bugs", [])
        }
        missed_ids = sorted(all_bug_ids - found_bug_ids)
        if missed_ids:
            lines.append("#### Missed by All Models (0/4)\n")
            lines.append("| Bug ID | File | Severity | Category | Description |")
            lines.append("|--------|------|----------|----------|-------------|")
            for bug in missed_ids:
                meta = bug_meta.get(bug, {})
                lines.append(
                    f"| {bug} | {meta.get('file', '?')} | {meta.get('severity', '?')} "
                    f"| {meta.get('category', '?')} | {meta.get('description', '?')} |"
                )
            lines.append("")
        lines.append(
            f"**{missed} bug(s) missed by every model** — these may require skill refinement "
            "or represent subtle defects beyond current detection capability.\n"
        )

    found_by_all = consensus_buckets.get(4, [])
    found_by_one = consensus_buckets.get(1, [])
    if found_by_all:
        lines.append(
            f"**{len(found_by_all)} bug(s) reached full consensus** — found by all four models. "
            "These represent the easiest-to-detect defects.\n"
        )
    if found_by_one:
        lines.append(
            f"**{len(found_by_one)} bug(s) found by only one model** — these highlight "
            "model-specific strengths and potential complementarity.\n"
        )
    return lines


def render_native_advantage(
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
) -> list[str]:
    """Render the Native Pairing Advantage section (native vs cross-skill DS)."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Native Pairing Advantage\n")
    lines.append(
        "For each model, compare its native skill (model == skill) against the mean of "
        "cross-skills (model != skill). Positive delta = native skill helps; "
        "negative = cross-skill helps. This measures native-skill advantage, not "
        "skill-on vs skill-off — for that comparison see [report/comparison.md](report/comparison.md).\n"
    )
    lines.append("| Model | Native DS | Cross-Skill Mean DS | Delta | Verdict |")
    lines.append("|-------|----------|---------------------|-------|---------|")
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
            lines.append(f"| {model} | — | — | — | no data |")
            continue
        n_val = native_ds if native_ds is not None else 0.0
        c_val = cross_mean if cross_mean is not None else 0.0
        delta = n_val - c_val
        if abs(delta) < 0.01:
            verdict = "no difference"
        elif delta > 0:
            verdict = "native helps"
        else:
            verdict = "cross helps"
        n_str = f"{n_val:.2f}" if native_ds is not None else "—"
        c_str = f"{c_val:.2f}" if cross_mean is not None else "—"
        lines.append(f"| {model} | {n_str} | {c_str} | {delta:+.2f} | {verdict} |")
    lines.append("")
    return lines


def render_best_skill_per_model(
    stats: MatrixStats,
    all_models: list[str],
) -> list[str]:
    """Render the Best Skill per Model section."""
    best_skill_per_model = stats.best_skill_per_model
    lines: list[str] = []
    lines.append("## Best Skill per Model\n")
    lines.append(
        "For each model, the skill that produces the highest Detection Score. "
        "Since true-positive counts are model-driven while the skill mainly affects "
        "the false-positive rate, the recommended skill is the one that maximizes DS "
        "(i.e., minimizes false positives).\n"
    )
    lines.append("| Model | Best Skill(s) | DS | Recommendation |")
    lines.append("|-------|--------------|----|----------------|")
    for model in all_models:
        if model not in best_skill_per_model:
            lines.append(f"| {model} | — | — | no data |")
            continue
        skill_list = best_skill_per_model[model]
        best_ds = skill_list[0][1]  # All tied have same DS
        if len(skill_list) == 1:
            best_skill = skill_list[0][0]
            if best_skill == model:
                rec = "native skill"
            else:
                rec = f"cross-skill `{best_skill}`"
            lines.append(f"| {model} | {best_skill} | {best_ds:.2f} | {rec} |")
        else:
            skill_str = ", ".join(s for s, _ in skill_list)
            is_native = any(s == model for s, _ in skill_list)
            if is_native:
                rec = "native skill (tied)"
            else:
                rec = f"cross-skills {skill_str} (tied)"
            lines.append(f"| {model} | {skill_str} | {best_ds:.2f} | {rec} |")
    lines.append("")
    return lines


def render_judge_detail(
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    baseline_cell_data: dict[str, dict[str, Any]] | None,
    has_baseline: bool,
    codebase_mode: bool,
) -> list[str]:
    """Render the Judge Score Detail appendix (four sub-score matrices)."""
    lines: list[str] = []
    lines.append("\n---\n")
    lines.append("## Judge Score Detail\n")
    lines.append(
        "**Secondary metric.** The judge does **not** affect the Detection Score (DS), "
        "true positives, recall, or precision — all detection metrics are computed by "
        "matching findings to ground truth. The judge only provides four quality sub-scores "
        "(accuracy, prioritization, justification, actionability) on a 0–2 scale, aggregated "
        "into the Judge Score (J) shown in the matrices above. Use J to break ties, never to rank. "
        "Disable with `--no-judge`.\n"
    )
    lines.append(
        "> **Conflict of interest**: the judge (GLM5.3) also participates in the evaluation as a reviewer, "
        "so its self-scored reviews may reflect self-preference.\n\n"
    )
    lines.append(
        "Each sub-score is the mean over evaluated "
        + ("reviews " if codebase_mode else "diffs ")
        + "on a 0–2 scale; values vary little across pairings, so they are shown as appendix detail.\n"
    )
    for axis in ["accuracy", "prioritization", "justification", "actionability"]:
        lines.append(f"### Judge {axis.title()} Matrix\n")
        header = "| Skill \\\\ Model |"
        for model in all_models:
            header += f" {model} |"
        lines.append(header)
        lines.append("|" + "---|" * (len(all_models) + 1))
        for skill in all_models:
            row = f"| {skill} |"
            for model in all_models:
                metrics = cell_data.get((model, skill))
                key = f"judge_{axis}"
                if metrics and metrics["total_results"] > 0 and key in metrics:
                    row += f" {metrics[key]:.1f} |"
                else:
                    row += " — |"
            lines.append(row)

        # Baseline row (No skill)
        if has_baseline and baseline_cell_data:
            row = "| No skill (baseline) |"
            for model in all_models:
                metrics = baseline_cell_data.get(model)
                key = f"judge_{axis}"
                if metrics and metrics["total_results"] > 0 and key in metrics:
                    row += f" {metrics[key]:.1f} |"
                else:
                    row += " — |"
            lines.append(row)
        lines.append("\n")
    return lines


def render_limitations(
    stats: MatrixStats,
    cell_data: dict[tuple[str, str], dict[str, Any]],
    diff_records: list[dict[str, Any]],
    codebase_mode: bool,
    eval_provenance: EvalProvenance,
) -> list[str]:
    """Render the Limitations section."""
    lines: list[str] = []
    lines.append("## Limitations\n")
    if codebase_mode:
        lines.append(
            f"- **n={len(diff_records)} ground-truth bugs**: Evaluation based on the real SmallChat codebase with {len(diff_records)} known bugs.\n"
        )
    else:
        lines.append(
            "- **n=45 (25 buggy)**: Evaluation based on 45 diff scenarios, of which 25 contain ground-truth bugs.\n"
        )
    lines.append(
        f"- **Repetitions**: each model+skill pairing was evaluated {stats.max_reps}x per "
        + ("bug.\n" if codebase_mode else "diff scenario.\n")
    )
    lines.append(
        "- **Judge COI**: The judge (GLM5.3) also participates as a reviewer, so judge scores may reflect self-preference.\n"
    )
    lines.append(provenance_limitation(eval_provenance) + "\n")
    lines.append(
        "- **Denominator choice**: Recall denominator uses only "
        + ("ground-truth bugs" if codebase_mode else "buggy diffs")
        + (
            "; any finding that matches no ground-truth bug counts as a false positive.\n"
            if codebase_mode
            else ' (expected=="findings"); findings on clean or refusal scenarios count as false positives.\n'
        )
    )
    lines.append("\n")
    return lines


def render_markdown(
    cell_data: dict[tuple[str, str], dict[str, Any]],
    all_models: list[str],
    diff_records: list[dict[str, Any]],
    out_path: Path,
    model_ranked: list[tuple[str, float, float, float]] | None = None,
    skill_ranked: list[tuple[str, float, float, float]] | None = None,
    unmatched: list[dict[str, Any]] | None = None,
    unmatched_counts: dict[tuple[str, str], int] | None = None,
    cross_only: dict[str, list[dict[str, Any]]] | None = None,
    cross_only_counts: dict[str, int] | None = None,
    baseline_cell_data: dict[str, dict[str, Any]] | None = None,
    has_baseline: bool = False,
    eval_provenance: EvalProvenance = "decontaminated",
    codebase_mode: bool = False,
    synthetic_section: list[str] | None = None,
) -> None:
    """Render the cross-model evaluation matrix as markdown with extended sections.

    Args:
        cell_data: Dict mapping (model, skill) -> metrics dict
        all_models: List of all model/skill names
        diff_records: Ground-truth diff records
        out_path: Output file path
        model_ranked: Pre-computed model rankings
        skill_ranked: Pre-computed skill rankings (excludes baseline)
        unmatched: Unmatched findings
        unmatched_counts: Unmatched counts by pairing
        cross_only: Cross-only discoveries
        cross_only_counts: Cross-only counts by skill
        eval_provenance: Which reviewer-prompt version produced the results being rendered.
            Stated in the report header so a report cannot silently claim clean data.
        baseline_cell_data: Dict mapping model -> baseline metrics (skill="none")
        has_baseline: Whether baseline data exists
        synthetic_section: List of markdown lines for the Synthetic Patch Exam section.
            None means the notice lines.
    """
    stats = compute_matrix_stats(cell_data, all_models, diff_records)

    lines: list[str] = []
    lines.extend(render_header_about(stats, codebase_mode, diff_records, eval_provenance))
    lines.extend(render_verdict(stats, cell_data, codebase_mode))
    lines.extend(
        render_overview_matrix(
            stats, cell_data, all_models, baseline_cell_data, has_baseline, codebase_mode
        )
    )
    lines.extend(render_judge_matrix(cell_data, all_models, baseline_cell_data, has_baseline))
    lines.extend(render_matrix_footnotes(unmatched, codebase_mode))
    lines.extend(render_precision_matrix(cell_data, all_models, baseline_cell_data, has_baseline))
    lines.extend(
        render_recall_matrix(
            stats, cell_data, all_models, baseline_cell_data, has_baseline, codebase_mode
        )
    )
    lines.extend(render_native_ranking(stats, cell_data, all_models))
    lines.extend(render_best_pairing(cell_data))
    lines.extend(render_marginal_analysis(stats, model_ranked, skill_ranked))
    lines.extend(render_bug_discovery(stats, cell_data, all_models, diff_records))
    lines.extend(render_new_bug_candidates(unmatched, unmatched_counts))
    lines.extend(render_cross_only(cross_only, cross_only_counts))
    lines.extend(render_consensus(stats, diff_records))
    lines.extend(render_native_advantage(cell_data, all_models))
    lines.extend(render_best_skill_per_model(stats, all_models))
    lines.extend(
        render_judge_detail(cell_data, all_models, baseline_cell_data, has_baseline, codebase_mode)
    )
    # Synthetic Patch Exam section: None means the exam has not been run yet
    lines.extend(synthetic_section or [HEADING, "", NOTICE, ""])
    lines.extend(render_limitations(stats, cell_data, diff_records, codebase_mode, eval_provenance))

    lines = insert_toc(lines)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
