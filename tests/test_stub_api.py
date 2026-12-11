"""Checks the stub API (and its example files) against shared/contract.md."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)
EXAMPLES = Path(__file__).resolve().parent.parent / "shared" / "examples"

SYSTEMS = {"regex", "presidio", "indic_pii", "privacy_filter", "base_qwen", "finetuned"}
SPAN_KEYS = {"start", "end", "label", "source", "confidence", "action"}
LABELS = {
    "AADHAAR",
    "PAN",
    "PHONE",
    "EMAIL",
    "UPI",
    "ACCOUNT",
    "CARD",
    "OTP",
    "NAME",
    "ADDRESS",
    "DOB",
    "PASSPORT",
    "VOTER_ID",
    "DL",
    "VEHICLE",
    "GSTIN",
    "IFSC",
}
REDACT_BODY = {"text": "hello", "mode": "regex", "preset": "ai_prompt"}


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


# Local Verhoeff check. Swap for shield.validators once that module exists.
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def verhoeff_ok(number: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def check_spans(spans, text_len=None):
    """Each span has the contract's fields and values; offsets are in range and don't overlap."""
    last_end = 0
    for s in sorted(spans, key=lambda s: s["start"]):
        assert set(s) == SPAN_KEYS
        assert s["label"] in LABELS
        assert s["source"] in {"rule", "model"}
        assert s["action"] in {"masked", "kept", "ask"}
        assert isinstance(s["confidence"], float) and 0 <= s["confidence"] <= 1
        assert 0 <= s["start"] < s["end"]
        assert s["start"] >= last_end, "spans overlap"
        if text_len is not None:
            assert s["end"] <= text_len
        last_end = s["end"]


def check_redact_response(body, source_text):
    assert set(body) == {"masked_text", "spans", "vault_id", "latency_ms", "fallback_used"}
    assert isinstance(body["masked_text"], str) and isinstance(body["vault_id"], str)
    assert isinstance(body["latency_ms"], (int, float))
    assert isinstance(body["fallback_used"], bool)
    check_spans(body["spans"], len(source_text))
    # Masked spans must be gone from the output; kept spans must still be there.
    for s in body["spans"]:
        value = source_text[s["start"] : s["end"]]
        assert (value in body["masked_text"]) == (s["action"] != "masked")


# ---- GET endpoints ----


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["model_loaded"], bool)
    assert isinstance(body["engine_version"], str)


def test_samples():
    r = client.get("/api/samples")
    assert r.status_code == 200
    samples = r.json()
    assert len(samples) == 5
    assert len({s["id"] for s in samples}) == 5
    for s in samples:
        assert set(s) == {"id", "title", "text", "tags"}
        assert 0 < len(s["text"]) <= 4000
        assert s["tags"] and all(isinstance(t, str) for t in s["tags"])
    tags = {t for s in samples for t in s["tags"]}
    assert {"hinglish", "devanagari", "decoy", "sms", "loan"} <= tags


def test_metrics_is_marked_placeholder():
    r = client.get("/api/metrics")
    assert r.status_code == 200
    body = r.json()
    assert body["is_placeholder"] is True
    assert set(body["systems"]) == SYSTEMS
    for system in body["systems"].values():
        assert set(system["overall"]) == {
            "leak_rate",
            "over_redaction",
            "fidelity",
            "latency_p50_ms",
            "latency_p95_ms",
        }
        assert all(v is None for v in system["overall"].values())  # no invented numbers


def test_models():
    r = client.get("/v1/models")
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "list"
    assert all({"id", "object"} <= set(m) for m in body["data"])


# ---- POST endpoints ----


def test_redact_matches_contract_and_sample_text():
    r = client.post("/api/redact", json=REDACT_BODY)
    assert r.status_code == 200
    check_redact_response(r.json(), example("samples")[0]["text"])


def test_redact_fallback_example():
    body = example("redact_fallback")
    check_redact_response(body, example("samples")[0]["text"])
    assert body["fallback_used"] is True
    assert all(s["source"] == "rule" for s in body["spans"])


def test_restore():
    r = client.post("/api/restore", json={"text": "[AADHAAR_1]", "vault_id": "vault_x"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"restored_text", "replaced"}
    assert isinstance(body["replaced"], int)
    assert body["restored_text"] == example("samples")[0]["text"]


@pytest.mark.parametrize("payload", [{"text": "hello"}, {"sample_id": "kyc-hinglish"}])
def test_compare(payload):
    r = client.post("/api/compare", json=payload)
    assert r.status_code == 200
    results = r.json()["results"]
    assert set(results) == SYSTEMS
    text = example("samples")[0]["text"]
    for res in results.values():
        assert set(res) == {"masked_text", "spans", "latency_ms"}
        check_spans(res["spans"], len(text))


def test_chat_completions():
    body = {"model": "x", "messages": [{"role": "user", "content": "hi"}]}
    r = client.post("/v1/chat/completions", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["object"] == "chat.completion"
    message = data["choices"][0]["message"]
    assert message["role"] == "assistant" and isinstance(message["content"], str)
    assert r.headers["x-dpdp-shield"].isdigit()


# ---- errors: {error:{code, message}} ----


def assert_error(r, status):
    assert r.status_code == status
    body = r.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    return body["error"]


def test_unknown_sample_is_404_with_error_shape():
    assert_error(client.post("/api/compare", json={"sample_id": "nope"}), 404)


def test_unknown_path_has_error_shape():
    assert_error(client.get("/api/nope"), 404)


@pytest.mark.parametrize(
    "bad",
    [
        {**REDACT_BODY, "mode": "magic"},
        {**REDACT_BODY, "preset": "other"},
        {"mode": "regex", "preset": "ai_prompt"},
    ],
)
def test_redact_rejects_bad_body(bad):
    assert_error(client.post("/api/redact", json=bad), 422)


def test_redact_rejects_text_over_4000_chars_without_echoing_it():
    secret = "SECRET-MARKER-" + "x" * 4000
    err = assert_error(client.post("/api/redact", json={**REDACT_BODY, "text": secret}), 422)
    assert "SECRET-MARKER" not in err["message"]  # never echo user text


def test_compare_needs_text_or_sample_id():
    assert_error(client.post("/api/compare", json={}), 422)


# ---- CORS ----


def test_cors_allows_vite_dev_origin_only():
    ok = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_cors_preflight_for_post():
    r = client.options(
        "/api/redact",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


# ---- example data hygiene (AGENTS.md §5, rule 1) ----


def test_every_12_digit_number_in_examples_passes_verhoeff():
    blob = "\n".join(p.read_text(encoding="utf-8") for p in EXAMPLES.glob("*.json"))
    found = re.findall(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)", blob)
    assert found, "expected at least one Aadhaar-shaped number"
    for number in found:
        assert verhoeff_ok(re.sub(r"\D", "", number)), number


def test_samples_cover_the_five_required_scenarios():
    ids = {s["id"] for s in example("samples")}
    assert ids == {
        "kyc-hinglish",
        "sms-log",
        "devanagari-complaint",
        "order-vs-aadhaar",
        "loan-note",
    }
