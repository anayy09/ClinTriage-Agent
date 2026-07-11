# DESIGN.md

The ClinTriage design system. Generated for the impeccable skill and the
frontend. All color in OKLCH.

## Strategy

- **Color strategy: Restrained, near-achromatic.** The interface is ink on paper
  with tinted graphite neutrals. The ONLY saturated color is the acuity scale,
  which carries clinical meaning. A single deep indigo-ink accent (hue 275) marks
  interactive intent (focus, primary action, active state) and stays under 10%.
- **Theme: light.** Scene: a triage nurse reading acuity on a workstation in a
  bright, fluorescent-lit ED over a long shift. Bright ambient light and fast
  glances force a high-legibility light surface, not a mood-lit dark one.
- **Motion: 150 to 220 ms, ease-out-quint.** State and reveal only. Trace steps
  reveal as they stream. Respect prefers-reduced-motion.

## Neutrals (tinted toward hue 275)

- paper (app bg):      oklch(97.2% 0.004 275)
- surface (panels):    oklch(99% 0.003 275)
- surface-sunken:      oklch(96% 0.005 275)
- hairline (borders):  oklch(90% 0.006 275)
- hairline-strong:     oklch(84% 0.008 275)
- ink (headings):      oklch(24% 0.02 275)
- ink-2 (body):        oklch(42% 0.018 275)
- ink-3 (muted):       oklch(58% 0.014 275)

## Accent (interactive only, <=10%)

- accent:        oklch(48% 0.15 275)
- accent-hover:  oklch(42% 0.16 275)
- accent-wash:   oklch(95% 0.03 275)

## Acuity scale (the one place color shouts; ESI 1..5)

- 1 Immediate:   fg oklch(48% 0.20 25)   bg oklch(96% 0.03 25)    (red)
- 2 Emergent:    fg oklch(52% 0.16 45)   bg oklch(96% 0.035 60)   (orange)
- 3 Urgent:      fg oklch(52% 0.12 80)   bg oklch(96% 0.045 90)   (amber)
- 4 Less urgent: fg oklch(50% 0.13 150)  bg oklch(96% 0.03 150)   (green)
- 5 Non-urgent:  fg oklch(52% 0.10 235)  bg oklch(96% 0.03 235)   (sky)

## Typography

- Family: system sans (`system-ui, -apple-system, "Segoe UI", Roboto, ...`).
- Instrument accent: monospace for figures, scores, vitals values, tool names,
  and chunk ids. Numbers are data; they read as instrument output.
- Scale (1.2 ratio, fixed rem): 11 / 12 / 13 / 14 / 16 / 19 / 24 px.
- Weight contrast: 600 to 700 for headings and figures, 500 for labels, 400 body.
- Labels: 11px, uppercase, tracked, ink-3. Section rhythm comes from these.

## Layout

- Three columns separated by hairline rules, not three floating cards. One
  cohesive instrument surface. Each column: sticky header, scrolling body,
  optional sticky footer (intake action bar).
- Avoid nested cards. Tool results are inset tints with no border. Scores and
  citations are hairline-separated rows, not boxes.
- Spacing rhythm varies: generous around headings, tight within data groups.

## Components

Every interactive control has default / hover / focus-visible / active / disabled.
Focus-visible is a 2px accent ring. Primary button is solid accent ink. Inputs
are hairline-ruled with an accent focus border. No side-stripe borders anywhere.
