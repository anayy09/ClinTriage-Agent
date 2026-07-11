// Types mirroring the backend Pydantic models (CLAUDE.md section 3).

export type Consciousness = "A" | "C" | "V" | "P" | "U";

export interface Vitals {
  respiratory_rate?: number | null;
  spo2?: number | null;
  on_oxygen?: boolean | null;
  temperature?: number | null;
  systolic_bp?: number | null;
  heart_rate?: number | null;
  consciousness?: Consciousness | null;
}

export interface PatientHistory {
  age?: number | null;
  sex?: "male" | "female" | "other" | "unknown" | null;
  current_meds?: string[];
  comorbidities?: string[];
}

export interface TriageRequest {
  complaint: string;
  vitals?: Vitals;
  // Optional earlier vitals snapshot. When present the agent computes the NEWS2
  // trend; a deterioration of 2+ points pins a higher acuity floor.
  previous_vitals?: Vitals | null;
  history?: PatientHistory;
}

export type StepType = "think" | "act" | "observe";

export interface ReasoningStep {
  step_type: StepType;
  content: string;
  tool_name: string | null;
  tool_args: Record<string, unknown> | null;
  tool_result: unknown | null;
}

export interface Citation {
  source: string;
  chunk_id: string;
}

export interface ScoreSummary {
  news2: number | null;
  qsofa: number | null;
}

export type Confidence = "high" | "medium" | "low";

export interface Disposition {
  acuity: number;
  disposition_label: string;
  rationale: string;
  red_flags: string[];
  scores: ScoreSummary;
  citations: Citation[];
  confidence: Confidence;
  escalation_note: string | null;
  reasoning_trace: ReasoningStep[];
}
