"""Run every synthetic vignette end to end and print a markdown eval table.

    python -m scripts.eval

A disposition is "sensible" if it is not an under-triage: the agent's acuity
number is not greater (less urgent) than the vignette's expected acuity.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from backend.agent.graph import run_triage
from backend.models.clinical import PatientHistory, Vitals
from backend.tools import redflag_detect

VIGNETTE_DIR = Path(__file__).resolve().parents[1] / "data" / "vignettes"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    rows = []
    under_triage = 0

    for path in sorted(VIGNETTE_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        complaint = data["complaint"]
        vitals = Vitals(**data.get("vitals", {}))
        history = PatientHistory(**data.get("history", {}))
        expected = data.get("expected_acuity")

        disp = run_triage(complaint, vitals, history)
        forced = redflag_detect(vitals, complaint).forced_acuity
        override_hit = forced is not None and disp.acuity == forced
        sensible = expected is None or disp.acuity <= expected
        if expected is not None and disp.acuity > expected:
            under_triage += 1

        rows.append(
            {
                "name": data.get("name", path.stem),
                "expected": expected,
                "acuity": disp.acuity,
                "flags": len(disp.red_flags),
                "override": "yes" if override_hit else "no",
                "sensible": "yes" if sensible else "NO (under-triage)",
                "conf": disp.confidence.value,
            }
        )
        print(
            f"  ran {data.get('name', path.stem):18s} -> acuity {disp.acuity} (expected {expected})"
        )

    print("\n| # | Vignette | Expected | Agent | Fired flags | Override | Confidence | Sensible? |")
    print("|---|----------|----------|-------|-------------|----------|------------|-----------|")
    for i, r in enumerate(rows, 1):
        print(
            f"| {i} | {r['name']} | {r['expected']} | {r['acuity']} | {r['flags']} | "
            f"{r['override']} | {r['conf']} | {r['sensible']} |"
        )
    print(f"\nUnder-triage count: {under_triage} / {len(rows)}. Target: 0.")


if __name__ == "__main__":
    main()
