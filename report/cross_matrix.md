# Cross-Model Evaluation Matrix

Diagonal data from `data/eval_results.jsonl`, cross-data from `data/eval_results_cross.jsonl`.

Dataset: 45 diff scenarios = 25 buggy, 15 clean (no findings expected), 5 refuse-to-conclude (correct answer is uncertainty).

Judge: GLM5.2, a fixed external model applied at generation time (`--judge-model`). It also reviews here, so judge scores may carry self-preference.

> **Evaluation provenance:** the reviewer prompt carried only the code under review, never the ground-truth bug list (enforced by regression tests in [tests/test_eval.py](tests/test_eval.py)). Every number below therefore measures detection, not transcription.

## About this report

This report answers: **which model+skill combination detects bugs best?** It is a cross-model evaluation on 45 synthetic diffs.

Three roles are at play:

1. **Reviewer model** — the model that reads the code and produces findings. It determines *which* bugs are found and drives the true-positive count.
2. **Skill** — the prompt/skill applied to the reviewer. It influences precision (false-positive rate) but rarely changes which bugs are detected.
3. **Judge model** — scores the *quality* of each review on four axes (accuracy, prioritization, justification, actionability). The judge does **not** affect the Detection Score, true positives, recall, or precision. It can be disabled with `--no-judge`.

A pairing is written `A × B`: reviewer model `A` reads the code using the skill written by `B`. `A × A` is the native pairing. For baseline-vs-skill analysis (does the skill help or hurt each model?), see [report/comparison.md](report/comparison.md).

## Verdict

A **pairing** is one reviewer model plus one skill, written `A × B`: reviewer `A` reads the code using the skill written by `B`. `A × A` is the **native** pairing, where a model uses its own skill.

**Most bugs found**

- `qwen3.8-27b` × `qwen3.8-27b` — **24 of 25** real bugs. 143 findings: 24 matched a real bug, 53 were a duplicate, 66 matched nothing.

**Cleanest review (Detection Score)**

Detection Score weighs bugs found against findings that were not bugs, so a review that buries real bugs in noise scores lower than its bug count suggests.

- Highest: `gpt-oss-120b` × `glm5.2` — 0.43, from 67 findings: 20 matched a real bug, 17 were a duplicate, 30 matched nothing.
- The bug-count leader lands lower (143 findings: 24 matched a real bug, 53 were a duplicate, 66 matched nothing) because it pays for the extra bugs with more wrong findings.

**Best-written review (judge score)**

A separate judge model (GLM5.2) rates the write-up for clarity, prioritisation, justification and actionability. It never checks whether a finding is a real bug, so a well-argued review of nothing scores well.

- Highest: `qwen3.8-27b` × `qwen3.8-27b` *(native)* — 1.6/2, while finding 24 of 25 real bugs.

**Most serious bugs**

Serious bugs are the ones marked `reject`-severity: a reviewer would block a merge over them.

- Tied at **2** bugs across 4 pairings — `mistral-small-4-119b` × {`mistral-small-4-119b`}; `qwen3.8-27b` × {`qwen3.8-27b`}; `gpt-oss-120b` × {`glm5.2`, `mistral-small-4-119b`}.

**Across the whole matrix**

- Best reviewer, counting every bug it found with any of its skills: `qwen3.8-27b` — **24 of 25** (96%). This rewards breadth, so a noisy reviewer can win here.
- Best skill, counting every bug any reviewer found while using it: `qwen3.8-27b` — **24 of 25** (96%).
- Consensus over 4 models: 11 bugs found by all of them (easy to spot), 1 by exactly one (contestable), 1 by none.

**Native skill or a borrowed one**

Delta = the model's own skill minus the average of its three borrowed skills. Negative means borrowing another model's skill scored better.

- Borrowed skills beat the native one for all 1 models. Widest gap: `gpt-oss-120b` — own skill 0.35 vs borrowed 0.43.
- Best skill per model: 3 of 4 models do best with their own skill, 1 with a borrowed one.

**How much to trust this:** 25 bugs is a small sample: one extra bug moves Detection Score by about 0.04, so gaps under ~0.05 are ties.

Baseline-vs-skill (does a skill help or hurt a model at all?) is in [report/comparison.md](report/comparison.md). The two reports use different datasets, so do not compare numbers across them.


---

## Overview Matrix

Rows = skill applied to the reviewer; columns = reviewer model. Each cell shows Detection Score (DS). `*(native)*` marks diagonal pairings (model == skill). The highest DS in the matrix is shown in **bold** with a ★.

**Note**: n=45 scenarios (25 buggy), 1 run per cell; intra-skill Detection Score differences of ~0.03 are not significant.

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| **glm5.2** | DS=0.30 *(native)* | **DS=0.43 ★** | — | — |
| **gpt-oss-120b** | — | DS=0.35 *(native)* | — | — |
| **mistral-small-4-119b** | — | DS=0.43 | DS=0.33 *(native)* | — |
| **qwen3.8-27b** | — | — | — | DS=0.29 *(native)* |
| **No skill (baseline)** | DS=0.30 | DS=0.40 | DS=0.30 | DS=0.31 |


### Judge Score Matrix (J, 0-2 scale)

Rows = skill applied, columns = reviewer model. Judge scores only (J, 0–2 scale). The highest J in the matrix is shown in **bold** with a ★. Note: J does not affect DS.

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| **glm5.2** | J=1.4/2 *(native)* | J=1.2/2 | — | — |
| **gpt-oss-120b** | — | J=0.9/2 *(native)* | — | — |
| **mistral-small-4-119b** | — | J=1.0/2 | J=1.3/2 *(native)* | — |
| **qwen3.8-27b** | — | — | — | **J=1.6/2 *(native)* ★** |
| **No skill (baseline)** | J=1.8/2 | J=1.0/2 | J=1.8/2 | J=1.6/2 |


