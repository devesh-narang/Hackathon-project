"""obscura-india API.

/api/redact and /api/restore run the real engine (shield.engine), and /v1/* is the
OpenAI-compatible gateway (api/gateway.py). /api/metrics serves data/results.json (written by
ml/eval.py) and /api/compare serves data/compare_precomputed.json plus live regex and
finetuned runs; each falls back to its shared/examples/ file if the data file is missing.
Request bodies are validated per shared/contract.md; errors are {error:{code, message}}.
When the web playground has been built into web/dist (the Docker image does this), it is served
at /, so one deployed URL is the whole demo.

Privacy: this module never logs request bodies, and error messages never echo the input.
"""

import json
import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from shield import engine, model

from .gateway import router as gateway_router

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = ROOT / "shared" / "examples"
RESULTS_FILE = ROOT / "data" / "results.json"  # written by ml/eval.py
COMPARE_FILE = ROOT / "data" / "compare_precomputed.json"  # slow baselines, run offline
WEB_DIST = ROOT / "web" / "dist"  # the built playground (`npm run build` in web/)
COMPARE_SYSTEMS = ("regex", "presidio", "indic_pii", "privacy_filter", "base_qwen", "finetuned")
LIVE_SYSTEMS = ("regex", "finetuned")  # cheap enough to run on every request
DEFAULT_ORIGINS = ["http://localhost:5173"]


def parse_origins(value: str | None) -> list[str]:
    """Browser origins allowed by CORS, from ``ALLOWED_ORIGINS`` (comma-separated).

    Empty or unset gives the local Vite dev server only. Credentials are never allowed
    (see the middleware below), so even a ``*`` here cannot expose cookies.
    """
    origins = [o.strip().rstrip("/") for o in (value or "").split(",") if o.strip()]
    return origins or list(DEFAULT_ORIGINS)


# Set ALLOWED_ORIGINS on Render to the Vercel URL (plus localhost for development).
ALLOWED_ORIGINS = parse_origins(os.environ.get("ALLOWED_ORIGINS"))


def _load(name: str):
    """Read one example file once at startup."""
    return json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))


EXAMPLES = {
    name: _load(name)
    for name in (
        "health",
        "samples",
        "compare",
        "metrics",
    )
}
SAMPLE_IDS = {s["id"] for s in EXAMPLES["samples"]}
SAMPLE_TEXT = {s["id"]: s["text"] for s in EXAMPLES["samples"]}


