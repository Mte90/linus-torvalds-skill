# Before/After Evaluation: Re-Distilled Skills (2026-12-11 → 2026-12-23)

This report compares the old skills (2026-12-11 era) against the re-distilled skills (2026-12-15 → 23 era: prompt revision + re-distill of all five skills) on two axes: the DS cross matrix (detection quality on the real SmallChat codebase, 43 ground-truth bugs) and the blind-eval volume (findings per review on Torvalds' real patches). Every number is extracted from the data files listed in the Sources Appendix; the glm5.2 model is excluded throughout (removed model — its old-era records are history only).

## 1. Verdict

The re-distilled skills did not produce a clear, uniform improvement in code-review detection quality over the old skills. The baseline (no-skill) Detection Score is identical across all five models in both matrices (a clean control: the models' baseline detection did not change), and the skill-arm deltas for the four re-distilled skills (gpt-oss, glm5.3, mistral, qwen) are small (−0.02 to +0.01, within the ~0.03 not-significant band the matrix itself states). The largest deltas (+0.18, −0.07, +0.05, +0.05) are all in the deepseek-v4.1-flash skill column, which is confounded by caveat (b): the deepseek skill in the new matrix is the superseded 2026-12-11 version, not the re-distilled 2026-12-18 version (commit ee8885a), so those deltas are not attributable to the re-distillation. The best pairing shifted from `mistral × qwen` (DS=0.24, old) to `mistral × deepseek` (DS=0.25, new); the best reviewer is unchanged (`mistral-small-4-119b`).

## 2. DS Matrix: Old vs New

Detection Score (DS) is precision-weighted recall, computed from true positives and false positives against 43 ground-truth bugs. The judge does not affect the DS (per each matrix's "About this report": the judge "does not affect the Detection Score, true positives, recall, or precision"). Cells are `skill \ model` (skill applied to the reviewer model). `*(native)*` = model == skill.

### 2.1 Old DS Matrix (commit 6644989, 2026-12-11, old skills, mixed-era judge)

| Skill \ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 0.00 *(native)* | 0.16 | 0.16 | 0.15 | 0.00 |
| mistral-small-4-119b | 0.20 | 0.20 *(native)* | 0.19 | 0.14 | 0.00 |
| glm5.3 | 0.16 | 0.23 | 0.19 *(native)* | 0.15 | 0.08 |
| deepseek-v4.1-flash | 0.19 | 0.07 | 0.14 | 0.12 *(native)* | 0.11 |
| qwen3.8-27b | 0.00 | 0.24 ★ | 0.16 | 0.19 | 0.00 *(native)* |
| No skill (baseline) | 0.00 | 0.17 | 0.17 | 0.15 | 0.04 |

### 2.2 New DS Matrix (current `report/cross_matrix.md`, glm5.3-judged, full coverage, 2026-12-23)

| Skill \ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 0.00 *(native)* | 0.16 | 0.16 | 0.11 | 0.00 |
| mistral-small-4-119b | 0.20 | 0.20 *(native)* | 0.18 | 0.14 | 0.00 |
| glm5.3 | 0.16 | 0.23 | 0.17 *(native)* | 0.15 | 0.08 |
| deepseek-v4.1-flash | 0.12 | 0.25 ★ | 0.19 | 0.11 *(native)* | 0.16 |
| qwen3.8-27b | 0.00 | 0.24 | 0.17 | 0.19 | 0.00 *(native)* |
| No skill (baseline) | 0.00 | 0.17 | 0.17 | 0.15 | 0.04 |

### 2.3 Delta (New − Old)

| Skill \ Model | gpt-oss-120b | mistral-small-4-119b | glm5.3 | deepseek-v4.1-flash | qwen3.8-27b |
|---|---|---|---|---|---|
| gpt-oss-120b | 0.00 | 0.00 | 0.00 | −0.04 | 0.00 |
| mistral-small-4-119b | 0.00 | 0.00 | −0.01 | 0.00 | 0.00 |
| glm5.3 | 0.00 | 0.00 | −0.02 | 0.00 | 0.00 |
| deepseek-v4.1-flash | −0.07 | +0.18 | +0.05 | −0.01 | +0.05 |
| qwen3.8-27b | 0.00 | 0.00 | +0.01 | 0.00 | 0.00 |
| No skill (baseline) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

The baseline row is identical (Δ=0.00 in every cell): the models' baseline detection is unchanged between eras, so the skill-arm deltas isolate the skill effect. All non-deepseek-skill deltas are within the ~0.03 not-significant band.

### 2.4 Native Pairing Ranking (model == skill)

| Model | Old DS | New DS | Δ DS | Old Bugs | New Bugs | Old Judge | New Judge |
|---|---|---|---|---|---|---|---|
| mistral-small-4-119b | 0.20 | 0.20 | 0.00 | 6/43 | 6/43 | 1.5/2 | 1.3/2 |
| glm5.3 | 0.19 | 0.17 | −0.02 | 6/43 | 5/43 | 1.5/2 | 2.0/2 |
| deepseek-v4.1-flash | 0.12 | 0.11 | −0.01 | 3/43 | 3/43 | 2.0/2 | 1.9/2 |
| gpt-oss-120b | 0.00 | 0.00 | 0.00 | 0/43 | 0/43 | 1.2/2 | 1.8/2 |
| qwen3.8-27b | 0.00 | 0.00 | 0.00 | 0/43 | 0/43 | 1.8/2 | 2.0/2 |

Judge scores are not directly comparable across eras (caveat c: mixed-era vs uniform glm5.3 judge); the DS and Bugs columns are.

### 2.5 Best Pairing by Metric

| Metric | Old (2026-12-11) | New (2026-12-23) |
|---|---|---|
| Best Detection Score | mistral × qwen (DS=0.24) | mistral × deepseek (DS=0.25) |
| Best Judge Score | gpt-oss × qwen, glm5.2 × mistral, deepseek × deepseek (J=2.0/2, tie) | qwen × qwen *(native)* (J=2.0/2) |
| Most bugs found | mistral × glm5.3 (7/43) | mistral × deepseek (8/43) |

The glm5.2 × mistral entry in the old best-judge tie is a removed model (history only); excluding it, the old best-judge tie is gpt-oss × qwen and deepseek × deepseek.

## 3. Blind-Eval Volume (Findings per Review)

Findings counted with the project's own parser, `parse_findings_from_review` (`scripts/run_eval.py`), which delimits findings by `**Type:**` lines (not severity headings). Error records (model failures: timeouts, 502s, connection resets, `reasoning_only_response`) are excluded, matching `scripts/compare_blind_reviews.py`. OLD: 92 successful reviews (62 error records excluded of 154 raw). NEW: 90 successful reviews (22 error records excluded of 112 raw). The NEW file includes the re-run deepseek arm. Source files live under `data/blind_eval/` (the data directory was reorganized; the original brief paths `data/blind_eval_results*.jsonl` now resolve under `data/blind_eval/`).

| Model | Arm | Old n | Old find/review | New n | New find/review | Δ |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | skill | 2 | 4.50 | 11 | 4.00 | −0.50 |
| deepseek-v4.1-flash | baseline | — | — | 7 | 2.71 | — |
| glm5.3 | skill | 1 | 4.00 | 6 | 3.67 | −0.33 |
| glm5.3 | baseline | 1 | 5.00 | 3 | 3.33 | −1.67 |
| gpt-oss-120b | skill | 11 | 2.27 | 11 | 2.45 | +0.18 |
| gpt-oss-120b | baseline | 11 | 3.18 | 11 | 3.73 | +0.55 |
| mistral-small-4-119b | skill | 11 | 7.00 | 11 | 5.00 | −2.00 |
| mistral-small-4-119b | baseline | 11 | 4.82 | 11 | 4.64 | −0.18 |
| qwen3.8-27b | skill | 11 | 2.82 | 11 | 3.73 | +0.91 |
| qwen3.8-27b | baseline | 11 | 2.82 | 8 | 3.75 | +0.93 |

Volume measures findings produced, not findings that were correct (the blind eval has no ground-truth matching); it is a proxy for review verbosity, not quality. The old-era deepseek skill and glm5.3 cells have very small n (see the n column) and are not reliable.

## 4. Caveats

- **(a) Two skipped outlier records in the DS data.** `gpt-oss ← gpt-oss` stamped glm5.3 and `qwen ← gpt-oss` stamped glm5.2 (known-broken) are excluded from the DS matrices.
- **(b) All deepseek eval numbers are against the superseded skill.** Every deepseek number in this report (blind and DS) was measured against the 2026-12-11 deepseek skill. The deepseek skill was re-distilled 2026-12-18 (commit ee8885a), after its eval ran, so the deepseek skill column and the deepseek reviewer column in the new matrix are not true "new skill" measurements. The large deltas in the deepseek skill column (§2.3) are therefore not attributable to the re-distillation.
- **(c) Cross-era judge difference.** The old matrix was judged by a mixed-era judge population (glm5.2-era scores); the new matrix is uniformly glm5.3 at high reasoning effort. Judge differences affect the Judge Score (J) comparisons only — the judge does not affect the DS — so J deltas across eras are not comparable.
- **(d) Old synthetic section excluded.** The old matrix's Synthetic Patch Exam section reflects the old skills and is excluded from this comparison.
- **Error-rate asymmetry.** The old-era blind eval had a 40% failure rate (62/154 error records); the new-era had 20% (22/112). The surviving successful reviews in each era may not be representative of the full population.
- **Small-sample DS.** 43 ground-truth bugs is a small sample: one extra bug moves the DS by ~0.02, so gaps under ~0.05 are ties (per the matrix's own note).

## 5. Sources Appendix

| Table | File | Command |
|---|---|---|
| Old DS Matrix (§2.1) | `report/cross_matrix.md` @ commit 6644989 | `git show 6644989:report/cross_matrix.md` |
| New DS Matrix (§2.2) | `report/cross_matrix.md` (current) | `cat report/cross_matrix.md` |
| Old native ranking / best pairing (§2.4–2.5) | `report/cross_matrix.md` @ commit 6644989 | `git show 6644989:report/cross_matrix.md` |
| New native ranking / best pairing (§2.4–2.5) | `report/cross_matrix.md` (current) | `cat report/cross_matrix.md` |
| Blind volume, old (§3) | `data/blind_eval/blind_eval_results_before_newskills.jsonl` | python3 script in §6 |
| Blind volume, new (§3) | `data/blind_eval/blind_eval_results.jsonl` | python3 script in §6 |
| Blind comparison narrative | `report/blind_comparison.md` | `cat report/blind_comparison.md` |

## 6. How to Reproduce

Run from the project root (`/home/mte90/Desktop/Prog/linus-torvalds-skill`).

### DS matrices (old and new)

```bash
# Old DS matrix (commit 6644989, 2026-12-11, old skills)
git show 6644989:report/cross_matrix.md

# New DS matrix (current, glm5.3-judged, full coverage)
cat report/cross_matrix.md
```

Read the "Overview Matrix", "Native Pairing Ranking", and "Best Pairing by Metric" sections. The delta table (§2.3) is New − Old, computed cell-wise over the five common models (glm5.2 excluded).

### Blind-eval volume

```bash
cd /home/mte90/Desktop/Prog/linus-torvalds-skill
python3 - <<'PY'
import sys, json, collections
sys.path.insert(0, "src"); sys.path.insert(0, "scripts")
from run_eval import parse_findings_from_review

def load(path):
    return [json.loads(l) for l in open(path) if l.strip()]

def dedup(recs):
    seen = {}
    for r in recs:
        if r.get("error") is not None: continue
        if not r.get("review", "").strip(): continue
        key = f"{r['review_message_id']}|{r['model']}|{r['arm']}"
        seen[key] = r
    return list(seen.values())

def count(r):
    pf = r.get("patch_files") or []
    dr = {"diff": r.get("patch_diff", ""), "file": pf[0] if pf else ""}
    return len(parse_findings_from_review(r.get("review", ""), dr))

for label, path in [("OLD", "data/blind_eval/blind_eval_results_before_newskills.jsonl"),
                    ("NEW", "data/blind_eval/blind_eval_results.jsonl")]:
    recs = dedup(load(path))
    ma = collections.defaultdict(lambda: [0, 0])
    for r in recs:
        k = (r["model"], r["arm"])
        ma[k][0] += 1
        ma[k][1] += count(r)
    print(f"\n===== {label} (deduped records: {len(recs)}) =====")
    models = sorted(set(k[0] for k in ma))
    print(f"{'model':24s} {'arm':9s} {'n':>3s} {'findings':>9s} {'avg':>6s}")
    for m in models:
        for arm in ["skill", "baseline"]:
            if (m, arm) in ma:
                n, f = ma[(m, arm)]
                print(f"{m:24s} {arm:9s} {n:3d} {f:9d} {f/n:6.2f}")
PY
```

The table in §3 is this output restricted to the five common models (glm5.2 excluded), with `findings/review` = `findings / n`.
