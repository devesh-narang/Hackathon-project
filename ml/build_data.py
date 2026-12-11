"""Fill templates with synthetic values and turn them into labelled training rows.

A template is text with slots, e.g.

    Sir mera {AADHAAR} wala KYC fail, order {ORDER_ID} ka refund {UPI} pe bhejo - {NAME}

``fill_template`` replaces each slot with a generated value (``ml/fakes.py``) and returns

    {"prompt":     "List the personal data in this text as JSON:\\n<text>",
     "completion": '[{"type":"AADHAAR","text":"2341 2341 2346"}, ...]'}

The completion lists real personal data only. Decoys (order IDs, UTRs, UANs, invoice numbers,
pincodes) are never listed. No character offsets: the code that uses the model output finds
each ``text`` in the input itself (the "exact-match guard").

Slot syntax
-----------
``{SLOT}``      a fresh value every time the slot appears.
``{SLOT#2}``    the same value everywhere ``#2`` appears in this template.
Braces that are not a slot name (JSON, for example) are left alone. An unknown ALL-CAPS slot
name is an error, so a typo cannot silently end up in the data.

Never import ml/heldout_templates.py here: those templates belong to the frozen test set.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from ml.fakes import SLOTS, Faker
from shield import validators

PROMPT_PREFIX = "List the personal data in this text as JSON:\n"

# Labels the model may output. CVV and EXPIRY go beyond the list in AGENTS.md section 5.
LABELS = frozenset(
    {"AADHAAR", "PAN", "PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "CVV", "EXPIRY", "OTP",
     "NAME", "ADDRESS", "DOB"}
)  # fmt: skip

_SLOT = re.compile(r"\{([A-Z][A-Z_]*)(?:#(\d+))?\}")


class InvalidRow(ValueError):
    """A generated row broke a rule and must be dropped."""


@dataclass(frozen=True)
class Entity:
    type: str
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class Decoy:
    text: str
    start: int
    end: int
    kind: str  # ORDER_ID, UTR, UAN, INVOICE or PINCODE


@dataclass(frozen=True)
class Rendered:
    """A filled template with exact character offsets for every value."""

    text: str
    entities: list[Entity]
    decoys: list[Decoy]


def render_template(template: str, faker: Faker) -> Rendered:
    """Fill every slot, recording where each value landed. Raises InvalidRow if the result
    would be ambiguous (see ``check_exact_match_safety``)."""
    parts: list[str] = []
    entities: list[Entity] = []
    decoys: list[Decoy] = []
    shared: dict[tuple[str, str], str] = {}  # ({SLOT#n}) -> value, so #n repeats the value
    pos = 0  # position in the template
    length = 0  # length of the output so far

    for m in _SLOT.finditer(template):
        slot, index = m.group(1), m.group(2)
        if slot not in SLOTS:
            raise InvalidRow(f"unknown slot {{{slot}}}")
        literal = template[pos : m.start()]
        parts.append(literal)
        length += len(literal)

        key = (slot, index) if index else None
        if key and key in shared:
            value = shared[key]
            type_, is_decoy = SLOTS[slot][1], SLOTS[slot][2]
        else:
            generated = faker.value(slot)
            value, type_, is_decoy = generated.text, generated.type, generated.is_decoy
            if key:
                shared[key] = value
        parts.append(value)
        if is_decoy:
            decoys.append(Decoy(value, length, length + len(value), type_))
        else:
            entities.append(Entity(type_, value, length, length + len(value)))
        length += len(value)
        pos = m.end()
    parts.append(template[pos:])

    rendered = Rendered("".join(parts), entities, decoys)
    check_exact_match_safety(rendered)
    return rendered


def _occurrences(text: str, needle: str) -> list[tuple[int, int]]:
    out, start = [], text.find(needle)
    while start != -1:
        out.append((start, start + len(needle)))
        start = text.find(needle, start + 1)
    return out


def check_exact_match_safety(r: Rendered) -> None:
    """Every place a listed text occurs must be a real entity of that type.

    The consumer finds each listed ``text`` by string search, so a value that also appears
    inside a decoy, inside a longer value, or in plain prose would be masked in the wrong
    place. Such rows are dropped (or redrawn), never kept.
    """
    spans = {(e.type, e.text, e.start, e.end) for e in r.entities}
    for e in r.entities:
        for start, end in _occurrences(r.text, e.text):
            if (e.type, e.text, start, end) not in spans:
                raise InvalidRow(f"{e.type} text also occurs where it is not that entity")
    listed = {e.text for e in r.entities}
    for d in r.decoys:
        if d.text in listed:
            raise InvalidRow("a decoy has the same text as a listed entity")


# --- Rows -----------------------------------------------------------------------------------


def completion_for(entities: list[Entity]) -> str:
    """Compact JSON list of unique (type, text) pairs in order of first appearance."""
    seen: set[tuple[str, str]] = set()
    items = []
    for e in sorted(entities, key=lambda e: e.start):
        if (e.type, e.text) not in seen:
            seen.add((e.type, e.text))
            items.append({"type": e.type, "text": e.text})
    return json.dumps(items, ensure_ascii=False, separators=(",", ":"))


_DIGITS = re.compile(r"[0-9]+")


def _digits(text: str) -> str:
    return "".join(_DIGITS.findall(text))


# type -> (check, what it checks). Types without a checksum only get a sanity check.
_CHECKS = {
    "AADHAAR": (validators.is_aadhaar, "Aadhaar checksum"),
    "CARD": (validators.is_card_number, "Luhn checksum"),
    "PAN": (validators.is_pan, "PAN pattern"),
    "PHONE": (validators.is_indian_mobile, "mobile pattern"),
    "UPI": (validators.is_upi, "UPI pattern and handle"),
    "EMAIL": (validators.is_email, "email pattern"),
    "CVV": (lambda t: re.fullmatch(r"[0-9]{3,4}", t) is not None, "3-4 digits"),
    "OTP": (lambda t: re.fullmatch(r"[0-9]{4,6}", t) is not None, "4-6 digits"),
    "ACCOUNT": (lambda t: 9 <= len(_digits(t)) <= 18, "9-18 digits"),
    "EXPIRY": (
        lambda t: re.fullmatch(r"(0[1-9]|1[0-2])/([0-9]{2}|[0-9]{4})", t) is not None,
        "MM/YY",
    ),
}


def validate_row(row: dict) -> None:
    """Raise ``InvalidRow`` unless the row follows every rule:

    - the prompt starts with the fixed instruction;
    - the completion is a JSON list of ``{"type","text"}`` with a known label;
    - each ``text`` appears exactly in the input text;
    - each ID passes its checksum or pattern.
    """
    prompt, completion = row.get("prompt"), row.get("completion")
    if not isinstance(prompt, str) or not prompt.startswith(PROMPT_PREFIX):
        raise InvalidRow("prompt must start with the instruction line")
    text = prompt[len(PROMPT_PREFIX) :]
    try:
        items = json.loads(completion)
    except (TypeError, ValueError):
        raise InvalidRow("completion is not valid JSON") from None
    if not isinstance(items, list):
        raise InvalidRow("completion must be a JSON list")

    for item in items:
        if not isinstance(item, dict) or set(item) != {"type", "text"}:
            raise InvalidRow("each item must be exactly {type, text}")
        type_, item_text = item["type"], item["text"]
        if type_ not in LABELS:
            raise InvalidRow(f"unknown type {type_!r}")
        if not isinstance(item_text, str) or not item_text or item_text != item_text.strip():
            raise InvalidRow("item text must be a non-empty, trimmed string")
        if item_text not in text:
            raise InvalidRow(f"{type_} text does not appear exactly in the input")
        check = _CHECKS.get(type_)
        if check and not check[0](item_text):
            raise InvalidRow(f"{type_} fails its {check[1]}")


def row_from_rendered(r: Rendered) -> dict:
    return {"prompt": PROMPT_PREFIX + r.text, "completion": completion_for(r.entities)}


_default_faker: Faker | None = None


def fill_template(template: str, faker: Faker | None = None) -> dict:
    """Template with slots -> ``{"prompt", "completion"}``. Raises ``InvalidRow`` if the
    filled row breaks a rule. Pass your own seeded ``Faker`` for reproducible output."""
    global _default_faker
    if faker is None:
        _default_faker = _default_faker or Faker(seed=0)
        faker = _default_faker
    row = row_from_rendered(render_template(template, faker))
    validate_row(row)
    return row


def build_rows(
    templates: list[str], copies: int = 3, faker: Faker | None = None
) -> tuple[list[dict], int]:
    """Fill each template ``copies`` times. Returns (valid rows, number of rows dropped)."""
    faker = faker or Faker(seed=0)
    rows: list[dict] = []
    dropped = 0
    for template in templates:
        for _ in range(copies):
            try:
                rows.append(fill_template(template, faker))
            except InvalidRow:
                dropped += 1
    return rows, dropped
