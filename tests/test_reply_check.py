"""The reply check: what the AI's reply did with the placeholders, without ever showing a value.

All values are made up: the Aadhaar passes Verhoeff, the PAN follows the PAN pattern.
"""

import json

import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield import engine
from shield.vault import VaultStore

AADHAAR = "2341 2341 2346"
PAN = "ABCPE1234F"
PHONE = "9876543210"
OTHER_PHONE = "9123456780"
SOURCE = f"Aadhaar {AADHAAR}, PAN {PAN}, phone {PHONE}"


@pytest.fixture
def vault():
    store = VaultStore()
    result = engine.redact(SOURCE, "regex", "ai_prompt", store=store)
    assert result.masked_text == "Aadhaar [AADHAAR_1], PAN [PAN_1], phone [PHONE_1]"
    return store, result.vault_id


def check(vault, reply):
    store, vault_id = vault
    return engine.restore(reply, vault_id, store=store)


def test_reply_that_uses_everything_is_clean(vault):
    res = check(vault, "Noted [AADHAAR_1], [PAN_1] and [PHONE_1].")
    rc = res.reply_check
    assert res.replaced == 3
    assert (rc.placeholders_total, rc.placeholders_used) == (3, 3)
    assert rc.unused == () and rc.unknown == () and rc.new_values == ()


def test_unused_placeholders_are_listed(vault):
    rc = check(vault, "Noted [AADHAAR_1] only.").reply_check
    assert rc.placeholders_used == 1 and rc.unused == ("[PAN_1]", "[PHONE_1]")


def test_a_made_up_placeholder_is_reported_and_left_alone(vault):
    res = check(vault, "Noted [AADHAAR_1] and [AADHAAR_9].")
    assert res.reply_check.unknown == ("[AADHAAR_9]",)
    assert "[AADHAAR_9]" in res.restored_text  # nothing to put back for it


def test_ordinary_words_that_look_like_a_placeholder_are_not_unknown(vault):
    rc = check(vault, "Pick option_2 or step_3, then [PAN_1].").reply_check
    assert rc.unknown == ()


def test_loose_spelling_still_counts_as_used(vault):
    rc = check(vault, "Noted [aadhaar_1] and PAN_1.").reply_check
    assert rc.placeholders_used == 2 and rc.unknown == ()


def test_new_personal_data_in_the_reply_is_reported_by_label_and_position(vault):
    reply = f"Call us on {OTHER_PHONE} about [AADHAAR_1]."
    rc = check(vault, reply).reply_check
    assert [v["label"] for v in rc.new_values] == ["PHONE"]
    v = rc.new_values[0]
    assert (
        reply[v["start"] : v["end"]] == OTHER_PHONE
    )  # the position is right, the value is not shown


def test_values_the_rules_decided_to_keep_are_not_reported(vault):
    # An order id next to "order" is a decoy, so it is not new personal data.
    rc = check(vault, "Your order 234123412346 has shipped, [PAN_1].").reply_check
    assert rc.new_values == ()


def test_the_check_never_contains_a_real_value(vault):
    reply = f"Noted [AADHAAR_1]. Call {OTHER_PHONE}. Also [PAN_9]."
    payload = json.dumps(check(vault, reply).reply_check.to_dict())
    for value in (AADHAAR, "2341", PAN, PHONE, OTHER_PHONE):
        assert value not in payload


def test_an_empty_vault_reply_has_nothing_to_report():
    store = VaultStore()
    result = engine.redact("nothing personal here", "regex", "ai_prompt", store=store)
    rc = engine.restore("all good", result.vault_id, store=store).reply_check
    assert (rc.placeholders_total, rc.placeholders_used) == (0, 0)
    assert rc.unused == () and rc.unknown == () and rc.new_values == ()


def test_api_restore_returns_the_check_and_the_old_fields():
    client = TestClient(app)
    red = client.post(
        "/api/redact", json={"text": SOURCE, "mode": "regex", "preset": "ai_prompt"}
    ).json()
    body = client.post(
        "/api/restore",
        json={"text": f"Noted [AADHAAR_1]. Call {OTHER_PHONE}.", "vault_id": red["vault_id"]},
    ).json()
    assert body["restored_text"] == f"Noted {AADHAAR}. Call {OTHER_PHONE}."
    assert body["replaced"] == 1
    rc = body["reply_check"]
    assert rc["placeholders_total"] == 3 and rc["placeholders_used"] == 1
    assert rc["unused"] == ["[PAN_1]", "[PHONE_1]"]
    assert [v["label"] for v in rc["new_values"]] == ["PHONE"]
    assert PAN not in json.dumps(rc) and PHONE not in json.dumps(rc)
