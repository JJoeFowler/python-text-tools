"""Regression tests for every way the tool was found to corrupt Markdown.

Each case below came from an independent review, which ran small inputs
through the tool and found that it joined lines it must never join. Every one
of these tests was written, and seen to fail, before the code was fixed.

Most tests here are pairs: a protection test that the dangerous input comes back
unchanged, and a positive control that ordinary prose next to the same
structure is still joined. The controls matter because the easiest wrong fix is
to stop joining anything, which would pass every protection test while making
the tool useless.

All tests use unwrap_text with explicit LF endings, so the expected strings are
the same on every operating system.
"""

import sys
import time
from pathlib import Path

import pytest
import unwrap_markdown
from unwrap_markdown import (
    FileOutcome,
    UnsupportedLineEndingError,
    process_file,
    unwrap_text,
)


def unwrap_with_lf(markdown: str) -> str:
    """Unwrap Markdown text with the default options and LF line endings.

    The helper returns only the new text. Tests that care about the number of
    joins call unwrap_text directly instead.

    Args:
        markdown: The Markdown text to unwrap, with LF line endings.

    Returns:
        The unwrapped text.
    """
    return unwrap_text(markdown, "lf", False).new_text


# --- Fenced code ---------------------------------------------------------------


# Each case has a line inside fenced code that resembles a closing fence but
# isn't one, followed by two code lines that must stay separate. If the tool
# took the look-alike as the end of the code, it would join those two lines.
# A closing fence needs at most three spaces of indentation, the same quote
# depth as the opening fence, the same character, at least the same length,
# and nothing after it but spaces.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param(
            "```\n    ```\nfirst\nsecond\n```\n", id="indented-four-spaces-is-code"
        ),
        pytest.param("```\n> ```\nfirst\nsecond\n```\n", id="quote-marker-is-code"),
        pytest.param(
            "```\n```python\nfirst\nsecond\n```\n", id="info-string-cannot-close"
        ),
        pytest.param("````\n```\nfirst\nsecond\n````\n", id="shorter-fence-is-code"),
        pytest.param("```\n~~~\nfirst\nsecond\n```\n", id="other-character-is-code"),
        pytest.param("```\nfirst\nsecond\n", id="never-closed-protects-to-end"),
    ],
)
def test_unwrap_text_when_line_only_resembles_closing_fence_keeps_code_intact(
    markdown: str,
) -> None:
    """Code after a line that only looks like a closing fence is never joined.

    Opening a fence wrongly only stops some joins; closing one wrongly lets
    every code line after it be joined as prose, which corrupts the code. The
    review found two such false closes the first fix missed, so every way a line
    can almost close a fence is a case here.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above. In every case the look-alike
    # line is followed by "first" and "second", two code lines that would be joined
    # into one if the fence were taken as closed.

    # Act: unwrap with the default options, so the tool alone must decide whether
    # the look-alike line ends the code.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the document is exactly as it was and no join was counted, which
    # proves the look-alike line didn't end the code.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


# Each case has a genuine closing fence, followed by a wrapped paragraph that
# must be joined. Without these, a fix could pass the tests above by treating
# the whole rest of every file as code.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        pytest.param(
            "```\ncode\n```\nfirst\nsecond\n",
            "```\ncode\n```\nfirst second\n",
            id="same-fence",
        ),
        pytest.param(
            "```\ncode\n````\nfirst\nsecond\n",
            "```\ncode\n````\nfirst second\n",
            id="longer-fence",
        ),
        pytest.param(
            "```\ncode\n   ```  \nfirst\nsecond\n",
            "```\ncode\n   ```  \nfirst second\n",
            id="three-spaces-and-trailing-spaces",
        ),
        pytest.param(
            "- ```\n  code\n  more\n  ```\n\nfirst\nsecond\n",
            "- ```\n  code\n  more\n  ```\n\nfirst second\n",
            id="fence-inside-list-item",
        ),
    ],
)
def test_unwrap_text_when_fence_genuinely_closes_joins_prose_after_it(
    markdown: str, expected: str
) -> None:
    """Prose after a genuine closing fence is joined as usual.

    The positive control for the test above. Without it, a fix could pass by
    treating the whole rest of every file as code, and the tool would quietly
    stop unwrapping anything after the first code block.

    Args:
        markdown: A document from the table above.
        expected: The same document as it should come out, from the table.
    """
    # Arrange: the document and its expected result come from the table; each has a
    # code block that genuinely closes, in a different allowed way, and then a two-
    # line paragraph.

    # Act: unwrap with the default options, so the tool has to recognize the close
    # on its own.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the code is untouched and the paragraph after it was joined, which
    # proves the fence was recognized as closed.
    assert unwrapped_markdown == expected


# --- Indented code and structure inside a run of lines ---------------------------


# Each case has indented code, or a heading, where no paragraph is open: right
# after a heading, a thematic break, or a list marker. Indented code can't
# continue a paragraph that doesn't exist, so these lines are code and must
# keep their line breaks.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param("# Heading\n    first\n    second\n", id="code-after-heading"),
        pytest.param(
            "# Heading\n    - code\n    second\n", id="list-like-code-after-heading"
        ),
        pytest.param("***\n    first\n    second\n", id="code-after-thematic-break"),
        pytest.param("-     first\n      second\n", id="code-as-first-child-of-item"),
        pytest.param("- # Heading\n  next\n", id="heading-inside-list-item"),
        pytest.param("a\n- b\n    # title\n    next\n", id="heading-in-nested-item"),
        pytest.param(
            "> - item\n\n    first\n    second\n", id="quoted-list-does-not-leak"
        ),
        pytest.param(
            "    one\n    - fake\n\n    two\n    three\n",
            id="marker-inside-code-is-not-a-list",
        ),
    ],
)
def test_unwrap_text_when_code_or_heading_starts_without_open_paragraph_keeps_lines(
    markdown: str,
) -> None:
    """Code and headings that no paragraph is open for are never joined.

    Being in the same run of lines doesn't prove two lines are in the same
    paragraph. Right after a heading, a break, or a list marker, no paragraph is
    open, so an indented line there is code, and a heading inside a list item is
    a heading. The first draft joined both, corrupting code and swallowing
    headings into text.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each puts code or a heading
    # right where the old code assumed a paragraph was open, or lets list state from
    # one place leak into code somewhere else.

    # Act: unwrap with the default options, so the tool has to work out from the
    # lines before whether a paragraph is open.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: nothing changed, so every code line and heading kept its own line.
    assert unwrapped_markdown == markdown


# Each case is ordinary prose in a list, which must still be joined: the
# controls for the protections above.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        pytest.param(
            "- a\n  b\n- c\n  d\n", "- a b\n- c d\n", id="sibling-items-each-join"
        ),
        pytest.param(
            "- item\n  wraps\n\n```\ncode\nmore\n```\n\nfirst\nsecond\n",
            "- item wraps\n\n```\ncode\nmore\n```\n\nfirst second\n",
            id="list-then-fence-then-paragraph",
        ),
        pytest.param(
            "1.    four columns\n      of padding\n",
            "1.    four columns of padding\n",
            id="four-spaces-after-marker-is-still-prose",
        ),
    ],
)
def test_unwrap_text_when_list_items_hold_ordinary_prose_joins_them(
    markdown: str, expected: str
) -> None:
    """Wrapped prose in list items is still joined after the container fixes.

    The positive control for the list protections. Lists are the most common
    structure in notes; if the fixes made the tool give up on them, it would
    leave most of a notes file wrapped.

    Args:
        markdown: A document from the table above.
        expected: The same document as it should come out, from the table.
    """
    # Arrange: the document and its expected result come from the table; each is a
    # list whose items hold ordinary wrapped prose, including the widest padding
    # after a marker that is still prose, not code.

    # Act: use the normal joining path to show that list protection does not disable
    # legitimate continuations within an item.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: each item's prose became one line, and the markers, any code, and the
    # blank lines are unchanged.
    assert unwrapped_markdown == expected


# --- Lines that look like list markers but aren't list items with prose ----------


