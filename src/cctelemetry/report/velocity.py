from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cctelemetry.report.metrics import _window_filter


_USER_EXPR = "COALESCE(labels['user.email'], labels['user_email'])"


@dataclass(frozen=True)
class UserVelocity:
    user: str

    io_tokens: float
    cache_creation_tokens: float
    cache_read_tokens: float
    active_hour_count: int
    avg_io_tokens_per_hour: float
    peak_io_tokens_per_hour: float
    peak_hour_ts: int | None

    total_cost_usd: float
    cost_active_hour_count: int
    avg_cost_usd_per_hour: float
    peak_cost_usd_per_hour: float
    cost_peak_hour_ts: int | None


@dataclass(frozen=True)
class VelocitySummary:
    window: str
    users: list[UserVelocity]
    global_peak_io: UserVelocity | None
    global_peak_cost: UserVelocity | None


def user_velocity(store, window: str) -> VelocitySummary:
    where = _window_filter(window)
    token_rows = _run_token_query(store, where)
    cost_rows = _run_cost_query(store, where)
    users = _merge_rows(token_rows, cost_rows)
    users.sort(key=lambda u: u.avg_io_tokens_per_hour, reverse=True)
    global_peak_io = _pick_global_peak(users, lambda u: u.peak_io_tokens_per_hour)
    global_peak_cost = _pick_global_peak(users, lambda u: u.peak_cost_usd_per_hour)
    return VelocitySummary(
        window=window,
        users=users,
        global_peak_io=global_peak_io,
        global_peak_cost=global_peak_cost,
    )


def _run_token_query(store, where: str) -> dict[str, dict[str, Any]]:
    sql = f"""
    WITH tagged AS (
        SELECT {_USER_EXPR} AS user,
               CAST(ts AS TIMESTAMP) AS ts,
               CASE labels['type']
                   WHEN 'cacheRead'     THEN 'cache_read'
                   WHEN 'cacheCreation' THEN 'cache_creation'
                   ELSE 'io'
               END AS kind,
               value
        FROM metrics_events
        WHERE name = 'claude_code.token.usage' AND {where}
          AND {_USER_EXPR} IS NOT NULL
    ),
    hourly AS (
        SELECT user,
               date_trunc('hour', ts) AS hour,
               sum(value) FILTER (WHERE kind = 'io') AS io_tok
        FROM tagged
        GROUP BY user, hour
    ),
    rolling AS (
        SELECT user, ts,
               SUM(value) FILTER (WHERE kind = 'io') OVER (
                   PARTITION BY user
                   ORDER BY ts
                   RANGE BETWEEN INTERVAL 1 HOUR PRECEDING AND CURRENT ROW
               ) AS rolling_io
        FROM tagged
    ),
    totals AS (
        SELECT user,
               sum(value) FILTER (WHERE kind = 'io')             AS io_tokens,
               sum(value) FILTER (WHERE kind = 'cache_creation') AS cache_creation_tokens,
               sum(value) FILTER (WHERE kind = 'cache_read')     AS cache_read_tokens
        FROM tagged
        GROUP BY user
    ),
    hour_counts AS (
        SELECT user, count(*) FILTER (WHERE io_tok > 0) AS active_hour_count
        FROM hourly
        GROUP BY user
    ),
    peaks AS (
        SELECT user,
               max(rolling_io) AS peak_io,
               arg_max(ts, rolling_io) AS peak_ts
        FROM rolling
        WHERE rolling_io IS NOT NULL
        GROUP BY user
    )
    SELECT t.user,
           COALESCE(t.io_tokens, 0)             AS io_tokens,
           COALESCE(t.cache_creation_tokens, 0) AS cache_creation_tokens,
           COALESCE(t.cache_read_tokens, 0)     AS cache_read_tokens,
           COALESCE(h.active_hour_count, 0)     AS active_hour_count,
           COALESCE(p.peak_io, 0)               AS peak_io,
           p.peak_ts
    FROM totals t
    LEFT JOIN hour_counts h USING (user)
    LEFT JOIN peaks       p USING (user)
    """
    out: dict[str, dict[str, Any]] = {}
    for row in store.sql(sql).fetchall():
        user, io, cc, cr, ahc, peak_io, peak_ts = row
        out[user] = {
            "io_tokens": float(io or 0),
            "cache_creation_tokens": float(cc or 0),
            "cache_read_tokens": float(cr or 0),
            "active_hour_count": int(ahc or 0),
            "peak_io": float(peak_io or 0),
            "peak_ts": int(peak_ts.timestamp()) if peak_ts is not None else None,
        }
    return out


