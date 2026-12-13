# Tanishq: frontend tasks (web playground, desktop app, deck, video, pitch)

> **13 Dec:** the site was rebuilt (see PROBLEMS.md item 14) and the deck and video plans below
> are replaced by [deck-notes.md](deck-notes.md) and [video-script.md](video-script.md), which use
> the real numbers and the Qwen3.5-2B model. Kept here as the original plan.

> You own: `web/`, `desktop/`, `docs/`, and the README's Demo and Screenshots sections.
> Your agents: **Antigravity** (main), then Codex and Copilot as backups, plus **OxCode for commits**.
> Open the **repo root** in Antigravity so it reads `AGENTS.md`.
> **Golden rule:** judges give 30% for a *working live demo* and 20% for presentation, so your work is half the score. A simple page that never breaks beats a fancy one that crashes.

---

## 0. Decisions already made

| Area | Decision | Why |
|---|---|---|
| Web stack | **React + Vite + TypeScript + Tailwind + shadcn/ui**, deployed on **Vercel (free Hobby)** | Looks polished quickly, AI tools know it well, and a static site on Vercel loads instantly and never sleeps, even while the API is waking up |
| Charts | **Recharts** (bar chart for the leak-meter) | Simple, and works with React |
| Highlighting | Build `<mark>` spans yourself from `{start, end, label}` | No library needed; one colour per label |
| Diff view (optional) | `react-diff-viewer-continued` with word mode | Shows "before → after" |
| Desktop app | **Python: pystray + pynput + pyperclip + tkinter popup** | Imports Devesh's `shield` engine directly, so data stays on the computer |
| Hosting | Vercel → import the GitHub repo, set **Root Directory = `web`**, Framework = Vite. Set the env var `VITE_API_URL` to Devesh's Render URL. Devesh connects Vercel, since he owns the repo | Free; redeploys automatically on every push to `main` |

**Don't use Streamlit or Next.js.** Plain React + Vite is enough. Call the API with `fetch(import.meta.env.VITE_API_URL + '/api/...')`.

**API waking up:** Render's free API can take about 1 minute to wake. Call `/api/health` when the page loads, and show a friendly "Waking up the engine..." banner until it answers. Never show a raw error.

---

## 1. The API you build against

Read `shared/contract.md` (Devesh writes it in the first hour). Until the real API is live, copy example responses into `web/src/mock/` and build against those. Don't guess field names. The key calls:

- `GET /api/samples` → the sample inputs for the "Try an example" buttons
- `POST /api/redact {text, mode, preset}` → `masked_text`, `spans[]`, `vault_id`, `latency_ms`, `fallback_used`
- `POST /api/restore {text, vault_id}` → `restored_text`
- `POST /api/compare {sample_id}` → results from 6 systems (regex, Presidio, indic-pii, OpenAI Privacy Filter, base Qwen, obscura-india)
- `GET /api/metrics` → the results table for the chart

In dev, set `VITE_API_URL=http://localhost:8000` (or the live Render URL) in `web/.env.local`, which is never committed.

---

## 2. Web playground: what to build (in this order)

### Must have (Friday night): a single page that works end to end
1. **Header:** "obscura-india: keep Aadhaar, PAN and UPI out of your logs and AI prompts" plus a one-line description.
2. **Input box:** a large textarea with a 4,000-character limit and a counter. Show an inline error if it's empty or too long.
3. **Sample buttons** from `/api/samples`: "KYC ticket (Hinglish)", "Bank SMS log", "Devanagari complaint", "Tricky: order ID vs Aadhaar", "Loan collection note".
4. **Controls:**
   - Mode toggle: `Rules only` / `obscura-india (AI)`.
   - Preset dropdown:
     - `AI prompt`: shows `[AADHAAR_1]`
     - `Support screen`: shows `XXXX XXXX 0123`
     - `Log file`: shows `[AADHAAR]`
5. **Side-by-side output:**
   - **Left:** the original text with highlights. Red = masked, amber = "ask", grey outline = kept decoy. Hovering a highlight shows the label, whether a rule or the model caught it, and the confidence.
   - **Right:** the masked text with placeholder chips.
   - **Badges:** latency, number of items masked, and "rules-only fallback" when `fallback_used` is true.
6. **Copy masked text** button.

### Should have (Saturday)
7. **"Compare with other tools"** tab: pick a sample and show 6 small cards (Regex, Presidio, indic-pii, OpenAI Privacy Filter, Base Qwen, **obscura-india**), each with its masked output. Mark misses in red ("leaked: रमेश") and wrong masks in amber ("masked order ID"). **This is the key demo moment.**
8. **"Results" section:** a Recharts bar chart of leak rate and over-redaction for each system, from `/api/metrics`, plus the table. Use only real numbers from the API, never typed-in ones.
9. **"Use it with any AI" (gateway) section:**
   - A 3-line code snippet showing the `base_url` swap.
   - A **"Try it"** box: type a prompt, and the page shows (a) what was sent upstream (masked) and (b) the reply with the real values restored. This uses the restore call.
