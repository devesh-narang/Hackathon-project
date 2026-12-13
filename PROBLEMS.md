# obscura-india: known problems and what to do about them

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
| 6 | First AI request after 5 idle minutes answers rules-only (model asleep ~25 s) | High | Fixed: warm on demand only (no always-on GPU); the page says so and re-runs by itself | Devesh |
| 7 | Render free plan sleeps: the first visit can take ~1 minute | High | Fixed: pinged from Modal every 10 min until 20 Dec | Devesh |
| 8 | The site has no Restore, Compare or Results view | High | Fixed (built by Devesh's agent, with the team's OK) | Devesh |
| 9 | Public API had no limit on model calls (GPU spend) | Medium | Fixed (30/min per visitor) | Devesh |
| 10 | Booking / trip / PNR numbers are hidden as "ask" (over-redaction) | Medium | Fixed (measured on a separate check set) | Devesh |
| 11 | Names still leak 6.3% of the time with the model | Medium | Open | Devesh |
| 12 | Hugging Face account name `swaggerlatino` doesn't match the project | Low | Open (cosmetic) | Devesh |
| 13 | README "Demo" and "Screenshots" sections are empty | Medium | Fixed (video link to add after recording) | Devesh |
| 14 | The site looked generic, "made by AI" | High | Fixed (13 Dec redesign) | Devesh |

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

### 10. Booking, trip and PNR numbers were over-redacted: fixed
A 12-digit number that passes the Aadhaar checksum and has no context word is "ask", which is
hidden to be safe. Booking IDs, trip IDs, PNRs, claim and policy numbers are common in Indian
support text and were not decoy words. Now `booking, trip, ride, pnr, claim, policy, shipment,
consignment, reservation` (and field forms like `booking_id`, `policyNo`) are decoy words.

Because the frozen test set is where these errors were seen, the change was measured first on a
**separate** check set, `ml/decoy_check.py`: 400 new synthetic texts with their own wording and a
new seed, every decoy a checksum-valid 12-digit number (the hardest case), 100 of them also
containing a real-looking Aadhaar after an Aadhaar word.

| Rules only, `ml/decoy_check.py` | Before | After |
|---|---|---|
| Booking/trip/PNR-style numbers wrongly hidden | 100% | 0% |
| Aadhaar numbers left visible | 0% | 0% |

The frozen test set was re-run afterwards for reporting only (rules only, `ml/eval.py`): decoys
wrongly hidden 8.02% → 4.94%, other text intact 98.71% → 99.20%, values left visible unchanged
(42.55% of all planted values; the rules have no detector for names and addresses).
Rules + v1 model, full re-run on the live endpoint: decoys wrongly hidden 9.57% → 6.48%, text
intact 98.51% → 99.00%, values left visible 2.44% → 2.87%. The rise in "left visible" comes from
3 of the 300 texts hitting the 8 s model timeout in this run and being answered by the rules
alone (the earlier run had 0). The extra misses are names and addresses, which only the model
finds, so they match those timeouts.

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

**Done (13 Dec, replaces the 12 Dec fixed window):** the model now stays asleep when idle and
is kept warm only on request, for a few hours at most, after which it switches itself off:
`modal run deploy/keep_warm.py::warm --hours 2` (and `--hours 0` to stop). The deployed job
`dpdp-shield-keep-warm` re-checks the end time every 15 minutes, so a forgotten "on" can't keep
billing. The fixed window (one L4 for ~79 hours from Sun 13 Dec 17:00 IST, roughly $60-65)
was dropped before it started, to keep the project within budget.

**Found and fixed on 13 Dec: a status check that kept the GPU on.** The navbar asked
`/api/health` every 5 seconds, and each call wakes the model, so any open tab kept one L4
running (Modal's billing report: about $1/hour from 12 Dec 15:30 IST, $17.19 for the month by
13 Dec 01:30 IST). The navbar now polls `/api/live`, which touches neither the model nor any
data; `/api/health` is called once per page load (to wake the model early) and, only while a
rules-only answer waits for the model, every 4 s for at most 3 minutes.

**Cost guard (manual, Modal dashboard):** Settings → Usage & Billing → spend limit $0. Modal
then stops any workload that would be charged beyond the $30 monthly free credit, and the API
falls back to rules-only instead of billing.

**Not done:** Modal memory snapshots could cut the 25 s cold start to a few seconds (a beta
feature for GPUs); not tried.

**Done on the page:** when an AI request comes back rules-only because the model is asleep, the
page says "The AI model was asleep and is waking up (usually about 25 s)", keeps showing the
rules-only result, polls `GET /api/health` every 4 s and re-runs the request by itself once
`model_status` is `ready` (it gives up after 3 minutes and says so). A small "AI model warming
up" note also shows next to the button while the model starts.

