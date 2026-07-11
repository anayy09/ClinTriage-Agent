// Compact, readable renderer for heterogeneous tool args/results. Values read as
// instrument output: monospace, tabular figures. Faithful to the tool output,
// no raw JSON dumped at the user.

function Scalar({ value }: { value: unknown }) {
  const text =
    typeof value === "boolean" ? (value ? "yes" : "no") : value === null ? "—" : String(value);
  return (
    <span className="font-mono text-xs tabular-nums text-ink" style={{ wordBreak: "break-word" }}>
      {text}
    </span>
  );
}

const humanize = (key: string) => key.replace(/_/g, " ");

export function DataView({ value }: { value: unknown }) {
  if (value === null || value === undefined) {
    return <span className="font-mono text-xs text-ink-3">none</span>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="font-mono text-xs text-ink-3">empty</span>;
    return (
      <ul className="flex flex-col gap-1">
        {value.map((item, i) => (
          <li key={i} className="flex gap-2">
            <span aria-hidden className="mt-[7px] h-px w-2 shrink-0 bg-hairline-strong" />
            <DataView value={item} />
          </li>
        ))}
      </ul>
    );
  }

  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    return (
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
        {entries.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="pt-px text-xs text-ink-3">{humanize(k)}</dt>
            <dd className="min-w-0">
              <DataView value={v} />
            </dd>
          </div>
        ))}
      </dl>
    );
  }

  return <Scalar value={value} />;
}
