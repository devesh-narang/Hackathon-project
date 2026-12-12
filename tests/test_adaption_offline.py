"""Offline tests for the Adaption scripts: no network, no credits, no API key needed."""

import json
import os

import pytest

from ml import adaption_client, adaption_train
from ml.adaption_templates import ALLOWED_SLOTS, check_template
from ml.build_data import SLOTS as FILLABLE_SLOTS
from ml.build_train import contaminated, heldout_skeletons, skeleton

HELDOUT = adaption_train.HELDOUT

# --- template filter ---


@pytest.mark.parametrize(
    "text",
    [
        "Sir mera {AADHAAR} wala KYC fail, order {ORDER_ID} ka refund {UPI} pe bhejo - {NAME}",
        "मेरा नाम {NAME} है, ओटीपी {OTP} किसी को मत बताना",
        '{"level":"warn","user":"{EMAIL}","utr":"{UTR}"}',
        "Rs 25,000 debited from {ACCOUNT} on 11/12",  # an amount and a date are fine
        '{"timestamp":"2023-10-27T10:15:30Z","user":"{NAME}","utr":"{UTR}"}',  # ISO timestamp
        "Txn on 27/10/2023 at 10:15:30 failed for {PHONE}",
        "Shri {NAME#1} aur {NAME#2} ka aadhaar {AADHAAR}",  # numbered slots
    ],
)
def test_clean_templates_pass(text):
    assert check_template(text) == (True, "ok")


@pytest.mark.parametrize(
    "text, reason",
    [
        ("", "empty"),
        ("Thanks for contacting us.", "no slots"),
        ("call me on {MOBILE}", "invalid slot MOBILE"),
        ("Aadhaar 2341 2341 2346 for {NAME}", "real-looking number"),
        ("phone 98765-43210 of {NAME}", "real-looking number"),
        ("pay rahul.s@okaxis for {ORDER_ID}", "real-looking email/UPI"),
    ],
)
def test_bad_templates_are_rejected(text, reason):
    assert check_template(text) == (False, reason)


def test_every_allowed_slot_can_be_filled():
    assert set(ALLOWED_SLOTS) <= set(FILLABLE_SLOTS)


# --- contamination check ---


def test_skeleton_ignores_values_and_case():
    assert skeleton("Mera {AADHAAR} aur {ORDER_ID}!") == "mera aadhaar aur decoy"


def test_test_rows_are_flagged_as_contaminated_and_new_wording_is_not():
    texts, skels = heldout_skeletons(HELDOUT)
    assert len(texts) == len(skels) == 300
    row = json.loads(HELDOUT.read_text(encoding="utf-8").splitlines()[0])
    as_template = row["text"]
    for e in sorted(row["entities"], key=lambda e: -e["start"]):
        as_template = as_template[: e["start"]] + "{" + e["type"] + "}" + as_template[e["end"] :]
    assert as_template in contaminated([as_template], skels)
    fresh = "Loan wale ne {PHONE} pe raat 11 baje call kiya, ref {UTR}. Kya ye legal hai?"
    assert contaminated([fresh], skels) == {}


# --- upload guard ---


def test_upload_guard_refuses_the_test_set_and_its_rows(tmp_path):
    with pytest.raises(SystemExit):
        adaption_train.check_upload_is_safe(HELDOUT, HELDOUT)
    leaked = json.loads(HELDOUT.read_text(encoding="utf-8").splitlines()[0])["text"]
    train = tmp_path / "train.jsonl"
    ok = {"prompt": "List the personal data in this text as JSON:\nhello", "completion": "[]"}
    bad = {**ok, "prompt": "List the personal data in this text as JSON:\n" + leaked}
    train.write_text(json.dumps(ok) + "\n", encoding="utf-8")
    assert adaption_train.check_upload_is_safe(train, HELDOUT) == 1
    train.write_text(json.dumps(ok) + "\n" + json.dumps(bad) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        adaption_train.check_upload_is_safe(train, HELDOUT)


# --- key loading and credit log ---


def test_key_is_read_from_env_file_without_printing(tmp_path, monkeypatch, capsys):
    env = tmp_path / ".env"
    env.write_text("OTHER=x\nADAPTION_API_KEY=test-not-a-real-key\n", encoding="utf-8")
    monkeypatch.setattr(adaption_client, "ENV_FILE", env)
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    adaption_client._load_key_from_env_file()
    assert os.environ["ADAPTION_API_KEY"] == "test-not-a-real-key"
    assert "test-not-a-real-key" not in capsys.readouterr().out


def test_empty_key_is_not_set(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("ADAPTION_API_KEY=\n", encoding="utf-8")
    monkeypatch.setattr(adaption_client, "ENV_FILE", env)
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    adaption_client._load_key_from_env_file()
    assert "ADAPTION_API_KEY" not in os.environ


def test_credit_log_appends_rows(tmp_path, monkeypatch):
    log = tmp_path / "credit_log.md"
    monkeypatch.setattr(adaption_client, "CREDIT_LOG", log)
    adaption_client.log_credits("pilot", "datasets.invent", "estimate", 20, 1250, "200 rows")
    adaption_client.log_credits("pilot", "datasets.invent", "spend", 20, 1250)
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# Adaption credit log"
    assert sum(" | estimate | 20.00 | 1,250.00 | " in x for x in lines) == 1
    assert sum(" | spend | " in x for x in lines) == 1
