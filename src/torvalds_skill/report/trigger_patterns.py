"""Shared trigger pattern definitions for skill extraction and verification.

This module provides regex patterns and extraction functions that are used by
both src/torvalds_skill/report/build_comparison.py and scripts/verify_skill.py to ensure
consistent trigger matching across the pipeline.
"""

import re
from collections.abc import Iterator


def _normalize_unicode(content: str) -> str:
    """Replace model-emitted unicode quirks with ASCII before regex matching.

    LLMs emit narrow no-break spaces (U+202F), non-breaking spaces, and
    non-breaking hyphens (U+2011) that `\\s` / literal patterns miss
    (seen live in SKILL-Qwen.md `Theme\\u202f1` headings).
    """
    return content.replace("\u202f", " ").replace("\u00a0", " ").replace("\u2011", "-")


def extract_triggers_gpt_oss(content: str) -> Iterator[tuple[str, str]]:
    """Extract triggers from gpt-oss style (SKILL.md format).

    Format: ### Level X – Title headings with #### Theme: subsections and
            - **What to look for**: blocks.

    Yields:
        (title, description) pairs where title is the theme/heading and
        description is the "What to look for" text.
    """
    content = _normalize_unicode(content)
    # Extract theme headings (#### Theme: Title, or numbered
    # `#### Theme N – Title` as emitted by single-call reasoning models)
    theme_pattern = re.compile(
        r"^####\s+Theme\s*(?::\s*(.+)|\d+\s*[\-\u2013\u2014]\s*(.+))\s*$",
        re.MULTILINE,
    )

    # Match "  - **What to look for**: description" (with leading spaces and dash)
    what_to_look_pattern = re.compile(
        r"^\s+-\s+\*\*What to look for\*\*:\s+(.+)$",
        re.MULTILINE,
    )

    current_theme = "General"

    # Find all theme and what-to-look-for positions
    theme_matches = list(theme_pattern.finditer(content))
    what_matches = list(what_to_look_pattern.finditer(content))

    current_theme_idx = 0
    current_theme = "General"

    for what_match in what_matches:
        # Find the nearest preceding theme
        while (
            current_theme_idx + 1 < len(theme_matches)
            and theme_matches[current_theme_idx + 1].start() < what_match.start()
        ):
            current_theme_idx += 1
            current_theme = (
                theme_matches[current_theme_idx].group(1)
                or theme_matches[current_theme_idx].group(2)
            ).strip()

        what_text = what_match.group(1).strip()
        if what_text:
            yield (current_theme, what_text)


def extract_triggers_glm(content: str) -> Iterator[tuple[str, str]]:
    """Extract triggers from GLM style (SKILL-GLM.md format).

    Format: **Trigger**: text without italics, organized by themes.

    Yields:
        (title, description) pairs where title is the theme and
        description is the trigger text.
    """
    content = _normalize_unicode(content)
    # Extract theme headings (### Theme: X, #### Theme: X, #### Theme N: Title,
    # `#### Theme N – Title` as emitted by single-call reasoning models,
    # `#### N. Title (Theme: name)` as used in gpt-oss hybrid format,
    # `#### N. Title` as bare numbered sub-headings (SKILL-Qwen.md),
    # or `### Level N – Name` as Level headings used as themes)
    theme_pattern = re.compile(
        r"^#{3,4}\s+Theme\s*(?::\s*(.+)|\d+\s*:\s*(.+)|\d+\s*[\-\u2013\u2014]\s*(.+))\s*$"
        r"|^####\s+\d+\.\s+(.+?)\s+\(Theme:\s*(.+)\)\s*$"
        r"|^####\s+(\d+)\.\s+(.+?)\s*$"
        r"|^###\s+Level\s+\d+\s*[\-\u2013\u2014]\s*(.+?)\s*$",
        re.MULTILINE,
    )

    # Extract triggers: **Trigger**: text (no italics)
    trigger_pattern = re.compile(r"\*\*Trigger(?:\*\*:|:\*\*)\s*(.+?)(?:\n|$)")

    # Pre-scan for the first theme to use as default for pre-theme triggers
    # instead of "General" — triggers before the first heading belong to the
    # first theme, not to a catch-all "General" bucket.
    first_theme = None
    for line in content.split("\n"):
        theme_match = theme_pattern.match(line.strip())
        if theme_match:
            first_theme = (
                theme_match.group(1)
                or theme_match.group(2)
                or theme_match.group(3)
                or theme_match.group(4)
                or theme_match.group(7)
                or theme_match.group(8)
            )
            if first_theme:
                first_theme = first_theme.strip()
            break

    current_theme = first_theme if first_theme else "General"

    for line in content.split("\n"):
        theme_match = theme_pattern.match(line.strip())
        if theme_match:
            current_theme = (
                theme_match.group(1)
                or theme_match.group(2)
                or theme_match.group(3)
                or theme_match.group(4)
                or theme_match.group(7)
                or theme_match.group(8)
            )
            if current_theme:
                current_theme = current_theme.strip()
            continue

        trigger_match = trigger_pattern.search(line)
        if trigger_match:
            trigger_text = trigger_match.group(1).strip()
            if trigger_text:
                yield (current_theme, trigger_text)


