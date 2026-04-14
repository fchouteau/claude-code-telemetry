from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import duckdb

_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_SIGNAL_DIRS = ("metrics", "logs")


def _quote_path(p: object) -> str:
    """SQL-escape a filesystem path for use inside DuckDB string literals.

    DuckDB does not substitute parameters inside read_json_auto(?) / read_parquet(?) /
    COPY … TO ? — the '?' is treated as a glob wildcard rather than a placeholder.
    We therefore build the SQL string manually and escape any embedded single quotes
    by doubling them (standard SQL escaping).

    # Parameterized alternative (rejected by DuckDB for file-path arguments):
    # conn.execute("SELECT * FROM read_parquet(?)", [str(p)])
    """
    return "'" + str(p).replace("'", "''") + "'"


def _filename_date(path: Path) -> str | None:
    match = _DATE_RE.search(path.name)
    return match.group(1) if match else None


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def compact_stale(data_dir: str, *, today_iso: str | None = None) -> list[Path]:
    """Rewrite every JSONL in metrics/ and logs/ older than today to Parquet.

    Returns the list of newly created Parquet files.
    """
    root = Path(data_dir)
    cutoff = today_iso or _today_iso()
    rewritten: list[Path] = []

    for sub in _SIGNAL_DIRS:
        signal_dir = root / sub
        if not signal_dir.is_dir():
            continue
        for jsonl in sorted(signal_dir.glob("*.jsonl")):
            date = _filename_date(jsonl)
            if date is None or date >= cutoff:
                continue
            parquet = jsonl.with_suffix(".parquet")
            tmp = jsonl.with_suffix(".parquet.tmp")
            _rewrite(jsonl, tmp)
            _verify_row_count(jsonl, tmp)
            tmp.rename(parquet)
            jsonl.unlink()
            rewritten.append(parquet)

    return rewritten


def _rewrite(src: Path, dst: Path) -> None:
    conn = duckdb.connect(database=":memory:")
    try:
        conn.execute(
            f"COPY (SELECT * FROM read_json_auto({_quote_path(src)}, format='newline_delimited')) "
            f"TO {_quote_path(dst)} (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    finally:
        conn.close()


def _verify_row_count(src: Path, tmp: Path) -> None:
    with open(src) as f:
        src_rows = sum(1 for line in f if line.strip())
    conn = duckdb.connect(database=":memory:")
    try:
        row = conn.execute(f"SELECT count(*) FROM read_parquet({_quote_path(tmp)})").fetchone()
        assert row is not None
        dst_rows = row[0]
    finally:
        conn.close()

    if src_rows != dst_rows:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            f"compaction row-count mismatch for {src}: jsonl={src_rows} parquet={dst_rows}"
        )
