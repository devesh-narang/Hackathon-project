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

import http.client
import json
import logging
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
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


# Keep-alive connections, one per worker thread and host. A new HTTPS connection from Render
# (Singapore) to Modal (US East) costs about 0.5 s of TCP and TLS set-up (measured 12 Dec:
# 0.58 s from India), paid on every request before; a reused one costs only the round trip.
_CONNECTIONS = threading.local()


def _connection(scheme: str, host: str, timeout: float) -> http.client.HTTPConnection:
    pool = getattr(_CONNECTIONS, "pool", None)
    if pool is None:
        pool = _CONNECTIONS.pool = {}
    conn = pool.get((scheme, host))
    if conn is None:
        cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
        conn = pool[(scheme, host)] = cls(host, timeout=timeout)
    conn.timeout = timeout
    if conn.sock is not None:
        conn.sock.settimeout(timeout)
    return conn


def _drop_connection(scheme: str, host: str) -> None:
    conn = getattr(_CONNECTIONS, "pool", {}).pop((scheme, host), None)
    if conn is not None:
        conn.close()


def _post_json(url: str, payload: dict, timeout: float):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("MODEL_URL must be an http(s) URL")
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    headers = {"Content-Type": "application/json", "Connection": "keep-alive"}
    for attempt in (1, 2):
        conn = _connection(parts.scheme, parts.netloc, timeout)
        reused = conn.sock is not None
        try:
            conn.request("POST", path, body=body, headers=headers)
            response = conn.getresponse()
            data = response.read()
        except (http.client.HTTPException, OSError):
            _drop_connection(parts.scheme, parts.netloc)
            # A kept-alive connection the server has closed fails on first use: retry once
            # on a fresh one. A fresh connection failing is a real failure.
            if reused and attempt == 1:
                continue
            raise
        if response.status >= 400:
            raise OSError(f"model endpoint answered HTTP {response.status}")
        return json.loads(data.decode("utf-8"))
    raise OSError("unreachable")  # the loop always returns or raises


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
    if not GPU_BUDGET.charge():
        raise ModelUnavailable("GPU awake budget used up")
    raw = call_model(text, url, timeout, post)
    if _parse(raw) is None:
        raise ModelUnavailable("model output is not a JSON list")
    _WARM.mark_ok()
    items = parse_items(raw)
    spans = guard(text, items)
    # Counts only: never the text or the values.
    _log.debug("model listed %d items, %d spans kept after the guard", len(items), len(spans))
    return spans


# ---- warm-up ----
#
# The endpoint scales to zero when idle. A cold start takes about 90-100 s with vLLM
# (deploy/modal_vllm.py; about 200 s for the first start after a deploy, while kernels compile)
# and about 25 s with plain transformers (deploy/modal_app.py), measured 12 Dec on an L4. Both
# are far past the 8 s budget, so requests during a wake-up fall back to the rules. The web page
# polls /api/health as it loads; the API then calls ``warm_up()``, which wakes the endpoint in
# the background so the model is usually ready by the time text is sent.

WARM_UP_TIMEOUT_S = 300.0  # the slowest cold start (first after a deploy) plus margin
READY_FOR_S = 240.0  # the endpoint stays up 300 s after its last request; stay a bit under
# A page that is open and in use asks again every ~90 s with keep=1 (see api /api/health). If the
# last answer is older than this, the endpoint is pinged again so its 300 s idle clock restarts;
# when the page is closed the pings stop and the GPU switches itself off within ~5 minutes.
KEEP_ALIVE_AFTER_S = 80.0


def _get_health(url: str, timeout: float) -> None:
    base = url.rstrip("/")
    base = base[: -len("/extract")] if base.endswith("/extract") else base
    with urllib.request.urlopen(base + "/health", timeout=timeout) as response:  # noqa: S310
        response.read()


