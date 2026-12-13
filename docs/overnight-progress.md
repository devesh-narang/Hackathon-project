# Overnight progress

Unattended run, started 2026-12-11. Resume from the first unticked item.
Each phase's hash is written here after its commit, so this file is committed with the
*next* phase (and finally with Phase 8).

Tests: `.venv/Scripts/python -m pytest tests --ignore=tests/test_adaption_offline.py`
Baseline before Phase 1: 330 passed.

- [x] Phase 1: desktop headless core (desktop/core.py, tests/test_desktop_core.py) — 06322e8, pushed. 30 new tests, 360 total pass.
- [x] Phase 2: desktop tray app (desktop/app.py, desktop/requirements.txt, .gitignore) — ca40ac3, pushed. 11 more tests (371 total). `--selftest` prints OK.
- [x] Phase 3: desktop docs and build (desktop/README.md, desktop/build.ps1) — 64b815d, pushed. PyInstaller 6.22.3 build OK (~25 s, 67 MB folder); the built exe's `--selftest` prints OK.
- [x] Phase 4: model client in the engine (shield/model.py, shield/engine.py, tests/test_model_client.py) — 4908a4f, pushed. 41 new tests (412 total).
- [x] Phase 5: OpenAI-compatible gateway (api/gateway.py, api/main.py, tests/test_gateway.py) — b08f169, pushed. 18 new tests (430 total).
- [x] Phase 6: deploy files (Dockerfile, .dockerignore, render.yaml, deploy/) — ce1b609, pushed. 7 new tests (437 total). Docker not installed: image not built (see notes).
- [x] Phase 7: baselines and eval harness (ml/eval.py, ml/baselines.py, requirements-eval.txt, data/results.json) — 16d8f02, pushed. 18 new tests (455 total). Full eval ran in 1m33s.
- [x] Phase 8: wrap-up (docs/overnight-desktop-log.md) — committed locally as 5b346dd plus a follow-up note. **Push failed** (DNS: could not resolve github.com), twice; not retried with pull/force. Run `git push origin main`.

## Decisions and notes

- Python: the repo's `.venv` (3.11.18); system Python is 3.14 and is not used.
- Desktop uses ONE session vault (30 min from creation, not sliding) so placeholders from several masks restore together; per-mask vaults would give two different `[AADHAAR_1]`s.
- "Pause 10 min" pauses only the clipboard guard; the hotkeys are explicit actions and keep working.
- Preset/guard changes from the tray menu are runtime-only (not written back to config.json).
- Hotkeys use `trigger_on_release=True` and wait for Ctrl/Alt to be released, so our Ctrl+C is not sent as Ctrl+Alt+C.
- Extra toasts beyond the spec: "Masked: ...", "Restored N value(s)", "No personal data found", "Nothing to restore".
- `use_model` / `model_url` in config are read but not used yet: the desktop runs rules only.
- Model client uses stdlib urllib in a worker thread with a hard 8 s total deadline (urllib's own timeout is per socket op). No API key header: MODEL_URL is assumed to be an open Modal endpoint.
- finetuned mode: unusable model output (not a JSON list) counts as a fallback (fallback_used=true), per AGENTS.md rule 14; `parse_items` itself returns [] for bad JSON.
- Merge: an "ask" rule span overlapped by any model span becomes masked with source="model". Model NAME/ADDRESS/DOB that fully contains rule spans replaces them (whole address hidden). Model structured IDs the rules missed are added if they pass validators and overlap nothing. Kept decoys stay kept.
- Exact-match guard also rejects matches glued inside a longer word ("Ram" in "Program"), including Devanagari vowel signs.
- Gateway masks with the rules only (regex), one in-memory vault per request (dropped after the response), so a value gets the same placeholder across all messages. Counts hidden spans (masked + ask) for x-obscura-india. Upstream errors become 502 {error:{code,message}} without passing on the upstream body. Upstream timeout 60 s. GET /v1/models proxies the upstream when not in demo mode.
- The gateway uses stdlib urllib (httpx is only a dev dependency), so requirements.txt is unchanged.
- Docker is not installed on this machine, so the image was NOT built. Instead the API was smoke-tested (health, redact, gateway) from a scratch copy holding only the files the image copies.
- New env vars ALLOWED_ORIGINS, HF_MODEL_ID, PROMPT_FORMAT, MODAL_HF_SECRET, MIN_CONTAINERS are NOT in .env.example: that file was outside every phase's allowed paths. Devesh should add the names.
- Modal app uses @modal.asgi_app (FastAPI with POST /extract) so MODEL_URL + "/extract" works; checked import-clean in a separate scratch venv with modal 1.7.0 (the shared .venv was left alone because the ml/ session uses it). Pins: torch 2.15.0 (CPU index), transformers 5.27.1, accelerate 1.16.0. PROMPT_FORMAT defaults to "chat" (chat template, thinking off): unverified against how AutoScientist formatted training rows.
- CORS never allows credentials, so a "*" in ALLOWED_ORIGINS cannot expose cookies.
- Eval baselines installed in a SEPARATE venv (scratchpad evalvenv, Python 3.11.18) so torch/transformers/spaCy could not move the versions the ml/ session's .venv uses. requirements-eval.txt explains how to recreate it as .venv-eval.
- data/samples.json does not exist, so the /api/compare precomputation used shared/examples/samples.json (what /api/samples serves): 5 samples.
- /api/metrics still serves shared/examples/metrics.json (placeholder); pointing it at data/results.json needs an api/main.py change outside Phase 7's paths. Same for /api/compare and data/compare_precomputed.json.
- Metric choices: leak = any letter/digit of a planted value left uncovered (label-agnostic); over-redaction = any letter/digit of a decoy covered; fidelity = non-entity chars not covered. Presidio LOCATION and indic-pii LOC/GPE are mapped to ADDRESS (closest they have). Presidio run with default threshold, restricted to the relevant entity types. Privacy-filter spans rebuilt from BIOES tags (the pipeline's "simple" aggregation splits names).
