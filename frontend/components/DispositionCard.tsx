import type { Disposition } from "@/lib/types";
import { CONFIDENCE_DOT } from "@/lib/acuity";
import { PanelHeader } from "./TracePanel";

export interface ChunkInfo {
  source: string;
  text: string;
}

export function DispositionCard({
  disposition,
  chunkText,
}: {
  disposition: Disposition | null;
  chunkText: Record<string, ChunkInfo>;
}) {
  return (
    <section
      aria-label="Triage disposition"
      className="glass-panel flex min-h-[440px] flex-col overflow-hidden rounded-[1.75rem] lg:min-h-0"
    >
      <PanelHeader label="Disposition" hint="recommended outcome" />
      <div className="scroll-slim min-h-0 flex-1 overflow-y-auto">
        {disposition ? (
          <Body disposition={disposition} chunkText={chunkText} />
        ) : (
          <EmptyState />
        )}
      </div>
    </section>
  );
}

function Body({
  disposition,
  chunkText,
}: {
  disposition: Disposition;
  chunkText: Record<string, ChunkInfo>;
}) {
  const dot = CONFIDENCE_DOT[disposition.confidence] ?? CONFIDENCE_DOT.medium;

  return (
    <div>
      {/* Acuity headline: the one place color carries full weight. Colors come
          from [data-acuity] custom properties so they adapt to light / dark. */}
      <div
        className="flex items-stretch gap-4 px-6 py-6"
        data-acuity={disposition.acuity}
        style={{ background: "var(--ac-tint)" }}
      >
        <div
          className="flex w-[4.5rem] shrink-0 flex-col items-center justify-center rounded-2xl py-2.5 shadow-[0_10px_24px_-12px_rgba(0,0,0,0.35)]"
          style={{ background: "var(--ac-solid)" }}
        >
          <span
            className="font-mono text-2xs uppercase tracking-widest"
            style={{ color: "var(--ac-on)", opacity: 0.85 }}
          >
            ESI
          </span>
          <span
            className="font-mono text-[2.6rem] font-bold leading-none tabular-nums"
            style={{ color: "var(--ac-on)" }}
          >
            {disposition.acuity}
          </span>
        </div>
        <div className="flex min-w-0 flex-col justify-center">
          <p
            className="text-lg font-semibold leading-snug tracking-tight"
            style={{ color: "var(--ac-text)" }}
          >
            {disposition.disposition_label}
          </p>
          <div className="mt-2 flex items-center gap-1.5">
            <span aria-hidden className="size-1.5 rounded-full" style={{ background: dot }} />
            <span className="text-xs capitalize text-ink-2">
              {disposition.confidence} confidence
            </span>
          </div>
        </div>
      </div>

      {/* Scores: instrument figures, seam-separated, not heavy tiles */}
      <div className="grid grid-cols-2 divide-x divide-glass-border border-y border-glass-border bg-glass-strong">
        <Score label="NEWS2" value={disposition.scores.news2} />
        <Score label="qSOFA" value={disposition.scores.qsofa} />
      </div>

      <div className="flex flex-col gap-6 px-6 py-6">
        <Field label={`Red flags (${disposition.red_flags.length})`}>
          {disposition.red_flags.length > 0 ? (
            <ul className="flex flex-col gap-2">
              {disposition.red_flags.map((flag, i) => (
                <li key={i} className="flex items-start gap-2.5 text-sm text-ink">
                  <span
                    aria-hidden
                    className="mt-[7px] size-1.5 shrink-0 rounded-full"
                    style={{ background: "oklch(50% 0.19 25)" }}
                  />
                  {flag}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-ink-3">None detected</p>
          )}
        </Field>

        <Field label="Rationale">
          <p className="max-w-[60ch] text-sm leading-relaxed text-ink-2">{disposition.rationale}</p>
        </Field>

        {disposition.escalation_note && (
          <div className="callout-warn rounded-2xl px-4 py-3.5">
            <p className="callout-label mb-1 font-mono text-2xs uppercase tracking-wider">
              Escalation
            </p>
            <p className="callout-body text-sm leading-relaxed">{disposition.escalation_note}</p>
          </div>
        )}

        <Field label={`Citations (${disposition.citations.length})`}>
          {disposition.citations.length > 0 ? (
            <div className="-mx-1 flex flex-col border-t border-hairline">
              {disposition.citations.map((c, i) => (
                <details key={i} className="group border-b border-hairline [&_summary]:list-none">
                  <summary className="flex cursor-pointer items-start justify-between gap-2 px-1 py-2.5">
                    <span className="min-w-0">
                      <span className="text-sm text-ink">{c.source}</span>
                      <span className="mt-0.5 block font-mono text-2xs text-ink-3">
                        {c.chunk_id}
                      </span>
                    </span>
                    <svg
                      viewBox="0 0 24 24"
                      className="mt-1 size-3.5 shrink-0 text-ink-3 transition-transform group-open:rotate-180"
                      fill="none"
                      aria-hidden
                    >
                      <path
                        d="m6 9 6 6 6-6"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  </summary>
                  <p className="px-1 pb-3 text-xs leading-relaxed text-ink-2">
                    {chunkText[c.chunk_id]?.text ?? "Retrieved guideline passage."}
                  </p>
                </details>
              ))}
            </div>
          ) : (
            <p className="text-sm text-ink-3">No guideline citations for this disposition</p>
          )}
        </Field>
      </div>
    </div>
  );
}

function Score({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="px-6 py-4">
      <p className="font-mono text-2xs uppercase tracking-wider text-ink-3">{label}</p>
      <p className="mt-0.5 font-mono text-2xl font-semibold tabular-nums text-ink">
        {value ?? <span className="text-sm font-normal text-ink-3">not scored</span>}
      </p>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="mb-2 font-mono text-2xs uppercase tracking-wider text-ink-3">{label}</p>
      {children}
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 py-16 text-center">
      <div className="glass flex size-16 items-center justify-center rounded-2xl shadow-[var(--shadow-float)]">
        <svg viewBox="0 0 48 48" className="size-10" fill="none" aria-hidden>
          <rect x="10" y="6" width="28" height="36" rx="4" stroke="var(--color-hairline-strong)" strokeWidth="1.5" />
          <line x1="16" y1="16" x2="32" y2="16" stroke="var(--color-hairline)" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="16" y1="22" x2="28" y2="22" stroke="var(--color-hairline)" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="16" y1="28" x2="30" y2="28" stroke="var(--color-hairline)" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </div>
      <h3 className="mt-6 text-lg font-semibold tracking-tight text-ink">Awaiting disposition</h3>
      <p className="mt-2 max-w-[16rem] text-sm leading-relaxed text-ink-2">
        The acuity, scores, red flags, and cited guidelines appear here once the agent finishes
        reasoning.
      </p>
    </div>
  );
}
