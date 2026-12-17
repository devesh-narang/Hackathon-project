"""Tests for the OpenAI-compatible gateway (api/gateway.py).

Demo mode, the x-obscura-india count, a mocked upstream, a dead upstream (clean 502) and,
most importantly, that no personal data reaches the upstream. All values are synthetic.
"""

import json

import pytest
from fastapi.testclient import TestClient

from api import gateway
from api.main import app

client = TestClient(app)
AADHAAR = "2341 2341 2346"
PROMPT = f"Mera aadhaar {AADHAAR} hai, PAN ABCPE1234F. Refund bhejo rahul.s@okaxis pe."


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ("UPSTREAM_BASE_URL", "UPSTREAM_API_KEY", "GATEWAY_DEMO_MODE"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def upstream(monkeypatch):
    """Upstream mode with ``gateway.forward`` replaced by a recorder."""
    monkeypatch.setenv("UPSTREAM_BASE_URL", "https://upstream.test/v1")
    monkeypatch.setenv("UPSTREAM_API_KEY", "test-key-not-real")
    sent = []

    def reply(content):
        def fake_forward(payload):
            sent.append(payload)
            text = content(payload) if callable(content) else content
            return {
                "id": "chatcmpl-x",
                "object": "chat.completion",
                "model": payload.get("model"),
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": text},
                        "finish_reason": "stop",
                    }
                ],
            }

        monkeypatch.setattr(gateway, "forward", fake_forward)
        return sent

    return reply


def chat(content=PROMPT, **extra):
    body = {"model": "gpt-x", "messages": [{"role": "user", "content": content}], **extra}
    return client.post("/v1/chat/completions", json=body)


# --- demo mode ---


def test_demo_mode_is_default_without_upstream():
    assert gateway.demo_mode() is True


def test_demo_round_trip_restores_values():
    r = chat()
    assert r.status_code == 200
    data = r.json()
    assert data["object"] == "chat.completion"
    content = data["choices"][0]["message"]["content"]
    # The canned reply echoes the placeholders, and they come back as the real values.
    assert AADHAAR in content and "ABCPE1234F" in content and "rahul.s@okaxis" in content
    assert "[AADHAAR_1]" not in content


def test_demo_header_counts_masked_items():
    r = chat()
    assert r.headers["x-obscura-india"] == "3"


def test_demo_no_pii():
    r = chat("Kal ki meeting ka agenda bhejo")
    assert r.status_code == 200
    assert r.headers["x-obscura-india"] == "0"
    assert "No personal data" in r.json()["choices"][0]["message"]["content"]


def test_demo_mode_forced_on_even_with_upstream(monkeypatch):
    monkeypatch.setenv("UPSTREAM_BASE_URL", "https://upstream.test/v1")
    monkeypatch.setenv("GATEWAY_DEMO_MODE", "true")

    def boom(payload):
        raise AssertionError("upstream called in demo mode")

    monkeypatch.setattr(gateway, "forward", boom)
    assert chat().status_code == 200


def test_models_in_demo_mode():
    r = client.get("/v1/models")
    assert r.status_code == 200
    assert r.json()["data"][0]["id"] == "obscura-india-demo"


# --- upstream mode ---


def test_upstream_receives_only_masked_text(upstream):
    sent = upstream("ok")
    r = chat(stream=True, temperature=0.2)
    assert r.status_code == 200
    [payload] = sent
    forwarded = json.dumps(payload, ensure_ascii=False)
    for value in (AADHAAR, "234123412346", "ABCPE1234F", "rahul.s@okaxis"):
        assert value not in forwarded
    assert payload["messages"][0]["content"] == (
        "Mera aadhaar [AADHAAR_1] hai, PAN [PAN_1]. Refund bhejo [UPI_1] pe."
    )
    assert payload["stream"] is False  # forced
    assert payload["temperature"] == 0.2  # other parameters pass through
    assert payload["model"] == "gpt-x"


