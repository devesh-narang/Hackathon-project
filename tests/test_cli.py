"""Tests for shield.cli: ``obscura-india mask`` and ``obscura-india scan``.

All values are synthetic: the Aadhaar passes Verhoeff, the PAN follows the PAN pattern.
"""

import io
import json
import re
import subprocess
import sys

import pytest

from shield import cli

AADHAAR = "2341 2341 2346"
PAN = "ABCPE1234F"


def run(argv, capsys, stdin: str | None = None, monkeypatch=None):
    if stdin is not None:
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(stdin.encode("utf-8"))))
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "clean.txt").write_text("nothing personal here\n", encoding="utf-8")
    (tmp_path / "leak.py").write_text(f'x = 1\nAADHAAR = "{AADHAAR}"\n', encoding="utf-8")
    return tmp_path


# --- scan ---


def test_scan_reports_where_but_never_the_value(repo, capsys):
    code, out, err = run(["scan", str(repo / "leak.py")], capsys)
    assert code == 1
    assert re.search(r"leak\.py:2:12: AADHAAR found", out)
    assert "2341" not in out + err  # no part of the value is printed


def test_scan_clean_file_exits_zero(repo, capsys):
    assert run(["scan", str(repo / "clean.txt")], capsys)[0] == 0


def test_scan_walks_folders_but_skips_vendored_and_binary_files(repo, capsys):
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / "dep.js").write_text(f"{AADHAAR}\n", encoding="utf-8")
    (repo / "blob.bin").write_bytes(b"\0\0" + AADHAAR.encode())
    code, out, _ = run(["scan", str(repo)], capsys)
    assert code == 1
    assert "leak.py" in out and "node_modules" not in out and "blob.bin" not in out


def test_order_ids_that_look_like_aadhaar_are_not_flagged(tmp_path, capsys):
    f = tmp_path / "orders.log"
    f.write_text("Order ID 2341 2341 2346 shipped; UTR 234123412346\n", encoding="utf-8")
    assert run(["scan", str(f)], capsys)[0] == 0


def test_allow_marker_lets_a_made_up_value_through(tmp_path, capsys):
    f = tmp_path / "fixture.py"
    f.write_text(f'A = "{AADHAAR}"  # obscura: allow\nB = "{PAN}"\n', encoding="utf-8")
    code, out, _ = run(["scan", str(f)], capsys)
    assert code == 1 and "fixture.py:2:" in out and "fixture.py:1:" not in out


def test_default_labels_skip_phones_but_labels_and_all_find_them(tmp_path, capsys):
    f = tmp_path / "contact.txt"
    f.write_text("call me on 9876543210\n", encoding="utf-8")
    assert run(["scan", str(f)], capsys)[0] == 0
    assert run(["scan", "--labels", "phone", str(f)], capsys)[0] == 1
    assert run(["scan", "--all", str(f)], capsys)[0] == 1


def test_strict_also_reports_uncertain_matches(tmp_path, capsys):
    f = tmp_path / "typo.txt"
    f.write_text("aadhaar 2341 2341 2347\n", encoding="utf-8")  # fails the checksum
    assert run(["scan", str(f)], capsys)[0] == 0
    assert run(["scan", "--strict", str(f)], capsys)[0] == 1


def test_json_format_and_multiline_positions(tmp_path, capsys):
    f = tmp_path / "split.txt"
    f.write_text(f"first line\nmera aadhaar 2341\n2341\n2346 hai\n{PAN}\n", encoding="utf-8")
    code, out, _ = run(["scan", "--format", "json", str(f)], capsys)
    report = json.loads(out)
    assert code == 1
    assert [(r["line"], r["label"]) for r in report] == [(2, "AADHAAR"), (5, "PAN")]
    assert report[0]["column"] == 14 and "2341" not in out


def test_unreadable_path_exits_two(tmp_path, capsys):
    code, _, err = run(["scan", str(tmp_path / "missing.txt")], capsys)
    assert code == 2 and "cannot read" in err


def test_quiet_prints_nothing(repo, capsys):
    code, out, err = run(["scan", "-q", str(repo / "leak.py")], capsys)
    assert (code, out, err) == (1, "", "")


def test_scan_reads_stdin(capsys, monkeypatch):
    code, out, _ = run(["scan", "-"], capsys, stdin=f"pan {PAN}\n", monkeypatch=monkeypatch)
    assert code == 1 and "<stdin>:1:5: PAN found" in out


# --- mask ---


def test_mask_defaults_to_log_tags(tmp_path, capsys):
    f = tmp_path / "log.txt"
    f.write_bytes(f"aadhaar {AADHAAR}, pan {PAN}\n".encode())  # bytes: same on every OS
    code, out, _ = run(["mask", str(f)], capsys)
    assert code == 0 and AADHAAR not in out and PAN not in out
    assert re.fullmatch(r"aadhaar \[AADHAAR:[0-9a-f]{4}\], pan \[PAN:[0-9a-f]{4}\]\n", out)


def test_mask_ai_prompt_preset_from_stdin(capsys, monkeypatch):
    code, out, err = run(
        ["mask", "--preset", "ai_prompt", "--stats"],
        capsys,
        stdin=f"aadhaar {AADHAAR}",
        monkeypatch=monkeypatch,
    )
    assert code == 0 and out == "aadhaar [AADHAAR_1]" and "1 value(s) hidden" in err


def test_mask_writes_an_output_file_in_utf8(tmp_path, capsys):
    src, dst = tmp_path / "in.txt", tmp_path / "out.txt"
    src.write_text(f"नमस्ते आधार {AADHAAR}", encoding="utf-8")
    assert run(["mask", "--preset", "ai_prompt", "-o", str(dst), str(src)], capsys)[0] == 0
    assert dst.read_text(encoding="utf-8") == "नमस्ते आधार [AADHAAR_1]"


def test_mask_missing_file_exits_two(tmp_path, capsys):
    assert run(["mask", str(tmp_path / "nope.txt")], capsys)[0] == 2


# --- the installed entry points ---


def test_python_dash_m_shield_runs():
    out = subprocess.run(
        [sys.executable, "-m", "shield", "--version"], capture_output=True, text=True, check=True
    )
    assert out.stdout.startswith("obscura-india ")
