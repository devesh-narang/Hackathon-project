---
license: apache-2.0
language:
- en
- hi
tags:
- pii
- pii-detection
- india
- hinglish
- devanagari
- synthetic
- privacy
pretty_name: DPDP-Shield Hinglish PII training set
size_categories:
- 10K<n<100K
task_categories:
- token-classification
- text-generation
---

# DPDP-Shield: Hinglish / Devanagari PII training set

12,979 synthetic rows for teaching a small language model to **list the Indian personal data
in a text**: Aadhaar, PAN, UPI IDs, phones, emails, bank accounts, cards, OTPs, names,
addresses and dates of birth, in English, Hinglish and Devanagari. It also contains *decoys*
(order IDs, UTRs, PF UANs, invoice numbers) that look like IDs but are not personal data and
must **not** be listed.

It was used to fine-tune the DPDP-Shield v1 adapter (Qwen3.5-2B + LoRA). Project code:
https://github.com/devesh-narang/Hackathon-project (live demo: https://hackathon-project-r093.onrender.com)

## Everything here is synthetic

- **No real records.** Every row is a template with blanks, filled with fake values by
  `ml/fakes.py`.
- **IDs pass their checksums but belong to no one by design:** Aadhaar numbers are
  Verhoeff-valid fakes, cards are Luhn-valid fakes, PANs use a valid holder-type letter.
- **Caveat:** phone numbers, emails and UPI IDs are random combinations of common names, digits
  and real provider domains (`gmail.com`, `okaxis`, …). A generated value can, by chance, match
  someone's real address or number. Do not contact, look up or use any value in this dataset.
- **Names:** Devanagari names come from
  [ai4bharat/naamapadam](https://huggingface.co/datasets/ai4bharat/naamapadam) (CC0 1.0).
  That source is NER-labelled news text, so many entries are names of real public figures and
  some are not people at all. They are used only as vocabulary, never linked to any other
  value. Romanised names are a hand-written list of common Indian first names and surnames.

## Format

JSON Lines, one object per row:

```json
{"prompt": "List the personal data in this text as JSON:\n<text>",
 "completion": "[{\"type\":\"AADHAAR\",\"text\":\"2341 2341 2346\"},{\"type\":\"NAME\",\"text\":\"रमेश कुमार\"}]"}
```

- `completion` is a JSON list of `{type, text}` with **no character offsets**. Every `text`
  occurs exactly in the prompt (checked when the rows were built). Decoys are never listed.
  A text with no personal data has the completion `[]`.
- Labels and counts of listed values: NAME 9,636 · ACCOUNT 5,123 · PAN 4,424 · AADHAAR 4,040 ·
  PHONE 3,979 · ADDRESS 3,942 · DOB 2,830 · CARD 2,009 · UPI 1,880 · EMAIL 1,799 · OTP 1,707 ·
  CVV 576 · EXPIRY 476.

## How it was made (Adaption)

1. **Templates via Adaption Invent.** Three Invent jobs wrote message templates that use slot
   tokens (`{AADHAAR}`, `{NAME}`, `{ORDER_ID}`, `{UTR}` …) instead of values: KYC tickets, refund
   disputes, bank SMS and OTP logs, call-centre and loan-collection notes, app/JSON logs and
   prompts pasted into chatbots, in English, Hinglish, Devanagari and mixed script. After
   checks, 1,635 templates were kept (pilot 196/200, main 853/900, Devanagari/names 586/600).
2. **Filled locally** with fake values, several copies per template, giving 12,979 rows with
   exact labels. Templates too close to the frozen test set were removed before filling (10).
3. **Uploaded raw** to Adaption (`processing_mode="raw"`) so the labels were not rewritten, and
   trained with AutoScientist (instruction format, LoRA).

The frozen evaluation set is **not** in this dataset and was never used for training; it is
published separately as the Hinglish PII benchmark.

## Limitations

- Template text was written by a language model, so the phrasing is cleaner and more uniform
  than real tickets and logs.
- Hindi is the only Indic language; Tamil, Bengali and others are not covered. Numbers written
  in words are not covered.
- Address boundaries are fuzzy: some templates put address words outside the `{ADDRESS}` blank.
