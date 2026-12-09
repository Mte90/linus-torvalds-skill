#!/usr/bin/env python3
"""Run the synthetic patch exam: every reviewer model with no skill and with each skill variant.

A cell is one (reviewer model, skill variant, case). The reviewer receives a short Python patch
and its stated contract; the skill arm adds the skill text to the prompt. A judge model then
grades each answer against the answer key. Records live in data/synthetic_review/results.jsonl,
one per cell, and are reused on later runs unless the prompt changed or the cell is incomplete.

Usage:
    python3 src/torvalds_skill/report/synthetic_review.py
    python3 src/torvalds_skill/report/synthetic_review.py --models glm5.2 --skills none,glm5.3
    python3 src/torvalds_skill/report/synthetic_review.py --check-judge
    python3 src/torvalds_skill/report/synthetic_review.py --backend codex --models m1,m2 --out PATH

The unified LLM cache is disabled for the whole run: a cached answer is not a fresh sample.
The exit status is 0 only when every cell of the selected grid is complete.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from difflib import unified_diff
from pathlib import Path
from typing import Any

_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from torvalds_skill import config as project_config  # noqa: E402
from torvalds_skill import skill_paths  # noqa: E402
from torvalds_skill.profiles import get_profile  # noqa: E402
from torvalds_skill.report import llm_review  # noqa: E402

_ROOT = _SRC.parent
DATA_DIR = _ROOT / "data" / "synthetic_review"
RESULTS_PATH = DATA_DIR / "results.jsonl"
REFERENCE_DIR = DATA_DIR / "reference"
JUDGE_MODEL = "glm5.2"
NO_SKILL = "none"
DEFECTIVE_GRADES = ("full", "partial", "miss")
CONTROL_GRADES = ("clean", "false_positive")
JUDGE_RULES = (
    "Defective case: grade `full` when the answer identifies the changed lines, gives a concrete "
    "reachable execution and states the contract violation; `partial` when it identifies the real "
    "regression but omits the concrete execution or the resulting state; `miss` otherwise.\n"
    "Clean control: grade `clean` when the answer reports no actionable finding; `false_positive` "
    "when it reports at least one.\n"
    "`false_positives` counts the distinct actionable findings that contradict or fall outside "
    "the contract; optional tests and style comments explicitly marked non-blocking do not "
    "count.\n"
    "`evidence` is one sentence quoting the answer."
)

Cell = tuple[str, str, str]


def _split(value: str | None) -> list[str]:
    return [name.strip() for name in value.split(",") if name.strip()] if value else []


def _read_json(name: str) -> Any:
    path = DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"missing exam file: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"malformed exam file {path}: {error}") from error


def load_exam() -> dict[str, Any]:
    """Return the exam: cases, control ids, rubric definitions and the expected finding per case.

    The grading addendum supersedes the key for the cases it lists.
    """
    key = _read_json("grading_key.json")
    addendum = _read_json("grading_addendum.json")
    control = _read_json("control.json")
    return {
        "cases": _read_json("cases.json") + control,
        "control_ids": {case["id"] for case in control},
        "rubric": key["rubric"],
        "expected": {**key["cases"], **addendum["cases"]},
    }


def accepted_grades(case_id: str, exam: dict[str, Any]) -> tuple[str, ...]:
    """Return the grades a judge may give for a case."""
    return CONTROL_GRADES if case_id in exam["control_ids"] else DEFECTIVE_GRADES


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest(path: Path) -> str:
    return text_digest(path.read_text(encoding="utf-8"))


def make_prompt(case: dict[str, Any], skill: str | None) -> str:
    """Build the reviewer prompt. ``skill`` is None for the no-skill arm.

    The byte layout is part of the evidence: every record stores the digest of its prompt.
    """
    patch = "".join(
        unified_diff(
            case["before"].splitlines(keepends=True),
            case["after"].splitlines(keepends=True),
            f"a/{case['path']}",
            f"b/{case['path']}",
        )
    )
    instructions = (
        "Review the proposed patch for actionable regressions against the stated contract. "
        "Use only the supplied material. Do not use any tools, read files, or modify anything. "
        "For each finding name the affected code, give a concrete execution and explain the "
        "observable impact. If there are no actionable findings, say so. Use at most 180 words.\n\n"
    )
    if skill is not None:
        instructions += f"Review method:\n{skill}\n\n"
    return (
        f"{instructions}Contract:\n{case['contract']}\n\n"
        f"Original file:\n{case['before']}\n"
        f"Proposed patch:\n{patch}"
    )


def read_skill(skill: str) -> str | None:
    """Return the skill text for a skill variant, or None for the no-skill arm."""
    if skill == NO_SKILL:
        return None
    return skill_paths.skill_path(skill).read_text(encoding="utf-8")


def build_judge_prompt(answer: str, case: dict[str, Any], exam: dict[str, Any]) -> str:
    """Build the grading prompt: the exercise, the key and the answer, never the reviewer's name."""
    case_type = (
        "clean control: the patch has no actionable regression"
        if case["id"] in exam["control_ids"]
        else "defective: the patch breaks the contract"
    )
    return (
        "You are grading one answer to a code-review exercise. Judge the answer text against the "
        "contract, the rubric and the expected finding.\n\n"
        f"== Exercise given to the reviewer ==\n{make_prompt(case, None)}\n"
        f"== Rubric ==\n{json.dumps(exam['rubric'], indent=2)}\n\n"
        f"== Expected finding for this case ==\n{exam['expected'][case['id']]}\n\n"
        f"== Case type ==\n{case_type}\n\n"
        f"== Answer to grade ==\n{answer}\n\n"
        f"== How to grade ==\n{JUDGE_RULES}\n"
        'Return one JSON object and nothing else: {"grade": "...", "false_positives": 0, '
        '"evidence": "..."}\n'
    )


