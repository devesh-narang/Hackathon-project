"""Detector adapters for the evaluation: one function per system, one output shape.

Every adapter takes a text and returns ``[{type, text, start, end, score}]`` with offsets in
the original text and our label names (AGENTS.md section 5), or ``None`` when the system is
not available (a model system whose endpoint URL is not set).

| system         | what runs                                                         |
|----------------|-------------------------------------------------------------------|
| regex          | our rules engine (shield, regex mode); "kept" spans are not output |
| presidio       | Presidio + spaCy en_core_web_lg, with the six India recognizers   |
| indic_pii      | indic-pii 0.1.1, PIIDetector(use_ner=True, validate_aadhaar=True) |
| privacy_filter | openai/privacy-filter token classifier on CPU                     |
| base_qwen      | base Qwen3.5-2B alone, via the endpoint in ``BASE_MODEL_URL``      |
| finetuned      | our full system: rules + fine-tuned model (``MODEL_URL``)          |
| finetuned_model_only | fine-tuned model alone (``MODEL_URL``), for before/after     |

The model systems call a deployed endpoint (deploy/modal_app.py) and pass its output through
the same exact-match guard and validators as the API (``shield.model``). Unset URL = stub.

``NA_LABELS`` lists, per system, the labels it has no recognizer for. Those are reported as
N/A, not as misses (for example Presidio has no UPI or Indian bank-account recognizer).

The heavy libraries are imported lazily, so this module imports with none of them installed.
Install them with ``pip install -r requirements-eval.txt``. No text is logged or printed.
"""

from __future__ import annotations

import os
from collections.abc import Callable

from shield import engine

SYSTEMS = ("regex", "presidio", "indic_pii", "privacy_filter", "base_qwen", "finetuned")
# Evaluated on request and stored under results.json "extra_systems", so /api/metrics keeps its
# six systems: the fine-tuned model without the rules, the "after" of base_qwen's "before".
EXTRA_SYSTEMS = ("finetuned_model_only",)
BASE_MODEL_URL_ENV = "BASE_MODEL_URL"
MODEL_TIMEOUT_S = 60.0  # eval only: generous, so a slow reply is measured, not dropped

# Every label in the held-out set.
EVAL_LABELS = (
    "AADHAAR", "PAN", "PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "OTP",
    "NAME", "ADDRESS", "DOB", "CVV", "EXPIRY",
)  # fmt: skip

NA_LABELS: dict[str, frozenset[str]] = {
    # Rules cannot find free-text names, addresses or dates of birth.
    "regex": frozenset({"NAME", "ADDRESS", "DOB"}),
    "presidio": frozenset({"UPI", "ACCOUNT", "OTP", "CVV", "EXPIRY"}),
    "indic_pii": frozenset({"CARD", "OTP", "CVV", "EXPIRY"}),
    "privacy_filter": frozenset({"AADHAAR", "PAN", "UPI", "CARD", "CVV", "EXPIRY"}),
    "base_qwen": frozenset({"CVV", "EXPIRY"}),  # not in the model's label list
    "finetuned": frozenset(),  # the rules cover CVV and EXPIRY
    "finetuned_model_only": frozenset({"CVV", "EXPIRY"}),
}

# Their label -> ours. Labels not listed keep their own name: they still count when they
# mask a decoy or other non-personal text, but never as a hit for one of our labels.
PRESIDIO_MAP = {
    "IN_AADHAAR": "AADHAAR",
    "IN_PAN": "PAN",
    "PHONE_NUMBER": "PHONE",
    "EMAIL_ADDRESS": "EMAIL",
    "CREDIT_CARD": "CARD",
    "PERSON": "NAME",
    "LOCATION": "ADDRESS",  # Presidio has no address recognizer; LOCATION is the closest
    "DATE_TIME": "DOB",
}
PRESIDIO_ENTITIES = [
    *PRESIDIO_MAP,
    "IN_VOTER",
    "IN_PASSPORT",
    "IN_VEHICLE_REGISTRATION",
    "IN_GSTIN",
]
INDIC_MAP = {
    "AADHAAR": "AADHAAR",
    "PAN": "PAN",
    "PHONE": "PHONE",
    "EMAIL": "EMAIL",
    "UPI": "UPI",
    "BANK_ACCOUNT": "ACCOUNT",
    "DOB": "DOB",
    "PERSON": "NAME",
    "LOC": "ADDRESS",  # location entity from its NER, the closest it has to an address
    "GPE": "ADDRESS",
}
# From docs/DEVESH_TASKS.md. private_url has no label of ours.
PRIVACY_FILTER_MAP = {
    "account_number": "ACCOUNT",
    "private_person": "NAME",
    "private_address": "ADDRESS",
    "private_phone": "PHONE",
    "private_email": "EMAIL",
    "private_date": "DOB",
    "secret": "OTP",
}

