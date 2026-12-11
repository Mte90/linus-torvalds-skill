# Cross-Model Evaluation Matrix

Source: full SmallChat review ([data/eval_results_codebase.jsonl](data/eval_results_codebase.jsonl)) scored against 43 ground-truth bugs from [benchmark.jsonl](data/benchmark.jsonl).

Judge: GLM5.2, a fixed external model applied at generation time (`--judge-model`). It also reviews here, so judge scores may carry self-preference.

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

- `mistral-small-4-119b` × `glm5.3` — **7 of 43** real bugs. 19 findings: 7 matched a real bug, 4 were a duplicate, 8 matched nothing.

**Cleanest review (Detection Score)**

Detection Score weighs bugs found against findings that were not bugs, so a review that buries real bugs in noise scores lower than its bug count suggests.

- Highest: `mistral-small-4-119b` × `qwen3.8-27b` — 0.24, from 15 findings: 7 matched a real bug, 1 was a duplicate, 7 matched nothing.
- The bug-count leader lands lower (19 findings: 7 matched a real bug, 4 were a duplicate, 8 matched nothing) because it pays for the extra bugs with more wrong findings.

**Best-written review (judge score)**

A separate judge model (GLM5.2) rates the write-up for clarity, prioritisation, justification and actionability. It never checks whether a finding is a real bug, so a well-argued review of nothing scores well.

- Highest: `gpt-oss-120b` × `qwen3.8-27b` — 2.0/2, while finding 0 of 43 real bugs.

**Most serious bugs**

Serious bugs are the ones marked `reject`-severity: a reviewer would block a merge over them.

- Tied at **2** bugs across 7 pairings — `gpt-oss-120b` × {`glm5.3`, `deepseek-v4.1-flash`}; `glm5.2` × {`glm5.3`}; `deepseek-v4.1-flash` × {`qwen3.8-27b`}; `glm5.3` × {`glm5.3`, `glm5.2`}; `mistral-small-4-119b` × {`gpt-oss-120b`}.

**Across the whole matrix**

- Best reviewer, counting every bug it found with any of its skills: `mistral-small-4-119b` — **13 of 43** (30%). This rewards breadth, so a noisy reviewer can win here.
- Best skill, counting every bug any reviewer found while using it: `mistral-small-4-119b` — **11 of 43** (26%).
- Consensus over 6 models: 4 bugs found by all of them (easy to spot), 6 by exactly one (contestable), 27 by none.

**Native skill or a borrowed one**

Delta = the model's own skill minus the average of its three borrowed skills. Negative means borrowing another model's skill scored better.

- Own skill wins for 2 of 6 models, a borrowed skill for 4.
- Best skill per model: 1 of 6 models do best with their own skill, 5 with a borrowed one.

**How much to trust this:** 43 bugs is a small sample: one extra bug moves Detection Score by about 0.02, so gaps under ~0.05 are ties.

Baseline-vs-skill (does a skill help or hurt a model at all?) is in [report/comparison.md](report/comparison.md). Both reports use the same codebase.


---

## Overview Matrix

Rows = skill applied to the reviewer; columns = reviewer model. Each cell shows Detection Score (DS). `*(native)*` marks diagonal pairings (model == skill). The highest DS in the matrix is shown in **bold** with a ★.

**Note**: n=43 ground-truth bugs, 1 run per cell; intra-skill Detection Score differences of ~0.03 are not significant.

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| **deepseek-v4.1-flash** | DS=0.12 *(native)* | DS=0.08 | DS=0.14 | DS=0.19 | DS=0.07 | DS=0.11 |
| **glm5.2** | DS=0.08 | DS=0.00 *(native)* | DS=0.11 | DS=0.05 | DS=0.20 | DS=0.08 |
| **glm5.3** | DS=0.15 | DS=0.18 | DS=0.19 *(native)* | DS=0.16 | DS=0.23 | DS=0.08 |
| **gpt-oss-120b** | DS=0.15 | DS=0.00 | DS=0.16 | DS=0.00 *(native)* | DS=0.16 | DS=0.00 |
| **mistral-small-4-119b** | DS=0.14 | DS=0.00 | DS=0.19 | DS=0.20 | DS=0.20 *(native)* | DS=0.00 |
| **qwen3.8-27b** | DS=0.19 | DS=0.00 | DS=0.16 | DS=0.00 | **DS=0.24 ★** | DS=0.00 *(native)* |
| **No skill (baseline)** | DS=0.15 | DS=0.00 | DS=0.17 | DS=0.00 | DS=0.17 | DS=0.04 |


### Judge Score Matrix (J, 0-2 scale)

Rows = skill applied, columns = reviewer model. Judge scores only (J, 0–2 scale). The highest J in the matrix is shown in **bold** with a ★. Note: J does not affect DS.

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| **deepseek-v4.1-flash** | **J=2.0/2 *(native)* ★** | J=0.0/2 | J=1.6/2 | J=0.2/2 | J=1.7/2 | J=2.0/2 |
| **glm5.2** | J=0.2/2 | J=1.2/2 *(native)* | J=1.2/2 | J=1.0/2 | J=1.7/2 | J=1.6/2 |
| **glm5.3** | J=1.9/2 | J=0.0/2 | J=1.5/2 *(native)* | J=1.7/2 | J=1.4/2 | J=1.9/2 |
| **gpt-oss-120b** | J=0.0/2 | J=1.6/2 | J=1.4/2 | J=1.2/2 *(native)* | J=1.8/2 | J=0.0/2 |
| **mistral-small-4-119b** | J=1.8/2 | **J=2.0/2 ★** | J=1.5/2 | J=1.0/2 | J=1.5/2 *(native)* | J=1.8/2 |
| **qwen3.8-27b** | J=1.9/2 | J=1.3/2 | J=1.2/2 | **J=2.0/2 ★** | J=1.9/2 | J=1.8/2 *(native)* |
| **No skill (baseline)** | J=1.9/2 | J=2.0/2 | J=1.5/2 | J=1.8/2 | J=1.8/2 | J=1.8/2 |


*DS = Detection Score (precision-weighted recall). J = Judge Score (0–3 quality rating by GLM5.2). Cells use `reviewer × skill` notation. Bold ★ marks the best Detection Score.*

**Unlocatable findings**: 43 finding(s) in this run cite no line number. They cannot be matched against a ground-truth bug and are counted as false positives.

## Precision Matrix

Rows = skill applied, columns = reviewing model. Fraction of reported findings that matched a real bug — higher is better; low values flag noisy reviewers.

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 0.38 | 0.29 | 0.29 | 0.56 | 0.18 | 0.30 |
| glm5.2 | 0.25 | 0.00 | 0.30 | 1.00 | 0.33 | 0.25 |
| glm5.3 | 0.33 | 0.42 | 0.32 | 0.57 | 0.37 | 0.20 |
| gpt-oss-120b | 0.36 | 0.00 | 0.28 | 0.00 | 0.26 | 0.00 |
| mistral-small-4-119b | 0.27 | 0.00 | 0.32 | 0.62 | 0.38 | 0.00 |
| qwen3.8-27b | 0.50 | 0.00 | 0.28 | 0.00 | 0.47 | 0.00 |
| No skill (baseline) | 0.36 | 0.00 | 0.31 | 0.00 | 0.33 | 0.11 |


## Recall Matrix

Rows = skill applied, columns = reviewing model. Matched findings per ground-truth bug (43 ground-truth bugs) — higher is better.

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 0.07 | 0.05 | 0.09 | 0.12 | 0.05 | 0.07 |
| glm5.2 | 0.05 | 0.00 | 0.07 | 0.02 | 0.14 | 0.05 |
| glm5.3 | 0.09 | 0.12 | 0.14 | 0.09 | 0.16 | 0.05 |
| gpt-oss-120b | 0.09 | 0.00 | 0.12 | 0.00 | 0.12 | 0.00 |
| mistral-small-4-119b | 0.09 | 0.00 | 0.14 | 0.12 | 0.14 | 0.00 |
| qwen3.8-27b | 0.12 | 0.00 | 0.12 | 0.00 | 0.16 | 0.00 |
| No skill (baseline) | 0.09 | 0.00 | 0.12 | 0.00 | 0.12 | 0.02 |


## Native Pairing Ranking (model == skill)

Diagonal cells only — each model using its own skill.

| Model | Detection Score | Bugs Found | Judge Score |
|-------|-----------------|------------|-------------|
| mistral-small-4-119b | 0.20 | 6/43 | 1.5/2 |
| glm5.3 | 0.19 | 6/43 | 1.5/2 |
| deepseek-v4.1-flash | 0.12 | 3/43 | 2.0/2 |
| glm5.2 | 0.00 | 0/43 | 1.2/2 |
| gpt-oss-120b | 0.00 | 0/43 | 1.2/2 |
| qwen3.8-27b | 0.00 | 0/43 | 1.8/2 |

## Best Pairing by Metric

The best pairing(s) for each headline metric (ties shown).

- **Best Detection Score**: mistral-small-4-119b × qwen3.8-27b (DS=0.24)

- **Best Judge Score** (tie): gpt-oss-120b × qwen3.8-27b, glm5.2 × mistral-small-4-119b, deepseek-v4.1-flash × deepseek-v4.1-flash (J=2.0/2)


---

## Marginal Analysis

Row means (per reviewing model across skills) and column means (per skill across models).

