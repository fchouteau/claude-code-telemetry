from pathlib import Path

from cctelemetry.report.metrics import Breakdown, BreakdownRow, HeadlineKpis, TimeSeries
from cctelemetry.report.render import render_html, write_report
from cctelemetry.report.velocity import UserVelocity, VelocitySummary


def _headline(window: str, cost=None, sessions=None, tokens=None, loc=None, label=None) -> HeadlineKpis:
    return HeadlineKpis(
        window=window,
        cost_usd=cost,
        sessions=sessions,
        tokens=tokens,
        lines_of_code=loc,
        label=label or window,
    )


def _sample_context() -> dict:
    return {
        "generated_at": "2026-04-12T09:00:00Z",
        "horizon": "2026-02-01 → 2026-04-12 (71 days)",
        "records_scanned": "1,234,567",
        "headline": [
            _headline("24h", cost=1.23, sessions=4, tokens=12345, loc=67, label="Last 24h"),
            _headline("7d", cost=10.0, sessions=20, tokens=100000, loc=500, label="Last 7d"),
            _headline("30d", label="Last 30d"),
            _headline("all", cost=999.0, sessions=1000, tokens=5_000_000, loc=20000, label="All time"),
        ],
        "cost_by_model": Breakdown(
            label="model",
            total=11.23,
            rows=[BreakdownRow(name="claude-opus-4-6", value=11.23, percent=100.0)],
        ),
        "tokens_by_type": Breakdown(label="type", total=0.0, rows=[]),
        "lines_by_type": Breakdown(label="type", total=0.0, rows=[]),
        "cost_over_time": TimeSeries(label="Cost (USD)", points=[]),
        "sessions_over_time": TimeSeries(label="Sessions", points=[]),
        "cost_by_model_svg": "<svg id='cbm'></svg>",
        "tokens_by_type_svg": "<svg id='tbt'></svg>",
        "cost_over_time_svg": "<svg id='cot'></svg>",
        "sessions_over_time_svg": "<svg id='sot'></svg>",
        "velocity": VelocitySummary(
            window="30d",
            users=[
                UserVelocity(
                    user="alice@example.com",
                    io_tokens=16000,
                    cache_creation_tokens=600,
                    cache_read_tokens=10000,
                    active_hour_count=3,
                    avg_io_tokens_per_hour=5333.33,
                    peak_io_tokens_per_hour=10000,
                    peak_hour_ts=None,
                    total_cost_usd=1.60,
                    cost_active_hour_count=3,
                    avg_cost_usd_per_hour=0.5333,
                    peak_cost_usd_per_hour=0.80,
                    cost_peak_hour_ts=None,
                ),
            ],
            global_peak_io=UserVelocity(
                user="alice@example.com",
                io_tokens=16000,
                cache_creation_tokens=600,
                cache_read_tokens=10000,
                active_hour_count=3,
                avg_io_tokens_per_hour=5333.33,
                peak_io_tokens_per_hour=10000,
                peak_hour_ts=None,
                total_cost_usd=1.60,
                cost_active_hour_count=3,
                avg_cost_usd_per_hour=0.5333,
                peak_cost_usd_per_hour=0.80,
                cost_peak_hour_ts=None,
            ),
            global_peak_cost=UserVelocity(
                user="alice@example.com",
                io_tokens=16000,
                cache_creation_tokens=600,
                cache_read_tokens=10000,
                active_hour_count=3,
                avg_io_tokens_per_hour=5333.33,
                peak_io_tokens_per_hour=10000,
                peak_hour_ts=None,
                total_cost_usd=1.60,
                cost_active_hour_count=3,
                avg_cost_usd_per_hour=0.5333,
                peak_cost_usd_per_hour=0.80,
                cost_peak_hour_ts=None,
            ),
        ),
    }


def test_render_html_includes_four_window_columns_and_meta():
    html = render_html(_sample_context())

    assert "Claude Code Usage Report" in html
    assert "2026-04-12T09:00:00Z" in html
    assert "Data horizon" in html
    assert "Last 24h" in html
    assert "Last 7d" in html
    assert "Last 30d" in html
    assert "All time" in html
    assert "$1.23" in html
    assert "$999.00" in html


def test_render_html_renders_em_dash_for_none_values():
    html = render_html(_sample_context())

    # The "Last 30d" column has all-None values → 4 em-dashes just in that card.
    assert html.count("—") >= 4


def test_render_html_inlines_svg_charts_unescaped():
    html = render_html(_sample_context())

    assert "<svg id='cbm'></svg>" in html
    assert "<svg id='cot'></svg>" in html


def test_render_html_includes_velocity_section():
    html = render_html(_sample_context())

    # Section header
    assert "User Velocity" in html
    # Explanation block
    assert "How velocity is computed" in html
    assert "Token groups" in html
    # Token table headers
    assert "Input + output tokens" in html
    assert "Cache creation tokens" in html
    assert "Cache read tokens" in html
    assert "Avg input+output per hour" in html
    # Cost table headers
    assert "Total cost (USD)" in html
    assert "Avg cost per hour" in html
    # Global peak callouts
    assert "Token peak:" in html
    assert "Cost peak:" in html


def test_render_html_anonymizes_user_emails():
    html = render_html(_sample_context())

    # Real email must NEVER appear in rendered output.
    assert "alice@example.com" not in html
    # Anonymized handle (deterministic md5[:4] of alice@example.com) must appear
    # in both tables (token row + cost row) and both global peak callouts.
    assert "user-c160" in html
    assert html.count("user-c160") >= 4


def test_render_html_includes_section_callouts():
    html = render_html(_sample_context())

    # Each non-velocity h2 section gets its own "How this is computed" callout.
    # The velocity section uses a different title ("How velocity is computed"),
    # so count occurrences of the shared title to verify the 5 new callouts landed.
    assert html.count("How this is computed") == 5
    # Metric names referenced in the section-specific callouts.
    assert "claude_code.cost.usage" in html
    assert "claude_code.token.usage" in html
    assert "claude_code.lines_of_code.count" in html
    assert "claude_code.session.count" in html


def test_write_report_creates_file_and_latest_symlink(tmp_path):
    output_dir = tmp_path / "reports"

    path = write_report(_sample_context(), output_dir=str(output_dir))

    assert Path(path).exists()
    assert Path(path).read_text().startswith("<!doctype html>")
    latest = output_dir / "latest.html"
    assert latest.is_symlink()
    assert latest.resolve() == Path(path).resolve()
