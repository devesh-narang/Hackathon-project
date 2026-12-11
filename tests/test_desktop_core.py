"""Tests for desktop.core: masking, restoring, the session vault's TTL, detection and config.

All values are synthetic. 2341 2341 2346 and 483917250263 are Verhoeff-valid fakes.
"""

import json

import pytest

from desktop import core
from desktop.core import DEFAULT_CONFIG, Core, TextTooLong, load_config

AADHAAR = "2341 2341 2346"
DECOY = "483917250263"  # passes Verhoeff, so only its "order" context keeps it


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def c(clock):
    return Core(clock=clock)


# --- masking and restoring ---


def test_round_trip_ai_prompt(c):
    text = f"Mera aadhaar {AADHAAR} hai, PAN ABCPE1234F, UPI rahul.s@okaxis"
    masked, summary = c.mask_text(text)
    assert masked == "Mera aadhaar [AADHAAR_1] hai, PAN [PAN_1], UPI [UPI_1]"
    assert summary == ["Aadhaar", "PAN", "UPI ID"]
    restored, count = c.restore_text(masked)
    assert restored == text
    assert count == 3


def test_aadhaar_with_context_is_masked(c):
    masked, summary = c.mask_text(f"aadhaar number {AADHAAR}")
    assert AADHAAR not in masked
    assert "[AADHAAR_1]" in masked
    assert summary == ["Aadhaar"]


def test_pan_masked(c):
    masked, summary = c.mask_text("PAN: ABCPE1234F")
    assert masked == "PAN: [PAN_1]"
    assert summary == ["PAN"]


def test_upi_masked(c):
    masked, summary = c.mask_text("pay to rahul.s@okaxis please")
    assert masked == "pay to [UPI_1] please"
    assert summary == ["UPI ID"]


def test_decoy_order_id_is_kept(c):
    text = f"Order ID {DECOY} shipped today"
    masked, summary = c.mask_text(text)
    assert masked == text
    assert summary == []


def test_devanagari_aadhaar_context(c):
    masked, summary = c.mask_text(f"मेरा आधार {AADHAAR} है")
    assert masked == "मेरा आधार [AADHAAR_1] है"
    assert summary == ["Aadhaar"]


def test_empty_string(c):
    assert c.mask_text("") == ("", [])
    assert c.restore_text("") == ("", 0)
    assert c.detect("") == []


def test_text_without_pii_is_unchanged(c):
    text = "Kal meeting 3 baje hai, agenda bhej dena."
    assert c.mask_text(text) == (text, [])


def test_ask_number_is_masked_and_listed(c):
    # A checksum-valid number with no context word is "ask": hidden by default.
    masked, summary = c.mask_text(f"number {AADHAAR} note")
    assert AADHAAR not in masked
    assert summary == ["Aadhaar"]


def test_same_value_across_two_masks_shares_a_placeholder(c):
    first, _ = c.mask_text("PAN ABCPE1234F")
    second, _ = c.mask_text("again abcpe1234f and AAAPZ1234C")
    assert first == "PAN [PAN_1]"
    assert second == "again [PAN_1] and [PAN_2]"
    restored, count = c.restore_text("[PAN_1] / [PAN_2]")
    assert restored == "ABCPE1234F / AAAPZ1234C"
    assert count == 2


def test_restore_leaves_unknown_placeholders(c):
    c.mask_text("PAN ABCPE1234F")
    restored, count = c.restore_text("[PAN_1] and [NAME_9]")
    assert restored == "ABCPE1234F and [NAME_9]"
    assert count == 1


def test_restore_without_any_mask_does_nothing(c):
    assert c.restore_text("[PAN_1]") == ("[PAN_1]", 0)


# --- TTL ---


def test_vault_expires_after_30_minutes(c, clock):
    masked, _ = c.mask_text("PAN ABCPE1234F")
    clock.now += 29 * 60
    assert c.restore_text(masked) == ("PAN ABCPE1234F", 1)
    clock.now += 2 * 60  # 31 minutes after the mask
    assert c.restore_text(masked) == (masked, 0)
    assert c.vault_size() == 0


