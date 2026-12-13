"""obscura-india tray app: mask/restore hotkeys and a clipboard guard.

Run:        python -m desktop.app
Self-test:  python -m desktop.app --selftest   (builds everything, no tray loop, no hooks)

- MASK hotkey (default Ctrl+Alt+M): copies the selection, masks it with the current preset and
  pastes the masked text over it. The user's clipboard is put back afterwards.
- RESTORE hotkey (default Ctrl+Alt+R): the same, but puts the real values back.
- Clipboard guard: when NEW clipboard text contains personal data, one toast says what was
  found. It never changes the clipboard by itself.

Importing this module has no side effects: no hooks, threads, files or GUI until ``main()``.
Privacy: everything runs in this process; nothing leaves the machine. The app never logs
clipboard text or values, and remembers clipboard contents only as salted hashes.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import secrets
import sys
import threading
import time
import traceback
import webbrowser
from collections import deque
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from shield import policy

from . import core

LOG_PATH = Path(__file__).resolve().parent / "app.log"
APP_NAME = "obscura-india"
PAUSE_SECONDS = 10 * 60
COPY_WAIT = 0.15  # time for the target app to put the selection on the clipboard
PASTE_WAIT = 0.30  # time for the target app to read the clipboard before we put it back
MODIFIER_WAIT = 1.0  # longest wait for the user to release Ctrl/Alt/Shift after a hotkey
PRESET_NAMES = {
    "ai_prompt": "AI prompt ([AADHAAR_1])",
    "support_screen": "Support screen (XXXX XXXX 2346)",
    "log_file": "Log file ([AADHAAR:ab12])",
}
DEMO_TEXT = "Mera aadhaar 2341 2341 2346 hai, PAN ABCPE1234F, UPI rahul.s@okaxis"  # synthetic

log = logging.getLogger("desktop.app")


def _log_error(where: str, exc: BaseException) -> None:
    """Log the exception type and code locations only: messages may contain user text."""
    frames = traceback.extract_tb(exc.__traceback__)
    where_in_code = " <- ".join(f"{Path(f.filename).name}:{f.lineno}" for f in reversed(frames))
    log.error("%s failed: %s at %s", where, type(exc).__name__, where_in_code or "?")


# ---- small adapters, so the logic can be tested with fakes ----


class Clipboard:
    def paste(self) -> str:
        import pyperclip

        value = pyperclip.paste()
        return value if isinstance(value, str) else ""

    def copy(self, text: str) -> None:
        import pyperclip

        pyperclip.copy(text)


class Keys:
    def send(self, combo: str) -> None:
        import keyboard

        keyboard.send(combo)

    def modifiers_down(self) -> bool:
        import keyboard

        return any(keyboard.is_pressed(k) for k in ("ctrl", "alt", "shift", "windows"))

    def add_hotkey(self, combo: str, callback: Callable[[], None]) -> None:
        import keyboard

        # suppress: the key press does not reach the focused app.
        # trigger_on_release: fire once the keys go up, so the Ctrl/Alt the user is holding
        # does not turn our Ctrl+C into Ctrl+Alt+C.
        keyboard.add_hotkey(combo, callback, suppress=True, trigger_on_release=True)

    def unhook_all(self) -> None:
        import keyboard

        keyboard.unhook_all()


class Notifier:
    """Windows toast via win11toast, then plyer, then the tray icon's own balloon."""

    def __init__(self) -> None:
        self.icon = None  # set once the tray icon exists

    def __call__(self, message: str) -> None:
        threading.Thread(target=self._show, args=(message,), daemon=True).start()

    def _show(self, message: str) -> None:
        try:
            from win11toast import notify

            notify(APP_NAME, message, app_id=APP_NAME, on_click=lambda _args: None)
            return
        except Exception as exc:  # noqa: BLE001 - any failure falls through to the next
            _log_error("win11toast", exc)
        try:
            from plyer import notification

            notification.notify(title=APP_NAME, message=message, app_name=APP_NAME, timeout=5)
            return
        except Exception as exc:  # noqa: BLE001
            _log_error("plyer", exc)
        try:
            if self.icon is not None:
                self.icon.notify(message, APP_NAME)
        except Exception as exc:  # noqa: BLE001
            _log_error("tray notify", exc)


# ---- the app logic ----