# Each case starts with a line a list-marker pattern would match, but which
# isn't a list item with text to continue: a thematic break written with
# spaces, an empty item, or a heading underline. Joining the next line onto it
# would turn the break or heading into a list item.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param("- - -\ntext\n", id="spaced-dash-thematic-break"),
        pytest.param("* * *\ntext\n", id="spaced-star-thematic-break"),
        pytest.param("-\ntext\n", id="empty-bullet-item"),
        pytest.param("1.\ntext\n", id="empty-numbered-item"),
        pytest.param("a\n-\ntext\n", id="single-dash-heading-underline"),
    ],
)
def test_unwrap_text_when_marker_line_has_no_prose_never_joins_next_line(
    markdown: str,
) -> None:
    """The line after a break, an empty item, or an underline is never joined to it.

    Each of these lines also matches a list-marker pattern, but none is a list
    item with text to continue. Joining the next line onto it turned a
    horizontal rule into a nested list, an empty item into a full one, and a
    heading into a list item.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each starts with a marker-
    # like line followed by a line of ordinary text.

    # Act: unwrap with the default options, so the tool has to see that the marker-
    # like line has no text to continue.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: nothing changed, so the break, item, or heading is as the writer made
    # it.
    assert unwrapped_markdown == markdown


# --- HTML --------------------------------------------------------------------------


# Each case is raw HTML whose lines must keep their breaks. A <pre> block or a
# comment can contain blank lines and still continue, so a blank line alone
# must not end the protection. Ordinary HTML blocks end at a blank line.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param(
            "<pre>\nfirst\n\nsecond\nthird\n</pre>\n", id="pre-spans-blank-line"
        ),
        pytest.param("text\n<div>\nalpha\nbeta\n</div>\n", id="html-after-text"),
        pytest.param(
            "> text\n> <pre>\n> one\n> two\n> </pre>\n", id="pre-inside-quote"
        ),
        pytest.param(
            "- item\n  <pre>\n  one\n\n  two\n  three\n  </pre>\n",
            id="pre-inside-list-item",
        ),
        pytest.param(
            "<!--\nfirst\n\nsecond\nthird\n-->\n", id="comment-spans-blank-line"
        ),
    ],
)
def test_unwrap_text_when_document_contains_raw_html_keeps_html_lines(
    markdown: str,
) -> None:
    """Raw HTML keeps every line break, through its real end.

    Inside a <pre> block or a comment, whitespace and line breaks are content,
    and a blank line doesn't end the block. The old code stopped protecting HTML
    at the first blank line and joined what came after, changing preformatted
    text.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each has raw HTML spanning
    # several lines, some across a blank line, some inside a quote or a list item.

    # Act: process each complete document so an HTML block crossing a blank line or
    # container boundary has to be recognized before edits are planned.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: every byte is unchanged, including the lines after a blank line inside
    # <pre> or a comment.
    assert unwrapped_markdown == markdown


# Each case ends an HTML block and is followed by a wrapped paragraph that must
# be joined, the controls for the protections above.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        pytest.param(
            "<div>\nx\n</div>\n\nfirst\nsecond\n",
            "<div>\nx\n</div>\n\nfirst second\n",
            id="after-ordinary-html-block",
        ),
        pytest.param(
            "<pre>\na\n\nb\n</pre>\n\nfirst\nsecond\n",
            "<pre>\na\n\nb\n</pre>\n\nfirst second\n",
            id="after-closed-pre",
        ),
    ],
)
def test_unwrap_text_when_html_block_has_ended_joins_prose_after_it(
    markdown: str, expected: str
) -> None:
    """Prose after the end of an HTML block is joined as usual.

    The positive control for the HTML protections: protecting HTML through its
    terminator must stop at the terminator, or one <div> at the top of a file
    would leave the whole file wrapped.

    Args:
        markdown: A document from the table above.
        expected: The same document as it should come out, from the table.
    """
    # Arrange: the document and its expected result come from the table; each has an
    # HTML block that ends, then a two-line paragraph.

    # Act: process HTML and following prose together, so an overbroad protection rule
    # cannot pass by leaving the entire file untouched.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the HTML is untouched and the paragraph after it was joined.
    assert unwrapped_markdown == expected


# --- Tables, heading underlines, and definitions -----------------------------------


# Each case is a run of lines that forms a table, a heading with a title on
# several lines, or a reference definition with its title on several lines.
# Their rows and lines can't be judged one at a time: the line that makes
# them what they are may come after the lines it affects.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param("| header |\n| --- |\nbody\nnext\n", id="single-column-table"),
        pytest.param("a | b\n--- | ---\n1 | 2\nmore\n", id="table-without-outer-pipes"),
        pytest.param("first\nsecond\n===\n", id="multiline-equals-heading"),
        pytest.param("first\nsecond\n---\n", id="multiline-dash-heading"),
        pytest.param(
            '[ref]: /url\n  "one\n  two"\n\n[ref]\n', id="multiline-definition-title"
        ),
    ],
)
def test_unwrap_text_when_run_forms_table_heading_or_definition_keeps_whole_run(
    markdown: str,
) -> None:
    """Every line of a table, multiline heading, or definition keeps its break.

    These can only be recognized from a later line: a table from its delimiter
    row, a heading from its underline, a definition's title from the definition.
    Judged one line at a time, their first lines look like prose, and joining
    them lost a table row and rewrote headings the user wrote.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; in each, the line that makes
    # it a table, heading, or definition comes after lines that look like ordinary
    # prose.

    # Act: unwrap with the default options, so the tool has to look ahead through
    # the whole run before joining anything in it.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: nothing changed, so every row, title line, and definition line is
    # still separate.
    assert unwrapped_markdown == markdown


# --- Inline syntax across a line break ------------------------------------------------


# Each case has a line break inside inline syntax, where Markdown doesn't treat
# the break as a plain space: inside a code span, a link destination, an HTML
# attribute, or around an unmatched backtick. Joining would change the code,
# make an invalid link valid, or change an attribute.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param("`first\n   second`\n", id="code-span"),
        pytest.param("[link](<first\nsecond>)\n", id="link-destination"),
        pytest.param('text <span title="a\n   b">text</span>\n', id="html-attribute"),
        pytest.param("a ` b\nc ` d\n", id="backtick-open-at-break"),
    ],
)
def test_unwrap_text_when_line_break_is_inside_inline_syntax_keeps_it(
    markdown: str,
) -> None:
    """A line break inside inline code, a link, or an HTML tag is never joined.

    Markdown turns a line break into a space only in ordinary text. Inside a
    code span, a link destination, or an HTML attribute it's treated
    differently, so joining changed code spacing, made an invalid link valid,
    and rewrote an attribute.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; in each, a backtick,
    # bracket, parenthesis, or angle bracket is still open at the line break.

    # Act: let the parser classify the apparent break, with the forced-break exception
    # off, to exercise inline-syntax protection independently of that option.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: nothing changed at that line break.
    assert unwrapped_markdown == markdown


# Each case has complete inline syntax on one line, followed by a wrapped line,
# the controls for the protections above: closed syntax must not block a join.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        pytest.param("a `code` here\nnext\n", "a `code` here next\n", id="code-span"),
        pytest.param(
            "[link](https://example.com) and\nmore\n",
            "[link](https://example.com) and more\n",
            id="link",
        ),
        pytest.param(
            "a <b>bold</b> word\nnext\n", "a <b>bold</b> word next\n", id="tag"
        ),
    ],
)
def test_unwrap_text_when_inline_syntax_is_closed_before_break_joins_line(
    markdown: str, expected: str
) -> None:
    """Inline syntax that closes on its own line doesn't stop the next join.

    The positive control for the inline protections. Notes are full of links and
    inline code; if any backtick or bracket blocked a join, most real paragraphs
    would stay wrapped.

    Args:
        markdown: A document from the table above.
        expected: The same document as it should come out, from the table.
    """
    # Arrange: the document and its expected result come from the table; each has
    # complete inline syntax on its first line, then a wrapped second line.

    # Act: use the ordinary joiner after the inline construct has closed, so simply
    # refusing every paragraph containing markup will fail the test.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the lines were joined, with the inline syntax copied exactly.
    assert unwrapped_markdown == expected


# --- Forced breaks and blank lines -------------------------------------------------


def test_unwrap_text_when_backslash_is_followed_by_spaces_keeps_the_break() -> None:
    """A backslash followed only by spaces at a line's end is left alone.

    It isn't a forced break in standard Markdown, but joining would put the
    backslash right against the next word, where it could escape that word's
    first character, such as a * meant as emphasis. Leaving it is the safe
    choice.
    """
    # Arrange: two lines where the first ends in a backslash and one space, the
    # smallest case of padding after a backslash.
    markdown = "one\\ \ntwo\n"

    # Act: process the padded backslash without opting into forced-break removal; a
    # soft-break classification alone must not remove this protected boundary.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: nothing changed, so the backslash still ends its line.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_line_has_only_spaces_and_tabs_treats_it_as_blank() -> None:
    """A line of only spaces and tabs separates paragraphs, like an empty line.

    Editors often leave invisible whitespace on blank lines. If the tool read
    such a line as text, it would join two paragraphs across it, merging them,
    and the user would never see why.
    """
    # Arrange: two one-word paragraphs separated by a line holding one space and one
    # tab, both kinds of invisible whitespace.
    markdown = "one\n \t\ntwo\n"

    # Act: process the whitespace-only separator with both adjacent paragraphs present,
    # so joining across a visually blank line cannot pass.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the paragraphs stay apart, and the whitespace line itself is
    # unchanged.
    assert unwrapped_markdown == markdown


# --- Front matter ---------------------------------------------------------------------


