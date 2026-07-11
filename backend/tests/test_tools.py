"""Phase 2 exit: known-answer + boundary tests for the five clinical tools.

A scoring bug here is a patient-safety bug, so the scoring tables and the
red-flag rules are exercised at every band boundary, not just at a happy path.
"""

from __future__ import annotations

import pytest

from backend.models.clinical import ConsciousnessLevel, Vitals
from backend.models.tools import DrugInteractionSeverity, News2RiskBand
from backend.tools import (
    drug_interaction,
    guideline_retrieve,
    news2_score,
    qsofa_score,
    redflag_detect,
)

# --------------------------------------------------------------------------
# news2_score
# --------------------------------------------------------------------------

NORMAL_VITALS = dict(
    respiratory_rate=16,
    spo2=98,
    on_oxygen=False,
    temperature=37.0,
    systolic_bp=120,
    heart_rate=70,
    consciousness=ConsciousnessLevel.ALERT,
)


def test_news2_all_normal_is_zero_low():
    r = news2_score(Vitals(**NORMAL_VITALS))
    assert r.score == 0
    assert r.risk_band == News2RiskBand.LOW
    assert r.missing_parameters == []
    assert all(v == 0 for v in r.breakdown.values())


def test_news2_high_risk_case():
    # RR24=2, SpO2 90=3, O2 yes=2, temp39.2=2, SBP95=2, HR120=2, confusion=3 => 16
    r = news2_score(
        Vitals(
            respiratory_rate=24,
            spo2=90,
            on_oxygen=True,
            temperature=39.2,
            systolic_bp=95,
            heart_rate=120,
            consciousness=ConsciousnessLevel.CONFUSION,
        )
    )
    assert r.score == 16
    assert r.risk_band == News2RiskBand.HIGH


def test_news2_low_medium_from_single_red_score():
    # A single parameter of 3 with an otherwise-low aggregate => low-medium.
    v = {**NORMAL_VITALS, "respiratory_rate": 26}  # RR>=25 scores 3
    r = news2_score(Vitals(**v))
    assert r.score == 3
    assert r.risk_band == News2RiskBand.LOW_MEDIUM


def test_news2_medium_band_no_single_three():
    # RR21=2, SpO2 93=2, temp38.5=1, SBP105=1 => 6, no single 3 => medium.
    r = news2_score(
        Vitals(
            respiratory_rate=21,
            spo2=93,
            on_oxygen=False,
            temperature=38.5,
            systolic_bp=105,
            heart_rate=70,
            consciousness=ConsciousnessLevel.ALERT,
        )
    )
    assert r.score == 6
    assert r.risk_band == News2RiskBand.MEDIUM
    assert 3 not in r.breakdown.values()


def test_news2_missing_parameters_surfaced():
    r = news2_score(Vitals(respiratory_rate=24))
    assert r.score == 2  # only RR scored
    assert r.breakdown == {"respiratory_rate": 2}
    assert set(r.missing_parameters) == {
        "spo2",
        "on_oxygen",
        "temperature",
        "systolic_bp",
        "heart_rate",
        "consciousness",
    }


@pytest.mark.parametrize(
    "rr,expected",
    [(8, 3), (9, 1), (11, 1), (12, 0), (20, 0), (21, 2), (24, 2), (25, 3)],
)
def test_news2_respiratory_rate_boundaries(rr, expected):
    assert news2_score(Vitals(respiratory_rate=rr)).breakdown["respiratory_rate"] == expected


@pytest.mark.parametrize(
    "spo2,expected",
    [(91, 3), (92, 2), (93, 2), (94, 1), (95, 1), (96, 0)],
)
def test_news2_spo2_boundaries(spo2, expected):
    assert news2_score(Vitals(spo2=spo2)).breakdown["spo2"] == expected


@pytest.mark.parametrize(
    "sbp,expected",
    [(90, 3), (91, 2), (100, 2), (101, 1), (110, 1), (111, 0), (219, 0), (220, 3)],
)
def test_news2_systolic_bp_boundaries(sbp, expected):
    assert news2_score(Vitals(systolic_bp=sbp)).breakdown["systolic_bp"] == expected


