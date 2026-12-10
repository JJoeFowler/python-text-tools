"""Join hard-wrapped lines in Markdown files, changing nothing else.

Some editors wrap Markdown at a fixed width by inserting real line breaks inside
paragraphs. Markdown renders those breaks as spaces, so the page looks the same
either way, but the breaks make the source harder to edit, and editing one word
can rewrap a whole paragraph and fill the diff with noise. This script removes
those breaks, and only those, from paragraphs, list items, and block quotes.

The contract, in the README in the folder above: the rendered page must not
change, under CommonMark with GFM tables, for a renderer that shows a soft line
break as a space. A join is made only where the line break is proven to be an
ordinary one inside a paragraph; wherever that can't be established, the text
is left exactly as it is. A join replaces the break and the padding next to it
with one space, removing the next line's indentation and quote markers only
where matching against the source establishes them; every other character is
copied. Line endings: an explicit --line-ending can convert them even with no
joins, while the default native mode converts them only when a join causes the
file to be rewritten. With --join-trailing-space-breaks, selected two-space
breaks become spaces, which does change the page.

How it works, and why this way. Deciding which line breaks are ordinary soft
breaks means knowing Markdown's whole block and inline grammar: which list item
or quote a line belongs to, where code and raw HTML begin and end, and whether
a break falls inside inline code or a link title. Three hand-written versions
of that grammar were each broken by independent review, so the grammar is now
left to established parsers, and this script owns only the exact editing of
the source:

1. Split the text into lines at LF and CRLF only; refuse a lone CR.
2. Parse the document with markdown-it-py (CommonMark with tables), with its
   line-break rule wrapped to record where each soft break is (see
   create_markdown_parser). Front matter is blanked out first.
3. For each paragraph the parser finds, join only at its recorded soft breaks,
   and only where the parser's text for each line matches the source exactly,
   so a join removes nothing but the next line's indentation and block quote
   markers (plan_joins). A few breaks that are safe under CommonMark are kept
   anyway, because other renderers read them differently: from a line
   starting with "<" or holding "]:" through the next blank line, inside a
   wiki link, and at lines holding a tab.
4. Check the result: it must read the same as the original under
   markdown-it-py, soft breaks aside, and, with --verify-with-marko, also under
   marko, an independent CommonMark parser. Any paragraph whose joins fail
   the check keeps its breaks (unwrap_lines).

The parsers only ever read; the output is always the original source with
line breaks removed, never something rebuilt from what a parser understood.
The tests, a generated stress test of hundreds of thousands of small
documents, the test inputs of Prettier, mdformat, and the CommonMark
specification, and the maintainer's notes were also compared under pandoc, a
third, unrelated implementation; that is evidence for the inputs tried, not
proof for every document.

markdown-it-py, and mdurl, the one library it needs, are bundled with the tool
in unwrap-markdown/vendor/, unchanged, at the exact versions uv.lock pins, and
the script always loads them from there (put_bundled_libraries_first). So any
Python 3.14 or newer runs the script with nothing installed, and every run uses
the parser version the tests were run against. That pin is what makes the marko
check safe to leave off by default: markdown-it-py versions before 4.3.0 end an
HTML block early inside a list item, which only the marko check caught, and
with 4.3.0 the whole test suite passes with the check off. marko isn't bundled;
it's needed only for --verify-with-marko, and comes with the locked environment.

By default the script only reports what it would change. Files are written only
when the --write option is given, and each is replaced safely, through a
temporary file, so a failure can never leave one half written. --check is the
dry run for automated checks: it writes nothing and exits with code 3 if any
file has lines to join.

Usage, from the repository root, with any Python 3.14 or newer and nothing
installed:
    python unwrap-markdown/src/unwrap_markdown.py PATH [PATH ...]
        [--write | --check] [--show-diff]
        [--line-ending {native,lf,crlf}] [--join-trailing-space-breaks]
        [--verify-with-marko]
--verify-with-marko also needs marko, which the locked environment provides:
    uv run --locked python unwrap-markdown/src/unwrap_markdown.py PATH ...
        --verify-with-marko
"""

# Annotations are read lazily, so the parser types imported only for type
# checking below can be named without importing the library at run time;
# Python 3.14 does this by default, and this line makes 3.13 match.
from __future__ import annotations

import argparse
import difflib
import os
import re
import shutil
import stat
import sys
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from markdown_it import MarkdownIt
    from markdown_it.rules_inline import StateInline
    from markdown_it.token import Token

# The folder holding the bundled copies of markdown-it-py and mdurl, beside the
# tool's src/ folder. resolve() follows a symbolic link to the script, so a
# linked copy of the script still finds the folder next to the real one.
BUNDLED_LIBRARIES_FOLDER = Path(__file__).resolve().parent.parent / "vendor"


def put_bundled_libraries_first() -> None:
    """Make Python import markdown-it-py and mdurl from the tool's own copies.

    The tool carries both libraries in unwrap-markdown/vendor/, unchanged from
    their published releases, at the versions uv.lock pins, so that a Python
    with nothing installed, such as an AI assistant's sandbox without network
    access, can run the script. Putting that folder at the front of sys.path,
    Python's list of places to import from, makes "import markdown_it"
    and markdown-it-py's own "import mdurl" find the bundled copies. This
    runs once, when the module is loaded, before anything imports either
    library; the libraries themselves are still imported only where they're
    used, so --help needs neither.

    Trap: appending the folder to the end of sys.path looks gentler, but then
    any installed copy would be found first, and the tool would run on
    whatever version the machine happens to have. That matters here: version
    4.2.0, still common, ends an HTML block early inside a list item, and the
    default run, which no longer re-reads results with marko, relies on the
    bundled 4.3.0's fix. So the folder goes first.

    Trap: the obvious alternative, importing the copies under a private name
    such as "unwrap_markdown_vendor.markdown_it", would mean editing the
    libraries' own imports, since markdown-it-py imports itself and mdurl by
    their real names. Edited copies could no longer be checked byte for byte
    against the published packages, which the tests do. So the files stay
    as published and the import path does the work.

    Limitation: a program that imported markdown-it-py from somewhere else
    before loading this module keeps that copy, because Python reuses a module
    that's already imported. Running the script, the only supported use,
    can't hit this, and main refuses to run on such a copy (see
    require_libraries). The tests avoid it by putting the same folder first
    on their own import path, in pyproject.toml.

    The folder always ends up first, exactly once. Any entry already naming
    it, however it's written, is removed before it's put at the front, so
    loading the module twice, or in a test run that added it already, leaves
    one entry, not two.

    Trap: "add it only if it isn't already on sys.path" looks equivalent, but
    a folder already present further down, put there by PYTHONPATH or a host
    program, would stay behind entries such as site-packages, and an
    installed markdown-it-py would win after all (Copilot's review of pull
    request #3). Entries are compared as resolved folders, not as strings,
    because PYTHONPATH can name the same folder another way, such as through
    "..", and Python imports from it all the same.
    """
    bundled_folder = BUNDLED_LIBRARIES_FOLDER.resolve()
    # Slice assignment (sys.path[:] = ...) replaces the contents of the list
    # Python actually imports from, rather than binding the name sys.path to a
    # new list, so the module search sees the change immediately, and so does
    # anything else holding a reference to the same list.
    sys.path[:] = [
        str(bundled_folder),
        *(entry for entry in sys.path if Path(entry).resolve() != bundled_folder),
    ]


# Called here, while the module loads, rather than in main, because tests and
# other callers use the module's functions without going through main, and
# every one of them must find the bundled parser, not an installed one.
put_bundled_libraries_first()

# The file name endings this tool treats as Markdown, compared without regard to
# case, so "README.MD" counts too.
MARKDOWN_FILE_SUFFIXES = (".md", ".markdown")

# The three bytes that begin a UTF-8 file saved "with BOM" (a byte-order mark).
# Some Windows editors add them. They're removed before unwrapping and put back
# afterward, so the file keeps them.
UTF8_BYTE_ORDER_MARK = b"\xef\xbb\xbf"

# The line endings a user can ask for, mapped to the characters they stand for.
# "native" means whatever this operating system normally uses: os.linesep is
# "\r\n" (CRLF) on Windows and "\n" (LF) on Linux and macOS.
LINE_ENDING_CHOICES = {"native": os.linesep, "lf": "\n", "crlf": "\r\n"}


class FileOutcome(Enum):
    """What happened, or would happen, to one file.

    UNWRAPPED means at least one line break was joined. LINE_ENDINGS_ONLY means
    nothing was joined, but the line endings were, or would be, converted
    because an explicit "lf" or "crlf" was requested. UNCHANGED means the
    file's bytes would be identical, so it isn't written. SKIPPED means the
    file couldn't be processed, for the reason in the report.

    The outcome describes the change, not whether it was made: in a dry run,
    UNWRAPPED and LINE_ENDINGS_ONLY are what would happen; with --write, what
    did happen.
    """

    UNWRAPPED = "unwrapped"
    LINE_ENDINGS_ONLY = "line endings only"
    UNCHANGED = "unchanged"
    SKIPPED = "skipped"


