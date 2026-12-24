# Report Artifacts

Everything in this folder is **generated** — never edit the files directly; edit the generator and re-run it (this README is the only hand-maintained exception). Regeneration commands: see [docs/CONTRIBUTING.md](../docs/CONTRIBUTING.md).

## Current headline results

All judge scores come from one uniform judge — glm5.3 at high reasoning effort — re-applied to every live cell: full judged coverage in every cell, zero judge errors, no mixed judge eras. Every cell, including the deepseek skill column, is measured against the re-distilled skills. The removed model glm5.2 no longer appears.

**Best reviewer model: mistral-small-4-119b** — the volume leader: it finds the most real bugs and has the best average Detection Score, at the cost of being the noisiest reviewer. Full ranking: [cross_matrix.md, Marginal Analysis](cross_matrix.md#marginal-analysis).

**Best skill: deepseek-v4.1-flash's.** Best average Detection Score across reviewers, ahead of glm5.3's and mistral's. Full ranking: [cross_matrix.md, Skill Rankings](cross_matrix.md#skill-rankings-by-column-mean-detection-score).

**Best single pairing: `mistral-small-4-119b` × `deepseek-v4.1-flash`** — it leads on both most bugs found and cleanest Detection Score. See [cross_matrix.md, Verdict](cross_matrix.md#verdict).

**Does the skill help?** It depends on the question:
- On SmallChat criticals, yes: with-skill reviews found criticals the baseline missed more often than the other way around ([comparison.md, Executive Summary](comparison.md#executive-summary)).
- On clean detection, mostly by borrowing: a borrowed skill beat the model's own for most models; no model does best with its own skill ([cross_matrix.md, Verdict](cross_matrix.md#verdict)).
- On sounding like Torvalds, no: every model stays far from his reviews, and the skill multiplies findings that cannot match his fixed set ([blind_comparison.md, Summary Metrics](blind_comparison.md#summary-metrics)).
- On the synthetic exam, the skill clearly helped only qwen3.8-27b; qwen is also the only reviewer that raised false positives ([cross_matrix.md, Synthetic Patch Exam](cross_matrix.md#synthetic-patch-exam)).

## The reports and how they fit together

Each report answers a different question, so they can crown different winners without contradicting each other. Pick the report whose question is yours; the numbers are not comparable across reports.

1. **[comparison.md](comparison.md)** — *does the skill help the model it was written for?* Baseline vs with-skill per model: Detection Score, severity distribution, critical-findings tradeoffs, per-model bug comparison, and the final verdict. On this measure the skill helps: with-skill reviews find criticals the baseline misses more often than the other way around. Start here.
2. **[cross_matrix.md](cross_matrix.md)** — *which model+skill pairing detects best?* Every reviewer model × every skill variant, scored against the ground-truth bugs, with model and skill rankings, severity and category breakdowns, and bug-discovery counts. Its Detection Score weighs bugs found against findings that were not bugs, so volume loses to cleanliness; on this measure borrowed skills beat native ones for most models. Its last section is the Synthetic Patch Exam, a smaller check on four short Python patches.
3. **[blind_comparison.md](blind_comparison.md)** — *do models reproduce what Torvalds actually said on his own patches?* Every finding that is not one of his counts against the model. On this measure all models are far from him, and the skill hurts: it multiplies findings, and extra findings cannot match a fixed target.

The skill makes reviews more assertive and structured. That behaviour gains criticals on a full-codebase review, costs precision where noise is punished, and is the wrong move when the target is one reviewer's exact words.

## File reference

| File | What it is | Generator |
|---|---|---|
| `comparison.md` | Baseline vs with-skill comparison report | `src/torvalds_skill/report/build_comparison.py` |
| `cross_matrix.md` | Cross-model evaluation matrix (5 models × 6 arms) plus the Synthetic Patch Exam section | `src/torvalds_skill/report/cross_render.py` via `scripts/render_cross.py --codebase` |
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
