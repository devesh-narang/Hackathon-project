"""Evaluate every detector on the frozen held-out set and write data/results.json.

    python ml/eval.py --test data/test_heldout.jsonl --out data/results.json

Metrics (per label and overall):

- leak_rate: share of planted values still visible in the output. A value leaks if any of its
  letters or digits is not covered by a detected span (of any label: a value hidden under the
  wrong label is still hidden).
- over_redaction: share of decoys (order IDs, UTRs, UANs, ...) masked by mistake: any of their
  letters or digits covered. Per label: decoys masked by a span of that label.
- fidelity: share of characters outside the planted values left unchanged. Per label: one
  minus the share of those characters masked by spans of that label.
- latency_p50_ms / latency_p95_ms: time per text, whole system (per label is null).

A label the system has no recognizer for is N/A (``"na": true``, nulls), not a miss, and is
left out of its overall leak_rate. ``leak_rate_all_labels`` counts every planted value.

The test set is read only: never written, never uploaded (AGENTS.md). Nothing here prints or
logs any text, only counts and metrics.

It also precomputes the /api/compare answers for the demo samples (--compare-out), so the
slow baselines never run live.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # allow "python ml/eval.py" from the repo root
    sys.path.insert(0, str(ROOT))

from ml import baselines  # noqa: E402
from shield import engine  # noqa: E402
from shield.vault import VaultStore  # noqa: E402

METRIC_KEYS = ("leak_rate", "over_redaction", "fidelity", "latency_p50_ms", "latency_p95_ms")
NULL_METRICS = dict.fromkeys(METRIC_KEYS)


# ---- metric helpers (pure functions, unit-tested) ----


def coverage(length: int, spans: list[dict]) -> list[str | None]:
    """For each character, the label of the first span covering it, else None."""
    covered: list[str | None] = [None] * length
    for s in spans:
        for i in range(max(0, s["start"]), min(length, s["end"])):
            if covered[i] is None:
                covered[i] = s["type"]
    return covered


def _significant(text: str, start: int, end: int) -> list[int]:
    """Indexes of the letters and digits in text[start:end] (separators do not count)."""
    return [i for i in range(start, end) if text[i].isalnum()]


def is_leaked(text: str, entity: dict, covered: list[str | None]) -> bool:
    idx = _significant(text, entity["start"], entity["end"])
    return any(covered[i] is None for i in idx) if idx else False


def masked_by(text: str, decoy: dict, covered: list[str | None]) -> set[str]:
    """Labels of the spans that cover any letter or digit of ``decoy`` (empty = not masked)."""
    return {covered[i] for i in _significant(text, decoy["start"], decoy["end"])} - {None}


def non_pii_changes(text: str, entities: list[dict], covered: list[str | None]):
    """(characters outside planted values, how many of them each label masked)."""
    inside = [False] * len(text)
    for e in entities:
        for i in range(e["start"], e["end"]):
            inside[i] = True
    total = 0
    changed: dict[str, int] = {}
    for i, label in enumerate(covered):
        if inside[i]:
            continue
        total += 1
        if label is not None:
            changed[label] = changed.get(label, 0) + 1
    return total, changed


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile; None for no values."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def _rate(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


# ---- evaluation ----


def evaluate(rows: list[dict], detect, na_labels=frozenset(), labels=baselines.EVAL_LABELS):
    """Metrics for one system over ``rows``. ``detect(text)`` returns spans or None."""
    stats = {label: {"n": 0, "leaked": 0, "decoys_masked": 0, "changed": 0} for label in labels}
    leaked_scored = n_scored = leaked_all = n_all = 0
    decoys = decoys_masked = 0
    non_pii_total = non_pii_changed = 0
    latencies: list[float] = []
    errors = 0
    slices: dict[str, dict[str, int]] = {}

    for row in rows:
        text = row["text"]
        started = time.perf_counter()
        try:
            spans = detect(text) or []
        except Exception:  # noqa: BLE001 - one bad row must not stop the run
            spans, errors = [], errors + 1
        latencies.append((time.perf_counter() - started) * 1000)
        covered = coverage(len(text), spans)
        sl = slices.setdefault(row.get("slice", "all"), {"n": 0, "leaked": 0, "d": 0, "dm": 0})

        for e in row["entities"]:
            leaked = is_leaked(text, e, covered)
            n_all += 1
            leaked_all += leaked
            if e["type"] in stats:
                stats[e["type"]]["n"] += 1
                stats[e["type"]]["leaked"] += leaked
            if e["type"] not in na_labels:
                n_scored += 1
                leaked_scored += leaked
                sl["n"] += 1
                sl["leaked"] += leaked

        for d in row.get("decoys", []):
            by = masked_by(text, d, covered)
            decoys += 1
            sl["d"] += 1
            if by:
                decoys_masked += 1
                sl["dm"] += 1
            for label in by:
                if label in stats:
                    stats[label]["decoys_masked"] += 1

        total, changed = non_pii_changes(text, row["entities"], covered)
        non_pii_total += total
        non_pii_changed += sum(changed.values())
        for label, count in changed.items():
            if label in stats:
                stats[label]["changed"] += count

    per_label = {}
    for label in labels:
        s = stats[label]
        if label in na_labels:
            per_label[label] = {**NULL_METRICS, "n": s["n"], "na": True}
            continue
        per_label[label] = {
            "leak_rate": _rate(s["leaked"], s["n"]),
            "over_redaction": _rate(s["decoys_masked"], decoys),
            "fidelity": round(1 - s["changed"] / non_pii_total, 4) if non_pii_total else None,
            "latency_p50_ms": None,  # latency is per text, not per label
            "latency_p95_ms": None,
            "n": s["n"],
            "na": False,
        }

    p50, p95 = percentile(latencies, 50), percentile(latencies, 95)
    return {
        "overall": {
            "leak_rate": _rate(leaked_scored, n_scored),
            "leak_rate_all_labels": _rate(leaked_all, n_all),
            "over_redaction": _rate(decoys_masked, decoys),
            "fidelity": round(1 - non_pii_changed / non_pii_total, 4) if non_pii_total else None,
            "latency_p50_ms": round(p50, 2) if p50 is not None else None,
            "latency_p95_ms": round(p95, 2) if p95 is not None else None,
            "entities_scored": n_scored,
            "decoys": decoys,
            "errors": errors,
        },
        "per_label": per_label,
        "per_slice": {
            name: {
                "leak_rate": _rate(v["leaked"], v["n"]),
                "over_redaction": _rate(v["dm"], v["d"]),
                "entities_scored": v["n"],
                "decoys": v["d"],
            }
            for name, v in sorted(slices.items())
        },
    }


def placeholder_system(note: str, na_labels=frozenset(), labels=baselines.EVAL_LABELS) -> dict:
    """The entry for a system that was not run: every number null."""
    return {
        "is_placeholder": True,
        "status": "not_run",
        "note": note,
        "na_labels": sorted(na_labels),
        "overall": {**NULL_METRICS, "leak_rate_all_labels": None},
        "per_label": {label: {**NULL_METRICS, "na": label in na_labels} for label in labels},
        "per_slice": {},
    }


# ---- /api/compare precomputation ----


def mask_with_placeholders(text: str, spans: list[dict]) -> tuple[str, list[dict]]:
    """``[LABEL_N]`` masking for a baseline's spans; overlapping spans are merged first."""
    merged: list[dict] = []
    for s in sorted(spans, key=lambda s: (s["start"], -(s["end"] - s["start"]))):
        if merged and s["start"] < merged[-1]["end"]:
            merged[-1]["end"] = max(merged[-1]["end"], s["end"])
            continue
        merged.append(dict(s))
    numbers: dict[tuple[str, str], str] = {}
    counts: dict[str, int] = {}
    parts, pos = [], 0
    for s in merged:
        value = text[s["start"] : s["end"]]
        key = (s["type"], value)
        if key not in numbers:
            counts[s["type"]] = counts.get(s["type"], 0) + 1
            numbers[key] = f"[{s['type']}_{counts[s['type']]}]"
        parts += [text[pos : s["start"]], numbers[key]]
        pos = s["end"]
    parts.append(text[pos:])
    return "".join(parts), merged