def test_unwrap_text_when_front_matter_ends_with_dots_joins_text_after_it() -> None:
    """Front matter may end with "..." as well as "---"; text after it is prose.

    YAML allows either ending. If the tool only knew "---", front matter ending
    in "..." would seem to run to the end of the file, and nothing after it
    would ever be unwrapped.
    """
    # Arrange: front matter opened by "---" and closed by "...", then a two-line
    # paragraph that should be joined.
    markdown = "---\ntitle: a\n...\nfirst\nsecond\n"

    # Act: process the full document so the front-matter boundary, not a manually sliced
    # body, determines where prose becomes joinable.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the front matter is untouched and the paragraph after it was joined,
    # so the "..." was recognized as its end.
    assert unwrapped_markdown == "---\ntitle: a\n...\nfirst second\n"


# --- Line endings that aren't LF or CRLF ----------------------------------------------


# Each case contains a carriage return that isn't followed by a line feed: the
# old Mac line ending, alone or mixed with others. The tool supports only LF
# and CRLF, so it must refuse such text rather than guess, and above all must
# never silently delete the carriage return, as an earlier version did.
@pytest.mark.parametrize(
    "text",
    [
        pytest.param("abc\r", id="final-lone-cr"),
        pytest.param("alpha\rbeta\ngamma\n", id="lone-cr-mid-text"),
        pytest.param("\r", id="only-a-cr"),
    ],
)
def test_unwrap_text_when_text_has_lone_carriage_return_raises(text: str) -> None:
    """Text with a lone carriage return is refused, not changed.

    A carriage return without a line feed after it is the old Mac line ending.
    The tool supports only LF and CRLF, and an earlier version silently deleted
    the carriage return instead, losing a character and reporting it as a line-
    ending change.

    Args:
        text: A document from the table above.
    """
    # Arrange: the text comes from the table above; each has a carriage return that
    # isn't followed by a line feed.

    # Act and Assert: combined, because pytest.raises has to wrap the call. The
    # error names the problem, so the file report can explain the skip.
    with pytest.raises(UnsupportedLineEndingError):
        unwrap_text(text, "lf", False)


def test_process_file_when_file_has_lone_carriage_return_skips_it_untouched(
    tmp_path: Path,
) -> None:
    """A file with a lone carriage return is skipped and left exactly as it was.

    The refusal above is only useful if it reaches the user as a skip with a
    reason, rather than an error that stops the run or a quiet rewrite.

    Args:
        tmp_path: A temporary folder provided by pytest.
    """
    # Arrange: a file whose wrapped lines would otherwise be joined, with a lone
    # carriage return at the end.
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_bytes(b"one\ntwo\r")

    # Act: process it with writing allowed, so only the refusal protects it.
    report = process_file(markdown_file, "lf", False, write_changes=True)

    # Assert: skipped, with a reason that names the line ending, and every byte
    # unchanged.
    assert report.outcome is FileOutcome.SKIPPED
    assert "carriage return" in report.problem_description
    assert markdown_file.read_bytes() == b"one\ntwo\r"


def test_unwrap_text_when_text_has_unicode_line_separator_keeps_it_as_content() -> None:
    """Characters that Python's splitlines treats as line breaks stay ordinary content.

    This passed before the fixes and is kept as a guard. str.splitlines would
    break the line at the Unicode line separator and the form feed, and the tool
    would then join or rewrite text around characters the writer put there
    deliberately.
    """
    # Arrange: a line containing a Unicode line separator and a form feed, wrapped
    # onto a second line, so the only real line break is the LF.
    markdown = "one\u2028two\fthree\nfour\n"

    # Act: unwrap at actual LF boundaries, so treating Unicode line separators or form
    # feeds as additional source lines changes the expected result.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: only the real line break was joined; both characters remain where they
    # were.
    assert unwrapped_markdown == "one\u2028two\fthree four\n"


# --- Cases found by cross-checking against other projects' test inputs ----------
# These were discovered by running Prettier's and mdformat's Markdown test
# inputs, and the CommonMark specification's examples, through the tool and
# comparing how each document rendered before and after. Cases adapting MIT
# material from Prettier or mdformat say so in their ids, and
# FIXTURE-PROVENANCE.md, next to this file, records each one's source,
# revision, changes, and license notice. The other rows are written from
# scratch to reproduce the same failures; the CommonMark examples are CC-BY-SA,
# so none is copied. The external inputs and the parser used to compare them
# were used only for development checks.


# Each case has inline syntax that is opened on one line and still open two or
# more lines later. An earlier version checked only the line just before each
# break, so once one break had been refused, the next one was joined. The
# whole paragraph so far has to be checked.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param("``\nfirst \n``\n", id="code-span-over-three-lines"),
        pytest.param(
            'text <span title="line 1\n  line 2\n">text</span> text\n',
            id="html-attribute-over-three-lines-adapted-from-prettier",
        ),
        pytest.param("a <!--\nb\n-->\n", id="inline-comment-over-three-lines"),
        pytest.param(
            "[[a\nb c\nd]]\n", id="brackets-over-three-lines-adapted-from-prettier"
        ),
        pytest.param("x]] y [[z\nw]]\n", id="close-before-open-adapted-from-prettier"),
        pytest.param("[\nlabel\n]: /url\nafter\n", id="definition-label-over-lines"),
    ],
)
def test_unwrap_text_when_inline_syntax_stays_open_across_lines_keeps_every_break(
    markdown: str,
) -> None:
    """Syntax still open several lines later protects every line break inside it.

    Found by the cross-check against other projects' inputs: once one join had
    been refused, the next line break was checked against only the line before
    it, which looked closed, so it was joined. The whole paragraph so far has to
    be checked.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each opens inline syntax on
    # its first line that is still open at the second line break.

    # Act: process the entire multiline construct, not just its first boundary, so
    # forgetting an open construct on a subsequent line fails the test.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: nothing changed, so no line break inside the open syntax was joined.
    assert unwrapped_markdown == markdown


# Each case has a block quote, or a heading underline, inside a list item,
# indented to the item's text. Quote markers there are more than three spaces
# from the margin, so they weren't recognized, and the quote was joined into
# the item's paragraph.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        pytest.param(
            "11. first\n    > quoted\n    > more\n",
            "11. first\n    > quoted more\n",
            id="quote-in-numbered-item-adapted-from-mdformat",
        ),
        pytest.param(
            "   -    item 1\n        > quote\n",
            "   -    item 1\n        > quote\n",
            id="quote-under-padded-item-adapted-from-prettier",
        ),
        pytest.param(
            "> - list in quote\n>   - item 2\n>     across lines\n"
            ">     > quote\n>     > more\n",
            "> - list in quote\n>   - item 2 across lines\n>     > quote more\n",
            id="quote-in-nested-quoted-item-adapted-from-prettier",
        ),
        pytest.param(
            "- in list\n    - in list\n      heading\n      =======\n",
            "- in list\n    - in list\n      heading\n      =======\n",
            id="heading-underline-in-nested-item-adapted-from-prettier",
        ),
    ],
)
def test_unwrap_text_when_list_item_holds_quote_or_heading_keeps_it_separate(
    markdown: str, expected: str
) -> None:
    """A quote or heading inside a list item is never joined into the item's text.

    Since the block parser, a wrapped quote inside a list item is itself
    joined, because the parser can show both lines are in the same quote in
    the same item; the two quote rows expect that, and markdown-it renders
    them the same before and after. What must never happen is the quote being
    pulled into the item's own paragraph.

    Found by the cross-check: quote markers and heading underlines indented to a
    list item's text are more than three spaces from the margin, so they went
    unrecognized, and the quote or heading was swallowed into the item's
    paragraph.

    Args:
        markdown: A document from the table above.
        expected: The same document as it should come out, from the table.
    """
    # Arrange: the document and its expected result come from the table; each has a
    # quote or underlined heading inside a list item, and one also has prose in the
    # item that should still be joined.

    # Act: run on the whole list item so the parser must distinguish its joinable prose
    # from the nested quote or heading.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the quote or heading is still separate, and only the item's own prose
    # was joined.
    assert unwrapped_markdown == expected


# --- Cases from the second independent review ------------------------------------
# These were found by the second review, by hand and with a generator that
# combines lists, quotes, code, and indentation. They share one cause: the
# tool decided which list or quote a line belonged to from how the line
# looked, not from the containers actually open at that point. Every case was
# written as a test and seen to fail before the design was changed.


# Each row is a document whose code or structure was changed because the tool
# misjudged which container a line belonged to. The comment above each row
# names the mistake the row isolates.
@pytest.mark.parametrize(
    "markdown",
    [
        # Second review, finding 5. Indented code containing three backticks was taken
        # as a fence opener, so the real fence below was taken as its close, and the
        # real fence's two code lines were joined.
        pytest.param(
            "    ```\n\n```\na\nb\n```\n", id="backticks-in-indented-code-hide-fence"
        ),
        # Second review, finding 5. The same mistake inside a list item: six columns is
        # code relative to the item's text at column two.
        pytest.param(
            "- item\n\n      ```\n\n```\na\nb\n```\n",
            id="backticks-in-list-code-hide-fence",
        ),
        # Second review, finding 6. Inside a fence that is quoted once, "> ```" is a
        # code line holding a literal ">"; removing every quote marker made it look like
        # the close, and the two code lines after it were joined.
        pytest.param(
            "> ```\n> > ```\n> alpha\n> beta\n> ```\n",
            id="extra-quote-marker-inside-quoted-fence",
        ),
        # Second review, finding 6. An unindented fence after a fence in a list item
        # ends the list and opens new code; it was taken as the list fence's close, and
        # the outer code's lines were joined.
        pytest.param("- ```\n```\nalpha\nbeta\n", id="dedented-fence-opens-outer-code"),
        # Second review, finding 7. A heading at the margin ends the list, so the
        # indented lines under it are code; stale list state made them look like item
        # text.
        pytest.param(
            "- item\n# Heading\n    alpha\n    beta\n",
            id="heading-ends-list-before-code",
        ),
        # Second review, finding 7. An unindented fence ends the list too; skipping list
        # state for code left the list open, and the code after the fence was joined.
        pytest.param(
            "- item\n\n```\nfoo\n```\n    alpha\n    beta\n",
            id="fence-ends-list-before-code",
        ),
        # Second review, finding 7. A blank line with no ">" ends a block quote; the
        # next quote is a new one, so the first quote's list doesn't contain its code.
        pytest.param(
            "> - item\n\n>     alpha\n>     beta\n", id="blank-line-ends-quoted-list"
        ),
        # Second review, finding 7. An empty list item can't continue past a blank line,
        # so the indented lines after it are top-level code, not the item's text.
        pytest.param("-\n\n    alpha\n    beta\n", id="empty-item-does-not-hold-code"),
        # Second review, finding 8. Both lines have one ">", but the first quote is
        # inside the list and the second is at the margin; joining moved one quote into
        # the other.
        pytest.param(
            "- item\n  > quote\n> outer\n", id="quote-outside-list-is-separate"
        ),
    ],
)
def test_unwrap_text_when_line_leaves_or_misjudges_its_container_keeps_it_separate(
    markdown: str,
) -> None:
    """A line is joined only into the paragraph its real container holds.

    Second review, findings 5 to 8: the reviewer showed the tool joining code
    lines and merging two quotes, because it guessed a line's list item or
    quote from the line's appearance. Every row was a real corruption. Matching
    a line's look, such as its indentation or its number of ">" markers, can't
    tell which list item or quote it belongs to; only the containers open at
    that point can. That is what this test pins.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above. Each is the smallest
    # input found for its mistake, so a failure points at one container rule
    # rather than at several interacting ones.

    # Act: unwrap the whole document with the default options and LF endings,
    # because the container a line belongs to is decided by the lines before
    # it, so only a run over the full document can exercise the decision.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the text is unchanged and no join was counted. A tool that
    # misjudged the container would have joined at least one pair of lines,
    # so both checks would fail, and they rule out a join that happened to
    # leave the same text.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


