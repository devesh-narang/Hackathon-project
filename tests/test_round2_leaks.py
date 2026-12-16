"""Known leaks found in the round 2 review (16 Dec). Written first so each fix turns one case green.

Every value is synthetic: the Aadhaar passes Verhoeff, the PAN follows the PAN pattern, the GSTIN
checksum is computed below, and the phone is a made-up 10-digit number. Rules only (no model).
"""

import pytest

from shield import engine
from shield.vault import VaultStore

AADHAAR = "2341 2341 2346"
PAN = "ABCPE1234F"
PHONE = "9876543210"

_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_with_checksum(body14: str) -> str:
    """Append the GSTIN mod-36 check character to a 14-character body (state + PAN + entity + Z)."""
    total = 0
    for i, ch in enumerate(body14):
        value = _CHARS.index(ch) * (2 if i % 2 else 1)
        total += value // 36 + value % 36
    return body14 + _CHARS[(36 - total % 36) % 36]


GSTIN = gstin_with_checksum("27" + PAN + "1Z")


def hidden(text: str, secret: str) -> bool:
    """True when the masked text no longer contains the secret, ignoring spaces and dashes."""
    masked = engine.redact(text, "regex", "ai_prompt", store=VaultStore()).masked_text
    squash = lambda s: "".join(ch for ch in s if ch.isalnum())  # noqa: E731
    return squash(secret) not in squash(masked)


# --- Aadhaar groups split by more than one plain separator (rules.py:27,123) ---


@pytest.mark.parametrize(
    "written",
    [
        "2341\n2341\n2346",
        "2341  2341  2346",
        "2341 - 2341 - 2346",
        "2341/2341/2346",
        "2341_2341_2346",
    ],
)
def test_aadhaar_with_unusual_separators_is_hidden(written):
    assert hidden(f"mera aadhaar {written} hai", "234123412346")


# --- Mobile numbers with a leading 0 or unusual grouping (validators.py:123, rules.py:198) ---


@pytest.mark.parametrize(
    "written",
    ["09876543210", "098765 43210", "987 654 3210", "9876 543 210"],
)
def test_phone_formats_are_hidden(written):
    assert hidden(f"call me on {written} please", PHONE)


# --- GSTIN: the PAN inside it must not stay visible ---


def test_gstin_does_not_leave_its_pan_visible():
    assert hidden(f"GSTIN {GSTIN} for the invoice", PAN)


def test_gstin_checksum_helper_is_self_consistent():
    # 15 characters, state code first, PAN in the middle: the shape a detector will match.
    assert len(GSTIN) == 15 and GSTIN[2:12] == PAN


# --- restore() must cope with an AI that rewrites the placeholder ---


@pytest.mark.parametrize(
    "mangled",
    ["[aadhaar_1]", "AADHAAR_1", "[AADHAAR 1]", "[AADHAAR-1]", "\\[AADHAAR\\_1\\]"],
)
def test_restore_accepts_a_mangled_placeholder(mangled):
    store = VaultStore()
    r = engine.redact(f"aadhaar {AADHAAR}", "regex", "ai_prompt", store=store)
    assert r.masked_text == "aadhaar [AADHAAR_1]"
    restored = engine.restore(f"Noted {mangled}.", r.vault_id, store=store)
    assert AADHAAR in restored.restored_text


# --- validators and decoys added with the fixes (AGENTS.md rule 13) ---


def test_gstin_validators():
    from shield import validators as v

    assert v.is_gstin(GSTIN) and v.looks_like_gstin(GSTIN)
    wrong_check = GSTIN[:-1] + ("0" if GSTIN[-1] != "0" else "1")
    assert v.looks_like_gstin(wrong_check) and not v.is_gstin(wrong_check)
    assert not v.looks_like_gstin("50" + GSTIN[2:])  # there is no state code 50
    assert not v.looks_like_gstin("27ABCXE1234F1Z5")  # 4th PAN letter X is not a holder type


@pytest.mark.parametrize(
    "decoy",
    [
        "Order ID 2341 2341 2346 shipped on 12/05/2026",
        "order_2341_2341_2346 and txn 2341/2341/2346",
        "UTR 234123412346 dated 16/12/2026",
        "Invoice 2026-12-16 total 1,23,456.00",
    ],
)
def test_wider_separators_do_not_hide_decoys(decoy):
    masked = engine.redact(decoy, "regex", "ai_prompt", store=VaultStore()).masked_text
    assert masked == decoy


def test_restore_leaves_ordinary_words_and_other_numbers_alone():
    store = VaultStore()
    r = engine.redact(f"aadhaar {AADHAAR}", "regex", "ai_prompt", store=store)
    out = engine.restore("the aadhaar 1 note, AADHAAR_12 and [AADHAAR_1]", r.vault_id, store=store)
    assert out.restored_text == f"the aadhaar 1 note, AADHAAR_12 and {AADHAAR}"