def test_an_api_key_never_reaches_the_upstream_and_comes_back_in_the_reply(upstream):
    # Built at run time from split literals so no realistic key sits in the source.
    import random
    import string

    rng = random.Random(3)
    key = "gh" + "p_" + "".join(rng.choice(string.ascii_letters + string.digits) for _ in range(36))
    sent = upstream(lambda payload: payload["messages"][0]["content"])  # the upstream echoes
    r = chat(f"Deploy failed with token {key}, please check")
    assert r.status_code == 200
    assert key not in json.dumps(sent)  # the upstream saw only a placeholder
    assert "[API_KEY_1]" in sent[0]["messages"][0]["content"]
    assert key in r.json()["choices"][0]["message"]["content"]  # restored for the caller


def test_upstream_reply_is_restored(upstream):
    upstream("Done: verified [AADHAAR_1] and refunded to [UPI_1]. [NAME_7] untouched.")
    r = chat()
    content = r.json()["choices"][0]["message"]["content"]
    assert (
        content == f"Done: verified {AADHAAR} and refunded to rahul.s@okaxis. [NAME_7] untouched."
    )
    assert r.headers["x-obscura-india"] == "3"


def test_one_vault_across_messages(upstream):
    sent = upstream("[PAN_1] and [PAN_2]")
    body = {
        "messages": [
            {"role": "system", "content": "PAN ABCPE1234F is the customer"},
            {"role": "user", "content": "compare abcpe1234f with AAAPZ1234C"},
        ]
    }
    r = client.post("/v1/chat/completions", json=body)
    msgs = sent[0]["messages"]
    assert msgs[0]["content"] == "PAN [PAN_1] is the customer"
    assert msgs[1]["content"] == "compare [PAN_1] with [PAN_2]"
    assert r.json()["choices"][0]["message"]["content"] == "ABCPE1234F and AAAPZ1234C"


def test_content_parts_are_masked(upstream):
    sent = upstream("ok")
    parts = [{"type": "text", "text": "PAN ABCPE1234F"}, {"type": "image_url", "image_url": {}}]
    chat(parts)
    forwarded = sent[0]["messages"][0]["content"]
    assert forwarded[0] == {"type": "text", "text": "PAN [PAN_1]"}
    assert forwarded[1]["type"] == "image_url"


def test_upstream_down_gives_clean_502(monkeypatch):
    # Nothing listens on port 9 (discard), so the connection is refused.
    monkeypatch.setenv("UPSTREAM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(gateway, "UPSTREAM_TIMEOUT_S", 2.0)
    r = chat()
    assert r.status_code == 502
    body = r.json()
    assert body == {
        "error": {"code": "upstream_unavailable", "message": "could not reach the upstream API"}
    }
    assert AADHAAR not in r.text and "ABCPE1234F" not in r.text


def test_upstream_http_error_is_502_without_echo(monkeypatch):
    monkeypatch.setenv("UPSTREAM_BASE_URL", "https://upstream.test/v1")

    def failing(payload):
        raise gateway.UpstreamError("upstream_error", "upstream returned HTTP 429")

    monkeypatch.setattr(gateway, "forward", failing)
    r = chat()
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "upstream_error"
    assert r.headers["x-obscura-india"] == "3"


# --- request validation ---


@pytest.mark.parametrize(
    "body",
    [{}, {"messages": []}, {"messages": "hi"}, {"messages": [{"content": "no role"}]}],
)
def test_bad_requests_have_error_shape(body):
    r = client.post("/v1/chat/completions", json=body)
    assert r.status_code == 422
    assert set(r.json()) == {"error"}
    assert set(r.json()["error"]) == {"code", "message"}


def test_non_json_body():
    r = client.post(
        "/v1/chat/completions", content=b"not json", headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_request"


def test_too_large():
    r = chat("a" * (gateway.MAX_PROMPT_CHARS + 1))
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "too_large"
