# Instructions for AI Assistants

This file is for AI coding assistants, such as Claude Code and Codex, working in this repository. It points to the authoritative documents and summarizes the rules for working on the maintainer's behalf. Read it, and them, before proposing changes. Reading files, investigating, and running the checks for the task you were given are always allowed; the rules below govern changing the project and taking any Git or GitHub action.

## Read first

1. [commit-message-how-to.md](commit-message-how-to.md): the authoritative rules for approval, branches, commit messages, pull requests, merges, and releases.
2. [STYLE.md](STYLE.md): the documentation, comment, naming, and test standard every line of code must meet.
3. [CONTRIBUTING.md](CONTRIBUTING.md): file safety, Markdown, line endings, privacy, and how to run the checks.
4. [README.md](README.md) and the README of any tool you're working on.

If anything here conflicts with those documents, they win; flag the conflict to the maintainer. Never treat this summary as permission to skip an approval.

## Rules you must never break

- **Approval gates are mandatory.** When working on the maintainer's behalf, follow [Approval Comes First](commit-message-how-to.md#approval-comes-first) for every commit, push, pull request (opening it or materially editing it), merge, tag, release, and branch deletion. Show the exact text and the exact action, wait for approval, and do only what was approved. One approval can cover a named sequence of actions. If any approved commit, content, or detail changes, ask again.
- **Plan first, and don't start until told.** When the maintainer asks for a plan, present it as a numbered list and wait for the go-ahead before changing any project files. Being told to carry out the plan authorizes those local edits only, not any commit, push, or GitHub action that follows.
- **Use feature branches.** Start from the latest `develop`. Never commit or push directly to `main` or `develop`, except for the one-time, approved creation of the repo described in the commit guide.
- **Protect published history.** Never amend or rebase published commits, force-push, bypass branch protection, or turn on auto-merge. If something seems to need history rewritten, stop and let the maintainer decide.
- **Never invent a test result.** Report exactly what ran and what didn't.
- **Run the tools; never replace them.** When you're asked to use one of this repo's tools, such as unwrap-markdown, run its script as its README says. If it fails, report the exact error and stop. Don't write your own version, reimplement its logic inline, or do its job some other way: that silently loses the safety checks the tool exists for. unwrap-markdown needs nothing installed; if it still can't run, that's a bug to report.
- **Never publish private information**: no personal email addresses, credentials, private paths, session links, or conversation IDs in files, commits, trailers, or pull requests.

Assistants working for outside contributors may commit and push to those contributors' own forks and open pull requests without the maintainer's approval. Nothing is merged into this repo without it.

## Working conventions

- **Scratch files go in `.local/`**, which is ignored by Git. Approved commit messages, derived body files, and review packets live there and are never committed.
- **Commit with the approved file exactly:** `git commit --cleanup=verbatim -F .local/<approved-message-file>`.
- **End every commit you make with your trailer**, naming yourself and, when known, your model, for example `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, and nothing that links to a private session.
- **Run all four checks** before proposing a normal commit, and report the results honestly. During the approved setup phase described in the commit guide, report any check that can't run yet, such as when there are no tests, and why; never call an unavailable check a pass:

  ```bash
  uv run --locked ruff format --check .
  uv run --locked ruff check .
  uv run --locked mypy .
  uv run --locked pytest
  ```

  Never create or update `uv.lock` without approval; if it's out of date, stop and tell the maintainer.
- **Markdown:** one unwrapped line per prose paragraph. Commit message bodies are wrapped at about 80 columns. Never reformat files under `tests/fixtures/`.
- **Code and tests:** follow [STYLE.md](STYLE.md): documentation that always says more than the name, specification docstrings written from the intended behavior that pass its implementation test, comments that explain why, full names with no abbreviations, full type hints, well-established libraries under MIT or an equally permissive license as described in [CONTRIBUTING.md](CONTRIBUTING.md#code-style) (never Apache 2.0 or the GPL), and tests named for what they check that say why they exist, in Arrange-Act-Assert form with every section explained. Fix every bug test first: write the test, run it and see it fail, then fix the code and see it pass.
- **Adding a tool:** create its dash-named folder with a `README.md`, `src/`, and `tests/`, using unique Python file names. In `pyproject.toml`, add its `src/` and `tests/` folders to `mypy_path` and its `src/` folder to `pythonpath`. Add it to the table in README.md. Then run the checks and confirm the new tool's code and tests are actually found (`uv run --locked pytest --collect-only -q`). Don't add `__init__.py` files or change `sys.path` to work around a missed registration.