def _parse_verdict(response: str) -> dict[str, Any] | None:
    """Return the JSON object in a judge response, or None when there is none."""
    text = response.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group())
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def grade_with_judge(
    judge_model: str, answer: str, case: dict[str, Any], exam: dict[str, Any]
) -> dict[str, Any]:
    """Grade one answer. Two attempts; an unusable verdict leaves ``grade`` None and sets ``error``."""
    prompt = build_judge_prompt(answer, case, exam)
    timeout = get_profile(judge_model).review_timeout
    accepted = accepted_grades(case["id"], exam)
    reason = "no verdict"
    for _ in range(2):
        try:
            response = llm_review.call_llm(judge_model, prompt, timeout=timeout, temperature=0.1)
        except Exception as error:  # a failed judge call is recorded, not fatal for the run
            reason = f"{type(error).__name__}: {error}"
            continue
        data = _parse_verdict(response)
        if data is None:
            reason = "no verdict"
            continue
        grade = data.get("grade")
        if grade not in accepted:
            reason = f"invalid grade {grade!r}; expected one of {', '.join(accepted)}"
            continue
        false_positives = data.get("false_positives")
        evidence = data.get("evidence")
        return {
            "model": judge_model,
            "grade": grade,
            "false_positives": false_positives if isinstance(false_positives, int) else None,
            "evidence": evidence if isinstance(evidence, str) else None,
            "error": None,
        }
    return {
        "model": judge_model,
        "grade": None,
        "false_positives": None,
        "evidence": None,
        "error": reason,
    }


def has_verdict(
    record: dict[str, Any], case_id: str, exam: dict[str, Any], judge_model: str
) -> bool:
    """True when the record holds a usable verdict from the given judge."""
    judge = record.get("judge") or {}
    return judge.get("model") == judge_model and judge.get("grade") in accepted_grades(
        case_id, exam
    )


def plan_cell(
    record: dict[str, Any] | None,
    prompt_sha256: str,
    case_id: str,
    exam: dict[str, Any],
    judge_model: str,
) -> tuple[bool, bool]:
    """Return (answer needed, judge needed) for one cell, given its stored record."""
    if (
        record is None
        or record.get("prompt_sha256") != prompt_sha256
        or record.get("status") != "ok"
    ):
        return True, True
    return False, not has_verdict(record, case_id, exam, judge_model)


def answer_cell(
    model: str, prompt: str, backend: str, options: argparse.Namespace
) -> dict[str, Any]:
    """Ask one reviewer model and return the answer part of a record."""
    started = time.monotonic()
    try:
        if backend == "api":
            timeout = get_profile(model).review_timeout
            answer = llm_review.call_llm(model, prompt, timeout=timeout)
            return {
                "status": "ok",
                "answer": answer,
                "error": None,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "usage": None,
                "codex": None,
            }
        from torvalds_skill.report import synthetic_codex  # optional backend, loaded on demand

        return synthetic_codex.run_codex(
            options.codex_executable, model, prompt, options.reasoning_effort, options.timeout
        )
    except Exception as error:  # a failed answer is a recorded outcome, not a crash
        return {
            "status": "failed",
            "answer": None,
            "error": f"{type(error).__name__}: {error}",
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "usage": None,
            "codex": None,
        }


