"use client";

import { useState } from "react";
import type { Consciousness, PatientHistory, TriageRequest } from "@/lib/types";
import { VIGNETTES, type SampleVignette } from "@/lib/vignettes";
import { PanelHeader } from "./TracePanel";

type OxygenState = "air" | "o2" | "unknown";

const CONSCIOUSNESS_OPTIONS: { value: Consciousness; label: string }[] = [
  { value: "A", label: "Alert" },
  { value: "C", label: "New confusion" },
  { value: "V", label: "Voice" },
  { value: "P", label: "Pain" },
  { value: "U", label: "Unresponsive" },
];

const toNum = (s: string): number | undefined => {
  if (s.trim() === "") return undefined;
  const n = Number(s);
  return Number.isFinite(n) ? n : undefined;
};

const toList = (s: string): string[] =>
  s
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);

export function IntakePanel({
  onSubmit,
  running,
}: {
  onSubmit: (req: TriageRequest) => void;
  running: boolean;
}) {
  const [complaint, setComplaint] = useState("");
  const [rr, setRr] = useState("");
  const [spo2, setSpo2] = useState("");
  const [temp, setTemp] = useState("");
  const [sbp, setSbp] = useState("");
  const [hr, setHr] = useState("");
  const [oxygen, setOxygen] = useState<OxygenState>("unknown");
  const [consciousness, setConsciousness] = useState<Consciousness | "">("");
  const [age, setAge] = useState("");
  const [sex, setSex] = useState("");
  const [meds, setMeds] = useState("");
  const [comorb, setComorb] = useState("");

  const loadVignette = (v: SampleVignette) => {
    setComplaint(v.complaint);
    const vit = v.vitals ?? {};
    setRr(vit.respiratory_rate?.toString() ?? "");
    setSpo2(vit.spo2?.toString() ?? "");
    setTemp(vit.temperature?.toString() ?? "");
    setSbp(vit.systolic_bp?.toString() ?? "");
    setHr(vit.heart_rate?.toString() ?? "");
    setOxygen(vit.on_oxygen == null ? "unknown" : vit.on_oxygen ? "o2" : "air");
    setConsciousness(vit.consciousness ?? "");
    const h = v.history ?? {};
    setAge(h.age?.toString() ?? "");
    setSex(h.sex ?? "");
    setMeds((h.current_meds ?? []).join(", "));
    setComorb((h.comorbidities ?? []).join(", "));
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!complaint.trim() || running) return;
    onSubmit({
      complaint: complaint.trim(),
      vitals: {
        respiratory_rate: toNum(rr) ?? null,
        spo2: toNum(spo2) ?? null,
        temperature: toNum(temp) ?? null,
        systolic_bp: toNum(sbp) ?? null,
        heart_rate: toNum(hr) ?? null,
        on_oxygen: oxygen === "unknown" ? null : oxygen === "o2",
        consciousness: consciousness || null,
      },
      history: {
        age: toNum(age) ?? null,
        sex: (sex || null) as PatientHistory["sex"],
        current_meds: toList(meds),
        comorbidities: toList(comorb),
      },
    });
  };

  return (
    <section aria-label="Patient intake" className="flex min-h-[60vh] flex-col bg-sunken lg:min-h-0">
      <PanelHeader label="Intake" hint="complaint · vitals" />

      <form onSubmit={submit} className="scroll-slim min-h-0 flex-1 overflow-y-auto px-5 py-5">
        <SectionLabel>Load a sample</SectionLabel>
        <div className="mb-6 flex flex-wrap gap-1.5">
          {VIGNETTES.map((v) => (
            <button
              key={v.name}
              type="button"
              onClick={() => loadVignette(v)}
              title={v.blurb}
              className="rounded-full border border-hairline bg-surface px-2.5 py-1 text-xs text-ink-2 transition-colors hover:border-accent hover:text-accent"
            >
              {v.name}
            </button>
          ))}
        </div>

        <FieldLabel htmlFor="complaint">Presenting complaint</FieldLabel>
        <textarea
          id="complaint"
          value={complaint}
          onChange={(e) => setComplaint(e.target.value)}
          rows={4}
          placeholder="e.g. Fever and new confusion, feels very unwell"
          className="mb-6 w-full resize-y rounded-md border border-hairline bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-3 focus:border-accent focus:outline-none"
        />

        <SectionLabel>Vitals</SectionLabel>
        <div className="mb-3 mt-2 grid grid-cols-2 gap-2.5">
          <NumField label="Resp. rate" unit="/min" value={rr} onChange={setRr} />
          <NumField label="SpO2" unit="%" value={spo2} onChange={setSpo2} />
          <NumField label="Temp" unit="°C" value={temp} onChange={setTemp} step="0.1" />
          <NumField label="Systolic BP" unit="mmHg" value={sbp} onChange={setSbp} />
          <NumField label="Heart rate" unit="/min" value={hr} onChange={setHr} />
          <SelectField
            label="Consciousness"
            value={consciousness}
            onChange={(v) => setConsciousness(v as Consciousness | "")}
            options={[{ value: "", label: "Not recorded" }, ...CONSCIOUSNESS_OPTIONS]}
          />
        </div>

        <div className="mb-6">
          <FieldLabel>Supplemental oxygen</FieldLabel>
          <Segmented
            value={oxygen}
            onChange={setOxygen}
            options={[
              { value: "unknown", label: "Unknown" },
              { value: "air", label: "On air" },
              { value: "o2", label: "On oxygen" },
            ]}
          />
        </div>

        <SectionLabel>History</SectionLabel>
        <div className="mb-3 mt-2 grid grid-cols-2 gap-2.5">
          <NumField label="Age" unit="yrs" value={age} onChange={setAge} />
          <SelectField
            label="Sex"
            value={sex}
            onChange={setSex}
            options={[
              { value: "", label: "Not recorded" },
              { value: "female", label: "Female" },
              { value: "male", label: "Male" },
              { value: "other", label: "Other" },
            ]}
          />
        </div>
        <div className="mb-3">
          <FieldLabel htmlFor="meds">Current medications</FieldLabel>
          <TextField id="meds" value={meds} onChange={setMeds} placeholder="comma separated" />
        </div>
        <div>
          <FieldLabel htmlFor="comorb">Comorbidities</FieldLabel>
          <TextField id="comorb" value={comorb} onChange={setComorb} placeholder="comma separated" />
        </div>
      </form>

      <div className="border-t border-hairline p-4">
        <button
          type="button"
          onClick={submit}
          disabled={!complaint.trim() || running}
          className="w-full rounded-md bg-accent px-4 py-2.5 text-sm font-semibold text-on-accent transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-40"
        >
          {running ? "Running triage" : "Run triage"}
        </button>
      </div>
    </section>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="font-mono text-2xs uppercase tracking-wider text-ink-3">{children}</p>
  );
}

