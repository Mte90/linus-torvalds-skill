"""Tests for distill_sanitize.py theme purity checking.

Verifies check_theme_purity correctly identifies themes with mixed
reject and nitpick severity triggers.
"""

from torvalds_skill.distill_sanitize import check_theme_purity


class TestCheckThemePurity:
    """Test check_theme_purity function."""

    def test_clean_theme_no_warning(self):
        """A theme with consistent severity should generate no warning."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: Clean Theme

- **Trigger**: consistent trigger
  - **Severity**: reject
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 0, f"Clean theme should not generate warnings, got: {warnings}"

    def test_mixed_theme_generates_warning(self):
        """A theme mixing reject and nitpick should generate exactly one warning."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: Mixed Theme

- **Trigger**: reject trigger
  - **Severity**: reject
  - **Type**: general-guideline

- **Trigger**: nitpick trigger
  - **Severity**: nitpick
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 1, f"Expected 1 warning, got {len(warnings)}: {warnings}"
        assert "Mixed Theme" in warnings[0], f"Warning should name the theme: {warnings[0]}"

    def test_empty_markdown_no_crash(self):
        """Empty markdown should not crash and return empty list."""
        warnings = check_theme_purity("")
        assert warnings == [], f"Empty markdown should return empty list, got: {warnings}"

    def test_malformed_markdown_no_crash(self):
        """Malformed markdown (no themes, no triggers) should not crash."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

Some random text without proper formatting.
"""
        warnings = check_theme_purity(skill_md)
        assert warnings == [], f"Malformed markdown should return empty list, got: {warnings}"

    def test_multiple_themes_mixed(self):
        """Multiple themes with one mixed should generate exactly one warning."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: Clean Theme 1

- **Trigger**: clean trigger
  - **Severity**: reject
  - **Type**: general-guideline

### Theme: Mixed Theme

- **Trigger**: reject trigger
  - **Severity**: reject
  - **Type**: general-guideline

- **Trigger**: nitpick trigger
  - **Severity**: nitpick
  - **Type**: general-guideline

### Theme: Clean Theme 2

- **Trigger**: clean trigger
  - **Severity**: request-changes
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 1, (
            f"Expected 1 warning for mixed theme, got {len(warnings)}: {warnings}"
        )
        assert "Mixed Theme" in warnings[0]

    def test_theme_with_only_reject_no_warning(self):
        """A theme with only reject severity should generate no warning."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: All Reject

- **Trigger**: reject trigger 1
  - **Severity**: reject
  - **Type**: general-guideline

- **Trigger**: reject trigger 2
  - **Severity**: reject
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 0, f"All reject theme should not generate warnings, got: {warnings}"

    def test_theme_with_only_nitpick_no_warning(self):
        """A theme with only nitpick severity should generate no warning."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: All Nitpick

- **Trigger**: nitpick trigger 1
  - **Severity**: nitpick
  - **Type**: general-guideline

- **Trigger**: nitpick trigger 2
  - **Severity**: nitpick
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 0, (
            f"All nitpick theme should not generate warnings, got: {warnings}"
        )

    def test_theme_with_reject_request_changes_nitpick(self):
        """A theme with reject and nitpick (plus request-changes) should generate warning."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: Mixed Three Severities

- **Trigger**: reject trigger
  - **Severity**: reject
  - **Type**: general-guideline

- **Trigger**: request-changes trigger
  - **Severity**: request-changes
  - **Type**: general-guideline

- **Trigger**: nitpick trigger
  - **Severity**: nitpick
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 1, (
            f"Expected 1 warning for mixed theme, got {len(warnings)}: {warnings}"
        )
        assert "Mixed Three Severities" in warnings[0]

    def test_theme_with_naming_variations(self):
        """Theme names with different naming conventions should be captured."""
        skill_md = """\
---
name: test-skill
---

## Review Triggers

### Theme: Mixed Theme With Underscore

- **Trigger**: reject trigger
  - **Severity**: reject
  - **Type**: general-guideline

- **Trigger**: nitpick trigger
  - **Severity**: nitpick
  - **Type**: general-guideline
"""
        warnings = check_theme_purity(skill_md)
        assert len(warnings) == 1
        assert "Mixed Theme With Underscore" in warnings[0]
