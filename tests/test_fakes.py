"""Every generated value must pass its validator; decoys must look like IDs; seeds must work."""

import datetime
import json
import re

import pytest

from ml import fakes
from ml.fakes import SLOTS, Faker, name_pools
from shield import validators as v

N = 300  # draws per generator


def draw(method, n=N, seed=7, **kw):
    f = Faker(seed)
    return [getattr(f, method)(**kw) for _ in range(n)]


def digits(text):
    return re.sub(r"[^0-9]", "", text)


# --- Aadhaar ---


def test_aadhaar_always_validates_and_is_never_a_palindrome():
    for value in draw("aadhaar"):
        d = digits(value)
        assert v.is_aadhaar(value)
        assert d[0] in "23456789" and d != d[::-1] and len(d) == 12


@pytest.mark.parametrize(
    "fmt, pattern",
    [
        ("spaced", r"\d{4} \d{4} \d{4}"),
        ("plain", r"\d{12}"),
        ("dashed", r"\d{4}-\d{4}-\d{4}"),
        ("split48", r"\d{4} \d{8}"),
    ],
)
def test_aadhaar_in_each_of_the_four_formats(fmt, pattern):
    for value in draw("aadhaar", n=50, fmt=fmt):
        assert re.fullmatch(pattern, value) and v.is_aadhaar(value)


def test_default_aadhaar_mix_uses_all_four_formats():
    shapes = {re.sub(r"\d", "9", x) for x in draw("aadhaar")}
    assert shapes == {"9999 9999 9999", "999999999999", "9999-9999-9999", "9999 99999999"}


# --- PAN, phone, email, UPI ---


def test_pan_is_valid_and_sometimes_lowercase():
    pans = draw("pan")
    assert all(v.is_pan(p) for p in pans)
    assert any(p.islower() for p in pans) and any(p.isupper() for p in pans)
    assert all(p.upper()[3] in "ABCFGHJLPT" for p in pans)


def test_phone_is_valid_in_every_format():
    phones = draw("phone")
    assert all(v.is_indian_mobile(p) for p in phones)
    kinds = {re.sub(r"\d", "9", p.replace("+91", "+X")) for p in phones}
    assert kinds == {
        "9999999999", "99999 99999", "99999-99999", "+X 99999 99999", "+X-9999999999",
        "+X9999999999",
    }  # fmt: skip


def test_email_validates():
    assert all(v.is_email(e) for e in draw("email"))


def test_upi_uses_a_real_handle_and_validates():
    for u in draw("upi"):
        assert v.is_upi(u)
        assert u.split("@")[1] in fakes.UPI_HANDLES
    assert set(fakes.UPI_HANDLES) <= v.KNOWN_UPI_HANDLES


# --- accounts, cards ---


def test_account_is_9_to_18_digits_and_is_not_mistakable_for_other_ids():
    accounts = draw("account", n=600)
    assert all(a.isdigit() and 9 <= len(a) <= 18 and a[0] != "0" for a in accounts)
    assert not any(13 <= len(a) and v.luhn_valid(a) for a in accounts)
    assert not any(len(a) == 12 and v.is_aadhaar(a) for a in accounts)
    assert not any(len(a) == 10 and a[0] in "6789" for a in accounts)
    assert len({len(a) for a in accounts}) >= 8  # a spread of lengths, not one


def test_card_is_luhn_valid_in_every_format():
    cards = draw("card", n=600)
    assert all(v.is_card_number(c) and v.luhn_valid(digits(c)) for c in cards)
    lengths = {len(digits(c)) for c in cards}
    assert lengths == {15, 16}
    amex = [c for c in cards if len(digits(c)) == 15 and " " in c]
    assert amex and all(re.fullmatch(r"\d{4} \d{6} \d{5}", c) for c in amex)


def test_card_check_digit_matches_the_validator():
    f = Faker(3)
    for _ in range(200):
        body = f._digits(15, "123456789")
        assert v.luhn_valid(body + f._luhn_check_digit(body))


def test_cvv_and_expiry():
    assert all(re.fullmatch(r"\d{3}", c) for c in draw("cvv"))
    for e in draw("expiry"):
        m = re.fullmatch(r"(\d{2})/(\d{2}|\d{4})", e)
        assert m and 1 <= int(m.group(1)) <= 12
        year = int(m.group(2))
        assert (2027 <= year <= 2033) or (27 <= year <= 33)


def test_otp_is_six_digits():
    assert all(re.fullmatch(r"[1-9]\d{5}", o) for o in draw("otp"))


def test_dob_is_a_real_date_in_range():
    formats = ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %B %Y", "%d %b %Y", "%Y-%m-%d"]
    for value in draw("dob"):
        parsed = None
        for fmt in formats:
            try:
                parsed = datetime.datetime.strptime(value, fmt).date()
                break
            except ValueError:
                continue
        assert parsed and datetime.date(1950, 1, 1) <= parsed <= datetime.date(2007, 12, 31)


