"""Regression tests for the file-handling problems found in independent review.

The tool rewrites users' files, so where it is allowed to write matters as
much as what it writes. Review found ways it could reach a file the user
didn't name, silently skip part of a folder, hang on a special file, process
one file twice, hide the real error behind a cleanup error, show a misleading
preview, and lose its report of files already written when interrupted. Each
test below was written, and seen to fail, before the code was fixed.

Files are written and read as bytes, never as text, because Python's text mode
translates line endings on Windows, which would hide changes these tests check.
"""

import os
import sys
from pathlib import Path

import pytest
import unwrap_markdown
from unwrap_markdown import (
    FileOutcome,
    find_markdown_files,
    main,
    process_file,
    replace_file_safely,
)


def create_symbolic_link(link_path: Path, target_path: Path) -> None:
    """Create a symbolic link for a test, or skip the test where that's not allowed.

    Windows lets ordinary users create symbolic links only in Developer Mode,
    so a test that needs one is skipped there rather than failing for a reason
    that has nothing to do with the tool.

    Args:
        link_path: Where to create the link.
        target_path: What the link points to.
    """
    try:
        link_path.symlink_to(target_path, target_is_directory=target_path.is_dir())
    except OSError:
        pytest.skip("creating symbolic links isn't permitted here")


def test_main_when_named_path_goes_through_linked_folder_skips_it(
    tmp_path: Path,
) -> None:
    """A file reached through a symbolic link to a folder is never written.

    The link check used to look only at the last part of the path, so
    "linked-folder/notes.md" passed it, and the tool wrote to wherever the link
    pointed, which could be outside the folder the user meant to change.
    """
    # Arrange: a real folder holding a wrapped Markdown file, and a link to
    # that folder, so the file can be named through the link.
    real_folder = tmp_path / "real-folder"
    real_folder.mkdir()
    real_file = real_folder / "notes.md"
    real_file.write_bytes(b"one\ntwo\n")
    linked_folder = tmp_path / "linked-folder"
    create_symbolic_link(linked_folder, real_folder)

    # Act: name the file through the link, with writing allowed, so only the
    # link check stands between the tool and the file.
    exit_code = main([str(linked_folder / "notes.md"), "--write"])

    # Assert: exit code 1 reports the skip, and the real file is unchanged.
    assert exit_code == 1
    assert real_file.read_bytes() == b"one\ntwo\n"


def test_find_markdown_files_when_folder_holds_linked_folder_reports_it_skipped(
    tmp_path: Path,
) -> None:
    """A link to a folder, met during a search, is reported, not silently dropped.

    Links aren't followed, which is right, but they used to vanish from the
    report entirely, so a user couldn't tell that part of their notes had been
    left out.
    """
    # Arrange: a searched folder containing a link to another folder of notes.
    other_folder = tmp_path / "other"
    other_folder.mkdir()
    (other_folder / "notes.md").write_bytes(b"one\ntwo\n")
    searched_folder = tmp_path / "searched"
    searched_folder.mkdir()
    create_symbolic_link(searched_folder / "linked", other_folder)

    # Act: search the folder for Markdown files.
    markdown_files, skipped_reports = find_markdown_files([searched_folder])

    # Assert: nothing was selected through the link, and the link itself is
    # reported as skipped, with its path, so the user can see it.
    assert markdown_files == []
    assert [report.file_path for report in skipped_reports] == [
        searched_folder / "linked"
    ]


