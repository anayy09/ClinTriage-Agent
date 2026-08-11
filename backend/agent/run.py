"""CLI: run the triage agent over a vignette JSON and print the disposition.

python -m backend.agent.run --vignette data/vignettes/sepsis_01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from backend.agent.graph import run_triage
from backend.models.clinical import PatientHistory, Vitals
from backend.obs import setup_tracing


def load_vignette(path: str | Path) -> tuple[str, Vitals, PatientHistory, Vitals | None]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    complaint = data["complaint"]
    vitals = Vitals(**data.get("vitals", {}))
    history = PatientHistory(**data.get("history", {}))
    previous = data.get("previous_vitals")
    previous_vitals = Vitals(**previous) if previous is not None else None
    return complaint, vitals, history, previous_vitals


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ClinTriage over a vignette.")
    parser.add_argument("--vignette", required=True, help="Path to a vignette JSON file")
    args = parser.parse_args()

    # The model may emit non-cp1252 characters; force UTF-8 on the console.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    # No-op unless OTEL_TRACES_ENABLED=1. With it set and no collector
    # configured, spans print to stdout, which makes this CLI the quickest way
    # to see the span tree for a single case.
    setup_tracing()

    complaint, vitals, history, previous_vitals = load_vignette(args.vignette)
    disposition = run_triage(complaint, vitals, history, previous_vitals=previous_vitals)
    print(disposition.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
