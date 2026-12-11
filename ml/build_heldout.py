"""Build and check the FROZEN test set, data/test_heldout.jsonl (300 rows).

    python -m ml.build_heldout            # write the file (refuses to overwrite it)
    python -m ml.build_heldout --check    # validate the existing file, change nothing

Run it with ``-m`` from the repo root: it imports sibling modules as ``ml.*``, so running
``python ml/build_heldout.py`` directly fails with "No module named 'ml'".

Rules from AGENTS.md: never train on this file, never upload it to Adaption, never "fix" it.
Once it is committed, treat it as read-only. To change the 30 handwritten tickets BEFORE it is
frozen, edit ml/heldout_templates.py and rebuild with --force; a hand edit of the .jsonl would
leave the character offsets stale (``--check`` catches that).

Row format:
    {"id", "slice", "text",
     "entities": [{"type","text","start","end"}],   # real personal data: must be masked
     "decoys":   [{"text","start","end"}]}          # look like IDs: must NOT be masked
Offsets count Python characters into ``text``.

Everything is driven by one fixed seed, so the same templates give the same file.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from ml.build_data import (
    LABELS,
    Decoy,
    Entity,
    InvalidRow,
    Rendered,
    render_template,
    row_from_rendered,
    validate_row,
)
from ml.fakes import Faker
from ml.heldout_templates import TEMPLATES

OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "test_heldout.jsonl"
HELDOUT_SEED = 20261213
# (slice, rows). The total must be 300.
PLAN = (
    ("hinglish", 100),
    ("devanagari_mixed", 60),
    ("decoy_heavy", 60),
    ("logs_json", 50),
    ("handwritten", 30),
)
MAX_REDRAWS = 25  # fresh values for a row whose first draw was ambiguous


def row_dict(row_id: str, slice_name: str, r: Rendered) -> dict:
    return {
        "id": row_id,
        "slice": slice_name,
        "text": r.text,
        "entities": [
            {"type": e.type, "text": e.text, "start": e.start, "end": e.end} for e in r.entities
        ],
        "decoys": [{"text": d.text, "start": d.start, "end": d.end} for d in r.decoys],
    }


def build_rows() -> list[dict]:
    """The 300 rows, deterministic."""
    faker = Faker(HELDOUT_SEED, partition="heldout")
    rows: list[dict] = []
    seen_texts: set[str] = set()
    for slice_name, count in PLAN:
        templates = TEMPLATES[slice_name]
        if slice_name == "handwritten" and len(templates) != count:
            raise ValueError(f"expected {count} handwritten tickets, found {len(templates)}")
        for i in range(count):
            template = templates[i % len(templates)]  # round-robin: each template used evenly
            for _ in range(MAX_REDRAWS):
                try:
                    rendered = render_template(template, faker)
                    validate_row(row_from_rendered(rendered))
                except InvalidRow:
                    continue
                if rendered.text not in seen_texts:
                    break
            else:
                raise RuntimeError(f"could not draw a valid row from template {slice_name}[{i}]")
            seen_texts.add(rendered.text)
            rows.append(row_dict(f"{slice_name}-{i + 1:03d}", slice_name, rendered))
    return rows


def check_row(row: dict) -> None:
    """Raise ``InvalidRow`` if a stored row is inconsistent. Used by --check and the tests."""
    if set(row) != {"id", "slice", "text", "entities", "decoys"}:
        raise InvalidRow(f"{row.get('id')}: wrong keys")
    text = row["text"]
    entities = [Entity(e["type"], e["text"], e["start"], e["end"]) for e in row["entities"]]
    decoys = [Decoy(d["text"], d["start"], d["end"], "") for d in row["decoys"]]
    for item in [*entities, *decoys]:
        if (
            not (0 <= item.start < item.end <= len(text))
            or text[item.start : item.end] != item.text
        ):
            raise InvalidRow(f"{row['id']}: offsets do not match the text")
    spans = sorted((x.start, x.end) for x in [*entities, *decoys])
    if any(a_end > b_start for (_, a_end), (b_start, _) in zip(spans, spans[1:], strict=False)):
        raise InvalidRow(f"{row['id']}: overlapping spans")
    if any(e.type not in LABELS for e in entities):
        raise InvalidRow(f"{row['id']}: unknown entity type")
    # Same checks the training rows get: texts present, checksums valid, no ambiguous text.
    from ml.build_data import check_exact_match_safety  # local: avoids a circular look

    check_exact_match_safety(Rendered(text, entities, decoys))
    validate_row(row_from_rendered(Rendered(text, entities, decoys)))


def check_file(path: Path) -> list[dict]:
    """Validate a written file against the plan. Returns the rows."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    expected = dict(PLAN)
    if Counter(r["slice"] for r in rows) != Counter(expected):
        counts = dict(Counter(r["slice"] for r in rows))
        raise InvalidRow(f"slice counts {counts} do not match the plan {expected}")
    if len({r["id"] for r in rows}) != len(rows):
        raise InvalidRow("duplicate ids")
    for row in rows:
        check_row(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    parser.add_argument("--check", action="store_true", help="validate the existing file only")
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args()

    if args.check:
        rows = check_file(args.out)
        print(f"{args.out}: {len(rows)} rows OK")
        return
    if args.out.exists() and not args.force:
        raise SystemExit(f"{args.out} already exists and is frozen. Use --force to rebuild it.")
    rows = build_rows()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    check_file(args.out)
    print(f"wrote {len(rows)} rows to {args.out}: {dict(Counter(r['slice'] for r in rows))}")


if __name__ == "__main__":
    main()
