"""Table of contents block for the generated markdown reports."""

from __future__ import annotations

import re
from collections.abc import Sequence

_FENCE = re.compile(r"^(`{3,}|~{3,})")
_H2 = re.compile(r"^##\s+(.+?)\s*$")


def github_anchor(heading: str) -> str:
    """Return the anchor GitHub gives a heading.

    Punctuation is dropped, spaces become hyphens, and the text is lowercased.
    "Native Pairing Ranking (model == skill)" becomes
    "native-pairing-ranking-model--skill": the "==" disappears and the two
    spaces around it stay as two hyphens.
    """
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def toc_lines(lines: Sequence[str]) -> list[str]:
    """Return the Contents block for the level-2 headings outside code fences.

    A fence is any line starting with three or more backticks or tildes, with or
    without a language tag; headings inside fences are not sections. The Contents
    heading itself is never listed.
    """
    entries: list[str] = []
    in_fence = False
    for line in lines:
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _H2.match(line)
        if match and match.group(1) != "Contents":
            entries.append(f"- [{match.group(1)}](#{github_anchor(match.group(1))})")
    if not entries:
        return []
    return ["## Contents", "", *entries]


def _strip_contents(lines: list[str]) -> list[str]:
    """Drop an existing Contents block: its heading, its entries and the blanks between them."""
    result: list[str] = []
    skipping = False
    for line in lines:
        if line.rstrip() == "## Contents":
            skipping = True
            continue
        if skipping and (line.startswith("- [") or not line.strip()):
            continue
        skipping = False
        result.append(line)
    return result


def insert_toc(lines: Sequence[str]) -> list[str]:
    """Place the Contents block after the header, before the first level-2 heading.

    Generators pass mixed content: some elements are whole multi-line blocks, so
    the input is normalised to physical lines first. Idempotent: an existing
    Contents block is replaced, never duplicated.
    """
    body = _strip_contents("\n".join(lines).split("\n"))
    toc = toc_lines(body)
    if not toc:
        return body
    first_h2 = None
    in_fence = False
    for index, line in enumerate(body):
        if _FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence and _H2.match(line):
            first_h2 = index
            break
    if first_h2 is None:
        return body
    return body[:first_h2] + toc + body[first_h2:]
