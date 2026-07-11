import type { TriageRequest } from "./types";

// Synthetic sample cases for demoing. Mirrors data/vignettes on the backend
// plus two extra presentations to show the acuity range.

export interface SampleVignette extends TriageRequest {
  name: string;
  blurb: string;
}

export const VIGNETTES: SampleVignette[] = [
  {
    name: "Suspected sepsis",
    blurb: "Febrile, hypoxic, new confusion",
    complaint:
      "Fever and increasing confusion over the past day, feels very unwell, possible urine source infection.",
    vitals: {
      respiratory_rate: 24,
      spo2: 90,
      on_oxygen: false,
      temperature: 39.2,
      systolic_bp: 95,
      heart_rate: 118,
      consciousness: "C",
    },
    history: {
      age: 74,
      sex: "female",
      current_meds: ["lisinopril", "metformin"],
      comorbidities: ["type 2 diabetes", "hypertension"],
    },
  },
  {
    name: "Chest pain",
    blurb: "Central chest pain, stable vitals",
    complaint:
      "Central crushing chest pain radiating to the left arm for 40 minutes, sweaty and nauseated.",
    vitals: {
      respiratory_rate: 18,
      spo2: 96,
      on_oxygen: false,
      temperature: 36.9,
      systolic_bp: 138,
      heart_rate: 92,
      consciousness: "A",
    },
    history: { age: 61, sex: "male", current_meds: ["aspirin"], comorbidities: ["hyperlipidaemia"] },
  },
  {
    name: "Community pneumonia",
    blurb: "Cough and fever, comfortable at rest",
    complaint:
      "Productive cough and mild fever for three days, some breathlessness on exertion but comfortable at rest.",
    vitals: {
      respiratory_rate: 20,
      spo2: 94,
      on_oxygen: false,
      temperature: 38.2,
      systolic_bp: 118,
      heart_rate: 96,
      consciousness: "A",
    },
    history: { age: 52, sex: "male", current_meds: [], comorbidities: ["asthma"] },
  },
  {
    name: "Ankle sprain",
    blurb: "Minor injury, normal vitals",
    complaint:
      "Twisted right ankle stepping off a kerb an hour ago, swollen and sore, able to bear some weight.",
    vitals: {
      respiratory_rate: 14,
      spo2: 99,
      on_oxygen: false,
      temperature: 36.8,
      systolic_bp: 124,
      heart_rate: 72,
      consciousness: "A",
    },
    history: { age: 29, sex: "female", current_meds: [], comorbidities: [] },
  },
];
