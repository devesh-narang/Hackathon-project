# AGENTS.md: DPDP-Shield

> **Every AI coding agent working in this repository reads this file first.** That includes Claude Code, Antigravity, Codex, Copilot, OxCode and any other agent.
> Keep it at the **repo root**. `CLAUDE.md` contains a single line, `@AGENTS.md`, so Claude Code loads it too.
> Agents must open the **repo root** as the workspace. Antigravity does not read rule files that sit in subfolders.
> These instructions guide agents; they do not enforce anything. **Humans review every diff before it is committed.**

---

## 1. What we are building

**DPDP-Shield** finds Indian personal data in text and replaces it with placeholders, *before* that text is logged, shared or sent to an AI tool. It can put the real values back later.

- **Detects:** Aadhaar, PAN, UPI ID, phone, email, bank account, card number, OTP, names and addresses, in English, Hinglish and Devanagari.
- **Engine:** fixed-format IDs are caught by regex plus checksum validators (Verhoeff for Aadhaar, Luhn for cards). Names, addresses and unclear numbers are handled by a small fine-tuned model (Qwen3.5-2B + a LoRA adapter trained with Adaption AutoScientist; 0.8B is not offered there).
- **Ways to use it:**
  1. A live **web playground** (the hackathon live link).
  2. A **desktop tray app** with hotkeys (`Ctrl+Alt+M` to mask, `Ctrl+Alt+R` to restore) and a clipboard guard.
  3. An **OpenAI-compatible gateway** (`/v1/chat/completions`).
- **Hackathon:** Rack It Up 2026, Developer Tools & Infra track. Fri 11 Dec 6 PM to Sun 13 Dec 6 PM IST. The live link must keep working until **20 Dec**.

## 2. People and ownership

| Owner | Folders and files | Agent tools |
|---|---|---|
| **Devesh (backend)** | `shield/`, `api/`, `ml/`, `data/`, `deploy/`, `shared/`, `requirements*.txt`, `pyproject.toml`, `AGENTS.md`, `CLAUDE.md`, `.env.example`, `Dockerfile` | Claude Code |
| **Tanishq (frontend)** | `web/`, `desktop/`, `docs/` (deck notes, video script, screenshots), the README's "Demo" and "Screenshots" sections | Antigravity, Codex, Copilot, OxCode |

**Ownership rules for agents:**
- **Only edit files in your owner's folders.** If a change is needed somewhere else, stop and tell the human, and suggest the change in plain words.
- **`shared/contract.md` is the source of truth for the API.** Only Devesh's agent edits it. The frontend builds against it; if it seems wrong, flag it rather than working around it.
- **Never edit `data/test_heldout.jsonl`.** It is the frozen evaluation set: never train on it, never upload it to Adaption, never "fix" it.

## 3. Repository layout

```
dpdp-shield/
├── AGENTS.md            ← this file
├── CLAUDE.md            ← contains only: @AGENTS.md
├── README.md
├── .env.example         ← variable names only, never real values
├── Dockerfile           ← API + rules engine on Render (free); the web UI is deployed separately on Vercel
├── modal_app.py         ← the fine-tuned model endpoint on Modal (free credit)
├── pyproject.toml / requirements.txt   ← pinned versions
├── shared/contract.md   ← API request/response shapes (Devesh owns)
├── shield/              ← the engine, an importable Python package
│   ├── validators.py    ← verhoeff, luhn, pan, ifsc, upi, phone
│   ├── rules.py         ← regex detectors, context words, decoy words
│   ├── model.py         ← fine-tuned model wrapper, JSON parser, exact-match guard, timeout
│   ├── policy.py        ← presets: ai_prompt, support_screen, log_file
│   ├── vault.py         ← placeholder ↔ real value map (memory only)
│   └── engine.py        ← redact() and restore(): the public API of the package
├── api/                 ← FastAPI app (playground API + gateway + serves web/dist)
├── ml/                  ← data generators, Adaption scripts, baselines, eval
├── data/                ← samples.json, test_heldout.jsonl (FROZEN), results.json
├── web/                 ← React + Vite + Tailwind playground (Tanishq)
├── desktop/             ← tray app: pystray + pynput + pyperclip (Tanishq)
├── docs/                ← deck notes, video script, architecture diagram
└── tests/               ← pytest for shield/ and api/
```

## 4. Commands

| Task | Command |
|---|---|
| Install backend | `python -m venv .venv && pip install -r requirements.txt && pip install -e .` |
| Run API locally | `uvicorn api.main:app --reload --port 8000` |
| Backend tests | `pytest -q` |
| Lint Python | `ruff check . && ruff format --check .` |
| Run eval | `python ml/eval.py --test data/test_heldout.jsonl --out data/results.json` |
| Web dev server | `cd web && npm install && npm run dev` (proxies `/api` to `localhost:8000`) |
| Web build | `cd web && npm run build` (outputs `web/dist`, which FastAPI serves) |
| Tray app | `python desktop/tray.py` |

Python **3.11**. Node **20+**. **Pin** every dependency version. Write down any new dependency in the PR description.

## 5. Fixed conventions (do not change without both humans agreeing)