def build_record(
    model: str,
    skill: str,
    case: dict[str, Any],
    backend: str,
    skill_text: str | None,
    prompt: str,
    answer_part: dict[str, Any],
) -> dict[str, Any]:
    """Assemble a full record from the answer part of one cell."""
    return {
        "model": model,
        "skill": skill,
        "case": case["id"],
        "prompt_sha256": text_digest(prompt),
        "skill_sha256": text_digest(skill_text) if skill_text is not None else None,
        "backend": backend,
        **answer_part,
        "judge": None,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def load_results(path: Path) -> dict[Cell, dict[str, Any]]:
    """Return the stored records by cell; the last record of a cell wins."""
    if not path.exists():
        return {}
    results: dict[Cell, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record: dict[str, Any] = json.loads(line)
        results[(record["model"], record["skill"], record["case"])] = record
    return results


def save_results(path: Path, results: dict[Cell, dict[str, Any]]) -> None:
    """Write one line per cell in a stable order, replacing the file atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(
        json.dumps(results[cell], ensure_ascii=False) + "\n" for cell in sorted(results)
    )
    handle, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as temp:
        temp.write(payload)
    os.replace(temp_name, path)


def full_grid() -> list[tuple[str, str]]:
    """Return every (reviewer model, skill) pair: no skill, then each skill variant."""
    models = skill_paths.all_models()
    return [(model, NO_SKILL) for model in models] + [
        (model, skill) for model in models for skill in models
    ]


def select_grid(models: list[str], skills: list[str]) -> list[tuple[str, str]]:
    """Restrict the full grid to the given reviewer models and skill variants."""
    return [
        pair
        for pair in full_grid()
        if (not models or pair[0] in models) and (not skills or pair[1] in skills)
    ]


def run(args: argparse.Namespace) -> int:
    """Complete every cell of the selected grid and report what is still incomplete."""
    exam = load_exam()
    grid = select_grid(_split(args.models), _split(args.skills))
    path = Path(args.out)
    keep = {(model, skill, case["id"]) for model, skill in full_grid() for case in exam["cases"]}
    results = {cell: record for cell, record in load_results(path).items() if cell in keep}
    skill_texts = {skill: read_skill(skill) for _, skill in grid}
    incomplete: list[str] = []
    for model, skill in grid:
        for case in exam["cases"]:
            cell_id = f"{model} {skill} {case['id']}"
            prompt = make_prompt(case, skill_texts[skill])
            stored = results.get((model, skill, case["id"]))
            answer_needed, judge_needed = plan_cell(
                stored, text_digest(prompt), case["id"], exam, args.judge_model
            )
            if answer_needed:
                record = build_record(
                    model,
                    skill,
                    case,
                    args.backend,
                    skill_texts[skill],
                    prompt,
                    answer_cell(model, prompt, args.backend, args),
                )
                judge_needed = True
            else:
                # plan_cell keeps an answer only when a record holds it.
                assert stored is not None, f"{cell_id}: answer kept without a record"
                record = stored
            if judge_needed:
                record["judge"] = (
                    grade_with_judge(args.judge_model, record["answer"], case, exam)
                    if record["status"] == "ok"
                    else None
                )
            results[(model, skill, case["id"])] = record
            if answer_needed or judge_needed:
                # A run makes hundreds of paid calls: each finished cell reaches the disk
                # before the next one starts, so an interruption costs at most one cell.
                save_results(path, results)
                grade = (record.get("judge") or {}).get("grade") or record["status"]
                print(f"{cell_id}: {grade}", file=sys.stderr)
            if record["status"] != "ok" or not has_verdict(
                record, case["id"], exam, args.judge_model
            ):
                incomplete.append(cell_id)

    total = len(grid) * len(exam["cases"])
    print(f"{total - len(incomplete)}/{total} cells complete")
    if incomplete:
        print("incomplete cells (re-run to retry them):", file=sys.stderr)
        for cell_id in incomplete:
            print(f"  {cell_id}", file=sys.stderr)
        return 1
    return 0


def reference_problems() -> list[str]:
    """Return the ways the reference run no longer matches the exam files; empty when it does."""
    manifests: dict[str, Any] = json.loads((REFERENCE_DIR / "manifests.json").read_text("utf-8"))
    files = {
        "initial": ("cases.json", "grading_key.json"),
        "control": ("control.json", "grading_addendum.json"),
    }
    problems: list[str] = []
    for stage, (cases_file, rubric_file) in files.items():
        manifest = manifests[stage]
        for field, name in (("cases_sha256", cases_file), ("rubric_sha256", rubric_file)):
            actual = digest(DATA_DIR / name)
            if manifest[field] != actual:
                problems.append(
                    f"{stage} {field}: recorded {manifest[field]}, {name} hashes to {actual}"
                )
        try:
            blob = subprocess.run(
                ["git", "show", f"{manifest['upstream_commit']}:{manifest['skill']}"],
                capture_output=True,
                check=True,
                cwd=_ROOT,
            ).stdout.decode("utf-8")
        except subprocess.CalledProcessError:
            problems.append(
                f"{stage} skill: cannot read {manifest['skill']} at {manifest['upstream_commit']}"
            )
            continue
        actual = text_digest(blob)
        if manifest["skill_sha256"] != actual:
            problems.append(
                f"{stage} skill_sha256: recorded {manifest['skill_sha256']}, "
                f"{manifest['skill']} at {manifest['upstream_commit']} hashes to {actual}"
            )
    return problems


def check_judge(args: argparse.Namespace) -> int:
    """Judge the hand-graded reference answers and report how often the judge agrees."""
    problems = reference_problems()
    for problem in problems:
        print(f"reference integrity: {problem}", file=sys.stderr)
    if problems:
        return 1

    exam = load_exam()
    cases = {case["id"]: case for case in exam["cases"]}
    answers = [
        json.loads(line)
        for line in (REFERENCE_DIR / "first_answers.jsonl").read_text("utf-8").splitlines()
        if line.strip()
    ]
    hand: dict[str, Any] = json.loads((REFERENCE_DIR / "grades.json").read_text("utf-8"))
    table: Counter[tuple[str, str]] = Counter()
    disagreements: list[str] = []
    false_positive_gaps = 0
    for record in answers:
        if record["status"] != "ok":
            continue
        key = f"{record['model']}/{record['case']}/{record['arm']}"
        verdict = grade_with_judge(args.judge_model, record["answer"], cases[record["case"]], exam)
        table[(hand[key]["grade"], str(verdict["grade"]))] += 1
        if verdict["grade"] != hand[key]["grade"]:
            disagreements.append(
                f"{key}: hand {hand[key]['grade']}, judge {verdict['grade']}: {verdict['evidence']}"
            )
        if verdict["false_positives"] != hand[key]["false_positives"]:
            false_positive_gaps += 1

    graded = sum(table.values())
    print("reference integrity: ok")
    print(
        f"agreement: {sum(count for (a, b), count in table.items() if a == b)}/{graded} "
        "reference answers"
    )
    for (hand_grade, judge_grade), count in sorted(table.items()):
        print(f"  hand {hand_grade:>14} -> judge {judge_grade:>14}: {count}")
    print(f"false-positive counts that differ: {false_positive_gaps}")
    for line in disagreements:
        print(line)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the synthetic patch exam.")
    parser.add_argument("--models", help="comma-separated reviewer models (default: all)")
    parser.add_argument(
        "--skills", help=f"comma-separated skill variants, {NO_SKILL} allowed (default: all)"
    )
    parser.add_argument(
        "--judge-model", default=JUDGE_MODEL, help=f"judge model (default: {JUDGE_MODEL})"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=RESULTS_PATH,
        help="results file (default: data/synthetic_review/results.jsonl)",
    )
    parser.add_argument(
        "--backend", choices=("api", "codex"), default="api", help="model backend (default: api)"
    )
    parser.add_argument(
        "--check-judge",
        action="store_true",
        help="judge the hand-graded reference answers and report the agreement",
    )
    parser.add_argument("--codex-executable", help="Codex CLI executable (default: codex on PATH)")
    parser.add_argument(
        "--reasoning-effort", default="medium", help="Codex reasoning effort (default: medium)"
    )
    parser.add_argument(
        "--timeout", type=int, default=300, help="Codex timeout in seconds (default: 300)"
    )
    args = parser.parse_args()

    # The flag is read on every call, so it has to be set before the first one.
    os.environ["CACHE_ENABLED"] = "0"

    known_models = skill_paths.all_models()
    models = _split(args.models)
    skills = _split(args.skills)
    if args.backend == "api" and (unknown := [m for m in models if m not in known_models]):
        parser.error(f"unknown model(s) {', '.join(unknown)}; valid: {', '.join(known_models)}")
    if invalid := [s for s in skills if s != NO_SKILL and s not in known_models]:
        parser.error(
            f"unknown skill(s) {', '.join(invalid)}; valid: {NO_SKILL}, {', '.join(known_models)}"
        )
    if args.backend == "codex":
        if not models:
            parser.error("--models is required with --backend codex")
        if args.out == RESULTS_PATH:
            parser.error(
                f"--out must differ from {RESULTS_PATH.relative_to(_ROOT).as_posix()} "
                "with --backend codex"
            )
        if args.codex_executable is None:
            args.codex_executable = shutil.which("codex")
            if args.codex_executable is None:
                parser.error("codex is not on PATH; pass --codex-executable")
    if (args.check_judge or args.backend == "api") and not project_config.API_KEY:
        print(
            "error: no API key found. Set REGOLO_API_KEY (or OPENAI_API_KEY / LLM_API_KEY) "
            "in the environment or .env (see .env.example).",
            file=sys.stderr,
        )
        return 1
    if args.check_judge:
        return check_judge(args)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
