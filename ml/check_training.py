"""Print the AutoScientist run's status and best win rate. Read-only: spends no credits.

python -m ml.check_training            # uses the id in ml/run_id.txt
python -m ml.check_training <run_id>
"""

from __future__ import annotations

import sys

from ml.adaption_client import ROOT, client

RUN_ID_FILE = ROOT / "ml" / "run_id.txt"


def main() -> None:
    if len(sys.argv) > 1:
        run_id = sys.argv[1]
    elif RUN_ID_FILE.exists():
        run_id = RUN_ID_FILE.read_text(encoding="utf-8").strip()
    else:
        raise SystemExit(
            "No run id: pass one, or launch with `python -m ml.adaption_train launch`."
        )
    run = client().autoscientist.get(run_id)
    win = "—" if run.best_win_rate is None else f"{run.best_win_rate:.1%}"
    print(f"run:            {run.id}")
    print(f"status:         {run.status}")
    print(f"iterations:     {run.iterations_completed:g} / {run.max_iterations:g}")
    print(f"best_win_rate:  {win} (target {run.target_win_rate:.0%})")
    print(f"download ready: {run.download_available}")
    if run.error:
        print(f"error:          {run.error}")


if __name__ == "__main__":
    main()
