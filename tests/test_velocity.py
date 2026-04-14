from pathlib import Path
import shutil

import pytest

from cctelemetry.report.store import Store
from cctelemetry.report.velocity import user_velocity


@pytest.fixture
def velocity_store(sample_data_dir: Path, fixtures_dir: Path) -> Store:
    shutil.copy(
        fixtures_dir / "metrics-velocity.jsonl",
        sample_data_dir / "metrics" / "2026-04-12.jsonl",
    )
    return Store(data_dir=str(sample_data_dir))


def _by_user(summary) -> dict:
    return {u.user: u for u in summary.users}


def test_io_tokens_exclude_cache(velocity_store: Store) -> None:
    by_user = _by_user(user_velocity(velocity_store, "all"))
    alice = by_user["alice@example.com"]

    assert alice.io_tokens == 16000
    assert alice.cache_creation_tokens == 600
    assert alice.cache_read_tokens == 10000


def test_avg_uses_active_hour_count(velocity_store: Store) -> None:
    by_user = _by_user(user_velocity(velocity_store, "all"))

    assert by_user["alice@example.com"].active_hour_count == 3
    assert by_user["alice@example.com"].avg_io_tokens_per_hour == pytest.approx(16000 / 3)

    assert by_user["bob@example.com"].active_hour_count == 2
    assert by_user["bob@example.com"].avg_io_tokens_per_hour == pytest.approx(500.0)


def test_active_hour_count_excludes_cache_only_hours(velocity_store: Store) -> None:
    by_user = _by_user(user_velocity(velocity_store, "all"))
    bob = by_user["bob@example.com"]

    # Bob's 13:00 slot has only cacheRead (no I/O) — it must not count.
    assert bob.active_hour_count == 2
    assert bob.cache_read_tokens == 1000


def test_rolling_peak_straddles_hour_boundary(velocity_store: Store) -> None:
    by_user = _by_user(user_velocity(velocity_store, "all"))
    straddle = by_user["straddle@example.com"]

    # 5k tokens at 10:45 + 5k tokens at 11:15 are 30 minutes apart,
    # so the rolling 1h window at 11:15 contains both.
    # Calendar-hour bucketing would give max(5000, 5000) = 5000; rolling gives 10000.
    assert straddle.peak_io_tokens_per_hour == 10000


def test_alice_rolling_peak_equals_calendar_peak(velocity_store: Store) -> None:
    # Alice's points are 2h apart (09:00, 11:00, 13:00), so no rolling overlap.
    # Rolling peak == single-hour peak == hour 11:00 which has input+output = 10000.
    alice = _by_user(user_velocity(velocity_store, "all"))["alice@example.com"]
    assert alice.peak_io_tokens_per_hour == 10000


def test_peak_geq_avg_always(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")
    for u in summary.users:
        assert u.peak_io_tokens_per_hour >= u.avg_io_tokens_per_hour, (
            f"peak < avg for {u.user}: peak={u.peak_io_tokens_per_hour}, "
            f"avg={u.avg_io_tokens_per_hour}"
        )


def test_global_peak_io_ignores_cache_only_users(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")

    # ghost@example.com has 50000 cacheRead tokens but zero I/O tokens
    # and must not win global_peak_io.
    assert summary.global_peak_io is not None
    assert summary.global_peak_io.user != "ghost@example.com"
    # Alice is the highest single-hour I/O producer among real users (10000 at 11:00).
    assert summary.global_peak_io.user == "alice@example.com"
    assert summary.global_peak_io.peak_io_tokens_per_hour == 10000


def test_user_email_underscore_label_coalesces(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")
    by_user = _by_user(summary)

    # coalesce@example.com appears in two batches: one with user.email (dot, 1000 output),
    # one with user_email (underscore, 2000 output). They must roll up under the same user.
    assert "coalesce@example.com" in by_user
    coalesce = by_user["coalesce@example.com"]
    assert coalesce.io_tokens == 3000
    assert coalesce.active_hour_count == 2  # hours 10 and 11


def test_cost_velocity_per_user(velocity_store: Store) -> None:
    by_user = _by_user(user_velocity(velocity_store, "all"))
    alice = by_user["alice@example.com"]

    assert alice.total_cost_usd == pytest.approx(1.60)
    assert alice.cost_active_hour_count == 3
    assert alice.avg_cost_usd_per_hour == pytest.approx(1.60 / 3)
    # Alice's points are 2h apart → rolling peak equals the hour-11 point: $0.80.
    assert alice.peak_cost_usd_per_hour == pytest.approx(0.80)


def test_global_peak_cost_independent_of_tokens(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")

    # bigspender has $5.00 in one hour (peak cost) but only 20 I/O tokens.
    # alice has peak cost $0.80. bigspender must win global_peak_cost.
    assert summary.global_peak_cost is not None
    assert summary.global_peak_cost.user == "bigspender@example.com"
    assert summary.global_peak_cost.peak_cost_usd_per_hour == pytest.approx(5.00)

    # Sanity: bigspender does NOT win global_peak_io (alice wins with 10000).
    assert summary.global_peak_io is not None
    assert summary.global_peak_io.user == "alice@example.com"


def test_empty_window_returns_no_users(velocity_store: Store) -> None:
    # 1h window excludes the 2026-04-12 fixture timestamps.
    summary = user_velocity(velocity_store, "1h")
    assert summary.users == []
    assert summary.global_peak_io is None
    assert summary.global_peak_cost is None
