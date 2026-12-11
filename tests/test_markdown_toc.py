"""Tests for the table of contents block of the generated reports. All offline."""

from __future__ import annotations

import re
import sys
from pathlib import Path

_src = Path(__file__).resolve().parents[1] / "src"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))

from torvalds_skill.report.markdown_toc import github_anchor, insert_toc, toc_lines

ROOT = Path(__file__).resolve().parents[1]
CROSS_MATRIX = ROOT / "report" / "cross_matrix.md"
COMPARISON = ROOT / "report" / "comparison.md"


def test_anchor_drops_punctuation_and_keeps_the_spaces_around_it() -> None:
    assert github_anchor("Native Pairing Ranking (model == skill)") == (
        "native-pairing-ranking-model--skill"
    )
    assert github_anchor("Per-Model Bug Comparison (Baseline vs With-Skill)") == (
        "per-model-bug-comparison-baseline-vs-with-skill"
    )
    assert github_anchor("This is a: test, example") == "this-is-a-test-example"
    assert github_anchor("Calibration (Refusal)") == "calibration-refusal"


def test_anchor_spaces_and_hyphens() -> None:
    assert github_anchor("Hello World") == "hello-world"
    assert github_anchor("Test   multiple   spaces") == "test---multiple---spaces"
    assert github_anchor("Test - with hyphens") == "test---with-hyphens"
    assert github_anchor("Test 123") == "test-123"
    assert github_anchor("snake_case stays") == "snake_case-stays"


def test_toc_lines_builds_the_block() -> None:
    lines = ["# Title", "Some text", "## Heading 1", "More text", "## Heading 2"]
    assert toc_lines(lines) == [
        "## Contents",
        "",
        "- [Heading 1](#heading-1)",
        "- [Heading 2](#heading-2)",
    ]


def test_toc_lines_is_empty_without_headings() -> None:
    assert toc_lines(["# Title", "Some text"]) == []


def test_toc_lines_skips_the_contents_heading_itself() -> None:
    lines = ["# Title", "## Contents", "- [Existing](#link)", "## Real Heading"]
    result = toc_lines(lines)
    assert "- [Contents](#contents)" not in result
    assert "- [Real Heading](#real-heading)" in result


def test_toc_lines_ignores_headings_inside_tagged_and_plain_fences() -> None:
    lines = [
        "# Title",
        "```mermaid",
        "## Inside Mermaid",
        "```",
        "## Real Heading",
        "```",
        "## Inside Plain Fence",
        "```",
        "## Last Heading",
    ]
    result = toc_lines(lines)
    assert "Inside Mermaid" not in "\n".join(result)
    assert "Inside Plain Fence" not in "\n".join(result)
    assert result == [
        "## Contents",
        "",
        "- [Real Heading](#real-heading)",
        "- [Last Heading](#last-heading)",
    ]


def read_entries(lines: list[str]) -> list[tuple[str, str]]:
    """Return (heading, anchor) pairs of a Contents block."""
    entries: list[tuple[str, str]] = []
    for line in lines:
        match = re.match(r"^- \[([^\]]+)\]\(#([^)]+)\)$", line)
        if match:
            entries.append((match.group(1), match.group(2)))
    return entries


def test_cross_matrix_toc_covers_every_section() -> None:
    content = CROSS_MATRIX.read_text(encoding="utf-8")
    entries = read_entries(toc_lines(content.split("\n")))

    headings = [
        match.group(1)
        for match in re.finditer(r"^## (.+)$", content, re.MULTILINE)
        if match.group(1) != "Contents"
    ]
    assert [heading for heading, _ in entries] == headings
    assert "Verdict" in headings
    assert ("Native Pairing Ranking (model == skill)") in headings
    assert len(entries) >= 15


def test_comparison_toc_covers_every_section() -> None:
    content = COMPARISON.read_text(encoding="utf-8")
    entries = read_entries(toc_lines(content.split("\n")))

    headings = [
        match.group(1)
        for match in re.finditer(r"^## (.+)$", content, re.MULTILINE)
        if match.group(1) != "Contents"
    ]
    assert [heading for heading, _ in entries] == headings
    assert "Skill Generation Per Model" in headings
    assert "Executive Summary" in headings


def test_every_toc_link_matches_its_heading_anchor() -> None:
    for path in (CROSS_MATRIX, COMPARISON):
        entries = read_entries(toc_lines(path.read_text(encoding="utf-8").split("\n")))
        assert entries
        for heading, anchor in entries:
            assert anchor == github_anchor(heading), f"{path.name}: {heading!r} -> {anchor!r}"


def test_committed_reports_carry_the_contents_block() -> None:
    for path in (CROSS_MATRIX, COMPARISON):
        content = path.read_text(encoding="utf-8")
        assert "## Contents" in content, f"{path.name} has no Contents block"
        block = content.split("## Contents", 1)[1]
        first_heading = re.search(r"^## ", block, re.MULTILINE)
        entries = read_entries(block[: first_heading.start()].split("\n") if first_heading else [])
        assert len(entries) >= 13, f"{path.name}: Contents block has only {len(entries)} entries"


def test_insert_toc_places_the_block_before_the_first_section() -> None:
    result = insert_toc(["# Title", "", "## Heading 1", "Content"])
    assert result == [
        "# Title",
        "",
        "## Contents",
        "",
        "- [Heading 1](#heading-1)",
        "## Heading 1",
        "Content",
    ]


def test_insert_toc_reads_headings_inside_multi_line_blocks() -> None:
    # render_cross passes whole blocks as single list elements; the TOC must
    # still see every heading inside them.
    result = insert_toc(["# Title", "## Heading 1\nContent\n## Heading 2"])
    entries = read_entries(result)
    assert [heading for heading, _ in entries] == ["Heading 1", "Heading 2"]


def test_insert_toc_without_headings_returns_the_input() -> None:
    lines = ["# Title", "Just text, no sections"]
    assert insert_toc(lines) == lines


def test_insert_toc_replaces_an_existing_block_without_losing_entries() -> None:
    lines = [
        "# Title",
        "## Contents",
        "- [Stale](#stale)",
        "## Real Heading",
        "## Another Heading",
    ]
    result = insert_toc(lines)
    assert result.count("## Contents") == 1
    assert "- [Stale](#stale)" not in result
    assert "- [Real Heading](#real-heading)" in result
    assert "- [Another Heading](#another-heading)" in result


def test_insert_toc_is_idempotent() -> None:
    lines = ["# Title", "", "## Heading 1", "Content", "## Heading 2"]
    once = insert_toc(lines)
    assert insert_toc(once) == once