# --- decoys ---


def test_order_ids_are_12_digits_and_some_pass_the_aadhaar_check_on_purpose():
    ids = draw("order_id", n=600)
    assert all(len(digits(i)) == 12 for i in ids)
    lookalikes = [i for i in ids if v.is_aadhaar(i)]
    assert 150 < len(lookalikes) < 450  # about half
    assert any(not v.is_aadhaar(i) for i in ids)
    assert any(" " in i for i in ids) and any(" " not in i for i in ids)


def test_utr_and_uan_are_12_digits():
    utrs = draw("utr", n=400)
    assert all(re.fullmatch(r"\d{12}", u) for u in utrs)
    assert any(v.is_aadhaar(u) for u in utrs) and any(not v.is_aadhaar(u) for u in utrs)
    uans = draw("uan", n=400)
    assert all(re.fullmatch(r"10\d{10}", u) for u in uans)
    assert any(v.verhoeff_valid(u) for u in uans)


def test_invoice_and_pincode_formats():
    assert all(re.search(r"\d", i) and i == i.strip() for i in draw("invoice"))
    assert all(re.fullmatch(r"[1-8]\d{5}", p) for p in draw("pincode"))


# --- names ---


def test_devanagari_names_file_has_provenance_and_about_2000_names():
    data = json.loads(fakes.DEVANAGARI_NAMES_PATH.read_text(encoding="utf-8"))
    assert data["source"] == "ai4bharat/naamapadam" and "cc0" in data["license"].lower()
    assert data["count"] == len(data["names"]) == 2000
    assert len(set(data["names"])) == 2000
    for name in data["names"]:
        assert re.fullmatch(r"[ऀ-ॿ‌‍]+( [ऀ-ॿ‌‍]+){1,2}", name)


def test_romanised_name_lists_are_about_200_and_clean():
    first, last = fakes.ROMAN_FIRST_NAMES, fakes.ROMAN_LAST_NAMES
    assert 190 <= len(first) + len(last) <= 215
    for name in (*first, *last):
        assert re.fullmatch(r"[A-Z][a-z]+", name)
    assert len(set(first)) == len(first) and len(set(last)) == len(last)


def test_train_and_heldout_name_pools_never_share_a_name():
    train, held = name_pools("train"), name_pools("heldout")
    for field in ("first", "last", "devanagari"):
        a, b = set(getattr(train, field)), set(getattr(held, field))
        assert a and b and not (a & b), field
    total = len(train.devanagari) + len(held.devanagari)
    assert total == 2000 and 250 < len(held.devanagari) < 550  # about 20% held back


def test_unknown_partition_is_an_error():
    with pytest.raises(ValueError):
        name_pools("test")


def test_names_come_in_both_scripts():
    f = Faker(1)
    assert all(re.fullmatch(r"[A-Za-z. ]+", f.name_latin()) for _ in range(100))
    assert all(re.search(r"[ऀ-ॿ]", f.name_devanagari()) for _ in range(100))


# --- addresses ---


def test_latin_address_has_a_city_and_a_pincode():
    for a in draw("address_latin", n=100):
        assert re.search(r"\b[1-8]\d{5}\b", a)
        assert any(city in a for city in fakes._CITIES)


def test_devanagari_address_is_devanagari_with_a_pincode():
    cities = [c[0] for c in fakes._CITIES.values()]
    for a in draw("address_devanagari", n=100):
        assert re.search(r"\b[1-8]\d{5}\b", a)
        assert any(city in a for city in cities)
        assert re.search(r"[ऀ-ॿ]", a)


# --- slots and seeds ---


@pytest.mark.parametrize("slot", sorted(SLOTS))
def test_every_slot_generates_clean_text(slot):
    f = Faker(11)
    for _ in range(30):
        value = f.value(slot)
        assert value.text and value.text == value.text.strip()
        assert value.is_decoy == SLOTS[slot][2]


def test_decoy_slots_are_exactly_the_five_decoy_kinds():
    assert {s for s, (_, _, decoy) in SLOTS.items() if decoy} == {
        "ORDER_ID", "UTR", "UAN", "INVOICE", "PINCODE"
    }  # fmt: skip


def test_same_seed_same_values_different_seed_different_values():
    a = [Faker(5).value(s).text for s in sorted(SLOTS)]
    b = [Faker(5).value(s).text for s in sorted(SLOTS)]
    c = [Faker(6).value(s).text for s in sorted(SLOTS)]
    assert a == b and a != c


def test_unknown_slot_is_an_error():
    with pytest.raises(ValueError):
        Faker(1).value("PASSPORT")
