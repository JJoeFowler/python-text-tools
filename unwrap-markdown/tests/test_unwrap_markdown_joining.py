"""Tests for the tool's everyday joining rules: what it joins, and what it never does.

These are the ordinary cases a hard-wrapped notes file is made of: paragraphs,
list items, quotes, headings, code, tables, and forced line breaks. Each test
pins down one rule from the tool's README, so that a change that breaks the
rule fails here with the rule's name, instead of surfacing later as a damaged
file. The rarer, adversarial cases found in review live in
test_unwrap_markdown_safety.py; file handling and line endings live in
test_unwrap_markdown_files.py.

Every test works on text in memory, through unwrap_text, and asks for LF line
endings explicitly, so the expected strings are the same on every operating
system the tests run on.
"""

from pathlib import Path

import pytest
from unwrap_markdown import unwrap_text

FIXTURES_FOLDER = Path(__file__).parent / "fixtures"


def unwrap(markdown: str, join_trailing_space_breaks: bool = False) -> str:
    """Unwrap Markdown text and return only the new text, with LF line endings.

    Most tests here care only about which lines were joined, so this helper
    hides the line-ending choice and the count of removed line breaks. It asks
    for "lf" rather than "native" because "native" means CRLF on Windows, and
    the expected strings would then differ by operating system. Tests that
    need the count of joins call unwrap_text directly instead.

    Args:
        markdown: The Markdown text to unwrap, with LF line endings.
        join_trailing_space_breaks: Passed through to unwrap_text; True joins
            lines ending in two or more spaces.

    Returns:
        The unwrapped text.
    """
    return unwrap_text(markdown, "lf", join_trailing_space_breaks).new_text


def test_unwrap_text_when_paragraph_is_wrapped_joins_it_onto_one_line() -> None:
    """The tool's whole purpose: a hard-wrapped paragraph becomes one line.

    If this fails, nothing else the tool does matters. Three lines, rather
    than two, check that joining carries on past the first join, which an
    implementation that compared only neighboring input lines could miss.
    """
    # Arrange: the smallest paragraph that needs two joins in a row, three
    # single words, each on its own line, with nothing else that could
    # interfere, so any failure is in the basic join itself.
    wrapped_markdown = "one\ntwo\nthree\n"

    # Act: unwrap with the default options, as a user's plain run would.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: each line break became exactly one space, which is how Markdown
    # already renders it, so the source changed but the rendered page didn't;
    # the final newline is kept.
    assert unwrapped_markdown == "one two three\n"


def test_unwrap_text_when_paragraphs_are_separated_keeps_them_apart() -> None:
    """A blank line ends a paragraph, so lines are never joined across one.

    Joining across a blank line would merge two paragraphs into one, changing
    the document's structure, the most visible kind of damage the tool could
    do to someone's notes.
    """
    # Arrange: two wrapped paragraphs with one blank line between them, the
    # simplest document where joining too much is possible.
    wrapped_markdown = "one\ntwo\n\nthree\nfour\n"

    # Act: unwrap the whole document, so the tool meets the blank line in the
    # middle of its normal work rather than at an edge.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: each paragraph was joined on its own, and the blank line between
    # them is still there, so there are still two paragraphs.
    assert unwrapped_markdown == "one two\n\nthree four\n"


def test_unwrap_text_when_join_has_extra_spaces_leaves_exactly_one() -> None:
    """Spaces at the end of a line and indentation on the next collapse to one.

    Markdown ignores these spaces at a soft line break, so the rendered page
    has one space. Keeping them in the joined line would leave stray double
    spaces in the source, which show up as noise in every later diff.
    """
    # Arrange: one trailing space on the first line, which is deliberately
    # fewer than the two that would make a forced break, and four spaces of
    # indentation on the second, which continue the paragraph rather than
    # start code because a paragraph is already open.
    wrapped_markdown = "one \n    two\n"

    # Act: unwrap a soft break without the forced-break option, so the result tests
    # ordinary padding removal rather than the email exception.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: exactly one space between the words, matching what Markdown
    # renders, with none of the original padding left over.
    assert unwrapped_markdown == "one two\n"


def test_unwrap_text_when_list_items_wrap_joins_each_but_keeps_items_apart() -> None:
    """A wrapped item becomes one line, but two items are never merged.

    Notes are full of lists. Merging two items would silently delete a bullet
    point, and failing to join an item's continuation would leave the very
    wrapping the user ran the tool to remove.
    """
    # Arrange: an item whose text wraps onto an indented line, followed by
    # items using each of the three bullet markers, "-", "*" and "+", so every
    # kind of marker is shown to start a new item rather than continue one.
    wrapped_markdown = "- first item\n  continues\n- second item\n* third\n+ fourth\n"

    # Act: unwrap the list as one run of lines, so the tool itself has to tell
    # a continuation from the start of the next item.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: only the first item's continuation was joined; every marker
    # still starts its own line, so the list has the same four items.
    assert (
        unwrapped_markdown
        == "- first item continues\n- second item\n* third\n+ fourth\n"
    )