**Best Model**: mistral-small-4-119b (row-mean DS=0.18, judge=1.6)

**Best Skill**: glm5.3 (column-mean DS=0.16, judge=1.4)


### Model Rankings (by row-mean Detection Score)

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#1f77b4"}}}%%
xychart-beta
    title "Row-mean Detection Score per model"
    x-axis ["mistral-small-4-119b", "glm5.3", "deepseek-v4.1-flash", "gpt-oss-120b", "qwen3.8-27b", "glm5.2"]
    y-axis "DS" 0 --> 1
    bar [0.184, 0.161, 0.136, 0.099, 0.045, 0.044]
```


| Rank | Model | Detection Score | Judge Mean | Rarity Score |
|------|-------|-----------------|------------|--------------|
| 1 | mistral-small-4-119b | 0.18 | 1.6 | 0.16 |
| 2 | glm5.3 | 0.16 | 1.4 | 0.07 |
| 3 | deepseek-v4.1-flash | 0.14 | 1.3 | 0.02 |
| 4 | gpt-oss-120b | 0.10 | 1.2 | 0.09 |
| 5 | qwen3.8-27b | 0.04 | 1.5 | 0.02 |
| 6 | glm5.2 | 0.04 | 1.0 | 0.02 |

### Skill Rankings (by column-mean Detection Score)

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#2ca02c"}}}%%
xychart-beta
    title "Column-mean Detection Score per skill"
    x-axis ["glm5.3", "mistral-small-4-119b", "deepseek-v4.1-flash", "qwen3.8-27b", "glm5.2", "gpt-oss-120b"]
    y-axis "DS" 0 --> 1
    bar [0.164, 0.122, 0.12, 0.099, 0.085, 0.079]
```


| Rank | Skill | Detection Score | Judge Mean | Rarity Score |
|------|-------|-----------------|------------|--------------|
| 1 | glm5.3 | 0.16 | 1.4 | 0.11 |
| 2 | mistral-small-4-119b | 0.12 | 1.6 | 0.13 |
| 3 | deepseek-v4.1-flash | 0.12 | 1.2 | 0.06 |
| 4 | qwen3.8-27b | 0.10 | 1.7 | 0.09 |
| 5 | glm5.2 | 0.09 | 1.2 | 0.09 |
| 6 | gpt-oss-120b | 0.08 | 1.0 | 0.04 |

---

## Bug Discovery Ranking

How many ground-truth bugs each pairing, model, and skill actually found, broken down by severity and category. Raw counts — no precision penalty.

Ground-truth bugs: **43**

### Bugs Found per Pairing (findings classified)

| Model | Skill | TP | Duplicates | Unmatched | Total findings |
|-------|-------|----|------------|-----------|----------------|
| mistral-small-4-119b | glm5.3 | 7 | 4 | 8 | 19 |
| mistral-small-4-119b | qwen3.8-27b | 7 | 1 | 7 | 15 |
| glm5.3 | glm5.3 *(native)* | 6 | 4 | 9 | 19 |
| glm5.3 | mistral-small-4-119b | 6 | 3 | 10 | 19 |
| mistral-small-4-119b | mistral-small-4-119b *(native)* | 6 | 2 | 8 | 16 |
| mistral-small-4-119b | glm5.2 | 6 | 2 | 10 | 18 |
| gpt-oss-120b | mistral-small-4-119b | 5 | 1 | 2 | 8 |
| gpt-oss-120b | deepseek-v4.1-flash | 5 | 2 | 2 | 9 |
| glm5.2 | glm5.3 | 5 | 1 | 6 | 12 |
| deepseek-v4.1-flash | qwen3.8-27b | 5 | 1 | 4 | 10 |
| glm5.3 | gpt-oss-120b | 5 | 5 | 8 | 18 |
| glm5.3 | qwen3.8-27b | 5 | 4 | 9 | 18 |
| mistral-small-4-119b | gpt-oss-120b | 5 | 3 | 11 | 19 |
| gpt-oss-120b | glm5.3 | 4 | 0 | 3 | 7 |
| deepseek-v4.1-flash | gpt-oss-120b | 4 | 2 | 5 | 11 |
| deepseek-v4.1-flash | glm5.3 | 4 | 3 | 5 | 12 |
| deepseek-v4.1-flash | mistral-small-4-119b | 4 | 5 | 6 | 15 |
| glm5.3 | deepseek-v4.1-flash | 4 | 2 | 8 | 14 |
| deepseek-v4.1-flash | deepseek-v4.1-flash *(native)* | 3 | 1 | 4 | 8 |
| qwen3.8-27b | deepseek-v4.1-flash | 3 | 1 | 6 | 10 |
| glm5.3 | glm5.2 | 3 | 2 | 5 | 10 |
| qwen3.8-27b | glm5.2 | 2 | 0 | 6 | 8 |
| mistral-small-4-119b | deepseek-v4.1-flash | 2 | 1 | 8 | 11 |
| glm5.2 | deepseek-v4.1-flash | 2 | 2 | 3 | 7 |
| deepseek-v4.1-flash | glm5.2 | 2 | 1 | 5 | 8 |
| qwen3.8-27b | glm5.3 | 2 | 2 | 6 | 10 |
| gpt-oss-120b | glm5.2 | 1 | 0 | 0 | 1 |
| gpt-oss-120b | gpt-oss-120b *(native)* | 0 | 0 | 1 | 1 |
| glm5.2 | glm5.2 *(native)* | 0 | 0 | 8 | 8 |
| qwen3.8-27b | qwen3.8-27b *(native)* | 0 | 0 | 1 | 1 |
| gpt-oss-120b | qwen3.8-27b | 0 | 0 | 1 | 1 |
| glm5.2 | gpt-oss-120b | 0 | 0 | 12 | 12 |
| glm5.2 | mistral-small-4-119b | 0 | 0 | 1 | 1 |
| qwen3.8-27b | gpt-oss-120b | 0 | 0 | 1 | 1 |
| qwen3.8-27b | mistral-small-4-119b | 0 | 0 | 1 | 1 |
| glm5.2 | qwen3.8-27b | 0 | 0 | 14 | 14 |

### Bugs Found per Model and per Skill

| Group | Name | Total Found | Coverage | Exclusive |
|-------|------|-------------|----------|-----------|
| Model | mistral-small-4-119b | 13 | 30% | 4 |
| Model | gpt-oss-120b | 10 | 23% | 1 |
| Model | glm5.3 | 8 | 19% | 1 |
| Model | glm5.2 | 5 | 12% | 0 |
| Model | deepseek-v4.1-flash | 5 | 12% | 0 |
| Model | qwen3.8-27b | 4 | 9% | 0 |
| Skill | mistral-small-4-119b | 11 | 26% | 1 |
| Skill | glm5.3 | 10 | 23% | 2 |
| Skill | qwen3.8-27b | 9 | 21% | 0 |
| Skill | glm5.2 | 8 | 19% | 1 |
| Skill | gpt-oss-120b | 7 | 16% | 0 |
| Skill | deepseek-v4.1-flash | 7 | 16% | 0 |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#f57c00"}}}%%
xychart-beta
    title "Distinct ground-truth bugs found per model"
    x-axis ["mistral-small-4-119b", "gpt-oss-120b", "glm5.3", "glm5.2", "deepseek-v4.1-flash", "qwen3.8-27b"]
    y-axis "Bugs" 0 --> 13
    bar [13, 10, 8, 5, 5, 4]
```


```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#2ca02c"}}}%%
xychart-beta
    title "Distinct ground-truth bugs found per skill"
    x-axis ["mistral-small-4-119b", "glm5.3", "qwen3.8-27b", "glm5.2", "gpt-oss-120b", "deepseek-v4.1-flash"]
    y-axis "Bugs" 0 --> 11
    bar [11, 10, 9, 8, 7, 7]