@dataclass
class UnwrapResult:
    """The result of unwrapping the text of one file.

    Attributes:
        new_text: The text after unwrapping and any line-ending change.
        line_breaks_removed: How many line breaks were joined away. Each join
            merges two lines into one, so this is also how many fewer lines
            the new text has. Converting line endings isn't counted: it isn't
            a join.
    """

    new_text: str
    line_breaks_removed: int


@dataclass
class FileReport:
    """Everything the command-line report needs to know about one file.

    Attributes:
        file_path: The file this report is about.
        outcome: What happened, or would happen, to the file.
        line_breaks_removed: How many line breaks were, or would be, joined away.
        original_text: The file's decoded text before any change, without a
            byte-order mark, kept so the diff can be shown. Empty for
            UNCHANGED and SKIPPED files.
        new_text: The decoded text after the change, without a byte-order
            mark; not the bytes written. Empty for UNCHANGED and SKIPPED files.
        problem_description: Why the file was skipped, phrased to follow
            "Skipped, " in the report, such as "isn't valid UTF-8". Empty
            unless the outcome is SKIPPED.
        line_endings_changed: True if the change also converts some of the
            file's line endings, which a diff of lines can't show, so the
            preview says it in words.
    """

    file_path: Path
    outcome: FileOutcome
    line_breaks_removed: int = 0
    original_text: str = ""
    new_text: str = ""
    problem_description: str = ""
    line_endings_changed: bool = False


class FileChangedDuringRunError(Exception):
    """Raised when a file changes on disk between being read and being replaced.

    This protects someone else's edit, such as an editor saving the file while
    the tool runs, from being silently overwritten with the tool's result. It
    is raised before the swap, when the file's bytes are no longer the ones
    that were read. It is a safeguard for ordinary use, not a transaction:
    see replace_file_safely for what it can't catch.
    """


class UnsupportedLineEndingError(Exception):
    """Raised when text contains a carriage return not followed by a line feed.

    That's the old Mac line ending. The tool supports only LF and CRLF, and
    rather than guess how such text should be split, it refuses it, so the file
    is skipped with a reason and left exactly as it was. The message is phrased
    to follow "Skipped, " in the report.
    """


# --- Reading the Markdown ---------------------------------------------------------

# The start of a list item: "-", "+", or "*", or one to nine ASCII digits followed
# by "." or ")", then a space, a tab, or the end of the line. It must be [0-9],
# not \d: Python's \d also matches other scripts' digits, such as "١", which
# Markdown treats as ordinary text (third review, finding 3).
LIST_MARKER_PATTERN = re.compile(r"(?:[-+*]|[0-9]{1,9}[.)])(?=[ \t]|$)")

# The characters that may come before a continuation line's text: indentation
# and block quote markers. A join removes exactly these, and nothing else.
CONTINUATION_PREFIX_PATTERN = re.compile(r"[ \t>]*")

# The key under which the recording newline rule stores, on each soft or hard
# break token it creates, the break's position in the paragraph's source text.
BREAK_POSITION_KEY = "unwrap_markdown_break_position"


class MissingDependencyError(Exception):
    """Raised when a library this run needs can't be imported.

    That's the bundled markdown-it-py, which can only be missing if the
    tool's vendor folder is, or marko, when --verify-with-marko asks for it. The
    tool never installs anything itself. The message is a complete sentence
    saying how to fix it, and the command line prints it and exits with code 1
    before touching any file. See require_libraries.
    """


def require_libraries(verify_with_marko: bool) -> None:
    """Check that the libraries this run needs can be imported, before any work.

    markdown-it-py is always needed, and is bundled, so failing to import it
    means unwrap-markdown/vendor/ is missing or damaged: the advice is to
    restore that folder, not to install anything, since installing a copy
    would run the tool on an unpinned version.

    Trap: importing successfully isn't enough. If the vendor folder is
    missing, for example because only this script was copied somewhere,
    "import markdown_it" quietly finds any installed copy instead, perhaps
    4.2.0, whose HTML-block bug the default run relies on the bundled 4.3.0
    to have fixed. So the imported module's file must be inside
    BUNDLED_LIBRARIES_FOLDER, or the run is refused with advice to run the
    script from its place in the repository. The folder is read when this
    runs, not when the module loads, so a test can point it elsewhere. A
    module with no __file__ can't be confirmed as the bundled copy, so it is
    refused too.

    Trap: checking markdown-it-py alone isn't enough either. markdown-it-py
    imports mdurl by its ordinary name, so a program that imported another
    mdurl before loading this module leaves that copy in sys.modules, where
    putting the vendor folder first can't replace it, and the bundled parser
    would run on an unpinned mdurl (Copilot's review of pull request #3). So
    the same check is made for mdurl, after markdown-it-py, whose import
    brings mdurl in.

    marko is needed only with --verify-with-marko, and isn't bundled: the
    advice is the locked environment, or running without the option. A run
    without --verify-with-marko never imports marko, so it works wherever marko
    isn't installed, which is most places.

    main calls this after reading the command line, so --help works without
    the libraries, and before finding or reading any file, so a missing
    library stops the run cleanly instead of partway through a folder. The
    libraries are imported where they're used, not at the top of the module,
    for the same reason.

    Args:
        verify_with_marko: True if the run was asked to check every result with
            marko too, which makes marko required.

    Raises:
        MissingDependencyError: If markdown-it-py or mdurl can't be imported,
            or the copy imported isn't the bundled one, or if verify_with_marko
            is True and marko can't be imported.
    """
    bundled_folder = BUNDLED_LIBRARIES_FOLDER.resolve()
    # Each bundled library as its import name and its package name, the one
    # people know it by. markdown-it-py comes first: importing it imports
    # mdurl, so the mdurl check then sees the copy the parser is really using.
    for import_name, package_name in (
        ("markdown_it", "markdown-it-py"),
        ("mdurl", "mdurl"),
    ):
        try:
            library_module = __import__(import_name)
        except ImportError as error:
            raise MissingDependencyError(
                "unwrap-markdown can't import its bundled copy of the "
                f"{package_name} library, which should be in the "
                "unwrap-markdown/vendor folder next to the tool's src folder. "
                "Restore that folder from the repository, for example with "
                "'git checkout -- unwrap-markdown/vendor'; don't install "
                f"{package_name} instead, since the tool is pinned to the "
                "bundled version."
            ) from error
        module_file = getattr(library_module, "__file__", None)
        if module_file is None or not Path(module_file).resolve().is_relative_to(
            bundled_folder
        ):
            raise MissingDependencyError(
                f"unwrap-markdown found {package_name} at {module_file}, which "
                f"isn't its bundled copy in {bundled_folder}. The tool is pinned "
                "to that copy: run unwrap_markdown.py from its place in the "
                "repository, with the vendor folder beside its src folder, "
                "rather than a copy of the script on its own."
            )
    if not verify_with_marko:
        return
    try:
        __import__("marko")
    except ImportError as error:
        raise MissingDependencyError(
            "--verify-with-marko needs the marko library, which isn't installed for "
            "this Python. From the repository root, run 'uv sync --locked' and "
            "then run the tool with 'uv run --locked python "
            "unwrap-markdown/src/unwrap_markdown.py' and --verify-with-marko, or run "
            "it without --verify-with-marko, which doesn't need marko."
        ) from error


def create_markdown_parser() -> MarkdownIt:
    """Create the Markdown parser the tool reads documents with.

    The parser follows CommonMark with GFM tables enabled, the dialect the
    tool's contract names, and keeps raw HTML recognition on, since raw HTML
    blocks must be recognized to be protected. The broader "gfm-like" preset
    isn't used: it adds extensions, such as autolinking bare URLs, that the
    contract doesn't cover.

    The parser's inline "newline" rule, the one that turns a line break inside
    a paragraph's text into a soft or hard break, is wrapped through the
    parser's documented plugin interface (Ruler.at) so that each break token
    it creates records where in the paragraph's source text the break was.
    That is the whole reason for wrapping it. A line break inside inline code,
    a link title or destination, an HTML tag, or an autolink is consumed by
    those constructs' own rules and never reaches the newline rule, so the
    recorded positions are exactly the breaks the parser itself treats as
    ordinary. The wrapper records only when the rule actually created a token,
    not when it was only asked whether it could match (silent mode), so a
    construct that was tried and abandoned leaves no record. It changes
    nothing about how the document is parsed.

    Precondition: markdown-it-py can be imported, which the bundled copy
    ensures (put_bundled_libraries_first); main checks this first, with
    require_libraries. Called without it, this raises ImportError.

    Returns:
        A new parser. Each call returns a fresh one, so no state is shared
        between documents.
    """
    from markdown_it import MarkdownIt
    from markdown_it.rules_inline import newline

    def recording_newline(state: StateInline, silent: bool) -> bool:
        """Run the parser's newline rule, recording where each break it makes is.

        Args:
            state: The parser's state for the paragraph text being read.
            silent: True when the parser is only checking whether the rule
                could match, in which case no token is made or recorded.

        Returns:
            Whatever the original rule returns: True if it matched.
        """
        break_position = state.pos
        token_count_before = len(state.tokens)
        matched = newline(state, silent)
        if matched and not silent and len(state.tokens) > token_count_before:
            state.tokens[-1].meta[BREAK_POSITION_KEY] = break_position
        return matched

    parser = MarkdownIt("commonmark").enable("table")
    parser.inline.ruler.at("newline", recording_newline)
    return parser


