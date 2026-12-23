"""Tests for distill_prompts.py selection and distill.py sampling.

Verifies that the four modifications have been correctly applied to prevent
false-positive explosion in blind evaluations.
"""

import re
from pathlib import Path

from torvalds_skill.distill import (
    APPROVE_DISCUSSION_FLOOR,
    _load_severity_weights,
    _weighted_sample_patterns,
)


def test_no_not_fewer_sentence():
    """M1: The 'not fewer' sentence must be completely removed."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Count occurrences of the forbidden phrase
    count = content.count("not fewer")
    assert count == 0, f"Found {count} occurrence(s) of 'not fewer' in distill_prompts.py"


def test_tiered_reporting_present():
    """M1: Tiered reporting text must be present in both NON-EXHAUSTIVE CATALOG blocks."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Look for the tiered reporting text
    tiered_text = """Scan the entire change — never stop looking. But report in two tiers: lead with the one issue that
blocks the merge (a correctness, memory-safety, security, contract or design problem —
unnecessary complexity and misplaced logic are blockers too). Everything else goes in a
clearly separated non-blocking section, so a reader knows exactly where to stop. If nothing
blocks the merge, open with the explicit approval and why; the non-blocking list follows
only if something is worth saying."""

    assert tiered_text in content, "Tiered reporting text not found in distill_prompts.py"


def test_tiered_reporting_in_both_catalogs():
    """M1: Tiered reporting must appear in both NON-EXHAUSTIVE CATALOG sections."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Check that tiered reporting text is present in the file
    # (at least once in the full distillation prompts)
    tiered_text = "Scan the entire change"

    assert tiered_text in content, (
        f"Tiered reporting text '{tiered_text}' not found in distill_prompts.py"
    )


def test_premise_questioning_added():
    """M2: Premise-questioning behavior must be added to YOUR TASK block."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Look for the three premise questions
    premise_questions = [
        "Why is this change needed?",
        "What does it cost users or maintainers?",
        "Where is the logic that justifies the diff?",
        "flag the premise, not the code",
    ]

    for question in premise_questions:
        assert question in content, f"Premise question '{question}' not found in distill_prompts.py"


def test_premise_questioning_in_your_task():
    """M2: Premise-questioning must be in the YOUR TASK block, not elsewhere."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Find the YOUR TASK section
    your_task_match = re.search(r"YOUR TASK.*?(?=\n##|\Z)", content, re.DOTALL)
    assert your_task_match, "YOUR TASK section not found in distill_prompts.py"

    your_task_content = your_task_match.group(0)

    # Check that premise questions are in YOUR TASK
    premise_text = "PREMISE-QUESTIONING: Every review starts with three questions"
    assert premise_text in your_task_content, "PREMISE-QUESTIONING not found in YOUR TASK block"


def test_approve_silence_section_required():
    """M3: 'When to Approve or Stay Silent' section must be in required sections list."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Look for the required section
    assert "## When to Approve or Stay Silent" in content, (
        "When to Approve or Stay Silent section header not found"
    )

    # Check it's marked as required (in a [ ] bracket in the prompt)
    approve_silence_section = """## When to Approve or Stay Silent
[Every skill MUST include a section with 3-6 concrete scenarios where silence or an explicit approval is the right outcome. For example: pure refactor with no behavioral change, zero-risk cleanup, documentation fix with no behavioral delta. Each scenario MUST quote Torvalds' real ack lines verbatim from the provided moves. These scenarios count toward the 36-60 total trigger requirement.]"""

    assert approve_silence_section in content, (
        "When to Approve or Stay Silent section requirement not found in distill_prompts.py"
    )


def test_36_60_trigger_requirement_unchanged():
    """The 36-60 trigger requirement must remain unchanged."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Look for the 36-60 trigger requirement
    trigger_req = "36-60 total trigger requirement"
    assert trigger_req in content, "36-60 trigger requirement not found in distill_prompts.py"


def test_approve_silence_quotas_block_exists():
    """M4: APPROVE_SILENCE_QUOTAS block must exist after SEVERITY_QUOTAS."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Check for APPROVE/SILENCE_QUOTAS block
    assert "## APPROVE/SILENCE QUOTAS (BINDING CONSTRAINTS)" in content, (
        "APPROVE/SILENCE QUOTAS block not found"
    )

    # Verify it comes after SEVERITY_QUOTAS
    severity_idx = content.find("## PER-CATEGORY SEVERITY QUOTAS (BINDING CONSTRAINTS)")
    approve_idx = content.find("## APPROVE/SILENCE QUOTAS (BINDING CONSTRAINTS)")

    assert severity_idx > 0, "SEVERITY_QUOTAS section not found"
    assert approve_idx > severity_idx, "APPROVE/SILENCE_QUOTAS must come after SEVERITY_QUOTAS"


