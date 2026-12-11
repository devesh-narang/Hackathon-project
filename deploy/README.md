# Deploying DPDP-Shield

Three pieces, all on free tiers:

| Piece | Where | What |
|---|---|---|
| Web UI | Vercel | `web/` (Tanishq). `VITE_API_URL` = the Render URL. |
| API + rules engine | Render, free Docker web service | `Dockerfile`, `render.yaml` |
| Fine-tuned model | Modal | `deploy/modal_app.py`, `POST /extract` |

The API works without the model: if `MODEL_URL` is empty, down or slower than 8 s,
`mode:"finetuned"` returns the rules-only result with `fallback_used: true`.

## 1. API on Render

1. Push `main` to GitHub.
2. Render dashboard → **New → Blueprint** → pick the repo. Render reads `render.yaml` and creates
   `dpdp-shield-api` (Docker, free plan, health check `/api/health`).
3. Fill in the environment variables it asks for (all are optional; never commit values):

   | Variable | Value |
   |---|---|
   | `ALLOWED_ORIGINS` | `https://<your-app>.vercel.app,http://localhost:5173` (comma-separated; default is only `http://localhost:5173`) |
   | `MODEL_URL` | The Modal URL from step 2 below, without `/extract`. Empty = rules only. |
   | `UPSTREAM_BASE_URL` | An OpenAI-compatible base URL such as `https://api.openai.com/v1`. Empty = gateway demo mode. |
   | `UPSTREAM_API_KEY` | The upstream key. |
   | `GATEWAY_DEMO_MODE` | `true` to force demo mode even with an upstream set. |
   | `SHIELD_HMAC_KEY` | A long random string (for the `log_file` preset's tags). |

4. When it is live, check:

   ```powershell
   curl.exe https://<service>.onrender.com/api/health
   curl.exe -X POST https://<service>.onrender.com/api/redact -H "Content-Type: application/json" -d '{\"text\":\"aadhaar 2341 2341 2346\",\"mode\":\"regex\",\"preset\":\"ai_prompt\"}'
   ```

Build locally (if Docker is installed):

```powershell
docker build -t dpdp-shield-api .
docker run --rm -p 8000:8000 dpdp-shield-api
```

The image holds only `shield/`, `api/`, `shared/` and the data files the API serves
(`data/samples.json`, `data/results.json`, `data/compare_precomputed.json` when they exist).
`.dockerignore` keeps out `ml/`, `web/`, `desktop/`, tests, `.env` and `data/test_heldout.jsonl`.

## 2. Model on Modal

Needs the merged model (base `Qwen/Qwen3.5-2B` + the AutoScientist LoRA adapter, merged with
PEFT) uploaded to a Hugging Face model repo.

```powershell
pip install modal
modal setup                              # once: log in
$env:HF_MODEL_ID = "<hf-user>/<merged-model-repo>"
# Only for a private repo: create a Modal secret holding HF_TOKEN, then name it here.
# modal secret create huggingface HF_TOKEN=<token>
# $env:MODAL_HF_SECRET = "huggingface"
modal deploy deploy/modal_app.py         # run from the repo root (it bundles shield/)
```

Modal prints the app URL, for example `https://<workspace>--dpdp-shield-model-extractor-web.modal.run`.
Set that (without `/extract`) as `MODEL_URL` on Render. Test it:

```powershell
curl.exe -X POST https://<modal-url>/extract -H "Content-Type: application/json" -d '{\"text\":\"naam Sita Sharma, aadhaar 2341 2341 2346\"}'
```

Settings in `deploy/modal_app.py`:

- CPU only: 4 cores, 8 GB, temperature 0 (greedy), `max_new_tokens` 128, the training prompt
  `"List the personal data in this text as JSON:\n" + text`.
- `PROMPT_FORMAT=chat` (default) wraps that prompt in the tokenizer's chat template with
  thinking off; `PROMPT_FORMAT=raw` sends it as plain text. **Check which one matches how
  AutoScientist formatted the training rows**, and set it before `modal deploy`.
- `MIN_CONTAINERS=1` before `modal deploy` keeps one container warm (no cold start, but it uses
  credit all the time). Use it only during judging windows; redeploy with `0` afterwards.
- The first request after idle waits for the container to start and load the model, which can
  take longer than the API's 8 s timeout. That request falls back to rules; send one warm-up
  request before a demo.

## 3. Keep-alive (UptimeRobot)

Render's free service sleeps after 15 minutes idle and takes about a minute to wake.

1. Sign up at uptimerobot.com (free).
2. **Add New Monitor** → type **HTTP(s)** → URL `https://<service>.onrender.com/api/health`
   → interval **10 minutes** (the free plan's 5 minutes also works).
3. Save. One always-on free service fits in Render's 750 free hours a month.

cron-job.org works the same way if UptimeRobot is unavailable.
