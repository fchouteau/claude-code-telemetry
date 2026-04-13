from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_DATA_DIR = "../data"
DEFAULT_OUTPUT_DIR = "../reports"
DEFAULT_WINDOWS = "24h,7d,30d,all"


@dataclass(frozen=True)
class Config:
    data_dir: str
    output_dir: str
    windows: list[str]

    @classmethod
    def from_env_and_flags(
        cls,
        *,
        data_dir: str | None,
        output_dir: str | None,
        windows: str | None,
    ) -> "Config":
        resolved_data = data_dir or os.environ.get("CLAUDE_REPORT_DATA_DIR", DEFAULT_DATA_DIR)
        resolved_out = output_dir or os.environ.get("CLAUDE_REPORT_OUTPUT_DIR", DEFAULT_OUTPUT_DIR)
        resolved_windows = windows or os.environ.get("CLAUDE_REPORT_WINDOWS", DEFAULT_WINDOWS)
        parsed = [w.strip() for w in resolved_windows.split(",") if w.strip()]
        return cls(data_dir=resolved_data, output_dir=resolved_out, windows=parsed)
