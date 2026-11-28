"""Tests for check_test_comments, and the check applied to the whole repository.

The first part tests the checker itself: layouts it must reject, each of which
fooled an earlier version, and layouts STYLE.md allows, which it must accept.
The second part runs it over every test file in the repository, this one
included, so a test anywhere that breaks the Arrange-Act-Assert comment rule
fails the ordinary pytest run. That is how the rule is enforced in CI without a
separate command.
"""

from pathlib import Path

import pytest
from check_test_comments import (
    check_test_file,
    find_aaa_problems,
    find_test_files,
    find_unsupported_tests,
    main,
)

# The repository root: this file is check-test-comments/tests/ under it.
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


# --- Tests of the checker itself -------------------------------------------------
# Second review, finding 2: the reviewer fed the first version of this checker
# source it should have rejected, and it passed: section labels inside a
# docstring, sections in reverse order, and labels with nothing explained. Each
# row here is one such source; every one must now be rejected, and each was
# seen to pass the old checker, so failing these is what the fix achieves.


def module_with_test(body: str) -> str:
    """Wrap a test body in a one-function module, for the checker to read.

    Args:
        body: The function's body, already indented four spaces.

    Returns:
        Module source holding one function, test_example, with that body.
    """
    return "def test_example() -> None:\n" + body


# Each row is a body that only looks like it follows the rule. The comment
# above each row names the defect the checker must catch.
@pytest.mark.parametrize(
    "body",
    [
        # Labels inside a docstring aren't comments; the test has no sections.
        pytest.param(
            '    """Text.\n\n    # Arrange: fake\n    # Act: fake\n    # Assert: fake\n'
            '    """\n    pass\n',
            id="labels-inside-docstring",
        ),
        # The sections must come in order: Arrange, then Act, then Assert.
        pytest.param(
            "    # Assert: first\n    x = 1\n    # Act: second\n    x = 2\n"
            "    # Arrange: third\n    x = 3\n",
            id="sections-in-reverse-order",
        ),
        # One Act per test, so a failure points at one cause.
        pytest.param(
            "    # Arrange: input\n    x = 1\n    # Act: first call\n    x = 2\n"
            "    # Act: second call\n    x = 3\n    # Assert: result\n    assert x\n",
            id="two-act-sections",
        ),
        # A period isn't an explanation.
        pytest.param(
            "    # Arrange: input\n    x = 1\n    # Act: .\n    x = 2\n"
            "    # Assert: result\n    assert x\n",
            id="punctuation-only-explanation",
        ),
        # The explanation has to start on the label's own line.
        pytest.param(
            "    # Arrange:\n    # the explanation is on the next line\n    x = 1\n"
            "    # Act: call\n    x = 2\n    # Assert: result\n    assert x\n",
            id="label-line-without-explanation",
        ),
        # An Act or Assert section with no statement under it labels nothing.
        pytest.param(
            "    # Arrange: input\n    x = 1\n    # Act: call\n"
            "    # Assert: result\n    assert x\n",
            id="act-with-no-statement",
        ),
        # Comments in a nested helper belong to the helper, not the test, so
        # they don't count as the test's sections.
        pytest.param(
            "    def helper() -> None:\n        # Arrange: inner\n        x = 1\n"
            "        # Act: inner\n        x = 2\n        # Assert: inner\n"
            "        assert x\n    helper()\n",
            id="sections-only-in-nested-helper",
        ),
    ],
)
def test_find_aaa_problems_when_sections_are_malformed_reports_a_problem(
    body: str,
) -> None:
    """The checker rejects every malformed layout the second review found.

    Second review, finding 2: each of these passed the first checker, which
    only searched every line for a label with some text after it. A checker
    that accepts them gives false confidence that the rule is enforced.

    Args:
        body: A malformed test body from the table above.
    """
    # Arrange: wrap the body from the table in a one-function module, so the
    # checker reads it exactly as it reads a real test file.
    module_source = module_with_test(body)

    # Act: run the checker on that function, the same call the folder-wide
    # check below makes for every real test.
    problems = find_aaa_problems(module_source, "test_example")

    # Assert: at least one problem is reported. Which wording doesn't matter
    # here; what matters is that the malformed test isn't passed as compliant.
    assert problems != []


