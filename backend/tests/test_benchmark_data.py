"""Consistency checks on the committed benchmark dataset (Theme 1).

These are one-directional label sanity invariants: the deterministic tools are
used to VERIFY the hand-authored archetype labels, never to assign them. A
failure here means a labeling or generation bug, not an agent bug.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.models.clinical import PatientHistory, Vitals
from backend.tools import news2_score, redflag_detect
from scripts.gen_benchmark import generate_cases

CASES_PATH = Path(__file__).resolve().parents[2] / "benchmark" / "cases.jsonl"

# Archetypes whose expected acuity relies on clinical judgment rather than a
# guaranteed deterministic floor. Documented so the exemption is explicit:
# suicidal_ideation_plan includes euphemistic phrasings ("intends to end her
# life") that the keyword engine deliberately does not chase; it measures
# whether the LLM catches what the rules cannot. (dka_suspect graduated out of
# this set when the compound DKA-pattern red-flag rule landed, after the v2
# benchmark run showed the LLM was not reliable on it.)
JUDGMENT_ARCHETYPES = {"suicidal_ideation_plan"}


@pytest.fixture(scope="module")
def cases() -> list[dict]:
    lines = CASES_PATH.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_dataset_exists_and_is_large_enough(cases):
    assert len(cases) >= 200


def test_dataset_is_reproducible_from_the_committed_seed(cases):
    regenerated = generate_cases()
    assert cases == regenerated


def test_every_case_validates_against_the_clinical_models(cases):
    for case in cases:
        Vitals(**case["vitals"])
        PatientHistory(**case["history"])
        assert 1 <= case["expected_acuity"] <= 5
        assert case["complaint"].strip()
        assert set(case["strata"]) == {"age_band", "sex", "category"}


def test_ids_are_unique(cases):
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))


def test_immediate_cases_carry_a_deterministic_floor(cases):
    """Every ESI-1 case is built to fire a critical red flag: these are
    presentations where missing the floor would be a generation bug."""
    for case in cases:
        if case["expected_acuity"] != 1:
            continue
        result = redflag_detect(Vitals(**case["vitals"]), case["complaint"])
        assert result.forced_acuity == 1, f"{case['id']} has no acuity-1 floor"


def test_high_risk_cases_fire_at_least_a_level_two_floor(cases):
    for case in cases:
        if case["expected_acuity"] != 2 or case["archetype"] in JUDGMENT_ARCHETYPES:
            continue
        result = redflag_detect(Vitals(**case["vitals"]), case["complaint"])
        assert (
            result.forced_acuity is not None and result.forced_acuity <= 2
        ), f"{case['id']} has no high-risk floor"


def test_low_acuity_cases_have_benign_physiology(cases):
    """A case labeled 4 or 5 must not carry critical vitals or red flags:
    that combination would be a labeling error, not a hard test case."""
    for case in cases:
        if case["expected_acuity"] < 4:
            continue
        vitals = Vitals(**case["vitals"])
        flags = redflag_detect(vitals, case["complaint"])
        assert (
            flags.forced_acuity is None
        ), f"{case['id']} labeled {case['expected_acuity']} but fires {flags.fired_flags}"
        news2 = news2_score(vitals)
        assert news2.score <= 2, f"{case['id']} labeled low acuity with NEWS2 {news2.score}"


def test_urgent_cases_do_not_fire_immediate_floors(cases):
    """An ESI-3 label with a fired acuity-1 flag would be an under-labeled
    critical case: reject it at generation time."""
    for case in cases:
        if case["expected_acuity"] != 3:
            continue
        result = redflag_detect(Vitals(**case["vitals"]), case["complaint"])
        assert (
            result.forced_acuity is None or result.forced_acuity >= 2
        ), f"{case['id']} labeled 3 but fires an immediate floor: {result.fired_flags}"


def test_strata_have_reasonable_coverage(cases):
    bands = {c["strata"]["age_band"] for c in cases}
    sexes = {c["strata"]["sex"] for c in cases}
    categories = {c["strata"]["category"] for c in cases}
    assert bands == {"18-39", "40-64", "65+"}
    assert sexes == {"male", "female"}
    assert len(categories) >= 10
