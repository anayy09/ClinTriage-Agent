"use client";

import { useState } from "react";
import type { Consciousness, PatientHistory, TriageRequest, Vitals } from "@/lib/types";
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

  // Optional earlier vitals snapshot (drives the NEWS2 trend). Collapsed by
  // default so the common single-snapshot case stays uncluttered.
  const [showPrev, setShowPrev] = useState(false);
  const [pRr, setPRr] = useState("");
  const [pSpo2, setPSpo2] = useState("");
  const [pTemp, setPTemp] = useState("");
  const [pSbp, setPSbp] = useState("");
  const [pHr, setPHr] = useState("");
  const [pOxygen, setPOxygen] = useState<OxygenState>("unknown");
  const [pConsciousness, setPConsciousness] = useState<Consciousness | "">("");

  const previousVitals = (): Vitals | null => {
    const v: Vitals = {
      respiratory_rate: toNum(pRr) ?? null,
      spo2: toNum(pSpo2) ?? null,
      temperature: toNum(pTemp) ?? null,
      systolic_bp: toNum(pSbp) ?? null,
      heart_rate: toNum(pHr) ?? null,
      on_oxygen: pOxygen === "unknown" ? null : pOxygen === "o2",
      consciousness: pConsciousness || null,
    };
    // Only send a snapshot the clinician actually filled in.
    const hasAny = Object.values(v).some((x) => x !== null);
    return hasAny ? v : null;
  };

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
    // Samples are single-snapshot; clear any previous-vitals entry.
    setShowPrev(false);
    setPRr("");
    setPSpo2("");
    setPTemp("");
    setPSbp("");
    setPHr("");
    setPOxygen("unknown");
    setPConsciousness("");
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
      previous_vitals: showPrev ? previousVitals() : null,
      history: {
        age: toNum(age) ?? null,
        sex: (sex || null) as PatientHistory["sex"],
        current_meds: toList(meds),
        comorbidities: toList(comorb),
      },
    });
  };

  return (
    <section
      aria-label="Patient intake"
      className="glass-panel flex min-h-[440px] flex-col overflow-hidden rounded-[1.75rem] lg:min-h-0"
    >
      <PanelHeader label="Intake" hint="complaint · vitals" />

      <form onSubmit={submit} className="scroll-slim min-h-0 flex-1 overflow-y-auto px-6 py-6">
        <SectionLabel>Load a sample</SectionLabel>
        <div className="mb-6 flex flex-wrap gap-1.5">
          {VIGNETTES.map((v) => (
            <button
              key={v.name}
              type="button"
              onClick={() => loadVignette(v)}
              title={v.blurb}
              className="lift rounded-full border border-hairline bg-glass-strong px-3 py-1.5 text-xs font-medium text-ink-2 hover:border-accent hover:text-accent"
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
          className="field mb-6 w-full resize-y px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-3"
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

        <div className="mb-6">
          <button
            type="button"
            onClick={() => setShowPrev((s) => !s)}
            aria-expanded={showPrev}
            className="lift flex w-full items-center justify-between rounded-xl border border-hairline bg-glass-strong px-3.5 py-2.5 text-left hover:border-accent"
          >
            <span>
              <span className="block text-xs font-medium text-ink-2">Previous vitals</span>
              <span className="block text-2xs text-ink-3">
                optional · enables NEWS2 trend detection
              </span>
            </span>
            <span
              className={`font-mono text-sm text-ink-3 transition-transform ${
                showPrev ? "rotate-45" : ""
              }`}
              aria-hidden
            >
              +
            </span>
          </button>

          {showPrev && (
            <div className="mt-3">
              <p className="mb-2.5 text-2xs leading-relaxed text-ink-3">
                An earlier reading from this presentation. A NEWS2 rise of 2 or more points
                pins a higher acuity floor.
              </p>
              <div className="grid grid-cols-2 gap-2.5">
                <NumField label="Resp. rate" unit="/min" value={pRr} onChange={setPRr} />
                <NumField label="SpO2" unit="%" value={pSpo2} onChange={setPSpo2} />
                <NumField label="Temp" unit="°C" value={pTemp} onChange={setPTemp} step="0.1" />
                <NumField label="Systolic BP" unit="mmHg" value={pSbp} onChange={setPSbp} />
                <NumField label="Heart rate" unit="/min" value={pHr} onChange={setPHr} />
                <SelectField
                  label="Consciousness"
                  value={pConsciousness}
                  onChange={(v) => setPConsciousness(v as Consciousness | "")}
                  options={[{ value: "", label: "Not recorded" }, ...CONSCIOUSNESS_OPTIONS]}
                />
              </div>
              <div className="mt-3">
                <FieldLabel>Supplemental oxygen (previous)</FieldLabel>
                <Segmented
                  value={pOxygen}
                  onChange={setPOxygen}
                  options={[
                    { value: "unknown", label: "Unknown" },
                    { value: "air", label: "On air" },
                    { value: "o2", label: "On oxygen" },
                  ]}
                />
              </div>
            </div>
          )}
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

      <div className="border-t border-glass-border bg-glass-strong p-4">
        <button
          type="button"
          onClick={submit}
          disabled={!complaint.trim() || running}
          className="btn-primary w-full px-4 py-3 text-sm"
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
      <div className="field flex items-center">
        <input
          id={id}
          type="number"
          inputMode="decimal"
          step={step}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder="—"
          className="w-full min-w-0 bg-transparent px-3.5 py-2.5 font-mono text-sm tabular-nums text-ink outline-none placeholder:font-sans placeholder:text-ink-3"
        />
        <span className="pr-3 font-mono text-2xs text-ink-3">{unit}</span>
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
      className="field w-full px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-3"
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
        className="field w-full px-3 py-2.5 text-sm text-ink"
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
    <div className="inline-flex rounded-full border border-hairline bg-glass-strong p-1">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            onClick={() => onChange(o.value)}
            aria-pressed={active}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition-all ${
              active
                ? "bg-accent text-on-accent shadow-[0_4px_12px_-4px_oklch(52%_0.17_275_/_0.5)]"
                : "text-ink-2 hover:text-ink"
            }`}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
