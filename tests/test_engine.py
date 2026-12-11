"""Tests for shield.engine and shield.policy: the three presets, restore, and edge cases."""

import hashlib
import hmac
import logging
import re
import time

import pytest
from contract_checks import example

from shield import engine
from shield.policy import PRESETS
from shield.vault import VaultNotFound, VaultStore

AADHAAR = "2341 2341 2346"
SAMPLES = example("samples")


@pytest.fixture
def store():
    return VaultStore()


def redact(text, preset="ai_prompt", mode="regex", store=None):
    return engine.redact(text, mode, preset, store=store)


# --- ai_prompt and restore ---


def test_ai_prompt_masks_with_numbered_placeholders(store):
    r = redact(f"aadhaar {AADHAAR}, pan ABCPE1234F, upi rahul.s@okaxis", store=store)
    assert r.masked_text == "aadhaar [AADHAAR_1], pan [PAN_1], upi [UPI_1]"
    assert r.vault_id and r.fallback_used is False


def test_same_value_twice_reuses_the_placeholder(store):
    r = redact(f"aadhaar {AADHAAR} ... again aadhaar 234123412346", store=store)
    assert r.masked_text == "aadhaar [AADHAAR_1] ... again aadhaar [AADHAAR_1]"


@pytest.mark.parametrize("sample", SAMPLES, ids=[s["id"] for s in SAMPLES])
def test_restore_round_trip_on_every_sample(sample, store):
    r = redact(sample["text"], store=store)
    assert engine.restore(r.masked_text, r.vault_id, store=store).restored_text == sample["text"]


def test_restore_counts_replacements_and_handles_edited_text(store):
    r = redact(f"aadhaar {AADHAAR} upi rahul.s@okaxis", store=store)
    reply = "Verified [AADHAAR_1]; refund to [UPI_1]. Ref [AADHAAR_1]."
    out = engine.restore(reply, r.vault_id, store=store)
    assert out.restored_text == f"Verified {AADHAAR}; refund to rahul.s@okaxis. Ref {AADHAAR}."
    assert out.replaced == 3


def test_restore_with_unknown_or_expired_vault_raises(store):
    with pytest.raises(VaultNotFound):
        engine.restore("[AADHAAR_1]", "vault_nope", store=store)
    clock = [0.0]
    short = VaultStore(ttl=10, clock=lambda: clock[0])
    r = redact(f"aadhaar {AADHAAR}", store=short)
    clock[0] = 11
    with pytest.raises(VaultNotFound):
        engine.restore(r.masked_text, r.vault_id, store=short)


def test_order_id_is_left_in_place_and_aadhaar_is_masked(store):
    text = "order no 483917250263 and aadhaar " + AADHAAR
    r = redact(text, store=store)
    assert r.masked_text == "order no 483917250263 and aadhaar [AADHAAR_1]"
    assert [s.action for s in r.spans] == ["kept", "masked"]


def test_undecided_ask_span_is_masked_to_fail_safe(store):
    r = redact(f"just {AADHAAR}", store=store)
    assert [s.action for s in r.spans] == ["ask"]
    assert r.masked_text == "just [AADHAAR_1]"


def test_spans_use_offsets_into_the_original_text(store):
    text = "नाम रमेश, आधार " + AADHAAR + " है"
    r = redact(text, store=store)
    s = r.spans[0]
    assert text[s.start : s.end] == AADHAAR


# --- support_screen ---


def test_support_screen_shows_last_four_only(store):
    text = "aadhaar 234123412346, card 4111 1111 1111 1111, A/c 50100234567891, phone 98765 43210"
    r = redact(text, "support_screen", store=store)
    assert r.masked_text == (
        "aadhaar XXXX XXXX 2346, card XXXX XXXX XXXX 1111, A/c XXXXXXXXXX7891, phone [PHONE]"
    )
    assert r.vault_id is None
    assert len(store) == 0


def test_support_screen_aadhaar_is_uidai_style_for_any_input_format():
    for value in ("234123412346", "2341-2341-2346", "2341 23412346"):
        assert redact(f"aadhaar {value}", "support_screen").masked_text == "aadhaar XXXX XXXX 2346"


def test_support_screen_hides_card_secrets_completely():
    r = redact("exp 08/29 cvv 123 otp 482915", "support_screen")
    assert r.masked_text == "exp [EXPIRY] cvv [CVV] otp [OTP]"


# --- log_file ---


def tag(key, value, label):
    digest = hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()
    return f"[{label}:{digest[:4]}]"


