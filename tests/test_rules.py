"""Unit tests for shield/rules.py. All numbers are synthetic and checksum-valid where it matters."""

import time

import pytest

from shield import rules
from shield.validators import verhoeff_check_digit

AADHAAR = "2341 2341 2346"
ORDER_ID = "483917250263"  # Verhoeff-valid, so it looks exactly like an Aadhaar
# 12-digit decoys that also pass Verhoeff (a UTR and a PF UAN), built, not hand-typed.
UTR = "52341789012" + verhoeff_check_digit("52341789012")
UAN = "30012345678" + verhoeff_check_digit("30012345678")


def found(text):
    """[(label, matched text, action)] for ``text``."""
    return [(s.label, text[s.start : s.end], s.action) for s in rules.find_spans(text)]


def labels(text):
    return [label for label, _, _ in found(text)]


# --- Aadhaar formats ---


@pytest.mark.parametrize(
    "value", [AADHAAR, "234123412346", "2341-2341-2346", "2341 23412346", "2341.2341.2346"]
)
def test_aadhaar_with_context_is_masked_in_every_format(value):
    assert found(f"Mera aadhaar {value} hai") == [("AADHAAR", value, "masked")]


def test_aadhaar_without_context_is_ask():
    assert found(f"number {AADHAAR} here") == [("AADHAAR", AADHAAR, "ask")]


def test_aadhaar_with_bad_checksum_is_only_ask():
    # Fails Verhoeff, so never a confirmed Aadhaar; next to the word "aadhaar" it is still
    # hidden (as "ask") because a typo must not leak the number.
    assert found("aadhaar 2345 6789 0123") == [("AADHAAR", "2345 6789 0123", "ask")]


@pytest.mark.parametrize("word", ["aadhaar", "Aadhar", "ADHAR", "uid", "KYC", "आधार"])
def test_every_aadhaar_context_word_masks(word):
    assert found(f"{word}: {AADHAAR}") == [("AADHAAR", AADHAAR, "masked")]


def test_devanagari_digits_are_scanned_and_original_text_is_sliced():
    text = "आधार नंबर २३४१ २३४१ २३४६ है"
    assert found(text) == [("AADHAAR", "२३४१ २३४१ २३४६", "masked")]


# --- decoys ---


def test_order_id_next_to_order_is_kept():
    assert found(f"order id {ORDER_ID} shipped") == [("AADHAAR", ORDER_ID, "kept")]


@pytest.mark.parametrize(
    "text",
    [
        f"UTR {UTR} credited",
        f"txn ref {UTR}",
        f"PF UAN {UAN}",
        f"invoice {UAN}",
        f"AWB {UTR} tracking",
    ],
)
def test_utr_uan_and_other_decoys_are_kept_not_masked(text):
    assert [a for _, _, a in found(text)] == ["kept"]


def test_real_style_uan_starting_with_1_is_not_an_aadhaar():
    uan = "10012345678" + verhoeff_check_digit("10012345678")
    assert found(f"UAN {uan}") == []


def test_nearest_context_word_wins_when_both_kinds_are_present():
    text = f"order {ORDER_ID}, aadhaar {AADHAAR}"
    assert found(text) == [("AADHAAR", ORDER_ID, "kept"), ("AADHAAR", AADHAAR, "masked")]


def test_refund_is_not_the_decoy_word_ref():
    assert found(f"refund {AADHAAR}") == [("AADHAAR", AADHAAR, "ask")]


def test_context_words_beyond_30_chars_are_ignored():
    text = "aadhaar" + " " * 40 + AADHAAR
    assert found(text) == [("AADHAAR", AADHAAR, "ask")]


def test_number_glued_to_letters_is_skipped():
    assert found(f"TXN{ORDER_ID}") == []


# --- phone ---


@pytest.mark.parametrize("value", ["98765-43210", "98765 43210", "9876543210", "+91 98765 43210"])
def test_phone_formats(value):
    assert found(f"call {value} now") == [("PHONE", value, "masked")]


def test_phone_starting_below_6_is_ignored():
    assert found("call 5876543210") == []


def test_phone_and_aadhaar_side_by_side_are_not_fused():
    assert found(f"aadhaar {AADHAAR} phone 98765 43210") == [
        ("AADHAAR", AADHAAR, "masked"),
        ("PHONE", "98765 43210", "masked"),
    ]


def test_plus_91_phone_beats_aadhaar_lookalike():
    # 91 + a mobile number is 12 digits; with the "+" it is a phone, whatever the checksum.
    assert labels("to=+919876543210") == ["PHONE"]


# --- PAN, UPI, email, IFSC ---


def test_pan_in_lowercase_is_detected():
    assert found("pan abcpe1234f ok") == [("PAN", "abcpe1234f", "masked")]


