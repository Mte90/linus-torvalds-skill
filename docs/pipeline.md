# Pipeline Architecture

This document explains how the torvalds-skill pipeline transforms raw LKML
emails into a language-agnostic code-review skill.

## Overview

```mermaid
flowchart LR
    A["Emails (mbox)<br/>classify — rule-based"] --> B["Moves (JSONL)<br/>extract — LLM/email"]
    B --> C["Samples (JSON)<br/>cluster — stratified"]
    C --> D["Skill (MD)<br/>distill — LLM once"]
    E["calibration.json<br/>calibrate — rule-based"] --> D
```

Five stages, each with a single responsibility:

| Stage | Input | Output | LLM? | Time |
|---|---|---|---|---|
| 1. Classify | `corpus.jsonl` (30,033 emails) | review/non-review flag | No (regex) | seconds |
| 2. Extract | review emails | `moves.jsonl` (38,293 moves) | Yes (1 call/email) | ~2 hours |
| 3. Cluster | `moves.jsonl` | `patterns.json` (350 samples) | No (stratified) | seconds |
| 3b. Calibrate | `moves.jsonl` | `calibration.json` (severity stats) | No (rule-based) | seconds |
| 4. Distill | `patterns.json` + `calibration.json` | `linus-torvalds-skill/<variant>/skill.md` (4,400-9,200 words depending on model) | Yes (1 or 15 calls based on profile) | ~2 min |

## Usage

### Pipeline Orchestrator

```bash
# Run the full pipeline (calibrate → distill → soul → verify → review → comparison → synthetic → cross → stats)
python3 scripts/run_pipeline.py

# Dry-run (show commands without executing)
python3 scripts/run_pipeline.py --dry-run

# Run a single stage
python3 scripts/run_pipeline.py --stage calibrate
python3 scripts/run_pipeline.py --stage distill
python3 scripts/run_pipeline.py --stage review

# Run the full pipeline (legacy: make regen-all)
python3 -m torvalds_skill run --sample 2000 --workers 16

# Run individual stages
python3 -m torvalds_skill classify       # rule-based filter
python3 -m torvalds_skill extract --resume --workers 16   # LLM extraction
python3 -m torvalds_skill cluster        # stratified sampling
python3 scripts/calibrate.py             # severity calibration stats
python3 -m torvalds_skill distill       # generate SKILL.md (loads calibration.json)
python3 -m torvalds_skill soul          # generate soul.md

# Generate a variant skill with a different model (per-model subfolders; see src/torvalds_skill/skill_paths.py)
python3 -m torvalds_skill distill --model glm5.3 --out linus-torvalds-skill/glm5.3/skill.md
python3 -m torvalds_skill distill --model mistral-small-4-119b --out linus-torvalds-skill/mistral/skill.md

# Generate a variant soul with a different model
python3 -m torvalds_skill soul --model glm5.3 --out soul/glm5.3/soul.md
python3 -m torvalds_skill soul --model mistral-small-4-119b --out soul/mistral/soul.md

# Verify quality
python3 scripts/verify_skill.py linus-torvalds-skill/gpt-oss/skill.md
```

### Resume after a crash

```bash
python3 -m torvalds_skill extract --resume --workers 16
```

Extraction checkpoints every 1,000 emails and skips zero-move message IDs from `data/skip_list.json`.

## Stage 1: Classify (`classify.py`)

**Purpose:** filter announcements from actual reviews.

Rule-based, no LLM. Three filters:

1. **Author filter** — only Linus Torvalds' messages (applied at fetch time).
2. **Git-pull filter** — regex `\[\s*GIT\s+PULL\s*\]` catches all variants.
3. **Zero-move filter** — subjects matching `PATCH`, `RFC`, or generic `Re:`
   are pre-filtered because they overwhelmingly produce zero review moves.

**Output:** each email in `corpus.jsonl` gets a `is_review` boolean.

**Skip list:** `data/skip_list.json` persists message IDs that produced zero
moves in previous runs. On `--resume`, these are skipped entirely, saving
thousands of API calls.

## Stage 2: Extract (`extract.py`)

**Purpose:** extract structured review moves from each email.

**One email = one LLM call.** Batching was tested and rejected:

| Batch size | Move loss | Verdict |
|---|---|---|
| 1 (sequential) | 0% | ✅ baseline |
| 2 | 18% | ❌ rejected |
| 3 | 38.5% | ❌ rejected |
| 5 | 46% | ❌ rejected |