def _run_cost_query(store, where: str) -> dict[str, dict[str, Any]]:
    sql = f"""
    WITH tagged AS (
        SELECT {_USER_EXPR} AS user,
               CAST(ts AS TIMESTAMP) AS ts,
               value
        FROM metrics_events
        WHERE name = 'claude_code.cost.usage' AND {where}
          AND {_USER_EXPR} IS NOT NULL
    ),
    hourly AS (
        SELECT user, date_trunc('hour', ts) AS hour, sum(value) AS cost
        FROM tagged
        GROUP BY user, hour
    ),
    rolling AS (
        SELECT user, ts,
               SUM(value) OVER (
                   PARTITION BY user
                   ORDER BY ts
                   RANGE BETWEEN INTERVAL 1 HOUR PRECEDING AND CURRENT ROW
               ) AS rolling_cost
        FROM tagged
    ),
    totals AS (
        SELECT user, sum(value) AS total_cost_usd
        FROM tagged
        GROUP BY user
    ),
    hour_counts AS (
        SELECT user, count(*) FILTER (WHERE cost > 0) AS cost_active_hour_count
        FROM hourly
        GROUP BY user
    ),
    peaks AS (
        SELECT user,
               max(rolling_cost) AS peak_cost,
               arg_max(ts, rolling_cost) AS peak_ts
        FROM rolling
        WHERE rolling_cost IS NOT NULL
        GROUP BY user
    )
    SELECT t.user,
           COALESCE(t.total_cost_usd, 0)         AS total_cost_usd,
           COALESCE(h.cost_active_hour_count, 0) AS cost_active_hour_count,
           COALESCE(p.peak_cost, 0)              AS peak_cost,
           p.peak_ts
    FROM totals t
    LEFT JOIN hour_counts h USING (user)
    LEFT JOIN peaks       p USING (user)
    """
    out: dict[str, dict[str, Any]] = {}
    for row in store.sql(sql).fetchall():
        user, total, ahc, peak_cost, peak_ts = row
        out[user] = {
            "total_cost_usd": float(total or 0),
            "cost_active_hour_count": int(ahc or 0),
            "peak_cost": float(peak_cost or 0),
            "peak_ts": int(peak_ts.timestamp()) if peak_ts is not None else None,
        }
    return out


def _merge_rows(
    token_rows: dict[str, dict[str, Any]],
    cost_rows: dict[str, dict[str, Any]],
) -> list[UserVelocity]:
    all_users = set(token_rows) | set(cost_rows)
    users: list[UserVelocity] = []
    for user in all_users:
        t = token_rows.get(user, {})
        c = cost_rows.get(user, {})

        io_tokens = float(t.get("io_tokens", 0))
        active_hour_count = int(t.get("active_hour_count", 0))
        avg_io = (io_tokens / active_hour_count) if active_hour_count > 0 else 0.0

        total_cost = float(c.get("total_cost_usd", 0))
        cost_hour_count = int(c.get("cost_active_hour_count", 0))
        avg_cost = (total_cost / cost_hour_count) if cost_hour_count > 0 else 0.0

        users.append(
            UserVelocity(
                user=user,
                io_tokens=io_tokens,
                cache_creation_tokens=float(t.get("cache_creation_tokens", 0)),
                cache_read_tokens=float(t.get("cache_read_tokens", 0)),
                active_hour_count=active_hour_count,
                avg_io_tokens_per_hour=avg_io,
                peak_io_tokens_per_hour=float(t.get("peak_io", 0)),
                peak_hour_ts=t.get("peak_ts"),
                total_cost_usd=total_cost,
                cost_active_hour_count=cost_hour_count,
                avg_cost_usd_per_hour=avg_cost,
                peak_cost_usd_per_hour=float(c.get("peak_cost", 0)),
                cost_peak_hour_ts=c.get("peak_ts"),
            )
        )
    return users


def _pick_global_peak(users: list[UserVelocity], key) -> UserVelocity | None:
    candidates = [u for u in users if key(u) > 0]
    if not candidates:
        return None
    return max(candidates, key=key)
