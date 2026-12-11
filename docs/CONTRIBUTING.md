# Contributing to Torvalds Skill

This guide outlines the conventions and procedures for contributing to the project.

## Git Discipline

This project follows a strict local-only git workflow.

- **Local-only**: No `git push`, `git pull`, `git rebase`, or `git merge`. Humans push manually.
- **Commit Messages**: Must be terse and factual. Do NOT reference internal task numbers, plan phases, or scaffolding.

## Reproducibility & Generated Files

All `.md` artifacts in this repository are produced by scripts. **Do not edit them directly.** Edit the script that generates them, then re-run the generator. This keeps the project replicable: anyone can regenerate every artifact from source.

### Generated Artifacts and Their Generators

Skill and soul variants live in per-model subfolders (see `src/torvalds_skill/skill_paths.py` for the canonical model → folder mapping). Current variants: `gpt-oss`, `glm5.3`, `deepseek-v4.1-flash`, `mistral`, `qwen`.

| Artifact | Generator | Regeneration command |
|----------|-----------|---------------------|
| `linus-torvalds-skill/<variant>/skill.md` | `src/torvalds_skill/distill.py` | `python -m torvalds_skill distill --model <model> --out linus-torvalds-skill/<variant>/skill.md` |
| `soul/<variant>/soul.md` | `src/torvalds_skill/soul.py` | `python -m torvalds_skill soul --model <model> --out soul/<variant>/soul.md` |
| `report/review-*.md` | `src/torvalds_skill/report/run_review.py` | `python3 src/torvalds_skill/report/run_review.py` |
| `report/comparison.md` | `src/torvalds_skill/report/build_comparison.py` | `python3 src/torvalds_skill/report/build_comparison.py` |
| `report/cross_matrix.md` | `src/torvalds_skill/report/cross_render.py` (via the `scripts/render_cross.py` wrapper) | `PYTHONPATH=src python3 scripts/render_cross.py --codebase` (also renders the Synthetic Patch Exam section from `data/synthetic_review/results.jsonl`; needs the eval scan first) |
| `data/synthetic_review/results.jsonl` | `src/torvalds_skill/report/synthetic_review.py` | `python3 src/torvalds_skill/report/synthetic_review.py` |
| `data/patterns.json` | `src/torvalds_skill/cluster.py` | `python -m torvalds_skill cluster` |
| `data/calibration.json` | `scripts/calibrate.py` | `python -m torvalds_skill calibrate` |

Example — regenerate the glm5.3 pair:

```bash
python -m torvalds_skill distill --model glm5.3 --out linus-torvalds-skill/glm5.3/skill.md
python -m torvalds_skill soul --model glm5.3 --out soul/glm5.3/soul.md
```

### How to Update Generated Files

When a generated file needs to change:
1. Identify the script that generates it (see table above).
2. Edit the script.
3. Re-run the generator.
4. Verify the output.

Manual edits are overwritten on the next run and break replicability.

## Setup

Before running anything, install the package in editable mode:
```bash
pip install -e .
```

## Source Files (Hand-Editable)

These files are not generated and should be edited directly:
- `src/torvalds_skill/*.py` — pipeline source code
- `scripts/*.py` — standalone scripts
- `src/torvalds_skill/report/*.py` — review orchestration and comparison generation
- `data/interviews/*.md` — interview transcripts (source data)
- `README.md`, `docs/*.md` — documentation
- `report/README.md`, `soul/README.md` — artifact-folder guides (the only hand-editable files in generated-artifact folders)
- `todo.md` — task tracking
- `CHANGELOG.md` — changelog

## Running the Project

### Full Pipeline
To run the entire distillation pipeline:
```bash
python -m torvalds_skill run --sample 2000 --workers 10
```

To resume after a crash (checkpoints every 1000 emails):
```bash
python -m torvalds_skill extract --resume
```

### Verification Commands

Use these commands to verify the state of the project:

| Check | Command |
|-------|---------|
| Tests | `python -m pytest tests/ -q` |
| Lint | `ruff check src/ scripts/ tests/ && ruff format --check .` |
| Types | `mypy src/` |
| Secrets | `gitleaks detect --source .` |
| Skill quality | `python3 scripts/verify_skill.py linus-torvalds-skill/<variant>/skill.md` |
| Comparison regenerates | `python3 src/torvalds_skill/report/build_comparison.py` |
| Cross-matrix regenerates | `PYTHONPATH=src python3 scripts/render_cross.py --codebase` |
| Review pipeline syntax | `python3 -m py_compile src/torvalds_skill/report/run_review.py` |
| Full review run | `python3 src/torvalds_skill/report/run_review.py --force` |
| Pipeline data valid | `python -m torvalds_skill validate` |
| Synthetic exam judge check | `python3 src/torvalds_skill/report/synthetic_review.py --check-judge` (needs an API key; 48 judge calls) |

The cross-matrix regeneration stops with an error until `python3 scripts/run_eval.py` has produced `data/eval_results_codebase.jsonl`.
