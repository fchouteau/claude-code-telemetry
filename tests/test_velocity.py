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


def test_user_velocity_per_user_averages(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")
    by_user = {u.user: u for u in summary.users}

    assert by_user["alice@example.com"].total_tokens == 70000
    assert by_user["alice@example.com"].active_hours == pytest.approx(2.0)
    assert by_user["alice@example.com"].tokens_per_hour == pytest.approx(35000.0)

    assert by_user["bob@example.com"].total_tokens == 15000
    assert by_user["bob@example.com"].tokens_per_hour == pytest.approx(15000.0)


def test_user_velocity_peak_hour(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")
    by_user = {u.user: u for u in summary.users}

    assert by_user["alice@example.com"].peak_tokens_per_hour == 40000
    assert by_user["bob@example.com"].peak_tokens_per_hour == 5000


def test_user_velocity_global_peak(velocity_store: Store) -> None:
    summary = user_velocity(velocity_store, "all")
    assert summary.global_peak is not None
    assert summary.global_peak.user == "alice@example.com"
    assert summary.global_peak.peak_tokens_per_hour == 40000


def test_user_velocity_empty_window(velocity_store: Store) -> None:
    # Short window excludes the 2026-04-12 fixture timestamps
    summary = user_velocity(velocity_store, "1h")
    assert summary.users == []
    assert summary.global_peak is None
