"""OpenTelemetry tracing: setup, and the span helpers the agent is instrumented with.

Why tracing exists here
-----------------------
The reasoning trace streamed to the UI answers "what did the agent tell the
clinician?". It does not answer "why did this case take 40 seconds?", "which
tool call failed?", or — the one that matters clinically — "which deterministic
gate moved the acuity, and by how much?". Those are operator questions, and they
need a span tree with timings, not a transcript. The ``agent.synthesize`` span
therefore records every safety gate that fired (red-flag override, deterioration
floor, low-confidence round-up, iteration cap, insufficient-data abstention)
alongside the reasoned and final acuity, so a trace explains a disposition on its
own.

Off by default, and free when off
---------------------------------
``setup_tracing()`` installs a real SDK provider only when ``OTEL_TRACES_ENABLED``
is set. Without it the OpenTelemetry API returns no-op tracers, every ``span()``
below becomes an empty context manager, and no exporter, thread or socket is
created. That keeps the free-tier deploy and the hermetic test suite exactly as
they were.

Clinical content is opt-in
--------------------------
Spans carry structure and numbers by default: acuity, scores, tool names, token
counts, which gate fired. They do **not** carry the presenting complaint, the
vitals values, the retrieved guideline text, or the model's prose, because a
trace backend is a third-party system with a different retention and access model
from the app itself. Set ``OTEL_CAPTURE_CONTENT=1`` to attach that text — safe
for this project's synthetic vignettes, and a deliberate decision anywhere else.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Span, SpanKind, StatusCode

from backend.config import get_settings

logger = logging.getLogger(__name__)

_INSTRUMENTATION_NAME = "clintriage.agent"
_INSTRUMENTATION_VERSION = "0.1.0"

_CONFIGURED = False

# Two attribute namespaces are used across the instrumentation: triage.* is this
# project's own, and gen_ai.* follows the OpenTelemetry GenAI semantic
# conventions, so a generic LLM dashboard can read the model, operation and token
# counts without knowing anything about triage.


def setup_tracing(force: bool = False) -> bool:
    """Install a tracer provider if tracing is enabled. Idempotent.

    Returns True when a real provider is now active, False when tracing stays a
    no-op. Safe to call from every entry point (API, CLI, benchmark); the second
    and later calls do nothing.
    """
    global _CONFIGURED
    if _CONFIGURED and not force:
        return isinstance(trace.get_tracer_provider(), _sdk_provider_type())

    settings = get_settings()
    if not settings.otel_traces_enabled:
        _CONFIGURED = True
        return False

    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": settings.otel_service_name,
                "service.version": _INSTRUMENTATION_VERSION,
            }
        )
    )

    exported = False
    if settings.otel_exporter_otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            provider.add_span_processor(
                BatchSpanProcessor(
                    OTLPSpanExporter(endpoint=f"{settings.otel_exporter_otlp_endpoint}/v1/traces")
                )
            )
            exported = True
        except Exception as exc:  # a bad endpoint must not stop the agent booting
            logger.warning("OTLP exporter unavailable, falling back to console: %s", exc)

    if settings.otel_traces_console or not exported:
        if not exported and not settings.otel_traces_console:
            logger.warning(
                "OTEL_TRACES_ENABLED is set but no OTLP endpoint is configured; "
                "printing spans to stdout. Set OTEL_EXPORTER_OTLP_ENDPOINT to export."
            )
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    _CONFIGURED = True
    return True


def _sdk_provider_type():
    try:
        from opentelemetry.sdk.trace import TracerProvider

        return TracerProvider
    except ImportError:  # pragma: no cover - sdk is a hard dependency
        return type(None)


def instrument_fastapi(app) -> None:  # noqa: ANN001 - FastAPI app, typed loosely
    """Attach HTTP server spans so /triage requests parent the agent spans.

    Best-effort: a version mismatch between the instrumentation package and
    Starlette must degrade to "no HTTP spans", never to a failed boot.
    """
    if not get_settings().otel_traces_enabled:
        return
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app, excluded_urls="health")
    except Exception as exc:
        logger.warning("FastAPI instrumentation unavailable: %s", exc)


def get_tracer():
    """Fetch the tracer lazily so a provider installed later is still honoured."""
    return trace.get_tracer(_INSTRUMENTATION_NAME, _INSTRUMENTATION_VERSION)


def capture_content() -> bool:
    """True when clinical text may be attached to spans (opt-in)."""
    return get_settings().otel_capture_content


def _clean(attributes: Mapping[str, Any]) -> dict[str, Any]:
    """Drop None values; OTel rejects them and they carry no information."""
    return {k: v for k, v in attributes.items() if v is not None}


@contextmanager
def span(
    name: str,
    kind: SpanKind = SpanKind.INTERNAL,
    **attributes: Any,
) -> Iterator[Span]:
    """Start a span, mark it ERROR if the body raises, and always end it.

    Yields the span so the body can attach attributes it only learns while
    running (``sp.set_attribute(...)``), which is the common case here: the
    interesting values — final acuity, token counts, which gate fired — are
    outputs, not inputs.
    """
    with get_tracer().start_as_current_span(name, kind=kind) as sp:
        for key, value in _clean(attributes).items():
            sp.set_attribute(key, value)
        try:
            yield sp
        except BaseException as exc:
            sp.set_status(StatusCode.ERROR, f"{type(exc).__name__}: {exc}")
            sp.record_exception(exc)
            raise


def set_attributes(sp: Span, **attributes: Any) -> None:
    """Attach several attributes at once, skipping the ones that are None."""
    for key, value in _clean(attributes).items():
        sp.set_attribute(key, value)


def record_token_usage(sp: Span, message: Any) -> None:
    """Copy token counts off a LangChain AIMessage using GenAI semconv names.

    Providers disagree about where usage lands, so read the normalised
    ``usage_metadata`` first and fall back to the raw ``response_metadata``.
    Missing usage is normal for some gateways and is not an error.
    """
    usage = getattr(message, "usage_metadata", None) or {}
    if not usage:
        raw = getattr(message, "response_metadata", None) or {}
        usage = raw.get("token_usage") or raw.get("usage") or {}
    if not isinstance(usage, Mapping):
        return
    set_attributes(
        sp,
        **{
            "gen_ai.usage.input_tokens": usage.get("input_tokens") or usage.get("prompt_tokens"),
            "gen_ai.usage.output_tokens": (
                usage.get("output_tokens") or usage.get("completion_tokens")
            ),
        },
    )
