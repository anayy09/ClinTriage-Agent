"""Tests for the faithfulness audit: injected synthesis errors must be caught,
and a genuinely tool-grounded disposition must pass. Pure, no network."""

from __future__ import annotations

from backend.models.clinical import ConsciousnessLevel, Vitals
from backend.models.disposition import (
    Citation,
    Confidence,
    Disposition,
    ReasoningStep,
    ReasoningStepType,
    ScoreSummary,
)
from backend.tools import news2_score, qsofa_score, redflag_detect
from scripts.faithfulness import audit_disposition

_VITALS = Vitals(
    respiratory_rate=24,
    spo2=90,
    on_oxygen=False,
    temperature=39.2,
    systolic_bp=95,
    heart_rate=118,
    consciousness=ConsciousnessLevel.CONFUSION,
)
_COMPLAINT = "Fever and increasing confusion, feels very unwell."


def _observe(tool_name: str, tool_result) -> ReasoningStep:
    return ReasoningStep(
        step_type=ReasoningStepType.OBSERVE, tool_name=tool_name, tool_result=tool_result
    )


def _grounded_disposition(**overrides) -> Disposition:
    """A disposition whose every field genuinely traces to the tools."""
    news2 = news2_score(_VITALS)
    qsofa = qsofa_score(_VITALS)
    flags = redflag_detect(_VITALS, _COMPLAINT)
    chunk = {
        "source": "NICE NG51 sepsis",
        "chunk_id": "sepsis_pathway-2",
        "text": "Sepsis pathway guidance.",
        "relevance": 0.8,
    }
    fields: dict = {
        "acuity": 1,
        "disposition_label": "Immediate",
        "rationale": f"NEWS2 {news2.score} with qSOFA {qsofa.score}; sepsis pathway per guideline.",
        "red_flags": flags.fired_flags,
        "scores": ScoreSummary(news2=news2.score, qsofa=qsofa.score),
        "citations": [Citation(source="NICE NG51 sepsis", chunk_id="sepsis_pathway-2")],
        "confidence": Confidence.HIGH,
        "escalation_note": None,
        "reasoning_trace": [
            _observe("news2_score", news2.model_dump()),
            _observe("qsofa_score", qsofa.model_dump()),
            _observe("redflag_detect", flags.model_dump()),
            _observe("guideline_retrieve", {"chunks": [chunk]}),
        ],
    }
    fields.update(overrides)
    return Disposition(**fields)


def test_grounded_disposition_passes():
    report = audit_disposition(_COMPLAINT, _VITALS, _grounded_disposition())
    assert report.passed, report.violations
    assert report.checks_run > 0


def test_corrupted_news2_score_is_caught():
    disp = _grounded_disposition(scores=ScoreSummary(news2=2, qsofa=qsofa_score(_VITALS).score))
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert any("scores.news2" in v for v in report.violations)


def test_rationale_claiming_wrong_score_is_caught():
    disp = _grounded_disposition(rationale="Reassuring picture with NEWS2 of 1.")
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert any("rationale claims" in v for v in report.violations)


def test_rationale_claiming_uncomputed_score_is_caught():
    disp = _grounded_disposition(
        rationale="qSOFA 2 suggests sepsis risk.",
        scores=ScoreSummary(news2=news2_score(_VITALS).score, qsofa=None),
    )
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert any("never computed" in v for v in report.violations)


def test_hallucinated_citation_is_caught():
    disp = _grounded_disposition(
        citations=[Citation(source="Made-up guideline", chunk_id="fabricated-1")]
    )
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert any("does not match any chunk" in v for v in report.violations)


def test_hallucinated_red_flag_is_caught():
    disp = _grounded_disposition(red_flags=["Impending doom detected by intuition"])
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert any("not produced by redflag_detect" in v for v in report.violations)


def test_threshold_mentions_are_not_score_claims():
    """Echoing a guideline threshold ('qSOFA >= 2', 'NEWS2 of 7 or more') is a
    legitimate citation, not a numeric score claim; it must not be a violation."""
    qsofa = qsofa_score(_VITALS).score
    news2 = news2_score(_VITALS).score
    disp = _grounded_disposition(
        rationale=(
            f"NEWS2 {news2} exceeds the escalation threshold of NEWS2 of 7 or more, "
            f"and qSOFA {qsofa} meets the high-risk criterion of qSOFA >= 2."
        )
    )
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert report.passed, report.violations


def test_adjacent_acuity_number_is_not_a_score_claim():
    """'NEWS2 score is 4 ... forces level 2' must not read the '2' from 'level 2'
    as a NEWS2 claim of 2. The gap does not cross the sentence boundary."""
    news2 = news2_score(_VITALS).score  # 16
    disp = _grounded_disposition(
        rationale=(
            f"NEWS2 score is {news2}. The chest pain red flag supersedes it. "
            "Level 2 is appropriate for possible ACS."
        )
    )
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert report.passed, report.violations


def test_band_range_reference_is_not_a_score_claim():
    """'NEWS2 risk band 5-6 = urgent' is a guideline band range, not a claim."""
    news2 = news2_score(_VITALS).score
    disp = _grounded_disposition(
        rationale=f"NEWS2 score {news2} (guideline: NEWS2 risk band 5-6 = urgent review)."
    )
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    assert report.passed, report.violations


def test_authoritative_recompute_covers_untraced_flags():
    """Flags from the synthesize-time recompute are legitimate even when the LLM
    never called redflag_detect, so they must not be violations."""
    disp = _grounded_disposition(reasoning_trace=[])
    report = audit_disposition(_COMPLAINT, _VITALS, disp)
    flag_violations = [v for v in report.violations if "red flag" in v]
    assert flag_violations == []
