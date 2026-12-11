"""Tests for ml/build_data.py: filling templates, labelling, and row validation."""

import ast
import json
import re
from pathlib import Path

import pytest

from ml import build_data as bd
from ml.build_data import (
    PROMPT_PREFIX,
    Decoy,
    Entity,
    InvalidRow,
    Rendered,
    build_rows,
    check_exact_match_safety,
    fill_template,
    render_template,
    validate_row,
)
from ml.fakes import Faker, Value

ML_DIR = Path(bd.__file__).resolve().parent
SPACED_AADHAAR = "2341 2341 2346"  # checksum-valid synthetic Aadhaar


def row(text, items):
    return {
        "prompt": PROMPT_PREFIX + text,
        "completion": json.dumps(items, ensure_ascii=False, separators=(",", ":")),
    }


def completion_items(r):
    return json.loads(r["completion"])


# --- fill_template ---


def test_fill_template_returns_prompt_and_completion():
    r = fill_template("Mera aadhaar {AADHAAR} hai, naam {NAME}", Faker(1))
    assert set(r) == {"prompt", "completion"}
    assert r["prompt"].startswith("List the personal data in this text as JSON:\n")
    items = completion_items(r)
    assert [i["type"] for i in items] == ["AADHAAR", "NAME"]
    assert all(set(i) == {"type", "text"} for i in items)
    for item in items:
        assert item["text"] in r["prompt"]


def test_completion_is_compact_json_with_raw_devanagari():
    r = fill_template("नाम {NAME_DEV}, ओटीपी {OTP}", Faker(2))
    assert ", " not in r["completion"] and ": " not in r["completion"]
    assert re.search(r"[ऀ-ॿ]", r["completion"])  # not \u-escaped
    assert r["completion"].startswith('[{"type":"NAME","text":"')


def test_text_without_personal_data_gives_an_empty_list():
    assert fill_template("Thanks, see you tomorrow.", Faker(1))["completion"] == "[]"


def test_literal_braces_are_left_alone():
    r = fill_template('{"a":1,"upi":"{UPI}","b":{"c":2}}', Faker(1))
    text = r["prompt"][len(PROMPT_PREFIX) :]
    assert text.startswith('{"a":1,"upi":"') and text.endswith('","b":{"c":2}}')
    assert json.loads(text)["upi"] == completion_items(r)[0]["text"]


def test_unknown_slot_is_an_error():
    with pytest.raises(InvalidRow):
        fill_template("hello {PASSPORT}", Faker(1))


def test_indexed_slot_repeats_one_value_and_is_listed_once():
    rendered = render_template("{AADHAAR#1} ... {AADHAAR#1} ... {AADHAAR#2}", Faker(4))
    a, b, c = rendered.entities
    assert a.text == b.text and a.text != c.text
    items = completion_items(row_from(rendered))
    assert len(items) == 2


def row_from(rendered):
    return bd.row_from_rendered(rendered)


def test_unindexed_slots_get_fresh_values():
    rendered = render_template("{PHONE} and {PHONE}", Faker(4))
    assert rendered.entities[0].text != rendered.entities[1].text


def test_offsets_are_exact_even_with_devanagari_and_multichar_values():
    template = "नाम {NAME_DEV} | order {ORDER_ID} | पता {ADDRESS_DEV} | a/c {ACCOUNT}"
    for seed in range(20):
        r = render_template(template, Faker(seed))
        for item in [*r.entities, *r.decoys]:
            assert r.text[item.start : item.end] == item.text


def test_same_seed_gives_same_rows():
    templates = ["{NAME} {AADHAAR} {ORDER_ID}", "{PAN} {UPI} {PINCODE}"]
    assert build_rows(templates, 3, Faker(9)) == build_rows(templates, 3, Faker(9))
    assert build_rows(templates, 3, Faker(9)) != build_rows(templates, 3, Faker(10))


# --- decoys are never labelled ---


DECOY_TEMPLATES = [
    "order {ORDER_ID} shipped, aadhaar {AADHAAR}",
    "UTR {UTR} credited to {ACCOUNT}",
    "PF UAN {UAN} for {NAME}",
    "invoice {INVOICE}, pincode {PINCODE}, phone {PHONE}",
    "ऑर्डर {ORDER_ID}, चालान {INVOICE}",
]


@pytest.mark.parametrize("template", DECOY_TEMPLATES)
def test_decoys_are_never_listed_in_the_completion(template):
    faker = Faker(21)
    for _ in range(150):
        rendered = render_template(template, faker)
        listed = {i["text"] for i in completion_items(row_from(rendered))}
        assert rendered.decoys, "template should contain a decoy"
        for d in rendered.decoys:
            assert d.text not in listed
            # ...and no listed text sits inside a decoy either.
            assert not any(t in d.text for t in listed)


def test_aadhaar_lookalike_decoys_exist_and_still_are_not_listed():
    faker = Faker(33)
    lookalikes = 0
    for _ in range(200):
        r = render_template("order {ORDER_ID}", faker)
        assert completion_items(row_from(r)) == []
        lookalikes += bd.validators.is_aadhaar(r.decoys[0].text)
    assert lookalikes > 50  # checksum-valid on purpose


# --- exact-match safety ---


