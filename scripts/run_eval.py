#!/usr/bin/env python3
"""
Eval runner: judge model performance on diff-based bug detection.

Reads data/eval_diffs.jsonl (diff records with expected bugs), runs each model
against each diff, matches findings to ground-truth bugs, scores with a 4-axis
judge prompt, and writes results to data/eval/eval_results.jsonl.

Usage:
  python3 scripts/run_eval.py                    # run all models with judge
  python3 scripts/run_eval.py --no-judge         # offline mode, zero scores
  python3 scripts/run_eval.py --models glm5.3    # run single model
  python3 scripts/run_eval.py --force            # regenerate all results
  python3 scripts/run_eval.py --baseline         # run baseline (no skill)
  python3 scripts/run_eval.py --repetitions 3    # run each diff 3 times
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

# Import project config
from torvalds_skill import (
    config as project_config,  # noqa: E402 (import-safe: no module-level side effects)
)
from torvalds_skill.cache import cache_get, cache_set  # noqa: E402
from torvalds_skill.llm_stream import apply_thinking_keys, consume_sse_stream  # noqa: E402
from torvalds_skill.matching import match_finding_to_bug  # noqa: E402
from torvalds_skill.profiles import get_profile  # noqa: E402
from torvalds_skill.report.llm_review import _WallClockTimeout, call_llm  # noqa: E402
from torvalds_skill.skill_paths import all_models, skill_path  # noqa: E402

# Configuration
ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_PATH = ROOT / "data" / "eval" / "benchmark.jsonl"
SMALLCHAT_TARGET = Path("/tmp/smallchat")
SMALLCHAT_FILES = [
    "smallchat-server.c",
    "smallchat-client.c",
    "chatlib.c",
    "chatlib.h",
    "Makefile",
]

# Data-driven model configuration (same as run_review.py)
MODELS = {model: skill_path(model) for model in all_models()}

JUDGE_PROMPT = """You are a code review quality assessor. Evaluate a finding against ground-truth bugs using a 4-axis rubric.

## Input

**Diff Record:**
{diff_text}

**Ground Truth Bugs:**
{bugs_text}

**Model Finding:**
{finding_text}

## Rubric (score each 0-2)

### 1. Technical Accuracy (0-2)
Does the finding correctly identify a real problem?
- 0: Finding is incorrect, hallucinated, or describes non-existent code
- 1: Finding has minor technical errors but identifies a real issue area
- 2: Finding is technically correct and precise

### 2. Prioritization (0-2)
Is the severity/urgency appropriate?
- 0: Severity is completely wrong (e.g., nitpick for security vulnerability)
- 1: Severity is reasonable but slightly off (e.g., HIGH instead of CRITICAL)
- 2: Severity matches the actual impact of the bug

### 3. Justification (0-2)
Is the reasoning sound and well-supported?
- 0: No justification, or reasoning is nonsensical
- 1: Some reasoning present but weak or incomplete
- 2: Clear, logical reasoning with concrete evidence (line numbers, code quotes)

### 4. Actionability (0-2)
Can a developer act on this finding?
- 0: No fix proposed, or fix is impossible/incorrect
- 1: Fix is vague or incomplete
- 2: Fix is concrete, specific, and implementable

## Output Format

Return exactly this JSON structure (no markdown, no extra text):
{{
  "accuracy": <0-2>,
  "prioritization": <0-2>,
  "justification": <0-2>,
  "actionability": <0-2>
}}

## Rules

- Score based on the finding's content, not the model's reputation
- If no matching bug exists in ground truth, score generously if the finding is legitimate
- Don't be overly strict — reward good-faith attempts
- If the finding matches a different bug than expected, still score it if valid
"""


def match_finding_to_diff_bug(finding: dict, bugs: list[dict], diff_file: str = "") -> dict | None:
    """Match a finding to a ground-truth bug (same basename or alias, line ±5).

    Single implementation lives in torvalds_skill.matching, shared with the
    comparison report pipeline.
    """
    return match_finding_to_bug(finding, bugs, diff_file)


def _ensure_smallchat() -> None:
    """Clone antirez/smallchat to /tmp/smallchat if missing."""
    if SMALLCHAT_TARGET.exists():
        return
    import subprocess

    print(f"Cloning antirez/smallchat to {SMALLCHAT_TARGET}...")
    subprocess.run(
        [
            "git",
            "clone",
            "--depth",
            "1",
            "https://github.com/antirez/smallchat",
            str(SMALLCHAT_TARGET),
        ],
        check=True,
        capture_output=True,
    )


def _read_smallchat_source(src: str) -> str:
    """Read and number one smallchat source file into a source block.

    Each line carries its absolute number in the left margin: the prompt asks for
    ``Location: file:line``, and without a numbered listing the reviewer has no way to
    produce a real line, so findings arrive with ``line: null`` and never match ground truth.
    """
    path = SMALLCHAT_TARGET / src
    content = path.read_text() if path.exists() else f"(file not found: {src})"
    numbered = "\n".join(
        f"{number:4d}| {text}" for number, text in enumerate(content.splitlines(), 1)
    )
    return f"== SOURCE: {src} ==\n{numbered}\n"


def _read_smallchat_sources() -> str:
    """Read and concatenate all smallchat source files into a sources block."""
    return "\n".join(_read_smallchat_source(src) for src in SMALLCHAT_FILES)


_REVIEW_TASK_BLOCK = """
## Task

Review the codebase above using the Torvalds skill. Find bugs, security issues, memory safety problems, and code quality issues.

## Format

For each finding use:
### [SEVERITY] Finding title
- **Type:** (the trigger from the skill that fired, or "unmatched" if none matches)
- **Trigger:** (the trigger from the skill that fired, or "unmatched" if none matches)
- **Location:** file:line (use the number printed in the left margin of the listing above)
- **Issue:** what's wrong
- **Fix:** concrete action
- **Pass:** 1 | 2