# Each row is the ordinary case beside one of the mistakes above, which must
# still be joined. Without these, the container fixes could pass by refusing
# to join anything near a list, quote, or fence.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        # Prose after indented code and a real fence pair, with blank lines.
        pytest.param(
            "    ```\n\n```\na\nb\n```\n\nfirst\nsecond\n",
            "    ```\n\n```\na\nb\n```\n\nfirst second\n",
            id="prose-after-indented-code-and-fence",
        ),
        # Quoted prose after a quoted fence that genuinely closes.
        pytest.param(
            "> ```\n> code\n> more\n> ```\n> first\n> second\n",
            "> ```\n> code\n> more\n> ```\n> first second\n",
            id="quoted-prose-after-quoted-fence",
        ),
        # A quote that continues through a quoted blank line is one quote,
        # so its second paragraph joins.
        pytest.param(
            "> one\n>\n> two\n> three\n",
            "> one\n>\n> two three\n",
            id="quote-continues-through-quoted-blank",
        ),
        # Prose at the margin after a list ends with a heading.
        pytest.param(
            "- item\n# Heading\nfirst\nsecond\n",
            "- item\n# Heading\nfirst second\n",
            id="prose-after-heading-that-ends-list",
        ),
        # A wrapped quote inside a list item, at its own item's indentation.
        pytest.param(
            "- item\n  > quote\n  > more\n",
            "- item\n  > quote more\n",
            id="wrapped-quote-inside-list-item",
        ),
    ],
)
def test_unwrap_text_when_container_is_established_still_joins_its_prose(
    markdown: str, expected: str
) -> None:
    """Prose whose container is established is joined, next to each tricky case.

    These are the positive controls for the container test above. The safe
    way to fix a misjudged container is to track containers properly, not to
    stop joining near them; these rows fail if a fix does the latter.

    Args:
        markdown: A document from the table above.
        expected: The same document with only the established prose joined.
    """
    # Arrange: the document and its expected result come from the table. Each
    # sits next to one of the mistakes above, so it exercises the same
    # container rule from the side where joining is right.

    # Act: unwrap the whole document with the default options and LF endings,
    # the same way as the protection test, so the two differ only in input.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the established prose became one line, and every marker, code
    # line, and blank line is where it was. A fix that refused every join near
    # a container would leave the prose wrapped and fail here.
    assert unwrapped_markdown == expected


# Each row has inline syntax that a simple scan wrongly takes as closed before
# the line break: the comment above each row names the misleading character.
@pytest.mark.parametrize(
    "markdown",
    [
        # Second review, finding 9. An escaped backtick, "\`", is a literal; the real
        # code span starts at the second backtick and is still open at the break.
        # Pairing the two backticks closed it, and joining changed the code's spacing.
        pytest.param("a \\` literal `code\n    more` end\n", id="escaped-backtick"),
        # Second review, finding 9. A ">" inside a quoted attribute value doesn't end
        # the tag; the attribute, and the tag, are still open at the break.
        pytest.param('a <span title="x>\n    y"> z\n', id="angle-bracket-in-attribute"),
        # Second review, finding 9. A ">" inside a comment doesn't end it; only "-->"
        # does.
        pytest.param("a <!-- x>\n    y --> z\n", id="angle-bracket-in-comment"),
        # Second review, finding 9. A tab at the end of a line is kept in the rendered
        # text, unlike trailing spaces, so removing it at a join changes the content.
        pytest.param("one\t\ntwo\n", id="trailing-tab"),
    ],
)
def test_unwrap_text_when_inline_syntax_only_looks_closed_keeps_the_break(
    markdown: str,
) -> None:
    """A break inside inline syntax that only looks closed is never joined.

    Second review, finding 9: the reviewer showed an escaped backtick, a ">"
    in an attribute, a ">" in a comment, and a trailing tab each fooling the
    inline scan into a join that changed code or HTML. A scan that pairs
    every two backticks, or treats any ">" as the end of a tag, is fooled this
    way; it has to follow the construct that's actually open.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each holds exactly
    # one misleading character before the break, so a failure names the rule
    # the scan got wrong.

    # Act: unwrap with the default options and LF endings, so the decision at
    # the break rests on the inline scan alone, with no forced break or block
    # structure that could keep the lines apart.
    unwrapped_markdown = unwrap_with_lf(markdown)

    # Assert: the text is unchanged, so the code span's spacing, the
    # attribute, the comment, or the tab survived exactly.
    assert unwrapped_markdown == markdown


# Each row was found by the generated stress test that the second review
# recommended (finding 14): small documents built from combinations of quotes,
# list markers, indentation, and content, checked against markdown-it. Each is
# the smallest failing document in its group. The comment above each row
# names the rule it isolates.
@pytest.mark.parametrize(
    "markdown",
    [
        # A list marker below a list item it's not indented into starts a new
        # item, whatever its number. Taking "2. ~~~" as a lazy continuation of
        # the first item's paragraph left that item open, so the indented line
        # after it was joined onto "2. ~~~".
        pytest.param("1. m](u)\n2. ~~~\n    [l\n", id="sibling-item-numbered-two"),
        # The same mistake with a heading in the second item: "    </pre>" was
        # joined onto it.
        pytest.param("1) ===\n2. # h\n    </pre>\n", id="sibling-item-holding-heading"),
        # An empty "1) " can't interrupt the quote's paragraph, so it's
        # paragraph text, but joining ">a" onto it made "1) a", which is a
        # list item: the join itself created a block.
        pytest.param("> | a |\n1) \n>a\n", id="join-onto-empty-marker-line"),
        # The same with "-" as the paragraph line joined onto.
        pytest.param(">a  \n\t~~~\n-\n>| a |\n", id="join-onto-empty-bullet-line"),
        # A "-" indented by a tab, four columns, is too far in to be a heading
        # underline, so it's paragraph text. Taking it as an underline ended
        # the paragraph early, so "2. -->" was later joined onto "===".
        pytest.param(
            '  z">\n\t-\n    c` d\n===\n2. -->\n',
            id="tab-indented-dash-is-not-underline",
        ),
    ],
)
def test_unwrap_text_when_join_would_create_or_misplace_list_item_keeps_lines(
    markdown: str,
) -> None:
    """A join never creates a list item, or lands in a list item that has ended.

    Found by the generated stress test the second review recommended. The
    last three rows show an over-broad guess changing how the lines after it
    are read: a heading underline too far indented, and lines starting with
    a tag that aren't HTML blocks. Two other rules were wrong: a numbered
    marker below an item it isn't indented into starts a new item, even if it
    isn't "1."; and a paragraph line that is
    only paragraph text because an empty marker can't interrupt a paragraph
    becomes a real list item once text is joined onto it.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each is the smallest
    # generated document that showed its rule being broken, so a failure here
    # points at one decision about list items.

    # Act: unwrap the whole document with the default options and LF endings,
    # since whether a marker starts an item depends on the containers open on
    # the lines before it.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the text is unchanged and no join was counted, so no list item
    # was created and no line was joined into an item that had already ended.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


