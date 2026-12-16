"""Command line for obscura-india: ``obscura-india mask`` and ``obscura-india scan``.

Both commands use the rules engine only (``shield.engine``, mode ``regex``): everything runs on
this machine, nothing is sent anywhere, and no value is ever printed by ``scan``.

* ``mask``: reads text from a file or stdin and writes it with personal data hidden.
* ``scan``: looks through files for personal data and exits 1 if it finds any. It is made for a
  pre-commit hook or a CI step that keeps real-looking Aadhaar, PAN or card numbers out of a
  repository, fixtures and logs. It reports ``path:line:column: LABEL`` and never the value.

There is deliberately no ``restore`` command: putting values back needs the vault, and
AGENTS.md rule 3 keeps the vault in memory only (never on disk), so a vault cannot outlive one
process. Use the API, the gateway or the Python package for the round trip.

Known fixtures: put ``# obscura: allow`` on a line, or record the findings you accept in a
baseline file (``scan --baseline FILE --update-baseline``, then ``scan --baseline FILE`` hides
them). The baseline holds only ``path``, ``line`` and ``label``: never a value, never a hash of
one, because a hash of a 10-digit phone or a 12-digit Aadhaar can be guessed back.

Exit codes of ``scan``: 0 clean, 1 new findings, 2 a file or the baseline could not be read.
"""

from __future__ import annotations

import argparse
import bisect
import json
import os
import sys
from collections.abc import Iterable, Iterator

from . import __version__, engine, rules