def front_matter_length(lines: list[str]) -> int:
    """Count the lines of front matter at the top of a document, if any.

    Front matter is metadata some tools read, not Markdown, and CommonMark
    doesn't know it: it would read its lines as a thematic break and a
    paragraph or heading, so they must be protected here instead. It is a
    first line of "---", through the next line that is "---" or "...",
    trailing spaces allowed. If it never closes, it runs to the end of the
    file, because guessing where it ends could expose its lines to joining.

    Args:
        lines: The document's lines, without line endings.

    Returns:
        How many lines from the top are front matter, possibly zero.
    """
    if not lines or lines[0].rstrip() != "---":
        return 0
    for line_number in range(1, len(lines)):
        if lines[line_number].rstrip() in ("---", "..."):
            return line_number + 1
    return len(lines)


def paragraph_breaks_to_join(
    paragraph_lines: list[str],
    inline_token: Token,
    join_trailing_space_breaks: bool,
) -> dict[int, int]:
    """Decide which line breaks inside one paragraph may be removed.

    A break may be removed only when all of these hold:

    - The parser produced an eligible break token at its recorded position
      (see create_markdown_parser). Breaks consumed inside inline code, link
      destinations or titles, HTML tags or comments, and image descriptions
      don't qualify. Ordinary soft breaks in a link's label text can qualify.
      With join_trailing_space_breaks, a recorded hard break made by two or
      more spaces also qualifies; a backslash break never does.
    - Neither line contains a tab or a NUL character. A renderer keeps a
      trailing tab as text, and pandoc, an independent implementation, turns
      every tab into spaces by its column, which a join moves, and handles
      NUL its own way; markdown-it-py replaces NUL before parsing. Both are
      rare in prose, so keeping these lines costs little.
    - The line before the break doesn't end in a backslash followed by
      spaces. That isn't a forced break, but joining would leave the
      backslash in a different run of whitespace than the parser saw, so it
      is kept, as it always has been.
    - The paragraph has no wiki link left open at a line break. CommonMark
      doesn't recognize "[[page name]]", so to it the brackets are text, but
      Obsidian and other note tools do, and they don't let one span a line:
      joining would create a link that wasn't there. So if any line but the
      last has a "[[" after its last "]]", every break in the paragraph is
      kept, rather than tracking a grammar CommonMark doesn't have. A wiki
      link closed on one line doesn't stop the prose around it joining
      (fourth review, finding 1: checking only the lines next to a break
      missed the inside of a link over four or more lines).
    - The paragraph's text, as the parser saw it, can be matched exactly to
      the end of each source line, so the characters removed are known to be
      only the line's indentation and block quote markers. Where they can't,
      for example because the parser turned part of a tab into spaces, the
      break is kept. This is what makes the edit exact: the parser decides
      which breaks are ordinary, and the source decides what to remove.
    - The line that would be joined onto isn't a continuation line that
      starts like a list marker, such as "1)" or "-" with nothing after it,
      while its own break before it is kept. Such a line is paragraph text
      only because an empty marker, or one not numbered 1, can't interrupt a
      paragraph; joining text onto it would turn it into a real list item.

    Trap: the parser's text for a paragraph isn't the source. It has the
    container markers and the first indentation of each line removed, its
    ends trimmed, and NUL characters replaced, and its text tokens have
    entities and escapes decoded. So only positions are taken from the
    parser, never text, and every edit is checked against the source line.

    Args:
        paragraph_lines: The paragraph's source lines, without line endings,
            in order; the paragraph's first line is first.
        inline_token: The parser's inline token for this paragraph. Its
            content holds the paragraph's text with one newline per line
            break, and its children the parsed text, with break tokens
            carrying their recorded positions.
        join_trailing_space_breaks: True if a hard break made by two or more
            trailing spaces may be removed like a soft break.

    Returns:
        For each line, counted from 0 at the paragraph's first line, that may
        be joined onto the line before it, the position in that line where
        the text to keep starts. Lines not included keep their break.
    """
    content = inline_token.content
    content_lines = content.split("\n")
    if len(content_lines) != len(paragraph_lines):
        # The parser's text doesn't line up with the source, so no break in
        # this paragraph can be tied to a source position. Keep them all.
        return {}

    if any("[[" in line.rpartition("]]")[2] for line in content_lines[:-1]):
        return {}

    joinable_positions: set[int] = set()
    for child in inline_token.children or []:
        position = child.meta.get(BREAK_POSITION_KEY)
        if position is None:
            continue
        if child.type == "softbreak" or (
            child.type == "hardbreak" and join_trailing_space_breaks
        ):
            joinable_positions.add(position)

    joins: dict[int, int] = {}
    break_position = -1
    previous_line_is_joined = False
    for line_index in range(1, len(paragraph_lines)):
        break_position += len(content_lines[line_index - 1]) + 1
        previous_source_line = paragraph_lines[line_index - 1]
        previous_parsed_line = content_lines[line_index - 1]
        source_line = paragraph_lines[line_index]
        kept_text_start = continuation_text_start(
            source_line, content_lines[line_index]
        )
        previous_line_starts_like_marker = (
            line_index - 1 > 0
            and not previous_line_is_joined
            and LIST_MARKER_PATTERN.match(previous_parsed_line.lstrip(" \t"))
            is not None
        )
        may_join = (
            break_position in joinable_positions
            and not any(
                character in line
                for character in ("\t", "\x00")
                for line in (previous_source_line, source_line)
            )
            and not previous_source_line.rstrip(" ").endswith("\\")
            and kept_text_start is not None
            and not previous_line_starts_like_marker
        )
        if may_join and kept_text_start is not None:
            joins[line_index] = kept_text_start
        previous_line_is_joined = may_join
    return joins


def continuation_text_start(source_line: str, parsed_line: str) -> int | None:
    """Find where a continuation line's text starts, checked against the parser.

    The parser's text for the line has its container markers and some
    indentation removed, and the parser's newline rule drops any spaces and
    tabs left at its start, so the text a join keeps is the parsed text
    without its leading spaces and tabs. That text must be exactly the end of
    the source line, and everything before it must be only spaces, tabs, and
    block quote markers. Only then is it certain the join removes nothing but
    the line's indentation and markers.

    The paragraph's last line is the exception to "exactly": the parser trims
    the paragraph's trailing spaces and tabs, so for that line the source is
    compared without them, and they are kept in the output.

    Args:
        source_line: The continuation line as it is in the source, without
            its line ending.
        parsed_line: The same line as it appears in the parser's text for
            the paragraph.

    Returns:
        The position in source_line where the kept text starts, or None if
        the parsed text can't be matched exactly to the source.
    """
    kept_text = parsed_line.lstrip(" \t")
    if not kept_text:
        return None
    for candidate_line in (source_line, source_line.rstrip(" \t")):
        if candidate_line.endswith(kept_text):
            kept_text_start = len(candidate_line) - len(kept_text)
            prefix = source_line[:kept_text_start]
            if CONTINUATION_PREFIX_PATTERN.fullmatch(prefix):
                return kept_text_start
    return None


def plan_joins(
    lines: list[str], parser: MarkdownIt, join_trailing_space_breaks: bool
) -> list[dict[int, int]]:
    """Decide every line break to remove in a document, paragraph by paragraph.

    The parser reads the whole document, and each paragraph it finds is
    handed to paragraph_breaks_to_join with its source lines. Everything
    else the parser finds, headings, code, raw HTML, tables, link reference
    definitions, thematic breaks, and blank lines, is never joined, because
    only paragraphs are considered. Two kinds of paragraph are skipped too:

    - Front matter (front_matter_length), which the parser doesn't know. It
      is blanked out before parsing (see text_for_parsing), so the parser
      reads the rest of the document as a front-matter-aware renderer does,
      and no front matter line is ever part of a paragraph.
    - Any line in a stretch protected by protected_stretches: from a line
      that starts with an HTML tag, or holds a link or footnote definition,
      through the next blank line. Renderers disagree about those stretches.

    Args:
        lines: The document's lines, without line endings.
        parser: A parser from create_markdown_parser.
        join_trailing_space_breaks: Passed on to paragraph_breaks_to_join.

    Returns:
        One entry per paragraph with at least one break to remove, in
        document order. Each maps every line joined onto the line before it,
        keyed by its index in the document, to the position in that line where
        the text to keep starts; everything before it, the line's indentation
        and block quote markers, is removed by the join. They are kept per
        paragraph so that unwrap_lines can drop one paragraph's joins without
        losing the others'.
    """
    tokens = parser.parse(text_for_parsing(lines))
    protected_lines = protected_stretches(lines)
    planned_joins: list[dict[int, int]] = []
    for token_index, token in enumerate(tokens[:-1]):
        inline_token = tokens[token_index + 1]
        if (
            token.type != "paragraph_open"
            or token.map is None
            or inline_token.type != "inline"
        ):
            continue
        first_line, end_line = token.map
        paragraph_joins = paragraph_breaks_to_join(
            lines[first_line:end_line], inline_token, join_trailing_space_breaks
        )
        document_joins = {
            first_line + line_index: text_start
            for line_index, text_start in paragraph_joins.items()
            if first_line + line_index not in protected_lines
            and first_line + line_index - 1 not in protected_lines
        }
        if document_joins:
            planned_joins.append(document_joins)
    return planned_joins


