"""Tests for the copies of markdown-it-py and mdurl bundled with unwrap-markdown.

The tool carries its own copies of the two libraries it can't run without, in
unwrap-markdown/vendor/, so that any Python 3.14 or newer can run the script
with nothing installed. AI assistants in particular often run it from a
sandbox that has no network and none of the repository's libraries; before
the copies existed, one such run stopped for a missing library and the
assistant wrote its own replacement for the tool instead.

Bundled code is easy to get wrong in ways no other test would notice: a copy
that drifts from the version the rest of the repository is tested with, a file
edited by accident, or a script that quietly loads some other installed copy
instead of its own. These tests pin each of those down. One of them compares
the copies with the packages the locked environment installs from PyPI, so it
passes only in that environment (uv sync --locked), which is what CI runs; the
others pass anywhere.
"""

import importlib.metadata
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import unwrap_markdown

# The tool's script, run directly in the tests that start a separate Python.
SCRIPT_PATH = Path(unwrap_markdown.__file__).resolve()

# The folder holding the bundled copies, next to the tool's src/ folder.
BUNDLED_FOLDER = SCRIPT_PATH.parent.parent / "vendor"

# The repository's lock file, which records the exact version of every library
# the development environment installs.
UV_LOCK_PATH = SCRIPT_PATH.parents[2] / "uv.lock"

# Each bundled library, as its package name on PyPI and in uv.lock, and the
# name of the folder it's imported from.
BUNDLED_LIBRARIES = [
    pytest.param("markdown-it-py", "markdown_it", id="markdown-it-py"),
    pytest.param("mdurl", "mdurl", id="mdurl"),
]


def locked_version(package_name: str) -> str:
    """Read the version of a package that uv.lock pins the environment to.

    uv.lock is TOML, with one [[package]] table per package, each holding its
    name and version. Reading the lock, rather than asking the installed
    package, is the point: the bundled copy must match what the repository
    says it uses, whatever happens to be installed.

    Args:
        package_name: The package's name as uv.lock writes it, such as
            "markdown-it-py".

    Returns:
        The locked version, such as "4.3.0".

    Raises:
        AssertionError: If uv.lock doesn't list the package, which means the
            lock no longer matches the bundled libraries.
    """
    lock = tomllib.loads(UV_LOCK_PATH.read_text(encoding="utf-8"))
    for package in lock["package"]:
        if package["name"] == package_name:
            return str(package["version"])
    raise AssertionError(f"uv.lock doesn't list {package_name}")


def bundled_version(import_name: str) -> str:
    """Read the version a bundled library declares in its own __init__.py.

    Both libraries set __version__ there as a plain string literal. It's read
    as text, not by importing the library, so the answer can't come from some
    other copy that an import might find first.

    Args:
        import_name: The library's import name, such as "markdown_it", which
            is also its folder's name in vendor/.

    Returns:
        The declared version, such as "4.3.0".

    Raises:
        AssertionError: If the file declares no __version__ in that form,
            which means the bundled copy isn't what this test expects.
    """
    init_source = (BUNDLED_FOLDER / import_name / "__init__.py").read_text(
        encoding="utf-8"
    )
    version_match = re.search(r'^__version__ = "([^"]+)"', init_source, re.MULTILINE)
    assert version_match is not None, f"no __version__ in bundled {import_name}"
    return version_match.group(1)


def bundled_files(import_name: str) -> dict[str, bytes]:
    """Collect every file of a bundled library, by its path inside vendor/.

    Python writes compiled __pycache__ files next to any module it imports, so
    those are left out: they're created by running the tool, Git ignores
    them, and they aren't part of the library's source.

    Args:
        import_name: The library's import name and folder name in vendor/.

    Returns:
        Each file's path relative to vendor/, with forward slashes, such as
        "markdown_it/main.py", mapped to its bytes.
    """
    return {
        file_path.relative_to(BUNDLED_FOLDER).as_posix(): file_path.read_bytes()
        for file_path in (BUNDLED_FOLDER / import_name).rglob("*")
        if file_path.is_file() and "__pycache__" not in file_path.parts
    }


@pytest.mark.parametrize(("package_name", "import_name"), BUNDLED_LIBRARIES)
def test_bundled_library_when_compared_with_uv_lock_has_the_locked_version(
    package_name: str, import_name: str
) -> None:
    """Each bundled library is the exact version uv.lock pins.

    The rest of the repository, including mypy and the comparison below, uses
    the locked versions. If someone upgraded the lock without updating the
    bundled copy, or the reverse, the tool would run on one version while
    everything else was checked against another, and the tests would no
    longer be testing what users run. Upgrading is meant to be a deliberate
    step that changes both together; this test is what makes forgetting one
    half fail. It passed when written, since the copies were bundled at the
    locked versions; it's a guard, not a bug fix.

    Args:
        package_name: The library's package name in uv.lock.
        import_name: The library's folder name in vendor/.
    """
    # Arrange: the version uv.lock pins, read from the lock itself rather than
    # from whatever is installed, which may not be the locked environment.
    expected_version = locked_version(package_name)

    # Act: read the version the bundled copy declares, as text, so no other
    # installed copy can answer in its place.
    actual_version = bundled_version(import_name)

    # Assert: the two are equal; any difference means the bundle and the lock
    # disagree, and one of them has to be updated to match the other.
    assert actual_version == expected_version


