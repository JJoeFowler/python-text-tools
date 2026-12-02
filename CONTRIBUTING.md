# Contributing

Thanks for your interest in python-text-tools. This page is the short introduction to how changes get into the repo. The full rules for commits, pull requests, merges, and releases are in [commit-message-how-to.md](commit-message-how-to.md); please read it before opening a pull request.

## Questions, bugs, and ideas

The way to reach the maintainer is through this repo's [GitHub Issues](https://github.com/JJoeFowler/python-text-tools/issues). Please don't use email or other channels.

- **Found a bug?** Open an issue that says what you ran, what you expected, and what happened instead. Include your operating system and Python version, and, if you can, a small Markdown file that shows the problem.
- **Have a question or an idea?** Open an issue for that too.
- **Planning a larger change, or a new tool?** Open an issue to discuss it before you start work, so you don't spend time on something that might not fit the repo.
- **Found a security problem?** Don't open a public issue. Use GitHub's private vulnerability reporting instead, under the repo's **Security** tab. No email is needed.

Small fixes, such as a typo or an obvious bug with a clear fix, can go straight to a pull request.

## The short version

1. Fork the repo on GitHub, then set up your copy. Replace `YOUR-GITHUB-ACCOUNT` with your GitHub account name before running the commands:

   ```bash
   git clone https://github.com/YOUR-GITHUB-ACCOUNT/python-text-tools.git
   cd python-text-tools
   git remote add upstream https://github.com/JJoeFowler/python-text-tools.git
   git fetch upstream
   git switch -c fix/crlf-handling upstream/develop
   ```

   Name the branch with the commit type and a short description, as in `fix/crlf-handling`, and always start it from the latest `upstream/develop`. Don't reuse a branch after it has been merged; start a new one.
2. Make your change, with tests.
3. Run all the checks (below) and make sure they pass.
4. Write commit messages that follow [commit-message-how-to.md](commit-message-how-to.md): they explain why the change was made and how it works, not just what changed.
5. Push the branch to your fork, for example with `git push -u origin fix/crlf-handling`, using your branch's name. Then open a pull request into `JJoeFowler/python-text-tools`, targeting its **`develop`** branch. GitHub usually suggests `main`, so check the target. Fill in the pull request template; if a tool writes the description for you, make sure it uses the template.

Nothing is committed directly to `main` or `develop`; both are protected. The maintainer reviews every pull request and merges approved ones into `develop`, either as a single squashed commit or with a merge commit that keeps each commit. Releases reach `main` through a separate pull request from `develop`.

## Running the checks