def test_unwrap_text_when_items_are_numbered_siblings_joins_each_items_text() -> None:
    """Numbered sibling items each keep their own wrapped text, joined separately.

    The positive control for the test above. "1." followed by "2." is the most
    common list there is; the fix for sibling items must make the second
    marker start its own item, not stop the tool from joining inside items.
    """
    # Arrange: two numbered items, each wrapped onto an indented line, so each
    # has one join to make and the second marker must start a new item.
    markdown = "1. first\n   wraps\n2. second\n   wraps too\n"

    # Act: unwrap both siblings in one call, so continuation handling must retain the
    # second item as a separate container.
    result = unwrap_text(markdown, "lf", False)

    # Assert: each item's continuation was joined onto that item's own line,
    # two joins in all, and the second marker still starts its own line.
    assert result.new_text == "1. first wraps\n2. second wraps too\n"
    assert result.line_breaks_removed == 2


# Each of the first three rows has a quoted paragraph followed, without a ">",
# by a list marker not numbered 1. The marker starts a new list and closes the
# quote: markdown-it-py, marko, and pandoc all read it that way. The
# round-two parser thought the specification made it a lazy continuation of
# the quote instead, and guessed wrongly where the code or HTML after it was.
# The last row is a table whose delimiter row has no pipes. All were found by
# the longer generated stress test (second review, finding 14).
@pytest.mark.parametrize(
    "markdown",
    [
        # Under markdown-it, ">     `x" is code in a new quote, and ">a" is a
        # paragraph after it; joining them put "a" inside the code.
        pytest.param(
            "  > \\`a `b\n2. # h\n>     `x\n>a\n", id="numbered-two-after-quote"
        ),
        # Under markdown-it, "  > </pre>" starts raw HTML; joining "a" onto it
        # changed HTML into a paragraph.
        pytest.param(
            "  > m](u)\n2. a\t\n  > </pre>\n  > a  \n> > y`\n",
            id="numbered-two-then-html-in-quote",
        ),
        # Under markdown-it, the list item holds "<div>" and "> q" as HTML, and
        # ">     ---" is code in a new quote; joining moved it into the HTML.
        pytest.param(
            "> a\t\n      m](u)\n2. <div>\n   > q\n>     ---\n",
            id="numbered-two-holding-html",
        ),
        # A table's delimiter row may lack pipes when its header has them: "---"
        # under "| - |" makes a table, not a heading, and "a" and "`x" are two
        # of its rows. Reading "---" as an underline joined them into one row.
        pytest.param("| - |\n   ---\na\n   `x\n", id="table-delimiter-without-pipes"),
    ],
)
def test_unwrap_text_when_list_follows_quoted_paragraph_keeps_code_and_html(
    markdown: str,
) -> None:
    """After a list that closes a quote, later code, HTML, and table rows stay.

    Found by the longer generated stress test, when the round-two parser
    misread where a quote ended and joined lines into code, raw HTML, or a
    table row further down. The documents are kept because they still show
    whether a reading of the quote's end is right: each has only breaks that
    must be kept, so any join at all is wrong.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above. Each is the smallest
    # generated document where a join after the list marker changed what
    # markdown-it renders.

    # Act: unwrap the whole document with the default options and LF endings,
    # since where the quote ends depends on the lines before the marker.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the text is unchanged and no join was counted, so the code, the
    # HTML, and the table rows were all left alone.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


def test_unwrap_text_when_list_follows_quoted_paragraph_joins_later_prose() -> None:
    """After a list that closes a quote, ordinary prose is still joined.

    The positive control for the test above. The round-two version stopped
    joining after such a marker until a blank line, and a fix that stopped
    joining for the rest of the document would pass the test above while
    leaving the rest of a long notes file wrapped.
    """
    # Arrange: a quote followed by "2. b", which starts a list, then a blank
    # line, then an unindented two-line paragraph at the top level.
    markdown = "> a\n2. b\n\nfirst\nsecond\n"

    # Act: process the quote, list and later paragraph together, to show that earlier
    # container structure doesn't suppress the later top-level join.
    result = unwrap_text(markdown, "lf", False)

    # Assert: only the final paragraph was joined, one join, and the quote
    # and the list are untouched.
    assert result.new_text == "> a\n2. b\n\nfirst second\n"
    assert result.line_breaks_removed == 1


# Third review, findings 1 to 4: each row is the reviewer's reproduction of a
# document where the tool's own block reading disagreed with markdown-it about
# which block a line belongs to, so it joined lines inside code or raw HTML.
# Each row's comment names the finding, what the tool got wrong, and the line
# that was damaged.
@pytest.mark.parametrize(
    "markdown",
    [
        # Finding 1. The four spaces before the second ">" made the tool close
        # the quoted fence; markdown-it keeps the code open, so "b" and "c" are
        # code lines, and joining them put them on one code line.
        pytest.param(
            "> ```\n    > a\n> b\n> c\n", id="quoted-fence-with-overindented-marker"
        ),
        # Finding 1. The same with a quoted <pre> block: its raw HTML lines
        # "b" and "c" were joined.
        pytest.param(
            "> <pre>\n    > a\n> b\n> c\n", id="quoted-html-with-overindented-marker"
        ),
        # Finding 1, the other direction: markdown-it opens a fence at the
        # over-indented quote marker, which the tool never opened, so the code
        # lines "a" and "b" were joined.
        pytest.param(
            ">\n    > ```\n> a\n> b\n", id="overindented-quote-marker-opens-fence"
        ),
        # Finding 2. "    <div>" is less indented than the padded item's text,
        # so markdown-it ends the list and starts indented code there; the tool
        # took it as a lazy line and joined the code lines " b" and " c".
        pytest.param(
            "-    a\n    <div>\n     b\n     c\n",
            id="underindented-padded-item-exposes-code",
        ),
        # Finding 3. "١" is an Arabic-Indic digit, not an ASCII one, so "١."
        # isn't a list marker and "   <pre>" starts raw HTML at the top level;
        # the tool read a list and joined the HTML lines "b" and "c".
        pytest.param("١. a\n   <pre>\nb\nc\n", id="arabic-indic-digit-period"),
        # Finding 3. The same with a fullwidth digit, the other common non-ASCII
        # digit, so a fix for one script alone fails.
        pytest.param("１. a\n   <pre>\nb\nc\n", id="fullwidth-digit-period"),
        # Finding 3. The same with ")" after the digit, the other marker form.
        pytest.param("١) a\n   <pre>\nb\nc\n", id="arabic-indic-digit-parenthesis"),
        # Finding 4. "[a\]]" is a valid label with an escaped "]", so the line
        # is a link definition, and "   </pre>" after it starts raw HTML that
        # holds the quote-like lines; the tool joined "> a" and "> b".
        pytest.param(
            "[a\\]]: /u\n   </pre>\n> a\n> b\n",
            id="escaped-reference-label-before-raw-html",
        ),
        # Finding 4. The same with the label split over two lines.
        pytest.param(
            "[a\nb]: /u\n   </pre>\n> a\n> b\n",
            id="multiline-reference-label-before-raw-html",
        ),
    ],
)
def test_unwrap_text_when_block_reading_is_misjudged_keeps_code_and_html(
    markdown: str,
) -> None:
    """Lines that markdown-it places in code or raw HTML are never joined.

    Third review, findings 1 to 4: in each document the tool's own block
    reading put a line in a different block than markdown-it does, and the
    join that followed changed code or raw HTML, or deleted a list item. A
    join is only safe where the line break is an ordinary soft break inside a
    paragraph, and these show that guessing where paragraphs are, from how
    lines look, gets that wrong in ways no single rule fixes. Each row failed
    on the round-three code before the fix.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each is the reviewer's
    # smallest reproduction, so a failure points at one misjudged block.

    # Act: unwrap the whole document with the default options and LF endings,
    # since which block a line is in depends on the lines before it.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the text is unchanged and no join was counted, so the code, the
    # raw HTML, and the list item all survived exactly. Checking the count as
    # well catches a join that was made and then undone elsewhere in the text.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


