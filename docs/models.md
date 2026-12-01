# Model Variants

Six model variants generate the skill and soul files. Each has different characteristics based on its training and reasoning style. Variants live in per-model subfolders; the canonical model → folder mapping is in `src/torvalds_skill/skill_paths.py`.

## Regeneration Commands

All variants are generated from the same `data/patterns.json` + `data/calibration.json`. Replace `<model>` and `<variant>` in the commands below (variant = folder name):

```bash
# Skill generation (mode determined by model profile)
python -m torvalds_skill distill --model <model> --out linus-torvalds-skill/<variant>/skill.md

# Soul generation
python -m torvalds_skill soul --model <model> --out soul/<variant>/soul.md
```

Per-model profile settings (`max_tokens`, `review_max_tokens`, `prompt_budget_chars`, `distill_mode`, `reasoning_effort`) come from `src/torvalds_skill/profiles.py` — see [ARCHITECTURE.md](ARCHITECTURE.md) for the current values.

**Wall-clock time**: 2-15 minutes per skill depending on model (reasoning models are slower); 1-15 minutes per soul.

## Model Comparison

Word counts are live values from the current files (recompute with `wc -w`):

| Model | Variant folder | Skill words | Soul words |
|---|---|---|---|
| gpt-oss-120b | `gpt-oss` | 4,525 | 2,980 |
| glm5.2 | `glm5.2` | 9,145 | 7,155 |
| glm5.3 | `glm5.3` | 8,394 | 6,373 |
| deepseek-v4.1-flash | `deepseek-v4.1-flash` | 8,976 | 9,364 |
| mistral-small-4-119b | `mistral` | 4,395 | 3,476 |
| qwen3.8-27b | `qwen` | 4,591 | 6,990 |

**Tradeoffs:**

- **gpt-oss-120b** (balanced, recommended default): best balance between thoroughness and speed. The skill captures all 13 review categories with clear triggers and the soul replicates Torvalds' tone without excessive aggression.
- **glm5.2** (most detailed, reasoning model): the most comprehensive skill, with deeper explanations per trigger and more nuanced escalation rules. Best for complex architecture reviews where reasoning matters more than speed.
- **mistral-small-4-119b** (concise, fast): compact skill files, YAML frontmatter for easier parsing. Ideal for quick checks or fast feedback cycles. Uses `reasoning_effort="low"` during LLM calls to keep reasoning bounded.
- **qwen3.8-27b** (balanced, practical): well-structured skill files with clear triggers and practical examples.
- **glm5.3** and **deepseek-v4.1-flash** (added 2026-11-24): recently integrated variants. Divergence analysis against the original four is pending — see [divergence.md](divergence.md) for the established comparison methodology.

All models reach the same verdicts on critical issues (correctness bugs, API breaks, memory safety). The differences are in depth of explanation and generation speed, not fundamental review quality.

## What you get

**Skill files** (`linus-torvalds-skill/<variant>/skill.md`) — the *rules*: triggers, precedence, definitions. Clean, no profanity.

**Soul files** (`soul/<variant>/soul.md`) — the *persona*: identity, values, voice. **Includes profanity** — replicates Torvalds' actual tone, swearing only when a defect is dangerous or feedback is ignored.

All skills and souls are generated with [regolo.ai](https://regolo.ai) using the six models listed above.

## Review-phase costs

The review pipeline (`src/torvalds_skill/report/run_review.py`) performs 12 LLM calls per full comparison (6 models × 2 arms: with-skill + baseline). Each review processes the codebase in chunks when the prompt exceeds the model's `prompt_budget_chars`. Cost estimation method: parse `report/metrics.jsonl` for recent successful reviews, compute average tokens from word_count × 1.3, apply model pricing from regolo.ai.

Keep the cache enabled (`CACHE_ENABLED=1`, default) to avoid re-reviewing unchanged codebases.

## End-to-End Pipeline Costs

Full regeneration from raw mbox (not including data download):

| Phase | LLM calls | Est. cost | Wall-clock |
|---|---|---|---|
| classify | 0 (rule-based) | $0 | 5 min |
| extract (2000 emails) | 2000 | $2-4 | 2-3 hours |
| cluster | 0 (deterministic) | $0 | 1 min |
| calibrate | 0 (deterministic) | $0 | 1 min |
| distill | 1 (single-call) | $0.02-0.08 | 3-15 min |
| soul | 1 | $0.005-0.015 | 1-15 min |
| review (12 reviews) | 12 | ~$0.50-1.00 | 30-60 min |
| **Total** | ~2022 | **$2.50-5.20** | **3-5 hours** |

**Cost formula**: extract dominates at ~$0.001-0.002 per email. Distill and soul are negligible (<2% of total). Review phase is ~10-15% of total cost.

**Budget optimization**: use `CACHE_ENABLED=1` (default) to skip re-extraction via the unified cache. Cache expires after `CACHE_TTL_HOURS=168h` (7d). Download pre-built data from releases to skip the extract phase entirely (~$3-4 savings).
