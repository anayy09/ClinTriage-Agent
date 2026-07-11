"""Triage API routes: sync disposition and the SSE reasoning-trace stream."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from backend.api.service import run_triage_sync, stream_triage
from backend.models.clinical import PatientHistory, Vitals
from backend.models.disposition import Disposition

router = APIRouter()


class TriageRequest(BaseModel):
    """Intake payload: a presenting complaint plus optional structured data."""

    complaint: str = Field(min_length=1, description="Free-text presenting complaint")
    vitals: Vitals = Field(default_factory=Vitals)
    previous_vitals: Vitals | None = Field(
        default=None, description="Optional earlier vitals snapshot for trend analysis"
    )
    history: PatientHistory = Field(default_factory=PatientHistory)

    model_config = {"extra": "forbid"}


@router.post("/triage", response_model=Disposition)
def triage(req: TriageRequest) -> Disposition:
    """Run the agent synchronously and return the full disposition."""
    try:
        return run_triage_sync(req.complaint, req.vitals, req.history, req.previous_vitals)
    except Exception as exc:  # never leak a stack trace to the client
        raise HTTPException(
            status_code=502,
            detail="Triage failed while contacting the reasoning backend.",
        ) from exc


@router.post("/triage/stream")
async def triage_stream(req: TriageRequest) -> EventSourceResponse:
    """Stream reasoning steps over SSE, then a final disposition event.

    POST (not GET) so the intake payload rides in the body. Emits 'step' events
    as the loop runs, one 'disposition' event at the end, or an 'error' event.
    """
    return EventSourceResponse(
        stream_triage(req.complaint, req.vitals, req.history, req.previous_vitals)
    )
