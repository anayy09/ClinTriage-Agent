"""Agent service layer for the API.

Holds one compiled graph for the process (compiling per request would rebuild
the tool bindings every time) and adapts it into a synchronous call and an
event stream the SSE endpoint can consume.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any

from opentelemetry import context as otel_context

from backend.agent.graph import (
    annotate_disposition,
    build_graph,
    initial_state,
    triage_root_span,
)
from backend.models.clinical import PatientHistory, Vitals
from backend.models.disposition import Disposition


@lru_cache
def get_graph():
    """Process-wide compiled triage graph."""
    return build_graph()


def run_triage_sync(
    complaint: str,
    vitals: Vitals,
    history: PatientHistory,
    previous_vitals: Vitals | None = None,
) -> Disposition:
    with triage_root_span(complaint, history, source="api") as sp:
        final = get_graph().invoke(initial_state(complaint, vitals, history, previous_vitals))
        disposition = final["disposition"]
        assert disposition is not None
        annotate_disposition(sp, disposition)
        return disposition


_DONE = object()


async def stream_triage(
    complaint: str,
    vitals: Vitals,
    history: PatientHistory,
    previous_vitals: Vitals | None = None,
) -> AsyncIterator[dict[str, str]]:
    """Yield SSE events (step, disposition, error) as the graph runs.

    The graph is synchronous and its tool/LLM calls block, so it runs in a worker
    thread and pushes state updates onto an asyncio queue that this async
    generator drains. Each reasoning step becomes a 'step' event; the final
    disposition becomes a 'disposition' event.
    """
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[Any] = asyncio.Queue()

    with triage_root_span(complaint, history, source="api-stream") as sp:
        # OpenTelemetry context is thread-local, so the worker below would
        # otherwise start its own orphaned trace. Capture the context here, in
        # the request's thread, and re-attach it inside the worker so every
        # agent span lands under this run.
        parent_context = otel_context.get_current()

        def worker() -> None:
            token = otel_context.attach(parent_context)
            try:
                state = initial_state(complaint, vitals, history, previous_vitals)
                for chunk in get_graph().stream(state, stream_mode="updates"):
                    loop.call_soon_threadsafe(queue.put_nowait, chunk)
            except Exception as exc:  # surfaced to the client as a structured error event
                loop.call_soon_threadsafe(queue.put_nowait, {"__error__": str(exc)})
            finally:
                otel_context.detach(token)
                loop.call_soon_threadsafe(queue.put_nowait, _DONE)

        threading.Thread(target=worker, daemon=True).start()

        while True:
            item = await queue.get()
            if item is _DONE:
                break
            if "__error__" in item:
                sp.set_attribute("triage.stream_error", True)
                yield {"event": "error", "data": item["__error__"]}
                continue
            for _node, update in item.items():
                for step in update.get("reasoning_trace", []) or []:
                    yield {"event": "step", "data": step.model_dump_json()}
                disposition = update.get("disposition")
                if disposition is not None:
                    annotate_disposition(sp, disposition)
                    yield {"event": "disposition", "data": disposition.model_dump_json()}
