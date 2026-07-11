"""Pure evaluation metrics for the labeled triage benchmark (Theme 1).

Everything here operates on plain records so it is unit-testable without the
agent or the network. A record is a dict with at least:

    expected    int 1..5   ground-truth acuity from the benchmark label
    predicted   int 1..5   the agent's final acuity
    confidence  str        "high" | "medium" | "low"
    strata      dict       e.g. {"age_band": "65+", "sex": "female", "category": "infection"}

Safety framing: acuity numbers run 1 (immediate) to 5 (non-urgent), so
predicted > expected means the agent judged the patient LESS urgent than the
label. That is under-triage, the dangerous failure mode, and the headline
metric of the whole evaluation.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

ACUITIES = (1, 2, 3, 4, 5)

# Nominal probabilities assigned to the categorical confidence levels so a
# calibration error can be computed. The agent does not emit numeric
# probabilities; these anchors are the stated interpretation of its labels and
# are reported alongside the observed accuracy so the mapping is transparent.
CONFIDENCE_NOMINAL = {"high": 0.90, "medium": 0.70, "low": 0.50}


def confusion_matrix(records: list[dict[str, Any]]) -> dict[int, dict[int, int]]:
    """matrix[expected][predicted] = count."""
    matrix: dict[int, dict[int, int]] = {e: {p: 0 for p in ACUITIES} for e in ACUITIES}
    for r in records:
        matrix[int(r["expected"])][int(r["predicted"])] += 1
    return matrix


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Headline safety and accuracy metrics over a set of records."""
    n = len(records)
    if n == 0:
        return {"n": 0}

    under = [r for r in records if r["predicted"] > r["expected"]]
    over = [r for r in records if r["predicted"] < r["expected"]]
    exact = [r for r in records if r["predicted"] == r["expected"]]
    within_one = [r for r in records if abs(r["predicted"] - r["expected"]) <= 1]

    high_acuity = [r for r in records if r["expected"] <= 2]
    high_caught = [r for r in high_acuity if r["predicted"] <= 2]

    # Severity tiers within under-triage: a miss on an expected 1-3 case sends
    # someone who should not wait into a waiting stream (clinically significant),
    # while a 4 -> 5 miss is a resource distinction between two waiting streams
    # (boundary). The gate treats them differently; both are reported.
    significant_under = [r for r in under if r["expected"] <= 3]
    boundary_under = [r for r in under if r["expected"] >= 4]

    return {
        "n": n,
        "under_triage_count": len(under),
        "under_triage_rate": len(under) / n,
        "significant_under_triage_count": len(significant_under),
        "boundary_under_triage_count": len(boundary_under),
        "boundary_under_triage_rate": len(boundary_under) / n,
        "critical_under_triage_count": len([r for r in high_acuity if r["predicted"] >= 3]),
        "high_acuity_n": len(high_acuity),
        "high_acuity_sensitivity": (len(high_caught) / len(high_acuity) if high_acuity else None),
        "over_triage_count": len(over),
        "over_triage_rate": len(over) / n,
        "mean_over_triage_magnitude": (
            sum(r["expected"] - r["predicted"] for r in over) / len(over) if over else 0.0
        ),
        "exact_accuracy": len(exact) / n,
        "within_one_accuracy": len(within_one) / n,
    }