@pytest.mark.parametrize(("package_name", "import_name"), BUNDLED_LIBRARIES)
def test_bundled_library_when_compared_with_locked_install_is_byte_identical(
    package_name: str, import_name: str
) -> None:
    """Each bundled library is exactly the package PyPI publishes, unchanged.

    The copies were taken from the libraries' release tags on GitHub, because
    the session that bundled them had no access to PyPI. For mdurl, and for
    markdown-it-py's previous release, the tag's files were checked and found
    identical to the PyPI wheel; this test makes that check for the bundled
    versions, in the locked environment, where uv has installed each wheel and
    verified it against the hash in uv.lock. It also catches a bundled file
    edited by accident, or one added or deleted. Line endings matter here:
    .gitattributes stores the vendor folder byte for byte, so a Windows
    checkout can't turn LF into CRLF and fail this test.

    Outside the locked environment this test fails with a message saying so,
    rather than skipping, because a skipped comparison would look like a pass.

    Args:
        package_name: The library's package name, as installed.
        import_name: The library's folder name, in vendor/ and in the install.
    """
    # Arrange: the installed copy of the package, which must be the locked
    # version for the comparison to mean anything, and its files under the
    # library's folder, as listed in the wheel's own record of what it
    # installed. Compiled files are left out, as in bundled_files.
    installed_distribution = importlib.metadata.distribution(package_name)
    assert installed_distribution.version == locked_version(package_name), (
        f"{package_name} {installed_distribution.version} is installed, not the "
        "locked version; run the tests in the locked environment "
        "(uv sync --locked, then uv run --locked pytest)"
    )
    installed_files = {
        file_entry.as_posix(): Path(
            str(installed_distribution.locate_file(file_entry))
        ).read_bytes()
        for file_entry in installed_distribution.files or []
        if file_entry.parts[0] == import_name and "__pycache__" not in file_entry.parts
    }

    # Act: collect the bundled copy's files the same way.
    bundled = bundled_files(import_name)

    # Assert: the same set of files, each with the same bytes; comparing the
    # whole mappings catches a changed, missing, or extra file alike.
    assert sorted(bundled) == sorted(installed_files)
    assert bundled == installed_files


def test_script_when_run_with_no_installed_packages_unwraps_the_file(
    tmp_path: Path,
) -> None:
    """The script works in a Python where no library is installed at all.

    This is the whole reason for bundling. An AI assistant's sandbox, or a
    fresh machine, may have Python but none of the repository's libraries,
    and may have no network to install them. Before the libraries were
    bundled, the script refused to run there, saying markdown-it-py and marko
    were missing. This test failed before the change, for that reason.

    The script runs in a separate Python with -S, which keeps out every
    installed package, and -I, which also ignores PYTHONPATH and the user's
    own packages, so nothing but the standard library and the tool's own
    folder is available.

    Args:
        tmp_path: A fresh folder from pytest for the test file.
    """
    # Arrange: a file with one wrapped paragraph, the smallest input the tool
    # must change, so success can only mean the parser was found and used.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"first\nsecond\n")

    # Act: run the script with --write, in a Python that can see no installed
    # packages, as an assistant's bare sandbox would. LF endings are asked for
    # explicitly: the default, native, writes CRLF on Windows, which made the
    # expected bytes differ by operating system and failed this test there.
    completed = subprocess.run(  # noqa: S603 (fixed arguments, no shell)
        [
            sys.executable,
            "-I",
            "-S",
            str(SCRIPT_PATH),
            str(markdown_file),
            "--write",
            "--line-ending",
            "lf",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert: a clean exit and the paragraph joined; a missing-library refusal
    # would exit with 1 and leave the file as it was.
    assert completed.returncode == 0, completed.stderr
    assert markdown_file.read_bytes() == b"first second\n"


def test_script_when_another_markdown_it_py_is_installed_uses_the_bundled_one() -> None:
    """The tool always loads its bundled markdown-it-py, never an installed one.

    The bundled copy is pinned on purpose: markdown-it-py 4.2.0, which an
    environment outside the lock may well have, ends an HTML block early in
    a list item, and the tool's default mode relies on 4.3.0's fix, since it
    no longer re-reads every result with marko. If the script appended its
    vendor folder to the import path instead of putting it first, any
    installed copy would win, and the pin would mean nothing. This test
    failed before the change, when the script had no bundled copy and used
    the installed one.

    The test loads the script, in a separate Python whose installed packages
    are visible, and asks which markdown-it-py it ended up with. It proves
    the most where another copy really is installed, as in the locked
    environment, which installs markdown-it-py for mypy and for the
    byte-for-byte comparison above; where none is installed, it still shows
    the bundled copy is the one loaded.
    """
    # Arrange: a short program that loads the script as a module, as running
    # it would, makes the tool import its parser, then prints where Python
    # found markdown-it-py. It's run in a separate Python so this test process,
    # which already has the library imported, can't influence the answer. The
    # module is registered in sys.modules before it runs, as a normal import
    # does, because dataclasses looks a class's module up there.
    loader_program = (
        "import importlib.util, sys\n"
        f"specification = importlib.util.spec_from_file_location("
        f"'unwrap_markdown', {str(SCRIPT_PATH)!r})\n"
        "module = importlib.util.module_from_spec(specification)\n"
        "sys.modules['unwrap_markdown'] = module\n"
        "specification.loader.exec_module(module)\n"
        "module.create_markdown_parser()\n"
        "print(sys.modules['markdown_it'].__file__)\n"
    )

    # Act: run it with -I, which ignores PYTHONPATH and the user's packages but
    # keeps the installed packages, where another markdown-it-py may be found.
    completed = subprocess.run(  # noqa: S603 (fixed arguments, no shell)
        [sys.executable, "-I", "-c", loader_program],
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert: the library came from the vendor folder; an installed copy's
    # path would be somewhere in site-packages instead.
    assert completed.returncode == 0, completed.stderr
    loaded_from = Path(completed.stdout.strip()).resolve()
    assert loaded_from.is_relative_to(BUNDLED_FOLDER)
