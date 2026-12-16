"""Public API of the shield package: ``redact`` and ``restore``.

Plain Python, no web dependencies. Never logs or prints the text it is given.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from . import model, policy, rules
from .rules import Span
from .vault import STORE, VaultNotFound, VaultStore

__all__ = ["RedactResult", "ReplyCheck", "RestoreResult", "VaultNotFound", "redact", "restore"]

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
class ReplyCheck:
    """What the AI's reply did with the placeholders it was given. Never contains a value.

    * ``unused``: placeholders from the vault that the reply never mentions (it may have left
      them out on purpose, so this is a notice, not an error).
    * ``unknown``: placeholders in the reply that this vault never issued (``[AADHAAR_9]``).
      They stay as they are: there is nothing to put back.
    * ``new_values``: personal-data-looking values in the reply that are not placeholders,
      such as a phone number the AI made up or an ID it copied from elsewhere. Only the label and
      the position in the reply (as sent) are given, never the value itself.
    """

    placeholders_total: int
    placeholders_used: int
    unused: tuple[str, ...]
    unknown: tuple[str, ...]
    new_values: tuple[dict, ...]

    def to_dict(self) -> dict:
        return {
            "placeholders_total": self.placeholders_total,
            "placeholders_used": self.placeholders_used,
            "unused": list(self.unused),
            "unknown": list(self.unknown),
            "new_values": [dict(v) for v in self.new_values],
        }


@dataclass(frozen=True)
class RestoreResult:
    restored_text: str
    replaced: int
    reply_check: ReplyCheck | None = None

    def to_dict(self) -> dict:
        out = {"restored_text": self.restored_text, "replaced": self.replaced}
        if self.reply_check is not None:
            out["reply_check"] = self.reply_check.to_dict()
        return out


# Free-text labels the model decides. The rules find only a date of birth written next to a
# birth word; names, addresses and every other date are the model's.
_MODEL_DECIDES = frozenset({"NAME", "ADDRESS", "DOB"})
CONF_SETTLED = 0.9  # an "ask" number the model listed; a fixed heuristic


def _overlaps(a: Span, b: Span) -> bool:
    return a.start < b.end and b.start < a.end


def _contains(outer: Span, inner: Span) -> bool:
    return outer.start <= inner.start and inner.end <= outer.end


def merge(rule_spans: list[Span], model_spans: list[Span]) -> list[Span]:
    """Combine rule and model spans into one sorted, non-overlapping list.

    - Rules win on structured IDs: a rule span keeps its label and action. A decoy the rules
      ``kept`` stays kept even if the model lists it.
    - An ``ask`` rule span that a model span overlaps becomes ``masked`` (source ``model``,
      since the model settled it). One the model does not list stays ``ask``, which is masked
      to be safe. (Tried 12 Dec: keeping unlisted ``ask`` numbers cut decoys wrongly hidden
      from 9.9% to 1.9% on the test set, but let 3 of 72 Aadhaar numbers through.)
    - Model NAME / ADDRESS / DOB spans are added. One that fully contains rule spans (an
      address with a phone in it) replaces them, so the whole address is hidden.
    - Model structured spans the rules missed are added if they overlap nothing (they have
      already passed the same validators as the rules).
    """
    settled: list[Span] = []
    for rs in rule_spans:
        if rs.action == "ask" and any(_overlaps(rs, ms) for ms in model_spans):
            rs = Span(rs.start, rs.end, rs.label, CONF_SETTLED, "masked", source="model")
        settled.append(rs)

    result = list(settled)
    # Longest first, so "Ramesh Kumar" wins over "Ramesh" when both are listed.
    for ms in sorted(model_spans, key=lambda s: (-(s.end - s.start), s.start)):
        clashing = [s for s in result if _overlaps(s, ms)]
        if not clashing:
            result.append(ms)
        elif ms.label in _MODEL_DECIDES and all(
            _contains(ms, s) and s.action != "kept" and s.label not in _MODEL_DECIDES
            for s in clashing
        ):
            result = [s for s in result if s not in clashing] + [ms]
    return sorted(result, key=lambda s: s.start)


def redact(
    text: str,
    mode: str = "regex",
    preset: str = "ai_prompt",
    *,
    store: VaultStore | None = None,
    model_extract: Callable[[str], list[Span]] | None = None,
) -> RedactResult:
    """Find personal data in ``text`` and mask it per ``preset``.

    ``mode="finetuned"`` also asks the model endpoint (``MODEL_URL``) and merges its answer
    with the rules (see ``merge``). If there is no endpoint, it fails, times out (8 s) or
    answers with something unusable, the rules-only result is returned with
    ``fallback_used=True``. ``model_extract`` replaces the HTTP client (tests).
    """
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode!r}")
    if preset not in policy.PRESETS:
        raise ValueError(f"unknown preset: {preset!r}")

    started = time.perf_counter()
    spans = rules.find_spans(text)
    fallback_used = False
    if mode == "finetuned" and text:
        if model_extract is None and model.status() == "waking":
            # A cold start is under way (model.warm_up): answer from the rules now instead of
            # making the user wait 8 s for a timeout.
            fallback_used = True
        else:
            try:
                spans = merge(spans, (model_extract or model.extract)(text))
            except model.ModelUnavailable:
                fallback_used = True
    # Only ai_prompt is reversible, so only it gets a vault (the others store nothing).
    vault = (STORE if store is None else store).create() if preset == "ai_prompt" else None
    masked_text = policy.apply(text, spans, preset, vault)
    return RedactResult(
        masked_text=masked_text,
        spans=spans,
        # "is not None": an empty vault (no PII found) is falsy but still has an id.
        vault_id=vault.vault_id if vault is not None else None,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        fallback_used=fallback_used,
    )


def restore(text: str, vault_id: str, *, store: VaultStore | None = None) -> RestoreResult:
    """Put the real values back for every placeholder this vault knows.

    Raises ``VaultNotFound`` if the vault is unknown or older than 30 minutes.
    """
    vault = (STORE if store is None else store).get(vault_id)
    restored, replaced = vault.restore(text)
    return RestoreResult(restored, replaced, _check_reply(vault, text))


def _check_reply(vault, reply: str) -> ReplyCheck:
    """Compare the reply with the vault: unused and made-up placeholders, and new personal data.

    The rules look at the reply as it was sent (placeholders still in place), so any value they
    find was written by the AI or copied from somewhere else, not put back by us. Values the
    rules decided to leave alone (an order id next to "order") are not reported.
    """
    used, unknown = vault.placeholder_use(reply, frozenset(rules.LABELS))
    issued = vault.placeholders()
    new_values = tuple(
        {"label": s.label, "start": s.start, "end": s.end}
        for s in rules.find_spans(reply)
        if s.action == "masked"
    )
    return ReplyCheck(
        placeholders_total=len(issued),
        placeholders_used=len(used),
        unused=tuple(p for p in issued if p not in used),
        unknown=tuple(unknown),
        new_values=new_values,
    )