# Positive controls for the test above: the same structures, read the same
# way by every renderer, still have their prose joined. Without them, a fix
# that refused to join anything near a quote, fence, list, or definition would
# pass the protection tests while making the tool useless.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        # A quoted fence that closes normally, then a paragraph outside it.
        pytest.param(
            "> ```\n> a\n> b\n> ```\n\nfirst\nsecond\n",
            "> ```\n> a\n> b\n> ```\n\nfirst second\n",
            id="closed-quoted-fence-then-prose",
        ),
        # A padded item whose continuation is indented to match its text.
        pytest.param("-    a\n     b\n", "-    a b\n", id="padded-item-matched-indent"),
        # Numbered prose in a non-ASCII script is ordinary text and still wraps.
        pytest.param("١. a\nb\n", "١. a b\n", id="non-ascii-numbered-prose"),
        # A simple definition, a blank line, then ordinary prose.
        pytest.param(
            "[x]: /u\n\nfirst\nsecond\n",
            "[x]: /u\n\nfirst second\n",
            id="definition-then-prose",
        ),
    ],
)
def test_unwrap_text_when_structure_is_unambiguous_still_joins_prose(
    markdown: str, expected: str
) -> None:
    """Prose next to quotes, fences, lists, and definitions is still joined.

    The positive control for third-review findings 1 to 4. Each row uses the
    same kind of structure as a protection row, laid out so that every
    renderer reads it the same way, so the protection has to come from
    reading the structure, not from avoiding it.

    Args:
        markdown: A document from the table above.
        expected: The same document with its prose joined.
    """
    # Arrange: each row pairs an unambiguous wrapped paragraph with a nearby structure
    # that caused a previous false positive; the expected text joins only the ordinary
    # prose.

    # Act: run the same default joining path used by the negative controls; preserving
    # every paragraph would fail this positive control.
    result = unwrap_text(markdown, "lf", False)

    # Assert: exactly the one prose break was joined, so the structure next to
    # it neither blocked the join nor was itself changed.
    assert result.new_text == expected
    assert result.line_breaks_removed == 1


# Third review, findings 5 and 6: each row is the reviewer's reproduction of a
# line break inside a link title or inline code that the tool's inline scan
# thought was outside it.
@pytest.mark.parametrize(
    "markdown",
    [
        # Finding 5. The ")" is inside the title's quotes, so it doesn't end the
        # link; the break is inside the title, and joining changed the title.
        pytest.param('a [link](u "a)\nb")\n', id="parenthesis-in-double-quoted-title"),
        # Finding 5. The same with a single-quoted title.
        pytest.param(
            "a [x](u 'title)\nmore')\n", id="parenthesis-in-single-quoted-title"
        ),
        # Finding 5. A ")" inside an angle-bracket destination doesn't end the
        # link either; the break is in the title that follows it.
        pytest.param(
            'a [x](<foo)> "title\nmore")\n', id="parenthesis-in-angle-destination"
        ),
        # Finding 5. A parenthesized title was already kept; this row makes sure
        # a fix for quoted titles doesn't break it.
        pytest.param("a [x](u (title\nmore))\n", id="parenthesized-title"),
        # Finding 6. "<foo `code>" isn't a valid tag, so the backtick opens
        # inline code that runs to the next line; the scan skipped the "tag",
        # missed the backtick, and joining removed the code's indentation.
        pytest.param("a <foo `code>\n  continued`\n", id="invalid-tag-hides-code-span"),
        # Finding 6. The same with an invalid link: "bad `x" isn't a valid
        # destination, so the backtick opens inline code.
        pytest.param("a [x](bad `x)\n  y`\n", id="invalid-link-hides-code-span"),
    ],
)
def test_unwrap_text_when_break_is_inside_title_or_code_keeps_it(
    markdown: str,
) -> None:
    """A break inside a link title or inline code is never joined.

    Third review, findings 5 and 6: a newline inside a link title is part of
    the title, and one inside inline code keeps the code's spacing, so neither
    is an ordinary soft break. The tool's scan skipped over things that looked
    like complete links or tags, and missed the title or code that was really
    open. Each row except the parenthesized title failed on the round-three
    code before the fix; that row already passed and guards the fix.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each has exactly one
    # line break, inside the title or code, so any join is the wrong one.

    # Act: unwrap with the default options and LF endings, so the decision
    # rests on the inline reading alone.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the text is unchanged and no join was counted, so the title and
    # the code kept their exact content.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


def test_unwrap_text_when_joining_trailing_space_breaks_still_keeps_code_spans() -> (
    None
):
    """The trailing-space option never joins a break inside inline code.

    Third review, finding 6, which asked for one case with the option on:
    the option only turns two-space forced breaks into spaces, so it must not
    become permission to join inside a literal. The break here ends in two
    spaces and is inside a code span hidden behind an invalid tag; it failed
    on the round-three code before the fix.
    """
    # Arrange: the invalid-tag document from the table above, with two spaces
    # at the end of the first line so the option applies to that break.
    markdown = "a <foo `code>  \n  continued`\n"

    # Act: unwrap with the trailing-space option on and LF endings.
    result = unwrap_text(markdown, "lf", True)

    # Assert: the text is unchanged and no join was counted, so the option
    # didn't override the protection of the code span.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        # Each closed link form, then wrapped prose after it.
        pytest.param(
            'a [x](u "t") b\nc\n', 'a [x](u "t") b c\n', id="double-quoted-title"
        ),
        pytest.param(
            "a [x](u 't') b\nc\n", "a [x](u 't') b c\n", id="single-quoted-title"
        ),
        pytest.param(
            "a [x](u (t)) b\nc\n", "a [x](u (t)) b c\n", id="parenthesized-title"
        ),
        pytest.param(
            'a [x](<foo)> "t") b\nc\n',
            'a [x](<foo)> "t") b c\n',
            id="angle-destination-with-parenthesis",
        ),
        # A valid tag, then wrapped prose.
        pytest.param("a <b>x</b> y\nz\n", "a <b>x</b> y z\n", id="valid-tag"),
        # Fourth review, finding 4: a break inside a link's label text is an
        # ordinary soft break, unlike one in its destination or title, so it
        # joins. Already passed when added; it guards against a fix that would
        # refuse every break inside a link.
        pytest.param(
            "see [one\ntwo](https://example.com) here\n",
            "see [one two](https://example.com) here\n",
            id="break-inside-link-label",
        ),
        # An invalid tag with no code in it is plain text and still wraps.
        pytest.param(
            "a <foo bar>\n  continued\n",
            "a <foo bar> continued\n",
            id="invalid-tag-no-code",
        ),
    ],
)
def test_unwrap_text_when_link_or_tag_is_closed_joins_prose_after_it(
    markdown: str, expected: str
) -> None:
    """Prose after a closed link or tag is still joined.

    The positive control for third-review findings 5 and 6: protecting the
    breaks inside titles and code must not stop the tool from joining the
    ordinary prose around them, which is where most links in real notes are.

    Args:
        markdown: A document from the table above.
        expected: The same document with the break after the link joined.
    """
    # Arrange: each row closes the link or tag before the line boundary, so retaining
    # all breaks merely because the paragraph contains inline markup would be incorrect.

    # Act: exercise the ordinary soft break after the closing delimiter, rather than a
    # break inside the link or tag itself.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the one break after the closed construct was joined, and the
    # link or tag itself is unchanged.
    assert result.new_text == expected
    assert result.line_breaks_removed == 1


def test_unwrap_text_when_paragraph_is_long_takes_time_proportional_to_length() -> None:
    """Unwrapping a long paragraph takes time in proportion to its length.

    Third review, finding 8: the tool rescanned the whole paragraph so far at
    every line break, so a 4,000-line paragraph took about 21 seconds, and
    each doubling took four times as long. Long imported notes can have
    paragraphs that size. The test compares two sizes rather than timing one,
    so a slower or busier machine doesn't make it fail: four times the lines
    should take about four times as long, and the repeated rescan took about
    sixteen. The quickest of three runs at each size is used, to ignore
    one-off delays. This failed on the round-three code before the fix.
    """
    # Arrange: two ordinary paragraphs of the same line, one four times as long
    # as the other, and the expected single-line result for the longer one.
    line = "ordinary prose line of text"
    short_markdown = (line + "\n") * 500
    long_markdown = (line + "\n") * 2000
    expected_long = " ".join([line] * 2000) + "\n"

    # Act: time the quickest of three runs at each size.
    def quickest_time(markdown: str) -> float:
        """Return the shortest of three timed runs of unwrap_text, in seconds."""
        timings = []
        for _ in range(3):
            start = time.perf_counter()
            unwrap_text(markdown, "lf", False)
            timings.append(time.perf_counter() - start)
        return min(timings)

    short_time = quickest_time(short_markdown)
    long_time = quickest_time(long_markdown)
    long_result = unwrap_text(long_markdown, "lf", False)

    # Assert: the long paragraph was joined into one line with every break
    # removed, and four times the lines took less than ten times as long,
    # well above linear's four and well below the rescan's sixteen.
    assert long_result.new_text == expected_long
    assert long_result.line_breaks_removed == 1999
    assert long_time < 10 * short_time


# Each row is a document an earlier version refused to join at all, or a
# reviewer's reproduction of a join in the wrong place. Each now has exactly
# one safe join, and the expected output pins both that join and every line
# that must stay as it is. markdown-it-py, marko, and pandoc all read each
# expected output the same as its input, soft breaks aside.
@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        # Third review, finding 2. After a lazy line, "\t ```" is a fence in
        # the item and "2. b" the next item; joining " ```x`" onto "1. a" was
        # always safe, but the round-three code also joined "2. b" into the
        # fence's info string, deleting the item. Only the first join is made.
        pytest.param(
            "1. a\n ```x`\n\t ``` \n2. b\n",
            "1. a ```x`\n\t ``` \n2. b\n",
            id="tab-fence-after-lazy-line-absorbs-sibling",
        ),
        # Single brackets that span a break are plain text, or a link label,
        # whose spaces and line breaks count the same; joining was refused
        # only because the old scan couldn't tell. Double brackets, wiki links
        # to note tools, still keep their break: see the wiki-link test.
        pytest.param(
            "see [the\nguide] here\n",
            "see [the guide] here\n",
            id="bracket-open-at-break",
        ),
        # Found by the generated stress test in round two: "<span title=\"q>"
        # isn't a complete tag, so it is the item's text, and "  a" continues
        # it. The danger was joining "2. ~~~" onto "  a"; the item's own join
        # is safe, and the second item and its code are untouched.
        pytest.param(
            '1) <span title="q>\n  a\n2. ~~~\n  ~~~\n',
            '1) <span title="q> a\n2. ~~~\n  ~~~\n',
            id="incomplete-tag-is-not-html-block",
        ),
        # The same round: "<b>x</b> y" is text, and "z\">" continues it
        # lazily, so joining it is safe; "2. ===" still starts its own item.
        pytest.param(
            '  - z">\n  - <b>x</b> y\nz">\n2. ===\n',
            '  - z">\n  - <b>x</b> y z">\n2. ===\n',
            id="tag-then-text-is-not-html-block",
        ),
    ],
)
def test_unwrap_text_when_join_is_safe_next_to_danger_makes_only_that_join(
    markdown: str, expected: str
) -> None:
    """Next to a structure that must stay as it is, a safe join is still made.

    These documents once came back entirely unchanged, because the
    hand-written parser couldn't tell their safe breaks from their dangerous
    ones. With markdown-it-py reading the structure, the safe break is joined,
    and the test pins the whole output so that the lines that were once at
    risk, a fence, a second list item, raw HTML, are checked to be untouched.
    Being stricter than "unchanged" matters here: a join in the wrong place
    would fail it.

    Args:
        markdown: A document from the table above.
        expected: The document with only its one safe break joined.
    """
    # Arrange: the table pins the exact surviving join and the adjacent text that must
    # remain in its original position.

    # Act: process the safe and protected boundaries in the same document, so an
    # all-or-nothing join policy cannot satisfy the expected output.
    result = unwrap_text(markdown, "lf", False)

    # Assert: the output matches exactly, with one join, so the safe break was
    # removed and nothing else moved.
    assert result.new_text == expected
    assert result.line_breaks_removed == 1


@pytest.mark.parametrize(
    "markdown",
    [
        # A wiki link split over two lines, then over three.
        pytest.param("see [[the\nguide]] here\n", id="two-lines"),
        pytest.param("[[a\nb c\nd]]\n", id="three-lines"),
        # Fourth review, finding 1: over four lines, the break between "b"
        # and "c" has no bracket on either side, so a check of only the two
        # adjoining lines joined it, inside the wiki link.
        pytest.param("[[a\nb\nc\nd]]\n", id="four-lines-interior-break"),
    ],
)
def test_unwrap_text_when_break_is_inside_wiki_link_keeps_it(markdown: str) -> None:
    """A break inside "[[...]]" is kept, so no wiki link is created.

    CommonMark has no wiki links, so to it these brackets are text, and the
    joins would be safe. But note tools such as Obsidian read "[[page]]" as a
    link, and don't let one span a line, so joining would create a link that
    wasn't there. The maintainer's notes are read in such tools. Single
    brackets don't have this problem and are joined (see the test above).

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the rows put bracket delimiters on different physical lines, including an
    # interior break with no delimiter on either adjoining line.

    # Act: run the default transformation on the complete bracketed span, since a
    # CommonMark-only parser would treat its internal breaks as ordinary prose.
    result = unwrap_text(markdown, "lf", False)

    # Assert: exact text equality catches even a partial join inside the span; a zero
    # join count confirms that none of its breaks was reported as removed.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        # A wiki link closed on its own line doesn't stop the prose around it
        # from joining.
        pytest.param(
            "See [[guide]] for\ndetails here.\n",
            "See [[guide]] for details here.\n",
            id="closed-wiki-link",
        ),
        # Fourth review, finding 1's own example: the paragraph holding the
        # open wiki link keeps every break, and the ordinary paragraph after
        # it is still joined.
        pytest.param(
            "See [[one\ntwo\nthree\nfour]] for details.\n\nNormal\nprose.\n",
            "See [[one\ntwo\nthree\nfour]] for details.\n\nNormal prose.\n",
            id="open-wiki-link-then-prose",
        ),
    ],
)
def test_unwrap_text_when_wiki_link_is_closed_or_elsewhere_joins_prose(
    markdown: str, expected: str
) -> None:
    """Wiki-link protection stays inside the paragraph that needs it.

    The positive control for the test above. Keeping every break in a
    paragraph with an open "[[" is deliberately blunt, so this checks it
    doesn't spread: a wiki link closed on one line, or a different paragraph,
    still gets its ordinary joins. The closed-link row passed before the
    fourth review's fix; the second row is that finding's own example, which
    failed before it, because the link's inner break was joined too.

    Args:
        markdown: A document from the table above.
        expected: The document with only its ordinary prose joined.
    """
    # Arrange: each row holds a wiki link that must not block the ordinary
    # prose join next to it, so a rule that refused every document containing
    # "[[" would fail.

    # Act: run the default joining path on the whole document, so the
    # paragraph holding the link and the one after it are both planned.
    result = unwrap_text(markdown, "lf", False)

    # Assert: exactly the one ordinary break was joined, and the wiki link's
    # own lines are untouched.
    assert result.new_text == expected
    assert result.line_breaks_removed == 1