# Each row is a body that does follow the rule, in one of the shapes STYLE.md
# allows. These are the positive controls: a checker that rejected everything
# would pass the test above.
@pytest.mark.parametrize(
    "body",
    [
        # The ordinary shape: each section explained, each with a statement.
        pytest.param(
            "    # Arrange: input chosen for a reason\n    x = 1\n"
            "    # Act: the call under test, and why\n    x = 2\n"
            "    # Assert: what the result proves\n    assert x\n",
            id="ordinary-sections",
        ),
        # An expected exception: pytest.raises wraps the call, so Act and
        # Assert are one section, and a further Assert may follow it.
        pytest.param(
            "    # Arrange: input that must be refused\n    x = 1\n"
            "    # Act and Assert: the call must raise, so they're combined\n"
            "    assert x\n"
            "    # Assert: the refusal left the input untouched\n    assert x\n",
            id="combined-act-and-assert-then-assert",
        ),
        # An explanation may continue on further comment lines.
        pytest.param(
            "    # Arrange: input chosen for a reason that takes\n"
            "    # more than one line to explain\n    x = 1\n"
            "    # Act: the call under test\n    x = 2\n"
            "    # Assert: what the result proves\n    assert x\n",
            id="explanation-continues-on-next-line",
        ),
    ],
)
def test_find_aaa_problems_when_sections_are_well_formed_reports_none(
    body: str,
) -> None:
    """The checker accepts every layout STYLE.md allows.

    Without these controls, a checker that rejected every test would look
    just as strict as a correct one.

    Args:
        body: A well-formed test body from the table above.
    """
    # Arrange: wrap the body from the table in a one-function module, as in
    # the test of malformed layouts, so the two differ only in the body.
    module_source = module_with_test(body)

    # Act: run the same per-function check as the malformed cases, to establish that the
    # accepted layouts do not produce false positives.
    problems = find_aaa_problems(module_source, "test_example")

    # Assert: no problem is reported, so the allowed shapes aren't flagged.
    assert problems == []


def test_find_aaa_problems_when_parametrized_arrange_is_empty_reports_none() -> None:
    """A parametrized test may have an Arrange comment with no statement.

    Its input comes from the parameter table, so there is nothing to set up,
    but the Arrange comment still says where the data comes from and why.
    """
    # Arrange: a function that takes a parameter and has an Arrange comment
    # followed directly by its Act section.
    module_source = (
        "def test_example(markdown: str) -> None:\n"
        "    # Arrange: the document comes from the table, chosen for a reason\n\n"
        "    # Act: the call under test\n    x = markdown\n"
        "    # Assert: what the result proves\n    assert x\n"
    )

    # Act: exercise the parameterized exception to the nonempty Arrange rule, rather
    # than inserting a dummy setup statement to satisfy the checker.
    problems = find_aaa_problems(module_source, "test_example")

    # Assert: no problem, because the empty Arrange is allowed when the
    # function has parameters to supply its input.
    assert problems == []


@pytest.mark.parametrize(
    "signature",
    [
        # Copilot's review of pull request 1: a keyword-only parameter isn't in
        # function.args.args, so only positional ones were counted.
        pytest.param("*, markdown: str", id="keyword-only"),
        # The same for a positional-only parameter.
        pytest.param("markdown: str, /", id="positional-only"),
    ],
)
def test_find_aaa_problems_when_parameter_is_not_positional_allows_empty_arrange(
    signature: str,
) -> None:
    """Any kind of parameter allows the empty Arrange, not only positional ones.

    Copilot's review of pull request 1, "Include keyword-only parameters in
    the Arrange-section check": the documented exception is for a test whose
    input comes from parameters, but only ordinary positional parameters were
    counted, so a keyword-only or positional-only one was reported as an
    empty Arrange. Both rows failed before the fix.

    Args:
        signature: The test function's parameter list, from the table.
    """
    # Arrange: a test taking its one parameter in the row's form, with an
    # explained Arrange comment and no statement under it, the shape the
    # exception allows.
    module_source = (
        f"def test_example({signature}) -> None:\n"
        "    # Arrange: the document comes from the table, chosen for a reason\n\n"
        "    # Act: the call under test\n    x = markdown\n"
        "    # Assert: what the result proves\n    assert x\n"
    )

    # Act: run the per-function check, the same one the repository-wide check
    # applies to every real test.
    problems = find_aaa_problems(module_source, "test_example")

    # Assert: no problem, so every parameter kind counts as supplying input.
    assert problems == []


