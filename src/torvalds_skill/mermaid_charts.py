"""Mermaid chart emitters for generated markdown reports.

Reports are generated artifacts: charts must be emitted by the generator
scripts, never hand-added to the .md files. The emitted blocks use
xychart-beta, which renders on GitHub and in editor previews.
"""

from __future__ import annotations


def grouped_bar_chart(
    title: str,
    y_label: str,
    categories: list[str],
    series: list[tuple[str, list[float]]],
    y_max: float | None = None,
    colors: list[str] | None = None,
) -> str:
    """Emit a mermaid xychart-beta grouped bar chart as a fenced block.

    Args:
        title: Chart title. Must not contain double quotes (mermaid delimiter).
        y_label: Y-axis label. Must not contain double quotes.
        categories: Category names for the x-axis.
        series: (series name, values) pairs, one bar group per series. The
            name is not rendered — xychart has no legend, so callers must
            state the series order (or colors) in the surrounding markdown.
        y_max: Upper y-axis bound. Defaults to the largest value.
        colors: One hex color per series (e.g. ["#93c5fd", "#1f77b4"]).
            Without this, mermaid renders bars in a barely visible gray.

    Returns:
        A complete ```mermaid fenced block, ending with a newline.

    Raises:
        ValueError: If categories or series are empty, a series length does
            not match the categories, colors do not match the series count,
            or a title/label contains quotes.
    """
    if not categories:
        raise ValueError("grouped_bar_chart requires at least one category")
    if not series:
        raise ValueError("grouped_bar_chart requires at least one series")
    if '"' in title or '"' in y_label:
        raise ValueError("chart title and y-axis label must not contain double quotes")
    if colors is not None and len(colors) != len(series):
        raise ValueError(
            f"got {len(colors)} colors for {len(series)} series — one color per series"
        )

    all_values = [v for _name, values in series for v in values]
    if y_max is None:
        y_max = max(all_values, default=1.0) or 1.0

    lines = ["```mermaid"]
    if colors:
        palette = ", ".join(colors)
        lines.append(
            f'%%{{init: {{"themeVariables": {{"xyChart": {{"plotColorPalette": "{palette}"}}}}}}%%'
        )
    lines.extend(
        [
            "xychart-beta",
            f'    title "{title}"',
            "    x-axis [" + ", ".join(f'"{c}"' for c in categories) + "]",
            f'    y-axis "{y_label}" 0 --> {y_max:g}',
        ]
    )
    for name, values in series:
        if len(values) != len(categories):
            raise ValueError(
                f"series '{name}' has {len(values)} values, expected {len(categories)}"
            )
        lines.append("    bar [" + ", ".join(f"{v:g}" for v in values) + "]")
    lines.append("```")
    return "\n".join(lines) + "\n"
