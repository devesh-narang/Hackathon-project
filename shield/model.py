"""Client for the fine-tuned model endpoint, with the exact-match guard.

The model runs elsewhere (Modal, see deploy/modal_app.py). It is called over HTTP:

    POST {MODEL_URL}/extract   {"text": "..."}   ->   [{"type": "NAME", "text": "रमेश कुमार"}, ...]

The model only *lists* what it found; it never rewrites the text. This module turns that list
into spans, and trusts nothing it is given:

1. Parse defensively. Anything that is not a list of ``{type, text}`` objects is dropped.
2. Exact-match guard: an item is kept only if its ``text`` occurs in the input exactly (and
   not glued inside a longer word), so a hallucinated value can never be masked or restored.
3. Structured IDs are re-checked with the same validators the rules use (Verhoeff, Luhn,
   PAN pattern, ...). A model "Aadhaar" that fails Verhoeff is dropped.
4. Every occurrence of a kept text becomes a span, with ``source="model"``.

Standard library only (urllib), so the package keeps no web dependencies. Never logs the
text or any value: only counts and timings.
"""

from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from . import validators
from .rules import Span

MODEL_URL_ENV = "MODEL_URL"
TIMEOUT_S = 8.0  # AGENTS.md: more than 8 s means fall back to the rules
MAX_ITEMS = 64  # a short JSON list is expected; more than this is not a sane answer
MAX_ITEM_CHARS = 300
CONF_MODEL = 0.85  # fixed heuristic, not a measured number

