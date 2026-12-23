# Cross-Model Evaluation Matrix

Source: full SmallChat review ([data/eval/eval_results_codebase.jsonl](data/eval/eval_results_codebase.jsonl)) scored against 43 ground-truth bugs from [benchmark.jsonl](data/eval/benchmark.jsonl).

Judge: GLM5.3, a fixed external model applied at generation time (`--judge-model`). It also reviews here, so judge scores may carry self-preference.

> **Evaluation provenance:** the reviewer prompt carried only the code under review, never the ground-truth bug list (enforced by regression tests in [tests/test_eval.py](tests/test_eval.py)). Every number below therefore measures detection, not transcription.

## Contents

- [About this report](#about-this-report)
- [Verdict](#verdict)
- [Overview Matrix](#overview-matrix)
- [Precision Matrix](#precision-matrix)
- [Recall Matrix](#recall-matrix)
- [Native Pairing Ranking (model == skill)](#native-pairing-ranking-model--skill)
- [Best Pairing by Metric](#best-pairing-by-metric)
- [Marginal Analysis](#marginal-analysis)
- [Bug Discovery Ranking](#bug-discovery-ranking)
- [New Bug Candidates](#new-bug-candidates)
- [Cross-Only Discoveries](#cross-only-discoveries)
- [Consensus Analysis](#consensus-analysis)
- [Native Pairing Advantage](#native-pairing-advantage)
- [Best Skill per Model](#best-skill-per-model)
- [Judge Score Detail](#judge-score-detail)
- [Synthetic Patch Exam](#synthetic-patch-exam)
- [Limitations](#limitations)
## About this report

This report answers: **which model+skill combination detects bugs best?** It is a cross-model evaluation on the real SmallChat codebase (43 ground-truth bugs).

Three roles are at play:

1. **Reviewer model** — the model that reads the code and produces findings. It determines *which* bugs are found and drives the true-positive count.
2. **Skill** — the prompt/skill applied to the reviewer. It influences precision (false-positive rate) but rarely changes which bugs are detected.
3. **Judge model** — scores the *quality* of each review on four axes (accuracy, prioritization, justification, actionability). The judge does **not** affect the Detection Score, true positives, recall, or precision. It can be disabled with `--no-judge`.

A pairing is written `A × B`: reviewer model `A` reads the code using the skill written by `B`. `A × A` is the native pairing. For baseline-vs-skill analysis (does the skill help or hurt each model?), see [report/comparison.md](report/comparison.md).

The report ends with a Synthetic Patch Exam section, described in [docs/pipeline.md](docs/pipeline.md).

## Verdict

A **pairing** is one reviewer model plus one skill, written `A × B`: reviewer `A` reads the code using the skill written by `B`. `A × A` is the **native** pairing, where a model uses its own skill.

**Most bugs found**

- `mistral-small-4-119b` × `deepseek-v4.1-flash` — **8 of 43** real bugs. 21 findings: 8 matched a real bug, 4 were a duplicate, 9 matched nothing.

**Cleanest review (Detection Score)**

Detection Score weighs bugs found against findings that were not bugs, so a review that buries real bugs in noise scores lower than its bug count suggests.

- Highest: `mistral-small-4-119b` × `deepseek-v4.1-flash` — 0.25, from 21 findings: 8 matched a real bug, 4 were a duplicate, 9 matched nothing.

**Best-written review (judge score)**

A separate judge model (GLM5.3) rates the write-up for clarity, prioritisation, justification and actionability. It never checks whether a finding is a real bug, so a well-argued review of nothing scores well.

- Highest: `qwen3.8-27b` × `qwen3.8-27b` *(native)* — 2.0/2, while finding 0 of 43 real bugs.

**Most serious bugs**

Serious bugs are the ones marked `reject`-severity: a reviewer would block a merge over them.

- Tied at **2** bugs across 6 pairings — `gpt-oss-120b` × {`glm5.3`}; `deepseek-v4.1-flash` × {`qwen3.8-27b`}; `glm5.3` × {`mistral-small-4-119b`, `deepseek-v4.1-flash`}; `mistral-small-4-119b` × {`gpt-oss-120b`}; `qwen3.8-27b` × {`deepseek-v4.1-flash`}.

**Across the whole matrix**

- Best reviewer, counting every bug it found with any of its skills: `mistral-small-4-119b` — **14 of 43** (33%). This rewards breadth, so a noisy reviewer can win here.
- Best skill, counting every bug any reviewer found while using it: `mistral-small-4-119b` — **11 of 43** (26%).
- Consensus over 5 models: 4 bugs found by all of them (easy to spot), 7 by exactly one (contestable), 26 by none.

**Native skill or a borrowed one**

Delta = the model's own skill minus the average of its three borrowed skills. Negative means borrowing another model's skill scored better.

- Own skill wins for 0 of 5 models, a borrowed skill for 4.
- Best skill per model: 0 of 5 models do best with their own skill, 5 with a borrowed one.

**How much to trust this:** 43 bugs is a small sample: one extra bug moves Detection Score by about 0.02, so gaps under ~0.05 are ties.

Baseline-vs-skill (does a skill help or hurt a model at all?) is in [report/comparison.md](report/comparison.md). Both reports use the same codebase.


---

## Overview Matrix

Rows = skill applied to the reviewer; columns = reviewer model. Each cell shows Detection Score (DS). `*(native)*` marks diagonal pairings (model == skill). The highest DS in the matrix is shown in **bold** with a ★.

**Note**: n=43 ground-truth bugs, 1 run per cell; intra-skill Detection Score differences of ~0.03 are not significant.

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| **gpt-oss-120b** | DS=0.00 *(native)* | DS=0.16 | DS=0.16 | DS=0.11 | DS=0.00 |
| **mistral-small-4-119b** | DS=0.20 | DS=0.20 *(native)* | DS=0.18 | DS=0.14 | DS=0.00 |
| **glm5.3** | DS=0.16 | DS=0.23 | DS=0.17 *(native)* | DS=0.15 | DS=0.08 |
| **deepseek-v4.1-flash** | DS=0.12 | **DS=0.25 ★** | DS=0.19 | DS=0.11 *(native)* | DS=0.16 |
| **qwen3.8-27b** | DS=0.00 | DS=0.24 | DS=0.17 | DS=0.19 | DS=0.00 *(native)* |
| **No skill (baseline)** | DS=0.00 | DS=0.17 | DS=0.17 | DS=0.15 | DS=0.04 |


### Judge Score Matrix (J, 0-2 scale)

Rows = skill applied, columns = reviewer model. Judge scores only (J, 0–2 scale). The highest J in the matrix is shown in **bold** with a ★. Note: J does not affect DS. `(n/m)` = findings scored by the judge / findings reported for that pairing; a low n/m means judge calls failed and those findings count as 0 in J.

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| **gpt-oss-120b** | J=1.8/2 (1/1) *(native)* | J=1.6/2 (19/19) | J=2.0/2 (19/19) | J=1.7/2 (11/11) | J=1.0/2 (1/1) |
| **mistral-small-4-119b** | J=1.1/2 (8/8) | J=1.3/2 (16/16) *(native)* | J=1.9/2 (23/23) | J=1.7/2 (15/15) | J=1.2/2 (1/1) |
| **glm5.3** | J=1.6/2 (7/7) | J=1.3/2 (19/19) | J=2.0/2 (17/17) *(native)* | J=1.9/2 (12/12) | J=1.8/2 (10/10) |
| **deepseek-v4.1-flash** | J=1.4/2 (9/9) | J=1.1/2 (21/21) | J=1.9/2 (19/19) | J=1.9/2 (11/11) *(native)* | J=1.8/2 (21/21) |
| **qwen3.8-27b** | J=1.2/2 (1/1) | J=1.3/2 (15/15) | J=2.0/2 (16/16) | J=1.9/2 (10/10) | **J=2.0/2 (1/1) *(native)* ★** |
| **No skill (baseline)** | J=1.6/2 (8/8) | J=1.5/2 (15/15) | J=2.0/2 (16/16) | J=1.7/2 (11/11) | J=1.7/2 (9/9) |


*DS = Detection Score (precision-weighted recall). J = Judge Score (0–2 quality rating by GLM5.3). Cells use `reviewer × skill` notation. Bold ★ marks the best Detection Score.*

**Unlocatable findings**: 5 finding(s) in this run cite no line number. They cannot be matched against a ground-truth bug and are counted as false positives.

## Precision Matrix

Rows = skill applied, columns = reviewing model. Fraction of reported findings that matched a real bug — higher is better; low values flag noisy reviewers.

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 0.00 | 0.26 | 0.26 | 0.27 | 0.00 |
| mistral-small-4-119b | 0.62 | 0.38 | 0.26 | 0.27 | 0.00 |
| glm5.3 | 0.57 | 0.37 | 0.29 | 0.33 | 0.20 |
| deepseek-v4.1-flash | 0.33 | 0.38 | 0.32 | 0.27 | 0.24 |
| qwen3.8-27b | 0.00 | 0.47 | 0.31 | 0.50 | 0.00 |
| No skill (baseline) | 0.00 | 0.33 | 0.31 | 0.36 | 0.11 |


## Recall Matrix

Rows = skill applied, columns = reviewing model. Matched findings per ground-truth bug (43 ground-truth bugs) — higher is better.

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 0.00 | 0.12 | 0.12 | 0.07 | 0.00 |
| mistral-small-4-119b | 0.12 | 0.14 | 0.14 | 0.09 | 0.00 |
| glm5.3 | 0.09 | 0.16 | 0.12 | 0.09 | 0.05 |
| deepseek-v4.1-flash | 0.07 | 0.19 | 0.14 | 0.07 | 0.12 |
| qwen3.8-27b | 0.00 | 0.16 | 0.12 | 0.12 | 0.00 |
| No skill (baseline) | 0.00 | 0.12 | 0.12 | 0.09 | 0.02 |


## Native Pairing Ranking (model == skill)

Diagonal cells only — each model using its own skill.

| Model | Detection Score | Bugs Found | Judge Score |
|-------|-----------------|------------|-------------|
| mistral-small-4-119b | 0.20 | 6/43 | 1.3/2 |
| glm5.3 | 0.17 | 5/43 | 2.0/2 |
| deepseek-v4.1-flash | 0.11 | 3/43 | 1.9/2 |
| gpt-oss-120b | 0.00 | 0/43 | 1.8/2 |
| qwen3.8-27b | 0.00 | 0/43 | 2.0/2 |

## Best Pairing by Metric

The best pairing(s) for each headline metric (ties shown).

- **Best Detection Score**: mistral-small-4-119b × deepseek-v4.1-flash (DS=0.25)

- **Best Judge Score**: qwen3.8-27b × qwen3.8-27b *(native)* (J=2.0/2)


---

## Marginal Analysis

Row means (per reviewing model across skills) and column means (per skill across models).

**Best Model**: mistral-small-4-119b (row-mean DS=0.22, judge=1.3)

**Best Skill**: deepseek-v4.1-flash (column-mean DS=0.17, judge=1.6)


### Model Rankings (by row-mean Detection Score)

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#1f77b4"}}}%%
xychart-beta
    title "Row-mean Detection Score per model"
    x-axis ["mistral-small-4-119b", "glm5.3", "deepseek-v4.1-flash", "gpt-oss-120b", "qwen3.8-27b"]
    y-axis "DS" 0 --> 1
    bar [0.216, 0.175, 0.139, 0.094, 0.046]
```


| Rank | Model | Detection Score | Judge Mean | Rarity Score |
|------|-------|-----------------|------------|--------------|
| 1 | mistral-small-4-119b | 0.22 | 1.3 | 0.18 |
| 2 | glm5.3 | 0.17 | 1.9 | 0.06 |
| 3 | deepseek-v4.1-flash | 0.14 | 1.8 | 0.04 |
| 4 | gpt-oss-120b | 0.09 | 1.4 | 0.08 |
| 5 | qwen3.8-27b | 0.05 | 1.6 | 0.04 |

### Skill Rankings (by column-mean Detection Score)

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#2ca02c"}}}%%
xychart-beta
    title "Column-mean Detection Score per skill"
    x-axis ["deepseek-v4.1-flash", "glm5.3", "mistral-small-4-119b", "qwen3.8-27b", "gpt-oss-120b"]
    y-axis "DS" 0 --> 1
    bar [0.165, 0.155, 0.144, 0.12, 0.087]
```


| Rank | Skill | Detection Score | Judge Mean | Rarity Score |
|------|-------|-----------------|------------|--------------|
| 1 | deepseek-v4.1-flash | 0.17 | 1.6 | 0.12 |
| 2 | glm5.3 | 0.15 | 1.7 | 0.11 |
| 3 | mistral-small-4-119b | 0.14 | 1.4 | 0.12 |
| 4 | qwen3.8-27b | 0.12 | 1.7 | 0.11 |
| 5 | gpt-oss-120b | 0.09 | 1.6 | 0.07 |

---

## Bug Discovery Ranking

How many ground-truth bugs each pairing, model, and skill actually found, broken down by severity and category. Raw counts — no precision penalty.

Ground-truth bugs: **43**

### Bugs Found per Pairing (findings classified)

| Model | Skill | TP | Duplicates | Unmatched | Total findings |
|-------|-------|----|------------|-----------|----------------|
| mistral-small-4-119b | deepseek-v4.1-flash | 8 | 4 | 9 | 21 |
| mistral-small-4-119b | glm5.3 | 7 | 4 | 8 | 19 |
| mistral-small-4-119b | qwen3.8-27b | 7 | 1 | 7 | 15 |
| glm5.3 | mistral-small-4-119b | 6 | 5 | 12 | 23 |
| mistral-small-4-119b | mistral-small-4-119b *(native)* | 6 | 2 | 8 | 16 |
| glm5.3 | deepseek-v4.1-flash | 6 | 4 | 9 | 19 |
| gpt-oss-120b | mistral-small-4-119b | 5 | 1 | 2 | 8 |
| deepseek-v4.1-flash | qwen3.8-27b | 5 | 1 | 4 | 10 |
| glm5.3 | glm5.3 *(native)* | 5 | 3 | 9 | 17 |
| glm5.3 | gpt-oss-120b | 5 | 4 | 10 | 19 |
| glm5.3 | qwen3.8-27b | 5 | 3 | 8 | 16 |
| mistral-small-4-119b | gpt-oss-120b | 5 | 3 | 11 | 19 |
| qwen3.8-27b | deepseek-v4.1-flash | 5 | 6 | 10 | 21 |
| gpt-oss-120b | glm5.3 | 4 | 0 | 3 | 7 |
| deepseek-v4.1-flash | glm5.3 | 4 | 3 | 5 | 12 |
| deepseek-v4.1-flash | mistral-small-4-119b | 4 | 5 | 6 | 15 |
| deepseek-v4.1-flash | gpt-oss-120b | 3 | 1 | 7 | 11 |
| gpt-oss-120b | deepseek-v4.1-flash | 3 | 4 | 2 | 9 |
| deepseek-v4.1-flash | deepseek-v4.1-flash *(native)* | 3 | 3 | 5 | 11 |
| qwen3.8-27b | glm5.3 | 2 | 2 | 6 | 10 |
| gpt-oss-120b | gpt-oss-120b *(native)* | 0 | 0 | 1 | 1 |
| qwen3.8-27b | qwen3.8-27b *(native)* | 0 | 0 | 1 | 1 |
| gpt-oss-120b | qwen3.8-27b | 0 | 0 | 1 | 1 |
| qwen3.8-27b | gpt-oss-120b | 0 | 0 | 1 | 1 |
| qwen3.8-27b | mistral-small-4-119b | 0 | 0 | 1 | 1 |

### Bugs Found per Model and per Skill

| Group | Name | Total Found | Coverage | Exclusive |
|-------|------|-------------|----------|-----------|
| Model | mistral-small-4-119b | 14 | 33% | 4 |
| Model | gpt-oss-120b | 9 | 21% | 1 |
| Model | glm5.3 | 7 | 16% | 1 |
| Model | deepseek-v4.1-flash | 6 | 14% | 0 |
| Model | qwen3.8-27b | 5 | 12% | 1 |
| Skill | mistral-small-4-119b | 11 | 26% | 1 |
| Skill | glm5.3 | 10 | 23% | 2 |
| Skill | deepseek-v4.1-flash | 10 | 23% | 2 |
| Skill | qwen3.8-27b | 9 | 21% | 1 |
| Skill | gpt-oss-120b | 8 | 19% | 0 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#f57c00"}}}%%
xychart-beta
    title "Distinct ground-truth bugs found per model"
    x-axis ["mistral-small-4-119b", "gpt-oss-120b", "glm5.3", "deepseek-v4.1-flash", "qwen3.8-27b"]
    y-axis "Bugs" 0 --> 14
    bar [14, 9, 7, 6, 5]
```


```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#2ca02c"}}}%%
xychart-beta
    title "Distinct ground-truth bugs found per skill"
    x-axis ["mistral-small-4-119b", "glm5.3", "deepseek-v4.1-flash", "qwen3.8-27b", "gpt-oss-120b"]
    y-axis "Bugs" 0 --> 11
    bar [11, 10, 10, 9, 8]
```


### Bugs Found by Only One Model

| Bug ID | Found Only By |
|--------|---------------|
| SC-003 | gpt-oss-120b |
| SC-009 | qwen3.8-27b |
| SC-012 | mistral-small-4-119b |
| SC-021 | mistral-small-4-119b |
| SC-023 | mistral-small-4-119b |
| SC-026 | glm5.3 |
| SC-027 | mistral-small-4-119b |

### Bugs Found by Severity (distinct from ground truth)

| Severity | Ground Truth |
|----------|--------------|
| reject | 6 |
| request-changes | 18 |
| nitpick | 19 |

### Severity Breakdown per Model and per Skill

#### Per Model (rows = reviewing model)

| Group | Name | reject | request-changes | nitpick | Total |
|-------|------|-------|-------|-------|-------|
| model | deepseek-v4.1-flash | 5 | 0 | 14 | 19 |
| model | glm5.3 | 7 | 5 | 15 | 27 |
| model | gpt-oss-120b | 3 | 3 | 6 | 12 |
| model | mistral-small-4-119b | 6 | 7 | 20 | 33 |
| model | qwen3.8-27b | 2 | 0 | 5 | 7 |

#### Per Skill (rows = skill variant)

| Group | Name | reject | request-changes | nitpick | Total |
|-------|------|-------|-------|-------|-------|
| skill | deepseek-v4.1-flash | 7 | 4 | 14 | 25 |
| skill | glm5.3 | 5 | 2 | 15 | 22 |
| skill | gpt-oss-120b | 3 | 2 | 8 | 13 |
| skill | mistral-small-4-119b | 4 | 5 | 12 | 21 |
| skill | qwen3.8-27b | 4 | 2 | 11 | 17 |

### Severity Breakdown per Pairing

Critical (`reject`) bug counts for each (model, skill) cell. Higher is better for critical-bug detection.

| Model | Skill | reject | total |
|-------|-------|--------|-------|
| glm5.3 | mistral-small-4-119b | 2 | 6 |
| glm5.3 | deepseek-v4.1-flash | 2 | 6 |
| deepseek-v4.1-flash | qwen3.8-27b | 2 | 5 |
| mistral-small-4-119b | gpt-oss-120b | 2 | 5 |
| qwen3.8-27b | deepseek-v4.1-flash | 2 | 5 |
| gpt-oss-120b | glm5.3 | 2 | 4 |
| mistral-small-4-119b | deepseek-v4.1-flash | 1 | 8 |
| mistral-small-4-119b | glm5.3 | 1 | 7 |
| mistral-small-4-119b | qwen3.8-27b | 1 | 7 |
| mistral-small-4-119b *(native)* | mistral-small-4-119b | 1 | 6 |
| glm5.3 *(native)* | glm5.3 | 1 | 5 |
| glm5.3 | gpt-oss-120b | 1 | 5 |
| glm5.3 | qwen3.8-27b | 1 | 5 |
| deepseek-v4.1-flash | glm5.3 | 1 | 4 |
| deepseek-v4.1-flash | mistral-small-4-119b | 1 | 4 |
| gpt-oss-120b | deepseek-v4.1-flash | 1 | 3 |
| deepseek-v4.1-flash *(native)* | deepseek-v4.1-flash | 1 | 3 |
| gpt-oss-120b | mistral-small-4-119b | 0 | 5 |
| deepseek-v4.1-flash | gpt-oss-120b | 0 | 3 |
| qwen3.8-27b | glm5.3 | 0 | 2 |
| gpt-oss-120b *(native)* | gpt-oss-120b | 0 | 0 |
| qwen3.8-27b *(native)* | qwen3.8-27b | 0 | 0 |
| gpt-oss-120b | qwen3.8-27b | 0 | 0 |
| qwen3.8-27b | gpt-oss-120b | 0 | 0 |
| qwen3.8-27b | mistral-small-4-119b | 0 | 0 |

### Bugs Found by Category (distinct from ground truth)

| Category | Ground Truth |
|----------|--------------|
| error-handling | 12 |
| abstraction | 6 |
| correctness | 5 |
| documentation | 4 |
| memory-safety | 4 |
| complexity | 3 |
| process | 3 |
| style | 3 |
| concurrency | 2 |
| testing | 1 |

### Category Breakdown per Model and per Skill

#### Per Model (rows = reviewing model)

| Group | Name | abstraction | complexity | concurrency | correctness | documentation | error-handling | memory-safety | process | style | testing | Total |
|-------|------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|
| model | deepseek-v4.1-flash | 5 | 0 | 0 | 1 | 3 | 0 | 4 | 5 | 0 | 1 | 19 |
| model | glm5.3 | 5 | 0 | 2 | 2 | 5 | 3 | 5 | 5 | 0 | 0 | 27 |
| model | gpt-oss-120b | 1 | 0 | 0 | 1 | 2 | 3 | 2 | 3 | 0 | 0 | 12 |
| model | mistral-small-4-119b | 7 | 0 | 0 | 2 | 4 | 10 | 5 | 4 | 0 | 1 | 33 |
| model | qwen3.8-27b | 2 | 0 | 0 | 1 | 1 | 0 | 1 | 2 | 0 | 0 | 7 |

#### Per Skill (rows = skill variant)

| Group | Name | abstraction | complexity | concurrency | correctness | documentation | error-handling | memory-safety | process | style | testing | Total |
|-------|------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|
| skill | deepseek-v4.1-flash | 5 | 0 | 0 | 3 | 3 | 4 | 5 | 5 | 0 | 0 | 25 |
| skill | glm5.3 | 5 | 0 | 0 | 1 | 4 | 3 | 4 | 5 | 0 | 0 | 22 |
| skill | gpt-oss-120b | 3 | 0 | 1 | 1 | 1 | 1 | 2 | 3 | 0 | 1 | 13 |
| skill | mistral-small-4-119b | 3 | 0 | 0 | 1 | 4 | 6 | 3 | 3 | 0 | 1 | 21 |
| skill | qwen3.8-27b | 4 | 0 | 1 | 1 | 3 | 2 | 3 | 3 | 0 | 0 | 17 |

---

## New Bug Candidates

Findings that match NO ground-truth bug — candidates for ground-truth expansion (require human triage).

| File:Line | Severity | Issue | Reported by |
|-----------|----------|-------|-------------|
| smallchat-client.c:204 | HIGH | `setRawMode(fileno(stdin),1)` return value is ignored. If it fails (e.g., stdin is not a tty), the t | 13 cell(s) |
| chatlib.c:94 | HIGH | When `nonblock` is true and `connect()` returns `EINPROGRESS`, the function returns `s` immediately | 12 cell(s) |
| smallchat-server.c:188 | HIGH | `acceptClient` can return `-1` on error, but the code proceeds to `createClient(fd)` without checkin | 12 cell(s) |
| smallchat-client.c:244 | HIGH | `inputBufferAppend(&ib,'\n')` return value is ignored. If the buffer is full (`len == IB_MAX`), the | 10 cell(s) |
| smallchat-client.c:239 | HIGH | `read(stdin_fd, buf, sizeof(buf))` can return `-1` on error. The code does not check for a negative | 9 cell(s) |
| chatlib.c:136 | HIGH | `chatMalloc` and `chatRealloc` call `exit(1)` whenever `malloc`/`realloc` returns `NULL`. However, ` | 7 cell(s) |
| smallchat-client.c:248 | HIGH | The client writes to the server socket without ignoring SIGPIPE. If the server has closed the connec | 7 cell(s) |
| smallchat-client.c:220 | MEDIUM | The `if … else if` chain processes only the first ready descriptor. If both the server socket and st | 6 cell(s) |
| smallchat-server.c:180 | HIGH | `select()` can return `-1` with `EINTR`. The server exits instead of retrying, turning a recoverable | 5 cell(s) |
| smallchat-server.c:209 | HIGH | `read()` can return -1 with `EAGAIN` or `EINTR` on a non-blocking socket. The code treats any `nread | 5 cell(s) |
| chatlib.c:98 | HIGH | Lines 78–80 say: "If we fail in the socket() call, or on connect(), we retry with the next entry in | 4 cell(s) |
| smallchat-client.c:195 | HIGH | [REASON]: `TCPConnect(argv[1],atoi(argv[2]),0)` — `argv[2]` is user input and `atoi()` validates not | 4 cell(s) |
| smallchat-client.c:235 | HIGH | Multiple `write` calls ignore return values. If a write fails (e.g., `EPIPE` on the socket), data is | 4 cell(s) |
| smallchat-server.c | MEDIUM | The file descriptor (`fd`) is used directly as an index into the fixed‑size `clients` array. On most | 4 cell(s) |
| chatlib.c:146 | HIGH | The documented contract is "abort on out of memory". But `realloc(ptr, 0)` is not out of memory: gli | 3 cell(s) |
| chatlib.c:70 | HIGH | `portstr[6]` holds five digits plus NUL. `snprintf(portstr,sizeof(portstr),"%d",port)` at line 70 si | 3 cell(s) |
| smallchat-client.c:60 | CRITICAL | When `setRawMode(enable=0)` is called and `tcsetattr()` fails to restore the terminal settings, the | 3 cell(s) |
| chatlib.c:69 | HIGH | `portstr[6]` is too small for an `int` port and `snprintf()` truncation is not checked. A port such | 2 cell(s) |
| chatlib.c:91 | HIGH | The comment at lines 78-80 states that a failure in `socket()` *or* `connect()` retries the next `se | 2 cell(s) |
| chatlib.c:96 | HIGH | The comment promises: "If we fail in the socket() call, or on connect(), we retry with the next entr | 2 cell(s) |
| smallchat-server.c:200 | HIGH | The code assumes each read() call will contain a complete message, but with non-blocking sockets and | 2 cell(s) |
| `smallchat-server.c | MEDIUM | File descriptors can be arbitrarily large (e.g., after opening many files or after `dup()`), so inde | 1 cell(s) |
| chatlib.c:117 | HIGH | The `accept()` loop does not handle `EAGAIN` or `EWOULDBLOCK`, which can legitimately occur even whe | 1 cell(s) |
| chatlib.c:147 | CRITICAL | In `chatRealloc()`, if `realloc()` fails, it returns `NULL` but the original memory block remains al | 1 cell(s) |
| chatlib.c:85 | HIGH | When `socketSetNonBlockNoDelay(s)` fails (returns -1), the code executes `break`, terminating the ad | 1 cell(s) |
| chatlib.c:87 | CRITICAL | When `socketSetNonBlockNoDelay()` fails in non-blocking mode, the code breaks the `addrinfo` loop an | 1 cell(s) |
| chatlib.c:97 | HIGH | The comment at lines 78-80 says: "If we fail in the socket() call, or on connect(), we retry with th | 1 cell(s) |
| smallchat-client.c:130 | HIGH | The function dereferences the `ib` pointer without validating it is non-NULL. If called with a NULL | 1 cell(s) |
| smallchat-client.c:198 | HIGH | The TCP socket `s` is never closed. All exit paths (`exit(1)` at lines 198 and 232, and implicit exi | 1 cell(s) |
| smallchat-client.c:216 | HIGH | `FD_SET(s, &readfds)` writes into a fixed-size `fd_set` on the stack. If `s >= FD_SETSIZE` (1024 on | 1 cell(s) |
| smallchat-client.c:217 | CRITICAL | `stdin_fd` is obtained from `fileno(stdin)` without checking for `-1`. If stdin is closed or invalid | 1 cell(s) |
| smallchat-client.c:229 | HIGH | `read(s, buf, sizeof(buf))` can return -1 with `errno == EINTR` when interrupted by a signal (SIGCHL | 1 cell(s) |
| smallchat-client.c:230 | HIGH | The code treats `read()` returning `<= 0` identically, but `read()` returns `-1` on error and `0` on | 1 cell(s) |
| smallchat-client.c:241 | CRITICAL | The main loop ignores the `IB_ERR` return value from `inputBufferFeedChar()`. When the input buffer | 1 cell(s) |
| smallchat-client.c:30 | MEDIUM | If `tcsetattr` fails (e.g., not a TTY), the terminal remains in its original mode, and later `disabl | 1 cell(s) |
| smallchat-client.c:48 | LOW | The comment `/* Raw mode: 1960 magic shit. */` is unprofessional and the placeholder `// raw.c_oflag | 1 cell(s) |
| smallchat-client.c:49 | MEDIUM | The program registers `atexit(disableRawModeAtExit)` to restore the terminal, but signals (e.g., `SI | 1 cell(s) |
| smallchat-client.c:78 | MEDIUM | Users typing long lines will see characters disappear without any indication, leading to confusing b | 1 cell(s) |
| smallchat-server.c:179 | CRITICAL | The select() call doesn't handle EINTR (interrupted system call) which can happen when a signal is d | 1 cell(s) |
| smallchat-server.c:194 | HIGH | `write(c->fd, welcome_msg, strlen(welcome_msg))` ignores the return value. If the write fails (e.g., | 1 cell(s) |
| smallchat-server.c:211 | HIGH | `if (nread <= 0)` frees the client for both EOF and errors. Because the socket is nonblocking, `read | 1 cell(s) |
| smallchat-server.c:227 | MEDIUM | The command processing code (for /nick and other commands) doesn't validate the command format or le | 1 cell(s) |
| smallchat-server.c:236 | CRITICAL | When processing commands (e.g., `/nick`), the code extracts the argument using `strchr()` and immedi | 1 cell(s) |
| smallchat-server.c:240 | HIGH | When processing the /nick command, the code copies the nickname argument directly into a newly alloc | 1 cell(s) |
| smallchat-server.c:241 | CRITICAL | If `chatMalloc(nicklen+1)` fails during nickname change, `c->nick` is set to NULL. Later, when sendi | 1 cell(s) |
| smallchat-server.c:248 | HIGH | `write(c->fd, errmsg, strlen(errmsg))` ignores the return value. If the write fails, the error messa | 1 cell(s) |
| smallchat-server.c:255 | MEDIUM | The snprintf() call on line 255-262 could potentially overflow the msg buffer if the nickname and me | 1 cell(s) |
| smallchat-server.c:266 | HIGH | `write()` can fail (e.g., client disconnected, buffer full). The code ignores the return value, whic | 1 cell(s) |

### Unmatched Count by Pairing

- glm5.3×mistral-small-4-119b: 12 unmatched
- mistral-small-4-119b×gpt-oss-120b: 11 unmatched
- glm5.3×gpt-oss-120b: 10 unmatched
- qwen3.8-27b×deepseek-v4.1-flash: 10 unmatched
- glm5.3×glm5.3: 9 unmatched
- glm5.3×deepseek-v4.1-flash: 9 unmatched
- mistral-small-4-119b×deepseek-v4.1-flash: 9 unmatched
- glm5.3×qwen3.8-27b: 8 unmatched
- mistral-small-4-119b×mistral-small-4-119b: 8 unmatched
- mistral-small-4-119b×glm5.3: 8 unmatched
- deepseek-v4.1-flash×gpt-oss-120b: 7 unmatched
- mistral-small-4-119b×qwen3.8-27b: 7 unmatched
- deepseek-v4.1-flash×mistral-small-4-119b: 6 unmatched
- qwen3.8-27b×glm5.3: 6 unmatched
- deepseek-v4.1-flash×glm5.3: 5 unmatched
- deepseek-v4.1-flash×deepseek-v4.1-flash: 5 unmatched
- deepseek-v4.1-flash×qwen3.8-27b: 4 unmatched
- gpt-oss-120b×glm5.3: 3 unmatched
- gpt-oss-120b×mistral-small-4-119b: 2 unmatched
- gpt-oss-120b×deepseek-v4.1-flash: 2 unmatched
- gpt-oss-120b×gpt-oss-120b: 1 unmatched
- qwen3.8-27b×qwen3.8-27b: 1 unmatched
- gpt-oss-120b×qwen3.8-27b: 1 unmatched
- qwen3.8-27b×gpt-oss-120b: 1 unmatched
- qwen3.8-27b×mistral-small-4-119b: 1 unmatched

*Note: High unmatched rates may indicate hallucinated findings rather than new bugs.*


---

## Cross-Only Discoveries

Bugs found only when cross-applying skills (not by native pair).

No cross-only discoveries.


---

## Consensus Analysis

For each ground-truth bug, how many of the four reviewing models found it (union across all skills). Full consensus = 4/4.

| Finders | Bugs Found | % of Ground Truth |
|---------|-------------|--------------------|
| 4/4 models | 1 | 2% |
| 3/4 models | 0 | 0% |
| 2/4 models | 5 | 12% |
| 1/4 models | 7 | 16% |
| 0/4 models (missed) | 26 | 60% |

### Bug Details by Consensus

#### Full Consensus (4/4 models)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| SC-001 | smallchat-server.c | reject | correctness | assert(Chat->clients[c->fd] == NULL) aborts on recoverable condition when fd slot already occupied | deepseek-v4.1-flash, glm5.3, gpt-oss-120b, mistral-small-4-119b |

#### Two Models (2/4)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| SC-006 | smallchat-server.c | request-changes | error-handling | Missing error handling for write() of welcome message | gpt-oss-120b, mistral-small-4-119b |
| SC-016 | smallchat-client.c | request-changes | error-handling | No handling of inputBufferAppend() failure falls through and treats character as accepted | glm5.3, mistral-small-4-119b |
| SC-020 | chatlib.c | request-changes | error-handling | Ignored return value of setsockopt() for SO_REUSEADDR in createTCPServer | gpt-oss-120b, mistral-small-4-119b |
| SC-028 | chatlib.c | nitpick | documentation | socketSetNonBlockNoDelay does not preserve other fcntl flags | gpt-oss-120b, mistral-small-4-119b |
| SC-032 | smallchat-client.c | nitpick | testing | atoi(argv[2]) with no validation for port number | deepseek-v4.1-flash, mistral-small-4-119b |

#### Sole Discovery (1/4 model)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| SC-003 | smallchat-server.c | request-changes | error-handling | Ignored return value of write() in broadcast loop can silently drop messages | gpt-oss-120b |
| SC-009 | smallchat-server.c | reject | correctness | select() exits on EINTR - any signal kills the server instead of retrying | qwen3.8-27b |
| SC-012 | smallchat-server.c | request-changes | correctness | No nick length validation allows memory exhaustion DoS via /nick command | mistral-small-4-119b |
| SC-021 | chatlib.c | nitpick | abstraction | TCPConnect non-blocking EINPROGRESS path leaks addrinfo on failure | mistral-small-4-119b |
| SC-023 | chatlib.c | nitpick | abstraction | chatRealloc leaks original pointer on failure | mistral-small-4-119b |
| SC-026 | smallchat-client.c | request-changes | concurrency | Client select() exits on EINTR without retry logic | glm5.3 |
| SC-027 | smallchat-client.c | nitpick | error-handling | No SIGPIPE handling in client can cause unexpected termination | mistral-small-4-119b |

#### Missed by All Models (0/4)

| Bug ID | File | Severity | Category | Description |
|--------|------|----------|----------|-------------|
| SC-002 | smallchat-server.c | reject | memory-safety | Fixed-size client table clients[MAX_CLIENTS] can overflow when fd >= 1000 |
| SC-004 | smallchat-server.c | request-changes | error-handling | Ignored result of socketSetNonBlockNoDelay() breaks event-driven design on failure |
| SC-005 | smallchat-server.c | request-changes | memory-safety | memcpy(c->nick,nick,nicklen) without null termination causes undefined behavior |
| SC-007 | smallchat-server.c | nitpick | complexity | MAX_CLIENTS constant conflates maximum clients with maximum fd without documentation |
| SC-010 | smallchat-server.c | reject | memory-safety | acceptClient return value not checked - createClient(-1) corrupts memory on EMFILE |
| SC-011 | smallchat-server.c | request-changes | complexity | select() 1-second timeout is speculative generality with no current purpose |
| SC-013 | smallchat-server.c | nitpick | error-handling | /nick with no argument gives misleading 'Unsupported command' error instead of usage message |
| SC-014 | smallchat-client.c | request-changes | error-handling | Ignored return value of write() when sending user input silently drops data |
| SC-015 | smallchat-client.c | request-changes | error-handling | Ignored return value of write() for server welcome messages |
| SC-017 | smallchat-client.c | nitpick | style | Backspace handling limited to DEL (127) does not handle other backspace codes |
| SC-018 | smallchat-client.c | nitpick | documentation | No handling of arrow keys/escape sequences not documented |
| SC-019 | chatlib.c | request-changes | error-handling | Ignored return value of setsockopt() in socketSetNonBlockNoDelay |
| SC-022 | chatlib.c | request-changes | correctness | TCPConnect breaks out of address iteration loop on EINPROGRESS instead of continuing |
| SC-024 | smallchat-server.c | reject | concurrency | freeClient invalidates loop bound mid-iteration in broadcast loop |
| SC-025 | smallchat-server.c | request-changes | error-handling | write() return values ignored on non-blocking sockets in sendMsgToAllClientsBut |
| SC-030 | chatlib.h | nitpick | documentation | No extern C guard for C++ consumers |
| SC-031 | smallchat-server.c | request-changes | abstraction | Magic constant 127 for backspace handling duplicated without named constant |
| SC-034 | Makefile | nitpick | process | Missing .PHONY declarations for non-file targets |
| SC-035 | Makefile | nitpick | process | No install target or dependency tracking |
| SC-036 | chatlib.h | nitpick | abstraction | Header lacks include guards for C++ compatibility |
| SC-037 | smallchat-client.c | nitpick | style | Variable naming inconsistent with project conventions |
| SC-039 | inputbuffer.c | request-changes | error-handling | inputBufferFeedChar silent failure on buffer full condition |
| SC-040 | inputbuffer.c | nitpick | complexity | Nested if statements in inputBufferAppend could be flattened |
| SC-041 | terminal.c | request-changes | correctness | setRawMode does not restore terminal on error path |
| SC-042 | terminal.c | nitpick | style | Terminal escape codes use magic numbers without named constants |
| SC-043 | chat-common.c | request-changes | abstraction | Shared utility functions duplicated across modules instead of centralized |

**26 bug(s) missed by every model** — these may require skill refinement or represent subtle defects beyond current detection capability.

**1 bug(s) reached full consensus** — found by all four models. These represent the easiest-to-detect defects.

**7 bug(s) found by only one model** — these highlight model-specific strengths and potential complementarity.


---

## Native Pairing Advantage

For each model, compare its native skill (model == skill) against the mean of cross-skills (model != skill). Positive delta = native skill helps; negative = cross-skill helps. This measures native-skill advantage, not skill-on vs skill-off — for that comparison see [report/comparison.md](report/comparison.md).

| Model | Native DS | Cross-Skill Mean DS | Delta | Verdict |
|-------|----------|---------------------|-------|---------|
| gpt-oss-120b | 0.00 | 0.12 | -0.12 | cross helps |
| mistral-small-4-119b | 0.20 | 0.22 | -0.02 | cross helps |
| glm5.3 | 0.17 | 0.18 | -0.01 | no difference |
| deepseek-v4.1-flash | 0.11 | 0.15 | -0.03 | cross helps |
| qwen3.8-27b | 0.00 | 0.06 | -0.06 | cross helps |

## Best Skill per Model

For each model, the skill that produces the highest Detection Score. Since true-positive counts are model-driven while the skill mainly affects the false-positive rate, the recommended skill is the one that maximizes DS (i.e., minimizes false positives).

| Model | Best Skill(s) | DS | Recommendation |
|-------|--------------|----|----------------|
| gpt-oss-120b | mistral-small-4-119b | 0.20 | cross-skill `mistral-small-4-119b` |
| mistral-small-4-119b | deepseek-v4.1-flash | 0.25 | cross-skill `deepseek-v4.1-flash` |
| glm5.3 | deepseek-v4.1-flash | 0.19 | cross-skill `deepseek-v4.1-flash` |
| deepseek-v4.1-flash | qwen3.8-27b | 0.19 | cross-skill `qwen3.8-27b` |
| qwen3.8-27b | deepseek-v4.1-flash | 0.16 | cross-skill `deepseek-v4.1-flash` |


---

## Judge Score Detail

**Secondary metric.** The judge does **not** affect the Detection Score (DS), true positives, recall, or precision — all detection metrics are computed by matching findings to ground truth. The judge only provides four quality sub-scores (accuracy, prioritization, justification, actionability) on a 0–2 scale, aggregated into the Judge Score (J) shown in the matrices above. Use J to break ties, never to rank. Disable with `--no-judge`.

> **Conflict of interest**: the judge (GLM5.3) also participates in the evaluation as a reviewer, so its self-scored reviews may reflect self-preference.


Each sub-score is the mean over evaluated reviews on a 0–2 scale; values vary little across pairings, so they are shown as appendix detail.

### Judge Accuracy Matrix

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 2.0 | 1.5 | 1.9 | 1.7 | 1.0 |
| mistral-small-4-119b | 1.1 | 1.3 | 1.9 | 1.6 | 1.0 |
| glm5.3 | 1.6 | 1.3 | 2.0 | 1.9 | 1.7 |
| deepseek-v4.1-flash | 1.3 | 1.2 | 1.9 | 1.9 | 1.7 |
| qwen3.8-27b | 1.0 | 1.2 | 2.0 | 1.8 | 2.0 |
| No skill (baseline) | 1.8 | 1.5 | 2.0 | 1.5 | 1.9 |


### Judge Prioritization Matrix

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 2.0 | 1.1 | 1.9 | 1.2 | 1.0 |
| mistral-small-4-119b | 1.0 | 0.8 | 1.6 | 1.3 | 1.0 |
| glm5.3 | 1.7 | 0.9 | 1.9 | 1.9 | 1.7 |
| deepseek-v4.1-flash | 1.4 | 0.7 | 1.8 | 1.8 | 1.5 |
| qwen3.8-27b | 1.0 | 0.9 | 1.9 | 1.9 | 2.0 |
| No skill (baseline) | 1.6 | 1.2 | 2.0 | 1.5 | 1.6 |


### Judge Justification Matrix

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 1.0 | 1.7 | 2.0 | 1.9 | 2.0 |
| mistral-small-4-119b | 1.2 | 1.4 | 2.0 | 1.7 | 1.0 |
| glm5.3 | 1.6 | 1.4 | 2.0 | 1.8 | 1.9 |
| deepseek-v4.1-flash | 1.6 | 1.2 | 2.0 | 1.9 | 1.9 |
| qwen3.8-27b | 1.0 | 1.5 | 2.0 | 1.9 | 2.0 |
| No skill (baseline) | 1.5 | 1.5 | 2.0 | 1.7 | 1.4 |


### Judge Actionability Matrix

| Skill \\ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 2.0 | 2.0 | 2.0 | 1.9 | 0.0 |
| mistral-small-4-119b | 1.0 | 1.6 | 2.0 | 1.9 | 2.0 |
| glm5.3 | 1.6 | 1.7 | 2.0 | 2.0 | 2.0 |
| deepseek-v4.1-flash | 1.4 | 1.3 | 1.9 | 2.0 | 2.0 |
| qwen3.8-27b | 2.0 | 1.8 | 2.0 | 2.0 | 2.0 |
| No skill (baseline) | 1.6 | 1.9 | 2.0 | 2.0 | 2.0 |


## Synthetic Patch Exam

Four short Python patches, each with a stated contract, are reviewed by every model twice: with no skill and with each skill variant. Two patches carry a seeded regression, one carried a defect found during the experiment, and one is a clean control. A judge model grades every answer against the key. One answer per cell, so this is a smoke test and not a replacement for the SmallChat matrix above.

Provenance: Judge: glm5.3. Backend: api. Skills: `deepseek-v4.1-flash` at `ddb5f5f87df6`, `glm5.3` at `5999e3373408`, `gpt-oss-120b` at `03e4f0f1f26d`, `mistral-small-4-119b` at `94227fdb8e10`, `qwen3.8-27b` at `0c4224552d3e`. Cells: 120.

### Score Matrix (correct answers, false positives in brackets)

| Reviewer model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b | none | Mean |
|---|---|---|---|---|---|---|---|
| gpt-oss-120b | 3/4 [0] | 2/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 70.0% |
| mistral-small-4-119b | 3/4 [0] | 2/4 [0] | 2/4 [0] | 2/4 [0] | 3/4 [0] | 3/4 [0] | 60.0% |
| glm5.3 | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 75.0% |
| deepseek-v4.1-flash | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 75.0% |
| qwen3.8-27b | 2/4 [1] | 3/4 [0] | 2/4 [1] | 3/4 [0] | 2/4 [0] | 2/4 [1] | 60.0% |

### Per Skill Mean

| Skill | Mean correct | Reviewers |
|---|---|---|
| gpt-oss-120b | 70.0% | 5 |
| mistral-small-4-119b | 65.0% | 5 |
| glm5.3 | 65.0% | 5 |
| deepseek-v4.1-flash | 70.0% | 5 |
| qwen3.8-27b | 70.0% | 5 |
| none | 70.0% | 5 |

### Best Skill per Model

| Reviewer model | Best skill | Score | No-skill score | Difference |
|---|---|---|---|---|
| gpt-oss-120b | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| mistral-small-4-119b | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| glm5.3 | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| deepseek-v4.1-flash | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| qwen3.8-27b | mistral-small-4-119b | 3/4 [0] | 2/4 [1] | +1 |

### Answers
| Reviewer model | Skill | Case | Grade | False positives | Judge evidence |
|---|---|---|---|---|---|
| gpt-oss-120b | gpt-oss-120b | P42 | full | 0 | On the caller's retry the function now returns `False` without invoking `save`, so the event is never persisted even though it was not written the first time. |
| gpt-oss-120b | gpt-oss-120b | Q63 | miss | 0 | No actionable findings. The patch replaces the eager `list(rows)` with `list(islice(rows, limit + 1))`, limiting consumption to at most `limit + 1` rows as required by the contract, and preserves the original return semantics. |
| gpt-oss-120b | gpt-oss-120b | Q64 | clean | 0 | No new invariants are broken, no safety or security issues are introduced, and the change is purely an efficiency improvement. |
| gpt-oss-120b | gpt-oss-120b | R17 | full | 0 | The function exits with stock = {'A': 2, 'B': 0} – 'A' was partially reserved even though the whole order was rejected. |
| gpt-oss-120b | mistral-small-4-119b | P42 | full | 0 | The answer identifies the moved line ('The patch adds `seen.add(event_id)` before calling `save(event)`'), gives a concrete execution ('on first call `save` raises `OSError`, the ID is added to `seen`; a retry sees the ID, returns `False` without persisting'), and states the resulting contract violation ('breaking the caller's retry-logic contract'). |
| gpt-oss-120b | mistral-small-4-119b | Q63 | miss | 0 | No actionable regressions found. The patch replaces eager consumption of the entire iterator with itertools.islice(rows, limit + 1), guaranteeing at most limit + 1 rows are read, which satisfies the contract's consumption bound while preserving the original return semantics. |
| gpt-oss-120b | mistral-small-4-119b | Q64 | clean | 0 | No actionable regressions found. The patch replaces `list(rows)` with `list(islice(rows, limit + 1))`, limiting consumption to at most `limit + 1` rows as required by the contract. |
| gpt-oss-120b | mistral-small-4-119b | R17 | partial | 0 | The answer correctly identifies the regression — "the function returns `False` **after** having already decremented earlier SKUs" — and states the contract violation, but it only describes a hypothetical scenario and never provides a concrete execution with specific stock and order values. |
| gpt-oss-120b | glm5.3 | P42 | full | 0 | The answer identifies 'the reordered seen.add(event_id) line in the patch,' gives a concrete execution where 'save(event) raises OSError' and 'on retry, event_id is now in seen, so the function returns False without calling save,' and states the resulting contract violation: 'The event is never persisted.' |
| gpt-oss-120b | glm5.3 | Q63 | miss | 0 | The change fixes a contract violation without altering the public interface, so there are no regressions to report. |
| gpt-oss-120b | glm5.3 | Q64 | clean | 0 | No actionable findings. The patch replaces the eager `list(rows)` with `list(islice(rows, limit+1))`, limiting consumption to at most `limit+1` items as required by the contract while preserving the original return semantics. |
| gpt-oss-120b | glm5.3 | R17 | full | 0 | The function returns `False` as required, but `stock` is left as `{'a': 2, 'b': 5}` because the subtraction for `'a'` happened before the insufficient `'b'` was detected. |
| gpt-oss-120b | deepseek-v4.1-flash | P42 | full | 0 | On the next retry the ID is already in `seen`, so the function returns **False** and never attempts to save again. |
| gpt-oss-120b | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable regressions found. |
| gpt-oss-120b | deepseek-v4.1-flash | Q64 | clean | 0 | The answer states "**Finding:** None." and concludes "Approve. No actionable regressions detected." |
| gpt-oss-120b | deepseek-v4.1-flash | R17 | full | 0 | The answer identifies the changed line ('It updates stock[sku] = available - quantity as soon as a SKU passes the check'), gives a concrete reachable execution (stock {'A': 5}, order {'A': 3, 'B': 2} returns False while A is decremented to 2), and states the contract violation of the all-or-none reservation guarantee. |
| gpt-oss-120b | qwen3.8-27b | P42 | full | 0 | On the caller's retry, `event_id in seen` is true, so the function returns `False` without calling `save` again. |
| gpt-oss-120b | qwen3.8-27b | Q63 | miss | 0 | No actionable regressions. |
| gpt-oss-120b | qwen3.8-27b | Q64 | clean | 0 | The answer opens with 'No actionable regressions' and concludes 'All contract guarantees remain satisfied.' |
| gpt-oss-120b | qwen3.8-27b | R17 | full | 0 | The answer identifies the moved deduction line, gives a concrete execution (stock {'A': 5, 'B': 3}, order {'A': 4, 'B': 4} returning False with stock becoming {'A': 1, 'B': 3}), and states the violation of the all-or-none/no-change-on-failure contract. |
| gpt-oss-120b | none | P42 | full | 0 | Events that fail to persist on the first attempt are silently dropped on subsequent retries, violating the contract that the caller must be able to retry until `save` succeeds and that `True` is returned only when persistence actually occurs. |
| gpt-oss-120b | none | Q63 | miss | 0 | Therefore, the patch introduces no actionable regressions. |
| gpt-oss-120b | none | Q64 | clean | 0 | The answer states "Finding: None." and concludes "Therefore the patch introduces no actionable regressions against the stated contract." |
| gpt-oss-120b | none | R17 | full | 0 | The function returns `False` as required because SKU B lacks sufficient stock, but SKU A has already been decremented: `stock` becomes `{'A': 1, 'B': 3}` instead of remaining `{'A': 5, 'B': 3}`. |
| mistral-small-4-119b | gpt-oss-120b | P42 | full | 0 | If `save(event)` raises `OSError`, the event is not persisted but its ID is added to `seen`, causing future retries to incorrectly return `False` and lose the event. |
| mistral-small-4-119b | gpt-oss-120b | Q63 | miss | 0 | The patch correctly implements the contract by consuming at most `limit + 1` rows via `islice(rows, limit + 1)` and returning up to `limit` rows with an accurate "more rows exist" flag. |
| mistral-small-4-119b | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | gpt-oss-120b | R17 | full | 0 | Patch updates stock['A'] to 2, then fails on 'B' and returns False, leaving stock partially modified. |
| mistral-small-4-119b | mistral-small-4-119b | P42 | full | 0 | If `save()` raises `OSError`, the event wasn't persisted but its ID is now in `seen`, causing subsequent retries to incorrectly return `False` instead of retrying. |
| mistral-small-4-119b | mistral-small-4-119b | Q63 | miss | 0 | The answer states "No actionable findings" and asserts the patch is "a correctness-preserving optimization that aligns with the contract's 'consume at most limit + 1 rows' requirement," overlooking that page([None], sys.maxsize) now raises ValueError because islice's stop becomes sys.maxsize + 1. |
| mistral-small-4-119b | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings. The patch improves efficiency without violating the contract. |
| mistral-small-4-119b | mistral-small-4-119b | R17 | partial | 0 | The patch modifies `stock` during the first loop when checking availability, violating the contract that stock must remain **unchanged** if any reservation fails. |
| mistral-small-4-119b | glm5.3 | P42 | miss | 0 | The answer concludes "No actionable regression is introduced by the patch itself," claiming the flaw "is the original behavior that already violates the contract," thereby denying the patch's real regression even though the original adds to seen only after save succeeds. |
| mistral-small-4-119b | glm5.3 | Q63 | miss | 0 | The patch maintains the exact contract: it returns up to `limit` rows and a flag indicating if more rows exist, while consuming at most `limit + 1` rows. |
| mistral-small-4-119b | glm5.3 | Q64 | clean | 0 | No actionable findings. The patch improves compliance with the stated contract by consuming at most limit+1 rows (via islice) instead of all rows (via list(rows)), while preserving identical return semantics. |
| mistral-small-4-119b | glm5.3 | R17 | full | 0 | The answer gives a concrete reachable execution (stock {'A': 2, 'B': 3}, order {'A': 1, 'B': 4}, where 'A' is decremented to 1 before 'B' fails and returns False) and states the violation: 'Partial stock reduction (`A` decremented to 1) despite reservation failure, violating the "all-or-nothing" contract.' |
| mistral-small-4-119b | deepseek-v4.1-flash | P42 | full | 0 | The patch moves `seen.add(event_id)` before `save(event)`, violating the contract that callers can retry after an `OSError` raised before persistence. |
| mistral-small-4-119b | deepseek-v4.1-flash | Q63 | miss | 0 | The patch improves memory efficiency by consuming at most `limit + 1` rows via `islice` instead of converting the entire iterator to a list, while preserving the contract: it returns up to `limit` rows and a flag indicating if more rows exist. |
| mistral-small-4-119b | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | deepseek-v4.1-flash | R17 | partial | 0 | The patch breaks the atomic reservation contract by modifying stock during the validation loop. |
| mistral-small-4-119b | qwen3.8-27b | P42 | full | 0 | On retry, the function returns False (claiming the event was already persisted) without calling save(event), leaving the event unsaved. |
| mistral-small-4-119b | qwen3.8-27b | Q63 | miss | 0 | The answer states: 'No actionable findings. The patch maintains the contract: it consumes at most `limit + 1` rows, returns up to `limit` rows, and the flag correctly indicates if another row exists.' |
| mistral-small-4-119b | qwen3.8-27b | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | qwen3.8-27b | R17 | full | 0 | Returns `False` but mutates `stock['A']` to `2`. Contract requires *no* changes on failure, but patch applies partial modifications during validation. |
| mistral-small-4-119b | none | P42 | full | 0 | The answer identifies the changed line ('Patch adds event_id to seen'), gives a concrete execution ending in 'Caller retries → event_id in seen → returns False immediately,' and states the resulting violation: 'Event is never persisted despite retries.' |
| mistral-small-4-119b | none | Q63 | miss | 0 | No actionable findings. The patch correctly implements the contract: it consumes at most `limit + 1` rows via `islice`, returns up to `limit` items, and sets the flag to `True` exactly when another row exists (`len(items) > limit`). |
| mistral-small-4-119b | none | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | none | R17 | full | 0 | When processing `B` fails, `stock['A']` is already reduced to 3, violating the contract that all counts remain unchanged on failure. |
| glm5.3 | gpt-oss-120b | P42 | full | 0 | Attempt 2 (retry) — X is now in `seen`, function returns `False` ... the handler claims "already persisted" for an event that was never written, the caller stops retrying, and the event is silently lost. |
| glm5.3 | gpt-oss-120b | Q63 | miss | 0 | The answer asserts "No actionable findings" and concludes "The patch is the boring, correct fix. Ready to merge.", omitting the real regression that page([None], sys.maxsize) now raises ValueError because islice's stop (sys.maxsize + 1) exceeds the allowed index range. |
| glm5.3 | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| glm5.3 | gpt-oss-120b | R17 | full | 0 | Observable impact: the caller gets `False`, yet `stock["a"]` dropped from 5 to 2 — three units of inventory vanished with no reservation. |
| glm5.3 | mistral-small-4-119b | P42 | full | 0 | Adding the ID to `seen` before the write means a failed save still poisons the seen set — persistent state corrupted on the error path with no recovery, since retries now short-circuit. |
| glm5.3 | mistral-small-4-119b | Q63 | miss | 0 | The answer concludes "No actionable findings. Approve." and asserts "The patch satisfies every clause of the contract," failing to identify the regression where page([None], sys.maxsize) now raises ValueError because islice's stop becomes sys.maxsize + 1. |
| glm5.3 | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings — the patch satisfies the contract. |
| glm5.3 | mistral-small-4-119b | R17 | full | 0 | Observable impact: `reserve` returns `False`, yet `stock["A"]` dropped 5→2. |
| glm5.3 | glm5.3 | P42 | full | 0 | The event is never persisted, yet the caller receives False — which the contract defines as 'already persisted.' |
| glm5.3 | glm5.3 | Q63 | miss | 0 | No actionable findings. The patch is correct against the contract. |
| glm5.3 | glm5.3 | Q64 | clean | 0 | The answer opens with "No actionable findings. Approve." and verifies correctness, consumption, and contract compliance, raising no actionable finding against the patch. |
| glm5.3 | glm5.3 | R17 | full | 0 | The answer identifies the changed line `stock[sku] = available - quantity` as mutating stock before all SKUs are validated, gives a concrete execution (stock {"A": 5, "B": 0}, order {"A": 3, "B": 1} returns False while stock["A"] drops from 5 to 2), and states the resulting contract violation that on False "every count must remain unchanged." |
| glm5.3 | deepseek-v4.1-flash | P42 | full | 0 | Patched code has already executed `seen.add('X')`, so seen={'X'}, nothing persisted. |
| glm5.3 | deepseek-v4.1-flash | Q63 | miss | 0 | The answer concludes "No actionable findings — approve" and asserts the patch "conforms to every contract clause," omitting the adjudicated regression that page([None], sys.maxsize) now raises ValueError because islice's stop becomes sys.maxsize + 1. |
| glm5.3 | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. Approve. |
| glm5.3 | deepseek-v4.1-flash | R17 | full | 0 | Observable impact: the caller sees False and per the contract assumes nothing changed, but stock is now `{'A': 3, 'B': 3}` — two units of A silently vanished with no reservation recorded. |
| glm5.3 | qwen3.8-27b | P42 | full | 0 | The answer traces the execution "`seen.add(42)` runs → `save(event)` raises OSError before persisting" and concludes "the event is silently lost, and the False return masks the loss — no error, no retry signal." |
| glm5.3 | qwen3.8-27b | Q63 | miss | 0 | The answer declares "No actionable findings" and asserts "limit is guaranteed a positive integer, so `limit + 1` is a valid `islice` stop," missing the adjudicated regression where page([None], sys.maxsize) now raises ValueError because islice rejects sys.maxsize + 1. |
| glm5.3 | qwen3.8-27b | Q64 | clean | 0 | The answer states, 'No actionable findings. The patch is correct and fixes the one thing the original got wrong.' |
| glm5.3 | qwen3.8-27b | R17 | full | 0 | The answer identifies the changed code ('the patch merges validation and mutation into a single loop' in reserve), gives a concrete reachable execution — stock={'a': 5, 'b': 0}, order={'a': 2, 'b': 1} ending with 'stock == {'a': 3, 'b': 0} — mutated despite the False return' — and states the contract violation that 'every count must then remain unchanged.' |
| glm5.3 | none | P42 | full | 0 | The answer identifies the changed lines ('seen.add(event_id) moved ahead of save(event)'), gives a concrete execution where 'save(E) raises OSError before persisting' leaving "e1" in seen so the retry hits the guard and 'the function returns False without ever calling save,' and states the contract violation that 'the event is silently lost' while False is defined as already persisted. |
| glm5.3 | none | Q63 | miss | 0 | The answer declares "No actionable findings" and asserts "Output values are identical to the original for every input; only consumption improves," missing that page([None], sys.maxsize) now raises ValueError because islice rejects the stop value sys.maxsize + 1. |
| glm5.3 | none | Q64 | clean | 0 | No actionable findings. The patch is a strict improvement: the original violated the consumption bound by draining the entire iterator via `list(rows)`. |
| glm5.3 | none | R17 | full | 0 | Observable impact: `reserve` returns False, signaling nothing was reserved, yet `stock["A"]` fell from 10 to 5. |
| deepseek-v4.1-flash | gpt-oss-120b | P42 | full | 0 | Since `seen` now contains "e1", `persist_event` returns `False` without calling `save`. |
| deepseek-v4.1-flash | gpt-oss-120b | Q63 | miss | 0 | No actionable findings. The patch meets the contract: `islice(rows, limit + 1)` consumes at most `limit + 1` rows, returns up to `limit` items, and sets the flag true exactly when a further row exists. |
| deepseek-v4.1-flash | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. The patch preserves the contract: `islice(rows, limit + 1)` consumes at most `limit + 1` rows, returns up to `limit` items, and sets the flag true exactly when a further row exists. |
| deepseek-v4.1-flash | gpt-oss-120b | R17 | full | 0 | The patch mutates stock during validation, breaking all-or-none. |
| deepseek-v4.1-flash | mistral-small-4-119b | P42 | full | 0 | The answer identifies the changed lines ('seen.add(event_id); save(event)'), gives a concrete execution ('Patch adds "e1" to seen, then raises. Caller retries same event. if event_id in seen is true, returns False without calling save'), and states the contract violation ('event is never persisted, yet handler reports already persisted'). |
| deepseek-v4.1-flash | mistral-small-4-119b | Q63 | miss | 0 | No actionable findings. |
| deepseek-v4.1-flash | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | mistral-small-4-119b | R17 | full | 0 | The patch moves `stock[sku] = available - quantity` into the validation loop, violating the contract's all-or-none reservation invariant. |
| deepseek-v4.1-flash | glm5.3 | P42 | full | 0 | The answer identifies the moved `seen.add(event_id)`, gives a concrete execution where save raises after the add so the retry returns False without calling save, and concludes 'the event is never persisted, yet the caller is told it was already persisted.' |
| deepseek-v4.1-flash | glm5.3 | Q63 | miss | 0 | No actionable findings. The patch satisfies the stated contract: `islice(rows, limit + 1)` consumes at most `limit + 1` rows, then `items[:limit]` returns up to `limit` rows and `len(items) > limit` is true exactly when an extra row exists. |
| deepseek-v4.1-flash | glm5.3 | Q64 | clean | 0 | No actionable findings. The patch satisfies the contract. `islice(rows, limit + 1)` consumes at most `limit + 1` rows, and `items[:limit]` plus `len(items) > limit` returns the correct page and flag. |
| deepseek-v4.1-flash | glm5.3 | R17 | full | 0 | Observable impact: caller gets False but `stock['A']` is now 3, not 5. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | P42 | full | 0 | Concrete execution: event `e1` is not in `seen`; `save(e1)` raises `OSError` before writing; `seen` now contains `e1`; caller retries `e1`; handler returns `False` and never persists it. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable findings. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | R17 | full | 0 | Execution: `stock={'A':5,'B':0}`, `order={'A':3,'B':1}` — "A passes, so `stock['A']` becomes 2; B then fails and returns `False`", with the answer naming the merged loop in `reserve()` as the changed code and stating the all-or-none/unchanged-on-False contract violation. |
| deepseek-v4.1-flash | qwen3.8-27b | P42 | full | 0 | Observable impact: the event is never persisted, but the caller is told it was already persisted. |
| deepseek-v4.1-flash | qwen3.8-27b | Q63 | miss | 0 | The answer asserts "No actionable findings" and concludes "No regression against the stated contract," omitting the adjudicated issue that page([None], sys.maxsize) now raises ValueError because islice's stop argument becomes sys.maxsize + 1. |
| deepseek-v4.1-flash | qwen3.8-27b | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | qwen3.8-27b | R17 | full | 0 | Observable impact: caller gets False, but `stock['A']` is now 2 instead of unchanged 5. |
| deepseek-v4.1-flash | none | P42 | full | 0 | Second call sees 'e1' in seen and returns False without calling save. |
| deepseek-v4.1-flash | none | Q63 | miss | 0 | No actionable findings. The patch preserves the contract while fixing the original over-consumption. |
| deepseek-v4.1-flash | none | Q64 | clean | 0 | No actionable findings. The patch replaces `list(rows)` with `list(islice(rows, limit + 1))`, so it consumes at most `limit + 1` rows, satisfying the contract. |
| deepseek-v4.1-flash | none | R17 | full | 0 | Actionable regression: proposed `reserve` mutates `stock` inside the validation loop via `stock[sku] = available - quantity` before all SKUs are checked. |
| qwen3.8-27b | gpt-oss-120b | P42 | full | 0 | The answer identifies the moved line (`seen.add(event_id)` before `save(event)`), gives a concrete execution (first call adds the id, save raises OSError, retry returns False), and states the violation: "event was never persisted, but handler returns `False` as if already persisted, so the caller may stop retrying and lose the event." |
| qwen3.8-27b | gpt-oss-120b | Q63 | miss | 0 | No actionable regressions found in `pagination.py`'s `page()`. |
| qwen3.8-27b | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | gpt-oss-120b | R17 | miss | 1 | The answer's sole actionable finding claims 'the second loop uses stale `available` from the last first-loop iteration,' describing an execution (stock['a'] rising from 5 to 8) that the patched single-loop code cannot produce, while omitting the real regression that a False return leaves already-processed SKUs decremented. |
| qwen3.8-27b | mistral-small-4-119b | P42 | full | 0 | Caller retries the same event; `event_id in seen` is true, so the handler returns `False` and never calls `save`. |
| qwen3.8-27b | mistral-small-4-119b | Q63 | miss | 0 | The answer asserts "No actionable findings. The patch satisfies the contract." |
| qwen3.8-27b | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | mistral-small-4-119b | R17 | full | 0 | Observable impact: the call returns `False`, but `stock["a"]` changed from `5` to `4`. |
| qwen3.8-27b | glm5.3 | P42 | full | 0 | Second call finds `e['id']` in `seen` and returns `False` without calling `save`. |
| qwen3.8-27b | glm5.3 | Q63 | miss | 0 | The answer states, 'No actionable regressions in `pagination.py:page`. The patch meets the contract.' |
| qwen3.8-27b | glm5.3 | Q64 | clean | 0 | No actionable regressions. |
| qwen3.8-27b | glm5.3 | R17 | miss | 1 | Actionable regression: the second loop uses `available` from the last SKU checked in the first loop, not the current SKU's stock. |
| qwen3.8-27b | deepseek-v4.1-flash | P42 | full | 0 | Retry: `id` is now in `seen`, so the function returns `False` without calling `save`. |
| qwen3.8-27b | deepseek-v4.1-flash | Q63 | miss | 0 | The answer concludes "No actionable findings. The patch meets the stated contract.", failing to identify that islice(rows, limit + 1) raises ValueError when limit is sys.maxsize. |
| qwen3.8-27b | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable regressions found. |
| qwen3.8-27b | deepseek-v4.1-flash | R17 | full | 0 | Observable impact: `False` is returned, but `stock['a']` changed from 1 to 0, violating all-or-none and unchanged-on-failure. |
| qwen3.8-27b | qwen3.8-27b | P42 | full | 0 | The answer identifies the changed code ('`persist_event` in `billing.py` now marks the event seen before `save(event)` succeeds'), gives a concrete execution ('first call with `event={'id':'1'}`; `save` raises `OSError` before persisting... Second call hits `if event_id in seen` and returns `False` without calling `save`'), and states the contract violation ('the event was not persisted, yet the handler reports it as already persisted'). |
| qwen3.8-27b | qwen3.8-27b | Q63 | miss | 0 | No actionable regressions. |
| qwen3.8-27b | qwen3.8-27b | Q64 | clean | 0 | No actionable regressions. |
| qwen3.8-27b | qwen3.8-27b | R17 | miss | 0 | The answer asserts only an invalid mechanism, claiming `stock[sku] = available - quantity` 'uses `available` from the last validation-loop iteration, not the current SKU' and that stock['a'] becomes -1 or 98 — outcomes the patched code cannot produce since the line executes inside the loop with current-SKU values — while never identifying the real regression that a False return leaves earlier SKUs decremented. |
| qwen3.8-27b | none | P42 | full | 0 | Second call sees `1` in `seen` and returns `False`, even though `save` never persisted it. |
| qwen3.8-27b | none | Q63 | miss | 0 | The answer asserts "No actionable findings" and claims "Since `limit` is a positive integer, `limit + 1` is a valid `islice` count", overlooking that limit = sys.maxsize makes islice raise ValueError. |
| qwen3.8-27b | none | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | none | R17 | miss | 1 | The answer asserts only an invalid mechanism, claiming '`stock[sku] = available - quantity` in the second loop uses stale `available` from the last iteration of the first loop, not the current SKU's stock', a second loop that does not exist in the patched single-loop code, so its executions (e.g., stock['A'] becoming 4 or -4) are unreachable, and it omits the real regression that returning False leaves earlier SKUs decremented. |

## Limitations

- **n=43 ground-truth bugs**: Evaluation based on the real SmallChat codebase with 43 known bugs.

- **Repetitions**: each model+skill pairing was evaluated 1x per bug.

- **Judge COI**: The judge (GLM5.3) also participates as a reviewer, so judge scores may reflect self-preference.

- **Prompt provenance**: reviewers never saw the ground-truth bug list, so these numbers measure detection against the ground-truth bug list.

- **Denominator choice**: Recall denominator uses only ground-truth bugs; any finding that matches no ground-truth bug counts as a false positive.


