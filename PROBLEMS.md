# DPDP-Shield: known problems and what to do about them

Written 12 Dec 2026 after a full pass over the live site, API, model, GitHub, Hugging Face and
Kaggle. **Fixed** items are done in this change set; **Open** items need a person or a decision.
Owner names follow AGENTS.md (Devesh: backend, model, deploy; Tanishq: `web/`, `desktop/`, `docs/`).

## Quick summary

| # | Problem | Severity | Status | Owner |
|---|---|---|---|---|
| 1 | UPI IDs on handles we didn't know (`@ptyes`) were only half hidden | High | Fixed | Devesh |
| 2 | A 12-digit number called an "adhaar" but failing the checksum was left visible | High | Fixed (hidden as "ask") | Devesh |
| 3 | The spelling "adhaar" was not a context word | Medium | Fixed | Devesh |
| 4 | Field names like `orderRef`, `order_id`, `txnId` were not read as decoy words | Low | Fixed | Devesh |
| 5 | AI mode takes ~3 s per request (model generation on Modal) | High | Partly fixed (−0.5 s); faster engine tested, not live | Devesh |
| 6 | First AI request after 5 idle minutes answers rules-only (model asleep ~25 s) | High | Keep-warm scheduled for judging; page needs a hint | Devesh / Tanishq |
| 7 | Render free plan sleeps: the first visit can take ~1 minute | High | Open: UptimeRobot | Devesh |
| 8 | The site has no Restore, Compare or Results view | High | Open | Tanishq |
| 9 | Public API had no limit on model calls (GPU spend) | Medium | Fixed (30/min per visitor) | Devesh |
| 10 | Booking / trip / PNR numbers are hidden as "ask" (over-redaction) | Medium | Open | Devesh |
| 11 | Names still leak 6.3% of the time with the model | Medium | Open | Devesh |
| 12 | Hugging Face account name `swaggerlatino` doesn't match the project | Low | Open (cosmetic) | Devesh |
| 13 | README "Demo" and "Screenshots" sections are empty | Medium | Open | Tanishq |

---

## Detection (backend, `shield/`)

### 1. Unknown UPI handles: fixed
`9810141212@ptyes` was found only as a phone number, so `@ptyes` stayed visible. The handle list
(`shield/validators.py`) had 27 handles and missed Paytm's (`@ptyes`, `@ptaxis`, `@pthdfc`,
`@ptsbi`), WhatsApp's, CRED's, Amazon Pay's newer ones and many banks'. Now:
- the list has ~70 handles (third-party apps and banks);
- any `name@handle` with a handle we don't know (and no dot after the `@`, so not an email) is
  hidden as **ask** instead of passing through. New apps keep adding handles; a missing one can
  no longer leak a payment address. Cost: things like `admin@localhost` in logs are hidden too.

### 2. Checksum-failing "Aadhaar": fixed
Real Aadhaar numbers end in a Verhoeff check digit. A typo or a made-up number fails it, and the
old rule then ignored the number completely, even right after the word "aadhaar". Now a 12-digit
number that fails the checksum is hidden as **ask** when an Aadhaar word is nearer than any
decoy word, and it doesn't start with 0 or 1 (real Aadhaar numbers never do). Without an Aadhaar
word nearby, such numbers are left alone, so order IDs are not caught.

### 3 and 4. Context words: fixed
- "adhaar" (and every `a{1,2}dha{1,2}r` spelling) now counts as an Aadhaar word.
- Decoy words now also match their field-name forms: `orderRef`, `order_id`, `txnId`,
  `invoice_no`, `utrNumber`.

Effect on the frozen test set (rules only, from `ml/eval.py`): values left visible unchanged;
decoys wrongly hidden 8.33% → 8.02%; text intact 98.66% → 98.71%. Rules + v1 model (full
re-run on the live endpoint, 0 fallbacks): left visible 2.44% (unchanged), decoys wrongly hidden
9.88% → 9.57%, median time 3.6 s → 2.9 s (the faster HTTP client, item 5). All in
`data/results.json`.

