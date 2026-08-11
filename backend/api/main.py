"""FastAPI application entry point.

Exposes /health, POST /triage (sync disposition), and POST /triage/stream (SSE
reasoning trace). All request/response bodies are typed; errors are structured.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.api.routes import router as triage_router
from backend.config import get_settings
from backend.obs import instrument_fastapi, setup_tracing

app = FastAPI(
    title="ClinTriage Agent API",
    version="0.1.0",
    description="Clinical intake-triage decision support. Research artifact, not a medical device.",
)

# Tracing before anything else so startup itself can be traced. A no-op unless
# OTEL_TRACES_ENABLED is set; /health is excluded so uptime pings do not
# dominate the trace volume.
setup_tracing()
instrument_fastapi(app)

# CORS for the Next.js frontend origin (Phase 6). Settings load here, which
# also surfaces any missing required env var at startup.
_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_origin_regex=_settings.api_cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Never return a raw stack trace to the client.
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


class HealthResponse(BaseModel):
    status: str


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


app.include_router(triage_router)
