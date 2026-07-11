"""NEWS2 trend across two vitals snapshots (serial-vitals deterioration).

Pure function built on the tested news2_score tool. A rising score is acted on
deterministically: RCP NEWS2 guidance escalates the clinical response when the
score increases by 2 or more points, independent of the absolute value, because
trajectory predicts deterioration better than a single snapshot. synthesize
enforces the resulting acuity floor; this tool also lets the LLM see and cite
the trend.
"""

from __future__ import annotations

from backend.models.clinical import Vitals
from backend.models.tools import News2RiskBand, News2TrendResult
from backend.tools.news2 import news2_score

# Score rise that mandates an escalated response per RCP NEWS2 guidance.
WORSENING_DELTA = 2


def news2_trend(previous: Vitals | None, current: Vitals) -> News2TrendResult:
    """Compare NEWS2 between snapshots; flag deterioration that demands escalation."""
    if previous is None:
        return News2TrendResult(
            available=False,
            note="No previous vitals snapshot was provided for this case.",
        )

    prev = news2_score(previous)
    curr = news2_score(current)
    delta = curr.score - prev.score
    band_escalated_to_high = (
        curr.risk_band == News2RiskBand.HIGH and prev.risk_band != News2RiskBand.HIGH
    )
    worsening = delta >= WORSENING_DELTA or band_escalated_to_high

    if worsening:
        note = (
            f"NEWS2 rose from {prev.score} ({prev.risk_band.value}) to "
            f"{curr.score} ({curr.risk_band.value}); deterioration warrants an "
            "escalated response."
        )
    elif delta < 0:
        note = f"NEWS2 improved from {prev.score} to {curr.score}."
    else:
        note = f"NEWS2 stable ({prev.score} to {curr.score})."

    missing = sorted(set(prev.missing_parameters) | set(curr.missing_parameters))
    return News2TrendResult(
        available=True,
        previous_score=prev.score,
        current_score=curr.score,
        delta=delta,
        previous_band=prev.risk_band,
        current_band=curr.risk_band,
        worsening=worsening,
        missing_parameters=missing,
        note=note,
    )
