"""Checks the stub endpoints (health, samples, compare, metrics, gateway) and the example
files against shared/contract.md. /api/redact and /api/restore are tested in
test_api_engine.py, since they now run the real engine."""

import re

import pytest
from contract_checks import EXAMPLES, check_redact_response, check_spans, example
from fastapi.testclient import TestClient

from api.main import app
from shield.validators import verhoeff_valid

client = TestClient(app)

SYSTEMS = {"regex", "presidio", "indic_pii", "privacy_filter", "base_qwen", "finetuned"}
REDACT_BODY = {"text": "hello", "mode": "regex", "preset": "ai_prompt"}


# ---- GET endpoints ----


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["model_loaded"], bool)
    assert isinstance(body["engine_version"], str)


def test_live_has_no_side_effects(monkeypatch):
    from shield import model

    monkeypatch.setattr(model, "warm_up", lambda: (_ for _ in ()).throw(AssertionError("woke")))
    r = client.get("/api/live")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_health_keep_asks_for_a_keep_alive_ping(monkeypatch):
    from shield import model

    seen = []
    monkeypatch.setattr(
        model, "warm_up", lambda refresh_after=None: seen.append(refresh_after) or "ready"
    )
    client.get("/api/health")
    client.get("/api/health?keep=1")
    assert seen == [None, model.KEEP_ALIVE_AFTER_S]


def test_health_reports_model_off_without_model_url(monkeypatch):
    monkeypatch.delenv("MODEL_URL", raising=False)
    body = client.get("/api/health").json()
    assert body["model_loaded"] is False
    assert body["model_status"] == "off"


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


def test_metrics_serves_eval_results():
    r = client.get("/api/metrics")
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body["is_placeholder"], bool)
    assert set(body["systems"]) == SYSTEMS
    keys = {"leak_rate", "over_redaction", "fidelity", "latency_p50_ms", "latency_p95_ms"}
    for system in body["systems"].values():
        assert keys <= set(system["overall"])
        if system.get("status") == "not_run":  # no invented numbers for systems not run
            assert all(system["overall"][k] is None for k in keys)


def test_metrics_falls_back_to_example(monkeypatch, tmp_path):
    import api.main as main

    assert main._load_data(tmp_path / "missing.json", "metrics")["is_placeholder"] is True


def test_models():
    r = client.get("/v1/models")
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "list"
    assert all({"id", "object"} <= set(m) for m in body["data"])


# ---- example files ----


def test_redact_fallback_example():
    body = example("redact_fallback")
    check_redact_response(body, example("samples")[0]["text"])
    assert body["fallback_used"] is True
    assert all(s["source"] == "rule" for s in body["spans"])


def test_redact_example_matches_contract():
    body = example("redact")
    check_redact_response(body, example("samples")[0]["text"])
    assert body["fallback_used"] is False


# ---- POST stubs ----


@pytest.mark.parametrize(
    "payload, text",
    [({"text": "hello"}, "hello"), ({"sample_id": "kyc-hinglish"}, example("samples")[0]["text"])],
)
def test_compare(payload, text):
    r = client.post("/api/compare", json=payload)
    assert r.status_code == 200
    results = r.json()["results"]
    assert set(results) == SYSTEMS
    for name, res in results.items():
        if res is None:  # null = system not run for this input
            assert name not in {"regex", "finetuned"}
            continue
        assert set(res) == {"masked_text", "spans", "latency_ms"}
        if name in {"regex", "finetuned"}:
            check_spans(res["spans"], len(text))
        else:  # stored baseline output may use the tool's own labels (indic-pii's ORG)
            assert all(0 <= s["start"] < s["end"] <= len(text) for s in res["spans"])


def test_compare_free_text_runs_live_systems_only():
    results = client.post("/api/compare", json={"text": "aadhaar 2341 2341 2346"}).json()["results"]
    assert "[AADHAAR_1]" in results["regex"]["masked_text"]
    assert results["finetuned"] is not None
    assert all(results[s] is None for s in ("presidio", "indic_pii", "privacy_filter", "base_qwen"))


def test_chat_completions():
    body = {"model": "x", "messages": [{"role": "user", "content": "hi"}]}
    r = client.post("/v1/chat/completions", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["object"] == "chat.completion"
    message = data["choices"][0]["message"]
    assert message["role"] == "assistant" and isinstance(message["content"], str)
    assert r.headers["x-obscura-india"].isdigit()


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


# ---- example data hygiene (AGENTS.md section 5, rule 1) ----


def test_every_12_digit_number_in_examples_passes_verhoeff():
    blob = "\n".join(p.read_text(encoding="utf-8") for p in EXAMPLES.glob("*.json"))
    found = re.findall(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)", blob)
    assert found, "expected at least one Aadhaar-shaped number"
    for number in found:
        assert verhoeff_valid(re.sub(r"\D", "", number)), number


def test_samples_cover_the_five_required_scenarios():
    ids = {s["id"] for s in example("samples")}
    assert ids == {
        "kyc-hinglish",
        "sms-log",
        "devanagari-complaint",
        "order-vs-aadhaar",
        "loan-note",
    }
