# Demo video script (3:00 max)

720p or higher, product on screen the whole time, no dead time. Record with OBS, cut in CapCut
or DaVinci Resolve, upload as **unlisted** YouTube, keep a copy on Drive, then put the link in
the README's Demo section.

## Before you record (10 minutes)

1. **Wake the model by using it** (cheapest): open https://obscura-india.onrender.com, wait for
   "server online", and wait until the first copy in "Paste your own text" updates to the AI
   model's answer (the name gets covered, about 25 seconds). It then stays awake while you click
   around and for 5 minutes after the last request, so record in one go. A 15-minute session
   costs about $0.25 of the Modal free credit.
2. Only if you need long pauses between takes, hold it awake for a fixed time (about $0.80 an
   hour; it switches itself off when the time is up), and switch it off when done:

   ```powershell
   $env:PYTHONIOENCODING="utf-8"; .venv-modal\Scripts\modal.exe run deploy/keep_warm.py::warm --hours 1
   ```

   ```powershell
   $env:PYTHONIOENCODING="utf-8"; .venv-modal\Scripts\modal.exe run deploy/keep_warm.py::warm --hours 0
   ```
3. Browser at 100% zoom, 1920×1080, one tab, no bookmarks bar, notifications off.
4. Use only the built-in samples. They are synthetic. Never show real tickets, real chats or a
   real inbox. For the desktop clip use Notepad or an empty chat window.

## Shots

| Time | On screen | Voice-over |
|---|---|---|
| 0:00–0:15 | The Hinglish KYC ticket in an empty chat box, cursor about to press Enter | "In India nobody hands over their original Aadhaar: we give a photocopy and write the purpose across it. Text has no such habit. Support teams paste tickets like this, with Aadhaar, PAN and UPI ID, straight into AI tools and logs." |
| 0:15–0:35 | The masthead; switch the purpose AI prompt → Support screen → Log file | "Obscura makes the copy for text. Each value is covered with a placeholder, and the purpose decides the style: numbered placeholders for an AI prompt, the UIDAI-style last four digits for a support screen, a short hash for a log file." |
| 0:35–1:10 | "Paste your own text": pick *Devanagari complaint*, *Rules + AI model*, *Make the copy*; hover a covered value | "It reads English, Hinglish and Devanagari. Rules and checksums catch the IDs; a small model, Qwen3.5-2B fine-tuned with Adaption's AutoScientist, finds the names and addresses. It only lists what it found, and code checks every item against the text, so the text itself is never rewritten." |
| 1:10–1:25 | Switch to *Rules only*, make the copy again: the name stays visible | "Without the model, names get through. That's why the model is there." |
| 1:25–1:45 | "When the answer comes back": *Put the real values back* | "Send the copy to any AI. When the answer comes back, the placeholders are swapped back for the real values. They never left: they wait in memory for 30 minutes, then they're gone." |
| 1:45–2:10 | Compare: run *Order ID that looks like an Aadhaar* through all six | "Here's the hard case: a 12-digit order number next to an Aadhaar. We leave the order number alone. Presidio and indic-pii cover both as Aadhaar numbers; OpenAI's privacy filter calls the order number an account and the Aadhaar a phone number." |
| 2:10–2:30 | Results table; point at the first row | "On 300 texts the model never saw, Obscura leaves 2.9% of personal data visible. The next best tool leaves 12.0%, and covers 88.3% of the look-alike numbers by mistake. Fine-tuning took the same model from 100% to 6.5% on its own." |
| 2:30–2:50 | "Put it where the text already goes", then a 10 s desktop clip: select the ticket in Notepad, `Ctrl+Alt+M`, the copy appears; select a reply, `Ctrl+Alt+R` | "Use it from code, in front of any OpenAI client by changing one URL, or anywhere on a Windows laptop with one hotkey, offline." |
| 2:50–3:00 | "What it still gets wrong", then the masthead headline with the link | "Names are still the hardest, and we say so on the page. Obscura: never hand over the original." |

Every number in the voice-over is on the live page and in `data/results.json`. If the page shows
different numbers on the day, read the page.

## Desktop clip (record separately, 10–15 s)

```powershell
.venv\Scripts\python -m desktop.app
```

Paste the KYC sample into Notepad, select it, press `Ctrl+Alt+M`. Then type a short reply that
uses the placeholders (for example "Noted [AADHAAR_1] and [PAN_1]"), select it, press `Ctrl+Alt+R`.
