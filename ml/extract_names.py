"""Extract Devanagari PERSON names from ai4bharat/naamapadam (Hindi, CC0) into
data/names_devanagari.json. Run once; the output file is committed.

    pip install -r requirements-ml.txt
    python ml/extract_names.py

The repo's loading script is no longer supported by `datasets`, so this reads the
auto-converted parquet branch (`refs/convert/parquet`). Network access is needed only here;
everything else reads the saved file. Fixed seed, so a re-run gives the same file.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

DATASET = "ai4bharat/naamapadam"
PARQUET_REVISION = "refs/convert/parquet"
OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "names_devanagari.json"
SEED = 20261211
TARGET = 2000
# The NER labels are noisy; a span seen at least this often is far more likely a real name.
MIN_COUNT = 3
PER_B, PER_I = 1, 2  # ner_tags ids: ['O','B-PER','I-PER','B-ORG','I-ORG','B-LOC','I-LOC']

# Devanagari letters, vowel signs, virama, nukta and ZWJ/ZWNJ inside each token.
_TOKEN = re.compile(r"^[ऀ-ॣॱ-ॿ‌‍]{2,}$")
# Titles and roles that appear inside PER spans but are not part of a name.
_NOT_NAME_TOKENS = {
    "श्री", "श्रीमती", "सुश्री", "डॉ", "डॉ.", "प्रोफेसर", "मंत्री", "प्रधानमंत्री", "मुख्यमंत्री",
    "राष्ट्रपति", "अध्यक्ष", "जी", "साहब", "सर", "मैडम", "पुलिस", "कांग्रेस", "भाजपा",
    "न्यायमूर्ति", "जस्टिस", "जज", "कैप्टन", "कप्तान", "बाबा", "देवी",
}  # fmt: skip


def person_spans(tokens: list[str], tags: list[int]):
    """Yield each PER entity as a list of tokens (B-PER followed by any I-PER)."""
    current: list[str] = []
    for token, tag in zip(tokens, tags, strict=False):
        if tag == PER_B:
            if current:
                yield current
            current = [token]
        elif tag == PER_I and current:
            current.append(token)
        else:
            if current:
                yield current
            current = []
    if current:
        yield current


def usable(span: list[str]) -> bool:
    """2-3 clean Devanagari tokens, none of them a title or role."""
    return 2 <= len(span) <= 3 and all(
        _TOKEN.match(t) and t not in _NOT_NAME_TOKENS and "ंि" not in t  # "ंि" = mistyped text
        for t in span
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    parser.add_argument("--target", type=int, default=TARGET)
    args = parser.parse_args()

    from datasets import load_dataset  # heavy; imported only when this script runs
    from huggingface_hub import HfApi

    sha = HfApi().dataset_info(DATASET).sha
    ds = load_dataset(DATASET, data_dir="hi", revision=PARQUET_REVISION, split="train")

    counts: Counter[str] = Counter()
    for batch in ds.iter(batch_size=10_000):
        for tokens, tags in zip(batch["tokens"], batch["ner_tags"], strict=True):
            for span in person_spans(tokens, tags):
                if usable(span):
                    counts[" ".join(span)] += 1

    unique = sorted(n for n, c in counts.items() if c >= MIN_COUNT)  # sorted: reproducible
    names = sorted(random.Random(SEED).sample(unique, min(args.target, len(unique))))
    payload = {
        "source": DATASET,
        "config": "hi (train split)",
        "source_revision_sha": sha,
        "loaded_from": PARQUET_REVISION,
        "license": "cc0-1.0 (from the dataset card metadata)",
        "selection": "PER spans of 2-3 Devanagari tokens, titles removed, seen at least "
        f"{MIN_COUNT} times, de-duplicated; {len(names)} sampled uniformly from "
        f"{len(unique)} unique spans with seed {SEED}",
        "count": len(names),
        "names": names,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(names)} names (from {len(unique)} unique spans) to {args.out}")


if __name__ == "__main__":
    main()
