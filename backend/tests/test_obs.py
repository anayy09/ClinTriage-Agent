"""Tracing tests: the span tree exists, says the right thing, and stays optional.

Hermetic. An in-memory exporter stands in for a collector, and the scripted fake
chat model from test_agent stands in for the LLM, so the whole span tree is
asserted without a network call.

The provider is installed once for this module (OpenTelemetry allows exactly one
global provider per process) and the exporter is cleared between tests.
"""

from __future__ import annotations

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from backend.agent.graph import run_triage
from backend.config import Settings, get_settings
from backend.models.clinical import ConsciousnessLevel, PatientHistory, Vitals
from backend.tests.test_agent import FakeChatModel, _finalize, _tool_call

_EXPORTER = InMemorySpanExporter()
_PROVIDER = TracerProvider()
_PROVIDER.add_span_processor(SimpleSpanProcessor(_EXPORTER))
trace.set_tracer_provider(_PROVIDER)


@pytest.fixture(autouse=True)
def _clear_spans():
    _EXPORTER.clear()
    yield
    _EXPORTER.clear()


def _spans_by_name() -> dict[str, list]:
    out: dict[str, list] = {}
    for s in _EXPORTER.get_finished_spans():
        out.setdefault(s.name, []).append(s)
    return out


def _only(name: str):
    spans = _spans_by_name()
    assert name in spans, f"no {name!r} span; got {sorted(_spans_by_name())}"
    assert len(spans[name]) == 1
    return spans[name][0]


STABLE_VITALS = Vitals(
    respiratory_rate=16,
    spo2=98,
    systolic_bp=120,
    heart_rate=72,
    temperature=36.8,
    consciousness=ConsciousnessLevel.ALERT,
)


def test_span_tree_covers_the_loop():
    """One run emits a root, an LLM span, a tool span and the synthesize span."""
    model = FakeChatModel(
        [
            _tool_call("news2_score", {}, "c1"),
            _finalize(3, rationale="Stable.", confidence="medium"),
        ]
    )
    run_triage(
        complaint="productive cough",
        vitals=STABLE_VITALS,
        history=PatientHistory(age=52),
        chat_model=model,
    )
    names = _spans_by_name()
    assert "triage.run" in names
    assert "agent.synthesize" in names
    assert "tool news2_score" in names
    assert any(n.startswith("chat ") for n in names), sorted(names)


def test_spans_share_one_trace():
    """Every span from a run belongs to the same trace, parented to triage.run."""
    model = FakeChatModel([_finalize(4, rationale="Minor.", confidence="high")])
    run_triage(
        complaint="twisted ankle",
        vitals=STABLE_VITALS,
        history=PatientHistory(),
        chat_model=model,
    )
    spans = _EXPORTER.get_finished_spans()
    trace_ids = {s.context.trace_id for s in spans}
    assert len(trace_ids) == 1, "a run must produce exactly one trace"

    root = _only("triage.run")
    assert root.parent is None
    for s in spans:
        if s is not root:
            assert s.parent is not None, f"{s.name} is orphaned"


def test_synthesize_span_records_the_redflag_override():
    """The override is the safety property; the span must show it moved the acuity."""
    model = FakeChatModel([_finalize(5, rationale="Looks fine.", confidence="high")])
    disp = run_triage(
        complaint="feeling tired",
        vitals=Vitals(spo2=85),  # fires a red flag, forces acuity 1
        history=PatientHistory(),
        chat_model=model,
    )
    assert disp.acuity == 1
    attrs = _only("agent.synthesize").attributes
    assert attrs["triage.gate.redflag_override"] is True
    assert attrs["triage.reasoned_acuity"] == 5
    assert attrs["triage.acuity"] == 1
    # The delta is the number an operator scans for, and it is never negative:
    # the gates only ever escalate.
    assert attrs["triage.acuity_delta"] == 4


def test_synthesize_span_records_low_confidence_bump():
    model = FakeChatModel([_finalize(4, rationale="Unsure.", confidence="low")])
    run_triage(
        complaint="vague abdominal discomfort",
        vitals=STABLE_VITALS,
        history=PatientHistory(),
        chat_model=model,
    )
    attrs = _only("agent.synthesize").attributes
    assert attrs["triage.gate.low_confidence_bump"] is True
    assert attrs["triage.gate.redflag_override"] is False


def test_iteration_cap_is_visible_on_the_span():
    model = FakeChatModel([_tool_call("news2_score", {}, "loop")])  # never finalizes
    run_triage(
        complaint="vague malaise",
        vitals=STABLE_VITALS,
        history=PatientHistory(),
        chat_model=model,
    )
    attrs = _only("agent.synthesize").attributes
    assert attrs["triage.gate.iteration_cap"] is True
    assert attrs["triage.llm_finalized"] is False


def test_tool_span_carries_the_score():
    model = FakeChatModel(
        [
            _tool_call("news2_score", {}, "c1"),
            _finalize(3, rationale="Stable.", confidence="medium"),
        ]
    )
    run_triage(
        complaint="cough",
        vitals=STABLE_VITALS,
        history=PatientHistory(age=40),
        chat_model=model,
    )
    attrs = _only("tool news2_score").attributes
    assert attrs["triage.tool.name"] == "news2_score"
    assert isinstance(attrs["triage.score.value"], int)


def test_clinical_content_is_not_captured_by_default():
    """The default must not leak the complaint or the rationale into a span."""
    model = FakeChatModel([_finalize(4, rationale="a distinctive rationale", confidence="high")])
    run_triage(
        complaint="a distinctive presenting complaint",
        vitals=STABLE_VITALS,
        history=PatientHistory(),
        chat_model=model,
    )
    for s in _EXPORTER.get_finished_spans():
        rendered = " ".join(str(v) for v in (s.attributes or {}).values())
        assert "distinctive presenting complaint" not in rendered
        assert "distinctive rationale" not in rendered
    # The length is still there: structure without content.
    assert _only("triage.run").attributes["triage.complaint_length"] == len(
        "a distinctive presenting complaint"
    )


def test_capture_content_opt_in_records_text(monkeypatch):
    """With the switch on, the complaint and rationale are attached."""
    settings = Settings(
        model_api_base_url="http://test.invalid/v1",
        model_api_key="test",
        otel_capture_content=True,
    )
    monkeypatch.setattr("backend.obs.get_settings", lambda: settings)
    model = FakeChatModel([_finalize(4, rationale="a distinctive rationale", confidence="high")])
    run_triage(
        complaint="a distinctive presenting complaint",
        vitals=STABLE_VITALS,
        history=PatientHistory(),
        chat_model=model,
    )
    assert (
        _only("triage.run").attributes["triage.complaint"] == "a distinctive presenting complaint"
    )
    assert "distinctive rationale" in _only("agent.synthesize").attributes["triage.rationale"]


def test_tracing_is_disabled_by_default():
    """setup_tracing must not install a provider unless explicitly enabled."""
    from backend import obs

    assert get_settings().otel_traces_enabled is False
    assert obs.setup_tracing(force=True) is False


def test_span_records_exception_and_reraises():
    """A failing run marks the span ERROR rather than swallowing the error."""
    from opentelemetry.trace import StatusCode

    from backend.obs import span

    with pytest.raises(ValueError):
        with span("test.boom"):
            raise ValueError("boom")
    recorded = _only("test.boom")
    assert recorded.status.status_code is StatusCode.ERROR
