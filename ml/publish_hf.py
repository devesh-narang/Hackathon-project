"""Publish the training set, the frozen benchmark and the v1 adapter to Hugging Face.

    python -m ml.publish_hf --owner <hf-user> --public            # dry run: shows the plan
    python -m ml.publish_hf --owner <hf-user> --public --yes      # creates repos and uploads

Three repos, each with its card from ml/publish/:

| repo                                   | type    | files                                      |
|----------------------------------------|---------|--------------------------------------------|
| <owner>/obscura-india-pii-train          | dataset | ml/train.jsonl -> data/train.jsonl          |
| <owner>/hinglish-pii-benchmark         | dataset | data/test_heldout.jsonl -> data/test.jsonl  |
| <owner>/obscura-india-qwen3.5-2b-lora-v1 | model   | the v1 adapter from ml/raw/ (run f26a608d)  |

Before anything is uploaded, every row is re-checked: the training completions must parse and
every listed value must occur in its prompt; Aadhaar, card and PAN values must pass their
validators. The test set is only read (AGENTS.md: never edited); publishing it on Hugging Face
is planned in docs/DEVESH_TASKS.md, while uploading it to Adaption stays forbidden.

The token comes from the normal Hugging Face login (HF_TOKEN or the token file); it is never
printed. Nothing here prints row text.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shield import validators  # noqa: E402

CARDS = ROOT / "ml" / "publish"
ADAPTER_DIR = ROOT / "ml" / "raw" / "adapter_f26a608d-a2f3-49da-a71b-9210e4345953"
# The adapter folder's own README is the empty PEFT template; ours replaces it.
ADAPTER_FILES = (
    "adapter_config.json",
    "adapter_model.safetensors",
    "chat_template.jinja",
    "config.json",
    "preprocessor_config.json",
    "processor_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "trainer_state.json",
)
PROMPT_PREFIX = "List the personal data in this text as JSON:\n"
_ID_CHECKS = {
    "AADHAAR": validators.is_aadhaar,
    "CARD": validators.is_card_number,
    "PAN": validators.is_pan,
}


def check_train(path: Path) -> int:
    """Row count after checking every row; raises ValueError on the first bad one."""
    n = 0
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            prompt = row["prompt"]
            if not prompt.startswith(PROMPT_PREFIX):
                raise ValueError(f"train line {line_no}: unexpected prompt prefix")
            for item in json.loads(row["completion"]):
                value = item["text"]
                if value not in prompt[len(PROMPT_PREFIX) :]:
                    raise ValueError(f"train line {line_no}: a listed value is not in the text")
                check = _ID_CHECKS.get(item["type"])
                if check and not check(value):
                    raise ValueError(f"train line {line_no}: {item['type']} fails its validator")
            n += 1
    return n


def check_benchmark(path: Path) -> int:
    n = 0
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            for item in row["entities"] + row["decoys"]:
                if row["text"][item["start"] : item["end"]] != item["text"]:
                    raise ValueError(f"test line {line_no}: offsets do not match")
            for e in row["entities"]:
                check = _ID_CHECKS.get(e["type"])
                if check and not check(e["text"]):
                    raise ValueError(f"test line {line_no}: {e['type']} fails its validator")
            n += 1
    return n


def plan(owner: str) -> list[dict]:
    model_repo = f"{owner}/obscura-india-qwen3.5-2b-lora-v1"
    return [
        {
            "repo_id": f"{owner}/obscura-india-pii-train",
            "repo_type": "dataset",
            "card": CARDS / "dataset_card.md",
            "files": [(ROOT / "ml" / "train.jsonl", "data/train.jsonl")],
        },
        {
            "repo_id": f"{owner}/hinglish-pii-benchmark",
            "repo_type": "dataset",
            "card": CARDS / "benchmark_card.md",
            "files": [(ROOT / "data" / "test_heldout.jsonl", "data/test.jsonl")],
        },
        {
            "repo_id": model_repo,
            "repo_type": "model",
            "card": CARDS / "model_card.md",
            "files": [(ADAPTER_DIR / name, name) for name in ADAPTER_FILES],
        },
    ]


def card_text(path: Path, owner: str) -> str:
    text = path.read_text(encoding="utf-8")
    return text.replace("<this repo>", f"{owner}/obscura-india-qwen3.5-2b-lora-v1")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--owner", required=True, help="Hugging Face user or organisation")
    vis = parser.add_mutually_exclusive_group(required=True)
    vis.add_argument("--public", action="store_true")
    vis.add_argument("--private", action="store_true")
    parser.add_argument("--yes", action="store_true", help="really create repos and upload")
    args = parser.parse_args(argv)

    print(f"training set: {check_train(ROOT / 'ml' / 'train.jsonl')} rows checked")
    print(f"benchmark: {check_benchmark(ROOT / 'data' / 'test_heldout.jsonl')} rows checked")
    repos = plan(args.owner)
    for repo in repos:
        missing = [str(src) for src, _ in repo["files"] if not src.exists()]
        if missing or not repo["card"].exists():
            print(f"missing files for {repo['repo_id']}: {missing or repo['card']}")
            return 1
        size = sum(src.stat().st_size for src, _ in repo["files"]) / 1e6
        print(f"{repo['repo_type']:7} {repo['repo_id']}: {len(repo['files'])} files, {size:.1f} MB")

    visibility = "private" if args.private else "public"
    if not args.yes:
        print(f"dry run: nothing uploaded. Add --yes to create these {visibility} repos.")
        return 0

    from huggingface_hub import HfApi

    api = HfApi()
    for repo in repos:
        repo_id, repo_type = repo["repo_id"], repo["repo_type"]
        api.create_repo(repo_id, repo_type=repo_type, private=args.private, exist_ok=True)
        for src, dest in repo["files"]:
            api.upload_file(
                path_or_fileobj=str(src),
                path_in_repo=dest,
                repo_id=repo_id,
                repo_type=repo_type,
                commit_message=f"Add {dest}",
            )
        api.upload_file(
            path_or_fileobj=card_text(repo["card"], args.owner).encode("utf-8"),
            path_in_repo="README.md",
            repo_id=repo_id,
            repo_type=repo_type,
            commit_message="Add card",
        )
        prefix = "datasets/" if repo_type == "dataset" else ""
        print(f"uploaded ({visibility}): https://huggingface.co/{prefix}{repo_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
