# Devesh: backend tasks (engine, model, API, eval, deploy)

> You own: `shield/`, `api/`, `ml/`, `data/`, `deploy/`, `shared/`, `Dockerfile`, `AGENTS.md`, and the dependency files.
> **Workflow:** Claude Code writes and tests the code, then stages it and suggests a commit message. **You commit through OxCode**, and Claude Code never commits.
> Your agent: **Claude Code**. Before starting each block, paste the relevant section of this file into it.
> **Golden rule:** a working live link with rules-only masking by **Friday midnight**. Everything else improves on that.

---

## 0. Decisions already made (don't re-debate them)

| Area | Decision | Why | Fallback |
|---|---|---|---|
| Language | Python 3.11 | Presidio supports 3.11–3.14; the ML tools are Python | — |
| API | **FastAPI** + uvicorn | Simple, typed, auto-generated docs at `/docs` | — |
| Hosting (free, no purchase) | **Website on Vercel** (Tanishq's React build). **Render free web service (Docker)** serves the API + rules engine. The **model runs separately** on **Modal** (free $30/month credit) and the API calls it | Costs nothing. Render's free tier has too little memory for the model (often quoted as about 512 MB; unverified), so the model gets its own home | Model alternatives: a **free ZeroGPU Gradio Space** if one of you has a verified HF account older than 30 days, or **precomputed model answers** for the demo samples plus live rules |
| Model | `Qwen/Qwen3.5-0.8B` + LoRA from AutoScientist → merge with PEFT → serve on **CPU with transformers** | Safest path; the merged model is about 1.5 GB and fits easily | Try **GGUF Q8_0 + the llama.cpp server** for speed (unverified for this architecture). If everything fails: rules-only plus cached answers for the demo samples |
| Model output | **Short JSON list** `[{"type":"NAME","text":"रमेश कुमार"}]`, matched back into the input by code | Short output, so it's fast on CPU. The model never rewrites text, so it can't change it | Rules-only result |
| Keep-alive | Ping `/api/health` **every 10 min** with UptimeRobot or cron-job.org | Render free sleeps after 15 min idle and takes about 1 min to wake. Its 750 free hours a month cover one service running all month | The rules engine alone still answers if the model endpoint is down |

> **Before 7 PM:** sign up for Render and Modal. Check whether Modal's free credit needs a card (unverified). If it does and you don't want to add one, use the ZeroGPU or precomputed-answer fallback. The website stays React either way.

---

## 1. API contract: write `shared/contract.md` in the first hour

Tanishq builds against this, so publish it **first**, even before the code exists.

```
GET  /api/health      → {status:"ok", model_loaded:bool, engine_version:str}
GET  /api/samples     → [{id, title, text, tags:["hinglish","decoy",...]}]
POST /api/redact      body {text:str (≤4000 chars), mode:"regex"|"finetuned", preset:"ai_prompt"|"support_screen"|"log_file"}
                      → {masked_text, spans:[{start,end,label,source:"rule"|"model",confidence,action:"masked"|"kept"|"ask"}],
                         vault_id, latency_ms, fallback_used:bool}
POST /api/restore     body {text, vault_id} → {restored_text, replaced:int}
POST /api/compare     body {text} or {sample_id} → {results:{regex|presidio|indic_pii|privacy_filter|base_qwen|finetuned:
                         {masked_text, spans, latency_ms}}}   (precomputed for the samples, live only for regex + finetuned)
GET  /api/metrics     → contents of data/results.json (the results table for the leak-meter chart)
POST /v1/chat/completions  OpenAI-compatible gateway (non-streaming) → masks messages, forwards, restores the reply
GET  /v1/models
```
Errors: `{error:{code, message}}` with HTTP 4xx/5xx. The API **never** returns a 500 for a demo sample.

---

## 2. Friday 6 PM → Saturday 12:30 AM

### 6:00–6:45 PM: repo and setup
- [ ] **After 6 PM**, create the public GitHub repo `obscura-india`. Commit `AGENTS.md`, `CLAUDE.md` (`@AGENTS.md`), `.gitignore` (include `.env`, `*.tgz`, `models/`, `.venv`, `node_modules`), `.env.example` and the folder skeleton.
- [ ] **First commit through OxCode.** Run `git log --format=full` to see what OxCode adds to the commit (author, trailer, anything else). Write it down in `docs/oxcode.md`. If nothing visible marks the commit, ask the organisers in WhatsApp what panelists check. (OxCode pays ₹3,000; Adaption's prize is worth much more. If OxCode slows you down, both of you agree before dropping it.)
- [ ] Write `shared/contract.md` (section 1) and a **stub FastAPI** that returns hard-coded JSON matching it. Push it so Tanishq can start.
- [ ] Create the GitHub Issues and the Projects board (To do / Doing / Done).

### 6:45–9:00 PM: engine v0 (rules only)
- [ ] `shield/validators.py`:
  - **Aadhaar:** 12 digits, first digit 2–9, not a palindrome, **Verhoeff** check digit.
  - **Card:** **Luhn**.
  - **PAN:** `[A-Z]{3}[ABCFGHJLPT][A-Z][0-9]{4}[A-Z]` (the 4th character is the holder type).
  - **IFSC:** `[A-Z]{4}0[A-Z0-9]{6}`.
  - **Phone:** `(\+91[\s-]?)?[6-9]\d{9}`, allowing spaces or dashes inside.
  - **UPI:** `[\w.\-]{2,}@[a-zA-Z]{2,}`, with a known-handle list (okaxis, oksbi, okhdfcbank, okicici, ybl, paytm, ibl, axl, apl, upi…).
- [ ] `shield/rules.py`:
  - Normalise first (strip spaces, dashes and dots from digit runs), but **keep a map back to the original offsets**.
  - Context words within ±30 characters:
    - Aadhaar side: `aadhaar, aadhar, adhar, uid, आधार, kyc`.
    - Decoy side: `order, utr, txn, ref, invoice, tracking, awb, uan, pf`.
  - Results: checksum passes and Aadhaar words nearby → `masked`; checksum passes and decoy words nearby → `kept`; checksum passes with neither → `ask`.
  - **OTP:** `otp|one time password|ओटीपी` followed by 4–6 digits → always `masked`.
  - **Account:** `a/c|account|acct|khata|खाता` followed by 9–18 digits.
  - Email.
- [ ] `shield/vault.py`, `shield/policy.py` (the three presets from AGENTS.md §5), and `shield/engine.py` with `redact(text, mode, preset) -> Result` and `restore(text, vault_id)`.
- [ ] `tests/`: at least 40 cases. Include unspaced Aadhaar, an Aadhaar with dashes, an order ID with 12 digits, a UTR, a PF UAN, a phone written `98765-43210`, a PAN in lowercase, Devanagari context words, and an empty string.

### 7:00–9:00 PM, in parallel: synthetic data generators (`ml/fakes.py`, `ml/build_data.py`)
- [ ] Fake values:
  - Verhoeff-valid fake Aadhaar numbers in 4 formats (`XXXX XXXX XXXX`, unspaced, dashed, `XXXX XXXXXXXX`).
  - PANs with a valid 4th character.
  - Luhn-valid cards.
  - UPI IDs, phones, accounts and 6-digit OTPs.
  - **Decoys:** order IDs, UTRs and PF UANs, all 12 digits, plus invoice numbers and pincodes.
- [ ] Names: take **Devanagari PERSON spans from `ai4bharat/naamapadam`** (CC0, Hindi split). Add a romanised name list for Hinglish. Addresses come from templates (flat/house number, area, city, pincode), in Latin and Devanagari.
- [ ] Freeze the evaluation set **now**: `data/test_heldout.jsonl` with **300 rows**:
  - 100 Hinglish
  - 60 Devanagari or mixed script
  - 60 decoy-heavy
  - 50 log or JSON lines
  - 30 hand-written "realistic" tickets that you and Tanishq type yourselves

  Commit it, and from then on never touch it or upload it anywhere.

### 9:00–11:30 PM: Adaption data build (follow the credit log)
- [ ] Setup: `pip install adaption==0.21.0`, set `ADAPTION_API_KEY`, then `client = Adaption()`.
- [ ] **Templates via Invent.** Ask Invent for realistic *templates* that use **slot tokens** instead of values, for example `Sir mera {AADHAAR} wala KYC fail, order {ORDER_ID} ka refund {UPI} pe bhejo — {NAME}`.
  - Cover these scenarios: KYC-failure tickets, refund disputes, bank SMS and OTP logs, call-centre notes, loan-collection notes, app/JSON logs, and prompts someone would paste into ChatGPT.
  - Mix the language: English, Hinglish, Devanagari, and mixed script.
  - Blueprint text: *"Use only slot tokens {AADHAAR} {PAN} {PHONE} {UPI} {ACCOUNT} {CARD} {OTP} {NAME} {ADDRESS} {EMAIL} {DOB} {ORDER_ID} {UTR} {UAN}. Never write real-looking numbers. Vary script and tone. Include decoys."*
  - Call: `client.datasets.invent(dataset_prompt=..., rows=200, training_type="instruction_dataset", estimate=True)`. Record the estimate. Then run a **200-row pilot** with an `idempotency_key`, read 30 rows yourself, and scale up to about 900 templates.
- [ ] **Fill the slots locally.** Fill each template 3 times with different fake values, giving about **2,500 rows with perfect labels**.
  - `prompt` = "List the personal data in this text as JSON:\n" + text.
  - `completion` = a JSON list such as `[{"type":"AADHAAR","text":"2341 2341 2346"}]`, or `[]` if there's nothing to list. Decoys are **never listed**.
  - Drop any row where an item's text isn't found exactly in the input, or where an ID fails its checksum.
- [ ] **Upload raw** so Adaption doesn't rewrite your labels: `client.datasets.upload_file("ml/train.jsonl", processing_mode="raw", column_mapping={"prompt":"prompt","completion":"completion"})`. Then call `get_evaluation(...)` and save the before/after quality score for the Adaption slide.
- [ ] **Launch AutoScientist by 11:30 PM at the latest** so it trains while you sleep:
  - Call: `client.autoscientist.create(dataset_id=..., model="Qwen/Qwen3.5-0.8B", training_method="instruction", data_format="instruction", column_mapping={"prompt":"prompt","completion":"completion"}, hyperparams={"training_type":"lora","batch_size":"max"}, max_iterations=2, idempotency_key="dpdp-sft-v1")`.
  - `data_format="instruction"` matters: raw datasets default to `chat`.
  - Get an estimate first and log it.
  - It needs at least 1,000 rows, and 0.8B is LoRA-only.
- [ ] **Serving dry run on the *base* model tonight.** Deploy the untrained base to Modal with transformers, so Saturday morning only has to swap in the adapter. Qwen3.5 is a new hybrid model with a vision part, so find serving problems early.

### 11:30 PM–12:30 AM: deploy v0
- [ ] `Dockerfile`, multi-stage:
  1. Python installs `requirements.txt` and copies `shield/` and `api/`. The web UI is **not** in this image; it's on Vercel.
  2. Add CORS: `allow_origins=[the Vercel URL, "http://localhost:5173"]`. Never use `"*"` with credentials.
  3. Run `uvicorn api.main:app --host 0.0.0.0 --port $PORT` (Render sets `PORT`).
- [ ] Connect **Vercel** to the repo (Root Directory `web`, env `VITE_API_URL` = the Render URL).
- [ ] Create a **Render free web service** from the GitHub repo (Docker). Check that `/api/health` and `/api/redact` (regex mode) work **on the live URL**. Send the URL to Tanishq.
- [ ] Merge PRs. **Sleep.**

---

## 3. Saturday

### 7:00–11:00 AM: baselines and eval harness (`ml/baselines.py`, `ml/eval.py`)
- [ ] **Presidio:** install `presidio-analyzer`, `presidio-anonymizer` and spaCy `en_core_web_lg`. The six India recognizers (Aadhaar, PAN, Voter, Passport, Vehicle, GSTIN) are **switched off by default**, so add them with `analyzer.registry.add_recognizer(...)` (snippet in the research notes). Presidio has no UPI, IFSC or Indian bank-account recognizer, so record that as N/A, not as a miss you count against it.
- [ ] **indic-pii:** `pip install indic-pii==0.1.1`, then `PIIDetector(use_ner=True, validate_aadhaar=True).detect(text)`. Match fields are `pii_type, value, start, end, confidence`. It has no Devanagari, card or OTP support.
- [ ] **OpenAI Privacy Filter:** `pipeline("token-classification", model="openai/privacy-filter")` on CPU. Map its 8 generic labels onto ours (account_number → ACCOUNT, private_person → NAME, private_address → ADDRESS, private_phone → PHONE, private_email → EMAIL, private_date → DOB, secret → OTP).
- [ ] **Base Qwen:** the same prompt as training, with no fine-tune.
- [ ] **Metrics, per label and overall:**
  - **Leak rate:** planted PII values still visible in the output.
  - **Over-redaction:** decoys masked by mistake.
  - **Fidelity:** non-PII characters left unchanged.
  - **Latency:** p50 and p95.
  - Write the results to `data/results.json`.
- [ ] Precompute the `/api/compare` results for every sample in `data/samples.json`, so the slow baselines never run live.

### 11:00 AM–3:00 PM: model serving
- [ ] Download the adapter: `with client.autoscientist.with_streaming_response.download(run.id) as r: r.stream_to_file("adapter.tgz")`. It contains `adapter_config.json` and `adapter_model.safetensors`. **Check `base_model_name_or_path` in `adapter_config.json`** to confirm the exact base repo.
- [ ] Merge with PEFT (`PeftModel.from_pretrained(base, adapter).merge_and_unload()`), then upload the merged model to a **free HF model repo** (model repos are free; only Spaces need PRO).
- [ ] **Model endpoint on Modal:** a small Modal app that loads the merged model when the container starts and exposes `POST /extract {text} → [{type,text}]`. Use `min_containers=1` only during judging windows to save credit. The API calls it through `MODEL_URL` with an **8 s timeout**, falling back to rules-only.
- [ ] `shield/model.py`:
  - Load the model once when the app starts.
  - `generate` with `max_new_tokens ≈ 128` and temperature 0. Short JSON output keeps it fast.
  - Parse the JSON and apply the **exact-match guard**: find each text in the input, re-check IDs with the validators, and drop anything that doesn't match.
  - Use an **8 s timeout**, falling back to rules-only.
  - **Merge logic:** rules win on structured IDs; the model decides NAME and ADDRESS, and settles any `ask` numbers.
- [ ] **Measure the latency on the live endpoint.** If a 200-character input takes more than about 5 s, try a GGUF Q8_0 with the llama.cpp server (`convert_hf_to_gguf.py` → `llama-quantize`). If that doesn't work within 1 hour, stay on transformers.

> **Hard deadline:** if there's still no usable adapter by **Sat 6:00 PM**, ship with rules plus the base model (few-shot prompted), say so honestly, and save the fine-tune for the semi-final round.

### 3:00–6:00 PM: evaluate the fine-tune
- [ ] Run `ml/eval.py` on all six systems and fill `data/results.json`.
- [ ] If the results are weak (for example, the fine-tune is worse than rules on NAME, or has high over-redaction), use the **one fix-up run**: add more decoys and more Devanagari rows, with an estimate first. Otherwise **save the credits** for the semi-final.

### 6:00–9:00 PM: gateway plus integration
- [ ] `api/gateway.py`, `POST /v1/chat/completions`:
  1. Mask every `messages[].content`.
  2. Force `stream=false`.
  3. Forward to `UPSTREAM_BASE_URL` with `UPSTREAM_API_KEY` from env vars (any OpenAI-compatible provider).
  4. Restore the placeholders in `choices[].message.content`.
  5. Return the response, adding an `x-obscura-india` header with the count of masked items.
- [ ] Add `GATEWAY_DEMO_MODE=true`: no upstream call, and a canned reply that echoes the placeholders. This way the demo never depends on someone else's API key or rate limit.
- [ ] Integrate with Tanishq's UI and test every page **on the deployed URL**.

### 9:00 PM–12:00 AM: publish (Adaption prize)
- [ ] Publish the **training dataset** (CC0 plus synthetic) to Hugging Face with `huggingface_hub`, and to **Kaggle** through the website or CLI. The SDK's `datasets.publish` returns 501, so don't use it. Write a dataset card covering sources, licenses, the "all IDs synthetic" note, and the label list.
- [ ] Upload the **LoRA adapter** and the merged model to HF, with a model card that includes the results table and limitations.
- [ ] Publish the **frozen test set separately** as the "Hinglish PII benchmark". We found no public one, so this is a contribution in its own right.
- [ ] README technical sections: architecture, how to run, results table, "How we used Adaption" (Invent, Blueprint, raw upload, AutoScientist, quality score, win rate, plus *our own* metrics), credit log, licenses, known limitations.

---

## 4. Sunday

| Time | Task |
|---|---|
| 7–10 AM | Fix bugs. Test the fallback (kill the model and confirm the UI still works). Rehearse a cold start (Render waking up plus Modal starting). |
| 10 AM–12 PM | **Feature freeze at 12:00.** Lock the final numbers in `data/results.json`. |
| 12–2 PM | Record the technical part of the video (about 40 s: the architecture and the results table). Give Tanishq the numbers for the slides. |
| 2–4 PM | Finish the README. Check the repo is public, the history starts after Fri 6 PM, and there are no secrets (`git log -p` grep for "key", "token"). |
| 4–5 PM | **Submit on Unstop** with Tanishq (aim for 5 PM). |
| 5–6 PM | Buffer. Post on LinkedIn/X tagging Adaption. Set up the keep-alive pinger. **No deploys after submitting.** |

---

## 5. What you give Tanishq for the deck and pitch
- The results table (6 systems × leak rate, over-redaction, fidelity, latency) and one sentence on where *we lose*. Honesty earns marks.
- An architecture diagram description: input → normalise → rules and validators → model (JSON list) → exact-match guard → merge → vault → masked output.
- Adaption numbers: rows generated, the quality score before and after, the AutoScientist win rate, and credits used.
- 3 Q&A answers:
  - **"Why not regex?"** It can't tell an Aadhaar from an order ID by context, and it can't find names or addresses.
  - **"Why not GPT?"** Sending raw text to a cloud model so it can find the personal data is itself the leak.
  - **"Real data?"** None. Everything is synthetic, and the names come from CC0 naamapadam.

## 6. Cut list (don't build these this weekend)
OCR/images · streaming in the gateway · user accounts and login · a database · Chrome extension · Tamil and Bengali (v2) · numbers written in words (v2) · installers or a signed .exe · anything that needs a GPU at demo time.

## 6b. Adaption credits: two accounts
- **Devesh's 1,250** pays for v1: Invent templates (pilot + main), the quality evaluation, the AutoScientist run, and at most one fix-up run.
- **Tanishq's 1,250 stays untouched** until the semi-final round. Then run the v2 data build and second fine-tune **from his account** (he logs in himself or creates his own API key; never commit keys).
- Log every estimate and actual cost in `ml/credit_log.md`. It goes in the README as proof of careful use.

## 7. If you're shortlisted (16 Dec 10 AM → 17 Dec 10 PM)
Second fine-tune with the reserve credits (more decoys, numbers in words, Tamil and Bengali), confidence scores, a `pip install obscura-india` logging filter, and a before/after table for the change note.