def test_new_mask_after_expiry_starts_a_fresh_vault(c, clock):
    c.mask_text("PAN ABCPE1234F")
    clock.now += 31 * 60
    masked, _ = c.mask_text("PAN AAAPZ1234C")
    assert masked == "PAN [PAN_1]"
    assert c.restore_text(masked) == ("PAN AAAPZ1234C", 1)


def test_ttl_is_from_creation_not_last_use(c, clock):
    c.mask_text("PAN ABCPE1234F")
    clock.now += 20 * 60
    c.mask_text("PAN AAAPZ1234C")  # same vault, does not extend its life
    clock.now += 11 * 60
    assert c.restore_text("[PAN_1]") == ("[PAN_1]", 0)


def test_clear_forgets_values(c):
    masked, _ = c.mask_text("PAN ABCPE1234F")
    c.clear()
    assert c.restore_text(masked) == (masked, 0)


# --- presets ---


def test_support_screen_preset(c):
    masked, summary = c.mask_text(f"aadhaar {AADHAAR}, PAN ABCPE1234F", "support_screen")
    assert masked == "aadhaar XXXX XXXX 2346, PAN [PAN]"
    assert summary == ["Aadhaar", "PAN"]
    assert c.vault_size() == 0  # partial masks are not reversible, so nothing is stored


def test_log_file_preset(c):
    masked, summary = c.mask_text("PAN ABCPE1234F", "log_file")
    assert masked.startswith("PAN [PAN:") and "ABCPE1234F" not in masked
    assert summary == ["PAN"]
    assert c.vault_size() == 0


def test_unknown_preset_raises(c):
    with pytest.raises(ValueError):
        c.mask_text("PAN ABCPE1234F", "nope")


# --- detect ---


def test_detect_returns_summary_only(c):
    assert c.detect(f"aadhaar {AADHAAR} PAN ABCPE1234F") == ["Aadhaar", "PAN"]
    assert c.vault_size() == 0


def test_detect_ignores_kept_decoys(c):
    assert c.detect(f"order {DECOY}") == []


def test_detect_phone_and_email(c):
    assert c.detect("call 9876543210 or mail a.b@example.com") == ["Email", "Phone"]


def test_too_long_text_is_refused(c):
    with pytest.raises(TextTooLong):
        c.mask_text("a" * (core.MAX_CHARS + 1))
    assert c.detect("a" * (core.MAX_CHARS + 1)) == []


def test_module_level_helpers():
    masked, summary = core.mask_text("PAN ABCPE1234F")
    assert summary == ["PAN"]
    assert core.restore_text(masked)[0] == "PAN ABCPE1234F"
    assert core.detect("PAN ABCPE1234F") == ["PAN"]


# --- config ---


def test_config_defaults_when_file_missing(tmp_path):
    assert load_config(tmp_path / "missing.json") == DEFAULT_CONFIG


def test_config_defaults_on_bad_json(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_config(path) == DEFAULT_CONFIG


def test_config_defaults_when_not_an_object(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("[1, 2]", encoding="utf-8")
    assert load_config(path) == DEFAULT_CONFIG


def test_config_values_override_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"preset": "log_file", "poll_ms": 1000, "guard_enabled": False, "x": 1}),
        encoding="utf-8",
    )
    config = load_config(path)
    assert config["preset"] == "log_file"
    assert config["poll_ms"] == 1000
    assert config["guard_enabled"] is False
    assert "x" not in config
    assert config["hotkey_mask"] == "ctrl+alt+m"


def test_config_bad_values_fall_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"preset": "nope", "poll_ms": "fast", "guard_enabled": 1, "hotkey_mask": "  "}),
        encoding="utf-8",
    )
    config = load_config(path)
    assert config == DEFAULT_CONFIG


def test_default_config_values():
    assert DEFAULT_CONFIG == {
        "hotkey_mask": "ctrl+alt+m",
        "hotkey_restore": "ctrl+alt+r",
        "preset": "ai_prompt",
        "guard_enabled": True,
        "poll_ms": 500,
        "use_model": False,
        "model_url": "",
        "website_url": "",
    }
