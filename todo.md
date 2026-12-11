# Todo

## Done (2026-12-11)

- Skill-prompt audit: the breadth mandate (`distill_prompts.py:738`, `:574`), his 57% design / 24% premise mix, the 2,685 approve moves (7%) diluted by sampling.
- Selection-discipline prompt changes: tiered reporting replacing "not fewer", premise-questioning, the "When to Approve or Stay Silent" section, approve/silence quotas from the corpus, and a real sampling floor (commit `64b1975`).
- Judge switched to glm5.3 everywhere: exam runner, blind comparison, cross matrix, docs, tests (commit `817c822`).
- Batch A minus deletions: the five `/home/archimede` tests fixed, docs drift fixed (commit `9542502`). Full suite green.
- Task list, reports README (TOC, report guide, headline results).
- glm5.2 removed as a reviewer model: profiles, skill_paths, docs, tests, grids; five models everywhere (commits `faea8c0`, `ff56d26`).
- Clustering improvements: recency weighting in the pattern sampler (10-year half-life), theme purity gate on the distilled output, finding-type quotas derived from the existing categories (commit `753f57e`).
- Cross-matrix rendering moved into `src/torvalds_skill/report/` with a thin `scripts/render_cross.py` wrapper; glm5.2 dropped from the matrix (commit `646b834`).

## In flight

1. Blind eval for glm5.3 and deepseek-v4.1-flash (44 reviews; the first run recorded 13 before hitting the 3-hour cap; it resumed and retries failed cells). Then: judge pass (`python3 scripts/compare_blind_reviews.py`, now judging with glm5.3) and regenerate `report/blind_comparison.md` with six models. Known risk: glm5.3 baseline cells go reasoning-only (~20 minutes each when they fail).

## Waiting on the maintainer

2. "Go" for the skill-generation pipeline: pilot re-distill of glm5.3 first, skill before/after shown, then the other five. Standing instruction: no pipeline launch until he says.
3. Judge-consistency for the before/after: re-judge the old answers with glm5.3 (~250 judge calls, clean comparison) or accept the confound and note it.
4. DONE (2026-12-11): deleted `verify_mbox.py`, `verify_review.py`, `checksums.py`, `write_manifest.py` (all unreferenced one-shots), `data/skill_backups/`, `out/deck_check/`, and the 81 experiment/bak debris files at `data/` root. KEPT `eval_permodel.sh` and `eval_chain.sh` — both work and are maintained in the CHANGELOG.
5. Whether the `cross` stage stays in `run_pipeline.py`'s default run (it stops on machines without the eval scan).
6. The old API key printed in the CHANGELOG: confirm it is revoked → then redact (re-locate with `grep -nE 'sk-' CHANGELOG.md`).

## Queued work (mine, in order)

7. Split `render_markdown` in `src/torvalds_skill/report/cross_render.py` for real: it is still one ~1370-line function (complexity 276) and the file is 1412 lines, over the 900 rule — the move changed its address, not its shape.
8. The mypy debt from the move: 44 errors in the three new cross modules (cross_render 39, cross_data 3, cross_main 2) that were invisible while the code lived in `scripts/`. Fix them or grandfather them like build_comparison/run_review — maintainer decision.
9. Re-distill every variant once the pilot is approved; `python3 scripts/verify_skill.py linus-torvalds-skill/<variant>/skill.md` on each.
10. Before/after measurement: blind eval, synthetic exam, SmallChat comparison. Success = blind recall up AND false positives down, the synthetic clean control stays clean, SmallChat Detection Score not worse. About 600-700 API calls.
11. Batch B remainder: adopt `pip install -e .` and delete the 14 sys.path bootstraps; one LLM client, one JSONL reader, one judge module.
12. Batch C: move the ~35 remaining live files at `data/` root into subfolders (corpus/, interviews/, eval/, blind_eval/, logs/, cache/); paths in scripts, tests and `.gitignore` negations move with them. Blocked on the blind eval finishing (its two scripts and their data paths move together).