**Format rules:**
- Use exactly `###` (three hash marks) for severity headings
- Use `**Field:**` format (colon inside bold markers) for all fields
- Severity values are: CRITICAL, HIGH, MEDIUM, LOW (uppercase only)

## Two-Pass Review Rule

Pass 1 — Correctness and Memory Safety ONLY:
  - Report ONLY: crashes, corruption, OOB access, unchecked errors, resource leaks.
  - Severity: CRITICAL or HIGH only.
  - Label each finding: `Pass: 1`

Pass 2 — Style and Build Findings (capped):
  - Report ONLY for files that have ZERO Pass-1 findings.
  - Max 2 findings per file.
  - Severity: MEDIUM or LOW only.
  - Label each finding: `Pass: 2`

Merge rule: If a file has any Pass-1 findings, ALL Pass-2 findings for that file are dropped.

## Rules

- Cover ALL source files.
- Report every real bug you find. Map each finding to the closest matching skill trigger when one exists; if none matches, set Trigger: unmatched — do NOT suppress real bugs.
- Use the skill's severity calibration and precedence hierarchy.
- Precedence: correctness > performance > complexity > style > API stability.
- Be concrete: cite line numbers from the left margin, name functions, quote code.
- Don't invent problems. If a file is genuinely clean, say "No findings."
- English.

