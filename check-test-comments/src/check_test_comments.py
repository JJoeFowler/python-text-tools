"""Check that Python tests follow STYLE.md's Arrange-Act-Assert comment rule.

The repository's STYLE.md requires every test to mark its Arrange, Act, and
Assert sections with comments that explain what each step does and why, never
with a bare label. The maintainer found bare labels in review after the rule
already existed, so this tool makes the rule mechanical where it can be: a test
whose sections are missing, out of order, unexplained, or empty is reported,
before a person has to spot it.

It is a structural check only. It can't judge whether an explanation is good,
whether the assertions are enough, or whether a test exercises what its name
says. Those stay review questions, and passing this check is no evidence on
them. Its known structural gaps are listed in its README.

What it inspects: every file named test_*.py in the folders given, searched
recursively without entering the folders pytest skips (see find_test_files),
such as .venv, .git, and fixtures folders. In each file, every module-level
function named test_* is checked. That is the only layout supported: a test
class (a class named Test*) or an async test would escape the check, so
finding one is itself reported.

Usage, from the repository root:
    uv run --locked python check-test-comments/src/check_test_comments.py \
        PATH [PATH ...]

Each PATH is a test file or a folder. The exit code is 0 if every test passes,
1 if any problem was found or no test file was found at all (so a mistyped path
can't pass silently), and 2 for an invalid command line.
"""

import argparse
import ast
import io
import os
import re
import sys
import tokenize
from pathlib import Path

# A section comment: "# Arrange", "# Act", "# Assert", or "# Act and Assert",
# then an optional colon and the explanation, which group 2 captures.
SECTION_COMMENT_PATTERN = re.compile(
    r"# (Arrange|Act and Assert|Act|Assert)\b:?\s*(.*)$"
)

# An explanation must contain at least one word of two or more letters; a
# period or a dash alone isn't one.
WORD_PATTERN = re.compile(r"[A-Za-z]{2,}")

# The orders STYLE.md allows: the ordinary one, and, for a test of an expected
# exception, where pytest.raises has to wrap the call, a combined "Act and
# Assert", optionally followed by one more Assert. So there is exactly one Act.
ALLOWED_SECTION_ORDERS = (
    ["Arrange", "Act", "Assert"],
    ["Arrange", "Act and Assert"],
    ["Arrange", "Act and Assert", "Assert"],
)


def find_aaa_problems(module_source: str, function_name: str) -> list[str]:
    """List the structural problems with one test function's AAA sections.

    Only real comment tokens count, found with Python's tokenize module, so a
    label written inside a docstring or any other string isn't a section; the
    first version read every line with a regular expression and was fooled by
    exactly that. Comments inside a nested function or class belong to that
    helper and are ignored.

    The rules checked, from STYLE.md:

    - The sections come in one of ALLOWED_SECTION_ORDERS.
    - Every section's label is followed, on the same line, by an explanation
      containing at least one real word, not just punctuation. It may
      continue on the following comment lines.
    - Every Act, "Act and Assert", and Assert section has at least one
      statement under it, before the next section. An Arrange section may be
      empty only in a test that takes parameters, whose input comes from a
      parameter table.

    Known gaps, found in review and accepted rather than closed, because each
    would take more code than it is worth (see the README): any parameter
    allows an empty Arrange, not only a parameter table; a statement before
    the first label isn't reported; a label at the end of a code line counts;
    and a label inside an if, for, with, or try block counts as a section of
    the whole test.

    Args:
        module_source: The whole test module's source text.
        function_name: The name of a module-level test function in it.

    Returns:
        Descriptions of the problems found, each naming the function and, for
        a section, its line; empty if there are none.

    Raises:
        StopIteration: If the module has no module-level function of that
            name. Callers pass names found in the same source.
    """
    syntax_tree = ast.parse(module_source)
    function = next(
        node
        for node in syntax_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    last_line = function.end_lineno or function.lineno
    nested_line_ranges = [
        (node.lineno, node.end_lineno or node.lineno)
        for node in ast.walk(function)
        if node is not function
        and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]

    # Each section is (label, explanation, line number).
    sections: list[tuple[str, str, int]] = []
    for token in tokenize.generate_tokens(io.StringIO(module_source).readline):
        if token.type != tokenize.COMMENT:
            continue
        line_number = token.start[0]
        inside_test = function.lineno <= line_number <= last_line
        inside_helper = any(
            first <= line_number <= last for first, last in nested_line_ranges
        )
        section_match = SECTION_COMMENT_PATTERN.match(token.string)
        if inside_test and not inside_helper and section_match is not None:
            sections.append(
                (section_match.group(1), section_match.group(2), line_number)
            )

    problems: list[str] = []
    labels = [label for label, _, _ in sections]
    if labels not in ALLOWED_SECTION_ORDERS:
        problems.append(
            f"{function_name}: sections are {labels}, which isn't an allowed order"
        )

    # The docstring is the first statement; the sections cover the rest.
    statements = [
        statement
        for statement in function.body
        if not (
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Constant)
            and isinstance(statement.value.value, str)
        )
    ]
    # Any kind of parameter counts: positional, positional-only, or
    # keyword-only. Counting only function.args.args missed the other two.
    arguments = function.args
    has_parameters = bool(
        arguments.posonlyargs or arguments.args or arguments.kwonlyargs
    )
    for position, (label, explanation, line_number) in enumerate(sections):
        if WORD_PATTERN.search(explanation) is None:
            problems.append(
                f"{function_name}, line {line_number}: the {label} label has no "
                "explanation on its line"
            )
        next_section_line = (
            sections[position + 1][2] if position + 1 < len(sections) else last_line + 1
        )
        statements_in_section = [
            statement
            for statement in statements
            if line_number < statement.lineno < next_section_line
        ]
        if not statements_in_section and not (label == "Arrange" and has_parameters):
            problems.append(
                f"{function_name}, line {line_number}: the {label} section has no "
                "statement under it"
            )
    return problems


