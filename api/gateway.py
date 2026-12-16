"""OpenAI-compatible gateway: mask the prompt, call the real model, restore the reply.

    POST /v1/chat/completions   (non-streaming; ``stream`` is forced to false)
    GET  /v1/models

1. Every ``messages[].content`` (a string, or the ``text`` parts of a content list) is masked
   with the ``ai_prompt`` preset. One vault per request, so a value gets the same placeholder
   in every message, and the vault is dropped when the request ends.
2. The masked request goes to ``UPSTREAM_BASE_URL``/chat/completions with
   ``UPSTREAM_API_KEY``. Only masked text ever leaves this server (AGENTS.md rule 4).
3. Placeholders in ``choices[].message.content`` are restored, and the response carries
   ``x-obscura-india: <number of masked items>``.

Demo mode (``GATEWAY_DEMO_MODE=true``, the default when ``UPSTREAM_BASE_URL`` is empty) makes no
upstream call: a canned reply echoes the placeholders, which are restored on the way back, so
the demo never depends on someone else's API key or rate limit.

Privacy: no request or response body is logged, and error messages never echo them.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
import uuid

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from shield import engine, policy
from shield.vault import Vault

router = APIRouter()
log = logging.getLogger(__name__)

UPSTREAM_TIMEOUT_S = 60.0
MAX_PROMPT_CHARS = 100_000  # across all messages
DEMO_MODEL = "obscura-india-demo"
SHIELD_HEADER = "x-obscura-india"
_PLACEHOLDER = re.compile(r"\[[A-Z][A-Z_]*_[0-9]+\]")


def _error(status: int, code: str, message: str, count: int | None = None) -> JSONResponse:
    headers = {SHIELD_HEADER: str(count)} if count is not None else None
    return JSONResponse(
        status_code=status, content={"error": {"code": code, "message": message}}, headers=headers
    )


# ---- configuration (read per request, so a redeploy is not needed to flip demo mode) ----


def upstream_base() -> str:
    return os.environ.get("UPSTREAM_BASE_URL", "").strip().rstrip("/")


def demo_mode() -> bool:
    flag = os.environ.get("GATEWAY_DEMO_MODE", "").strip().lower()
    if flag in ("1", "true", "yes", "on"):
        return True
    if flag in ("0", "false", "no", "off"):
        return False
    return not upstream_base()  # unset: demo unless an upstream is configured


# ---- masking and restoring ----


class _Masker:
    """One vault for the whole request; counts every hidden item."""

    def __init__(self) -> None:
        self.vault = Vault(f"gw_{uuid.uuid4().hex[:12]}", time.monotonic())
        self.count = 0

    def mask(self, text: str) -> str:
        # log_file keeps no vault, so this call only finds spans; the request's own vault
        # then writes the [TYPE_N] placeholders.
        spans = engine.redact(text, "regex", "log_file").spans
        self.count += sum(1 for s in spans if s.action in ("masked", "ask"))
        return policy.apply(text, spans, "ai_prompt", self.vault)


def _mask_content(content, masker: _Masker):
    """Mask a message's content: a string, or a list of parts with ``type: text``."""
    if isinstance(content, str):
        return masker.mask(content)
    if isinstance(content, list):
        out = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                if isinstance(part.get("text"), str):
                    part = {**part, "text": masker.mask(part["text"])}
            out.append(part)
        return out
    return content  # None (tool calls) or anything else passes through


def _mask_messages(messages: list, masker: _Masker) -> list:
    return [{**m, "content": _mask_content(m.get("content"), masker)} for m in messages]


def _content_chars(content) -> int:
    if isinstance(content, str):
        return len(content)
    if isinstance(content, list):
        return sum(
            len(p["text"])
            for p in content
            if isinstance(p, dict) and isinstance(p.get("text"), str)
        )
    return 0


def _restore_choices(data: dict, vault: Vault) -> dict:
    choices = data.get("choices")
    if not isinstance(choices, list):
        return data
    for choice in choices:
        message = choice.get("message") if isinstance(choice, dict) else None
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            message["content"] = vault.restore(message["content"])[0]
    return data


# ---- upstream ----


