"""Round 2 engine coverage: passport, voter ID, driving licence, vehicle plate, date of birth,
and the Hindi / log-field / receipt decoy words. All values are made up.
"""

import pytest

from ml import decoy_check
from shield import engine, rules, validators
from shield.vault import VaultStore

AADHAAR = "2341 2341 2346"  # passes Verhoeff
DECOY = "234123412346"  # the same digits, as an order id


def masked(text: str) -> str:
    return engine.redact(text, "regex", "ai_prompt", store=VaultStore()).masked_text


# --- validators ---


@pytest.mark.parametrize(
    "plate", ["MH 12 AB 1234", "mh12ab1234", "KA-01-AB-1234", "DL1CAB1234", "22 BH 1234 AA"]
)
def test_vehicle_numbers_accepted(plate):
    assert validators.is_vehicle_number(plate)


@pytest.mark.parametrize("plate", ["XX12AB1234", "MH12AB12", "MH12AB12345", "ABCDEFGHIJ"])
def test_vehicle_numbers_rejected(plate):
    assert not validators.is_vehicle_number(plate)


def test_driving_licence_needs_state_year_and_serial():
    assert validators.is_driving_licence("MH14 20110062821")
    assert validators.is_driving_licence("DL-0420110149646")
    assert not validators.is_driving_licence("XX14 20110062821")  # no such state
    assert not validators.is_driving_licence("MH14 18110062821")  # year not 19xx / 20xx


def test_passport_and_voter_shapes():
    assert validators.is_passport("A1234567") and validators.is_passport("p7654321")
    assert not validators.is_passport("Z1234567")  # Z is never a passport series
    assert not validators.is_passport("A0234567")  # first digit is 1-9
    assert validators.is_voter_id("ABC1234567") and validators.is_voter_id("xyz7654321")
    assert not validators.is_voter_id("AB12345678")


# --- passport and voter ID need their keyword ---


def test_passport_masked_only_next_to_its_word():
    assert (
        masked("passport no A1234567 issued in Delhi") == "passport no [PASSPORT_1] issued in Delhi"
    )
    assert masked("part A1234567 is in stock") == "part A1234567 is in stock"


def test_voter_id_masked_only_next_to_its_word():
    assert masked("Voter ID: ABC1234567 hai") == "Voter ID: [VOTER_ID_1] hai"
    assert masked("txn id TXN1234567 failed") == "txn id TXN1234567 failed"


def test_devanagari_keywords_work():
    assert "A1234567" not in masked("पासपोर्ट नंबर A1234567")
    assert "ABC1234567" not in masked("मतदाता पहचान पत्र ABC1234567")


# --- licence and vehicle plate ---


def test_licence_and_plates_are_hidden_and_restorable():
    text = "DL: MH14 20110062821, bike MH 12 AB 1234, car KA-01-AB-1234"
    store = VaultStore()
    result = engine.redact(text, "regex", "ai_prompt", store=store)
    assert result.masked_text == "DL: [DL_1], bike [VEHICLE_1], car [VEHICLE_2]"
    restored = engine.restore(result.masked_text, result.vault_id, store=store)
    assert restored.restored_text == text


def test_same_plate_written_two_ways_gets_one_placeholder():
    assert masked("MH 12 AB 1234 aur MH12AB1234") == "[VEHICLE_1] aur [VEHICLE_1]"


def test_a_number_that_is_not_a_plate_is_left_alone():
    assert masked("coupon XX12AB1234 applied") == "coupon XX12AB1234 applied"


# --- date of birth ---


@pytest.mark.parametrize(
    "text,hidden",
    [
        ("DOB: 12/05/1990", "12/05/1990"),
        ("date of birth 3 March 1988", "3 March 1988"),
        ("born on 1990-05-12 in Pune", "1990-05-12"),
        ("जन्मतिथि 15-08-1992 है", "15-08-1992"),
    ],
)
def test_dates_next_to_a_birth_word_are_hidden(text, hidden):
    assert hidden not in masked(text)
    assert "[DOB_1]" in masked(text)


@pytest.mark.parametrize(
    "text",
    ["meeting on 12/05/1990", "Order 12/05/1990 shipped", "invoice dated 3 March 1988"],
)
def test_dates_without_a_birth_word_stay_visible(text):
    assert masked(text) == text


def test_only_the_date_nearest_the_birth_word_is_hidden():
    out = masked("DOB: 12/05/1990, order dated 12/05/2026")
    assert out == "DOB: [DOB_1], order dated 12/05/2026"


def test_impossible_dates_are_not_dates_of_birth():
    assert masked("DOB: 45/13/1990") == "DOB: 45/13/1990"


def test_year_limit_follows_the_clock(monkeypatch):
    # The limit used to be a hard-coded 2026; it is now the current year.
    monkeypatch.setattr(rules, "_this_year", lambda: 2030)
    assert masked("DOB: 12/05/2029") == "DOB: [DOB_1]"
    monkeypatch.setattr(rules, "_this_year", lambda: 2026)
    assert masked("DOB: 12/05/2029") == "DOB: 12/05/2029"  # a future year is not a birth date


def test_real_clock_accepts_this_year_and_rejects_next_year():
    year = rules._this_year()
    assert rules._plausible_date(1, 1, year) and not rules._plausible_date(1, 1, year + 1)
    assert rules._plausible_date(31, 12, 1900) and not rules._plausible_date(1, 1, 1899)


def test_keyword_near_is_a_plain_yes_or_no():
    text = "passport no A1234567 and " + "x" * 80 + " passport"
    start = text.index("A1234567")
    end = start + len("A1234567")
    assert rules._has_keyword_near(rules._PASSPORT_WORDS, text, start, end)
    far = "A1234567" + " " * (rules.CONTEXT_WINDOW + 5) + "passport"
    assert not rules._has_keyword_near(rules._PASSPORT_WORDS, far, 0, 8)
    assert not rules._has_keyword_near(rules._PASSPORT_WORDS, "just A1234567 here", 5, 13)


# --- decoy words ---


@pytest.mark.parametrize(
    "text",
    [
        f"ऑर्डर नंबर {DECOY} नहीं आया",
        f"मेरा लेन-देन {DECOY} फेल हो गया",
        f"रसीद {DECOY} खो गई है",
        f"request_id={DECOY} latency=120ms",
        f'{{"trace_id": "{DECOY}", "level": "error"}}',
        f"receipt no {DECOY}",
        f"transaction {DECOY} failed",
    ],
)
def test_reference_numbers_that_pass_the_checksum_stay_visible(text):
    assert masked(text) == text


@pytest.mark.parametrize(
    "text",
    [
        f"आधार {AADHAAR} से बुकिंग {DECOY} करो",
        f"transaction {DECOY} aur aadhaar {AADHAAR}",
        f"Aadhaar update request {DECOY}",  # "request" alone is prose, not a log field
    ],
)
def test_a_real_aadhaar_is_still_hidden_next_to_decoy_words(text):
    assert "[AADHAAR_" in masked(text)


def test_find_spans_labels():
    labels = {
        s.label for s in rules.find_spans("passport A1234567, plate MH 12 AB 1234, DOB 12/05/1990")
    }
    assert {"PASSPORT", "VEHICLE", "DOB"} <= labels


# --- the separate check set (not the frozen test set) ---


@pytest.mark.parametrize("templates", [None, decoy_check.TEMPLATES_DEVANAGARI])
def test_decoy_check_sets_stay_clean(templates):
    result = decoy_check.measure(decoy_check.build(templates=templates))
    assert result["decoys_hidden"] == 0.0
    assert result["aadhaar_left_visible"] == 0.0