@pytest.mark.parametrize(
    "hr,expected",
    [(40, 3), (41, 1), (50, 1), (51, 0), (90, 0), (91, 1), (110, 1), (111, 2), (130, 2), (131, 3)],
)
def test_news2_heart_rate_boundaries(hr, expected):
    assert news2_score(Vitals(heart_rate=hr)).breakdown["heart_rate"] == expected


@pytest.mark.parametrize(
    "temp,expected",
    [(35.0, 3), (35.1, 1), (36.0, 1), (36.1, 0), (38.0, 0), (38.1, 1), (39.0, 1), (39.1, 2)],
)
def test_news2_temperature_boundaries(temp, expected):
    assert news2_score(Vitals(temperature=temp)).breakdown["temperature"] == expected


@pytest.mark.parametrize(
    "level,expected",
    [
        (ConsciousnessLevel.ALERT, 0),
        (ConsciousnessLevel.CONFUSION, 3),
        (ConsciousnessLevel.VOICE, 3),
        (ConsciousnessLevel.PAIN, 3),
        (ConsciousnessLevel.UNRESPONSIVE, 3),
    ],
)
def test_news2_consciousness_boundaries(level, expected):
    assert news2_score(Vitals(consciousness=level)).breakdown["consciousness"] == expected


def test_news2_on_oxygen_scores_two():
    assert news2_score(Vitals(on_oxygen=True)).breakdown["on_oxygen"] == 2
    assert news2_score(Vitals(on_oxygen=False)).breakdown["on_oxygen"] == 0


# --------------------------------------------------------------------------
# qsofa_score
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rr,sbp,level,expected_score,high_risk",
    [
        (18, 120, ConsciousnessLevel.ALERT, 0, False),
        (22, 120, ConsciousnessLevel.ALERT, 1, False),
        (22, 100, ConsciousnessLevel.ALERT, 2, True),
        (22, 90, ConsciousnessLevel.VOICE, 3, True),
        (21, 101, ConsciousnessLevel.ALERT, 0, False),  # just-below thresholds
    ],
)
def test_qsofa_known_answers(rr, sbp, level, expected_score, high_risk):
    r = qsofa_score(Vitals(respiratory_rate=rr, systolic_bp=sbp, consciousness=level))
    assert r.score == expected_score
    assert r.high_risk is high_risk


def test_qsofa_missing_parameters():
    r = qsofa_score(Vitals(respiratory_rate=22))
    assert r.score == 1
    assert set(r.missing_parameters) == {"systolic_bp", "consciousness"}


# --------------------------------------------------------------------------
# redflag_detect
# --------------------------------------------------------------------------


def test_redflag_none_fired():
    r = redflag_detect(Vitals(**NORMAL_VITALS), "mild ankle sprain, walking")
    assert r.fired_flags == []
    assert r.forced_acuity is None


@pytest.mark.parametrize(
    "vitals,acuity",
    [
        (Vitals(spo2=91), 1),
        (Vitals(respiratory_rate=8), 1),
        (Vitals(respiratory_rate=25), 2),
        (Vitals(systolic_bp=90), 1),
        (Vitals(heart_rate=40), 1),
        (Vitals(heart_rate=131), 2),
        (Vitals(temperature=35.0), 2),
        (Vitals(consciousness=ConsciousnessLevel.UNRESPONSIVE), 1),
        (Vitals(consciousness=ConsciousnessLevel.CONFUSION), 2),
    ],
)
def test_redflag_vital_bands_fire(vitals, acuity):
    r = redflag_detect(vitals, "")
    assert len(r.fired_flags) >= 1
    assert r.forced_acuity == acuity