def test_value_that_also_appears_inside_a_decoy_is_rejected():
    clean = Rendered(
        "id 100000000000 cvv 456",
        [Entity("CVV", "456", 20, 23)],
        [Decoy("100000000000", 3, 15, "UTR")],
    )
    check_exact_match_safety(clean)  # "456" occurs once, as the CVV
    inside = Rendered(
        "id 123456789012 cvv 456",
        [Entity("CVV", "456", 20, 23)],
        [Decoy("123456789012", 3, 15, "UTR")],
    )
    with pytest.raises(InvalidRow):  # "456" is also inside the decoy digits
        check_exact_match_safety(inside)


def test_value_equal_to_a_decoy_is_rejected():
    r = Rendered("a 111 b 111", [Entity("OTP", "111", 2, 5)], [Decoy("111", 8, 11, "UTR")])
    with pytest.raises(InvalidRow):
        check_exact_match_safety(r)


def test_value_that_also_appears_in_plain_text_is_rejected():
    r = Rendered("Rahul wrote: Rahul Sharma", [Entity("NAME", "Rahul Sharma", 13, 25)], [])
    check_exact_match_safety(r)  # "Rahul Sharma" occurs once, as the entity
    r2 = Rendered("Rahul wrote: Rahul", [Entity("NAME", "Rahul", 13, 18)], [])
    with pytest.raises(InvalidRow):
        check_exact_match_safety(r2)


class ClashingFaker:
    """Stand-in that makes every value the same text, so every row is ambiguous."""

    def value(self, slot):
        return Value("555555", "OTP" if slot == "OTP" else "UTR", slot == "UTR")


def test_build_rows_drops_rows_that_fail_validation():
    rows, dropped = build_rows(["{OTP} then {UTR}", "plain text"], copies=3, faker=ClashingFaker())
    assert dropped == 3  # the clashing template, three copies
    assert len(rows) == 3  # the plain one survives
    assert all(r["completion"] == "[]" for r in rows)


def test_build_rows_counts():
    rows, dropped = build_rows(["{NAME} {PHONE}", "{PAN}"], copies=3, faker=Faker(2))
    assert len(rows) == 6 and dropped == 0


# --- validate_row ---


def test_valid_rows_pass():
    validate_row(row(f"aadhaar {SPACED_AADHAAR}", [{"type": "AADHAAR", "text": SPACED_AADHAAR}]))
    validate_row(row("nothing here", []))
    validate_row(row("नाम रमेश कुमार", [{"type": "NAME", "text": "रमेश कुमार"}]))


BAD = [
    ("no prefix", {"prompt": "hello", "completion": "[]"}),
    ("not json", {"prompt": PROMPT_PREFIX + "x", "completion": "[{"}),
    ("not a list", {"prompt": PROMPT_PREFIX + "x", "completion": "{}"}),
    ("extra key", row("a b", [{"type": "NAME", "text": "a", "start": 0}])),
    ("unknown type", row("a b", [{"type": "PASSPORT", "text": "a"}])),
    ("text not in input", row("hello", [{"type": "NAME", "text": "Rahul"}])),
    ("not an exact substring", row("Rahul  Sharma", [{"type": "NAME", "text": "Rahul Sharma"}])),
    ("empty text", row("hello", [{"type": "NAME", "text": ""}])),
    ("untrimmed text", row("hello world", [{"type": "NAME", "text": "hello "}])),
    (
        "bad Aadhaar checksum",
        row("2345 6789 0123", [{"type": "AADHAAR", "text": "2345 6789 0123"}]),
    ),
    (
        "Aadhaar starts with 1",
        row("1341 2341 2346", [{"type": "AADHAAR", "text": "1341 2341 2346"}]),
    ),
    ("bad Luhn", row("4111 1111 1111 1112", [{"type": "CARD", "text": "4111 1111 1111 1112"}])),
    ("bad PAN", row("ABCDE1234F", [{"type": "PAN", "text": "ABCDE1234F"}])),
    ("bad phone", row("5876543210", [{"type": "PHONE", "text": "5876543210"}])),
    ("bad UPI handle", row("x@nobank", [{"type": "UPI", "text": "x@nobank"}])),
    ("bad email", row("a@b", [{"type": "EMAIL", "text": "a@b"}])),
    ("short account", row("12345678", [{"type": "ACCOUNT", "text": "12345678"}])),
    ("bad expiry month", row("13/29", [{"type": "EXPIRY", "text": "13/29"}])),
    ("long OTP", row("1234567", [{"type": "OTP", "text": "1234567"}])),
]


@pytest.mark.parametrize("name, bad_row", BAD, ids=[n for n, _ in BAD])
def test_validate_row_rejects(name, bad_row):
    with pytest.raises(InvalidRow):
        validate_row(bad_row)


def test_every_generated_row_passes_validation():
    faker = Faker(99)
    templates = [
        "{NAME} {AADHAAR} {PAN} {PHONE} {EMAIL} {UPI}",
        "{ACCOUNT} {CARD} {CVV} {EXPIRY} {OTP} {DOB}",
        "{NAME_DEV} {ADDRESS_DEV} {ADDRESS} {FIRST_NAME}",
        "{ORDER_ID} {UTR} {UAN} {INVOICE} {PINCODE} {AADHAAR_PLAIN}",
    ]
    rows, dropped = build_rows(templates, copies=100, faker=faker)
    assert len(rows) + dropped == 400 and len(rows) > 380
    for r in rows:
        validate_row(r)


# --- the training code must not see the frozen test set's templates ---


def test_training_code_never_imports_the_heldout_templates():
    for path in ML_DIR.glob("*.py"):
        if path.name in {"heldout_templates.py", "build_heldout.py"}:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            assert not any("heldout_templates" in n for n in names), path.name
