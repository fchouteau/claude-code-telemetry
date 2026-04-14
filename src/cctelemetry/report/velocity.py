from __future__ import annotations

from dataclasses import dataclass

from cctelemetry.report.metrics import _window_filter


@dataclass(frozen=True)
class UserVelocity:
    user: str                      # user.email, or "(unknown)"
    total_tokens: float
    active_hours: float            # from claude_code.active_time.total seconds
    tokens_per_hour: float         # total_tokens / active_hours (0 if denom is 0)
    peak_tokens_per_hour: float    # highest 1-calendar-hour bucket
    peak_hour_ts: int | None       # epoch seconds of the peak bucket


@dataclass(frozen=True)
class VelocitySummary:
    window: str
    users: list[UserVelocity]
    global_peak: UserVelocity | None  # row with the highest peak_tokens_per_hour


_USER_LABEL = "labels['user.email']"


def user_velocity(store, window: str) -> VelocitySummary:
    where = _window_filter(window)

    totals = store.sql(
        f"SELECT COALESCE({_USER_LABEL}, '(unknown)') AS user, "
        f"sum(value) AS tokens "
        f"FROM metrics_events "
        f"WHERE name = 'claude_code.token.usage' AND {where} "
        f"GROUP BY user"
    ).fetchall()

    active_rows = store.sql(
        f"SELECT COALESCE({_USER_LABEL}, '(unknown)') AS user, "
        f"sum(value) AS seconds "
        f"FROM metrics_events "
        f"WHERE name = 'claude_code.active_time.total' AND {where} "
        f"GROUP BY user"
    ).fetchall()
    active_by_user = {user: float(sec or 0) for user, sec in active_rows}

    peak_rows = store.sql(
        f"""
        WITH hourly AS (
            SELECT COALESCE({_USER_LABEL}, '(unknown)') AS user,
                   date_trunc('hour', CAST(ts AS TIMESTAMP)) AS hour,
                   sum(value) AS tokens
            FROM metrics_events
            WHERE name = 'claude_code.token.usage' AND {where}
            GROUP BY user, hour
        )
        SELECT user, hour, tokens
        FROM hourly
        QUALIFY row_number() OVER (PARTITION BY user ORDER BY tokens DESC) = 1
        """
    ).fetchall()
    peak_by_user = {
        user: (float(tokens or 0), int(hour.timestamp()) if hour is not None else None)
        for user, hour, tokens in peak_rows
    }

    users: list[UserVelocity] = []
    for user, tokens in totals:
        total_tokens = float(tokens or 0)
        seconds = active_by_user.get(user, 0.0)
        active_hours = seconds / 3600.0
        tph = (total_tokens / active_hours) if active_hours > 0 else 0.0
        peak_tokens, peak_ts = peak_by_user.get(user, (0.0, None))
        users.append(
            UserVelocity(
                user=user,
                total_tokens=total_tokens,
                active_hours=active_hours,
                tokens_per_hour=tph,
                peak_tokens_per_hour=peak_tokens,
                peak_hour_ts=peak_ts,
            )
        )

    users.sort(key=lambda u: u.tokens_per_hour, reverse=True)
    global_peak = max(users, key=lambda u: u.peak_tokens_per_hour, default=None)
    return VelocitySummary(window=window, users=users, global_peak=global_peak)