def compare_entry(system: str, detect, text: str) -> dict | None:
    """One system's /api/compare result for ``text`` (None if the system has no output)."""
    if system == "regex":
        r = engine.redact(text, "regex", "ai_prompt", store=VaultStore())
        return {"masked_text": r.masked_text, "spans": [s.to_dict() for s in r.spans],
                "latency_ms": r.latency_ms}  # fmt: skip
    started = time.perf_counter()
    spans = detect(text)
    latency = round((time.perf_counter() - started) * 1000, 2)
    if spans is None:
        return None
    masked, merged = mask_with_placeholders(text, spans)
    source = "model" if system in ("privacy_filter", "base_qwen", "finetuned") else "rule"
    return {
        "masked_text": masked,
        "spans": [
            {
                "start": s["start"],
                "end": s["end"],
                "label": s["type"],
                "source": source,
                "confidence": s.get("score", 1.0),
                "action": "masked",
            }
            for s in merged
        ],
        "latency_ms": latency,
    }


# ---- main ----


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:  # read only
        return [json.loads(line) for line in f if line.strip()]


def run(args: argparse.Namespace) -> int:
    rows = load_rows(Path(args.test))
    detectors: dict = {}
    systems: dict = {}
    extra: dict = {}
    previous: dict = {}
    if args.merge and Path(args.out).exists():
        # Re-run only some systems and keep everyone else's results as they are.
        previous = json.loads(Path(args.out).read_text(encoding="utf-8"))
        systems = dict(previous.get("systems", {}))
        extra = dict(previous.get("extra_systems", {}))
    for name in args.systems:
        na = baselines.NA_LABELS.get(name, frozenset())
        target = extra if name in baselines.EXTRA_SYSTEMS else systems
        try:
            started = time.perf_counter()
            detect = baselines.load(name)
            load_s = round(time.perf_counter() - started, 1)
        except baselines.SystemUnavailable as exc:
            print(f"{name}: not run ({exc})")
            target[name] = placeholder_system(f"not run: {exc}", na)
            continue
        try:
            warm = detect(rows[0]["text"])  # stubs return None; also warms the model up
        except Exception:  # noqa: BLE001 - a cold model endpoint may fail its first call
            warm = []
        if warm is None:
            print(f"{name}: not run (no model yet)")
            target[name] = placeholder_system("not run: no model available yet", na)
            continue
        print(f"{name}: running on {len(rows)} rows (load {load_s} s)")
        baselines.FALLBACKS["finetuned"] = 0
        result = evaluate(rows, detect, na)
        note = ""
        if name in ("base_qwen", "finetuned", "finetuned_model_only"):
            note = f"model served on Modal ({args.model_note}); latency includes the HTTP call"
        if name == "finetuned":
            note += f"; rows that fell back to rules-only: {baselines.FALLBACKS['finetuned']}"
        target[name] = {
            "is_placeholder": False,
            "status": "ok",
            "note": note,
            "na_labels": sorted(na),
            **result,
        }
        detectors[name] = detect
        o = result["overall"]
        print(
            f"  leak {o['leak_rate']} (all labels {o['leak_rate_all_labels']}), "
            f"over-redaction {o['over_redaction']}, fidelity {o['fidelity']}, "
            f"p50 {o['latency_p50_ms']} ms, p95 {o['latency_p95_ms']} ms, errors {o['errors']}"
        )

    results = {
        "is_placeholder": all(s.get("is_placeholder", True) for s in systems.values()),
        "generated_by": "ml/eval.py",
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "test_set": args.test,
        "rows": len(rows),
        "entities": sum(len(r["entities"]) for r in rows),
        "decoys": sum(len(r.get("decoys", [])) for r in rows),
        "metric_notes": {
            "leak_rate": "planted values with any letter/digit left visible; N/A labels excluded",
            "leak_rate_all_labels": "same, counting every planted value",
            "over_redaction": "decoys with any letter/digit masked",
            "fidelity": "characters outside planted values left unchanged",
            "latency": "per text after one warm-up call; CPU, except model systems (see note)",
            "na": "the system has no recognizer for this label: not counted as a miss",
        },
        "systems": systems,
    }
    if extra:
        results["extra_systems"] = extra
    out = Path(args.out)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")

    if args.compare_out:
        samples_path = next((Path(p) for p in args.samples if Path(p).exists()), None)
        if samples_path is None:
            print("no samples file found: skipped the /api/compare precomputation")
            return 0
        samples = json.loads(samples_path.read_text(encoding="utf-8"))
        compare = {}
        old = {}
        if args.merge and Path(args.compare_out).exists():
            old = json.loads(Path(args.compare_out).read_text(encoding="utf-8"))["samples"]
        for sample in samples:
            compare[sample["id"]] = {
                "results": {
                    name: (
                        compare_entry(name, detectors[name], sample["text"])
                        if name in detectors
                        else old.get(sample["id"], {}).get("results", {}).get(name)
                    )
                    for name in baselines.SYSTEMS
                }  # fmt: skip
            }
        Path(args.compare_out).write_text(
            json.dumps(
                {
                    "generated_by": "ml/eval.py",
                    "samples_file": str(samples_path.as_posix()),
                    "note": "null = system not run; /api/compare runs regex and finetuned live",
                    "samples": compare,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {args.compare_out} ({len(compare)} samples)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the detectors on the held-out set.")
    parser.add_argument("--test", default="data/test_heldout.jsonl")
    parser.add_argument("--out", default="data/results.json")
    parser.add_argument("--systems", nargs="+", default=list(baselines.SYSTEMS))
    parser.add_argument("--compare-out", default="data/compare_precomputed.json")
    parser.add_argument(
        "--samples",
        nargs="+",
        default=["data/samples.json", "shared/examples/samples.json"],
        help="first existing file is used",
    )
    parser.add_argument(
        "--merge",
        action="store_true",
        help="keep the other systems' results already in --out and --compare-out",
    )
    parser.add_argument(
        "--model-note",
        default="L4 GPU",
        help="where the model endpoint runs, recorded in the system's note",
    )
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