@pytest.mark.parametrize(
    "markdown",
    [
        # pandoc reads "</example>" below a list item as raw HTML that ends the
        # list; CommonMark, markdown-it-py, and marko read it as the item's
        # text. Adapted from Prettier's html/problematic-1.md.
        pytest.param("- a\n  - b\n</example>\n", id="line-starting-with-tag"),
        # The same disagreement from the other side: pandoc ends the list at
        # "  </pre>" and reads it, and the line after it, as raw HTML, so
        # joining "b c" onto it put text into that HTML. Found by the
        # round-four pandoc check of the third review's generated documents.
        pytest.param(
            "  - x>\n  </pre>\n   b c\n", id="joining-onto-line-starting-with-tag"
        ),
        # pandoc and markdown-it-py disagree about which block the lines
        # directly after a link definition in a list item belong to, so
        # joining "2." onto "m](u)" changed pandoc's reading. Found by the same
        # check; nearly all the remaining differences had this shape.
        pytest.param("- [a\\]]: /u\nm](u)\n 2.\n", id="text-directly-after-definition"),
        # pandoc, like the reference CommonMark implementations, reads
        # "</pre>" below a list item as raw HTML that runs to the next blank
        # line, so "a <foo" and "c` d" are HTML to it, not a paragraph; joining
        # them changed it. Found by the same check, after the rows above.
        pytest.param(
            "-   x>\n</pre>\n   a <foo\nc` d\n", id="html-from-tag-line-to-blank-line"
        ),
        # A definition in a nested quote: pandoc and markdown-it-py read the
        # lines after it, up to the blank line, into different blocks, so
        # joining "a\" onto "===" changed pandoc's reading. Found by the same
        # check; the last few differences all had a definition before the join.
        pytest.param(
            ">a  \n> > [x]: /u\n     `x\n> > ===\n>a\\\n",
            id="definition-to-blank-line",
        ),
        # A tab in a line's indentation, not just its text: pandoc expands it
        # by column and reads the quote lines here differently, so joining
        # onto the tab-indented line changed its reading. The last two
        # differences in that check were this and the NUL row below.
        pytest.param(
            "  > a <foo\n\t a  \n    > a | b\n\t \\`a `b\n>  ***\n",
            id="tab-in-indentation",
        ),
        # A NUL character, which markdown-it-py replaces before parsing and
        # pandoc handles its own way.
        pytest.param(
            "\ta <foo\n> > \xa0\n    # h\na\x00\n2. [a\n    - - -\n",
            id="line-containing-nul",
        ),
        # pandoc turns a tab into spaces by its column before parsing, so
        # moving "b\tc" to a later column changes how many spaces it gets.
        # Adapted from Prettier's link/encodedLink.md, where the tab was in a
        # link destination.
        pytest.param("a\nb\tc\n", id="line-containing-tab"),
    ],
)
def test_unwrap_text_when_renderers_read_moved_line_differently_keeps_it(
    markdown: str,
) -> None:
    """Lines that some renderers would read differently once joined stay put.

    Found by the round-four check against pandoc, an independent CommonMark
    implementation: in these cases joining was accepted by markdown-it-py and
    marko but changed pandoc's reading. The disagreements are over how far an
    HTML region or a definition region extends, and over tabs and NULs. These
    inputs pin the original source that the conservative protection rules must
    keep, in both directions: a protected line must not be moved, and other
    text must not be joined onto it. Such lines are rare in prose, so keeping
    them costs little. Each row failed before its fix.

    Args:
        markdown: A document from the table above.
    """
    # Arrange: the document comes from the table above; each holds a line that
    # pandoc reads differently from markdown-it-py once a join touches it.

    # Act: exercise the default path, where the extra textual protection must refuse
    # edits that the primary parser alone may allow.
    result = unwrap_text(markdown, "lf", False)

    # Assert: compare the entire source and the reported join count; merely retaining
    # the triggering tag or definition would miss changes to the protected lines after
    # it.
    assert result.new_text == markdown
    assert result.line_breaks_removed == 0


