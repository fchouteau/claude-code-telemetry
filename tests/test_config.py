from cctelemetry.report.config import Config, DEFAULT_DATA_DIR, DEFAULT_OUTPUT_DIR, DEFAULT_WINDOWS


def test_defaults_when_no_env_or_flags(monkeypatch):
    monkeypatch.delenv("CLAUDE_REPORT_DATA_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_REPORT_OUTPUT_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_REPORT_WINDOWS", raising=False)

    cfg = Config.from_env_and_flags(data_dir=None, output_dir=None, windows=None)

    assert cfg.data_dir == DEFAULT_DATA_DIR
    assert cfg.output_dir == DEFAULT_OUTPUT_DIR
    assert cfg.windows == ["24h", "7d", "30d", "all"]


def test_env_overrides_defaults(monkeypatch):
    monkeypatch.setenv("CLAUDE_REPORT_DATA_DIR", "/var/data")
    monkeypatch.setenv("CLAUDE_REPORT_OUTPUT_DIR", "/var/out")
    monkeypatch.setenv("CLAUDE_REPORT_WINDOWS", "1h,6h")

    cfg = Config.from_env_and_flags(data_dir=None, output_dir=None, windows=None)

    assert cfg.data_dir == "/var/data"
    assert cfg.output_dir == "/var/out"
    assert cfg.windows == ["1h", "6h"]


def test_flags_override_env(monkeypatch):
    monkeypatch.setenv("CLAUDE_REPORT_DATA_DIR", "/env/data")

    cfg = Config.from_env_and_flags(data_dir="/cli/data", output_dir=None, windows=None)

    assert cfg.data_dir == "/cli/data"


def test_windows_csv_parses_and_strips_spaces():
    cfg = Config.from_env_and_flags(data_dir=None, output_dir=None, windows=" 1h , 2h ,all ")

    assert cfg.windows == ["1h", "2h", "all"]


def test_defaults_constants_match_spec():
    assert DEFAULT_DATA_DIR == "./data"
    assert DEFAULT_OUTPUT_DIR == "./reports"
    assert DEFAULT_WINDOWS == "24h,7d,30d,all"
