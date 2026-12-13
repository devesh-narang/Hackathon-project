# obscura-india desktop (tray app)

A small Windows tray app that masks Indian personal data in whatever text you select, in any
app, before you paste it into an AI tool or a ticket, and puts the real values back afterwards.

- **Mask hotkey** (`Ctrl+Alt+M`): select text, press the hotkey, and the selection is replaced
  with masked text, for example `aadhaar [AADHAAR_1]`.
- **Restore hotkey** (`Ctrl+Alt+R`): select text that contains placeholders (an AI reply, for
  example) and press the hotkey to put the real values back.
- **Clipboard guard**: when you copy text that contains personal data, one notification tells
  you what it found (`Found: Aadhaar, PAN. Select it and press Ctrl+Alt+M to mask`). It never
  changes your clipboard by itself.

## Privacy

Everything runs inside this process with the local `shield` rules engine. **Nothing leaves your
machine**: no network calls, no analytics. The real values live only in memory, in one session
vault that is dropped 30 minutes after it was created (after that, old placeholders can no
longer be restored). The app never writes clipboard text or values to disk or to its log;
`desktop/app.log` holds only error types and code locations. The clipboard guard remembers
what it has seen only as salted hashes, to avoid repeating a notification.

## Run

From the repo root, with Python 3.11:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r desktop\requirements.txt
.venv\Scripts\pip install -e .
.venv\Scripts\python -m desktop.app
```

A teal shield appears in the system tray. Right-click it for the menu.

Check the install without starting the tray or any keyboard hooks:

```powershell
.venv\Scripts\python -m desktop.app --selftest
```

It prints `OK (3 values masked and restored: Aadhaar, PAN, UPI ID)` and exits.

## Tray menu

| Item | What it does |
|---|---|
| Preset | `AI prompt` → `[AADHAAR_1]` (reversible) · `Support screen` → `XXXX XXXX 2346` · `Log file` → `[AADHAAR:ab12]`. Only `AI prompt` can be restored. |
| Clipboard guard | Turns the copy notifications on or off. |
| Pause guard 10 min | Silences the clipboard guard for 10 minutes. The hotkeys keep working. |
| Open website | Opens `website_url` from the config (greyed out when it is empty). |
| Quit | Removes the hotkeys and exits. |

Menu changes last until you quit; to change the defaults, edit the config file.

## Config

Optional `desktop/config.json`. A missing file, bad JSON or a bad value falls back to the
default for that key.

```json
{
  "hotkey_mask": "ctrl+alt+m",
  "hotkey_restore": "ctrl+alt+r",
  "preset": "ai_prompt",
  "guard_enabled": true,
  "poll_ms": 500,
  "use_model": false,
  "model_url": "",
  "website_url": ""
}
```

`use_model` and `model_url` are reserved for the fine-tuned model; the desktop app currently
uses the rules engine only.

## Build a Windows folder app

```powershell
powershell -ExecutionPolicy Bypass -File desktop\build.ps1
```

Produces `dist\obscura-india\obscura-india.exe` (PyInstaller one-folder build). It is **unsigned**
and has **no installer**, so Windows SmartScreen may warn on first run.

## Manual test checklist

All values are synthetic. `2341 2341 2346` and `483917250263` pass the Aadhaar checksum.
Use the **AI prompt** preset unless a row says otherwise.

Demo text to type or paste:

```
Mera aadhaar 2341 2341 2346 hai, PAN ABCPE1234F, UPI rahul.s@okaxis. Order ID 483917250263.
```

| # | Where | Steps | Expected |
|---|---|---|---|
| 1 | Notepad | Type the demo text, select all, `Ctrl+Alt+M` | `Mera aadhaar [AADHAAR_1] hai, PAN [PAN_1], UPI [UPI_1]. Order ID 483917250263.` The order ID stays (decoy). Toast: `Masked: Aadhaar, PAN, UPI ID`. Your clipboard holds what it held before. |
| 2 | Notepad | Select the masked line from row 1, `Ctrl+Alt+R` | The original demo text comes back. Toast: `Restored 3 value(s)`. |
| 3 | Notepad | Click without selecting anything, `Ctrl+Alt+M` | Nothing changes. Toast: `Select some text first`. |
| 4 | Notepad | Type `मेरा आधार 2341 2341 2346 है`, select it, `Ctrl+Alt+M` | `मेरा आधार [AADHAAR_1] है` |
| 5 | ChatGPT box in Chrome | Paste the demo text into the message box, select it, `Ctrl+Alt+M` | The box shows the masked text from row 1. Send it; copy part of the reply that contains `[PAN_1]`, paste it into Notepad, select it, `Ctrl+Alt+R` → `ABCPE1234F` appears. |
| 6 | VS Code | In a new file, type `PAN ABCPE1234F` on one line, select the line, `Ctrl+Alt+M` | `PAN [PAN_1]` |
| 7 | WhatsApp Web | Type `UPI rahul.s@okaxis pe bhej do` in a chat box (don't send), select it, `Ctrl+Alt+M` | `UPI [UPI_1] pe bhej do` |
| 8 | Any app | Copy the demo text with `Ctrl+C` | One toast: `Found: Aadhaar, PAN, UPI ID. Select it and press Ctrl+Alt+M to mask`. Copying it again gives no second toast. The clipboard still holds the original text. |
| 9 | Tray menu | Pause guard 10 min, then copy the demo text | No toast. |
| 10 | Tray menu | Preset → Support screen, then row 1 again | `Mera aadhaar XXXX XXXX 2346 hai, PAN [PAN], UPI [UPI]. Order ID 483917250263.` |
| 11 | Tray menu | Quit | The tray icon disappears and `Ctrl+Alt+M` does nothing. |

If something fails, check `desktop\app.log` (error types only, never text).