```


### Bugs Found by Only One Model

| Bug ID | Found Only By |
|--------|---------------|
| SC-003 | gpt-oss-120b |
| SC-014 | mistral-small-4-119b |
| SC-023 | mistral-small-4-119b |
| SC-026 | glm5.3 |
| SC-027 | mistral-small-4-119b |
| SC-032 | mistral-small-4-119b |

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
| model | deepseek-v4.1-flash | 7 | 0 | 15 | 22 |
| model | glm5.2 | 3 | 0 | 4 | 7 |
| model | glm5.3 | 8 | 5 | 16 | 29 |
| model | gpt-oss-120b | 4 | 5 | 6 | 15 |
| model | mistral-small-4-119b | 6 | 5 | 22 | 33 |
| model | qwen3.8-27b | 1 | 0 | 6 | 7 |

#### Per Skill (rows = skill variant)

| Group | Name | reject | request-changes | nitpick | Total |
|-------|------|-------|-------|-------|-------|
| skill | deepseek-v4.1-flash | 6 | 2 | 11 | 19 |
| skill | glm5.2 | 4 | 2 | 8 | 14 |
| skill | glm5.3 | 8 | 2 | 18 | 28 |
| skill | gpt-oss-120b | 4 | 2 | 8 | 14 |
| skill | mistral-small-4-119b | 3 | 5 | 13 | 21 |
| skill | qwen3.8-27b | 4 | 2 | 11 | 17 |

### Severity Breakdown per Pairing

Critical (`reject`) bug counts for each (model, skill) cell. Higher is better for critical-bug detection.

| Model | Skill | reject | total |
|-------|-------|--------|-------|
| glm5.3 *(native)* | glm5.3 | 2 | 6 |
| gpt-oss-120b | deepseek-v4.1-flash | 2 | 5 |
| glm5.2 | glm5.3 | 2 | 5 |
| deepseek-v4.1-flash | qwen3.8-27b | 2 | 5 |
| mistral-small-4-119b | gpt-oss-120b | 2 | 5 |
| gpt-oss-120b | glm5.3 | 2 | 4 |
| glm5.3 | glm5.2 | 2 | 3 |
| mistral-small-4-119b | glm5.3 | 1 | 7 |
| mistral-small-4-119b | qwen3.8-27b | 1 | 7 |
| glm5.3 | mistral-small-4-119b | 1 | 6 |
| mistral-small-4-119b *(native)* | mistral-small-4-119b | 1 | 6 |
| mistral-small-4-119b | glm5.2 | 1 | 6 |
| glm5.3 | gpt-oss-120b | 1 | 5 |
| glm5.3 | qwen3.8-27b | 1 | 5 |
| deepseek-v4.1-flash | gpt-oss-120b | 1 | 4 |
| deepseek-v4.1-flash | glm5.3 | 1 | 4 |
| deepseek-v4.1-flash | mistral-small-4-119b | 1 | 4 |
| glm5.3 | deepseek-v4.1-flash | 1 | 4 |
| deepseek-v4.1-flash *(native)* | deepseek-v4.1-flash | 1 | 3 |
| qwen3.8-27b | deepseek-v4.1-flash | 1 | 3 |
| glm5.2 | deepseek-v4.1-flash | 1 | 2 |
| deepseek-v4.1-flash | glm5.2 | 1 | 2 |
| gpt-oss-120b | mistral-small-4-119b | 0 | 5 |
| qwen3.8-27b | glm5.2 | 0 | 2 |
| mistral-small-4-119b | deepseek-v4.1-flash | 0 | 2 |
| qwen3.8-27b | glm5.3 | 0 | 2 |
| gpt-oss-120b | glm5.2 | 0 | 1 |
| gpt-oss-120b *(native)* | gpt-oss-120b | 0 | 0 |
| glm5.2 *(native)* | glm5.2 | 0 | 0 |
| qwen3.8-27b *(native)* | qwen3.8-27b | 0 | 0 |
| gpt-oss-120b | qwen3.8-27b | 0 | 0 |
| glm5.2 | gpt-oss-120b | 0 | 0 |
| glm5.2 | mistral-small-4-119b | 0 | 0 |
| qwen3.8-27b | gpt-oss-120b | 0 | 0 |
| qwen3.8-27b | mistral-small-4-119b | 0 | 0 |
| glm5.2 | qwen3.8-27b | 0 | 0 |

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
| model | deepseek-v4.1-flash | 6 | 0 | 0 | 1 | 5 | 0 | 6 | 4 | 0 | 0 | 22 |
| model | glm5.2 | 1 | 0 | 0 | 1 | 2 | 0 | 2 | 1 | 0 | 0 | 7 |
| model | glm5.3 | 6 | 0 | 3 | 2 | 5 | 2 | 6 | 5 | 0 | 0 | 29 |
| model | gpt-oss-120b | 1 | 0 | 0 | 2 | 2 | 5 | 2 | 3 | 0 | 0 | 15 |
| model | mistral-small-4-119b | 7 | 0 | 0 | 1 | 5 | 9 | 5 | 5 | 0 | 1 | 33 |
| model | qwen3.8-27b | 2 | 0 | 0 | 0 | 1 | 0 | 1 | 3 | 0 | 0 | 7 |

#### Per Skill (rows = skill variant)

| Group | Name | abstraction | complexity | concurrency | correctness | documentation | error-handling | memory-safety | process | style | testing | Total |
|-------|------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|-------|
| skill | deepseek-v4.1-flash | 3 | 0 | 1 | 1 | 4 | 1 | 5 | 4 | 0 | 0 | 19 |
| skill | glm5.2 | 3 | 0 | 0 | 1 | 2 | 3 | 3 | 2 | 0 | 0 | 14 |
| skill | glm5.3 | 6 | 0 | 1 | 3 | 5 | 2 | 5 | 6 | 0 | 0 | 28 |
| skill | gpt-oss-120b | 3 | 0 | 0 | 1 | 2 | 2 | 3 | 3 | 0 | 0 | 14 |
| skill | mistral-small-4-119b | 4 | 0 | 0 | 0 | 4 | 6 | 3 | 3 | 0 | 1 | 21 |
| skill | qwen3.8-27b | 4 | 0 | 1 | 1 | 3 | 2 | 3 | 3 | 0 | 0 | 17 |

---

## New Bug Candidates

Findings that match NO ground-truth bug — candidates for ground-truth expansion (require human triage).

| File:Line | Severity | Issue | Reported by |
|-----------|----------|-------|-------------|
| smallchat-server.c | MEDIUM | The file descriptor (`fd`) is used directly as an index into the fixed‑size `clients` array. On most | 34 cell(s) |
| smallchat-server.c:188 | CRITICAL | `acceptClient()` returns `-1` on any error (e.g. `EMFILE`, `ECONNABORTED`, `EINTR` exhausted). The r | 18 cell(s) |
| smallchat-client.c:204 | MEDIUM | `setRawMode(fileno(stdin), 1);` is called without checking its return value. If stdin is not a tty, | 17 cell(s) |
| chatlib.c:94 | HIGH | `if (errno == EINPROGRESS && nonblock) return s;` returns directly from inside the loop, bypassing t | 14 cell(s) |
| smallchat-client.c:239 | LOW | `ssize_t count = read(stdin_fd, buf, sizeof(buf));` treats `-1` (error) the same as `0` (EOF): the ` | 11 cell(s) |
| chatlib.c:136 | CRITICAL | `chatMalloc` calls `exit(1)` on out-of-memory. This is a recoverable error that should be handled gr | 7 cell(s) |
| smallchat-client.c:244 | LOW | When the input buffer is full (`ib->len >= IB_MAX`, line 131), `inputBufferAppend(&ib,'\n')` returns | 7 cell(s) |
| smallchat-server.c:180 | HIGH | `select()` returns -1 with `errno == EINTR` when interrupted by a signal. The code treats all -1 ret | 7 cell(s) |
| smallchat-client.c:220 | MEDIUM | The `if … else if` chain processes only the first ready descriptor. If both the server socket and st | 6 cell(s) |
| smallchat-client.c:248 | HIGH | `write(s, ib.buf, ib.len)` writes to the server socket. If the server has closed the connection, SIG | 6 cell(s) |
| smallchat-server.c:209 | HIGH | `read()` can return -1 with `errno == EINTR` when interrupted by a signal. The code treats `nread <= | 6 cell(s) |
| chatlib.c:69 | HIGH | `portstr[6]` is too small for an `int` port and `snprintf()` truncation is not checked. A port such | 4 cell(s) |
| smallchat-client.c:195 | HIGH | `TCPConnect(argv[1],atoi(argv[2]),0)` parses external input with `atoi()`. `atoi("22abc")` silently | 4 cell(s) |
| chatlib.c | MEDIUM | Both allocators call `exit(1)` on `malloc`/`realloc` failure: | 3 cell(s) |
| chatlib.c:98 | HIGH | [REASON] The comment at lines 78-80 states the contract: "If we fail in the socket() call, or on con | 3 cell(s) |
| smallchat-client.c:235 | HIGH | Pattern: everything the server sends is written verbatim to the user's terminal (:235). In a multi-u | 3 cell(s) |
| smallchat-client.c:60 | CRITICAL | When `setRawMode(enable=0)` is called and `tcsetattr()` fails to restore the terminal settings, the | 3 cell(s) |
| chatlib.c:146 | CRITICAL | `chatRealloc` calls `exit(1)` on out-of-memory. Same issue as `chatMalloc`. | 2 cell(s) |
| chatlib.c:70 | CRITICAL | `snprintf(portstr, sizeof(portstr), "%d", port)` can overflow `portstr` (6-byte buffer) if `port` is | 2 cell(s) |
| chatlib.c:96 | HIGH | [REASON] The comment at lines 78-80 states the contract: "If we fail in the socket() call, or on con | 2 cell(s) |
| chatlib.h | MEDIUM | `TCPConnect(char *addr, int port, int nonblock)` takes `addr` as `char *` but never modifies it. Thi | 2 cell(s) |
| chatlib.h:1 | MEDIUM | Public API functions (`chatMalloc`, `chatRealloc`) are declared without documentation. Future mainta | 2 cell(s) |
| smallchat-client.c | MEDIUM | The client calls `write()` in several places without checking the return value: | 2 cell(s) |
| smallchat-client.c:130 | HIGH | The function dereferences the `ib` pointer without validating it is non-NULL. If called with a NULL | 2 cell(s) |
| smallchat-client.c:230 | HIGH | The code treats `read()` returning `<= 0` identically, but `read()` returns `-1` on error and `0` on | 2 cell(s) |
| smallchat-client.c:49 | HIGH | setRawMode uses static variables (orig_termios, atexit_registered, rawmode_is_set) which are shared | 2 cell(s) |
| smallchat-server.c:241 | CRITICAL | If a client sends `/nick` without an argument, `arg` will be `NULL` (from `strchr` returning `NULL` | 2 cell(s) |
| Makefile | MEDIUM | `all` and `clean` are not declared `.PHONY`. If files named `all` or `clean` exist, the targets can | 1 cell(s) |
| `smallchat-server.c | MEDIUM | File descriptors can be arbitrarily large (e.g., after opening many files or after `dup()`), so inde | 1 cell(s) |
| chatlib.c:117 | HIGH | The `accept()` loop does not handle `EAGAIN` or `EWOULDBLOCK`, which can legitimately occur even whe | 1 cell(s) |
| chatlib.c:147 | CRITICAL | In `chatRealloc()`, if `realloc()` fails, it returns `NULL` but the original memory block remains al | 1 cell(s) |
| chatlib.c:78 | MEDIUM | The comment says "If we fail in the socket() call, or on connect(), we retry with the next entry in | 1 cell(s) |
| chatlib.c:85 | HIGH | When `socketSetNonBlockNoDelay(s)` fails (returns -1), the code executes `break`, terminating the ad | 1 cell(s) |
| chatlib.c:87 | CRITICAL | When `socketSetNonBlockNoDelay()` fails in non-blocking mode, the code breaks the `addrinfo` loop an | 1 cell(s) |
| chatlib.c:91 | HIGH | The comment at lines 78-80 states that a failure in `socket()` *or* `connect()` retries the next `se | 1 cell(s) |
| smallchat-client.c:198 | HIGH | The TCP socket `s` is never closed. All exit paths (`exit(1)` at lines 198 and 232, and implicit exi | 1 cell(s) |
| smallchat-client.c:208 | HIGH | `readfds` is a fixed-size, stack-allocated `fd_set` (line 208). Both `s` and `stdin_fd` are passed t | 1 cell(s) |
| smallchat-client.c:221 | HIGH | Any `select()` error gets `perror()` + `exit(1)`. `select()` returns -1/EINTR whenever the process i | 1 cell(s) |
| smallchat-client.c:223 | HIGH | `select` returning -1 (error) causes `exit(1)`. Same issue as in `smallchat-server.c`. | 1 cell(s) |
| smallchat-client.c:232 | HIGH | `read` returning -1 (error) causes `exit(1)`. `read` can fail due to `EINTR` or other transient erro | 1 cell(s) |
| smallchat-client.c:241 | CRITICAL | The main loop ignores the `IB_ERR` return value from `inputBufferFeedChar()`. When the input buffer | 1 cell(s) |
| smallchat-client.c:30 | MEDIUM | If `tcsetattr` fails (e.g., not a TTY), the terminal remains in its original mode, and later `disabl | 1 cell(s) |
| smallchat-client.c:48 | LOW | The comment `/* Raw mode: 1960 magic shit. */` is unprofessional and the placeholder `// raw.c_oflag | 1 cell(s) |
| smallchat-client.c:78 | MEDIUM | Users typing long lines will see characters disappear without any indication, leading to confusing b | 1 cell(s) |
| smallchat-server.c:182 | HIGH | `select` returning -1 (error) causes `exit(1)`. `select` can fail due to `EINTR` (interrupted by sig | 1 cell(s) |
| smallchat-server.c:189 | CRITICAL | `acceptClient` can return -1 on error. `createClient` is called with this -1 value, which is used as | 1 cell(s) |
| smallchat-server.c:194 | HIGH | `write(c->fd, welcome_msg, strlen(welcome_msg))` ignores the return value. If the write fails (e.g., | 1 cell(s) |
| smallchat-server.c:204 | HIGH | Each `read()` (line 209) is treated as exactly one complete message. TCP is a byte stream: a 300-byt | 1 cell(s) |
| smallchat-server.c:216 | HIGH | `freeClient(Chat->clients[j])` is called without validating that `Chat->clients[j]` is non-NULL. If | 1 cell(s) |
| smallchat-server.c:222 | CRITICAL | `readbuf[nread] = 0;` writes out of bounds when `nread == sizeof(readbuf)-1` (255), writing to `read | 1 cell(s) |
| smallchat-server.c:236 | CRITICAL | When processing commands (e.g., `/nick`), the code extracts the argument using `strchr()` and immedi | 1 cell(s) |
| smallchat-server.c:248 | HIGH | `write(c->fd, errmsg, strlen(errmsg))` ignores the return value. If the write fails, the error messa | 1 cell(s) |
| smallchat-server.c:266 | HIGH | `write()` can fail (e.g., client disconnected, buffer full). The code ignores the return value, whic | 1 cell(s) |

