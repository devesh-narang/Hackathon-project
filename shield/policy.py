"""Presets: how a detected span is written into the masked text.

- ``ai_prompt``      -> ``[TYPE_N]``, stored in a vault so ``restore`` can undo it.
- ``support_screen`` -> Aadhaar ``XXXX XXXX 2346``; card/account show only the last 4 digits;
                        anything else ``[TYPE]``. No vault (partial masks cannot be restored).
- ``log_file``       -> ``[TYPE:abcd]``, ``abcd`` = first 4 hex chars of an HMAC-SHA256 of the
                        value. The same value always gets the same tag, so log lines can be
                        correlated, but the value cannot be read back. No vault.

Spans with action ``masked`` or ``ask`` are replaced (an undecided span is masked, so the
default is to hide). Spans with action ``kept`` stay as they are.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os

from .rules import Span
from .vault import Vault, canonical_value

PRESETS = ("ai_prompt", "support_screen", "log_file")

HMAC_KEY_ENV = "SHIELD_HMAC_KEY"
# Used only when SHIELD_HMAC_KEY is not set. Fine for local runs and tests; set the real
# variable on any deployment, otherwise anyone can recompute the tags.
_DEV_HMAC_KEY = "dpdp-shield-dev-key-not-for-production"

_log = logging.getLogger(__name__)
_warned_dev_key = False


def _hmac_key() -> bytes:
    global _warned_dev_key
    key = os.environ.get(HMAC_KEY_ENV)
    if not key:
        if not _warned_dev_key:
            _warned_dev_key = True
            _log.warning("%s is not set; using the development default key", HMAC_KEY_ENV)
        key = _DEV_HMAC_KEY
    return key.encode("utf-8")


def log_tag(label: str, value: str) -> str:
    """``[TYPE:abcd]`` for the log_file preset."""
    digest = hmac.new(
        _hmac_key(), canonical_value(label, value).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"[{label}:{digest[:4]}]"


def _keep_last_four(value: str) -> str:
    """Replace every digit except the last four with X, keeping the original separators."""
    total = sum(ch.isdigit() for ch in value)
    seen = 0
    out = []
    for ch in value:
        if ch.isdigit():
            seen += 1
            out.append(ch if seen > total - 4 else "X")
        else:
            out.append(ch)
    return "".join(out)


def _support_screen(label: str, value: str) -> str:
    if label == "AADHAAR":
        digits = "".join(ch for ch in value if ch.isdigit())
        return f"XXXX XXXX {digits[-4:]}"  # UIDAI style, whatever format came in
    if label in {"CARD", "ACCOUNT"}:
        return _keep_last_four(value)
    return f"[{label}]"


def apply(text: str, spans: list[Span], preset: str, vault: Vault | None) -> str:
    """Return ``text`` with each non-kept span replaced according to ``preset``.

    ``spans`` must be sorted and non-overlapping. ``vault`` is required for ``ai_prompt``.
    """
    if preset not in PRESETS:
        raise ValueError(f"unknown preset: {preset!r}")
    if preset == "ai_prompt" and vault is None:
        raise ValueError("the ai_prompt preset needs a vault")

    parts: list[str] = []
    pos = 0
    for span in spans:
        if span.action == "kept":
            continue
        value = text[span.start : span.end]
        if preset == "ai_prompt":
            assert vault is not None
            replacement = vault.add(span.label, value)
        elif preset == "support_screen":
            replacement = _support_screen(span.label, value)
        else:
            replacement = log_tag(span.label, value)
        parts.append(text[pos : span.start])
        parts.append(replacement)
        pos = span.end
    parts.append(text[pos:])
    return "".join(parts)
