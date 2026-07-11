import { ThemeToggle } from "./ThemeToggle";

const REPO_URL = "https://github.com/anayy09/ClinTriage-Agent";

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
          <a
            href={REPO_URL}
            target="_blank"
            rel="noopener noreferrer"
            aria-label="View source on GitHub"
            title="View source on GitHub"
            className="lift glass flex size-9 items-center justify-center rounded-full text-ink-2 hover:text-accent"
          >
            <GitHubIcon />
          </a>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

function GitHubIcon() {
  return (
    <svg viewBox="0 0 24 24" className="size-4" fill="currentColor" aria-hidden>
      <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.605-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23A11.51 11.51 0 0 1 12 5.803c1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.91 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222 0 1.606-.014 2.898-.014 3.293 0 .322.216.694.825.576C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
    </svg>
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