def test_unwrap_text_when_numbered_and_nested_items_wrap_joins_each_item() -> None:
    """Numbered markers in both styles, and nested items, join like bullets.

    Numbered lists can use "1." or "1)", and a nested item's text starts
    further right than its parent's. Both change where an item's text starts,
    which is what the tool measures to decide what belongs to the item.
    """
    # Arrange: a "1." item and a "2)" item, each wrapping, the second holding
    # a nested bullet item that also wraps, with every continuation indented
    # to its own item's text.
    wrapped_markdown = "1. first\n   wraps\n2) second\n   - nested\n     wraps\n"

    # Act: unwrap the list as one run, so the tool has to track the nesting
    # itself as it goes.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: each item, the nested one included, is now one line, with its
    # marker and indentation unchanged, so numbering and nesting are intact.
    assert unwrapped_markdown == "1. first wraps\n2) second\n   - nested wraps\n"


def test_unwrap_text_when_list_item_has_second_paragraph_joins_it() -> None:
    """A wrapped paragraph indented under a list item still belongs to the item.

    After a blank line, only indentation shows that the text is still part of
    the item. The tool must keep that indentation, or the paragraph would fall
    out of the list.
    """
    # Arrange: an item, a blank line, then a second paragraph indented to the
    # item's text at column two and wrapped across two lines.
    wrapped_markdown = "- item\n\n  second paragraph\n  wraps\n"

    # Act: unwrap the whole document, so the tool has to carry the list item
    # across the blank line to judge the indented paragraph.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: the second paragraph was joined and keeps its two spaces of
    # indentation, so it stays inside the list item.
    assert unwrapped_markdown == "- item\n\n  second paragraph wraps\n"


def test_unwrap_text_when_code_is_indented_inside_list_leaves_it_alone() -> None:
    """Code indented four columns past a list item's text must stay untouched.

    This is the trap the list tracking exists for: measured from the margin,
    six columns of indentation look like the item's own paragraph, but
    measured from the item's text at column two they are a code block, and
    joining its lines would corrupt the code.
    """
    # Arrange: an item, a blank line, then two lines indented six columns,
    # which is exactly four past the item's text, the smallest amount that
    # makes them code.
    markdown = "- item\n\n      code line one\n      code line two\n"

    # Act: unwrap without telling the tool these lines are code; it has to
    # work that out from the list item above them.
    unwrapped_markdown = unwrap(markdown)

    # Assert: nothing changed, so both code lines survive exactly.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_headings_are_followed_by_text_never_joins_them() -> None:
    """Both heading styles keep their own lines.

    Joining text onto a heading line would make that text part of the heading,
    turning a sentence into a title. Multiline headings are tested separately,
    in the safety tests.
    """
    # Arrange: a "#" heading with text directly after it, and no blank line in
    # between, plus a heading made by underlining with "=", the other heading
    # style, whose underline line must not be joined either.
    markdown = "# Heading\ntext after\n\nSetext title\n============\n"

    # Act: process both heading styles together, so treating either as ordinary
    # paragraph text would expose a forbidden join.
    unwrapped_markdown = unwrap(markdown)

    # Assert: the document is unchanged, so both headings and the text after
    # the first are still separate lines.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_code_is_fenced_never_joins_it() -> None:
    """Every line inside a backtick or tilde fence is code, copied exactly.

    Joining code lines changes the program or command they show. This covers
    both fence characters, and a longer fence containing a shorter one, which
    is how Markdown shows a fence inside code.
    """
    # Arrange: a backtick fence and a tilde fence, each holding two lines that
    # would be joined if they were prose, and a four-backtick fence containing
    # a three-backtick line, which is code and must not be taken as the end.
    markdown = (
        "```\nline one\nline two\n```\n\n"
        "~~~\nline one\nline two\n~~~\n\n"
        "````\n```\nnot a closing fence\n````\n"
    )

    # Act: unwrap all three blocks in one document, so the tool must keep its
    # place across several fences.
    unwrapped_markdown = unwrap(markdown)

    # Assert: the whole document is byte for byte unchanged, so no code line
    # was joined and no fence was closed early.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_fence_line_has_text_after_it_keeps_code_open() -> None:
    """A fence followed by text, such as "```python", can open code but never close it.

    This was a real bug: the tool took "```python" inside a code block as the
    block's end, so the code after it was treated as a paragraph and joined.
    """
    # Arrange: a code block whose second line looks like a new opening fence,
    # followed by two code lines that would be joined if the block had ended,
    # then the real, bare closing fence.
    markdown = "```\nprint('a')\n```python\nfirst = 1\nsecond = 2\n```\n"

    # Act: run the normal joiner on the apparent closing fence; it must keep the next
    # two code lines literal until the real close.
    unwrapped_markdown = unwrap(markdown)

    # Assert: nothing changed, which shows the block stayed open until the
    # bare fence on the last line.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_code_is_indented_never_joins_it() -> None:
    """A block indented four or more columns, by spaces or a tab, is code.

    Indented code has no fence to mark it, only its indentation, so the tool
    must measure that correctly, including a tab, which Markdown counts as
    reaching the next multiple of four columns.
    """
    # Arrange: one code block indented with four spaces and one indented with
    # a tab, each two lines long, so each could be joined if misread as prose.
    markdown = "    code one\n    code two\n\n\tcode three\n\tcode four\n"

    # Act: unwrap both blocks together, with the default options.
    unwrapped_markdown = unwrap(markdown)

    # Assert: nothing changed, so both kinds of indentation were read as code.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_block_contains_table_leaves_whole_block_alone() -> None:
    """A table keeps every line, including a line of text directly above it.

    A table's header row looks like ordinary text; only the delimiter row
    below it shows it's a table. Judged a line at a time, the header would be
    joined onto the text above it, and the table would stop being a table.
    """
    # Arrange: a line of text with a table directly under it, with no blank
    # line between, which is the case where the header could be swallowed.
    markdown = "Intro text\n| a | b |\n| - | - |\n| 1 | 2 |\n"

    # Act: unwrap the block, so the tool has to look ahead to the delimiter
    # row to recognize the table.
    unwrapped_markdown = unwrap(markdown)

    # Assert: the whole block is unchanged, header and intro line included.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_block_quotes_differ_in_depth_joins_only_within_each() -> None:
    """Quoted lines join with lines at the same depth, never across depths.

    A change of depth is where one quote nests inside another. Joining across
    it would pull nested quoted text up a level, changing who said what in a
    quoted conversation.
    """
    # Arrange: two wrapped lines quoted once, directly followed by two wrapped
    # lines quoted twice, with no blank line, so only the depth separates them.
    wrapped_markdown = "> one\n> two\n> > three\n> > four\n"

    # Act: unwrap the run, so the tool has to notice the depth change itself.
    unwrapped_markdown = unwrap(wrapped_markdown)

    # Assert: each depth was joined on its own, the second line's quote
    # markers were dropped as part of each join, and the depth change is still
    # a separate line.
    assert unwrapped_markdown == "> one two\n> > three four\n"