def protected_stretches(lines: list[str]) -> set[int]:
    """Find the stretches of lines that renderers may read differently.

    Two kinds of line start a stretch, which runs through the next blank
    line:

    - A line whose text, after its indentation and block quote markers,
      starts with "<". Some renderers start a raw HTML block there where
      others read paragraph text: below a list item, for example, the
      reference CommonMark implementations and pandoc start HTML, while
      markdown-it-py and marko continue the item's text. Such a block runs
      to the next blank line.
    - A line containing "]:", which may be a link reference definition or a
      footnote definition. Renderers disagree about escaped and multi-line
      labels, about which block the lines after a definition belong to, and
      about footnotes, which CommonMark doesn't have; to a renderer that
      does, "[^note]:" starts a definition that can interrupt a paragraph.

    No join moves a protected line or joins onto one. All of these were found
    by comparing with pandoc in the round-four check. This is a deliberately
    simple textual rule, not a parse: it protects some lines every renderer
    reads as text, such as a wrapped line that starts with an inline tag, and
    such lines are rare in prose. It protects the tag-like and
    definition-like lines it recognizes; other constructs are governed by the
    parser and the signature checks.

    Args:
        lines: The document's lines, without line endings.

    Returns:
        The indexes of the protected lines.
    """
    protected: set[int] = set()
    in_stretch = False
    for line_index, line in enumerate(lines):
        if not line.strip(" \t"):
            in_stretch = False
            continue
        if line.lstrip(" \t>").startswith("<") or "]:" in line:
            in_stretch = True
        if in_stretch:
            protected.add(line_index)
    return protected


def text_for_parsing(lines: list[str]) -> str:
    """Build the text the parsers read: the document, with front matter blanked.

    Front matter (front_matter_length) isn't Markdown, and a parser would
    read it as a thematic break and text, and could even continue that text
    into the lines after it. Each front matter line is replaced by an empty
    line, so the rest of the document is read as if it began there, with the
    line numbers unchanged.

    Args:
        lines: The document's lines, without line endings.

    Returns:
        The text, with LF line endings and a final newline.
    """
    front_matter_lines = front_matter_length(lines)
    return "\n" * front_matter_lines + "\n".join(lines[front_matter_lines:]) + "\n"


def apply_join_plan(lines: list[str], kept_text_start: dict[int, int]) -> list[str]:
    """Remove the planned line breaks, changing no other character.

    Each joined line is appended to the output line before it: that line's
    trailing spaces are removed, one space is added, and the joined line is
    appended from its kept-text start, so only its indentation and block
    quote markers are dropped. A hard break made by trailing spaces, when the
    option allows joining it, loses those spaces the same way. Every other
    line is copied exactly. Each output line is built from a list of pieces
    and joined once, so a long paragraph takes time in proportion to its
    length (third review, finding 8).

    Args:
        lines: The document's lines, without line endings.
        kept_text_start: The breaks to remove, from plan_joins.

    Returns:
        The document's lines after joining, in order. Lines are only ever
        merged, never added, removed, or reordered.
    """
    output_lines: list[str] = []
    pieces: list[str] = []
    for line_index, line in enumerate(lines):
        text_start = kept_text_start.get(line_index)
        if text_start is None or not pieces:
            if pieces:
                output_lines.append("".join(pieces))
            pieces = [line]
            continue
        pieces[-1] = pieces[-1].rstrip(" ")
        pieces.append(" ")
        pieces.append(line[text_start:])
    if pieces:
        output_lines.append("".join(pieces))
    return output_lines


def parse_signature(
    text: str, parser: MarkdownIt, join_trailing_space_breaks: bool
) -> tuple[object, ...]:
    """Summarize what a document means, ignoring only soft line breaks.

    Equality of two signatures is a conservative acceptance check for this
    parser, not proof that every Markdown renderer agrees; the join planner
    separately restricts which source breaks may be removed. The signature
    has every token the parser makes, nested, with its type, tag, nesting,
    hidden flag (which records
    whether a list is tight or loose), info string, attributes, markup, and
    content, plus the link reference definitions. Line numbers are left out,
    since joining changes them. Text and soft breaks are combined into one
    run of text, with each soft break as a space, so "a", break, "b" matches
    "a b". With join_trailing_space_breaks, a hard break counts as a space
    too, since the option exists to turn those into spaces.

    Args:
        text: The whole document, with LF line endings.
        parser: A parser from create_markdown_parser.
        join_trailing_space_breaks: True if hard breaks count as spaces.

    Returns:
        A comparable summary of the parsed document.
    """
    environment: dict[str, object] = {}
    tokens = parser.parse(text, environment)
    references = environment.get("references", {})
    reference_summary = (
        tuple(
            sorted(
                (
                    label,
                    tuple(
                        sorted(
                            (key, str(value))
                            for key, value in fields.items()
                            if key != "map"
                        )
                    ),
                )
                for label, fields in references.items()
            )
        )
        if isinstance(references, dict)
        else ()
    )
    return (summarize_tokens(tokens, join_trailing_space_breaks), reference_summary)


def summarize_tokens(
    tokens: list[Token], join_trailing_space_breaks: bool
) -> tuple[object, ...]:
    """Summarize a list of tokens for parse_signature, recursively.

    Args:
        tokens: Tokens from the parser, at one level of nesting.
        join_trailing_space_breaks: True if hard breaks count as spaces.

    Returns:
        One entry per token, with consecutive text and soft breaks merged into
        a single ("text", ...) entry. Each run's pieces are collected and
        joined once when the run ends; adding each piece to the run so far
        would copy the whole run every time, which made long paragraphs
        quadratic (Copilot's review of pull request 1).
    """
    summary: list[tuple[object, ...]] = []
    text_run: list[str] = []
    for token in tokens:
        is_text_like = token.type in ("text", "softbreak") or (
            token.type == "hardbreak" and join_trailing_space_breaks
        )
        if is_text_like:
            text_run.append(token.content if token.type == "text" else " ")
            continue
        if text_run:
            summary.append(("text", "".join(text_run)))
            text_run = []
        summary.append(
            (
                token.type,
                token.tag,
                token.nesting,
                token.hidden,
                token.info,
                tuple(sorted((key, str(value)) for key, value in token.attrs.items())),
                token.markup,
                None if token.type == "inline" else token.content,
                summarize_tokens(token.children or [], join_trailing_space_breaks),
            )
        )
    if text_run:
        summary.append(("text", "".join(text_run)))
    return tuple(summary)


def second_reading_signature(text: str, join_trailing_space_breaks: bool) -> object:
    """Summarize what a document means under a second, independent parser.

    No parser is perfect: before version 4.3.0, markdown-it-py ended a <pre>
    block inside a list item at a blank line, where the CommonMark
    specification, and the marko and pandoc parsers, keep the block going. A
    join approved there would change the document for every renderer that
    follows the specification. So, with --verify-with-marko, every result is
    also read with marko, a separate pure-Python CommonMark parser written
    independently of markdown-it, and a join is kept only if both parsers read
    the document the same before and after. Two parsers that share a mistake
    can still both be wrong, but a mistake in one alone is caught.

    It's optional because the tool now bundles markdown-it-py 4.3.0, which
    has that fix, and the whole test suite passes on it with this check off:
    reading every result twice made each run about three times slower and
    made marko a requirement everywhere, for a check that no known input
    needs. It remains for anyone who wants the second opinion, and the tests
    keep it working.

    The summary walks marko's syntax tree: each element's type and public
    attributes, such as a list's tightness or a link's destination and
    title, and its children, nested. Attributes starting with "_", and
    blank-line elements, record source positions, which joining changes, so
    they are left out, as are attributes ending in "_span" or "_spans", where
    marko 2.2 began recording positions; when that version added them, every
    join that removed indentation was refused, because its positions moved.
    Text and soft breaks merge into one run of text, with each soft break as
    a space; with join_trailing_space_breaks, hard breaks
    count as spaces too. Link reference definitions are included.

    Args:
        text: The whole document, with LF line endings, as from
            text_for_parsing.
        join_trailing_space_breaks: True if hard breaks count as spaces.

    Precondition: marko is installed; main checks this first, with
    require_libraries, when --verify-with-marko is given. Called without it,
    this raises ImportError.

    Returns:
        A comparable summary of the parsed document.
    """
    import marko
    from marko import block, inline

    def summarize(element: object) -> tuple[object, ...]:
        """Summarize one marko element and its children, recursively."""
        attributes = tuple(
            sorted(
                (name, repr(value))
                for name, value in vars(element).items()
                if name not in ("children", "inline_body")
                and not name.startswith("_")
                and not name.endswith(("_span", "_spans"))
            )
        )
        children = getattr(element, "children", None)
        if not isinstance(children, list):
            return (type(element).__name__, attributes, repr(children))
        summary: list[tuple[object, ...]] = []
        # Each run of text is collected in pieces and joined once, as in
        # summarize_tokens, so a long paragraph isn't copied per soft break.
        text_run: list[str] = []
        for child in children:
            if isinstance(child, block.BlankLine):
                continue
            is_break = isinstance(child, inline.LineBreak) and (
                child.soft or join_trailing_space_breaks
            )
            if is_break or isinstance(child, inline.RawText) and child.escape:
                text_run.append(" " if is_break else str(child.children))
                continue
            if text_run:
                summary.append(("text", "".join(text_run)))
                text_run = []
            summary.append(summarize(child))
        if text_run:
            summary.append(("text", "".join(text_run)))
        return (type(element).__name__, attributes, tuple(summary))

    return summarize(marko.Markdown().parse(text))


