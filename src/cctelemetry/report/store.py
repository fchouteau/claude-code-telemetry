from __future__ import annotations

from pathlib import Path
from typing import List

import duckdb


def _build_raw_cte(jsonl_glob: str, parquet_glob: str, has_jsonl: bool, has_parquet: bool) -> str:
    """Build the raw CTE SQL, including only arms that have matching files."""
    arms: List[str] = []

    if has_jsonl:
        arms.append(
            f"    SELECT * FROM read_json_auto(\n"
            f"        '{jsonl_glob}',\n"
            f"        format='newline_delimited',\n"
            f"        union_by_name=true,\n"
            f"        ignore_errors=true\n"
            f"    )"
        )

    if has_parquet:
        arms.append(
            f"    SELECT * FROM read_parquet(\n"
            f"        '{parquet_glob}',\n"
            f"        union_by_name=true\n"
            f"    )"
        )

    if not arms:
        return "    SELECT NULL AS _empty WHERE 1=0"

    return "\n    UNION ALL BY NAME\n".join(arms)


def _metrics_view_sql(
    jsonl_glob: str,
    parquet_glob: str,
    has_jsonl: bool,
    has_parquet: bool,
    backfill_glob: str = "",
    has_backfill: bool = False,
) -> str:
    raw_cte = _build_raw_cte(jsonl_glob, parquet_glob, has_jsonl, has_parquet)

    if not has_jsonl and not has_parquet and not has_backfill:
        return """
CREATE OR REPLACE VIEW metrics_events AS
SELECT
    CAST(NULL AS TIMESTAMPTZ) AS ts,
    CAST(NULL AS VARCHAR) AS name,
    MAP([], []) AS labels,
    CAST(NULL AS DOUBLE) AS value
WHERE 1=0
"""

    arms: List[str] = []
    if has_jsonl or has_parquet:
        arms.append(f"""
WITH raw AS (
{raw_cte}
)
SELECT
    to_timestamp(CAST(dp.timeUnixNano AS BIGINT) / 1000000000) AS ts,
    m.name AS name,
    MAP(
        list_transform(dp.attributes, x -> x.key),
        list_transform(dp.attributes, x -> x.value.stringValue)
    ) AS labels,
    COALESCE(
        CAST(json_extract(to_json(dp), '$.asDouble') AS DOUBLE),
        CAST(json_extract(to_json(dp), '$.asInt') AS DOUBLE)
    ) AS value
FROM raw,
    UNNEST(raw.resourceMetrics) AS u1(rm),
    UNNEST(rm.scopeMetrics) AS u2(sm),
    UNNEST(sm.metrics) AS u3(m),
    UNNEST(m.sum.dataPoints) AS u4(dp)
""")
    if has_backfill:
        arms.append(f"""
SELECT
    ts::TIMESTAMPTZ AS ts,
    name,
    labels,
    value
FROM read_parquet('{backfill_glob}')
""")

    body = "\nUNION ALL\n".join(arms)
    return f"""
CREATE OR REPLACE VIEW metrics_events AS
{body}
"""


def _logs_view_sql(jsonl_glob: str, parquet_glob: str, has_jsonl: bool, has_parquet: bool) -> str:
    raw_cte = _build_raw_cte(jsonl_glob, parquet_glob, has_jsonl, has_parquet)

    if not has_jsonl and not has_parquet:
        return """
CREATE OR REPLACE VIEW logs_events AS
SELECT
    CAST(NULL AS TIMESTAMPTZ) AS ts,
    CAST(NULL AS VARCHAR) AS severity,
    CAST(NULL AS VARCHAR) AS body,
    MAP([], []) AS attributes
WHERE 1=0
"""

    return f"""
CREATE OR REPLACE VIEW logs_events AS
WITH raw AS (
{raw_cte}
)
SELECT
    to_timestamp(
        CAST(
            COALESCE(
                json_extract_string(to_json(lr), '$.timeUnixNano'),
                json_extract_string(to_json(lr), '$.observedTimeUnixNano')
            )
        AS BIGINT) / 1000000000
    ) AS ts,
    json_extract_string(to_json(lr), '$.severityText') AS severity,
    json_extract_string(to_json(lr), '$.body.stringValue') AS body,
    MAP(
        list_transform(lr.attributes, x -> x.key),
        list_transform(lr.attributes, x -> x.value.stringValue)
    ) AS attributes
FROM raw,
    UNNEST(raw.resourceLogs) AS u1(rl),
    UNNEST(rl.scopeLogs) AS u2(sl),
    UNNEST(sl.logRecords) AS u3(lr)
"""


class Store:
    def __init__(self, data_dir: str) -> None:
        root = Path(data_dir)
        if not root.exists():
            raise RuntimeError(f"data directory does not exist: {root}")

        self._conn = duckdb.connect(database=":memory:")

        metrics_dir = root / "metrics"
        logs_dir = root / "logs"

        metrics_jsonl_glob = str(metrics_dir / "*.jsonl")
        metrics_parquet_glob = str(metrics_dir / "*.parquet")
        metrics_backfill_glob = str(metrics_dir / "backfill-*.parquet")
        logs_jsonl_glob = str(logs_dir / "*.jsonl")
        logs_parquet_glob = str(logs_dir / "*.parquet")

        has_metrics_jsonl = metrics_dir.exists() and any(metrics_dir.glob("*.jsonl"))
        has_metrics_parquet = metrics_dir.exists() and any(metrics_dir.glob("*.parquet"))
        has_metrics_backfill = metrics_dir.exists() and any(metrics_dir.glob("backfill-*.parquet"))
        has_logs_jsonl = logs_dir.exists() and any(logs_dir.glob("*.jsonl"))
        has_logs_parquet = logs_dir.exists() and any(logs_dir.glob("*.parquet"))

        self._conn.execute(
            _metrics_view_sql(
                metrics_jsonl_glob,
                metrics_parquet_glob,
                has_metrics_jsonl,
                has_metrics_parquet,
                metrics_backfill_glob,
                has_metrics_backfill,
            )
        )
        self._conn.execute(
            _logs_view_sql(
                logs_jsonl_glob,
                logs_parquet_glob,
                has_logs_jsonl,
                has_logs_parquet,
            )
        )

    def sql(self, query: str):
        return self._conn.sql(query)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def open_store(data_dir: str) -> Store:
    return Store(data_dir)
