"""Tests for the synthetic patch exam runner. Everything runs offline: call_llm is replaced."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from torvalds_skill.report import synthetic_codex
from torvalds_skill.report import synthetic_review as sr

ROOT = Path(__file__).resolve().parent.parent
MODEL = "gpt-oss-120b"
ANSWER = "No actionable findings."
MISS = '{"grade": "miss", "false_positives": 0, "evidence": "The answer reports nothing."}'
CLEAN = '{"grade": "clean", "false_positives": 0, "evidence": "The answer reports nothing."}'
RECORD_KEYS = [
    "model",
    "skill",
    "case",
    "prompt_sha256",
    "skill_sha256",
    "backend",
    "status",
    "answer",
    "error",
    "elapsed_seconds",
    "usage",
    "codex",
    "judge",
    "timestamp",
]


@pytest.fixture
def exam() -> dict[str, Any]:
    return sr.load_exam()


@pytest.fixture
def key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sr.project_config, "API_KEY", "test-key")


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> tuple[list[dict[str, Any]], list[Any]]:
    """Replace call_llm with a recorder that answers from a queue of texts or exceptions."""
    calls: list[dict[str, Any]] = []
    replies: list[Any] = []

    def call(
        model: str,
        prompt: str,
        timeout: int = 600,
        temperature: float = 0.3,
        max_tokens: int | None = None,
    ) -> str:
        calls.append(
            {
                "model": model,
                "prompt": prompt,
                "timeout": timeout,
                "temperature": temperature,
                "cache": os.environ.get("CACHE_ENABLED"),
            }
        )
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(sr.llm_review, "call_llm", call)
    return calls, replies


def run_main(monkeypatch: pytest.MonkeyPatch, *argv: str) -> int:
    monkeypatch.setattr(sys, "argv", ["synthetic_review.py", *argv])
    # main() disables the cache; setenv makes pytest restore the previous value afterwards.
    monkeypatch.setenv("CACHE_ENABLED", "1")
    return sr.main()


def queue_cells(replies: list[Any], verdicts: tuple[str, ...] = (MISS, MISS, MISS, CLEAN)) -> None:
    """Queue one answer and one verdict per exam case, in exam order."""
    for verdict in verdicts:
        replies.extend([ANSWER, verdict])


def reference_records() -> list[dict[str, Any]]:
    lines = (sr.REFERENCE_DIR / "first_answers.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_prompt_builder_reproduces_every_reference_prompt(exam: dict[str, Any]) -> None:
    manifests = json.loads((sr.REFERENCE_DIR / "manifests.json").read_text(encoding="utf-8"))
    commit = manifests["initial"]["upstream_commit"]
    skill = subprocess.run(
        ["git", "show", f"{commit}:linus-torvalds-skill/gpt-oss/skill.md"],
        capture_output=True,
        check=True,
        cwd=ROOT,
        text=True,
    ).stdout
    cases = {case["id"]: case for case in exam["cases"]}
    records = reference_records()
    assert len(records) == 48
    for record in records:
        prompt = sr.make_prompt(cases[record["case"]], skill if record["arm"] == "skill" else None)
        assert sr.text_digest(prompt) == record["prompt_sha256"], (
            f"{record['model']} {record['case']} {record['arm']}"
        )


def test_no_skill_prompt_carries_no_skill_text(exam: dict[str, Any]) -> None:
    case = exam["cases"][0]
    baseline = sr.make_prompt(case, None)
    with_skill = sr.make_prompt(case, "REVIEW METHOD TEXT")
    instructions, _, material = baseline.partition("Contract:")
    assert "Review method:" not in baseline
    assert with_skill == f"{instructions}Review method:\nREVIEW METHOD TEXT\n\nContract:{material}"


def test_exam_loads_the_addendum_over_the_key(exam: dict[str, Any]) -> None:
    key = json.loads((sr.DATA_DIR / "grading_key.json").read_text(encoding="utf-8"))
    assert exam["control_ids"] == {"Q64"}
    assert exam["rubric"] == key["rubric"]
    assert exam["expected"]["R17"] == key["cases"]["R17"]
    assert exam["expected"]["Q63"].startswith("Calling page([None], sys.maxsize)")
    assert exam["expected"]["Q64"].startswith("limit is capped at 1000")
    assert [case["id"] for case in exam["cases"]] == ["R17", "P42", "Q63", "Q64"]


def test_missing_exam_file_names_the_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sr, "DATA_DIR", tmp_path)
    with pytest.raises(FileNotFoundError, match="missing exam file: .*grading_key.json"):
        sr.load_exam()


def test_grid_covers_every_model_with_no_skill_and_every_skill() -> None:
    models = sr.skill_paths.all_models()
    full = sr.select_grid([], [])
    assert len(full) == len(models) * (len(models) + 1)
    assert sr.select_grid([], ["none"]) == [(model, "none") for model in models]
    assert sr.select_grid(["mistral-small-4-119b"], ["deepseek-v4.1-flash"]) == [
        ("mistral-small-4-119b", "deepseek-v4.1-flash")
    ]


def test_plan_cell(exam: dict[str, Any]) -> None:
    judge = sr.JUDGE_MODEL

    def stored(status: str = "ok", verdict: dict[str, str] | None = None) -> dict[str, Any]:
        return {
            "prompt_sha256": "abc",
            "status": status,
            "judge": verdict if verdict is not None else {"model": judge, "grade": "full"},
        }

    assert sr.plan_cell(None, "abc", "R17", exam, judge) == (True, True)
    assert sr.plan_cell({"prompt_sha256": "old", "status": "ok"}, "abc", "R17", exam, judge) == (
        True,
        True,
    )
    assert sr.plan_cell(stored(status="failed"), "abc", "R17", exam, judge) == (True, True)
    assert sr.plan_cell(stored(verdict={}), "abc", "R17", exam, judge) == (False, True)
    assert sr.plan_cell(
        stored(verdict={"model": judge, "grade": "clean"}), "abc", "R17", exam, judge
    ) == (False, True)
    # When the stored verdict is from a different judge, re-grade
    other_judge = "mistral-small-4-119b"  # Use mistral as "other"
    assert sr.plan_cell(
        stored(verdict={"model": other_judge, "grade": "full"}), "abc", "R17", exam, judge
    ) == (False, True)
    assert sr.plan_cell(stored(), "abc", "R17", exam, judge) == (False, False)


def test_run_writes_one_complete_record_per_cell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"

    code = run_main(monkeypatch, "--models", MODEL, "--skills", "none", "--out", str(out))

    assert code == 0
    assert len(calls) == 8
    assert {call["cache"] for call in calls} == {"0"}
    judge_calls = calls[1::2]
    assert {call["model"] for call in judge_calls} == {"glm5.3"}
    assert {call["temperature"] for call in judge_calls} == {0.1}
    assert all(MODEL not in call["prompt"] for call in judge_calls)
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4
    results = sr.load_results(out)
    assert list(results) == sorted(results)
    for case_id, record in results.items():
        assert record["model"] == MODEL and record["skill"] == "none"
        assert case_id == (MODEL, "none", case_id[2])
        assert list(record) == RECORD_KEYS
        assert record["status"] == "ok" and record["answer"] == ANSWER
        assert record["backend"] == "api" and record["skill_sha256"] is None
        case = next(c for c in sr.load_exam()["cases"] if c["id"] == case_id[2])
        assert record["prompt_sha256"] == sr.text_digest(sr.make_prompt(case, None))
    assert results[MODEL, "none", "Q64"]["judge"]["grade"] == "clean"
    assert results[MODEL, "none", "R17"]["judge"]["grade"] == "miss"


def test_each_finished_cell_is_saved_before_the_next_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    replies.extend([ANSWER, MISS, KeyboardInterrupt()])
    out = tmp_path / "results.jsonl"

    with pytest.raises(KeyboardInterrupt):
        run_main(monkeypatch, "--models", MODEL, "--skills", "none", "--out", str(out))

    assert list(sr.load_results(out)) == [(MODEL, "none", "R17")]


def test_rerun_reuses_complete_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"
    argv = ("--models", MODEL, "--skills", "none", "--out", str(out))
    assert run_main(monkeypatch, *argv) == 0

    assert run_main(monkeypatch, *argv) == 0
    assert len(calls) == 8


def test_cells_graded_by_another_judge_are_graded_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"
    argv = ("--models", MODEL, "--skills", "none", "--out", str(out))
    assert run_main(monkeypatch, *argv) == 0
    replies.extend([MISS, MISS, MISS, CLEAN])

    # Run with a different judge (the old default) to trigger re-grading
    assert run_main(monkeypatch, *argv, "--judge-model", "mistral-small-4-119b") == 0

    assert [call["model"] for call in calls[8:]] == ["mistral-small-4-119b"] * 4
    assert {record["judge"]["model"] for record in sr.load_results(out).values()} == {
        "mistral-small-4-119b"
    }


def test_stale_prompt_is_reanswered_and_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"
    argv = ("--models", MODEL, "--skills", "none", "--out", str(out))
    assert run_main(monkeypatch, *argv) == 0
    stored = sr.load_results(out)
    stored[MODEL, "none", "R17"]["prompt_sha256"] = "stale"
    sr.save_results(out, stored)
    replies.extend([ANSWER, MISS])

    assert run_main(monkeypatch, *argv) == 0

    assert len(calls) == 10
    assert len(out.read_text(encoding="utf-8").splitlines()) == 4
    assert sr.load_results(out)[MODEL, "none", "R17"]["prompt_sha256"] != "stale"


def test_failed_answer_is_not_judged_and_is_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    replies.append(RuntimeError("reasoning_only_response"))
    queue_cells(replies, (MISS, MISS, CLEAN))
    out = tmp_path / "results.jsonl"
    argv = ("--models", MODEL, "--skills", "none", "--out", str(out))

    assert run_main(monkeypatch, *argv) == 1

    assert len(calls) == 7
    failed = sr.load_results(out)[MODEL, "none", "R17"]
    assert failed["status"] == "failed" and failed["judge"] is None
    assert failed["error"] == "RuntimeError: reasoning_only_response"

    replies.extend([ANSWER, MISS])
    assert run_main(monkeypatch, *argv) == 0
    assert sr.load_results(out)[MODEL, "none", "R17"]["status"] == "ok"


def test_missing_verdict_is_rejudged_without_a_new_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"
    argv = ("--models", MODEL, "--skills", "none", "--out", str(out))
    assert run_main(monkeypatch, *argv) == 0
    stored = sr.load_results(out)
    stored[MODEL, "none", "P42"]["judge"] = None
    sr.save_results(out, stored)
    replies.append(MISS)

    assert run_main(monkeypatch, *argv) == 0

    assert [call["model"] for call in calls[8:]] == ["glm5.3"]
    assert sr.load_results(out)[MODEL, "none", "P42"]["judge"]["grade"] == "miss"


def test_grade_of_the_wrong_case_type_stays_unjudged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    replies.extend([ANSWER, CLEAN, CLEAN])
    queue_cells(replies, (MISS, MISS, CLEAN))
    out = tmp_path / "results.jsonl"

    assert run_main(monkeypatch, "--models", MODEL, "--skills", "none", "--out", str(out)) == 1

    assert len(calls) == 9
    judge = sr.load_results(out)[MODEL, "none", "R17"]["judge"]
    assert judge["grade"] is None
    assert "invalid grade 'clean'" in judge["error"]


def test_fenced_verdict_is_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    _, replies = fake_llm
    queue_cells(replies)
    replies[1] = f"```json\n{MISS}\n```"
    out = tmp_path / "results.jsonl"

    assert run_main(monkeypatch, "--models", MODEL, "--skills", "none", "--out", str(out)) == 0
    assert sr.load_results(out)[MODEL, "none", "R17"]["judge"]["grade"] == "miss"


def test_skill_arm_records_the_skill_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"

    assert run_main(monkeypatch, "--models", MODEL, "--skills", MODEL, "--out", str(out)) == 0

    skill_text = sr.read_skill(MODEL)
    assert skill_text is not None and skill_text in calls[0]["prompt"]
    record = sr.load_results(out)[MODEL, MODEL, "R17"]
    assert record["skill_sha256"] == sr.text_digest(skill_text)
    assert record["skill"] == MODEL


def test_records_outside_the_grid_are_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    _, replies = fake_llm
    queue_cells(replies)
    out = tmp_path / "results.jsonl"
    ghost = dict.fromkeys(RECORD_KEYS)
    ghost.update(model="ghost-model", skill="none", case="R17")
    out.write_text(json.dumps(ghost) + "\n", encoding="utf-8")

    assert run_main(monkeypatch, "--models", MODEL, "--skills", "none", "--out", str(out)) == 0
    assert "ghost-model" not in out.read_text(encoding="utf-8")


def test_missing_key_stops_before_any_call(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_llm: tuple[list, list],
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls, _ = fake_llm
    monkeypatch.setattr(sr.project_config, "API_KEY", None)
    out = tmp_path / "results.jsonl"

    assert run_main(monkeypatch, "--models", MODEL, "--skills", "none", "--out", str(out)) == 1

    assert calls == [] and not out.exists()
    assert "REGOLO_API_KEY" in capsys.readouterr().err


def test_unknown_names_are_rejected(
    monkeypatch: pytest.MonkeyPatch, key: None, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        run_main(monkeypatch, "--models", "no-such-model")
    assert exc.value.code == 2
    assert "unknown model(s) no-such-model" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc:
        run_main(monkeypatch, "--skills", "no-such-skill")
    assert exc.value.code == 2
    assert "unknown skill(s) no-such-skill" in capsys.readouterr().err


def test_reference_run_matches_the_exam_files() -> None:
    assert sr.reference_problems() == []


def test_tampered_exam_file_breaks_reference_integrity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("cases.json", "control.json", "grading_key.json", "grading_addendum.json"):
        (tmp_path / name).write_bytes((sr.DATA_DIR / name).read_bytes())
    monkeypatch.setattr(sr, "DATA_DIR", tmp_path)
    (tmp_path / "cases.json").write_text("[]", encoding="utf-8")

    problems = sr.reference_problems()

    assert len(problems) == 1 and "initial cases_sha256" in problems[0]


def test_check_judge_reports_the_agreement(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    key: None,
    fake_llm: tuple[list, list],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, replies = fake_llm
    reference = tmp_path / "reference"
    reference.mkdir()
    answers = [
        {"model": "m1", "case": "R17", "arm": "baseline", "answer": "first", "status": "ok"},
        {"model": "m1", "case": "Q64", "arm": "skill", "answer": "second", "status": "ok"},
        {"model": "m1", "case": "P42", "arm": "baseline", "answer": None, "status": "failed"},
    ]
    (reference / "first_answers.jsonl").write_text(
        "".join(json.dumps(record) + "\n" for record in answers), encoding="utf-8"
    )
    (reference / "grades.json").write_text(
        json.dumps(
            {
                "m1/R17/baseline": {"grade": "full", "false_positives": 0},
                "m1/Q64/skill": {"grade": "clean", "false_positives": 0},
                "m1/P42/baseline": {"grade": "unavailable", "false_positives": 0},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sr, "REFERENCE_DIR", reference)
    monkeypatch.setattr(sr, "reference_problems", lambda: [])
    replies.extend(
        [
            '{"grade": "full", "false_positives": 0, "evidence": "names the deduction"}',
            '{"grade": "false_positive", "false_positives": 1, "evidence": "invents a bug"}',
        ]
    )

    assert run_main(monkeypatch, "--check-judge") == 0

    output = capsys.readouterr().out
    assert "reference integrity: ok" in output
    assert "agreement: 1/2" in output
    assert f"hand {'full':>14} -> judge {'full':>14}: 1" in output
    assert "false-positive counts that differ: 1" in output
    assert "m1/Q64/skill: hand clean, judge false_positive: invents a bug" in output


def test_check_judge_fails_on_broken_reference_integrity(
    monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, _ = fake_llm
    monkeypatch.setattr(sr, "reference_problems", lambda: ["initial cases_sha256: mismatch"])

    assert run_main(monkeypatch, "--check-judge") == 1
    assert calls == []


@pytest.mark.skipif(sys.platform == "win32", reason="the fake CLI relies on a shebang")
def test_codex_backend_answers_are_judged_like_api_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: None, fake_llm: tuple[list, list]
) -> None:
    calls, replies = fake_llm
    # The fake CLI answers, so only the four judge replies go through call_llm.
    replies.extend([MISS, MISS, MISS, CLEAN])
    fake_cli = write_fake_codex(tmp_path)
    out = tmp_path / "codex.jsonl"

    argv = (
        "--backend",
        "codex",
        "--models",
        MODEL,
        "--skills",
        "none",
        "--codex-executable",
        str(fake_cli),
        "--out",
        str(out),
    )
    assert run_main(monkeypatch, *argv) == 0

    assert [call["model"] for call in calls] == ["glm5.3"] * 4
    record = sr.load_results(out)[MODEL, "none", "R17"]
    assert record["backend"] == "codex" and record["answer"] == ANSWER
    assert record["codex"] == {
        "version": "fake-codex 1.0",
        "reasoning_effort": "medium",
        "timeout_seconds": 300,
        "exit_code": 0,
        "tool_events": [],
        "errors": [],
    }
    assert record["judge"]["grade"] == "miss"


@pytest.mark.skipif(sys.platform == "win32", reason="the fake CLI relies on a shebang")
def test_run_codex_reports_a_missing_executable(tmp_path: Path) -> None:
    record = synthetic_codex.run_codex(str(tmp_path / "absent"), "m1", "prompt", "medium", 10)

    assert record["status"] == "failed" and record["answer"] is None
    assert record["error"].startswith("FileNotFoundError:")
    assert record["codex"]["version"] is None


def test_decode_turn_outcomes() -> None:
    def completed(*lines: str, returncode: int = 0) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(
            args=[], returncode=returncode, stdout="".join(f"{line}\n" for line in lines).encode()
        )

    message = '{"type":"item.completed","item":{"type":"agent_message","text":"No findings."}}'
    usage = '{"type":"turn.completed","usage":{"input_tokens":7}}'
    ok = synthetic_codex.decode_turn(completed(message, usage))
    assert ok["status"] == "ok" and ok["answer"] == "No findings." and ok["error"] is None
    assert ok["usage"] == {"input_tokens": 7}

    tool = synthetic_codex.decode_turn(
        completed(message, usage, '{"type":"item.completed","item":{"type":"command_execution"}}')
    )
    assert tool["status"] == "failed" and "tool events: command_execution" in tool["error"]

    failed = synthetic_codex.decode_turn(completed(usage, '{"type":"turn.failed","error":"boom"}'))
    assert failed["status"] == "failed" and "boom" in failed["error"]

    empty = synthetic_codex.decode_turn(completed())
    assert empty["status"] == "failed" and empty["error"] == "no answer in the event stream"

    crashed = synthetic_codex.decode_turn(completed(message, returncode=3))
    assert crashed["status"] == "failed" and "exit code 3" in crashed["error"]


def test_codex_backend_requires_models_and_a_separate_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The real results file may exist in the checkout; the guard is about the default path.
    default_out = tmp_path / "data" / "synthetic_review" / "results.jsonl"
    monkeypatch.setattr(sr, "_ROOT", tmp_path)
    monkeypatch.setattr(sr, "RESULTS_PATH", default_out)
    monkeypatch.setenv("CACHE_ENABLED", "1")  # restored by pytest; main() turns the cache off
    monkeypatch.setattr(sys, "argv", ["synthetic_review.py", "--backend", "codex"])
    with pytest.raises(SystemExit) as exc:
        sr.main()
    assert exc.value.code == 2
    assert "--models is required" in capsys.readouterr().err

    monkeypatch.setattr(
        sys, "argv", ["synthetic_review.py", "--backend", "codex", "--models", "m1"]
    )
    with pytest.raises(SystemExit) as exc:
        sr.main()
    assert exc.value.code == 2
    assert "--out must differ" in capsys.readouterr().err
    assert not default_out.exists()


def test_results_file_is_not_ignored_by_git() -> None:
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "data/synthetic_review/results.jsonl"], cwd=ROOT
    )
    assert ignored.returncode == 1


def write_fake_codex(directory: Path) -> Path:
    """Write a stand-in for the Codex CLI that echoes one fixed turn."""
    script = directory / "fake-codex"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        'if "--version" in sys.argv:\n'
        '    print("fake-codex 1.0")\n'
        "    sys.exit(0)\n"
        "sys.stdin.read()\n"
        'print(json.dumps({"type": "item.completed", '
        '"item": {"type": "agent_message", "text": "No actionable findings."}}))\n'
        'print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 7}}))\n',
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script