The gpt-oss-120b model suffers attention drift after the second email in a
batch, silently dropping moves. Sequential extraction is mandatory.

**Concurrency:** 16 parallel workers, each making one sequential call. Jittered
retries (0.5-2s) and batched future submission prevent thundering-herd 429s. Uses `concurrent.futures.ThreadPoolExecutor` for parallel extraction.

**Checkpointing:** every 1,000 emails, progress is written to
`data/checkpoint.jsonl`. On crash:

```bash
python -m torvalds_skill extract --resume
```

resumes from the last checkpoint, skipping both done IDs and the skip list.

**Output:** `data/moves.jsonl` — one JSON object per email, containing:

```json
{
  "email_message_id": "<abc@example.com>",
  "moves": [
    {
      "category": "correctness",
      "severity": "reject",
      "trigger": "the patch silently corrupts state on 32-bit systems",
      "principle": "never introduce silent data corruption",
      "quote": "this is broken on 32-bit, period"
    }
  ]
}
```

## Stage 3: Cluster (`cluster.py`)

**Purpose:** reduce 38,293 moves to 350 representative samples for the LLM.

**Why not cluster semantically?** Lexical Jaccard was tried first — it
fragmented badly (7,434 clusters at threshold 0.35, mostly singletons).
Embedding-based cosine similarity was considered but adds an API dependency
for marginal gain. The distill LLM is better at semantic grouping than any
pre-clustering step.

**Stratified sampling** by `category × severity × year`:

- 13 categories × ~25 samples = 350 total (297 email + 53 interview)
- Within each stratum, samples are drawn evenly across years (2002-2026) to
  avoid recency bias
- This guarantees the LLM sees the full range of Torvalds' review style

**Output:** `data/patterns.json` — a list of 350 entries (297 from emails, 53 from interviews):

```json
[
  {
    "category": "correctness",
    "severity": "reject",
    "trigger": "...",
    "principle": "...",
    "quote": "...",
    "source": "email"
  },
  ...
]
```

## Stage 3b: Calibrate (`scripts/calibrate.py`)

**Purpose:** compute data-driven severity statistics from the full moves corpus.

Rule-based, no LLM. Reads `data/moves.jsonl` and produces
`data/calibration.json` containing:

- **P(severity | category)** — probability of each severity level given a
  category. Key findings from 38,293 moves:
  - Security: 59% rejected (highest reject rate)
  - Style: 36% nitpicked, only 13% rejected
  - Error-handling: 58% request-changes
- **Category distribution** — move counts per category
- **Temporal trends** — severity distribution over time (2002-2026)

**Output:** `data/calibration.json`, loaded by `distill.py` and injected into
the LLM prompt as "Severity Calibration" and "Severity Decision Tree" sections.

```bash
python3 scripts/calibrate.py
```

## Interview pipeline

Interview transcripts (TED talks, conference Q&As, magazine interviews) are processed through the same stages as emails:

1. **Fetch** — `interviews` command downloads transcripts from configured URLs in `data/interview_sources.json` (67 sources)
2. **Classify** — `classify-interviews` filters transcripts by relevance
3. **Extract** — `extract-interviews` extracts review moves via LLM (one call per transcript)
4. **Cluster** — `cluster-interviews` merges interview moves with email moves in `patterns.json`
5. **Calibrate** — `calibrate-interviews` merges interview severity stats into `calibration.json`

```bash
python3 -m torvalds_skill interviews              # fetch transcripts
python3 -m torvalds_skill interviews-pipeline      # full pipeline
```

Interview-derived moves (53) are merged with email moves (38,293) in `patterns.json` (350 samples: 297 email + 53 interview). Both skill and soul generation consume the merged patterns.

## Stage 4: Distill (`distill.py`)

**Purpose:** one LLM call turns 350 samples + calibration data into a SKILL.md.

## Caching

All LLM stages (extract, distill, review) use a unified disk-backed cache with deterministic keys.

### Cache key format

Key = `SHA(stage + model + prompt_hash + params_hash)`

Where:
- **stage**: `extract`, `distill`, or `review` (different stages produce different outputs)
- **model**: Model name (different models = different outputs)
- **prompt_hash**: SHA-256 of the full prompt text
- **params_hash**: SHA-256 of serialized parameters (temperature, max_tokens, etc.)

**Rationale:** Every element that affects output is included in the key. Different settings (e.g., `max_tokens=500` vs `max_tokens=1000`) produce different keys, preventing stale outputs.

### Cache configuration

