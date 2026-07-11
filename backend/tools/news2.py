"""NEWS2 aggregate early-warning score (RCP National Early Warning Score 2).

Pure function. The LLM must never reproduce this arithmetic; it calls this tool.
Implements the standard NEWS2 Scale 1 table. Scale 2 (target 88-92% SpO2 for
hypercapnic respiratory failure) is out of scope for v1 and noted as a known
limitation.

A parameter that is None in the input is treated as missing: it contributes 0
to the aggregate, is omitted from the breakdown, and is listed in
missing_parameters. A low aggregate over incomplete data must never read as
reassuring, which is why the missing set is surfaced explicitly.
"""

from __future__ import annotations

from backend.models.clinical import ConsciousnessLevel, Vitals
from backend.models.tools import News2Result, News2RiskBand


def _score_respiratory_rate(rr: int) -> int:
    if rr <= 8:
        return 3
    if rr <= 11:
        return 1
    if rr <= 20:
        return 0
    if rr <= 24:
        return 2
    return 3


def _score_spo2(spo2: int) -> int:
    if spo2 <= 91:
        return 3
    if spo2 <= 93:
        return 2
    if spo2 <= 95:
        return 1
    return 0


def _score_temperature(temp: float) -> int:
    if temp <= 35.0:
        return 3
    if temp <= 36.0:
        return 1
    if temp <= 38.0:
        return 0
    if temp <= 39.0:
        return 1
    return 2


def _score_systolic_bp(sbp: int) -> int:
    if sbp <= 90:
        return 3
    if sbp <= 100:
        return 2
    if sbp <= 110:
        return 1
    if sbp <= 219:
        return 0
    return 3


def _score_heart_rate(hr: int) -> int:
    if hr <= 40:
        return 3
    if hr <= 50:
        return 1
    if hr <= 90:
        return 0
    if hr <= 110:
        return 1
    if hr <= 130:
        return 2
    return 3


def _risk_band(score: int, subscores: list[int]) -> News2RiskBand:
    """NEWS2 clinical-response banding.

    A single parameter scoring 3 (a 'red score') raises an otherwise-low
    aggregate to low-medium, triggering urgent review even when the total is small.
    """
    if score >= 7:
        return News2RiskBand.HIGH
    if score >= 5:
        return News2RiskBand.MEDIUM
    if 3 in subscores:
        return News2RiskBand.LOW_MEDIUM
    return News2RiskBand.LOW


def news2_score(vitals: Vitals) -> News2Result:
    """Compute the aggregate NEWS2 score and risk band from a vitals snapshot."""
    breakdown: dict[str, int] = {}
    missing: list[str] = []

    if vitals.respiratory_rate is not None:
        breakdown["respiratory_rate"] = _score_respiratory_rate(vitals.respiratory_rate)
    else:
        missing.append("respiratory_rate")

    if vitals.spo2 is not None:
        breakdown["spo2"] = _score_spo2(vitals.spo2)
    else:
        missing.append("spo2")

    # Supplemental oxygen scores 2. Only scored when the flag is known.
    if vitals.on_oxygen is not None:
        breakdown["on_oxygen"] = 2 if vitals.on_oxygen else 0
    else:
        missing.append("on_oxygen")

    if vitals.temperature is not None:
        breakdown["temperature"] = _score_temperature(vitals.temperature)
    else:
        missing.append("temperature")

    if vitals.systolic_bp is not None:
        breakdown["systolic_bp"] = _score_systolic_bp(vitals.systolic_bp)
    else:
        missing.append("systolic_bp")

    if vitals.heart_rate is not None:
        breakdown["heart_rate"] = _score_heart_rate(vitals.heart_rate)
    else:
        missing.append("heart_rate")

    if vitals.consciousness is not None:
        breakdown["consciousness"] = 0 if vitals.consciousness == ConsciousnessLevel.ALERT else 3
    else:
        missing.append("consciousness")

    score = sum(breakdown.values())
    return News2Result(
        score=score,
        breakdown=breakdown,
        risk_band=_risk_band(score, list(breakdown.values())),
        missing_parameters=missing,
    )