def test_pan_with_bad_holder_letter_is_ignored():
    assert found("ABCDE1234F") == []


def test_upi_and_email_are_told_apart():
    assert found("rahul.s@okaxis and rahul@gmail.com") == [
        ("UPI", "rahul.s@okaxis", "masked"),
        ("EMAIL", "rahul@gmail.com", "masked"),
    ]


def test_upi_at_sentence_end_excludes_the_full_stop():
    assert found("send to rahul.s@okaxis.") == [("UPI", "rahul.s@okaxis", "masked")]


def test_unknown_handle_is_not_upi():
    assert found("x@unknownbank") == []


def test_ifsc_is_kept_by_default():
    assert found("IFSC HDFC0001234") == [("IFSC", "HDFC0001234", "kept")]


# --- OTP ---


@pytest.mark.parametrize(
    "text, value",
    [
        ("Your OTP is 482915", "482915"),
        ("otp: 4829", "4829"),
        ("One Time Password 123456", "123456"),
        ("ओटीपी 482915", "482915"),
        ("OTP 482915 for order 5551234", "482915"),  # OTP is always masked, decoy word or not
    ],
)
def test_otp_is_always_masked(text, value):
    assert ("OTP", value, "masked") in found(text)


def test_otp_needs_4_to_6_digits():
    assert found("OTP 4829151") == []
    assert found("OTP 482") == []


def test_aadhaar_after_the_word_otp_is_not_an_otp():
    assert labels(f"otp aadhaar {AADHAAR}") == ["AADHAAR"]


# --- account ---


@pytest.mark.parametrize(
    "text, value",
    [
        ("A/c 50100234567891", "50100234567891"),
        ("account number 123456789", "123456789"),
        ("acct no. 123456789012345678", "123456789012345678"),
        ("खाता 123456789012", "123456789012"),
    ],
)
def test_account_after_keyword(text, value):
    assert ("ACCOUNT", value, "masked") in found(text)


def test_account_needs_9_to_18_digits():
    assert found("account 12345678") == []
    assert found("account 1234567890123456789") == []  # 19 digits


def test_account_keyword_beats_aadhaar_lookalike():
    assert found(f"A/c {ORDER_ID}") == [("ACCOUNT", ORDER_ID, "masked")]


# --- card, CVV, expiry ---


@pytest.mark.parametrize("value", ["4111 1111 1111 1111", "4111111111111111", "3782 822463 10005"])
def test_card_numbers(value):
    assert found(f"card {value}") == [("CARD", value, "masked")]


def test_card_with_bad_luhn_is_ignored():
    assert found("card 4111 1111 1111 1112") == []


def test_card_shaped_number_next_to_tracking_is_kept():
    assert found("tracking 4111111111111111") == [("CARD", "4111111111111111", "kept")]


def test_card_cvv_and_expiry_together():
    text = "Card 4111 1111 1111 1111 exp 08/29 cvv 123"
    assert found(text) == [
        ("CARD", "4111 1111 1111 1111", "masked"),
        ("EXPIRY", "08/29", "masked"),
        ("CVV", "123", "masked"),
    ]


@pytest.mark.parametrize(
    "text, value", [("CVV 123", "123"), ("cvc: 1234", "1234"), ("CVV2 987", "987")]
)
def test_cvv(text, value):
    assert found(text) == [("CVV", value, "masked")]


def test_cvv_needs_3_or_4_digits():
    assert found("cvv 12") == []
    assert found("cvv 12345") == []


@pytest.mark.parametrize(
    "text, value",
    [("exp 08/29", "08/29"), ("Valid thru 08/2029", "08/2029"), ("expiry: 12-27", "12-27")],
)
def test_expiry(text, value):
    assert found(text) == [("EXPIRY", value, "masked")]


@pytest.mark.parametrize("text", ["expiry 13/29", "exp 12/12/2026", "expected 08/29"])
def test_expiry_ignores_bad_months_full_dates_and_other_words(text):
    assert found(text) == []


# --- offsets, edge cases, robustness ---


def test_normalise_keeps_a_map_back_to_original_offsets():
    run = rules.normalise("ab 2341-2341 99")[0]
    assert run.digits == "2341234199"
    assert [run.offsets[i] for i in (0, 4, 8)] == [3, 8, 13]
    assert run.shape(0, 2) == (4, 4, 2)
    assert run.span(0, 1) == (3, 12)


def test_dates_and_timestamps_are_not_numbers_of_interest():
    assert found("2026-12-11 10:42:07 INFO ok 11/12 Rs 4,200 by 15 Dec") == []


def test_empty_and_blank_text():
    assert rules.find_spans("") == []
    assert rules.find_spans("   \n ") == []


