# obscura-india

Team Name: Team Breach

Team Members: Devesh Narang, Tanishq Singh

**Finds Indian personal data in text and swaps it for placeholders before the text is logged,
shared or sent to an AI tool, then puts the real values back when the answer comes home.**

```
Sir mera aadhaar 2341 2341 2346 se KYC fail ho gaya. PAN ABCPE1234F hai, refund rahul.s@okaxis pe bhej do. - Rahul Sharma
                                   ↓
Sir mera aadhaar [AADHAAR_1] se KYC fail ho gaya. PAN [PAN_1] hai, refund [UPI_1] pe bhej do. - [NAME_1]
```

**Try it:** https://obscura-india.onrender.com (playground and API on one URL) ·
[model](https://huggingface.co/swaggerlatino/obscura-india-qwen3.5-2b-lora-v1) ·
[Hinglish PII benchmark](https://huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark) ·
[training set](https://huggingface.co/datasets/swaggerlatino/obscura-india-pii-train)

> The free hosting sleeps when idle: the first visit can take up to a minute, and the first
> "Rules + AI model" request after a quiet spell answers from the rules while the model wakes.
> The page says so and updates the answer by itself when the model is ready.

Built for **Rack It Up 2026** (Developer Tools & Infra track). All IDs in this repo are
synthetic; the Aadhaar numbers are made up but pass the Verhoeff checksum.

## In one minute

- **See it work:** open the [live site](https://obscura-india.onrender.com), press *Cover it*, then
  *Put the real values back*. Switch on *Run in this browser* and it runs on your own device with no
  server: nothing you type is sent anywhere.
- **Use it in code:** `pip install git+https://github.com/devesh-narang/obscura-india`, then
  `obscura-india scan .` (exit 1 if a real-looking Aadhaar, PAN, card, GSTIN or API key is found).
- **Put it in front of an AI tool:** point any OpenAI client at `/v1/chat/completions`; prompts are
  masked on the way out and the reply is restored on the way back.
- **Keep it out of logs:** `shield.logfilter` masks personal data in every log line.

## What makes it different

- **Names, addresses and Hinglish, not only numbers with a fixed shape.** Fixed formats are caught
  by rules and checksums; names and addresses by a small fine-tuned model (Qwen3.5-2B + LoRA). It
  reads English, Hinglish and Devanagari, including Devanagari digits.
- **Reversible.** Each value becomes `[TYPE_N]` and goes back when the answer returns, and the
  reply is checked for placeholders the AI skipped or made up and for new personal data it wrote.
- **Look-alike numbers are left alone.** Order IDs, UTRs and PF numbers pass an Aadhaar checksum
  often enough to be hidden by mistake; here 4.0% of those decoys are hidden, against 48.1% to
  88.3% for the three other tools tested.
- **The rules half runs anywhere.** Browser, command line, pre-commit hook, logging filter and the
  Windows tray app need no GPU and send nothing off the machine.

**The headline number:** on a frozen test set of 300 synthetic Indian support texts (698 planted
values), obscura-india left **2.4%** of the personal data visible; the best of the three other
tools left **12.0%**. Measured on 16 Dec for obscura-india and on 12 Dec for the other tools; method
and caveats are in [Results](#results).

## Limits

- **Names and addresses need the model.** The browser switch, the gateway, the command line and
  the tray app use the rules only, so they do not find names or addresses. On the full test set the
  rules alone left 38.3% of the planted data visible.
- **The model can be slow to wake.** It runs on a GPU that sleeps when idle, so the first request
  after a quiet spell can answer from the rules alone for about half a minute.
- **Synthetic data only.** The test texts are made up. The evaluation shows how the tools compare
  on that set, not how any of them performs on real traffic.
- **A key with no known prefix and no name next to it** (a bare random string) cannot be told from
  other random text and is not hidden.
- **This is a masking tool, not a compliance product.** It does not make a company compliant with
  any law.

## What it catches

| Caught by | Types |
|---|---|
| Rules + checksums (instant, offline) | Aadhaar (Verhoeff), PAN, card (Luhn), UPI ID (~70 known handles; unknown ones are hidden as "ask"), phone, email, bank account, OTP, CVV, card expiry, GSTIN (with its checksum and the PAN inside it), passport and voter ID (only next to their keyword), driving licence, vehicle plate, date of birth (only next to a birth word), **API keys and secret tokens** (see below), IFSC (kept by default) |
| Fine-tuned model (Qwen3.5-2B + LoRA) | Names, addresses, dates of birth, and numbers the rules cannot decide alone |
| Deliberately **not** hidden | Order IDs, UTRs, PF UANs, ticket numbers: they look like Aadhaar or account numbers, but hiding them breaks support work |

It reads English, Hinglish and Devanagari (including Devanagari digits).

### API keys and secret tokens

Keys and tokens have fixed shapes, so the rules find them without the model and without a GPU, the
way gitleaks and TruffleHog do. The label is `API_KEY` (`[API_KEY_1]`, restorable like the rest).
Three layers, from most to least certain:

1. **Provider formats** with a distinctive prefix, alphabet and length: AWS access key IDs, GitHub,
   GitLab, Slack, Google, OpenAI, Anthropic, Stripe secret and restricted keys, Razorpay, SendGrid,
   Hugging Face, npm, PyPI, Twilio, Telegram, Discord, Mailchimp, Square and Azure storage keys.
2. **Structures that can be checked:** a JWT must decode to a JSON header, a private-key block
   (`BEGIN ... PRIVATE KEY`) is hidden whole, a Basic credential must decode to `user:password`.
3. **A value next to a secret-looking name** (`api_key = "..."`, `X-API-Key: ...`,
   `Authorization: Bearer ...`), only if it looks random and is not a placeholder
   (`your_api_key_here`, `${API_KEY}`, `process.env.NAME`) or a file name.

Only the secret is hidden; the name next to it stays readable. Git SHAs, file hashes, UUIDs,
base64 data and request IDs are left alone, and so are Stripe *publishable* keys (meant to be
public) and AWS user and role IDs. `obscura-india scan` reports keys by default, so the pre-commit
hook also stops them. Detection is by rules, so a secret with no known prefix and no name next to
it (a bare random string) cannot be told from any other random string and is not hidden.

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

1. **Web playground**: paste text, press *Cover it*, see what was hidden. It uses the rules plus
   the AI model; if the model is asleep the first answer comes from the rules alone and updates
   by itself (`web/`). A *Run in this browser* switch covers text on your own device instead:
   the same rules engine runs in the page as Python compiled to WebAssembly (Pyodide, served from
   this site, never from a CDN), so nothing you type is sent anywhere and it keeps working with
   the server down. It is rules only, so no names or addresses, and the page downloads the
   engine once (about 14 MB, about 6 MB compressed) the first time you switch it on.
2. **Desktop tray app** for Windows: select text anywhere, press `Ctrl+Alt+M` to mask it and
   `Ctrl+Alt+R` to restore; a clipboard guard warns when you copy personal data. Runs fully
   offline (`desktop/`, see its README).
3. **OpenAI-compatible gateway**: point any OpenAI client at `/v1/chat/completions`; prompts are
   masked before they leave, and the reply is restored on the way back. The gateway currently
   masks with the rules only (IDs, phones, emails, UPI, accounts, API keys), not names and addresses.

### In a terminal or a pre-commit hook

The engine is a plain Python package with no dependencies, so it installs from the repository
and runs offline (rules and checksums only; no model, nothing leaves your machine):

```
pip install git+https://github.com/devesh-narang/obscura-india
obscura-india scan src/ logs/          # exit 1 if a real-looking Aadhaar, PAN, card, GSTIN,
                                       # account number, CVV or API key is found; prints file:line only
obscura-india mask ticket.txt          # a copy with personal data hidden ([AADHAAR:19d8])
obscura-india mask --preset ai_prompt ticket.txt   # [AADHAAR_1] style placeholders
```

`scan` never prints the value it found. Put `obscura: allow` in a comment on a line to let a
made-up value through (for example a test fixture). A repository with many fixtures can accept
them all at once with a baseline, so only new leaks fail:

```
obscura-india scan . --baseline .obscura-baseline.json --update-baseline   # accept what is there now
obscura-india scan . --baseline .obscura-baseline.json                     # exit 1 only for new findings
```

The baseline file stores only `path`, `line` and `label`: no value and no hash of one, because a
hash of a phone or Aadhaar number can be guessed back. Run it from the repository root so the
paths match. A finding whose line moved shows up again until you update the baseline: a false
alarm is safer than a missed leak. To block such values at commit time, add this to
`.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/devesh-narang/obscura-india
    rev: main        # pin a tag or commit in real use
    hooks:
      - id: obscura-india-scan
```

There is no `restore` command: the vault of real values lives in memory only and never on disk, so
the round trip is available through the API, the gateway and the Python package.

### Keep personal data out of your logs

`shield.logfilter` runs the same rules on every log line, so an Aadhaar, PAN, card, phone, email or
UPI ID becomes `[PAN:f5fc]` (a keyed hash: the same value gives the same tag, so you can follow one
customer through a log without seeing who it is). Standard `logging` and structlog are both covered:

```python
import logging
from shield.logfilter import RedactingFilter  # structlog: shield.logfilter.structlog_processor

handler = logging.FileHandler("app.log")
handler.addFilter(RedactingFilter())  # attach it to the handler that writes the file
logging.getLogger().addHandler(handler)
logging.getLogger().warning("call failed for 9876543210")  # app.log: call failed for [PHONE:9184]
```

It masks the message and the exception text, keeps order IDs and other look-alike numbers, and
passes lines without a digit or an `@` through untouched. Set `SHIELD_HMAC_KEY` so the tags are
not the public development ones. Names and addresses need the AI model, so this covers identity
and payment numbers, not every personal detail.

### Check the AI's reply

`POST /api/restore` (and the *Put the real values back* panel on the site) also reports what the
reply did with your placeholders: which ones it never mentioned, any `[AADHAAR_9]` it made up, and
any new personal-data-looking value it wrote itself, such as a phone number. It gives labels and
positions, never a value.

## Results

Frozen test set: 300 synthetic texts (English, Hinglish, Devanagari) with 698 planted values and 324 decoys. Every number comes from `ml/eval.py` → [`data/results.json`](data/results.json); the chart page is built from the same file (`python -m ml.make_chart` → `ml/charts/results.html`).

| System | Personal data left visible ↓ | Decoys wrongly hidden ↓ | Other text left intact ↑ | Median time per text |
|---|---|---|---|---|
| **obscura-india (rules + fine-tuned model)** | 2.4% | 4.0% | 99.4% | 3.0 s |
| obscura-india, rules only | 38.3% | 2.5% | 99.6% | <1 ms |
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
| v1, rules + model (**live**, re-run 16 Dec, current rules) | 2.4% | 4.0% | 99.4% | 3.0 s |
| v1, rules + model, as measured 12 Dec | 2.9% | 6.5% | 99.0% | 3.0 s |
| v2, rules + model | 4.3% | 13.6% | 98.0% | 3.6 s |
| v1, model alone | 6.5% | 1.5% | 99.8% | 2.9 s |
| v2, model alone | 7.2% | 5.6% | 99.2% | 3.6 s |

The v2 rows were measured earlier on 12 Dec, before the rule fixes and the faster HTTP client
(v2 is no longer deployed), so the like-for-like comparison with v2 is the "as measured 12 Dec" v1
row: in that run 3 of the 300 texts hit the 8 s model timeout and were answered by the rules alone,
as the live service does. The 16 Dec re-run of v1 used the current rules, and none of the 300
texts fell back. "v1, model alone" is the 12 Dec evening re-run.

What was re-run on 16 Dec: only our two systems (rules only, and rules + v1). The three other tools
are unchanged from 12 Dec: nothing in them depends on our code. The rule changes since 12 Dec were
checked against our own decoy check (`ml/decoy_check.py`), not tuned on this test set; the earlier
fixes that did follow test-set errors are listed in `PROBLEMS.md`.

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
fine-tuned model, set `MODEL_URL` to the Modal endpoint (see `deploy/README.md`). The GPU costs
money while it is awake, so the API stops waking it after 25 minutes in any hour or 90 in any day
(`GPU_BUDGET_MIN_PER_HOUR`, `GPU_BUDGET_MIN_PER_DAY`; `0` removes the cap) and answers from the
rules alone until the window rolls over.

Checks: `pytest -q` and `ruff check .` (backend), `npm run build` (web).

## API

The contract is in [`shared/contract.md`](shared/contract.md). In short:

| Endpoint | Does |
|---|---|
| `POST /api/redact` | `{text, mode: "regex"\|"finetuned", preset}` → masked text, spans, `vault_id` |
| `POST /api/restore` | `{text, vault_id}` → text with the real values back, plus a `reply_check` (placeholders the reply skipped or made up, new personal data it wrote) |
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
| Our own check | `ml/eval.py`, frozen test set | v2 won more often on Adaption's judge but did **worse** on our test set (on 12 Dec, 4.3% left visible against 2.9% for v1, see the table above; v1 now leaves 2.4%), so v1 is the one served. |

Published on Hugging Face (cards in [`ml/publish/`](ml/publish/), uploaded by
[`ml/publish_hf.py`](ml/publish_hf.py)):
[training set](https://huggingface.co/datasets/swaggerlatino/obscura-india-pii-train) ·
[Hinglish PII benchmark](https://huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark) (the frozen test set) ·
[v1 LoRA adapter](https://huggingface.co/swaggerlatino/obscura-india-qwen3.5-2b-lora-v1).
The two datasets are also on Kaggle ([`ml/publish_kaggle.py`](ml/publish_kaggle.py)):
[training set](https://www.kaggle.com/datasets/deveshnarang/dpdp-shield-pii-train) ·
[Hinglish PII benchmark](https://www.kaggle.com/datasets/deveshnarang/hinglish-pii-benchmark).

Credits: 470 of 1,250 used, all on Invent (training has not been charged so far); 780 left.
Every estimate and charge is in [`ml/credit_log.md`](ml/credit_log.md). The win rate is
Adaption's judge comparing the trained model with the base model, not our accuracy.

## Demo

The live site runs this engine.

- **Site and API:** https://obscura-india.onrender.com
- **API reference:** https://obscura-india.onrender.com/docs
<!-- Demo video: add the unlisted YouTube link here after recording (docs/video-script.md). -->

What to try, top to bottom:

1. **The demo** opens with a Hinglish KYC ticket and the copy the engine makes of it. Then
   press *Cover it* (or `Ctrl`+`Enter`): each value turns into a locker number such as
   `[AADHAAR_1]`. If the model was asleep, the first copy comes from the rules alone and updates
   by itself when the model is ready (about 25 seconds).
2. **Pick *Order ID that looks like an Aadhaar*.** The Aadhaar is covered; the order number is
   left alone.
3. **Put the real values back.** The example AI reply gets the real values
   back from the in-memory vault (kept for 30 minutes).
4. **Two charts** compare obscura-india with OpenAI's privacy filter, Microsoft Presidio and
   indic-pii. They are read live from
   `/api/metrics`, which serves `data/results.json`.

The API also has two other masking styles (`preset: "support_screen"` shows only the last four
digits; `preset: "log_file"` writes a short keyed hash); see `/docs`.

The gateway, with any OpenAI client (the public demo has no upstream model, so it answers with a
canned reply that quotes the placeholders; they come back restored):

```python
from openai import OpenAI

client = OpenAI(base_url="https://obscura-india.onrender.com/v1", api_key="unused")
reply = client.chat.completions.create(
    model="obscura-india-demo",
    messages=[{"role": "user", "content": "Mera PAN ABCPE1234F hai, status batao"}],
)
print(reply.choices[0].message.content)  # the real PAN is back in the reply
```

The Windows tray app runs offline with the rules: `.venv\Scripts\python -m desktop.app`
(set-up in [desktop/README.md](desktop/README.md)).

## Screenshots

Taken on 13 Dec from a local build of `web/` (headless Chrome). The demo shows the stored copy
the engine makes of the opening ticket.

**The first screen: the ticket, and what the AI gets**

![obscura-india's first screen: the headline, and the demo with Aadhaar, PAN, UPI ID and name turned into locker numbers](docs/screenshots/desktop-masthead.png)

**Results, read from `data/results.json`**

![Two bar charts: personal data left visible and look-alike numbers covered by mistake, for obscura-india, OpenAI privacy filter, Microsoft Presidio and indic-pii](docs/screenshots/desktop-results.png)

**On a phone**

<img src="docs/screenshots/mobile-masthead.png" alt="obscura-india's first screen on a phone" width="320">

## License

Apache 2.0. See [LICENSE](LICENSE).
