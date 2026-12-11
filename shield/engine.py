"""Public API of the shield package: ``redact`` and ``restore``.

Plain Python, no web dependencies. Never logs or prints the text it is given.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from . import policy, rules
from .rules import Span
from .vault import STORE, VaultNotFound, VaultStore

__all__ = ["RedactResult", "RestoreResult", "VaultNotFound", "redact", "restore"]

MODES = ("regex", "finetuned")


@dataclass(frozen=True)
class RedactResult:
    masked_text: str
    spans: list[Span]  # offsets index the ORIGINAL text
    vault_id: str | None  # None when the preset keeps no vault
    latency_ms: float
    fallback_used: bool

    def to_dict(self) -> dict:
        """The /api/redact response shape (see shared/contract.md)."""
        return {
            "masked_text": self.masked_text,
            "spans": [s.to_dict() for s in self.spans],
            "vault_id": self.vault_id,
            "latency_ms": self.latency_ms,
            "fallback_used": self.fallback_used,
        }


@dataclass(frozen=True)
class RestoreResult:
    restored_text: str
    replaced: int

    def to_dict(self) -> dict:
        return {"restored_text": self.restored_text, "replaced": self.replaced}


def redact(
    text: str,
    mode: str = "regex",
    preset: str = "ai_prompt",
    *,
    store: VaultStore | None = None,
) -> RedactResult:
    """Find personal data in ``text`` and mask it per ``preset``.

    ``mode="finetuned"`` is not built yet: it runs the rules and reports
    ``fallback_used=True``, the same thing the API will do when the model is down.
    """
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode!r}")
    if preset not in policy.PRESETS:
        raise ValueError(f"unknown preset: {preset!r}")

    started = time.perf_counter()
    spans = rules.find_spans(text)
    # Only ai_prompt is reversible, so only it gets a vault (the others store nothing).
    vault = (STORE if store is None else store).create() if preset == "ai_prompt" else None
    masked_text = policy.apply(text, spans, preset, vault)
    return RedactResult(
        masked_text=masked_text,
        spans=spans,
        # "is not None": an empty vault (no PII found) is falsy but still has an id.
        vault_id=vault.vault_id if vault is not None else None,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        fallback_used=(mode == "finetuned"),
    )


def restore(text: str, vault_id: str, *, store: VaultStore | None = None) -> RestoreResult:
    """Put the real values back for every placeholder this vault knows.

    Raises ``VaultNotFound`` if the vault is unknown or older than 30 minutes.
    """
    vault = (STORE if store is None else store).get(vault_id)
    restored, replaced = vault.restore(text)
    return RestoreResult(restored, replaced)
