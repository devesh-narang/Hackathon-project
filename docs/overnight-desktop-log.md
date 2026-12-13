# Overnight log: 11–12 Dec 2026

An unattended Claude Code run worked through 8 phases in order. Each phase got one path-limited
commit (`git add <paths>` then `git commit -- <paths>`), and each commit was pushed to `origin main`.
Phases 1–7 pushed fine. **The final "docs: overnight log" commits did not push**: `git push` failed
with "Could not resolve host: github.com" (the network dropped). They are committed locally.
Run `git push origin main` in the morning. Nothing in `ml/` (other than the two new files), `web/`, `AGENTS.md`,
`.env`, `.env.example`, `data/test_heldout.jsonl` or `tests/test_adaption_offline.py` was
touched. The other session's uncommitted `ml/` changes are still uncommitted and still in the
working tree.

Short decision notes are in [`overnight-progress.md`](overnight-progress.md).

## Things Devesh must check in the morning (top 5)

1. **Wire `/api/metrics` and `/api/compare` to the new files.** `data/results.json` and
   `data/compare_precomputed.json` exist and hold real numbers, but `api/main.py` still serves the
   placeholder examples from `shared/examples/`. I didn't change it because it wasn't in Phase 7's
   allowed paths. The shape of `data/results.json` adds fields (`status`, `na_labels`,
   `per_slice`, `leak_rate_all_labels`, `n`, `na`) to `metrics.json`'s shape and changes no
   existing key. Tell Tanishq about the extra fields.
2. **Add the new env var names to `.env.example`:** `ALLOWED_ORIGINS`, `HF_MODEL_ID`,
   `PROMPT_FORMAT`, `MODAL_HF_SECRET`, `MIN_CONTAINERS`. AGENTS.md requires it, but that file
   wasn't in any phase's allowed paths.
3. **Docker was not tested.** Docker isn't installed on this machine. The image was never built.
   I smoke-tested the API from a copy of exactly the files the Dockerfile copies (health, redact
   and gateway all returned 200). Run `docker build .` once, or let Render build it.
4. **Modal prompt format.** `deploy/modal_app.py` wraps the training prompt in the chat template
   (`PROMPT_FORMAT=chat`, thinking off). Check how AutoScientist formatted the instruction rows
   (`original_prompt`/`original_completion`). If it trained on the raw prompt, deploy with
   `PROMPT_FORMAT=raw`. Neither was tested against a real adapter.
5. **Try the tray app by hand.** Run `python -m desktop.app` and go through the checklist in
   `desktop/README.md` (Notepad, ChatGPT in Chrome, VS Code, WhatsApp Web). Only the logic was
   tested, with a fake clipboard and keyboard. The real hotkeys and toasts were not exercised,
   because they would have blocked or needed a screen. Also check that `keyboard`'s suppression
   works without admin rights on your machine.

## What was built

| Phase | Commit | What | Tests |
|---|---|---|---|
| 1 | `06322e8` | `desktop/core.py`: `mask_text`, `restore_text`, `detect`, `load_config`. One in-memory session vault with a 30-min TTL and an injectable clock | +30 |
| 2 | `ca40ac3` | `desktop/app.py`: tray icon (shield drawn with Pillow), mask/restore hotkeys, clipboard guard, menu, `--selftest`. Adds `desktop/requirements.txt` and `.gitignore` entries | +11 |
| 3 | `64b815d` | `desktop/README.md` (with the manual test checklist) and `desktop/build.ps1` (PyInstaller, one folder) | 0 |
| 4 | `4908a4f` | `shield/model.py`: HTTP client for `MODEL_URL` `/extract`, defensive parsing, exact-match guard, validators. `engine.redact(mode="finetuned")` merges model and rule spans and falls back | +41 |
| 5 | `b08f169` | `api/gateway.py`: `POST /v1/chat/completions` and `GET /v1/models`, with demo mode, the `x-obscura-india` header and clean 502s | +18 |
| 6 | `ce1b609` | `Dockerfile` (multi-stage), `.dockerignore`, `render.yaml`, CORS from `ALLOWED_ORIGINS`, `deploy/modal_app.py`, `deploy/README.md` (Render, Modal, UptimeRobot) | +7 |
| 7 | `16d8f02` | `ml/baselines.py`, `ml/eval.py`, `requirements-eval.txt`, first `data/results.json`, `data/compare_precomputed.json` | +18 |
| 8 | this commit | This log and the final progress file | 0 |

Test count: **330 → 455**, all passing:

```
pytest tests --ignore=tests/test_adaption_offline.py
```

`ruff check` passes on every new or changed file.

## First evaluation results

These come from `ml/eval.py` on `data/test_heldout.jsonl`: 300 rows, 698 planted values and
324 decoys. It ran on CPU on this laptop.

| System | Leak rate (N/A labels excluded) | Leak rate, all labels | Over-redaction | Fidelity | p50 / p95 ms |
|---|---|---|---|---|---|
| regex (ours, rules only) | 0.052 | 0.4255 | 0.0833 | 0.9866 | 0.07 / 0.12 |
| Presidio + India recognizers | 0.2553 | 0.3381 | 0.5494 | 0.8018 | 8.59 / 12.09 |
| indic-pii 0.1.1 | 0.3317 | 0.3868 | 0.4815 | 0.7862 | 5.19 / 7.86 |
| OpenAI Privacy Filter | 0.1102 | 0.1203 | 0.8827 | 0.809 | 231.28 / 316.89 |
| base_qwen | not run | | | | |
| finetuned | not run | | | | |

