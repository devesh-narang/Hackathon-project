"""A small, separate check for booking / trip / PNR-style decoys (PROBLEMS.md item 10).

Why a separate set: the frozen test set (data/test_heldout.jsonl) is where the problem was seen,
so changing the rules and measuring on it again would be tuning on the test set. This script
writes its own texts with wording that is not in the test set's templates, fills them with fake
values (ml/fakes.py, a new seed), and measures the rules alone:

* decoys hidden: 12-digit booking, trip, PNR, claim, policy, shipment IDs that pass the Aadhaar
  checksum (the hardest kind) and should stay visible;
* Aadhaar left visible: real-looking Aadhaar numbers in the same texts, which must stay hidden.

    python -m ml.decoy_check            # prints both rates; nothing is written to disk

Values are synthetic. Nothing here prints any text.
"""

from __future__ import annotations

import random

from ml.fakes import Faker
from shield import rules, validators

SEED = 20261212
ROWS = 400

# Each template has one {ID} decoy, and some also an {AADHAAR} that must be hidden.
TEMPLATES = [
    "Booking ID {ID} confirm nahi hua, please check karo",
    "mera booking number {ID} hai, refund kab aayega?",
    "Trip {ID} cancel ho gayi par paisa nahi mila",
    "driver ne trip id {ID} pe extra charge kiya",
    "PNR {ID} ka status waiting dikha raha hai",
    "train PNR no {ID}, coach B2, seat 34",
    "claim number {ID} pe update chahiye, documents bhej diye",
    "policy no. {ID} renew karni hai is mahine",
    "shipment {ID} abhi tak dispatch nahi hua",
    "consignment no {ID} Pune hub pe atka hai",
    "reservation {ID} ke liye ID proof aadhaar {AADHAAR} diya tha",
    "booking {ID} ke saath KYC ke liye aadhaar {AADHAAR} lagaya",
    "Aadhaar {AADHAAR} verify ho gaya, ab trip {ID} start karo",
    "PNR {ID}; passenger ka aadhaar {AADHAAR}",
    "claim {ID} mein naam galat hai, aadhaar number {AADHAAR} sahi hai",
    '{"booking_id": "{ID}", "status": "failed"}',
    "ride_id={ID} fare=342 city=BLR",
    "policyNo: {ID} | premium due 15 Jan",
]


# The same measurement for Devanagari wording and log / JSON field names (added 16 Dec). Written
# from the kinds of messages Hindi-speaking customers send, not from the test set's templates.
TEMPLATES_DEVANAGARI = [
    "ऑर्डर नंबर {ID} अभी तक नहीं आया",
    "मेरा लेन-देन {ID} फेल हो गया, पैसा कट गया",
    "ट्रांजैक्शन आईडी {ID} का रिफंड कब मिलेगा?",
    "बुकिंग {ID} कैंसिल हो गई",
    "रेफरेंस नंबर {ID} पर अपडेट चाहिए",
    "पॉलिसी नंबर {ID} रिन्यू करनी है",
    "शिपमेंट {ID} अभी तक डिस्पैच नहीं हुआ",
    "रसीद नंबर {ID} खो गई है",
    "ऑर्डर {ID} के लिए आधार नंबर {AADHAAR} दिया था",
    "आधार {AADHAAR} से बुकिंग {ID} कन्फर्म करें",
    "आधार {AADHAAR} verify हुआ, ट्रांजैक्शन {ID} शुरू करो",
    "request_id={ID} latency=120ms status=502",
    '{"trace_id": "{ID}", "level": "error"}',
    "session_id: {ID} | user logged out",
    "receipt_no {ID}, amount paid",
]


def _aadhaar_like_decoy(fake: Faker) -> str:
    # The hardest decoy: 12 digits that pass Verhoeff, exactly like an Aadhaar number.
    while True:
        digits = fake.aadhaar_digits()
        if validators.is_aadhaar(digits):
            return digits


def build(seed: int = SEED, n: int = ROWS, templates: list[str] | None = None) -> list[dict]:
    rng = random.Random(seed)
    fake = Faker(rng, partition="heldout")
    rows = []
    for _ in range(n):
        template = rng.choice(TEMPLATES if templates is None else templates)
        decoy = _aadhaar_like_decoy(fake)
        aadhaar = fake.aadhaar()
        text = template.replace("{ID}", decoy).replace("{AADHAAR}", aadhaar)
        rows.append(
            {
                "text": text,
                "decoy": (text.index(decoy), text.index(decoy) + len(decoy)),
                "aadhaar": (
                    (text.index(aadhaar), text.index(aadhaar) + len(aadhaar))
                    if "{AADHAAR}" in template
                    else None
                ),
            }
        )
    return rows


def measure(rows: list[dict]) -> dict:
    decoys_hidden = aadhaar_total = aadhaar_visible = 0
    for row in rows:
        hidden = [s for s in rules.find_spans(row["text"]) if s.action != "kept"]

        def covered(span, hidden=hidden):
            a, b = span
            return any(s.start < b and a < s.end for s in hidden)

        decoys_hidden += covered(row["decoy"])
        if row["aadhaar"]:
            aadhaar_total += 1
            aadhaar_visible += not covered(row["aadhaar"])
    return {
        "rows": len(rows),
        "decoys_hidden": round(decoys_hidden / len(rows), 4),
        "aadhaar_rows": aadhaar_total,
        "aadhaar_left_visible": round(aadhaar_visible / max(1, aadhaar_total), 4),
    }


if __name__ == "__main__":
    print("latin     ", measure(build()))
    print("devanagari", measure(build(templates=TEMPLATES_DEVANAGARI)))
