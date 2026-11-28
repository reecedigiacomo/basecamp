# Implementation Loop

An agentic engineering pattern. It starts by defining something that can be iterated on. I set the trajectory, and agents handle the bounded implementation.

## Principles

- **Software is empirical:** Form a hypothesis → make the change → observe the behavior → update the model → repeat.
- **The Delegation Boundary:** Everything is organized around it.
  - **Human side:** Trajectory and hard-to-reverse changes, intent and product judgment, accepted risk, and the domain model.
  - **Agent side:** The local domain: implementation within the brief, and its verification.
- **Briefs cross the boundary:** Agent Briefs go from me to the agent; Human Briefs come back from the agent to me. Both get refined over time to work better for their reader, me or the agent.
- **The loop itself is iterative:** It gets improved through real projects and real work, not designed perfectly up front.

## Stages

0. **Shared understanding:** The agent and I reach shared understanding through a grilling session (`/grill-me`) that fully defines the work.
1. **Define Agent Brief:** The contract for the work, written from the grilling session. I review and approve it, then it's posted as a GitHub issue. *Say what done looks like, then get out of the way.*
   - **What to deliver:** The required behaviors, and how to verify each one.
   - **Where to stop:** Named non-goals, and the decisions reserved for me.
   - **Local decisions:** The goal and constraints that guide the decisions the agent is allowed to make on its own.
   - **Size:** `small` or `standard`, which sets how heavy review is (see [Weight](#weight)). `/agent-brief` proposes one, and approving the brief confirms it. A brief without one counts as `standard`.
   Done with `/agent-brief`, in the same session as the grilling. It fills in the brief template, shows it to me, posts the issue only once I approve, then prints `/implementation-loop #N` for me to start in a fresh session.
2. **Build loop** (`/implementation-loop <issue#>`): Runs on its own from the approved brief until it needs me. A thin **conductor** starts a fresh, named background session for each stage: **implement**, then **review**, which fixes what it accepts itself, so I only see code that's already been through it.
   - **Implement session** (`<repo> #<issue> · implement · r<round>`): Writes the code, local to the brief. Its own checks are `just check` and `just verify`, which runs and drives the app. In round 1 it opens a draft PR linked to the brief issue (`Closes #N`). Later rounds build what my answers or my changes ask for. Steps: [`implement.md`](../skills/implementation-loop/implement.md).
   - **Review session** (`<repo> #<issue> · review · r<round>`): Runs `/pr-review <PR#>`. The session is **Adjudicate**. Steps: [`/pr-review`](../skills/pr-review/SKILL.md). In short:
     - **Reviewers stay read-only:** three run in parallel, each in a fresh context with only the fixed inputs, or, for a `small` brief, Adjudicate reviews alone.
       - **Scope & Claims** (scope, claims, documentation): [persona file](../skills/pr-review/personas/scope-and-claims.md)
       - **Correctness & Safety** (correctness, security): [persona file](../skills/pr-review/personas/correctness-and-safety.md)
       - **Fit & Impact** (fit, impact, minimalist): [persona file](../skills/pr-review/personas/fit-and-impact.md)
     - **Adjudicate is the only writer:** it re-rates, verifies, and rules on every finding but nits, then fixes what it accepts in its own commits, each naming the mechanism it's in, and re-runs `just verify`. If a project hasn't wired `just verify`, the Human Brief says the work had no runtime verification.
     - **No prose on the PR:** no review summary, inline comments, Nits list, or rulings. A review's only post is a Human Decision if anything was escalated, otherwise the Human Brief. An escalated session also records my decision once I've made it.
3. **Human Decision:** Called in whenever judgment is needed. The loop pauses while it waits.
   - **Layout and answers:** defined in [`/pr-review`](../skills/pr-review/SKILL.md) steps 7 and 8. Each decision is numbered and short, and says whether each option changes the brief. If one would change scope, the Agent Brief gets updated to match.
   - **Answering:** each answer is a line starting with the item's number (`2: option B`), or `all:` for every item (`all: go with your recommendations`), and one comment can answer several items. A comment answers only the Human Decision it was written for: the latest one before it, or none if a Human Brief came between them. A review session recording my decision answers its own round's. A comment without such a line isn't an answer. I tell the conductor, which posts my words on the PR signed `Orchestrator`, or I comment on the PR myself and say "resume". Which posts count follows [`/pr-review`'s trusted-posts rule](../skills/pr-review/SKILL.md): the author needs write access, since anyone can comment on a public repo's PR, and the first-line signature says who posted, since every session posts as me. The escalating review session stays open, so I can `claude attach` and talk it through.
   - **Decisions that change nothing:** an option that needs no code is marked `(no change)`. If every answer picks one, the next stage is a review, not Implementation.
4. **Human Brief** (a subagent the review session starts when nothing was escalated): Written in a fresh context, so the session's rulings and reasoning don't cloud it. It verifies the PR, Adjudicate's fixes included, since nothing reviewed them after they were made, and proposes a check for any mechanism Adjudicate had to fix three times. *Keep the human oriented, maximize leverage, and spend human attention where it counts.*
   - **Layout:** defined in [its file](../skills/pr-review/human-brief.md), which leads with the ask.
   - **After it:** if I want a change, I tell the conductor, which posts my words signed `Orchestrator` and starts another round. Checks I approve go into the repo's `Proposed checks` issue, where they wait to be built.

## Running it

```
Session (mine)   /grill-me <idea> → /agent-brief → I approve → issue #12 posted
Session (mine)   /implementation-loop #12        ← conductor
                   ├─ "myapp #12 · implement · r1"   → draft PR          → "implement r1: PR #34"
                   └─ "myapp #12 · review · r1"      → fixes 2 findings, Human Brief posted
                                                     → "review r1: Human Brief <link> · PR #34"
                 conductor checks the post on GitHub, stops → "PR: <link>" / "ready to merge · Human Brief <link>"
```

### Weight

The loop's weight fits the change, so a small change doesn't pay for a full review. [`/pr-review`](../skills/pr-review/SKILL.md) picks each round's weight in step 1; the conductor doesn't need to know it.

- **`small` brief:** review is Adjudicate alone, with no reviewer subagents. It covers the same personas and ends the same way. Grilling, the brief, and the Human Brief work as for `standard`.
- **Mis-sized brief:** if a `small` brief's PR touches something riskier, Adjudicate asks me once, as a Human Decision: "re-size to standard?" No session re-sizes on its own. If I say yes, the next review changes the brief's `Size:` line and runs at standard size.

### The conductor

Steps: [`/implementation-loop`](../skills/implementation-loop/SKILL.md).

- **Keeps no state of its own.** It routes from the issue and the PR on GitHub, so `/implementation-loop <issue#>` both starts and resumes.
- **Doesn't trust result lines.** A session's line only says it finished. A review's line links its Human Decision or Human Brief, and the conductor confirms on GitHub that it's a trusted post before relaying it to me.
- **Stays thin.** It never reads code or the sessions' conversations. The detail lives on the PR.
- **Names every session** it starts: `<repo> #<issue> · <stage> · r<round>`. Its own name is `<repo> · conductor`; since a session can't rename itself, it asks me to run `/rename` when it starts.
- **Stops** for a Human Decision, a waiting session, a blocked or refused stage, or a posted Human Brief, and gives me two lines: the PR link, then where it stands.

### Where it runs

- **Its own worktree:** each brief gets a separate checkout at `.claude/worktrees/<issue#>` on branch `brief/<issue#>-<slug>`, so the loop never touches the folder I'm working in.
- **Permissions:** stage sessions run in `auto` mode, never with permissions bypassed. What a session may do is set in each project's `.claude/settings.json` ([template](../template/.claude/settings.json)); I don't restate it here.
- **`main`:** a GitHub ruleset protects it: no force pushes, no deletion, PRs only, squash only. That's the real guard; practices.md tells agents not to try.

Automate it later with GitHub Actions.

## Best practices

Things I manage. The agent should know them and remind me.

- **Fresh context, automatically:** Every stage runs in a fresh session or subagent, so this mostly happens on its own now. It still applies to anything I run by hand.
- **Cattle, not pets:** Throw sessions away freely and get comfortable doing it.
- **Knowledge lives in handoffs:** Context is temporary. Anything worth keeping, for me or an agent, goes into a handoff: the issue, the PR, or a handoff file.
- **Exceptions (no nudge):** Small tasks that don't need the full loop. Subagents, which already get fresh contexts. A review session kept open on purpose to talk through an escalation. More get added as they come up.

For what gets measured afterward, see [Retrospectives](retrospectives.md).