| Variable | Default | Description |
|---|---|---|
| `CACHE_ENABLED` | `1` | Set to `0` to bypass all caching |
| `CACHE_PATH` | `data/unified_cache.jsonl` | Unified cache file location |
| `CACHE_TTL_HOURS` | `168` (7d) | Cache TTL in hours |

### TTL decision

Content-hash keys make time-based expiry redundant for correctness—a key only returns valid results if inputs match exactly. The 7-day default TTL is a practical cleanup window, not a correctness requirement. Override via `CACHE_TTL_HOURS` env var.

### CLI cache commands

```bash
# View cache statistics
python -m torvalds_skill cache stats

# Clear all cache entries
python -m torvalds_skill cache clear

# Compact cache (remove expired + dedupe)
python -m torvalds_skill cache compact
```

### Cache bypass

Use `--no-cache` flag on extract stage or set `CACHE_ENABLED=0`:
```bash
python -m torvalds_skill extract --no-cache --workers 16
CACHE_ENABLED=0 python -m torvalds_skill extract --workers 16
```

### Cache invalidation

Content-hash keys ensure different inputs never return stale outputs. To force re-extraction:
1. Clear the cache: `python -m torvalds_skill cache clear`
2. Or change input parameters (different prompt, model, temperature, etc.)

### File format

Cache entries are stored as JSONL:
```json
{"key": "<sha256>", "response": "<raw LLM output>", "ts": <unix_timestamp>}
```

Corrupt last lines are gracefully skipped on load. Thread-safe with file locking for writes.

**Prompt structure:**

1. **Four qualities of review rules** — every trigger must be one of:
   - `invariant-true`: condition that MUST always be true
   - `invariant-false`: condition that MUST NEVER be true
   - `precedence-rule`: explicit ordering when rules conflict
   - `general-guideline`: concrete, detectable pattern

2. **Precedence chain** — Correctness > Performance > Complexity > Style > API stability

3. **Concrete definitions** — bug, hack/workaround, patch, non-negotiable,
   recoverable error, API contract

4. **Language agnosticism** — forbidden-terms list removes C/kernel APIs
   (BUG_ON, READ_ONCE, copy_to_user, etc.); translation table maps remaining
   kernel-specific phrasing to neutral equivalents. Verbatim quotes are exempt.

5. **Forbidden-terms list** — enforced via post-generation grep. Only verbatim
   quotes may contain language-specific tokens.

6. **Severity calibration** — `calibration.json` is loaded and formatted into
   "Severity Calibration" and "Severity Decision Tree" sections appended to the
   prompt. This gives the LLM corpus-derived statistics so generated reviews
   match Linus' actual severity distribution.

**SSE streaming:** GLM5.2 is a reasoning model that spends minutes on internal
thought. Streaming keeps the connection alive (one token delta = one heartbeat).
Request timeout is 600s for GLM5.2, 120s for others. GLM5.2 also requires
`max_tokens` ≤ 16000.

**Output:** `linus-torvalds-skill/<variant>/skill.md` with:
- YAML frontmatter (name, description, metadata)
- Reviewer Mindset
- Review Triggers (13 themes, each with typed rules)
- Precedence and Priorities (with example)
- Key Definitions
- Voice and Tone
- Severity Calibration
- Severity Decision Tree
- Quick Reference Checklist

## Skill variants

Six variants generated from the same `patterns.json` + `calibration.json`, one per model, in per-model subfolders. See [docs/models.md](models.md) for the canonical variant table, word counts, token costs, and regeneration commands.

```bash
# Generate a variant (per-model subfolders; see src/torvalds_skill/skill_paths.py)
python -m torvalds_skill distill --model glm5.3 --out linus-torvalds-skill/glm5.3/skill.md
```

## Soul generation (`soul.py`)

A **soul document** defines the AI's persona, values, and voice — not its rules.
The soul generator uses the same `patterns.json` but a different system prompt
focused on identity, decision hierarchy, and communication style.

Six variants generated from the same `patterns.json`. See [docs/models.md](models.md) for the canonical soul variant table and word counts.

```bash
python -m torvalds_skill soul
python -m torvalds_skill soul --model glm5.3 --out soul/glm5.3/soul.md
python -m torvalds_skill soul --model mistral-small-4-119b --out soul/mistral/soul.md
```

Output: `soul/<variant>/soul.md` — includes Identity, Operating Principles, Decision Patterns, Review Workflow, Communication Style, Emergent Hierarchy, Interlocutor Model, Escalation Rules, Error Gravity, Anti-Soul, Voices, and Insult Vocabulary sections.

