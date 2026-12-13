"""The results chart page: numbers only from results.json, versions section only when needed."""

from ml import make_chart


def _system(leak: float, version: str | None = None) -> dict:
    s = {
        "status": "ok",
        "note": "",
        "overall": {
            "leak_rate_all_labels": leak,
            "over_redaction": 0.1,
            "fidelity": 0.98,
            "latency_p50_ms": 3000.0,
        },
        "per_label": {},
    }
    if version:
        s["model_version"] = version
    return s


def _results(**extra) -> dict:
    return {
        "rows": 3,
        "entities": 5,
        "decoys": 2,
        "generated_at": "2026-12-12T00:00:00Z",
        "systems": {"finetuned": _system(0.024, "v2"), "regex": _system(0.42)},
        "extra_systems": {"finetuned_model_only": _system(0.06), **extra},
    }


def test_one_version_has_no_versions_section():
    html = make_chart.build(_results())
    assert "Model versions" not in html
    assert "<h2>2. Every system" in html
    assert "2.4%" in html and "42.0%" in html


def test_archived_version_is_compared_with_the_live_one():
    html = make_chart.build(
        _results(finetuned_v1=_system(0.05), finetuned_model_only_v1=_system(0.09))
    )
    assert "Model versions: v1, v2" in html
    assert "live now (v2)" in html
    assert "<h2>3. Every system" in html
    assert "v1, rules + model" in html and "5.0%" in html and "9.0%" in html
    # The per-label table gains the other version's columns and names the live one.
    assert "<th>v1: rules + model</th>" in html
    assert "<th>obscura-india (rules + fine-tuned model) (v2)</th>" in html


def test_axis_zooms_to_a_round_end_that_fits():
    assert make_chart.nice_max([0.024, 0.072]) == 0.1
    assert make_chart.nice_max([0.136, None]) == 0.2
    assert make_chart.nice_max([0.998]) == 1.0
    assert make_chart.nice_max([]) == 1.0


def test_versions_sort_by_number_not_text():
    systems = {"finetuned_v10": {}, "finetuned_v9": {}, "finetuned": {"model_version": "v11"}}
    assert list(make_chart.versions(systems)) == ["v9", "v10", "v11"]


def test_missing_system_reads_not_run():
    assert make_chart.pct(None) == "not run"
