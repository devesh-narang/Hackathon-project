"""Build the results chart page (ml/charts/results.html) from data/results.json.

    python -m ml.make_chart

Every number on the page comes from data/results.json as ml/eval.py wrote it (AGENTS.md rule
17). A system that was not run is shown as "not run", never as a number. The page is one
self-contained HTML file (inline SVG, no external scripts), with a table view of every chart.
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "data" / "results.json"
OUT = ROOT / "ml" / "charts" / "results.html"

# Display names, in the order the systems are listed.
NAMES = {
    "finetuned": "obscura-india (rules + fine-tuned model)",
    "regex": "obscura-india rules only",
    "privacy_filter": "OpenAI privacy filter",
    "presidio": "Microsoft Presidio",
    "indic_pii": "indic-pii",
    "base_qwen": "Qwen3.5-2B, not trained",
    "finetuned_model_only": "Qwen3.5-2B, fine-tuned",
}
OURS = "finetuned"  # the one system highlighted in blue; everything else is gray

# (key in "overall", title, what good looks like, scale)
METRICS = [
    ("leak_rate_all_labels", "Personal data left visible", "lower is better", "pct"),
    ("over_redaction", "Decoys wrongly hidden", "lower is better", "pct"),
    ("fidelity", "Other text left intact", "higher is better", "pct"),
]
# Earlier model versions are kept in results.json as finetuned_v1 / finetuned_model_only_v1 etc.;
# the live one is "finetuned" / "finetuned_model_only" with a "model_version" field.
_VERSION_KEY = re.compile(r"finetuned(_model_only)?_(v\d+)")
LABELS_SHOWN = ["NAME", "ADDRESS", "DOB", "AADHAAR", "PAN", "PHONE", "UPI", "ACCOUNT", "CARD"]


def pct(v: float | None) -> str:
    return "not run" if v is None else f"{v * 100:.1f}%"


def nice_max(values: list[float | None]) -> float:
    """The smallest round axis end (5%, 10%, 20%, 25%, 50% or 100%) that fits every value."""
    top = max((v for v in values if v is not None), default=1.0)
    return next(m for m in (0.05, 0.1, 0.2, 0.25, 0.5, 1.0) if top <= m)


def bar_panel(
    title: str, note: str, rows: list[tuple[str, float | None, bool]], scale_max: float = 1.0
) -> str:
    """One horizontal bar chart on a 0-to-scale_max axis (0-100% by default; it always starts at
    zero). rows: (name, value 0-1, highlighted)."""
    width, label_w, bar_h, gap, top = 560, 250, 18, 10, 26
    plot_w = width - label_w - 60
    height = top + len(rows) * (bar_h + gap) + 24
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
    ]
    for frac in (0, 0.25, 0.5, 0.75, 1.0):  # hairline grid
        x = label_w + frac * plot_w
        tick = f"{frac * scale_max * 100:g}%"
        parts.append(f'<line class="grid" x1="{x}" y1="{top - 6}" x2="{x}" y2="{height - 20}"/>')
        parts.append(
            f'<text class="tick" x="{x}" y="{height - 6}" text-anchor="middle">{tick}</text>'
        )
    for i, (name, value, ours) in enumerate(rows):
        y = top + i * (bar_h + gap)
        parts.append(
            f'<text class="name{" ours" if ours else ""}" x="{label_w - 10}" y="{y + bar_h * 0.72}" '
            f'text-anchor="end">{escape(name)}</text>'
        )
        if value is None:
            parts.append(
                f'<text class="value muted" x="{label_w + 4}" y="{y + bar_h * 0.72}">not run</text>'
            )
            continue
        w = max(value / scale_max * plot_w, 2)
        parts.append(
            f'<g class="mark" tabindex="0"><title>{escape(name)}: {pct(value)}</title>'
            f'<rect class="hit" x="{label_w}" y="{y - gap / 2}" width="{plot_w + 60}" height="{bar_h + gap}"/>'
            f'<rect class="bar{" ours" if ours else ""}" x="{label_w}" y="{y}" width="{w:.1f}" '
            f'height="{bar_h}" rx="4"/></g>'
        )
        parts.append(
            f'<text class="value" x="{label_w + w + 6:.1f}" y="{y + bar_h * 0.72}">{pct(value)}</text>'
        )
    parts.append("</svg>")
    return (
        f'<figure class="panel"><figcaption><strong>{escape(title)}</strong>'
        f"<span>{escape(note)}</span></figcaption>{''.join(parts)}</figure>"
    )


def display(key: str) -> str:
    m = _VERSION_KEY.fullmatch(key)
    if m:
        return f"{m[2]}: " + ("model alone" if m[1] else "rules + model")
    return NAMES.get(key, key)


def versions(systems: dict) -> dict[str, dict[str, str]]:
    """{version: {"full": key, "alone": key}} for every evaluated model version, oldest first."""
    found: dict[str, dict[str, str]] = {}
    for key in systems:
        m = _VERSION_KEY.fullmatch(key)
        if m:
            found.setdefault(m[2], {})["alone" if m[1] else "full"] = key
    live = systems.get("finetuned", {}).get("model_version")
    if live:
        found[live] = {"full": "finetuned", "alone": "finetuned_model_only"}
    return dict(sorted(found.items(), key=lambda kv: int(kv[0][1:])))


def table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def build(results: dict) -> str:
    systems = {**results["systems"], **results.get("extra_systems", {})}

    def overall(key: str, metric: str):
        s = systems.get(key)
        if not s or s.get("status") != "ok":
            return None
        return s["overall"].get(metric)

    # --- 1. Before and after training: the model alone ---
    before_after = ["base_qwen", "finetuned_model_only"]  # "not run" until evaluated
    ba_panels = "".join(
        bar_panel(
            title,
            note,
            [(NAMES[k], overall(k, m), k == "finetuned_model_only") for k in before_after],
        )
        for m, title, note, _ in METRICS
    )
    ba_table = table(
        ["Model", *[t for _, t, _, _ in METRICS], "Median time per text"],
        [
            [NAMES[k], *[pct(overall(k, m)) for m, *_ in METRICS], ms(overall(k, "latency_p50_ms"))]
            for k in before_after
        ],
    )

    # --- 2. Model versions (only when more than one version was evaluated) ---
    vers = versions(systems)
    live = systems.get("finetuned", {}).get("model_version")
    version_section = ""
    if len(vers) > 1:
        vrows = [
            (f"{v}, {setup}", keys.get(part), v == live and part == "full")
            for part, setup in (("full", "rules + model"), ("alone", "model alone"))
            for v, keys in vers.items()
        ]
        v_panels = ""
        for m, title, note, _ in METRICS:
            vals = [(n, overall(k, m) if k else None, hi) for n, k, hi in vrows]
            # Versions differ by a few points, so zoom the axis (still from zero) to show it.
            v_panels += bar_panel(title, note, vals, nice_max([v for _, v, _ in vals]))
        v_table = table(
            ["Version", *[t for _, t, _, _ in METRICS], "Median time per text"],
            [
                [n, *[pct(overall(k, m) if k else None) for m, *_ in METRICS],
                 ms(overall(k, "latency_p50_ms") if k else None)]
                for n, k, _ in vrows
            ],
        )  # fmt: skip
        version_section = VERSIONS_TEMPLATE.format(
            names=escape(", ".join(vers)), live=escape(live or "?"), panels=v_panels, table=v_table
        )

    # --- 3. Every system ---
    order = [k for k in NAMES if k in results["systems"]]
    all_panels = "".join(
        bar_panel(title, note, [(NAMES[k], overall(k, m), k == OURS) for k in order])
        for m, title, note, _ in METRICS
    )
    all_table = table(
        ["System", *[t for _, t, _, _ in METRICS], "Median time per text"],
        [
            [NAMES[k], *[pct(overall(k, m)) for m, *_ in METRICS], ms(overall(k, "latency_p50_ms"))]
            for k in order
        ],
    )

    # --- 4. Per label: what each system leaves visible ---
    label_keys = [k for k in NAMES if k in systems]
    if version_section:  # add the other versions' columns, after the live ones
        label_keys += [k for v, keys in vers.items() if v != live for k in keys.values()]

    def header(key: str) -> str:
        tag = (
            f" ({live})" if version_section and key in ("finetuned", "finetuned_model_only") else ""
        )
        return display(key) + tag

    def label_leak(key: str, label: str) -> str:
        s = systems.get(key)
        if not s or s.get("status") != "ok":
            return "not run"
        cell = s.get("per_label", {}).get(label, {})
        if cell.get("na"):
            return "n/a"
        return pct(cell.get("leak_rate"))

    label_table = table(
        ["Label", *[header(k) for k in label_keys]],
        [[lab, *[label_leak(k, lab) for k in label_keys]] for lab in LABELS_SHOWN],
    )

    notes = results.get("metric_notes", {})
    sys_notes = "".join(
        f"<li><strong>{escape(display(k))}</strong>: {escape(s.get('note') or 'ok')}</li>"
        for k, s in systems.items()
        if s.get("note")
    )
    return TEMPLATE.format(
        rows=results["rows"],
        entities=results["entities"],
        decoys=results["decoys"],
        generated=escape(results.get("generated_at", "")),
        ba_panels=ba_panels,
        ba_table=ba_table,
        version_section=version_section,
        n_all=3 if version_section else 2,  # section numbers shift when versions are shown
        n_label=4 if version_section else 3,
        all_panels=all_panels,
        all_table=all_table,
        label_table=label_table,
        leak_note=escape(notes.get("leak_rate_all_labels", "")),
        over_note=escape(notes.get("over_redaction", "")),
        fid_note=escape(notes.get("fidelity", "")),
        sys_notes=sys_notes,
    )


def ms(v: float | None) -> str:
    if v is None:
        return "not run"
    return f"{v / 1000:.2f} s" if v >= 1000 else f"{v:.1f} ms"


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>obscura-india results</title>
<style>
.viz-root {{
  color-scheme: light;
  --surface-1: #ffffff; --page: #f9f9f9; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --border: rgba(11,11,11,0.10);
  --ours: #257de0; --other: #b4b4b4;
}}
@media (prefers-color-scheme: dark) {{
  :root:where(:not([data-theme="light"])) .viz-root {{
    color-scheme: dark;
    --surface-1: #191919; --page: #0b0b0b; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --border: rgba(255,255,255,0.10); --ours: #338ced; --other: #5e5e5e;
  }}
}}
:root[data-theme="dark"] .viz-root {{
  color-scheme: dark;
  --surface-1: #191919; --page: #0b0b0b; --text-primary: #efefef; --text-secondary: #9c9c9c;
  --grid: #303030; --border: rgba(255,255,255,0.10); --ours: #338ced; --other: #5e5e5e;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; }}
.viz-root {{ background: var(--page); color: var(--text-primary);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; padding: 32px 20px 48px; min-height: 100vh; }}
main {{ max-width: 1240px; margin: 0 auto; }}
h1 {{ font-size: 26px; margin: 0 0 4px; }}
h2 {{ font-size: 19px; margin: 40px 0 4px; }}
p.lede, p.sub {{ color: var(--text-secondary); margin: 0 0 16px; max-width: 75ch; }}
.panels {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }}
.panel {{ margin: 0; background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px 8px; }}
figcaption {{ display: flex; justify-content: space-between; gap: 8px; font-size: 14px; }}
figcaption span {{ color: var(--text-secondary); }}
svg {{ width: 100%; height: auto; display: block; overflow: visible; }}
svg text {{ font-family: inherit; }}
.grid {{ stroke: var(--grid); stroke-width: 1; }}
.tick {{ fill: var(--text-secondary); font-size: 11px; font-variant-numeric: tabular-nums; }}
.name {{ fill: var(--text-secondary); font-size: 12.5px; }}
.name.ours {{ fill: var(--text-primary); font-weight: 600; }}
.value {{ fill: var(--text-primary); font-size: 12px; font-variant-numeric: tabular-nums; }}
.value.muted {{ fill: var(--text-secondary); font-style: italic; }}
.bar {{ fill: var(--other); }}
.bar.ours {{ fill: var(--ours); }}
.hit {{ fill: transparent; }}
.mark:hover .bar, .mark:focus .bar {{ opacity: .8; }}
.mark:focus {{ outline: none; }}
.mark:focus .hit {{ stroke: var(--ours); stroke-width: 1; }}
details {{ margin-top: 10px; }}
summary {{ cursor: pointer; color: var(--text-secondary); font-size: 14px; }}
table {{ border-collapse: collapse; margin-top: 8px; font-size: 13.5px; background: var(--surface-1);
  border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }}
.scroll {{ overflow-x: auto; }}
th, td {{ padding: 7px 12px; text-align: right; border-bottom: 1px solid var(--grid);
  font-variant-numeric: tabular-nums; white-space: nowrap; }}
th:first-child, td:first-child {{ text-align: left; }}
th {{ font-weight: 600; color: var(--text-secondary); }}
ul.notes {{ color: var(--text-secondary); font-size: 13.5px; padding-left: 18px; }}
.key {{ display: flex; gap: 18px; font-size: 13px; color: var(--text-secondary); margin: 0 0 12px; }}
.key i {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }}
</style>
</head>
<body>
<div class="viz-root">
<main>
<h1>obscura-india: how much personal data gets through?</h1>
<p class="lede">Frozen test set: {rows} synthetic texts (English, Hinglish, Devanagari) with {entities}
planted personal values and {decoys} decoys (order IDs, UTRs, PF UANs) that must <em>not</em> be hidden.
Generated by <code>ml/eval.py</code> at {generated}. All IDs are synthetic.</p>

<h2>1. Before and after fine-tuning (the model alone, no rules)</h2>
<p class="sub">The same Qwen3.5-2B, the same prompt and the same test set: untrained versus trained
with Adaption AutoScientist. The untrained model does not answer in the required list format
(it writes its own JSON, often flagging decoys too), so the exact-match guard drops its answers and
nothing gets hidden: its 0% decoys and 100% intact text come from hiding nothing.</p>
<div class="key"><span><i style="background:var(--other)"></i>Qwen3.5-2B, not trained</span>
<span><i style="background:var(--ours)"></i>Qwen3.5-2B, fine-tuned</span></div>
<div class="panels">{ba_panels}</div>
<details><summary>Table view</summary><div class="scroll">{ba_table}</div></details>
{version_section}
<h2>{n_all}. Every system on the same test</h2>
<p class="sub">Blue is obscura-india as users get it: checksum rules plus the fine-tuned model. Gray is
everything else.</p>
<div class="panels">{all_panels}</div>
<details open><summary>Table view</summary><div class="scroll">{all_table}</div></details>

<h2>{n_label}. What each system leaves visible, by type</h2>
<p class="sub">Share of planted values of that type still readable. "n/a" means the system has no
detector for that type, so it is not counted as a miss in the overall leak rate it reports.</p>
<div class="scroll">{label_table}</div>

<h2>How to read this</h2>
<ul class="notes">
<li><strong>Personal data left visible</strong>: {leak_note}.</li>
<li><strong>Decoys wrongly hidden</strong>: {over_note}.</li>
<li><strong>Other text left intact</strong>: {fid_note}.</li>
{sys_notes}
</ul>
</main>
</div>
</body>
</html>
"""


VERSIONS_TEMPLATE = """
<h2>2. Model versions: {names}</h2>
<p class="sub">Each version is a separate AutoScientist training of the same Qwen3.5-2B, scored on the
same frozen test set. Blue is the version that is live now ({live}), as users get it: rules plus model.
</p>
<div class="panels">{panels}</div>
<details open><summary>Table view</summary><div class="scroll">{table}</div></details>
"""


def main() -> None:
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build(results), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