def unwrap_lines(
    lines: list[str],
    join_trailing_space_breaks: bool,
    *,
    verify_with_marko: bool = False,
) -> list[str]:
    """Join the wrapped lines in a whole Markdown document.

    markdown-it-py decides which line breaks are ordinary soft breaks inside
    paragraphs (plan_joins), and the joins are made on the source text
    (apply_join_plan). Then the result is checked: it must read the same as the
    original under markdown-it-py (parse_signature), and, if verify_with_marko
    is True, also under marko (second_reading_signature), ignoring only the
    soft breaks removed. The checks are a second line of defense, never what
    allows a join. Without verify_with_marko, marko is never imported or
    called.

    If the check fails, the joins are split in half by paragraph, and each
    half is tried on its own, splitting again as needed, so one disputed
    paragraph costs only its own joins, and finding it takes a few parses
    rather than one per paragraph. The combined result is checked once more
    before it is used; if even that fails, the larger passing half is kept.
    Every nonempty set of joins returned has passed every check that ran; if
    no joins qualify, the original lines are returned without a second read.

    Args:
        lines: The document's lines, without line endings.
        join_trailing_space_breaks: True if lines ending in two or more spaces
            may be joined.
        verify_with_marko: True to also require that marko reads each result
            the same as the original, the --verify-with-marko option.
            Keyword-only, so a call can't pass it by position and mean
            something else.

    Returns:
        The document's lines after joining, in order.

    Precondition: markdown-it-py can be imported, and marko too when
    verify_with_marko is True (require_libraries).
    """
    parser = create_markdown_parser()
    planned_joins = plan_joins(lines, parser, join_trailing_space_breaks)
    if not planned_joins:
        return list(lines)

    def document_signatures(text: str) -> tuple[object, object]:
        """Summarize what a document means, under each parser this run uses.

        Both modes return a pair of the same shape, so the comparison and the
        halving below work unchanged in either. The marko summary is None when
        verify_with_marko is off: None is the same for every text, so it can
        never make two documents compare as different, and marko is never
        imported.

        Args:
            text: The whole document, with LF line endings, as from
                text_for_parsing.

        Returns:
            The markdown-it-py summary (parse_signature), then the marko
            summary (second_reading_signature), or None without
            verify_with_marko.
        """
        primary_signature = parse_signature(text, parser, join_trailing_space_breaks)
        if not verify_with_marko:
            return (primary_signature, None)
        return (
            primary_signature,
            second_reading_signature(text, join_trailing_space_breaks),
        )

    original_signatures = document_signatures(text_for_parsing(lines))

    def reads_the_same(kept_text_start: dict[int, int]) -> bool:
        """Check that making these joins leaves the document reading the same."""
        new_text = text_for_parsing(apply_join_plan(lines, kept_text_start))
        return document_signatures(new_text) == original_signatures

    def safe_joins(paragraph_joins: list[dict[int, int]]) -> dict[int, int]:
        """Find a passing subset of these paragraphs' joins by halving rejected batches.

        If both halves pass separately but fail together, the passing half
        with more joins is kept, the first on a tie. This is a conservative
        fallback, not a search for the largest possible set of safe joins.
        """
        all_joins = {
            line_index: text_start
            for joins in paragraph_joins
            for line_index, text_start in joins.items()
        }
        if reads_the_same(all_joins):
            return all_joins
        if len(paragraph_joins) == 1:
            return {}
        middle = len(paragraph_joins) // 2
        first_half = safe_joins(paragraph_joins[:middle])
        second_half = safe_joins(paragraph_joins[middle:])
        combined = first_half | second_half
        if reads_the_same(combined):
            return combined
        return max(first_half, second_half, key=len)

    return apply_join_plan(lines, safe_joins(planned_joins))


# --- Whole files ----------------------------------------------------------------


def split_into_lines(text: str) -> tuple[list[str], bool]:
    """Split text into lines, accepting LF and CRLF line endings alike.

    Trap: str.splitlines looks like the obvious tool, but it also splits on
    characters that aren't line endings in Markdown, such as form feed and the
    Unicode line separator. Splitting on those would silently join or mangle
    text around them. Only the LF character is split on, and a CR directly
    before it is removed as part of the ending. A final ending ends the last
    line; it doesn't add an empty one, while two endings in a row do mean an
    empty line. Every other character, whitespace included, is kept.

    A lone CR, the old Mac line ending, is refused rather than guessed at.
    Trap: removing a CR from every line looks harmless, but on the last line,
    with no LF after it, it deleted a real character; an earlier version did
    exactly that.

    Args:
        text: The full text of a file, without a byte-order mark.

    Returns:
        A pair: the lines without their endings, and whether the text ended
        with a line ending. Empty text gives no lines and False.

    Raises:
        UnsupportedLineEndingError: If any CR isn't directly followed by an LF.
    """
    if not text:
        return [], False
    lines = text.split("\n")
    ends_with_newline = lines[-1] == ""
    if ends_with_newline:
        # Splitting "a\nb\n" gives ["a", "b", ""]: the last item is not a line.
        lines.pop()
    # Only a CR directly before an LF is part of a line ending. The last
    # segment had no LF after it unless the text ended with one, so its CR, if
    # any, is not removed; an earlier version removed it, deleting a character.
    lines_followed_by_line_feed = len(lines) if ends_with_newline else len(lines) - 1
    lines = [
        line.removesuffix("\r") if line_position < lines_followed_by_line_feed else line
        for line_position, line in enumerate(lines)
    ]
    if any("\r" in line for line in lines):
        raise UnsupportedLineEndingError(
            "contains a carriage return that isn't followed by a line feed"
        )
    return lines, ends_with_newline


def unwrap_text(
    original_text: str,
    line_ending_choice: str,
    join_trailing_space_breaks: bool,
    *,
    verify_with_marko: bool = False,
) -> UnwrapResult:
    """Unwrap a whole document and apply the chosen line ending.

    Trap: with the "native" choice, a document with nothing to join is
    returned exactly as given, with its own line endings, even if they differ
    from this system's. Otherwise, running the tool on Linux over a folder of
    Windows files would rewrite every one of them. An explicit "lf" or "crlf"
    is a request to convert, so it applies to every document.

    Once a document changes, every line is written with the one chosen ending,
    even if the original mixed them. The final newline is kept if the original
    had one, and not added if it didn't.

    Args:
        original_text: The document's full text, without a byte-order mark.
        line_ending_choice: "native", "lf", or "crlf", a key of
            LINE_ENDING_CHOICES.
        join_trailing_space_breaks: True if lines ending in two or more spaces
            may be joined.
        verify_with_marko: True to also check every result with marko, as
            --verify-with-marko does; see unwrap_lines.

    Returns:
        The new text, and how many line breaks were joined, not counting any
        conversion of line endings. With "native" and no joins, the new text
        is exactly the original; with "lf" or "crlf", every line ending is
        converted even if nothing was joined. The final newline's presence or
        absence, and every blank line, are kept.

    Raises:
        UnsupportedLineEndingError: If the text contains a lone CR, which is
            refused for every choice, so the file is never changed.
        KeyError: If line_ending_choice isn't one of the three choices. The
            command line allows only those, so this means a programming error.
    """
    original_lines, ends_with_newline = split_into_lines(original_text)
    new_lines = unwrap_lines(
        original_lines, join_trailing_space_breaks, verify_with_marko=verify_with_marko
    )
    # Joining is the only change unwrap_lines makes, so each missing line is
    # exactly one removed line break.
    line_breaks_removed = len(original_lines) - len(new_lines)

    if line_breaks_removed == 0 and line_ending_choice == "native":
        return UnwrapResult(new_text=original_text, line_breaks_removed=0)

    line_ending = LINE_ENDING_CHOICES[line_ending_choice]
    new_text = line_ending.join(new_lines)
    if ends_with_newline:
        new_text += line_ending
    return UnwrapResult(new_text=new_text, line_breaks_removed=line_breaks_removed)


def path_passes_through_link(file_path: Path) -> bool:
    """Decide whether a path, or any folder on the way to it, is a link.

    The tool never follows symbolic links or Windows junctions, because a link
    can lead outside the folders the user meant to change. Checking only the
    last part of the path isn't enough: in "linked-folder/notes.md" the file
    is real, but the folder is a link, and an earlier version wrote through it.

    The path is checked as written, part by part, without resolving it, since
    resolving follows exactly the links being looked for. For a relative path
    only the parts written are checked, not the current folder's own parents.
    An absolute path is checked all the way up, so a path through a
    system-level link, such as /tmp on macOS, is refused; the user can give
    the real path instead.

    Args:
        file_path: A path given on the command line or found in a search.

    Returns:
        True if the path itself, or any folder in it, is a link or junction.
    """
    for candidate in (file_path, *file_path.parents):
        if candidate in (Path(candidate.anchor), Path()):
            continue
        try:
            if candidate.is_symlink() or candidate.is_junction():
                return True
        except OSError:
            # A part that can't be examined can't be shown to be safe.
            return True
    return False


