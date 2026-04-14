# Claude Code Telemetry Monitoring

Self-hosted telemetry collection and offline HTML reports for Claude Code usage — token consumption, cost, sessions, lines of code, tool activity, and per-user velocity.

The stack is intentionally minimal: a single OpenTelemetry Collector captures OTLP metrics and logs to local JSONL files, and a Python CLI (`cctelemetry`) renders a self-contained HTML report on demand. No Grafana, no Prometheus, no Loki.

## Prerequisites

- Docker and Docker Compose (for the collector)
- Python 3.12+ and [`uv`](https://docs.astral.sh/uv/) (for the report CLI)
- jq (`sudo apt install jq`) — used by `scripts/setup-claude-settings.sh`

## Quick Start

```bash
make up
```

This does two things:

1. Configures `~/.claude/settings.json` so every Claude Code session sends telemetry to the local collector
2. Starts the OpenTelemetry Collector via Docker Compose (listening on `127.0.0.1:4317` / `4318`)

Use Claude Code for a while, then generate a report:

```bash
make report
```

The report is written to `./reports/<timestamp>-claude-code-report.html` and `./reports/latest.html` — open either in any browser.

## Usage

```
make up          Start the collector and configure Claude Code
make down        Stop the collector (data is preserved)
make status      Show collector status and data/report paths
make logs        Tail collector logs
make clean       Stop the collector and delete all volumes
make setup       Configure Claude Code settings only (no stack start)
make report      Generate the latest HTML usage report
make test-report Run unit tests for the report tool
```

## What Gets Captured

**Metrics** — token usage by model and type, cost in USD, session counts, lines of code by type, commits, PRs, active time, code edit decisions. Rendered in the report as headline KPIs, cost-by-model and tokens-by-type breakdowns, cost-over-time and sessions-over-time line charts, and a per-user velocity table.

**Events / logs** — user prompts, tool executions, API requests, API errors, tool permission decisions. Stored alongside metrics as OTLP JSONL. Prompt content is redacted unless detailed logging is enabled (see below).

## Architecture

```
Claude Code --OTLP--> OTel Collector --> ./data/metrics/*.jsonl
                                     --> ./data/logs/*.jsonl
                                                  |
                                       cctelemetry (DuckDB + Jinja2)
                                                  |
                                        ./reports/latest.html
```

The collector binds to `127.0.0.1:4317` (gRPC) and `127.0.0.1:4318` (HTTP) and runs as the host user so bind-mounted `./data` stays writable without root-owned files.

## Optional: Enable Detailed Logging

Add to the `env` block in `~/.claude/settings.json`:

```json
"OTEL_LOG_USER_PROMPTS": "1",
"OTEL_LOG_TOOL_DETAILS": "1"
```

## Data Retention

Raw telemetry lives on the host filesystem, not in Docker volumes:

- **Today's data** — plain JSONL under `./data/metrics/*.jsonl` and `./data/logs/*.jsonl` (tail-f-able, no compression). The collector rotates the active file daily.
- **Historical data** — each `make report` run compacts every `*.jsonl` whose date is strictly older than today into ZSTD Parquet (`*.parquet`), then deletes the JSONL. History is kept indefinitely — delete old Parquet files manually if you want to trim.
- Queries run against the union of `*.jsonl` (today) + `*.parquet` (history).

`make clean` stops the collector and removes Docker volumes, but leaves `./data/` on the host intact. Remove `./data/` by hand to wipe telemetry.

## Report CLI

`cctelemetry` is the offline report generator. It reads the JSONL + Parquet store written by the collector, runs a handful of DuckDB queries, and renders a single self-contained HTML file (inline CSS, inline SVG charts, no JavaScript).

### Configuration (env vars or CLI flags)

| Variable                    | Default            | CLI flag        |
|-----------------------------|--------------------|-----------------|
| `CLAUDE_REPORT_DATA_DIR`    | `./data`           | `--data-dir`    |
| `CLAUDE_REPORT_OUTPUT_DIR`  | `./reports`        | `--output-dir`  |
| `CLAUDE_REPORT_WINDOWS`     | `24h,7d,30d,all`   | `--windows`     |

### Install

With `uv` (recommended):

    uv sync --extra dev

With `pip`:

    python -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

### Test

    make test-report