@pytest.mark.parametrize(
    "complaint,acuity",
    [
        ("crushing chest pain radiating to arm", 2),
        ("sudden facial droop and slurred speech, possible stroke", 1),
        ("bee sting with anaphylaxis and swelling", 1),
        ("patient expressed suicidal thoughts", 2),
        ("found unresponsive on the floor", 1),
        ("witnessed seizure lasting two minutes", 2),
        ("severe bleeding from a laceration", 1),
    ],
)
def test_redflag_keywords_fire(complaint, acuity):
    r = redflag_detect(Vitals(), complaint)
    assert len(r.fired_flags) >= 1
    assert r.forced_acuity == acuity


def test_redflag_forced_acuity_is_most_urgent():
    # chest pain (2) plus stroke (1) => floor pinned to the most urgent, 1.
    r = redflag_detect(Vitals(), "chest pain and signs of stroke")
    assert r.forced_acuity == 1
    assert len(r.fired_flags) == 2


def test_redflag_combines_vitals_and_keywords():
    r = redflag_detect(Vitals(spo2=85), "chest pain")
    assert r.forced_acuity == 1  # SpO2 band (1) beats chest pain (2)
    assert len(r.fired_flags) == 2


@pytest.mark.parametrize(
    "complaint",
    [
        "type 1 diabetic vomiting since yesterday, breathing deep and fast",
        "insulin ran out three days ago, nauseated with deep sighing breathing",
        "diabetic with a fruity smell on the breath, very thirsty",
    ],
)
def test_redflag_compound_dka_pattern_fires(complaint):
    """Diabetes context plus vomiting / abnormal breathing / ketosis signs is a
    do-not-wait pattern: floor 2 without depending on LLM judgment."""
    r = redflag_detect(Vitals(), complaint)
    assert any("DKA" in f for f in r.fired_flags)
    assert r.forced_acuity == 2


@pytest.mark.parametrize(
    "complaint",
    [
        "type 2 diabetic requesting a metformin refill",  # diabetes alone
        "vomiting after a takeaway meal last night",  # secondary term alone
    ],
)
def test_redflag_compound_dka_needs_both_terms(complaint):
    r = redflag_detect(Vitals(), complaint)
    assert not any("DKA" in f for f in r.fired_flags)


# --------------------------------------------------------------------------
# drug_interaction
# --------------------------------------------------------------------------


def test_drug_interaction_known_pair():
    r = drug_interaction(["warfarin", "aspirin"])
    assert len(r.interactions) == 1
    assert r.interactions[0].severity == DrugInteractionSeverity.MAJOR
    assert r.unknown_drugs == []


def test_drug_interaction_case_and_order_insensitive():
    r = drug_interaction(["Aspirin", "WARFARIN"])
    assert len(r.interactions) == 1


def test_drug_interaction_contraindicated():
    r = drug_interaction(["sildenafil", "nitroglycerin"])
    assert r.interactions[0].severity == DrugInteractionSeverity.CONTRAINDICATED


def test_drug_interaction_no_interaction_between_known_drugs():
    r = drug_interaction(["warfarin", "metformin"])
    assert r.interactions == []
    assert r.unknown_drugs == []


def test_drug_interaction_unknown_drug_flagged():
    r = drug_interaction(["tylenol"])
    assert r.unknown_drugs == ["tylenol"]
    assert r.interactions == []


def test_drug_interaction_multiple_and_dedup():
    r = drug_interaction(["warfarin", "warfarin", "aspirin", "simvastatin", "clarithromycin"])
    severities = sorted(i.severity.value for i in r.interactions)
    # warfarin+aspirin and simvastatin+clarithromycin, each once.
    assert len(r.interactions) == 2
    assert severities == ["major", "major"]


# --------------------------------------------------------------------------
# guideline_retrieve (graceful degradation)
# --------------------------------------------------------------------------


def test_guideline_retrieve_empty_when_no_index(monkeypatch):
    # When the index has not been built, the tool degrades to an empty result
    # rather than raising or hitting the network. On-topic retrieval quality is
    # covered hermetically and live in test_rag.py.
    import backend.tools.guideline as guideline_mod

    monkeypatch.setattr(guideline_mod, "default_retriever", lambda: None)
    r = guideline_retrieve("sepsis red flags adult", k=4)
    assert r.chunks == []
