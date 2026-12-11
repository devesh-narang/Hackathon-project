"""DPDP-Shield API.

/api/redact and /api/restore run the real rules engine (shield.engine). The other
endpoints are still stubs that serve the hard-coded example responses in
shared/examples/, so the frontend can build against the final paths and shapes.
Request bodies are validated per shared/contract.md; errors are {error:{code, message}}.

Privacy: this module never logs request bodies, and error messages never echo the input.
"""

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from shield import engine

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "shared" / "examples"
# Origins allowed to call the API from a browser. Add the Vercel URL when it exists.
ALLOWED_ORIGINS = ["http://localhost:5173"]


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
        "chat_completions",
        "models",
    )
}
SAMPLE_IDS = {s["id"] for s in EXAMPLES["samples"]}

app = FastAPI(title="DPDP-Shield", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    # Lets the browser read the gateway's masked-item count.
    expose_headers=["x-dpdp-shield"],
)


# ---- request bodies (shapes from shared/contract.md) ----


class RedactRequest(BaseModel):
    text: str = Field(max_length=4000)
    mode: Literal["regex", "finetuned"]
    preset: Literal["ai_prompt", "support_screen", "log_file"]


class RestoreRequest(BaseModel):
    text: str
    vault_id: str


class CompareRequest(BaseModel):
    text: str | None = Field(default=None, max_length=4000)
    sample_id: str | None = None

    @model_validator(mode="after")
    def _one_of(self):
        if self.text is None and self.sample_id is None:
            raise ValueError("send either text or sample_id")
        return self


class ChatRequest(BaseModel):
    model: str | None = None
    messages: list[dict]
    stream: bool | None = None  # the gateway forces non-streaming either way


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


@app.get("/api/health")
def health():
    return EXAMPLES["health"]


@app.get("/api/samples")
def samples():
    return EXAMPLES["samples"]


@app.post("/api/redact")
def redact(body: RedactRequest):
    # mode="finetuned" has no model behind it yet: the engine runs the rules and sets
    # fallback_used=true, exactly what it will do later when the model times out.
    return engine.redact(body.text, body.mode, body.preset).to_dict()


@app.post("/api/restore")
def restore(body: RestoreRequest):
    try:
        return engine.restore(body.text, body.vault_id).to_dict()
    except engine.VaultNotFound:
        # Vaults live 30 minutes in memory, so an old id is an expected case.
        return _error(404, "vault_not_found", "unknown or expired vault_id")


@app.post("/api/compare")
def compare(body: CompareRequest):
    if body.sample_id is not None and body.sample_id not in SAMPLE_IDS:
        raise HTTPException(status_code=404, detail="unknown sample_id")
    return EXAMPLES["compare"]


@app.get("/api/metrics")
def metrics():
    return EXAMPLES["metrics"]


@app.post("/v1/chat/completions")
def chat_completions(_: ChatRequest):
    # The real gateway sends the count of masked items in this header.
    return JSONResponse(content=EXAMPLES["chat_completions"], headers={"x-dpdp-shield": "2"})


@app.get("/v1/models")
def models():
    return EXAMPLES["models"]
