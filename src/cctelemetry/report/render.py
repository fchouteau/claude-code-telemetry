from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_TEMPLATE_NAME = "report.html.j2"


def _anon(email: str) -> str:
    if not email:
        return "user-????"
    digest = hashlib.md5(email.encode("utf-8")).hexdigest()[:4]
    return f"user-{digest}"


_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=select_autoescape(["html"]),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_env.filters["thousands"] = lambda v: f"{v:,.0f}"
_env.filters["anon"] = _anon


def render_html(context: dict) -> str:
    return _env.get_template(_TEMPLATE_NAME).render(**context)


def write_report(context: dict, *, output_dir: str) -> str:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M")
    filename = f"{timestamp}-claude-code-report.html"
    file_path = out / filename
    file_path.write_text(render_html(context), encoding="utf-8")

    latest = out / "latest.html"
    if latest.exists() or latest.is_symlink():
        latest.unlink()
    latest.symlink_to(filename)

    return str(file_path)
