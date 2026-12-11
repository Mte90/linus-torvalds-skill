"""Tests for recency weighting in stratified sampling.

Verifies that patterns from more recent years weigh more when sampling,
interview patterns (null dates) get median weight, and source balance is preserved.
"""

import random
from datetime import datetime

from torvalds_skill.cluster_interviews import (
    _compute_recency_weight,
    _stratified_sample_diverse,
)


class TestComputeRecencyWeight:
    """Test _compute_recency_weight function."""

    def test_2024_newer_than_2005(self):
        """A 2024 pattern should have higher weight than a 2005 pattern."""
        newest_date = datetime(2025, 1, 1)
        weight_2024 = _compute_recency_weight("2024-01-01", newest_date)
        weight_2005 = _compute_recency_weight("2005-01-01", newest_date)
        assert weight_2024 > weight_2005, "2024 pattern should weigh more than 2005"

    def test_null_date_gets_median_weight(self):
        """Interview patterns (null date) should get median weight (0.5)."""
        newest_date = datetime(2025, 1, 1)
        weight = _compute_recency_weight(None, newest_date)
        assert weight == 0.5, f"Null date should get median weight 0.5, got {weight}"

    def test_older_pattern_lower_weight(self):
        """Older patterns should have lower weight."""
        newest_date = datetime(2025, 1, 1)
        weight_2020 = _compute_recency_weight("2020-01-01", newest_date)
        weight_2010 = _compute_recency_weight("2010-01-01", newest_date)
        weight_2000 = _compute_recency_weight("2000-01-01", newest_date)
        assert weight_2020 > weight_2010 > weight_2000

    def test_weight_halves_every_half_life(self):
        """Weight should halve every RECENCY_HALF_LIFE_YEARS."""
        newest_date = datetime(2025, 1, 1)
        # 10 years ago should have weight 0.5
        weight_10_years = _compute_recency_weight("2015-01-01", newest_date)
        assert abs(weight_10_years - 0.5) < 0.001

    def test_invalid_date_gets_median_weight(self):
        """Invalid date format should get median weight."""
        newest_date = datetime(2025, 1, 1)
        weight = _compute_recency_weight("invalid-date", newest_date)
        assert weight == 0.5


class TestStratifiedSampleDiverseRecency:
    """Test _stratified_sample_diverse with recency weighting."""

    def test_recency_weight_influences_selection(self):
        """More recent patterns should be selected more often."""
        moves_by_cat_sev = {
            ("testing", "reject"): [
                {
                    "category": "testing",
                    "severity": "reject",
                    "source": "email",
                    "trigger": f"old{i}",
                    "principle": f"p{i}",
                    "quote": f"q{i}",
                    "email_date": "2005-01-01",
                }
                for i in range(20)
            ]
            + [
                {
                    "category": "testing",
                    "severity": "reject",
                    "source": "email",
                    "trigger": f"new{i}",
                    "principle": f"p{i}",
                    "quote": f"q{i}",
                    "email_date": "2024-01-01",
                }
                for i in range(20)
            ]
        }
        rng = random.Random(42)
        result = _stratified_sample_diverse(moves_by_cat_sev, 10, rng)

        # Count old vs new in sample
        old_count = sum(1 for m in result if m["trigger"].startswith("old"))
        new_count = sum(1 for m in result if m["trigger"].startswith("new"))
        # New patterns should be overrepresented (weight ~1.0 vs ~0.1)
        assert new_count >= old_count, "Recent patterns should be selected more often"

    def test_null_dates_balance_with_email(self):
        """Interview patterns (null dates) should balance email patterns."""
        moves_by_cat_sev = {
            ("testing", "reject"): [
                {
                    "category": "testing",
                    "severity": "reject",
                    "source": "email",
                    "trigger": f"email{i}",
                    "principle": f"p{i}",
                    "quote": f"q{i}",
                    "email_date": "2020-01-01",
                }
                for i in range(20)
            ]
            + [
                {
                    "category": "testing",
                    "severity": "reject",
                    "source": "interview",
                    "trigger": f"int{i}",
                    "principle": f"p{i}",
                    "quote": f"q{i}",
                }
                for i in range(20)
            ]
        }
        rng = random.Random(42)
        result = _stratified_sample_diverse(moves_by_cat_sev, 10, rng)

        # Both sources should be represented with interview getting roughly half or more
        sources = [m["source"] for m in result]
        assert sources.count("interview") >= 4, "Interview patterns should be well-represented"
        assert "email" in sources

    def test_source_balance_preserved(self):
        """Source diversity balance should be preserved with recency weighting."""
        moves_by_cat_sev = {
            ("testing", "reject"): [
                {
                    "category": "testing",
                    "severity": "reject",
                    "source": "email",
                    "trigger": f"email{i}",
                    "principle": f"p{i}",
                    "quote": f"q{i}",
                    "email_date": "2024-01-01",
                }
                for i in range(20)
            ]
            + [
                {
                    "category": "testing",
                    "severity": "reject",
                    "source": "interview",
                    "trigger": f"int{i}",
                    "principle": f"p{i}",
                    "quote": f"q{i}",
                    "email_date": None,  # Interview patterns have null date
                }
                for i in range(20)
            ]
        }
        rng = random.Random(42)
        result = _stratified_sample_diverse(moves_by_cat_sev, 10, rng)

        # Target is 5 interview, 5 email. Both should be represented.
        assert "interview" in [m["source"] for m in result]
        assert "email" in [m["source"] for m in result]