def test_find_markdown_files_when_subfolder_cannot_be_read_reports_it_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A subfolder that can't be read is reported, not silently left out.

    Python's folder walk ignores errors unless asked to report them, so an
    unreadable subfolder used to disappear, and the run still reported
    success, exit code 0, with files never checked.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
    """
    # Arrange: a folder with a readable file and a subfolder. Reading the
    # subfolder is made to fail by replacing os.scandir, which the folder walk
    # uses, because tests run as an administrator can't be refused by
    # permissions.
    (tmp_path / "readable.md").write_bytes(b"one\n")
    locked_folder = tmp_path / "locked"
    locked_folder.mkdir()
    real_scandir = os.scandir

    def scandir_refusing_locked_folder(path: object = ".") -> object:
        """Read folders as usual, except the locked one, which raises.

        Args:
            path: The folder being read.

        Returns:
            What os.scandir returns, for any other folder.

        Raises:
            PermissionError: For the locked folder, as the system would.
        """
        if Path(str(path)) == locked_folder:
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path)  # type: ignore[call-overload]

    monkeypatch.setattr(os, "scandir", scandir_refusing_locked_folder)

    # Act: search the top folder.
    markdown_files, skipped_reports = find_markdown_files([tmp_path])

    # Assert: the readable file was still found, and the locked folder is
    # reported as skipped rather than silently missing.
    assert markdown_files == [tmp_path / "readable.md"]
    assert [report.file_path for report in skipped_reports] == [locked_folder]


@pytest.mark.skipif(sys.platform == "win32", reason="named pipes need os.mkfifo")
def test_find_markdown_files_when_markdown_name_is_not_regular_file_skips_it(
    tmp_path: Path,
) -> None:
    """A special file with a Markdown name, such as a named pipe, is never opened.

    Reading a named pipe waits forever for something to write to it, so
    the tool would hang. Only regular files are processed.
    """
    # Arrange: a named pipe called "notes.md" in a searched folder. The test
    # checks the search only, never reading the pipe, so even the old code
    # couldn't hang here.
    # The skip marker above keeps this off Windows at run time; the platform
    # check tells the type checker the same, since os.mkfifo doesn't exist
    # there.
    pipe_path = tmp_path / "notes.md"
    if sys.platform != "win32":
        os.mkfifo(pipe_path)

    # Act: search the folder for Markdown files.
    markdown_files, skipped_reports = find_markdown_files([tmp_path])

    # Assert: the pipe wasn't selected, and it was reported as skipped.
    assert markdown_files == []
    assert [report.file_path for report in skipped_reports] == [pipe_path]


def test_find_markdown_files_when_file_is_named_twice_selects_it_once(
    tmp_path: Path,
) -> None:
    """A file reached more than once, through overlapping paths, is processed once.

    Naming a file and its folder used to select the file twice: a dry run
    reported two changes, and a real run reported one change and one
    "unchanged", which made the report hard to trust.
    """
    # Arrange: one Markdown file, named directly and also inside its folder.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    # Act: search the file and the folder together, file first.
    markdown_files, skipped_reports = find_markdown_files([markdown_file, tmp_path])

    # Assert: the file was selected exactly once, and nothing was skipped.
    assert markdown_files == [markdown_file]
    assert skipped_reports == []


def test_process_file_when_called_on_symbolic_link_skips_it(tmp_path: Path) -> None:
    """process_file itself refuses a symbolic link, not just the folder search.

    Tests and other code can call process_file directly. The link check has to
    hold there too, or it only protects one way in.
    """
    # Arrange: a wrapped Markdown file and a link to it.
    real_file = tmp_path / "real.md"
    real_file.write_bytes(b"one\ntwo\n")
    link_file = tmp_path / "link.md"
    create_symbolic_link(link_file, real_file)

    # Act: process the link directly, with writing allowed.
    report = process_file(link_file, "lf", False, write_changes=True)

    # Assert: skipped, and the file it points to is unchanged.
    assert report.outcome is FileOutcome.SKIPPED
    assert real_file.read_bytes() == b"one\ntwo\n"


def test_replace_file_safely_when_cleanup_also_fails_raises_the_original_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When the swap fails and so does the cleanup, the swap's error is raised.

    The swap failure is the one the user needs to know about. An error from
    the cleanup used to replace it, so the report blamed the wrong thing.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
    """
    # Arrange: a file to replace, with both the swap and the temporary file's
    # deletion made to fail, each with its own recognizable error.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    def failing_replace(self: Path, target: Path) -> Path:
        """Simulate the system refusing the swap.

        Args:
            self: The temporary file that would have been moved.
            target: The file it would have replaced; deliberately unused.

        Raises:
            PermissionError: Always, standing for the real swap failure.
        """
        raise PermissionError(13, "swap refused")

    def failing_unlink(self: Path, missing_ok: bool = False) -> None:
        """Simulate the system refusing to delete the temporary file.

        Args:
            self: The temporary file being deleted.
            missing_ok: Accepted to match Path.unlink; deliberately unused.

        Raises:
            OSError: Always, standing for a cleanup failure.
        """
        raise OSError(5, "cleanup refused")

    monkeypatch.setattr(Path, "replace", failing_replace)
    monkeypatch.setattr(Path, "unlink", failing_unlink)

    # Act and Assert: combined, because pytest.raises has to wrap the call.
    # The swap's PermissionError must come out, not the cleanup's OSError.
    with pytest.raises(PermissionError, match="swap refused"):
        status = markdown_file.lstat()
        replace_file_safely(
            markdown_file, b"one\ntwo\n", (status.st_dev, status.st_ino), b"one two\n"
        )

    # Assert: the original file is intact.
    assert markdown_file.read_bytes() == b"one\ntwo\n"


