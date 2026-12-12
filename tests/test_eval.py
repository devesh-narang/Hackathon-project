"""Tests for the metric functions in ml/eval.py and the BIOES decoder in ml/baselines.py.

Only the regex system runs here: Presidio, indic-pii and the privacy filter need
requirements-eval.txt and are not imported. All values are synthetic.
"""

import json

import pytest

from ml import baselines
from ml.eval import (
    coverage,
    evaluate,
    is_leaked,
    mask_with_placeholders,
    masked_by,
    non_pii_changes,
    percentile,
    placeholder_system,
)


def span(start, end, label="X"):
    return {"type": label, "start": start, "end": end}


def test_coverage_first_label_wins():
    assert coverage(5, [span(0, 2, "A"), span(1, 4, "B")]) == ["A", "A", "B", "B", None]


def test_leak_needs_every_letter_or_digit_covered():
    text = "id 2341 2341 2346 ok"
    entity = {"start": 3, "end": 17}
    assert is_leaked(text, entity, coverage(len(text), [])) is True
    assert is_leaked(text, entity, coverage(len(text), [span(3, 17)])) is False
    # The last digit left visible is a leak.
    assert is_leaked(text, entity, coverage(len(text), [span(3, 16)])) is True


def test_separators_do_not_count_for_leaks():
    text = "a 2341-2341 b"
    entity = {"start": 2, "end": 11}
    covered = coverage(len(text), [span(2, 6), span(7, 11)])  # the dash is not covered
    assert is_leaked(text, entity, covered) is False


def test_decoy_masked_by_labels():
    text = "order 483917250263 done"
    decoy = {"start": 6, "end": 18}
    assert masked_by(text, decoy, coverage(len(text), [])) == set()
    assert masked_by(text, decoy, coverage(len(text), [span(6, 18, "AADHAAR")])) == {"AADHAAR"}


def test_non_pii_changes():
    text = "abcdefghij"
    entities = [{"start": 0, "end": 3}]
    covered = coverage(len(text), [span(0, 3, "NAME"), span(5, 7, "PHONE")])
    total, changed = non_pii_changes(text, entities, covered)
    assert total == 7
    assert changed == {"PHONE": 2}


@pytest.mark.parametrize(
    ("values", "p", "expected"),
    [([], 50, None), ([5.0], 95, 5.0), ([1, 2, 3, 4], 50, 2), ([1, 2, 3, 4], 95, 4)],
)
def test_percentile(values, p, expected):
    assert percentile(values, p) == expected


ROWS = [
    {
        "slice": "hinglish",
        "text": "Mera aadhaar 2341 2341 2346 hai, naam Sita Sharma, order 483917250263",
        "entities": [
            {"type": "AADHAAR", "text": "2341 2341 2346", "start": 13, "end": 27},
            {"type": "NAME", "text": "Sita Sharma", "start": 38, "end": 49},
        ],
        "decoys": [{"text": "483917250263", "start": 57, "end": 69}],
    }
]


def test_rows_offsets_are_consistent():
    for row in ROWS:
        for item in row["entities"] + row["decoys"]:
            assert row["text"][item["start"] : item["end"]] == item["text"]


def test_evaluate_regex_with_na_labels():
    detect = baselines.load("regex")
    result = evaluate(ROWS, detect, baselines.NA_LABELS["regex"])
    o = result["overall"]
    assert o["leak_rate"] == 0.0  # NAME is N/A for regex, AADHAAR is caught
    assert o["leak_rate_all_labels"] == 0.5  # the name is still visible
    assert o["over_redaction"] == 0.0  # the order ID is kept
    assert o["errors"] == 0
    assert result["per_label"]["NAME"]["na"] is True
    assert result["per_label"]["NAME"]["leak_rate"] is None
    assert result["per_label"]["AADHAAR"]["leak_rate"] == 0.0
    assert result["per_slice"]["hinglish"]["entities_scored"] == 1


def test_evaluate_counts_over_redaction_and_fidelity():
    def masks_everything_numeric(text):
        return [span(13, 27, "AADHAAR"), span(57, 69, "AADHAAR")]

    result = evaluate(ROWS, masks_everything_numeric)
    o = result["overall"]
    assert o["over_redaction"] == 1.0
    assert o["leak_rate"] == 0.5  # NAME leaked and counted (no N/A here)
    assert o["fidelity"] < 1.0
    assert result["per_label"]["AADHAAR"]["over_redaction"] == 1.0