def extract_triggers_mistral(content: str) -> Iterator[tuple[str, str]]:
    """Extract triggers from Mistral style (SKILL-Mistral.md format).

    Format: - **Title** bullets organized by levels.

    CRITICAL FIX (C4): Only extract top-level bullets (column 0) within "Level" sections.
    The original pattern over-matched:
    1. Any bold bullet including nested field labels (Type, Severity, Example, etc.)
    2. Bullets outside Level sections (Key Definitions, Reviewer Mindset, etc.)

    C4 Fix: Match only bullets at column 0 (^- not ^\\s*-) AND only within Level sections.
    This excludes nested field labels which are indented with 2 spaces.

    Yields:
        (title, description) pairs where title is the bullet text and
        description is empty (Mistral format uses title as the trigger).
    """
    # Extract level headings (## Level X: ... or ### **Level X: ... or ### Level X: ...)
    level_pattern = re.compile(
        r"^##\s*\*{0,2}\s*Level\s+\d+:\s*(.+?)\*{0,2}\s*$|^###\s+\*\*Level\s+\d+:\s*(.+?)\*\*\s*$",
        re.MULTILINE,
    )

    # Match trigger bullets: - **Trigger**: <description text>
    # Only the Trigger label marks an actual trigger; other bold bullets
    # (Type, Severity, Example, Correctness, Security, etc.) are field labels
    # or precedence items, not triggers.
    bullet_pattern = re.compile(r"^-\s*\*\*Trigger(?:\*\*:|:\*\*)\s*(.+)")

    content = _normalize_unicode(content)
    current_level = "General"
    in_level_section = False  # C4: Track if we're inside a Level section

    for line in content.split("\n"):
        level_match = level_pattern.match(line.strip())
        if level_match:
            current_level = (level_match.group(1) or level_match.group(2)).strip()
            in_level_section = True  # C4: Entering a Level section
            continue

        # Check for section end (new ## heading that's not a Level; ### Theme: is inside Level)
        if re.match(r"^##?\s+\*{0,2}\s*Level|^###\s+\*\*Level", line.strip()):
            continue  # already handled above
        if line.strip().startswith("## ") and not line.strip().startswith("###"):
            in_level_section = False  # C4: Exiting Level section (only ## headings, not ###)
            continue
        if (
            line.strip().startswith("### ")
            and not line.strip().startswith("####")
            and not re.match(r"^###\s+Theme:", line.strip())
        ):
            in_level_section = False  # C4: Exiting Level section on non-Theme ### headings
            continue

        bullet_match = bullet_pattern.match(line)
        if bullet_match and in_level_section:
            trigger_text = bullet_match.group(1).strip()
            if trigger_text:
                yield (current_level, trigger_text)


def extract_triggers_tier(content: str) -> Iterator[tuple[str, str]]:
    """Extract triggers from Tier-style skill files (model non-compliance fallback).

    Format: ``### Tier N: <Name>`` headings, ``#### <Subsection>`` sub-headings,
    and ``- **<Title>** – <description>`` column-0 bullets. The unified
    ``- **Trigger**: desc`` format is mandated in the prompt; this extractor is
    the safety net for models that deviate (e.g. Qwen).
    """
    content = _normalize_unicode(content)
    tier_pattern = re.compile(r"^###\s+Tier\s+\d+\s*:\s*(.+?)\s*$")
    sub_pattern = re.compile(r"^####\s+(.+?)\s*$")
    # en-dash, em-dash, or ASCII hyphen separating title from description
    bullet_pattern = re.compile(r"^-\s*\*\*(.+?)\*\*\s*[\u2013\u2014\-]\s*(.+)$")

    current_theme = "General"
    in_tier = False
    for line in content.split("\n"):
        stripped = line.strip()
        tier_match = tier_pattern.match(stripped)
        if tier_match:
            current_theme = tier_match.group(1).strip()
            in_tier = True
            continue
        if not in_tier:
            continue
        sub_match = sub_pattern.match(stripped)
        if sub_match:
            current_theme = sub_match.group(1).strip()
            continue
        # Exit tier scope on a new ## (non-###) heading
        if stripped.startswith("## ") and not stripped.startswith("###"):
            in_tier = False
            continue
        # Column-0 bullets only (raw line) to skip indented field labels
        bullet_match = bullet_pattern.match(line)
        if bullet_match:
            title = bullet_match.group(1).strip()
            if title:
                yield (current_theme, title)


