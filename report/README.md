# Report Artifacts

Everything in this folder is **generated** — never edit the files directly; edit the generator and re-run it (this README is the only hand-maintained exception). Regeneration commands: see [docs/CONTRIBUTING.md](../docs/CONTRIBUTING.md).

## What to read first

1. **[comparison.md](comparison.md)** — answers *"does the skill help or hurt each model?"* Baseline vs with-skill per model: Detection Score, severity distribution, critical-findings tradeoffs, per-model bug comparison, and the final verdict. Start here.
2. **[cross_matrix.md](cross_matrix.md)** — answers *"which model+skill combination detects bugs best?"* Every reviewer model × every skill variant, scored against 43 ground-truth bugs. Contains model and skill rankings, severity and category breakdowns, and bug-discovery counts. Its last section is the Synthetic Patch Exam, a smaller check on four short Python patches.
3. **[blind_comparison.md](blind_comparison.md)** — models vs Linus Torvalds' actual reviews on the same 11 patches (with and without the skill).
4. **[before_after.md](before_after.md)** — the era-closing comparison: old skills (2026-12-11) vs re-distilled skills (2026-12-23), reviewer and skill rankings, best pairing, blind volumes, caveats, and reproduction commands.

## How the three reports fit together

Each report answers a different question, so they can crown different winners without contradicting each other.

1. **[comparison.md](comparison.md)** asks: does the skill help the model it was written for? It compares each model's baseline review with its with-skill review and counts critical bugs. On this measure the skill helps: with-skill reviews find criticals the baseline misses more often than the other way around (see its Executive Summary).
2. **[cross_matrix.md](cross_matrix.md)** asks: which model+skill pairing detects best? Its Detection Score weighs bugs found against findings that were not bugs, so volume loses to cleanliness. On this measure borrowed skills beat native ones for most models, and the pairing with the most bugs is not the pairing with the best score.
3. **[blind_comparison.md](blind_comparison.md)** asks: do models reproduce what Torvalds actually said on his own patches? Every finding that is not one of his counts against the model. On this measure all models are far from him, and the skill hurts: it multiplies findings, and extra findings cannot match a fixed target.

The skill makes reviews more assertive and structured. That behaviour gains criticals on a full-codebase review, costs precision where noise is punished, and is the wrong move when the target is one reviewer's exact words. Pick the report whose question is yours; the numbers are not comparable across reports.

## Current headline results

All judge scores below come from one uniform judge — glm5.3 at high reasoning effort — re-applied to every live cell on 2026-12-23: full judged coverage (n/n) in every cell, zero judge errors, no mixed judge eras. The removed model glm5.2 no longer appears.

**Best reviewer model: mistral-small-4-119b.** It found the most real bugs (14 of 43 across its skills) and has the best average Detection Score (0.22). It is also the noisiest reviewer: its wins come with the most findings that were not bugs. ([cross_matrix.md, Marginal Analysis](cross_matrix.md#marginal-analysis))

Reviewer ranking by average Detection Score ([cross_matrix.md, Marginal Analysis](cross_matrix.md#marginal-analysis)):

1. mistral-small-4-119b — 0.22, the volume leader
2. glm5.3 — 0.17, the strongest all-rounder
3. deepseek-v4.1-flash — 0.14
4. gpt-oss-120b — 0.09
5. qwen3.8-27b — 0.05

**Best skill: deepseek-v4.1-flash's.** Best average Detection Score across reviewers (0.17), ahead of glm5.3's (0.15) and mistral's (0.14). Caveat: every deepseek evaluation number was measured against the superseded 2026-12-11 deepseek skill, re-distilled only after its eval ran. ([cross_matrix.md, Skill Rankings](cross_matrix.md#skill-rankings-by-column-mean-detection-score))

**Best single pairing.** `mistral-small-4-119b` × `deepseek-v4.1-flash` leads on both counts: most bugs found (8 of 43) and cleanest Detection Score (0.25). ([cross_matrix.md, Verdict](cross_matrix.md#verdict))

**Does the skill help?** It depends on the question:
- On SmallChat criticals, yes: with-skill reviews found 13 criticals the baseline missed, against 8 the other way ([comparison.md, Executive Summary](comparison.md#executive-summary)).
- On clean detection, mostly by borrowing: a borrowed skill beat the model's own for 4 of 5 models; no model does best with its own skill ([cross_matrix.md, Verdict](cross_matrix.md#verdict)).
- On sounding like Torvalds, no: every model stays far from his reviews, and the skill multiplies findings that cannot match his fixed set ([blind_comparison.md, Summary Metrics](blind_comparison.md#summary-metrics)).
- On the four synthetic cases (exam last run 2026-12-11, before the re-distill — rerun pending), the skill clearly helped only qwen3.8-27b and slightly hurt gpt-oss-120b and mistral with several skills; no model raised a false positive anywhere ([cross_matrix.md, Synthetic Patch Exam](cross_matrix.md#synthetic-patch-exam)).

## File reference

| File | What it is | Generator |
|---|---|---|
| `comparison.md` | Baseline vs with-skill comparison report | `src/torvalds_skill/report/build_comparison.py` |
| `cross_matrix.md` | Cross-model evaluation matrix (5 models × 6 arms) plus the Synthetic Patch Exam section | `src/torvalds_skill/report/cross_render.py` via `scripts/render_cross.py --codebase` |
| `data/synthetic_review/` | Synthetic patch exam: the exercises and answer key, the reference answers with hand grades, and `results.jsonl` | `src/torvalds_skill/report/synthetic_review.py` (results only; the rest is evidence) |
| `review-<model>.md` | With-skill code review of SmallChat, one per model | `src/torvalds_skill/report/run_review.py` |
| `baseline/review-baseline-<model>.md` | Same reviews without the skill (baseline arm) | `src/torvalds_skill/report/run_review.py` |
| `blind_comparison.md` | Blind comparison against Torvalds' real reviews | `scripts/compare_blind_reviews.py` |
| `before_after.md` | Old-skill vs re-distilled-skill era comparison (hand-maintained, like this README) | written from the sources listed in its own reproduction section |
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
