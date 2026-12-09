# Report Artifacts

Everything in this folder is **generated** — never edit the files directly; edit the generator and re-run it (this README is the only hand-maintained exception). Regeneration commands: see [docs/CONTRIBUTING.md](../docs/CONTRIBUTING.md).

## What to read first

1. **[comparison.md](comparison.md)** — answers *"does the skill help or hurt each model?"* Baseline vs with-skill per model: Detection Score, severity distribution, critical-findings tradeoffs, per-model bug comparison, and the final verdict. Start here.
2. **[cross_matrix.md](cross_matrix.md)** — answers *"which model+skill combination detects bugs best?"* Every reviewer model × every skill variant, scored against 43 ground-truth bugs. Contains model and skill rankings, severity and category breakdowns, and bug-discovery counts. Its last section is the Synthetic Patch Exam, a smaller check on four short Python patches.
3. **[blind_comparison.md](blind_comparison.md)** — models vs Linus Torvalds' actual reviews on the same 11 patches (with and without the skill).

## File reference

| File | What it is | Generator |
|---|---|---|
| `comparison.md` | Baseline vs with-skill comparison report | `src/torvalds_skill/report/build_comparison.py` |
| `cross_matrix.md` | Cross-model evaluation matrix (6 models × 7 arms) plus the Synthetic Patch Exam section | `scripts/render_cross.py --codebase` |
| `data/synthetic_review/` | Synthetic patch exam: the exercises and answer key, the reference answers with hand grades, and `results.jsonl` | `src/torvalds_skill/report/synthetic_review.py` (results only; the rest is evidence) |
| `review-<model>.md` | With-skill code review of SmallChat, one per model | `src/torvalds_skill/report/run_review.py` |
| `baseline/review-baseline-<model>.md` | Same reviews without the skill (baseline arm) | `src/torvalds_skill/report/run_review.py` |
| `blind_comparison.md` | Blind comparison against Torvalds' real reviews | `scripts/compare_blind_reviews.py` |
| `benchmark_matches.json` | Which findings matched which ground-truth bugs | `src/torvalds_skill/report/build_comparison.py` |
| `metrics.jsonl` | Per-review timing and size metrics | `src/torvalds_skill/report/run_review.py` |
| `decisions.jsonl` | Pipeline audit log (one JSON line per pipeline decision) | `src/torvalds_skill/audit.py` |
| `chunks/`, `baseline/chunks/` | Per-file review chunks for prompts that exceed a model's `prompt_budget_chars` | `src/torvalds_skill/report/run_review.py` |

## How to read the numbers

- **DS (Detection Score)** is the primary metric: harmonic mean of precision and recall against ground-truth bug matches. It drives every ranking. Judge scores are one model's opinion of review quality — use them to break ties, not to rank.
- **Bar colors in the charts**: light blue = baseline, dark blue = with-skill; red/orange/yellow/green = CRITICAL/HIGH/MEDIUM/LOW; blue = models, green = skills, orange = distinct bugs found.
- **Row-mean vs column-mean** in `cross_matrix.md`: row-mean DS averages one reviewing model across all skills; column-mean DS averages one skill across all models that used it.
- **Native pairing**: a model reviewing with its own skill (`A × A`).
- **Synthetic Patch Exam cells** read `k/n [fp]`: correct answers out of the exam cases for one reviewer model with one skill, with the false positives the judge counted in brackets. The `none` column is the same model with no skill, the baseline.

## Provenance

The `.prompt` and `.log` files next to some reviews are run intermediates (the exact prompt sent, the run log). The `data/` files backing every number (`eval_results_codebase.jsonl`, `benchmark.jsonl`, `synthetic_review/results.jsonl`) are described in [docs/pipeline.md](../docs/pipeline.md).