10. **"How it works":** a simple diagram (input → rules and checksums → fine-tuned model (lists what it found) → exact-match check → vault → masked output) and 4 short paragraphs (what, why, how, limits).

### Nice to have (only if everything above works)
11. A dark-mode toggle, and a "download as .txt" button.
12. **"Desktop app" section (move this up to Should-have):** the 20–30 s demo video of the real tray app (hotkey plus clipboard guard in the Claude desktop app and WhatsApp), 3-step install-from-source instructions, and a link to `desktop/` on GitHub.
13. **In-page paste guard (real, not a mock-up):** when someone pastes into the playground, automatically check the text and show the same popup the desktop app uses ("Found: Aadhaar, PAN. Mask before using?"). Judges can feel how the clipboard guard works right in the browser.

### UI checks before Sunday noon
- Works on **phone width** and in an **incognito** window.
- No console errors. Loading spinners on every API call. Friendly error text ("Couldn't reach the server. Try again."), never a raw stack trace.
- Every sample works, first try, on the **deployed URL**.

---

## 3. Desktop tray app (`desktop/`), Saturday 1–8 PM

**Goal:** the "works everywhere" demo clip. It runs in the Claude desktop app, WhatsApp, Notepad, anywhere.

| Part | Library | Notes |
|---|---|---|
| Tray icon and menu (Pause guard, Clear vault, Quit) | `pystray` 0.19.5 | `icon.run()` **must be on the main thread**. Start the other threads in its `setup` callback |
| Hotkey `Ctrl+Shift+M` | `pynput` (`GlobalHotKeys` + keyboard `Controller`) | Avoid the `keyboard` library (unmaintained; needs root on Linux) |
| Clipboard | `pyperclip` 1.11 | Poll every 300–500 ms. Ignore your own writes using a flag |
| Popup "Mask before pasting?" | `tkinter` topmost window | Works on every OS. (`win11toast` has buttons, but only on Windows 10/11) |
| Engine | `from shield.engine import redact, restore` | Runs locally, so text never leaves the laptop. The cloud-model option must be off by default and clearly labelled "demo" |

**Hotkey flow:**
1. Release the held modifier keys.
2. Send `Ctrl+C`.
3. Wait about 120 ms.
4. Read the clipboard.
5. `redact()`.
6. Write the clipboard and set the "ignore next change" flag.
7. Send `Ctrl+V`.
8. Show a small popup: "Masked 2 items (Aadhaar, UPI). Undo?"

**Clipboard guard flow:**
- When the clipboard changes, run a quick rules check.
  - If PII is found, show a popup ("Found: Aadhaar, PAN. **Mask before pasting** / Keep original") and replace the clipboard if the user clicks Mask.
  - If the copied text contains placeholders like `[AADHAAR_1]`, show a popup ("Restore real values?") and run `restore()`.

**Safety:**
- Never log clipboard text.
- The vault stays in memory and "Clear vault" empties it.
- The guard can be paused.
- On Windows, if Devesh has time, skip clipboard content from password managers (`ExcludeClipboardContentFromMonitorProcessing`, via pywin32).

**OS notes:**
- **Demo on Windows** if either of you has it.
- On **Mac**, the app needs System Settings → Privacy → **Accessibility** permission for the terminal or Python, otherwise the hotkey does nothing.
- **Don't** build a PyInstaller `.exe` this weekend. Antivirus tools often flag it. Ship "run from source" steps in the README.

**Record the demo clip** (20–30 s, screen recording) showing:
1. Copy a ticket from an email → popup → mask → paste into the Claude desktop app.
2. Select typed text → `Ctrl+Shift+M` → masked.
3. Copy the AI reply → restore real values.

---

## 4. Deck: **10 slides max, on the official template**

Download it from https://rackitup.karmaenterprises.tech/RackItUp-2026-PPT-Template.pptx. One idea per slide, big text, real screenshots.

| # | Slide | Content |
|---|---|---|
| 1 | Title | obscura-india · "Grammarly checks your grammar. obscura-india checks your Aadhaar." · team names · track |
| 2 | Problem | Personal data leaks from **copies**: logs, support desks, vendor files, AI prompts. Two dated examples: the SBI Quick SMS log server (2019) and call-centre insiders leaking SBI Card data (2025). ₹250 crore DPDP penalty |
| 3 | Who has it | Indian fintech, lending and support teams; developers; any employee using ChatGPT at work |
| 4 | Why existing tools fall short | Presidio and indic-pii catch neat Aadhaar/PAN formats, but miss Hinglish/Devanagari names and **can't tell an Aadhaar from a 12-digit order ID**. Cloud DLP sends your data to the cloud |
| 5 | Demo | Screenshot: the side-by-side playground with the tricky sample |
| 6 | How it works | Architecture diagram: rules + checksums → fine-tuned 0.8B model → exact-match check → reversible vault |
| 7 | Adaption pipeline | Invent (templates) → local synthetic filling → raw upload → AutoScientist LoRA → quality score and win rate, plus *our* held-out metrics |
| 8 | Results | The 6-system chart: leak rate and over-redaction. One honest line on where we still fail |
| 9 | Works everywhere | Web playground · desktop hotkey and clipboard guard · OpenAI-compatible gateway (one-line `base_url` swap) |
| 10 | Limits, next steps, ask | Text only (OCR next) · synthetic data caveat · v2: Tamil/Bengali, numbers in words, pip package · links: live demo, GitHub, HF dataset/model |