def test_find_test_files_when_folders_are_excluded_by_pytest_skips_them(
    tmp_path: Path,
) -> None:
    """Folders pytest never collects from are never searched for tests either.

    Copilot's review of pull request 1, "Prune excluded directories during
    recursive discovery": the search found test_*.py files inside fixtures
    folders, where test data may be deliberately malformed, and walked into
    hidden folders such as .venv, full of installed packages' tests, before
    filtering them out. This failed before the fix, on the fixtures file.

    Args:
        tmp_path: A fresh folder from pytest to build the tree in.
    """
    # Arrange: a real test file, and test-named files in a fixtures folder, a
    # hidden virtual environment, and a build folder, which pytest's settings
    # in pyproject.toml exclude.
    tests_folder = tmp_path / "tool" / "tests"
    for folder in (
        tests_folder / "fixtures",
        tmp_path / ".venv" / "lib",
        tmp_path / "build",
    ):
        folder.mkdir(parents=True)
        (folder / "test_ignored.py").write_text("", encoding="utf-8")
    real_test = tests_folder / "test_real.py"
    real_test.write_text("", encoding="utf-8")

    # Act: search the whole tree, as the repository-wide check does.
    test_files = find_test_files([tmp_path])

    # Assert: only the real test file was found.
    assert test_files == [real_test]


def test_find_unsupported_tests_when_test_class_or_async_test_reports_them() -> None:
    """Test classes and async tests are reported, since the check can't see them.

    The checker inspects only module-level, synchronous test functions. A
    test class or async test would otherwise escape it silently, so the
    layout itself is enforced. This was a separate test of the unwrap-markdown
    folder before the checker became its own tool.
    """
    # Arrange: a module with one test of each unsupported kind and one
    # ordinary test, which must not be reported.
    module_source = (
        "class TestGroup:\n    def test_inside(self) -> None:\n        pass\n"
        "async def test_async() -> None:\n    pass\n"
        "def test_ordinary() -> None:\n    pass\n"
    )

    # Act: inspect the module for unsupported test shapes, since those cannot safely be
    # reported as successfully checked ordinary functions.
    unsupported_names = find_unsupported_tests(module_source)

    # Assert: exactly the class and the async test, and not the ordinary one.
    assert unsupported_names == ["TestGroup", "test_async"]