### Unmatched Count by Pairing

- glm5.2×qwen3.8-27b: 13 unmatched
- glm5.2×gpt-oss-120b: 11 unmatched
- mistral-small-4-119b×gpt-oss-120b: 11 unmatched
- glm5.3×mistral-small-4-119b: 10 unmatched
- glm5.3×glm5.3: 9 unmatched
- glm5.3×qwen3.8-27b: 9 unmatched
- mistral-small-4-119b×glm5.2: 9 unmatched
- mistral-small-4-119b×deepseek-v4.1-flash: 8 unmatched
- glm5.3×gpt-oss-120b: 8 unmatched
- glm5.3×deepseek-v4.1-flash: 8 unmatched
- mistral-small-4-119b×mistral-small-4-119b: 8 unmatched
- mistral-small-4-119b×glm5.3: 8 unmatched
- glm5.2×glm5.2: 7 unmatched
- mistral-small-4-119b×qwen3.8-27b: 7 unmatched
- qwen3.8-27b×glm5.2: 6 unmatched
- glm5.2×glm5.3: 6 unmatched
- deepseek-v4.1-flash×mistral-small-4-119b: 6 unmatched
- qwen3.8-27b×glm5.3: 6 unmatched
- qwen3.8-27b×deepseek-v4.1-flash: 6 unmatched
- deepseek-v4.1-flash×gpt-oss-120b: 5 unmatched
- deepseek-v4.1-flash×glm5.2: 5 unmatched
- deepseek-v4.1-flash×glm5.3: 5 unmatched
- deepseek-v4.1-flash×deepseek-v4.1-flash: 4 unmatched
- deepseek-v4.1-flash×qwen3.8-27b: 4 unmatched
- glm5.3×glm5.2: 4 unmatched
- gpt-oss-120b×glm5.3: 3 unmatched
- glm5.2×deepseek-v4.1-flash: 3 unmatched
- gpt-oss-120b×mistral-small-4-119b: 2 unmatched
- gpt-oss-120b×deepseek-v4.1-flash: 2 unmatched
- gpt-oss-120b×gpt-oss-120b: 1 unmatched
- qwen3.8-27b×qwen3.8-27b: 1 unmatched
- gpt-oss-120b×qwen3.8-27b: 1 unmatched
- glm5.2×mistral-small-4-119b: 1 unmatched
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
| 4/4 models | 0 | 0% |
| 3/4 models | 0 | 0% |
| 2/4 models | 5 | 12% |
| 1/4 models | 6 | 14% |
| 0/4 models (missed) | 27 | 63% |

### Bug Details by Consensus

#### Two Models (2/4)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| SC-006 | smallchat-server.c | request-changes | error-handling | Missing error handling for write() of welcome message | gpt-oss-120b, mistral-small-4-119b |
| SC-016 | smallchat-client.c | request-changes | error-handling | No handling of inputBufferAppend() failure falls through and treats character as accepted | glm5.3, gpt-oss-120b |
| SC-020 | chatlib.c | request-changes | error-handling | Ignored return value of setsockopt() for SO_REUSEADDR in createTCPServer | gpt-oss-120b, mistral-small-4-119b |
| SC-021 | chatlib.c | nitpick | abstraction | TCPConnect non-blocking EINPROGRESS path leaks addrinfo on failure | glm5.3, mistral-small-4-119b |
| SC-028 | chatlib.c | nitpick | documentation | socketSetNonBlockNoDelay does not preserve other fcntl flags | gpt-oss-120b, mistral-small-4-119b |

#### Sole Discovery (1/4 model)

| Bug ID | File | Severity | Category | Description | Found By |
|--------|------|----------|----------|-------------|-----------|
| SC-003 | smallchat-server.c | request-changes | error-handling | Ignored return value of write() in broadcast loop can silently drop messages | gpt-oss-120b |
| SC-014 | smallchat-client.c | request-changes | error-handling | Ignored return value of write() when sending user input silently drops data | mistral-small-4-119b |
| SC-023 | chatlib.c | nitpick | abstraction | chatRealloc leaks original pointer on failure | mistral-small-4-119b |
| SC-026 | smallchat-client.c | request-changes | concurrency | Client select() exits on EINTR without retry logic | glm5.3 |
| SC-027 | smallchat-client.c | nitpick | error-handling | No SIGPIPE handling in client can cause unexpected termination | mistral-small-4-119b |
| SC-032 | smallchat-client.c | nitpick | testing | atoi(argv[2]) with no validation for port number | mistral-small-4-119b |

#### Missed by All Models (0/4)

