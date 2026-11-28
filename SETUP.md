# Set up a new project

From nothing to a repo ready for the Implementation Loop. The GitHub settings are done by hand in the web UI: no BaseCamp script changes them.

## 1. Create the project

- [ ] Generate it from the template:

  ```sh
  uvx copier copy gh:<owner>/basecamp my-project
  ```

  It asks for the project's name, a one-line description, its language (one of the folders in [`languages/`](languages/)), the GitHub owner of the BaseCamp repo you're generating from, and whether to track large assets with Git LFS. The project gets its own CI workflow in `.github/workflows/ci.yml`, which you may add steps to. To pick up later template changes, the project's README says how to run `uvx copier update`.

## 2. Create the GitHub repo and push

Pick the repo's visibility first: step 5 needs a public repo or a paid plan (on a free personal account or a Free organization, a private repo doesn't enforce rulesets), and step 6 applies only to a public repo.

- [ ] On GitHub, create an empty repo (no README, license, or `.gitignore`), named after the project.
- [ ] Copier doesn't make a git repo, so make one, commit, and push to `main`, using the repo's URL:

  ```sh
  cd my-project
  git init -b main
  git add -A
  git commit -m "chore: start from the BaseCamp template"
  git remote add origin <repo-url>
  git push -u origin main
  ```

## 3. Get started locally

- [ ] Do the "Getting started" section of the project's README ([template](template/README.md.jinja)).
- [ ] Run `just check` once. Its first run may create files the language's tools keep, such as a lock file. Commit whatever `git status` shows and push: the `.gitignore` already leaves out what shouldn't be committed.

## 4. General settings

In **Settings → General → Pull Requests**:

- [ ] **Allow merge commits:** off.
- [ ] **Allow squash merging:** on, with default message **Pull request title and description**.
- [ ] **Allow rebase merging:** off.
- [ ] **Automatically delete head branches:** on.

## 5. Protect the default branch

In **Settings → Rules → Rulesets → New ruleset → New branch ruleset**:

- [ ] **Name:** `protect-main`. **Enforcement status:** Active.
- [ ] **Bypass list:** leave it empty.
- [ ] **Target branches:** Add target → Include default branch.
- [ ] **Restrict deletions:** on.
- [ ] **Block force pushes:** on.
- [ ] **Require a pull request before merging:** on, with
  - [ ] **Required approvals:** 0
  - [ ] **Require conversation resolution before merging:** on
  - [ ] **Allowed merge methods:** Squash only
- [ ] Create the ruleset.

The required check only shows up in the picker after CI has run once on a PR, so add it with a throwaway PR:

- [ ] Make a small change on a branch, push it, and open a PR.
- [ ] Wait for CI (`check / check`) to finish.
- [ ] Edit the `protect-main` ruleset: turn on **Require status checks to pass**, then add `check / check`.
- [ ] Close the PR without merging, and delete its branch.

## 6. Security

Public repo: turn these on. Private repo: skip this step.

In **Settings → Advanced Security** (named **Code security** on some accounts):

- [ ] **Secret Protection** (secret scanning): enabled.
- [ ] **Push protection:** enabled.

## 7. Wire up `just verify`

`just verify` is how agents run and drive the app while they work, beyond the unit tests. A new project's `verify` fails, saying it isn't set up, until you wire it. It isn't part of `just check`, the pre-commit hook, or CI.

- [ ] Once there's an app to run, replace the `verify` recipe in the project's `justfile` with the project's own way of running and driving the app, such as a CLI the agent calls, or a headless run with scripted input. It runs with no one at the keyboard, exits when it's done, and fails when the app doesn't do what it should.
