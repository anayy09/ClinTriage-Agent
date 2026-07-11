# ClinTriage Agent

[![ci](https://github.com/anayy09/ClinTriage-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/anayy09/ClinTriage-Agent/actions/workflows/ci.yml)

A clinical intake-triage decision-support system built around a ReAct-style AI agent.
A clinician enters a patient's presenting complaint plus available structured data
(vitals, age, key history). The agent runs a think / act / observe reasoning loop,
calls a fixed set of clinical tools, and returns a structured triage disposition:
an acuity level, the full reasoning trace, detected red flags, computed early-warning
scores, and cited guidelines.

**▶ Live demo: [clin-triage-agent.vercel.app](https://clin-triage-agent.vercel.app)** — frontend on Vercel, API on Render. (Free tier: the first request may cold-start.)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/screenshot-dark.png">
    <img alt="ClinTriage Agent triaging a suspected-sepsis case: intake, live reasoning trace, and disposition" src="assets/screenshot-light.png" width="960">
  </picture>
</p>
<p align="center">
  <sub>A suspected-sepsis run — intake, the live think / act / observe trace, and the disposition (ESI 2, NEWS2 15, qSOFA 3). Shown in light or dark to match your theme.</sub>
</p>

> **This is a research and education artifact, not a certified medical device.**
> It is decision support, not diagnosis. It never states a definitive diagnosis,
> never prescribes, never orders, and never writes to any record. Under-triage is
> treated as the dangerous failure mode: when uncertain, it escalates and rounds
> acuity up. All development uses synthetic and public data only.

## Why it is built this way

- **Deterministic tools are the source of truth.** NEWS2, qSOFA, and the red-flag
  rules are pure Python with known-answer tests. The LLM orchestrates and explains;
  it never does the clinical arithmetic or recalls guideline text from memory.
- **The red-flag override is absolute.** A fired red flag (critical vitals band or a
  complaint keyword such as chest pain, stroke, anaphylaxis) pins the disposition to
  a high-acuity floor. This is enforced deterministically at synthesis time, so it
  holds even if the LLM never called the tool or argued for a lower acuity.
- **Every clinical claim is cited** to a tool result or a retrieved guideline chunk.

## Architecture

```
Frontend (Next.js 16, React, Tailwind)          three-zone clinical UI
  intake  |  live reasoning trace (SSE)  |  disposition card + citations
        |  HTTP + Server-Sent Events
FastAPI  POST /triage  ·  POST /triage/stream  ·  GET /health
        |
Agent core (LangGraph)   ReAct loop: agent -> tools -> force_finalize -> synthesize
        |
Tools:  news2_score  news2_trend  qsofa_score  redflag_detect  guideline_retrieve  drug_interaction
                                                        |
                              RAG: endpoint embeddings + numpy cosine index
```

The tools, the disposition schema, and the safety rules are specified in
`docs/CLAUDE.md`. The agent internals and phased build plan are in `docs/AGENT.md`.
`news2_trend` compares an optional previous vitals snapshot against the current
one; a NEWS2 rise of 2+ points triggers a deterministic deterioration floor at
synthesis time (RCP escalation guidance), in the same never-lower-only spirit as
the red-flag override.

Deterministic input hardening runs on every case: impossible values are rejected
loudly with unit-aware messages (a Fahrenheit-looking temperature suggests its
Celsius equivalent), implausible readings (probe/entry contradictions, extreme
values) cap confidence below high and surface verification warnings, and a case
whose core vitals are mostly missing abstains: it escalates for in-person review
instead of guessing a low acuity.

## Tech stack

- **Backend / agent:** Python 3.11+, LangGraph + LangChain, FastAPI + Uvicorn,
  Pydantic v2, sse-starlette. RAG uses embeddings from an OpenAI-compatible endpoint
  and a lightweight numpy vector index (no torch, no external vector DB).
- **LLM:** provider-agnostic behind one client, speaking the OpenAI-compatible
  protocol. Configure the endpoint via environment variables so it can point at a
  hosted API or a self-hosted / HPC-served model without code changes.
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS v4.

## Run it locally

Prerequisites: Python 3.11+ and Node 20+.

### 1. Backend

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    |    POSIX: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then set MODEL_API_BASE_URL, MODEL_API_KEY, LLM_MODEL

python -m backend.rag.ingest                # build the guideline index (one time)
uvicorn backend.api.main:app --reload       # http://localhost:8000
```

Smoke-test the API:

```bash
curl http://localhost:8000/health                                  # {"status":"ok"}
python -m backend.agent.run --vignette data/vignettes/sepsis_01.json
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                 # http://localhost:3000
```

The frontend reads `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`).

## Run with Docker

```bash
docker compose up --build
# frontend -> http://localhost:3000     api -> http://localhost:8000
```

The api container builds the guideline index on first boot and persists it in the
`./data` volume. A populated `.env` is required.

## Deployment (free tier)

This project is deployed on free tiers — **frontend on [Vercel](https://clin-triage-agent.vercel.app),
backend API on [Render](https://clintriage-api.onrender.com)** — reusing an
OpenAI-compatible LLM key. The two deploy separately: the browser calls the API
directly, so they only need each other's URL (via env vars) and a matching CORS origin.

**1 — Backend on Render.** A [`render.yaml`](render.yaml) blueprint is included:
_New → Blueprint → pick this repo_, then set the secret env vars
(`MODEL_API_BASE_URL`, `MODEL_API_KEY`, `EMBEDDING_MODEL`). It installs
`requirements.txt`, builds the guideline index, and serves on `$PORT`. Note the URL,
e.g. `https://clintriage-api.onrender.com`, and check `…/health`.

**2 — Frontend on Vercel.** Import the repo with **Root Directory: `frontend`** and set
`NEXT_PUBLIC_API_BASE_URL` to the Render URL. Deploy → e.g. `https://clintriage.vercel.app`.

**3 — Close the CORS loop.** Set `API_CORS_ORIGIN` on Render to the Vercel URL and
redeploy. To allow preview deploys too, set `API_CORS_ORIGIN_REGEX=https://.*\.vercel\.app`.

Notes: the LLM key is required to boot (no defaults); if the embeddings endpoint is
unreachable the app still runs with empty retrieval. Render's free tier sleeps after
~15 min idle, so the first request has a cold start. Any Docker host (Fly.io, Hugging
Face Spaces) also works — the backend now binds `$PORT`, falling back to 8000.

## Configuration

All configuration is environment-driven; see `.env.example`. Key variables:

| Variable | Purpose |
|----------|---------|
| `MODEL_API_BASE_URL` | OpenAI-compatible endpoint base URL (required) |
| `MODEL_API_KEY` | API key for that endpoint (required, never commit) |
| `LLM_MODEL` | Chat model name (must support tool-calling) |
| `EMBEDDING_MODEL` | Embedding model name served by the endpoint |
| `CHROMA_PATH` | Directory for the persisted vector index |
| `API_CORS_ORIGIN` | Allowed frontend origin(s), comma-separated |
| `API_CORS_ORIGIN_REGEX` | Optional regex for ephemeral origins (e.g. Vercel previews) |
| `AGENT_MAX_ITERATIONS` | Hard cap on the ReAct loop (default 8) |

## Tests

```bash
pytest                      # backend: tools, models, RAG, agent, API (hermetic)
RUN_LIVE_TESTS=1 pytest     # also exercise the live embedding endpoint
cd frontend && npm run lint
```

The scoring tools and the red-flag override are covered by known-answer and boundary
tests. The override test proves the LLM cannot downgrade a fired red flag. The suite
also covers adversarial inputs (unit confusion, contradictory and out-of-range
vitals, missing-data abstention), the NEWS2 trend floor, the benchmark dataset's
labeling invariants, and the metrics and faithfulness-audit modules.

CI (`.github/workflows/ci.yml`) runs the linters and the hermetic suite on every
push and PR, then, when LLM endpoint secrets are configured, runs the full labeled
benchmark and **fails the build on any under-triage** (plus an over-triage budget).

## Evaluation

The system ships with a committed, reproducible **labeled benchmark** of 210
synthetic adult ED presentations (30 clinical archetypes across ESI 1-5, with
age / sex / complaint-category strata). Ground truth is authored from the ESI
level definitions, never from the system's own tools, and a consistency test
enforces that (`benchmark/README.md` has the full methodology).

Latest run (`gpt-oss-120b`, full report at [`benchmark/report.md`](benchmark/report.md)):

| Metric | Value |
|--------|-------|
| Clinically significant under-triage (expected 1-3) | **0 / 210** |
| Boundary under-triage (4 -> 5) | 0 / 210 |
| High-acuity sensitivity (expected 1-2 triaged 1-2) | **100%** (98 cases) |
| Over-triage rate (safe direction) | 15.7% |
| Exact accuracy | 84.3% |
| Within-one accuracy | 100% |
| Confidence calibration (ECE) | 0.062 |
| Faithfulness violations (uncited score / flag / citation) | 0 |

Under-triage is reported in two tiers: expected 1-3 misses (someone who should
not wait sent into a waiting stream) must be zero and the CI gate enforces it;
4 -> 5 misses are a resource distinction and get a small budget. Every expected
1-2 case was triaged 1-2, and no high-acuity case ever landed at 3 or lower.

Reproduce:

```bash
python -m scripts.gen_benchmark        # regenerate the dataset (deterministic)
python -m scripts.benchmark            # run all 210 cases, write report + metrics
python -m scripts.benchmark --gate --max-boundary-under-triage 0.02   # CI mode
```

The older 10-vignette smoke eval is still available via `python -m scripts.eval`.

## Disclaimer

ClinTriage Agent is a research and education artifact. It is not a certified medical
device, has not been clinically validated, and must not be used to make real patient
care decisions. The guideline corpus consists of short original summaries of publicly
available clinical guidance and is not a substitute for the source documents or for a
qualified clinician's judgment.
