"""Optional Codex CLI backend for the synthetic patch exam.

Only ``--backend codex`` imports this module, so the exam runs without the Codex CLI
installed. The CLI is always started from an argument array, never from a shell string.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

EXEC_ARGUMENTS = (
    "-a",
    "never",
    "exec",
    "--ephemeral",
    "--ignore-user-config",
    "--skip-git-repo-check",
    "--sandbox",
    "read-only",
    "--json",
)


def build_command(executable: str, model: str, reasoning_effort: str) -> list[str]:
    """Return the argument array for one non-interactive turn that reads the prompt on stdin."""
    command = [
        executable,
        *EXEC_ARGUMENTS,
        "-c",
        f'model_reasoning_effort="{reasoning_effort}"',
        "--model",
        model,
        "-",
    ]
    if Path(executable).suffix.lower() in {".cmd", ".bat"}:
        command = ["cmd.exe", "/d", "/c", *command]
    return command


def decode_turn(result: subprocess.CompletedProcess[bytes]) -> dict[str, Any]:
    """Turn the JSON event stream of one Codex turn into the answer part of a record."""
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
    ok = result.returncode == 0 and not tools and completed is not None and bool(answers)
    if ok:
        error = None
    else:
        # A failed turn must say why: the stream errors come first, then what was missing.
        parts = [str(item) for item in errors]
        if result.returncode != 0:
            parts.append(f"exit code {result.returncode}")
        if tools:
            parts.append(f"tool events: {', '.join(tools)}")
        if not answers:
            parts.append("no answer in the event stream")
        error = "; ".join(parts)
    return {
        "status": "ok" if ok else "failed",
        "answer": answers[-1] if answers else None,
        "error": error,
        "usage": completed.get("usage") if completed else None,
        "exit_code": result.returncode,
        "tool_events": tools,
        "errors": errors,
    }


def codex_version(executable: str) -> str | None:
    """Return the CLI version, or None when the executable cannot report it."""
    try:
        return subprocess.check_output([executable, "--version"], text=True, timeout=30).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def run_codex(
    executable: str, model: str, prompt: str, reasoning_effort: str, timeout: int
) -> dict[str, Any]:
    """Run one Codex turn and return the answer part of a record."""
    started = time.monotonic()
    record: dict[str, Any] = {
        "status": "failed",
        "answer": None,
        "error": None,
        "elapsed_seconds": 0.0,
        "usage": None,
        "codex": {
            "version": codex_version(executable),
            "reasoning_effort": reasoning_effort,
            "timeout_seconds": timeout,
        },
    }
    try:
        with tempfile.TemporaryDirectory(prefix="torvalds-review-") as cwd:
            completed = subprocess.run(
                build_command(executable, model, reasoning_effort),
                input=prompt.encode("utf-8"),
                capture_output=True,
                cwd=cwd,
                timeout=timeout,
                check=False,
            )
    except subprocess.TimeoutExpired:
        record["error"] = f"timeout after {timeout}s"
    except (OSError, ValueError, KeyError, TypeError) as error:
        record["error"] = f"{type(error).__name__}: {error}"
    else:
        turn = decode_turn(completed)
        for detail in ("exit_code", "tool_events", "errors"):
            record["codex"][detail] = turn.pop(detail)
        record.update(turn)
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return record
