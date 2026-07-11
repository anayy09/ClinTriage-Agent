// The acuity scale is the one place saturated color carries clinical meaning
// (ESI 1 immediate .. 5 non-urgent). Its colors live in globals.css as
// [data-acuity] custom properties (--ac-solid / --ac-on / --ac-text / --ac-tint)
// so they adapt to light and dark; the component just sets data-acuity={level}.

export const ACUITY_LABEL: Record<number, string> = {
  1: "Immediate",
  2: "Emergent",
  3: "Urgent",
  4: "Less urgent",
  5: "Non-urgent",
};

export function acuityLabel(acuity: number): string {
  return ACUITY_LABEL[acuity] ?? ACUITY_LABEL[3];
}

// Confidence is meta, kept quiet: a single dot tone that reads on both themes.
// The label text itself stays neutral (text-ink-2).
export const CONFIDENCE_DOT: Record<string, string> = {
  high: "oklch(64% 0.15 152)",
  medium: "oklch(72% 0.14 82)",
  low: "oklch(63% 0.2 25)",
};