## Verification (`verify_skill.py`)

Checks:
- File non-empty
- Word count in range (1,500-10,000)
- Required sections present (Reviewer Mindset, Review Triggers, Precedence and
  Priorities, Key Definitions, Voice and Tone, Severity Calibration,
  Severity Decision Tree, Quick Reference Checklist)
- Real quotes (20+ char quoted strings)
- No placeholder/TODO/stub text
- No forbidden C/kernel terms outside quotes
- Category coverage (10/13)
- Severity levels (4/4)

```bash
python scripts/verify_skill.py linus-torvalds-skill/gpt-oss/skill.md
```

## Validation (`validate.py`)

Validates data integrity at each pipeline stage:

```bash
python3 -m torvalds_skill validate
```

Checks:
- `moves.jsonl` — schema conformance (required fields, valid categories, valid severities)
- `patterns.json` — sample count, category coverage
- `calibration.json` — category statistics present
- `skip_list.json` — format validity

## Evaluation (`scripts/run_eval.py`)

Measures whether a skill improves a model's bug-finding ability on the SmallChat codebase. This is pure measurement: no training, no fine-tuning. The harness runs one full review of the codebase per (model, skill) pairing and matches the findings against ground-truth bugs.

**Inputs**

- `antirez/smallchat` cloned at run time (default location `/tmp/smallchat`)
- Ground truth: `data/benchmark.jsonl` (43 real bugs), schema documented in `data/benchmark.schema.json`
- Model profiles from `src/torvalds_skill/profiles.py`; API credentials from the environment (same contract as the review pipeline)

**Per-record flow**

1. `build_codebase_prompt` injects the skill text into the review prompt
2. **Budget gate**: if `len(prompt) > profile.prompt_budget_chars`, the single-call path is skipped and the review runs per-file chunked (`_run_chunked_review`) — this prevents reasoning-overflow failures on large prompts
3. Model call via `torvalds_skill.report.llm_review.call_llm` (cache-aware; SIGALRM wall-clock timeout in the main thread, per-read socket timeout in worker threads)
4. `parse_findings_from_review` extracts structured findings; `check_refused` detects refusals
5. Findings are matched to ground-truth bugs; unmatched findings become new-bug candidates
6. `score_finding_with_judge` scores each finding (robust JSON extraction with retry; failures are recorded as `judge_error` and rescored on the next run)
7. The record is appended to the output file

**Chunked fallback**

If a model repeatedly returns a `reasoning_only` response (all budget spent on chain-of-thought, no content), `run_model_on_codebase` falls back to `_run_chunked_review`, which reviews each source file separately and merges the findings.

**Resume safety**

Each launch loads existing `(model, skill)` keys and skips completed pairs. Failed calls return `None` and are not written, so the next run retries them.

**Flags**

```bash
# Full run: all models, all skills (diagonal + cross) — writes data/eval_results_codebase.jsonl
python3 scripts/run_eval.py

# Cross arm only (off-diagonal model×skill pairs)
python3 scripts/run_eval.py --cross

# Baseline arm only (model with no skill)
python3 scripts/run_eval.py --baseline

# Read-only completion table (no API calls)
python3 scripts/run_eval.py --status

# Limit to specific models/skills
python3 scripts/run_eval.py --cross --models glm5.3 --skills mistral-small-4-119b,deepseek-v4.1-flash
```

| Flag | Effect |
|---|---|
| `--cross` | Evaluate off-diagonal model×skill pairs |
| `--baseline` | Run only the no-skill arm (`skill='none'`) |
| `--models <m1,m2>` | Restrict to a subset of reviewer models |
| `--skills <s1,s2>` | Restrict to a subset of skill variants (cross mode) |
| `--out <path>` | Output JSONL path (default `data/eval_results_codebase.jsonl`) |
| `--status` | Print completion table, make no API calls |
| `--force` | Re-evaluate all pairs, ignoring the resume index |
| `--judge-model <m>` | Score findings with a fixed external judge instead of self-judging |
| `--stamp-judge-model <m>` | Record the judge on records that lack a `judge_model` field, without re-judging |
| `--no-judge` | Offline mode: skip judging, return zero scores (for tests without API key) |
| `--repetitions <n>` | Run each pairing `n` times; each repetition is a separate record |
| `--codebase` | Deprecated no-op: codebase mode is now the default |

**Rendering**