def test_main_with_show_diff_keeps_unicode_separators_inside_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The preview splits lines exactly where the tool does, nowhere else.

    The diff used str.splitlines, which also splits at characters such as the
    Unicode line separator, so the preview showed line breaks that weren't in
    the file. The preview is what the user approves, so it must be exact.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a wrapped paragraph whose first line contains a Unicode line
    # separator, which is ordinary content in Markdown.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes("one two\nthree\n".encode())

    # Act: run a dry run with the diff shown.
    main([str(markdown_file), "--show-diff", "--line-ending", "lf"])

    # Assert: the diff's "before" line holds the separator inside it, which
    # shows it wasn't split there.
    printed = capsys.readouterr().out
    assert "-one two\n" in printed


def test_main_with_show_diff_says_when_line_endings_also_change(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """When a file is joined and its line endings converted, the preview says both.

    The diff compares lines without their endings, so a conversion from CRLF
    to LF was invisible whenever the file also had joins, and the user
    approved a change they weren't shown.

    Args:
        tmp_path: A temporary folder provided by pytest.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: a CRLF file with a wrapped paragraph and a second paragraph,
    # so it will be both joined and converted.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\r\ntwo\r\n\r\nthree\r\n")

    # Act: run a dry run with the diff shown, asking for LF.
    main([str(markdown_file), "--show-diff", "--line-ending", "lf"])

    # Assert: besides the diff, the output states that the line endings will
    # change too.
    printed = capsys.readouterr().out
    assert "line endings will also change" in printed


def test_main_when_interrupted_has_already_reported_finished_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Each file's result is printed as soon as it's done, before the next starts.

    The report used to be printed only at the end, so pressing Ctrl+C partway
    through left files already rewritten without a word about which ones.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
        capsys: pytest's tool for capturing printed output.
    """
    # Arrange: two wrapped files, with processing made to raise
    # KeyboardInterrupt, what Ctrl+C raises, on the second one.
    first_file = tmp_path / "a.md"
    second_file = tmp_path / "b.md"
    first_file.write_bytes(b"one\ntwo\n")
    second_file.write_bytes(b"one\ntwo\n")
    real_process_file = unwrap_markdown.process_file

    def process_file_interrupted_on_second(
        file_path: Path,
        line_ending_choice: str,
        join_trailing_space_breaks: bool,
        write_changes: bool,
        *,
        verify_with_marko: bool = False,
    ) -> unwrap_markdown.FileReport:
        """Process files as usual, but act as if Ctrl+C was pressed on b.md.

        It takes the same parameters as the real process_file, since main
        passes them all, including the keyword-only verify_with_marko.

        Args:
            file_path: The file to process.
            line_ending_choice: Passed through unchanged.
            join_trailing_space_breaks: Passed through unchanged.
            write_changes: Passed through unchanged.
            verify_with_marko: Passed through unchanged.

        Returns:
            The real report, for any file but b.md.

        Raises:
            KeyboardInterrupt: For b.md.
        """
        if file_path == second_file:
            raise KeyboardInterrupt
        return real_process_file(
            file_path,
            line_ending_choice,
            join_trailing_space_breaks,
            write_changes,
            verify_with_marko=verify_with_marko,
        )

    monkeypatch.setattr(
        unwrap_markdown, "process_file", process_file_interrupted_on_second
    )

    # Act and Assert: combined, because pytest.raises has to wrap the call.
    # The interrupt still stops the run.
    with pytest.raises(KeyboardInterrupt):
        main([str(tmp_path), "--write", "--line-ending", "lf"])

    # Assert: the first file was written, and its result had already been
    # printed when the interrupt came.
    assert first_file.read_bytes() == b"one two\n"
    assert f"Unwrapped 1 line break: {first_file}" in capsys.readouterr().out


def test_process_file_when_cleanup_fails_reports_the_leftover_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When a write fails and its temporary file can't be deleted, the report says so.

    Second review, finding 12: the write helper attached a note naming the
    leftover temporary file to its error, but process_file turned the error
    into a report from the error's message alone, so the note was lost and the
    user was never told a hidden file was left behind. This test breaks if the
    report doesn't name the leftover file.

    Args:
        tmp_path: A temporary folder provided by pytest.
        monkeypatch: pytest's tool for temporarily replacing a function.
    """
    # Arrange: a wrapped file, with the final swap made to fail and the
    # temporary file's deletion made to fail too. monkeypatch restores both
    # when the test ends, before pytest needs to delete anything itself.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")

    def failing_replace(self: Path, target: Path) -> Path:
        """Refuse the swap, standing for a real failure such as a locked file.

        Args:
            self: The temporary file that would have been moved.
            target: The file it would have replaced; deliberately unused.

        Raises:
            PermissionError: Always.
        """
        raise PermissionError(13, "swap refused")

    def failing_unlink(self: Path, missing_ok: bool = False) -> None:
        """Refuse to delete the temporary file, standing for a cleanup failure.

        Args:
            self: The temporary file being deleted.
            missing_ok: Accepted to match Path.unlink; deliberately unused.

        Raises:
            OSError: Always.
        """
        raise OSError(5, "cleanup refused")

    monkeypatch.setattr(Path, "replace", failing_replace)
    monkeypatch.setattr(Path, "unlink", failing_unlink)

    # Act: process the file with writing allowed, through the real write path
    # up to the failing swap, as the command line would.
    report = process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: the file is skipped with the swap's own reason, the report also
    # names the hidden temporary file that was left behind, and the original
    # bytes are intact.
    leftover_files = [path for path in tmp_path.iterdir() if path.name != "notes.md"]
    assert report.outcome is FileOutcome.SKIPPED
    assert "swap refused" in report.problem_description
    assert len(leftover_files) == 1
    assert leftover_files[0].name in report.problem_description
    assert markdown_file.read_bytes() == b"one\ntwo\n"


@pytest.mark.parametrize("replacement", ["same-bytes-new-file", "symbolic-link"])
def test_process_file_when_file_is_replaced_before_swap_refuses_to_overwrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replacement: str
) -> None:
    """A file replaced after it was read is never overwritten, even with same bytes.

    Copilot's review of pull request 1, "Verify the original file identity
    before swapping": CONTRIBUTING.md requires every tool to check that a file
    hasn't changed, been replaced, or become a symbolic link since it was
    read, but only its bytes were checked. A different file with the same
    bytes, or a link to one, passed and was overwritten. This failed before
    the identity check was restored. Only the file itself is checked, not the
    folders on its path, which the tool deliberately doesn't defend.

    Args:
        tmp_path: A fresh folder from pytest.
        monkeypatch: pytest's fixture for replacing os.fsync during the write.
        replacement: What takes the file's place: a new regular file with the
            same bytes, or a symbolic link to such a file.
    """
    # Arrange: a wrapped file, and os.fsync, which runs while the temporary
    # file is written and before the swap, replaced by one that also swaps the
    # original for a different file holding the very same bytes, so a check of
    # bytes alone can't tell.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\n")
    other_file = tmp_path / "elsewhere.txt"
    other_file.write_bytes(b"one\ntwo\n")
    real_fsync = os.fsync

    def fsync_then_replace_file(file_descriptor: int) -> None:
        """Flush as usual, then put a different file in the original's place."""
        real_fsync(file_descriptor)
        if replacement == "symbolic-link":
            markdown_file.unlink()
            create_symbolic_link(markdown_file, other_file)
        else:
            stand_in = tmp_path / "stand-in.md"
            stand_in.write_bytes(b"one\ntwo\n")
            stand_in.replace(markdown_file)

    monkeypatch.setattr(os, "fsync", fsync_then_replace_file)

    # Act: process the file with writing allowed, the only mode that swaps.
    report = process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: the file was skipped as changed, the replacement still holds the
    # original bytes rather than the unwrapped text, a link is still a link,
    # and the file it points to is untouched.
    assert report.outcome is FileOutcome.SKIPPED
    assert "changed" in report.problem_description
    assert markdown_file.read_bytes() == b"one\ntwo\n"
    assert markdown_file.is_symlink() == (replacement == "symbolic-link")
    assert other_file.read_bytes() == b"one\ntwo\n"
