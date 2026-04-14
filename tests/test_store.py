import shutil
from pathlib import Path

from cctelemetry.report.store import open_store


def _copy_fixture(fixtures_dir: Path, sample_data_dir: Path, name: str, dest_subdir: str, dest_name: str) -> None:
    dest = sample_data_dir / dest_subdir / dest_name
    shutil.copy(fixtures_dir / name, dest)


def test_metrics_events_view_unnests_cost_rows(sample_data_dir, fixtures_dir):
    _copy_fixture(fixtures_dir, sample_data_dir, "metrics-sample.jsonl", "metrics", "2026-04-12.jsonl")

    with open_store(str(sample_data_dir)) as store:
        rows = store.sql(
            "SELECT name, labels['model'] AS model, value "
            "FROM metrics_events WHERE name = 'claude_code.cost.usage' ORDER BY value DESC"
        ).fetchall()

    assert rows == [
        ("claude_code.cost.usage", "claude-opus-4-6", 30.0),
        ("claude_code.cost.usage", "claude-sonnet-4-6", 10.0),
    ]


def test_metrics_events_view_handles_asint_data_points(sample_data_dir, fixtures_dir):
    _copy_fixture(fixtures_dir, sample_data_dir, "metrics-sample.jsonl", "metrics", "2026-04-12.jsonl")

    with open_store(str(sample_data_dir)) as store:
        rows = store.sql(
            "SELECT value FROM metrics_events WHERE name = 'claude_code.session.count'"
        ).fetchall()

    assert rows == [(7.0,)]


def test_metrics_events_view_is_empty_when_no_files(sample_data_dir):
    with open_store(str(sample_data_dir)) as store:
        count = store.sql("SELECT count(*) FROM metrics_events").fetchone()[0]

    assert count == 0


def test_logs_events_view_unnests_attributes(sample_data_dir, fixtures_dir):
    _copy_fixture(fixtures_dir, sample_data_dir, "logs-sample.jsonl", "logs", "2026-04-12.jsonl")

    with open_store(str(sample_data_dir)) as store:
        rows = store.sql(
            "SELECT severity, body, attributes['tool'] AS tool FROM logs_events"
        ).fetchall()

    assert rows == [("INFO", "tool decision: allow", "bash")]


def test_store_is_context_manager(sample_data_dir):
    import pytest
    store = open_store(str(sample_data_dir))
    with store as opened:
        assert opened is store
    with pytest.raises(Exception):
        store.sql("SELECT 1").fetchone()
