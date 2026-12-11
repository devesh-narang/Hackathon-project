"""Headless core of the desktop app: masking, restoring, detection and config.

No GUI imports here, so this module can be tested without a display. Everything runs in
this process with the local ``shield`` engine (rules only); nothing leaves the machine.

Vault model
-----------
The desktop keeps ONE session vault instead of one vault per mask, so the same value gets the
same placeholder across several masks, and a reply that mixes placeholders from two masks
still restores correctly. The vault lives 30 minutes from its creation (not from its last
use, so a busy user cannot keep values in memory forever); after that the next mask starts a
fresh vault and older placeholders can no longer be restored.

Privacy: this module never logs or prints the text it is given or any vault value.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from pathlib import Path

from shield import engine, policy
from shield.vault import Vault, VaultStore

TTL_SECONDS = 30 * 60
# Hotkeys work on a selection, so anything longer than this is almost certainly a mistake
# (a whole document); refusing keeps the UI responsive.
MAX_CHARS = 100_000

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"
DEFAULT_CONFIG: dict = {
    "hotkey_mask": "ctrl+alt+m",
    "hotkey_restore": "ctrl+alt+r",
    "preset": "ai_prompt",
    "guard_enabled": True,
    "poll_ms": 500,
    "use_model": False,
    "model_url": "",
    "website_url": "",
}

# Words shown to the user in toasts and the summary. Unknown labels fall back to the label.
HUMAN_LABELS = {
    "AADHAAR": "Aadhaar",
    "PAN": "PAN",
    "PHONE": "Phone",
    "EMAIL": "Email",
    "UPI": "UPI ID",
    "ACCOUNT": "Bank account",
    "CARD": "Card",
    "CVV": "CVV",
    "EXPIRY": "Card expiry",
    "OTP": "OTP",
    "NAME": "Name",
    "ADDRESS": "Address",
    "DOB": "Date of birth",
    "IFSC": "IFSC",
}


class TextTooLong(ValueError):
    """The text is longer than ``MAX_CHARS``."""


def human_label(label: str) -> str:
    return HUMAN_LABELS.get(label, label)


def _summary(spans) -> list[str]:
    """Sorted unique human labels of the spans that are hidden (masked or ask)."""
    return sorted({human_label(s.label) for s in spans if s.action in ("masked", "ask")})


class Core:
    """Masking state for one desktop session. Thread-safe (hotkeys run on other threads)."""

    def __init__(self, ttl: float = TTL_SECONDS, clock: Callable[[], float] = time.monotonic):
        self._ttl = ttl
        self._clock = clock
        self._vault: Vault | None = None
        self._lock = threading.Lock()
        # engine.redact always creates a vault for ai_prompt; it is only a scratch copy here
        # (the session vault below is the one used), so keep at most one and let it expire.
        self._scratch = VaultStore(ttl=0, max_vaults=1, clock=clock)

    def _live_vault(self) -> Vault | None:
        """The session vault, or None if there is none or it has expired."""
        if self._vault is not None and self._clock() - self._vault.created_at >= self._ttl:
            self._vault = None  # drop the values as soon as they are out of date
        return self._vault

    def mask_text(self, text: str, preset: str = "ai_prompt") -> tuple[str, list[str]]:
        """Mask ``text`` with ``preset``. Returns (masked_text, summary of what was hidden)."""
        if len(text) > MAX_CHARS:
            raise TextTooLong(f"text is longer than {MAX_CHARS} characters")
        result = engine.redact(text, "regex", preset, store=self._scratch)
        if preset != "ai_prompt":
            return result.masked_text, _summary(result.spans)
        with self._lock:
            vault = self._live_vault()
            if vault is None:
                vault = self._vault = Vault("desktop-session", self._clock())
            # Re-apply the same spans with the session vault so placeholders are shared.
            masked = policy.apply(text, result.spans, preset, vault)
        return masked, _summary(result.spans)

    def restore_text(self, text: str) -> tuple[str, int]:
        """Put back the values for every placeholder the session vault knows."""
        if len(text) > MAX_CHARS:
            raise TextTooLong(f"text is longer than {MAX_CHARS} characters")
        with self._lock:
            vault = self._live_vault()
            if vault is None:
                return text, 0
            return vault.restore(text)

    def detect(self, text: str) -> list[str]:
        """Summary only (what kinds of personal data are in ``text``); stores nothing."""
        if not text or len(text) > MAX_CHARS:
            return []
        # log_file keeps no vault, so detection leaves no values in memory.
        return _summary(engine.redact(text, "regex", "log_file").spans)

    def vault_size(self) -> int:
        with self._lock:
            vault = self._live_vault()
            return 0 if vault is None else len(vault)

    def clear(self) -> None:
        """Forget every stored value now."""
        with self._lock:
            self._vault = None


# Module-level helpers on one shared session, for the tray app and quick use.
_DEFAULT = Core()


def mask_text(text: str, preset: str = "ai_prompt") -> tuple[str, list[str]]:
    return _DEFAULT.mask_text(text, preset)


def restore_text(text: str) -> tuple[str, int]:
    return _DEFAULT.restore_text(text)


def detect(text: str) -> list[str]:
    return _DEFAULT.detect(text)


def _valid(key: str, value) -> bool:
    default = DEFAULT_CONFIG[key]
    # bool is a subclass of int, so check it first and exactly.
    if isinstance(default, bool):
        return isinstance(value, bool)
    if key == "poll_ms":
        return isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 60_000
    if key == "preset":
        return value in policy.PRESETS
    if key.startswith("hotkey_"):
        return isinstance(value, str) and value.strip() != ""
    return isinstance(value, type(default))


def load_config(path: Path | str | None = None) -> dict:
    """Config from ``desktop/config.json`` merged over the defaults.

    A missing or unreadable file, or bad JSON, gives the defaults. A key with a wrong type or
    value falls back to its default; unknown keys are ignored.
    """
    config = dict(DEFAULT_CONFIG)
    try:
        raw = json.loads(Path(path or CONFIG_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return config
    if not isinstance(raw, dict):
        return config
    for key in DEFAULT_CONFIG:
        if key in raw and _valid(key, raw[key]):
            config[key] = raw[key]
    return config