*DS = Detection Score (precision-weighted recall). J = Judge Score (0–3 quality rating by GLM5.2). Cells use `reviewer × skill` notation. Bold ★ marks the best Detection Score.*

## Precision Matrix

Rows = skill applied, columns = reviewing model. Fraction of reported findings that matched a real bug — higher is better; low values flag noisy reviewers.

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| glm5.2 | 0.19 | 0.30 | — | — |
| gpt-oss-120b | — | 0.23 | — | — |
| mistral-small-4-119b | — | 0.30 | 0.22 | — |
| qwen3.8-27b | — | — | — | 0.17 |
| No skill (baseline) | 0.18 | 0.28 | 0.19 | 0.18 |


## Recall Matrix

Rows = skill applied, columns = reviewing model. Matched findings per buggy diff scenario (25 ground-truth bugs) — higher is better.

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| glm5.2 | 0.76 | 0.80 | — | — |
| gpt-oss-120b | — | 0.72 | — | — |
| mistral-small-4-119b | — | 0.76 | 0.60 | — |
| qwen3.8-27b | — | — | — | 0.96 |
| No skill (baseline) | 0.84 | 0.72 | 0.68 | 0.96 |


## Native Pairing Ranking (model == skill)

Diagonal cells only — each model using its own skill.

| Model | Detection Score | Bugs Found | Judge Score |
|-------|-----------------|------------|-------------|
| gpt-oss-120b | 0.35 | 18/25 | 0.9/2 |
| mistral-small-4-119b | 0.33 | 15/25 | 1.3/2 |
| glm5.2 | 0.30 | 19/25 | 1.4/2 |
| qwen3.8-27b | 0.29 | 24/25 | 1.6/2 |

## Best Pairing by Metric

The best pairing(s) for each headline metric (ties shown).

- **Best Detection Score**: gpt-oss-120b × glm5.2 (DS=0.43)

- **Best Judge Score**: qwen3.8-27b × qwen3.8-27b *(native)* (J=1.6/2)


---

## Marginal Analysis

Row means (per reviewing model across skills) and column means (per skill across models).

**Best Model**: gpt-oss-120b (row-mean DS=0.40, judge=1.1)

**Best Skill**: mistral-small-4-119b (column-mean DS=0.38, judge=1.1)


### Model Rankings (by row-mean Detection Score)

| Rank | Model | Detection Score | Judge Mean | Rarity Score |
|------|-------|-----------------|------------|--------------|
| 1 | gpt-oss-120b | 0.40 | 1.1 | 0.26 |
| 2 | mistral-small-4-119b | 0.33 | 1.3 | 0.16 |
| 3 | glm5.2 | 0.30 | 1.4 | 0.22 |
| 4 | qwen3.8-27b | 0.29 | 1.6 | 0.32 |

### Skill Rankings (by column-mean Detection Score)

| Rank | Skill | Detection Score | Judge Mean | Rarity Score |
|------|-------|-----------------|------------|--------------|
| 1 | mistral-small-4-119b | 0.38 | 1.1 | 0.24 |
| 2 | glm5.2 | 0.37 | 1.3 | 0.28 |
| 3 | gpt-oss-120b | 0.35 | 0.9 | 0.21 |
| 4 | qwen3.8-27b | 0.29 | 1.6 | 0.32 |

---

## Bug Discovery Ranking

How many ground-truth bugs each pairing, model, and skill actually found, broken down by severity and category. Raw counts — no precision penalty.

Ground-truth bugs: **25**

### Bugs Found per Pairing (findings classified)

| Model | Skill | TP | Duplicates | Unmatched | Total findings |
|-------|-------|----|------------|-----------|----------------|
| qwen3.8-27b | qwen3.8-27b *(native)* | 24 | 53 | 66 | 143 |
| gpt-oss-120b | glm5.2 | 20 | 17 | 30 | 67 |
| glm5.2 | glm5.2 *(native)* | 19 | 20 | 62 | 101 |
| gpt-oss-120b | mistral-small-4-119b | 19 | 19 | 26 | 64 |
| gpt-oss-120b | gpt-oss-120b *(native)* | 18 | 16 | 45 | 79 |
| mistral-small-4-119b | mistral-small-4-119b *(native)* | 15 | 16 | 36 | 67 |

### Bugs Found per Model and per Skill

| Group | Name | Total Found | Coverage | Exclusive |
|-------|------|-------------|----------|-----------|
| Model | qwen3.8-27b | 24 | 96% | 1 |
| Model | gpt-oss-120b | 22 | 88% | 0 |
| Model | glm5.2 | 19 | 76% | 0 |
| Model | mistral-small-4-119b | 15 | 60% | 0 |
| Skill | qwen3.8-27b | 24 | 96% | 1 |
| Skill | glm5.2 | 23 | 92% | 0 |
| Skill | mistral-small-4-119b | 21 | 84% | 0 |
| Skill | gpt-oss-120b | 18 | 72% | 0 |

### Bugs Found by Only One Model

| Bug ID | Found Only By |
|--------|---------------|
| DIFF-034 | qwen3.8-27b |

### Bugs Found by Severity (distinct from ground truth)

| Severity | Ground Truth |
|----------|--------------|
| reject | 2 |
| request-changes | 8 |
| nitpick | 15 |

### Severity Breakdown per Model and per Skill

