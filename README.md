# Claude Code Telemetry Monitoring

Self-hosted observability for Claude Code usage — token consumption, costs, tool usage, and session events.

## Prerequisites

- Docker and Docker Compose
- jq (`sudo apt install jq`)

## Quick Start

```bash
make up
```

This does two things:

1. Configures `~/.claude/settings.json` so every Claude Code session sends telemetry to the local collector
2. Starts the Docker Compose stack (OTel Collector, Prometheus, Loki, Grafana)

Open Grafana at **http://localhost:3000** — no login required.

## Usage

```
make up       Start the stack and configure Claude Code
make down     Stop the stack (data is preserved)
make status   Show service status and URLs
make logs     Tail all service logs
make clean    Stop the stack and delete all data
make setup    Configure Claude Code settings only (no stack start)
```

## What Gets Monitored

**Metrics** (Prometheus) — token usage by model and type, cost in USD, sessions, lines of code, commits, PRs, active time, code edit decisions.

**Events** (Loki) — user prompts, tool executions, API requests, API errors, tool permission decisions. Prompt content is redacted by default.

## Architecture

```
Claude Code --> OTel Collector --> Prometheus (metrics)
                               --> Loki (events/logs)
                                        |
                                     Grafana
```

All services run locally with ports bound to `127.0.0.1`.

## Exploring Events in Loki

In Grafana, go to **Explore > Loki** and run:

```
{service_name="claude-code"}
```

## Optional: Enable Detailed Logging

Add to the `env` block in `~/.claude/settings.json`:

```json
"OTEL_LOG_USER_PROMPTS": "1",
"OTEL_LOG_TOOL_DETAILS": "1"
```

## Data Retention

- Prometheus: 200 hours (~8 days)
- Loki: 720 hours (30 days)

Data persists across restarts in Docker volumes. Use `make clean` to wipe everything.
