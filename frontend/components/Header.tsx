import { ThemeToggle } from "./ThemeToggle";

export function Header() {
  return (
    <header className="px-4 pb-1 pt-4 sm:px-6 sm:pt-6">
      <div className="animate-rise glass mx-auto flex w-full max-w-[1360px] items-center justify-between gap-4 rounded-2xl px-4 py-3 shadow-[var(--shadow-float)] sm:px-5">
        <div className="flex items-center gap-3">
          <Mark />
          <div className="leading-none">
            <div className="flex items-baseline gap-1.5">
              <span className="text-lg font-semibold tracking-tight text-ink">ClinTriage</span>
              <span className="font-mono text-2xs text-ink-3">v1</span>
            </div>
            <p className="mt-1 text-xs text-ink-3">Intake triage decision support</p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <span className="glass hidden items-center gap-2 rounded-full px-3 py-1.5 text-2xs font-medium text-ink-2 sm:inline-flex">
            <span aria-hidden className="size-1.5 rounded-full bg-accent" />
            Research artifact, not a certified medical device
          </span>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

// A small instrument mark: a waveform inside a rounded glass tile, accent-lit.
function Mark() {
  return (
    <div
      className="flex size-9 items-center justify-center rounded-xl shadow-[0_6px_16px_-6px_oklch(52%_0.17_275_/_0.6)]"
      style={{
        background: "linear-gradient(140deg, var(--color-accent), var(--color-accent-hover))",
      }}
    >
      <svg viewBox="0 0 24 24" className="size-5" fill="none" aria-hidden>
        <path
          d="M3 12h3l2-5 3 11 2.5-7 1.5 3H21"
          stroke="var(--color-on-accent)"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
}