def test_unwrap_text_when_block_quote_contains_code_leaves_it_alone() -> None:
    """Code inside a quote is still code, and keeps every line.

    Quoting a code sample, as when replying to a message, is common. The quote
    markers mustn't hide that the lines inside the fence are code.
    """
    # Arrange: a quote with a line of text, then a fenced code block inside
    # the quote holding two lines that would be joined if they were prose.
    markdown = "> intro\n> ```\n> code one\n> code two\n> ```\n"

    # Act: unwrap the quote with the default options.
    unwrapped_markdown = unwrap(markdown)

    # Assert: nothing changed, so the quoted code survived exactly.
    assert unwrapped_markdown == markdown


# Each case runs the same backslash break under one setting of the trailing
# space option. The option exists for converted email, where two trailing
# spaces are wrapping noise, but it must never affect a backslash break, which
# a writer only ever types deliberately.
@pytest.mark.parametrize(
    "join_trailing_space_breaks",
    [
        pytest.param(False, id="default-keeps-backslash-break"),
        pytest.param(True, id="trailing-space-option-still-keeps-backslash-break"),
    ],
)
def test_unwrap_text_when_line_ends_in_backslash_always_keeps_the_break(
    join_trailing_space_breaks: bool,
) -> None:
    """A backslash at the end of a line is a deliberate break, and is always kept.

    Markdown renders it as a real line break, as in an address or a poem.
    Joining it would run those lines together on the page.

    Args:
        join_trailing_space_breaks: The trailing-space option for this case.
    """
    # Arrange: two lines where the first ends in a backslash, so the only
    # thing between them is a deliberate, rendered line break.
    markdown = "one\\\ntwo\n"

    # Act: unwrap with this case's setting of the trailing-space option.
    unwrapped_markdown = unwrap(markdown, join_trailing_space_breaks)

    # Assert: nothing changed under either setting, so the backslash and the
    # line break after it both survived.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_line_ends_in_two_spaces_keeps_the_break_by_default() -> None:
    """Two trailing spaces are a forced break, kept unless the user opts out.

    They're invisible in most editors, so a user may not know a file has
    them, but Markdown renders them as real line breaks. Removing them by
    default would change the page without warning.
    """
    # Arrange: two lines where the first ends in exactly two spaces, the
    # minimum that makes a forced break.
    markdown = "one  \ntwo\n"

    # Act: unwrap with the default options, without the trailing-space option.
    unwrapped_markdown = unwrap(markdown)

    # Assert: nothing changed, so the spaces and the break both survived.
    assert unwrapped_markdown == markdown