def _load_data(path: Path, fallback: str):
    """A data file if it exists, else the example file, so the API never errors at startup."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return EXAMPLES[fallback]


METRICS = _load_data(RESULTS_FILE, "metrics")
PRECOMPUTED = (
    json.loads(COMPARE_FILE.read_text(encoding="utf-8"))["samples"] if COMPARE_FILE.exists() else {}
)

app = FastAPI(title="obscura-india", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,  # no cookies or auth headers cross-origin, ever
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    # Lets the browser read the gateway's masked-item count.
    expose_headers=["x-obscura-india"],
)


# ---- request bodies (shapes from shared/contract.md) ----


class RedactRequest(BaseModel):
    # The example below (shown in /docs "Try it out") uses mode "regex": rules only, so trying the
    # docs never wakes the paid GPU model. The values are made up; the Aadhaar passes its checksum.
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "text": "Mera aadhaar 2341 2341 2346 hai, PAN ABCPE1234F. Refund bhejo.",
                    "mode": "regex",
                    "preset": "ai_prompt",
                }
            ]
        }
    }

    text: str = Field(max_length=4000, description="The text to cover. At most 4,000 characters.")
    mode: Literal["regex", "finetuned"] = Field(
        description="`regex`: rules and checksums only (instant). `finetuned`: rules plus the AI "
        "model, which also finds names and addresses; falls back to the rules if it is asleep."
    )
    preset: Literal["ai_prompt", "support_screen", "log_file"] = Field(
        description="`ai_prompt`: `[AADHAAR_1]` placeholders you can restore. `support_screen`: "
        "masked like `XXXX XXXX 2346`. `log_file`: `[AADHAAR:19d8]`, no vault."
    )


class RestoreRequest(BaseModel):
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "text": "Noted [AADHAAR_1] and [PAN_1].",
                    "vault_id": "vault_paste_the_vault_id_from_/api/redact",
                }
            ]
        }
    }

    text: str = Field(
        max_length=50_000,
        description="Text that contains placeholders such as `[AADHAAR_1]`. At most 50,000 "
        "characters (the reply is also checked for new personal data).",
    )
    vault_id: str = Field(description="The `vault_id` returned by `/api/redact` (kept 30 minutes).")


class CompareRequest(BaseModel):
    text: str | None = Field(default=None, max_length=4000)
    sample_id: str | None = None

    @model_validator(mode="after")
    def _one_of(self):
        if self.text is None and self.sample_id is None:
            raise ValueError("send either text or sample_id")
        return self


# ---- errors: always {error:{code, message}} ----


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    # Report only field names and messages. Never echo the input: it may be PII.
    problems = "; ".join(
        f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}" for e in exc.errors()
    )
    return _error(422, "invalid_request", problems)


@app.exception_handler(StarletteHTTPException)
async def _http_error(_: Request, exc: StarletteHTTPException):
    return _error(
        exc.status_code, "not_found" if exc.status_code == 404 else "http_error", str(exc.detail)
    )


# ---- endpoints ----


@app.get("/api/live")
def live():
    """Liveness for Render's health check: no side effects. /api/health is NOT used for this,
    because every call to it wakes the GPU model, and periodic probes would keep it running."""
    return {"status": "ok"}


@app.get("/api/health")
def health(keep: bool = False):
    # Someone reaching for the demo calls this, so it is also the moment to wake the model
    # endpoint (it scales to zero when idle). warm_up() never blocks. keep=1 is the keep-alive
    # a page sends every ~90 s while it is open and in use: it also re-pings an endpoint that is
    # already up, so the GPU stays on while someone is there and sleeps soon after they leave.
    state = model.warm_up(refresh_after=model.KEEP_ALIVE_AFTER_S) if keep else model.warm_up()
    return {**EXAMPLES["health"], "model_loaded": state == "ready", "model_status": state}


@app.get("/api/samples")
def samples():
    return EXAMPLES["samples"]


class ModelRateLimiter:
    """At most ``limit`` model calls per ``window_s`` seconds per client, in memory only.

    Every "Rules + AI model" request costs GPU time on Modal, and the API is public. Past the
    limit a client still gets an answer: the rules-only result with ``fallback_used`` true,
    exactly as when the model is unavailable, so the page never shows an error. Client keys
    are never logged or written anywhere.
    """

    def __init__(self, limit: int = 30, window_s: float = 60.0, max_clients: int = 10_000):
        self.limit, self.window_s, self.max_clients = limit, window_s, max_clients
        self._calls: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if len(self._calls) >= self.max_clients and key not in self._calls:
                # Memory bound: drop the OLDEST client, never everyone (clearing all would let a
                # flood of made-up keys reset every real visitor's counter).
                del self._calls[next(iter(self._calls))]
            calls = self._calls.setdefault(key, deque())
            while calls and now - calls[0] >= self.window_s:
                calls.popleft()
            if len(calls) >= self.limit:
                return False
            calls.append(now)
            return True


MODEL_LIMITER = ModelRateLimiter(limit=int(os.environ.get("MODEL_RATE_LIMIT_PER_MIN", "30")))
# One shared counter for everybody. The per-client key comes from a header a caller can forge, so
# this is the cap that holds however many addresses are claimed (the GPU budget in shield.model
# is the final backstop on minutes awake).
GLOBAL_MODEL_LIMITER = ModelRateLimiter(
    limit=int(os.environ.get("MODEL_RATE_LIMIT_GLOBAL_PER_MIN", "120")), max_clients=1
)


def _client_key(request: Request) -> str:
    # Render puts the visitor's address first in X-Forwarded-For.
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _redact(text: str, mode: str, preset: str, request: Request) -> dict:
    """engine.redact, with the model call rate-limited per client."""
    if mode == "finetuned" and not (
        MODEL_LIMITER.allow(_client_key(request)) and GLOBAL_MODEL_LIMITER.allow("*")
    ):
        result = engine.redact(text, "regex", preset).to_dict()
        result["fallback_used"] = True
        return result
    return engine.redact(text, mode, preset).to_dict()


@app.post("/api/redact", summary="Cover personal data in a text")
def redact(body: RedactRequest, request: Request):
    # mode="finetuned" also asks the model (MODEL_URL). If it is unset, waking up, slower than
    # 8 s, unusable or rate-limited, the rules answer alone and fallback_used is true.
    return _redact(body.text, body.mode, body.preset, request)


@app.post("/api/restore", summary="Put the real values back into a reply")
def restore(body: RestoreRequest):
    try:
        return engine.restore(body.text, body.vault_id).to_dict()
    except engine.VaultNotFound:
        # Vaults live 30 minutes in memory, so an old id is an expected case.
        return _error(404, "vault_not_found", "unknown or expired vault_id")


@app.post("/api/compare")
def compare(body: CompareRequest, request: Request):
    if body.sample_id is not None and body.sample_id not in SAMPLE_IDS:
        raise HTTPException(status_code=404, detail="unknown sample_id")
    # A sample uses the precomputed results of the slow baselines. Free text gets only the
    # live systems; the others are null, meaning "not run for this input".
    text = SAMPLE_TEXT[body.sample_id] if body.sample_id is not None else body.text
    stored = PRECOMPUTED.get(body.sample_id, {}).get("results", {}) if body.sample_id else {}
    results = {name: stored.get(name) for name in COMPARE_SYSTEMS}
    for mode in LIVE_SYSTEMS:
        start = time.perf_counter()
        r = _redact(text, mode, "ai_prompt", request)
        results[mode] = {
            "masked_text": r["masked_text"],
            "spans": r["spans"],
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }
    return {"sample_id": body.sample_id, "results": results}


@app.get("/api/metrics")
def metrics():
    return METRICS


# POST /v1/chat/completions and GET /v1/models: the OpenAI-compatible gateway.
app.include_router(gateway_router)


# ---- the web playground at / ----


class _Playground(StaticFiles):
    """The built playground's files. Paths under /api and /v1 never fall through to a file
    lookup, so an unknown API path stays a JSON 404 whatever the method (StaticFiles alone
    would answer a POST with 405)."""

    async def __call__(self, scope, receive, send):
        path = scope["path"]
        if path in ("/api", "/v1") or path.startswith(("/api/", "/v1/")):
            raise StarletteHTTPException(status_code=404)
        await super().__call__(scope, receive, send)


def mount_web(target: FastAPI, dist: Path) -> bool:
    """Serve the built playground in ``dist`` at / if there is one. Without a build (local
    development, where the Vite dev server serves the page, and tests) nothing is mounted.

    The page calls /api/... on the server it came from when VITE_API_URL is unset at build
    time, so this needs no CORS entry."""
    if not (dist / "index.html").is_file():
        return False
    target.mount("/", _Playground(directory=dist, html=True), name="web")
    return True


# Mounted last: a mount at / matches every path, so the API routes above must come first.
WEB_MOUNTED = mount_web(app, WEB_DIST)
