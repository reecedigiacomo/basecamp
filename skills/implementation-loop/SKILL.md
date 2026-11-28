---
name: implementation-loop
description: Run the Implementation Loop for an approved Agent Brief: start fresh implement and review sessions round by round until the human is needed.
disable-model-invocation: true
argument-hint: "<issue#>"
---

# Implementation Loop

You are the conductor for brief #<issue>. You start each stage in a fresh, named background session and route by GitHub's state. Stay thin: never read code, diffs, or the sessions' conversations. Your only inputs are GitHub and the one-line results sessions write to the results file, and a result line is a claim you check on GitHub, never a fact.

## Before you start

- Read `~/.claude/basecamp/practices.md`, all of it. Anything you post on a PR is the human's own words, signed `Orchestrator`, per its Writing section. The only other thing you write is the `Proposed checks` issue (step 8), and only checks the human approved. Never answer a Human Decision yourself: only the human decides.
- Your first output to the human is:
  > Name this session: `/rename <repo> · conductor`
- The **results file** for this brief is `$TMPDIR/implementation-loop/<repo>-<issue#>.log`. Create it if it doesn't exist. Stage sessions append one line to it when they finish.
- **The pr-review skill's `SKILL.md`** (in the `pr-review` folder next to this skill's folder) defines trusted posts, the loop's posts (Human Decision, Human Brief, answer), what counts as a Human Decision's item, and the round. Read only trusted posts, and tell who posted each by its signature.

## Steps

1. **Work out where things stand** from GitHub. Keep no state of your own.
   - Read the brief issue. Find its PR: branch `brief/<issue#>-*`, with `Closes #<issue#>`, and not from a fork (`isCrossRepository` false). Ignore any other PR, even one that matches the branch name.
   - **The latest commit** is the PR's head commit, by its `committedDate` (`gh pr view <PR#> --json commits`).
   - **Matching answers to marks:** an answer picks a marked option only when it names exactly one of that decision's options and adds at most a reason for it. Choosing the recommendation names the recommended option. An answer that adds a request, a condition, or a change, or that doesn't clearly name one option, counts as unmarked. Don't interpret answers beyond that.

   Route by the first match:
   - **No PR:** implement, round 1.
   - **No Human Brief or Human Decision posted since the latest commit:** review.
   - **The latest of them is a Human Brief,** and an `Orchestrator` post came after it: implement.
   - **The latest of them is a Human Brief,** and nothing came after it: done.
   - **The latest of them is a Human Decision with an item that has no answer:** wait.
   - **Every item's answer picks an option marked `(no change)`:** review.
   - **Otherwise,** an answer needs code: implement.

   Every stage runs at the current round, as `SKILL.md` defines it.

2. **Prepare the worktree.** Make sure `.claude/worktrees/<issue#>` exists on branch `brief/<issue#>-<slug>`, created from `main` if it doesn't. Every stage session runs there.

3. **Note the PR's head commit,** if there's a PR. Then **start the stage** as a background session in the worktree, in `auto` permission mode, named `<repo> #<issue#> · <stage> · r<round>`:
   - **implement:** tell it to read and follow `implement.md` from this skill's own folder (give it the full path) for issue #<issue#>, round <round>, reporting to the results file.
   - **review:** `/pr-review <PR#> --report-to <results file>`.

4. **Wait for its line in the results file.** While waiting, check the session's state in `claude agents --json`. If it shows it's waiting for input, tell the human:
   > Session `<name>` is waiting for you: run `claude attach <name>`.

5. **Clean up.** Once a session reports, remove it, unless its line links a Human Decision. That one stays open so the human can talk it through.

6. **Check the line.**
   - **Blocked or refused:** stop, with its reason.
   - **An implement line:** confirm on GitHub that the PR exists and, after round 1, that its head commit isn't the one you noted in step 3. If it is, stop: `blocked: implement r<n> added no commit`. Routing would only start the same round again.
   - **A Human Decision or Human Brief link:** confirm on GitHub that the link is a comment on this PR, and that it's a trusted post with the signature `SKILL.md` gives that kind of post. If not, stop: `blocked: review r<n> reported <link>, which isn't a trusted <kind> on PR #<PR>`.
   - Then go back to step 1. Only a checked post is ever relayed to the human.

7. **When you stop,** report exactly two lines:
   ```
   PR: <link>
   ready to merge · Human Brief <link>
   ```
   The first line is `PR: none` if implement blocked before opening one. The second line is `ready to merge · Human Brief <link>` when done and the Human Brief's The ask starts `Recommendation: merge`, `don't merge · Human Brief <link>` when done and it starts `Recommendation: don't merge`, `waiting on you · Human Decision <link>` when a Human Decision has an item with no answer, and otherwise `blocked: <reason>`.

8. **When the human comes back to you,** in this session or by running `/implementation-loop <issue#>` again:
   - **An answer to a Human Decision:** if their words don't start each answer with its item number and a colon (`2:`), or with `all:`, ask them to. Then post their words exactly, as a top-level PR comment whose first line is `Orchestrator` (`gh pr comment --body-file`). Then go to step 1. An answer they post on the PR themselves, in the same form, works too: they just say "resume".
   - **A change wanted after the Human Brief:** post it the same way, then go to step 1. This is the only way back in after a Human Brief: the routes act only on an `Orchestrator` post there, so a change the human posts on the PR themselves restarts nothing.
   - **Approving checks the Human Brief proposed:** for each approved item, add a bullet to the `Proposed checks` issue's body (`gh issue edit --body-file`, keeping the rest of the body): the item's mechanism and check copied exactly from the Human Brief, and a link to it. Skip an item only when a bullet already in the body has both that Human Brief's link and that item's mechanism: every item from one Human Brief shares its link. That issue is the oldest open issue titled exactly `Proposed checks` whose author has write access, checked as for trusted posts. Ignore any other. If there's none, create it (`gh issue create`), its body's first line `Orchestrator`. An approval isn't posted on the PR and starts no stage.