def test_log_file_uses_hmac_tags_with_the_env_key(monkeypatch, store):
    monkeypatch.setenv("SHIELD_HMAC_KEY", "test-key")
    r = redact(f"aadhaar {AADHAAR} pan ABCPE1234F", "log_file", store=store)
    assert r.masked_text == (
        f"aadhaar {tag('test-key', '234123412346', 'AADHAAR')} "
        f"pan {tag('test-key', 'abcpe1234f', 'PAN')}"
    )
    assert re.search(r"\[AADHAAR:[0-9a-f]{4}\]", r.masked_text)


def test_log_file_has_no_vault_entry(store):
    r = redact(f"aadhaar {AADHAAR}", "log_file", store=store)
    assert r.vault_id is None
    assert len(store) == 0


def test_log_file_same_value_same_tag_in_any_format(monkeypatch):
    monkeypatch.setenv("SHIELD_HMAC_KEY", "k")
    a = redact(f"aadhaar {AADHAAR}", "log_file").masked_text
    b = redact("aadhaar 234123412346", "log_file").masked_text
    assert a == b


def test_log_file_tag_depends_on_the_key(monkeypatch):
    text = f"aadhaar {AADHAAR} phone 98765 43210 pan ABCPE1234F upi rahul.s@okaxis"
    monkeypatch.setenv("SHIELD_HMAC_KEY", "key-one")
    one = redact(text, "log_file").masked_text
    monkeypatch.setenv("SHIELD_HMAC_KEY", "key-two")
    assert redact(text, "log_file").masked_text != one


def test_log_file_works_with_the_dev_default_key(monkeypatch):
    monkeypatch.delenv("SHIELD_HMAC_KEY", raising=False)
    assert re.search(
        r"\[AADHAAR:[0-9a-f]{4}\]", redact(f"aadhaar {AADHAAR}", "log_file").masked_text
    )


# --- modes, errors, edge cases ---


def test_finetuned_mode_falls_back_to_the_rules(store):
    text = f"aadhaar {AADHAAR}"
    regex, tuned = (
        redact(text, mode="regex", store=store),
        redact(text, mode="finetuned", store=store),
    )
    assert tuned.fallback_used is True and regex.fallback_used is False
    assert tuned.spans == regex.spans
    assert tuned.masked_text == regex.masked_text


def test_unknown_mode_and_preset_are_errors():
    with pytest.raises(ValueError):
        engine.redact("x", mode="magic")
    with pytest.raises(ValueError):
        engine.redact("x", preset="other")


@pytest.mark.parametrize("preset", PRESETS)
def test_empty_string(preset, store):
    r = redact("", preset, store=store)
    assert r.masked_text == "" and r.spans == []


def test_text_without_personal_data_is_unchanged(store):
    text = "Order delivered on 11/12, thank you! Rs 4,200 only."
    assert redact(text, store=store).masked_text == text


@pytest.mark.parametrize("text", ["", "nothing to hide here"])
def test_ai_prompt_always_returns_a_usable_vault_id(text, store):
    r = redact(text, store=store)
    assert isinstance(r.vault_id, str)
    assert engine.restore("[AADHAAR_1]", r.vault_id, store=store).replaced == 0


def test_a_custom_empty_store_is_used_not_the_global_one(store):
    r = redact(f"aadhaar {AADHAAR}", store=store)
    assert len(store) == 1
    assert engine.restore(r.masked_text, r.vault_id, store=store).replaced == 1


def test_a_4000_char_input_is_fully_masked_and_fast(store):
    chunk = f"Mera aadhaar {AADHAAR} hai, ph 98765 43210. "
    text = (chunk * 100)[:4000]
    started = time.perf_counter()
    r = redact(text, store=store)
    assert time.perf_counter() - started < 2
    assert len(text) == 4000 and "2341" not in r.masked_text
    assert r.latency_ms >= 0


def test_latency_is_reported_in_ms(store):
    assert isinstance(redact(f"aadhaar {AADHAAR}", store=store).latency_ms, float)


# --- privacy: nothing is logged ---


def test_redact_and_restore_never_log_the_text(caplog, store):
    caplog.set_level(logging.DEBUG)
    r = redact(f"aadhaar {AADHAAR} pan ABCPE1234F", "log_file", store=store)
    r = redact(f"aadhaar {AADHAAR} pan ABCPE1234F", store=store)
    engine.restore(r.masked_text, r.vault_id, store=store)
    for needle in ("2341", "ABCPE", "aadhaar"):
        assert needle not in caplog.text


# --- consistency with the example files Tanishq builds against ---


def test_engine_matches_the_documented_rules_only_example():
    sample = SAMPLES[0]["text"]
    fallback = example("redact_fallback")
    r = engine.redact(sample, "finetuned", "ai_prompt").to_dict()
    assert r["masked_text"] == fallback["masked_text"]
    assert r["spans"] == fallback["spans"]
    assert r["fallback_used"] is True
    assert example("compare")["results"]["regex"]["spans"] == r["spans"]
