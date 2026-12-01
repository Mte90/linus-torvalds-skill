"""Tests for the mermaid chart emitter used by the report generators."""

import pytest

from torvalds_skill.mermaid_charts import grouped_bar_chart


class TestGroupedBarChart:
    def test_emits_fenced_mermaid_block(self):
        out = grouped_bar_chart(
            "Title",
            "DS",
            ["model-a", "model-b"],
            [("baseline", [0.5, 0.25]), ("skill", [0.75, 0.5])],
            y_max=1.0,
        )
        lines = out.splitlines()
        assert lines[0] == "```mermaid"
        assert lines[-1] == "```"
        assert out.endswith("\n")
        assert 'title "Title"' in out
        assert "xychart-beta" in out
        assert 'y-axis "DS" 0 --> 1' in out

    def test_categories_are_quoted_on_x_axis(self):
        out = grouped_bar_chart(
            "T",
            "y",
            ["glm5.2", "gpt-oss-120b"],
            [("s", [1.0, 2.0])],
            y_max=2.0,
        )
        assert 'x-axis ["glm5.2", "gpt-oss-120b"]' in out

    def test_multiple_series_emit_multiple_bar_lines(self):
        out = grouped_bar_chart(
            "T",
            "y",
            ["a", "b"],
            [("first", [1, 2]), ("second", [3, 4])],
            y_max=4.0,
        )
        assert out.count("    bar [") == 2
        assert "bar [1, 2]" in out
        assert "bar [3, 4]" in out

    def test_y_max_defaults_to_largest_value(self):
        out = grouped_bar_chart("T", "y", ["a"], [("s", [7.0])])
        assert "0 --> 7" in out

    def test_series_length_mismatch_raises(self):
        with pytest.raises(ValueError, match="series 's' has 1 values, expected 2"):
            grouped_bar_chart("T", "y", ["a", "b"], [("s", [1.0])])

    def test_empty_categories_raises(self):
        with pytest.raises(ValueError, match="at least one category"):
            grouped_bar_chart("T", "y", [], [("s", [])])

    def test_empty_series_raises(self):
        with pytest.raises(ValueError, match="at least one series"):
            grouped_bar_chart("T", "y", ["a"], [])

    def test_quote_in_title_raises(self):
        with pytest.raises(ValueError, match="double quotes"):
            grouped_bar_chart('T "x"', "y", ["a"], [("s", [1.0])])

    def test_colors_emit_plot_color_palette_directive(self):
        out = grouped_bar_chart(
            "T",
            "y",
            ["a", "b"],
            [("baseline", [1.0, 2.0]), ("skill", [3.0, 4.0])],
            colors=["#9e9e9e", "#1f77b4"],
        )
        assert (
            '%%{init: {"themeVariables": {"xyChart": '
            '{"plotColorPalette": "#9e9e9e, #1f77b4"}}}%%' in out
        )
        assert out.index("%%{init:") < out.index("xychart-beta")

    def test_no_colors_omit_directive(self):
        out = grouped_bar_chart("T", "y", ["a"], [("s", [1.0])])
        assert "%%{init" not in out

    def test_color_count_mismatch_raises(self):
        with pytest.raises(ValueError, match="2 colors for 1 series"):
            grouped_bar_chart("T", "y", ["a"], [("s", [1.0])], colors=["#111111", "#222222"])