Detector = Callable[[str], "list[dict] | None"]


class SystemUnavailable(RuntimeError):
    """The system's library or model could not be loaded."""


def _item(text: str, label: str, start: int, end: int, score: float) -> dict:
    return {
        "type": label,
        "text": text[start:end],
        "start": start,
        "end": end,
        "score": round(float(score), 4),
    }


# ---- regex (ours) ----


def make_regex() -> Detector:
    def detect(text: str) -> list[dict]:
        # log_file keeps no vault, so this only finds spans. "ask" is masked in the output
        # (fail safe), so it counts as detected; "kept" (decoys, IFSC) is left in the text.
        spans = engine.redact(text, "regex", "log_file").spans
        return [
            _item(text, s.label, s.start, s.end, s.confidence)
            for s in spans
            if s.action in ("masked", "ask")
        ]

    return detect


# ---- Presidio ----


def make_presidio() -> Detector:
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.predefined_recognizers import (
            InAadhaarRecognizer,
            InGstinRecognizer,
            InPanRecognizer,
            InPassportRecognizer,
            InVehicleRegistrationRecognizer,
            InVoterRecognizer,
        )
    except ImportError as exc:
        raise SystemUnavailable(f"presidio is not installed: {exc}") from exc
    try:
        analyzer = AnalyzerEngine()  # default NLP engine: spaCy en_core_web_lg
    except Exception as exc:  # noqa: BLE001 - usually the spaCy model is missing
        raise SystemUnavailable(f"presidio could not start: {type(exc).__name__}") from exc
    # The India recognizers are off by default.
    for recognizer in (
        InAadhaarRecognizer(),
        InPanRecognizer(),
        InVoterRecognizer(),
        InPassportRecognizer(),
        InVehicleRegistrationRecognizer(),
        InGstinRecognizer(),
    ):
        analyzer.registry.add_recognizer(recognizer)

    def detect(text: str) -> list[dict]:
        # Default settings (no score threshold), restricted to the entity types that matter
        # here, so unrelated US recognizers do not add noise.
        results = analyzer.analyze(text=text, language="en", entities=PRESIDIO_ENTITIES)
        return [
            _item(text, PRESIDIO_MAP.get(r.entity_type, r.entity_type), r.start, r.end, r.score)
            for r in results
        ]

    return detect


# ---- indic-pii ----


def make_indic_pii() -> Detector:
    try:
        from indic_pii import PIIDetector
    except ImportError as exc:
        raise SystemUnavailable(f"indic-pii is not installed: {exc}") from exc
    detector = PIIDetector(use_ner=True, validate_aadhaar=True)

    def detect(text: str) -> list[dict]:
        return [
            _item(text, INDIC_MAP.get(m.pii_type, m.pii_type), m.start, m.end, m.confidence)
            for m in detector.detect(text)
        ]

    return detect


# ---- OpenAI Privacy Filter ----


