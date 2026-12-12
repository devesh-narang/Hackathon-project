---
license: apache-2.0
language:
- en
- hi
tags:
- pii
- pii-detection
- benchmark
- india
- hinglish
- devanagari
- synthetic
pretty_name: Hinglish PII benchmark
size_categories:
- n<1K
task_categories:
- token-classification
---

# Hinglish PII benchmark (DPDP-Shield test set)

300 short texts for measuring how well a tool hides **Indian personal data** in English,
Hinglish and Devanagari, without hiding look-alike numbers that are not personal data.
Every value is synthetic. It is the frozen test set of the DPDP-Shield project
(https://github.com/devesh-narang/Hackathon-project) (live demo: https://hackathon-project-r093.onrender.com): it was fixed before any model was
trained and **was never used for training**. Its wording deliberately covers other domains
(insurance, gas, schools, courier, IRCTC, ITR, PF, hotels, cabs) and other log formats (nginx,
syslog, SQL, YAML, XML, HTTP dumps) than the training templates, and training templates that
were too similar to it were removed.

**Please do not train on this set** if you report results on it.

## Contents

| Slice | Rows | What |
|---|---|---|
| `hinglish` | 100 | Hinglish support tickets, chats and notes |
| `devanagari_mixed` | 60 | Devanagari or mixed-script text |
| `decoy_heavy` | 60 | Many ID-like numbers that are not personal data |
| `logs_json` | 50 | Log lines and JSON payloads |
| `handwritten` | 30 | Longer, realistic tickets written individually (not from a template list), filled with fake values |

698 planted values and 324 decoys in total. Labels: NAME 190, PHONE 114, AADHAAR 72,
ADDRESS 52, PAN 46, ACCOUNT 42, EMAIL 41, UPI 37, DOB 33, OTP 27, CARD 20, EXPIRY 15, CVV 9.

## Format

JSON Lines:

```json
{"id": "hinglish-001", "slice": "hinglish", "text": "...",
 "entities": [{"type": "AADHAAR", "text": "2341 2341 2346", "start": 13, "end": 27}],
 "decoys":   [{"text": "483917250263", "start": 57, "end": 69}]}
```

Offsets count Python string characters. `entities` must be hidden; `decoys` (order IDs, UTRs,
PF UANs, invoice numbers, pincodes) must be left visible.

## Metrics used by DPDP-Shield

- **Left visible (leak rate):** share of planted values with any letter or digit not covered
  by a detected span (any label).
- **Decoys hidden (over-redaction):** share of decoys with any letter or digit covered.
- **Text intact (fidelity):** share of characters outside planted values left unchanged.

The scorer is `ml/eval.py` in the project repo.

## Results (from `data/results.json` in the project, CPU unless noted)

| System | Left visible | Decoys hidden | Text intact |
|---|---|---|---|
| DPDP-Shield rules + v1 model (L4 GPU) | 2.4% | 9.6% | 98.5% |
| OpenAI privacy filter | 12.0% | 88.3% | 80.9% |
| Presidio + India recognizers | 33.8% | 54.9% | 80.2% |
| indic-pii 0.1.1 | 38.7% | 48.1% | 78.6% |
| DPDP-Shield rules only | 42.5% | 8.0% | 98.7% |

"Left visible" here counts every planted value, including labels a system has no recognizer
for (rules alone cannot find names or addresses, Presidio has no UPI recognizer, and so on).

## Synthetic data notice

Aadhaar numbers pass Verhoeff and cards pass Luhn, but all are fake. Phones, emails and UPI IDs
are random combinations and can, by chance, match a real person's value: do not contact or use
them. Devanagari names are taken from the CC0
[ai4bharat/naamapadam](https://huggingface.co/datasets/ai4bharat/naamapadam) and include
names of public figures, used as vocabulary only. Names in this set never appear in the
DPDP-Shield training set (names are split into train and test pools by hash).
