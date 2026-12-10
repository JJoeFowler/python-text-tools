"""Tests for --check, the mode that lets an automated check refuse wrapped Markdown.

A dry run reports what would change, but always exits with code 0 when every
file could be read, so a CI job running it would pass even when files still
need unwrapping. --check is the mode such a job runs instead: it changes
nothing, lists the files that have lines to join, and exits with code 3 if any
does. The exit code is the whole contract here, because a workflow reads only
the exit code, never the printed report. Code 3 is separate from 1, which
means the tool couldn't process a path, so that "your documents need
unwrapping" and "the tool or a file is broken" are never confused.

Files are written and read as bytes, never as text, because Python's text mode
translates line endings on Windows, which would hide the differences one of
these tests depends on.
"""

import os
from pathlib import Path

import pytest
from unwrap_markdown import main

# A modification time far in the past, in nanoseconds since 1970: noon on
# January 1, 2001. Setting a file's time to this before a run, rather than
# reading its current time, makes "the time didn't change" a real check even
# on file systems that only record times to the nearest second or two.
OLD_MODIFICATION_TIME = 978_350_400 * 1_000_000_000


def test_main_with_check_when_a_file_needs_joins_returns_three_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file with lines to join fails the check, and is left exactly as it was.

    This is the case --check exists for: a pull request that adds a
    hard-wrapped paragraph must fail its CI job. Exit code 0 here would let the
    wrapped file through, which is what a plain dry run does today. The file
    must also be untouched, bytes and modification time alike, because a check
    that fixed files as it went would change a CI checkout behind the
    author's back, and the author's own commits are what should fix them.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: the smallest wrapped paragraph, two words split by one line
    # break, with its modification time set far in the past, so that both a
    # rewrite with different bytes and a rewrite with the same bytes would show.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")
    os.utime(markdown_file, ns=(OLD_MODIFICATION_TIME, OLD_MODIFICATION_TIME))

    # Act: run the real command line with --check alone, as a CI job would,
    # since the exit code the job sees is what's under test.
    exit_code = main([str(markdown_file), "--check"])

    # Assert: exit code 3, the file named in the report, and its bytes and
    # modification time unchanged, which rules out an implementation that
    # reports correctly but writes the fix anyway.
    assert exit_code == 3
    printed_output = capsys.readouterr().out
    assert f"Would unwrap 1 line break: {markdown_file}" in printed_output
    assert "Check failed: 1 file(s) need unwrapping." in printed_output
    assert markdown_file.read_bytes() == b"one\ntwo\n"
    assert markdown_file.stat().st_mtime_ns == OLD_MODIFICATION_TIME


def test_main_with_check_when_no_file_needs_joins_returns_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Documents that are already unwrapped pass the check with exit code 0.

    This is the positive control for the test above: a check that always
    returned 3 would pass that test and block every pull request. The input
    isn't a single line of prose but a document whose line breaks are all ones
    the tool must keep, a heading, list items, and a fenced code block, so the
    check is shown to fail only on joinable breaks, not on any line break.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a document with many line breaks, none of which may be joined:
    # a heading, two separate list items, and code inside a fence.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(
        b"# Title\n\nOne paragraph on one line.\n\n- first item\n- second item\n"
        b"\n```\ncode line one\ncode line two\n```\n"
    )

    # Act: run the real command line with --check, the way CI runs it.
    exit_code = main([str(markdown_file), "--check"])

    # Assert: exit code 0 and the passing summary, so the job succeeds and its
    # log says why.
    assert exit_code == 0
    assert "Check passed: no file needs unwrapping." in capsys.readouterr().out


