"""Phase 5 exit: /health, POST /triage (sync), POST /triage/stream (SSE).

Hermetic: the compiled graph is swapped for one backed by a scripted fake chat
model, so the endpoints are exercised end to end without a network call.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage
from starlette.testclient import TestClient

import backend.api.service as service
from backend.agent.graph import build_graph
from backend.api.main import app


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


def _finalize(acuity: int, rationale: str = "reasoned", confidence: str = "high") -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "finalize_disposition",
                "args": {"acuity": acuity, "rationale": rationale, "confidence": confidence},
                "id": "f1",
                "type": "tool_call",
            }
        ],
    )


def _tool(name: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": {}, "id": "t1", "type": "tool_call"}],
    )


def _install_fake(monkeypatch, responses: list[AIMessage]) -> None:
    graph = build_graph(chat_model=FakeChatModel(responses))
    monkeypatch.setattr(service, "get_graph", lambda: graph)


client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_triage_sync_returns_disposition(monkeypatch):
    _install_fake(monkeypatch, [_tool("news2_score"), _finalize(3, "Stable, needs work-up.")])
    r = client.post(
        "/triage",
        json={
            "complaint": "productive cough and mild fever",
            "vitals": {"respiratory_rate": 20, "spo2": 94, "systolic_bp": 118, "heart_rate": 96},
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["acuity"] == 3
    assert set(body) >= {"acuity", "disposition_label", "rationale", "scores", "citations"}
    assert body["scores"]["news2"] is not None


def test_triage_sync_enforces_override(monkeypatch):
    # LLM argues non-urgent (5); a fired SpO2 flag pins acuity to 1 through the API.
    _install_fake(monkeypatch, [_finalize(5, "Looks fine.")])
    r = client.post("/triage", json={"complaint": "tired", "vitals": {"spo2": 85}})
    assert r.status_code == 200
    assert r.json()["acuity"] == 1


def test_triage_rejects_empty_complaint():
    r = client.post("/triage", json={"complaint": ""})
    assert r.status_code == 422


def test_triage_accepts_previous_vitals_and_applies_deterioration_floor(monkeypatch):
    # LLM says 4, but NEWS2 rose 0 -> 6 between snapshots: the floor pins 3.
    _install_fake(monkeypatch, [_finalize(4, "Stable enough.")])
    r = client.post(
        "/triage",
        json={
            "complaint": "more unwell than this morning",
            "vitals": {
                "respiratory_rate": 22,
                "spo2": 94,
                "on_oxygen": False,
                "temperature": 38.4,
                "systolic_bp": 104,
                "heart_rate": 104,
                "consciousness": "A",
            },
            "previous_vitals": {
                "respiratory_rate": 16,
                "spo2": 97,
                "on_oxygen": False,
                "temperature": 36.9,
                "systolic_bp": 124,
                "heart_rate": 78,
                "consciousness": "A",
            },
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["acuity"] <= 3
    assert "Deterioration" in (body["escalation_note"] or "")


def test_triage_rejects_fahrenheit_temperature_with_hint():
    r = client.post("/triage", json={"complaint": "fever", "vitals": {"temperature": 101.3}})
    assert r.status_code == 422
    assert "Fahrenheit" in r.text


def test_triage_stream_emits_steps_and_disposition(monkeypatch):
    _install_fake(monkeypatch, [_tool("redflag_detect"), _finalize(4, "Minor injury.")])
    with client.stream(
        "POST",
        "/triage/stream",
        json={"complaint": "twisted ankle", "vitals": {"spo2": 99, "heart_rate": 72}},
    ) as r:
        assert r.status_code == 200
        body = "".join(r.iter_text())
    assert "event: step" in body
    assert "event: disposition" in body