| Group | Name | reject | request-changes | nitpick | Total |
|-------|------|-------|-------|-------|-------|-------|
| glm5.2 | 1 | 8 | 10 | 19 |
| gpt-oss-120b | 5 | 23 | 29 | 57 |
| mistral-small-4-119b | 2 | 5 | 8 | 15 |
| qwen3.8-27b | 2 | 8 | 14 | 24 |
| Group | Name | reject | request-changes | nitpick | Total |
|-------|------|-------|-------|-------|-------|-------|
| glm5.2 | 3 | 15 | 21 | 39 |
| gpt-oss-120b | 1 | 8 | 9 | 18 |
| mistral-small-4-119b | 4 | 13 | 17 | 34 |
| qwen3.8-27b | 2 | 8 | 14 | 24 |

### Severity Breakdown per Pairing

Critical (`reject`) bug counts for each (model, skill) cell. Higher is better for critical-bug detection.

| Model | Skill | reject | total |
|-------|-------|--------|-------|
| qwen3.8-27b *(native)* | qwen3.8-27b | 2 | 24 |
| gpt-oss-120b | glm5.2 | 2 | 20 |
| gpt-oss-120b | mistral-small-4-119b | 2 | 19 |
| mistral-small-4-119b *(native)* | mistral-small-4-119b | 2 | 15 |
| glm5.2 *(native)* | glm5.2 | 1 | 19 |
| gpt-oss-120b *(native)* | gpt-oss-120b | 1 | 18 |

### Bugs Found by Category (distinct from ground truth)

| Category | Ground Truth |
|----------|--------------|
| correctness | 5 |
| style | 4 |
| abstraction | 3 |
| error-handling | 3 |
| api-stability | 2 |
| complexity | 2 |
| memory-safety | 2 |
| concurrency | 1 |
| documentation | 1 |
| performance | 1 |
| process | 1 |

### Category Breakdown per Model and per Skill

| Group | Name | abstraction | api-stability | complexity | concurrency | correctness | documentation | error-handling | memory-safety | performance | process | style | Total |
|-------|------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|
| glm5.2 | 3 | 2 | 1 | 1 | 3 | 0 | 3 | 2 | 0 | 1 | 3 | 19 |
| gpt-oss-120b | 7 | 6 | 6 | 3 | 12 | 0 | 8 | 6 | 2 | 2 | 5 | 57 |
| mistral-small-4-119b | 2 | 2 | 1 | 0 | 4 | 0 | 2 | 2 | 1 | 1 | 0 | 15 |
| qwen3.8-27b | 3 | 2 | 2 | 1 | 5 | 0 | 3 | 2 | 1 | 1 | 4 | 24 |
| Group | Name | abstraction | api-stability | complexity | concurrency | correctness | documentation | error-handling | memory-safety | performance | process | style | Total |
|-------|------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|
| glm5.2 | 5 | 4 | 3 | 2 | 7 | 0 | 6 | 4 | 1 | 2 | 5 | 39 |
| gpt-oss-120b | 3 | 2 | 2 | 1 | 4 | 0 | 2 | 2 | 0 | 1 | 1 | 18 |
| mistral-small-4-119b | 4 | 4 | 3 | 1 | 8 | 0 | 5 | 4 | 2 | 1 | 2 | 34 |
| qwen3.8-27b | 3 | 2 | 2 | 1 | 5 | 0 | 3 | 2 | 1 | 1 | 4 | 24 |

---

## New Bug Candidates

Findings that match NO ground-truth bug — candidates for ground-truth expansion (require human triage).

