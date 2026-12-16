## API contract

```
GET  /api/live        → {status:"ok"}   (liveness for Render's health check; no side effects)
GET  /api/health      → {status:"ok", model_loaded:bool, engine_version:str, model_status:"off"|"asleep"|"waking"|"ready"}
GET  /api/samples     → [{id, title, text, tags:["hinglish","decoy",...]}]
POST /api/redact      body {text:str (≤4000 chars), mode:"regex"|"finetuned", preset:"ai_prompt"|"support_screen"|"log_file"}
                      → {masked_text, spans:[{start,end,label,source:"rule"|"model",confidence,action:"masked"|"kept"|"ask"}],
                         vault_id, latency_ms, fallback_used:bool}
POST /api/restore     body {text (≤50,000 chars), vault_id} → {restored_text, replaced:int, reply_check:{placeholders_total:int, placeholders_used:int, unused:[str], unknown:[str], new_values:[{label,start,end}]}}
POST /api/compare     body {text} or {sample_id} → {sample_id:str|null, results:{regex|presidio|indic_pii|privacy_filter|base_qwen|finetuned:
                         {masked_text, spans, latency_ms} | null}}   (precomputed for the samples, live only for regex + finetuned;
                         null = that system was not run for this input)
GET  /api/metrics     → contents of data/results.json (the results table for the leak-meter chart)
POST /v1/chat/completions  OpenAI-compatible gateway (non-streaming) → masks messages, forwards, restores the reply
GET  /v1/models
```
Errors: `{error:{code, message}}` with HTTP 4xx/5xx. The API **never** returns a 500 for a demo sample.

---

## Example responses (added with the stub API; the block above is the contract)

One example response per endpoint lives in `shared/examples/`. `/api/health` and `/api/samples` serve these files. `/api/redact`, `/api/restore`, `/api/compare` and `/api/metrics` serve real data (see the section below); `compare.json` and `metrics.json` are now only shape examples and the fallback if a data file is missing. `web/src/mock/*.json` can be copied from them.

| Endpoint | Example file | Note |
|---|---|---|
| `GET /api/health` | `health.json` | |
| `GET /api/samples` | `samples.json` | 5 samples: Hinglish KYC ticket, bank SMS log line, Devanagari complaint, order-ID-vs-Aadhaar, loan collection note |
| `POST /api/redact` | `redact.json` | The response for `samples[0].text` with `mode:"finetuned"`, `preset:"ai_prompt"`. Span offsets index into that text. |
| `POST /api/redact` | `redact_fallback.json` | Same input when the model was unavailable: `fallback_used:true`, rules-only spans, no NAME. Show a "rules-only" badge, not an error. |
| `POST /api/restore` | `restore.json` | The response for `redact.json`'s `masked_text` and `vault_id`. |
| `POST /api/compare` | `compare.json` | Illustrative outputs for `samples[0]`. **Not real results from those systems.** |
| `GET /api/metrics` | `metrics.json` | **Placeholder:** all numbers are `null` and `is_placeholder` is `true`, until `ml/eval.py` writes real ones to `data/results.json`. |
| `POST /v1/chat/completions` | `chat_completions.json` | Standard OpenAI response. The real gateway also sends an `x-obscura-india: <count of masked items>` header. |
| `GET /v1/models` | `models.json` | |

`action` on a span: `masked` is replaced in `masked_text`; `kept` looks like PII but is left in place (for example an order ID that passes the Aadhaar checksum, or an IFSC code); `ask` means the rules could not decide. **An `ask` span is masked in `masked_text` too** (fail safe) until the model or the user decides. Since 12 Dec the rules also return `ask` for a 12-digit number that fails the Aadhaar checksum but sits next to an Aadhaar word (a typo), and for `name@handle` with a UPI handle they don't know.

All values in the examples are synthetic. The Aadhaar numbers are Verhoeff-valid fakes.

### Behaviour of the real engine (`/api/redact`, `/api/restore`)

