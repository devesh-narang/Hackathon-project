"""Upload training rows to Adaption, read their quality score, and launch AutoScientist.

    python -m ml.adaption_train upload        # raw upload: labels are not rewritten
    python -m ml.adaption_train evaluate      # -> ml/adaption_quality.json
    python -m ml.adaption_train plan          # show the exact launch settings; spends nothing
    python -m ml.adaption_train launch --yes  # spend: start AutoScientist, -> ml/run_id.txt

Add ``--v2`` to any command for the second, bigger run (``ml/train_v2.jsonl``).

Add ``--probe`` for the probe run: a small first training on the pilot's rows
(``ml/raw/train_probe.jsonl``, one iteration) that shows the real cost and time of a run, since the
SDK cannot quote one. Probe files stay in ml/raw/ and are never committed.

Nothing but the chosen training file is uploaded, and a file containing any test-set row is
refused. ``launch`` refuses to run without ``--yes``.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from ml.adaption_client import RAW_DIR, ROOT, client, log_credits
from ml.adaption_templates import DATASET_PROMPT

HELDOUT = ROOT / "data" / "test_heldout.jsonl"  # read only to make sure it is never uploaded
COLUMNS = {"prompt": "prompt", "completion": "completion"}  # columns of our upload file
# A raw upload stores our columns as original_prompt / original_completion (checked by
# downloading the probe dataset), so training must name those.
TRAIN_COLUMNS = {"prompt": "original_prompt", "completion": "original_completion"}
# Qwen3.5-0.8B (the original plan) is not offered by AutoScientist; 2B is the smallest Qwen3.5.
MODEL = "Qwen/Qwen3.5-2B"


@dataclass(frozen=True)
class Target:
    """Everything that differs between the probe run and the main run."""

    train: Path
    dataset_name: str
    state: Path
    quality_out: Path
    run_id_out: Path
    max_iterations: int
    idempotency_key: str

    def launch_settings(self) -> dict:
        return {
            "model": MODEL,
            "training_method": "instruction",
            "data_format": "instruction",  # raw datasets default to "chat"
            "column_mapping": TRAIN_COLUMNS,
            "hyperparams": {"training_type": "lora", "batch_size": "max"},
            "max_iterations": self.max_iterations,
            "idempotency_key": self.idempotency_key,
        }


MAIN = Target(
    train=ROOT / "ml" / "train.jsonl",
    dataset_name="dpdp-shield-train-v1",
    state=RAW_DIR / "train_dataset.json",
    quality_out=ROOT / "ml" / "adaption_quality.json",
    run_id_out=ROOT / "ml" / "run_id.txt",
    max_iterations=3,  # Devesh chose 3 (Adaption's default) on 12 Dec
    idempotency_key="dpdp-sft-v1",
)
PROBE = Target(
    train=RAW_DIR / "train_probe.jsonl",
    dataset_name="dpdp-shield-train-probe",
    state=RAW_DIR / "train_dataset_probe.json",
    quality_out=RAW_DIR / "adaption_quality_probe.json",
    run_id_out=RAW_DIR / "run_id_probe.txt",
    max_iterations=1,
    idempotency_key="dpdp-sft-probe-v1",
)
V2 = Target(  # second run (12 Dec): all templates incl. 3,000 hard cases, about 35k rows
    train=ROOT / "ml" / "train_v2.jsonl",
    dataset_name="dpdp-shield-train-v2",
    state=RAW_DIR / "train_dataset_v2.json",
    quality_out=ROOT / "ml" / "adaption_quality_v2.json",
    run_id_out=ROOT / "ml" / "run_id_v2.txt",
    max_iterations=3,
    idempotency_key="dpdp-sft-v2",
)


def _balance() -> float:
    """Available credits, read from a free Invent estimate (the SDK has no balance call)."""
    # The templates prompt is known to map onto Adaption's catalogue, so the estimate succeeds.
    r = client().datasets.invent(rows=1, dataset_prompt=DATASET_PROMPT, estimate=True)
    return r.available_credits


def _dataset_id(t: Target) -> str:
    if not t.state.exists():
        raise SystemExit("No uploaded dataset yet: run the `upload` command first.")
    return json.loads(t.state.read_text(encoding="utf-8"))["dataset_id"]


def check_upload_is_safe(train: Path, heldout: Path) -> int:
    """Refuse to upload anything that is, or contains, a test-set row. Returns the row count."""
    if train.resolve() == heldout.resolve():
        raise SystemExit("refusing to upload the frozen test set")
    test_texts = {
        json.loads(line)["text"]
        for line in heldout.read_text(encoding="utf-8").splitlines()
        if line
    }
    rows = 0
    for line in train.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows += 1
        text = json.loads(line)["prompt"].split("\n", 1)[-1]
        if text in test_texts:
            raise SystemExit(f"row {rows} of {train.name} is a test-set row: not uploading")
    return rows


def cmd_upload(t: Target) -> None:
    rows = check_upload_is_safe(t.train, HELDOUT)
    before = _balance()
    c = client()
    r = c.datasets.upload_file(
        t.train, name=t.dataset_name, processing_mode="raw", column_mapping=COLUMNS
    )
    status = c.datasets.wait_for_completion(r.dataset_id, timeout=1800)
    after = _balance()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    t.state.write_text(json.dumps({"dataset_id": r.dataset_id, "rows": rows}, indent=2), "utf-8")
    log_credits(
        f"upload {t.dataset_name}", "datasets.upload_file(raw)", "spend", before - after, after,
        f"dataset {r.dataset_id}; {rows} rows; charge = balance before minus after",
    )  # fmt: skip
    print(f"uploaded {rows} rows as dataset {r.dataset_id}, status {status.status}")
    print(f"credits used by the upload: {before - after:,.2f} (available now {after:,.2f})")


def cmd_evaluate(t: Target) -> None:
    ev = client().datasets.wait_for_evaluation(_dataset_id(t), timeout=1800)
    data = ev.model_dump(mode="json")
    t.quality_out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
    q = ev.quality
    print(f"evaluation status: {ev.status}")
    if q:
        print(f"  grade {q.grade_before} -> {q.grade_after}")
        print(f"  score {q.score_before} -> {q.score_after}")
    print(f"saved {t.quality_out}")


def cmd_plan(t: Target) -> None:
    dataset_id = _dataset_id(t)
    rec = client().autoscientist.recommend_hyperparams(dataset_id=dataset_id, model=MODEL)
    print("Launch settings (autoscientist.create):")
    print(json.dumps({"dataset_id": dataset_id, **t.launch_settings()}, indent=2))
    print("Hyperparameters Adaption would derive (ours override training_type and batch_size):")
    print(json.dumps(rec.hyperparams.model_dump(exclude_none=True), indent=2))
    log_credits(
        f"train {t.dataset_name}", "autoscientist.create", "estimate", None, _balance(),
        "no estimate exists in the SDK; settings shown for approval",
    )  # fmt: skip


def cmd_launch(t: Target, yes: bool) -> None:
    if not yes:
        raise SystemExit("Refusing to start training without --yes.")
    dataset_id = _dataset_id(t)
    before = _balance()
    run = client().autoscientist.create(dataset_id=dataset_id, **t.launch_settings())
    t.run_id_out.write_text(run.id + "\n", encoding="utf-8")
    log_credits(
        f"train {t.dataset_name}", "autoscientist.create", "spend", None, before,
        f"run {run.id}; key {t.idempotency_key}; charge shows later in the balance",
    )  # fmt: skip
    print(f"run id: {run.id}  status: {run.status}  max_iterations: {run.max_iterations}")
    print(f"saved {t.run_id_out}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("command", choices=["upload", "evaluate", "plan", "launch"])
    p.add_argument("--probe", action="store_true", help="use the probe run's files and settings")
    p.add_argument("--v2", action="store_true", help="use the second run's files and settings")
    p.add_argument("--yes", action="store_true", help="approve the launch")
    a = p.parse_args()
    t = PROBE if a.probe else V2 if a.v2 else MAIN
    if a.command == "upload":
        cmd_upload(t)
    elif a.command == "evaluate":
        cmd_evaluate(t)
    elif a.command == "plan":
        cmd_plan(t)
    else:
        cmd_launch(t, a.yes)


if __name__ == "__main__":
    main()