### 10. Booking, trip and PNR numbers are over-redacted: open
A 12-digit number that passes the Aadhaar checksum and has no context word is "ask", which is
hidden to be safe. Booking IDs, trip IDs, PNRs, claim numbers and policy numbers are common in
Indian support text and are not in the decoy word list. Adding `booking|trip|pnr|claim|policy|
consignment|shipment` would very likely cut over-redaction, **but** the frozen test set is where
we saw these errors, so measuring the change on it would be tuning on the test set. Do it only
with a fresh check set (for example 100 new synthetic rows from `ml/heldout_templates.py`-style
templates with a new seed), and report it as such.

### 11. Names still leak sometimes: open
With the model, 6.3% of planted names stay visible (`data/results.json`, per-label leak). Mostly
uncommon names and names in mixed script. Fixes in order of cost: more name variety in the
training templates (v3 data), or a small name gazetteer as a second rule. Not before the deadline.

### Other limits worth saying out loud (README already does)
- Hindi is the only Indic language. Numbers written in words ("do teen chaar…") aren't handled.
- The model was trained on synthetic, LLM-written text; real tickets are messier.

---

## Speed (model on Modal)

### 5. ~3 s per AI request: partly fixed
**Where the time goes** (measured 12 Dec): Render answers rules-only requests in ~0.15 s. An AI
request was ~3.1 s, of which ~2.2–2.9 s is the model writing its JSON answer on the L4
(~57 ms per generated token, 38–62 tokens per answer) and ~0.6–0.9 s is network, mostly a new
HTTPS connection to Modal on every request.

**Fixed: connection reuse.** `shield/model.py` now keeps the HTTPS connection to Modal open
between requests (with one automatic retry if Modal closed it). Measured from India: TLS set-up
was 0.58 s per request, a reused connection's round trip ~0.34 s.

**Tried and measured on a separate Modal copy (four synthetic texts, L4):**

| Option | Time per request | Same output | Verdict |
|---|---|---|---|
| Today (transformers, greedy) | 2.3–3.5 s | — | live |
| Prompt-lookup decoding (5 tokens) | −14% | 4/4 | small, safe gain; not yet checked on all 300 rows, so not deployed |
| Static cache + `torch.compile` | 0.8–1.0 s, but 67 s on a new input length | 4/4 | recompiles per shape: unusable live |
| **vLLM 0.35** (LoRA merged into the base) | **0.65–1.0 s** | 4/4 | fast, but **hung 60 s on 29 of 160 test texts**; cold start 90–200 s: not live |

The vLLM version is in `deploy/modal_vllm.py`, marked as an experiment; its test app is stopped.
The hangs look like Triton re-tuning Qwen3.5's linear-attention (GDN) kernels for each new
input length. Next steps if someone has a free afternoon: warm up every length bucket at
start-up and save the Triton cache, or pad inputs to a few fixed lengths, then re-run the full
eval against it and switch only if there are 0 timeouts. Other ideas not tried: shorter JSON keys
(needs retraining), Modal GPU memory snapshots for cold starts, a Modal region nearer India.

### 6. Cold starts: partly fixed
The model scales to zero after 5 idle minutes. The next AI request answers rules-only (with the
"rules-only fallback" badge) while it wakes, about 25 s. Seen live on 12 Dec: the KYC example
first came back with the name "Rahul Sharma" visible, then correctly as `[NAME_1]` a minute later.

**Done:** `deploy/keep_warm.py` is deployed on Modal (app `dpdp-shield-keep-warm`). Every 15 min
it sets the model to keep **1 warm copy from Sun 13 Dec 17:00 IST to Wed 16 Dec 24:00 IST**, and
0 outside that window. It runs on Modal itself, so it doesn't need a laptop on.

**Cost estimate:** one L4 for ~79 hours. At Modal's L4 rate (about $0.80/hour; check your plan's
price) that's roughly **$60–65** of credit, plus the CPU/memory of the container. Cheaper options:
- **Shorter window**: only during judging hours, e.g. 9 AM–11 PM IST each day, about 40% less.
  Change `WARM_FROM`/`WARM_UNTIL` (or add an hours check) and `modal deploy deploy/keep_warm.py`.
- **Stop early**: `modal app stop dpdp-shield-keep-warm`, then redeploy the model.
- **Faster cold start instead of keep-warm**: Modal memory snapshots can cut start-up to a few
  seconds; not tried yet (it is a beta feature for GPUs).