def test_main_when_tests_follow_the_rule_exits_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A folder whose tests all follow the rule passes, with exit code 0.

    This is how CI and other projects use the tool, so the command line's
    success path needs its own test, not only the functions under it.

    Args:
        tmp_path: A fresh folder from pytest to hold the test file.
        capsys: pytest's fixture for reading what the tool printed.
    """
    # Arrange: a folder with one well-formed test file.
    (tmp_path / "test_good.py").write_text(
        "def test_example() -> None:\n"
        "    # Arrange: input chosen for a reason\n    x = 1\n"
        "    # Act: the call under test\n    x = 2\n"
        "    # Assert: what the result proves\n    assert x\n",
        encoding="utf-8",
    )

    # Act: invoke the CLI on the containing folder to test discovery, the layout check
    # and the success exit code together.
    exit_code = main([str(tmp_path)])

    # Assert: exit code 0, and the summary counts one file and no problems.
    assert exit_code == 0
    assert "1 test file(s) checked, 0 problem(s)." in capsys.readouterr().out


def test_main_when_a_test_breaks_the_rule_exits_one_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A test that breaks the rule fails the run, and the output names it.

    The exit code is what makes CI fail; the name and line are what tell
    the author what to fix.

    Args:
        tmp_path: A fresh folder from pytest to hold the test file.
        capsys: pytest's fixture for reading what the tool printed.
    """
    # Arrange: a test whose Act label has no explanation.
    test_file = tmp_path / "test_bad.py"
    test_file.write_text(
        "def test_example() -> None:\n"
        "    # Arrange: input chosen for a reason\n    x = 1\n"
        "    # Act:\n    x = 2\n"
        "    # Assert: what the result proves\n    assert x\n",
        encoding="utf-8",
    )

    # Act: invoke the CLI on the folder rather than calling the helper directly, so the
    # diagnostic and nonzero exit status are part of the assertion.
    exit_code = main([str(tmp_path)])

    # Assert: exit code 1, and the problem names the file, test, and line.
    assert exit_code == 1
    output = capsys.readouterr().out
    assert (
        f"{test_file}: test_example, line 4: the Act label has no explanation" in output
    )


def test_main_when_no_test_files_are_found_exits_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Finding no test files at all is a failure, not a pass.

    A mistyped path, or a folder whose tests were moved, would otherwise pass
    while checking nothing. The earlier in-folder version of this check had a
    separate test for the same danger.

    Args:
        tmp_path: An empty folder from pytest.
        capsys: pytest's fixture for reading what the tool printed.
    """
    # Arrange: the empty folder needs nothing more; its emptiness is the case.

    # Act: run the real entry point on a folder without test files, to distinguish an
    # empty scan from a successful check.
    exit_code = main([str(tmp_path)])

    # Assert: exit code 1, with a message saying why.
    assert exit_code == 1
    assert "No test files found." in capsys.readouterr().out


# --- The check applied to every test file in the repository ---------------------


def test_find_test_files_when_searching_repository_finds_every_tools_tests() -> None:
    """The repository-wide check sees the tests of every tool, not just some.

    If the search broke, or a tool's tests folder were skipped, the check
    below would pass while checking nothing there. Each tool folder holding a
    tests/ folder must contribute at least one file.
    """
    # Arrange: the tool folders, found as folders holding a tests/ folder.
    tool_folders = {
        tests_folder.parent.name for tests_folder in REPOSITORY_ROOT.glob("*/tests")
    }

    # Act: discover tests from the repository root using the same discovery function
    # that supplies the repository-wide checks.
    test_files = find_test_files([REPOSITORY_ROOT])

    # Assert: every tool folder contributed test files, and there are at
    # least two tools, so the comparison isn't trivially empty.
    folders_with_test_files = {
        test_file.relative_to(REPOSITORY_ROOT).parts[0] for test_file in test_files
    }
    assert folders_with_test_files == tool_folders
    assert len(tool_folders) >= 2


@pytest.mark.parametrize(
    "test_file",
    [
        pytest.param(test_file, id=str(test_file.relative_to(REPOSITORY_ROOT)))
        for test_file in find_test_files([REPOSITORY_ROOT])
    ],
)
def test_repository_test_file_when_checked_follows_the_comment_rule(
    test_file: Path,
) -> None:
    """Every test file in the repository passes the Arrange-Act-Assert check.

    This is the rule's enforcement: one case per test file, this one
    included, so the ordinary pytest run in CI fails as soon as any tool's
    test breaks the rule, and the failure lists every problem in that file.

    Args:
        test_file: A test file found in the repository, from the table.
    """
    # Arrange: the file comes from the table above, one case per file, so a
    # failure names the file at fault.

    # Act: run the checker on this complete discovered module, so future tests are
    # covered without adding a separate check for each function.
    problems = check_test_file(test_file.read_text(encoding="utf-8"))

    # Assert: no problems; their descriptions are shown if there are any.
    assert problems == []