class ShieldApp:
    """State and handlers. The GUI (tray, hooks, guard thread) is wired in ``run``."""

    def __init__(
        self,
        config: dict,
        shield_core: core.Core | None = None,
        clipboard=None,
        keys=None,
        notify: Callable[[str], None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config
        self.core = shield_core or core.Core()
        self.clipboard = clipboard or Clipboard()
        self.keys = keys or Keys()
        self.notify = notify or Notifier()
        self.sleep = sleep
        self.clock = clock

        self.preset = config["preset"]
        self.guard_enabled = bool(config["guard_enabled"])
        self.paused_until = 0.0
        self.stop_event = threading.Event()

        # One hotkey action at a time; the guard skips its poll while one runs.
        self._busy = threading.Lock()
        # Clipboard contents are remembered only as salted hashes. The salt is per process,
        # so a short value (an OTP) cannot be recovered by hashing every candidate.
        self._salt = secrets.token_bytes(16)
        self._ignored: deque[bytes] = deque(maxlen=64)  # text the app itself put there
        self._last_seen: bytes | None = None

    # -- hashing --

    def _hash(self, text: str) -> bytes:
        return hashlib.blake2b(text.encode("utf-8", "surrogatepass"), key=self._salt).digest()

    def _ignore(self, text: str) -> None:
        self._ignored.append(self._hash(text))

    # -- hotkeys --

    def on_mask(self) -> None:
        self._run_hotkey("mask")

    def on_restore(self) -> None:
        self._run_hotkey("restore")

    def _run_hotkey(self, kind: str) -> None:
        # Hotkey callbacks come from the keyboard hook thread: do the work elsewhere so the
        # hook stays responsive.
        threading.Thread(target=self.transform_selection, args=(kind,), daemon=True).start()

    def _wait_for_modifiers(self) -> None:
        deadline = self.clock() + MODIFIER_WAIT
        while self.clock() < deadline:
            try:
                if not self.keys.modifiers_down():
                    return
            except Exception:  # noqa: BLE001 - if we cannot tell, just go ahead
                return
            self.sleep(0.02)

    def transform_selection(self, kind: str) -> str:
        """Copy the selection, mask or restore it, paste it back. Returns a status word."""
        if not self._busy.acquire(blocking=False):
            return "busy"
        try:
            return self._transform(kind)
        except core.TextTooLong:
            self.notify("That selection is too long to process.")
            return "too_long"
        except Exception as exc:  # noqa: BLE001 - never crash the hotkey thread
            _log_error(f"{kind} hotkey", exc)
            self.notify("Something went wrong; see desktop/app.log.")
            return "error"
        finally:
            self._busy.release()

    def _transform(self, kind: str) -> str:
        self._wait_for_modifiers()
        original = self.clipboard.paste()
        # Empty the clipboard first: if it is still empty after Ctrl+C, nothing was selected.
        self.clipboard.copy("")
        self.keys.send("ctrl+c")
        self.sleep(COPY_WAIT)
        selection = self.clipboard.paste()
        self._ignore(selection)  # the guard must not toast about the user's own selection

        if not selection:
            self._put_back(original)
            self.notify("Select some text first")
            return "no_selection"

        if kind == "mask":
            result, summary = self.core.mask_text(selection, self.preset)
            if not summary:
                self._put_back(original)
                self.notify("No personal data found in the selection")
                return "nothing_found"
            message = "Masked: " + ", ".join(summary)
        else:
            result, count = self.core.restore_text(selection)
            if count == 0:
                self._put_back(original)
                self.notify("Nothing to restore (no known placeholders, or they expired)")
                return "nothing_found"
            message = f"Restored {count} value(s)"

        self._ignore(result)
        self.clipboard.copy(result)
        self.keys.send("ctrl+v")
        self.sleep(PASTE_WAIT)
        self._put_back(original)
        self.notify(message)
        return "done"

    def _put_back(self, original: str) -> None:
        self._ignore(original)
        self.clipboard.copy(original)

    # -- clipboard guard --

    def guard_active(self) -> bool:
        return self.guard_enabled and self.clock() >= self.paused_until

    def guard_tick(self) -> list[str] | None:
        """One poll of the clipboard. Returns the summary if a toast was shown."""
        if not self._busy.acquire(blocking=False):
            return None  # a hotkey is using the clipboard right now
        try:
            text = self.clipboard.paste()
            digest = self._hash(text)
            if digest == self._last_seen:
                return None
            self._last_seen = digest
            if not text or digest in self._ignored or not self.guard_active():
                return None
            summary = self.core.detect(text)
            if not summary:
                return None
            hotkey = self.config["hotkey_mask"].title()
            self.notify(f"Found: {', '.join(summary)}. Select it and press {hotkey} to mask")
            return summary
        except Exception as exc:  # noqa: BLE001
            _log_error("clipboard guard", exc)
            return None
        finally:
            self._busy.release()

    def prime_guard(self) -> None:
        """Treat what is on the clipboard at start-up as already seen (only NEW text toasts)."""
        try:
            self._last_seen = self._hash(self.clipboard.paste())
        except Exception as exc:  # noqa: BLE001
            _log_error("clipboard guard start", exc)

    def guard_loop(self) -> None:
        self.prime_guard()
        interval = self.config["poll_ms"] / 1000
        while not self.stop_event.wait(interval):
            self.guard_tick()

    # -- menu actions --

    def set_preset(self, preset: str) -> None:
        if preset in policy.PRESETS:
            self.preset = preset

    def toggle_guard(self) -> None:
        self.guard_enabled = not self.guard_enabled

    def pause(self) -> None:
        """Pause the clipboard guard for 10 minutes (the hotkeys keep working)."""
        self.paused_until = self.clock() + PAUSE_SECONDS

    def open_website(self) -> None:
        url = self.config["website_url"]
        if url:
            webbrowser.open(url)


# ---- tray icon and menu ----


def make_icon_image(size: int = 64):
    """A shield drawn with Pillow: teal shield, white tick."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64
    outline = [(32, 3), (58, 12), (56, 36), (32, 61), (8, 36), (6, 12)]
    d.polygon([(x * s, y * s) for x, y in outline], fill=(13, 148, 136, 255))
    d.line(
        [(20 * s, 33 * s), (29 * s, 42 * s), (45 * s, 23 * s)],
        fill=(255, 255, 255, 255),
        width=max(2, int(6 * s)),
    )
    return img


def _safe(action: Callable[[], None], name: str) -> Callable:
    """Menu callbacks: never let an exception reach pystray."""

    def handler(icon=None, item=None) -> None:
        try:
            action()
        except Exception as exc:  # noqa: BLE001
            _log_error(f"menu {name}", exc)

    return handler


def build_menu(app: ShieldApp, quit_action: Callable[[], None]):
    import pystray

    def preset_item(preset: str):
        return pystray.MenuItem(
            PRESET_NAMES[preset],
            _safe(lambda: app.set_preset(preset), "preset"),
            checked=lambda item: app.preset == preset,
            radio=True,
        )

    return pystray.Menu(
        pystray.MenuItem("Preset", pystray.Menu(*(preset_item(p) for p in policy.PRESETS))),
        pystray.MenuItem(
            "Clipboard guard",
            _safe(app.toggle_guard, "guard"),
            checked=lambda item: app.guard_enabled,
        ),
        pystray.MenuItem("Pause guard 10 min", _safe(app.pause, "pause")),
        pystray.MenuItem(
            "Open website",
            _safe(app.open_website, "website"),
            enabled=bool(app.config["website_url"]),
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", _safe(quit_action, "quit")),
    )


def build_icon(app: ShieldApp, quit_action: Callable[[], None]):
    import pystray

    return pystray.Icon(
        "obscura_india", make_icon_image(), APP_NAME, menu=build_menu(app, quit_action)
    )


# ---- entry points ----


def _setup_logging() -> None:
    handler = RotatingFileHandler(LOG_PATH, maxBytes=256_000, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)


def selftest() -> int:
    """Build config, menu and icon, mask and restore a demo string. No tray loop, no hooks."""
    config = core.load_config()
    app = ShieldApp(config, notify=lambda _msg: None)
    build_menu(app, lambda: None)
    image = make_icon_image()
    assert image.size == (64, 64)
    build_icon(app, lambda: None)  # constructing the icon does not start its loop
    masked, summary = app.core.mask_text(DEMO_TEXT, "ai_prompt")
    restored, count = app.core.restore_text(masked)
    assert masked != DEMO_TEXT and restored == DEMO_TEXT and count == len(summary)
    for preset in policy.PRESETS:
        app.core.mask_text(DEMO_TEXT, preset)
    # Only counts and labels, never the text.
    print(f"OK ({count} values masked and restored: {', '.join(summary)})")
    return 0


def run() -> int:
    _setup_logging()
    config = core.load_config()
    app = ShieldApp(config)
    keys = app.keys
    icon = None

    def quit_app() -> None:
        app.stop_event.set()
        try:
            keys.unhook_all()
        finally:
            if icon is not None:
                icon.stop()

    icon = build_icon(app, quit_app)
    if isinstance(app.notify, Notifier):
        app.notify.icon = icon
    keys.add_hotkey(config["hotkey_mask"], _safe(app.on_mask, "mask hotkey"))
    keys.add_hotkey(config["hotkey_restore"], _safe(app.on_restore, "restore hotkey"))
    threading.Thread(target=app.guard_loop, daemon=True, name="clipboard-guard").start()
    log.info("started (preset=%s, guard=%s)", app.preset, app.guard_enabled)
    icon.run()  # blocks until Quit
    log.info("stopped")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m desktop.app", description=__doc__.split("\n")[0]
    )
    parser.add_argument("--selftest", action="store_true", help="build everything and exit")
    args = parser.parse_args(argv)
    return selftest() if args.selftest else run()


if __name__ == "__main__":
    sys.exit(main())
