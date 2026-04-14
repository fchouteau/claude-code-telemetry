from cctelemetry.report.charts import horizontal_bar_svg, line_chart_svg
from cctelemetry.report.metrics import Breakdown, BreakdownRow, TimeSeries


def test_horizontal_bar_svg_returns_inline_svg_with_labels():
    breakdown = Breakdown(
        label="model",
        total=40.0,
        rows=[
            BreakdownRow(name="claude-opus-4-6", value=30.0, percent=75.0),
            BreakdownRow(name="claude-sonnet-4-6", value=10.0, percent=25.0),
        ],
    )

    svg = horizontal_bar_svg(breakdown, title="Cost by model", unit="USD")

    assert svg.lstrip().startswith("<svg")
    assert "</svg>" in svg
    assert "claude-opus-4-6" in svg
    assert "claude-sonnet-4-6" in svg
    assert "Cost by model" in svg


def test_horizontal_bar_svg_handles_empty_breakdown():
    breakdown = Breakdown(label="model", total=0.0, rows=[])

    svg = horizontal_bar_svg(breakdown, title="Empty", unit="USD")

    assert svg.lstrip().startswith("<svg")
    assert "no data" in svg.lower()


def test_line_chart_svg_returns_inline_svg_with_title():
    series = TimeSeries(
        label="Cost (USD)",
        points=[(1712582400, 1.0), (1712668800, 2.0), (1712755200, 3.0)],
    )

    svg = line_chart_svg(series, title="Cost over time")

    assert svg.lstrip().startswith("<svg")
    assert "Cost over time" in svg


def test_line_chart_svg_handles_empty_series():
    series = TimeSeries(label="Cost (USD)", points=[])

    svg = line_chart_svg(series, title="Empty")

    assert svg.lstrip().startswith("<svg")
    assert "no data" in svg.lower()


def test_svg_outputs_omit_xml_declaration_and_doctype():
    breakdown = Breakdown(
        label="model",
        total=10.0,
        rows=[BreakdownRow(name="claude-opus-4-6", value=10.0, percent=100.0)],
    )
    series = TimeSeries(label="Cost (USD)", points=[(1712582400, 1.0)])
    empty_breakdown = Breakdown(label="model", total=0.0, rows=[])
    empty_series = TimeSeries(label="Cost (USD)", points=[])

    outputs = [
        horizontal_bar_svg(breakdown, title="Cost by model", unit="USD"),
        line_chart_svg(series, title="Cost over time"),
        horizontal_bar_svg(empty_breakdown, title="Empty", unit="USD"),
        line_chart_svg(empty_series, title="Empty"),
    ]
    for svg in outputs:
        assert "<?xml" not in svg
        assert "<!DOCTYPE" not in svg
        assert svg.lstrip().startswith("<svg")
