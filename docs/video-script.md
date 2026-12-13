# Demo video script (3:00 max)

720p or higher, product on screen the whole time, no dead time. Record with OBS, cut in CapCut
or DaVinci Resolve, upload as **unlisted** YouTube, keep a copy on Drive, then put the link in
the README's Demo section.

## Before you record (10 minutes)

1. **Wake the model by using it** (cheapest): open https://obscura-india.onrender.com, wait for
   "Server online", press *Cover it* once. Wait until "Waking the AI model" disappears and the name
   is covered (about 25 seconds). It then stays awake while you click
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
| 0:00–0:15 | The Hinglish KYC ticket in an empty chat box, cursor about to press Enter | "Support teams paste tickets like this, with Aadhaar, PAN and UPI ID, straight into AI tools and logs. At a bank your papers stay in the locker and you carry only the locker number. Text has no such habit." |
| 0:15–0:40 | The first screen; press *Cover it*: the values turn into teal locker plates | "obscura-india swaps each Aadhaar, PAN, UPI ID, phone number, name and address for a locker number like AADHAAR_1. The rest of the text stays exactly as it was." |
| 0:40–1:10 | Pick *Devanagari complaint*, press *Cover it* | "It reads English, Hinglish and Devanagari. Rules and checksums catch the IDs; a small model, Qwen3.5-2B fine-tuned with Adaption's AutoScientist, finds the names and addresses. It only lists what it found, and code checks every item against the text, so the text itself is never rewritten." |
| 1:10–1:25 | Press *Cover it* on the Hinglish ticket right after the page loads: the name is covered a few seconds later, when the model is ready | "The rules answer instantly; the model adds the names and addresses." |
| 1:25–1:45 | Open *Put the real values back*, press *Put the values back* | "Send the copy to any AI. When the answer comes back, each locker number is swapped back for the real value. The real values never went to the AI: they wait in memory for 30 minutes, then they're gone." |
| 1:45–2:05 | Pick *Order ID that looks like an Aadhaar*, press *Cover it* | "Here's the hard case: a 12-digit order number next to an Aadhaar. The Aadhaar gets a locker number; the order number is left alone." |
| 2:05–2:30 | Scroll to the two charts; point at the teal bars | "On 300 texts the model never saw, obscura-india leaves 2.9% of personal data visible. OpenAI's privacy filter leaves 12.0%, and covers 88.3% of look-alike numbers like that order ID by mistake. Without the fine-tuning, the same model left every value visible." |
| 2:30–2:50 | "Put it where the text already goes", then a 10 s desktop clip: select the ticket in Notepad, `Ctrl+Alt+M`, the copy appears; select a reply, `Ctrl+Alt+R` | "Use it from code, in front of any OpenAI client by changing one URL, or anywhere on a Windows laptop with one hotkey, offline." |
| 2:50–3:00 | The footer's "What it still gets wrong", then back to the headline | "Names are still the hardest, and we say so on the page. obscura-india: send the AI a locker number, not the Aadhaar." |

Every number in the voice-over is on the live page and in `data/results.json`. If the page shows
different numbers on the day, read the page.

## Desktop clip (record separately, 10–15 s)

```powershell
.venv\Scripts\python -m desktop.app
```

Paste the KYC sample into Notepad, select it, press `Ctrl+Alt+M`. Then type a short reply that
uses the placeholders (for example "Noted [AADHAAR_1] and [PAN_1]"), select it, press `Ctrl+Alt+R`.