The repo uses [uv](https://docs.astral.sh/uv/) to manage the development tools. The root `pyproject.toml` describes a development environment only: the tools themselves aren't installed or packaged. `uv.lock`, committed alongside it, records the exact tool versions, so everyone gets the same results. From the repo root:

```bash
uv sync --locked
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy .
uv run --locked pytest
```

Once the development configuration and automated checks are in place, all four checks must pass before a pull request is merged; a required check is never excused as not applicable. Say in the pull request which revision you tested, and on which operating system and Python version. If the pull request's head or its base changes, the current combined result has to be checked again before merging. If a command says the lockfile is out of date, stop: don't regenerate it just to make a check pass, because changing it is a dependency change of its own.

**During initial setup**, before the first tool and its tests exist, some checks can't run; pytest, for example, fails when there are no tests. Each one is reported as not yet available, with the reason, and never counted as passed. Don't add a meaningless test just to make an empty repo look healthy. From the first testable revision onward, all four checks are required. Creating or updating `uv.lock` is a dependency change, and needs the maintainer's approval like any other.

Automated checks for pull requests run with minimal permissions and no repository secrets. Contributed code is never run in a privileged workflow.

## Code style

- **Python 3.14 or newer.**
- **Dependencies.** Use a well-established library rather than writing your own version of something it already does well. A library qualifies when it is widely used, well regarded, and actively maintained, and its license is MIT or an equally permissive license whose only condition is keeping its notices, such as ISC or the two- or three-clause BSD license. Licenses with further conditions, such as Apache 2.0 or the GPL and other copyleft licenses, aren't allowed, and that applies to every package the library pulls in too. Where the line falls takes judgment: the standard library is enough for simple jobs, and a proven library is preferred for anything complex, such as parsing a file format, where a home-made version could damage the user's files. Say in the pull request why each new dependency was chosen and what its license is. Adding or upgrading a dependency changes `uv.lock`, so it is reviewed and approved like any other change. These license rules cover what the tools depend on and are installed with. A tool may also bundle a small, pure-Python library it can't run without, in a `vendor/` folder of its own, so that it runs anywhere with nothing installed; unwrap-markdown does this for markdown-it-py. A bundled library meets the same rules, is copied unchanged from a published release at the version `uv.lock` pins, keeps its license files, and is checked byte for byte against the locked install by the tool's tests. Its folder's README says where it came from and how to upgrade it. A tool that only runs in CI, such as a security scanner, is never installed with the tools and doesn't change their license, so it needs only to be well established and maintained, and approved like any other change.
- **Naming files and folders.** Tool folders are lowercase with dashes, such as `unwrap-markdown/`, and each has a `README.md`, a `src/` folder, and a `tests/` folder. Python files are lowercase with underscores, such as `unwrap_markdown.py`, so they can be imported with ordinary `import` statements. Conventional names such as `.github/`, `README.md`, and `CONTRIBUTING.md` stay as they are.
- **Unique module names.** Every Python file name must be unique across the whole repo, including test files, such as `test_unwrap_markdown_line_endings.py` rather than `test_line_endings.py`. Don't create shared `utils`, `src`, or `tests` packages.
- **Registering a tool.** Add each tool's `src/` and `tests/` folders to `mypy_path`, and its `src/` folder to `pythonpath`, in the root `pyproject.toml`. Tests import the tool's script directly, without changing `sys.path` or installing anything. Run the checks from the repo root and confirm the new tool's code and tests are found. A tool runs through the locked environment, with `uv run --locked`, or with any Python that has its listed libraries installed, or bundled; its README says which. A tool never installs anything itself: if a library it needs is missing, it says what to do and exits without touching any file.
- **Documentation, comments, names, and tests follow [STYLE.md](STYLE.md).** In short: documentation always says more than the name does; every docstring is a specification, written from the intended behavior, detailed enough to implement the function from, including its traps; comments explain *why*; names are full words, never abbreviations; and tests are named `test_<what>_<condition>_<expected result>`, say why they exist, and follow Arrange-Act-Assert with an explaining comment on every section, never a bare label. Bugs are fixed test first. Read STYLE.md before writing code here.
- **Full type hints** on every function, including return types, checked by mypy in strict mode. Any `type: ignore` must be narrow and explained.
- **Formatting.** Ruff's formatter handles Python layout, aiming for 88 characters. The linter also checks line length; if a line can't be shortened without obscuring the code or changing an exact string, use a narrow, explained exception rather than turning a rule off for the whole repo.

## File safety

Any tool that changes existing files must:

- default to a **dry run** that writes nothing, and change files only when explicitly asked to;
- let the user **see the proposed changes** in a dry run, not just a count of files;
- never silently widen its scope, follow a symbolic link to somewhere it wasn't pointed at, or overwrite a file it couldn't read or decode;
- leave files whose output would be unchanged **untouched**;
- write the complete replacement to a temporary file in the same folder, and swap it in only after that write succeeds, using an operation like `os.replace`. Never write straight over the original, which destroys it if the write fails partway. On any failure, keep the original, remove the temporary file where possible, and report which files were already written;
- before replacing a file, check that it hasn't changed, been replaced, or become a symbolic link since it was read. If it has, refuse and report it. Don't promise protection against every possible concurrent change;
- document, in its own README, which files it selects, how it handles encodings and line endings, its exit codes, and what happens on failure.

Changes across several files aren't assumed to be all-or-nothing.

Each tool's own README is its behavioral contract: which files it selects, encodings and byte-order marks, line endings, the final newline, what it never changes, what happens when there's nothing to change, file permissions and other metadata, and errors. That contract is agreed before the tool is written. A dry run and a real write use the same transformation logic, and a dry run writes nothing, not even a temporary file.

## Markdown

- Write each ordinary prose paragraph as a **single unwrapped line**. Don't hard-wrap Markdown at a fixed width.
- Inside a list item, each prose paragraph is likewise one line, while nested lists, indentation, and blank lines keep their structure.
- Keep line breaks that carry meaning: hard breaks, code blocks, tables, and literal examples.
- **Test fixtures are exempt.** Files under a tool's `tests/fixtures/` deliberately contain wrapping, trailing spaces, or particular line endings. Don't reformat them unless the expected behavior is deliberately changing. Fixtures are data, not source code: Ruff, mypy, and pytest are all configured to skip them, including any `.py` files there. Tests read fixtures as data rather than importing or running them.
- Commit message bodies, including the examples of them in the commit guide, are wrapped at about 80 columns.

## Line endings

The repo stores text files with LF line endings. What your editor sees after checkout depends on your Git settings, so don't rely on a particular ending in your working copy. Test fixtures are stored exactly as written, byte for byte, because some of them deliberately use CRLF or mixed endings. Tests that check exact bytes either set the output line ending explicitly or work out the expected ending from the platform.

## Privacy

This is a public repository, and everything pushed to it stays visible, including commit metadata.

- Before committing, set the public name and email you want attached to your commits. To keep your email private, use your GitHub-provided noreply address: `git config --local user.name "Your Public Name"` and `git config --local user.email "YOUR-NOREPLY-ADDRESS"`, replacing both values with your own. Use another address only if you've deliberately made it public.
- Check every commit before pushing it, including its metadata and file changes. Deleting something in a later commit doesn't remove it from the earlier one.
- Don't include credentials, personal email addresses, private paths, employer or customer data, private conversation transcripts, or unredacted input files. Use made-up or anonymized examples.
- Keep private inputs, approved-message files, review packets, and temporary notes in `.local/` or outside the repo. Check `git status --short` and `git diff --cached` before every commit. Being in `.gitignore` isn't a safety guarantee: never force-add a scratch file. Strip identifying content from anything you attach to an issue.

## Working with AI assistants

AI assistants follow the same rules as everyone else, and every commit made with an AI assistant ends with a `Co-Authored-By` trailer naming it.

AI assistants working directly in this repo on the maintainer's behalf also follow the approval procedure in [Approval Comes First](commit-message-how-to.md#approval-comes-first). They need explicit approval for each commit, push, pull request, merge, and release, and approval covers only the exact content and the actions named. Any material change needs a fresh approval.

Outside contributors, and the assistants they use, commit and push in their own forks and open pull requests without asking first.
