"""`obscura-india scan --baseline`: accept the fixtures you have, fail on anything new.

All values are made up: the Aadhaar passes Verhoeff, the PAN follows the PAN pattern.
"""

import json

import pytest

from shield import cli

AADHAAR = "2341 2341 2346"
PAN = "ABCPE1234F"
BASELINE = "baseline.json"


def norm(path: str) -> str:
    """A path as printed by scan: Windows shows .\\new.py for a folder scan."""
    return path.replace("\\", "/").removeprefix("./")


def run(argv, capsys):
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A folder with one fixture file that holds a made-up Aadhaar. Paths are relative to it."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "fixtures.py").write_text(f'x = 1\nAADHAAR = "{AADHAAR}"\n', encoding="utf-8")
    (tmp_path / "clean.py").write_text("y = 2\n", encoding="utf-8")
    return tmp_path


def test_update_baseline_records_where_but_never_the_value(repo, capsys):
    code, _, err = run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    assert code == 0 and "1 from this scan" in err
    text = (repo / BASELINE).read_text(encoding="utf-8")
    assert "2341" not in text  # no value, and no hash of one
    data = json.loads(text)
    assert data["version"] == 1
    assert data["findings"] == [{"path": "fixtures.py", "line": 2, "label": "AADHAAR"}]


def test_known_findings_are_hidden_and_the_scan_passes(repo, capsys):
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    code, out, err = run(["scan", ".", "--baseline", BASELINE], capsys)
    assert code == 0 and out == ""
    assert "1 known finding(s) hidden" in err


def test_a_new_finding_still_fails_and_only_it_is_reported(repo, capsys):
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    (repo / "new.py").write_text(f'PAN = "{PAN}"\n', encoding="utf-8")
    code, out, _ = run(["scan", ".", "--baseline", BASELINE], capsys)
    assert code == 1
    assert "new.py:1:" in out and "PAN" in out and "fixtures.py" not in out


def test_a_moved_finding_shows_up_again_until_the_baseline_is_updated(repo, capsys):
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    moved = f'# a new first line\nx = 1\nAADHAAR = "{AADHAAR}"\n'
    (repo / "fixtures.py").write_text(moved, encoding="utf-8")
    code, out, _ = run(["scan", ".", "--baseline", BASELINE], capsys)
    assert code == 1 and "fixtures.py:3:" in out  # a false alarm is safer than a missed leak
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    code, _, _ = run(["scan", ".", "--baseline", BASELINE], capsys)
    assert code == 0


def test_json_output_lists_only_new_findings(repo, capsys):
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    (repo / "new.py").write_text(f'PAN = "{PAN}"\n', encoding="utf-8")
    _, out, _ = run(["scan", ".", "--baseline", BASELINE, "--format", "json"], capsys)
    report = json.loads(out)
    assert [(norm(f["path"]), f["label"]) for f in report] == [("new.py", "PAN")]
    assert AADHAAR not in out and PAN not in out


def test_updating_with_a_partial_scan_keeps_entries_of_files_not_scanned(repo, capsys):
    (repo / "other.py").write_text(f'OTHER_AADHAAR = "{AADHAAR}"\n', encoding="utf-8")
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    # Only fixtures.py is scanned this time (as a pre-commit hook does with changed files).
    run(["scan", "fixtures.py", "--baseline", BASELINE, "--update-baseline"], capsys)
    paths = {f["path"] for f in json.loads((repo / BASELINE).read_text("utf-8"))["findings"]}
    assert paths == {"fixtures.py", "other.py"}


def test_updating_drops_entries_of_a_file_that_was_cleaned(repo, capsys):
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    (repo / "fixtures.py").write_text("x = 1\n", encoding="utf-8")
    run(["scan", ".", "--baseline", BASELINE, "--update-baseline"], capsys)
    assert json.loads((repo / BASELINE).read_text("utf-8"))["findings"] == []


def test_a_missing_baseline_is_an_error_not_a_pass(repo, capsys):
    code, out, err = run(["scan", ".", "--baseline", "nope.json"], capsys)
    assert code == 2 and "cannot read baseline" in err and "--update-baseline" in err
    assert out == ""


def test_a_broken_baseline_is_an_error(repo, capsys):
    (repo / BASELINE).write_text("{not json", encoding="utf-8")
    code, _, err = run(["scan", ".", "--baseline", BASELINE], capsys)
    assert code == 2 and "cannot read baseline" in err
    (repo / BASELINE).write_text('{"findings": [{"path": 1}]}', encoding="utf-8")
    assert run(["scan", ".", "--baseline", BASELINE], capsys)[0] == 2


def test_update_baseline_needs_a_baseline_file(repo, capsys):
    code, _, err = run(["scan", ".", "--update-baseline"], capsys)
    assert code == 2 and "--baseline FILE" in err


def test_scan_without_a_baseline_is_unchanged(repo, capsys):
    code, out, _ = run(["scan", "."], capsys)
    assert code == 1 and "fixtures.py:2:" in out
