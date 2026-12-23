"""Main entry point and CLI for cross-model evaluation matrix rendering.

This module contains the argparse setup, scan-first guard, synthetic-section
wiring, and the main orchestration logic that was previously in scripts/render_cross.py.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from torvalds_skill.io_utils import load_jsonl  # noqa: E402
from torvalds_skill.report.cross_data import (
    collect_cross_only_discoveries,
    collect_unmatched_findings,
    compute_cell_metrics,
    compute_marginal_means,
    group_results_by_pairing,
    latest_records,
    rank_by_verdict,
    separate_baseline_from_skills,
)
from torvalds_skill.report.cross_render import render_markdown  # noqa: E402
from torvalds_skill.report.synthetic_render import render_synthetic_section  # noqa: E402

# Models to include in the matrix
MODELS = [
    "gpt-oss-120b",
    "mistral-small-4-119b",
    "glm5.3",
    "deepseek-v4.1-flash",
    "qwen3.8-27b",
]


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Render cross-model evaluation matrix from eval results."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("report/cross_matrix.md"),
        help="Output markdown file path (default: report/cross_matrix.md)",
    )
    parser.add_argument(
        "--results",
        type=Path,
        default=Path("data/eval/eval_results.jsonl"),
        help="Diagonal eval results file (default: data/eval/eval_results.jsonl)",
    )
    parser.add_argument(
        "--cross-results",
        type=Path,
        default=Path("data/eval/eval_results_cross.jsonl"),
        help="Cross eval results file (default: data/eval/eval_results_cross.jsonl)",
    )
    parser.add_argument(
        "--diffs",
        type=Path,
        default=Path("data/eval/eval_diffs.jsonl"),
        help="Ground truth diffs file (default: data/eval/eval_diffs.jsonl)",
    )
    parser.add_argument(
        "--eval-provenance",
        choices=["decontaminated", "pre-decontamination"],
        default="decontaminated",
        help=(
            "Which reviewer-prompt version produced the results being rendered. "
            "Stated in the report header so a report cannot claim clean data when it "
            "was produced from a contaminated run."
        ),
    )
    parser.add_argument(
        "--codebase",
        action="store_true",
        help=(
            "Codebase mode: load results from data/eval/eval_results_codebase.jsonl "
            "and ground truth from data/eval/benchmark.jsonl (full SmallChat review). "
            "Overrides --results, --cross-results, and --diffs defaults."
        ),
    )
    parser.add_argument(
        "--codebase-results",
        type=Path,
        default=Path("data/eval/eval_results_codebase.jsonl"),
        help="Codebase eval results file (default: data/eval/eval_results_codebase.jsonl)",
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=Path("data/eval/benchmark.jsonl"),
        help="Ground truth bugs file for codebase mode (default: data/eval/benchmark.jsonl)",
    )
    parser.add_argument(
        "--synthetic-results",
        type=Path,
        default=Path("data/synthetic_review/results.jsonl"),
        help="Synthetic exam results file (default: data/synthetic_review/results.jsonl)",
    )

    args = parser.parse_args()

    if args.codebase:
        all_results = load_jsonl(args.codebase_results)
        benchmark_bugs = load_jsonl(args.benchmark)
        diff_records = _benchmark_to_diff_records(benchmark_bugs)
    else:
        diagonal_results = load_jsonl(args.results)
        cross_results = load_jsonl(args.cross_results)
        diff_records = load_jsonl(args.diffs)
        all_results = diagonal_results + cross_results

    # Only current reviewers get a column; records from removed reviewers
    # (e.g. removed reviewers and skills) are history — as reviewer or as skill author. Older
    # rewrites of a cell are dropped too: the newest record per
    # (model, skill, rep) is the live one, so a redone cell is never averaged
    # with its predecessor era. Baseline records keep skill "none".
    all_results = [
        r
        for r in all_results
        if r.get("model") in MODELS and (r.get("skill") == "none" or r.get("skill") in MODELS)
    ]
    all_results = latest_records(all_results)

    # Separate baseline records (skill=="none") from skill records
    baseline_results, skill_results = separate_baseline_from_skills(all_results)

    synthetic_section = render_synthetic_section(args.synthetic_results, MODELS)

    # Codebase mode has a single input file. An empty matrix would silently erase a
    # real report, so stop and say which command produces that file.
    if args.codebase and not all_results:
        print(
            f"error: no codebase eval results at {args.codebase_results}. "
            f"Run the scan first: python3 scripts/run_eval.py "
            f'(it writes {args.codebase_results}; see docs/pipeline.md, "Evaluation").',
            file=sys.stderr,
        )
        sys.exit(1)

    if not all_results:
        print("No eval results found. Generating empty matrix.")
        models = MODELS
        cell_data: dict[tuple[str, str], dict[str, Any]] = {}
        for model in models:
            for skill in models:
                cell_data[(model, skill)] = {"total_results": 0}
        render_markdown(
            cell_data,
            models,
            diff_records,
            args.out,
            eval_provenance=args.eval_provenance,
            synthetic_section=synthetic_section,
        )
        print(f"Empty matrix written to {args.out}")
        return

    # Group skill results by (model, skill) pairing (baseline excluded)
    grouped = group_results_by_pairing(skill_results)

    # Also group baseline results by model (skill="none")
    baseline_grouped = group_results_by_pairing(baseline_results)

    # Matrix axes are the canonical reviewer list; records whose skill was
    # written by a removed reviewer stay in the data but off the matrix.
    derived_models = list(MODELS)

    cell_data = {}
    for (model, skill), results in grouped.items():
        metrics = compute_cell_metrics(results, diff_records)
        cell_data[(model, skill)] = metrics

    # Add baseline cells: (model, "none") for each model
    baseline_cell_data: dict[str, dict[str, Any]] = {}
    for model in derived_models:
        if (model, "none") in baseline_grouped:
            metrics = compute_cell_metrics(baseline_grouped[(model, "none")], diff_records)
            baseline_cell_data[model] = metrics
        else:
            baseline_cell_data[model] = {"total_results": 0}

    # Fill missing skill cells with zeros
    for model in derived_models:
        for skill in derived_models:
            if (model, skill) not in cell_data:
                cell_data[(model, skill)] = {"total_results": 0}

    model_means, skill_means = compute_marginal_means(cell_data, derived_models)
    model_ranked = rank_by_verdict(model_means)
    skill_ranked = rank_by_verdict(skill_means)

    unmatched, unmatched_counts = collect_unmatched_findings(all_results, diff_records)
    cross_only, cross_only_counts = collect_cross_only_discoveries(all_results, diff_records)

    render_markdown(
        cell_data,
        derived_models,
        diff_records,
        args.out,
        model_ranked=model_ranked,
        skill_ranked=skill_ranked,
        unmatched=unmatched,
        unmatched_counts=unmatched_counts,
        cross_only=cross_only,
        cross_only_counts=cross_only_counts,
        baseline_cell_data=baseline_cell_data,
        has_baseline=len(baseline_results) > 0,
        eval_provenance=args.eval_provenance,
        codebase_mode=bool(args.codebase),
        synthetic_section=synthetic_section,
    )
    print(f"Matrix written to {args.out}")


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


if __name__ == "__main__":
    main()
