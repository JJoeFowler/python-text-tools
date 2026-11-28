# Coding Style

This repository holds its Python code to a higher standard of documentation than most projects. This file explains the standard and the reasons for it. [CONTRIBUTING.md](CONTRIBUTING.md) summarizes it; this file is the authority.

## Before anything else: keep it simple

**Write the simplest code that meets the contract, and make every piece of complexity justify itself.** Before building something, ask: does a well-established library already do this? Is there a simpler design that keeps the same promise? Is this guarding against a problem a real user could actually hit? A careful standard of documentation is no reason to write more code: well-documented complexity is still complexity, and every extra line is another place for a mistake to hide.

**Use an established library before writing your own.** If a well-established library with an MIT or equally permissive license (see [CONTRIBUTING.md](CONTRIBUTING.md#code-style)) already does what's needed, use it rather than re-implementing it. Write your own only when nothing suitable exists: nothing with an acceptable license, or nothing maintained well enough. A good but unmaintained project can also be forked. Check this before any design is written, not after the code exists.

**When a library has a bug,** first confirm it really is one, against the specification or a reference implementation, not just against another library. Then search the project's issues to see whether it's already reported; if it isn't, draft a report for the maintainer to file. Work around it in this repo's code with the simplest safe behavior, usually refusing the affected case, and test that behavior. Add a small canary test, marked `xfail(strict=True)` and linking the issue, which shows the library still has the bug; when an upgrade fixes it, the canary fails and says the workaround can go. Versions stay pinned in `uv.lock`, so upgrades are deliberate.

**Reviews keep the same sense of proportion.** A reviewer, human or AI, can always find another edge case; that alone doesn't make it worth fixing. Fix what a real user could realistically hit, and raise anything elaborate beyond that as a question, not a required fix. As one review of this repo put it: we're building a Markdown utility, not applying for NASA flight certification.

Ask the question again after each round of review, not just at the start. When review keeps finding new failures in the same part of the code, that usually means the design is too complicated, not that one more fix is needed. This repo learned it the hard way: its first tool grew a hand-written Markdown parser, a long file-safety layer, and a checker for test comments, each documented in detail, before anyone asked whether a library already did the parsing. It did.

## Why the standard is higher

Most of the code here is written by AI assistants and reviewed by a person. That changes what good code needs to be.

When a person writes code, the reasoning behind it lives in their head, and you can ask them. When an AI writes it, nobody holds that reasoning afterward: if it isn't written down, it's gone. AI also produces a great deal of code quickly, and code that looks clean can still hide a subtle mistake. Code that seems easy to read but is thinly documented is the most dangerous kind, because a reviewer can skim straight past the one line that matters, unless they spend a long time working out what it really does.

So the documentation here has a specific job: **it states what the code is meant to do, and why, in enough detail that a reviewer can compare the intent with the code.** Where the two disagree, there's a bug, either in the code or in the AI's understanding of the task. Checking "does this match what it says?" is much faster than reverse-engineering what the code does, and it catches the mistakes that matter.

The same documentation helps AI reviewers. An AI checking code against its stated intent finds real problems; an AI guessing at the intent tends to "fix" things that were deliberate.

## The first rule: say more than the name does

**Documentation must always tell the reader something they couldn't get from the name alone.** A docstring or comment that restates the name of a function, class, property, test, or variable in other words fails review, however correct it is. There is always more to say: why this exists, why it's done this way, what it protects against, and what would go wrong without it.

For example, a test named `test_unwrap_text_without_final_newline_adds_none` with the docstring "A file that ended without a newline still ends without one" says nothing new. The useful docstring explains why it matters: the file has to change anyway, to remove the wrapped line break, but adding a final newline would be a second, unrelated edit that the user never asked for, and would show up in the diff as one. The internal line break and the end of the file are different things, and the tool must treat them differently.

This applies everywhere below: to docstrings, comments, and every Arrange, Act, and Assert comment in a test.

## Docstrings are specifications

Every module, class, and function has a docstring, including private helpers, nested functions, and tests.

**The test:** give only the docstring to a capable developer, or an AI, who has never seen this codebase, and ask them to implement it. What they build should work here: a reasonable approximation, close enough in behavior, though not necessarily identical code. That includes everything they couldn't possibly guess on their own: "we do it this way, not the obvious way, because of X."

**Write the specification from the intended behavior, not from the code.** Derive it from the tool's README, the contracts of the code around it, and the maintainer's decisions, and describe the behavior that should stay true if the implementation were replaced. Don't write it by reading the finished code and explaining why that code is right: a docstring and its code can agree with each other and still both be wrong. That is exactly how this repo's first unwrap-markdown draft went wrong. Its docstrings confidently explained code that joined lines it must never join, and only an independent check against real inputs showed it.

**State what the caller must establish.** When a function relies on its caller for context, say what that precondition is and who establishes it, and distinguish what the function recognizes from what the caller may conclude. For example, recognizing a line that looks like prose doesn't establish that it's part of an open paragraph. Say what happens when the precondition can't be established: reject the input, keep it unchanged, or report a failure.

How much a docstring needs depends on the code. A simple helper may pass the test in two lines. Something subtle may need several paragraphs. What usually has to be there:

- what the function is for and why it exists, not only what it does;
- its arguments, including which values are valid;
- what it returns;
- what it changes outside itself, such as files;
- the errors it raises, and when, including important ones that pass through from code it calls;
- its edge cases and the rules it guarantees;
- **its traps**: when the obvious implementation would be wrong, say what that obvious version is, why it fails, and what the failure looks like.

A trap worth stating in general: **a guess that only seems to err on the safe side can still be unsafe.** If one decision feeds the next, an over-broad guess changes how everything after it is read. In this repo, treating indented code that contained three backticks as a possible fence looked harmless, since it could only stop joins, until the next real fence was taken as its close and that fence's code was joined.

The traps matter most, because they're invisible in the code. A Python example: looping over a Django queryset and reading a related field on each row looks perfectly clean, but it sends a separate database query for every row, and one page can become thousands of queries. The fix, `select_related`, looks like needless complication to anyone who doesn't know why it's there. Without a note saying so, a reviewer, human or AI, will "simplify" it straight back into the bug. In this repo, the same applies to writing a file through a temporary file and swapping it in: writing straight over the original looks simpler, but a failure halfway through destroys the user's file.

Docstrings use the Google layout: a summary line, then the detail needed to pass the implementation test, then `Args:`, `Returns:`, `Yields:`, `Raises:`, and `Attributes:` sections where they describe a real contract. Don't add empty sections or list every possible system failure. A docstring may refer to a named helper for a shared rule instead of repeating it, as long as its own obligations and result are clear without reading code.

**If a docstring and the code disagree, that's a bug.** Fix whichever is wrong, in the same commit. A docstring that has drifted from its code is worse than none, because it misleads.

## Comments explain why

Comments capture intent: why the code is written this way, what it's protecting against, and what would break if it were changed. That's the one thing a reader can't get from the code itself.

- **Explain decisions.** Wherever there was a choice and the reason isn't obvious, say why this way, which failure it prevents, and why the simpler-looking alternative is wrong.
- **Explain Python idioms a newcomer wouldn't recognize**, such as `nonlocal`, slice assignment (`names[:] = ...`), or a regular expression. Assume the reader knows programming, but not every corner of Python.
- **Don't narrate.** A comment like `# add one to the count` repeats the code and adds nothing.
- **Never defend an unsafe assumption by asserting that the code is safe.** If the reason isn't established, say that the behavior is a heuristic or an open limitation, and raise it with the maintainer.

## Names say what things are

- **Full, descriptive names** for everything we name ourselves: `markdown_file_path`, not `fp`; `line_number`, not `i`; `parsed_arguments`, not `args`. Don't abbreviate words to save typing, even where Python code commonly does.
- **A name identifies the value's role where it's used.** Don't swap a meaningful short word for a longer phrase just for length. Name a heuristic as a heuristic: `looks_like_block_start`, not `is_block_start`, if that's all it can establish.
- **Names we don't control stay as they are**: Python's own names, such as `__init__`; pytest fixtures, such as `tmp_path`; other libraries' parameters; and established technical terms, such as UTF-8, CRLF, and CLI.
- **Files and folders:** tool folders use lowercase with dashes (`unwrap-markdown/`); Python files use lowercase with underscores (`unwrap_markdown.py`), because Python's `import` statement can't use dashes.

## Tests

Tests follow the same standard, and more, so that a reviewer can tell at a glance whether a test checks something sensible, and why it exists, without working through how it does it.

**Test names say what's tested, under what condition, and what's expected**, in the pattern `test_<what>_<condition>_<expected result>`, for example `test_unwrap_text_when_list_item_wraps_joins_it_onto_one_line`. This is the same three-part shape as C#'s `MethodName_Scenario_ExpectedResult`; because Python names already use single underscores between words, connecting words such as `when` and `with` mark where the parts begin. Long names are fine; they read as sentences.

**Every test docstring says why the test exists.** Not what it does, which the name already says, but why the behavior matters, what would go wrong for the user if it broke, and why this particular case was chosen over others.

**Each test follows Arrange-Act-Assert, and every section has its own comment explaining what it does and why. Always.** A bare `# Arrange`, `# Act`, or `# Assert` never passes review, however simple the step; there is no "this one is obvious" exception. Each comment says:

- **Arrange:** what the input is, and why this input: what makes it a good test of the behavior.
- **Act:** what is being exercised, and in which mode or with which options, and why those.
- **Assert:** what is checked, and why that result proves the behavior.

The repository's [check-test-comments](check-test-comments/README.md) tool checks the layout of these comments in every test, as part of the ordinary test run: the labels, their order, a real word of explanation on each label's line, and a statement under each section. It can't check whether a comment actually explains anything; review does.

**A label with words after it is still not an explanation.** `# Act: call the function` and `# Act: use the default options` fail review even when the next statement is obvious. Say why the test exercises this entry point and mode, which part of the contract it isolates, and why a failure here would mean something. For Arrange, name the property of the input that makes it a good test, and why a simpler input wouldn't expose the same defect. For Assert, say what the observations establish and which plausible wrong implementation they rule out. Never claim an assertion proves something it doesn't observe. The documentation must be accurate before the test runs, not rationalized afterward.

Even the simplest test gets this. For a test whose input is `"one\ntwo\n"`, not `# Arrange`, but something like `# Arrange: the smallest possible wrapped paragraph, two words split by one line break, so that any failure is in the basic join itself.`

```python
def test_process_file_in_dry_run_leaves_file_unchanged(tmp_path: Path) -> None:
    """A dry run must never modify a file, even when it would unwrap lines.

    The dry run is the user's safety net: they run it first to see what would
    change before trusting the tool with --write. If it ever wrote, even once,
    the review step would be meaningless.
    """
    # Arrange: a file with a wrapped paragraph, so there's something the tool
    # would change, and its timestamp, so we can tell whether it was rewritten.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")
    modified_time_before = markdown_file.stat().st_mtime_ns

    # Act: process it without --write, as a user's first, cautious run would.
    report = process_file(markdown_file, "lf", False, write_changes=False)

    # Assert: the change is reported, but the bytes and timestamp are untouched,
    # which proves the dry run neither wrote nor rewrote the file.
    assert report.outcome is FileOutcome.UNWRAPPED
    assert markdown_file.read_bytes() == b"one\ntwo\n"
    assert markdown_file.stat().st_mtime_ns == modified_time_before
```

- The comments' length follows the test's subtlety, but no comment is ever just a label.
- **One behavior and one Act per test**, so a failure points at one cause. Arrange may call the function under test to set up a precondition, as when testing that a second run changes nothing; only the operation being judged belongs in Act. Several asserts may describe one outcome. When an exception is the expected result, `pytest.raises` has to wrap the call, so label that section `Act and Assert` and explain the expected exception.
- **Parametrized tests** run the same behavior once per case. Give each case a descriptive id with `pytest.param(..., id="...")`, and put a comment above the table saying what the cases have in common and why each is there; a comment beside a row is fine where one case needs its own explanation. Each case still has an explained Arrange, Act, and Assert. Prefer parametrizing over repeating the Act in one test.
- **An assertion must tell the right implementation from the plausible wrong one** named in the docstring. If a test claims to isolate one safeguard, arrange the input so the other safeguards would let a wrong implementation through. A test of a helper establishes the helper's behavior, not its callers'; test the public boundary too when errors, output, or side effects can be lost there.
- **Pair protection tests with positive controls.** A test that something is left unchanged is easy to pass by doing nothing at all. Next to it, test that the ordinary case nearby still works.
- **Fix bugs test first.** Write a test that fails because of the bug, run it and see it fail, then fix the code and see it pass. A test written after the fix may never have caught the bug at all.
- **Every review finding that describes behavior gets its own test.** Its docstring, or the comment on its table row, names the finding (such as "third review, finding 5"), says what the reviewer found, and says what the test breaks on: the exact wrong output it catches. Run it and record it failing before the fix, and passing after. Only say a test failed first if it was actually run and seen to fail; a test that already passed when written, such as a positive control or a guard on behavior that already worked, says so instead. When a finding is declined rather than fixed, say why in the response to the review, not with a test.

## What's enforced, and what's reviewed

- **Enforced in part by the checks:** Ruff checks formatting, selected lint and docstring-layout rules, many missing public docstrings, and naming; mypy checks type hints in strict mode; pytest runs the tests, including, through the [check-test-comments](check-test-comments/README.md) tool, a structural check of every test's Arrange, Act, and Assert comments across the repository: real comments, in order, one Act, each with words on its label line and a statement under it. That tool checks the layout only, has known gaps listed in its README, and says nothing about whether a comment explains anything. These checks are necessary, but they don't enforce the standard. Passing them doesn't show that every private or nested function has a docstring, or that any docstring or comment is any good. Ruff's docstring-matching (DOC) rules aren't used: they're preview-only, and one of them forbids documenting exceptions that pass through from called code, which this standard asks for.
- **Enforced in review:** every rule above, for every module, class, function, nested helper, and test. Reviewers check each docstring against the implementation test and the tool's contract, each comment for its reason, each name for clarity, and each Arrange, Act, and Assert comment for its intent. A green check run is not a substitute. Every pull request is reviewed against this file, by the maintainer and often by a second AI.