def decode_bioes(text: str, tokens: list[dict], label_map: dict[str, str]) -> list[dict]:
    """Join per-token BIOES tags (``B-x``, ``I-x``, ``E-x``, ``S-x``, ``O``) into spans.

    The pipeline's own "simple" aggregation does not understand E-/S- tags and splits one
    name into pieces, so spans are rebuilt here from the token offsets. Edges are trimmed of
    whitespace and punctuation-free edges are kept as they are.
    """
    spans: list[dict] = []
    current: dict | None = None

    def close() -> None:
        nonlocal current
        if current is not None:
            start, end = current["start"], current["end"]
            while start < end and text[start].isspace():
                start += 1
            while end > start and text[end - 1].isspace():
                end -= 1
            if end > start:
                label = label_map.get(current["kind"], current["kind"])
                spans.append(_item(text, label, start, end, current["score"]))
        current = None

    for tok in tokens:
        tag = tok.get("entity", "O")
        start, end = tok.get("start"), tok.get("end")
        if start is None or end is None:
            continue
        if tag == "O" or "-" not in tag:
            close()
            continue
        prefix, kind = tag.split("-", 1)
        score = float(tok.get("score", 0.0))
        continues = current is not None and current["kind"] == kind and prefix in ("I", "E")
        if not continues:
            close()
            current = {"kind": kind, "start": start, "end": end, "score": score}
        else:
            current["end"] = end
            current["score"] = min(current["score"], score)
        if prefix in ("E", "S"):
            close()
    close()
    return spans


def make_privacy_filter() -> Detector:
    try:
        from transformers import pipeline
    except ImportError as exc:
        raise SystemUnavailable(f"transformers is not installed: {exc}") from exc
    try:
        classifier = pipeline(
            "token-classification",
            model="openai/privacy-filter",
            device=-1,  # CPU
            aggregation_strategy="none",
        )
    except Exception as exc:  # noqa: BLE001 - download or load failure
        raise SystemUnavailable(f"privacy-filter could not load: {type(exc).__name__}") from exc

    def detect(text: str) -> list[dict]:
        if not text.strip():
            return []
        return decode_bioes(text, classifier(text), PRIVACY_FILTER_MAP)

    return detect


# ---- the model (base and fine-tuned) ----


def make_stub() -> Detector:
    """A model system with no endpoint configured: no output, reported as not run."""
    return lambda text: None


def _model_only(url: str) -> Detector:
    from shield import model

    def detect(text: str) -> list[dict]:
        # Raises ModelUnavailable on a failure, a timeout or output that is not a JSON list;
        # evaluate() counts that row as an error with nothing detected.
        spans = model.extract(text, url=url, timeout=MODEL_TIMEOUT_S)
        return [_item(text, s.label, s.start, s.end, s.confidence) for s in spans]

    return detect


def make_base_qwen() -> Detector:
    url = os.environ.get(BASE_MODEL_URL_ENV, "").strip()
    return _model_only(url) if url else make_stub()


def make_finetuned_model_only() -> Detector:
    url = os.environ.get(model_url_env(), "").strip()
    return _model_only(url) if url else make_stub()


def model_url_env() -> str:
    from shield import model

    return model.MODEL_URL_ENV


# Rows where the full system fell back to rules-only (model slow or unusable), for the report.
FALLBACKS = {"finetuned": 0}


def make_finetuned() -> Detector:
    """The product as users get it: engine.redact in finetuned mode (rules + model, merged).
    It uses MODEL_URL and the API's own 8 s timeout, so fallbacks are counted, not hidden."""
    if not os.environ.get(model_url_env(), "").strip():
        return make_stub()

    def detect(text: str) -> list[dict]:
        result = engine.redact(text, "finetuned", "log_file")
        FALLBACKS["finetuned"] += result.fallback_used
        return [
            _item(text, s.label, s.start, s.end, s.confidence)
            for s in result.spans
            if s.action in ("masked", "ask")
        ]

    return detect


FACTORIES: dict[str, Callable[[], Detector]] = {
    "regex": make_regex,
    "presidio": make_presidio,
    "indic_pii": make_indic_pii,
    "privacy_filter": make_privacy_filter,
    "base_qwen": make_base_qwen,
    "finetuned": make_finetuned,
    "finetuned_model_only": make_finetuned_model_only,
}


def load(name: str) -> Detector:
    """The detector for ``name``. Raises SystemUnavailable if it cannot be set up."""
    if name not in FACTORIES:
        raise ValueError(f"unknown system: {name!r}")
    return FACTORIES[name]()
