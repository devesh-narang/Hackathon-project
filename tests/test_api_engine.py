"""/api/redact and /api/restore run the real engine; check them over HTTP."""

import logging

import pytest
from contract_checks import check_redact_response, example
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)
SAMPLES = example("samples")
AADHAAR = "2341 2341 2346"


def post_redact(text, mode="regex", preset="ai_prompt"):
    return client.post("/api/redact", json={"text": text, "mode": mode, "preset": preset})


@pytest.mark.parametrize("sample", SAMPLES, ids=[s["id"] for s in SAMPLES])
def test_redact_every_sample_matches_the_contract(sample):
    r = post_redact(sample["text"])
    assert r.status_code == 200
    check_redact_response(r.json(), sample["text"])


def test_redact_then_restore_round_trip():
    text = SAMPLES[0]["text"]
    redacted = post_redact(text).json()
    assert AADHAAR not in redacted["masked_text"]
    r = client.post(
        "/api/restore", json={"text": redacted["masked_text"], "vault_id": redacted["vault_id"]}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["restored_text"] == text and body["replaced"] == 3
    # A clean round trip: every placeholder came back, nothing invented, nothing new.
    check = body["reply_check"]
    assert check["placeholders_total"] == check["placeholders_used"] == 3
    assert check["unused"] == [] and check["unknown"] == [] and check["new_values"] == []


def test_finetuned_mode_reports_the_fallback():
    body = post_redact(SAMPLES[0]["text"], mode="finetuned").json()
    assert body["fallback_used"] is True
    check_redact_response(body, SAMPLES[0]["text"])


@pytest.mark.parametrize("preset", ["support_screen", "log_file"])
def test_presets_without_a_vault_return_null_vault_id(preset):
    body = post_redact(f"aadhaar {AADHAAR}", preset=preset).json()
    assert body["vault_id"] is None
    assert AADHAAR not in body["masked_text"]


def test_restore_with_an_unknown_vault_is_a_404_error_shape():
    r = client.post("/api/restore", json={"text": "[AADHAAR_1]", "vault_id": "vault_nope"})
    assert r.status_code == 404
    assert r.json() == {
        "error": {"code": "vault_not_found", "message": "unknown or expired vault_id"}
    }


def test_empty_text_is_ok():
    body = post_redact("").json()
    assert body["masked_text"] == "" and body["spans"] == []


def test_exactly_4000_chars_is_ok():
    text = ("aadhaar " + AADHAAR + " ok. " * 1) * 200
    text = text[:4000]
    assert len(text) == 4000
    r = post_redact(text)
    assert r.status_code == 200
    assert "2341 2341" not in r.json()["masked_text"]


def test_request_text_never_reaches_the_logs(caplog):
    caplog.set_level(logging.DEBUG)
    post_redact(f"aadhaar {AADHAAR} pan ABCPE1234F", preset="log_file")
    redacted = post_redact(f"aadhaar {AADHAAR} pan ABCPE1234F").json()
    client.post("/api/restore", json={"text": redacted["masked_text"], "vault_id": "vault_nope"})
    for needle in ("2341", "ABCPE1234F", "aadhaar"):
        assert needle not in caplog.text


def test_model_rate_limiter_counts_per_client_and_window():
    from api.main import ModelRateLimiter

    limiter = ModelRateLimiter(limit=2, window_s=60)
    assert limiter.allow("a", now=0) and limiter.allow("a", now=1)
    assert not limiter.allow("a", now=2)
    assert limiter.allow("b", now=2)  # another client is not affected
    assert limiter.allow("a", now=61)  # the first call has left the window


def test_rate_limited_model_request_falls_back_to_rules(monkeypatch):
    from api import main

    monkeypatch.setattr(main, "MODEL_LIMITER", main.ModelRateLimiter(limit=0))
    r = client.post(
        "/api/redact",
        json={"text": f"aadhaar {AADHAAR}", "mode": "finetuned", "preset": "ai_prompt"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["fallback_used"] is True and AADHAAR not in body["masked_text"]


def test_restore_rejects_a_reply_that_is_too_long():
    red = post_redact(SAMPLES[0]["text"]).json()
    ok = client.post("/api/restore", json={"text": "x" * 50_000, "vault_id": red["vault_id"]})
    too_long = client.post("/api/restore", json={"text": "x" * 50_001, "vault_id": red["vault_id"]})
    assert ok.status_code == 200 and too_long.status_code == 422
