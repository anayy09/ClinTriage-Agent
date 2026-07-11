"""Phase 1 exit: models import cleanly and Disposition round-trips serialization."""

from __future__ import annotations

from backend.models import (
    Citation,
    Confidence,
    Disposition,
    ReasoningStep,
    ReasoningStepType,
    ScoreSummary,
    Vitals,
    acuity_label,
)


def test_disposition_round_trip():
    """A fully populated Disposition survives model -> JSON -> model unchanged."""
    original = Disposition(
        acuity=1,
        disposition_label=acuity_label(1),
        rationale="Critical hypoxia and altered mentation; sepsis pathway indicated.",
        red_flags=["SpO2 < 92%", "New confusion"],
        scores=ScoreSummary(news2=9, qsofa=2),
        citations=[Citation(source="NICE NG51 sepsis", chunk_id="ng51-0007")],
        confidence=Confidence.HIGH,
        escalation_note=None,
        reasoning_trace=[
            ReasoningStep(step_type=ReasoningStepType.THINK, content="Score NEWS2 first."),
            ReasoningStep(
                step_type=ReasoningStepType.ACT,
                tool_name="news2_score",
                tool_args={"respiratory_rate": 24, "spo2": 90},
            ),
            ReasoningStep(
                step_type=ReasoningStepType.OBSERVE,
                tool_name="news2_score",
                tool_result={"score": 9, "risk_band": "high"},
            ),
        ],
    )

    dumped = original.model_dump_json()
    restored = Disposition.model_validate_json(dumped)

    assert restored == original
    # Shape matches CLAUDE.md section 3.
    as_dict = original.model_dump()
    assert set(as_dict) == {
        "acuity",
        "disposition_label",
        "rationale",
        "red_flags",
        "scores",
        "citations",
        "confidence",
        "escalation_note",
        "reasoning_trace",
    }
    assert as_dict["scores"] == {"news2": 9, "qsofa": 2}
    assert as_dict["citations"][0] == {"source": "NICE NG51 sepsis", "chunk_id": "ng51-0007"}


def test_vitals_missing_is_none_not_zero():
    """A missing vital stays None; it must not silently become zero."""
    v = Vitals(respiratory_rate=24)
    assert v.spo2 is None
    assert v.systolic_bp is None
    assert v.model_dump()["heart_rate"] is None


def test_acuity_label_mapping():
    assert acuity_label(1) == "Immediate"
    assert acuity_label(5) == "Non-urgent"
