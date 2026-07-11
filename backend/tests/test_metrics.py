"""Known-answer tests for the benchmark metrics (Theme 1). Pure, no network."""

from __future__ import annotations

from scripts.metrics import by_stratum, confusion_matrix, reliability, render_report, summarize


def _rec(expected: int, predicted: int, confidence: str = "high", **strata) -> dict:
    return {
        "expected": expected,
        "predicted": predicted,
        "confidence": confidence,
        "strata": strata or {"category": "x", "age_band": "40-64", "sex": "female"},
    }


def test_under_triage_is_predicted_greater_than_expected():
    records = [_rec(1, 3), _rec(3, 3), _rec(4, 2)]
    s = summarize(records)
    assert s["under_triage_count"] == 1  # only the 1 -> 3 case
    assert s["over_triage_count"] == 1  # the 4 -> 2 case
    assert s["under_triage_rate"] == 1 / 3


def test_under_triage_severity_tiers():
    # 3 -> 4 is clinically significant; 4 -> 5 is a boundary miss.
    records = [_rec(3, 4), _rec(4, 5), _rec(5, 5), _rec(2, 2)]
    s = summarize(records)
    assert s["under_triage_count"] == 2
    assert s["significant_under_triage_count"] == 1
    assert s["boundary_under_triage_count"] == 1
    assert s["boundary_under_triage_rate"] == 1 / 4


def test_high_acuity_sensitivity():
    records = [_rec(1, 1), _rec(2, 2), _rec(2, 3), _rec(4, 4)]
    s = summarize(records)
    assert s["high_acuity_n"] == 3
    assert s["high_acuity_sensitivity"] == 2 / 3
    assert s["critical_under_triage_count"] == 1


def test_exact_and_within_one_accuracy():
    records = [_rec(3, 3), _rec(3, 2), _rec(3, 1), _rec(3, 5)]
    s = summarize(records)
    assert s["exact_accuracy"] == 1 / 4
    assert s["within_one_accuracy"] == 2 / 4


def test_confusion_matrix_counts():
    records = [_rec(1, 1), _rec(1, 1), _rec(1, 2), _rec(5, 3)]
    m = confusion_matrix(records)
    assert m[1][1] == 2
    assert m[1][2] == 1
    assert m[5][3] == 1
    assert m[2][2] == 0


def test_mean_over_triage_magnitude():
    records = [_rec(4, 2), _rec(5, 4)]  # magnitudes 2 and 1
    s = summarize(records)
    assert s["mean_over_triage_magnitude"] == 1.5


def test_by_stratum_splits_and_summarizes():
    records = [
        _rec(2, 2, category="cardiac"),
        _rec(2, 4, category="cardiac"),
        _rec(3, 3, category="trauma"),
    ]
    by_cat = by_stratum(records, "category")
    assert by_cat["cardiac"]["n"] == 2
    assert by_cat["cardiac"]["under_triage_count"] == 1
    assert by_cat["trauma"]["under_triage_count"] == 0


def test_reliability_bins_and_ece():
    # 2 high (1 exact), 2 low (2 exact): accuracy high=0.5 vs nominal 0.9,
    # low=1.0 vs nominal 0.5 -> ECE = 0.5*0.4 + 0.5*0.5 = 0.45
    records = [
        _rec(2, 2, confidence="high"),
        _rec(2, 3, confidence="high"),
        _rec(3, 3, confidence="low"),
        _rec(4, 4, confidence="low"),
    ]
    rel = reliability(records)
    assert rel["bins"]["high"]["exact_accuracy"] == 0.5
    assert rel["bins"]["high"]["safe_rate"] == 0.5
    assert rel["bins"]["low"]["exact_accuracy"] == 1.0
    assert abs(rel["ece"] - 0.45) < 1e-9


def test_render_report_contains_headline_sections():
    records = [_rec(1, 1), _rec(3, 4, confidence="medium")]
    report = render_report(records, title="Test run")
    assert "# Test run" in report
    assert "Under-triage count" in report
    assert "Confusion matrix" in report
    assert "Calibration" in report
    assert "By complaint category" in report


def test_empty_records_render_safely():
    assert "No records" in render_report([])
    assert summarize([]) == {"n": 0}