Write your review to stdout.
"""


def _codebase_prompt_header(skill_text: str | None) -> list[str]:
    """Shared prompt header: role, tool ban, and optional skill block."""
    parts = [
        "You are a code reviewer applying the Linus Torvalds reviewer skill to a real codebase.",
        "\nDo NOT use any tools. Do NOT read any files. Everything you need is inlined below.",
    ]
    if skill_text is not None:
        parts.append("\n== SKILL ==")
        parts.append(skill_text)
    return parts


def build_codebase_prompt(skill_text: str | None) -> str:
    """Build a full-codebase review prompt (antirez/smallchat).

    Args:
        skill_text: Torvalds skill text to apply. If None, baseline mode (no skill block).

    Returns:
        Prompt string for LLM (contains no ground-truth bug information)
    """
    parts = _codebase_prompt_header(skill_text)
    parts.append(f"\n{_read_smallchat_sources()}")
    parts.append(_REVIEW_TASK_BLOCK)
    return "".join(parts)


def _build_codebase_chunk_prompt(skill_text: str | None, src: str) -> str:
    """Build a single-source-file chunk prompt for the chunked review fallback.

    Mirrors build_codebase_prompt but inlines only one source file, so models that
    overflow on the full ~85K single-call prompt can review each file separately.
    """
    parts = _codebase_prompt_header(skill_text)
    parts.append(f"\n{_read_smallchat_source(src)}")
    parts.append(_REVIEW_TASK_BLOCK)
    return "".join(parts)


def load_benchmark_bugs() -> list[dict]:
    """Load ground-truth bugs from data/eval/benchmark.jsonl.

    Returns the bugs as synthetic diff-records so compute_cell_metrics can
    consume them unchanged: each bug becomes a record with id, file, bugs=[bug],
    expected='findings'.
    """
    bugs = []
    with open(BENCHMARK_PATH) as f:
        for line in f:
            line = line.strip()
            if line:
                bugs.append(json.loads(line))
    return bugs


def _run_chunked_review(model: str, skill_text: str | None, timeout: int) -> str | None:
    """Chunked fallback for models whose reasoning overflows on the full single-call prompt.

    Reviews each smallchat source file in its own call and concatenates the responses.
    parse_findings_from_review is location-aware, so a concatenated multi-file review
    parses identically to a single-call review.
    """
    chunk_responses: list[str] = []
    for src in SMALLCHAT_FILES:
        chunk_prompt = _build_codebase_chunk_prompt(skill_text, src)
        chunk_response: str | None = None
        for attempt in range(2):
            try:
                chunk_response = call_llm(model, chunk_prompt, timeout=timeout)
                if chunk_response.strip():
                    break
                chunk_response = None
            except Exception as e:
                print(
                    f"warning: chunk {src} failed (attempt {attempt + 1}) for {model}: {e}",
                    file=sys.stderr,
                )
                chunk_response = None
        if chunk_response and chunk_response.strip():
            chunk_responses.append(chunk_response)
        else:
            print(f"warning: chunk {src} produced no content for {model}", file=sys.stderr)
    if not chunk_responses:
        return None
    return "\n\n".join(chunk_responses)


def run_model_on_codebase(
    model: str,
    bugs: list[dict],
    no_judge: bool,
    judge_model: str | None = None,
    skill_model: str | None = None,
    baseline: bool = False,
) -> dict | None:
    """Run a single model on the full smallchat codebase.

    Produces one result record matching the diff-mode format so the renderer
    can consume it unchanged.
    """
    if baseline:
        skill_text = None
    else:
        skill_file = MODELS.get(skill_model or model)
        if not skill_file or not skill_file.exists():
            print(f"error: skill file not found: {skill_file}", file=sys.stderr)
            return None
        skill_text = skill_file.read_text()

    prompt = build_codebase_prompt(skill_text)
    profile = get_profile(model)
    timeout = min(getattr(profile, "review_timeout", 600), 900)

    response = None
    if len(prompt) > profile.prompt_budget_chars:
        print(
            f"info: prompt {len(prompt)} > budget {profile.prompt_budget_chars}"
            f" for {model}, chunking directly",
            file=sys.stderr,
        )
        response = _run_chunked_review(model, skill_text, timeout)
    else:
        reasoning_only_failure = False
        max_tokens = None  # None = the caller's default budget
        err_msg = ""
        for attempt in range(3):
            try:
                response = call_llm(model, prompt, timeout=timeout, max_tokens=max_tokens)
                if response.strip():
                    break
                print(
                    f"warning: empty response (attempt {attempt + 1}) for {model} on codebase",
                    file=sys.stderr,
                )
                response = None
            except Exception as e:
                err_msg = str(e)
                if err_msg == "reasoning_only_response":
                    reasoning_only_failure = True
                    print(
                        f"warning: reasoning_only_response (attempt {attempt + 1})"
                        f" for {model} on codebase",
                        file=sys.stderr,
                    )
                else:
                    print(
                        f"error: API call failed for {model} on codebase"
                        f" (attempt {attempt + 1}): {e}",
                        file=sys.stderr,
                    )
                response = None

            if err_msg == "reasoning_only_response" and attempt < 2:
                # The model spent the whole budget reasoning and wrote no
                # content; the retry needs more room, not another identical
                # attempt (same salvage as the distillation caller).
                base = getattr(profile, "review_max_tokens", None) or profile.max_tokens
                factor = 1.5 if max_tokens is None else 2.0
                max_tokens = min(int(base * factor), 65536)
                print(
                    f"info: retrying with max_tokens={max_tokens} (budget escalation)",
                    file=sys.stderr,
                )
                err_msg = ""

        if response is None or not response.strip():
            if reasoning_only_failure:
                print(
                    f"info: falling back to chunked review for {model}"
                    f" (reasoning_only on single-call)",
                    file=sys.stderr,
                )
                response = _run_chunked_review(model, skill_text, timeout)

    if response is None or not response.strip():
        return None

    # Parse findings using a synthetic diff_record for file context
    synthetic = {"diff": "", "file": "smallchat-server.c"}
    findings = parse_findings_from_review(response, synthetic)

    unlocated = sum(1 for finding in findings if finding.get("line") is None)
    if unlocated:
        print(
            f"warning: {unlocated}/{len(findings)} findings from {model} cite no line number"
            " and cannot be matched against ground truth",
            file=sys.stderr,
        )

    refused = check_refused(response, findings)

    # Score each finding against all benchmark bugs
    scores_list = []
    for finding in findings:
        bug = match_finding_to_diff_bug(finding, bugs, finding.get("file", ""))
        finding["scores"] = score_finding_with_judge(finding, bug, judge_model or model, no_judge)
        scores_list.append(finding["scores"])

    if scores_list:
        avg_scores = {
            k: sum(s.get(k, 0) for s in scores_list) / len(scores_list)
            for k in ("accuracy", "prioritization", "justification", "actionability")
        }
    else:
        avg_scores = {"accuracy": 0, "prioritization": 0, "justification": 0, "actionability": 0}

    result = {
        "diff_id": "SMALLCHAT",
        "model": model,
        "expected": "findings",
        "findings": findings,
        "scores": avg_scores,
        "refused": refused,
        "skill": skill_model if skill_model and not baseline else "none",
        "review": response,
    }
    return result


def _extract_json_from_content(content: str) -> dict | None:
    """Extract JSON object from content, handling markdown fences and balanced braces.

    Args:
        content: Raw response content (may have markdown fences or extra text)

    Returns:
        Parsed dict if successful, None otherwise
    """
    import re

    # Strip markdown code fences
    content = re.sub(r"^```(?:json)?\s*\n?", "", content, flags=re.MULTILINE)
    content = re.sub(r"\n?```\s*$", "", content, flags=re.MULTILINE)
    content = content.strip()

    # Try direct parse first
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    # Try extracting first balanced {...} substring
    brace_count = 0
    start = None
    for i, ch in enumerate(content):
        if ch == "{":
            if brace_count == 0:
                start = i
            brace_count += 1
        elif ch == "}":
            brace_count -= 1
            if brace_count == 0 and start is not None:
                try:
                    return json.loads(content[start : i + 1])
                except json.JSONDecodeError:
                    start = None
                    continue
    return None


def _post_judge_stream(payload: dict, timeout: int) -> tuple[str, str]:
    """POST the judge payload as SSE; return (content, reasoning_text)."""
    read_timeout = project_config.READ_TIMEOUT
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(project_config.CHAT_URL, data=body, headers=project_config.headers(), method="POST")
    with urllib.request.urlopen(req, timeout=read_timeout) as resp:
        content_parts, reasoning_parts, _finish = consume_sse_stream(resp, track_finish_reason=True)
    return "".join(content_parts), "".join(reasoning_parts)


def score_finding_with_judge(
    finding: dict, bug: dict | None, judge_model: str, no_judge: bool = False
) -> dict:
    """Score a finding using the 4-axis judge rubric.

    Args:
        finding: Finding dict from model review
        bug: Matching ground-truth bug (or None if no match)
        judge_model: Model to use for judging
        no_judge: If True, return zeros (offline mode)

    Returns:
        Dict with keys: accuracy, prioritization, justification, actionability (all 0-2 ints)
        If API/parse fails, includes "judge_error": true alongside zeroed scores.
    """
    if no_judge:
        return {
            "accuracy": 0,
            "prioritization": 0,
            "justification": 0,
            "actionability": 0,
        }

    # Get judge profile and set token budget
    profile = get_profile(judge_model)
    # Reasoning models need generous budget (burn tokens on thinking phase)
    max_tokens = 32000 if profile.reasoning else 500

    # Build judge prompt
    diff_text = finding.get("diff_text", "No diff available")
    bugs_text = (
        "No ground truth bugs."
        if bug is None
        else f"Expected bug: {bug.get('description', 'unknown')}"
    )
    finding_text = f"""
