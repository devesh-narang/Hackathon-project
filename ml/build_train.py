"""Turn the Invent templates into labelled training rows, and check them against the test set.

    python -m ml.build_train            # ml/templates.jsonl -> ml/train.jsonl, prints a report

1. Drop templates with no slots, an unknown slot name, or a real-looking value written out.
2. Fill each clean template COPIES times with synthetic values from the TRAIN name pool
   (``ml/build_data.py``). Rows that fail validation are dropped and counted.
3. Contamination check against data/test_heldout.jsonl, which is only READ here, never trained on:
   - exact: a training text identical to a test text;
   - near: a template whose skeleton (values replaced by slot names) shares a run of 8 words with a
     test row's skeleton, or is at least 80% similar to it.
   Training rows from contaminated templates are removed before writing.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

from ml.adaption_templates import check_template
from ml.build_data import build_rows
from ml.fakes import Faker

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "ml" / "templates.jsonl"
TRAIN_OUT = ROOT / "ml" / "train.jsonl"
HELDOUT = ROOT / "data" / "test_heldout.jsonl"
TRAIN_SEED = 20261212  # differs from the held-out seed
COPIES = 3
MIN_ROWS = 1000  # AutoScientist's minimum
NGRAM = 8
SIMILAR = 0.8


def load_templates(path: Path) -> list[str]:
    return [
        json.loads(line)["template"]
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


_DECOY_SLOTS = {"ORDER_ID", "UTR", "UAN", "INVOICE", "PINCODE"}


def _slot_word(name: str) -> str:
    # The test skeletons use entity types and one DECOY word, so map slots the same way.
    return "DECOY" if name in _DECOY_SLOTS else name.split("_")[0]


def skeleton(text: str) -> str:
    """Lower-cased words with every slot reduced to its type, for comparing wording only."""
    text = re.sub(r"\{([A-Z_]+)(?:#\d+)?\}", lambda m: f" {_slot_word(m.group(1))} ", text)
    return " ".join(re.findall(r"[^\W_]+|[A-Z]+", text.lower()))


def heldout_skeletons(path: Path) -> tuple[set[str], list[str]]:
    """(exact test texts, test skeletons with every labelled value swapped for its type)."""
    texts, skels = set(), []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        text = row["text"]
        texts.add(text)
        spans = [(e["start"], e["end"], e["type"]) for e in row["entities"]]
        spans += [(d["start"], d["end"], "DECOY") for d in row["decoys"]]
        for start, end, kind in sorted(spans, reverse=True):
            text = text[:start] + "{" + kind + "}" + text[end:]
        skels.append(skeleton(text))
    return texts, skels


def _ngrams(words: list[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def contaminated(templates: list[str], test_skels: list[str]) -> dict[str, str]:
    """template -> reason, for templates too close to any test row."""
    test_grams = set()
    for s in test_skels:
        test_grams |= _ngrams(s.split(), NGRAM)
    out = {}
    for t in templates:
        sk = skeleton(t)
        if _ngrams(sk.split(), NGRAM) & test_grams:
            out[t] = f"shares {NGRAM} words in a row with a test row"
            continue
        for ts in test_skels:
            m = difflib.SequenceMatcher(None, sk, ts, autojunk=False)
            if m.quick_ratio() >= SIMILAR and m.ratio() >= SIMILAR:
                out[t] = f"{m.ratio():.0%} similar to a test row"
                break
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--templates", type=Path, default=TEMPLATES)
    p.add_argument("--out", type=Path, default=TRAIN_OUT)
    p.add_argument("--copies", type=int, default=COPIES)
    a = p.parse_args()
    # The report prints Devanagari templates; a Windows console defaults to cp1252 and would crash.
    sys.stdout.reconfigure(encoding="utf-8")

    raw = load_templates(a.templates)
    clean = [t for t in dict.fromkeys(raw) if check_template(t)[0]]
    test_texts, test_skels = heldout_skeletons(HELDOUT)
    close = contaminated(clean, test_skels)
    usable = [t for t in clean if t not in close]

    rows, dropped = build_rows(usable, copies=a.copies, faker=Faker(TRAIN_SEED, partition="train"))
    exact = [r for r in rows if r["prompt"].split("\n", 1)[1] in test_texts]
    rows = [r for r in rows if r not in exact]

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    empty = sum(r["completion"] == "[]" for r in rows)
    print(f"templates: {len(raw)} read, {len(clean)} clean, {len(close)} too close to the test set")
    for t, why in list(close.items())[:5]:
        print(f"  near-duplicate ({why}): {t[:90]}")
    print(
        f"rows: {len(rows)} written to {a.out}, {dropped} dropped by validation, {len(exact)} exact"
    )
    print(f"  rows with nothing to mask: {empty}")
    if len(rows) < MIN_ROWS:
        raise SystemExit(f"only {len(rows)} rows: AutoScientist needs at least {MIN_ROWS}")


if __name__ == "__main__":
    main()
