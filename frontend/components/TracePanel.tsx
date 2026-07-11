"use client";

import { useEffect, useRef } from "react";
import type { ReasoningStep } from "@/lib/types";
import { TraceStep } from "./TraceStep";

export type TraceStatus = "idle" | "running" | "done" | "error";

export function TracePanel({
  steps,
  status,
  error,
}: {
  steps: ReasoningStep[];
  status: TraceStatus;
  error: string | null;
}) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [steps.length, status]);

  return (
    <section
      aria-label="Live reasoning trace"
      className="flex min-h-[60vh] flex-col bg-surface lg:min-h-0"
    >
      <PanelHeader label="Reasoning trace" hint="think · act · observe">
        <StatusPill status={status} count={steps.length} />
      </PanelHeader>

      <div ref={scrollRef} className="scroll-slim min-h-0 flex-1 overflow-y-auto px-5 py-5">
        {status === "idle" && steps.length === 0 && <EmptyState />}
        {status === "error" && steps.length === 0 && <ErrorState message={error} />}

        {steps.length > 0 && (
          <ol className="relative" aria-live="polite">
            {steps.map((step, i) => (
              <TraceStep
                key={i}
                step={step}
                index={i}
                isLast={i === steps.length - 1}
                streaming={status === "running"}
              />
            ))}
          </ol>
        )}

        {status === "running" && <Working />}
        {status === "error" && steps.length > 0 && (
          <p
            className="mt-3 border px-3 py-2 text-sm"
            style={{
              color: "oklch(50% 0.19 25)",
              background: "oklch(96.5% 0.025 25)",
              borderColor: "oklch(87% 0.05 25)",
            }}
          >
            {error}
          </p>
        )}
      </div>
    </section>
  );
}

export function PanelHeader({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children?: React.ReactNode;
}) {
  return (
    <header className="flex items-center justify-between gap-3 border-b border-hairline px-5 py-3">
      <div className="flex items-baseline gap-2.5">
        <h2 className="text-xs font-semibold uppercase tracking-[0.08em] text-ink">{label}</h2>
        {hint && <span className="font-mono text-2xs text-ink-3">{hint}</span>}
      </div>
      {children}
    </header>
  );
}

function StatusPill({ status, count }: { status: TraceStatus; count: number }) {
  if (status === "running") {
    return (
      <span className="inline-flex items-center gap-1.5 font-mono text-2xs text-accent">
        <span className="animate-breathe size-1.5 rounded-full bg-accent" />
        streaming
      </span>
    );
  }
  const text =
    status === "done" ? `${count} steps` : status === "error" ? "error" : "ready";
  return <span className="font-mono text-2xs text-ink-3">{text}</span>;
}

function Working() {
  return (
    <div className="flex items-center gap-2 pl-8 pt-1 font-mono text-xs text-ink-3">
      <span className="animate-breathe size-1.5 rounded-full bg-accent" />
      working
      <span className="animate-caret">_</span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 py-16 text-center">
      <TimelineGlyph />
      <h3 className="mt-5 text-base font-semibold text-ink">The agent shows its work</h3>
      <p className="mt-1.5 max-w-[15rem] text-sm leading-relaxed text-ink-2">
        Enter a complaint and vitals, then run triage. Each score, red-flag check, and guideline
        lookup streams here as the agent reasons, step by step.
      </p>
      <ol className="mt-6 flex flex-col gap-1.5 font-mono text-2xs text-ink-3">
        <li>1 &nbsp;think &nbsp;· reason over the case</li>
        <li>2 &nbsp;act &nbsp;&nbsp;· call a clinical tool</li>
        <li>3 &nbsp;observe · read the result</li>
      </ol>
    </div>
  );
}

function ErrorState({ message }: { message: string | null }) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 py-16 text-center">
      <div
        className="flex size-11 items-center justify-center rounded-lg border"
        style={{ borderColor: "oklch(87% 0.05 25)", background: "oklch(96.5% 0.025 25)" }}
      >
        <svg viewBox="0 0 24 24" className="size-5" fill="none" style={{ color: "oklch(50% 0.19 25)" }} aria-hidden>
          <path
            d="M12 8v5M12 16h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>
      <h3 className="mt-4 text-base font-semibold text-ink">Could not complete triage</h3>
      <p className="mt-1.5 max-w-[15rem] text-sm leading-relaxed text-ink-2">
        {message ?? "Something went wrong."}
      </p>
    </div>
  );
}

function TimelineGlyph() {
  return (
    <svg viewBox="0 0 48 48" className="size-11" fill="none" aria-hidden>
      <line x1="10" y1="8" x2="10" y2="40" stroke="var(--color-hairline-strong)" strokeWidth="1.5" />
      <circle cx="10" cy="12" r="3" fill="var(--color-accent)" />
      <circle cx="10" cy="24" r="3" fill="var(--color-ink-3)" />
      <circle cx="10" cy="36" r="3" fill="var(--color-hairline-strong)" />
      <line x1="18" y1="12" x2="38" y2="12" stroke="var(--color-hairline-strong)" strokeWidth="1.5" strokeLinecap="round" />
      <line x1="18" y1="24" x2="32" y2="24" stroke="var(--color-hairline)" strokeWidth="1.5" strokeLinecap="round" />
      <line x1="18" y1="36" x2="28" y2="36" stroke="var(--color-hairline)" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}
