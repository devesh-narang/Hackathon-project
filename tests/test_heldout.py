"""Checks on the frozen test set, data/test_heldout.jsonl (and the code that builds it)."""

import json
import re

import pytest

from ml import build_heldout as bh
from ml.build_data import InvalidRow
from ml.fakes import name_pools
from shield import validators as v

PATH = bh.OUT_PATH
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


@pytest.fixture(scope="module")
def rows():
    return [json.loads(line) for line in PATH.read_text(encoding="utf-8").splitlines() if line]


def test_file_has_300_rows_in_the_planned_slices(rows):
    assert len(rows) == 300
    counts = {s: sum(r["slice"] == s for r in rows) for s, _ in bh.PLAN}
    assert counts == {
        "hinglish": 100, "devanagari_mixed": 60, "decoy_heavy": 60, "logs_json": 50,
        "handwritten": 30,
    }  # fmt: skip


def test_row_format_ids_and_uniqueness(rows):
    assert all(list(r) == ["id", "slice", "text", "entities", "decoys"] for r in rows)
    assert len({r["id"] for r in rows}) == 300
    assert len({r["text"] for r in rows}) == 300


def test_every_row_passes_the_full_check(rows):
    bh.check_file(PATH)  # offsets, labels, checksums, ambiguity


def test_offsets_slice_back_to_the_text(rows):
    for r in rows:
        for item in [*r["entities"], *r["decoys"]]:
            assert r["text"][item["start"] : item["end"]] == item["text"]


def test_decoys_are_never_entities_and_never_overlap_them(rows):
    for r in rows:
        listed = {e["text"] for e in r["entities"]}
        for d in r["decoys"]:
            assert d["text"] not in listed
            for e in r["entities"]:
                assert d["end"] <= e["start"] or d["start"] >= e["end"]


def test_all_id_entities_pass_their_checksums(rows):
    checks = {
        "AADHAAR": v.is_aadhaar, "CARD": v.is_card_number, "PAN": v.is_pan,
        "PHONE": v.is_indian_mobile, "UPI": v.is_upi, "EMAIL": v.is_email,
    }  # fmt: skip
    seen = set()
    for r in rows:
        for e in r["entities"]:
            seen.add(e["type"])
            if e["type"] in checks:
                assert checks[e["type"]](e["text"]), (r["id"], e["type"])
    assert {"AADHAAR", "PAN", "PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "CVV", "EXPIRY", "OTP",
            "NAME", "ADDRESS", "DOB"} <= seen  # fmt: skip


def test_decoy_heavy_slice_is_full_of_decoys_including_aadhaar_lookalikes(rows):
    heavy = [r for r in rows if r["slice"] == "decoy_heavy"]
    assert all(r["decoys"] for r in heavy)
    assert sum(len(r["decoys"]) for r in heavy) / len(heavy) >= 2  # two or more per row on average
    lookalikes = [d for r in rows for d in r["decoys"] if v.is_aadhaar(d["text"])]
    assert len(lookalikes) >= 30
    assert any(not r["entities"] for r in heavy)  # some rows have nothing to mask at all


def test_script_of_each_slice(rows):
    hinglish = [r for r in rows if r["slice"] == "hinglish"]
    assert not any(DEVANAGARI.search(r["text"]) for r in hinglish)
    deva = [r for r in rows if r["slice"] == "devanagari_mixed"]
    assert all(DEVANAGARI.search(r["text"]) for r in deva)


def test_handwritten_rows_are_marked_and_complete(rows):
    hand = [r for r in rows if r["slice"] == "handwritten"]
    assert len(hand) == 30 and all(r["entities"] for r in hand)


def test_file_is_reproducible_from_the_templates_and_seed(rows):
    # If this fails after you edited ml/heldout_templates.py, rebuild with
    # `python ml/build_heldout.py --force`. If you did not, the frozen file was changed.
    assert bh.build_rows() == rows


# --- no leakage from training ---


def test_names_in_the_test_set_come_only_from_the_heldout_partition(rows):
    held, train = name_pools("heldout"), name_pools("train")
    held_tokens = {n.casefold() for n in (*held.first, *held.last)}
    train_tokens = {n.casefold() for n in (*train.first, *train.last)}
    for r in rows:
        for e in r["entities"]:
            if e["type"] != "NAME":
                continue
            if DEVANAGARI.search(e["text"]):
                assert e["text"] in held.devanagari and e["text"] not in train.devanagari
            else:
                tokens = {
                    t.strip(".").casefold() for t in e["text"].split() if len(t.strip(".")) > 1
                }
                assert tokens and tokens <= held_tokens and not (tokens & train_tokens), e["text"]


# --- the builder protects the frozen file ---


def test_builder_refuses_to_overwrite_and_check_catches_stale_offsets(tmp_path, monkeypatch):
    out = tmp_path / "heldout.jsonl"
    monkeypatch.setattr("sys.argv", ["build_heldout.py", "--out", str(out)])
    bh.main()
    assert out.read_text(encoding="utf-8") == PATH.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        bh.main()  # second run: file exists, no --force

    lines = out.read_text(encoding="utf-8").splitlines()
    edited = json.loads(lines[0])
    edited["text"] = "X" + edited["text"]  # a hand edit shifts every offset
    lines[0] = json.dumps(edited, ensure_ascii=False)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(InvalidRow):
        bh.check_file(out)
