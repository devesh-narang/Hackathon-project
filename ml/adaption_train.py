"""Upload ml/train.jsonl to Adaption, read its quality score, and launch AutoScientist.

    python -m ml.adaption_train upload        # raw upload: labels are not rewritten
    python -m ml.adaption_train evaluate      # -> ml/adaption_quality.json
    python -m ml.adaption_train plan          # show the exact launch settings; spends nothing
    python -m ml.adaption_train launch --yes  # spend: start AutoScientist, -> ml/run_id.txt

Only ml/train.jsonl is ever uploaded. data/test_heldout.jsonl is refused outright.

The SDK has no estimate for ``autoscientist.create``, so ``plan`` prints the settings and the
hyperparameters Adaption would derive, and logs that no quote was available. ``launch`` refuses to
run without ``--yes``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ml.adaption_client import RAW_DIR, ROOT, client, log_credits
from ml.adaption_templates import DATASET_PROMPT

TRAIN = ROOT / "ml" / "train.jsonl"
HELDOUT = ROOT / "data" / "test_heldout.jsonl"  # read only to make sure it is never uploaded
STATE = RAW_DIR / "train_dataset.json"
QUALITY_OUT = ROOT / "ml" / "adaption_quality.json"
RUN_ID_OUT = ROOT / "ml" / "run_id.txt"
COLUMNS = {"prompt": "prompt", "completion": "completion"}

LAUNCH = {
    "model": "Qwen/Qwen3.5-0.8B",
    "training_method": "instruction",
    "data_format": "instruction",  # raw datasets default to "chat"
    "column_mapping": COLUMNS,
    "hyperparams": {"training_type": "lora", "batch_size": "max"},
    "max_iterations": 2,
    "idempotency_key": "dpdp-sft-v1",
}


def _balance() -> float:
    """Available credits, read from a free Invent estimate (the SDK has no balance call)."""
    # The templates prompt is known to map onto Adaption's catalogue, so the estimate succeeds.
    r = client().datasets.invent(rows=1, dataset_prompt=DATASET_PROMPT, estimate=True)
    return r.available_credits


def _dataset_id() -> str:
    if not STATE.exists():
        raise SystemExit("No uploaded dataset yet: run `python -m ml.adaption_train upload` first.")
    return json.loads(STATE.read_text(encoding="utf-8"))["dataset_id"]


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


def cmd_upload() -> None:
    rows = check_upload_is_safe(TRAIN, HELDOUT)
    before = _balance()
    c = client()
    r = c.datasets.upload_file(
        TRAIN, name="dpdp-shield-train-v1", processing_mode="raw", column_mapping=COLUMNS
    )
    dataset_id = r.dataset_id
    status = c.datasets.wait_for_completion(dataset_id, timeout=1800)
    after = _balance()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"dataset_id": dataset_id, "rows": rows}, indent=2), "utf-8")
    log_credits(
        "upload train", "datasets.upload_file(raw)", "spend", before - after, after,
        f"dataset {dataset_id}; {rows} rows; charge = balance before minus after",
    )  # fmt: skip
    print(f"uploaded {rows} rows as dataset {dataset_id}, status {status.status}")
    print(f"credits used by the upload: {before - after:,.2f} (available now {after:,.2f})")


def cmd_evaluate() -> None:
    dataset_id = _dataset_id()
    ev = client().datasets.wait_for_evaluation(dataset_id, timeout=1800)
    data = ev.model_dump(mode="json")
    QUALITY_OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    q = ev.quality
    print(f"evaluation status: {ev.status}")
    if q:
        print(f"  grade {q.grade_before} -> {q.grade_after}")
        print(f"  score {q.score_before} -> {q.score_after}")
    print(f"saved {QUALITY_OUT}")


def cmd_plan() -> None:
    dataset_id = _dataset_id()
    c = client()
    rec = c.autoscientist.recommend_hyperparams(dataset_id=dataset_id, model=LAUNCH["model"])
    print("Launch settings (autoscientist.create):")
    print(json.dumps({"dataset_id": dataset_id, **LAUNCH}, indent=2))
    print("Hyperparameters Adaption would derive (ours override training_type and batch_size):")
    print(json.dumps(rec.hyperparams.model_dump(exclude_none=True), indent=2))
    log_credits(
        "autoscientist", "autoscientist.create", "estimate", None, _balance(),
        "no estimate exists in the SDK; settings shown for approval",
    )  # fmt: skip


def cmd_launch(yes: bool) -> None:
    if not yes:
        raise SystemExit("Refusing to start training without --yes.")
    dataset_id = _dataset_id()
    before = _balance()
    run = client().autoscientist.create(dataset_id=dataset_id, **LAUNCH)
    RUN_ID_OUT.write_text(run.id + "\n", encoding="utf-8")
    log_credits(
        "autoscientist", "autoscientist.create", "spend", None, before,
        f"run {run.id}; key {LAUNCH['idempotency_key']}; charge shows later in the balance",
    )  # fmt: skip
    print(f"run id: {run.id}  status: {run.status}  max_iterations: {run.max_iterations}")
    print(f"saved {RUN_ID_OUT}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("command", choices=["upload", "evaluate", "plan", "launch"])
    p.add_argument("--yes", action="store_true", help="approve the launch")
    a = p.parse_args()
    if a.command == "upload":
        cmd_upload()
    elif a.command == "evaluate":
        cmd_evaluate()
    elif a.command == "plan":
        cmd_plan()
    else:
        cmd_launch(a.yes)


if __name__ == "__main__":
    main()