def find_unsupported_tests(module_source: str) -> list[str]:
    """List the tests in a module that this tool can't inspect.

    Only module-level, synchronous functions named test_* are checked. A test
    class or an async test would silently escape the check, so instead of
    quietly not checking them, they are reported, and the supported layout is
    enforced.

    Args:
        module_source: The whole test module's source text.

    Returns:
        The names of test classes (classes named Test*) and async test
        functions anywhere in the module; empty if there are none.
    """
    return [
        node.name
        for node in ast.walk(ast.parse(module_source))
        if (isinstance(node, ast.ClassDef) and node.name.startswith("Test"))
        or (isinstance(node, ast.AsyncFunctionDef) and node.name.startswith("test_"))
    ]


def check_test_file(module_source: str) -> list[str]:
    """Check every test in one test module.

    Args:
        module_source: The whole test module's source text.

    Returns:
        Every problem found: one per unsupported test (see
        find_unsupported_tests), then the AAA problems of each module-level
        test function in order (see find_aaa_problems). Empty if there are
        none.
    """
    problems = [
        f"{name}: a test class or async test, which this check can't inspect"
        for name in find_unsupported_tests(module_source)
    ]
    for node in ast.parse(module_source).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            problems.extend(find_aaa_problems(module_source, node.name))
    return problems


# Folders never searched for tests, matching pytest's norecursedirs setting in
# pyproject.toml, so the check sees exactly the tests pytest runs. Folders whose
# names start with a dot, such as .git and .venv, are skipped too, as are
# folders ending in ".egg".
EXCLUDED_FOLDER_NAMES = frozenset({"build", "dist", "node_modules", "fixtures", "venv"})


def find_test_files(input_paths: list[Path]) -> list[Path]:
    """Find the test files to check under the paths given.

    A file is taken as given, whatever its name, since naming it says it
    should be checked. A folder is searched recursively for files named
    test_*.py, without entering any folder pytest wouldn't collect from:
    those named in EXCLUDED_FOLDER_NAMES, those whose names start with a dot,
    and those ending in ".egg". Test data in a fixtures folder may be
    deliberately malformed, and a virtual environment is full of installed
    packages' tests; neither is this project's tests. Those folders are left
    out as the search goes, not filtered afterwards, so a large .venv isn't
    walked at all.

    Args:
        input_paths: Files and folders from the command line.

    Returns:
        The test files, each once, sorted within each folder given.
    """
    test_files: list[Path] = []
    for input_path in input_paths:
        if not input_path.is_dir():
            test_files.append(input_path)
            continue
        found: list[Path] = []
        for folder, subfolder_names, file_names in os.walk(input_path):
            # Changing the list in place is how os.walk is told not to enter
            # a folder.
            subfolder_names[:] = [
                name
                for name in subfolder_names
                if name not in EXCLUDED_FOLDER_NAMES
                and not name.startswith(".")
                and not name.endswith(".egg")
            ]
            found.extend(
                Path(folder) / name
                for name in file_names
                if name.startswith("test_") and name.endswith(".py")
            )
        test_files.extend(sorted(found))
    return list(dict.fromkeys(test_files))


def main(command_line_arguments: list[str] | None = None) -> int:
    """Run the check from the command line and print every problem found.

    Each problem is printed on its own line, after the file's path, to
    standard output, followed by a one-line summary. A file that can't be
    read or parsed is reported as a problem too, rather than stopping the run.

    Args:
        command_line_arguments: The arguments to use instead of the real
            command line, for tests. None means use the real command line.

    Returns:
        0 if every test checked passes; 1 if any problem was found, or if no
        test file was found at all, so a mistyped path can't pass silently.
        --help exits with code 0, and an invalid command line with code 2, by
        raising SystemExit.
    """
    argument_parser = argparse.ArgumentParser(
        description=(
            "Check that each test marks its Arrange, Act, and Assert sections with "
            "explaining comments, as the repository's STYLE.md requires. This "
            "checks the layout only, not whether the explanations are any good."
        )
    )
    argument_parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="test files, or folders to search for files named test_*.py",
    )
    parsed_arguments = argument_parser.parse_args(command_line_arguments)

    test_files = find_test_files(parsed_arguments.paths)
    if not test_files:
        print("No test files found.")
        return 1
    problem_count = 0
    for test_file in test_files:
        try:
            problems = check_test_file(test_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, SyntaxError) as error:
            problems = [f"couldn't be checked ({error})"]
        for problem in problems:
            print(f"{test_file}: {problem}")
        problem_count += len(problems)
    print(f"{len(test_files)} test file(s) checked, {problem_count} problem(s).")
    return 1 if problem_count else 0


if __name__ == "__main__":
    sys.exit(main())
