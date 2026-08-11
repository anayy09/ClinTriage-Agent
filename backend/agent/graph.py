"""The ReAct triage graph: agent -> tools -> (guard) -> synthesize.

Loop shape (AGENT.md A.1/A.3):
  agent     LLM reasons over state, emits tool calls or finalize_disposition
  tools     runtime executes clinical tools, records observations + safety state
  guard     if a red flag forced an acuity floor, short-circuit to synthesize
  synthesize build the Disposition, enforce the red-flag override, attach citations

The red-flag override is enforced deterministically in synthesize by recomputing
redflag_detect from the raw case data. It therefore holds even if the LLM never
called redflag_detect or argued for a lower acuity. This is the single most
important safety property in the system.
"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from opentelemetry.trace import SpanKind

from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.state import TriageState
from backend.agent.tools_spec import (
    CLINICAL_TOOL_NAMES,
    FINALIZE_TOOL_NAME,
    TOOL_SCHEMAS,
    dispatch_tool,
)
from backend.config import get_settings
from backend.models.clinical import PatientHistory, Vitals
from backend.models.disposition import (
    Citation,
    Confidence,
    Disposition,
    ReasoningStep,
    ReasoningStepType,
    ScoreSummary,
    acuity_label,
)
from backend.models.tools import News2RiskBand, RedFlagResult
from backend.obs import capture_content, record_token_usage, set_attributes, span
from backend.tools import news2_trend, redflag_detect
from backend.tools.sanity import data_sanity


def format_case(
    complaint: str,
    vitals: Vitals,
    history: PatientHistory,
    previous_vitals: Vitals | None = None,
) -> str:
    """Human-readable case summary for the opening message to the LLM."""
    vit = {k: v for k, v in vitals.model_dump().items() if v is not None}
    vit_str = ", ".join(f"{k}={v}" for k, v in vit.items()) or "none recorded"
    prev_str = None
    if previous_vitals is not None:
        prev = {k: v for k, v in previous_vitals.model_dump().items() if v is not None}
        prev_str = ", ".join(f"{k}={v}" for k, v in prev.items()) or "none recorded"
    hist_bits = []
    if history.age is not None:
        hist_bits.append(f"age {history.age}")
    if history.sex is not None:
        hist_bits.append(str(history.sex.value))
    if history.comorbidities:
        hist_bits.append("comorbidities: " + ", ".join(history.comorbidities))
    if history.current_meds:
        hist_bits.append("medications: " + ", ".join(history.current_meds))
    hist_str = "; ".join(hist_bits) or "none recorded"
    prev_line = f"Previous vitals (earlier snapshot): {prev_str}\n" if prev_str else ""
    return (
        f"Presenting complaint: {complaint}\n"
        f"Vitals: {vit_str}\n"
        f"{prev_line}"
        f"History: {hist_str}\n\n"
        "Triage this patient. Follow the required procedure and finalize with a disposition."
    )


def initial_state(
    complaint: str,
    vitals: Vitals,
    history: PatientHistory,
    previous_vitals: Vitals | None = None,
) -> TriageState:
    return {
        "complaint": complaint,
        "vitals": vitals,
        "previous_vitals": previous_vitals,
        "history": history,
        "messages": [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=format_case(complaint, vitals, history, previous_vitals)),
        ],
        "tool_results": {},
        "fired_flags": [],
        "forced_acuity": None,
        "citations": [],
        "reasoning_trace": [],
        "iterations": 0,
        "finalize": None,
        "disposition": None,
    }


# --- nodes -----------------------------------------------------------------


def _model_name(chat_model) -> str:
    """Best-effort model identifier for span attributes (a test fake has none)."""
    for attr in ("model_name", "model"):
        value = getattr(chat_model, attr, None)
        if isinstance(value, str) and value:
            return value
    return chat_model.__class__.__name__


def _llm_span_attributes(model_name: str, operation: str, iteration: int) -> dict[str, Any]:
    """GenAI semantic-convention attributes shared by both LLM-calling nodes."""
    return {
        "gen_ai.system": "openai",
        "gen_ai.operation.name": operation,
        "gen_ai.request.model": model_name,
        "triage.iteration": iteration,
    }


def _make_agent_node(chat_model):
    model = chat_model.bind_tools(TOOL_SCHEMAS)
    model_name = _model_name(chat_model)

    def agent_node(state: TriageState) -> dict[str, Any]:
        with span(
            f"chat {model_name}",
            kind=SpanKind.CLIENT,
            **_llm_span_attributes(model_name, "chat", state["iterations"] + 1),
        ) as sp:
            ai: AIMessage = model.invoke(state["messages"])
            record_token_usage(sp, ai)

            trace: list[ReasoningStep] = []
            if ai.content:
                trace.append(
                    ReasoningStep(step_type=ReasoningStepType.THINK, content=str(ai.content))
                )

            finalize: dict[str, Any] | None = None
            requested: list[str] = []
            for tc in ai.tool_calls or []:
                requested.append(tc["name"])
                trace.append(
                    ReasoningStep(
                        step_type=ReasoningStepType.ACT,
                        tool_name=tc["name"],
                        tool_args=tc.get("args", {}),
                    )
                )
                if tc["name"] == FINALIZE_TOOL_NAME:
                    finalize = tc.get("args", {})

            set_attributes(
                sp,
                **{
                    "gen_ai.response.tool_call_count": len(requested),
                    "triage.tools_requested": ",".join(requested) or None,
                    "triage.finalized": finalize is not None,
                },
            )
            if capture_content() and ai.content:
                sp.set_attribute("triage.model_text", str(ai.content)[:2000])

            updates: dict[str, Any] = {
                "messages": [ai],
                "reasoning_trace": trace,
                "iterations": state["iterations"] + 1,
            }
            if finalize is not None:
                updates["finalize"] = finalize
            return updates

    return agent_node


def _make_force_finalize_node(chat_model):
    """Compel a structured disposition when the model ended in prose.

    Some models, after gathering tool results, answer in natural language instead
    of calling finalize_disposition. We then re-invoke with a forced tool choice
    so the terminal output is always the typed disposition, never unparsed prose.
    """
    model = chat_model.bind_tools(
        TOOL_SCHEMAS,
        tool_choice={"type": "function", "function": {"name": FINALIZE_TOOL_NAME}},
    )
    model_name = _model_name(chat_model)

    def force_finalize_node(state: TriageState) -> dict[str, Any]:
        # Named distinctly from the agent node's span: a trace where this appears
        # means the model answered in prose and had to be compelled, which is a
        # prompt-quality signal worth being able to count across runs.
        with span(
            f"force_finalize {model_name}",
            kind=SpanKind.CLIENT,
            **_llm_span_attributes(model_name, "chat", state["iterations"] + 1),
        ) as sp:
            prompt = HumanMessage(
                content="Now call finalize_disposition with your triage decision."
            )
            ai: AIMessage = model.invoke([*state["messages"], prompt])
            record_token_usage(sp, ai)

            finalize: dict[str, Any] | None = None
            trace: list[ReasoningStep] = []
            for tc in ai.tool_calls or []:
                if tc["name"] == FINALIZE_TOOL_NAME:
                    finalize = tc.get("args", {})
                    trace.append(
                        ReasoningStep(
                            step_type=ReasoningStepType.ACT,
                            tool_name=tc["name"],
                            tool_args=finalize,
                        )
                    )
            set_attributes(sp, **{"triage.finalized": finalize is not None})

            updates: dict[str, Any] = {
                "messages": [ai],
                "reasoning_trace": trace,
                "iterations": state["iterations"] + 1,
            }
            if finalize is not None:
                updates["finalize"] = finalize
            return updates

    return force_finalize_node


def _last_ai_message(messages) -> AIMessage | None:
    for m in reversed(messages):
        if isinstance(m, AIMessage):
            return m
    return None


def _annotate_tool_span(sp, name: str, result: Any, args: dict[str, Any]) -> None:
    """Attach the clinically meaningful part of a tool result to its span.

    Numbers and structure only. The retrieved guideline text and the query string
    are content, so they follow the OTEL_CAPTURE_CONTENT switch; the chunk count
    and the cited sources are structure and always recorded, because "retrieval
    returned nothing" is a failure an operator must be able to see.
    """
    if name in {"news2_score", "qsofa_score"}:
        set_attributes(
            sp,
            **{
                "triage.score.value": getattr(result, "score", None),
                "triage.score.risk_band": _enum_value(getattr(result, "risk_band", None)),
                "triage.score.high_risk": getattr(result, "high_risk", None),
            },
        )
    elif name == "redflag_detect":
        fired = getattr(result, "fired_flags", []) or []
        set_attributes(
            sp,
            **{
                "triage.redflag.count": len(fired),
                "triage.redflag.fired": ";".join(fired) or None,
                "triage.redflag.forced_acuity": getattr(result, "forced_acuity", None),
            },
        )
    elif name == "news2_trend":
        set_attributes(
            sp,
            **{
                "triage.trend.worsening": getattr(result, "worsening", None),
                "triage.trend.current_band": _enum_value(getattr(result, "current_band", None)),
            },
        )
    elif name == "guideline_retrieve":
        chunks = getattr(result, "chunks", []) or []
        # relevance is nullable on GuidelineChunk, so filter before max().
        relevances = [c.relevance for c in chunks if c.relevance is not None]
        set_attributes(
            sp,
            **{
                "triage.retrieval.chunk_count": len(chunks),
                "triage.retrieval.sources": ";".join(sorted({c.source for c in chunks})) or None,
                "triage.retrieval.top_relevance": max(relevances) if relevances else None,
            },
        )
        if capture_content():
            set_attributes(sp, **{"triage.retrieval.query": str(args.get("query", ""))[:500]})
    elif name == "drug_interaction":
        interactions = getattr(result, "interactions", []) or []
        set_attributes(sp, **{"triage.drug.interaction_count": len(interactions)})


def _enum_value(value: Any) -> Any:
    """Unwrap an Enum for span attributes; OTel accepts only primitives."""
    return value.value if hasattr(value, "value") else value


def tools_node(state: TriageState) -> dict[str, Any]:
    last = _last_ai_message(state["messages"])
    if last is None:
        return {}
    vitals: Vitals = state["vitals"]
    complaint: str = state["complaint"]
    meds = state["history"].current_meds

    tool_messages: list[ToolMessage] = []
    trace: list[ReasoningStep] = []
    new_flags: list[str] = []
    new_citations: list[Citation] = []
    tool_results = dict(state["tool_results"])
    forced = state["forced_acuity"]

    for tc in last.tool_calls or []:
        name = tc["name"]
        if name not in CLINICAL_TOOL_NAMES:
            continue  # finalize is handled by synthesize, not executed here
        with span(f"tool {name}", **{"triage.tool.name": name}) as sp:
            result = dispatch_tool(
                name,
                tc.get("args", {}),
                vitals,
                complaint,
                meds,
                state.get("previous_vitals"),
            )
            result_dict = result.model_dump()
            _annotate_tool_span(sp, name, result, tc.get("args", {}))
        tool_results[name] = result_dict
        tool_messages.append(
            ToolMessage(content=json.dumps(result_dict, default=str), tool_call_id=tc["id"])
        )
        trace.append(
            ReasoningStep(
                step_type=ReasoningStepType.OBSERVE,
                tool_name=name,
                tool_result=result_dict,
            )
        )
        if name == "redflag_detect":
            new_flags.extend(result.fired_flags)
            if result.forced_acuity is not None:
                forced = (
                    result.forced_acuity if forced is None else min(forced, result.forced_acuity)
                )
        if name == "guideline_retrieve":
            new_citations.extend(
                Citation(source=c.source, chunk_id=c.chunk_id) for c in result.chunks
            )

    return {
        "messages": tool_messages,
        "reasoning_trace": trace,
        "tool_results": tool_results,
        "fired_flags": new_flags,
        "citations": new_citations,
        "forced_acuity": forced,
    }


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        if it not in seen:
            seen.add(it)
            out.append(it)
    return out


def _dedupe_citations(cites: list[Citation]) -> list[Citation]:
    seen: set[tuple[str, str]] = set()
    out: list[Citation] = []
    for c in cites:
        key = (c.source, c.chunk_id)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def synthesize_node(state: TriageState) -> dict[str, Any]:
    """Assemble the Disposition and enforce the absolute red-flag override.

    Traced as `agent.synthesize`. This is the span worth reading: it records the
    acuity the LLM reasoned to, the acuity actually returned, and which
    deterministic gate accounts for the difference. A disposition can therefore
    be explained from the trace alone, without re-running the case.
    """
    with span("agent.synthesize") as sp:
        return _synthesize(state, sp)


def _synthesize(state: TriageState, sp) -> dict[str, Any]:
    """Deterministic disposition assembly; `sp` records each gate as it fires."""
    vitals: Vitals = state["vitals"]
    complaint: str = state["complaint"]

    # Authoritative red-flag recomputation: the floor does not depend on the LLM
    # having chosen to call redflag_detect.
    authoritative: RedFlagResult = redflag_detect(vitals, complaint)
    forced = authoritative.forced_acuity
    if state["forced_acuity"] is not None:
        forced = state["forced_acuity"] if forced is None else min(forced, state["forced_acuity"])

    fired = _dedupe([*state["fired_flags"], *authoritative.fired_flags])

    tr = state["tool_results"]
    scores = ScoreSummary(
        news2=tr.get("news2_score", {}).get("score"),
        qsofa=tr.get("qsofa_score", {}).get("score"),
    )
    citations = _dedupe_citations(state["citations"])

    finalize = state.get("finalize")
    cap = get_settings().agent_max_iterations
    hit_cap = state["iterations"] >= cap and finalize is None

    if finalize is not None:
        reasoned_acuity = int(finalize.get("acuity", 5))
        rationale = str(finalize.get("rationale", "")).strip()
        confidence = _coerce_confidence(finalize.get("confidence"))
        label = finalize.get("disposition_label") or acuity_label(_clamp_acuity(reasoned_acuity))
        escalation = finalize.get("escalation_note")
        # red_flags stay authoritative to redflag_detect; the LLM's free-text
        # flags are not merged in, to avoid near-duplicate, uncited entries.
    else:
        # No LLM finalization (cap hit, or a forced finalize that still produced
        # nothing). Never default to non-urgent: derive a cautious acuity from the
        # deterministic scores so a missing decision cannot cause under-triage.
        reasoned_acuity = _fallback_acuity(tr)
        confidence = Confidence.LOW if hit_cap else Confidence.MEDIUM
        rationale = _auto_rationale(scores, fired, citations)
        label = None
        escalation = None

    reasoned_acuity = _clamp_acuity(reasoned_acuity)
    # Snapshot the model's own answer before any deterministic gate touches it.
    # triage.acuity_delta below is measured against this, so the attribute and
    # the delta always refer to the same number.
    llm_reasoned_acuity = reasoned_acuity
    set_attributes(
        sp,
        **{
            "triage.reasoned_acuity": llm_reasoned_acuity,
            "triage.llm_finalized": finalize is not None,
            "triage.gate.iteration_cap": hit_cap,
            "triage.iterations": state["iterations"],
            "triage.score.news2": scores.news2,
            "triage.score.qsofa": scores.qsofa,
            "triage.citation_count": len(citations),
            "triage.redflag_count": len(fired),
        },
    )

    # Deterministic input-quality guard (Theme 1 adversarial robustness). Like
    # the red-flag recompute above, it runs unconditionally so its effect never
    # depends on the LLM. Insufficient core vitals mean the case cannot be
    # confidently scored as low urgency: abstain by capping the acuity toward
    # urgent and forcing low confidence (the round-up rule below then escalates).
    # Implausible readings (unit confusion, contradictions) cap confidence below
    # high and surface verification warnings on the escalation note.
    sanity = data_sanity(vitals)
    if sanity.insufficient_data:
        reasoned_acuity = min(reasoned_acuity, 4)
        confidence = Confidence.LOW
    elif sanity.implausible and confidence == Confidence.HIGH:
        confidence = Confidence.MEDIUM
    if sanity.warnings:
        warning_text = " ".join(sanity.warnings)
        escalation = f"{escalation} {warning_text}".strip() if escalation else warning_text
    set_attributes(
        sp,
        **{
            "triage.gate.insufficient_data": sanity.insufficient_data,
            "triage.gate.implausible_input": sanity.implausible,
            "triage.sanity_warning_count": len(sanity.warnings),
        },
    )

    # The override: lower number = higher acuity. A fired flag pins the floor.
    final_acuity = reasoned_acuity
    override_applied = False
    if forced is not None and forced < reasoned_acuity:
        final_acuity = forced
        override_applied = True
        label = None  # regenerate so the label matches the overridden acuity

    if override_applied:
        note = (
            f"Red-flag override: acuity raised to {final_acuity} "
            f"(reasoned {reasoned_acuity}) due to fired flags."
        )
        escalation = f"{escalation} {note}".strip() if escalation else note
        if confidence == Confidence.LOW:
            confidence = Confidence.MEDIUM

    # Deterioration floor (serial vitals): a NEWS2 rise of 2+ between snapshots
    # mandates an escalated response per RCP guidance. Enforced deterministically
    # like the red-flag override; it can only raise urgency, never lower it.
    previous_vitals = state.get("previous_vitals")
    deterioration_applied = False
    if previous_vitals is not None:
        trend = news2_trend(previous_vitals, vitals)
        if trend.worsening:
            trend_floor = 2 if trend.current_band == News2RiskBand.HIGH else 3
            if trend_floor < final_acuity:
                final_acuity = trend_floor
                deterioration_applied = True
                label = None  # regenerate so the label matches the new acuity
            trend_note = f"Deterioration: {trend.note}"
            escalation = f"{escalation} {trend_note}".strip() if escalation else trend_note

    if hit_cap:
        cap_note = (
            "Iteration cap reached without a final decision; escalating for clinician review."
        )
        escalation = f"{escalation} {cap_note}".strip() if escalation else cap_note

    # Escalate on uncertainty (CLAUDE.md non-negotiable): a low-confidence
    # disposition must not sit at a low-urgency acuity. Round up one level toward
    # more urgent, never below 1. Enforced deterministically so it does not
    # depend on the LLM having followed the instruction.
    low_confidence_bump = confidence == Confidence.LOW and final_acuity > 1
    if low_confidence_bump:
        bumped = final_acuity - 1
        up_note = f"Low confidence: acuity raised from {final_acuity} to {bumped} on uncertainty."
        escalation = f"{escalation} {up_note}".strip() if escalation else up_note
        final_acuity = bumped
        label = None  # regenerate so the label matches the new acuity

    if label is None:
        label = acuity_label(final_acuity)
    if not rationale:
        rationale = _auto_rationale(scores, fired, citations)

    set_attributes(
        sp,
        **{
            "triage.acuity": final_acuity,
            "triage.confidence": confidence.value,
            "triage.gate.redflag_override": override_applied,
            "triage.gate.deterioration_floor": deterioration_applied,
            "triage.gate.low_confidence_bump": low_confidence_bump,
            # The single number an operator scans for: how far the deterministic
            # gates moved the model's answer, and in which direction. Positive
            # means the gates escalated; it is never negative by construction.
            "triage.acuity_delta": llm_reasoned_acuity - final_acuity,
        },
    )
    if capture_content():
        set_attributes(sp, **{"triage.rationale": rationale[:2000]})

    disposition = Disposition(
        acuity=final_acuity,
        disposition_label=label,
        rationale=rationale,
        red_flags=fired,
        scores=scores,
        citations=citations,
        confidence=confidence,
        escalation_note=escalation,
        reasoning_trace=state["reasoning_trace"],
    )
    return {"disposition": disposition}


def _clamp_acuity(a: int) -> int:
    return max(1, min(5, a))


def _fallback_acuity(tool_results: dict[str, Any]) -> int:
    """Cautious acuity from deterministic scores when the LLM did not decide."""
    band = tool_results.get("news2_score", {}).get("risk_band")
    acuity = {"high": 2, "medium": 3, "low-medium": 3, "low": 4}.get(band, 3)
    if tool_results.get("qsofa_score", {}).get("high_risk"):
        acuity = min(acuity, 2)
    return acuity


def _coerce_confidence(value: Any) -> Confidence:
    try:
        return Confidence(str(value).lower())
    except (ValueError, AttributeError):
        return Confidence.MEDIUM


def _auto_rationale(scores: ScoreSummary, fired: list[str], citations: list[Citation]) -> str:
    parts: list[str] = []
    if scores.news2 is not None:
        parts.append(f"NEWS2 {scores.news2}")
    if scores.qsofa is not None:
        parts.append(f"qSOFA {scores.qsofa}")
    if fired:
        parts.append("red flags: " + "; ".join(fired))
    if citations:
        parts.append("guidelines: " + ", ".join(c.source for c in citations))
    base = "; ".join(parts) if parts else "insufficient data for a confident disposition"
    return f"Disposition based on {base}. Recommend in-person clinician review."


# --- routing ---------------------------------------------------------------


def route_after_agent(state: TriageState) -> str:
    last = _last_ai_message(state["messages"])
    tool_calls = (last.tool_calls if last else None) or []
    if any(tc["name"] == FINALIZE_TOOL_NAME for tc in tool_calls):
        return "synthesize"
    if state["iterations"] >= get_settings().agent_max_iterations:
        return "synthesize"
    if tool_calls:
        return "tools"
    # Plain text with no tool call: the model answered in prose. Compel a
    # structured disposition rather than accepting unparsed text.
    return "force_finalize"


def route_after_tools(state: TriageState) -> str:
    # The red-flag guard is enforced deterministically in synthesize (it
    # recomputes redflag_detect and pins the acuity floor regardless of the LLM),
    # which is strictly stronger than a routing short-circuit. So we do NOT bail
    # out here on a fired flag; letting the loop continue lets the agent retrieve
    # guidelines and produce a cited, clinician-readable disposition, while the
    # override still guarantees it cannot be talked down. Only the iteration cap
    # forces termination here.
    if state["iterations"] >= get_settings().agent_max_iterations:
        return "synthesize"
    return "agent"


def build_graph(chat_model=None):
    """Compile the triage graph. Pass a chat_model to inject a fake in tests."""
    from langgraph.graph import END, StateGraph

    from backend.llm.client import get_chat_model

    model = chat_model if chat_model is not None else get_chat_model()

    graph = StateGraph(TriageState)
    graph.add_node("agent", _make_agent_node(model))
    graph.add_node("tools", tools_node)
    graph.add_node("force_finalize", _make_force_finalize_node(model))
    graph.add_node("synthesize", synthesize_node)

    graph.set_entry_point("agent")
    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "force_finalize": "force_finalize",
            "synthesize": "synthesize",
        },
    )
    graph.add_conditional_edges(
        "tools", route_after_tools, {"agent": "agent", "synthesize": "synthesize"}
    )
    graph.add_edge("force_finalize", "synthesize")
    graph.add_edge("synthesize", END)
    return graph.compile()


def triage_root_span(complaint: str, history: PatientHistory, source: str):
    """Open the per-case root span. Shared by the CLI, the API and the benchmark.

    Age and sex are recorded because they are benchmark strata and carry no
    identity on their own; the complaint text follows OTEL_CAPTURE_CONTENT.
    """
    return span(
        "triage.run",
        **{
            "triage.source": source,
            "triage.complaint_length": len(complaint),
            "triage.patient.age": history.age,
            "triage.patient.sex": _enum_value(history.sex),
            **({"triage.complaint": complaint[:500]} if capture_content() else {}),
        },
    )


def annotate_disposition(sp, disposition: Disposition) -> None:
    """Copy the outcome onto a root span once the graph has finished."""
    set_attributes(
        sp,
        **{
            "triage.acuity": disposition.acuity,
            "triage.confidence": disposition.confidence.value,
            "triage.redflag_count": len(disposition.red_flags),
            "triage.citation_count": len(disposition.citations),
            "triage.reasoning_step_count": len(disposition.reasoning_trace),
        },
    )


def run_triage(
    complaint: str,
    vitals: Vitals,
    history: PatientHistory,
    chat_model=None,
    previous_vitals: Vitals | None = None,
) -> Disposition:
    """Run a full triage and return the Disposition (synchronous)."""
    app = build_graph(chat_model)
    with triage_root_span(complaint, history, source="cli") as sp:
        final = app.invoke(initial_state(complaint, vitals, history, previous_vitals))
        disposition = final["disposition"]
        assert disposition is not None  # synthesize always sets it
        annotate_disposition(sp, disposition)
        return disposition