def test_evaluate_survives_a_crashing_detector():
    def broken(text):
        raise RuntimeError("boom")

    o = evaluate(ROWS, broken)["overall"]
    assert o["errors"] == 1
    assert o["leak_rate"] == 1.0


def test_placeholder_system_is_all_null():
    entry = placeholder_system("not run", frozenset({"CVV"}))
    assert entry["is_placeholder"] is True
    assert entry["overall"]["leak_rate"] is None
    assert entry["per_label"]["CVV"]["na"] is True


def test_mask_with_placeholders_merges_and_numbers():
    text = "Sita and Sita and Ram"
    spans = [
        {"type": "NAME", "start": 0, "end": 4},
        {"type": "NAME", "start": 9, "end": 13},
        {"type": "NAME", "start": 18, "end": 21},
        {"type": "NAME", "start": 1, "end": 3},  # inside the first one
    ]
    masked, merged = mask_with_placeholders(text, spans)
    assert masked == "[NAME_1] and [NAME_1] and [NAME_2]"
    assert len(merged) == 3


def test_decode_bioes():
    text = "naam Ramesh Kumar, phone 9876543210"
    tokens = [
        {"entity": "O", "start": 0, "end": 4, "score": 0.9},
        {"entity": "B-private_person", "start": 4, "end": 11, "score": 0.99},
        {"entity": "E-private_person", "start": 11, "end": 17, "score": 0.98},
        {"entity": "O", "start": 17, "end": 18, "score": 0.9},
        {"entity": "S-private_phone", "start": 24, "end": 35, "score": 0.97},
    ]
    spans = baselines.decode_bioes(text, tokens, baselines.PRIVACY_FILTER_MAP)
    assert [(s["type"], s["text"]) for s in spans] == [
        ("NAME", "Ramesh Kumar"),
        ("PHONE", "9876543210"),
    ]
    assert spans[0]["score"] == 0.98


def test_stub_systems_return_none(monkeypatch):
    monkeypatch.delenv("MODEL_URL", raising=False)
    monkeypatch.delenv("BASE_MODEL_URL", raising=False)
    for name in ("base_qwen", "finetuned", "finetuned_model_only"):
        assert baselines.load(name)("text") is None


def test_model_only_uses_the_guard(monkeypatch):
    """The model's raw answer goes through shield.model's guard: a hallucinated value and an
    Aadhaar that fails Verhoeff are dropped; offsets point into the original text."""
    from shield import model

    text = "naam Sita Sharma, aadhaar 2341 2341 2346, galat 2345 6789 0123"
    raw = [
        {"type": "NAME", "text": "Sita Sharma"},
        {"type": "AADHAAR", "text": "2341 2341 2346"},
        {"type": "AADHAAR", "text": "2345 6789 0123"},  # fails Verhoeff
        {"type": "NAME", "text": "Not In Text"},
    ]
    monkeypatch.setenv("BASE_MODEL_URL", "http://model.test")
    monkeypatch.setattr(model, "call_model", lambda *a, **k: raw)
    found = baselines.load("base_qwen")(text)
    assert [(f["type"], text[f["start"] : f["end"]]) for f in found] == [
        ("NAME", "Sita Sharma"),
        ("AADHAAR", "2341 2341 2346"),
    ]


def test_merge_keeps_other_systems(tmp_path, monkeypatch):
    from ml import eval as ev

    test = tmp_path / "t.jsonl"
    test.write_text(
        json.dumps({"text": "aadhaar 2341 2341 2346", "entities": [], "decoys": []}) + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "r.json"
    out.write_text(
        json.dumps({"systems": {"presidio": {"is_placeholder": False, "keep": True}}}),
        encoding="utf-8",
    )
    ev.main(["--test", str(test), "--out", str(out), "--systems", "regex",
             "--compare-out", "", "--merge"])  # fmt: skip
    systems = json.loads(out.read_text(encoding="utf-8"))["systems"]
    assert systems["presidio"] == {"is_placeholder": False, "keep": True}
    assert systems["regex"]["status"] == "ok"


def test_unknown_system():
    with pytest.raises(ValueError):
        baselines.load("nope")