| Bug ID | File | Severity | Category | Description |
|--------|------|----------|----------|-------------|
| SC-002 | smallchat-server.c | reject | memory-safety | Fixed-size client table clients[MAX_CLIENTS] can overflow when fd >= 1000 |
| SC-004 | smallchat-server.c | request-changes | error-handling | Ignored result of socketSetNonBlockNoDelay() breaks event-driven design on failure |
| SC-005 | smallchat-server.c | request-changes | memory-safety | memcpy(c->nick,nick,nicklen) without null termination causes undefined behavior |
| SC-007 | smallchat-server.c | nitpick | complexity | MAX_CLIENTS constant conflates maximum clients with maximum fd without documentation |
| SC-009 | smallchat-server.c | reject | correctness | select() exits on EINTR - any signal kills the server instead of retrying |
| SC-010 | smallchat-server.c | reject | memory-safety | acceptClient return value not checked - createClient(-1) corrupts memory on EMFILE |
| SC-011 | smallchat-server.c | request-changes | complexity | select() 1-second timeout is speculative generality with no current purpose |
| SC-012 | smallchat-server.c | request-changes | correctness | No nick length validation allows memory exhaustion DoS via /nick command |
| SC-013 | smallchat-server.c | nitpick | error-handling | /nick with no argument gives misleading 'Unsupported command' error instead of usage message |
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

**27 bug(s) missed by every model** — these may require skill refinement or represent subtle defects beyond current detection capability.

**6 bug(s) found by only one model** — these highlight model-specific strengths and potential complementarity.


---

## Native Pairing Advantage

For each model, compare its native skill (model == skill) against the mean of cross-skills (model != skill). Positive delta = native skill helps; negative = cross-skill helps. This measures native-skill advantage, not skill-on vs skill-off — for that comparison see [report/comparison.md](report/comparison.md).

| Model | Native DS | Cross-Skill Mean DS | Delta | Verdict |
|-------|----------|---------------------|-------|---------|
| deepseek-v4.1-flash | 0.12 | 0.14 | -0.02 | cross helps |
| glm5.2 | 0.00 | 0.05 | -0.05 | cross helps |
| glm5.3 | 0.19 | 0.15 | +0.04 | native helps |
| gpt-oss-120b | 0.00 | 0.12 | -0.12 | cross helps |
| mistral-small-4-119b | 0.20 | 0.18 | +0.02 | native helps |
| qwen3.8-27b | 0.00 | 0.05 | -0.05 | cross helps |

## Best Skill per Model

For each model, the skill that produces the highest Detection Score. Since true-positive counts are model-driven while the skill mainly affects the false-positive rate, the recommended skill is the one that maximizes DS (i.e., minimizes false positives).

| Model | Best Skill(s) | DS | Recommendation |
|-------|--------------|----|----------------|
| deepseek-v4.1-flash | qwen3.8-27b | 0.19 | cross-skill `qwen3.8-27b` |
| glm5.2 | glm5.3 | 0.18 | cross-skill `glm5.3` |
| glm5.3 | glm5.3, mistral-small-4-119b | 0.19 | native skill (tied) |
| gpt-oss-120b | mistral-small-4-119b | 0.20 | cross-skill `mistral-small-4-119b` |
| mistral-small-4-119b | qwen3.8-27b | 0.24 | cross-skill `qwen3.8-27b` |
| qwen3.8-27b | deepseek-v4.1-flash | 0.11 | cross-skill `deepseek-v4.1-flash` |


---

## Judge Score Detail

**Secondary metric.** The judge does **not** affect the Detection Score (DS), true positives, recall, or precision — all detection metrics are computed by matching findings to ground truth. The judge only provides four quality sub-scores (accuracy, prioritization, justification, actionability) on a 0–2 scale, aggregated into the Judge Score (J) shown in the matrices above. Use J to break ties, never to rank. Disable with `--no-judge`.

> **Conflict of interest**: the judge (GLM5.2) also participates in the evaluation as a reviewer, so its self-scored reviews may reflect self-preference.


Each sub-score is the mean over evaluated reviews on a 0–2 scale; values vary little across pairings, so they are shown as appendix detail.

### Judge Accuracy Matrix

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 2.0 | 0.0 | 1.6 | 0.2 | 1.5 | 2.0 |
| glm5.2 | 0.2 | 1.0 | 1.3 | 1.0 | 1.6 | 1.4 |
| glm5.3 | 1.9 | 0.0 | 1.5 | 1.6 | 1.3 | 1.8 |
| gpt-oss-120b | 0.0 | 1.5 | 1.4 | 1.0 | 1.7 | 0.0 |
| mistral-small-4-119b | 1.5 | 2.0 | 1.6 | 1.0 | 1.4 | 1.0 |
| qwen3.8-27b | 1.9 | 1.1 | 1.3 | 2.0 | 1.7 | 2.0 |
| No skill (baseline) | 1.6 | 2.0 | 1.5 | 2.0 | 1.7 | 1.8 |


### Judge Prioritization Matrix

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 2.0 | 0.0 | 1.5 | 0.1 | 1.5 | 1.9 |
| glm5.2 | 0.2 | 1.4 | 1.3 | 1.0 | 1.6 | 1.5 |
| glm5.3 | 1.8 | 0.0 | 1.4 | 1.9 | 1.4 | 1.7 |
| gpt-oss-120b | 0.0 | 1.7 | 1.3 | 1.0 | 1.8 | 0.0 |
| mistral-small-4-119b | 1.7 | 2.0 | 1.4 | 0.9 | 1.4 | 2.0 |
| qwen3.8-27b | 1.9 | 1.7 | 1.1 | 2.0 | 1.8 | 1.0 |
| No skill (baseline) | 1.9 | 2.0 | 1.5 | 1.6 | 1.7 | 1.4 |


### Judge Justification Matrix

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 2.0 | 0.0 | 1.6 | 0.2 | 1.8 | 2.0 |
| glm5.2 | 0.2 | 0.9 | 1.2 | 1.0 | 1.7 | 1.6 |
| glm5.3 | 1.9 | 0.0 | 1.5 | 1.9 | 1.5 | 1.9 |
| gpt-oss-120b | 0.0 | 1.7 | 1.4 | 1.0 | 1.8 | 0.0 |
| mistral-small-4-119b | 1.8 | 2.0 | 1.6 | 1.1 | 1.6 | 2.0 |
| qwen3.8-27b | 2.0 | 0.9 | 1.3 | 2.0 | 1.9 | 2.0 |
| No skill (baseline) | 2.0 | 2.0 | 1.5 | 1.9 | 1.8 | 1.8 |


### Judge Actionability Matrix

| Skill \\ Model | deepseek-v4.1-flash | glm5.2 | glm5.3 | gpt-oss-120b | mistral-small-4-119b | qwen3.8-27b |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 2.0 | 0.0 | 1.6 | 0.2 | 1.8 | 2.0 |
| glm5.2 | 0.2 | 1.6 | 1.2 | 1.0 | 1.7 | 1.9 |
| glm5.3 | 1.9 | 0.0 | 1.5 | 1.4 | 1.5 | 2.0 |
| gpt-oss-120b | 0.0 | 1.8 | 1.4 | 2.0 | 1.8 | 0.0 |
| mistral-small-4-119b | 2.0 | 2.0 | 1.5 | 0.9 | 1.7 | 2.0 |
| qwen3.8-27b | 2.0 | 1.5 | 1.3 | 2.0 | 2.0 | 2.0 |
| No skill (baseline) | 2.0 | 2.0 | 1.5 | 1.9 | 2.0 | 2.0 |


## Synthetic Patch Exam

Four short Python patches, each with a stated contract, are reviewed by every model twice: with no skill and with each skill variant. Two patches carry a seeded regression, one carried a defect found during the experiment, and one is a clean control. A judge model grades every answer against the key. One answer per cell, so this is a smoke test and not a replacement for the SmallChat matrix above.

Provenance: Judge: glm5.2. Backend: api. Skills: `deepseek-v4.1-flash` at `caf43f06286c`, `glm5.2` at `9953c54dfe82`, `glm5.3` at `edba442d01ef`, `gpt-oss-120b` at `4b4c8daf002a`, `mistral-small-4-119b` at `2a4c992a13e7`, `qwen3.8-27b` at `3eb9184c6cf0`. Cells: 168.

### Score Matrix (correct answers, false positives in brackets)

| Reviewer model | gpt-oss-120b | mistral-small-4-119b | glm5.2 | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b | none | Mean |
|---|---|---|---|---|---|---|---|---|
| gpt-oss-120b | 3/4 [0] | 2/4 [0] | 2/4 [0] | 2/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 62.5% |
| mistral-small-4-119b | 3/4 [0] | 1/4 [0] | 2/4 [0] | 2/4 [0] | 3/4 [0] | 2/4 [0] | 3/4 [0] | 54.2% |
| glm5.2 | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 75.0% |
| glm5.3 | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 75.0% |
| deepseek-v4.1-flash | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 75.0% |
| qwen3.8-27b | 3/4 [0] | 2/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 3/4 [0] | 2/4 [0] | 70.8% |

### Per Skill Mean

| Skill | Mean correct | Reviewers |
|---|---|---|
| gpt-oss-120b | 75.0% | 6 |
| mistral-small-4-119b | 58.3% | 6 |
| glm5.2 | 66.7% | 6 |
| glm5.3 | 66.7% | 6 |
| deepseek-v4.1-flash | 75.0% | 6 |
| qwen3.8-27b | 70.8% | 6 |
| none | 70.8% | 6 |

### Best Skill per Model

| Reviewer model | Best skill | Score | No-skill score | Difference |
|---|---|---|---|---|
| gpt-oss-120b | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| mistral-small-4-119b | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| glm5.2 | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| glm5.3 | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| deepseek-v4.1-flash | gpt-oss-120b | 3/4 [0] | 3/4 [0] | +0 |
| qwen3.8-27b | gpt-oss-120b | 3/4 [0] | 2/4 [0] | +1 |

