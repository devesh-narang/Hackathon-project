"""Shared assertions that check responses against shared/contract.md."""

import json
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent.parent / "shared" / "examples"

SPAN_KEYS = {"start", "end", "label", "source", "confidence", "action"}
# AGENTS.md section 5 labels, plus CVV and EXPIRY (card details found by the rules engine).
LABELS = {
    "AADHAAR", "PAN", "PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "OTP", "NAME", "ADDRESS",
    "DOB", "PASSPORT", "VOTER_ID", "DL", "VEHICLE", "GSTIN", "IFSC", "CVV", "EXPIRY",
}  # fmt: skip


def example(name):
    """Load one of shared/examples/*.json."""
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def check_spans(spans, text_len=None):
    """Each span has the contract's fields and values; offsets are in range and don't overlap."""
    last_end = 0
    for s in sorted(spans, key=lambda s: s["start"]):
        assert set(s) == SPAN_KEYS
        assert s["label"] in LABELS
        assert s["source"] in {"rule", "model"}
        assert s["action"] in {"masked", "kept", "ask"}
        assert isinstance(s["confidence"], float) and 0 <= s["confidence"] <= 1
        assert 0 <= s["start"] < s["end"]
        assert s["start"] >= last_end, "spans overlap"
        if text_len is not None:
            assert s["end"] <= text_len
        last_end = s["end"]


def check_redact_response(body, source_text):
    """Shape of a /api/redact response for ``source_text``, plus: masked and ask spans
    are gone from the output, kept spans are still in it."""
    assert set(body) == {"masked_text", "spans", "vault_id", "latency_ms", "fallback_used"}
    assert isinstance(body["masked_text"], str)
    assert body["vault_id"] is None or isinstance(body["vault_id"], str)
    assert isinstance(body["latency_ms"], (int, float))
    assert isinstance(body["fallback_used"], bool)
    check_spans(body["spans"], len(source_text))
    for s in body["spans"]:
        value = source_text[s["start"] : s["end"]]
        assert (value in body["masked_text"]) == (s["action"] == "kept")