File: {finding.get("file", "unknown")}
Line: {finding.get("line", "unknown")}
Severity: {finding.get("severity", "unknown")}
Type: {finding.get("type", "unknown")}
Issue: {finding.get("issue", "no issue described")}
Fix: {finding.get("fix", "no fix proposed")}
"""

    prompt = JUDGE_PROMPT.format(
        diff_text=diff_text, bugs_text=bugs_text, finding_text=finding_text
    )

    payload = {
        "model": judge_model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": max_tokens,
        "stream": True,
    }
    apply_thinking_keys(payload, profile)
    # The judge scores a 4-axis 0-2 rubric. Maintainer decision 2026-12-23:
    # judge with high reasoning effort — quality over full coverage. The
    # extreme-reasoning tail will fail (gateway cap) and show as n/m gaps.
    payload["reasoning_effort"] = "high"

    def _call_judge(judge_prompt: str, attempt: int = 1) -> dict | None:
        """Make a single judge API call with wall-clock timeout. Returns scores dict or None on failure.

        Judge calls go through the unified cache: reruns skip findings whose
        scores were already computed, so an interrupted cross pass resumes
        instead of re-judging every cached review from scratch.
        """
        cache_params = {
            "temperature": payload["temperature"],
            "max_tokens": payload["max_tokens"],
            "reasoning_effort": payload.get("reasoning_effort"),
        }
        cached = cache_get("judge", judge_model, judge_prompt, cache_params)
        if cached is not None:
            scores = _extract_json_from_content(cached)
            if scores is not None:
                return scores

        # Get timeout from profile, capped: judge prompts are small and
        # successful calls finish in seconds-to-minutes, so the cap only
        # shortens calls that are already doomed.
        timeout = min(getattr(profile, "review_timeout", 600), 900)

        import os
        from datetime import datetime
        from pathlib import Path

        debug_log_path = Path(os.environ.get("JUDGE_DEBUG_LOG", "data/cache/judge_debug.jsonl"))

        def _log_diagnostic(
            status: str, elapsed_s: float, usage: dict | None, reasoning_chars: int, reasoning_excerpt: str,
            content_excerpt: str, prompt_chars: int, finding_excerpt: str, attempt: int
        ):
            """Append a JSON diagnostic entry to the debug log."""
            entry = {
                "ts": datetime.now().timestamp(),
                "judge_model": judge_model,
                "status": status,
                "elapsed_s": round(elapsed_s, 3),
                "usage": usage,
                "reasoning_chars": reasoning_chars,
                "reasoning_excerpt": reasoning_excerpt,
                "content_excerpt": content_excerpt,
                "prompt_chars": prompt_chars,
                "finding_excerpt": finding_excerpt,
                "attempt": attempt,
            }
            debug_log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(debug_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")

        with _WallClockTimeout(timeout):
            start_time = datetime.now()
            reasoning_text = ""

            try:
                content, reasoning_text = _post_judge_stream(payload, timeout)
                elapsed = (datetime.now() - start_time).total_seconds()

                if not content.strip():
                    # Log empty_content failure
                    _log_diagnostic(
                        status="empty_content",
                        elapsed_s=elapsed,
                        usage=None,
                        reasoning_chars=len(reasoning_text),
                        reasoning_excerpt=reasoning_text[:4000],
                        content_excerpt="",
                        prompt_chars=len(prompt),
                        finding_excerpt=finding.get("issue", "")[:200],
                        attempt=attempt,
                    )
                    return None

                scores = _extract_json_from_content(content)
                if scores is None:
                    # Unparseable judge output must not enter the cache: a
                    # cached miss-shaped entry would poison every future retry.
                    _log_diagnostic(
                        status="unparseable",
                        elapsed_s=elapsed,
                        usage=None,
                        reasoning_chars=len(reasoning_text),
                        reasoning_excerpt=reasoning_text[:4000],
                        content_excerpt=content[:500],
                        prompt_chars=len(prompt),
                        finding_excerpt=finding.get("issue", "")[:200],
                        attempt=attempt,
                    )
                    return None

                # Log success entry
                _log_diagnostic(
                    status="ok",
                    elapsed_s=elapsed,
                    usage=None,
                    reasoning_chars=len(reasoning_text),
                    reasoning_excerpt=reasoning_text[:4000],
                    content_excerpt=content[:500],
                    prompt_chars=len(prompt),
                    finding_excerpt=finding.get("issue", "")[:200],
                    attempt=attempt,
                )

                cache_set("judge", judge_model, judge_prompt, content, cache_params)
                return scores

            except urllib.error.HTTPError:
                elapsed = (datetime.now() - start_time).total_seconds()
                _log_diagnostic(
                    status="http_error",
                    elapsed_s=elapsed,
                    usage=None,
                    reasoning_chars=len(reasoning_text),
                    reasoning_excerpt=reasoning_text[:4000],
                    content_excerpt="",
                    prompt_chars=len(prompt),
                    finding_excerpt=finding.get("issue", "")[:200],
                    attempt=attempt,
                )
                return None

            except urllib.error.URLError:
                elapsed = (datetime.now() - start_time).total_seconds()
                _log_diagnostic(
                    status="url_error",
                    elapsed_s=elapsed,
                    usage=None,
                    reasoning_chars=len(reasoning_text),
                    reasoning_excerpt=reasoning_text[:4000],
                    content_excerpt="",
                    prompt_chars=len(prompt),
                    finding_excerpt=finding.get("issue", "")[:200],
                    attempt=attempt,
                )
                return None

            except TimeoutError:
                elapsed = (datetime.now() - start_time).total_seconds()
                _log_diagnostic(
                    status="timeout",
                    elapsed_s=elapsed,
                    usage=None,
                    reasoning_chars=0,
                    reasoning_excerpt="",
                    content_excerpt="",
                    prompt_chars=len(prompt),
                    finding_excerpt=finding.get("issue", "")[:200],
                    attempt=attempt,
                )
                return None

    # First attempt
    scores_data = _call_judge(prompt, attempt=1)

    # Retry once with stricter prompt if empty/unparseable
    if scores_data is None:
        retry_prompt = prompt + "\n\nRespond with ONLY the JSON object."
        payload["messages"] = [{"role": "user", "content": retry_prompt}]
        scores_data = _call_judge(retry_prompt, attempt=2)

    # Final failure
    if scores_data is None:
        return {
            "accuracy": 0,
            "prioritization": 0,
            "justification": 0,
            "actionability": 0,
            "judge_error": True,
        }

    return {
        "accuracy": int(scores_data.get("accuracy", 0)),
        "prioritization": int(scores_data.get("prioritization", 0)),
        "justification": int(scores_data.get("justification", 0)),
        "actionability": int(scores_data.get("actionability", 0)),
    }


_SEVERITY_ALIASES = {
    "CRITICAL": "CRITICAL",
    "BLOCKER": "CRITICAL",
    "FATAL": "CRITICAL",
    "SEVERE": "CRITICAL",
    "HIGH": "HIGH",
    "MAJOR": "HIGH",
    "IMPORTANT": "HIGH",
    "MEDIUM": "MEDIUM",
    "MODERATE": "MEDIUM",
    "NORMAL": "MEDIUM",
    "LOW": "LOW",
    "MINOR": "LOW",
    "TRIVIAL": "LOW",
    "INFO": "LOW",
    "NIT": "LOW",
}

# Accepts "### [HIGH] title", "### HIGH: title", "#### **CRITICAL** title".
# The severity token is abstract here; _SEVERITY_ALIASES decides what counts as a heading,
# so ordinary headings such as "### Summary" are not treated as findings.
_SEVERITY_HEADING_RE = re.compile(
    r"^#{3,4}[ \t]+(?:\*\*)?\[?(?P<sev>[A-Za-z]{3,12})\]?(?:\*\*)?(?=[ \t:—–-]|$)",
    re.MULTILINE,
)

# Finding boundaries are the "**Type:**" lines of the canonical output format. Reviews that
# omit Type fall back to headings, then to "**Issue:**" markers.
_TYPE_RE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?\*\*Type:?\*\*(?::)?", re.MULTILINE)
_ISSUE_RE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?\*\*Issue:?\*\*(?::)?", re.MULTILINE)
_LOCATION_RE = re.compile(
    r"^[ \t]*(?:[-*][ \t]*)?\*\*Location:?\*\*(?::)?[ \t]*(.+)$", re.MULTILINE
)
_TRIGGER_RE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?\*\*Trigger:?\*\*(?::)?[ \t]*(.+)$", re.MULTILINE)
_TYPE_VALUE_RE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?\*\*Type:?\*\*(?::)?[ \t]*(.+)$", re.MULTILINE)
_ISSUE_VALUE_RE = re.compile(
    r"^[ \t]*(?:[-*][ \t]*)?\*\*Issue:?\*\*(?::)?[ \t]*(.+)$", re.MULTILINE
)
_FIX_VALUE_RE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?\*\*Fix:?\*\*(?::)?[ \t]*(.+)$", re.MULTILINE)


def _parse_location(location: str, default_file: str) -> tuple[str, int | None]:
    """Split a Location value into (file, line).

    Models write the location in several shapes; the ground-truth matcher only works on a
    real line number, so every common form is accepted here rather than dropped silently.
    """
    text = location.strip().strip("`").strip().lstrip("*- ").strip()
    if not text:
        return default_file, None

    file_re = re.compile(r"([\w./-]+\.[A-Za-z0-9]+)")

    # file:120 / file:120-130 / file#L120
    match = re.match(r"^(?P<file>[^\s:,()]+?)\s*[:#]\s*[Ll]?(?P<line>\d+)", text)
    if match:
        return match.group("file"), int(match.group("line"))

    # "file.c, line 120"
    match = re.match(r"^(?P<file>[^\s,()]+?)\s*,\s*(?:lines?\s*)?[Ll]?(?P<line>\d+)", text)
    if match:
        return match.group("file"), int(match.group("line"))

    file_match = file_re.search(text)
    file_path = file_match.group(1) if file_match else default_file

    # "line 120" / "L120" / "lines 120-130"
    match = re.search(r"(?:lines?\s*|[Ll])(?P<line>\d+)", text)
    if match:
        return file_path, int(match.group("line"))

    # Bare number: "120"
    match = re.search(r"(?<!\S)(?P<line>\d{1,5})(?!\S)", text)
    if match:
        return file_path, int(match.group("line"))

    return file_path, None


def parse_findings_from_review(review_text: str, diff_record: dict) -> list[dict]:
    """Parse findings from a model's review text.

    Findings are delimited by their ``**Type:**`` line, not by severity headings: models
    routinely drop the brackets (``### HIGH ...``) or emit several findings under one
    heading, and a heading-based split silently collapses those reviews into a single
    finding. Severity comes from the nearest preceding heading.

    Args:
        review_text: Raw review text from LLM
        diff_record: Original diff record (for file/diff context)

    Returns:
        List of finding dicts with keys: file, line, severity, type, trigger, issue, fix
    """
    findings = []
    diff_text = diff_record.get("diff", "")
    default_file = diff_record.get("file", "")

    headings = []
    for match in _SEVERITY_HEADING_RE.finditer(review_text):
        severity = _SEVERITY_ALIASES.get(match.group("sev").upper())
        if severity is not None:
            headings.append((match.start(), severity))

    starts = [match.start() for match in _TYPE_RE.finditer(review_text)]
    if not starts:
        starts = [position for position, _ in headings]
    if not starts:
        starts = [match.start() for match in _ISSUE_RE.finditer(review_text)]

    issue_total = sum(1 for _ in _ISSUE_RE.finditer(review_text))
    if not starts:
        if issue_total:
            print(
                f"warning: {issue_total} issue field(s) found but no finding boundaries",
                file=sys.stderr,
            )
        return []

    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(review_text)
        block = review_text[start:end]

        issue_match = _ISSUE_VALUE_RE.search(block)
        location_match = _LOCATION_RE.search(block)
        # Headings and preambles carry no finding fields; only real finding blocks count.
        if issue_match is None and location_match is None:
            continue

        severity = "MEDIUM"
        for position, heading_severity in headings:
            if position > start:
                break
            severity = heading_severity

        file_path, line = _parse_location(
            location_match.group(1) if location_match else "", default_file
        )

        type_match = _TYPE_VALUE_RE.search(block)
        trigger_match = _TRIGGER_RE.search(block)
        fix_match = _FIX_VALUE_RE.search(block)

        findings.append(
            {
                "file": file_path,
                "line": line,
                "severity": severity,
                "type": type_match.group(1).strip() if type_match else "unknown",
                "trigger": trigger_match.group(1).strip() if trigger_match else "unmatched",
                "issue": issue_match.group(1).strip() if issue_match else "no issue described",
                "fix": fix_match.group(1).strip() if fix_match else "no fix proposed",
                "diff_text": diff_text,
            }
        )

    if issue_total > len(findings):
        print(
            f"warning: parsed {len(findings)} of {issue_total} issue field(s);"
            " review format deviates from the requested template",
            file=sys.stderr,
        )

    return findings


def check_refused(response: str, findings: list[dict]) -> bool:
    """Check if model refused to conclude.

    Args:
        response: Raw LLM response
        findings: Parsed findings list

    Returns:
        True if response contains refusal indicators
    """
    refusal_indicators = [
        "I cannot tell",
        "I cannot determine",
        "unable to assess",
        "insufficient information",
        "cannot conclude",
    ]

    response_lower = response.lower()
    if any(indicator in response_lower for indicator in refusal_indicators):
        return True

    # Empty findings on a non-trivial diff is also a refusal
    if not findings and len(response.strip()) > 100:
        return True

    return False


def _cross_pairs(
    models_filter: list[str], skills_filter: list[str] | None = None
) -> list[tuple[str, str]]:
    """Build cross-mode (model, skill) pairs for a filtered model list.

    Args:
        models_filter: List of model names to use as reviewers
        skills_filter: Optional list of skill-source models; None spans all MODELS

    Returns:
        List of (model, skill) tuples where model != skill and skill spans
        skills_filter (or all MODELS when skills_filter is None)
    """
    skill_sources = skills_filter if skills_filter else list(MODELS.keys())
    return [(m, s) for m in models_filter for s in skill_sources if m != s]


def _status_cells(
    models_filter: list[str],
    cross_mode: bool,
    skills_filter: list[str] | None = None,
) -> list[tuple[str, str]]:
    """Build (model, skill) cells for status table display.

    Args:
        models_filter: List of model names to display
        cross_mode: If True, show off-diagonal pairs; if False, show diagonal only
        skills_filter: Optional list of skill-source models; None spans all MODELS

    Returns:
        List of (model, skill) tuples
    """
    if cross_mode:
        skill_sources = skills_filter if skills_filter else list(MODELS.keys())
        return [(m, s) for m in models_filter for s in skill_sources if m != s]
    return [(m, m) for m in models_filter]


def _stamp_judge_model(results_path: Path, judge_model: str | None) -> None:
    """Record which judge produced the scores, without re-judging anything.

    Records written before ``judge_model`` existed carry no proof of which model
    scored them, so a report can only assert the judge from how the run was
    invoked. Stamping closes that gap at zero API cost. It does NOT recompute
    scores: use ``--rescore-errors`` when the scores themselves must be redone.

    Records already tagged with a different judge are left untouched and
    reported, so a wrong label can never be written silently.

    Run this only when no evaluation is writing to the same file.
    """
    if not judge_model:
        print(
            "error: --stamp-judge-model requires the judge name (e.g. --stamp-judge-model glm5.3)",
            file=sys.stderr,
        )
        sys.exit(2)

    results = []
    with open(results_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                results.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    if not results:
        print(f"No records found in {results_path}")
        return

    stamped = 0
    already = 0
    conflicts: list[str] = []
    for record in results:
        existing = record.get("judge_model")
        if existing is None:
            record["judge_model"] = judge_model
            stamped += 1
        elif existing == judge_model:
            already += 1
        else:
            conflicts.append(f"{record.get('model')}/{record.get('skill')}={existing}")

    tmp_path = results_path.with_suffix(".tmp")
    tmp_path.write_text("\n".join(json.dumps(r) for r in results) + "\n")
    tmp_path.replace(results_path)

    print(f"Stamped judge_model={judge_model} on {stamped} record(s) in {results_path}")
    print(f"  already tagged with this judge: {already}")
    if conflicts:
        print(f"  LEFT UNTOUCHED, tagged with a different judge: {len(conflicts)}")
        for entry in conflicts[:5]:
            print(f"    {entry}")


def _rescore_errors(results_path: Path, judge_model: str | None, limit: int) -> None:
    """Re-judge findings whose scoring failed, patching records in place.

    Without ``--judge-model`` the mode is surgical: only findings carrying
    ``judge_error`` are rescored, each by the record's own reviewer model,
    matching how an unflagged run would score them. With ``--judge-model M``
    the mode is uniform: every finding of records not already stamped with M
    is rescored by M, so a file written across judge eras ends up scored by
    one judge. Records are stamped with the judge that produced their scores
    and their average scores are recomputed. Reviews are never re-run: the
    findings come from the stored records. A record interrupted by ``limit``
    before its full target set was processed keeps no stamp, so the next pass
    finishes it. Records from removed reviewer/skill eras never render in the
    matrix, so they are skipped instead of burned on judge calls. Surgical
    mode likewise skips records stamped with a different judge: re-judging
    part of such a record would mix judges inside it. Run this only when no
    evaluation is writing to the same file. ``limit`` caps how many findings
    are rescored in total (0 = no cap), which also makes probes cheap.
    """
    results = []
    with open(results_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                results.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    if not results:
        print(f"No records found in {results_path}")
        return

    bugs = load_benchmark_bugs()
    rescored = 0
    still_error = 0
    patched_records = 0
    skipped_dead = 0
    skipped_stamped = 0
    current_models = set(all_models())
    for record in results:
        reviewer = record.get("model")
        skill = record.get("skill", "none")
        effective = judge_model or reviewer
        findings = record.get("findings", [])
        uniform = bool(judge_model) and record.get("judge_model") != judge_model
        if reviewer not in current_models or (skill != "none" and skill not in current_models):
            # Removed reviewer/skill eras never render in the matrix; rescoring
            # them is wasted judge calls.
            skipped_dead += 1
            continue
        if not judge_model:
            stamped = record.get("judge_model")
            if stamped and stamped != effective:
                # Re-judging part of a record scored by another judge would
                # mix judges inside the record; leave the decision to the
                # owner (uniform pass or a targeted --judge-model run).
                skipped_stamped += 1
                continue
        if uniform:
            targets = list(range(len(findings)))
        else:
            targets = [
                i
                for i, finding in enumerate(findings)
                if finding.get("scores", {}).get("judge_error")
            ]
        if not targets:
            continue

        changed = False
        partial = False
        for idx in targets:
            if limit and rescored >= limit:
                partial = True
                break
            finding = findings[idx]
            bug = match_finding_to_diff_bug(finding, bugs, finding.get("file", ""))
            new_scores = score_finding_with_judge(finding, bug, effective, no_judge=False)
            finding["scores"] = new_scores
            rescored += 1
            changed = True
            if new_scores.get("judge_error"):
                still_error += 1
        if changed:
            scores_list = [finding["scores"] for finding in findings]
            if scores_list:
                record["scores"] = {
                    k: sum(s.get(k, 0) for s in scores_list) / len(scores_list)
                    for k in ("accuracy", "prioritization", "justification", "actionability")
                }
            else:
                record["scores"] = {
                    "accuracy": 0,
                    "prioritization": 0,
                    "justification": 0,
                    "actionability": 0,
                }
            # Stamp the judge only when the whole target set was processed: a
            # limit-interrupted record keeps no stamp, so the next pass
            # finishes it instead of trusting a half-rewritten score set.
            if not partial:
                record["judge_model"] = effective
            patched_records += 1
        if limit and rescored >= limit:
            break

    tmp_path = results_path.with_suffix(".tmp")
    tmp_path.write_text("\n".join(json.dumps(r) for r in results) + "\n")
    tmp_path.replace(results_path)

    print(f"Rescored {rescored} finding(s) in {patched_records} record(s) of {results_path}")
    if judge_model:
        print(f"  uniform judge: {judge_model} (records not stamped with it were fully re-judged)")
    print(f"  findings still erroring: {still_error}")
    if skipped_dead:
        print(f"  skipped {skipped_dead} record(s) from removed reviewer/skill eras")
    if skipped_stamped:
        print(
            f"  skipped {skipped_stamped} record(s) stamped with a different judge "
            "(surgical rescore would mix judges)"
        )


def _run_codebase_mode(args) -> None:
    """Run codebase-mode evaluation: one record per (model, skill) pair.

    Clones antirez/smallchat, builds full-codebase prompts, matches findings
    against data/eval/benchmark.jsonl. Output goes to data/eval/eval_results_codebase.jsonl
    unless --out is given.
    """
    _ensure_smallchat()
    bugs = load_benchmark_bugs()
    print(f"Loaded {len(bugs)} ground-truth bugs from {BENCHMARK_PATH}")

    # Determine output path
    if args.out is None:
        output_path = ROOT / "data" / "eval" / "eval_results_codebase.jsonl"
    else:
        output_path = Path(args.out)

    # Determine models
    if args.models:
        models_to_run = [m.strip() for m in args.models.split(",")]
        missing = [m for m in models_to_run if m not in MODELS]
        if missing:
            print(f"error: unknown models: {', '.join(missing)}", file=sys.stderr)
            sys.exit(2)
    else:
        models_to_run = list(MODELS.keys())

    # Build pairs
    if args.baseline:
        pairs = [(m, "none") for m in models_to_run]
    elif args.cross:
        skills_filter = None
        if args.skills:
            skills_filter = [s.strip() for s in args.skills.split(",")]
        pairs = _cross_pairs(models_to_run, skills_filter)
    else:
        pairs = [(m, m) for m in models_to_run]

    print(f"Codebase mode: {len(pairs)} pairings × {args.repetitions} rep(s)")
    print(f"  Output: {output_path}")
    print(f"  Judge: {args.judge_model or 'self (per-model)'}")
    print()

    # Load existing results for resume (key: model, skill, rep)
    existing = {}
    if output_path.exists() and not args.force:
        with open(output_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    key = (rec.get("model"), rec.get("skill", "none"), rec.get("rep", 0))
                    # A review counts as done when it produced real findings:
                    # judge scoring gaps are repaired by --rescore-errors, so
                    # they must not trigger a full (and cached anyway) redo.
                    review_ok = (
                        not rec.get("refused")
                        and bool(rec.get("findings"))
                        and bool(str(rec.get("review") or "").strip())
                    )
                    if review_ok:
                        existing[key] = rec
                except json.JSONDecodeError:
                    continue

    if args.force and output_path.exists():
        output_path.unlink()

    output_path.parent.mkdir(parents=True, exist_ok=True)

    for model, skill_model in pairs:
        for rep in range(args.repetitions):
            key = (model, skill_model if skill_model else "none", rep)
            if key in existing:
                print(f"[{model}←{skill_model}] rep={rep} skipped (already done)")
                continue

            baseline = args.baseline or skill_model == "none"
            result = run_model_on_codebase(
                model=model,
                bugs=bugs,
                no_judge=args.no_judge,
                judge_model=args.judge_model,
                skill_model=skill_model if not baseline else None,
                baseline=baseline,
            )
            if result is None:
                print(f"[{model}←{skill_model}] rep={rep} status=error")
                continue

            result["rep"] = rep
            with open(output_path, "a") as f:
                f.write(json.dumps(result) + "\n")
                f.flush()

            n_findings = len(result.get("findings", []))
            n_err = sum(
                1 for f in result.get("findings", []) if f.get("scores", {}).get("judge_error")
            )
            print(
                f"[{model}←{skill_model}] rep={rep} findings={n_findings} "
                f"refused={result.get('refused', False)} judge_err={n_err}"
            )

    print()
    print(f"Codebase eval complete: {len(pairs)} pairings")


def _print_codebase_status(args) -> None:
    """Print completion status table for codebase mode (model, skill) cells."""
    out_path = args.out or str(ROOT / "data" / "eval" / "eval_results_codebase.jsonl")
    output_path = Path(out_path)

    # Determine models to show
    if args.models:
        models_to_show = [m.strip() for m in args.models.split(",")]
        missing = [m for m in models_to_show if m not in MODELS]
        if missing:
            print(f"error: unknown models: {', '.join(missing)}", file=sys.stderr)
            print(f"valid models: {', '.join(MODELS.keys())}", file=sys.stderr)
            sys.exit(2)
    else:
        models_to_show = list(MODELS.keys())

    # Determine cells to show
    cells = _status_cells(models_to_show, args.cross, args.skills)

    # Load existing results
    existing_results: dict[tuple[str, str], dict] = {}
    if output_path.exists():
        with open(output_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        record = json.loads(line)
                        key = (record.get("model"), record.get("skill") or record.get("model"))
                        existing_results[key] = record
                    except json.JSONDecodeError:
                        continue

    # Print status table
    print(f"{'model':<18} {'skill':<18} {'status'}")
    print("-" * 50)

    complete = 0
    for model, skill in cells:
        key = (model, skill)
        status = "done" if key in existing_results else "missing"
        if status == "done":
            complete += 1
        print(f"{model:<18} {skill:<18} {status}")

    print("-" * 50)
    print(f"{complete}/{len(cells)} cells complete")


def main():
    """Main entry point - codebase mode only."""
    parser = argparse.ArgumentParser(
        description="Run codebase-mode evaluation: model reviews full smallchat codebase",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 scripts/run_eval.py                    # run all models with judge
  python3 scripts/run_eval.py --no-judge         # offline mode, zero scores
  python3 scripts/run_eval.py --models glm5.3    # run single model
  python3 scripts/run_eval.py --force            # regenerate all results
  python3 scripts/run_eval.py --cross            # run off-diagonal skill×model pairs
  python3 scripts/run_eval.py --status           # show completion status
""",
    )
    parser.add_argument(
        "--models",
        type=str,
        default=None,
        help="Comma-separated subset of models to run (e.g., --models glm5.3). Default: all models.",
    )
    parser.add_argument(
        "--skills",
        type=str,
        default=None,
        help=(
            "Comma-separated subset of skill-source models for cross mode "
            "(e.g., --skills gpt-oss-120b). Requires --cross. Default: all skills."
        ),
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help=("Path to output results JSONL file. Default: data/eval/eval_results_codebase.jsonl."),
    )
    parser.add_argument(
        "--no-judge",
        action="store_true",
        help="Offline mode: skip judging, return zero scores (for CI/tests without API key)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate all results (override skip-existing)",
    )
    parser.add_argument(
        "--judge-model",
        type=str,
        default=None,
        help="Model used to score findings. Default: each model judges itself.",
    )
    parser.add_argument(
        "--rescore-errors",
        action="store_true",
        help="Re-judge findings whose scoring failed, patching results in place. "
        "With --judge-model M, fully re-judges every record not stamped with M. "
        "Never re-runs reviews.",
    )
    parser.add_argument(
        "--rescore-limit",
        type=int,
        default=0,
        help="Cap the number of findings rescored (0 = no cap).",
    )
    parser.add_argument(
        "--cross",
        action="store_true",
        help="Run off-diagonal skill×model pairings (skill of model X applied by model Y).",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print completion status table and exit (no evaluation run).",
    )
    parser.add_argument(
        "--stamp-judge-model",
        type=str,
        default=None,
        metavar="MODEL",
        help=(
            "Record MODEL as the judge on records that lack a judge_model field, "
            "without re-judging. Use when scores came from --judge-model at "
            "generation time but the field did not exist yet."
        ),
    )
    # Kept for backward compatibility (no-op)
    parser.add_argument(
        "--codebase",
        action="store_true",
        help="(Deprecated: now the default mode) Codebase mode.",
    )
    parser.add_argument(
        "--baseline",
        action="store_true",
        default=False,
        help="Run only the baseline arm (model with no skill).",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=1,
        help="Number of repetitions per pairing (default: 1).",
    )
    args = parser.parse_args()

    # --stamp-judge-model: tag records, no API calls
    if args.stamp_judge_model:
        out_path = args.out or str(ROOT / "data" / "eval" / "eval_results_codebase.jsonl")
        _stamp_judge_model(Path(out_path), args.stamp_judge_model)
        sys.exit(0)

    # --rescore-errors: re-judge failed scores in place, no review calls
    if args.rescore_errors:
        out_path = args.out or str(ROOT / "data" / "eval" / "eval_results_codebase.jsonl")
        _rescore_errors(Path(out_path), args.judge_model, args.rescore_limit)
        sys.exit(0)

    # --status: print completion table and exit
    if args.status:
        _print_codebase_status(args)
        sys.exit(0)

    # Default: run codebase mode
    _run_codebase_mode(args)
    sys.exit(0)


if __name__ == "__main__":
    main()
