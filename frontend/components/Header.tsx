export function Header() {
  return (
    <header className="border-b border-hairline">
      <div className="mx-auto flex w-full max-w-[1560px] items-center justify-between gap-4 px-4 py-3">
        <div className="flex items-center gap-3">
          <Mark />
          <div className="leading-none">
            <div className="flex items-baseline gap-1.5">
              <span className="text-base font-semibold tracking-tight text-ink">ClinTriage</span>
              <span className="font-mono text-2xs text-ink-3">v1</span>
            </div>
            <p className="mt-1 text-2xs text-ink-3">Intake triage decision support</p>
          </div>
        </div>

        <span className="hidden items-center gap-2 border border-hairline px-2.5 py-1 text-2xs text-ink-2 sm:inline-flex">
          <span aria-hidden className="size-1.5 rounded-full bg-accent" />
          Research artifact, not a certified medical device
        </span>
      </div>
    </header>
  );
}

// A small instrument mark: a waveform inside a square. Ink, not a colored logo.
function Mark() {
  return (
    <div className="flex size-8 items-center justify-center rounded-md border border-ink/15 bg-ink">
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
