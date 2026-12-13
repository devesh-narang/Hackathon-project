# Deploying obscura-india

Live: **https://obscura-india.onrender.com**: the playground at `/`, the API at
`/api/...` and `/v1/...`, and the API docs at `/docs`.

Two services, both on free tiers or credit:

| Piece | Where | What |
|---|---|---|
| Web UI + API + rules engine | Render, free Docker web service | `Dockerfile` (builds `web/` and serves it at `/`), `render.yaml` |
| Fine-tuned model | Modal | `deploy/modal_app.py`, `POST /extract` |

A separate Vercel deploy of `web/` is optional (section 4).

The API works without the model: if `MODEL_URL` is empty, down or slower than 8 s,
`mode:"finetuned"` returns the rules-only result with `fallback_used: true`.

## 1. API and web UI on Render

The live service, `obscura-india` (URL above), was created by hand on 12 Dec (**New → Web
Service** → the repo → language **Docker**, Free instance, Singapore), not from the Blueprint, so
`render.yaml` does not drive it. Keep its dashboard settings in line with that file: in
**Settings**, the language is Docker and the **Health Check Path** is `/api/live`. Every push to
`main` redeploys it.

An older service from before the rename (its address still has the old project name) runs the
same code and also redeploys on every push. Render cannot rename an `onrender.com` address, which
is why this one exists. Nothing keeps the older one awake, so after 15 idle minutes its next visit
waits about a minute. Suspend or delete it in the Render dashboard once it is not needed.

To create a new one instead:

1. Push `main` to GitHub.
2. Render dashboard → **New → Blueprint** → pick the repo. Render reads `render.yaml` and creates
   `obscura-india` (Docker, free plan, health check `/api/live`).
3. Fill in the environment variables it asks for (all are optional; never commit values):

   | Variable | Value |
   |---|---|
   | `ALLOWED_ORIGINS` | Only for a page on another site, such as a Vercel deploy: `https://<your-app>.vercel.app,http://localhost:5173` (comma-separated; default is only `http://localhost:5173`). The page served at `/` needs nothing here. |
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
docker build -t obscura-india .
docker run --rm -p 8000:8000 obscura-india
```

The image holds only `shield/`, `api/`, `shared/`, the data files the API serves
(`data/samples.json`, `data/results.json`, `data/compare_precomputed.json` when they exist) and
the built playground in `web/dist`. The Dockerfile's first stage builds `web/` with Node 24
(`npm ci`, `npm run build`) and only the output is copied into the final image, with no Node in it.
`VITE_API_URL` is not set for that build, so the page calls `/api/...` on the server it came
from. `.dockerignore` keeps out `ml/`, `desktop/`, tests, `.env`, `web/node_modules`, `web/dist`
and `data/test_heldout.jsonl`.

## 2. Model on Modal

The endpoint serves the public base model `Qwen/Qwen3.5-2B` plus the LoRA adapter that
AutoScientist trained, merged at start-up. The adapter lives in the Modal volume
`dpdp-shield-adapters`; the base weights are cached in `dpdp-shield-hf-cache`.

```powershell
pip install modal                        # a separate venv is fine (.venv-modal, ignored by git)
modal setup                              # once: log in

# 1. Download the adapter of a finished run (ml/run_id.txt, or --v2 for ml/run_id_v2.txt)
python -m ml.download_adapter            # -> ml/raw/adapter_<run id>/

# 2. Upload it to the volume under a short name (v1, v2, ...)
modal volume put dpdp-shield-adapters ml/raw/adapter_<run id>/ /v1
#    In Git Bash, set MSYS_NO_PATHCONV=1 first, or "/v1" is rewritten into a Windows path.

# 3. Deploy (run from the repo root: the image bundles shield/)
$env:HF_MODEL_ID = "Qwen/Qwen3.5-2B"
$env:PROMPT_FORMAT = "chat"              # AutoScientist trained with the chat template
$env:MODAL_GPU = "L4"
$env:MODAL_ADAPTER = "v1"                # the folder name used in step 2
$env:MIN_CONTAINERS = "0"
modal deploy deploy/modal_app.py
```

Modal prints the URL, for example
`https://<workspace>--dpdp-shield-model-extractor-web.us-east.modal.run`. Set it (without
`/extract`) as `MODEL_URL` on Render. Switching to another adapter is steps 2 and 3 with a new
name; the URL stays the same. The start-up log line `adapter v1: LoRA on 96 modules, merging`
confirms the adapter attached (the app refuses to start if it attaches to nothing).

