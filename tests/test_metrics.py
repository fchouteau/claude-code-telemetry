import shutil

import pytest

from cctelemetry.report.metrics import HeadlineKpis, headline_kpis
from cctelemetry.report.store import open_store


@pytest.fixture
def store_with_metrics(sample_data_dir, fixtures_dir):
    shutil.copy(
        fixtures_dir / "metrics-sample.jsonl",
        sample_data_dir / "metrics" / "2026-04-12.jsonl",
    )
    with open_store(str(sample_data_dir)) as s:
        yield s


def test_headline_kpis_all_window_sums_every_row(store_with_metrics):
    result = headline_kpis(store_with_metrics, window="all")

    assert isinstance(result, HeadlineKpis)
    assert result.window == "all"
    assert result.cost_usd == 40.0  # 30 + 10 from the fixture
    assert result.sessions == 7.0


def test_headline_kpis_returns_none_for_empty(sample_data_dir):
    with open_store(str(sample_data_dir)) as store:
        result = headline_kpis(store, window="24h")

    assert result.cost_usd is None
    assert result.sessions is None
    assert result.tokens is None
    assert result.lines_of_code is None


def test_headline_kpis_24h_filters_out_ancient_rows(store_with_metrics):
    # The fixture uses 2026-04-12 timestamps; "24h" from "now" (real time)
    # will almost certainly exclude them, so the sum should be None or 0.
    result = headline_kpis(store_with_metrics, window="24h")

    assert result.cost_usd in (None, 0.0)


from cctelemetry.report.metrics import Breakdown, BreakdownRow, cost_by_model


def test_cost_by_model_returns_sorted_rows_with_percentages(store_with_metrics):
    result = cost_by_model(store_with_metrics, window="all")

    assert isinstance(result, Breakdown)
    assert result.label == "model"
    assert result.total == 40.0
    assert result.rows == [
        BreakdownRow(name="claude-opus-4-6", value=30.0, percent=75.0),
        BreakdownRow(name="claude-sonnet-4-6", value=10.0, percent=25.0),
    ]


def test_breakdown_handles_empty(sample_data_dir):
    with open_store(str(sample_data_dir)) as store:
        result = cost_by_model(store, window="all")

    assert result.total == 0.0
    assert result.rows == []


from cctelemetry.report.metrics import TimeSeries, cost_over_time


def test_cost_over_time_returns_daily_points(store_with_metrics):
    series = cost_over_time(store_with_metrics, window="all")

    assert isinstance(series, TimeSeries)
    assert series.label == "Cost (USD)"
    # Fixture has one day of data (2024-04-12) with 40.0 total — one bucket expected.
    assert len(series.points) >= 1


def test_time_series_empty(sample_data_dir):
    with open_store(str(sample_data_dir)) as store:
        series = cost_over_time(store, window="30d")

    assert series.points == []