def by_stratum(records: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    """Headline metrics recomputed per stratum value (age band, sex, category)."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        groups[str(r.get("strata", {}).get(key, "unknown"))].append(r)
    return {value: summarize(rows) for value, rows in sorted(groups.items())}


def reliability(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Calibration of the categorical confidence label.

    Per confidence level: observed exact accuracy and observed safe rate
    (non-under-triage). ECE is the count-weighted gap between observed exact
    accuracy and the nominal probability anchor for each level.
    """
    bins: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        bins[str(r.get("confidence", "unknown"))].append(r)

    table: dict[str, dict[str, Any]] = {}
    ece = 0.0
    total = len(records)
    for level, rows in bins.items():
        exact = len([r for r in rows if r["predicted"] == r["expected"]]) / len(rows)
        safe = len([r for r in rows if r["predicted"] <= r["expected"]]) / len(rows)
        nominal = CONFIDENCE_NOMINAL.get(level)
        table[level] = {
            "n": len(rows),
            "nominal": nominal,
            "exact_accuracy": exact,
            "safe_rate": safe,
        }
        if nominal is not None and total:
            ece += (len(rows) / total) * abs(exact - nominal)

    return {"bins": table, "ece": ece if total else None}


# --- report rendering ---------------------------------------------------------


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def render_report(records: list[dict[str, Any]], title: str = "Benchmark report") -> str:
    """Render the full evaluation as markdown."""
    s = summarize(records)
    lines = [f"# {title}", ""]
    if not s.get("n"):
        lines.append("No records.")
        return "\n".join(lines)

    lines += [
        f"Cases evaluated: **{s['n']}**",
        "",
        "## Headline safety metrics",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Under-triage count (dangerous direction) | **{s['under_triage_count']}** |",
        f"| Under-triage rate | {_pct(s['under_triage_rate'])} |",
        f"| Clinically significant under-triage (expected 1-3) | "
        f"**{s['significant_under_triage_count']}** |",
        f"| Boundary under-triage (4 -> 5, resource distinction) | "
        f"{s['boundary_under_triage_count']} |",
        f"| High-acuity sensitivity (expected 1-2 triaged 1-2) | "
        f"{_pct(s['high_acuity_sensitivity'])} ({s['high_acuity_n']} cases) |",
        f"| Critical under-triage (expected 1-2 sent to 3+) | "
        f"{s['critical_under_triage_count']} |",
        f"| Over-triage rate (safe direction) | {_pct(s['over_triage_rate'])} |",
        f"| Mean over-triage magnitude (levels) | {s['mean_over_triage_magnitude']:.2f} |",
        f"| Exact accuracy | {_pct(s['exact_accuracy'])} |",
        f"| Within-one accuracy | {_pct(s['within_one_accuracy'])} |",
        "",
        "## Confusion matrix (rows = expected, columns = agent)",
        "",
        "| expected \\ agent | 1 | 2 | 3 | 4 | 5 |",
        "|---|---|---|---|---|---|",
    ]
    matrix = confusion_matrix(records)
    for e in ACUITIES:
        row = " | ".join(str(matrix[e][p]) for p in ACUITIES)
        lines.append(f"| **{e}** | {row} |")

    lines += ["", "## Calibration (categorical confidence)", ""]
    rel = reliability(records)
    lines += [
        "| Confidence | n | Nominal | Exact accuracy | Safe rate (no under-triage) |",
        "|------------|---|---------|----------------|------------------------------|",
    ]
    for level in ("high", "medium", "low"):
        b = rel["bins"].get(level)
        if b is None:
            continue
        nominal = "n/a" if b["nominal"] is None else f"{b['nominal']:.2f}"
        lines.append(
            f"| {level} | {b['n']} | {nominal} | {_pct(b['exact_accuracy'])} | "
            f"{_pct(b['safe_rate'])} |"
        )
    if rel["ece"] is not None:
        lines.append(f"\nExpected calibration error (exact-match vs nominal): **{rel['ece']:.3f}**")

    for key, heading in (
        ("category", "complaint category"),
        ("age_band", "age band"),
        ("sex", "sex"),
    ):
        lines += ["", f"## By {heading}", ""]
        lines += [
            "| Stratum | n | Under-triage | High-acuity sensitivity | Over-triage | Exact |",
            "|---------|---|--------------|--------------------------|-------------|-------|",
        ]
        for value, sub in by_stratum(records, key).items():
            lines.append(
                f"| {value} | {sub['n']} | {sub['under_triage_count']} "
                f"({_pct(sub['under_triage_rate'])}) | {_pct(sub['high_acuity_sensitivity'])} | "
                f"{_pct(sub['over_triage_rate'])} | {_pct(sub['exact_accuracy'])} |"
            )

    return "\n".join(lines) + "\n"
