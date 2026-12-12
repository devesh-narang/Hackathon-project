"""Generate training TEMPLATES with Adaption Invent, then keep the clean ones.

A template is a realistic message with slot tokens instead of values, e.g.

    Sir mera {AADHAAR} wala KYC fail, order {ORDER_ID} ka refund {UPI} pe bhejo - {NAME}

``ml/build_data.py`` later fills the slots with synthetic values. Invent never sees or writes a
real value, and the frozen test set (data/test_heldout.jsonl) is never uploaded.

Every credit-spending step is two commands: first ``estimate`` (free, logged to
ml/credit_log.md), then ``run --yes`` once a human has approved the estimate.

    python -m ml.adaption_templates estimate pilot        # price 200 rows
    python -m ml.adaption_templates run pilot --yes       # spend: start the pilot
    python -m ml.adaption_templates fetch pilot           # wait, download to ml/raw/, report
    python -m ml.adaption_templates estimate main         # price ~900 rows
    python -m ml.adaption_templates run main --yes
    python -m ml.adaption_templates fetch main            # also writes ml/templates.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from ml.adaption_client import RAW_DIR, ROOT, client, log_credits

# The only slots Invent may use. Decoys are ORDER_ID, UTR and UAN.
ALLOWED_SLOTS = (
    "AADHAAR", "PAN", "PHONE", "UPI", "ACCOUNT", "CARD", "CVV", "EXPIRY", "OTP", "NAME",
    "ADDRESS", "EMAIL", "DOB", "ORDER_ID", "UTR", "UAN",
)  # fmt: skip
_SLOT_LIST = " ".join("{" + s + "}" for s in ALLOWED_SLOTS)

DATASET_PROMPT = f"""\
Realistic Indian customer-support, banking and app-logging messages, written as TEMPLATES.
Each prompt is one message in which every piece of personal data is replaced by a slot token.
Each completion is one short line naming the scenario and language (for example "KYC failure
ticket, Hinglish").

Scenarios, spread evenly: KYC-failure support tickets; refund disputes; bank SMS and OTP
notifications and their logs; call-centre agent notes; loan-collection notes; app and JSON log
lines; prompts someone would paste into ChatGPT asking for help with a customer message.

Write the message itself, exactly as the customer, agent, bank or app would write it. Do not
write instructions such as "Write a reply..." or "Draft a JSON log...": the only exception is the
ChatGPT scenario, where the prompt is what the person pastes into ChatGPT.

Language mix, roughly equal quarters: English; Hinglish (Hindi written in Roman script mixed with
English); Hindi in Devanagari script; mixed Devanagari plus Roman script in the same message.
When the message is Hindi, write it in Devanagari letters, not a description of it.

Use only slot tokens {_SLOT_LIST}. Never write real-looking numbers or names. Vary script, tone and
length (from one short SMS line to a few sentences, or one JSON log line). Include decoys like
{{ORDER_ID}}, {{UTR}} and {{UAN}} often, next to real personal data. Keep slot tokens exactly as
written: uppercase, in curly braces, never translated.
"""

# The pilot ran with an earlier version of DATASET_PROMPT. After it, two paragraphs were added
# (write the message itself; equal language quarters), because 24% of pilot rows were
# instructions and only 9% contained Devanagari.
# A third job adds what the first two lack most: Devanagari/mixed script, names and addresses
# (the model's main job, since rules cannot catch them) and log lines.
HINDI_FOCUS = """
This batch has a focus. At least half of the messages are in Devanagari or mixed Devanagari plus
Roman script. Most messages mention a person by {NAME} and many include {ADDRESS} or {DOB}. About
a quarter are app, server or JSON log lines. Keep including decoys {ORDER_ID}, {UTR} and {UAN}.
"""

# The fourth job (12 Dec, for training v2) asks for the cases a model gets wrong most often.
HARD_FOCUS = """
This batch is about HARD cases. Mix these evenly:
- Names written many ways: initials, surnames first, titles (Shri, Smt, Dr, Mr), nicknames, all
  caps, Devanagari, two or three different people {NAME#1} {NAME#2} in one message.
- Addresses written many ways: flat and house numbers, landmarks ("near ... temple"), village and
  district, PIN code, Devanagari, split over a line break, inside JSON.
- Tricky decoys right next to real data: {ORDER_ID}, {UTR} and {UAN} in the same sentence as
  {AADHAAR}, {ACCOUNT} or {PHONE}, with labels like "ref no", "txn id", "ticket" or "account".
- Long messages (4 to 8 sentences) and short ones (one line, no punctuation).
- Hindi in Devanagari, Hinglish in Roman script, and mixed script in one message.
Use the numbered form {NAME#1}, {NAME#2} when the same type appears more than once.
"""

JOBS = {
    # name: (rows, idempotency key, display name, dataset prompt)
    "pilot": (200, "dpdp-templates-pilot-v1", "dpdp-shield templates pilot", DATASET_PROMPT),
    "main": (900, "dpdp-templates-main-v1", "dpdp-shield templates main", DATASET_PROMPT),
    "hindi": (
        600, "dpdp-templates-hindi-v1", "dpdp-shield templates hindi",
        DATASET_PROMPT + HINDI_FOCUS,
    ),
    "hard": (
        3000, "dpdp-templates-hard-v1", "dpdp-shield templates hard",
        DATASET_PROMPT + HARD_FOCUS,
    ),
}  # fmt: skip
STATE_FILE = RAW_DIR / "invent_jobs.json"  # dataset ids of started jobs
TEMPLATES_OUT = ROOT / "ml" / "templates.jsonl"

_BRACED = re.compile(r"\{([^{}\n]{1,40})\}")
_LONG_DIGITS = re.compile(r"\d[\d\s-]{5,}\d")  # 7+ digit-ish runs look like a real ID
# Dates and times are not IDs: "2023-10-27T10:15:30Z", "27/10/2023", "10:15:30". Removed before
# the ID check so JSON log lines with timestamps are kept.
_DATES_TIMES = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?"
    r"|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}:\d{2}(?::\d{2})?"
)
_EMAILISH = re.compile(r"[\w.+-]+@[\w-]+")  # an inline email or UPI handle, not a slot


def check_template(text: str) -> tuple[bool, str]:
    """(ok, reason). A clean template has at least one slot, only allowed slot names, and no
    real-looking values written out."""
    if not isinstance(text, str) or not text.strip():
        return False, "empty"
    names = _BRACED.findall(text)
    slot_like = [n for n in names if re.fullmatch(r"[A-Z][A-Z_#0-9]*", n.strip())]
    if not slot_like:
        return False, "no slots"
    # {NAME#2} is the filler's numbered form (ml/build_data.py): the type is the part before #.
    bad = sorted({n for n in slot_like if re.sub(r"#\d+$", "", n.strip()) not in ALLOWED_SLOTS})
    if bad:
        return False, f"invalid slot {bad[0]}"
    unfilled = _DATES_TIMES.sub(" ", _BRACED.sub(" ", text))
    if _LONG_DIGITS.search(unfilled):
        return False, "real-looking number"
    if _EMAILISH.search(unfilled):
        return False, "real-looking email/UPI"
    return True, "ok"


# --- state ----------------------------------------------------------------------------------


def _state() -> dict:
    return json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}


def _save_state(state: dict) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _invent(job: str, *, estimate: bool):
    rows, key, name, prompt = JOBS[job]
    return client().datasets.invent(
        name=name,
        training_type="instruction_dataset",
        rows=rows,
        dataset_prompt=prompt,
        estimate=estimate,
        idempotency_key=key,
    )


# --- commands -------------------------------------------------------------------------------


def cmd_estimate(job: str) -> None:
    r = _invent(job, estimate=True)
    rows = JOBS[job][0]
    log_credits(
        f"templates {job}", "datasets.invent", "estimate", r.estimated_credits,
        r.available_credits,
        f"{rows} rows; domains {', '.join(r.domains) or '—'}; no duration given",
    )  # fmt: skip
    print(f"ESTIMATE {job}: {rows} rows")
    print(f"  estimated_credits: {r.estimated_credits:,.2f}")
    print(f"  available_credits: {r.available_credits:,.2f}")
    print("  duration: not returned by the API")
    print(f"  domains: {r.domains}  subdomains: {r.subdomains}")


def cmd_run(job: str, yes: bool) -> None:
    if not yes:
        raise SystemExit("Refusing to spend credits without --yes (approve the estimate first).")
    r = _invent(job, estimate=False)
    log_credits(
        f"templates {job}", "datasets.invent", "spend", r.estimated_credits, r.available_credits,
        f"dataset {r.id}; key {JOBS[job][1]}",
    )  # fmt: skip
    state = _state()
    state[job] = {"dataset_id": r.id, "idempotency_key": JOBS[job][1]}
    _save_state(state)
    print(f"STARTED {job}: dataset {r.id} status {r.status} constraints {r.constraints_status}")


def _download(job: str) -> Path:
    from adaption import APIConnectionError  # lazy, like the client itself

    dataset_id = _state()[job]["dataset_id"]
    c = client()
    # Invent can take well over an hour, so wait up to 4 h (polling is free). A dropped
    # connection while polling is retried: the job runs on Adaption's side regardless.
    deadline = time.time() + 4 * 3600
    while True:
        try:
            status = c.datasets.wait_for_completion(dataset_id, timeout=deadline - time.time())
            break
        except APIConnectionError:
            if time.time() > deadline:
                raise
            print(f"{job}: connection dropped while waiting; retrying in 60 s")
            time.sleep(60)
    print(f"{job}: status {status.status}")
    out = RAW_DIR / f"invent_{job}.jsonl"
    c.datasets.download(dataset_id, file_format="jsonl").write_to_file(out)
    return out


def extract(path: Path) -> tuple[list[str], dict[str, int]]:
    """Templates from a downloaded Invent file, plus counts of each rejection reason."""
    kept, reasons, seen = [], {}, set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        text = (row.get("enhanced_prompt") or row.get("prompt") or "").strip()
        ok, why = check_template(text)
        reasons[why] = reasons.get(why, 0) + 1
        if ok and text not in seen:
            seen.add(text)
            kept.append(text)
    return kept, reasons


def cmd_fetch(job: str, show: int) -> None:
    path = _download(job)
    kept, reasons = extract(path)
    total = sum(reasons.values())
    valid = reasons.get("ok", 0)
    print(f"{job}: {total} rows, {valid} valid ({valid / max(total, 1):.0%})")
    print(f"  rejection reasons: { {k: v for k, v in reasons.items() if k != 'ok'} }")
    print(f"  unique clean templates: {len(kept)}")
    for i, t in enumerate(kept[:show], 1):
        print(f"--- {i}\n{t}")
    write_all_templates()


def write_all_templates() -> list[str]:
    """Merge the clean templates of every downloaded job into ml/templates.jsonl."""
    merged: dict[str, None] = {}  # ordered set: job order, then row order
    for job in JOBS:
        path = RAW_DIR / f"invent_{job}.jsonl"
        if path.exists():
            merged.update(dict.fromkeys(extract(path)[0]))
    with TEMPLATES_OUT.open("w", encoding="utf-8", newline="\n") as f:
        for t in merged:
            f.write(json.dumps({"template": t}, ensure_ascii=False) + "\n")
    print(f"wrote {len(merged)} templates from all downloaded jobs to {TEMPLATES_OUT}")
    return list(merged)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("command", choices=["estimate", "run", "fetch"])
    p.add_argument("job", choices=sorted(JOBS))
    p.add_argument("--yes", action="store_true", help="approve spending credits (run only)")
    p.add_argument("--show", type=int, default=30, help="templates to print (fetch only)")
    a = p.parse_args()
    if a.command == "estimate":
        cmd_estimate(a.job)
    elif a.command == "run":
        cmd_run(a.job, a.yes)
    else:
        cmd_fetch(a.job, a.show)


if __name__ == "__main__":
    main()
