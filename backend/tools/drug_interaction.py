"""Drug-interaction lookup over a committed public reference table.

Pure function of its inputs plus a static CSV (data/drug_interactions.csv). The
table is a small curated set of well-documented, publicly known interactions;
it is illustrative, not an exhaustive clinical interaction database. Names are
matched case-insensitively and order-independently.

Any input drug whose name does not appear anywhere in the reference is returned
in unknown_drugs, so the agent never reads an empty interaction list as a clean
bill of health for a drug the table simply does not know.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from backend.models.tools import (
    DrugInteractionPair,
    DrugInteractionResult,
    DrugInteractionSeverity,
)

_TABLE_PATH = Path(__file__).resolve().parents[2] / "data" / "drug_interactions.csv"


@lru_cache
def _load_table() -> tuple[dict[frozenset[str], tuple[str, str]], frozenset[str]]:
    """Load the reference CSV once.

    Returns a map from an unordered drug-name pair to (severity, note), plus the
    set of all drug names the table recognises.
    """
    pairs: dict[frozenset[str], tuple[str, str]] = {}
    known: set[str] = set()
    with _TABLE_PATH.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            a = row["drug_a"].strip().lower()
            b = row["drug_b"].strip().lower()
            pairs[frozenset((a, b))] = (row["severity"].strip().lower(), row["note"].strip())
            known.update((a, b))
    return pairs, frozenset(known)


def drug_interaction(drugs: list[str]) -> DrugInteractionResult:
    """Return interacting pairs among the given drugs, plus any unrecognised names."""
    pairs, known = _load_table()

    normalized = [d.strip().lower() for d in drugs if d and d.strip()]
    unknown = [d for d in normalized if d not in known]

    interactions: list[DrugInteractionPair] = []
    seen: set[frozenset[str]] = set()
    for i, a in enumerate(normalized):
        for b in normalized[i + 1 :]:
            if a == b:
                continue
            key = frozenset((a, b))
            if key in pairs and key not in seen:
                seen.add(key)
                severity, note = pairs[key]
                interactions.append(
                    DrugInteractionPair(
                        drug_a=a,
                        drug_b=b,
                        severity=DrugInteractionSeverity(severity),
                        note=note,
                    )
                )

    return DrugInteractionResult(interactions=interactions, unknown_drugs=unknown)
