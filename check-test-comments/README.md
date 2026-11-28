# check-test-comments

Checks that each Python test marks its Arrange, Act, and Assert sections with comments that explain what each step does and why, as this repository's [STYLE.md](../STYLE.md#tests) requires. It checks the layout of those comments, not whether they are any good: that is review's job, and passing this check is no evidence of it.

The rule exists so that a reviewer can see at a glance what a test sets up, what it does, and what it proves, and why. Bare labels kept slipping into tests after the rule was written, so this tool makes the mechanical part of it automatic.

## What it checks

For every module-level function named `test_*` in each file named `test_*.py`:

- **The sections come in an allowed order.** Either `# Arrange`, `# Act`, `# Assert`; or, for a test of an expected exception, where `pytest.raises` has to wrap the call, `# Arrange` then `# Act and Assert`, optionally followed by one more `# Assert`. So there is exactly one Act.
- **Every label is explained on its own line,** with at least one real word after it, such as `# Act: unwrap with LF endings, so the expected text is the same everywhere`. It may continue on the following comment lines.
- **Every section has a statement under it.** The one exception is an empty Arrange in a test that takes parameters, whose input comes from its parameter table; the Arrange comment still says where the data comes from and why.
- **Only real comments count.** A label inside a docstring or another string isn't a section, and comments inside a nested helper function belong to the helper.
- **Every test is one it can see.** A test class (`class Test...`) or an async test would escape the check, so finding one is itself reported.

## Known gaps

Review found four layouts it wrongly accepts: any parameter, not only a parameter table, allows an empty Arrange; a statement before the first label isn't reported; a label at the end of a code line counts as a section; and a label inside an `if`, `for`, `with`, or `try` block counts as a section of the whole test. They were left open on purpose. Closing them would take more code than they are worth, and even a perfect layout check can't tell whether a comment explains anything, which is what review checks.

## Usage

From the repository root:

```bash
uv run --locked python check-test-comments/src/check_test_comments.py PATH [PATH ...]
```

Each `PATH` is a test file or a folder. Folders are searched recursively for `test_*.py` files, without entering the folders pytest skips here: those whose names start with a dot, such as `.git` and `.venv`, and those named `build`, `dist`, `node_modules`, `fixtures`, or `venv`, or ending in `.egg`. Test data in a fixtures folder may be deliberately malformed. It needs only the Python standard library, so it can be copied into or run against another project too.

Each problem is printed with its file, test, and line, followed by a summary.

| Code | Meaning |
|------|---------|
| `0` | Every test checked follows the rule. |
| `1` | At least one problem was found, or no test file was found at all, so a mistyped path can't pass silently. |
| `2` | The command line was wrong. |

## How it's enforced here

Its own tests include one check per test file in the whole repository, this tool's included, so the ordinary `pytest` run, locally and in CI, fails as soon as any tool's test breaks the rule. A new tool's tests are covered automatically, and another test fails if any tool's `tests/` folder stops being found.

## Running the tests

From the repository root:

```bash
uv run --locked pytest check-test-comments
```