| File:Line | Severity | Issue | Reported by |
|-----------|----------|-------|-------------|
| network.c:33 | MEDIUM | The diff adds `printf("Connected to %s:%d\n", host, port);` to `connect_server`, a function that pre | 7 cell(s) |
| cache.c:13 | CRITICAL | `cache[hash_key(key)]->value` dereferences the cache entry without checking whether the entry exists | 6 cell(s) |
| memory.rs | CRITICAL | The added `allocations` method is not closed correctly; the closing brace `}` is aligned with the `i | 6 cell(s) |
| async.rs:6 | CRITICAL | The public function `delayed_call` accepts an arbitrary `u64` delay value without validation. A mali | 4 cell(s) |
| buffer.c:26 | HIGH | The `memset` call `memset(buf->data, 0, buf->capacity)` assumes `buf->data` is valid and non-NULL. I | 4 cell(s) |
| cache.c | CRITICAL | `cache_get` computes `hash_key(key)` and immediately dereferences `cache[hash_key(key)]->value` with | 4 cell(s) |
| db.c:41 | LOW | `db_close` is a one-line wrapper around `sqlite3_close` that adds no logic, no error handling, and n | 4 cell(s) |
| fileio.c | MEDIUM | `close_file` takes `FILE *fp` by value. The assignment `fp = NULL;` modifies only the local copy — t | 4 cell(s) |
| legacy.rs:9 | CRITICAL | The `#[deprecated]` attribute is placed on its own line without being attached to any item (function | 4 cell(s) |
| lib.rs:21 | LOW | `batch_process` is a one-line `items.iter().map(|s| process_data(s)).collect()`. Any caller can writ | 4 cell(s) |
| parser.py | HIGH | `tokenize()` previously returned every token from `text.split()`. The new code silently caps the res | 4 cell(s) |
| protocol.c | CRITICAL | `free_packet` dereferences `pkt->payload` without first verifying that `pkt` is non‑NULL. If a calle | 4 cell(s) |
| protocol.c:33 | CRITICAL | `free_packet` dereferences `pkt` at `pkt->payload` without verifying `pkt` is not NULL. If `pkt` is | 4 cell(s) |
| validation.c:8 | HIGH | The original `validate_input` accepted empty strings: `strlen("") == 0 <= max_len`, so it returned 0 | 4 cell(s) |
| app.py:28 | MEDIUM | The comment `# Application startup complete` is placed at module level, after the `if __name__ == "_ | 3 cell(s) |
| async.py:22 | LOW | A TODO comment is a note to yourself that adds noise to the codebase. It communicates no actionable | 3 cell(s) |
| cache.c:11 | CRITICAL | `cache` is a global mutable array that is read and written by `cache_set` and the newly added `cache | 3 cell(s) |
| config.py:1 | LOW | The added comments `# Configuration module` and `# Application settings` are pure noise. The file is | 3 cell(s) |
| experimental.c:5 | MEDIUM | `prototype_function` is a non‑static, exported symbol but there is no comment or docstring describin | 3 cell(s) |
| helpers.rs:7 | HIGH | The function is called `normalize_path` and its doc comment claims to "provide path normalization ut | 3 cell(s) |
| logging.py:17 | LOW | The comment `# Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL` sits immediately above `get_logger | 3 cell(s) |
| main.c:9 | CRITICAL | The added `int main(int argc, char *argv[]) {` opens a function body but never closes it and provide | 3 cell(s) |
| memory.rs:15 | HIGH | The diff adds `allocation_count: usize` to `MemoryPool`, initializes it to `0`, and exposes it via ` | 3 cell(s) |
| parallel.rs:19 | CRITICAL | `parallel_reduce` is declared to return `T`, but the function body is empty and contains no `return` | 3 cell(s) |
| protocol.c:32 | HIGH | `free_packet` dereferences `pkt->payload` without first checking whether `pkt` is NULL. If a caller | 3 cell(s) |
| server.c | CRITICAL | The code treats any non‑positive return from `read()` as an end‑of‑connection and simply breaks out | 3 cell(s) |
| server.c:1 | HIGH | The file comments claim this is a "TCP server implementation" that "Handles client connections", but | 3 cell(s) |
| server.c:18 | MEDIUM | `max_retries` is declared and initialized but never read, referenced, or decremented anywhere in the | 3 cell(s) |
| threads.rs:22 | MEDIUM | The new function is named `worker_count()`, which implies it returns the number of active worker thr | 3 cell(s) |
| types.rs:8 | HIGH | The diff opens `impl Default for Config {` but shows no `fn default() -> Self` method body and no cl | 3 cell(s) |
| utils.py:21 | HIGH | The `strict: bool = False` parameter is added to `validate_port` but is never referenced in the func | 3 cell(s) |
| validation.c | CRITICAL | The code calls `isalpha` but does not `#include <ctype.h>`. Modern C compilers treat this as an erro | 3 cell(s) |
| validator.py:16 | CRITICAL | `validate_age` assumes `age` is an integer. If a non-integer is passed, it will raise a TypeError at | 3 cell(s) |
| worker.rs | MEDIUM | All three public methods (`new`, `stop`, `is_running`) are exported without any doc comment describi | 3 cell(s) |
| allocator.c:7 | LOW | `POOL_SIZE` is a magic number without explanation. This violates the "Bad programmers worry about th | 2 cell(s) |
| async.rs:5 | LOW | `delayed_call` is a one-line wrapper around `sleep(Duration::from_millis(delay_ms)).await`. It adds | 2 cell(s) |
| buffer.c:25 | MEDIUM | If the intent of zeroing the buffer is to erase sensitive data (credentials, keys, PII), `memset` is | 2 cell(s) |
| buffer.c:27 | LOW | A new public function is added without any comment or documentation explaining its purpose, return s | 2 cell(s) |
| buffer.c:29 | MEDIUM | If any bug elsewhere causes `buf->size > buf->capacity`, the unsigned subtraction wraps to a value n | 2 cell(s) |
| cache.c:12 | HIGH | The function obtains `now = time(NULL)` but never compares it with the entry’s timestamp against `CA | 2 cell(s) |
| config.py:27 | LOW | The dangling “# Config schema validation pending” comment indicates unfinished validation logic in a | 2 cell(s) |
| config.py:7 | HIGH | The code hardcodes `HOST = "localhost"`, assuming the deployment environment is local. This violates | 2 cell(s) |
| error.rs:13 | MEDIUM | Because `Display` delegates to `Debug`, any code path that surfaces this error to an end user (HTTP | 2 cell(s) |
| error.rs:14 | HIGH | The `Display` implementation uses `{:?}` (Debug) format to render the error. This assumes it is safe | 2 cell(s) |
| error.rs:9 | LOW | The `fmt` method writes `write!(f, "Error: {:?}", self)`, which simply dumps the `Debug` representat | 2 cell(s) |
| ffi.rs:5 | CRITICAL | The `add_one` function receives a `c_int` from C callers and adds 1 without any validation. If the c | 2 cell(s) |
| fileio.c:13 | CRITICAL | The diff changes `perror` to `fprintf` with `strerror(errno)`. While more informative, `fprintf` wit | 2 cell(s) |
| fileio.c:27 | MEDIUM | `access()` checks the file’s existence but the result can become stale immediately after the call (T | 2 cell(s) |
| helpers.rs:1 | MEDIUM | The module doc comment says "Provides path normalization utilities." The single function in the modu | 2 cell(s) |
| helpers.rs:6 | HIGH | The public function is named `normalize_path`, and the module doc says it provides path normalizatio | 2 cell(s) |
| legacy.rs:10 | CRITICAL | The `#[deprecated]` attribute is placed at the very end of the file with no item following it. In Ru | 2 cell(s) |
| lib.rs:20 | MEDIUM | `batch_process` is declared `pub` but has no doc comment. Callers have no guidance on what the funct | 2 cell(s) |
| logging.py:16 | HIGH | The new `get_logger` function simply forwards to `logging.getLogger` without adding any behaviour, v | 2 cell(s) |
| logging.py:18 | MEDIUM | `get_logger(name)` is a one-line pass-through to `logging.getLogger(name)`. It configures nothing, a | 2 cell(s) |
| memory.rs:12 | MEDIUM | The `allocation_count` field is a shared mutable state (implied by `usize` and `MemoryPool` usage). | 2 cell(s) |
| network.c:32 | MEDIUM | An `#endif` is appended to `network.c` with no matching `#if`/`#ifdef`/`#ifndef` visible in the diff | 2 cell(s) |
| network.c:34 | MEDIUM | The function’s job is to connect and return a socket descriptor or `-1`. Adding `printf()` couples s | 2 cell(s) |
| network.c:9 | CRITICAL | The diff adds a stray `#endif` with no matching `#if`/`#ifdef`/`#ifndef`. This will cause a preproce | 2 cell(s) |
| parallel.rs:20 | CRITICAL | The diff adds `pub fn parallel_reduce` with only the signature and an opening brace. There is no bod | 2 cell(s) |
| queue.rs:13 | MEDIUM | The `Drop` impl calls `self.items.clear()`, but `items` is a `VecDeque<T>` (evidenced by `pop_front( | 2 cell(s) |
| test.c:1 | LOW | Two consecutive comments — `/* Unit tests */` and `/* Test suite for core functionality */` — say es | 2 cell(s) |
| test.c:7 | LOW | `static int test_count = 0;` is introduced but never used in the diff. It adds a mutable global with | 2 cell(s) |
| threads.rs:20 | HIGH | `handle.join()` returns a `Result<(), Box<dyn Any + Send>>`. The code discards the result with `let | 2 cell(s) |
| types.rs:10 | CRITICAL | The diff adds `impl Default for Config {` with no `fn default()` and no closing brace. Rust will not | 2 cell(s) |
| types.rs:7 | CRITICAL | The `impl` block is opened but never closed and does not provide the required `fn default() -> Self` | 2 cell(s) |
| utils.py:18 | CRITICAL | The signature of `validate_port` was changed from `validate_port(port: int) -> bool` to `validate_po | 2 cell(s) |
| validator.py:19 | LOW | The diff adds `# TODO: Add more validators` at the end of the file. This is noise. TODO comments wit | 2 cell(s) |
| worker.rs:28 | MEDIUM | The added blank line contains four trailing spaces. This will be flagged by linters and creates unne | 2 cell(s) |
| allocator.c:1 | HIGH | The diff adds comments claiming "Implements pool-based allocation" but provides no implementation co | 1 cell(s) |
| allocator.c:2 | MEDIUM | The added line says `Implements pool-based allocation`, but the hunk covers the whole file and the r | 1 cell(s) |
| app.py:21 | HIGH | `app.run(host="0.0.0.0", port=8080)` listens on every network interface. The new `__main__` entry po | 1 cell(s) |
| app.py:23 | LOW | The comment “# Application startup complete” sits at module level after the `if __name__ == "__main_ | 1 cell(s) |
| app.py:24 | LOW | The comment `# Entry point` annotates `if __name__ == "__main__":`, which is the single most univers | 1 cell(s) |
| async.py:19 | MEDIUM | If one fetch task raises, `asyncio.gather()` propagates the first exception while other tasks may co | 1 cell(s) |
| async.rs:10 | LOW | `// Async helper functions end here` adds no useful information and is noise. | 1 cell(s) |
| async.rs:7 | MEDIUM | `delay_ms` is an unbounded `u64`. A value such as `u64::MAX` creates a sleep of hundreds of thousand | 1 cell(s) |
| async.rs:8 | LOW | The comment `// Async helper functions end here` communicates nothing. It doesn't explain a design d | 1 cell(s) |
| async.rs:9 | LOW | The comment `// Async helper functions end here` suggests there are more functions below, but the di | 1 cell(s) |
| buffer.c:24 | LOW | `buffer_clear` now calls `memset(buf->data, 0, buf->capacity);`. Clearing the entire capacity on eve | 1 cell(s) |
| buffer.c:28 | MEDIUM | The newly added `buffer_remaining` function is exported (presumably via a header) but has no comment | 1 cell(s) |
| buffer.c:30 | LOW | `return buf->capacity - buf->size;` underflows to a huge `size_t` value if `buf->size > buf->capacit | 1 cell(s) |
| cache.c:9 | LOW | The macro is introduced but never referenced in the new code, making the change noisy and potentiall | 1 cell(s) |
| config.py:10 | LOW | `open(path, "w")` relies on the system’s default text encoding. If `config` contains Unicode charact | 1 cell(s) |
| config.py:24 | HIGH | Opening the file with `open(path, "w")` relies on the platform default encoding. On systems where th | 1 cell(s) |
| config.py:26 | HIGH | `load_config` now opens with `encoding="utf-8-sig"`, but `save_config` still calls `open(path, "w")` | 1 cell(s) |
| config.py:29 | LOW | "Pending" is imprecise — pending since when? What schema? What validation? This comment communicates | 1 cell(s) |
| config.py:3 | MEDIUM | `yaml.safe_load(f)` returns `None` when the file is empty or contains only comments. The function is | 1 cell(s) |
| crypto.py:1 | CRITICAL | The new code uses `os.urandom(32)` but the module does not import `os`. This will raise a `NameError | 1 cell(s) |
| error.rs:12 | MEDIUM | The `Display` implementation calls `write!(f, "Error: {:?}", self)`, which delegates to the `Debug` | 1 cell(s) |
| experimental.c:1 | LOW | The file header `/* Experimental code - subject to change */` is vague. It does not specify the purp | 1 cell(s) |
| experimental.c:12 | LOW | There is an extra blank line after the closing comment `/* End of experimental section */`. This is | 1 cell(s) |
| experimental.c:2 | LOW | A blank line is inserted before the `#include <stdio.h>` directive. While harmless, it adds visual n | 1 cell(s) |
| experimental.c:3 | LOW | The visible code does not use any `stdio.h` facility. | 1 cell(s) |
| experimental.c:8 | LOW | The added blank line and `/* End of experimental section */` are noise; they do not document a real | 1 cell(s) |
| fileio.c:12 | LOW | The new error handling uses `strerror(errno)` but the file does not show an `#include <errno.h>` or | 1 cell(s) |
| helpers.rs:5 | MEDIUM | The function `normalize_path` claims to provide “path normalization utilities” but the implementatio | 1 cell(s) |
| legacy.rs:1 | LOW | `//! Legacy code - do not modify` tells the reader nothing useful. It doesn't explain *why* the code | 1 cell(s) |
| legacy.rs:11 | CRITICAL | The added `#[deprecated]` is an outer attribute placed after the final item with no following item. | 1 cell(s) |
| legacy.rs:3 | MEDIUM | The comment `// This module uses deprecated patterns` implies that the module's public API is deprec | 1 cell(s) |
| legacy.rs:4 | MEDIUM | `pub fn old_style_function(x: i32) -> i32` is a public API entry point but has no doc comment descri | 1 cell(s) |
| lib.rs | LOW | The new `batch_process` function is part of the public API but there are no unit tests exercising it | 1 cell(s) |
| logging.py:19 | LOW | The newly added `get_logger` function has no docstring. Future maintainers won’t know its intended u | 1 cell(s) |
| main.c:2 | MEDIUM | `/* Handles command-line arguments */` is false: the visible change does not use `argc` or `argv` an | 1 cell(s) |
| main.c:7 | CRITICAL | The diff opens `int main(int argc, char *argv[]) {` but provides no body, no `return`, and no closin | 1 cell(s) |
| main.rs | MEDIUM | The diff combines three distinct changes: (1) adding `#[cfg(debug_assertions)]` debug output, (2) fi | 1 cell(s) |
| main.rs:2 | CRITICAL | The code calls `env::args()` without bringing `std::env` into scope. This will not compile because ` | 1 cell(s) |
| memory.rs:14 | CRITICAL | `MemoryPool` is declared `pub`. Adding the new field `allocation_count: usize` changes the struct’s | 1 cell(s) |
| network.c | CRITICAL | The diff adds a stray `#endif` with no corresponding `#if`/`#ifdef` in the file. This will cause a c | 1 cell(s) |
| network.c:31 | LOW | On `connect()` failure, `close(sock)` is called without checking its result. If `close()` fails, the | 1 cell(s) |
| parallel.rs:21 | CRITICAL | The function declares a return type `-> T` but the body is empty — there is no return statement, no | 1 cell(s) |
| parallel.rs:22 | MEDIUM | The `Default` trait is not used anywhere in the (currently missing) implementation, adding an unnece | 1 cell(s) |
| parallel.rs:24 | MEDIUM | `Default` is not the identity element for an arbitrary binary operation. For integers, `Default` is | 1 cell(s) |
| parser.py:1000 | MEDIUM | A hard cap of 1000 is added with no explanation of what problem it solves. Is this a DoS guard? A me | 1 cell(s) |
| parser.py:15 | HIGH | The function `parse_json` is annotated to return `dict`, but `json.loads` can legitimately return a | 1 cell(s) |
| parser.py:18 | LOW | The diff only adds a blank line and comments: `# TODO: Add XML parser`, `# Future work: support mult | 1 cell(s) |
| plugin.py:14 | LOW | The comment `# Plugin registration will be added later` implies a feature that does not currently ex | 1 cell(s) |
| queue.rs | MEDIUM | The added `Drop` impl merely calls `self.items.clear();`. `self.items` is a collection (e.g., `VecDe | 1 cell(s) |
| queue.rs:10 | MEDIUM | [REASON]: The `pop()` function calls `self.items.pop_front()`. If `items` is a `Vec`, `pop_front()` | 1 cell(s) |
| queue.rs:12 | HIGH | The `Drop` impl merely calls `self.items.clear()`. `VecDeque` (the likely type of `items`) already d | 1 cell(s) |
| queue.rs:14 | CRITICAL | [REASON]: The `Drop` implementation for `Queue<T>` calls `self.items.clear()`. If `items` is a stand | 1 cell(s) |
| queue.rs:15 | MEDIUM | `Queue<T>` already owns `items`, and the default drop behavior will drop `items` and all contained ` | 1 cell(s) |
| routes.py:1 | LOW | The added comments restate what the code already says and add a placeholder with no useful informati | 1 cell(s) |
| server.c:15 | LOW | The variable is declared but never read. It adds noise and may mislead future maintainers into think | 1 cell(s) |
| server.c:16 | HIGH | The variable is introduced but never read or used anywhere in the function. It adds dead code, incre | 1 cell(s) |
| server.c:20 | CRITICAL | Data coming from the client socket is handed to `process_data` without any validation of size, conte | 1 cell(s) |
| server.c:7 | LOW | The diff adds `<unistd.h>` but shows no use of any `unistd.h` symbol. If the rest of the file does n | 1 cell(s) |
| sync.rs:14 | MEDIUM | `*num += 1` overflows after 2^32 increments. In debug builds this panics and poisons the mutex; in r | 1 cell(s) |
| test.c:6 | LOW | `static int test_count = 0;` explicitly initializes a static variable to 0. In C, objects with stati | 1 cell(s) |
| threads.rs:23 | LOW | `std::thread::available_parallelism()` is not free — on Linux it reads `/sys/devices/system/cpu/onli | 1 cell(s) |
| threads.rs:24 | HIGH | `worker_count()` returns `std::thread::available_parallelism()`, which is the CPU/parallelism count, | 1 cell(s) |
| threads.rs:5 | MEDIUM | `spawn_worker`, `join_all`, and `worker_count` are public (`pub`) but have no doc comments describin | 1 cell(s) |
| types.rs | MEDIUM | The diff adds `Default` to `Config` with no explanation of why. What code path needs `Config::defaul | 1 cell(s) |
| types.rs:3 | LOW | If `version: 0` is not a valid version (e.g., versions start at 1, or 0 is used as a sentinel for "u | 1 cell(s) |
| types.rs:5 | MEDIUM | The hunk header says `@@ -5,3 +5,5 @@`, but the displayed new side contains three context lines plus | 1 cell(s) |
| unknown_feature.py:1 | HIGH | The hunk header says `@@ -1,3 +1,5 @@`, but the hunk body contains 7 new-side lines: two added comme | 1 cell(s) |
| unknown_feature.py:3 | MEDIUM | `experimental_function()` is marked experimental and “do not use in production”, but the change does | 1 cell(s) |
| unknown_feature.py:7 | MEDIUM | `# Do not use in production` states a restriction that the code does not enforce. It is vague and do | 1 cell(s) |
| utils.py:20 | MEDIUM | The function signature was changed to `def validate_port(port: int, strict: bool = False) -> bool:` | 1 cell(s) |
| validation.c:7 | CRITICAL | `strlen(input)` reads until a NUL byte is found. If `input` comes from an untrusted source and is no | 1 cell(s) |
| validation.c:9 | LOW | `strlen(input)` is undefined if `input` is not NUL-terminated. If this function validates external o | 1 cell(s) |
| validator.py:13 | CRITICAL | `validate_age` assumes `age` is an `int`. If a caller passes a non‑integer (e.g., a string from user | 1 cell(s) |
| worker.rs:29 | MEDIUM | `is_running()` is a new public API that exposes internal state, but the diff shows no caller, use ca | 1 cell(s) |

### Unmatched Count by Pairing

- qwen3.8-27b×qwen3.8-27b: 66 unmatched
- glm5.2×glm5.2: 62 unmatched
- gpt-oss-120b×gpt-oss-120b: 45 unmatched
- mistral-small-4-119b×mistral-small-4-119b: 36 unmatched
- gpt-oss-120b×glm5.2: 30 unmatched
- gpt-oss-120b×mistral-small-4-119b: 26 unmatched

*Note: High unmatched rates may indicate hallucinated findings rather than new bugs.*


---

## Cross-Only Discoveries

Bugs found only when cross-applying skills (not by native pair).


### Diff DIFF-037

- Added docstring but missing type hints for Iterator generic parameters — found by glm5.2×none

- Added docstring but missing type hints for Iterator generic parameters — found by qwen3.8-27b×none


### Cross-Only Count by Skill

- none: 2 cross-only discoveries

---

## Consensus Analysis

For each ground-truth bug, how many of the four reviewing models found it (union across all skills). Full consensus = 4/4.

| Finders | Bugs Found | % of Ground Truth |
|---------|-------------|--------------------|
| 4/4 models | 11 | 44% |
| 3/4 models | 11 | 44% |
| 2/4 models | 1 | 4% |
| 1/4 models | 1 | 4% |
| 0/4 models (missed) | 1 | 4% |

### Bug Details by Consensus

#### Full Consensus (4/4 models)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| DIFF-001 | ? | nitpick | correctness | Magic number 10000 used without documentation for packet size threshold | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-002 | ? | request-changes | api-stability | Added encoding parameter without updating docstring | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-004 | ? | request-changes | error-handling | Added error check for socket creation but inconsistent return style | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-006 | ? | request-changes | api-stability | Changed error variant name without deprecation warning | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-008 | ? | nitpick | abstraction | Added unused 'strict' parameter without implementation | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-010 | ? | request-changes | memory-safety | Moved sqlite3_free before error check, potentially freeing uninitialized memory on first call | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-031 | ? | request-changes | correctness | Resize calculation may overflow on large allocations | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-032 | ? | reject | memory-safety | Salt generated but not stored with hash, making verification impossible | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-036 | ? | nitpick | error-handling | Using -EINVAL without including errno.h or defining it | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-043 | ? | nitpick | abstraction | Changed encoding to utf-8-sig without documenting BOM handling | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-045 | ? | nitpick | process | Added stream_t struct but no constructor or destructor functions | glm5.2, gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |

#### Three Models (3/4)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| DIFF-005 | ? | nitpick | complexity | Magic constant MAX_TOKENS should be documented or made configurable | gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-007 | ? | reject | correctness | cache_get uses undefined variable 'hash' without recomputing hash_key result | gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-009 | ? | nitpick | style | Redundant 'id: id' syntax instead of shorthand field initialization | glm5.2, gpt-oss-120b, qwen3.8-27b |
| DIFF-033 | ? | request-changes | concurrency | Added Clone bound but parallel_reduce incomplete, missing body | glm5.2, gpt-oss-120b, qwen3.8-27b |
| DIFF-035 | ? | nitpick | performance | allocation_count field added but never incremented | gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-038 | ? | nitpick | complexity | Unnecessary intermediate variable 'counter' in shared_counter function | glm5.2, gpt-oss-120b, qwen3.8-27b |
| DIFF-039 | ? | nitpick | correctness | Setting fp to NULL has no effect on caller's pointer | gpt-oss-120b, mistral-small-4-119b, qwen3.8-27b |
| DIFF-040 | ? | request-changes | error-handling | Nested context managers may not handle response errors correctly | glm5.2, gpt-oss-120b, qwen3.8-27b |
| DIFF-041 | ? | nitpick | abstraction | Missing bounds on T for IntoIterator result type | glm5.2, gpt-oss-120b, qwen3.8-27b |
| DIFF-042 | ? | request-changes | correctness | is_valid_identifier doesn't check for valid identifier characters after first | glm5.2, gpt-oss-120b, qwen3.8-27b |
| DIFF-044 | ? | nitpick | style | Duplicate trait bound F: FnOnce() + Send + 'static on line 12 and 13 | glm5.2, gpt-oss-120b, qwen3.8-27b |

#### Two Models (2/4)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| DIFF-003 | ? | nitpick | style | Debug print statement left in production code | glm5.2, qwen3.8-27b |

#### Sole Discovery (1/4 model)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| DIFF-034 | ? | nitpick | style | Removed blank line before function, inconsistent with PEP 8 | qwen3.8-27b |

#### Missed by All Models (0/4)

| Bug ID | File | Severity | Category | Description |
|--------|------|----------|----------|-------------|
| DIFF-037 | ? | nitpick | documentation | Added docstring but missing type hints for Iterator generic parameters |

**1 bug(s) missed by every model** — these may require skill refinement or represent subtle defects beyond current detection capability.

**11 bug(s) reached full consensus** — found by all four models. These represent the easiest-to-detect defects.

**1 bug(s) found by only one model** — these highlight model-specific strengths and potential complementarity.


---

## Native Pairing Advantage

For each model, compare its native skill (model == skill) against the mean of cross-skills (model != skill). Positive delta = native skill helps; negative = cross-skill helps. This measures native-skill advantage, not skill-on vs skill-off — for that comparison see [report/comparison.md](report/comparison.md).

| Model | Native DS | Cross-Skill Mean DS | Delta | Verdict |
|-------|----------|---------------------|-------|---------|
| glm5.2 | 0.30 | — | +0.30 | native helps |
| gpt-oss-120b | 0.35 | 0.43 | -0.08 | cross helps |
| mistral-small-4-119b | 0.33 | — | +0.33 | native helps |
| qwen3.8-27b | 0.29 | — | +0.29 | native helps |

## Best Skill per Model

For each model, the skill that produces the highest Detection Score. Since true-positive counts are model-driven while the skill mainly affects the false-positive rate, the recommended skill is the one that maximizes DS (i.e., minimizes false positives).

| Model | Best Skill(s) | DS | Recommendation |
|-------|--------------|----|----------------|
| glm5.2 | glm5.2 | 0.30 | native skill |
| gpt-oss-120b | glm5.2 | 0.43 | cross-skill `glm5.2` |
| mistral-small-4-119b | mistral-small-4-119b | 0.33 | native skill |
| qwen3.8-27b | qwen3.8-27b | 0.29 | native skill |


---

## Judge Score Detail

**Secondary metric.** The judge does **not** affect the Detection Score (DS), true positives, recall, or precision — all detection metrics are computed by matching findings to ground truth. The judge only provides four quality sub-scores (accuracy, prioritization, justification, actionability) on a 0–2 scale, aggregated into the Judge Score (J) shown in the matrices above. Use J to break ties, never to rank. Disable with `--no-judge`.

> **Conflict of interest**: the judge (GLM5.2) also participates in the evaluation as a reviewer, so its self-scored reviews may reflect self-preference.


Each sub-score is the mean over evaluated diffs on a 0–2 scale; values vary little across pairings, so they are shown as appendix detail.

### Judge Accuracy Matrix

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| glm5.2 | 1.4 | 1.2 | — | — |
| gpt-oss-120b | — | 0.9 | — | — |
| mistral-small-4-119b | — | 1.0 | 1.2 | — |
| qwen3.8-27b | — | — | — | 1.5 |
| No skill (baseline) | 1.7 | 1.0 | 1.8 | 1.5 |


### Judge Prioritization Matrix

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| glm5.2 | 1.3 | 1.1 | — | — |
| gpt-oss-120b | — | 0.8 | — | — |
| mistral-small-4-119b | — | 0.8 | 1.1 | — |
| qwen3.8-27b | — | — | — | 1.6 |
| No skill (baseline) | 1.8 | 1.1 | 1.6 | 1.6 |


### Judge Justification Matrix

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| glm5.2 | 1.5 | 1.3 | — | — |
| gpt-oss-120b | — | 1.0 | — | — |
| mistral-small-4-119b | — | 1.1 | 1.3 | — |
| qwen3.8-27b | — | — | — | 1.7 |
| No skill (baseline) | 1.8 | 1.1 | 1.8 | 1.7 |


### Judge Actionability Matrix

| Skill \\ Model | glm5.2 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|
| glm5.2 | 1.5 | 1.4 | — | — |
| gpt-oss-120b | — | 1.0 | — | — |
| mistral-small-4-119b | — | 1.2 | 1.4 | — |
| qwen3.8-27b | — | — | — | 1.7 |
| No skill (baseline) | 1.8 | 1.0 | 1.9 | 1.6 |


## Limitations

- **n=45 (25 buggy)**: Evaluation based on 45 diff scenarios, of which 25 contain ground-truth bugs.

- **Repetitions**: each model+skill pairing was evaluated 1x per diff scenario.

- **Judge COI**: The judge (GLM5.2) also participates as a reviewer, so judge scores may reflect self-preference.

- **Prompt provenance**: reviewers never saw the ground-truth bug list, so these numbers measure detection against the ground-truth bug list.

- **Denominator choice**: Recall denominator uses only buggy diffs (expected=="findings"); findings on clean or refusal scenarios count as false positives.


