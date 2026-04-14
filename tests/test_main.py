import shutil

from typer.testing import CliRunner

from cctelemetry.report.__main__ import app


runner = CliRunner()


def test_main_generates_report_end_to_end(tmp_path, fixtures_dir):
    data_dir = tmp_path / "data"
    (data_dir / "metrics").mkdir(parents=True)
    (data_dir / "logs").mkdir(parents=True)
    shutil.copy(
        fixtures_dir / "metrics-sample.jsonl",
        data_dir / "metrics" / "2026-04-12.jsonl",
    )
    output_dir = tmp_path / "reports"

    result = runner.invoke(
        app,
        [
            "--data-dir", str(data_dir),
            "--output-dir", str(output_dir),
            "--windows", "24h,7d,30d,all",
        ],
    )

    assert result.exit_code == 0, result.stdout
    latest = output_dir / "latest.html"
    assert latest.exists()
    html = latest.read_text()
    assert "Claude Code Usage Report" in html
    assert "All time" in html
    assert "User Velocity" in html


def test_main_generates_no_data_report_when_data_dir_is_empty(tmp_path):
    data_dir = tmp_path / "data"
    (data_dir / "metrics").mkdir(parents=True)
    (data_dir / "logs").mkdir(parents=True)
    output_dir = tmp_path / "reports"

    result = runner.invoke(
        app,
        ["--data-dir", str(data_dir), "--output-dir", str(output_dir)],
    )

    assert result.exit_code == 0, result.stdout
    html = (output_dir / "latest.html").read_text()
    assert "Claude Code Usage Report" in html
    assert "no data" in html


def test_main_errors_when_data_dir_missing(tmp_path):
    result = runner.invoke(
        app,
        ["--data-dir", str(tmp_path / "nope"), "--output-dir", str(tmp_path / "out")],
    )

    assert result.exit_code != 0
    assert "data directory does not exist" in (result.stderr or result.stdout)
