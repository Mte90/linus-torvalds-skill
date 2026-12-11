"""Shared plumbing for OpenAI-compatible streaming chat calls.

Both streaming clients (review and distill) read the same SSE format and
apply the same profile-driven thinking keys. The two pieces below are the
verbatim common core; timeout strategy, retry policy, caching and payload
shape stay with each caller because they differ by design.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any


def consume_sse_stream(
    resp: Iterable[bytes],
    *,
    track_finish_reason: bool = False,
) -> tuple[list[str], list[str], str | None]:
    """Read an OpenAI-compatible SSE stream, separating content from reasoning.

    Returns (content_parts, reasoning_parts, finish_reason). finish_reason is
    tracked only when track_finish_reason=True; otherwise it is None.

    Reasoning deltas are kept separate from content: mixing them in prepends
    the model's chain-of-thought to the answer. They are used only as salvage
    when no content was produced at all.
    """
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    finish_reason: str | None = None
    for raw in resp:
        line = raw.decode("utf-8").strip()
        if not line or not line.startswith("data: "):
            continue
        data_str = line[6:]
        if data_str == "[DONE]":
            break
        chunk = json.loads(data_str)
        choice = chunk.get("choices", [{}])[0]
        if track_finish_reason:
            finish_reason = choice.get("finish_reason", finish_reason)
        delta = choice.get("delta", {})
        text = delta.get("content")
        if text:
            content_parts.append(text)
        else:
            reasoning = delta.get("reasoning_content")
            if reasoning:
                reasoning_parts.append(reasoning)
    return content_parts, reasoning_parts, finish_reason


def apply_thinking_keys(payload: dict[str, Any], profile: Any) -> None:
    """Set the profile-driven thinking keys on a chat-completions payload.

    reasoning_effort caps the reasoning phase for models where thinking would
    otherwise exhaust the token budget (no content fits in max_tokens);
    otherwise enable_thinking is sent both top-level and inside
    chat_template_kwargs. Thinking defaults on and can be disabled per-model
    via profile.enable_thinking.
    """
    use_thinking = getattr(profile, "enable_thinking", True)
    reasoning_effort = getattr(profile, "reasoning_effort", None)
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort
    else:
        payload["chat_template_kwargs"] = {"enable_thinking": use_thinking}
        payload["enable_thinking"] = use_thinking
