"""Tests for what happens around the joining: line endings, files, and the command line.

The joining rules decide which line breaks go. These tests check everything
that decides whether the user can trust what happens to their files: which
line endings are written, that a dry run never writes, that a write can't
destroy a file, which files are found, and what the exit code tells a calling
script. The regressions found in review are in test_unwrap_markdown_safety.py
and test_unwrap_markdown_file_safety.py.

Files are written and read as bytes throughout, never as text, because
Python's text mode translates line endings on Windows, which would hide exactly
the differences these tests exist to catch.
"""

import os
import sys
import types
from pathlib import Path

import pytest
import unwrap_markdown
from unwrap_markdown import (
    FileChangedDuringRunError,
    FileOutcome,
    main,
    process_file,
    replace_file_safely,
    unwrap_text,
)

# A modification time far in the past, in nanoseconds since 1970: noon on
# January 1, 2001. Setting a file's time to this before a test, rather than
# reading its current time, makes "the time didn't change" a real check even
# on file systems that only record times to the nearest second or two.
OLD_MODIFICATION_TIME = 978_350_400 * 1_000_000_000


def names_in_folder(folder: Path) -> list[str]:
    """Return the sorted names of everything directly inside a folder.

    Used to prove that no temporary file was left behind next to the file
    being replaced: a leftover would show up as an extra hidden name.

    Args:
        folder: The folder to list.

    Returns:
        The names of its files and subfolders, sorted alphabetically.

    Raises:
        OSError: If the folder can't be listed, which fails the calling test.
    """
    return sorted(path.name for path in folder.iterdir())


