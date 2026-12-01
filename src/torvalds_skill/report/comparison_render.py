"""Markdown rendering for comparison report."""

from datetime import UTC, datetime
from pathlib import Path

from torvalds_skill.mermaid_charts import grouped_bar_chart
from torvalds_skill.profiles import get_profile
from torvalds_skill.provenance import (
    EvalProvenance,
)
from torvalds_skill.provenance import (
    banner as provenance_banner,
)
from torvalds_skill.provenance import (
    limitation as provenance_limitation,
)
from torvalds_skill.skill_paths import SKILL_DIR
from torvalds_skill.skill_paths import skill_path as _skill_path


def safe_truncate(text: str, limit: int = 40) -> str:
    """Safely truncate text for markdown tables.

    Closes backticks, cuts at word boundary, escapes pipes, and appends '...' only if truncated.

    Args:
        text: Text to truncate
        limit: Maximum length (default 40)

    Returns:
        Truncated text with '...' if len(text) > limit, else original text
    """
    if len(text) <= limit:
        return text

    # Cut at word boundary (space) when possible
    truncated = text[:limit]
    last_space = truncated.rfind(" ")
    if last_space > limit // 2:  # Only cut at space if it's past the middle
        truncated = truncated[:last_space]

    # Close any open backtick
    if truncated.count("`") % 2 == 1:
        truncated += "`"

    # Escape pipes (break markdown tables)
    truncated = truncated.replace("|", "\\|")

    # Append "..." only if actually truncated
    return truncated + "..."


def generate_scorecard(models_data: list[dict]) -> str:
    """Generate stakeholder scorecard table and summary.

    Args:
        models_data: List of dicts with keys: model, skill_total, skill_critical,
                    skill_only_critical, baseline_only_critical (from skill_vs_baseline comparisons)

    Returns:
        Markdown string with scorecard table (no heading - for embedding in Q&A)
    """
    lines = []

    # Scorecard table (no heading - embedded in Q&A section)
    lines.append("| Model | Total Findings | Critical Findings | Skill-Only Critical | Verdict |")
    lines.append("|-------|---------------|-------------------|---------------------|---------|")

    for data in models_data:
        model = data["model"]
        total = data["skill_total"]
        critical = data["skill_critical"]
        skill_only = data["skill_only_critical"]
        baseline_only = data["baseline_only_critical"]

        # Determine verdict
        if not isinstance(skill_only, int) or not isinstance(baseline_only, int):
            verdict = "Baseline pending"
        elif skill_only > 0 and baseline_only == 0:
            verdict = "Skill adds value"
        elif skill_only == 0 and baseline_only == 0:
            verdict = "No change"
        elif baseline_only > skill_only:
            verdict = "Skill reduces coverage"
        else:
            verdict = "Skill adds value"

        lines.append(f"| {model} | {total} | {critical} | {skill_only} | {verdict} |")

    lines.append("")
    lines.append(
        "How to read the Verdict column: 'Skill-Only Critical' counts critical bugs a model "
        "found only when using the skill; 'Baseline-Only Critical' counts critical bugs found "
        "only without it. 'Skill adds value' means a net gain of critical findings with the "
        "skill; 'Skill reduces coverage' means a net loss; 'No change' means the model finds "
        "the same criticals either way."
    )
    lines.append("")

    # Generate summary sentence
    # Find model with most skill-only criticals
    best_model = None
    best_count = -1
    for data in models_data:
        skill_only = data["skill_only_critical"]
        if isinstance(skill_only, int) and skill_only > best_count:
            best_count = skill_only
            best_model = data["model"]

    if best_model and best_count > 0:
        summary = f"The skill adds the most value for {best_model}, which gained {best_count} critical finding(s) exclusive to the with-skill review."
    elif best_model and best_count == 0:
        summary = "The skill provides neutral critical coverage across all models, with no model gaining exclusive critical findings."
    else:
        summary = "Baseline comparisons not yet available for all models."

    lines.append(summary)
    lines.append("")

    return "\n".join(lines)


