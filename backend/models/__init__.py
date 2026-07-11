"""Typed model boundary for ClinTriage. Import from here, not the submodules."""

from backend.models.clinical import (
    ConsciousnessLevel,
    PatientHistory,
    Sex,
    Vitals,
)
from backend.models.disposition import (
    ACUITY_LABELS,
    Citation,
    Confidence,
    Disposition,
    ReasoningStep,
    ReasoningStepType,
    ScoreSummary,
    acuity_label,
)
from backend.models.tools import (
    DrugInteractionPair,
    DrugInteractionResult,
    DrugInteractionSeverity,
    GuidelineChunk,
    GuidelineRetrieveResult,
    News2Result,
    News2RiskBand,
    QsofaResult,
    RedFlagResult,
)

__all__ = [
    # clinical
    "Vitals",
    "PatientHistory",
    "ConsciousnessLevel",
    "Sex",
    # tools
    "News2Result",
    "News2RiskBand",
    "QsofaResult",
    "RedFlagResult",
    "DrugInteractionPair",
    "DrugInteractionResult",
    "DrugInteractionSeverity",
    "GuidelineChunk",
    "GuidelineRetrieveResult",
    # disposition
    "Disposition",
    "ScoreSummary",
    "Citation",
    "Confidence",
    "ReasoningStep",
    "ReasoningStepType",
    "ACUITY_LABELS",
    "acuity_label",
]
