from __future__ import annotations

import re
from dataclasses import dataclass


_WINDOW_RE = re.compile(r"^(\d+)(h|d)$")


def _window_filter(window: str) -> str:
    """Return a SQL WHERE-clause fragment (no leading AND) for `ts`."""
    if window == "all":
        return "TRUE"
    match = _WINDOW_RE.match(window)
    if not match:
        raise ValueError(f"unsupported window: {window!r}")
    amount, unit = match.groups()
    unit_sql = {"h": "HOUR", "d": "DAY"}[unit]
    return f"ts >= now() - INTERVAL {amount} {unit_sql}"


def _scalar(store, sql: str) -> float | None:
    row = store.sql(sql).fetchone()
    if row is None or row[0] is None:
        return None
    return float(row[0])


@dataclass(frozen=True)
class HeadlineKpis:
    window: str
    cost_usd: float | None
    sessions: float | None
    tokens: float | None
    lines_of_code: float | None
    label: str | None = None


# Metric names below are a best-guess mapping from the legacy Prometheus
# counters. They'll be verified against real OTLP data in Task 16; if the
# report shows empty cells with non-empty `data/metrics/`, inspect the
# actual names via DuckDB and update these constants.
def headline_kpis(store, window: str) -> HeadlineKpis:
    where = _window_filter(window)
    cost = _scalar(
        store,
        f"SELECT sum(value) FROM metrics_events "
        f"WHERE name = 'claude_code.cost.usage' AND {where}",
    )
    sessions = _scalar(
        store,
        f"SELECT sum(value) FROM metrics_events "
        f"WHERE name = 'claude_code.session.count' AND {where}",
    )
    tokens = _scalar(
        store,
        f"SELECT sum(value) FROM metrics_events "
        f"WHERE name = 'claude_code.token.usage' AND {where}",
    )
    loc = _scalar(
        store,
        f"SELECT sum(value) FROM metrics_events "
        f"WHERE name = 'claude_code.lines_of_code.count' AND {where}",
    )
    return HeadlineKpis(
        window=window,
        cost_usd=cost,
        sessions=sessions,
        tokens=tokens,
        lines_of_code=loc,
    )


@dataclass(frozen=True)
class BreakdownRow:
    name: str
    value: float
    percent: float


@dataclass(frozen=True)
class Breakdown:
    label: str
    total: float
    rows: list[BreakdownRow]


def _breakdown(store, *, metric_name: str, label: str, window: str) -> Breakdown:
    where = _window_filter(window)
    rows_raw = store.sql(
        f"SELECT labels['{label}'] AS bucket, sum(value) AS total "
        f"FROM metrics_events "
        f"WHERE name = '{metric_name}' AND {where} "
        f"GROUP BY bucket "
        f"ORDER BY total DESC NULLS LAST"
    ).fetchall()

    rows_clean = [
        (bucket if bucket is not None else "(unknown)", float(total))
        for bucket, total in rows_raw
        if total is not None
    ]
    total = sum(v for _, v in rows_clean)
    rows = [
        BreakdownRow(
            name=name,
            value=value,
            percent=(value / total * 100.0) if total > 0 else 0.0,
        )
        for name, value in rows_clean
    ]
    return Breakdown(label=label, total=total, rows=rows)


def cost_by_model(store, window: str) -> Breakdown:
    return _breakdown(store, metric_name="claude_code.cost.usage", label="model", window=window)


def tokens_by_type(store, window: str) -> Breakdown:
    return _breakdown(store, metric_name="claude_code.token.usage", label="type", window=window)


def lines_of_code_by_type(store, window: str) -> Breakdown:
    return _breakdown(
        store,
        metric_name="claude_code.lines_of_code.count",
        label="type",
        window=window,
    )


@dataclass(frozen=True)
class TimeSeries:
    label: str
    points: list[tuple[int, float]]  # (epoch_seconds, value)


def _bucket_daily(store, *, metric_name: str, label: str, window: str) -> TimeSeries:
    where = _window_filter(window)
    rows = store.sql(
        f"SELECT CAST(ts AS DATE) AS day, sum(value) AS total "
        f"FROM metrics_events "
        f"WHERE name = '{metric_name}' AND {where} "
        f"GROUP BY day "
        f"ORDER BY day"
    ).fetchall()
    import datetime as _dt
    points = [
        (int(_dt.datetime(day.year, day.month, day.day, tzinfo=_dt.timezone.utc).timestamp()), float(total))
        for day, total in rows
        if total is not None
    ]
    return TimeSeries(label=label, points=points)


def cost_over_time(store, window: str) -> TimeSeries:
    return _bucket_daily(
        store,
        metric_name="claude_code.cost.usage",
        label="Cost (USD)",
        window=window,
    )


def sessions_over_time(store, window: str) -> TimeSeries:
    return _bucket_daily(
        store,
        metric_name="claude_code.session.count",
        label="Sessions",
        window=window,
    )
