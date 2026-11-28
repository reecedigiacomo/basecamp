# Retrospectives

Looked at afterward, across PRs and projects, to improve the loop. Not built into the loop's stages.

**Deferred.** Review no longer posts its rulings: it fixes what it accepts and posts only a Human Decision or the Human Brief. The review-quality data below came from those rulings, so it has no lasting source now, and retrospectives wait until the loop has settled enough to say what's worth recording in their place.

**Record first, measure later.** For now, only raw facts get recorded. How they're scored and which metrics matter get defined once a few real loops have produced data. Deciding too early would bias them toward guesses. A `/retro` skill to calculate them comes then, too.

## Sources

Only lasting ones:
- **GitHub:** Human Decisions, Human Briefs, Adjudicate's fix commits (each naming its mechanism), Orchestrator posts, merges, issue edits, labels, and the `Proposed checks` issue.
- **Claude Code session logs:** tokens and cost per session, grouped by session name (`<repo> #<issue> · <stage> · r<round>`).

The conductor's results file is temporary and isn't a source.

## What gets recorded

- **Agreement:** One data point per **decision**: each numbered item in a Human Decision, and each merge outcome against the Human Brief's recommendation. Record what the agent recommended, what I chose, and the outcome:
  - **Agreed:** I took the recommendation as is.
  - **Agreed with changes:** I took it, with changes.
  - **Reversed:** I went a different way than the agent recommended, including undoing work it already did.
- **Interventions:** Each time the loop pulls me in. One Human Decision request is one intervention, however many decisions it holds.
- **Code health:** Coupling (files that change together), hotspots (files we keep going back to).
- **Process cost:** Tokens from Agent Brief to Human Brief, iterations per brief, interventions per brief, my time per brief.
- **Review quality:** Escaped bugs (issues labeled `escaped`, linked to the PR that introduced them). Acceptance rate per reviewer, rejection reasons, and corroboration rate came from posted rulings, so they're on hold.
- **Loop health:** Adjudicate's fixes per PR, proposed and approved checks, escalations, changes to the brief mid-loop, deferred follow-ups.
- **Easier vs. harder:** What each change made easier and what it made harder.

## On hold

- **"Your take" in the Human Brief:** a way to capture my view of fixes I never acted on. Added only if the data shows gaps.