**Open (Tanishq, `web/src/App.tsx`):** when `fallback_used` is true in AI mode, show a short
line such as "AI model is waking up (about 25 s); showing rules-only result" and re-run once
`GET /api/health` reports `model_status: "ready"`. The page already polls `/api/health` but
only checks that it answers, not `model_status`.

### 7. Render sleeps: open (2 minutes of your time)
Render's free plan stops the service after 15 idle minutes; the next visit takes up to a
minute. Fix: UptimeRobot (free) → HTTP(s) monitor on
`https://hackathon-project-r093.onrender.com/api/live` every 5 minutes. Use `/api/live`, **not**
`/api/health` (that one wakes the GPU model and costs credit). Steps: `deploy/README.md` §3.

### 9. Rate limit on model calls: fixed
The API is public and each AI request uses GPU time. Now each visitor gets at most 30 AI
requests a minute (`MODEL_RATE_LIMIT_PER_MIN`); past that they get the rules-only answer with
`fallback_used: true`, never an error. Modal's `max_containers=2` still caps total GPU use.

---

## Website (Tanishq, `web/`)

Checked live on 12 Dec at desktop and phone width. It loads, the examples work, both modes work,
the rules-only badge shows, and the phone layout is clean. Missing pieces, most important first:

### 8. No Restore, Compare or Results view: open
The three things judges can't see on the site today:
1. **Restore** (our main difference from Presidio and indic-pii): paste an AI reply containing
   `[NAME_1]` etc. and get the real values back. `restore()` already exists in `web/src/api.ts`
   (`POST /api/restore` with the `vault_id` from the last redact); it just needs a panel under
   the masked text.
2. **Compare**: `POST /api/compare {sample_id}` returns all six systems' output for a sample
   (regex, Presidio, indic-pii, OpenAI privacy filter, base Qwen, ours). A side-by-side table is
   the fastest way to show the result.
3. **Results**: `GET /api/metrics` serves `data/results.json`; the chart is `data/results.png`.

### Smaller website items
- Cold-start hint (see 6).
- Header link to GitHub and to the Hugging Face model.
- The latency badge shows the raw value (`5793.81 ms`); round it (`5.8 s`).

### 13. README "Demo" and "Screenshots": open
Still the placeholder comments. Needs 2–3 screenshots (KYC example masked, restore, compare) and
the video link.

---

## Publishing

- **GitHub:** repo homepage now points to the live site, and topics were added (pii, india,
  hinglish, aadhaar, lora, …). The README now starts with the live link and the Hugging Face links.
- **Hugging Face (`swaggerlatino`)**: training set, benchmark and v1 adapter are public; the
  cards now link to the live demo and are re-uploaded with the new numbers. The account name is
  unrelated to the project; an organisation (for example `dpdp-shield`) would look better, and
  repos can be moved there later with Settings → Rename/transfer.
- **Kaggle (`deveshnarang`)**: both datasets are public. Confirm it's the account you want.

## What changed in this pass (files)

| File | Change |
|---|---|
| `shield/validators.py` | ~70 UPI handles; `looks_like_upi()` for unknown handles |
| `shield/rules.py` | unknown-handle UPI and checksum-failing "Aadhaar" → `ask`; "adhaar" spellings; decoy field names |
| `shield/model.py` | keep-alive HTTPS to Modal; wake-up timeout 300 s; corrected cold-start comment |
| `api/main.py` | per-visitor limit on AI requests (`MODEL_RATE_LIMIT_PER_MIN`, default 30) |
| `deploy/keep_warm.py` | new: Modal cron keeping the model warm Sun 13 Dec 17:00 – Wed 16 Dec 24:00 IST (deployed) |
| `deploy/modal_vllm.py` | new: vLLM serving experiment, not live |
| `tests/` | tests for all of the above (516 pass) |
| `data/results.json`, `data/compare_precomputed.json` | re-run with `ml/eval.py` |
| `README.md`, `deploy/README.md`, `shared/contract.md`, `.env.example`, `ml/publish/*.md` | live link at the top, new numbers, keep-warm, new `ask` cases, new env variable |