```bash
# 6-model × 7-arm matrix (6 skills + baseline) — matches the published report
PYTHONPATH=src python3 scripts/render_cross.py --codebase

# Render a report that admits it was produced from a contaminated run
PYTHONPATH=src python3 scripts/render_cross.py --codebase --eval-provenance pre-decontamination
```

| Flag | Effect |
|---|---|
| `--eval-provenance` | Which reviewer-prompt version produced the results (`decontaminated` default, or `pre-decontamination`). Stated in the report header, so a report cannot claim clean data when it was rendered from a contaminated run |

Outputs: `report/cross_matrix.md` (cross-model matrix with Detection Score, severity and category breakdowns, and mermaid charts). Long-running eval logs go to `/tmp/` (for example `/tmp/eval_cross_run3.log`), not `report/`.

## Synthetic patch exam (`src/torvalds_skill/report/synthetic_review.py`)

A second, smaller check next to the SmallChat evaluation. Four short Python patches, each with a stated contract, are reviewed by every model with no skill and with each skill variant (6 models × 7 arms × 4 cases). Two patches carry a seeded regression, one carries a defect found while the experiment was built, and one is a clean control. One answer per cell makes it a smoke test, not a replacement for the cross matrix.

**Inputs**

- `data/synthetic_review/cases.json` and `control.json`: the patches with their contracts
- `data/synthetic_review/grading_key.json` and `grading_addendum.json`: the rubric and the expected finding per case; the addendum supersedes the key for the cases it lists
- Model profiles from `src/torvalds_skill/profiles.py`; API credentials from the environment, under the same contract as the review pipeline; the unified cache is disabled for the run

**Per-cell flow**

1. `make_prompt` gives the reviewer the contract, the original file and the patch; the skill arm adds the skill text
2. The answer comes from `torvalds_skill.report.llm_review.call_llm`, one cell at a time on the main thread
3. A judge model (`glm5.3` by default, `--judge-model`) grades the answer against the key: `full`, `partial` or `miss` on a defective case, `clean` or `false_positive` on the control, plus a count of false positives
4. The record is written to `data/synthetic_review/results.jsonl`, one per cell, with the SHA-256 of the prompt and of the skill text

**Resume safety**

A cell is reused when its record carries the current prompt hash, a successful answer and a valid verdict. Everything else is repeated on the next run: a failed answer, a missing verdict, or any cell whose skill text changed. The no-skill arm never changes, so a skill regeneration only repeats the with-skill cells of that skill. The exit status is 0 only when every cell of the selected grid is complete.

**Flags**

```bash
# Full grid
python3 src/torvalds_skill/report/synthetic_review.py

# Restrict the grid
python3 src/torvalds_skill/report/synthetic_review.py --models glm5.3 --skills none,deepseek-v4.1-flash

# Judge the hand-graded reference answers and print the agreement
python3 src/torvalds_skill/report/synthetic_review.py --check-judge
```

| Flag | Effect |
|---|---|
| `--models <m1,m2>` | Restrict the reviewer models; unknown names are rejected |
| `--skills <s1,s2>` | Restrict the skill variants; `none` is the no-skill arm |
| `--judge-model <m>` | Judge model (default `glm5.3`); cells already graded by another judge are graded again |
| `--out <path>` | Results file (default `data/synthetic_review/results.jsonl`) |
| `--check-judge` | Grade the 48 reference answers and print a hand-grade-by-judge-grade table and the disagreements (48 judge calls) |
| `--backend codex` | Drive the Codex CLI instead of the API (see below) |

**Cost and prerequisites**

The first full run makes 168 review calls and 168 judge calls, all on short prompts. `--check-judge` first verifies that the reference manifests in `data/synthetic_review/reference/` still match the exam files and the skill text at the recorded commit. With no API key the runner exits before the first call.

**Pipeline stages**

`scripts/run_pipeline.py` runs two stages between `comparison` and `stats`: `synthetic` (the runner above) and `cross` (`python3 scripts/render_cross.py --codebase`), which writes the Synthetic Patch Exam section into `report/cross_matrix.md` through `src/torvalds_skill/report/synthetic_render.py`. Until the exam has run, that section says so and names the command. The cross stage stops with an error until `python3 scripts/run_eval.py` has produced `data/eval_results_codebase.jsonl`.

**Optional Codex backend**

`--backend codex --models <m1,m2> --out <path>` sends the same prompts through the Codex CLI (`src/torvalds_skill/report/synthetic_codex.py`), which must be installed and logged in. It needs `--models` and an `--out` different from the default results file, and its records stay out of the cross matrix. The pipeline never uses this backend and works without the CLI.

