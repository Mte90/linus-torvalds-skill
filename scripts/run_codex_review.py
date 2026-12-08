"""Run paired Codex reviews on fixed, offline Python patches."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from difflib import unified_diff
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "experiments" / "codex-review"
SKILL = Path("linus-torvalds-skill/gpt-oss/skill.md")
BASE = "4ba48002221863494d0a50bd87a50c1835f51f9b"
SKILL_SHA256 = "4b4c8daf002a1478443befd329f0186cfb77612785ee2b82c9b8a328300c3c3c"
MODELS = (
    "gpt-6.2-sol",
    "gpt-6.2-astra",
    "gpt-6.1-sol",
    "gpt-6.1-terra",
    "gpt-6-astra",
    "gpt-6-luna",
)
ARMS = ("baseline", "skill")
EFFORT = "medium"
TIMEOUT = 300


def digest(path):
    return text_digest(path.read_text(encoding="utf-8"))


def text_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_prompt(case, skill):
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


def collect(executable, path, model, arm, case, skill):
    prompt = make_prompt(case, skill if arm == "skill" else None)
    record = {
        "model": model,
        "arm": arm,
        "case": case["id"],
        "prompt_sha256": text_digest(prompt),
    }
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="torvalds-review-") as cwd:
        command = [
            executable,
            "-a",
            "never",
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--json",
            "-c",
            f'model_reasoning_effort="{EFFORT}"',
            "--model",
            model,
            "-",
        ]
        if Path(executable).suffix.lower() in {".cmd", ".bat"}:
            command = ["cmd.exe", "/d", "/c", *command]
        try:
            result = subprocess.run(
                command,
                input=prompt.encode("utf-8"),
                capture_output=True,
                cwd=cwd,
                timeout=TIMEOUT,
                check=False,
            )
            record.update(decode_turn(result))
        except subprocess.TimeoutExpired:
            record["status"] = "timeout"
        except (OSError, ValueError, KeyError, TypeError) as error:
            record.update(status="failed", errors=[type(error).__name__])
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{model} {case['id']} {arm} {record['status']}", flush=True)


def decode_turn(result):
    events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith(b"{")]
    items = [event["item"] for event in events if event["type"] == "item.completed"]
    tools = [item["type"] for item in items if item["type"] not in {"reasoning", "agent_message"}]
    completed = next(
        (event for event in reversed(events) if event["type"] == "turn.completed"), None
    )
    answers = [item["text"] for item in items if item["type"] == "agent_message"]
    errors = [
        event.get("error", event.get("message"))
        for event in events
        if event["type"] in {"error", "turn.failed"}
    ]
    return {
        "status": "ok"
        if result.returncode == 0 and not tools and completed and answers
        else "failed",
        "exit_code": result.returncode,
        "usage": completed.get("usage") if completed else None,
        "tool_events": tools,
        "errors": errors,
        "answer": answers[-1] if answers else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the manifest and cell records")
    parser.add_argument("--workers", type=int, choices=range(1, 4), default=3)
    parser.add_argument("--codex-executable", default=shutil.which("codex"))
    parser.add_argument("--cases", type=Path, default=ASSETS / "cases.json")
    parser.add_argument("--grading-key", type=Path, default=ASSETS / "grading-key.json")
    args = parser.parse_args()
    executable = args.codex_executable
    if executable is None:
        parser.error("codex is not on PATH")
    cases_file = args.cases
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    skill = (ROOT / SKILL).read_text(encoding="utf-8")
    if text_digest(skill) != SKILL_SHA256:
        parser.error(f"The benchmark requires {SKILL} as it was at {BASE}")
    args.output.mkdir()
    manifest = {
        "upstream_commit": BASE,
        "codex_version": subprocess.check_output([executable, "--version"], text=True).strip(),
        "skill": str(SKILL.as_posix()),
        "skill_sha256": SKILL_SHA256,
        "hash_encoding": "UTF-8 with LF newlines",
        "cases_sha256": digest(cases_file),
        "rubric_sha256": digest(args.grading_key),
        "models": MODELS,
        "arms": ARMS,
        "reasoning_effort": EFFORT,
        "timeout_seconds": TIMEOUT,
        "planned_repeats": 1,
        "max_concurrency": args.workers,
        "requested_max_words": 180,
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = [
            pool.submit(
                collect,
                executable,
                args.output / f"{model}-{case['id']}-{arm}.json",
                model,
                arm,
                case,
                skill,
            )
            for model in MODELS
            for case in cases
            for arm in ARMS
        ]
        for job in pending:
            job.result()


if __name__ == "__main__":
    main()
