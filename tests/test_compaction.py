from pathlib import Path

from cctelemetry.report.compaction import compact_stale


def _seed(dirpath: Path, name: str, content: str) -> Path:
    p = dirpath / name
    p.write_text(content)
    return p


def _sample_line() -> str:
    # Minimal single-point metric batch — just enough for DuckDB to parse.
    return (
        '{"resourceMetrics":[{"resource":{"attributes":[]},"scopeMetrics":[{"scope":{"name":"x"},'
        '"metrics":[{"name":"m","sum":{"dataPoints":[{"attributes":[],'
        '"timeUnixNano":"1712923200000000000","asDouble":1.0}],"aggregationTemporality":2,'
        '"isMonotonic":true}}]}]}]}\n'
    )


def test_compact_stale_rewrites_old_jsonl_to_parquet(tmp_path: Path):
    metrics_dir = tmp_path / "metrics"
    metrics_dir.mkdir()
    old = _seed(metrics_dir, "2026-04-10.jsonl", _sample_line())
    today = _seed(metrics_dir, "2026-04-12.jsonl", _sample_line())

    compact_stale(str(tmp_path), today_iso="2026-04-12")

    assert not old.exists()
    assert (metrics_dir / "2026-04-10.parquet").exists()
    assert today.exists(), "today's JSONL must be untouched"


def test_compact_stale_is_idempotent(tmp_path: Path):
    metrics_dir = tmp_path / "metrics"
    metrics_dir.mkdir()
    _seed(metrics_dir, "2026-04-10.jsonl", _sample_line())

    compact_stale(str(tmp_path), today_iso="2026-04-12")
    # Second run — no stale JSONL left, should be a no-op.
    compact_stale(str(tmp_path), today_iso="2026-04-12")

    assert (metrics_dir / "2026-04-10.parquet").exists()
    assert not (metrics_dir / "2026-04-10.jsonl").exists()


def test_compact_stale_handles_both_signal_dirs(tmp_path: Path):
    for sub in ("metrics", "logs"):
        (tmp_path / sub).mkdir()
        _seed(tmp_path / sub, "2026-04-10.jsonl", _sample_line())

    compact_stale(str(tmp_path), today_iso="2026-04-12")

    assert (tmp_path / "metrics" / "2026-04-10.parquet").exists()
    assert (tmp_path / "logs" / "2026-04-10.parquet").exists()


def test_compact_stale_leaves_today_alone(tmp_path: Path):
    metrics_dir = tmp_path / "metrics"
    metrics_dir.mkdir()
    today = _seed(metrics_dir, "2026-04-12.jsonl", _sample_line())

    compact_stale(str(tmp_path), today_iso="2026-04-12")

    assert today.exists()
    assert not (metrics_dir / "2026-04-12.parquet").exists()


def test_compact_stale_no_data_dir_is_noop(tmp_path: Path):
    # Empty data dir with no subdirs — should not raise.
    compact_stale(str(tmp_path), today_iso="2026-04-12")


def test_compact_stale_preserves_multi_line_row_counts(tmp_path: Path):
    metrics_dir = tmp_path / "metrics"
    metrics_dir.mkdir()
    # Three lines in the source JSONL.
    content = _sample_line() + _sample_line() + _sample_line()
    _seed(metrics_dir, "2026-04-10.jsonl", content)

    compact_stale(str(tmp_path), today_iso="2026-04-12")

    parquet = metrics_dir / "2026-04-10.parquet"
    assert parquet.exists()
    # Read the Parquet back with DuckDB and assert the row count.
    import duckdb
    conn = duckdb.connect(":memory:")
    row = conn.execute(f"SELECT count(*) FROM read_parquet(?)", [str(parquet)]).fetchone()
    assert row is not None
    assert row[0] == 3
    conn.close()


def test_compact_stale_skips_files_without_date_in_name(tmp_path: Path):
    metrics_dir = tmp_path / "metrics"
    metrics_dir.mkdir()
    # "current.jsonl" has no date — should be ignored.
    weird = _seed(metrics_dir, "current.jsonl", _sample_line())
    # Control: a proper dated file that SHOULD be compacted.
    _seed(metrics_dir, "2026-04-10.jsonl", _sample_line())

    compact_stale(str(tmp_path), today_iso="2026-04-12")

    assert weird.exists(), "undated file must not be touched"
    assert not (metrics_dir / "current.parquet").exists()
    assert (metrics_dir / "2026-04-10.parquet").exists()