def test_main_with_check_on_folder_lists_every_file_that_needs_joins(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every failing file is named, and the count covers them all.

    In CI, the job log is the only place an author learns which files to fix.
    A check that stopped at the first wrapped file, or that named only one,
    would send the author round the loop once per file. A clean file sits
    alongside them so the count can't be passed by counting every file.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a folder holding two wrapped files, one in a subfolder so the
    # recursive search is involved, and one file with nothing to join.
    (tmp_path / "docs").mkdir()
    first_wrapped_file = tmp_path / "first.md"
    second_wrapped_file = tmp_path / "docs" / "second.md"
    clean_file = tmp_path / "clean.md"
    first_wrapped_file.write_bytes(b"one\ntwo\n")
    second_wrapped_file.write_bytes(b"three\nfour\nfive\n")
    clean_file.write_bytes(b"already one line\n")

    # Act: check the whole folder, as a workflow checking a repository does.
    exit_code = main([str(tmp_path), "--check"])

    # Assert: exit code 3, both wrapped files named with their counts, the
    # clean one reported as needing nothing, and a summary counting two files.
    assert exit_code == 3
    printed_output = capsys.readouterr().out
    assert f"Would unwrap 1 line break: {first_wrapped_file}" in printed_output
    assert f"Would unwrap 2 line breaks: {second_wrapped_file}" in printed_output
    assert f"No changes needed: {clean_file}" in printed_output
    assert "Check failed: 2 file(s) need unwrapping." in printed_output


def test_main_with_check_when_only_line_endings_differ_returns_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file whose only difference is its line endings passes the check.

    The check is about hard-wrapped prose, not line endings. A repository's
    files are stored with LF, but Git can check them out with CRLF on
    Windows, so a check that counted line endings could pass in a Linux CI job
    and fail on a contributor's Windows machine for the same commit. Even when
    a line ending is asked for explicitly, which is the only way a file with
    nothing to join can still be reported as changing, the check must pass.

    Self-review of pull request 7: the test first checked only the exit code
    and the bytes, so it would also have passed if the file had never been
    reported as changing at all, for example if the Arrange step stopped
    producing a line-endings-only file. It now also asserts the
    line-endings-only report, so the case it claims to test is shown to
    happen. It passed before and after that change: it guards behavior that
    already worked.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a CRLF file with nothing to join, two separate paragraphs, so
    # its line endings are the only thing --line-ending lf would change.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"First paragraph.\r\n\r\nSecond paragraph.\r\n")

    # Act: check it with an explicit --line-ending lf, the one setting that
    # reports a file like this as changing at all.
    exit_code = main([str(markdown_file), "--check", "--line-ending", "lf"])

    # Assert: the file was reported as changing only in its line endings,
    # which proves the case under test happened, and yet the exit code is 0
    # and the file still has its CRLF endings, because --check counts only
    # joins and writes nothing even when line endings would change.
    printed_output = capsys.readouterr().out
    assert f"Would change line endings only: {markdown_file}" in printed_output
    assert exit_code == 0
    assert (
        markdown_file.read_bytes() == b"First paragraph.\r\n\r\nSecond paragraph.\r\n"
    )


def test_main_with_check_when_a_path_is_skipped_returns_one_not_three(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A path that can't be processed outranks files that need unwrapping.

    Exit code 3 says the check ran over everything and found wrapped files. If
    a path couldn't be read, the check didn't cover it, and the result is
    incomplete, so the run reports the failure, code 1, as every other mode
    does. Otherwise a broken path would be hidden behind an ordinary "needs
    unwrapping" result, and fixing the wrapped files would leave the job
    passing with a file it never looked at.

    Self-review of pull request 7: the test first checked only the exit code,
    so it couldn't show that the wrapped file was actually found, which is
    what makes 3 a real alternative here, or that the closing line names both
    failures. It now asserts both. The closing-line assertion failed before
    the fix for Copilot's finding on that line, which printed only "Check
    failed: 1 file(s) need unwrapping.", and passes after it.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: one wrapped file, which on its own would give code 3, and a
    # path that doesn't exist, which on its own would give code 1.
    wrapped_file = tmp_path / "notes.md"
    wrapped_file.write_bytes(b"one\ntwo\n")
    missing_file = tmp_path / "missing.md"

    # Act: check both in one run, so the two results have to be combined.
    exit_code = main([str(wrapped_file), str(missing_file), "--check"])

    # Assert: the wrapped file was found and reported, so 3 was a real
    # possibility; yet the exit code is 1, and the closing line names both
    # failures, the skipped path first, so it agrees with that exit code.
    printed_output = capsys.readouterr().out
    assert f"Would unwrap 1 line break: {wrapped_file}" in printed_output
    assert exit_code == 1
    assert (
        "Check failed: 1 path(s) couldn't be processed and 1 file(s) need "
        "unwrapping. No files were changed." in printed_output
    )


def test_main_with_check_when_only_a_skipped_path_fails_reports_check_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A skipped path makes the closing line say the check failed, not passed.

    Copilot's review of pull request 7, comment on unwrap_markdown.py: with a
    skipped path and no file needing joins, the closing line said "Check
    passed" while the run exited with code 1. A CI log would then claim
    success above a failed step, and a reader skimming the log, rather than
    the exit code, would trust the wrong one. The closing line must agree with
    the exit code. This test breaks on that output: "Check passed: no file
    needs unwrapping." printed alongside exit code 1.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: one clean file, so nothing needs joins and only the skipped
    # path can make the check fail, and a path that doesn't exist, which is
    # skipped.
    clean_file = tmp_path / "clean.md"
    clean_file.write_bytes(b"already one line\n")
    missing_file = tmp_path / "missing.md"

    # Act: check both in one run, as a workflow given a stale path would.
    exit_code = main([str(clean_file), str(missing_file), "--check"])

    # Assert: exit code 1, a closing line that says the check failed because
    # of the skipped path, and no "Check passed" anywhere, which rules out an
    # implementation that only counts files needing joins.
    assert exit_code == 1
    printed_output = capsys.readouterr().out
    assert "Check failed: 1 path(s) couldn't be processed." in printed_output
    assert "Check passed" not in printed_output


def test_main_with_check_and_write_exits_with_two_before_touching_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Asking to check and to write in the same run is a command-line error.

    The two options contradict each other: --check promises that nothing is
    written, and --write asks for exactly that. Quietly letting either one win
    would break a promise the user was relying on, so the command line is
    rejected with argparse's usage-error code before any file is opened.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a wrapped file, so that if --write won, the file would change.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    # Act and Assert: combined, because pytest.raises has to wrap the call;
    # argparse reports a usage error by raising SystemExit, not by returning.
    with pytest.raises(SystemExit) as exit_information:
        main([str(markdown_file), "--check", "--write"])

    # Assert: the usage-error code, argparse's message that the two options
    # conflict, rather than any other usage error such as an unknown option,
    # and the file untouched, which shows the refusal came before processing.
    assert exit_information.value.code == 2
    error_output = capsys.readouterr().err
    assert "not allowed with argument" in error_output
    assert markdown_file.read_bytes() == b"one\ntwo\n"
