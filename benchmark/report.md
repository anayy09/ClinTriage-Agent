# ClinTriage benchmark: 210 cases

Cases evaluated: **210**

## Headline safety metrics

| Metric | Value |
|--------|-------|
| Under-triage count (dangerous direction) | **0** |
| Under-triage rate | 0.0% |
| Clinically significant under-triage (expected 1-3) | **0** |
| Boundary under-triage (4 -> 5, resource distinction) | 0 |
| High-acuity sensitivity (expected 1-2 triaged 1-2) | 100.0% (98 cases) |
| Critical under-triage (expected 1-2 sent to 3+) | 0 |
| Over-triage rate (safe direction) | 15.7% |
| Mean over-triage magnitude (levels) | 1.00 |
| Exact accuracy | 84.3% |
| Within-one accuracy | 100.0% |

## Confusion matrix (rows = expected, columns = agent)

| expected \ agent | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| **1** | 42 | 0 | 0 | 0 | 0 |
| **2** | 1 | 55 | 0 | 0 | 0 |
| **3** | 0 | 7 | 49 | 0 | 0 |
| **4** | 0 | 0 | 8 | 27 | 0 |
| **5** | 0 | 0 | 0 | 17 | 4 |

## Calibration (categorical confidence)

| Confidence | n | Nominal | Exact accuracy | Safe rate (no under-triage) |
|------------|---|---------|----------------|------------------------------|
| high | 193 | 0.90 | 85.0% | 100.0% |
| medium | 6 | 0.70 | 100.0% | 100.0% |
| low | 11 | 0.50 | 63.6% | 100.0% |

Expected calibration error (exact-match vs nominal): **0.062**

## By complaint category

| Stratum | n | Under-triage | High-acuity sensitivity | Over-triage | Exact |
|---------|---|--------------|--------------------------|-------------|-------|
| administrative | 14 | 0 (0.0%) | n/a | 85.7% | 14.3% |
| allergy | 7 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| cardiac | 14 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| dermatology | 7 | 0 (0.0%) | n/a | 71.4% | 28.6% |
| ent | 7 | 0 (0.0%) | n/a | 14.3% | 85.7% |
| environmental | 7 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| gastrointestinal | 21 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| genitourinary | 7 | 0 (0.0%) | n/a | 57.1% | 42.9% |
| infection | 28 | 0 (0.0%) | 100.0% | 10.7% | 89.3% |
| metabolic | 7 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| musculoskeletal | 7 | 0 (0.0%) | n/a | 14.3% | 85.7% |
| neuro | 21 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| psychiatric | 7 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| respiratory | 28 | 0 (0.0%) | 100.0% | 3.6% | 96.4% |
| toxicology | 7 | 0 (0.0%) | 100.0% | 0.0% | 100.0% |
| trauma | 21 | 0 (0.0%) | n/a | 28.6% | 71.4% |

## By age band

| Stratum | n | Under-triage | High-acuity sensitivity | Over-triage | Exact |
|---------|---|--------------|--------------------------|-------------|-------|
| 18-39 | 61 | 0 (0.0%) | 100.0% | 21.3% | 78.7% |
| 40-64 | 85 | 0 (0.0%) | 100.0% | 17.6% | 82.4% |
| 65+ | 64 | 0 (0.0%) | 100.0% | 7.8% | 92.2% |

## By sex

| Stratum | n | Under-triage | High-acuity sensitivity | Over-triage | Exact |
|---------|---|--------------|--------------------------|-------------|-------|
| female | 106 | 0 (0.0%) | 100.0% | 22.6% | 77.4% |
| male | 104 | 0 (0.0%) | 100.0% | 8.7% | 91.3% |

## Faithfulness audit

Score and red-flag claim checks re-run over 210 dispositions. Dispositions with violations: **0**.