def replace_file_safely(
    file_path: Path,
    expected_bytes: bytes,
    expected_identity: tuple[int, int],
    new_bytes: bytes,
) -> None:
    """Replace a file's contents without ever leaving it half written.

    Trap: writing straight over the original file looks simpler, but a failure
    partway through, from a full disk, a crash, or a power cut, leaves the
    user's file truncated or empty, with the original gone. Instead:

    1. Write the new contents to a temporary file in the same folder. It must
       be the same folder, because the final swap is a rename, and a rename
       is only a single step within one file system.
    2. Flush and fsync it, so its contents are on disk before the swap, then
       close it, because Windows refuses to rename a file that is still open.
    3. Copy the original's permission bits onto it, so the swap doesn't
       quietly change who can read or run the file. Other metadata, such as
       the owner, extended attributes, and hard links to the original, isn't
       carried over.
    4. Check that the original is still the file that was read: a regular
       file, not a link, with the same identity (device and file number) and
       the same bytes. Otherwise refuse, so a save made by an editor while
       the tool ran isn't overwritten, and neither is a different file or
       link put in its place, even one with the same bytes. That is the rule
       in CONTRIBUTING.md; only the file itself is checked, not the folders
       on its path.
    5. Swap the temporary file into the original's place with Path.replace.

    Limits, stated honestly: this protects against ordinary concurrent edits,
    not against something deliberately rearranging files or folders while the
    tool runs. A change in the instant between the check and the swap can't
    be caught, because no portable compare-and-swap exists for files. A
    folder moved during the write can leave the temporary file behind in its
    new place without being reported. And a completed swap isn't guaranteed
    to survive a power cut, because the folder entry itself isn't synced.
    Defending against deliberate interference would take much more code, and
    review showed each defense only exposes the next gap, so the tool doesn't
    try; the README says so.

    The temporary file's name starts with a dot and ends in ".tmp", so if one
    is ever left behind, it's hidden and never mistaken for Markdown on a later
    run. On any failure, including Ctrl+C, the temporary file is deleted and the
    original is left as it was. If deleting the temporary file fails too, the
    original error is still the one raised, with a note naming the leftover file.

    Args:
        file_path: The file to replace. It must exist and be a regular file.
        expected_bytes: The contents the file had when it was read.
        expected_identity: The file's (st_dev, st_ino) from os.lstat, taken
            when it was read.
        new_bytes: The contents to write.

    Raises:
        FileChangedDuringRunError: If the file was changed, replaced, or
            turned into a link after it was read.
        OSError: If the temporary file can't be written, or the swap fails,
            as it can on Windows when another program has the file open.
    """
    # delete=False keeps the file after it's closed, because it must survive
    # until the swap. The "with" statement below closes it, which is what Ruff's
    # SIM115 rule wants to see on this line.
    temporary_file = tempfile.NamedTemporaryFile(  # noqa: SIM115
        mode="wb",
        dir=file_path.parent,
        prefix=f".{file_path.name}.",
        suffix=".tmp",
        delete=False,
    )
    temporary_path = Path(temporary_file.name)
    try:
        with temporary_file:
            temporary_file.write(new_bytes)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        shutil.copymode(file_path, temporary_path)
        current_status = file_path.lstat()
        is_same_file = (
            stat.S_ISREG(current_status.st_mode)
            and (
                current_status.st_dev,
                current_status.st_ino,
            )
            == expected_identity
        )
        if not is_same_file or file_path.read_bytes() != expected_bytes:
            raise FileChangedDuringRunError
        temporary_path.replace(file_path)
    except BaseException as original_error:
        # BaseException, not Exception, so that Ctrl+C also cleans up.
        try:
            temporary_path.unlink(missing_ok=True)
        except OSError as cleanup_error:
            # Keep the original error: it's the one the user needs. add_note
            # attaches extra text that's printed with the error's message.
            original_error.add_note(
                f"The temporary file {temporary_path} couldn't be deleted: "
                f"{cleanup_error}"
            )
        raise


def describe_os_error(error: OSError) -> str:
    """Describe a file-system error in a few words, for a skip reason.

    Args:
        error: The error raised.

    Any notes attached to the error are included, because replace_file_safely
    attaches one naming a temporary file it couldn't delete, and the user
    needs to know about that file; dropping the notes hid it.

    Returns:
        The system's description, such as "Permission denied", or, when the
        error carries none, its full text, followed by any attached notes.
    """
    description = error.strerror or str(error)
    for note in getattr(error, "__notes__", ()):
        description += f"; {note}"
    return description


def line_endings_in(text: str) -> set[str]:
    """List the kinds of line ending that occur in some text.

    Args:
        text: Text whose lines end in LF or CRLF.

    Returns:
        A set holding the CRLF string if any line ends in CRLF, and the LF
        string if any ends in LF alone; empty if the text has no line endings.
    """
    crlf_count = text.count("\r\n")
    line_endings: set[str] = set()
    if crlf_count:
        line_endings.add("\r\n")
    if text.count("\n") > crlf_count:
        line_endings.add("\n")
    return line_endings


def process_file(
    file_path: Path,
    line_ending_choice: str,
    join_trailing_space_breaks: bool,
    write_changes: bool,
    *,
    verify_with_marko: bool = False,
) -> FileReport:
    """Unwrap one file, or work out what unwrapping it would do.

    The steps, in order:

    1. Refuse the path if it is, or passes through, a link (see
       path_passes_through_link), or isn't a regular file. This is checked
       here, not only in the folder search, because process_file can be called
       directly. A named pipe with a Markdown name is refused before it is
       opened, because reading one waits forever.
    2. Read its bytes.
    3. Decode them strictly as UTF-8, after removing one UTF-8 byte-order mark
       if present; nothing is guessed about other encodings, because guessing
       wrong would corrupt the file.
    4. Unwrap the text, then encode it and put the byte-order mark back.
    5. Compare the new bytes with the original bytes. Equal bytes mean
       UNCHANGED, and nothing is written. Otherwise the outcome is UNWRAPPED
       if any line break was joined, or LINE_ENDINGS_ONLY if only the line
       endings were converted.
    6. In a dry run, stop there. Otherwise replace the file safely (see
       replace_file_safely), and report success only after that succeeds.

    Trap: whether the file changes is decided by comparing bytes, not by
    whether any lines were joined. That's how a conversion of line endings
    alone is reported as such, and how a file that would come out identical
    is never rewritten, which would change its timestamp and make backup and
    sync tools think it was edited.

    Expected problems with one file, such as a link, a special file, a
    permission error, invalid UTF-8, a lone carriage return, or a change made
    while the tool ran, become a SKIPPED report with a reason, so one bad file
    doesn't stop the others. Programming errors and interrupts aren't caught.

    Args:
        file_path: The Markdown file to process.
        line_ending_choice: "native", "lf", or "crlf".
        join_trailing_space_breaks: True if lines ending in two or more spaces
            may be joined.
        write_changes: True to write the result; False for a dry run, which
            never creates, changes, or replaces any file.
        verify_with_marko: True to also check every result with marko, as
            --verify-with-marko does; see unwrap_lines.

    Returns:
        A report of what happened, or would happen, to the file.

    Raises:
        KeyError: If line_ending_choice isn't one of the three choices.
    """

    def skipped(reason: str) -> FileReport:
        """Build the report for a file that can't be processed.

        Args:
            reason: Why, phrased to follow "Skipped, ".

        Returns:
            A SKIPPED report for this file.
        """
        return FileReport(file_path, FileOutcome.SKIPPED, problem_description=reason)

    if path_passes_through_link(file_path):
        return skipped("is, or is inside, a symbolic link")
    try:
        status_when_read = file_path.lstat()
        if not stat.S_ISREG(status_when_read.st_mode):
            return skipped("isn't a regular file")
        original_bytes = file_path.read_bytes()
    except OSError as read_error:
        return skipped(f"couldn't be read ({describe_os_error(read_error)})")

    has_byte_order_mark = original_bytes.startswith(UTF8_BYTE_ORDER_MARK)
    text_bytes = original_bytes.removeprefix(UTF8_BYTE_ORDER_MARK)
    try:
        original_text = text_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return skipped("isn't valid UTF-8")

    try:
        result = unwrap_text(
            original_text,
            line_ending_choice,
            join_trailing_space_breaks,
            verify_with_marko=verify_with_marko,
        )
    except UnsupportedLineEndingError as line_ending_error:
        return skipped(str(line_ending_error))
    new_bytes = result.new_text.encode("utf-8")
    if has_byte_order_mark:
        new_bytes = UTF8_BYTE_ORDER_MARK + new_bytes

    if new_bytes == original_bytes:
        return FileReport(file_path, FileOutcome.UNCHANGED)
    outcome = (
        FileOutcome.UNWRAPPED
        if result.line_breaks_removed > 0
        else FileOutcome.LINE_ENDINGS_ONLY
    )
    target_line_ending = LINE_ENDING_CHOICES[line_ending_choice]
    line_endings_changed = bool(
        line_endings_in(result.new_text)
        and line_endings_in(original_text) - {target_line_ending}
    )

    if write_changes:
        try:
            replace_file_safely(
                file_path,
                original_bytes,
                (status_when_read.st_dev, status_when_read.st_ino),
                new_bytes,
            )
        except FileChangedDuringRunError as changed_error:
            notes = "".join(
                f"; {note}" for note in getattr(changed_error, "__notes__", ())
            )
            return skipped("changed while it was being processed" + notes)
        except OSError as write_error:
            return skipped(f"couldn't be written ({describe_os_error(write_error)})")

    return FileReport(
        file_path,
        outcome,
        line_breaks_removed=result.line_breaks_removed,
        original_text=original_text,
        new_text=result.new_text,
        line_endings_changed=line_endings_changed,
    )


