import type { ReasoningStep } from "@/lib/types";
import { DataView } from "./DataView";

const META: Record<ReasoningStep["step_type"], { label: string; node: string }> = {
  think: { label: "think", node: "ring" },
  act: { label: "act", node: "accent" },
  observe: { label: "observe", node: "ink" },
};

export function TraceStep({
  step,
  index,
  isLast,
  streaming,
}: {
  step: ReasoningStep;
  index: number;
  isLast: boolean;
  streaming: boolean;
}) {
  const meta = META[step.step_type];
  const hasArgs = step.tool_args && Object.keys(step.tool_args).length > 0;
  const hasResult = step.tool_result != null;
  const isLiveTail = isLast && streaming;

  return (
    <li className="animate-step-in relative flex gap-3.5 pb-5 last:pb-0">
      {/* Rail */}
      <div className="relative flex w-4 shrink-0 flex-col items-center">
        <Node kind={meta.node} live={isLiveTail} />
        {!isLast && (
          <span aria-hidden className="mt-1 w-px flex-1 bg-hairline" style={{ minHeight: 8 }} />
        )}
      </div>

      {/* Body */}
      <div className="min-w-0 flex-1 pt-px">
        <div className="flex items-baseline gap-2">
          <span className="font-mono text-2xs tabular-nums text-ink-3">
            {String(index + 1).padStart(2, "0")}
          </span>
          <span className="text-2xs font-semibold uppercase tracking-[0.09em] text-ink-3">
            {meta.label}
          </span>
          {step.tool_name && (
            <code className="font-mono text-xs text-accent">{step.tool_name}()</code>
          )}
        </div>

        {step.step_type === "think" && step.content && (
          <p className="mt-1.5 max-w-[60ch] text-sm leading-relaxed text-ink-2">{step.content}</p>
        )}

        {(hasArgs || hasResult) && (
          <div className="mt-2.5 overflow-hidden rounded-xl border border-glass-border bg-glass-strong">
            {hasArgs && (
              <Inset label="args" divide={hasResult}>
                <DataView value={step.tool_args} />
              </Inset>
            )}
            {hasResult && (
              <Inset label="result">
                <DataView value={step.tool_result} />
              </Inset>
            )}
          </div>
        )}
      </div>
    </li>
  );
}

function Node({ kind, live }: { kind: string; live: boolean }) {
  if (live) {
    return <span className="animate-breathe mt-0.5 size-2.5 rounded-full bg-accent" />;
  }
  if (kind === "accent") {
    return <span className="mt-0.5 size-2.5 rounded-full bg-accent" />;
  }
  if (kind === "ink") {
    return <span className="mt-0.5 size-2.5 rounded-full bg-ink" />;
  }
  // think: hollow ring
  return (
    <span className="mt-0.5 size-2.5 rounded-full border-[1.5px] border-ink-3 bg-surface" />
  );
}

function Inset({
  label,
  divide,
  children,
}: {
  label: string;
  divide?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className={divide ? "border-b border-glass-border px-3.5 py-3" : "px-3.5 py-3"}>
      <p className="mb-1.5 font-mono text-2xs uppercase tracking-wider text-ink-3">{label}</p>
      {children}
    </div>
  );
}