- `preset:"ai_prompt"` writes `[TYPE_N]` and returns a `vault_id`. The same value always gets the same placeholder (`2341 2341 2346` and `234123412346` are one value). Restore puts back the first spelling seen. A vault lives 30 minutes in memory.
- `preset:"support_screen"` and `preset:"log_file"` keep **no vault**, so `vault_id` is **`null`** (a string only for `ai_prompt`). `support_screen`: Aadhaar `XXXX XXXX 2346`, card and account keep the last 4 digits, everything else `[TYPE]`. `log_file`: `[TYPE:abcd]`, where `abcd` is a keyed hash of the value (the same value gives the same tag).
- `mode:"finetuned"` asks the fine-tuned model (on Modal) and merges its answer with the rules. If the model is not configured, is still waking up, takes longer than 8 s or answers with something unusable, the rules answer alone and `fallback_used` is `true`.
- Labels the rules engine can return, beyond the fixed list in AGENTS.md section 5: `API_KEY` (since 16 Dec: API keys and secret tokens, found by rules only: provider formats such as AWS, GitHub, Slack, Google, OpenAI, Anthropic and Stripe secret keys; JWTs, private-key blocks and Basic credentials that decode correctly; and a random-looking value next to a name such as `api_key`, `secret` or `Bearer`. Only the secret is spanned, always `masked`; the placeholder is `[API_KEY_N]`; keys are case-sensitive in the vault), `CVV` and `EXPIRY` (card details found next to a `cvv` / `exp` keyword), plus `IFSC` (always `kept`). `GSTIN` is also returned (since 16 Dec): a 15-character GST number with a valid PAN inside; a correct check character is `masked`, a mistyped one is `ask`. Also returned since 16 Dec, all `masked`: `PASSPORT` and `VOTER_ID` (only next to the word passport / voter / EPIC, in English or Devanagari), `DL` (driving licence: real state code, year, serial), `VEHICLE` (plate with a real state code, or the `BH` series) and `DOB` (a date only when a birth word such as DOB, born or जन्मतिथि sits within a few words of it; the one nearest the word).
- `restore` also accepts a placeholder the AI has rewritten, as long as it names a placeholder in that vault: any case (`[aadhaar_1]`), a space or dash for the underscore (`[AADHAAR 1]`), markdown-escaped brackets (`\[AADHAAR\_1\]`), or `AADHAAR_1` without brackets.
- `reply_check` (since 16 Dec, additive: the two old fields are unchanged) says what the AI's reply did with the placeholders, and never contains a value. `unused`: placeholders from this vault that the reply never mentions (a notice, the AI may have left them out on purpose). `unknown`: placeholders in the reply that this vault never issued, such as `[AADHAAR_9]`; they are left as they are. `new_values`: personal-data-looking values in the reply that are not placeholders (a phone number the AI made up, an ID copied from elsewhere), each as `{label, start, end}` with offsets in the reply as sent, never the value. Values the rules decided to keep (an order id next to "order") are not listed. The page shows these as plain notes under the restored text.
- `POST /api/restore` with an unknown or expired `vault_id` returns HTTP 404 and `{error:{code:"vault_not_found", message}}`.

### `/api/compare` and `/api/metrics` (real data, 12 Dec)

- **`/api/metrics`** returns `data/results.json` exactly as `ml/eval.py` wrote it. Each system has
  `status` (`"ok"` or `"not_run"`) and `is_placeholder`; a `not_run` system has `null` numbers. Extra
  fields (`leak_rate_all_labels`, `entities_scored`, `decoys`, `errors`, `per_label`, `metric_notes`)
  may be shown or ignored.
- `extra_systems` holds results that are not one of the six systems: `finetuned_model_only` (the
  model without the rules) and other model versions such as `finetuned_v2` /
  `finetuned_model_only_v2`. The live model's entries carry `model_version` (`"v1"`). The UI can
  ignore `extra_systems`.
- **`/api/compare`** with `sample_id`: `presidio`, `indic_pii` and `privacy_filter` come from
  `data/compare_precomputed.json`; `regex` and `finetuned` run live. With free `text`: only `regex`
  and `finetuned` run, and the other four are **`null`**. `base_qwen` (the untrained model) is stored
  for the samples; it usually masks nothing, because it does not answer in the required format.
  Show a `null` system as "not run", not as an error.
- Baseline spans keep the **tool's own labels** where it has no match in ours (indic-pii returns
  `ORG`). Give an unknown label a neutral colour. Live systems use only our labels.

### `/api/health` and the model wake-up (12 Dec)

- The model endpoint sleeps when idle; a cold start takes about 25 s. **Each call to `/api/health`
  wakes it in the background** (the call itself returns at once), so poll it when the page loads.
- `model_status`: `off` (no model configured), `asleep`, `waking` (a cold start is under way) or
  `ready`. `model_loaded` is `true` only when `ready`.
- While `waking`, `mode:"finetuned"` answers immediately from the rules with `fallback_used:true`
  (no 8 s wait). A UI can show "model warming up" from `model_status` and retry once it is `ready`.
- `GET /api/health?keep=1` is the keep-alive for a page that is open and in use (the web page sends
  it every 90 s while the tab is visible and was touched in the last 2 min). It also re-pings a
  model that is already `ready` so its 5-minute idle clock restarts; when the page closes the pings
  stop and the GPU sleeps about 5 minutes later.
- Point uptime monitors and Render's health check at **`/api/live`**, never `/api/health`: periodic
  probes of `/api/health` would keep the GPU running (and billing) all the time.

### The playground is served by the API (12 Dec)

- The deployed service, **https://obscura-india.onrender.com**, serves the built
  playground (`web/dist`, built from `web/` inside the Docker image) at `/`. The API paths above
  are unchanged, and unknown `/api/...` or `/v1/...` paths are still JSON 404s.
- That build has no `VITE_API_URL`, so the page calls `/api/...` on the same server: no CORS
  setting needed. Locally nothing changes: `npm run dev` proxies `/api` to `localhost:8000`.
- A separate Vercel deploy still works (`VITE_API_URL` = the Render URL, and the Vercel URL in
  `ALLOWED_ORIGINS` on Render). See `deploy/README.md` section 4.
