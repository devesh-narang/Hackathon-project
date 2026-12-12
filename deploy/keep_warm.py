"""Keep one model container awake during a fixed window (judging), asleep-when-idle otherwise.

A tiny scheduled job on Modal itself (no laptop or GitHub Action needed). Every 15 minutes it
sets the model's ``min_containers`` to 1 inside the window and to 0 outside it, so:

* outside the window the model costs nothing when idle (it sleeps after 5 idle minutes and the
  first AI request falls back to rules while it wakes, about 25 s);
* inside the window there is always one warm container, so every AI request is fast.

The job is separate from deploy/modal_app.py on purpose: redeploying the model does not touch
it, and any reset the redeploy makes to ``min_containers`` is put back within 15 minutes.

Deploy (or redeploy after changing the window):

    modal deploy deploy/keep_warm.py

Change the window with WARM_FROM / WARM_UNTIL (ISO times, UTC) at deploy time. Default:
Sun 13 Dec 2026 17:00 IST to Wed 16 Dec 2026 24:00 IST. Cost inside the window is one L4
running all the time (see PROBLEMS.md for the estimate). To stop early:
``modal app stop dpdp-shield-keep-warm`` and then redeploy the model (min_containers=0).
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

import modal

MODEL_APP = os.environ.get("MODAL_APP_NAME", "dpdp-shield-model")
WARM_FROM = os.environ.get("WARM_FROM", "2026-12-13T11:30:00+00:00")  # 13 Dec 17:00 IST
WARM_UNTIL = os.environ.get("WARM_UNTIL", "2026-12-16T18:30:00+00:00")  # 17 Dec 00:00 IST

image = modal.Image.debian_slim(python_version="3.11").env(
    {"MODEL_APP": MODEL_APP, "WARM_FROM": WARM_FROM, "WARM_UNTIL": WARM_UNTIL}
)
app = modal.App("dpdp-shield-keep-warm", image=image)


def in_window(now: datetime, start: str, end: str) -> bool:
    return datetime.fromisoformat(start) <= now < datetime.fromisoformat(end)


@app.function(schedule=modal.Cron("*/15 * * * *"), timeout=60)
def apply_window() -> int:
    now = datetime.now(UTC)
    warm = in_window(now, os.environ["WARM_FROM"], os.environ["WARM_UNTIL"])
    extractor = modal.Cls.from_name(os.environ["MODEL_APP"], "Extractor")()
    extractor.update_autoscaler(min_containers=1 if warm else 0)
    print(f"{now.isoformat(timespec='minutes')}: min_containers={int(warm)}")  # no user data
    return int(warm)