def test_unwrap_text_with_trailing_space_option_joins_and_removes_spaces() -> None:
    """With the option on, two-space breaks are joined like ordinary ones.

    Text converted from email often ends every line in two spaces without
    meaning a break, and the option is how the user says so. It's the one
    deliberate exception to "the rendered page never changes".
    """
    # Arrange: three lines, the first two ending in two spaces, as a converted
    # email would, so the option has two breaks to remove in a row.
    wrapped_markdown = "one  \ntwo  \nthree\n"

    # Act: unwrap with the trailing-space option turned on, as a user
    # cleaning up converted email would.
    unwrapped_markdown = unwrap(wrapped_markdown, join_trailing_space_breaks=True)

    # Assert: all three are one line, and the trailing spaces were removed
    # rather than left in the middle of the line as double spaces.
    assert unwrapped_markdown == "one two three\n"


# Each case is a structure that must never be joined onto the text around it,
# because joining would change how it renders: a thematic break would become
# part of a paragraph, HTML could break, a link definition would stop being
# one, and front matter, the metadata block some tools read at the top of a
# file, would become invalid.
@pytest.mark.parametrize(
    "markdown",
    [
        pytest.param("text\n***\nmore\n", id="thematic-break"),
        pytest.param("text\n<div>\nhtml\n</div>\n", id="html"),
        pytest.param(
            "text\n[label]: https://example.com\n[^note]: A footnote.\n",
            id="link-definitions",
        ),
        pytest.param("---\ntitle: front\n  matter\n---\n", id="front-matter"),
    ],
)
def test_unwrap_text_when_structure_must_stay_separate_leaves_it_alone(
    markdown: str,
) -> None:
    """Thematic breaks, HTML, definitions, and front matter are never joined.

    Args:
        markdown: A document containing one of these structures, from the table.
    """
    # Arrange: the document comes from the table above; in each, a line of
    # ordinary text sits directly beside the structure, so a careless join
    # would merge the two.

    # Act: unwrap with the default options, the same way for every case.
    unwrapped_markdown = unwrap(markdown)

    # Assert: nothing changed, so the structure and the text beside it are
    # still separate lines.
    assert unwrapped_markdown == markdown


def test_unwrap_text_when_run_twice_changes_nothing_the_second_time() -> None:
    """The output is already fully unwrapped, so running again changes nothing.

    Users run tools like this over a whole folder, again and again. If a
    second run kept finding something to change, every run would produce a
    new diff, and the user could never tell real changes from churn.
    """
    # Arrange: unwrap a document with a paragraph and a list item once, to get
    # output the tool itself considers finished.
    first_result = unwrap("one\ntwo\n\n- item\n  wraps\n")

    # Act: unwrap that output again, with the same options.
    second_result = unwrap_text(first_result, "lf", False)

    # Assert: the second run produced identical text and joined nothing.
    assert second_result.new_text == first_result
    assert second_result.line_breaks_removed == 0


def test_unwrap_text_when_document_mixes_structures_matches_fixture() -> None:
    """A realistic document comes out exactly as expected, byte for byte.

    The single-structure tests above can't show how structures interact. This
    fixture puts them side by side, as real notes do, so a change that only
    breaks when, say, a quote follows a list shows up here. The files are
    compared as bytes, not text, so any stray change to whitespace or line
    endings anywhere in the document is caught too.
    """
    # Arrange: read the fixture pair as bytes: the before file mixes
    # paragraphs, lists, quotes, code, and a table, and the after file is the
    # result worked out by hand, not by running the tool.
    before_bytes = (FIXTURES_FOLDER / "mixed-document-before.md").read_bytes()
    after_bytes = (FIXTURES_FOLDER / "mixed-document-after.md").read_bytes()

    # Act: decode strictly as UTF-8 and unwrap with LF endings, the way the
    # tool processes a real file.
    result = unwrap_text(before_bytes.decode("utf-8"), "lf", False)

    # Assert: the output matches the hand-made file exactly, and seven line
    # breaks were removed: two in the first paragraph, one in the second, one
    # in each of the two wrapped list items, and one in each of the two quotes.
    assert result.new_text.encode("utf-8") == after_bytes
    assert result.line_breaks_removed == 7