def generate_markdown(
    report_dir: Path,
    metrics: dict,
    matched_groups: list[dict],
    severity_disagreements: list[dict],
    trigger_coverage: dict,
    skill_vs_baseline: list[dict],
    missing_files: list[str],
    model_names: list[str] | None = None,
    trigger_effectiveness: dict | None = None,
    benchmark_records: list[dict] | None = None,
    benchmark_metrics: dict | None = None,
    refusal_metrics: dict | None = None,
    repetitions: int = 1,
    eval_provenance: EvalProvenance = "decontaminated",
) -> str:
    """Generate the complete comparison.md content.

    Args:
        model_names: List of model names. If None, defaults to hardcoded list.
        trigger_effectiveness: Dict mapping model_name -> trigger effectiveness metrics
            (from analyze_trigger_effectiveness). If None, skips this section.
        benchmark_records: List of benchmark records from data/benchmark.jsonl. If None, skips benchmark section.
        benchmark_metrics: Dict mapping finding_key -> benchmark metrics (from compute_benchmark_metrics).
    """
    # Generate stakeholder scorecard
    scorecard = generate_scorecard(skill_vs_baseline)

    lines: list[str] = []

    # Default model names for backward compatibility
    if model_names is None:
        model_names = ["gpt-oss-120b", "glm5.2", "mistral", "qwen3.8-27b"]
    lines = []

    # YAML frontmatter
    lines.append("---")
    lines.append("title: Model Comparison — SmallChat Review")
    lines.append(f"date: {datetime.now(UTC).strftime('%Y-%m-%d')}")
    lines.append("codebase: antirez/smallchat")
    lines.append("models: " + ", ".join(model_names))
    lines.append("skill: linus-torvalds-skill (language-agnostic)")
    lines.append("method: static review, skill triggers applied per source file")
    lines.append("---")
    lines.append("")

    # Title and intro
    lines.append("# Model Comparison — SmallChat Review")
    lines.append("")

    lines.append(provenance_banner(eval_provenance))
    lines.append("")
    lines.append("")

    # Dataset composition line
    lines.append(
        "Dataset: SmallChat codebase (~706 LOC), 4 models reviewed with and without the Linus Torvalds skill."
    )
    lines.append("")

    # Judge COI note
    lines.append(
        "> **Note:** The judge (GLM5.2) also participates as a reviewer: judge scores may reflect self-preference."
    )
    lines.append("")

    # Phase 4: Add About this report section (replaced Q&A)
    lines.append("## About this report")
    lines.append("")
    lines.append(
        "This report answers: **Does adding the skill help or hurt each model?** "
        "(Baseline vs. skill comparison on the SmallChat codebase.)"
    )
    lines.append("")
    lines.append(
        "**Three roles:** (1) **reviewer model** — the LLM reviewing code; "
        "(2) **skill** — the language-agnostic Linus Torvalds skill; "
        "(3) **judge model** — GLM5.2 scoring review quality."
    )
    lines.append("")
    # Insert scorecard table directly
    lines.append(scorecard)

    # Metrics Summary table
    lines.append("## Metrics Summary")
    lines.append("")
    header = "| Metric | " + " | ".join(model_names) + " |"
    lines.append(header)
    lines.append("|" + " | ".join(["--------"] + [":---:"] * len(model_names)) + "|")

    # Findings (raw) row - before deduplication
    lines.append(
        "| Findings (raw) |"
        + " | ".join(
            str(metrics.get(model_key, {}).get("skill", {}).get("unique_findings_raw", "N/A"))
            for model_key in model_names
        )
        + " |"
    )

    # Findings (dedup) row - after deduplication
    lines.append(
        "| Findings (dedup) |"
        + " | ".join(
            str(metrics.get(model_key, {}).get("skill", {}).get("unique_findings", "N/A"))
            for model_key in model_names
        )
        + " |"
    )

    lines.append("")
    lines.append(
        "**DS is the primary metric.** Detection Score combines precision and recall against "
        "ground-truth bug matches, so it drives every ranking in this report. Judge scores "
        "reflect one model's opinion of review quality: use them to break ties, not to rank.\n"
    )

    # Mermaid chart: severity distribution per model (with-skill arm).
    # xychart has no legend, so the series order is stated in the caption.
    sev_order = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    sev_models: list[str] = []
    per_severity: dict[str, list[float]] = {sev: [] for sev in sev_order}
    for model_key in model_names:
        skill_m = metrics.get(model_key, {}).get("skill", {})
        counts = {sev: skill_m.get(sev) for sev in sev_order}
        if all(isinstance(c, int) for c in counts.values()):
            sev_models.append(model_key)
            for sev in sev_order:
                per_severity[sev].append(counts[sev])
    if sev_models:
        lines.append("")
        lines.append("### Severity Distribution (with-skill)")
        lines.append("")
        lines.append(
            grouped_bar_chart(
                "Findings by severity per model (with-skill)",
                "Findings",
                sev_models,
                [(sev, per_severity[sev]) for sev in sev_order],
                colors=["#d32f2f", "#f57c00", "#fbc02d", "#2e7d32"],
            )
        )
        lines.append("*Red = CRITICAL, orange = HIGH, yellow = MEDIUM, green = LOW.*")
        lines.append("")

    # Skill Generation Per Model section moved under Evidence (after Metrics Summary)
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Skill Generation Per Model")
    lines.append("")
    lines.append(
        "Each variant is distilled from the same 350 patterns. Distill settings (mode, token budget, timeout) are identical across models; what differs is the review-time token budget and severity calibration."
    )
    lines.append("")
    lines.append(
        "| Model | Skill file | Distill mode | Review token budget | Severity calibration |"
    )
    lines.append(
        "|-------|------------|--------------|---------------------|---------------------|"
    )

    # Generate table from runtime profiles
    skill_files = {}
    for model_key in (
        "gpt-oss-120b",
        "glm5.2",
        "glm5.3",
        "deepseek-v4.1-flash",
        "mistral-small-4-119b",
        "qwen3.8-27b",
    ):
        # Map model key to display key (mistral-small-4-119b -> mistral)
        display_key = "mistral" if model_key == "mistral-small-4-119b" else model_key
        rel = _skill_path(model_key).relative_to(SKILL_DIR.parent)
        skill_files[display_key] = f"[{rel}]({rel})"
    severity_calib = {
        "gpt-oss-120b": "balanced",
        "glm5.2": "downgrade ONLY style/docs borderline, never correctness/error-handling",
        "glm5.3": "none measured",
        "deepseek-v4.1-flash": "none measured",
        "mistral": "under-rates → upgrade borderline",
        "qwen3.8-27b": "none measured",
    }

    profile_name_map = {
        "mistral": "mistral-small-4-119b",
    }

    for model in model_names:
        profile = get_profile(profile_name_map.get(model, model))
        skill_file = skill_files.get(model, "unknown")
        distill_mode = profile.distill_mode
        review_budget = profile.review_max_tokens or f"{profile.max_tokens} (default)"
        sev_calib = severity_calib.get(model, "—")
        lines.append(f"| {model} | {skill_file} | {distill_mode} | {review_budget} | {sev_calib} |")
    lines.append("")
    lines.append(
        "**Source:** [src/torvalds_skill/profiles.py](src/torvalds_skill/profiles.py). Regenerate per [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)."
    )
    lines.append("")

    lines.append(
        "**Key insight:** Finding count is a poor quality signal. The consensus matrix below shows which models caught which bugs — and that is where the real signal lives."
    )
    lines.append("")

    # Warning about missing files
    if missing_files:
        lines.append("⚠️ **Note:** The following review files were missing and skipped:")
        for f in missing_files:
            lines.append(f"- {f}")
        lines.append("")

    # Consensus Matrix
    lines.append("---")
    lines.append("")
    lines.append("## Finding Consensus Matrix")
    lines.append("")
    lines.append(
        f"Every finding from {' and '.join(model_names[:-1])} and {model_names[-1]} reviews, mapped to the underlying issue. ✓ = found, ✗ = missed. Severity shown in parentheses."
    )
    lines.append("")

    # Group by file
    files_in_matrix = sorted(set(g["file"] for g in matched_groups if g["file"] != "unspecified"))
    if any(g["file"] == "unspecified" for g in matched_groups):
        files_in_matrix.append("unspecified")

    row_num = 1
    # Change 2: Track which findings have been assigned to exactly one row (single-mapping)
    # Key: (file, finding.title, finding.location) - each finding assigned to first matching row
    assigned_findings = set()
    for file in sorted(files_in_matrix):
        lines.append(f"### {file}")
        lines.append("")
        # Build dynamic header based on model names
        header_cols = ["#", "Issue"] + model_names + ["Consensus"]
        lines.append("| " + " | ".join(header_cols) + " |")
        sep_cols = ["---", "---"] + [":---:"] * len(model_names) + [":---:"]
        lines.append("|" + "|".join(sep_cols) + "|")

        file_groups = [g for g in matched_groups if g["file"] == file]
        for group in file_groups:
            # Build dynamic marks based on model names
            marks = []
            found_here: list[str] = []
            for model_name in model_names:
                finding = group.get(model_name)
                if finding:
                    # Create a unique key for this finding (file-independent for cross-file matching)
                    finding_key = (finding.title, finding.location)
                    # Only show finding if it hasn't been assigned to another row
                    if finding_key not in assigned_findings:
                        marks.append(f"✓ ({finding.severity})")
                        assigned_findings.add(finding_key)
                        found_here.append(model_name)
                    else:
                        marks.append("✗")  # Already assigned elsewhere
                else:
                    marks.append("✗")

            # Consensus counts the ✓ marks, not group membership: a model whose
            # finding is already shown on an earlier row must not inflate it.
            found_count = len(found_here)
            if found_count == len(model_names):
                consensus = f"{len(model_names)}/{len(model_names)}"
            elif found_count == len(model_names) - 1:
                consensus = f"{len(model_names) - 1}/{len(model_names)}"
            elif found_count == 1:
                consensus = f"{found_here[0]} only"
            else:
                consensus = "—"

            title = safe_truncate(group["title"], 50)
            lines.append(f"| {row_num} | {title} | {' | '.join(marks)} | {consensus} |")
            row_num += 1

        lines.append("")
        lines.append(
            "*Severity: reject = critical bug, request-changes = important bug, nitpick = minor issue.*"
        )
        lines.append("")

    # Severity Disagreement Table
    lines.append("---")
    lines.append("")
    lines.append("## Severity Disagreement Table")
    lines.append("")
    lines.append("Cases where 2+ models found the same issue but assigned different severities:")
    lines.append("")

    if severity_disagreements:
        header_cols = ["Issue"] + model_names
        lines.append("| " + " | ".join(header_cols) + " |")
        lines.append("|" + "|".join(["-------"] + [":---:"] * len(model_names)) + "|")
        for d in severity_disagreements:
            title = safe_truncate(d["title"], 40)
            sev_row = []
            for model in model_names:
                found = next((s for m, s in d["severities"] if m == model), None)
                sev_row.append(found if found else "—")
            lines.append(f"| {title} | {' | '.join(sev_row)} |")
    else:
        lines.append("*No severity disagreements found.*")
    lines.append("")

    # Trigger Coverage Table
    lines.append("---")
    lines.append("")
    lines.append("## Trigger Coverage Comparison")
    lines.append("")
    lines.append("Which skill triggers fired in each review:")
    lines.append("")

    # Get all unique triggers (exclude "unmatched" and "(unmatched)" - Change 9)
    all_triggers: set[str] = set()
    for model_data in trigger_coverage.values():
        all_triggers.update(
            k
            for k in model_data.keys()
            if k not in ("unmatched", "(unmatched)") and not k.startswith("(unmatched")
        )

    if all_triggers:
        header_cols = ["Trigger theme"] + model_names
        lines.append("| " + " | ".join(header_cols) + " |")
        lines.append("|" + "|".join(["---------------"] + [":---:"] * len(model_names)) + "|")

        for trigger in sorted(all_triggers):
            marks = []
            for model_name in model_names:
                count = trigger_coverage.get(model_name, {}).get(trigger, 0)
                marks.append(f"✓ ({count})" if count > 0 else "✗")

            trigger_display = safe_truncate(trigger, 30)
            lines.append(f"| {trigger_display} | {' | '.join(marks)} |")
    else:
        lines.append("*No trigger data available.*")
    lines.append("")

    # Change 9: Add note line with unmatched counts per model
    unmatched_counts = {}
    for model_name in model_names:
        # Check both "unmatched" and "(unmatched)" keys
        unmatched_counts[model_name] = max(
            trigger_coverage.get(model_name, {}).get("unmatched", 0),
            trigger_coverage.get(model_name, {}).get("(unmatched)", 0),
        )
    if any(unmatched_counts.values()):
        total_unmatched = sum(unmatched_counts.values())
        lines.append(
            f"**Note:** {total_unmatched} finding(s) fired no skill trigger and are excluded from "
            "the table above (they carry no trigger theme): "
            + ", ".join(f"{m}={c}" for m, c in unmatched_counts.items() if c > 0)
            + ". They are still counted as findings in the metrics tables, so precision here "
            "reflects trigger coverage while overall precision reflects all findings."
        )
        lines.append("")

    # With-Skill vs Baseline Comparison
    lines.append("---")
    lines.append("")
    lines.append("## With-Skill vs Baseline Comparison")
    lines.append("")
    lines.append("For each model, comparing findings with the skill vs without (baseline):")
    lines.append("")

    # Mermaid chart: DS baseline vs with-skill. xychart has no legend, so the
    # series order is stated in the caption below the chart.
    ds_models: list[str] = []
    ds_baseline_vals: list[float] = []
    ds_skill_vals: list[float] = []
    for model_name in model_names:
        base_m = (benchmark_metrics or {}).get(f"{model_name}_baseline", {})
        skill_m = (benchmark_metrics or {}).get(f"{model_name}_skill", {})
        base_ds = base_m.get("ds")
        skill_ds = skill_m.get("ds")
        if isinstance(base_ds, int | float) and isinstance(skill_ds, int | float):
            ds_models.append(model_name)
            ds_baseline_vals.append(round(float(base_ds), 3))
            ds_skill_vals.append(round(float(skill_ds), 3))
    if ds_models:
        lines.append(
            grouped_bar_chart(
                "Detection Score: baseline vs with-skill",
                "DS",
                ds_models,
                [("baseline", ds_baseline_vals), ("with-skill", ds_skill_vals)],
                y_max=1.0,
                colors=["#93c5fd", "#1f77b4"],
            )
        )
        lines.append("*Light blue = baseline, dark blue = with-skill.*")
        lines.append("")

    # Mermaid chart: raw finding counts, baseline vs with-skill. Unlike the DS
    # chart this needs no benchmark data, so it renders even when DS is N/A.
    cnt_models: list[str] = []
    cnt_baseline: list[float] = []
    cnt_skill: list[float] = []
    for svb in skill_vs_baseline:
        bt, st = svb["baseline_total"], svb["skill_total"]
        if isinstance(bt, int) and isinstance(st, int):
            cnt_models.append(svb["model"])
            cnt_baseline.append(float(bt))
            cnt_skill.append(float(st))
    if cnt_models:
        lines.append(
            grouped_bar_chart(
                "Total findings: baseline vs with-skill",
                "Findings",
                cnt_models,
                [("baseline", cnt_baseline), ("with-skill", cnt_skill)],
                colors=["#93c5fd", "#1f77b4"],
            )
        )
        lines.append("*Light blue = baseline, dark blue = with-skill.*")
        lines.append("")

    # Table 1: Totals and Skill Added Value
    lines.append("### Critical Impact Summary")
    lines.append("")
    lines.append("| Model | Baseline Total | With-Skill Total | Skill Added Value |")
    lines.append("|-------|----------------|------------------|-------------------|")

    for comparison in skill_vs_baseline:
        model = comparison["model"]
        baseline_total = comparison["baseline_total"]
        skill_total = comparison["skill_total"]
        skill_only = comparison["skill_only_critical"]
        baseline_only = comparison["baseline_only_critical"]

        if baseline_total == "N/A":
            value = "baseline not yet generated"
        elif not isinstance(skill_only, int) or not isinstance(baseline_only, int):
            value = "N/A"
        else:
            net = skill_only - baseline_only
            if net > 0:
                value = f"yes (+{net} net critical: {skill_only} found, {baseline_only} lost)"
            elif net == 0:
                value = f"neutral (0 net: {skill_only} found, {baseline_only} lost)"
            else:
                value = f"no ({net} net critical: {skill_only} found, {baseline_only} lost)"

        lines.append(f"| {model} | {baseline_total} | {skill_total} | {value} |")

    lines.append("")

    # Table 2: Critical details
    lines.append("### Critical Findings Breakdown")
    lines.append("")
    lines.append(
        "| Model | Baseline CRITICAL | With-Skill CRITICAL | Critical Overlap | Skill-Only CRITICAL | Baseline-Only CRITICAL |"
    )
    lines.append(
        "|-------|-------------------|---------------------|------------------|---------------------|------------------------|"
    )

    for comparison in skill_vs_baseline:
        model = comparison["model"]
        baseline_crit = comparison["baseline_critical"]
        skill_crit = comparison["skill_critical"]
        overlap = comparison["critical_overlap"]
        skill_only = comparison["skill_only_critical"]
        baseline_only = comparison["baseline_only_critical"]

        lines.append(
            f"| {model} | {baseline_crit} | {skill_crit} | {overlap} | {skill_only} | {baseline_only} |"
        )

    lines.append("")

    # Qualitative analysis — generated from data
    lines.append("---")
    lines.append("")
    lines.append("## Per-Model Bug Comparison (Baseline vs With-Skill)")
    lines.append("")
    lines.append(
        "Bug-by-bug comparison for each model: which bugs were found by both, only baseline, or only skill."
    )
    lines.append("")

    for comparison in skill_vs_baseline:
        model = comparison["model"]
        lines.append(f"### {model}")
        lines.append("")

        # Check if baseline is available
        if comparison["baseline_total"] == "N/A":
            lines.append("*Baseline not available for this model.*")
            lines.append("")
            continue

        matched_pairs = comparison.get("matched_pairs", [])
        baseline_only = comparison.get("baseline_only_all", [])
        skill_only = comparison.get("skill_only_all", [])

        # Table 1: Same bugs (found in both)
        lines.append("**Same bugs (found in both):**")
        lines.append("")
        if matched_pairs:
            lines.append("| Issue | File | Baseline | Skill | Severity changed? |")
            lines.append("|-------|------|----------|-------|-------------------|")
            for pair in matched_pairs:
                skill_f = pair["skill"]
                baseline_f = pair["baseline"]
                if skill_f and baseline_f:
                    issue = safe_truncate(skill_f.title, 60)
                    file = skill_f.file or "—"
                    baseline_sev = baseline_f.severity
                    skill_sev = skill_f.severity
                    if baseline_sev != skill_sev:
                        sev_changed = f"YES: {baseline_sev}→{skill_sev}"
                    else:
                        sev_changed = "no"
                    lines.append(
                        f"| {issue} | {file} | {baseline_sev} | {skill_sev} | {sev_changed} |"
                    )
        else:
            lines.append("*None.*")
        lines.append("")

        # Table 2: Baseline-only (skill missed)
        lines.append("**Baseline-only (skill missed):**")
        lines.append("")
        lines.append(
            "*Classification: `skill-gap` = CORE finding with matched trigger (skill should catch); "
            "`out-of-scope` = TRIVIA finding (intentionally uncovered); "
            "`sampling-loss` = CORE finding with no matched trigger (pattern absent from 325-sample cluster).*"
        )
        lines.append("")
        if baseline_only:
            lines.append("| Issue | File | Severity | Classification | Trigger coverage |")
            lines.append("|-------|------|----------|----------------|------------------|")
            # Use new coverage data if available
            coverage_data = {
                item["finding"].title: item
                for item in comparison.get("baseline_only_with_coverage", [])
            }
            for f in baseline_only:
                issue = safe_truncate(f.title, 60)
                file = f.file or "—"
                # Look up coverage data
                cov = coverage_data.get(f.title)
                if cov and cov["matched_trigger"]:
                    trigger_display = safe_truncate(cov["matched_trigger"], 50)
                else:
                    trigger_display = "unmatched"
                classification = cov["classification"] if cov else "—"
                lines.append(
                    f"| {issue} | {file} | {f.severity} | {classification} | {trigger_display} |"
                )
        else:
            lines.append("*None.*")
        lines.append("")

        # Table 3: Skill-only (skill added)
        lines.append("**Skill-only (skill added):**")
        lines.append("")
        if skill_only:
            lines.append("| Issue | File | Severity | Trigger |")
            lines.append("|-------|------|----------|---------|")
            for f in skill_only:
                issue = safe_truncate(f.title, 60)
                file = f.file or "—"
                trigger = safe_truncate(f.trigger or "—", 40)
                lines.append(f"| {issue} | {file} | {f.severity} | {trigger} |")
        else:
            lines.append("*None.*")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## Qualitative Analysis")
    lines.append("")

    # --- Accuracy Scoring (consensus-based) ---
    # A finding found by 2+ models is treated as a confirmed real bug.
    # A finding found by only 1 model is "unverified" (could be real or false positive).
    confirmed_per_model = {k: 0 for k in model_names}
    confirmed_critical_per_model = {k: 0 for k in model_names}
    unverified_per_model = {k: 0 for k in model_names}
    unique_per_model = {k: 0 for k in model_names}

    for group in matched_groups:
        found_count = sum(1 for model_name in model_names if group.get(model_name))
        if found_count >= 2:
            # Count all confirmed findings
            for model_name in model_names:
                if group.get(model_name):
                    confirmed_per_model[model_name] += 1
            # Also count CRITICAL-only confirmed findings for scoring
            for model_name in model_names:
                finding = group.get(model_name)
                if finding and finding.severity == "CRITICAL":
                    confirmed_critical_per_model[model_name] += 1
        elif found_count == 1:
            for model_name in model_names:
                if group.get(model_name):
                    unverified_per_model[model_name] += 1
                    unique_per_model[model_name] += 1
                    break

    lines.append("### Consensus-Based Accuracy")
    lines.append("")
    lines.append(
        "Findings confirmed by 2+ models are treated as real bugs. Findings reported by only one model are unverified (could be real or false positive)."
    )
    lines.append("")
    header_cols = [
        "Model",
        "Total Findings",
        "Confirmed (2+ models)",
        "Unverified (1 model only)",
        "Consensus Rate",
    ]
    lines.append("| " + " | ".join(header_cols) + " |")
    lines.append(
        "|"
        + "|".join(
            [
                "-------",
                ":--------------:",
                ":---------------------:",
                ":--------------------------:",
                ":--------------:",
            ]
        )
        + "|"
    )
    for mk in model_names:
        total = confirmed_per_model[mk] + unverified_per_model[mk]
        rate = f"{confirmed_per_model[mk] / total * 100:.0f}%" if total > 0 else "N/A"
        lines.append(
            f"| {mk} | {total} | {confirmed_per_model[mk]} | {unverified_per_model[mk]} | {rate} |"
        )
    lines.append("")

    # --- Severity Calibration ---
    lines.append("### Severity Calibration")
    lines.append("")
    if severity_disagreements:
        lines.append(
            "Cases where 2+ models found the same issue but assigned different severities:"
        )
        lines.append("")
        header_cols = ["Issue"] + model_names
        lines.append("| " + " | ".join(header_cols) + " |")
        lines.append("|" + "|".join(["-------"] + [":---:"] * len(model_names)) + "|")
        for d in severity_disagreements:
            title = safe_truncate(d["title"], 40)
            sev_map = dict(d["severities"])
            sev_row = []
            for model_name in model_names:
                sev_row.append(sev_map.get(model_name, "—"))
            lines.append(f"| {title} | {' | '.join(sev_row)} |")
        lines.append("")
        lines.append(
            f"Total severity disagreements: {len(severity_disagreements)}. Lower is better — it means the model's severity assessment aligns with the consensus."
        )
        lines.append("")
    else:
        lines.append(
            "No severity disagreements detected — all models that found the same issue assigned the same severity."
        )
        lines.append("")

    # --- Unique Findings ---
    lines.append("### Unique Findings (Single-Model Discoveries)")
    lines.append("")
    lines.append(
        "Findings reported by only one model. These represent either unique insight or false positives:"
    )
    lines.append("")
    lines.append("| Model | Unique Findings |")
    lines.append("|-------|:--------------:|")
    for mk in model_names:
        lines.append(f"| {mk} | {unique_per_model[mk]} |")
    lines.append("")
    lines.append(
        "A high unique count with a low consensus rate suggests false positives. A high unique count with a high consensus rate suggests the model found real bugs others missed."
    )
    lines.append("")

    # --- With-Skill vs Baseline Impact ---
    lines.append("### With-Skill vs Baseline: Skill Impact")
    lines.append("")
    lines.append("How the skill changed each model's review:")
    lines.append("")
    for svb in skill_vs_baseline:
        model = svb["model"]
        bt, st = svb["baseline_total"], svb["skill_total"]
        bc, sc = svb["baseline_critical"], svb["skill_critical"]
        soc = svb["skill_only_critical"]
        boc = svb["baseline_only_critical"]
        lines.append(
            f"**{model}:** Baseline {bt} findings ({bc} CRITICAL) → With-skill {st} findings ({sc} CRITICAL). "
            f"Skill found {soc} critical bug(s) the baseline missed; baseline found {boc} critical bug(s) the skill missed."
        )
        lines.append("")

    # Honest tradeoff analysis: does the skill narrow focus at the cost of coverage?
    lines.append("#### Skill Tradeoff Analysis")
    lines.append("")
    lines.append(
        "The skill narrows reviewer focus toward memory-safety and correctness (Linus's priorities). "
        "This filters noise but can also suppress valid findings. Net critical impact per model:"
    )
    lines.append("")
    lines.append(
        "| Model | Skill-Only CRITICAL | Baseline-Only CRITICAL | Net Critical Impact | Total Finding Delta |"
    )
    lines.append(
        "|-------|:-------------------:|:----------------------:|:-------------------:|:-------------------:|"
    )
    for svb in skill_vs_baseline:
        model = svb["model"]
        soc = svb["skill_only_critical"]
        boc = svb["baseline_only_critical"]
        bt, st = svb["baseline_total"], svb["skill_total"]
        if isinstance(soc, int) and isinstance(boc, int):
            net = soc - boc
            net_str = f"{net:+d}" if net != 0 else "0"
        else:
            net_str = "N/A"
        if isinstance(bt, int) and isinstance(st, int):
            delta = st - bt
            delta_str = f"{delta:+d}" if delta != 0 else "0"
        else:
            delta_str = "N/A"
        lines.append(f"| {model} | {soc} | {boc} | {net_str} | {delta_str} |")
    lines.append("")
    lines.append(
        "**Interpretation:** A positive net critical impact means the skill found real bugs the baseline missed. "
        "A negative value means the skill suppressed critical findings the baseline caught — a coverage gap. "
        "A large negative total finding delta with neutral critical impact means the skill filtered noise without losing signal."
    )
    lines.append("")

    # Per-model read: dynamic narrative based on net critical and finding delta
    lines.append("**Per-model read:**")
    for svb in skill_vs_baseline:
        model = svb["model"]
        soc = svb["skill_only_critical"]
        boc = svb["baseline_only_critical"]
        bt, st = svb["baseline_total"], svb["skill_total"]
        if not isinstance(soc, int) or not isinstance(boc, int):
            lines.append(f"- **{model}:** Baseline not available for comparison.")
            continue
        net = soc - boc
        finding_delta: int | None
        if isinstance(bt, int) and isinstance(st, int):
            finding_delta = st - bt
        else:
            finding_delta = None
        if bt == 0 and net > 0:
            lines.append(
                f"- **{model}:** Clear win. Baseline found nothing; skill added {net} critical bug(s). The skill unlocked review capability this model didn't have without it."
            )
        elif net > 0:
            cut = (
                f"cut {abs(finding_delta)} findings"
                if finding_delta is not None and finding_delta < 0
                else "added findings"
            )
            lines.append(
                f"- **{model}:** Net positive. The skill {cut} and added {net} critical bug(s) the baseline missed."
            )
        elif net < 0:
            cut = (
                f"cut {abs(finding_delta)} findings"
                if finding_delta is not None and finding_delta < 0
                else "changed finding count"
            )
            lines.append(
                f"- **{model}:** Net negative on critical coverage. The skill {cut} and suppressed {boc} critical(s) the baseline caught, while only adding {soc} new critical. The skill narrowed focus too aggressively — the {boc} lost critical(s) are a real coverage gap worth investigating."
            )
        else:
            if finding_delta is not None and finding_delta < 0:
                lines.append(
                    f"- **{model}:** Neutral on criticals. The skill filtered noise (cut {abs(finding_delta)} findings) without losing critical coverage."
                )
            else:
                lines.append(f"- **{model}:** Neutral. No net change in critical coverage.")
    lines.append("")

    # --- Trigger Coverage Analysis ---
    lines.append("### Trigger Coverage Analysis")
    lines.append("")
    lines.append("Which skill triggers each model fired:")
    lines.append("")
    for mk in model_names:
        tc = trigger_coverage.get(mk, {})
        trigger_count = sum(tc.values()) if tc else 0
        distinct_triggers = len(tc) if tc else 0
        lines.append(
            f"**{mk}:** {distinct_triggers} distinct triggers fired, {trigger_count} total trigger firings."
        )
        if tc:
            top_triggers = sorted(tc.items(), key=lambda x: -x[1])[:3]
            trigger_summary = ", ".join(f"{t} ({c}x)" for t, c in top_triggers)
            lines.append(f"  Top triggers: {trigger_summary}")
        lines.append("")

    # --- Verdict ---
    lines.append("### Verdict")
    lines.append("")
    # Score: confirmed findings + skill-only criticals - severity disagreements
    # Change 6: Count only disagreements where at least one side is CRITICAL (unit consistency)
    # Precompute per-model disagreement counts from the severities list
    model_disagreements = {mk: 0 for mk in model_names}
    for d in severity_disagreements:
        sev_map = dict(d["severities"])
        unique_sevs = set(sev_map.values())
        # Change 6: Only count if at least one side is CRITICAL
        if len(unique_sevs) > 1 and "CRITICAL" in unique_sevs:
            for mk in model_names:
                if mk in sev_map:
                    model_disagreements[mk] += 1

    scores = {}
    for mk in model_names:
        confirmed_critical = confirmed_critical_per_model[mk]
        soc = 0
        boc = 0
        for svb in skill_vs_baseline:
            if svb["model"] == mk:
                soc = svb["skill_only_critical"]
                boc = svb["baseline_only_critical"]
                break
        soc_score = soc if isinstance(soc, int) else 0
        boc_score = boc if isinstance(boc, int) else 0
        # Net critical impact: reward skill-only discoveries, penalize baseline-only (coverage gaps)
        # Use confirmed_critical to match units with soc/boc (all CRITICAL-only)
        scores[mk] = confirmed_critical + soc_score - boc_score - model_disagreements[mk]

    lines.append(
        "Based on consensus-confirmed CRITICAL findings, net critical impact (skill-only minus baseline-only), and severity calibration:"
    )
    lines.append("")
    header_cols = [
        "Model",
        "Confirmed CRITICAL",
        "Skill-Only CRITICAL",
        "Baseline-Only CRITICAL",
        "Net Critical",
        "Severity Disagreements",
        "Score",
    ]
    lines.append("| " + " | ".join(header_cols) + " |")
    lines.append(
        "|"
        + "|".join(
            [
                "-------",
                ":------------------:",
                ":-------------------:",
                ":----------------------:",
                ":-------------:",
                ":----------------------:",
                ":-----:",
            ]
        )
        + "|"
    )
    for mk in model_names:
        confirmed_critical = confirmed_critical_per_model[mk]
        soc = 0
        boc = 0
        for svb in skill_vs_baseline:
            if svb["model"] == mk:
                soc = svb["skill_only_critical"]
                boc = svb["baseline_only_critical"]
                break
        soc_int = soc if isinstance(soc, int) else 0
        boc_int = boc if isinstance(boc, int) else 0
        net = soc_int - boc_int
        net_str = f"{net:+d}" if net != 0 else "0"
        lines.append(
            f"| {mk} | {confirmed_critical} | {soc} | {boc} | {net_str} | {model_disagreements[mk]} | {scores[mk]} |"
        )
    lines.append("")
    lines.append(
        "**Scoring:** `confirmed_critical + skill_only_critical - baseline_only_critical - severity_disagreements`. "
        "All terms are CRITICAL-only for unit consistency. Severity disagreements counted only when at least "
        "one model assigned CRITICAL (cross-scale equivalent: reject). The baseline-only penalty makes coverage gaps visible: "
        "a model that suppresses real bugs the baseline caught scores lower, even if it found other bugs the baseline missed."
    )
    lines.append("")

    # Honest read: dynamic narrative based on scores
    sorted_scores = sorted(scores.items(), key=lambda x: -x[1])
    winner_model, winner_score = sorted_scores[0]
    lines.append(
        "**Honest read:** ",
    )
    # Build per-model summary for the honest read
    model_summaries = []
    for mk in model_names:
        confirmed_per_model[mk]
        soc = 0
        boc = 0
        for svb in skill_vs_baseline:
            if svb["model"] == mk:
                soc = (
                    svb["skill_only_critical"] if isinstance(svb["skill_only_critical"], int) else 0
                )
                boc = (
                    svb["baseline_only_critical"]
                    if isinstance(svb["baseline_only_critical"], int)
                    else 0
                )
                break
        net = soc - boc
        if net > 0:
            model_summaries.append(f"{mk} gained {net} critical coverage")
        elif net < 0:
            model_summaries.append(f"{mk} lost {abs(net)} critical coverage")
        else:
            model_summaries.append(f"{mk} broke even on criticals")
    # Determine if there's a clear winner or a tie
    if len(sorted_scores) > 1 and sorted_scores[0][1] == sorted_scores[1][1]:
        tied = [m for m, s in sorted_scores if s == sorted_scores[0][1]]
        lines.append(
            f"{', '.join(tied)} tie for the top score ({winner_score}). "
            "The skill helps differently per model — see the per-model read above for the tradeoff details."
        )
    else:
        lines.append(f"{winner_model} wins clearly with score {winner_score}. ")
        # Describe runner-up situation
        runner_up, runner_score = sorted_scores[1]
        if runner_score == winner_score:
            lines.append(f"Tied with {runner_up}.")
        else:
            lines.append(f"{runner_up} follows at {runner_score}.")
    lines.append(
        " The skill helps differently per model — see the per-model read above for the tradeoff details."
    )
    lines.append("")

    # Ground-Truth Benchmark Section
    if benchmark_records is not None and benchmark_metrics:
        lines.append("---")
        lines.append("")
        lines.append("## SmallChat Benchmark")
        lines.append("")
        # Change 8: Benchmark provenance - state arm and dedup usage
        lines.append(
            f"Skill impact on the curated SmallChat dataset ({len(benchmark_records)} records in [data/benchmark.jsonl](data/benchmark.jsonl)) — "
            ""
            "Arm: with-skill reviews. Counts use deduped findings."
        )
        lines.append("")
        lines.append(
            "Metrics computed by matching model findings to benchmark records by file and line number (±10 lines tolerance)."
        )
        lines.append("")

        # Per-model benchmark metrics table
        lines.append("### Per-Model Benchmark Metrics")
        lines.append("")
        lines.append("| Model | Precision | Recall | DS | Hits | Misses | Severity Match Rate |")
        lines.append("|-------|-----------|--------|------|------|--------|---------------------|")

        for model_name in model_names:
            # Get metrics for this model's skill findings
            skill_key = f"{model_name}_skill"
            metrics = benchmark_metrics.get(skill_key, {})

            precision = metrics.get("precision", 0.0)
            recall = metrics.get("recall", 0.0)
            ds = metrics.get("ds", 0.0)
            hits = len(metrics.get("hits", []))
            misses = len(metrics.get("misses", []))
            severity_match = metrics.get("severity_match_rate", 0.0)

            lines.append(
                f"| {model_name} | {precision:.1%} | {recall:.1%} | {ds:.1%} | {hits} | {misses} | {severity_match:.1%} |"
            )

        lines.append("")
        lines.append(
            "> **Note:** The benchmark is derived entirely from model consensus (no external tool or human verification). "
            "Precision and recall are therefore relative measures of cross-model agreement, not absolute correctness."
        )
        lines.append("")

    lines.append("")

    # Calibration (Refusal) Section
    if refusal_metrics:
        lines.append("---")
        lines.append("")
        lines.append("## Calibration (Refusal)")
        lines.append("")
        lines.append("Assessment of model refusal behavior on clean and ambiguous cases.")
        lines.append("")
        # Change 7: Show denominators in table header
        lines.append(
            "| Model | Clean FP Rate (n/d) | Ambiguous Confidence Error (n/d) | Refusal Accuracy |"
        )
        lines.append(
            "|-------|:-------------------:|:--------------------------------:|:----------------:|"
        )

        for model_name in model_names:
            eval_name = profile_name_map.get(model_name, model_name)
            skill_key = f"{eval_name}_skill"
            metrics = refusal_metrics.get(skill_key, {})

            clean_fp_rate = metrics.get("clean_fp_rate", 0.0)
            ambiguous_error = metrics.get("ambiguous_confidence_error", 0.0)
            refusal_acc = metrics.get("refusal_accuracy", 0.0)
            clean_total = metrics.get("clean_total", 0)
            ambiguous_total = metrics.get("ambiguous_total", 0)

            # Change 7: Render denominators, show "n/d" when denominator is 0
            if clean_total > 0:
                clean_fp_display = (
                    f"{clean_fp_rate:.1%} ({metrics.get('clean_fps', 0)}/{clean_total})"
                )
            else:
                clean_fp_display = "n/d (0/0)"

            if ambiguous_total > 0:
                ambig_error_display = f"{ambiguous_error:.1%} ({metrics.get('ambiguous_errors', 0)}/{ambiguous_total})"
            else:
                ambig_error_display = "n/d (0/0)"

            lines.append(
                f"| {model_name} | {clean_fp_display} | {ambig_error_display} | {refusal_acc:.1%} |"
            )

        lines.append("")
        lines.append(
            "> **Note:** Clean FP Rate measures false positives on records expected to have no findings. "
            "Ambiguous Confidence Error measures incorrect high-confidence conclusions on ambiguous cases. "
            "Refusal Accuracy = 1 - Ambiguous Confidence Error. Denominators shown in parentheses."
        )
        lines.append("")

    # Phase 4: Add Limitations section (skeleton part 4)
    lines.append("## Limitations")
    lines.append("")
    lines.append("")
    lines.append(
        f"- **Repetitions**: each model+skill pairing was evaluated {repetitions}x per diff scenario."
    )
    if repetitions == 1:
        lines.append(
            "- **No variance estimate**: with a single run per cell there is no standard deviation, "
            "so differences of ~0.03 Detection Score between pairings should be read as noise, "
            "not as a ranking difference."
        )
    lines.append(
        "- **Judge COI**: The judge (GLM5.2) also participates as a reviewer, so judge scores may reflect self-preference."
    )
    lines.append(provenance_limitation(eval_provenance) + "\n")
    lines.append(
        '- **Denominator choice**: Recall denominator uses only buggy diffs (expected=="findings"); findings on clean or refusal scenarios count as false positives.'
    )
    lines.append("")
    lines.append("")
    lines.append("")

    # Executive Summary
    lines.append("## Executive Summary")
    lines.append("")

    # Compute summary statistics from available data
    # Find best/worst performing models by bug count (from matched_groups)
    model_bug_counts = {
        mk: confirmed_per_model[mk] + unverified_per_model[mk] for mk in model_names
    }
    best_model = max(model_bug_counts.items(), key=lambda x: x[1])
    worst_model = min(model_bug_counts.items(), key=lambda x: x[1])

    # Calculate union of bugs found (unique findings across all models)
    total_unique_bugs = len(matched_groups)

    # Check if native skills outperformed cross-skill pairings
    # (comparing skill-only criticals vs baseline-only criticals across all models)
    total_skill_only = sum(
        svb["skill_only_critical"]
        for svb in skill_vs_baseline
        if isinstance(svb["skill_only_critical"], int)
    )
    total_baseline_only = sum(
        svb["baseline_only_critical"]
        for svb in skill_vs_baseline
        if isinstance(svb["baseline_only_critical"], int)
    )
    native_wins = total_skill_only > total_baseline_only

    # Build executive summary paragraph
    if best_model[1] > 0:
        summary_parts = [
            f"Across all models, {total_unique_bugs} unique issue(s) were identified, "
            f"with {best_model[0]} performing best ({best_model[1]} finding(s)) and "
            f"{worst_model[0]} performing worst ({worst_model[1]} finding(s)). "
        ]
    else:
        summary_parts = [
            f"Across all models, {total_unique_bugs} unique issue(s) were identified. "
        ]

    summary_parts.append(
        f"The skill-only approach identified {total_skill_only} critical bug(s) the baseline missed, "
        f"while the baseline found {total_baseline_only} critical bug(s) the skill missed. "
    )

    if native_wins:
        summary_parts.append(
            "Native skill configurations outperformed cross-skill pairings on critical coverage."
        )
    elif total_skill_only == total_baseline_only:
        summary_parts.append(
            "Native and cross-skill configurations achieved equivalent critical coverage."
        )
    else:
        summary_parts.append(
            "Cross-skill pairings outperformed native skill configurations on critical coverage."
        )

    lines.append(" ".join(summary_parts))
    lines.append("")

    return "\n".join(lines)
