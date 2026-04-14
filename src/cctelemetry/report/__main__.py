from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import typer

from .charts import horizontal_bar_svg, line_chart_svg
from .compaction import compact_stale
from .config import Config
from .metrics import (
    HeadlineKpis,
    cost_by_model,
    cost_over_time,
    headline_kpis,
    lines_of_code_by_type,
    sessions_over_time,
    tokens_by_type,
)
from .render import write_report
from .store import open_store
from .velocity import user_velocity


app = typer.Typer(add_completion=False, no_args_is_help=False)


_WINDOW_LABELS = {
    "24h": "Last 24h",
    "7d": "Last 7d",
    "30d": "Last 30d",
    "all": "All time",
}


def _labelled(kpi: HeadlineKpis) -> HeadlineKpis:
    label = _WINDOW_LABELS.get(kpi.window, f"Last {kpi.window}")
    return replace(kpi, label=label)


@app.command()
def main(
    data_dir: Optional[str] = typer.Option(None, "--data-dir", help="Collector output directory"),
    output_dir: Optional[str] = typer.Option(None, "--output-dir", help="Report output directory"),
    windows: Optional[str] = typer.Option(None, "--windows", help="Comma-separated windows, e.g. 24h,7d,30d,all"),
) -> None:
    cfg = Config.from_env_and_flags(data_dir=data_dir, output_dir=output_dir, windows=windows)

    # Bug fix #1: validate data_dir existence (plan omitted this check but test asserts it)
    if not Path(cfg.data_dir).exists():
        typer.echo("error: data directory does not exist", err=True)
        raise typer.Exit(code=1)

    try:
        compact_stale(cfg.data_dir)
    except RuntimeError as exc:
        typer.echo(f"error: compaction failed: {exc}", err=True)
        raise typer.Exit(code=1)

    try:
        with open_store(cfg.data_dir) as store:
            headline = [_labelled(headline_kpis(store, window=w)) for w in cfg.windows]

            cbm = cost_by_model(store, window="30d")
            tbt = tokens_by_type(store, window="30d")
            lbt = lines_of_code_by_type(store, window="30d")
            cot = cost_over_time(store, window="30d")
            sot = sessions_over_time(store, window="30d")
            velocity = user_velocity(store, window="30d")

            horizon_row = store.sql(
                "SELECT CAST(min(ts) AS TIMESTAMP), CAST(max(ts) AS TIMESTAMP), count(*) FROM metrics_events"
            ).fetchone()
    except (RuntimeError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=1)

    min_ts, max_ts, records = horizon_row or (None, None, 0)
    horizon = (
        f"{min_ts.date()} → {max_ts.date()} ({(max_ts - min_ts).days} days)"
        if min_ts and max_ts
        else "no data"
    )

    now = datetime.now(timezone.utc)
    context = {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "horizon": horizon,
        "records_scanned": f"{records:,}",
        "headline": headline,
        "cost_by_model": cbm,
        "tokens_by_type": tbt,
        "lines_by_type": lbt,
        "cost_over_time": cot,
        "sessions_over_time": sot,
        "cost_by_model_svg": horizontal_bar_svg(cbm, title="Cost by model", unit="USD"),
        "tokens_by_type_svg": horizontal_bar_svg(tbt, title="Tokens by type", unit="tokens"),
        "cost_over_time_svg": line_chart_svg(cot, title="Cost over time"),
        "sessions_over_time_svg": line_chart_svg(sot, title="Sessions over time"),
        "velocity": velocity,
    }

    path = write_report(context, output_dir=cfg.output_dir)
    typer.echo(f"wrote {path}")


if __name__ == "__main__":
    app()
