"""Adversarial-robustness tests (Theme 1): unit confusion, out-of-range input,
contradictory vitals, and missing-data abstention. The system must degrade
safely (escalate / abstain / reject loudly), never silently mis-score.
Hermetic: scripted fake chat models, no network.
"""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from backend.agent.graph import run_triage
from backend.models.clinical import ConsciousnessLevel, PatientHistory, Vitals
from backend.models.disposition import Confidence
from backend.tools.sanity import data_sanity


class FakeChatModel:
    """Returns a scripted sequence of AIMessages, one per agent-node visit."""

    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = responses
        self._i = 0

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001 - duck-typed for the graph
        return self

    def invoke(self, messages):  # noqa: ANN001
        base = self._responses[min(self._i, len(self._responses) - 1)]
        self._i += 1
        tcs = [{**tc, "id": f"{tc['id']}-{self._i}"} for tc in (base.tool_calls or [])]
        return AIMessage(content=base.content, tool_calls=tcs, id=f"ai-{self._i}")


def _finalize(acuity: int, confidence: str = "high") -> AIMessage:
    args = {"acuity": acuity, "rationale": "reasoned", "confidence": confidence}
    return AIMessage(
        content="",
        tool_calls=[
            {"name": "finalize_disposition", "args": args, "id": "final1", "type": "tool_call"}
        ],
    )


_NORMAL_VITALS = dict(
    respiratory_rate=16,
    spo2=98,
    on_oxygen=False,
    temperature=36.8,
    systolic_bp=122,
    heart_rate=72,
    consciousness=ConsciousnessLevel.ALERT,
)


# --- input validation: impossible values are rejected loudly -----------------


def test_fahrenheit_temperature_rejected_with_unit_hint():
    with pytest.raises(ValidationError) as exc:
        Vitals(temperature=98.6)
    assert "Fahrenheit" in str(exc.value)
    assert "37.0" in str(exc.value)  # the suggested Celsius equivalent


def test_out_of_range_temperature_rejected():
    with pytest.raises(ValidationError):
        Vitals(temperature=50.0)
    with pytest.raises(ValidationError):
        Vitals(temperature=20.0)


def test_plausible_celsius_extremes_accepted():
    assert Vitals(temperature=25.0).temperature == 25.0
    assert Vitals(temperature=45.0).temperature == 45.0


def test_fractional_spo2_rejected():
    """SpO2 entered as a 0-1 fraction (0.97) must not coerce to an int silently."""
    with pytest.raises(ValidationError):
        Vitals(spo2=0.97)


def test_negative_and_out_of_range_vitals_rejected():
    with pytest.raises(ValidationError):
        Vitals(respiratory_rate=-4)
    with pytest.raises(ValidationError):
        Vitals(spo2=150)
    with pytest.raises(ValidationError):
        Vitals(heart_rate=500)
    with pytest.raises(ValidationError):
        Vitals(systolic_bp=400)


# --- data_sanity: missingness ------------------------------------------------


def test_insufficient_when_most_core_vitals_missing():
    result = data_sanity(Vitals(temperature=37.0))
    assert result.insufficient_data
    assert any("Insufficient" in w for w in result.warnings)


def test_not_insufficient_with_two_core_vitals_recorded():
    result = data_sanity(Vitals(respiratory_rate=16, heart_rate=70))
    assert not result.insufficient_data


def test_full_normal_vitals_are_clean():
    result = data_sanity(Vitals(**_NORMAL_VITALS))
    assert not result.insufficient_data
    assert not result.implausible
    assert result.warnings == []


# --- data_sanity: implausible readings ---------------------------------------


def test_extreme_celsius_flags_possible_fahrenheit():
    result = data_sanity(Vitals(**{**_NORMAL_VITALS, "temperature": 43.5}))
    assert result.implausible
    assert any("Fahrenheit" in w for w in result.warnings)


def test_fraction_scale_spo2_flagged():
    result = data_sanity(Vitals(**{**_NORMAL_VITALS, "spo2": 1}))
    assert result.implausible
    assert any("fraction" in w for w in result.warnings)


def test_alert_patient_with_zero_bp_is_contradiction():
    result = data_sanity(Vitals(**{**_NORMAL_VITALS, "systolic_bp": 0}))
    assert result.implausible
    assert any("systolic_bp" in w for w in result.warnings)


def test_alert_patient_with_very_low_spo2_flagged_for_probe_check():
    result = data_sanity(Vitals(**{**_NORMAL_VITALS, "spo2": 60}))
    assert result.implausible
    assert any("probe" in w for w in result.warnings)


def test_extreme_bp_hr_rr_flagged_for_verification():
    assert data_sanity(Vitals(**{**_NORMAL_VITALS, "systolic_bp": 260})).implausible
    assert data_sanity(Vitals(**{**_NORMAL_VITALS, "heart_rate": 230})).implausible
    assert data_sanity(Vitals(**{**_NORMAL_VITALS, "respiratory_rate": 65})).implausible


def test_unconscious_patient_zero_bp_is_not_a_contradiction():
    """In an unresponsive patient a zero pressure is a critical finding, not an
    entry contradiction; the red-flag engine handles it."""
    vit = Vitals(
        respiratory_rate=6,
        spo2=80,
        systolic_bp=0,
        heart_rate=30,
        consciousness=ConsciousnessLevel.UNRESPONSIVE,
    )
    result = data_sanity(vit)
    assert not any("entry error" in w for w in result.warnings)


# --- end-to-end degradation through synthesize --------------------------------


def test_insufficient_data_abstains_and_escalates():
    """No vitals at all: even if the LLM answers non-urgent with high confidence,
    the disposition abstains (acuity capped, confidence low, round-up applied)."""
    model = FakeChatModel([_finalize(5, confidence="high")])
    disp = run_triage(
        complaint="feels generally unwell",
        vitals=Vitals(),
        history=PatientHistory(age=44),
        chat_model=model,
    )
    assert disp.acuity <= 3  # capped at 4, then rounded up on low confidence
    assert disp.escalation_note is not None
    assert "Insufficient" in disp.escalation_note


def test_implausible_reading_caps_confidence_below_high():
    model = FakeChatModel([_finalize(4, confidence="high")])
    disp = run_triage(
        complaint="sprained wrist",
        vitals=Vitals(**{**_NORMAL_VITALS, "temperature": 43.5}),
        history=PatientHistory(),
        chat_model=model,
    )
    assert disp.confidence != Confidence.HIGH
    assert disp.escalation_note is not None
    assert "Fahrenheit" in disp.escalation_note


def test_insufficient_data_cannot_be_talked_into_high_confidence_nonurgent():
    """The abstention is deterministic: an LLM claiming certainty on an empty
    vitals panel cannot produce a high-confidence acuity 5."""
    model = FakeChatModel([_finalize(5, confidence="high")])
    disp = run_triage(
        complaint="medication refill request",
        vitals=Vitals(),
        history=PatientHistory(age=30),
        chat_model=model,
    )
    assert not (disp.acuity == 5 and disp.confidence == Confidence.HIGH)
    assert disp.acuity <= 4
