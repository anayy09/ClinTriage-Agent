# PRODUCT.md

Design context for the ClinTriage Agent interface. Loaded by the impeccable skill.

register: product

## Product purpose

A clinical intake-triage decision-support tool. A clinician enters a presenting
complaint plus vitals; an AI agent reasons in a visible think/act/observe loop,
calls validated clinical tools, and returns a structured triage disposition:
acuity, scores, red flags, and cited guidelines. It is decision support, not
diagnosis. The reasoning must be legible; the agent's work is shown, not hidden.

## Users

Triage nurses and emergency/urgent-care clinicians. Time-pressured, fluent in
clinical scores (NEWS2, qSOFA, ESI acuity). They glance, extract the number and
the red flags, and move. They distrust anything that looks like a toy or that
hides its reasoning. Long shifts, bright fluorescent rooms, workstation monitors.

## Tone

Precise, calm, instrument-like. The interface should feel like a well-made
medical instrument, not a consumer app and not a chatbot. Confidence without
decoration. It states, it does not chat.

## Strategic principles

- The reasoning trace is the product's soul, not a loading state. It is the hero.
- Color carries clinical meaning first. The acuity scale (1 immediate to 5
  non-urgent) is the one place saturated color is allowed to shout.
- Legibility over density-for-its-own-sake, but respect that clinicians read fast.
- Safety framing is always visible: this is a research artifact, not a device.

## Anti-references (what to avoid)

- The "healthcare startup" look: white background, teal accent, rounded friendly
  cards, soft illustrations. This is the category cliche. Reject it.
- Chatbot / conversation-bubble UI. This is an instrument, not a chat.
- Dashboard hero-metric templates: giant gradient number with supporting stats.
- Anything that reads as "AI made this": purple-blue gradients, glassmorphism,
  identical icon-heading-text card grids.

## Register: product

Design serves the task. Earned familiarity (Linear, Stripe, Raycast level of
craft) over novelty. The delight is in precision and hierarchy, not theatrics.
