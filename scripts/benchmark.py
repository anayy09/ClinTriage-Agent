"""Run the labeled benchmark end to end against the live agent (Theme 1).

    python -m scripts.benchmark                 # full run, report to benchmark/results/
    python -m scripts.benchmark --limit 20      # smoke run
    python -m scripts.benchmark --gate          # non-zero exit on any under-triage
    python -m scripts.benchmark --gate --max-over-triage 0.6

Each case runs through the same compiled graph the API serves. The output is a
results.jsonl (one record per case, reproducible) and a report.md with the
headline safety metrics, confusion matrix, calibration table, per-stratum
breakdowns, and the faithfulness-audit summary.

The gate encodes the project's safety stance: under-triage is the failure mode
that must stay at zero; over-triage spends resources and gets a budget, not a
prohibition.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

from backend.agent.graph import build_graph, initial_state
from backend.config import get_settings
from backend.models.clinical import PatientHistory, Vitals
from backend.obs import set_attributes, setup_tracing, span
from scripts.faithfulness import audit_disposition
from scripts.metrics import render_report, summarize

CASES_PATH = Path(__file__).resolve().parents[1] / "benchmark" / "cases.jsonl"
RESULTS_DIR = Path(__file__).resolve().parents[1] / "benchmark" / "results"


def load_cases(limit: int | None = None) -> list[dict]:
    lines = CASES_PATH.read_text(encoding="utf-8").splitlines()
    cases = [json.loads(line) for line in lines if line.strip()]
    return cases[:limit] if limit else cases


def run_case(app, case: dict, retries: int) -> dict:
    """Run one benchmark case through the compiled graph; returns a flat record.

    Each case is its own root trace, tagged with the case id, its expected acuity
    and whether the run under-triaged. With an exporter configured, filtering on
    `benchmark.under_triage = true` pulls up the full span tree — every LLM turn,
    tool call and safety gate — for exactly the cases that failed the gate.
    """
    vitals = Vitals(**case["vitals"])
    history = PatientHistory(**case["history"])
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with span(
                "benchmark.case",
                **{
                    "benchmark.case_id": case["id"],
                    "benchmark.archetype": case["archetype"],
                    "benchmark.expected_acuity": case["expected_acuity"],
                    "benchmark.attempt": attempt + 1,
                },
            ) as sp:
                started = time.monotonic()
                final = app.invoke(initial_state(case["complaint"], vitals, history))
                elapsed = time.monotonic() - started
                disp = final["disposition"]
                set_attributes(
                    sp,
                    **{
                        "benchmark.predicted_acuity": disp.acuity,
                        "benchmark.exact": disp.acuity == case["expected_acuity"],
                        # Higher acuity number = less urgent, so predicting a
                        # larger number than expected is the dangerous direction.
                        "benchmark.under_triage": disp.acuity > case["expected_acuity"],
                    },
                )
            audit = audit_disposition(case["complaint"], vitals, disp)
            return {
                "id": case["id"],
                "archetype": case["archetype"],
                "expected": case["expected_acuity"],
                "predicted": disp.acuity,
                "confidence": disp.confidence.value,
                "strata": case["strata"],
                "red_flag_count": len(disp.red_flags),
                "override_applied": bool(
                    disp.escalation_note and "override" in disp.escalation_note.lower()
                ),
                "scores": disp.scores.model_dump(),
                "citation_count": len(disp.citations),
                "rationale": disp.rationale,
                "escalation_note": disp.escalation_note,
                "faithfulness_checks": audit.checks_run,
                "faithfulness_violations": audit.violations,
                "seconds": round(elapsed, 1),
                "attempts": attempt + 1,
            }
        except Exception as exc:  # endpoint hiccups: retry, then record the failure
            last_error = exc
            time.sleep(2.0 * (attempt + 1))
    return {
        "id": case["id"],
        "archetype": case["archetype"],
        "expected": case["expected_acuity"],
        "predicted": None,
        "error": str(last_error),
        "strata": case["strata"],
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N cases")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent agent runs")
    parser.add_argument("--retries", type=int, default=1, help="Retries per case on error")
    parser.add_argument("--out", type=str, default=None, help="Output directory for the run")
    parser.add_argument(
        "--gate", action="store_true", help="Exit non-zero on any under-triage or run failure"
    )
    parser.add_argument(
        "--max-over-triage",
        type=float,
        default=None,
        help="With --gate: also fail when the over-triage rate exceeds this fraction",
    )
    parser.add_argument(
        "--max-boundary-under-triage",
        type=float,
        default=None,
        help="With --gate: tolerate 4 -> 5 boundary misses up to this fraction of "
        "cases (a resource distinction between two waiting streams, not a risk-of-"
        "waiting error). Expected 1-3 under-triage always fails. Omit for strict "
        "zero on everything.",
    )
    args = parser.parse_args()

    setup_tracing()  # no-op unless OTEL_TRACES_ENABLED=1

    cases = load_cases(args.limit)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out_dir = Path(args.out) if args.out else RESULTS_DIR / f"run-{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    model = get_settings().llm_model
    print(f"Running {len(cases)} cases against model '{model}' with {args.workers} workers")

    app = build_graph()
    records: list[dict] = []
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_case, app, case, args.retries): case for case in cases}
        for future in as_completed(futures):
            record = future.result()
            records.append(record)
            done += 1
            status = record.get("predicted", "ERR")
            mark = ""
            if record.get("predicted") is not None and record["predicted"] > record["expected"]:
                mark = "  <-- UNDER-TRIAGE"
            print(
                f"  [{done}/{len(cases)}] {record['id']:32s} "
                f"expected {record['expected']} -> {status}{mark}"
            )

    records.sort(key=lambda r: r["id"])
    failures = [r for r in records if r.get("predicted") is None]
    scored = [r for r in records if r.get("predicted") is not None]

    with (out_dir / "results.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    unfaithful = [r for r in scored if r.get("faithfulness_violations")]
    total_checks = sum(r.get("faithfulness_checks", 0) for r in scored)
    report = render_report(
        scored, title=f"ClinTriage benchmark: {len(scored)} cases, model {model}"
    )
    report += (
        "\n## Faithfulness audit\n\n"
        f"Checks run: {total_checks} across {len(scored)} dispositions. "
        f"Dispositions with violations: **{len(unfaithful)}**.\n"
    )
    for r in unfaithful:
        for v in r["faithfulness_violations"]:
            report += f"- `{r['id']}`: {v}\n"
    if failures:
        report += f"\n## Run failures\n\n{len(failures)} case(s) failed to run:\n"
        for r in failures:
            report += f"- `{r['id']}`: {r.get('error', 'unknown error')}\n"
    (out_dir / "report.md").write_text(report, encoding="utf-8", newline="\n")

    s = summarize(scored)
    print(f"\nWrote {out_dir / 'results.jsonl'} and report.md")
    print(
        f"Under-triage: {s.get('under_triage_count', 0)}/{s.get('n', 0)}   "
        f"High-acuity sensitivity: {s.get('high_acuity_sensitivity')}   "
        f"Over-triage rate: {s.get('over_triage_rate'):.3f}   "
        f"Unfaithful dispositions: {len(unfaithful)}"
    )

    if args.gate:
        if failures:
            print(f"GATE FAIL: {len(failures)} case(s) did not produce a disposition.")
            return 1
        if s.get("significant_under_triage_count", 0) > 0:
            print(
                "GATE FAIL: clinically significant under-triage (expected 1-3) "
                "detected. This must stay at zero."
            )
            return 1
        boundary_rate = s.get("boundary_under_triage_rate", 0.0)
        boundary_budget = args.max_boundary_under_triage
        if boundary_budget is None and s.get("boundary_under_triage_count", 0) > 0:
            print("GATE FAIL: under-triage detected and no boundary budget was set.")
            return 1
        if boundary_budget is not None and boundary_rate > boundary_budget:
            print(
                f"GATE FAIL: boundary (4 -> 5) under-triage rate {boundary_rate:.3f} "
                f"exceeds the budget {boundary_budget:.3f}."
            )
            return 1
        if args.max_over_triage is not None and s["over_triage_rate"] > args.max_over_triage:
            print(
                f"GATE FAIL: over-triage rate {s['over_triage_rate']:.3f} exceeds the "
                f"budget {args.max_over_triage:.3f}."
            )
            return 1
        print(
            "GATE PASS: zero clinically significant under-triage"
            + (
                f", over-triage within budget {args.max_over_triage:.2f}."
                if args.max_over_triage is not None
                else "."
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