function FieldLabel({ children, htmlFor }: { children: React.ReactNode; htmlFor?: string }) {
  return (
    <label htmlFor={htmlFor} className="mb-1.5 block text-xs font-medium text-ink-2">
      {children}
    </label>
  );
}

function NumField({
  label,
  unit,
  value,
  onChange,
  step,
}: {
  label: string;
  unit: string;
  value: string;
  onChange: (v: string) => void;
  step?: string;
}) {
  const id = `f-${label.replace(/\W/g, "")}`;
  return (
    <div>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <div className="flex items-center rounded-md border border-hairline bg-surface focus-within:border-accent">
        <input
          id={id}
          type="number"
          inputMode="decimal"
          step={step}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder="—"
          className="w-full min-w-0 rounded-md bg-transparent px-3 py-2 font-mono text-sm tabular-nums text-ink outline-none placeholder:font-sans placeholder:text-ink-3"
        />
        <span className="pr-2.5 font-mono text-2xs text-ink-3">{unit}</span>
      </div>
    </div>
  );
}

function TextField({
  id,
  value,
  onChange,
  placeholder,
}: {
  id: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}) {
  return (
    <input
      id={id}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      className="w-full rounded-md border border-hairline bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-3 focus:border-accent focus:outline-none"
    />
  );
}

function SelectField({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  const id = `s-${label.replace(/\W/g, "")}`;
  return (
    <div>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-hairline bg-surface px-2.5 py-2 text-sm text-ink focus:border-accent focus:outline-none"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function Segmented<T extends string>({
  value,
  onChange,
  options,
}: {
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string }[];
}) {
  return (
    <div className="inline-flex rounded-md border border-hairline bg-surface p-0.5">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            onClick={() => onChange(o.value)}
            aria-pressed={active}
            className={`rounded px-3 py-1.5 text-xs font-medium transition-colors ${
              active ? "bg-accent text-on-accent" : "text-ink-2 hover:text-ink"
            }`}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
