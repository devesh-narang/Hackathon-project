"""Download an AutoScientist run's trained LoRA adapter into ml/raw/ (git-ignored) and unpack it.

    python -m ml.download_adapter            # the main run (ml/run_id.txt)
    python -m ml.download_adapter --probe    # the probe run (ml/raw/run_id_probe.txt)
    python -m ml.download_adapter <run_id>

Prints the files and the adapter's base model, so we can check that it matches the base the
Modal endpoint loads. Reading a finished run's artifact spends no credits.
"""

from __future__ import annotations

import json
import sys
import tarfile
from pathlib import Path

from ml.adaption_client import RAW_DIR, ROOT, client


def run_id_from_args(args: list[str]) -> str:
    if args and args[0] not in ("--probe", "--v2"):
        return args[0]
    path = {"--probe": RAW_DIR / "run_id_probe.txt", "--v2": ROOT / "ml" / "run_id_v2.txt"}.get(
        args[0] if args else "", ROOT / "ml" / "run_id.txt"
    )
    return path.read_text(encoding="utf-8").strip()


ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"  # AutoScientist serves .tar.zst, despite the gzip Accept header


def unpack(archive: Path, dest: Path) -> list[str]:
    """Extract ``archive`` (tar, optionally gzip or zstd) into ``dest``. The "data" filter
    refuses absolute paths, ``..``, links out of the folder and device files: the archive is
    downloaded data."""
    dest.mkdir(parents=True, exist_ok=True)
    with archive.open("rb") as f:
        is_zstd = f.read(4) == ZSTD_MAGIC
    if is_zstd:
        import zstandard  # requirements-ml.txt

        with archive.open("rb") as raw:
            stream = zstandard.ZstdDecompressor().stream_reader(raw)
            with tarfile.open(fileobj=stream, mode="r|") as tar:
                tar.extractall(dest, filter="data")
    else:
        with tarfile.open(archive, "r:*") as tar:
            tar.extractall(dest, filter="data")
    return sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())


def main() -> None:
    run_id = run_id_from_args(sys.argv[1:])
    c = client()
    run = c.autoscientist.get(run_id)
    if not run.download_available:
        raise SystemExit(f"run {run_id} has no download yet (status {run.status})")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    archive = RAW_DIR / f"adapter_{run_id}.tar.archive"
    c.autoscientist.download(run_id, timeout=600).write_to_file(archive)
    dest = RAW_DIR / f"adapter_{run_id}"
    files = unpack(archive, dest)
    print(f"run {run_id}: {archive.stat().st_size / 1e6:.1f} MB -> {dest}")
    for f in files:
        print(f"  {f}")
    for cfg in dest.rglob("adapter_config.json"):
        conf = json.loads(cfg.read_text(encoding="utf-8"))
        print(f"adapter_config ({cfg.parent.relative_to(dest) or '.'}):")
        for key in ("base_model_name_or_path", "peft_type", "r", "lora_alpha", "target_modules"):
            print(f"  {key}: {conf.get(key)}")


if __name__ == "__main__":
    main()
