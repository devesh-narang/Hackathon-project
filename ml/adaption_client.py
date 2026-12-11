"""Shared helpers for every script that talks to Adaption.

- ``client()`` builds an ``Adaption`` client with the key from ``.env`` (or the environment).
  The key is never printed or logged.
- ``log_credits()`` appends one line to ``ml/credit_log.md``: AGENTS.md asks for every estimate
  and every spend to be recorded there.
"""

from __future__ import annotations

import datetime
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
CREDIT_LOG = ROOT / "ml" / "credit_log.md"
RAW_DIR = ROOT / "ml" / "raw"  # raw downloads; git-ignored

_LOG_HEADER = (
    "# Adaption credit log\n\n"
    "Every estimate and every credit-spending call, newest last.\n"
    "Written by ml/adaption_client.py.\n\n"
    "| When (IST) | Step | Call | Kind | Credits | Available | Notes |\n"
    "|---|---|---|---|---|---|---|\n"
)


def _load_key_from_env_file() -> None:
    """Put ADAPTION_API_KEY from .env into os.environ, unless it is already set.

    A tiny parser instead of python-dotenv, so there's no new dependency. Only this one variable
    is read.
    """
    if os.environ.get("ADAPTION_API_KEY") or not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key.strip() == "ADAPTION_API_KEY":
            value = value.strip().strip('"').strip("'")
            if value:
                os.environ["ADAPTION_API_KEY"] = value
            return


def client():
    """An ``adaption.Adaption`` client. Raises a clear error if no key is set (never shows it)."""
    from adaption import Adaption  # imported here so the rest of ml/ works without the SDK

    _load_key_from_env_file()
    if not os.environ.get("ADAPTION_API_KEY"):
        raise SystemExit("ADAPTION_API_KEY is empty: put it in .env (never commit .env).")
    return Adaption()


def log_credits(
    step: str, call: str, kind: str, credits: float | None, available: float | None, notes: str = ""
) -> None:
    """Append one row to ml/credit_log.md. ``kind`` is 'estimate' or 'spend'."""
    if not CREDIT_LOG.exists():
        CREDIT_LOG.write_text(_LOG_HEADER, encoding="utf-8")
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    when = datetime.datetime.now(ist).strftime("%Y-%m-%d %H:%M")

    def fmt(x: float | None) -> str:
        return "—" if x is None else f"{x:,.2f}"

    row = f"| {when} | {step} | `{call}` | {kind} | {fmt(credits)} | {fmt(available)} | {notes} |\n"
    with CREDIT_LOG.open("a", encoding="utf-8") as f:
        f.write(row)
