#!/usr/bin/env python3
"""Test cross_matrix.md table integrity."""

from pathlib import Path

import pytest

CROSS_MATRIX_PATH = Path(__file__).parent.parent / "report" / "cross_matrix.md"


def _iter_tables(lines: list[str]):
    """Yield (start_line_index, header, separator, data_rows) for each table."""
    i = 0
    while i < len(lines):
        line = lines[i]
        if "|" in line and not line.strip().startswith("#"):
            if i + 1 < len(lines):
                sep_line = lines[i + 1]
                if "|" in sep_line and all(c in "|-: " for c in sep_line.replace("|", "")):
                    rows = []
                    j = i + 2
                    while j < len(lines) and "|" in lines[j] and lines[j].strip():
                        rows.append(lines[j])
                        j += 1
                    yield i, line, sep_line, rows
                    i = j
                    continue
        i += 1


class TestCrossMatrixTables:
    """Tests for cross_matrix.md table integrity."""

    def test_cross_matrix_tables_have_matching_column_counts(self):
        """Header, separator, and every data row must have the same field count."""
        if not CROSS_MATRIX_PATH.exists():
            pytest.skip("cross_matrix.md not found")

        content = CROSS_MATRIX_PATH.read_text(encoding="utf-8")
        lines = content.split("\n")

        found = 0
        for start, header, separator, rows in _iter_tables(lines):
            header_cols = header.count("|") - 1
            sep_cols = separator.count("|") - 1
            assert header_cols == sep_cols, (
                f"Table at line {start + 1}: header has {header_cols} columns "
                f"but separator has {sep_cols}"
            )
            for row in rows:
                row_cols = row.count("|") - 1
                assert row_cols == header_cols, (
                    f"Table at line {start + 1}: data row '{row[:60]}...' has "
                    f"{row_cols} fields but header has {header_cols}"
                )
            found += 1
        assert found > 0, "no tables found in cross_matrix.md"