- **Labels:** `AADHAAR, PAN, PHONE, EMAIL, UPI, ACCOUNT, CARD, OTP, NAME, ADDRESS, DOB`. These are caught by regex only: `PASSPORT, VOTER_ID, DL, VEHICLE, GSTIN, IFSC`. IFSC is allowed through by default.
- **Placeholder format** in masked text: `[TYPE_N]`, for example `[AADHAAR_1]` or `[UPI_2]`. The same real value always gets the same placeholder within one vault.
- **Model output format** (training completions and live output): a short JSON list of what was found, with **no character offsets**. For example, for `Mera aadhaar 2341 2341 2346 hai, naam रमेश कुमार` the output is `[{"type":"AADHAAR","text":"2341 2341 2346"},{"type":"NAME","text":"रमेश कुमार"}]`. Decoys (order IDs, UTRs, UANs) are simply not listed. Short output keeps CPU inference fast.
- **Exact-match guard:** code finds each `text` in the input by string search. Drop an item if its text isn't found exactly, if the JSON doesn't parse, or if a structured ID fails its validator (Verhoeff, Luhn, PAN pattern). Because the model never rewrites the text, it **cannot** change non-PII characters.
- **Example IDs in docs, tests and slides** must pass their checksums. `2341 2341 2346` is a valid synthetic Aadhaar. `2345 6789 0123` is **not** valid (it fails Verhoeff), so don't use it.
- **Span format** (API): `{start, end, label, source: "rule"|"model", confidence, action: "masked"|"kept"|"ask"}`. Offsets are in the **original** text and count Python string characters.
- **Masking styles by preset:**
  - `ai_prompt` → `[TYPE_N]`
  - `support_screen` → Aadhaar shown as `XXXX XXXX 0123` (UIDAI style); cards and accounts show only the last 4 digits
  - `log_file` → `[TYPE]` with no index, and no vault entry

## 6. Hard rules for every agent

### Privacy and data
1. **No real personal data, ever.** Not in code, tests, fixtures, data files, screenshots or commit messages. Every Aadhaar, PAN, card, phone and account number must be **synthetic**, generated by `ml/fakes.py`. Synthetic Aadhaar numbers must be Verhoeff-valid fake numbers.
2. **Never log raw input text** or vault contents: no `print(text)`, no request-body logging, no analytics. Log only lengths, counts, labels and timings.
3. **The vault lives in memory only**, with a 30-minute TTL on the server. It is never written to disk and never returned in full by any endpoint except `restore`.
4. **No third-party calls with user text.** The one exception is the gateway forwarding *already-masked* text upstream.

### Secrets
5. **Never commit secrets.** No `.env`, API keys, HF tokens, Adaption keys or Kaggle tokens. Read them from environment variables only, and add every new variable name to `.env.example`.
6. **Never print secrets** in logs, errors or tests.

### Git and OxCode
7. **Commits go through the OxCode agent** (needed for the OxCode prize). The exact attribution method is confirmed in `docs/oxcode.md`. **Claude Code, Antigravity, Codex and Copilot must never run `git commit` or `git push`.** When a task is done, they stage the changes (`git add`), print a suggested commit message, and stop. The human then asks OxCode to review the staged diff and commit and push it.
8. **Small commits**, written as `feat: …`, `fix: …`, `test: …`, `docs: …`, `chore: …`. Each commit should leave the app runnable.
9. **Never `git push --force`, never rewrite `main`'s history, never squash-merge.** Squashing can erase the OxCode attribution, and judges read the commit history.
10. **Branches:** `devesh/<task>` and `tanishq/<task>`. Merge to `main` through a PR at least every 1–2 hours. Pull `main` before starting new work.
11. **`main` must always deploy.** Don't merge anything that breaks `pytest`, `npm run build` or the Docker build.

### Code quality
12. **Run the tests before every commit.** Backend: `pytest -q` and `ruff check .` Frontend: `npm run build`.
13. **Every validator and rule gets unit tests**, including decoys: an order ID, a UTR and a PF UAN must not be masked as Aadhaar.
14. **The API must never error on the demo samples.** If the model times out (more than 8 s) or returns unusable JSON, return the rules-only result with `fallback_used: true`.
15. **Don't add features outside the current task.** Ask the human first; scope creep is the main way hackathon demos break.
16. **Explain non-obvious code** in short comments. Judges score code quality.

### Honesty
17. **Never invent numbers.** Results tables, README claims and slides use only numbers produced by `ml/eval.py` and saved in `data/results.json`.
18. **Never claim** "DPDP compliant", "first Indian PII detector", or that existing tools miss Aadhaar or PAN. Presidio and `indic-pii` already catch neatly formatted IDs. Our edge is **context, Hinglish/Devanagari, and reversible placeholders**.

## 7. Agent-specific notes

**Devesh's agent (Claude Code):**
- Build `shield/` as a plain Python package with **no web dependencies**, so the desktop app can import it directly.
- Do not call the Adaption API without first calling it with `estimate=True` and recording the cost in `ml/credit_log.md`. Use an `idempotency_key` on every job.
- AutoScientist settings: `training_type: "lora"` and `batch_size: "max"`. Never upload `data/test_heldout.jsonl`.
- `datasets.adapt` can rewrite completions and break labels. Use `upload_file(..., processing_mode="raw")` for labelled rows, and pass `data_format="instruction"` to AutoScientist (raw datasets default to `chat`). Re-check every row with the exact-match guard and the validators.
- **OxCode:** if routing commits through it starts costing real time, tell the humans. Its prize is smaller than Adaption's, and the humans decide whether to drop it.

**Tanishq's agents (Antigravity, Codex, Copilot):**
- Build against `shared/contract.md`, using `web/src/mock/*.json` until the real API is live. Don't guess field names.
- Never show the vault's real values anywhere except the "restored" output the user asked for.
- Keep the UI working when `fallback_used` is true (show a small "rules-only" badge, not an error).
- The desktop app imports `shield` locally. It calls the remote API only if the user switches on "use cloud model (demo)", and the UI must say so.

## 8. Definition of done (for any task)
- Code runs, tests pass, the build passes.
- No real PII, no secrets, no raw-text logging.
- Works on the **deployed** URL, not just locally.
- Diff reviewed by the human, committed through OxCode, PR merged without squash.
