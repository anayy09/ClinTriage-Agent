"""The final output models: the reasoning trace and the Disposition.

Disposition matches CLAUDE.md section 3 exactly. It is the single shape the API
returns and the UI renders. Every clinical claim it carries must trace to a
tool result (scores, red_flags) or a retrieved chunk (citations).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ReasoningStepType(StrEnum):
    THINK = "think"
    ACT = "act"
    OBSERVE = "observe"


class ReasoningStep(BaseModel):
    """One step of the ReAct loop, streamed to the UI and stored in the trace.

    tool_args and tool_result are deliberately Any: they hold the serialized
    input/output of whichever heterogeneous tool ran, and are only populated on
    act/observe steps. content carries the LLM's text on a think step.
    """

    step_type: ReasoningStepType
    content: str = Field(default="", description="LLM reasoning text (think steps)")
    tool_name: str | None = Field(default=None)
    tool_args: dict[str, Any] | None = Field(default=None)
    tool_result: Any | None = Field(default=None)


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Citation(BaseModel):
    source: str
    chunk_id: str


class ScoreSummary(BaseModel):
    """Computed scores surfaced on the disposition. Keys match the schema example."""

    news2: int | None = Field(default=None)
    qsofa: int | None = Field(default=None)


class Disposition(BaseModel):
    """The structured triage output. Shape is fixed by CLAUDE.md section 3."""

    acuity: int = Field(ge=1, le=5, description="ESI-style, 1 immediate .. 5 non-urgent")
    disposition_label: str = Field(description="e.g. Emergent, Urgent, Non-urgent")
    rationale: str = Field(description="Clinician-readable justification")
    red_flags: list[str] = Field(default_factory=list)
    scores: ScoreSummary = Field(default_factory=ScoreSummary)
    citations: list[Citation] = Field(default_factory=list)
    confidence: Confidence
    escalation_note: str | None = Field(default=None)
    reasoning_trace: list[ReasoningStep] = Field(default_factory=list)


# ESI-style acuity labels. Kept here so label and number never drift apart.
ACUITY_LABELS: dict[int, str] = {
    1: "Immediate",
    2: "Emergent",
    3: "Urgent",
    4: "Less urgent",
    5: "Non-urgent",
}


def acuity_label(acuity: int) -> str:
    """Map an acuity number to its ESI-style label."""
    return ACUITY_LABELS[acuity]
