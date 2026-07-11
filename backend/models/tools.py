"""Per-tool input and output models: the typed boundary for every clinical tool.

The LLM never sees raw dicts. It calls a tool with a typed argument model and
receives a typed result model. These shapes are the contract that the agent's
tool-routing and the unit tests both build against.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

# --- news2_score -----------------------------------------------------------


class News2RiskBand(StrEnum):
    LOW = "low"
    LOW_MEDIUM = "low-medium"  # aggregate 0-4 but a single parameter scores 3
    MEDIUM = "medium"
    HIGH = "high"


class News2Result(BaseModel):
    """NEWS2 aggregate score with the per-parameter breakdown that produced it.

    breakdown maps each scored parameter to its 0-3 sub-score. Parameters that
    were missing from the input are absent from the map and noted in
    missing_parameters, so a low aggregate on incomplete data is never mistaken
    for a reassuring one.
    """

    score: int = Field(ge=0, le=20, description="Aggregate NEWS2 score")
    breakdown: dict[str, int] = Field(description="Per-parameter sub-scores")
    risk_band: News2RiskBand
    missing_parameters: list[str] = Field(
        default_factory=list, description="Vitals absent from input, hence unscored"
    )


# --- qsofa_score -----------------------------------------------------------


class QsofaResult(BaseModel):
    """qSOFA: one point each for RR>=22, SBP<=100, altered mentation. >=2 is high risk."""

    score: int = Field(ge=0, le=3)
    high_risk: bool = Field(description="True when score >= 2")
    breakdown: dict[str, int] = Field(description="Per-criterion 0/1 contributions")
    missing_parameters: list[str] = Field(default_factory=list)


# --- redflag_detect --------------------------------------------------------


class RedFlagResult(BaseModel):
    """Fired red flags and the forced acuity floor, if any.

    forced_acuity is the single most safety-critical field in the system. When
    set (1..5, lower = more urgent), synthesize pins the disposition to at least
    that acuity regardless of the LLM's reasoning.
    """

    fired_flags: list[str] = Field(default_factory=list)
    forced_acuity: int | None = Field(
        default=None, ge=1, le=5, description="Hard acuity floor when a critical rule fires"
    )


# --- news2_trend -------------------------------------------------------------


class News2TrendResult(BaseModel):
    """Change in NEWS2 between a previous and the current vitals snapshot.

    Deterioration over time is often more informative than a single reading:
    RCP guidance treats a rise of 2 or more points as grounds to escalate the
    clinical response even when the absolute score stays modest. available is
    False when the case carries no previous snapshot to compare against.
    """

    available: bool = Field(description="False when no previous vitals were provided")
    previous_score: int | None = Field(default=None, ge=0, le=20)
    current_score: int | None = Field(default=None, ge=0, le=20)
    delta: int | None = Field(
        default=None, description="current minus previous; positive means deterioration"
    )
    previous_band: News2RiskBand | None = Field(default=None)
    current_band: News2RiskBand | None = Field(default=None)
    worsening: bool = Field(
        default=False,
        description="True when the score rose by 2+ or the band escalated to high",
    )
    missing_parameters: list[str] = Field(
        default_factory=list, description="Vitals absent from either snapshot"
    )
    note: str = Field(default="")


# --- data_sanity -------------------------------------------------------------


class DataSanityResult(BaseModel):
    """Input-quality verdict computed deterministically at synthesis time.

    insufficient_data means the core vitals are too incomplete to assess
    physiologic stability; the disposition must abstain from a confident,
    low-urgency answer and escalate for in-person review. implausible means at
    least one recorded value looks like a unit confusion, probe error, or entry
    error; a disposition built on it must never carry high confidence.
    """

    warnings: list[str] = Field(default_factory=list)
    insufficient_data: bool = Field(default=False)
    implausible: bool = Field(default=False)


# --- drug_interaction ------------------------------------------------------


class DrugInteractionSeverity(StrEnum):
    MINOR = "minor"
    MODERATE = "moderate"
    MAJOR = "major"
    CONTRAINDICATED = "contraindicated"


class DrugInteractionPair(BaseModel):
    drug_a: str
    drug_b: str
    severity: DrugInteractionSeverity
    note: str = Field(default="", description="Short clinician-readable description")


class DrugInteractionResult(BaseModel):
    interactions: list[DrugInteractionPair] = Field(default_factory=list)
    unknown_drugs: list[str] = Field(
        default_factory=list, description="Input names not found in the reference table"
    )


# --- guideline_retrieve ----------------------------------------------------


class GuidelineChunk(BaseModel):
    """One retrieved guideline passage. source + chunk_id make a citation resolvable."""

    source: str = Field(description="Human-readable source, e.g. 'NICE NG51 sepsis'")
    chunk_id: str = Field(description="Stable id of the chunk within the corpus")
    text: str
    relevance: float | None = Field(
        default=None, description="Similarity score from the vector store, if available"
    )


class GuidelineRetrieveResult(BaseModel):
    chunks: list[GuidelineChunk] = Field(default_factory=list)
