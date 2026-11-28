# BaseCamp

The foundation every project starts from: one way of working, plus everything a repo needs to run it.

At the center is the **Implementation Loop**: a human sets the direction in a short, approved brief, and agents handle the bounded implementation, review, and verification, coming back to the human only when judgment is needed. Everything else in BaseCamp supports that loop: shared practices set the rules, CI enforces what a machine can check, skills package each stage as a command, and a project template sets all of it up in a new repo.

> **Status:** Early. The practices, loop skills, docs, install script, project template, CI, and setup guide are written.

## How it works

The whole thing is organized around the **Delegation Boundary**, split into three tiers:

1. **Machines (CI):** anything checkable and mechanical.
2. **Agents:** the local work: implementation and verification within a brief.
3. **The human:** direction, judgment, risk, and merging.

A piece of work goes through the loop like this:

```
/grill-me <idea>           → agent and human reach shared understanding
/agent-brief               → the contract for the work, posted as an issue once approved
/implementation-loop #N    → implement ↔ review rounds, each in a fresh session,
                             until review finds nothing left to fix
                             → a Human Brief on the PR: what only the human can decide
```

Review is done by three independent reviewers (Scope & Claims, Correctness & Safety, Fit & Impact). A brief sized `small`, or a round that only fixes minor findings, is reviewed by the adjudicator alone. Every finding except a nit is checked and ruled on before anything goes back for fixing, and a minor one that's only in the docs (not in agent instructions) is fixed by the adjudicator in the same round. Repeated findings in one part of the code come back to the human, with a redesign as an option. Hard-to-undo decisions always come back to the human.

Full details: [docs/implementation-loop.md](docs/implementation-loop.md).

## Install

1. Fork this repo, then clone your fork:
   ```sh
   git clone https://github.com/<you>/basecamp
   cd basecamp
   ```
2. Check the plan, then install:
   ```sh
   ./install --dry-run
   ./install
   ```
   This links the skills into `~/.claude/skills` and `practices.md` into `~/.claude/basecamp/`, and offers to install `copier`, `just`, `rustup` and `gh`. Options: `./install --help`.
3. For Godot projects: `brew install --cask godot`, at the version in [`.godot-version`](languages/godot/project/.godot-version). Older versions are in [Godot's archive](https://godotengine.org/download/archive/).
4. For projects with Git LFS: `brew install git-lfs`, then `git lfs install`.

Keep the clone where it is: the links point into it. If you move it, rerun `./install`.

## Start a project

Follow [SETUP.md](SETUP.md): from `copier copy` to a repo with the GitHub settings BaseCamp expects.

## Languages

Each language is one folder under [`languages/`](languages/). [`template/`](template/) is the core every project shares.

To add a language:
1. `cp -R languages/python languages/<name>` (`-R` keeps the symlink).
2. Edit the new folder's files.
3. Add `<name>` to `language`'s `choices` in [`copier.yml`](copier.yml).
4. Run `just check`. It generates a project in the new language and checks it.

## Checks

Every project has a `checks/` folder for its own lint rules. Each file directly in it is one check: an executable that prints its own errors, naming the file and line, and exits non-zero to fail. `just lint`, and so `just check`, runs every one. To add a rule, add a file there and `chmod +x` it. The shared code lives in `checks/lib/` and `checks/languages/`, and the settings in `checks.toml` at the project root.

| Check | Fails on |
|---|---|
| `comments` | Two or more comment lines in a row (a doc comment or docstring counts), or any block comment, like `/* */` or `{# #}`. A single comment line only warns. A shebang isn't a comment, and neither is a `#` in a string or heredoc. |
| `suppressions` | An inline lint suppression, like `# noqa`, `#[allow(...)]` or `# gdlint: ignore`. Turn the rule off in the linter's config file instead. |
| `markdown` | A `.md` or `.markdown` file missing from `[markdown] allowed`. A new project's list holds the markdown files it's generated with. |
| `import-bans` | An import that a ban in `[imports] bans` forbids. `{ from = "src/ui", to = "src/storage", message = "UI code reaches storage through src/api." }` says files in `src/ui` may not import from `src/storage`. Both sides are folders, and a Python or Rust module's root file (`ui.py`, `src/ui.rs`) counts as inside its folder. A ban whose side names a file or holds no files fails. The list starts empty. |

The checks read the files git lists (tracked, or untracked and not ignored). The comment, suppression and markdown checks skip `[skip] paths`, the files a language's tools write, such as lockfiles, and vendored code, such as a Godot project's `addons/`. `[skip] except` checks a folder inside a skipped one anyway, like your own plugin: `except = ["addons/my_plugin/"]`. Folders inside it that `[skip] paths` names stay skipped, and an entry that holds no files fails. A language's vendored folders are listed in its `languages/<name>/vendored`, for the generated docs. `import-bans` skips nothing, so a ban can reach into vendored code. A file whose type the checks don't know from its name or shebang isn't comment- or suppression-checked: `[types]` gives it one, like `shell = ["scripts/*"]`. They run on Python through uv in every language.

BaseCamp follows them too: its `just lint` runs `comments`, `suppressions` and `markdown` from [`template/checks/`](template/checks/) on its own files, with its own [`checks.toml`](checks.toml). [`skills/third-party/`](skills/third-party/) is skipped.

## What's here

| Path | What it is |
|---|---|
| [`practices.md`](practices.md) | The rules every project follows: commits, branches, local checks, writing, PR format, comments and names, and the Agent Brief layout. Written as instructions for agents. |
| [`skills/`](skills/) | The loop's Claude Code skills: `/agent-brief`, `/implementation-loop`, `/pr-review`, plus the vendored `/grill-me` and `grilling`. |
| [`docs/`](docs/) | Why things are the way they are: the loop, the practices, the principles behind the checks, and what gets recorded for retrospectives. |
| [`SETUP.md`](SETUP.md) | The walkthrough for starting a project: generate it, push it, and set up its GitHub repo. |
| [`install`](install) | Sets up a machine: links the skills and practices, checks for tools. |
| [`.github/workflows/`](.github/workflows/) | BaseCamp's own CI, which runs `just check` with every language's tools installed. |
| [`template/`](template/) | The core of the [Copier](https://copier.readthedocs.io/) project template, configured by [`copier.yml`](copier.yml). |
| [`languages/`](languages/) | One plug-in folder per language. See [Languages](#languages). |

Coming next: a first end-to-end run in a sandbox project.

## License

BaseCamp is [MIT licensed](LICENSE). Files under [`skills/third-party/`](skills/third-party/) are vendored from other projects and keep their own licenses, included alongside them.

## Credits

- **[Matt Pocock's skills](https://github.com/mattpocock/skills):** `/grill-me` and `grilling`, vendored as is.
- **[Ponytail](https://github.com/dietrichgebert/ponytail) by Dietrich Gebert:** the ideas behind the Fit & Impact reviewer's Minimalist ladder and its never-flag list, and BaseCamp's former shortcut comments.
- **[All Code Is Slop (Except Mine)](https://www.youtube.com/watch?v=O_zcc6Xl12g) by Lauren Tan:** the principles behind the checks.