Test it:

```powershell
curl.exe -X POST https://<modal-url>/extract -H "Content-Type: application/json" -d '{\"text\":\"naam Sita Sharma, aadhaar 2341 2341 2346\"}'
```

Settings in `deploy/modal_app.py`:

- **GPU (`MODAL_GPU=L4`).** Measured 12 Dec: CPU (4 cores, float32) takes about 0.4 s per
  generated token, far over the API's 8 s timeout; an L4 (bfloat16) about 0.04–0.06 s, so
  2–6 s per warm request. Billed only while a container is up.
- Temperature 0 (greedy), `max_new_tokens` 128, the training prompt
  `"List the personal data in this text as JSON:\n" + text` in the chat template, thinking off.
- At most 2 containers (`max_containers`), to bound spend if many requests arrive at once.
- `MIN_CONTAINERS=1` keeps one container warm (no cold start, but it bills about an L4-hour
  every hour). Use it only during a judging window; redeploy with `0` afterwards.
- The endpoint scales to zero 5 minutes after its last request. A cold start takes about 25 s
  (weights come from the `dpdp-shield-hf-cache` volume; the first start after a deploy fills it
  and takes about 100 s). Opening the web page wakes it: the page calls `/api/health`, which
  starts the model in the background (once per page load; the navbar's repeating status check
  uses `/api/live`). Until it is up, requests answer from the rules with `fallback_used: true`.
  Before a demo, open the page about 30 s early, or warm it with the command below.

### Keep the model warm only when you ask (`deploy/keep_warm.py`)

By default the model sleeps when idle and costs nothing. For a live demo or a judging slot,
keep one copy warm for a few hours; it switches itself off afterwards (one warm L4 is about
$0.80/hour, so a forgotten "on" can't keep billing):

```
modal run deploy/keep_warm.py::warm --hours 2    # warm now, off again in 2 hours (max 12)
modal run deploy/keep_warm.py::warm --hours 0    # off now
```

A scheduled job in the same Modal app (`dpdp-shield-keep-warm`) re-checks the end time every
15 minutes and sets `min_containers` back to 0 once it has passed. Nothing runs on a laptop.
Until 12 Dec this job kept the model warm for a fixed 79-hour judging window (about $60-65);
it was replaced to keep the project within budget. Cost notes: `PROBLEMS.md` item 6.

**Cost guard:** in Modal's dashboard (Settings → Usage & Billing) set the monthly **spend limit**
to $0. Modal then stops any workload that would be charged beyond the free monthly credit, and
the API falls back to rules-only instead of billing you.

**Never poll `/api/health` on a timer.** Each call wakes the model, so a page or monitor that
calls it every few seconds keeps a GPU running for as long as it is open (on 12 Dec a 5-second
status check in the navbar did exactly that, about $1/hour). Use `/api/live` for repeating checks.

## 3. Keep-alive for Render

Render's free service sleeps after 15 minutes idle and takes about a minute to wake. The page
itself is served by Render, so a sleeping service means a visitor waits that minute for the page.

**Already done (12 Dec):** the same Modal app (`deploy/keep_warm.py`, function `ping_render`)
fetches `https://obscura-india.onrender.com/api/live` every 10 minutes until
**20 Dec 24:00 IST** (the live-link deadline), then stops by itself. It is a tiny CPU job, so it
costs almost nothing. Change the address with `RENDER_URL` and the end with `PING_UNTIL`.

UptimeRobot is a backup if Modal is ever unavailable:

1. Sign up at uptimerobot.com (free).
2. **Add New Monitor** → type **HTTP(s)** → URL `https://<service>.onrender.com/api/live`
   (**not** `/api/health`: every call to it wakes the GPU model, so a monitor would keep it
   running and billing all day)
   → interval **10 minutes** (the free plan's 5 minutes also works).
3. Save. One always-on free service fits in Render's 750 free hours a month.

cron-job.org works the same way if UptimeRobot is unavailable.

## 4. Optional: the web UI on Vercel as well

Not needed for the live link. A static copy on Vercel loads instantly even while Render sleeps.

1. Vercel → **Add New → Project** → the repo. **Root Directory** `web`, framework **Vite**.
2. Environment variable `VITE_API_URL` = `https://obscura-india.onrender.com`.
3. On Render, set `ALLOWED_ORIGINS` to the Vercel URL plus `http://localhost:5173`, or the
   browser blocks the page's API calls.

`dpdp-shield.vercel.app` already belongs to another company's product, so pick another project
name.
