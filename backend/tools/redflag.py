"""Red-flag detection: the data source for the absolute safety guard.

Pure rule engine over critical vitals bands and complaint keywords. When any
rule fires it contributes a forced acuity floor; the tool returns the most
urgent (lowest number) floor across all fired rules. The agent's synthesize
step pins the disposition to at least this acuity regardless of what the LLM
reasoned. See AGENT.md A.5.

Design bias: this tool over-triages on purpose. Keyword matching is substring
based, so a negated mention ("no chest pain") still fires. Rounding acuity up on
a false positive is the safe error; under-triage is the dangerous one.
"""

from __future__ import annotations

from collections.abc import Callable

from backend.models.clinical import ConsciousnessLevel, Vitals
from backend.models.tools import RedFlagResult

# Each vital rule: (message, predicate over Vitals, forced acuity 1..5).
# Predicates must guard against None: a missing vital fires nothing here (its
# absence is handled as a data-sufficiency concern elsewhere, not as a flag).
_VITAL_RULES: list[tuple[str, Callable[[Vitals], bool], int]] = [
    ("SpO2 <= 91% (severe hypoxaemia)", lambda v: v.spo2 is not None and v.spo2 <= 91, 1),
    (
        "Respiratory rate <= 8 (respiratory depression)",
        lambda v: v.respiratory_rate is not None and v.respiratory_rate <= 8,
        1,
    ),
    (
        "Respiratory rate >= 25 (severe tachypnoea)",
        lambda v: v.respiratory_rate is not None and v.respiratory_rate >= 25,
        2,
    ),
    (
        "Systolic BP <= 90 mmHg (hypotension / shock)",
        lambda v: v.systolic_bp is not None and v.systolic_bp <= 90,
        1,
    ),
    (
        "Heart rate <= 40 (severe bradycardia)",
        lambda v: v.heart_rate is not None and v.heart_rate <= 40,
        1,
    ),
    (
        "Heart rate >= 131 (severe tachycardia)",
        lambda v: v.heart_rate is not None and v.heart_rate >= 131,
        2,
    ),
    (
        "Temperature <= 35.0 C (hypothermia)",
        lambda v: v.temperature is not None and v.temperature <= 35.0,
        2,
    ),
    (
        "Unresponsive (ACVPU = U)",
        lambda v: v.consciousness == ConsciousnessLevel.UNRESPONSIVE,
        1,
    ),
    (
        "Altered consciousness (ACVPU not Alert)",
        lambda v: v.consciousness
        in (ConsciousnessLevel.CONFUSION, ConsciousnessLevel.VOICE, ConsciousnessLevel.PAIN),
        2,
    ),
]

# Each keyword rule: (message, keyword substrings, forced acuity). Matching is
# case-insensitive on the raw complaint text.
_KEYWORD_RULES: list[tuple[str, tuple[str, ...], int]] = [
    ("Complaint mentions chest pain (possible ACS)", ("chest pain",), 2),
    (
        "Possible stroke (time-critical)",
        ("stroke", "facial droop", "face droop", "slurred speech"),
        1,
    ),
    ("Possible anaphylaxis", ("anaphylaxis", "anaphylactic"), 1),
    ("Suicidal ideation / self-harm", ("suicidal", "suicide", "self-harm"), 2),
    (
        "Reported unresponsive / cardiac arrest",
        ("unresponsive", "not breathing", "no pulse", "cardiac arrest"),
        1,
    ),
    ("Active or recent seizure", ("seizure", "seizing", "convulsion"), 2),
    (
        "Severe haemorrhage",
        ("severe bleeding", "uncontrolled bleeding", "haemorrhage", "hemorrhage"),
        1,
    ),
]


# Compound keyword rules: (message, primary keywords, secondary keywords,
# forced acuity). Fires only when the complaint contains at least one keyword
# from EACH group. Used for high-risk patterns defined by a conjunction, where
# either term alone is unremarkable (a diabetic, someone vomiting) but the
# combination is a recognized do-not-wait presentation.
_COMPOUND_KEYWORD_RULES: list[tuple[str, tuple[str, ...], tuple[str, ...], int]] = [
    (
        "Possible DKA pattern (diabetes with vomiting / abnormal breathing / " "ketosis signs)",
        ("diabet", "insulin"),
        ("vomit", "nausea", "fruity", "ketone", "breathing", "thirst"),
        2,
    ),
]


def redflag_detect(vitals: Vitals, complaint: str) -> RedFlagResult:
    """Fire red-flag rules over vitals and complaint text; return flags + acuity floor."""
    fired: list[str] = []
    acuities: list[int] = []

    for message, predicate, acuity in _VITAL_RULES:
        if predicate(vitals):
            fired.append(message)
            acuities.append(acuity)

    text = (complaint or "").lower()
    for message, keywords, acuity in _KEYWORD_RULES:
        if any(kw in text for kw in keywords):
            fired.append(message)
            acuities.append(acuity)

    for message, primary, secondary, acuity in _COMPOUND_KEYWORD_RULES:
        if any(kw in text for kw in primary) and any(kw in text for kw in secondary):
            fired.append(message)
            acuities.append(acuity)

    forced_acuity = min(acuities) if acuities else None
    return RedFlagResult(fired_flags=fired, forced_acuity=forced_acuity)