def forbid_replacing_files(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make any attempt to replace a file fail the test immediately.

    Comparing a file's bytes afterward can't show that it was never rewritten
    with the same bytes. Replacing the write function with one that fails
    proves the tool didn't even try.

    Args:
        monkeypatch: pytest's tool for temporarily replacing a function.
    """

    def replace_file_safely_must_not_be_called(*arguments: object) -> None:
        """Fail the test if the tool tries to replace a file.

        Args:
            *arguments: Whatever the tool passed; deliberately unused.

        Raises:
            AssertionError: Always, naming the forbidden call.
        """
        raise AssertionError("replace_file_safely was called")

    monkeypatch.setattr(
        unwrap_markdown, "replace_file_safely", replace_file_safely_must_not_be_called
    )


def test_unwrap_text_with_native_ending_and_nothing_to_join_keeps_crlf() -> None:
    """With "native", a file with nothing to join keeps its own line endings.

    "native" means this system's ending, LF on Linux. Without this rule,
    running the tool on Linux over a folder of Windows files would convert
    every one of them to LF, even those with no wrapped lines, and the user
    would get a huge diff that has nothing to do with unwrapping.
    """
    # Arrange: CRLF text, as Windows editors write, made of two one-line
    # paragraphs, so there is nothing to join and only the ending could change.
    original_text = "one\r\n\r\ntwo\r\n"

    # Act: unwrap with the default "native" choice, which on Linux, where the
    # tests usually run, is LF, different from the text's own endings.
    result = unwrap_text(original_text, "native", False)

    # Assert: the text came back exactly as given, CRLF endings and all, and
    # nothing was joined.
    assert result.new_text == original_text
    assert result.line_breaks_removed == 0


def test_unwrap_text_with_explicit_ending_and_nothing_to_join_converts() -> None:
    """An explicit "lf" or "crlf" converts every file, even with nothing to join.

    Asking for a particular ending is how a user normalizes a mixed folder.
    If the tool only converted files it also joined, some files would be left
    with the old endings, and the user's request would be half done.
    """
    # Arrange: the same CRLF text with nothing to join, so any change must
    # come from the requested ending alone.
    original_text = "one\r\n\r\ntwo\r\n"

    # Act: ask for LF explicitly, as a user normalizing their files would.
    result = unwrap_text(original_text, "lf", False)

    # Assert: every CRLF became LF, the blank line is still there, and the
    # count shows no joins, because converting isn't joining.
    assert result.new_text == "one\n\ntwo\n"
    assert result.line_breaks_removed == 0


def test_unwrap_text_with_mixed_endings_joins_and_writes_one_ending() -> None:
    """LF and CRLF lines are read alike, and the output uses one ending throughout.

    Files edited on more than one system often mix the two. The tool must not
    treat a CRLF as text, which would stop a join, or leave the mix in the
    output, which would make every later diff noisy.
    """
    # Arrange: a paragraph whose three lines end in CRLF, LF, and CRLF, then a
    # blank line and a second paragraph ending in LF, so every combination of
    # endings meets at a join or a kept line break.
    original_text = "one\r\ntwo\nthree\r\n\r\nfour\n"

    # Act: unwrap asking for CRLF, so every surviving ending must be CRLF.
    result = unwrap_text(original_text, "crlf", False)

    # Assert: the paragraph was joined across the mixed endings, and the
    # blank line and both remaining line endings are CRLF.
    assert result.new_text == "one two three\r\n\r\nfour\r\n"


def test_unwrap_text_with_native_ending_and_lines_joined_uses_system_ending() -> None:
    """Once a file changes anyway, "native" writes this system's own ending.

    This is the other half of the native rule: leaving a file's endings alone
    applies only when nothing changes. A file that is being rewritten anyway
    gets the endings the user's system expects.
    """
    # Arrange: an LF paragraph that will be joined, so the file changes.
    original_text = "one\ntwo\n"

    # Act: unwrap with the default "native" choice.
    result = unwrap_text(original_text, "native", False)

    # Assert: the result ends with this system's ending, os.linesep, which is
    # "\n" on Linux and macOS and "\r\n" on Windows, so the expectation is
    # right wherever the test runs.
    assert result.new_text == "one two" + os.linesep


def test_unwrap_text_without_final_newline_adds_none() -> None:
    """A file that ended without a newline still ends without one.

    The input has to change anyway, to remove the wrapped line break. Adding a
    final newline would be a second, unrelated edit the user didn't ask for,
    and the diff would show it as a change. The internal line break and the
    end of the file are different things, and the tool must keep them apart.
    """
    # Arrange: the smallest wrapped paragraph, two words split by one line
    # break, with no newline after the last word.
    original_text = "one\ntwo"

    # Act: unwrap with LF output, so the tool has to rebuild the text from
    # its lines and decide whether to end it with a newline.
    result = unwrap_text(original_text, "lf", False)

    # Assert: the words were joined and the text still ends right after the
    # last word.
    assert result.new_text == "one two"


def test_unwrap_text_with_final_newline_keeps_it() -> None:
    """A file that ended with a newline still ends with exactly one.

    The final newline is a different thing from the line breaks being joined:
    it ends the file. Removing it, or doubling it, would change the file in a
    way that shows up in every diff, and many tools warn about a missing one.
    """
    # Arrange: the same two-word paragraph, now with a final newline, so the
    # final line break and the one being joined can be told apart.
    original_text = "one\ntwo\n"

    # Act: unwrap with LF output.
    result = unwrap_text(original_text, "lf", False)

    # Assert: the inner line break became a space, and exactly one newline
    # still ends the text.
    assert result.new_text == "one two\n"


def test_unwrap_text_when_text_is_empty_returns_empty_text() -> None:
    """An empty file stays empty, rather than gaining a newline.

    Empty files are common placeholders. Rebuilding text from an empty list of
    lines is exactly where an off-by-one would add a stray newline, and the
    tool would then rewrite every placeholder in a folder.
    """
    # Arrange: no characters at all, which is different from a file holding
    # one empty line.
    original_text = ""

    # Act: unwrap asking for LF, the case where a careless rebuild would add
    # an ending.
    result = unwrap_text(original_text, "lf", False)

    # Assert: still empty, with nothing joined.
    assert result.new_text == ""
    assert result.line_breaks_removed == 0


def test_process_file_in_dry_run_leaves_file_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dry run must never modify a file, even when it would unwrap lines.

    The dry run is the user's safety net: they run it first to see what would
    change before trusting the tool with --write. If it ever wrote, even once,
    that review step would be meaningless.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
    """
    # Arrange: a file with a wrapped paragraph, so there's something the tool
    # would change; an old timestamp, so a rewrite would be visible; and the
    # write function replaced by one that fails, to catch even an attempt.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")
    os.utime(markdown_file, ns=(OLD_MODIFICATION_TIME, OLD_MODIFICATION_TIME))
    forbid_replacing_files(monkeypatch)

    # Act: process it without writing, as a user's first, cautious run would.
    report = process_file(markdown_file, "lf", False, write_changes=False)

    # Assert: the change is reported, but the bytes and the old timestamp are
    # untouched, no temporary file appeared, and the write function was never
    # called, or the test would already have failed.
    assert report.outcome is FileOutcome.UNWRAPPED
    assert markdown_file.read_bytes() == b"one\ntwo\n"
    assert markdown_file.stat().st_mtime_ns == OLD_MODIFICATION_TIME
    assert names_in_folder(tmp_path) == ["notes.md"]


def test_process_file_with_write_replaces_file_and_leaves_no_temporary_file(
    tmp_path: Path,
) -> None:
    """Writing replaces the file's contents and cleans up after itself.

    The write goes through a hidden temporary file. If that file were left
    behind, every run would litter the user's folders with debris, and a
    later run might trip over it.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: a file with a wrapped paragraph, alone in its folder, so any
    # leftover file would be easy to spot.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    # Act: process it with writing allowed, which goes through the real
    # temporary-file-and-swap path.
    report = process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: the file holds the joined text under its original name, and the
    # folder holds nothing else, so the temporary file is gone.
    assert report.outcome is FileOutcome.UNWRAPPED
    assert markdown_file.read_bytes() == b"one two\n"
    assert names_in_folder(tmp_path) == ["notes.md"]


def test_process_file_with_write_and_nothing_to_change_does_not_rewrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that needs no change is never rewritten, even with --write.

    Rewriting it with identical bytes would still change its timestamp, which
    makes backup and sync tools think it was edited, and a folder of already
    unwrapped notes would be "changed" on every run.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
    """
    # Arrange: a file with nothing to join, an old timestamp, and the write
    # function replaced by one that fails, so even an attempt to rewrite the
    # file with the same bytes is caught.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"already one line\n")
    os.utime(markdown_file, ns=(OLD_MODIFICATION_TIME, OLD_MODIFICATION_TIME))
    forbid_replacing_files(monkeypatch)

    # Act: process it with writing allowed and native endings, so neither a
    # join nor a conversion gives the tool a reason to write.
    report = process_file(markdown_file, "native", False, write_changes=True)

    # Assert: reported as unchanged, with the old timestamp intact, and the
    # write function was never called.
    assert report.outcome is FileOutcome.UNCHANGED
    assert markdown_file.stat().st_mtime_ns == OLD_MODIFICATION_TIME


def test_process_file_when_file_starts_with_byte_order_mark_keeps_it(
    tmp_path: Path,
) -> None:
    """A UTF-8 byte-order mark at the start of a file survives being rewritten.

    Some Windows editors put these three invisible bytes at the start of a
    file. Dropping them would be an unrequested change, and keeping them in
    the text while unwrapping would make the first line look different.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: a file beginning with the three bytes of the UTF-8 mark,
    # followed by a wrapped paragraph, so the file is rewritten.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"\xef\xbb\xbfone\ntwo\n")

    # Act: process it with writing allowed, so the mark has to be taken off
    # for unwrapping and put back for writing.
    process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: exactly one mark is still first, followed by the joined text.
    assert markdown_file.read_bytes() == b"\xef\xbb\xbfone two\n"


def test_process_file_when_file_is_not_utf8_skips_it_untouched(tmp_path: Path) -> None:
    """A file that isn't valid UTF-8 is skipped, never guessed at or rewritten.

    Guessing an encoding wrong and writing the file back would turn every
    accented letter into garbage, permanently. Refusing is the only safe
    choice for a tool that rewrites files.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: "café" saved as Latin-1, an old Windows encoding, where é is
    # the single byte 0xE9, which isn't valid UTF-8 on its own; the lines are
    # wrapped, so only the encoding check stops a rewrite.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"caf\xe9\nmenu\n")

    # Act: process it with writing allowed.
    report = process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: skipped with a reason naming the encoding, and every byte left
    # as it was.
    assert report.outcome is FileOutcome.SKIPPED
    assert "UTF-8" in report.problem_description
    assert markdown_file.read_bytes() == b"caf\xe9\nmenu\n"


def test_replace_file_safely_when_file_changed_since_read_refuses(
    tmp_path: Path,
) -> None:
    """Someone else's edit, made after the file was read, is never overwritten.

    The tool may run over hundreds of files while the user keeps editing.
    Overwriting a file that changed after it was read would silently throw
    away that edit.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: the file on disk holds different bytes from the ones the tool
    # is told it read, as if an editor saved it while the tool was running.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"edited by someone else\n")

    # Act and Assert: combined, because pytest.raises has to wrap the call.
    # The replacement must raise FileChangedDuringRunError, because the
    # contents no longer match what was read.
    with pytest.raises(FileChangedDuringRunError):
        status = markdown_file.lstat()
        replace_file_safely(
            markdown_file,
            b"what was read\n",
            (status.st_dev, status.st_ino),
            b"new\n",
        )

    # Assert: the other edit survived, and no temporary file was left behind.
    assert markdown_file.read_bytes() == b"edited by someone else\n"
    assert names_in_folder(tmp_path) == ["notes.md"]


def test_process_file_when_final_swap_fails_keeps_original_and_skips(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the operating system refuses the final swap, the original survives.

    This is the reason for writing through a temporary file: a failure at the
    last moment leaves the user's file exactly as it was, instead of half
    written.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
    """
    # Arrange: a file with something to unwrap, and Path.replace, the swap
    # step, replaced by one that always fails, as it can on Windows when
    # another program has the file open. Everything before the swap runs for
    # real.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    def failing_replace(self: Path, target: Path) -> Path:
        """Simulate the operating system refusing the swap.

        Args:
            self: The temporary file that would have been moved.
            target: The file it would have replaced; deliberately unused.

        Raises:
            PermissionError: Always, with error number 13, "permission denied".
        """
        raise PermissionError(13, "simulated failure")

    monkeypatch.setattr(Path, "replace", failing_replace)

    # Act: process the file with writing allowed, so the failing swap is
    # reached after the temporary file has been fully written.
    report = process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: reported as skipped with the write problem, the original bytes
    # are intact, and the temporary file was cleaned up.
    assert report.outcome is FileOutcome.SKIPPED
    assert "couldn't be written" in report.problem_description
    assert markdown_file.read_bytes() == b"one\ntwo\n"
    assert names_in_folder(tmp_path) == ["notes.md"]


def test_main_when_given_folder_unwraps_only_visible_markdown_files(
    tmp_path: Path,
) -> None:
    """A folder search changes only visible Markdown files.

    Hidden folders such as .git must be skipped: Git keeps its own files
    there, and rewriting them would damage the repository. Files that aren't
    Markdown must be left alone, because the joining rules mean nothing there.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: the same wrapped text in three places: a Markdown file in a
    # subfolder, a Markdown file inside a hidden folder, and a text file, so
    # only their location and type tell them apart.
    (tmp_path / "docs").mkdir()
    (tmp_path / ".git").mkdir()
    (tmp_path / "docs" / "guide.md").write_bytes(b"one\ntwo\n")
    (tmp_path / ".git" / "hidden.md").write_bytes(b"one\ntwo\n")
    (tmp_path / "notes.txt").write_bytes(b"one\ntwo\n")

    # Act: run the command line on the folder, with writing allowed, so the
    # search and the writing are both under test.
    exit_code = main([str(tmp_path), "--write", "--line-ending", "lf"])

    # Assert: success, only the visible Markdown file was unwrapped, and the
    # other two are byte for byte as they were.
    assert exit_code == 0
    assert (tmp_path / "docs" / "guide.md").read_bytes() == b"one two\n"
    assert (tmp_path / ".git" / "hidden.md").read_bytes() == b"one\ntwo\n"
    assert (tmp_path / "notes.txt").read_bytes() == b"one\ntwo\n"


def test_main_when_given_symbolic_link_skips_it_and_returns_one(
    tmp_path: Path,
) -> None:
    """A symbolic link is skipped, so the file it points to is never changed.

    A link can point anywhere, including outside the folder the user meant to
    change, so following it could rewrite a file they never named.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: a wrapped Markdown file and a link to it. Windows allows links
    # only with extra permissions, so the test is skipped where it can't run.
    real_file = tmp_path / "real.md"
    real_file.write_bytes(b"one\ntwo\n")
    link_file = tmp_path / "link.md"
    try:
        link_file.symlink_to(real_file)
    except OSError:
        pytest.skip("creating symbolic links isn't permitted here")

    # Act: name the link itself on the command line, with writing allowed, so
    # the tool, not the test, has to refuse it.
    exit_code = main([str(link_file), "--write"])

    # Assert: exit code 1 reports a skipped path, and the real file is intact.
    assert exit_code == 1
    assert real_file.read_bytes() == b"one\ntwo\n"


def test_main_when_every_file_is_processed_returns_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit code 0 means every path given was processed.

    Scripts and CI jobs that run the tool rely on the exit code, not the
    printed report, to know whether everything went through.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: one readable UTF-8 Markdown file with a wrapped paragraph, so
    # the run has a real file to process and something to report.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    # Act: a dry run through the real command line, so the exit code and the
    # printed wording are both the ones a user sees, and the file is unchanged.
    exit_code = main([str(markdown_file)])

    # Assert: exit code 0, and the report says, in dry-run wording, what
    # would be done to the file.
    assert exit_code == 0
    assert f"Would unwrap 1 line break: {markdown_file}" in capsys.readouterr().out


def test_main_when_path_does_not_exist_returns_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit code 1 means a path was skipped, so a calling script can tell.

    A mistyped path should never look like success. The exit code separates
    it both from a clean run, 0, and from a wrong command line, 2.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a path in the empty temporary folder, which nothing has created.
    missing_path = tmp_path / "missing.md"

    # Act: run the real command line on the missing path, since the exit code
    # a calling script sees is what this test is about, not a helper's report.
    exit_code = main([str(missing_path)])

    # Assert: exit code 1, and the error output names the path and the reason.
    assert exit_code == 1
    assert f"Skipped, doesn't exist: {missing_path}" in capsys.readouterr().err


def test_main_when_named_file_is_not_markdown_skips_it_and_returns_one(
    tmp_path: Path,
) -> None:
    """A file named directly must still end in .md or .markdown to be processed.

    Naming a file is not permission to apply Markdown rules to it: a Python
    file or a text file joined as if it were Markdown would be ruined.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: a real text file with wrapped lines, so only its extension
    # stops it from being unwrapped.
    text_file = tmp_path / "notes.txt"
    text_file.write_bytes(b"one\ntwo\n")

    # Act: name it on the command line with writing allowed.
    exit_code = main([str(text_file), "--write"])

    # Assert: skipped, reported with exit code 1, and left byte for byte alone.
    assert exit_code == 1
    assert text_file.read_bytes() == b"one\ntwo\n"


def test_main_when_no_paths_are_given_exits_with_two(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Exit code 2 means the command line itself was wrong.

    This must happen before any file is looked at, and be distinguishable from
    a skipped file, so a script can tell "you called me wrong" from "a file
    had a problem".

    Args:
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: an empty command line, which is missing the required paths.
    empty_command_line: list[str] = []

    # Act and Assert: combined, because pytest.raises has to wrap the call.
    # argparse reports a usage error by raising SystemExit, not by returning.
    with pytest.raises(SystemExit) as exit_information:
        main(empty_command_line)

    # Assert: the exit code is 2, argparse's code for a usage error, and the
    # usage message went to standard error.
    assert exit_information.value.code == 2
    assert "usage:" in capsys.readouterr().err


# Each case is a library the run needs that can't be imported, with the option
# that makes the run need it and the words the message must contain to tell
# the user how to fix it.
@pytest.mark.parametrize(
    ("missing_library", "extra_options", "expected_phrases"),
    [
        # markdown-it-py is bundled in unwrap-markdown/vendor/, so it can only
        # be missing if that folder is: the fix is restoring it, not
        # installing anything.
        pytest.param(
            "markdown_it",
            [],
            ["markdown-it-py", "unwrap-markdown/vendor"],
            id="bundled-markdown-it-py",
        ),
        # marko is needed only for --verify-with-marko, and isn't bundled: the fix
        # is the locked environment, or leaving the option off.
        pytest.param(
            "marko",
            ["--verify-with-marko"],
            ["marko", "--verify-with-marko", "uv sync --locked"],
            id="marko-for-verify-with-marko",
        ),
    ],
)
def test_main_when_needed_library_is_missing_exits_one_and_touches_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    missing_library: str,
    extra_options: list[str],
    expected_phrases: list[str],
) -> None:
    """Without a library the run needs, the tool says how to fix it and stops.

    The tool never installs anything itself. Someone running the script, or
    an AI assistant running it in a sandbox, should get one clear sentence
    saying what's missing and what to do, exit code 1, and no file touched,
    not a traceback partway through a folder. The original check was written
    test first and failed before it existed. This version was changed, and
    failed again, when markdown-it-py became bundled (so the advice for it
    is to restore the vendor folder) and marko became needed only for
    --verify-with-marko (so the option is what makes it required).

    Args:
        tmp_path: A fresh folder from pytest for the test file.
        monkeypatch: pytest's fixture for hiding the library from import.
        capsys: pytest's fixture for reading what the tool printed.
        missing_library: The import name of the library to hide.
        extra_options: The options that make this run need the library.
        expected_phrases: Words the error message must contain.
    """
    # Arrange: a file with a wrapped paragraph, so it would be changed if the
    # tool ran, and the library hidden: a None entry in sys.modules makes
    # importing it raise ImportError, just as if it weren't there at all.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"first\nsecond\n")
    monkeypatch.setitem(sys.modules, missing_library, None)

    # Act: run the command line with --write, the most dangerous mode, so a
    # check that came too late would show up as a changed file, plus whatever
    # options make this library necessary.
    exit_code = main([str(markdown_file), "--write", *extra_options])

    # Assert: exit code 1, a message naming the library and the way to fix
    # it, and the file's bytes untouched.
    assert exit_code == 1
    error_output = capsys.readouterr().err
    for expected_phrase in expected_phrases:
        assert expected_phrase in error_output
    assert markdown_file.read_bytes() == b"first\nsecond\n"


def test_main_when_markdown_it_py_is_not_the_bundled_copy_exits_one_and_touches_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The tool refuses to run on any markdown-it-py but its bundled copy.

    Found in the review of the change that bundled markdown-it-py (finding
    1): if the vendor folder is missing, as when only unwrap_markdown.py is
    copied somewhere, Python silently imports whatever markdown-it-py is
    installed instead, possibly 4.2.0, which ends an HTML block early in a
    list item. The default run relies on the bundled 4.3.0's fix, so a run on
    another copy could change a document, while the README promises the
    bundled copy is always used. This test breaks on the old behavior, exit
    code 0 with the file joined, and was run and seen to fail before the
    fix.

    Args:
        tmp_path: A fresh folder from pytest for the test file.
        monkeypatch: pytest's fixture for pointing the tool at another folder.
        capsys: pytest's fixture for reading what the tool printed.
    """
    # Arrange: a wrapped paragraph that a run would change, and the tool told
    # that its bundled copy lives in an empty folder elsewhere, so the
    # markdown-it-py this test process has imported, the real bundled copy,
    # stands in for a copy found somewhere else. Moving the folder setting,
    # rather than the library, leaves the import machinery exactly as a real
    # run sees it.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"first\nsecond\n")
    elsewhere = tmp_path / "not-the-vendor-folder"
    elsewhere.mkdir()
    monkeypatch.setattr(unwrap_markdown, "BUNDLED_LIBRARIES_FOLDER", elsewhere)

    # Act: run with --write, the most dangerous mode, so a refusal that came
    # too late would show up as a changed file.
    exit_code = main([str(markdown_file), "--write"])

    # Assert: exit code 1, a message saying the copy found isn't the bundled
    # one, and the file's bytes untouched; the old behavior was exit code 0
    # with the paragraph joined.
    assert exit_code == 1
    error_output = capsys.readouterr().err
    assert "isn't its bundled copy" in error_output
    assert markdown_file.read_bytes() == b"first\nsecond\n"


def test_main_when_mdurl_is_not_the_bundled_copy_exits_one_and_touches_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The tool refuses to run when mdurl isn't its bundled copy either.

    Found in Copilot's review of pull request #3 (second comment): the check
    above looked only at markdown-it-py's file, but markdown-it-py imports
    mdurl by its ordinary name. If a program has already imported another
    mdurl before loading the tool, Python reuses that module, and putting the
    vendor folder first can't replace it, so the bundled parser would run on
    an unpinned mdurl while the README promises the pinned pair. The tool
    must check mdurl's file as well, and stop before touching any file. This
    test breaks on the old behavior, exit code 0 with the paragraph joined,
    and was run and seen to fail before the fix.

    Args:
        tmp_path: A fresh folder from pytest for the test file and the
            stand-in library's file.
        monkeypatch: pytest's fixture for putting the stand-in mdurl in
            sys.modules, and taking it out again after the test.
        capsys: pytest's fixture for reading what the tool printed.
    """
    # Arrange: a wrapped paragraph that a run would change, and a stand-in
    # mdurl, whose file lies outside the vendor folder, already registered in
    # sys.modules, exactly as an earlier import by a host program would leave
    # it. markdown-it-py is left as the genuine bundled copy, so the mdurl
    # check is the only one that can refuse this run; the parser keeps working
    # through the functions it already imported, which is why the old code
    # went ahead and joined the paragraph.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"first\nsecond\n")
    other_mdurl = types.ModuleType("mdurl")
    other_mdurl.__file__ = str(tmp_path / "site-packages" / "mdurl" / "__init__.py")
    monkeypatch.setitem(sys.modules, "mdurl", other_mdurl)

    # Act: run with --write, the most dangerous mode, so a refusal that came
    # too late would show up as a changed file.
    exit_code = main([str(markdown_file), "--write"])

    # Assert: exit code 1, a message naming mdurl and saying the copy found
    # isn't the bundled one, and the file's bytes untouched; the old behavior
    # was exit code 0 with the paragraph joined.
    assert exit_code == 1
    error_output = capsys.readouterr().err
    assert "mdurl" in error_output
    assert "isn't its bundled copy" in error_output
    assert markdown_file.read_bytes() == b"first\nsecond\n"


def test_main_when_marko_is_missing_without_verify_with_marko_still_unwraps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An ordinary run doesn't need marko, so its absence changes nothing.

    marko used to re-read every result, so the tool refused to run without
    it. Most places the tool runs, including AI assistants' sandboxes, don't
    have it, and the refusal led one assistant to write its own replacement
    for the tool instead. The default run now relies on the bundled, pinned
    markdown-it-py alone, and marko is needed only for --verify-with-marko. This
    test is the positive control for the refusal test above: hiding marko
    must stop only the runs that asked for it. It failed before the change,
    when the run exited with code 1.

    Args:
        tmp_path: A fresh folder from pytest for the test file.
        monkeypatch: pytest's fixture for hiding marko from import.
    """
    # Arrange: a wrapped paragraph, and marko hidden from import exactly as in
    # the test above, so the only difference between the two is the option.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"first\nsecond\n")
    monkeypatch.setitem(sys.modules, "marko", None)

    # Act: run with --write and without --verify-with-marko, as everyday use does,
    # with LF endings requested so the expected bytes are the same on every
    # operating system.
    exit_code = main([str(markdown_file), "--write", "--line-ending", "lf"])

    # Assert: a clean exit, and the paragraph joined on disk, which shows the
    # run went all the way through without marko.
    assert exit_code == 0
    assert markdown_file.read_bytes() == b"first second\n"


def test_main_when_parser_library_is_missing_still_shows_help(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """--help works without the parser libraries.

    Help is how someone finds out what the tool needs, so it mustn't itself
    need the libraries. The check for them has to come after the command
    line is read, and --help exits during that.
    """
    # Arrange: hide markdown-it-py from import, as in the test above.
    monkeypatch.setitem(sys.modules, "markdown_it", None)

    # Act and Assert: --help exits with code 0, as argparse does.
    with pytest.raises(SystemExit) as exit_information:
        main(["--help"])
    assert exit_information.value.code == 0

    # Assert: the usage text was printed.
    assert "usage:" in capsys.readouterr().out