## Data flow

```mermaid
flowchart TD
    A["data/lkml.mbox<br/>192 MB, 31,397 emails"] -->|convert| B["data/corpus.jsonl<br/>30,033 review emails"]
    B -->|extract| C["data/moves.jsonl<br/>~12 MB, 38,293 review moves"]
    C -->|cluster| D["data/patterns.json<br/>350 samples (297 email + 53 interview)"]
    C -->|calibrate| E["data/calibration.json"]
    D -->|distill| F["linus-torvalds-skill/<variant>/skill.md<br/>(6 model variants)"]
    E -->|distill| F
    F -->|soul| G["soul/<variant>/soul.md<br/>(6 model variants)"]
```

## Configuration

### Connection settings

| Env var | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` / `REGOLO_API_KEY` / `LLM_API_KEY` | (required) | API key (first set wins) |
| `OPENAI_BASE_URL` / `LLM_HOST` | `https://api.regolo.ai/v1` | LLM API endpoint (first set wins) |
| `LLM_MODEL` | `gpt-oss-120b` | Default model |
| `LLM_MAX_RETRIES` | `3` | Retry count on 429/5xx |

### Caching

| Env var | Default | Purpose |
|---|---|---|
| `CACHE_PATH` | `data/unified_cache.jsonl` | Cache file for LLM responses |
| `CACHE_TTL_HOURS` | `168` | Cache TTL in hours (7 days) |
| `CACHE_ENABLED` | `1` | Set to `0` to bypass unified cache |

CLI flags override env vars:

```bash
python -m torvalds_skill distill --model glm5.3 --out custom.md
python -m torvalds_skill soul --model mistral-small-4-119b --out soul/mistral/soul.md
```

## Resume and recovery

| Stage | Resume | Command |
|---|---|---|
| Extract | Yes | `python -m torvalds_skill extract --resume` |
| Interview extract | Yes | `python -m torvalds_skill extract-interviews --resume` |
| Cluster | No (idempotent) | re-run `python -m torvalds_skill cluster` |
| Calibrate | No (idempotent) | re-run `python3 scripts/calibrate.py` |
| Distill | No (one call) | re-run `python -m torvalds_skill distill` |

Extract resume skips:
1. Message IDs in `data/checkpoint.jsonl` (already processed)
2. Message IDs in `data/skip_list.json` (produced zero moves)

## Severity mapping

The pipeline uses two independent severity scales that must be mapped when comparing model outputs to ground truth.

### Model self-reported severities

When a model generates a finding, it assigns a severity from its own vocabulary:

| Model severity | Meaning |
|---|---|
| `reject` | Critical bug — must be fixed |
| `request-changes` | Significant issue — should be fixed |
| `nitpick` | Minor concern — nice to have |
| `uncertain` | Ambiguous — needs human review |

These are produced by the skill prompt during the **review stage** (either `run_eval.py` or the review pipeline).

### Ground-truth severities

Ground-truth bugs in `data/eval_diffs.jsonl` have severities defined in `src/torvalds_skill/severity.py`:

| Ground-truth severity | Meaning |
|---|---|
| `CRITICAL` | Silent data corruption, security flaw, use-after-free |
| `HIGH` | Logic error, resource leak, API misuse |
| `MEDIUM` | Performance issue, edge case bug |
| `LOW` | Style violation, minor inefficiency |

These are authored when creating the eval diffs.

### Cross-scale mapping for comparisons

When matching findings to bugs (in `match_finding_to_bug` and `compute_cell_metrics`), the pipeline uses this mapping:

| Model severity | Ground-truth severity | Rationale |
|---|---|---|
| `reject` | `CRITICAL` | Both indicate show-stopper defects |
| `request-changes` | `HIGH` | Significant but not catastrophic |
| `nitpick` | `MEDIUM` / `LOW` | Context-dependent, mapped conservatively |
| `uncertain` | (no mapping) | Uncertain findings do not count as matches |

This mapping is applied during **evaluation** when computing precision, recall, and Detection Score. The mapping is one-way: model severity → ground-truth severity, not the reverse.

### Where each scale is produced

| Scale | Production point | Consumer |
|---|---|---|
| Model severity | Skill prompt → model response | `parse_findings_from_review` in `run_eval.py` |
| Ground-truth severity | `eval_diffs.jsonl` authoring | `match_finding_to_bug` in `matching.py` |
| Cross-scale mapping | `severity.py` | `compute_cell_metrics` in `render_cross.py` |
