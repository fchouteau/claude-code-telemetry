from __future__ import annotations

import io
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")  # noqa: E402 — must be set before pyplot import
import matplotlib.pyplot as plt  # noqa: E402

from .metrics import Breakdown, TimeSeries


def _empty_svg(title: str) -> str:
    fig, ax = plt.subplots(figsize=(6, 2))
    ax.text(0.5, 0.5, "no data", ha="center", va="center", fontsize=14, color="#888")
    ax.set_axis_off()
    ax.set_title(title)
    return _to_svg(fig)


def _to_svg(fig) -> str:
    buf = io.StringIO()
    try:
        fig.savefig(buf, format="svg", bbox_inches="tight", metadata={"Date": None})
    finally:
        plt.close(fig)
    raw = buf.getvalue()
    # Strip XML declaration / DOCTYPE so the string starts with <svg>
    # (required for inline embedding in HTML5).
    start = raw.find("<svg")
    return raw[start:] if start >= 0 else raw


def horizontal_bar_svg(breakdown: Breakdown, *, title: str, unit: str) -> str:
    if not breakdown.rows:
        return _empty_svg(title)

    names = [row.name for row in breakdown.rows]
    values = [row.value for row in breakdown.rows]

    fig, ax = plt.subplots(figsize=(8, max(2.0, 0.5 * len(names) + 1)))
    ax.barh(names, values, color="#4c78a8")
    ax.invert_yaxis()
    ax.set_xlabel(unit)
    ax.set_title(title)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    return _to_svg(fig)


def line_chart_svg(series: TimeSeries, *, title: str) -> str:
    if not series.points:
        return _empty_svg(title)

    timestamps = [datetime.fromtimestamp(ts, tz=timezone.utc) for ts, _ in series.points]
    values = [v for _, v in series.points]

    fig, ax = plt.subplots(figsize=(8, 3))
    ax.plot(timestamps, values, marker="o", color="#4c78a8")  # pyright: ignore[reportArgumentType]
    ax.set_ylabel(series.label)
    ax.set_title(title)
    fig.autofmt_xdate()
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    return _to_svg(fig)
