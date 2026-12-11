## API contract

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

## Example responses (added with the stub API; the block above is the contract)

One example response per endpoint lives in `shared/examples/`. `api/main.py` serves these files for every endpoint that is still a stub (all except `/api/redact` and `/api/restore`, which now run the real rules engine). `web/src/mock/*.json` can be copied from them.

| Endpoint | Example file | Note |
|---|---|---|
| `GET /api/health` | `health.json` | |
| `GET /api/samples` | `samples.json` | 5 samples: Hinglish KYC ticket, bank SMS log line, Devanagari complaint, order-ID-vs-Aadhaar, loan collection note |
| `POST /api/redact` | `redact.json` | The response for `samples[0].text` with `mode:"finetuned"`, `preset:"ai_prompt"`. Span offsets index into that text. |
| `POST /api/redact` | `redact_fallback.json` | Same input when the model was unavailable: `fallback_used:true`, rules-only spans, no NAME. Show a "rules-only" badge, not an error. |
| `POST /api/restore` | `restore.json` | The response for `redact.json`'s `masked_text` and `vault_id`. |
| `POST /api/compare` | `compare.json` | Illustrative outputs for `samples[0]`. **Not real results from those systems.** |
| `GET /api/metrics` | `metrics.json` | **Placeholder:** all numbers are `null` and `is_placeholder` is `true`, until `ml/eval.py` writes real ones to `data/results.json`. |
| `POST /v1/chat/completions` | `chat_completions.json` | Standard OpenAI response. The real gateway also sends an `x-dpdp-shield: <count of masked items>` header. |
| `GET /v1/models` | `models.json` | |

`action` on a span: `masked` is replaced in `masked_text`; `kept` looks like PII but is left in place (for example an order ID that passes the Aadhaar checksum, or an IFSC code); `ask` means the rules could not decide. **An `ask` span is masked in `masked_text` too** (fail safe) until the model or the user decides.

All values in the examples are synthetic. The Aadhaar numbers are Verhoeff-valid fakes.

### Behaviour of the real engine (`/api/redact`, `/api/restore`)

- `preset:"ai_prompt"` writes `[TYPE_N]` and returns a `vault_id`. The same value always gets the same placeholder (`2341 2341 2346` and `234123412346` are one value). Restore puts back the first spelling seen. A vault lives 30 minutes in memory.
- `preset:"support_screen"` and `preset:"log_file"` keep **no vault**, so `vault_id` is **`null`** (a string only for `ai_prompt`). `support_screen`: Aadhaar `XXXX XXXX 2346`, card and account keep the last 4 digits, everything else `[TYPE]`. `log_file`: `[TYPE:abcd]`, where `abcd` is a keyed hash of the value (the same value gives the same tag).
- `mode:"finetuned"` currently runs the rules and returns `fallback_used:true`.
- Labels the rules engine can return, beyond the fixed list in AGENTS.md section 5: `CVV` and `EXPIRY` (card details found next to a `cvv` / `exp` keyword), plus `IFSC` (always `kept`).
- `POST /api/restore` with an unknown or expired `vault_id` returns HTTP 404 and `{error:{code:"vault_not_found", message}}`.
