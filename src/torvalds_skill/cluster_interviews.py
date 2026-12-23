"""
cluster_interviews.py — merge email and interview moves, sample by category+severity.

Reads both data/corpus/moves.jsonl (email) and data/interviews/interview_moves.jsonl (interview),
flattens into unified moves with source field, performs stratified sampling
(25 per category × 14 categories = 350 patterns), writes merged patterns.json.

Falls back to email-only if interview_moves.jsonl is missing.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .models import CATEGORIES

SAMPLES_PER_CATEGORY = 25

# Recency weighting for sampling: patterns from more recent years weigh more.
# The weight halves every RECENCY_HALF_LIFE_YEARS from the newest date in the input.
# Interview patterns (null date) get the median weight to balance against email patterns.
# This ensures recent patterns don't dominate but still have influence over older ones.
RECENCY_HALF_LIFE_YEARS = 10.0

INTERVIEW_SEVERITY_MAP = {
    "critical": "reject",
    "high": "request-changes",
    "medium": "discussion",
    "low": "nitpick",
}


def _normalize_severity(sev: str) -> str:
    """Map interview severity to email severity scale."""
    return INTERVIEW_SEVERITY_MAP.get(sev, sev)


def _load_email_moves(moves_path: Path) -> list[dict]:
    """Load email moves from jsonl file. Each line has email_message_id, email_date, moves[]."""
    moves = []
    with open(moves_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            email_date = record.get("email_date", "")
            email_message_id = record.get("email_message_id", "")
            for move in record.get("moves", []):
                moves.append(
                    {
                        "category": move["category"],
                        "severity": move["severity"],
                        "trigger": move["trigger"],
                        "principle": move["principle"],
                        "quote": move["response"],
                        "source": "email",
                        "email_message_id": email_message_id,
                        "email_date": email_date,
                    }
                )
    return moves


def _load_interview_moves(moves_path: Path) -> list[dict]:
    """Load interview moves from jsonl file. Each line has passage_id, source_file, moves[]."""
    moves = []
    with open(moves_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            for move in record.get("moves", []):
                moves.append(
                    {
                        "category": move["category"],
                        "severity": _normalize_severity(move["severity"]),
                        "trigger": move["trigger"],
                        "principle": move["principle"],
                        "quote": move.get("response", move.get("quote", "")),
                        "source": "interview",
                    }
                )
    return moves


def _compute_recency_weight(email_date: str | None, newest_date: datetime) -> float:
    """Compute recency weight for a pattern.

    Weight = 2^(-(newest - email_date) / half_life), where newest is the
    latest date in the input corpus. Interview patterns (null date) get
    the median weight to balance against email patterns.
    """
    if email_date is None:
        # Interview patterns get median weight (0.5) to balance against email
        return 0.5

    try:
        date_val = datetime.strptime(email_date, "%Y-%m-%d")
        years_diff = (newest_date - date_val).days / 365.25
        return float(2.0 ** (-years_diff / RECENCY_HALF_LIFE_YEARS))
    except ValueError:
        # Invalid date format, use median weight
        return 0.5


def _stratified_sample_diverse(
    moves_by_cat_sev: dict[tuple[str, str], list[dict]],
    target_per_category: int,
    rng: random.Random,
) -> list[dict]:
    """Sample target_per_category moves per category with source diversity and recency weighting.

    For each category, distribute sampling across severities and ensure
    both email and interview sources are represented when possible.
    Patterns from more recent years weigh more when sampling within a category.
    """
    all_sampled = []

    # Only sample from the 13 standard categories
    for category in CATEGORIES:
        cat_moves = []
        # Get all severities present for this category
        for (cat, _sev), bucket in moves_by_cat_sev.items():
            if cat == category:
                cat_moves.extend(bucket)

        if not cat_moves:
            continue

        # Find the newest date for recency weighting
        newest_date = None
        for m in cat_moves:
            email_date = m.get("email_date")
            if email_date:
                try:
                    date_val = datetime.strptime(email_date, "%Y-%m-%d")
                    if newest_date is None or date_val > newest_date:
                        newest_date = date_val
                except ValueError:
                    pass

        # If no dates found, all patterns get equal weight
        if newest_date is None:
            newest_date = datetime.now()

        # Group by source for diversity
        by_source = defaultdict(list)
        for m in cat_moves:
            by_source[m["source"]].append(m)

        # Target samples from each source (prioritize balance)
        sources = list(by_source.keys())
        if len(sources) == 1:
            # Only one source available
            source_samples = {sources[0]: target_per_category}
        else:
            # Split roughly evenly, prefer interview if available
            interview_target = min(
                len(by_source.get("interview", [])),
                target_per_category // 2 + target_per_category % 2,
            )
            email_target = min(
                len(by_source.get("email", [])), target_per_category - interview_target
            )
            source_samples = {"interview": interview_target, "email": email_target}

        # Sample from each source with recency weighting
        cat_sampled = []
        for source, target in source_samples.items():
            available = by_source.get(source, [])

            if target >= len(available):
                cat_sampled.extend(available)
            else:
                # Apply recency weighting within the source bucket
                # Compute weights for all available items
                weights = []
                for m in available:
                    email_date = m.get("email_date")
                    weight = _compute_recency_weight(email_date, newest_date)
                    weights.append((m, weight))

                # Sort by weight descending (most recent first)
                weights.sort(key=lambda x: -x[1])

                # Take top items by weight, then shuffle for diversity
                top_by_weight = weights[:target]
                rng.shuffle(top_by_weight)
                cat_sampled.extend([item for item, _ in top_by_weight])

        # If under-sampled, fill from any source
        if len(cat_sampled) < target_per_category:
            current_ids = {id(m) for m in cat_sampled}
            remaining = [m for m in cat_moves if id(m) not in current_ids]
            rng.shuffle(remaining)
            needed = target_per_category - len(cat_sampled)
            cat_sampled.extend(remaining[:needed])

        # Trim if over-sampled
        if len(cat_sampled) > target_per_category:
            cat_sampled = cat_sampled[:target_per_category]

        all_sampled.extend(cat_sampled)

    return all_sampled


def cluster_interviews(email_moves_path: str, interview_moves_path: str, output_path: str) -> int:
    """Read email and interview moves, sample by category, write patterns.json.

    Args:
        email_moves_path: Path to data/corpus/moves.jsonl
        interview_moves_path: Path to data/interviews/interview_moves.jsonl
        output_path: Path to write data/eval/patterns.json

    Returns:
        Count of patterns written
    """
    email_path = Path(email_moves_path)
    interview_path = Path(interview_moves_path)
    output = Path(output_path)

    # Load email moves
    if not email_path.exists():
        print(f"Error: email moves file not found: {email_path}", file=sys.stderr)
        return 0

    email_moves = _load_email_moves(email_path)

    # Load interview moves (optional)
    interview_moves = []
    if interview_path.exists():
        interview_moves = _load_interview_moves(interview_path)
    else:
        print(
            f"Warning: interview moves file not found: {interview_path}. Using email-only patterns.",
            file=sys.stderr,
        )

    # Combine with source tracking
    all_moves = email_moves + interview_moves

    # Group by (category, severity)
    moves_by_cat_sev: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for m in all_moves:
        key = (m["category"], m["severity"])
        moves_by_cat_sev[key].append(m)

    # Sample with diversity
    rng = random.Random(42)
    sampled = _stratified_sample_diverse(moves_by_cat_sev, SAMPLES_PER_CATEGORY, rng)

    # Write output (strip internal fields)
    patterns = []
    for m in sampled:
        patterns.append(
            {
                "category": m["category"],
                "severity": m["severity"],
                "trigger": m["trigger"],
                "principle": m["principle"],
                "quote": m["quote"],
                "source": m["source"],
                "email_message_id": m.get("email_message_id"),
                "email_date": m.get("email_date"),
            }
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(patterns, f, indent=2, ensure_ascii=False)

    # Report stats
    email_count = sum(1 for p in patterns if p["source"] == "email")
    interview_count = sum(1 for p in patterns if p["source"] == "interview")
    cats = set(p["category"] for p in patterns)

    print(f"Total patterns: {len(patterns)}")
    print(f"Email: {email_count}, Interview: {interview_count}")
    print(f"Categories: {len(cats)}")

    return len(patterns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Cluster interview moves with email moves, sample by category"
    )
    parser.add_argument(
        "--email-moves",
        default="data/corpus/moves.jsonl",
        help="Path to email moves jsonl (default: data/corpus/moves.jsonl)",
    )
    parser.add_argument(
        "--interview-moves",
        default="data/interviews/interview_moves.jsonl",
        help="Path to interview moves jsonl (default: data/interviews/interview_moves.jsonl)",
    )
    parser.add_argument(
        "--output",
        default="data/eval/patterns.json",
        help="Output patterns.json path (default: data/eval/patterns.json)",
    )

    args = parser.parse_args()
    cluster_interviews(args.email_moves, args.interview_moves, args.output)
