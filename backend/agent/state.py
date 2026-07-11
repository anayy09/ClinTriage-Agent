"""LangGraph state for a triage run.

The vitals-based tools read the clinical inputs from this state rather than from
LLM-provided arguments, so the LLM cannot corrupt a safety-critical vital by
mistranscribing it. The LLM decides which tools to call and in what order; the
data they operate on is authoritative here.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from backend.models.clinical import PatientHistory, Vitals
from backend.models.disposition import Citation, Disposition, ReasoningStep


class TriageState(TypedDict, total=False):
    # Case inputs (fixed for the run). previous_vitals is an optional earlier
    # snapshot enabling the NEWS2 trend tool and the deterioration floor.
    complaint: str
    vitals: Vitals
    previous_vitals: Vitals | None
    history: PatientHistory

    # Running LLM conversation.
    messages: Annotated[list[AnyMessage], add_messages]

    # Accumulated observations and safety state.
    tool_results: dict[str, Any]
    fired_flags: Annotated[list[str], operator.add]
    forced_acuity: int | None
    citations: Annotated[list[Citation], operator.add]
    reasoning_trace: Annotated[list[ReasoningStep], operator.add]

    # Loop control and terminal output.
    iterations: int
    finalize: dict[str, Any] | None
    disposition: Disposition | None
