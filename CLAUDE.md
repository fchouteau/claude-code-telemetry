# Claude Code Telemetry Monitoring

Self-hosted telemetry collection and offline HTML reporting for Claude Code
usage. A single OpenTelemetry Collector (run via Docker Compose) writes OTLP
metrics and logs to JSONL files under `./data/`. The `cctelemetry` Python CLI
compacts stale JSONL into ZSTD Parquet, queries the union with DuckDB, and
renders a self-contained HTML report under `./reports/`. There is no Grafana,
Prometheus, or Loki — reports are generated on demand.

## Interaction Rules

- **Clarify before exploring.** Before starting implementation or codebase exploration, ask up to 3 clarifying questions to confirm scope and approach. Do not immediately dive into exploration or launch parallel agents without user confirmation.
- **Resume from artifacts.** When resuming work or referencing prior sessions, read the relevant session log or plan document from `agents/session-logs/` first rather than asking the user to re-explain context.

## Workflow Rules

- **No automatic commits** unless explicitly asked. When the user explicitly asks to commit:
  - Use [gitmoji](https://gitmoji.dev) convention for commit messages.
  - Never add Claude as co-author (no `Co-Authored-By` trailer).
- **Persist agent artifacts.** All design, planning, and review documents are saved at `agents/session-logs/` with the naming convention `{YYYY-MM-DD}-{name}-{stage}.md`. The stages follow this lifecycle:
  1. `{date}-{name}-design.md` — brainstorm / design exploration
  2. `{date}-{name}-plan.md` — concrete implementation plan
  3. `{date}-{name}-report.md` — implementation report
  4. `{date}-{name}-review.md` — code review and verification

  Never execute a plan that has not been written to disk first.
- **Reference specs.** Key design documents may be promoted to `docs/specs/` by the user for long-term reference.
- **Extended thinking.** Use ultrathink during design, planning, and review stages.
- **Model selection.** When dispatching subagents:
  - Exploration and search subagents (Explore, general-purpose codebase searches): use `model: "sonnet"`
  - Implementation subagents (subagent-driven-development implementers): use `model: "sonnet"`
  - Review subagents (spec reviewers, code quality reviewers): use `model: "opus"`
  - Brainstorming, writing plans, and requesting code review should run on Opus. Remind the user to switch if the session is not on Opus.
- **Explicit stage transitions.** After completing any stage, present the user with options before proceeding. Never auto-transition between stages.

## Skill Integration

When superpowers skills are active, they govern the design > plan > execute > review workflow. The following overrides ensure skills respect this project's conventions.

### Stage-to-Skill Mapping

| Stage  | Skill                                | Output                                              |
|--------|--------------------------------------|-----------------------------------------------------|
| design | `superpowers:brainstorming`          | `agents/session-logs/{date}-{name}-design.md`    |
| plan   | `superpowers:writing-plans`          | `agents/session-logs/{date}-{name}-plan.md`      |
| report | `superpowers:executing-plans`        | `agents/session-logs/{date}-{name}-report.md`    |
| review | `superpowers:requesting-code-review` | `agents/session-logs/{date}-{name}-review.md`    |

### Skill Overrides

- **No automatic commits** unless explicitly asked. When the user explicitly asks to commit:
  - Use [gitmoji](https://gitmoji.dev) convention for commit messages.
  - Never add Claude as co-author (no `Co-Authored-By` trailer).
  - Skip all automatic `git commit` steps in skill checklists.
- **Artifact location.** Save all artifacts to `agents/session-logs/`, never to `docs/superpowers/` or `.claude/plans/`.
- **Extended thinking.** Use ultrathink during design, planning, and review stages.
- **Model selection.** When dispatching subagents:
  - Exploration and search subagents (Explore, general-purpose codebase searches): use `model: "sonnet"`
  - Implementation subagents (subagent-driven-development implementers): use `model: "sonnet"`
  - Review subagents (spec reviewers, code quality reviewers): use `model: "opus"`
  - Brainstorming, writing plans, and requesting code review should run on Opus. Remind the user to switch if the session is not on Opus.
- **Plan-mode exit.** After ExitPlanMode, the only action is to write the plan to `agents/session-logs/{date}-{name}-plan.md`. Then present the user with choices:
  1. Save plan, clear context, and execute
  2. Save plan and stop
  3. Other