class UpstreamError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _request_json(url: str, payload: dict | None, api_key: str, timeout: float) -> dict:
    """POST (or GET when ``payload`` is None) JSON with urllib. Raises UpstreamError."""
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        url, data=data, headers=headers, method="POST" if payload is not None else "GET"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Do not pass the upstream body on: it may quote the (masked) prompt or the key name.
        raise UpstreamError("upstream_error", f"upstream returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise UpstreamError("upstream_unavailable", "could not reach the upstream API") from exc
    except ValueError as exc:
        raise UpstreamError("upstream_bad_response", "upstream did not return JSON") from exc
    if not isinstance(body, dict):
        raise UpstreamError("upstream_bad_response", "upstream returned an unexpected shape")
    return body


def forward(payload: dict) -> dict:
    """Send the masked request upstream. Kept as a function so tests can replace it."""
    return _request_json(
        upstream_base() + "/chat/completions",
        payload,
        os.environ.get("UPSTREAM_API_KEY", ""),
        UPSTREAM_TIMEOUT_S,
    )


def _demo_reply(model: str, masked_messages: list) -> dict:
    """A canned answer that quotes the placeholders found in the last user message."""
    last_user = next(
        (m for m in reversed(masked_messages) if isinstance(m, dict) and m.get("role") == "user"),
        None,
    )
    text = last_user.get("content") if last_user else ""
    if isinstance(text, list):
        text = " ".join(p.get("text", "") for p in text if isinstance(p, dict))
    placeholders = list(dict.fromkeys(_PLACEHOLDER.findall(text or "")))
    if placeholders:
        # These placeholders are restored before the reply leaves the gateway, so the user
        # sees their own values: the round trip a real upstream reply would take.
        content = (
            "Demo reply (no upstream model was called). The model would have seen "
            f"{len(placeholders)} placeholder(s) instead of your data. Restored for you: "
            + ", ".join(placeholders)
            + "."
        )
    else:
        content = "Demo mode (no upstream model was called). No personal data was found."
    return {
        "id": f"chatcmpl-demo-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model or DEMO_MODEL,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


# ---- endpoints ----


_CHAT_EXAMPLE = {
    "model": "obscura-india-demo",
    "messages": [
        {
            "role": "user",
            "content": "Mera aadhaar 2341 2341 2346 hai, PAN ABCPE1234F. Refund bhejo.",
        }
    ],
}


@router.post(
    "/v1/chat/completions",
    summary="OpenAI-compatible chat: masks the prompt, restores the reply",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"type": "object", "required": ["messages"]},
                    "example": _CHAT_EXAMPLE,
                }
            },
        }
    },
)
async def chat_completions(request: Request):
    try:
        body = await request.json()
    except ValueError:
        return _error(400, "invalid_request", "body must be JSON")
    if not isinstance(body, dict):
        return _error(400, "invalid_request", "body must be a JSON object")
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        return _error(422, "invalid_request", "messages: must be a non-empty list")
    if not all(isinstance(m, dict) and isinstance(m.get("role"), str) for m in messages):
        return _error(422, "invalid_request", "messages: every item needs a string role")
    if sum(_content_chars(m.get("content")) for m in messages) > MAX_PROMPT_CHARS:
        return _error(413, "too_large", f"messages are longer than {MAX_PROMPT_CHARS} characters")

    # Masking up to 100k characters and the upstream call (up to 60 s) both block, so they run in
    # the thread pool. Done on the event loop they froze the whole server, health check included.
    masker = _Masker()
    masked_messages = await run_in_threadpool(_mask_messages, messages, masker)
    model = body.get("model") if isinstance(body.get("model"), str) else ""

    if demo_mode():
        data = _demo_reply(model, masked_messages)
    else:
        payload = {k: v for k, v in body.items() if k not in ("stream", "stream_options")}
        payload["messages"] = masked_messages
        payload["stream"] = False  # streaming is out of scope; restore needs the whole reply
        try:
            data = await run_in_threadpool(forward, payload)
        except UpstreamError as exc:
            log.warning("upstream failed: %s", exc.code)  # code only, never a body
            return _error(502, exc.code, exc.message, masker.count)

    data = _restore_choices(data, masker.vault)
    return JSONResponse(content=data, headers={SHIELD_HEADER: str(masker.count)})


def _static_models() -> dict:
    return {
        "object": "list",
        "data": [
            {
                "id": DEMO_MODEL,
                "object": "model",
                "created": 1796997000,
                "owned_by": "obscura-india",
            }
        ],
    }


@router.get("/v1/models")
def models():
    if demo_mode():
        return _static_models()
    try:
        return _request_json(
            upstream_base() + "/models", None, os.environ.get("UPSTREAM_API_KEY", ""), 15.0
        )
    except UpstreamError as exc:
        return _error(502, exc.code, exc.message)
