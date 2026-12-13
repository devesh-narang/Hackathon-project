"""Publish the training set and the frozen benchmark to Kaggle (same files as Hugging Face).

Uses the Kaggle CLI from its own virtual environment (.venv-kaggle, git-ignored):

    py -3.11 -m venv .venv-kaggle
    .venv-kaggle\\Scripts\\pip install kaggle==2.2.5 six==1.17.0
    .venv-kaggle\\Scripts\\kaggle auth login                      # once, in the browser
    .venv-kaggle\\Scripts\\python -m ml.publish_kaggle --owner <kaggle-user>          # dry run
    .venv-kaggle\\Scripts\\python -m ml.publish_kaggle --owner <kaggle-user> --yes    # upload

Two public datasets, built in a temporary folder each (data file + dataset-metadata.json):

| Kaggle dataset                    | file                                       |
|-----------------------------------|--------------------------------------------|
| <owner>/dpdp-shield-pii-train     | ml/train.jsonl -> train.jsonl              |
| <owner>/hinglish-pii-benchmark    | data/test_heldout.jsonl -> test.jsonl      |

The descriptions are the Hugging Face cards from ml/publish/ (front matter removed). Rows are
re-checked first with the same checks as ml/publish_hf.py. The test set is only read.
Nothing here prints row text or credentials.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.publish_hf import CARDS, check_benchmark, check_train  # noqa: E402

HF_LINKS = {
    "dpdp-shield-pii-train": "https://huggingface.co/datasets/swaggerlatino/obscura-india-pii-train",
    "hinglish-pii-benchmark": "https://huggingface.co/datasets/swaggerlatino/hinglish-pii-benchmark",
}
KEYWORDS = ["india", "nlp", "text", "hindi"]  # Kaggle has no "privacy" tag


def datasets(owner: str) -> list[dict]:
    return [
        {
            "slug": "dpdp-shield-pii-train",
            "title": "obscura-india Hinglish PII training set",
            "subtitle": "12,979 synthetic Hinglish/Devanagari texts with Indian PII labels",
            "card": CARDS / "dataset_card.md",
            "src": ROOT / "ml" / "train.jsonl",
            "dest": "train.jsonl",
            "owner": owner,
        },
        {
            "slug": "hinglish-pii-benchmark",
            "title": "obscura-india Hinglish PII benchmark",
            "subtitle": "300 synthetic texts to test Indian PII masking, with decoys",
            "card": CARDS / "benchmark_card.md",
            "src": ROOT / "data" / "test_heldout.jsonl",
            "dest": "test.jsonl",
            "owner": owner,
        },
    ]


def description(card: Path, slug: str) -> str:
    """The card without its YAML front matter, plus a link to the Hugging Face copy."""
    text = card.read_text(encoding="utf-8")
    if text.startswith("---"):
        text = text.split("---", 2)[2]
    return f"Also on Hugging Face: {HF_LINKS[slug]}\n\n" + text.strip() + "\n"


def metadata(ds: dict) -> dict:
    return {
        "title": ds["title"],
        "subtitle": ds["subtitle"],
        "id": f"{ds['owner']}/{ds['slug']}",
        "licenses": [{"name": "apache-2.0"}],
        "keywords": KEYWORDS,
        "description": description(ds["card"], ds["slug"]),
    }


def kaggle_exe() -> str:
    """The kaggle CLI next to the running Python (the .venv-kaggle one), else from PATH."""
    here = Path(sys.executable).parent
    for name in ("kaggle.exe", "kaggle"):
        if (here / name).exists():
            return str(here / name)
    found = shutil.which("kaggle")
    if not found:
        raise SystemExit("kaggle CLI not found: run this with .venv-kaggle\\Scripts\\python")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--owner", required=True, help="Kaggle username")
    parser.add_argument("--yes", action="store_true", help="really create the datasets")
    args = parser.parse_args(argv)

    print(f"training set: {check_train(ROOT / 'ml' / 'train.jsonl')} rows checked")
    print(f"benchmark: {check_benchmark(ROOT / 'data' / 'test_heldout.jsonl')} rows checked")
    for ds in datasets(args.owner):
        meta = metadata(ds)
        size_mb = ds["src"].stat().st_size / 1e6
        print(f"{meta['id']}: {ds['dest']} ({size_mb:.1f} MB)")
        if not args.yes:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(ds["src"], folder / ds["dest"])
            (folder / "dataset-metadata.json").write_text(
                # ASCII with \u escapes: on Windows the CLI reads this file in the local code
                # page, which cannot decode Devanagari written as UTF-8.
                json.dumps(meta, ensure_ascii=True, indent=2),
                encoding="ascii",
            )
            # -u: public. The CLI prints only status lines, never file contents.
            done = subprocess.run([kaggle_exe(), "datasets", "create", "-p", str(folder), "-u"])
            if done.returncode != 0:
                print(f"{meta['id']}: kaggle CLI failed (exit {done.returncode})")
                return done.returncode
        print(f"uploaded (public): https://www.kaggle.com/datasets/{meta['id']}")
    if not args.yes:
        print("dry run: nothing uploaded. Add --yes to create these public datasets.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