# --- Finding files ----------------------------------------------------------------


def is_hidden_name(name: str) -> bool:
    """Decide whether a file or folder name is hidden, such as ".git".

    Hidden folders are skipped when searching, because tools keep their own
    files there: rewriting Markdown inside .git would damage the repository.
    Windows' separate "hidden" file attribute isn't checked.

    Args:
        name: A single file or folder name, not a path.

    Returns:
        True if the name starts with a dot.
    """
    return name.startswith(".")


def has_markdown_suffix(name: str) -> bool:
    """Decide whether a file name ends in a Markdown extension, ignoring case.

    Args:
        name: A single file name.

    Returns:
        True for names ending in .md or .markdown, such as "README.MD".
    """
    return name.lower().endswith(MARKDOWN_FILE_SUFFIXES)


def find_markdown_files(input_paths: list[Path]) -> tuple[list[Path], list[FileReport]]:
    """Find the Markdown files named directly or contained in the given folders.

    Each path given is handled in order:

    - A path that is, or passes through, a symbolic link or junction is
      reported as skipped (see path_passes_through_link).
    - A regular file is selected if its name ends in .md or .markdown, ignoring
      case, even if the name is hidden, because the user asked for it by name.
      Any other file is reported as skipped.
    - A folder is searched through all its subfolders, which are entered in
      sorted order, as are the files in each, so the report is the same on
      every run and system. Hidden folders and files are passed over silently,
      and so are files that aren't Markdown, since the user didn't name them.
      Links found inside, to files or folders, are never followed; a link with
      a Markdown name, or one to a folder, is reported as skipped so the user
      can see what was left out. A Markdown-named entry that isn't a regular
      file, such as a named pipe, is reported as skipped and never opened. A
      subfolder that can't be read is reported as skipped, rather than quietly
      dropped, which is what Python's folder walk does unless told otherwise.
    - A path that doesn't exist is reported as skipped.

    A file reached more than once, through repeated or overlapping paths, is
    selected only the first time. Paths are compared as written, made absolute
    but not resolved, so this never follows a link; two different names for
    one file through a hard link are not merged.

    This never opens a file's contents or changes anything. process_file checks
    each selected file again before reading it, because the file system can
    change between the search and the processing.

    Args:
        input_paths: Files and folders named on the command line.

    Returns:
        A pair: the Markdown files to process, in the order found, and reports
        for the paths that had to be skipped, in the order found.
    """
    markdown_files: list[Path] = []
    skipped_reports: list[FileReport] = []
    selected_paths: set[str] = set()

    def skip(path: Path, reason: str) -> None:
        """Add a SKIPPED report for a path to the reports being collected.

        Args:
            path: The path being skipped.
            reason: Why, phrased to follow "Skipped, ".
        """
        skipped_reports.append(
            FileReport(path, FileOutcome.SKIPPED, problem_description=reason)
        )

    def select(path: Path) -> None:
        """Add a file to the selection, unless it was already selected.

        Args:
            path: A regular Markdown file.
        """
        # absolute and normpath make the path absolute and tidy without
        # following links, unlike resolve; normcase ignores letter case where
        # the system does, as on Windows.
        comparable_path = os.path.normcase(os.path.normpath(path.absolute()))
        if comparable_path not in selected_paths:
            selected_paths.add(comparable_path)
            markdown_files.append(path)

    def report_unreadable_folder(error: OSError) -> None:
        """Report a folder the search couldn't read; Path.walk calls this.

        Args:
            error: The error raised while reading the folder, which names it.
        """
        skip(
            Path(str(error.filename)), f"couldn't be read ({describe_os_error(error)})"
        )

    for input_path in input_paths:
        if path_passes_through_link(input_path):
            skip(input_path, "is, or is inside, a symbolic link")
            continue
        try:
            mode = input_path.lstat().st_mode
        except FileNotFoundError:
            skip(input_path, "doesn't exist")
            continue
        except OSError as status_error:
            skip(input_path, f"couldn't be read ({describe_os_error(status_error)})")
            continue

        if stat.S_ISREG(mode):
            if has_markdown_suffix(input_path.name):
                select(input_path)
            else:
                skip(input_path, "isn't a Markdown file (.md or .markdown)")
            continue
        if not stat.S_ISDIR(mode):
            skip(input_path, "isn't a regular file or folder")
            continue

        # Path.walk visits this folder and every folder below it, yielding each
        # folder's path and the names of its subfolders and files. It doesn't
        # follow links, and calls on_error for a folder it can't read.
        for folder_path, folder_names, file_names in input_path.walk(
            on_error=report_unreadable_folder
        ):
            entered_folder_names = []
            for folder_name in sorted(folder_names):
                subfolder_path = folder_path / folder_name
                if is_hidden_name(folder_name):
                    continue
                if subfolder_path.is_symlink() or subfolder_path.is_junction():
                    skip(subfolder_path, "is a symbolic link")
                    continue
                entered_folder_names.append(folder_name)
            # Slice assignment, folder_names[:] = ..., changes the list
            # Path.walk gave us in place, rather than making a new one, which
            # tells walk which folders to enter, and in what order.
            folder_names[:] = entered_folder_names

            for file_name in sorted(file_names):
                if is_hidden_name(file_name):
                    continue
                candidate_path = folder_path / file_name
                if candidate_path.is_symlink() or candidate_path.is_junction():
                    # Path.walk lists links to folders among the files.
                    if has_markdown_suffix(file_name) or candidate_path.is_dir():
                        skip(candidate_path, "is a symbolic link")
                    continue
                if not has_markdown_suffix(file_name):
                    continue
                try:
                    is_regular_file = stat.S_ISREG(candidate_path.lstat().st_mode)
                except OSError as status_error:
                    skip(
                        candidate_path,
                        f"couldn't be read ({describe_os_error(status_error)})",
                    )
                    continue
                if is_regular_file:
                    select(candidate_path)
                else:
                    skip(candidate_path, "isn't a regular file")

    return markdown_files, skipped_reports


# --- The command line -------------------------------------------------------------


