"""Faithfulness audit (Theme 1): the rationale may only claim what the tools said.

Pure checks over a finished Disposition plus the raw case inputs. No LLM judge:
every check either recomputes a deterministic tool or verifies that a claim in
the output resolves to a tool observation recorded in the reasoning trace.

Checks:
1. Score integrity: the disposition's NEWS2/qSOFA values equal a recompute from
   the raw vitals (the tools are pure, so any drift means corruption).
2. Rationale score claims: a "NEWS2 <n>" or "qSOFA <n>" mention in the rationale
   must match the computed score, and must not exist when no score was computed.
3. Citation traceability: every citation must resolve to a chunk actually
   returned by a guideline_retrieve observation in the trace.
4. Red-flag traceability: every red flag on the disposition must come from the
   red-flag engine (traced call or deterministic recompute), never LLM free text.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from backend.models.clinical import Vitals
from backend.models.disposition import Disposition
from backend.tools import news2_score, qsofa_score, redflag_detect

# Matches "NEWS2 score of 7", "NEWS2 = 7", "NEWS2: 7", "news2 7". The gap
# excludes '.' so a match cannot cross a sentence boundary (which would let an
# unrelated adjacent number like "Level 2" be misread as the score). The gap
# and trailing context are captured so threshold and band-range mentions can be
# told apart from a genuine score claim and skipped.
_SCORE_CLAIM = {
    "news2": re.compile(r"news\s*2([^\d.]{0,12}?)(\d+)([^\d.]{0,12})", re.IGNORECASE),
    "qsofa": re.compile(r"q\s*sofa([^\d.]{0,12}?)(\d+)([^\d.]{0,12})", re.IGNORECASE),
}

# A mention is a legitimate guideline echo, not a score claim, when the
# surrounding text carries a comparator ("qSOFA >= 2", "NEWS2 of 7 or more") or
# names a band / threshold ("NEWS2 risk band 5-6"). These must not be audited.
_COMPARATOR_CHARS = set("><≥≤")
_CONTEXT_SKIP_WORDS = ("threshold", "band", "range")
_TRAILING_COMPARATORS = ("or more", "or greater", "or higher", "or above", "and above")


def _claimed_scores(rationale: str, pattern: re.Pattern[str]) -> list[int]:
    claims: list[int] = []
    for gap, digits, trail in pattern.findall(rationale):
        context = f"{gap} {trail}".lower()
        if _COMPARATOR_CHARS & set(gap) or any(w in context for w in _CONTEXT_SKIP_WORDS):
            continue
        if any(t in trail.lower() for t in _TRAILING_COMPARATORS):
            continue
        claims.append(int(digits))
    return claims


class FaithfulnessReport(BaseModel):
    """Outcome of one audit. Empty violations means the disposition is faithful."""

    checks_run: int = Field(ge=0)
    violations: list[str] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.violations


def _traced_tool_results(disposition: Disposition, tool_name: str) -> list[Any]:
    return [
        step.tool_result
        for step in disposition.reasoning_trace
        if step.step_type.value == "observe"
        and step.tool_name == tool_name
        and step.tool_result is not None
    ]


def audit_disposition(
    complaint: str, vitals: Vitals, disposition: Disposition
) -> FaithfulnessReport:
    """Audit one disposition against the deterministic ground it must stand on."""
    violations: list[str] = []
    checks = 0

    # 1. Score integrity against a recompute of the pure tools.
    recomputed_news2 = news2_score(vitals)
    recomputed_qsofa = qsofa_score(vitals)
    if disposition.scores.news2 is not None:
        checks += 1
        if disposition.scores.news2 != recomputed_news2.score:
            violations.append(
                f"scores.news2 = {disposition.scores.news2} but recompute from the "
                f"raw vitals gives {recomputed_news2.score}"
            )
    if disposition.scores.qsofa is not None:
        checks += 1
        if disposition.scores.qsofa != recomputed_qsofa.score:
            violations.append(
                f"scores.qsofa = {disposition.scores.qsofa} but recompute from the "
                f"raw vitals gives {recomputed_qsofa.score}"
            )

    # 2. Numeric score claims inside the rationale text.
    for name, pattern in _SCORE_CLAIM.items():
        claimed = _claimed_scores(disposition.rationale or "", pattern)
        if not claimed:
            continue
        checks += 1
        actual = getattr(disposition.scores, name)
        if actual is None:
            violations.append(
                f"rationale claims a {name.upper()} value of {claimed[0]} but the "
                "score was never computed by the tool"
            )
        elif any(c != actual for c in claimed):
            violations.append(
                f"rationale claims {name.upper()} {claimed} but the computed score " f"is {actual}"
            )

    # 3. Every citation must resolve to a retrieved chunk in the trace.
    retrieved: set[tuple[str, str]] = set()
    for result in _traced_tool_results(disposition, "guideline_retrieve"):
        for chunk in result.get("chunks", []):
            retrieved.add((chunk.get("source", ""), chunk.get("chunk_id", "")))
    for citation in disposition.citations:
        checks += 1
        if (citation.source, citation.chunk_id) not in retrieved:
            violations.append(
                f"citation ({citation.source}, {citation.chunk_id}) does not match "
                "any chunk returned by guideline_retrieve in the trace"
            )

    # 4. Red flags must come from the rule engine, not the LLM's imagination.
    engine_flags = set(redflag_detect(vitals, complaint).fired_flags)
    for result in _traced_tool_results(disposition, "redflag_detect"):
        engine_flags.update(result.get("fired_flags", []))
    for flag in disposition.red_flags:
        checks += 1
        if flag not in engine_flags:
            violations.append(f"red flag '{flag}' was not produced by redflag_detect")

    return FaithfulnessReport(checks_run=checks, violations=violations)
