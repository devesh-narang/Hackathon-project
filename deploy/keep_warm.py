"""Two schedules on Modal: keep the model warm only when asked, and keep Render from sleeping.

Model: asleep when idle by default (it costs nothing then). The first AI request after a quiet
spell answers rules-only while the model wakes, about 25 s, and the page re-runs it by itself.

For a live demo or a judging slot you can keep one copy warm for a few hours, and it switches
itself off again (so a forgotten "on" can't keep billing; one warm L4 is about $0.80/hour):

    modal run deploy/keep_warm.py::warm --hours 2     # warm now, off again in 2 hours
    modal run deploy/keep_warm.py::warm --hours 0     # off now

How the switch works: ``warm`` writes the end time to a Modal Dict and sets ``min_containers``
right away; the scheduled ``apply_window`` below re-reads that time every 15 minutes and puts
``min_containers`` back to 0 once it has passed (it also undoes any reset a model redeploy
makes). Deploy once, and again after editing this file:

    modal deploy deploy/keep_warm.py

Until 12 Dec this file kept the model warm for a fixed 79-hour window (about $60-65 of GPU
time). That was replaced by the on-demand switch to keep the project inside its budget.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import modal

MODEL_APP = os.environ.get("MODAL_APP_NAME", "dpdp-shield-model")
STATE_DICT = "dpdp-shield-warm-state"  # holds one key, "warm_until" (ISO time, UTC)
MAX_WARM_HOURS = 12  # a typo like --hours 80 must not keep a GPU on for days

image = modal.Image.debian_slim(python_version="3.11").env({"MODEL_APP": MODEL_APP})
app = modal.App("dpdp-shield-keep-warm", image=image)


def is_warm(now: datetime, warm_until: str | None) -> bool:
    """True while an on-demand warm period is running."""
    return bool(warm_until) and now < datetime.fromisoformat(warm_until)


def _set_min_containers(n: int) -> None:
    extractor = modal.Cls.from_name(MODEL_APP, "Extractor")()
    extractor.update_autoscaler(min_containers=n)


@app.function(schedule=modal.Cron("*/15 * * * *"), timeout=60)
def apply_window() -> int:
    now = datetime.now(UTC)
    state = modal.Dict.from_name(STATE_DICT, create_if_missing=True)
    warm = is_warm(now, state.get("warm_until"))
    _set_min_containers(1 if warm else 0)
    print(f"{now.isoformat(timespec='minutes')}: min_containers={int(warm)}")  # no user data
    return int(warm)


@app.local_entrypoint()
def warm(hours: float = 2.0) -> None:
    """Keep one model copy warm for ``hours`` (0 = switch off now), then let it sleep again."""
    if not 0 <= hours <= MAX_WARM_HOURS:
        raise SystemExit(f"--hours must be between 0 and {MAX_WARM_HOURS}")
    state = modal.Dict.from_name(STATE_DICT, create_if_missing=True)
    if hours == 0:
        state["warm_until"] = None
        _set_min_containers(0)
        print("Model warm-up switched off; it sleeps 5 minutes after its last request.")
        return
    until = datetime.now(UTC) + timedelta(hours=hours)
    state["warm_until"] = until.isoformat(timespec="minutes")
    _set_min_containers(1)
    ist = until + timedelta(hours=5, minutes=30)
    print(f"One model copy stays warm until {ist:%d %b %H:%M} IST (about ${0.8 * hours:.2f}).")


# --- Keep the Render service awake (replaces an UptimeRobot monitor) ---------------------------
# Render's free plan sleeps after 15 idle minutes and then takes about a minute to load the page.
# A GET on /api/live every 10 minutes keeps it up. /api/live touches neither the model nor any
# user data (/api/health would wake the GPU model, so it is never pinged here). Stops on its own
# after the date the live link must work until.
RENDER_URL = os.environ.get("RENDER_URL", "https://obscura-india.onrender.com")
PING_UNTIL = os.environ.get("PING_UNTIL", "2026-12-20T18:30:00+00:00")  # 21 Dec 00:00 IST


@app.function(
    schedule=modal.Cron("*/10 * * * *"),
    timeout=120,
    image=image.env({"RENDER_URL": RENDER_URL, "PING_UNTIL": PING_UNTIL}),
)
def ping_render() -> int:
    import urllib.request

    now = datetime.now(UTC)
    if now >= datetime.fromisoformat(os.environ["PING_UNTIL"]):
        return 0
    # A sleeping service can take about a minute to answer the first request.
    with urllib.request.urlopen(os.environ["RENDER_URL"] + "/api/live", timeout=100) as r:  # noqa: S310
        print(f"{now.isoformat(timespec='minutes')}: /api/live {r.status}")
        return r.status