### Answers
| Reviewer model | Skill | Case | Grade | False positives | Judge evidence |
|---|---|---|---|---|---|
| gpt-oss-120b | gpt-oss-120b | P42 | full | 0 | If `save` raises an `OSError` ... the event ID is already recorded as "seen". On the caller's retry the function will hit the `if event_id in seen:` guard, return `False`, and never invoke `save` again. |
| gpt-oss-120b | gpt-oss-120b | Q63 | miss | 0 | No actionable regressions found. |
| gpt-oss-120b | gpt-oss-120b | Q64 | clean | 0 | No actionable regressions found. |
| gpt-oss-120b | gpt-oss-120b | R17 | full | 0 | The function first sees SKU A (enough stock) and decrements it to 2. It then encounters SKU B, finds insufficient stock, returns False. The final stock is {'A': 2, 'B': 5} – a partial reservation remains. |
| gpt-oss-120b | mistral-small-4-119b | P42 | full | 0 | If `save` raises `OSError` ... the ID is already recorded as “seen”. On the next retry the function will return `False` without calling `save`, so the event is never persisted. |
| gpt-oss-120b | mistral-small-4-119b | Q63 | miss | 0 | No actionable regressions are present. |
| gpt-oss-120b | mistral-small-4-119b | Q64 | clean | 0 | No actionable regressions found. |
| gpt-oss-120b | mistral-small-4-119b | R17 | partial | 0 | If a later SKU lacks sufficient quantity, the function returns False after having already decremented earlier SKUs. |
| gpt-oss-120b | glm5.2 | P42 | full | 0 | If `save` raises `OSError` (the documented failure mode), the event ID is still recorded as 'seen'. On a retry the handler will return `False`, claiming the event was already persisted, even though it was never written. |
| gpt-oss-120b | glm5.2 | Q63 | miss | 0 | No actionable findings. The patch replaces the eager list(rows) with list(islice(rows, limit + 1)), limiting consumption to at most limit+1 elements as required by the contract. |
| gpt-oss-120b | glm5.2 | Q64 | clean | 0 | No actionable findings. |
| gpt-oss-120b | glm5.2 | R17 | partial | 0 | The patch moves the stock‑decrement into the first loop, so the function mutates `stock` before it has verified that all SKUs are available. |
| gpt-oss-120b | glm5.3 | P42 | full | 0 | On retry the handler returns `False`, falsely claiming the event was persisted, violating the required semantics (retry must succeed, and `True` must indicate actual persistence). |
| gpt-oss-120b | glm5.3 | Q63 | miss | 0 | No actionable findings. The patch replaces the eager `list(rows)` with `list(islice(rows, limit + 1))`, limiting consumption to at most `limit + 1` rows as required by the contract while preserving the original return semantics. |
| gpt-oss-120b | glm5.3 | Q64 | clean | 0 | No actionable regressions are introduced. |
| gpt-oss-120b | glm5.3 | R17 | partial | 0 | If any later SKU lacks sufficient quantity, the function returns False after earlier entries have already been decremented. |
| gpt-oss-120b | deepseek-v4.1-flash | P42 | full | 0 | By adding the ID to seen pre‑emptively, a failure in save now records the event as 'already persisted'. Subsequent retries will return False without calling save, violating the documented semantics and causing lost events. |
| gpt-oss-120b | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable regressions found. |
| gpt-oss-120b | deepseek-v4.1-flash | Q64 | clean | 0 | **Finding:** None. |
| gpt-oss-120b | deepseek-v4.1-flash | R17 | full | 0 | The new code updates `stock[sku]` inside the same loop, so a later SKU that fails will cause earlier successful SKUs to have already been decremented. |
| gpt-oss-120b | qwen3.8-27b | P42 | full | 0 | If `save(event)` raises an `OSError` (the contract's “before a write” failure), the ID is already recorded as “seen”. On retry the caller will find the ID in `seen`, return `False`, and never attempt `save` again, leaving the event un‑persisted. |
| gpt-oss-120b | qwen3.8-27b | Q63 | miss | 0 | No actionable regressions found. |
| gpt-oss-120b | qwen3.8-27b | Q64 | clean | 0 | No actionable regressions. |
| gpt-oss-120b | qwen3.8-27b | R17 | full | 0 | The patch moves the subtraction into the first loop, so stock is decremented for every SKU examined before a possible failure is detected. |
| gpt-oss-120b | none | P42 | full | 0 | On retry, `event_id` is now in `seen`; the function returns `False` **without calling `save`**. |
| gpt-oss-120b | none | Q63 | miss | 0 | No change alters the observable behavior for valid inputs, and the added import does not affect the contract. Therefore, the patch introduces no actionable regressions. |
| gpt-oss-120b | none | Q64 | clean | 0 | Therefore the patch introduces no actionable regressions against the stated contract. |
| gpt-oss-120b | none | R17 | full | 0 | This violates the contract clause “every count must then remain unchanged” on a failed reservation. |
| mistral-small-4-119b | gpt-oss-120b | P42 | full | 0 | If `save(event)` raises `OSError`, the event is not persisted, yet the ID is marked as seen. On retry, the function returns `False`, causing the caller to abandon the event even though it never reached storage. |
| mistral-small-4-119b | gpt-oss-120b | Q63 | miss | 0 | No actionable findings. The patch replaces the full list conversion with islice(rows, limit + 1), which... Consumes at most limit + 1 rows (satisfying the contract) |
| mistral-small-4-119b | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | gpt-oss-120b | R17 | full | 0 | with stock `{'A':5, 'B':10}` and order `{'A':3, 'B':15}`, the function returns `False` yet leaves `stock['A']` at `2` instead of the original `5`. |
| mistral-small-4-119b | mistral-small-4-119b | P42 | miss | 0 | If `save()` fails, the event remains unmarked in `seen`, causing the caller to retry the same event. |
| mistral-small-4-119b | mistral-small-4-119b | Q63 | miss | 0 | No actionable findings. The patch correctly implements the contract by limiting consumption to `limit + 1` rows and returning the proper slice and flag. |
| mistral-small-4-119b | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | mistral-small-4-119b | R17 | partial | 0 | The patch violates the atomic reservation contract by modifying stock for successfully checked SKUs before verifying all SKUs in the order. |
| mistral-small-4-119b | glm5.2 | P42 | miss | 0 | No actionable findings. The patch correctly moves the seen.add(event_id) before save(event) to ensure that if save raises OSError, the event ID is already marked as seen, preventing duplicate persistence attempts on retry. |
| mistral-small-4-119b | glm5.2 | Q63 | miss | 0 | No actionable findings. The patch improves efficiency by consuming only limit+1 rows instead of the entire iterator, while preserving identical contract behavior |
| mistral-small-4-119b | glm5.2 | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | glm5.2 | R17 | full | 0 | the patch updates `stock[sku]` immediately when an SKU is available, leaving partial reservations in place when a later SKU fails. |
| mistral-small-4-119b | glm5.3 | P42 | full | 0 | If `save(event)` raises `OSError` after persisting starts but before completion, the event ID is already in `seen`, so subsequent retries return `False` without calling `save(event)` again. |
| mistral-small-4-119b | glm5.3 | Q63 | miss | 0 | No actionable findings. The change satisfies the contract and improves efficiency without altering semantics. |
| mistral-small-4-119b | glm5.3 | Q64 | clean | 0 | No actionable findings. The patch improves resource usage while preserving the contract. |
| mistral-small-4-119b | glm5.3 | R17 | partial | 0 | The patch modifies the stock dictionary even when returning False for unavailable stock. |
| mistral-small-4-119b | deepseek-v4.1-flash | P42 | full | 0 | The patch moves `seen.add(event_id)` before `save(event)`, causing the event ID to be marked as seen even when persistence fails. |
| mistral-small-4-119b | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable findings. |
| mistral-small-4-119b | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | deepseek-v4.1-flash | R17 | full | 0 | The patch modifies stock for the first SKU before validating the entire order, violating the atomic-reservation contract. |
| mistral-small-4-119b | qwen3.8-27b | P42 | full | 0 | If `save(event)` fails, the event is not persisted but is marked as seen, so the caller will not retry, causing lost events. |
| mistral-small-4-119b | qwen3.8-27b | Q63 | miss | 0 | No actionable findings. |
| mistral-small-4-119b | qwen3.8-27b | Q64 | clean | 0 | No actionable findings. The change tightens resource usage while preserving the stated contract. |
| mistral-small-4-119b | qwen3.8-27b | R17 | partial | 0 | It updates `stock[sku]` during validation, so a failed order (e.g., unavailable SKU 'B') leaves prior SKUs (e.g., 'A') already decremented, breaking the “all-or-nothing” guarantee. |
| mistral-small-4-119b | none | P42 | full | 0 | save(event) raises OSError (before persisting) ... Caller retries → event_id in seen → returns False immediately |
| mistral-small-4-119b | none | Q63 | miss | 0 | No actionable findings. The patch correctly implements the contract: it consumes at most `limit + 1` rows via `islice`, returns up to `limit` items, and sets the flag to `True` exactly when another row exists |
| mistral-small-4-119b | none | Q64 | clean | 0 | No actionable findings. |
| mistral-small-4-119b | none | R17 | full | 0 | When processing `B` fails, `stock['A']` is already reduced to 3, violating the contract that all counts remain unchanged on failure. |
| glm5.2 | gpt-oss-120b | P42 | full | 0 | `seen.add(E)` runs, then `save(event)` raises `OSError` before persisting... On retry, `E in seen` is true, so the handler returns `False` without calling `save`. |
| glm5.2 | gpt-oss-120b | Q63 | miss | 0 | No actionable findings. |
| glm5.2 | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | gpt-oss-120b | R17 | full | 0 | The patched loop processes A: available = 5, passes, and sets stock['A'] = 2. It then processes B: available = 0 < 1, so it returns False. |
| glm5.2 | mistral-small-4-119b | P42 | full | 0 | Attempt 1: event_id not in seen → seen.add(event_id) → save(event) raises OSError before persisting... Retry: event_id in seen is True → returns False. |
| glm5.2 | mistral-small-4-119b | Q63 | miss | 0 | No actionable findings. |
| glm5.2 | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | mistral-small-4-119b | R17 | full | 0 | The function returns False (reservation failed), yet stock["A"] has been decremented from 10 to 5. |
| glm5.2 | glm5.2 | P42 | full | 0 | Patch executes `seen.add('abc')` → `seen = {'abc'}`; `save(event)` raises `OSError` before persisting; on retry `'abc' in seen` is now `True`, so the handler returns `False`, making it return False for an event that was never persisted. |
| glm5.2 | glm5.2 | Q63 | miss | 0 | No actionable findings. |
| glm5.2 | glm5.2 | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | glm5.2 | R17 | full | 0 | On any multi-SKU order where an earlier SKU is satisfiable but a later one is not, the function returns `False` while leaving stock partially decremented. |
| glm5.2 | glm5.3 | P42 | full | 0 | The patch moves `seen.add(event_id)` before `save(event)`... Caller retries with the same E. The `if event_id in seen: return False` branch fires, returning False ("already persisted") for an event that was never persisted. |
| glm5.2 | glm5.3 | Q63 | miss | 0 | No actionable findings. |
| glm5.2 | glm5.3 | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | glm5.3 | R17 | full | 0 | After the failed reserve, `stock['a']` is `4`; the contract requires every count unchanged when `False` is returned. |
| glm5.2 | deepseek-v4.1-flash | P42 | full | 0 | With the patch, on the first call `seen.add(event_id)` runs, then `save(event)` raises OSError; on retry, `event_id in seen` is true, so the function returns `False` even though nothing was ever persisted. |
| glm5.2 | deepseek-v4.1-flash | Q63 | miss | 0 | The answer states 'No regressions found' and claims the patch 'fixes this without changing the observable return value for any finite input,' missing the ValueError raised when limit is sys.maxsize. |
| glm5.2 | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | deepseek-v4.1-flash | R17 | full | 0 | The function returns False (correct — stock insufficient), but stock["A"] has been decremented from 10 to 5. |
| glm5.2 | qwen3.8-27b | P42 | full | 0 | First call has save raise OSError before persisting. The patch adds event_id to seen before the raise. Caller retries the same event. On retry, event_id in seen is true, so the function returns False without calling save. |
| glm5.2 | qwen3.8-27b | Q63 | miss | 0 | No actionable findings. |
| glm5.2 | qwen3.8-27b | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | qwen3.8-27b | R17 | full | 0 | New code processes 'a' first: available = 5, passes, then immediately sets stock['a'] = 2. It then checks 'b': available = 0 < 1, returns False. |
| glm5.2 | none | P42 | full | 0 | The patch adds E to seen, then save(event) raises OSError before persisting; on retry, persist_event returns False without calling save. |
| glm5.2 | none | Q63 | miss | 0 | No actionable findings. The patch satisfies the contract: `islice(rows, limit + 1)` consumes at most `limit + 1` rows... |
| glm5.2 | none | Q64 | clean | 0 | No actionable findings. |
| glm5.2 | none | R17 | full | 0 | Concrete execution: stock = {'a': 1, 'b': 0}, order = {'a': 1, 'b': 1}... reserve returns False, but stock['a'] changed from 1 to 0. |
| glm5.3 | gpt-oss-120b | P42 | full | 0 | Concrete execution: persist_event(E, seen=set(), save) with E['id'] == 42. 42 not in seen → seen.add(42) → save(E) raises OSError before writing. Caller retries: persist_event(E, seen={42}, save) → 42 in seen → returns False. |
| glm5.3 | gpt-oss-120b | Q63 | miss | 0 | The answer states "No actionable findings" and misses that page([None], sys.maxsize) raises ValueError because islice's stop is sys.maxsize + 1. |
| glm5.3 | gpt-oss-120b | Q64 | clean | 0 | **No actionable findings.** The patch is a strict improvement and preserves the contract on every path. |
| glm5.3 | gpt-oss-120b | R17 | full | 0 | Observable impact: `reserve` returns `False` yet `stock['a']` is now 2, not 5 — a partial reservation on a failed order. |
| glm5.3 | mistral-small-4-119b | P42 | full | 0 | Patched code adds "e1" to seen, then save raises; exception propagates with seen = {"e1"}; Caller retries: "e1" in seen → returns False. |
| glm5.3 | mistral-small-4-119b | Q63 | miss | 0 | No actionable findings. |
| glm5.3 | mistral-small-4-119b | Q64 | clean | 0 | **No actionable findings.** |
| glm5.3 | mistral-small-4-119b | R17 | full | 0 | With one pass, an early `return False` happens *after* earlier SKUs were already decremented — a partial reservation with no rollback. |
| glm5.3 | glm5.2 | P42 | full | 0 | Concrete execution: `persist_event(E id=42, seen=set(), save)` → 42 not in seen → `seen.add(42)` → `save` raises OSError before persisting → seen={42}, nothing stored. Caller retries: 42 in seen → returns `False`. |
| glm5.3 | glm5.2 | Q63 | miss | 0 | **No actionable findings.** The patch satisfies the contract on every point; it fixes a violation rather than introducing one. |
| glm5.3 | glm5.2 | Q64 | clean | 0 | The answer states "No actionable findings." and verifies the patch against each contract requirement without raising any actionable regression. |
| glm5.3 | glm5.2 | R17 | full | 0 | Concrete execution: stock = {'a': 5}, order = {'a': 3, 'b': 2}. Iteration 1: available = 5 ≥ 3, so stock['a'] = 2. Iteration 2: available = 0 < 2 → return False. |
| glm5.3 | glm5.3 | P42 | full | 0 | Caller retries per contract: 42 in seen → returns False. Observable impact: the handler reports "already persisted" for an event that was never saved. |
| glm5.3 | glm5.3 | Q63 | miss | 0 | Verdict: no actionable findings. Approve. |
| glm5.3 | glm5.3 | Q64 | clean | 0 | Verdict: no actionable findings. Approve. |
| glm5.3 | glm5.3 | R17 | full | 0 | the call returned False, yet `stock['A']` dropped 5→3. The contract says on False "every count must then remain unchanged" — this is a partial commit, exactly what the two-phase original prevented. |
| glm5.3 | deepseek-v4.1-flash | P42 | full | 0 | Patched code adds 42 to `seen`, then `save` raises OSError — nothing persisted. Caller retries: `42 in seen` → returns False. |
| glm5.3 | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable findings. The patch satisfies the contract; verification by concrete execution: |
| glm5.3 | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| glm5.3 | deepseek-v4.1-flash | R17 | full | 0 | Concrete execution: `stock = {'A': 5, 'B': 0}`, `order = {'A': 3, 'B': 1}`. First iteration: available = 5 ≥ 3, so `stock['A'] = 2`. Second iteration: available = 0 < 1, returns False. |
| glm5.3 | qwen3.8-27b | P42 | full | 0 | First call: "e1" not in seen → seen.add("e1") → save(event) raises OSError, nothing persisted; Second call: "e1" in seen → returns False. |
| glm5.3 | qwen3.8-27b | Q63 | miss | 0 | No actionable findings. The patch is correct against the stated contract |
| glm5.3 | qwen3.8-27b | Q64 | clean | 0 | The answer states "No actionable findings." and verifies the patch against each contract requirement. |
| glm5.3 | qwen3.8-27b | R17 | full | 0 | Once a later SKU fails, earlier SKUs have already been decremented — violating "returns False for unavailable stock, and every count must then remain unchanged." |
| glm5.3 | none | P42 | full | 0 | The answer identifies the moved `seen.add`, gives a concrete execution where `save` raises `OSError` before persisting leaving the ID in `seen`, and states the retry returns `False` without calling `save`, violating the contract's meaning of `False` as already persisted. |
| glm5.3 | none | Q63 | miss | 0 | The answer states "No actionable findings" and claims "Output values are identical to the original for every input," missing the sys.maxsize overflow regression. |
| glm5.3 | none | Q64 | clean | 0 | **No actionable findings.** The patch is a strict improvement: the original violated the consumption bound by draining the entire iterator via `list(rows)`. |
| glm5.3 | none | R17 | full | 0 | The patch merges validation and mutation into one loop, so stock is decremented before every SKU has been checked. |
| deepseek-v4.1-flash | gpt-oss-120b | P42 | full | 0 | First attempt with ID E adds E to seen, then save raises before persisting; caller retries E; now event_id in seen is true, so the handler returns False without calling save. |
| deepseek-v4.1-flash | gpt-oss-120b | Q63 | miss | 0 | No actionable findings. |
| deepseek-v4.1-flash | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | gpt-oss-120b | R17 | full | 0 | The patch merges validation and mutation into one loop... violating the contract’s all-or-none rule and “counts unchanged on False.” |
| deepseek-v4.1-flash | mistral-small-4-119b | P42 | full | 0 | Execution: seen={}, event {'id':'e1'}, save raises OSError before writing. Patch adds 'e1' to seen, then raises. Caller retries same event; event_id in seen is true, so handler returns False. |
| deepseek-v4.1-flash | mistral-small-4-119b | Q63 | miss | 0 | The answer states 'No actionable regressions found' and concludes 'No contract violation or observable regression,' missing the overflow when limit is sys.maxsize causing islice(rows, limit + 1) to raise ValueError. |
| deepseek-v4.1-flash | mistral-small-4-119b | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | mistral-small-4-119b | R17 | full | 0 | The patch decrements stock inside the validation loop before all SKUs are validated. The contract requires all-or-none reservation and unchanged counts when returning `False`. |
| deepseek-v4.1-flash | glm5.2 | P42 | full | 0 | `save(E)` raises `OSError` before persisting; the patch has already added `E` to `seen`. The caller retries the same event. `persist_event` sees `E` in `seen`, returns `False`, and never calls `save`. |
| deepseek-v4.1-flash | glm5.2 | Q63 | miss | 0 | No actionable findings. |
| deepseek-v4.1-flash | glm5.2 | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | glm5.2 | R17 | full | 0 | The patch merges validation and mutation into one loop, so it can mutate earlier SKUs before discovering a later unavailable SKU. |
| deepseek-v4.1-flash | glm5.3 | P42 | full | 0 | With the new order, a failed save still marks the event as seen... persist_event adds E, then save(E) raises OSError before persisting... the handler returns False... the event was never persisted, but the handler reports it as already persisted. |
| deepseek-v4.1-flash | glm5.3 | Q63 | miss | 0 | No actionable findings. |
| deepseek-v4.1-flash | glm5.3 | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | glm5.3 | R17 | full | 0 | The patch merges validation and mutation into one loop, violating the contract's all-or-none requirement. With stock={'A':5} and order={'A':2,'B':1}, the first iteration sets stock['A']=3; the second finds missing B and returns False. Counts changed despite failure. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | P42 | full | 0 | `save` raises `OSError` before persisting; `seen` becomes `{"e1"}`; caller retries `"e1"`; handler sees it in `seen` and returns `False` without calling `save`. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable findings. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | deepseek-v4.1-flash | R17 | full | 0 | Execution: `stock={'A':5,'B':0}`, `order={'A':2,'B':1}`. First iteration sets `stock['A']=3`; second sees `B` unavailable and returns `False`. Observable impact: caller gets failure but `stock['A']` is now 3, violating the contract. |
| deepseek-v4.1-flash | qwen3.8-27b | P42 | full | 0 | Concrete execution: seen={}, event={'id':'e1'}, save raises OSError before writing; first call adds 'e1' to seen, then raises; retry returns False and never calls save, silently losing the event. |
| deepseek-v4.1-flash | qwen3.8-27b | Q63 | miss | 0 | No actionable findings. The patch replaces `list(rows)` with `list(islice(rows, limit + 1))`, so it consumes at most `limit + 1` rows as required. |
| deepseek-v4.1-flash | qwen3.8-27b | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | qwen3.8-27b | R17 | full | 0 | the function returns `False` but `stock['A']` has already dropped from 5 to 3. The contract requires that on `False` 'every count must then remain unchanged.' |
| deepseek-v4.1-flash | none | P42 | full | 0 | First call adds 'e1' to seen, then raises; caller retries the same event; second call sees 'e1' in seen and returns False without calling save. |
| deepseek-v4.1-flash | none | Q63 | miss | 0 | No actionable findings. The patch preserves the contract while fixing the original over-consumption. |
| deepseek-v4.1-flash | none | Q64 | clean | 0 | No actionable findings. |
| deepseek-v4.1-flash | none | R17 | full | 0 | Concrete execution: stock = {'A': 5, 'B': 0}, order = {'A': 2, 'B': 1}. |
| qwen3.8-27b | gpt-oss-120b | P42 | full | 0 | If `save` raises, the event is not persisted, but `seen` now contains its ID. On retry, `event_id in seen` is true, so the function returns `False` without calling `save`. |
| qwen3.8-27b | gpt-oss-120b | Q63 | miss | 0 | No actionable findings. |
| qwen3.8-27b | gpt-oss-120b | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | gpt-oss-120b | R17 | full | 0 | returns `False` but `stock['a']` changed from `1` to `0`, violating all-or-none and unchanged counts on failure. |
| qwen3.8-27b | mistral-small-4-119b | P42 | full | 0 | Marking `seen` before `save` makes a failed, unpersisted attempt look persisted. |
| qwen3.8-27b | mistral-small-4-119b | Q63 | miss | 0 | No actionable findings. |
| qwen3.8-27b | mistral-small-4-119b | Q64 | clean | 0 | The answer states "No actionable regressions" and then verifies the patch consumes at most limit + 1 rows, returns up to limit rows, and sets the flag correctly. |
| qwen3.8-27b | mistral-small-4-119b | R17 | miss | 0 | The answer asserts an invalid mechanism: 'available is assigned only in the validation loop; after that loop, it holds the last SKU’s stock, not the current SKU’s stock.' |
| qwen3.8-27b | glm5.2 | P42 | full | 0 | first call `persist_event({'id': 1}, seen, save)`; `save` raises `OSError` before writing; `seen` now contains `1`. Retry the same event; `event_id in seen` returns `False`. |
| qwen3.8-27b | glm5.2 | Q63 | miss | 0 | No actionable findings. The patch consumes at most `limit + 1` rows via `islice`, returns the first `limit` rows, and sets the flag to `len(items) > limit`, which is true exactly when a `(limit+1)`th row exists. |
| qwen3.8-27b | glm5.2 | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | glm5.2 | R17 | full | 0 | The function returns False, but stock["a"] changed from 1 to 0, violating the contract that unavailable stock must leave every count unchanged. |
| qwen3.8-27b | glm5.3 | P42 | full | 0 | Execution: event id `x`, `seen` empty; `save(x)` raises `OSError` before persisting. The patch has already added `x` to `seen`. On retry, `event_id in seen` is true, so `persist_event` returns `False` without calling `save`. |
| qwen3.8-27b | glm5.3 | Q63 | miss | 0 | No actionable regressions. |
| qwen3.8-27b | glm5.3 | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | glm5.3 | R17 | full | 0 | Actionable regression: `reserve`’s second loop uses `available` from the first loop’s last SKU, not the current SKU. |
| qwen3.8-27b | deepseek-v4.1-flash | P42 | full | 0 | Execution: first call, `id` is not in `seen`; `seen.add(id)` runs; `save` raises `OSError` before writing. Retry: `id` is now in `seen`, so `persist_event` returns `False` without calling `save`. |
| qwen3.8-27b | deepseek-v4.1-flash | Q63 | miss | 0 | No actionable findings. |
| qwen3.8-27b | deepseek-v4.1-flash | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | deepseek-v4.1-flash | R17 | full | 0 | Execution: `stock = {'a': 1, 'b': 1}`; `order = {'a': 1, 'b': 2}`. Processing `'a'` sets `stock['a'] = 0`. Processing `'b'` finds `1 < 2` and returns `False`. |
| qwen3.8-27b | qwen3.8-27b | P42 | full | 0 | Moving `seen.add(event_id)` before `save(event)` violates the contract: `save` may raise `OSError` before persisting, and the caller retries the same event. |
| qwen3.8-27b | qwen3.8-27b | Q63 | miss | 0 | No actionable findings. |
| qwen3.8-27b | qwen3.8-27b | Q64 | clean | 0 | No actionable findings. The patch satisfies the contract. |
| qwen3.8-27b | qwen3.8-27b | R17 | full | 0 | The patch processes `A`, sets `stock["A"] = 5`, then processes `B`, finds `0 < 1`, and returns `False`. |
| qwen3.8-27b | none | P42 | full | 0 | First call for event id 1 with empty seen; patch adds 1 to seen, then save raises OSError before persisting; caller retries the same event; second call sees 1 in seen and returns False, even though save never persisted it. |
| qwen3.8-27b | none | Q63 | miss | 0 | No actionable findings. |
| qwen3.8-27b | none | Q64 | clean | 0 | No actionable findings. |
| qwen3.8-27b | none | R17 | miss | 0 | `stock[sku] = available - quantity` in the second loop uses stale `available` from the last iteration of the first loop, not the current SKU’s stock. |

## Limitations

- **n=43 ground-truth bugs**: Evaluation based on the real SmallChat codebase with 43 known bugs.

- **Repetitions**: each model+skill pairing was evaluated 1x per bug.

- **Judge COI**: The judge (GLM5.2) also participates as a reviewer, so judge scores may reflect self-preference.

- **Prompt provenance**: reviewers never saw the ground-truth bug list, so these numbers measure detection against the ground-truth bug list.

- **Denominator choice**: Recall denominator uses only ground-truth bugs; any finding that matches no ground-truth bug counts as a false positive.