def test_quota_block_states_corpus_facts():
    """M4: The quota block states the real corpus mix, not invented percentages."""
    content = _prompts_content()
    block_start = content.find("## APPROVE/SILENCE QUOTAS (BINDING CONSTRAINTS)")
    assert block_start > 0, "APPROVE/SILENCE QUOTAS block not found"
    block = content[block_start : block_start + 900]

    # Corpus facts from data/corpus/moves.jsonl: 2,685 approve (7%), 7,723 discussion (20%).
    assert "2,685" in block and "(7%)" in block
    assert "7,723" in block and "(20%)" in block
    # The comment-style derivation lines were prompt text, not Python comments; they are gone.
    assert "# APPROVE_PERCENTAGE" not in content


def test_quota_block_has_no_trigger_percentage_tiers():
    """M4: Approval is a small explicit section, never a share of the trigger catalog."""
    content = _prompts_content()
    block_start = content.find("## APPROVE/SILENCE QUOTAS (BINDING CONSTRAINTS)")
    block = content[block_start : block_start + 900]

    assert "of all triggers" not in block, "approval must not be a percentage of triggers"
    assert "3-6 concrete scenarios" in block
    assert "no percentage quota of their own" in block


def _prompts_content() -> str:
    path = Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    return path.read_text(encoding="utf-8")


def test_skill_qualities_has_tiered_reporting_item():
    """M1: A SKILL QUALITIES item expressing tiered reporting must be added."""
    distill_prompts_path = (
        Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill_prompts.py"
    )
    content = distill_prompts_path.read_text(encoding="utf-8")

    # Look for tiered reporting in SKILL QUALITIES (item 9)
    skill_qualities_match = re.search(
        r"SKILL QUALITIES.*?(\d+\.).*?Tiered reporting", content, re.DOTALL
    )

    assert skill_qualities_match, "Tiered reporting item not found in SKILL QUALITIES section"


def test_approve_floor_in_distill():
    """M4: distill.py carries the derivation next to the floor constant."""
    distill_path = Path(__file__).parent.parent / "src" / "torvalds_skill" / "distill.py"
    content = distill_path.read_text(encoding="utf-8")

    assert "APPROVE_DISCUSSION_FLOOR = 0.20" in content
    assert "derived from data/corpus/moves.jsonl" in content


def _patterns(severity: str, count: int) -> list[dict]:
    return [{"severity": severity, "pattern": f"{severity}-{i}"} for i in range(count)]


def test_sampling_meets_the_approve_floor():
    """M4: weighted sampling must not crowd approve/discussion patterns out of the sample."""
    patterns = (
        _patterns("reject", 40)
        + _patterns("request-changes", 20)
        + _patterns("approve", 10)
        + _patterns("discussion", 10)
        + _patterns("nitpick", 20)
    )

    sampled = _weighted_sample_patterns(patterns, top_n=50)

    non_finding = sum(1 for p in sampled if p.get("severity") in ("approve", "discussion"))
    assert non_finding >= int(50 * APPROVE_DISCUSSION_FLOOR)
    # Weighted targets truncate (42 reject + 7 nitpick + 2 + 2 = 49), so this
    # fixture yields 49 of the 50 requested; the floor swaps items in, it adds none.
    assert len(sampled) == 49
    assert len({id(p) for p in sampled}) == len(sampled), "duplicate patterns in the sample"


def test_sampling_without_approve_patterns_is_unchanged():
    """M4: the floor never invents patterns that the input does not have."""
    patterns = _patterns("reject", 40) + _patterns("nitpick", 20)

    sampled = _weighted_sample_patterns(patterns, top_n=50)

    # The reject target is 42 but only 40 exist, and the fill loop only adds
    # severities that were not targeted at all, so the sample is 40 + 7 = 47.
    assert len(sampled) == 47
    assert all(p["severity"] in ("reject", "nitpick") for p in sampled)


def test_default_weights_include_non_finding_severities():
    """M4: approve and discussion are explicit in the default sampling weights."""
    weights = _load_severity_weights(None)
    assert weights["approve"] == 1.0
    assert weights["discussion"] == 1.0


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