def detect_style(content: str) -> str:
    """Single auto-detect for skill trigger formats (Trigger Contract).

    All callers (dispatcher below, verify_skill.py) must use this — never
    reimplement detection inline. The What-to-look-for marker exists in ALL
    variants, so it cannot discriminate; theme heading SHAPE can.
    All current variants share the glm trigger format (``- **Trigger**: …``)
    and route to the glm extractor. Level-only content without Theme headings
    falls back to the mistral extractor. Tier-style headings (``### Tier N:``,
    a model non-compliance fallback) route to the tier extractor. The gpt-oss
    extractor is the final default.
    """
    text = _normalize_unicode(content)
    if re.search(r"^#{3,4}\s+Theme\s+\d+\s*[\-\u2013\u2014]", text, re.MULTILINE):
        return "glm"  # numbered-dash themes (single-call output)
    if re.search(r"^#{3,4}\s+Theme\s+\d+\s*:", text, re.MULTILINE):
        return "glm"  # numbered-colon themes (Qwen single-call output)
    if re.search(r"^####\s+Theme:", text, re.MULTILINE):
        return "glm"  # 4-hash colon themes (GLM two-stage output)
    if re.search(r"^###(?!#)\s+Theme:", text, re.MULTILINE):
        return "glm"  # 3-hash colon themes (Mistral output uses glm trigger format)
    # gpt-oss hybrid format: dash-separated Level headings + GLM trigger bullets
    if re.search(
        r"^###\s*\*{0,2}\s*Level\s+\d+\s*[\-\u2013\u2014]", text, re.MULTILINE
    ) and re.search(r"\*\*Trigger(?:\*\*:|:\*\*)\s*", text):
        return "glm"
    # Mistral format: Level sections (colon or dash) + column-0 bullets
    if re.search(
        r"^###\s*\*{0,2}\s*Level\s+\d+\s*[\-\u2013\u2014:]", text, re.MULTILINE
    ) and re.search(r"^-\s*\*\*", text, re.MULTILINE):
        return "mistral"
    # Tier format: ### Tier N: headings (model non-compliance fallback, e.g. Qwen)
    if re.search(r"^###\s+Tier\s+\d+\s*:", text, re.MULTILINE):
        return "tier"
    return "gpt-oss"  # Default


def has_known_markers(content: str) -> bool:
    """True when the content carries ANY recognized trigger-format marker.

    Companions detect_style(): the default-style fallback must not mask
    content with no triggers at all — callers use this to emit an
    explicit 'unknown format' signal instead of a misleading count.
    """
    text = _normalize_unicode(content)
    return bool(
        re.search(r"^#{3,4}\s+Theme", text, re.MULTILINE)
        or re.search(r"^### Level", text, re.MULTILINE)
        or re.search(r"^### Tier", text, re.MULTILINE)
        or "**What to look for**" in text
        or "**What to look for**:" in text
        or "**Trigger**:" in text
    )


def extract_triggers(content: str, style: str = "auto") -> list[tuple[str, str]]:
    """Extract all triggers from a skill file.

    Args:
        content: Skill markdown content
        style: One of "gpt-oss", "glm", "mistral", "tier", or "auto" to auto-detect

    Returns:
        List of (title, description) tuples
    """
    if style == "auto":
        style = detect_style(content)

    if style == "gpt-oss":
        return list(extract_triggers_gpt_oss(content))
    elif style == "glm":
        return list(extract_triggers_glm(content))
    elif style == "mistral":
        return list(extract_triggers_mistral(content))
    elif style == "tier":
        return list(extract_triggers_tier(content))
    else:
        return []


# Regex patterns for verification (used by verify_skill.py)
TRIGGER_FORMAT_PATTERNS = {
    "gpt_oss": re.compile(r"\*\*What to look for\*\*:\s*(.+)", re.IGNORECASE),
    "glm": re.compile(r"\*\*Trigger(?:\*\*:|:\*\*)\s*(.+)", re.IGNORECASE),
    "mistral": re.compile(r"^\s*-\s*\*\*(.+?)\*\*\s*$", re.MULTILINE),
    "tier": re.compile(r"^-\s*\*\*(.+?)\*\*\s*[\u2013\u2014\-]\s*(.+)$", re.MULTILINE),
}

# Style name mapping for verify_skill.py (C2: normalize hyphen to underscore)
STYLE_NAME_MAP = {
    "gpt-oss": "gpt_oss",
    "glm": "glm",
    "mistral": "mistral",
    "tier": "tier",
}

# Unified trigger format for distillation output — single source of truth in distill_prompts.py
from torvalds_skill.distill_prompts import UNIFIED_TRIGGER_FORMAT  # noqa: E402,F401