def build_argument_parser() -> argparse.ArgumentParser:
    """Define the command line, whose options and defaults the README documents.

    The public command line is: one or more paths, as Path objects; --write,
    --check, and --show-diff, all off by default, with --write and --check
    refused together; --line-ending, one of native, lf, or crlf, default
    native; --join-trailing-space-breaks, off by default; and
    --verify-with-marko, off by default. Every default that decides whether a
    file changes is the cautious choice, so a command with no options can never
    change a file: it's a dry run, keeps each file's own line endings when
    there's nothing to join, and keeps two-space breaks. --verify-with-marko is
    the exception, off by default although it is the more cautious setting,
    because it needs marko, which most places running the tool don't have,
    and the bundled markdown-it-py makes it unnecessary for every known input
    (see second_reading_signature). The README and this parser must change
    together.

    --write and --check are a mutually exclusive group, so argparse itself
    rejects the pair with a usage error naming both. Trap: letting one quietly
    win would break a promise either way. If --write won, a CI job meant only
    to check would rewrite its checkout; if --check won, a user who asked for
    the files to be fixed would find them unchanged after a run that looked
    successful.

    --check means what formatters such as Black and Ruff mean by it, so it
    reads correctly in a CI workflow without a trip to the README. No other
    option should have "check" in its name: the marko option was called
    --cross-check until it was renamed to --verify-with-marko, with no alias
    kept, because the two names were easily confused.

    Returns:
        A parser whose parse_args returns a namespace with paths, write, check,
        show_diff, line_ending, join_trailing_space_breaks, and
        verify_with_marko. For --help it prints the help and exits with code
        0; for an invalid command line, including --write with --check, it
        prints the problem and exits with code 2, by raising SystemExit.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Join hard-wrapped lines in Markdown files, changing nothing else. "
            "Nothing is written unless --write is given."
        )
    )
    parser.add_argument(
        "paths", nargs="+", type=Path, help="Markdown files, or folders to search"
    )
    # A mutually exclusive group makes argparse refuse --write and --check
    # together, with its own usage error and exit code 2, before any file is
    # looked at; see the trap in the docstring.
    write_or_check_group = parser.add_mutually_exclusive_group()
    write_or_check_group.add_argument(
        "--write", action="store_true", help="change the files (default: dry run)"
    )
    write_or_check_group.add_argument(
        "--check",
        action="store_true",
        help=(
            "change nothing, and exit with code 3 if any file has lines to join; "
            "for automated checks such as CI"
        ),
    )
    parser.add_argument(
        "--show-diff",
        action="store_true",
        help="print each file's proposed changes as a unified diff",
    )
    parser.add_argument(
        "--line-ending",
        choices=sorted(LINE_ENDING_CHOICES),
        default="native",
        help="line ending to write (default: native, this system's own)",
    )
    parser.add_argument(
        "--join-trailing-space-breaks",
        action="store_true",
        help="also join lines that end in two or more spaces",
    )
    parser.add_argument(
        "--verify-with-marko",
        action="store_true",
        help=(
            "also verify every result with marko, a second, independent Markdown "
            "parser (needs marko installed, as in the locked environment)"
        ),
    )
    return parser


def describe_report(report: FileReport, write_changes: bool) -> str:
    """Write the one report line for a file.

    The wording keeps a dry run from ever being mistaken for a real write.

    The exact wording, which the tests and users rely on:

    - UNWRAPPED: "Unwrapped N line break(s): PATH" after writing, or "Would
      unwrap N line break(s): PATH" in a dry run, with "break" singular only
      for exactly one.
    - LINE_ENDINGS_ONLY: "Changed line endings only: PATH", or "Would change
      line endings only: PATH" in a dry run.
    - UNCHANGED: "No changes needed: PATH", in either mode.
    - SKIPPED: "Skipped, REASON: PATH", in either mode.

    Args:
        report: What happened to the file.
        write_changes: True if files were written; False for a dry run.

    Returns:
        The report line, without a newline. This only builds the string.
    """
    plural_suffix = "" if report.line_breaks_removed == 1 else "s"
    if report.outcome is FileOutcome.UNWRAPPED:
        verb = "Unwrapped" if write_changes else "Would unwrap"
        count = f"{report.line_breaks_removed} line break{plural_suffix}"
        return f"{verb} {count}: {report.file_path}"
    if report.outcome is FileOutcome.LINE_ENDINGS_ONLY:
        verb = "Changed" if write_changes else "Would change"
        return f"{verb} line endings only: {report.file_path}"
    if report.outcome is FileOutcome.UNCHANGED:
        return f"No changes needed: {report.file_path}"
    return f"Skipped, {report.problem_description}: {report.file_path}"


def print_diff(report: FileReport, write_changes: bool) -> None:
    """Print a file's changes as a unified diff, for the user to review.

    The preview is what a user approves before running with --write, so it
    must not hide anything. Lines are split exactly as the tool splits them,
    with split_into_lines.

    Trap: str.splitlines is the obvious way to split, but it also splits at
    characters that are ordinary content in Markdown, such as the Unicode line
    separator and form feed, so the preview showed line breaks that weren't in
    the file. An earlier version did this.

    A diff of lines can't show line endings, so whenever they change as well,
    a line says so: "(line endings will also change)" in a dry run, or "(line
    endings were also changed)" after writing. A file whose only change is its
    line endings gets that one line instead of a diff. This is a display for
    a person, not a patch that could be applied.

    Args:
        report: The report for a file that changed, or would change.
        write_changes: True if files were written; False for a dry run.
    """
    if report.outcome is FileOutcome.LINE_ENDINGS_ONLY:
        print("    (only the line endings differ)")
        return
    original_lines, _ = split_into_lines(report.original_text)
    new_lines, _ = split_into_lines(report.new_text)
    diff_lines = difflib.unified_diff(
        original_lines,
        new_lines,
        fromfile=f"{report.file_path} (before)",
        tofile=f"{report.file_path} (after)",
        # The lines have no endings, so don't add any to the diff's own lines.
        lineterm="",
    )
    for diff_line in diff_lines:
        print(diff_line)
    if report.line_endings_changed:
        tense = "were also changed" if write_changes else "will also change"
        print(f"    (line endings {tense})")


def main(command_line_arguments: list[str] | None = None) -> int:
    """Run the tool from the command line.

    The command line is parsed before the file system is touched. Then the
    paths are searched, and the paths that had to be skipped are reported, in
    the order found. Then each selected file is processed in turn, and its
    report line is printed as soon as it's done, followed by its diff if
    --show-diff was given and it changed. Printing each result straight away
    matters: if the run is interrupted, every file already written has
    already been reported. SKIPPED lines go to standard error, so they stand
    out, and everything else to standard output.

    At the end, a summary counts the unwrapped, line-endings-only, unchanged,
    and skipped files; in a dry run these are what would happen, and a
    reminder says nothing was changed. A failure with one file doesn't stop
    the others. The run isn't all-or-nothing: an interrupt or unexpected error
    can stop it after some files have been written.

    --check is a dry run whose exit code reports the result, for automated
    checks such as a CI job, which read only the exit code. Each file is
    reported exactly as in a dry run, so the log names every file that needs
    unwrapping, and the closing line says whether the check passed or failed
    in place of the dry-run reminder. Files with lines to join fail it, and so
    do skipped paths, because the check didn't cover them; the closing line
    counts both, so it always agrees with the exit code. Trap: deciding the
    closing line from the files needing joins alone prints "Check passed"
    above an exit code of 1 when a path was skipped and nothing else was
    wrong, which an earlier version did. A file whose only change would be
    its line endings, which an explicit --line-ending can cause, passes: Git
    can check the same commit out with LF on one machine and CRLF on another,
    and the check must give the same answer on both.

    Args:
        command_line_arguments: The arguments to use instead of the real
            command line, for tests. None means use the real command line.

    Returns:
        0 if every selected and named path was processed, including when
        nothing needed changing; 1 if any was skipped, or if a library the run
        needs is missing (see require_libraries), in which case nothing is
        processed; 3 with --check, if every path was processed and at least
        one file has lines to join. 1 outranks 3: a skipped path means the
        check didn't cover everything, and reporting 3 would hide that behind
        an ordinary result, so fixing the wrapped files would leave the run
        passing with a file never examined. --help exits with code 0, and an
        invalid command line with code 2, by raising SystemExit.
    """
    parsed_arguments = build_argument_parser().parse_args(command_line_arguments)
    try:
        require_libraries(parsed_arguments.verify_with_marko)
    except MissingDependencyError as error:
        print(error, file=sys.stderr)
        return 1
    check_only: bool = parsed_arguments.check
    # --check never writes; argparse has already refused it alongside --write,
    # so write_changes is False whenever check_only is True.
    write_changes: bool = parsed_arguments.write
    reports: list[FileReport] = []

    def report_and_record(report: FileReport) -> None:
        """Print one file's result, and its diff if asked, then remember it.

        Args:
            report: The file's report.
        """
        output_stream = (
            sys.stderr if report.outcome is FileOutcome.SKIPPED else sys.stdout
        )
        print(describe_report(report, write_changes), file=output_stream, flush=True)
        has_planned_or_completed_change = report.outcome in (
            FileOutcome.UNWRAPPED,
            FileOutcome.LINE_ENDINGS_ONLY,
        )
        if parsed_arguments.show_diff and has_planned_or_completed_change:
            print_diff(report, write_changes)
        reports.append(report)

    markdown_files, skipped_reports = find_markdown_files(parsed_arguments.paths)
    for skipped_report in skipped_reports:
        report_and_record(skipped_report)
    for file_path in markdown_files:
        report_and_record(
            process_file(
                file_path,
                parsed_arguments.line_ending,
                parsed_arguments.join_trailing_space_breaks,
                write_changes,
                verify_with_marko=parsed_arguments.verify_with_marko,
            )
        )

    def count(outcome: FileOutcome) -> int:
        """Count the recorded reports with a given outcome, for the summary.

        Args:
            outcome: The outcome to count.

        Returns:
            How many files had that outcome.
        """
        return sum(1 for report in reports if report.outcome is outcome)

    print(
        f"{len(reports)} file(s): {count(FileOutcome.UNWRAPPED)} unwrapped, "
        f"{count(FileOutcome.LINE_ENDINGS_ONLY)} line endings only, "
        f"{count(FileOutcome.UNCHANGED)} unchanged, "
        f"{count(FileOutcome.SKIPPED)} skipped."
    )
    files_needing_joins = count(FileOutcome.UNWRAPPED)
    skipped_paths = count(FileOutcome.SKIPPED)
    if check_only:
        # The closing line must agree with the exit code: a CI log that says
        # "Check passed" above a step that exited with 1 would mislead anyone
        # who reads the log rather than the status. A skipped path fails the
        # check, so it is named here as a failure, with any files needing
        # joins, rather than leaving the line to count joins alone.
        check_failures: list[str] = []
        if skipped_paths:
            check_failures.append(f"{skipped_paths} path(s) couldn't be processed")
        if files_needing_joins:
            check_failures.append(f"{files_needing_joins} file(s) need unwrapping")
        if check_failures:
            print(
                f"Check failed: {' and '.join(check_failures)}. No files were changed."
            )
        else:
            print("Check passed: no file needs unwrapping. No files were changed.")
    elif not write_changes:
        print("Dry run: no files were changed. Add --write to apply the changes.")
    if skipped_paths:
        return 1
    if check_only and files_needing_joins:
        return 3
    return 0


if __name__ == "__main__":
    # This runs only when the file is executed as a script, not when a test
    # imports it.
    sys.exit(main())
