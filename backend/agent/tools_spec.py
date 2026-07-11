"""Tool schemas exposed to the LLM, and the dispatcher that executes them.

The scoring and red-flag tools take no LLM-supplied arguments: they read the
case vitals/complaint from state, so the model cannot mistranscribe a vital.
guideline_retrieve and drug_interaction do take model arguments (a query, a drug
list) because those are genuine orchestration choices. finalize_disposition is
the terminal signal; its arguments are the model's proposed disposition and are
handled by the synthesize node, not executed here.
"""

from __future__ import annotations

from typing import Any

from backend.models.clinical import Vitals
from backend.tools import (
    drug_interaction,
    guideline_retrieve,
    news2_score,
    news2_trend,
    qsofa_score,
    redflag_detect,
)

# Names of tools the LLM may call that are executed by the tools node.
CLINICAL_TOOL_NAMES = {
    "news2_score",
    "news2_trend",
    "qsofa_score",
    "redflag_detect",
    "guideline_retrieve",
    "drug_interaction",
}
FINALIZE_TOOL_NAME = "finalize_disposition"

_EMPTY_PARAMS = {"type": "object", "properties": {}, "required": []}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "news2_score",
            "description": "Compute the NEWS2 early-warning score from the case vitals.",
            "parameters": _EMPTY_PARAMS,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "news2_trend",
            "description": "Compare NEWS2 between the previous and current vitals "
            "snapshots to detect deterioration. Useful only when the case "
            "includes a previous vitals set.",
            "parameters": _EMPTY_PARAMS,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "qsofa_score",
            "description": "Compute the qSOFA sepsis screen from the case vitals.",
            "parameters": _EMPTY_PARAMS,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "redflag_detect",
            "description": "Detect critical red flags in the case vitals and complaint.",
            "parameters": _EMPTY_PARAMS,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "guideline_retrieve",
            "description": "Retrieve guideline text to ground a pathway recommendation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Focused retrieval query"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "drug_interaction",
            "description": "Check a list of drug names for interactions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "drugs": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Drug names to check. Omit to use patient meds.",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": FINALIZE_TOOL_NAME,
            "description": "Return the final triage disposition. Call exactly once, at the end.",
            "parameters": {
                "type": "object",
                "properties": {
                    "acuity": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 5,
                        "description": "ESI-style, 1 immediate .. 5 non-urgent",
                    },
                    "disposition_label": {"type": "string"},
                    "rationale": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                    "escalation_note": {"type": "string"},
                    "red_flags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["acuity", "rationale", "confidence"],
            },
        },
    },
]


def dispatch_tool(
    name: str,
    args: dict[str, Any],
    vitals: Vitals,
    complaint: str,
    meds: list[str],
    previous_vitals: Vitals | None = None,
):
    """Execute a clinical tool, injecting case data for the vitals-based tools."""
    if name == "news2_score":
        return news2_score(vitals)
    if name == "news2_trend":
        return news2_trend(previous_vitals, vitals)
    if name == "qsofa_score":
        return qsofa_score(vitals)
    if name == "redflag_detect":
        return redflag_detect(vitals, complaint)
    if name == "guideline_retrieve":
        return guideline_retrieve(args.get("query", ""), k=int(args.get("k", 4)))
    if name == "drug_interaction":
        drugs = args.get("drugs") or meds
        return drug_interaction(list(drugs))
    raise ValueError(f"Unknown tool: {name}")