How to read the table honestly:

- The rules engine has **no recognizer for NAME, ADDRESS or DOB**. Its 0.052 leak rate covers
  only the labels it has. Counting every planted value, it leaks **0.4255**, the worst of the
  four, because names and addresses are about a third of the set. The privacy filter leaks the
  least overall (0.1203). It is also the slowest system and masks **88%** of the decoys.
- Rules per label: AADHAAR, PAN, EMAIL, UPI, CARD and CVV all leak 0.000. ACCOUNT leaks 0.357,
  the weakest label. OTP leaks 0.111.
- Rules leak rate per slice: decoy_heavy 0.000, hinglish 0.039, handwritten 0.036,
  devanagari_mixed 0.061, logs_json 0.103. The rules over-redact the most on devanagari_mixed
  (0.318).
- For both Presidio and indic-pii, the devanagari_mixed slice has the highest leak rate
  (0.52 and 0.63).
- Leak rate for NAME: Presidio 0.390, indic-pii 0.379, privacy filter 0.158.
- Leak rate for ADDRESS: Presidio 1.000, indic-pii 0.981, privacy filter 0.211. Presidio and
  indic-pii have only a LOCATION-type entity, which I mapped to ADDRESS.
- Our edge to claim is the fine-tuned model adding names and addresses on top of the rules'
  low structured-ID leak and low over-redaction. That claim waits for the finetuned row.

Metric definitions are in `ml/eval.py` and in `metric_notes` inside `data/results.json`. In
short:

- **Leak:** any letter or digit of a planted value is still visible. The label doesn't matter.
- **Over-redaction:** any letter or digit of a decoy is masked.
- **Fidelity:** the share of characters outside planted values left unchanged.
- **N/A:** a label the system has no recognizer for. Its row is null and it is left out of
  that system's leak rate.

## Decisions (all also in overnight-progress.md)

- **Desktop vault:** one session vault, not one per mask. The same value keeps the same
  placeholder across masks, and a reply that mixes two masks restores correctly. The 30-minute
  TTL counts from creation, not from last use.
- **Desktop behaviour:**
  - "Pause 10 min" pauses only the clipboard guard.
  - Menu changes are not saved to `config.json`.
  - `use_model` is read but unused (rules only).
  - The hotkeys fire on key release and wait for Ctrl and Alt to be released.
  - The guard remembers clipboard contents only as salted BLAKE2 hashes, and ignores text the
    app itself wrote.
- **Model client:**
  - Uses stdlib `urllib` in a worker thread with a hard 8 s total deadline.
  - Output that isn't a JSON list counts as a fallback.
  - The guard also rejects matches glued inside a longer word, Devanagari included.
- **Merge rules:**
  - A rule span with action `ask` that a model span overlaps becomes `masked`, with
    `source:"model"`.
  - A model NAME, ADDRESS or DOB span that fully contains rule spans replaces them.
  - Model structured IDs the rules missed are added only if they pass the validators and
    overlap nothing.
  - Kept decoys stay kept.
- **Gateway:**
  - Rules only, with one in-memory vault per request.
  - Upstream errors become a 502 without passing on the upstream body.
  - `/v1/models` proxies the upstream outside demo mode.
- **CORS:** never allows credentials.
- **Eval dependencies:** installed in a separate venv, so torch, transformers and spaCy could
  not move the versions in the shared `.venv` that the ml/ session is using.
- **Comparison samples:** `/api/compare` outputs were precomputed for
  `shared/examples/samples.json`, because `data/samples.json` does not exist.

## What failed or was skipped

- **Docker build:** Docker isn't installed. See check 3.
- **Real hotkeys and toasts:** not exercised in a live session. See check 5.
- **base_qwen and finetuned rows:** not run, because there is no model yet. Both are null with
  `is_placeholder: true`.
- **Downloads:** the first `openai/privacy-filter` download took about 9 minutes. After that,
  load plus inference on 300 rows took about 75 s.
- **Errors:** no test failures. The last push failed because the network dropped (see the top).

## Build and run notes

- **Tray app build:** `powershell -ExecutionPolicy Bypass -File desktop\build.ps1` built
  `dist\obscura-india\` in about 25 s (67 MB, unsigned, no installer). The built exe's
  `--selftest` printed `OK`. `dist/` and `build/` are gitignored.
- **Eval venv:** it lives in the session scratchpad and may be cleared. To recreate it, follow
  the comments in `requirements-eval.txt` (`.venv-eval`). `.dockerignore` already excludes it, but
  `.gitignore` does not: **add `.venv-eval/` to `.gitignore`**.
- **Pins:** `requirements.txt` is unchanged; the gateway and model client use only the
  standard library. New pins are in `desktop/requirements.txt`, `requirements-eval.txt`,
  `desktop/build.ps1` (pyinstaller 6.22.3) and `deploy/modal_app.py` (torch 2.15.0 CPU,
  transformers 5.27.1, accelerate 1.16.0, fastapi 0.167.0).
