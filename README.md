# Obscura

Team Name- Team Breach
/nTeam Members-Devesh Narang ,Tanishq Singh

**Finds Indian personal data in text and swaps it for placeholders before the text is logged,
shared or sent to an AI tool, then puts the real values back when the answer comes home.**

```
Sir mera aadhaar 2341 2341 2346 se KYC fail ho gaya. PAN ABCPE1234F hai, refund rahul.s@okaxis pe bhej do. - Rahul Sharma
                                   ↓
Sir mera aadhaar [AADHAAR_1] se KYC fail ho gaya. PAN [PAN_1] hai, refund [UPI_1] pe bhej do. - [NAME_1]
```

**Try it:** https://obscura-india.onrender.com (playground and API on one URL) ·
[model](https://huggingface.co/swaggerlatino/dpdp-shield-qwen3.5-2b-lora-v1) ·
[Hinglish PII benchmark](https://huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark) ·
[training set](https://huggingface.co/datasets/swaggerlatino/dpdp-shield-pii-train)

> The free hosting sleeps when idle: the first visit can take up to a minute, and the first
> "Rules + AI model" request after a quiet spell answers from the rules while the model wakes.
> The page says so and updates the answer by itself when the model is ready.

Built for **Rack It Up 2026** (Developer Tools & Infra track). All IDs in this repo are
synthetic; the Aadhaar numbers are made up but pass the Verhoeff checksum.

## What it catches

| Caught by | Types |
|---|---|
| Rules + checksums (instant, offline) | Aadhaar (Verhoeff), PAN, card (Luhn), UPI ID (~70 known handles; unknown ones are hidden as "ask"), phone, email, bank account, OTP, CVV, card expiry, IFSC (kept by default) |
| Fine-tuned model (Qwen3.5-2B + LoRA) | Names, addresses, dates of birth, and numbers the rules cannot decide alone |
| Deliberately **not** hidden | Order IDs, UTRs, PF UANs, ticket numbers: they look like Aadhaar or account numbers, but hiding them breaks support work |

It reads English, Hinglish and Devanagari (including Devanagari digits).

## How it works

```
text ──► rules + checksums ──┐
                              ├─► merge ──► placeholders ([TYPE_N]) ──► vault (memory, 30 min) ──► restore
text ──► fine-tuned model ───┘     (rules win on structured IDs; the model decides names,
         (lists what it found,      addresses, DOB and numbers with no context word)
          never rewrites text)
```

- **The model cannot change your text.** It only returns a short JSON list such as
  `[{"type":"NAME","text":"Rahul Sharma"}]`. Code keeps an item only if that exact text occurs
  in the input and, for IDs, passes the same validator as the rules (Verhoeff, Luhn, PAN pattern).
- **Never slower than 8 s, never an error.** If the model is asleep, slow or returns junk, the rules
  answer alone and the response says `fallback_used: true`.
- **Reversible.** The same value always gets the same placeholder within a vault, so an AI reply
  that mentions `[NAME_1]` can be restored. Vaults live only in memory and expire after 30 minutes.
- Three presets: `ai_prompt` (`[AADHAAR_1]`, reversible), `support_screen` (`XXXX XXXX 2346`, last 4
  digits of cards and accounts) and `log_file` (`[AADHAAR:19d8]`, a keyed hash so log lines can be
  correlated but not read back).

## Three ways to use it

1. **Web playground**: paste text, pick rules-only or the AI model, see what was hidden (`web/`).
2. **Desktop tray app** for Windows: select text anywhere, press `Ctrl+Alt+M` to mask it and
   `Ctrl+Alt+R` to restore; a clipboard guard warns when you copy personal data. Runs fully
   offline (`desktop/`, see its README).
3. **OpenAI-compatible gateway**: point any OpenAI client at `/v1/chat/completions`; prompts are
   masked before they leave, and the reply is restored on the way back. The gateway currently
   masks with the rules only (IDs, phones, emails, UPI, accounts), not names and addresses.

## Results

Frozen test set: 300 synthetic texts (English, Hinglish, Devanagari) with 698 planted values and 324 decoys. Every number comes from `ml/eval.py` → [`data/results.json`](data/results.json); the chart page is built from the same file (`python -m ml.make_chart` → `ml/charts/results.html`).

| System | Personal data left visible ↓ | Decoys wrongly hidden ↓ | Other text left intact ↑ | Median time per text |
|---|---|---|---|---|
| **DPDP-Shield (rules + fine-tuned model)** | 2.9% | 6.5% | 99.0% | 3.0 s |
| DPDP-Shield, rules only | 42.5% | 4.9% | 99.2% | <1 ms |
| OpenAI privacy filter | 12.0% | 88.3% | 80.9% | 231 ms |
| Microsoft Presidio | 33.8% | 54.9% | 80.2% | 9 ms |
| indic-pii | 38.7% | 48.1% | 78.6% | 5 ms |

**Before and after fine-tuning** (the model alone, no rules, same prompt):

| | Qwen3.5-2B, not trained | Qwen3.5-2B + LoRA (AutoScientist) |
|---|---|---|
| Personal data left visible | 100.0% | 6.5% |
| Names left visible | 100.0% | 6.3% |
| Addresses left visible | 100.0% | 1.9% |
| Decoys wrongly hidden | 0.0% | 1.5% |
| Median time per text (L4 GPU, incl. HTTP) | 6.1 s | 2.9 s |

The untrained model never answers in the required list format, so the exact-match guard drops everything it says: it hides nothing, which is also why it hides no decoys.

**A second, bigger training (v2), not shipped.** v2 was trained the same way on 35,176 rows from
4,428 templates, 2,793 of them deliberately hard (several names per message, decoys next to real
IDs, long messages). On the frozen test set it did worse than v1, so **v1 stays live**:

| Version | Personal data left visible ↓ | Decoys wrongly hidden ↓ | Other text left intact ↑ | Median time per text |
|---|---|---|---|---|
| v1, rules + model (**live**) | 2.9% | 6.5% | 99.0% | 3.0 s |
| v2, rules + model | 4.3% | 13.6% | 98.0% | 3.6 s |
| v1, model alone | 6.5% | 1.5% | 99.8% | 2.9 s |
| v2, model alone | 7.2% | 5.6% | 99.2% | 3.6 s |

The v2 rows were measured earlier on 12 Dec, before the rule fixes and the faster HTTP client
(v2 is no longer deployed). "v1, rules + model" is the 12 Dec night re-run after the
booking/trip/PNR decoy words; in that run 3 of the 300 texts hit the 8 s model timeout and were
answered by the rules alone, as the live service does. "v1, model alone" is the evening re-run.

With the model alone, v2 left fewer Aadhaar numbers (4.2% → 1.4%) and cards
(10.0% → 0.0%) visible, but more names (6.3% → 10.5%) and addresses
(1.9% → 3.9%), and it hid more decoys. A likely reason, not proven: the hard
templates are longer and denser than everyday messages, and about 4% of them leave part of an
address outside the address blank ("{ADDRESS} near old temple…"), which teaches the model to stop
an address early.

How to read it: *left visible* counts every planted value still readable, including types a tool has no detector for. The other tools are measured on our synthetic Indian test set, which is our use case, not theirs. Each was set up for India where it can be (Presidio with spaCy and its six India recognizers, indic-pii with NER and Aadhaar validation); the exact setup is in `ml/baselines.py`.

## Run it locally

Python 3.11 and Node 20+.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\pip install -e .
.venv\Scripts\python -m uvicorn api.main:app --port 8000      # API on http://localhost:8000
```

```powershell
cd web
npm install
npm run dev                                                    # playground on http://localhost:5173
```

Without `MODEL_URL` the API runs rules only (`fallback_used: true` in AI mode). To use the
fine-tuned model, set `MODEL_URL` to the Modal endpoint (see `deploy/README.md`).

Checks: `pytest -q` and `ruff check .` (backend), `npm run build` (web).

## API

The contract is in [`shared/contract.md`](shared/contract.md). In short:

| Endpoint | Does |
|---|---|
| `POST /api/redact` | `{text, mode: "regex"\|"finetuned", preset}` → masked text, spans, `vault_id` |
| `POST /api/restore` | `{text, vault_id}` → text with the real values back |
| `POST /api/compare` | the same text through every system in the results table |
| `GET /api/metrics` | `data/results.json`, the numbers above |
| `GET /api/health` | status; also wakes the model endpoint, which sleeps when idle |
| `POST /v1/chat/completions` | OpenAI-compatible gateway |

## Repository

| Folder | What is in it |
|---|---|
| `shield/` | The engine, a plain Python package with no web dependencies: validators, rules, model client with the exact-match guard, presets, vault |
| `api/` | FastAPI app: playground API and the gateway |
| `ml/` | Synthetic data generators, Adaption scripts (templates, upload, AutoScientist), baselines, evaluation, chart |
| `data/` | Frozen 300-row test set (`test_heldout.jsonl`, never trained on), results |
| `deploy/` | Modal model endpoint (GPU) and deploy notes; `Dockerfile` + `render.yaml` for the API |
| `web/` | React + Vite + Tailwind playground |
| `desktop/` | Windows tray app |
| `tests/` | pytest for the engine, API, gateway, data and evaluation |

## How the model was trained

1. **Templates, not real data.** Adaption's Invent wrote 1,635 message templates with blanks
   (`{NAME}`, `{AADHAAR}`, `{ORDER_ID}` …) in English, Hinglish and Devanagari.
2. **Filled with checksum-valid fakes** by `ml/build_data.py` / `ml/fakes.py`: 12,979 rows. Templates
   too close to the frozen test set were removed first.
3. **Fine-tuned with Adaption AutoScientist**: Qwen3.5-2B, LoRA, 3 iterations
   (`ml/adaption_train.py`). This is v1, the live model; v2 is compared under Results. Qwen3.5-0.8B is not offered there; 2B is the smallest Qwen3.5.
4. **Served on Modal** on an L4 GPU (`deploy/modal_app.py`), the LoRA merged at start-up.
5. **Measured** only by `ml/eval.py` on the frozen test set (`data/results.json`).

### How we used Adaption

| Step | Adaption feature | What happened |
|---|---|---|
| Templates | **Invent** (`ml/adaption_templates.py`) | Four jobs. Pilot 196/200, main 853/900 and Devanagari/names 586/600 valid templates went into v1 (1,635). A "hard cases" job (2,793/3,000 valid) went into v2. |
| Labels kept exact | **Raw upload** (`processing_mode="raw"`) | 12,979 rows (v1) and 35,176 rows (v2) uploaded unchanged; a download matched the probe upload row for row. Uploads cost 0 credits. |
| Fine-tune | **AutoScientist** (instruction format, LoRA, `batch_size: "max"`) | v1: 3 iterations, 105 min, best win rate 55.0%. v2: 66 min, win rate 56.7%. |
| Our own check | `ml/eval.py`, frozen test set | v2 won more often on Adaption's judge but did **worse** on our test set (4.3% left visible against 2.4% for v1 in the same run), so v1 is the one served. |

Published on Hugging Face (cards in [`ml/publish/`](ml/publish/), uploaded by
[`ml/publish_hf.py`](ml/publish_hf.py)):
[training set](https://huggingface.co/datasets/swaggerlatino/dpdp-shield-pii-train) ·
[Hinglish PII benchmark](https://huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark) (the frozen test set) ·
[v1 LoRA adapter](https://huggingface.co/swaggerlatino/dpdp-shield-qwen3.5-2b-lora-v1).
The two datasets are also on Kaggle ([`ml/publish_kaggle.py`](ml/publish_kaggle.py)):
[training set](https://www.kaggle.com/datasets/deveshnarang/dpdp-shield-pii-train) ·
[Hinglish PII benchmark](https://www.kaggle.com/datasets/deveshnarang/hinglish-pii-benchmark).

Credits: 470 of 1,250 used, all on Invent (training has not been charged so far); 780 left.
Every estimate and charge is in [`ml/credit_log.md`](ml/credit_log.md). The win rate is
Adaption's judge comparing the trained model with the base model, not our accuracy.

## Demo

The live site is called **Obscura**; it runs this engine.

- **Site and API:** https://obscura-india.onrender.com (a second copy runs at
  https://hackathon-project-r093.onrender.com)
- **API reference:** https://obscura-india.onrender.com/docs
<!-- Demo video: add the unlisted YouTube link here after recording (docs/video-script.md). -->

What to try, top to bottom:

1. **The masthead** shows one Hinglish KYC ticket as two sheets: the original, and the copy that
   leaves. Switch the purpose (AI prompt, Support screen, Log file) to see the three masking styles.
2. **Paste your own text.** The same ticket is copied once when the page opens. Choose
   *Rules + AI model* and press *Make the copy*. If the model was asleep, the first copy comes
   from the rules alone and updates by itself when the model is ready (about 25 seconds).
3. **When the answer comes back.** Press *Put the real values back*: the example AI reply gets
   the real values back from the in-memory vault (kept for 30 minutes).
4. **It can tell an Aadhaar from an order number.** Run the order-ID example through all six
   tools: ours leaves the order number alone; Presidio and indic-pii cover it as an Aadhaar.
5. **Results** are read live from `/api/metrics`, which serves `data/results.json`.

The gateway, with any OpenAI client (the public demo has no upstream model, so it answers with a
canned reply that quotes the placeholders; they come back restored):

```python
from openai import OpenAI

client = OpenAI(base_url="https://obscura-india.onrender.com/v1", api_key="unused")
reply = client.chat.completions.create(
    model="dpdp-shield-demo",
    messages=[{"role": "user", "content": "Mera PAN ABCPE1234F hai, status batao"}],
)
print(reply.choices[0].message.content)  # the real PAN is back in the reply
```

The Windows tray app runs offline with the rules: `.venv\Scripts\python -m desktop.app`
(set-up in [desktop/README.md](desktop/README.md)).

## Screenshots

Taken on 13 Dec from a local build of `web/` against the API without the model, so the
playground shot uses *Rules only* (which is why the name is still visible there).

**The masthead: the original, and the copy that leaves**

![The masthead: the original ticket and its copy with Aadhaar, PAN, UPI ID and name covered](docs/screenshots/desktop-masthead.png)

**The playground and the restore step**

![The playground with the KYC ticket copied by the rules, and the restore box below](docs/screenshots/desktop-playground.png)

**Results, read from `data/results.json`**

![Results table: left visible, look-alikes covered by mistake, text intact and time per text for five tools](docs/screenshots/desktop-results.png)

**On a phone, the support-screen copy**

<img src="docs/screenshots/mobile-masthead.png" alt="The masthead on a phone with the support-screen copy: XXXX XXXX 2346" width="320">

## License

Apache 2.0. See [LICENSE](LICENSE).
