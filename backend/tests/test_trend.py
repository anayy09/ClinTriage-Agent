"""Known-answer tests for the NEWS2 trend tool and the deterministic
deterioration floor (Theme 2, serial vitals). Hermetic: no network."""

from __future__ import annotations

from langchain_core.messages import AIMessage

from backend.agent.graph import run_triage
from backend.models.clinical import ConsciousnessLevel, PatientHistory, Vitals
from backend.models.tools import News2RiskBand
from backend.tools import news2_score, news2_trend

_BASELINE = Vitals(
    respiratory_rate=16,
    spo2=97,
    on_oxygen=False,
    temperature=36.9,
    systolic_bp=124,
    heart_rate=78,
    consciousness=ConsciousnessLevel.ALERT,
)  # NEWS2 0

_WORSE = Vitals(
    respiratory_rate=22,
    spo2=94,
    on_oxygen=False,
    temperature=38.4,
    systolic_bp=104,
    heart_rate=104,
    consciousness=ConsciousnessLevel.ALERT,
)  # RR 2 + SpO2 1 + temp 1 + SBP 1 + HR 1 = NEWS2 6


class FakeChatModel:
    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = responses
        self._i = 0

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        return self

    def invoke(self, messages):  # noqa: ANN001
        base = self._responses[min(self._i, len(self._responses) - 1)]
        self._i += 1
        tcs = [{**tc, "id": f"{tc['id']}-{self._i}"} for tc in (base.tool_calls or [])]
        return AIMessage(content=base.content, tool_calls=tcs, id=f"ai-{self._i}")


def _finalize(acuity: int, confidence: str = "high") -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "finalize_disposition",
                "args": {"acuity": acuity, "rationale": "reasoned", "confidence": confidence},
                "id": "final1",
                "type": "tool_call",
            }
        ],
    )


# --- the pure tool -------------------------------------------------------------


def test_known_answer_delta():
    result = news2_trend(_BASELINE, _WORSE)
    assert result.available
    assert result.previous_score == 0
    assert result.current_score == 6
    assert result.delta == 6
    assert result.worsening


def test_rise_of_two_is_worsening_but_one_is_not():
    v1 = Vitals(**{**_BASELINE.model_dump(), "heart_rate": 95})  # HR 1 point
    assert news2_score(v1).score == 1
    assert not news2_trend(_BASELINE, v1).worsening

    v2 = Vitals(**{**_BASELINE.model_dump(), "heart_rate": 95, "systolic_bp": 108})
    assert news2_score(v2).score == 2
    assert news2_trend(_BASELINE, v2).worsening


def test_band_escalation_to_high_is_worsening_even_without_delta_two():
    # 6 -> 7 is a one-point rise but crosses into the high band.
    six = _WORSE
    seven = Vitals(**{**_WORSE.model_dump(), "temperature": 39.4})  # temp sub-score 1 -> 2
    assert news2_score(six).score == 6
    assert news2_score(seven).score == 7
    result = news2_trend(six, seven)
    assert result.current_band == News2RiskBand.HIGH
    assert result.worsening


def test_improvement_is_not_worsening():
    result = news2_trend(_WORSE, _BASELINE)
    assert result.delta == -6
    assert not result.worsening
    assert "improved" in result.note


def test_unavailable_without_previous_snapshot():
    result = news2_trend(None, _BASELINE)
    assert not result.available
    assert not result.worsening
    assert "No previous vitals" in result.note


def test_missing_parameters_are_the_union_of_both_snapshots():
    prev = Vitals(respiratory_rate=16, spo2=97, systolic_bp=120, heart_rate=70)
    curr = Vitals(respiratory_rate=18, spo2=96, systolic_bp=118, heart_rate=74, temperature=37.0)
    result = news2_trend(prev, curr)
    assert "temperature" in result.missing_parameters  # missing from prev
    assert "consciousness" in result.missing_parameters  # missing from both


# --- the deterministic deterioration floor -------------------------------------


def test_deterioration_floor_beats_low_urgency_llm():
    """NEWS2 0 -> 6 between snapshots: even if the LLM says acuity 4, the
    deterioration floor pins the disposition at urgent or higher."""
    disp = run_triage(
        complaint="feeling more unwell than this morning",
        vitals=_WORSE,
        history=PatientHistory(age=70),
        chat_model=FakeChatModel([_finalize(4)]),
        previous_vitals=_BASELINE,
    )
    assert disp.acuity <= 3
    assert disp.escalation_note is not None
    assert "Deterioration" in disp.escalation_note


def test_deterioration_into_high_band_floors_at_two():
    worse_high = Vitals(**{**_WORSE.model_dump(), "temperature": 39.4})  # NEWS2 7, high band
    disp = run_triage(
        complaint="progressively more breathless today",
        vitals=worse_high,
        history=PatientHistory(age=70),
        chat_model=FakeChatModel([_finalize(4)]),
        previous_vitals=_BASELINE,
    )
    assert disp.acuity <= 2


def test_stable_trend_does_not_touch_the_disposition():
    disp = run_triage(
        complaint="mild sprain, vitals unchanged",
        vitals=_BASELINE,
        history=PatientHistory(age=30),
        chat_model=FakeChatModel([_finalize(4)]),
        previous_vitals=_BASELINE,
    )
    assert disp.acuity == 4
    assert disp.escalation_note is None or "Deterioration" not in disp.escalation_note


def test_no_previous_vitals_keeps_v1_behavior():
    disp = run_triage(
        complaint="mild sprain",
        vitals=_BASELINE,
        history=PatientHistory(age=30),
        chat_model=FakeChatModel([_finalize(4)]),
    )
    assert disp.acuity == 4
