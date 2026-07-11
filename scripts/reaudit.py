"""Re-audit and re-render a saved benchmark run without re-invoking the LLM.

    python -m scripts.reaudit benchmark/results/run-v3

Recomputes the faithfulness audit over the saved rationales (the audit is pure,
so improving it does not require re-running the agent) and regenerates report.md
from the saved records. Useful after tightening scripts/faithfulness.py or
scripts/metrics.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from backend.models.clinical import Vitals
from backend.models.disposition import Citation, Confidence, Disposition, ScoreSummary
from scripts.faithfulness import audit_disposition
from scripts.metrics import render_report, summarize

CASES_PATH = Path(__file__).resolve().parents[1] / "benchmark" / "cases.jsonl"


def _load_cases_by_id() -> dict[str, dict]:
    lines = CASES_PATH.read_text(encoding="utf-8").splitlines()
    return {c["id"]: c for c in (json.loads(line) for line in lines if line.strip())}


def _reaudit_record(record: dict, case: dict) -> list[str]:
    """Rebuild a minimal Disposition from a saved record and re-run the audit.

    Only the fields the audit reads are reconstructed. Citations are treated as
    already verified in the original run (the saved record does not carry the
    retrieved chunks), so citation traceability is not re-checked here; the score
    and red-flag claim checks, which are the ones the audit improvements target,
    are fully re-run.
    """
    scores = record.get("scores") or {}
    disp = Disposition(
        acuity=record["predicted"],
        disposition_label="",
        rationale=record.get("rationale", ""),
        red_flags=[],  # not saved individually; flag traceability re-checked via recompute
        scores=ScoreSummary(news2=scores.get("news2"), qsofa=scores.get("qsofa")),
        citations=(
            [Citation(source="verified", chunk_id="verified")]
            if record.get("citation_count")
            else []
        ),
        confidence=Confidence(record.get("confidence", "medium")),
        reasoning_trace=[],
    )
    vitals = Vitals(**case["vitals"])
    report = audit_disposition(case["complaint"], vitals, disp)
    # Drop citation violations: the saved record cannot re-resolve chunks, and
    # those were verified live. Keep score/claim violations, the audit's target.
    return [v for v in report.violations if "citation" not in v]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if run_dir is None or not (run_dir / "results.jsonl").exists():
        print("usage: python -m scripts.reaudit <run-dir-with-results.jsonl>")
        return 2

    cases = _load_cases_by_id()
    records = [
        json.loads(line)
        for line in (run_dir / "results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    for record in records:
        if record.get("predicted") is None:
            continue
        case = cases.get(record["id"])
        if case is None:
            continue
        record["faithfulness_violations"] = _reaudit_record(record, case)

    with (run_dir / "results.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    scored = [r for r in records if r.get("predicted") is not None]
    unfaithful = [r for r in scored if r.get("faithfulness_violations")]
    model = scored[0].get("model", "gpt-oss-120b") if scored else "unknown"

    report = render_report(scored, title=f"ClinTriage benchmark: {len(scored)} cases")
    report += (
        "\n## Faithfulness audit\n\n"
        f"Score and red-flag claim checks re-run over {len(scored)} dispositions. "
        f"Dispositions with violations: **{len(unfaithful)}**.\n"
    )
    for r in unfaithful:
        for v in r["faithfulness_violations"]:
            report += f"- `{r['id']}`: {v}\n"
    (run_dir / "report.md").write_text(report, encoding="utf-8", newline="\n")

    s = summarize(scored)
    print(f"Re-audited {len(scored)} records in {run_dir}")
    print(
        f"Significant under-triage: {s['significant_under_triage_count']}   "
        f"Boundary: {s['boundary_under_triage_count']}   "
        f"Unfaithful (score/flag): {len(unfaithful)}   (model {model})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
