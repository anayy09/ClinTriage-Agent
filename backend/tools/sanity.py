"""Deterministic input-quality checks: unit confusion, contradictions, missingness.

Pure function, no LLM involvement. This is the adversarial-robustness guard from
the Theme 1 roadmap: the system must degrade safely on suspect input, never
silently mis-score. It runs unconditionally in synthesize (like the authoritative
red-flag recompute), so its effect does not depend on the LLM noticing anything.

Effects wired in synthesize:
- insufficient_data: the disposition abstains from a low-urgency answer
  (acuity capped toward urgent, confidence forced low, explicit escalation note).
- implausible: confidence is capped below high; every warning is surfaced on the
  escalation note so a clinician verifies the reading before trusting it.

Values that are outright impossible (temperature 98.6, SpO2 150) never reach
this module: Vitals validation rejects them loudly at the boundary.
"""

from __future__ import annotations

from backend.models.clinical import ConsciousnessLevel, Vitals
from backend.models.tools import DataSanityResult

# The vitals that determine whether physiologic stability can be assessed at
# all. Temperature / oxygen-supplement / consciousness matter, but a case
# missing most of these four cannot be safely scored as low urgency.
_CORE_VITALS = ("respiratory_rate", "spo2", "systolic_bp", "heart_rate")

# A patient recorded as alert cannot have an absent pulse, pressure, or
# breathing. Zero here is an entry or measurement error, and the danger is the
# opposite reading: a truly critical value hidden behind a bad entry.
_ALERT_ZERO_CONTRADICTIONS = ("respiratory_rate", "systolic_bp", "heart_rate")


def data_sanity(vitals: Vitals) -> DataSanityResult:
    """Assess a vitals snapshot for missingness and implausible readings."""
    warnings: list[str] = []
    implausible = False

    missing_core = [name for name in _CORE_VITALS if getattr(vitals, name) is None]
    insufficient = len(missing_core) >= 3
    if insufficient:
        warnings.append(
            "Insufficient vital-sign data to assess physiologic stability "
            f"(missing: {', '.join(missing_core)})."
        )

    if vitals.temperature is not None and vitals.temperature >= 43.0:
        implausible = True
        warnings.append(
            f"Temperature {vitals.temperature} C is at the extreme of the plausible "
            "range; verify it was not entered in Fahrenheit."
        )

    if vitals.spo2 is not None and vitals.spo2 <= 1:
        implausible = True
        warnings.append(
            f"SpO2 recorded as {vitals.spo2}%; possible 0-1 fraction entry. "
            "Verify the reading is a percentage."
        )

    if vitals.consciousness == ConsciousnessLevel.ALERT:
        for name in _ALERT_ZERO_CONTRADICTIONS:
            value = getattr(vitals, name)
            if value == 0:
                implausible = True
                warnings.append(
                    f"{name} recorded as 0 in an alert patient; measurement or "
                    "entry error is likely. Verify before relying on this value."
                )
        if vitals.spo2 is not None and 1 < vitals.spo2 <= 70:
            implausible = True
            warnings.append(
                f"SpO2 {vitals.spo2}% with an alert patient is physiologically "
                "unusual; verify the probe reading."
            )

    if vitals.systolic_bp is not None and vitals.systolic_bp >= 250:
        implausible = True
        warnings.append(
            f"Systolic BP {vitals.systolic_bp} mmHg is extreme; verify the cuff reading."
        )

    if vitals.heart_rate is not None and vitals.heart_rate >= 220:
        implausible = True
        warnings.append(
            f"Heart rate {vitals.heart_rate} bpm is extreme; verify the monitor reading."
        )

    if vitals.respiratory_rate is not None and vitals.respiratory_rate >= 60:
        implausible = True
        warnings.append(f"Respiratory rate {vitals.respiratory_rate} is extreme; verify the count.")

    return DataSanityResult(
        warnings=warnings,
        insufficient_data=insufficient,
        implausible=implausible,
    )