---

## 5. Demo video: **≤3 minutes, 720p or higher, product on screen, no dead time**

| Time | Shot | Voice-over (who speaks) |
|---|---|---|
| 0:00–0:20 | A Hinglish KYC ticket being pasted into ChatGPT | "Every day, support agents paste tickets like this into AI tools: Aadhaar, PAN, UPI, all of it." (Tanishq) |
| 0:20–0:40 | Playground home page | "obscura-india finds Indian personal data, even in Hinglish and Devanagari, and swaps it for placeholders before it leaves." (Tanishq) |
| 0:40–1:30 | Paste → highlights → the tricky sample (order ID kept, Aadhaar masked) → preset switch | Explain what's happening on screen (Tanishq) |
| 1:30–2:00 | The Compare tab: other tools miss रमेश or mask the order ID | "Here's the same text through Presidio, indic-pii and OpenAI's Privacy Filter." (Tanishq) |
| 2:00–2:25 | Gateway: one-line swap, masked request, restored reply; desktop clip in Claude desktop | "Use it with any AI, or anywhere on your laptop with one hotkey." (Tanishq) |
| 2:25–2:50 | Architecture and results chart | Rules + checksum + a 0.8B model fine-tuned with Adaption; the numbers (Devesh) |
| 2:50–3:00 | Title card with links | "obscura-india: use AI without leaking India's IDs." (Tanishq) |

**Record with OBS** (free). Do the voice-over separately if needed. Cut in CapCut or DaVinci Resolve (free). Upload as **unlisted YouTube**. Keep a backup copy on Drive.

---

## 6. Three-minute live pitch (for Demo Day, if we reach the top 5)

> **Hook (15 s):** "Raise your hand if you've pasted a customer message into ChatGPT. That message probably had a phone number, maybe an Aadhaar. India's new data law fines companies up to ₹250 crore for weak safeguards."
> **Problem (25 s):** Leaks come from copies: logs, support desks, AI prompts. The tools that exist catch neat Aadhaar formats but can't read Hinglish, and can't tell an Aadhaar from an order ID.
> **Live demo (75 s):** the tricky sample → compare tab → gateway → desktop clip.
> **How (30 s):** rules and checksums for speed and certainty; a small model fine-tuned with Adaption for context; the model only lists what it found and code checks every item, so your text is never rewritten; a reversible vault.
> **Proof (20 s):** the results chart, plus one honest limitation.
> **Close (15 s):** "obscura-india. Grammarly checks your grammar; we check your Aadhaar. It's open source, the benchmark is public, and it runs on your machine."

**Rehearse with a timer at least 3 times.** Prepare answers for these questions:
- Why not regex?
- Why not just use GPT?
- What about false positives?
- Was any real data used?
- What are the licenses?
- How would a company deploy this?
- What happens if the model is wrong?

---

## 7. Timeline

| When (IST) | Tanishq |
|---|---|
| **Fri 6:00–7:00 PM** | Clone the repo, open the root in Antigravity, run `npm create vite@latest web -- --template react-ts`, add Tailwind + shadcn. **Make your first commit through OxCode** and check `docs/oxcode.md` for how it shows up |
| **Fri 7:00–11:30 PM** | Must-have page (section 2, items 1–6) against the mocks. Open a PR |
| **Fri 11:30 PM–12:30 AM** | Switch from the mocks to the live API, check the live URL, merge. **Sleep** |
| **Sat 7:00 AM–1:00 PM** | Compare tab, results chart, How it works, gateway "Try it" box |
| **Sat 1:00–8:00 PM** | Desktop tray app (section 3), then record the desktop clip |
| **Sat 8:00 PM–12:00 AM** | Deck draft with real screenshots and numbers from Devesh. Video script. Phone and incognito tests; file bugs as Issues. **Sleep** |
| **Sun 7:00 AM–12:00 PM** | Fix UI bugs. Finish the deck. **Feature freeze at 12:00** |
| **Sun 12:00–2:00 PM** | Record and edit the video (≤3 min) |
| **Sun 2:00–4:00 PM** | Fresh-eyes test of the live link. Rehearse the pitch. README Demo and Screenshots sections |
| **Sun 4:00–5:00 PM** | **Submit on Unstop** with Devesh, checking every field and link |

## 8. Don't build (cut list)
Chrome extension (v3) · login or accounts · a database · a custom design system · animations that slow the page · a PyInstaller .exe · anything that isn't in the contract.

## 9. Free tools you can lean on
Antigravity Free (weekly quota; **don't burn it before Friday**) → Codex on a free ChatGPT account → GitHub Copilot Free/Student → OpenCode's free models. If Antigravity's quota runs out, switch tools; don't wait.