def test_spans_are_sorted_and_do_not_overlap():
    text = f"aadhaar {AADHAAR} pan ABCPE1234F phone +91 98765 43210 A/c 50100234567891 otp 482915"
    spans = rules.find_spans(text)
    assert len(spans) == 5
    for a, b in zip(spans, spans[1:], strict=False):
        assert a.end <= b.start


def test_a_4000_char_input_is_handled_quickly():
    text = ("Mera aadhaar " + AADHAAR + " hai, ph 98765 43210. " * 1)[:]
    text = (text * 100)[:4000]
    assert len(text) == 4000
    started = time.perf_counter()
    spans = rules.find_spans(text)
    assert time.perf_counter() - started < 2
    assert len(spans) > 100


@pytest.mark.parametrize("text", ["1" * 4000, "1 " * 2000, "a@" * 2000, "9" * 3999 + "x"])
def test_pathological_inputs_do_not_hang(text):
    started = time.perf_counter()
    rules.find_spans(text)
    assert time.perf_counter() - started < 2


# --- fixes found on the training data (12 Dec) ---


def test_otp_keyword_does_not_split_a_pan():
    spans = rules.find_spans("a new address because the OTP for OWFTJ0630D verification is pending")
    assert [(s.label, s.action) for s in spans] == [("PAN", "masked")]


def test_account_keyword_does_not_take_a_plus_phone():
    text = "I opened another account. My phone is +91 73060 38435, email later"
    [span] = rules.find_spans(text)
    assert span.label == "PHONE" and text[span.start : span.end] == "+91 73060 38435"


def test_91_number_next_to_utr_is_not_a_phone():
    [span] = rules.find_spans("mera mobile +916231170480 aur UTR 919650111071 hai")[1:]
    assert span.label == "PHONE" and span.action == "kept"


def test_91_number_next_to_phone_word_is_still_a_phone():
    [span] = rules.find_spans("call me on 919650111071 please")
    assert span.label == "PHONE" and span.action == "masked"


def test_uan_after_account_word_is_a_decoy():
    spans = rules.find_spans("My pension account is linked to UAN 104819286556.")
    assert all(s.label != "ACCOUNT" and s.action != "masked" for s in spans)


def test_ticket_number_is_a_decoy():
    [span] = rules.find_spans("KYC issue raised, ticket 553453861009 is open")
    assert span.action == "kept"


# --- 12 Dec: gaps found by hand on the live site ---------------------------------------------


def _found(text):
    return found(text)


def test_paytm_upi_handle_is_known():
    # @ptyes is Paytm's Yes Bank handle; before, only the phone digits in front were hidden.
    assert _found("bhej do 9810141212@ptyes pe") == [("UPI", "9810141212@ptyes", "masked")]


def test_unknown_upi_handle_is_hidden_as_ask():
    assert _found("pay rahul.k@newbank1 now") == [("UPI", "rahul.k@newbank1", "ask")]


def test_email_is_not_taken_for_an_unknown_upi():
    assert _found("mail rahul.k@example.com") == [("EMAIL", "rahul.k@example.com", "masked")]


def test_checksum_failing_number_called_aadhaar_is_hidden_as_ask():
    text = "mera adhaar number 765678998764 hai"
    assert _found(text) == [("AADHAAR", "765678998764", "ask")]


def test_checksum_failing_number_without_aadhaar_word_stays():
    assert _found("order 765678998764 shipped") == []
    assert _found("number 765678998764 note") == []


def test_decoy_word_nearer_than_aadhaar_word_wins_for_failing_number():
    assert _found("aadhaar linked, UAN 100123456789") == []


def test_aadhaar_spelling_variants_are_context_words():
    for word in ("aadhaar", "aadhar", "adhaar", "adhar", "AADHAAR"):
        assert _found(f"{word} 2341 2341 2346") == [("AADHAAR", "2341 2341 2346", "masked")]


@pytest.mark.parametrize("field", ["orderRef", "order_id", "txnId", "invoice_no", "utrNumber"])
def test_decoy_field_names_keep_the_number(field):
    assert found(f'"{field}": "{ORDER_ID}"') == [("AADHAAR", ORDER_ID, "kept")]


@pytest.mark.parametrize("word", ["Booking ID", "trip", "PNR", "claim no", "policy", "shipment"])
def test_travel_and_insurance_references_keep_the_number(word):
    assert found(f"{word} {ORDER_ID} ka status") == [("AADHAAR", ORDER_ID, "kept")]


def test_aadhaar_word_still_wins_next_to_a_booking_reference():
    assert found(f"booking ke liye aadhaar {AADHAAR} diya") == [("AADHAAR", AADHAAR, "masked")]


def test_decoy_check_set_rates():
    # ml/decoy_check.py: a separate synthetic set, not the frozen test set.
    from ml.decoy_check import build, measure

    result = measure(build(n=200))
    assert result["decoys_hidden"] == 0.0 and result["aadhaar_left_visible"] == 0.0