def test_markdown_it_py_when_list_item_holds_html_with_blank_line_keeps_one_block() -> (
    None
):
    """The bundled markdown-it-py reads HTML in a list item as one block.

    The HTML here has a blank line inside it.

    This tests the library, not the tool. Before version 4.3.0,
    markdown-it-py ended a <pre> block inside a list item at a blank line,
    where the CommonMark specification, marko, and pandoc keep it going to
    "</pre>" (markdown-it#1144); 4.3.0 fixed it (markdown-it-py#406). This
    test used to be a strict expected failure on versions before 4.3, a
    canary for the bug, because the version range in pyproject.toml still
    allowed them and the tool's marko check was what refused such joins.

    That changed when the tool began bundling markdown-it-py 4.3.0 and
    stopped re-reading every result with marko by default. The default run
    now depends on this fix: without it, the "pre-inside-list-item" row of
    the raw HTML test above fails, as running the whole suite on 4.2.0 with
    marko switched off showed. So this is no longer a canary but a guard on
    the bundled copy: if it is ever replaced by a version without the fix,
    this test names the cause directly, instead of leaving only the
    symptom to be traced.
    """
    # Arrange: a list item holding a <pre> block with a blank line inside it,
    # and markdown-it-py set up as the tool uses it. Tests import the bundled
    # copy, because pyproject.toml puts unwrap-markdown/vendor first on the
    # test run's import path.
    from markdown_it import MarkdownIt

    markdown = "- item\n  <pre>\n  one\n\n  two\n  three\n  </pre>\n"
    parser = MarkdownIt("commonmark").enable("table")

    # Act: parse it and list the types of the tokens produced.
    token_types = [token.type for token in parser.parse(markdown)]

    # Assert: the specification's reading, one HTML block and no paragraph
    # after the blank line; before 4.3.0, markdown-it-py made two HTML blocks
    # around a paragraph here.
    assert token_types.count("html_block") == 1
    assert "paragraph_open" not in token_types[token_types.index("html_block") :]


def test_unwrap_text_without_verify_with_marko_never_reads_with_marko(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An ordinary run never calls the marko check, so it never needs marko.

    The default run relies on the bundled markdown-it-py alone; marko re-reads
    results only when --verify-with-marko asks for it. If the default path still
    called the marko check, the tool would again fail wherever marko isn't
    installed, which is the situation this change exists to fix, and every
    run would take about three times as long. This failed before the change,
    when every run called the check.
    """

    # Arrange: replace the marko check with one that fails the test if it's
    # ever called, and hide marko itself, so either route to it is caught.
    def fail_if_called(text: str, join_trailing_space_breaks: bool) -> object:
        """Stand in for the marko check, failing the test if it's called."""
        raise AssertionError("the marko check ran without --verify-with-marko")

    monkeypatch.setattr(unwrap_markdown, "second_reading_signature", fail_if_called)
    monkeypatch.setitem(sys.modules, "marko", None)

    # Act: unwrap a wrapped paragraph with the default options, which plan a
    # join and so reach the point where the check used to run.
    result = unwrap_text("first\nsecond\n", "lf", False)

    # Assert: the paragraph was joined, so the run finished without touching
    # the check that would have raised.
    assert result.new_text == "first second\n"
    assert result.line_breaks_removed == 1


def test_unwrap_text_with_verify_with_marko_when_marko_disagrees_keeps_the_breaks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With --verify-with-marko, a join marko reads differently is refused.

    The marko verification exists to catch a bug in markdown-it-py that marko
    doesn't share. No such disagreement is known with the bundled 4.3.0, so the
    test simulates one: the marko check is replaced by a summary that changes
    whenever the text does, so marko "disagrees" with every join. If the option
    were accepted but never reached the check, the paragraph would be joined
    anyway, which is the wiring mistake this test catches. It failed before the
    change, when unwrap_text had no verify_with_marko option.
    """

    # Arrange: a marko check that reads any changed text as a different
    # document, and an ordinary wrapped paragraph that markdown-it-py alone
    # would join.
    def disagree_with_every_change(
        text: str, join_trailing_space_breaks: bool
    ) -> object:
        """Stand in for the marko check, summarizing a document as its text.

        Any join changes the text, so this "reads" every joined document as
        different from the original, which is what a real disagreement looks
        like to unwrap_lines.
        """
        return text

    monkeypatch.setattr(
        unwrap_markdown, "second_reading_signature", disagree_with_every_change
    )

    # Act: unwrap it with the marko verification turned on.
    result = unwrap_text("first\nsecond\n", "lf", False, verify_with_marko=True)

    # Assert: the text is unchanged and nothing was joined, because the check
    # vetoed the only join; the test above shows the same input is joined
    # when the check isn't asked for.
    assert result.new_text == "first\nsecond\n"
    assert result.line_breaks_removed == 0


def test_unwrap_text_with_verify_with_marko_on_mixed_document_gives_same_result() -> (
    None
):
    """The marko verification only confirms results; it changes none on real documents.

    With the bundled markdown-it-py 4.3.0, marko agrees with every join the
    tool makes: the whole test suite passed with the check switched off, and,
    with it forced on, every test of the tool's output still passed. This test
    keeps that true on the repository's broadest fixture, a document mixing
    front matter, headings, lists, quotes, hard breaks, code, a table, link
    definitions, and HTML, so that someone who turns --verify-with-marko on
    gets the same output, and a disagreement between the two parsers shows up
    as a failure here, worth investigating, rather than as a silent difference
    in users' files. It failed before the change only because unwrap_text had
    no verify_with_marko option; it is a guard, not a bug fix.
    """
    # Arrange: the mixed fixture, read as bytes and decoded, so its line
    # endings and every other character arrive exactly as stored, and its
    # result in the default mode, the baseline the marko verification must
    # match.
    fixture_path = Path(__file__).parent / "fixtures" / "mixed-document-before.md"
    fixture_text = fixture_path.read_bytes().decode("utf-8")
    default_result = unwrap_text(fixture_text, "lf", False)

    # Act: unwrap the same document with the marko verification turned on.
    verified_result = unwrap_text(fixture_text, "lf", False, verify_with_marko=True)

    # Assert: the same text and the same number of joins, and at least one
    # join, so the comparison isn't between two untouched documents.
    assert verified_result.new_text == default_result.new_text
    assert verified_result.line_breaks_removed == default_result.line_breaks_removed
    assert default_result.line_breaks_removed > 0


def test_signatures_when_paragraph_is_long_take_time_proportional_to_length() -> None:
    """Both parse checks take time in proportion to a paragraph's length.

    Copilot's review of pull request 1, "Avoid quadratic copying" in the
    primary and independent-parser summaries: each merged text run was rebuilt
    by copying everything before it, once per soft break, so a 64,000-line
    paragraph took about ten seconds in each check. The joining itself was
    already linear (third review, finding 8); this covers the checks that run
    after it. Four times the lines should take about four times as long; the
    copying made it fifteen to forty times. The quickest of three runs is
    used, to ignore one-off delays. This failed before the fix.
    """
    # Arrange: two ordinary paragraphs, one four times as long as the other,
    # large enough that copying a growing prefix dominates the parse time.
    parser = unwrap_markdown.create_markdown_parser()
    short_text = "ordinary prose line of text\n" * 10000
    long_text = "ordinary prose line of text\n" * 40000

    # Act: time the quickest of three runs of both checks at each size.
    def quickest_time(text: str) -> float:
        """Return the shortest of three timed runs of both checks, in seconds."""
        timings = []
        for _ in range(3):
            start = time.perf_counter()
            unwrap_markdown.parse_signature(text, parser, False)
            unwrap_markdown.second_reading_signature(text, False)
            timings.append(time.perf_counter() - start)
        return min(timings)

    short_time = quickest_time(short_text)
    long_time = quickest_time(long_text)

    # Assert: four times the lines took less than eight times as long, room
    # for noise above linear's four, below what the copying produced.
    assert long_time < 8 * short_time
