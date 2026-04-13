# claude-report

On-demand HTML usage reports for Claude Code telemetry. Reads OTLP metric and log files written by the OpenTelemetry Collector, compacts them to Parquet, queries them with DuckDB, and writes a single self-contained HTML file.

## Run

From the repo root:

    make report

Produces `./reports/<timestamp>-claude-code-report.html` and updates `./reports/latest.html`. Open in any browser — the file inlines everything (CSS, SVG charts) and uses no JavaScript.

## How storage works

- The OTel Collector writes today's data to `./data/metrics/*.jsonl` and `./data/logs/*.jsonl` (plain JSONL, tail-f-able, no compression).
- Each `make report` run compacts every `*.jsonl` file whose date is strictly older than today into `*.parquet` (ZSTD), then deletes the JSONL.
- Queries run against the union of `*.jsonl` (today) + `*.parquet` (history).

## Configuration (env vars or CLI flags)

| Variable                    | Default            | CLI flag        |
|-----------------------------|--------------------|-----------------|
| `CLAUDE_REPORT_DATA_DIR`    | `../data`          | `--data-dir`    |
| `CLAUDE_REPORT_OUTPUT_DIR`  | `../reports`       | `--output-dir`  |
| `CLAUDE_REPORT_WINDOWS`     | `24h,7d,30d,all`   | `--windows`     |

## Install

With `uv` (recommended):

    cd report
    uv sync --extra dev

With `pip`:

    cd report
    python -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

## Test

    make test-report