# Labels the model is trained to output (AGENTS.md section 5).
MODEL_LABELS = frozenset(
    {"AADHAAR", "PAN", "PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "OTP", "NAME", "ADDRESS", "DOB"}
)
# Labels with a fixed format that the rules also detect. "Rules win" on these.
STRUCTURED_LABELS = frozenset({"AADHAAR", "PAN", "PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "OTP"})

_log = logging.getLogger(__name__)
# A worker thread gives a hard total deadline: urllib's own timeout is per socket operation,
# so a server that trickles bytes could otherwise hold a request far past 8 s.
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="shield-model")


class ModelUnavailable(Exception):
    """No MODEL_URL, the endpoint failed or timed out, or its output was unusable."""


# ---- validators per label ----


def _digits(value: str) -> str:
    return re.sub(r"[^0-9]", "", value)


def _only_digits_and_separators(value: str) -> bool:
    return re.fullmatch(r"[0-9][0-9 \-.]*[0-9]|[0-9]", value) is not None


_VALIDATORS: dict[str, Callable[[str], bool]] = {
    "AADHAAR": validators.is_aadhaar,
    "PAN": validators.is_pan,
    "CARD": validators.is_card_number,
    "UPI": validators.is_upi,
    "EMAIL": validators.is_email,
    "PHONE": validators.is_indian_mobile,
    "ACCOUNT": lambda v: _only_digits_and_separators(v) and 9 <= len(_digits(v)) <= 18,
    "OTP": lambda v: re.fullmatch(r"[0-9]{4,8}", v) is not None,
    # Free-text labels: must contain a letter (names, addresses) or a digit (dates).
    "NAME": lambda v: any(ch.isalpha() for ch in v),
    "ADDRESS": lambda v: any(ch.isalpha() for ch in v),
    "DOB": lambda v: any(ch.isdigit() for ch in v),
}


def valid_for_label(label: str, value: str) -> bool:
    check = _VALIDATORS.get(label)
    return check is not None and check(value)


# ---- parsing ----


def _parse(raw) -> list[dict] | None:
    """The item list, or None if ``raw`` is not usable model output.

    Accepts a list, a dict wrapping one (``items``/``entities``/``pii``), or a string holding
    JSON, possibly inside a ```json fence or after some words.
    """
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", "replace")
    if isinstance(raw, str):
        start, end = raw.find("["), raw.rfind("]")
        if start == -1 or end < start:
            return None
        try:
            raw = json.loads(raw[start : end + 1])
        except ValueError:
            return None
    if isinstance(raw, dict):
        for key in ("items", "entities", "pii", "output"):
            if key in raw:
                return _parse(raw[key])
        return None
    if not isinstance(raw, list):
        return None
    return [item for item in raw if isinstance(item, dict)]


def parse_items(raw) -> list[dict]:
    """``[{type, text}]`` from model output. Bad JSON or a bad shape gives ``[]``."""
    items = _parse(raw) or []
    out = []
    for item in items[:MAX_ITEMS]:
        label, value = item.get("type"), item.get("text")
        if not isinstance(label, str) or not isinstance(value, str):
            continue
        label, value = label.strip().upper(), value.strip()
        if label in MODEL_LABELS and value and len(value) <= MAX_ITEM_CHARS:
            out.append({"type": label, "text": value})
    return out


# ---- exact-match guard ----


def _is_word_char(ch: str) -> bool:
    # Letters, digits and combining marks (Devanagari vowel signs are marks, not letters).
    return ch.isalnum() or ch == "_" or unicodedata.category(ch).startswith("M")


def _occurrences(text: str, value: str) -> list[tuple[int, int]]:
    """Every non-overlapping occurrence of ``value`` that is not glued inside a longer word."""
    out = []
    pos = text.find(value)
    while pos != -1:
        end = pos + len(value)
        before = text[pos - 1] if pos > 0 else ""
        after = text[end] if end < len(text) else ""
        glued = (before and _is_word_char(before) and _is_word_char(value[0])) or (
            after and _is_word_char(after) and _is_word_char(value[-1])
        )
        if not glued:
            out.append((pos, end))
            pos = text.find(value, end)
        else:
            pos = text.find(value, pos + 1)
    return out


def guard(text: str, items: list[dict]) -> list[Span]:
    """Spans for the items that pass the exact-match guard and their label's validator.

    Returns every occurrence of every kept item, sorted by start. Spans may overlap (for
    example a NAME inside an ADDRESS); ``engine`` resolves overlaps when merging.
    """
    spans: set[Span] = set()
    for item in items:
        label, value = item["type"], item["text"]
        if not valid_for_label(label, value):
            continue
        for start, end in _occurrences(text, value):
            spans.add(Span(start, end, label, CONF_MODEL, "masked", source="model"))
    return sorted(spans, key=lambda s: (s.start, -(s.end - s.start)))


# ---- HTTP ----


def endpoint_url(base: str) -> str:
    base = base.rstrip("/")
    return base if base.endswith("/extract") else base + "/extract"


def _post_json(url: str, payload: dict, timeout: float):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST", headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def call_model(
    text: str,
    url: str | None = None,
    timeout: float | None = None,
    post: Callable[[str, dict, float], object] | None = None,
):
    """Raw model output for ``text``. Raises ModelUnavailable on any failure or timeout."""
    base = url if url is not None else os.environ.get(MODEL_URL_ENV, "").strip()
    if not base:
        raise ModelUnavailable("MODEL_URL is not set")
    timeout = TIMEOUT_S if timeout is None else timeout
    post = post or _post_json
    future = _POOL.submit(post, endpoint_url(base), {"text": text}, timeout)
    try:
        return future.result(timeout=timeout)
    except FutureTimeout as exc:
        future.cancel()
        raise ModelUnavailable("model timed out") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ModelUnavailable(f"model request failed: {type(exc).__name__}") from exc
    except Exception as exc:  # noqa: BLE001 - whatever goes wrong, the rules still answer
        raise ModelUnavailable(f"model request failed: {type(exc).__name__}") from exc


def extract(
    text: str,
    url: str | None = None,
    timeout: float | None = None,
    post: Callable[[str, dict, float], object] | None = None,
) -> list[Span]:
    """Model spans for ``text`` after the guard. Raises ModelUnavailable if there are none
    to be had (no endpoint, failure, timeout, or output that is not a JSON list)."""
    raw = call_model(text, url, timeout, post)
    if _parse(raw) is None:
        raise ModelUnavailable("model output is not a JSON list")
    items = parse_items(raw)
    spans = guard(text, items)
    # Counts only: never the text or the values.
    _log.debug("model listed %d items, %d spans kept after the guard", len(items), len(spans))
    return spans