### 7. Render sleeps: fixed
Render's free plan stops the service after 15 idle minutes; the next visit takes up to a
minute. Now the Modal keep-warm app also has `ping_render`, which fetches
`https://obscura-india.onrender.com/api/live` every 10 minutes until 20 Dec 24:00 IST
(the live-link deadline), then stops by itself. Tested: Render answered 200. It uses `/api/live`,
**not** `/api/health` (that one wakes the GPU model and costs credit). No UptimeRobot account
needed; `deploy/README.md` §3 keeps it as a backup.

### 9. Rate limit on model calls: fixed
The API is public and each AI request uses GPU time. Now each visitor gets at most 30 AI
requests a minute (`MODEL_RATE_LIMIT_PER_MIN`); past that they get the rules-only answer with
`fallback_used: true`, never an error. Modal's `max_containers=2` still caps total GPU use.

---

## Website (Tanishq, `web/`)

Checked live on 12 Dec at desktop and phone width. It loads, the examples work, both modes work,
the rules-only badge shows, and the phone layout is clean. Missing pieces, most important first:

### 8. Restore, Compare and Results views: fixed
Built in `web/` by Devesh's agent with the team's agreement (Tanishq: please pull before editing
`web/`). Tested in a browser against the API with the live model, at desktop and phone width.
1. **Restore** (`web/src/components/RestorePanel.tsx`), under the masked text: a box pre-filled
   with an example AI reply that uses the placeholders; "Restore" calls `POST /api/restore` with
   the last `vault_id` and shows the real values. An expired vault (30 min) gets a clear message.
2. **Compare** (`ComparePanel.tsx`): pick an example and see all six systems side by side
   (ours, rules only, OpenAI privacy filter, Presidio, indic-pii, base Qwen), with times.
3. **Results** (`ResultsPanel.tsx`): the main table from `GET /api/metrics`, so the site always
   shows the numbers in `data/results.json`.
Also done: header links to GitHub and the Hugging Face model; the time badge reads "2.9 s" /
"842 ms" instead of the raw value.

### 13. README "Demo" and "Screenshots": fixed
Written on 13 Dec: live links, what to try on the page, the gateway call (tested against the
demo gateway) and the desktop command; four screenshots in `docs/screenshots/`. Still to add:
the video link, once it is recorded (`docs/video-script.md`).

### 14. The site looked generic: fixed
Rebuilt on 13 Dec around one idea from the subject, the self-attested photocopy: the original
and the copy that leaves, each value covered by a slip with its placeholder, and the purpose
written across the copy. Indian typefaces (Eczar, Hind; both cover Devanagari), one pen-blue
field, no scroll animations or effects. The comparison now runs only on a click, so a page visit
wakes the GPU at most once. The page also says what it still gets wrong, with the measured
numbers. Dead components from the first version were removed.

---

## Publishing

- **GitHub:** repo homepage now points to the live site, and topics were added (pii, india,
  hinglish, aadhaar, lora, …). The README now starts with the live link and the Hugging Face links.
- **Hugging Face (`swaggerlatino`)**: training set, benchmark and v1 adapter are public; the
  cards now link to the live demo and are re-uploaded with the new numbers. The account name is
  unrelated to the project; an organisation (for example `obscura-india`) would look better, and
  repos can be moved there later with Settings → Rename/transfer.
- **Kaggle (`deveshnarang`)**: both datasets are public. Confirm it's the account you want.

## What changed in this pass (files)

| File | Change |
|---|---|
| `shield/validators.py` | ~70 UPI handles; `looks_like_upi()` for unknown handles |
| `shield/rules.py` | unknown-handle UPI and checksum-failing "Aadhaar" → `ask`; "adhaar" spellings; decoy field names; booking/trip/PNR/claim/policy decoy words |
| `shield/model.py` | keep-alive HTTPS to Modal; wake-up timeout 300 s; corrected cold-start comment |
| `api/main.py` | per-visitor limit on AI requests (`MODEL_RATE_LIMIT_PER_MIN`, default 30) |
| `deploy/keep_warm.py` | new: Modal cron keeping the model warm Sun 13 Dec 17:00 – Wed 16 Dec 24:00 IST, and pinging Render every 10 min until 20 Dec (deployed) |
| `ml/decoy_check.py` | new: separate synthetic check set for booking/trip/PNR decoys |
| `web/src/` | waking-up message with automatic re-run; Restore, Compare and Results views; header links; rounded times |
| `deploy/modal_vllm.py` | new: vLLM serving experiment, not live |
| `tests/` | tests for all of the above (524 pass) |
| `data/results.json`, `data/compare_precomputed.json` | re-run with `ml/eval.py` |
| `README.md`, `deploy/README.md`, `shared/contract.md`, `.env.example`, `ml/publish/*.md` | live link at the top, new numbers, keep-warm, new `ask` cases, new env variable |
