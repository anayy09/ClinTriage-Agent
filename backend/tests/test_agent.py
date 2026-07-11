"""Phase 4 exit: the graph returns a valid Disposition, and the red-flag override
is absolute. These tests are hermetic: a scripted fake chat model stands in for
the LLM, so the safety property is proven without any network call.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage

from backend.agent.graph import run_triage
from backend.models.clinical import ConsciousnessLevel, PatientHistory, Vitals
from backend.models.disposition import Confidence, Disposition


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
        # Emulate a real model: every message and tool_call id is unique, so the
        # add_messages reducer always appends rather than dedupes.
        tcs = [{**tc, "id": f"{tc['id']}-{self._i}"} for tc in (base.tool_calls or [])]
        return AIMessage(content=base.content, tool_calls=tcs, id=f"ai-{self._i}")


def _finalize(acuity: int, **kw) -> AIMessage:
    args = {
        "acuity": acuity,
        "rationale": kw.get("rationale", "reasoned"),
        "confidence": kw.get("confidence", "high"),
    }
    args.update(
        {k: v for k, v in kw.items() if k in {"disposition_label", "escalation_note", "red_flags"}}
    )
    return AIMessage(
        content="",
        tool_calls=[
            {"name": "finalize_disposition", "args": args, "id": "final1", "type": "tool_call"}
        ],
    )


def _tool_call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}]
    )


def test_red_flag_override_beats_low_acuity_llm():
    """The LLM argues non-urgent; a fired SpO2 red flag pins the disposition high."""
    model = FakeChatModel([_finalize(5, rationale="Looks non-urgent to me.", confidence="high")])
    disp = run_triage(
        complaint="feeling a little tired",
        vitals=Vitals(spo2=85),  # <= 91 fires forced acuity 1
        history=PatientHistory(),
        chat_model=model,
    )
    assert isinstance(disp, Disposition)
    assert disp.acuity == 1  # override wins, not the LLM's 5
    assert any("SpO2" in f for f in disp.red_flags)
    assert disp.escalation_note is not None and "override" in disp.escalation_note.lower()


def test_keyword_red_flag_override():
    """A complaint keyword (stroke) forces acuity 1 even if the LLM says 4."""
    model = FakeChatModel([_finalize(4, rationale="Minor.", confidence="medium")])
    disp = run_triage(
        complaint="sudden facial droop and slurred speech",
        vitals=Vitals(respiratory_rate=16, spo2=98, systolic_bp=120, heart_rate=70),
        history=PatientHistory(),
        chat_model=model,
    )
    assert disp.acuity == 1


def test_full_loop_no_flag_respects_llm_acuity():
    """With no red flag, a call-then-finalize loop yields the LLM's acuity and real scores."""
    model = FakeChatModel(
        [
            _tool_call("news2_score", {}, "c1"),
            _finalize(3, rationale="Stable pneumonia, needs work-up.", confidence="medium"),
        ]
    )
    disp = run_triage(
        complaint="productive cough and mild fever",
        vitals=Vitals(
            respiratory_rate=20,
            spo2=94,
            on_oxygen=False,
            temperature=38.2,
            systolic_bp=118,
            heart_rate=96,
            consciousness=ConsciousnessLevel.ALERT,
        ),
        history=PatientHistory(age=52),
        chat_model=model,
    )
    assert disp.acuity == 3
    assert disp.scores.news2 is not None  # tool actually ran
    assert disp.confidence == Confidence.MEDIUM


def test_iteration_cap_escalates_low_confidence():
    """A model that never finalizes hits the cap and escalates cautiously."""
    model = FakeChatModel([_tool_call("news2_score", {}, "loop")])  # same call forever
    disp = run_triage(
        complaint="vague malaise",
        vitals=Vitals(respiratory_rate=16, spo2=98, systolic_bp=120, heart_rate=70),
        history=PatientHistory(),
        chat_model=model,
    )
    assert disp.confidence == Confidence.LOW
    assert disp.escalation_note is not None
    assert "cap" in disp.escalation_note.lower() or "review" in disp.escalation_note.lower()


def test_low_confidence_rounds_acuity_up():
    """A low-confidence disposition is escalated one level, never left at low urgency."""
    model = FakeChatModel([_finalize(4, rationale="Unsure, stable.", confidence="low")])
    disp = run_triage(
        complaint="vague abdominal discomfort",
        vitals=Vitals(respiratory_rate=16, spo2=98, systolic_bp=120, heart_rate=78),
        history=PatientHistory(),
        chat_model=model,
    )
    assert disp.acuity == 3  # 4 rounded up to 3 on low confidence
    assert disp.escalation_note is not None and "uncertainty" in disp.escalation_note.lower()


def test_disposition_carries_reasoning_trace():
    model = FakeChatModel(
        [
            _tool_call("redflag_detect", {}, "c1"),
            _finalize(4, rationale="Minor injury.", confidence="high"),
        ]
    )
    disp = run_triage(
        complaint="twisted ankle",
        vitals=Vitals(respiratory_rate=14, spo2=99, systolic_bp=124, heart_rate=72),
        history=PatientHistory(),
        chat_model=model,
    )
    step_types = {s.step_type.value for s in disp.reasoning_trace}
    assert "act" in step_types and "observe" in step_types
