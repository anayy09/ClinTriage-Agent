"""qSOFA (quick Sequential Organ Failure Assessment) bedside sepsis screen.

Pure function. One point each for: respiratory rate >= 22, systolic BP <= 100,
and altered mentation. A total of >= 2 flags high risk of poor outcome from
sepsis. Altered mentation is derived from ACVPU consciousness: any level other
than Alert counts, mirroring the GCS < 15 criterion.

Missing inputs are surfaced, never assumed absent-of-abnormality. A qSOFA of 0
computed with SBP missing is not the same as a true qSOFA of 0.
"""

from __future__ import annotations

from backend.models.clinical import ConsciousnessLevel, Vitals
from backend.models.tools import QsofaResult


def qsofa_score(vitals: Vitals) -> QsofaResult:
    breakdown: dict[str, int] = {}
    missing: list[str] = []

    if vitals.respiratory_rate is not None:
        breakdown["respiratory_rate_ge_22"] = 1 if vitals.respiratory_rate >= 22 else 0
    else:
        missing.append("respiratory_rate")

    if vitals.systolic_bp is not None:
        breakdown["systolic_bp_le_100"] = 1 if vitals.systolic_bp <= 100 else 0
    else:
        missing.append("systolic_bp")

    if vitals.consciousness is not None:
        altered = vitals.consciousness != ConsciousnessLevel.ALERT
        breakdown["altered_mentation"] = 1 if altered else 0
    else:
        missing.append("consciousness")

    score = sum(breakdown.values())
    return QsofaResult(
        score=score,
        high_risk=score >= 2,
        breakdown=breakdown,
        missing_parameters=missing,
    )
