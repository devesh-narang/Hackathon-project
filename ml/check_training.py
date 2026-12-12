"""Print the AutoScientist run's status and best win rate. Read-only: spends no credits.

python -m ml.check_training            # uses the id in ml/run_id.txt
python -m ml.check_training --probe    # uses the probe run's id in ml/raw/run_id_probe.txt
python -m ml.check_training --v2       # uses the second run's id in ml/run_id_v2.txt
python -m ml.check_training <run_id>
"""

from __future__ import annotations

import sys

from ml.adaption_client import RAW_DIR, ROOT, client

RUN_ID_FILE = ROOT / "ml" / "run_id.txt"
PROBE_RUN_ID_FILE = RAW_DIR / "run_id_probe.txt"


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] not in ("--probe", "--v2"):
        run_id = args[0]
    else:
        path = {"--probe": PROBE_RUN_ID_FILE, "--v2": ROOT / "ml" / "run_id_v2.txt"}.get(
            args[0] if args else "", RUN_ID_FILE
        )
        if not path.exists():
            raise SystemExit(f"No run id in {path}: launch with `python -m ml.adaption_train`.")
        run_id = path.read_text(encoding="utf-8").strip()
    run = client().autoscientist.get(run_id)
    win = "—" if run.best_win_rate is None else f"{run.best_win_rate:.1%}"
    target = "—" if run.target_win_rate is None else f"{run.target_win_rate:.0%}"
    print(f"run:            {run.id}")
    print(f"status:         {run.status}")
    print(f"iterations:     {run.iterations_completed:g} / {run.max_iterations:g}")
    print(f"best_win_rate:  {win} (target {target})")
    print(f"download ready: {run.download_available}")
    if run.error:
        print(f"error:          {run.error}")


if __name__ == "__main__":
    main()
