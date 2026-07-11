# ClinTriage labeled benchmark

A committed, reproducible evaluation dataset for the triage agent: 210 synthetic
adult ED presentations with ground-truth ESI acuity (1 immediate .. 5
non-urgent) and stratum metadata for subgroup reporting. This is the Theme 1
("trustworthy evaluation") deliverable from `docs/FUTURE_DIRECTIONS.md`.

## Files

| Path | What it is |
|------|------------|
| `cases.jsonl` | The dataset. One case per line: complaint, vitals, history, `expected_acuity`, `label_rationale`, strata. Committed so every run evaluates the identical set. |
| `results/` | Benchmark run outputs (`results.jsonl` + `report.md` per run). Gitignored except for curated reference reports. |
| `../scripts/gen_benchmark.py` | The generator: 30 hand-authored clinical archetypes, seeded RNG, fully deterministic. |
| `../scripts/benchmark.py` | The runner: executes every case through the live agent, computes metrics, writes the report, and optionally gates (`--gate`) on zero under-triage plus an over-triage budget. |
| `../scripts/metrics.py` | Pure metrics: confusion matrix, under/over-triage rates, high-acuity sensitivity, per-stratum breakdowns, confidence calibration (reliability table + ECE). |
| `../scripts/faithfulness.py` | Pure audit: every score, citation, and red flag on a disposition must trace to a deterministic tool output. |

## Labeling methodology (and why it is not circular)

Ground truth comes from the clinical **archetype**, authored against the
standard ESI level definitions (1 = immediate life-saving intervention, 2 =
high-risk / should not wait, 3 = multiple resources, 4 = one resource, 5 = no
resources). Labels are **not** produced by running the system's own tools on
the vitals; each archetype records its `label_rationale`.

Vitals are jittered only inside bands chosen so every sample an archetype can
emit preserves its intended clinical picture. A consistency test
(`backend/tests/test_benchmark_data.py`) then verifies one-directional
invariants, for example: no case labeled 4-5 fires a red flag or scores NEWS2
above 2, and every case labeled 1 carries genuinely critical physiology. The
deterministic tools **verify** the labels; they never assign them.

One archetype is a deliberate judgment case with no guaranteed deterministic
floor: the euphemistic phrasings inside `suicidal_ideation_plan` ("intends to
end her life") that the keyword engine does not chase. It measures whether the
LLM catches what the rules cannot. `dka_suspect` was originally a second
judgment case, but a benchmark run showed the LLM handled it inconsistently
across runs, so the DKA pattern (diabetes term plus vomiting / abnormal
breathing / ketosis signs) became a deterministic compound red-flag rule: the
benchmark doing exactly its job of converting a soft judgment into tested code.

## Metrics reported

- **Under-triage count / rate** (agent less urgent than the label): the
  headline safety number, reported in two tiers. **Clinically significant**
  under-triage (expected 1-3 triaged less urgent) must be **zero**: it sends
  someone who should not wait into a waiting stream, and the CI gate fails on
  any occurrence. **Boundary** under-triage (4 -> 5) is a resource distinction
  between two waiting streams, not a risk-of-waiting error; it is reported and
  held to an explicit budget (2 percent in CI) rather than a hard zero.
- **High-acuity sensitivity**: fraction of expected 1-2 cases triaged 1-2.
- **Over-triage rate and mean magnitude**: the safe-but-costly direction, held
  to a budget (`--max-over-triage`), not a prohibition.
- **Exact / within-one accuracy** and the full 5x5 confusion matrix.
- **Calibration**: per confidence level (high/medium/low), observed exact
  accuracy and safe rate, plus an expected calibration error against the
  nominal anchors high=0.90, medium=0.70, low=0.50.
- **Per-stratum breakdowns** by complaint category, age band, and sex (the
  Theme 7 bias-analysis starting point).
- **Faithfulness audit**: dispositions whose rationale, scores, citations, or
  red flags do not trace to a tool output are itemized in the report.

## Running

```bash
python -m scripts.gen_benchmark          # regenerate cases.jsonl (deterministic)
python -m scripts.benchmark              # full run against the configured endpoint
python -m scripts.benchmark --limit 20   # smoke run
python -m scripts.benchmark --gate --max-over-triage 0.60   # CI mode
```

Requires the same `.env` as the API (`MODEL_API_BASE_URL`, `MODEL_API_KEY`)
and a built guideline index (`python -m backend.rag.ingest`).

## Scope and caveats

- Synthetic, adult-only, English-only; complaint phrasing is authored, not
  harvested from real triage notes. No PHI anywhere.
- Expected acuity is archetype-level: a clinician could reasonably disagree by
  one level on borderline 3/4 cases. Under-triage of expected 1-2 cases is the
  signal that matters most.
- The dataset leans toward presentations the current tool set can represent
  (vitals + complaint text). Pediatric and obstetric pathways are out of scope
  until Theme 2 lands their scoring tools.