# What ``scan`` reports by default: identity and payment numbers whose presence in a repository
# is almost never intended. Phones, emails and UPI IDs show up legitimately in docs and tests,
# so they are opt-in (--labels, or --all).
DEFAULT_SCAN_LABELS = frozenset(
    {"AADHAAR", "PAN", "CARD", "GSTIN", "ACCOUNT", "CVV", "PASSPORT", "VOTER_ID", "DL", "API_KEY"}
)
ALLOW_MARKER = "obscura: allow"  # on the same line: "# obscura: allow" lets a known fake through
MAX_FILE_BYTES = 2_000_000
SKIP_DIRS = frozenset(
    {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
)


def _utf8_streams() -> None:
    """Windows consoles default to a legacy code page that cannot print Devanagari."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


# ---- mask ----


def _read_input(path: str) -> str:
    if path == "-":
        return sys.stdin.buffer.read().decode("utf-8", errors="replace")
    with open(path, "rb") as handle:
        return handle.read().decode("utf-8", errors="replace")


def _write_stdout(text: str) -> None:
    """UTF-8 to stdout without newline translation, so a file's line endings survive."""
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:
        sys.stdout.write(text)
        return
    sys.stdout.flush()
    buffer.write(text.encode("utf-8"))
    buffer.flush()


def cmd_mask(args: argparse.Namespace) -> int:
    try:
        text = _read_input(args.file)
    except OSError as exc:
        print(f"obscura-india: cannot read {args.file}: {type(exc).__name__}", file=sys.stderr)
        return 2
    result = engine.redact(text, "regex", args.preset)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            handle.write(result.masked_text)
    else:
        _write_stdout(result.masked_text)
    if args.stats:
        hidden = sum(1 for s in result.spans if s.action in ("masked", "ask"))
        print(f"obscura-india: {hidden} value(s) hidden", file=sys.stderr)
    return 0


# ---- scan ----


def _iter_files(paths: Iterable[str]) -> Iterator[str]:
    """The given files, plus every file under any directory (skipping vendored/build folders)."""
    for path in paths:
        if path != "-" and os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for name in sorted(files):
                    yield os.path.join(root, name)
        else:
            yield path


def _looks_binary(raw: bytes) -> bool:
    return b"\0" in raw[:8192]


def scan_text(text: str, labels: frozenset[str] | None, strict: bool) -> list[dict]:
    """Findings in ``text`` as {line, column, label, action}. ``labels=None`` means every label.

    Only spans the rules ``masked`` count, unless ``strict``: then the "ask" ones too (a number
    next to an Aadhaar word that fails the checksum, an unknown UPI handle).
    Never returns values."""
    line_starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            line_starts.append(i + 1)
    lines = text.split("\n")
    found = []
    for span in rules.find_spans(text):
        if span.action == "kept" or (span.action == "ask" and not strict):
            continue
        if labels is not None and span.label not in labels:
            continue
        line = bisect.bisect_right(line_starts, span.start) - 1
        if ALLOW_MARKER in lines[line].lower():
            continue
        found.append(
            {
                "line": line + 1,
                "column": span.start - line_starts[line] + 1,
                "label": span.label,
                "action": span.action,
            }
        )
    return found


BASELINE_VERSION = 1
Entry = tuple[str, int, str]  # (path, line, label)


def _norm_path(path: str) -> str:
    """The path as written in a baseline: relative to the folder you run from, with slashes."""
    if path == "-":
        return "<stdin>"
    try:
        path = os.path.relpath(path)
    except ValueError:  # another drive on Windows: keep it as it is
        pass
    return path.replace("\\", "/")


def load_baseline(path: str) -> set[Entry]:
    """Entries of a baseline file. Raises OSError, or ValueError if the file is not a baseline."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    items = data.get("findings") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError("not a baseline file")
    entries: set[Entry] = set()
    for item in items:
        if not (
            isinstance(item, dict)
            and isinstance(item.get("path"), str)
            and isinstance(item.get("line"), int)
            and isinstance(item.get("label"), str)
        ):
            raise ValueError("bad baseline entry")
        entries.add((item["path"], item["line"], item["label"]))
    return entries


def write_baseline(path: str, entries: Iterable[Entry]) -> None:
    findings = [{"path": p, "line": n, "label": lab} for p, n, lab in sorted(entries)]
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"version": BASELINE_VERSION, "findings": findings}, handle, indent=2)
        handle.write("\n")


def cmd_scan(args: argparse.Namespace) -> int:
    if args.all:
        labels = None
    elif args.labels:
        labels = frozenset(x.strip().upper() for x in args.labels.split(",") if x.strip())
    else:
        labels = DEFAULT_SCAN_LABELS
    if args.update_baseline and not args.baseline:
        print("obscura-india: --update-baseline needs --baseline FILE", file=sys.stderr)
        return 2
    known: set[Entry] = set()
    if args.baseline and not (args.update_baseline and not os.path.exists(args.baseline)):
        try:
            known = load_baseline(args.baseline)
        except (OSError, ValueError) as exc:  # json.JSONDecodeError is a ValueError
            hint = (
                " Create it with --update-baseline." if isinstance(exc, FileNotFoundError) else ""
            )
            print(
                f"obscura-india: cannot read baseline {args.baseline}: {type(exc).__name__}.{hint}",
                file=sys.stderr,
            )
            return 2
    report: list[dict] = []
    scanned: set[str] = set()  # files really looked at (not skipped as binary or too big)
    unreadable = 0
    for path in _iter_files(args.paths):
        try:
            if path == "-":
                raw = sys.stdin.buffer.read()
            else:
                if os.path.getsize(path) > MAX_FILE_BYTES:
                    continue  # a data dump, not source text
                with open(path, "rb") as handle:
                    raw = handle.read()
        except OSError as exc:
            print(f"obscura-india: cannot read {path}: {type(exc).__name__}", file=sys.stderr)
            unreadable += 1
            continue
        if _looks_binary(raw):
            continue
        text = raw.decode("utf-8", errors="replace")
        scanned.add(_norm_path(path))
        for finding in scan_text(text, labels, args.strict):
            report.append({"path": "<stdin>" if path == "-" else path, **finding})

    if args.update_baseline:
        # Entries of files that were not scanned this time stay; scanned files are replaced.
        current = {(_norm_path(f["path"]), f["line"], f["label"]) for f in report}
        entries = {e for e in known if e[0] not in scanned} | current
        write_baseline(args.baseline, entries)
        if not args.quiet:
            print(
                f"obscura-india: baseline {args.baseline} now has {len(entries)} entries "
                f"({len(current)} from this scan). Only path, line and label are stored.",
                file=sys.stderr,
            )
        return 2 if unreadable else 0
    hidden = 0
    if args.baseline:
        fresh = [f for f in report if (_norm_path(f["path"]), f["line"], f["label"]) not in known]
        hidden, report = len(report) - len(fresh), fresh

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif not args.quiet:
        for f in report:
            print(f"{f['path']}:{f['line']}:{f['column']}: {f['label']} found")
    if hidden and not args.quiet:
        print(
            f"obscura-india: {hidden} known finding(s) hidden by {args.baseline}.", file=sys.stderr
        )
    if report and not args.quiet:
        files = len({f["path"] for f in report})
        print(
            f"obscura-india: {len(report)} finding(s) in {files} file(s). Values are not shown. "
            f'Add "{ALLOW_MARKER}" to a line to let a made-up value through, or accept '
            f"them with --baseline FILE --update-baseline.",
            file=sys.stderr,
        )
    if unreadable:
        return 2
    return 1 if report else 0


# ---- entry point ----


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="obscura-india",
        description="Hide or find Indian personal data in text. "
        "Rules only: nothing leaves this machine.",
    )
    parser.add_argument("--version", action="version", version=f"obscura-india {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    mask = sub.add_parser("mask", help="write a copy of a text with personal data hidden")
    mask.add_argument("file", nargs="?", default="-", help="input file (default: stdin)")
    mask.add_argument(
        "--preset",
        choices=sorted(["ai_prompt", "support_screen", "log_file"]),
        default="log_file",
        help="log_file [AADHAAR:19d8] (default), ai_prompt [AADHAAR_1], "
        "support_screen XXXX XXXX 2346",
    )
    mask.add_argument("-o", "--output", help="write here instead of stdout")
    mask.add_argument("--stats", action="store_true", help="print how many values were hidden")
    mask.set_defaults(run=cmd_mask)

    scan = sub.add_parser("scan", help="find personal data in files; exit 1 if any is found")
    scan.add_argument("paths", nargs="+", help="files or folders to scan ('-' reads stdin)")
    scan.add_argument(
        "--labels",
        help="comma-separated labels to report (default: identity and payment numbers, "
        "not phone, email or UPI)",
    )
    scan.add_argument("--all", action="store_true", help="report every label the rules find")
    scan.add_argument("--strict", action="store_true", help="also report uncertain ('ask') matches")
    scan.add_argument("--format", choices=["text", "json"], default="text")
    scan.add_argument(
        "--baseline",
        metavar="FILE",
        help="hide findings already listed in this file (path, line and label only; "
        "run from the repository root so paths match)",
    )
    scan.add_argument(
        "--update-baseline",
        action="store_true",
        help="write this scan's findings into the --baseline file and exit 0",
    )
    scan.add_argument("-q", "--quiet", action="store_true", help="print nothing, only exit code")
    scan.set_defaults(run=cmd_scan)
    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_streams()
    args = build_parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
