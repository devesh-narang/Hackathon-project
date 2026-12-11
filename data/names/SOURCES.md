# Name sources and licenses

Names are used only to build **synthetic** training and test text. No name here is linked to
any other personal data. The name files themselves have not moved: this page documents them
in one place.

## 1. Devanagari names: `data/names_devanagari.json`

| | |
|---|---|
| Source | [`ai4bharat/naamapadam`](https://huggingface.co/datasets/ai4bharat/naamapadam), Hindi `train` split |
| License | **CC0 1.0** (read from the dataset card's metadata, `license: cc0-1.0`) |
| Source revision | `9d4f21ac57d11ed4f9ea64854fdc9f5618e61acc` (loaded from `refs/convert/parquet`) |
| Count | 2,000 names |
| Script | `ml/extract_names.py` (fixed seed `20261211`, so a re-run gives the same file) |
| Extra dependency | `requirements-ml.txt` (`datasets`, `huggingface_hub`); not needed at runtime |

**Selection:** PERSON spans of 2–3 Devanagari tokens, titles and honorifics removed, seen at
least 3 times, de-duplicated. 2,000 were sampled uniformly from 18,229 unique spans.

**Known limits** (so nobody over-claims):
- The source is labelled by an NER model over news text, so some entries are **not people**
  (schemes, places, films) and some are foreign names.
- Many entries are the names of **real public figures**. Permission to use them comes from the
  CC0 license. They are used as vocabulary only. Do not describe this file as "containing no
  real names".

## 2. Romanised names: `ROMAN_FIRST_NAMES`, `ROMAN_LAST_NAMES` in `ml/fakes.py`

- Written by hand for this project: about 125 common first names and about 90 common surnames.
- Common given names and surnames only. Nothing was copied from an external dataset, so there
  is no third-party license.

## 3. Train / test split (no leakage)

`ml/fakes.py` assigns every name to a pool by `SHA-256(name) mod 5`. A remainder of 0 puts the
name in the **heldout** pool (about 20%). Everything else goes to **train**. The pools never
share a name, and the frozen test set `data/test_heldout.jsonl` draws names only from the
heldout pool. `tests/test_fakes.py` and `tests/test_heldout.py` enforce both rules.

Changing the split, the seed, or the name list changes which names land in the test set, so it
would force a rebuild of the frozen file. Don't do that without agreeing it with the team.
