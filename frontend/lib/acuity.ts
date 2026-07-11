// The acuity scale is the one place saturated color carries clinical meaning
// (ESI 1 immediate .. 5 non-urgent). All OKLCH. Applied via inline styles
// because acuity is dynamic and Tailwind cannot generate classes at runtime.

export interface AcuityStyle {
  label: string;
  fg: string; // saturated ink, for text and the solid acuity block
  bg: string; // pale wash for the headline surface
  border: string;
  on: string; // text color on the solid block
}

const ACUITY: Record<number, AcuityStyle> = {
  1: {
    label: "Immediate",
    fg: "oklch(50% 0.19 25)",
    bg: "oklch(96.5% 0.025 25)",
    border: "oklch(87% 0.05 25)",
    on: "oklch(98% 0.02 25)",
  },
  2: {
    label: "Emergent",
    fg: "oklch(54% 0.15 50)",
    bg: "oklch(96.5% 0.032 60)",
    border: "oklch(87% 0.055 60)",
    on: "oklch(98% 0.02 60)",
  },
  3: {
    label: "Urgent",
    fg: "oklch(52% 0.11 82)",
    bg: "oklch(96.5% 0.045 90)",
    border: "oklch(87% 0.06 90)",
    on: "oklch(98% 0.02 90)",
  },
  4: {
    label: "Less urgent",
    fg: "oklch(49% 0.13 152)",
    bg: "oklch(96.5% 0.03 155)",
    border: "oklch(86% 0.05 155)",
    on: "oklch(98% 0.02 152)",
  },
  5: {
    label: "Non-urgent",
    fg: "oklch(51% 0.1 235)",
    bg: "oklch(96.5% 0.03 235)",
    border: "oklch(87% 0.05 235)",
    on: "oklch(98% 0.02 235)",
  },
};

export function acuityStyle(acuity: number): AcuityStyle {
  return ACUITY[acuity] ?? ACUITY[3];
}

// Confidence is meta, kept quiet: a dot plus text, one semantic tone.
export const CONFIDENCE_STYLE: Record<string, { fg: string; dot: string }> = {
  high: { fg: "oklch(43% 0.018 275)", dot: "oklch(49% 0.13 152)" },
  medium: { fg: "oklch(43% 0.018 275)", dot: "oklch(58% 0.13 82)" },
  low: { fg: "oklch(50% 0.19 25)", dot: "oklch(50% 0.19 25)" },
};