class _WarmState:
    """When the endpoint last answered, and whether a wake-up call is in flight."""

    def __init__(
        self, clock: Callable[[], float] = time.monotonic, budget: GpuBudget | None = None
    ) -> None:
        self._clock = clock
        self._budget = budget
        self._lock = threading.Lock()
        self._last_ok: float | None = None
        self._waking = False

    def mark_ok(self) -> None:
        with self._lock:
            self._last_ok = self._clock()

    def status(self) -> str:
        """``off`` (no MODEL_URL), ``ready``, ``waking`` or ``asleep``."""
        if not os.environ.get(MODEL_URL_ENV, "").strip():
            return "off"
        with self._lock:
            if self._last_ok is not None and self._clock() - self._last_ok < READY_FOR_S:
                return "ready"
            return "waking" if self._waking else "asleep"

    def warm_up(
        self,
        get: Callable[[str, float], None] | None = None,
        refresh_after: float | None = None,
    ) -> str:
        """Start waking the endpoint unless it is ready or already waking. Never blocks.

        With ``refresh_after`` (seconds), an endpoint that is ready but has not answered for that
        long is pinged again in the background, which restarts its idle clock (keep-alive)."""
        state = self.status()
        if state in ("off", "waking"):
            return state
        with self._lock:
            if state == "ready":
                age = self._clock() - self._last_ok if self._last_ok is not None else 0.0
                if refresh_after is None or age < refresh_after:
                    return state
            if self._waking:
                return state
            self._waking = True
        if not (self._budget or GPU_BUDGET).charge():
            with self._lock:
                self._waking = False
            return state  # budget used up: stay asleep, the rules keep answering
        url = os.environ.get(MODEL_URL_ENV, "").strip()

        def run() -> None:
            try:
                (get or _get_health)(url, WARM_UP_TIMEOUT_S)
                self.mark_ok()
            except Exception as exc:  # noqa: BLE001 - a failed wake-up only means "still asleep"
                _log.info("model warm-up failed: %s", type(exc).__name__)
            finally:
                with self._lock:
                    self._waking = False

        threading.Thread(target=run, name="shield-model-warmup", daemon=True).start()
        return state if state == "ready" else "waking"


# ---- GPU awake budget ----
#
# Every request or keep-alive ping that reaches the endpoint keeps its GPU billed for another ~5
# minutes, and the API is public: a crawler, a script or a forged header could hold the GPU on
# for hours. This caps the minutes THIS server may keep it awake (a rolling hour and a rolling
# day). When the cap is hit, the model is not asked and the rules answer alone (the same
# ``fallback_used`` path as an unreachable model), so the site keeps working and the bill stops.
# Set GPU_BUDGET_MIN_PER_HOUR / GPU_BUDGET_MIN_PER_DAY; ``0`` means no cap (use it for a live demo
# slot when the endpoint is kept warm on purpose).

GPU_IDLE_S = 300.0  # the endpoint stays up this long after its last request (Modal scaledown)
GPU_BUDGET_HOUR_ENV = "GPU_BUDGET_MIN_PER_HOUR"
GPU_BUDGET_DAY_ENV = "GPU_BUDGET_MIN_PER_DAY"
GPU_BUDGET_HOUR_DEFAULT = 25.0
GPU_BUDGET_DAY_DEFAULT = 90.0


def _cap_seconds(env: str, default_minutes: float) -> float | None:
    """The cap in seconds from the environment; None when it is set to 0 (no cap)."""
    raw = os.environ.get(env, "").strip()
    try:
        minutes = float(raw) if raw else default_minutes
    except ValueError:
        minutes = default_minutes
    return None if minutes <= 0 else minutes * 60.0


class GpuBudget:
    """Counts the seconds this server has kept the GPU endpoint awake, per rolling hour and day."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._awake_until = float("-inf")
        self._ledger: list[tuple[float, float]] = []  # (when, extra awake seconds it bought)

    def _used(self, now: float, window_s: float) -> float:
        return sum(secs for when, secs in self._ledger if now - when < window_s)

    def charge(self) -> bool:
        """Ask to touch the endpoint now. False means the budget is used up: do not touch it.

        A touch while the endpoint is already covered by an earlier one costs nothing, so only
        the extra awake time each touch buys is counted."""
        now = self._clock()
        with self._lock:
            extra = max(0.0, now + GPU_IDLE_S - max(now, self._awake_until))
            if extra <= 0.0:
                return True
            self._ledger = [(w, s) for w, s in self._ledger if now - w < 86_400.0]
            for env, default, window in (
                (GPU_BUDGET_HOUR_ENV, GPU_BUDGET_HOUR_DEFAULT, 3_600.0),
                (GPU_BUDGET_DAY_ENV, GPU_BUDGET_DAY_DEFAULT, 86_400.0),
            ):
                cap = _cap_seconds(env, default)
                if cap is not None and self._used(now, window) + extra > cap:
                    return False
            self._ledger.append((now, extra))
            self._awake_until = now + GPU_IDLE_S
            return True


GPU_BUDGET = GpuBudget()

_WARM = _WarmState()


def status() -> str:
    """The model endpoint's state as far as this process knows: off, ready, waking or asleep."""
    return _WARM.status()


def warm_up(refresh_after: float | None = None) -> str:
    """Wake the model endpoint in the background (see above). Returns the state after the call.
    ``refresh_after`` turns it into a keep-alive: see ``_WarmState.warm_up``."""
    return _WARM.warm_up(refresh_after=refresh_after)
