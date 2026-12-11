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

One example response per endpoint lives in `shared/examples/`. The stub API in `api/main.py` serves these files at the paths above. `web/src/mock/*.json` can be copied from them.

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

`action` on a span: `masked` is replaced in `masked_text`; `kept` looks like PII but is left in place (for example an order ID that passes the Aadhaar checksum); `ask` means the rules could not decide.

All values in the examples are synthetic. The Aadhaar numbers are Verhoeff-valid fakes.
