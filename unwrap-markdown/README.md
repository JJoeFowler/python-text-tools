# unwrap-markdown

Unwraps hard-wrapped Markdown prose without reformatting anything else. It joins only line breaks it can identify as ordinary soft breaks inside a paragraph, list item, or block quote. Wherever that can't be established, it leaves the text exactly as it is. It's a conservative source transformation, not a Markdown formatter: established parsers read the document, and the tool only ever removes line breaks from the original text.

Some editors and tools wrap Markdown at a fixed width, such as 80 columns, by inserting real line breaks inside paragraphs. Markdown renders those breaks as spaces, so the page looks the same either way, but the hard breaks make the source awkward to edit and make every diff noisier: changing one word can rewrap a whole paragraph. This tool removes those breaks, and only those.

Existing formatters such as Prettier (`--prose-wrap never`) and mdformat (`--wrap no`) can unwrap too, but they also rewrite other things: list markers, emphasis markers, numbering, and spacing. This tool exists for when you want the line breaks removed and every other character left exactly as it was.

## Requirements

Python 3.14 or newer, and nothing else: no library has to be installed. The tool reads Markdown with [markdown-it-py](https://github.com/executablebooks/markdown-it-py), which finds the line breaks that can be removed, and carries its own copy of it, with [mdurl](https://github.com/executablebooks/mdurl), the one package markdown-it-py needs, in the [vendor](vendor/README.md) folder. Both are MIT-licensed, bundled unchanged from their published releases at the exact versions `uv.lock` pins, and the script always uses those copies, never an installed version, so every run uses the parser version the tests were run against. The parser only ever reads the document; it never produces the output.

The optional `--verify-with-marko` also reads every result with [marko](https://github.com/frostming/marko), a second, independent parser (MIT). marko isn't bundled: it comes with the repository's locked environment (from the repository root, run `uv sync --locked` once). Without `--verify-with-marko`, marko is never used.

If the bundled copy is missing, or the script is run away from its `vendor` folder (for example, a copy of the script on its own) so that some other markdown-it-py or mdurl would be used, or `--verify-with-marko` is given without marko installed, the tool says what to do, exits with code `1`, and touches no file. `--help` works regardless.

## Usage

From the repository root, with any Python 3.14 or newer:

```bash
python unwrap-markdown/src/unwrap_markdown.py PATH [PATH ...] [options]
```

On Windows, `py -3.14 unwrap-markdown\src\unwrap_markdown.py` does the same. The script needs no setup, so it can be run straight from a checkout, including by an AI assistant in a sandbox with no network. Running it through the locked environment works too, and is needed for `--verify-with-marko`:

```bash
uv run --locked python unwrap-markdown/src/unwrap_markdown.py PATH [PATH ...] --verify-with-marko
```

**If the script fails, report the error; don't work around it.** Its error messages say what to do. Rewriting the tool, or doing its job some other way, loses the protections described below.

Each `PATH` is a Markdown file or a folder. A folder is searched, including its subfolders, for files ending in `.md` or `.markdown`, in any letter case.

**Nothing is written unless you pass `--write`.** By default the tool does a dry run: it reports what it would change and leaves every file untouched. Review the dry run, ideally with `--show-diff`, before writing.

| Option | What it does |
|--------|--------------|
| `--write` | Actually change the files. Without it, nothing is written. |
| `--check` | Change nothing, and exit with code `3` if any file has lines to join. For automated checks; see [Checking in CI](#checking-in-ci). Can't be combined with `--write`. |
| `--show-diff` | Also print the proposed changes for each file, as a unified diff, and say when line endings will change too. |
| `--line-ending {native,lf,crlf}` | Which line ending to write. `native` (the default) uses the operating system's own: CRLF on Windows, LF elsewhere. |
| `--join-trailing-space-breaks` | Also join lines that end in two or more spaces, removing those spaces. See [Forced line breaks](#forced-line-breaks). |
| `--verify-with-marko` | Also read every result with marko, an independent parser, and keep a paragraph's joins only if it agrees. Needs marko installed, as in the locked environment. See [How it decides](#what-it-never-changes). |

Examples:

```bash
# See what would change in one file, with the exact changes
python unwrap-markdown/src/unwrap_markdown.py notes.md --show-diff

# Unwrap every Markdown file in a folder
python unwrap-markdown/src/unwrap_markdown.py docs/ --write

# Fail if any Markdown file in a folder still has lines to join
python unwrap-markdown/src/unwrap_markdown.py docs/ --check
```

### Checking in CI

A dry run exits with code `0` whenever every file could be read, even when files would change, so it can't fail a pull request. `--check` can: it reports each file exactly as a dry run does, writes nothing, ends with "Check passed" or "Check failed", giving the number of files that need unwrapping and of paths that couldn't be processed, and exits with code `3` if any file has lines to join. Code `3` is kept apart from `1`, so a workflow can tell "these documents need unwrapping" from "the tool couldn't process a path". If both happen in one run, the exit code is `1`, because a path that couldn't be processed wasn't checked.

Only joins fail the check. A file whose only change would be its line endings, which an explicit `--line-ending` can cause, passes, because Git can check the same commit out with LF on one machine and CRLF on another, and the check must give the same answer on both. Other options apply as usual: `--show-diff` prints what would change into the job's log, and `--join-trailing-space-breaks` makes two-space breaks count as lines to join.

To fix the files a failed check names, run the same command with `--write` in place of `--check`, review the result, and commit it.

## What it changes

Two lines are joined into one only when the second line continues the same open paragraph as the first. That happens:

- **in an ordinary paragraph**;
- **in a list item's text**, including continuation lines indented under it;
- **in a block quote**, when both lines are quoted to the same depth (such as `> ` or `>> `). The second line's quote markers are removed as part of the join.

When two lines are joined, the line break between them, any spaces at the end of the first line, and the indentation and quote markers at the start of the second are replaced by a single space.

**The safety contract.** By default, the tool doesn't change what the document means under CommonMark, with GFM tables, for a renderer that shows a soft line break as a space. That's not a promise for every Markdown extension or renderer: some renderers can be set to show soft breaks as real breaks, and then no unwrapping is invisible. There are two kinds of deliberate exception. `--join-trailing-space-breaks` turns protected two-space breaks into spaces, which does change the page. And the line-ending policy may change the encoded line endings: in native mode only when a file is being rewritten anyway because of a join, while an explicit `--line-ending` may also rewrite a file with nothing to join. Protected text keeps its characters, indentation, and line structure, though its line endings may be converted under these rules.

## What it never changes

The tool plans joins only inside paragraphs, so it never joins within blocks the parser identifies as headings, tables, code, or raw HTML, and the conservative exceptions below also apply. Joins in prose next to those blocks can still happen when the parser accepts them. In particular, it never joins a line onto, or into, any of these:

- **headings**, in either style (`# Heading`, or text underlined with `===` or `---`), including a heading title written on several lines;
- **separate list items**: each item keeps its own line, and a continuation line that starts like a list marker, such as an empty `1)`, never has text joined onto it, since that would make it a real item;
- **code**: fenced and indented code blocks, including inside lists and quotes, and including a fence that never closes;
- **tables**, including single-column tables and rows without pipes;
- **raw HTML**, including `<pre>`, `<script>`, `<style>`, `<textarea>`, and comments across blank lines;
- **inline syntax spanning a line break**: a line break inside inline code, a link's destination or title, an HTML tag or comment, or an image description is kept, however many lines it spans. A wiki link, `[[page name]]`, which note tools such as Obsidian read as a link, keeps every break in its paragraph if it's left open at a line break;
- **block quotes at different depths**, and quote markers inside a list item;
- **thematic breaks** (`---`, `***`, `___`, with or without spaces);
- **link reference definitions and footnote definitions** (lines like `[label]: https://...`), including a label or title on several lines;
- **front matter**: a block at the very top of the file from a `---` line to the next `---` or `...` line, or to the end of the file if it never closes;
- **forced line breaks**: lines ending in a backslash, even with spaces after it, and lines ending in two or more spaces (unless you ask for those; see below);
- **blank lines**, including lines of only spaces and tabs.

Within the lines it does join, it changes no other character: list markers, numbering, emphasis, and spacing inside the text all stay as they were.

Protection covers the whole structure, not just the line with its marker: a table, heading, definition, or code block keeps every internal line break. A few breaks that are safe under CommonMark are kept anyway, because other renderers read them differently: a line whose text starts with `<`, or that contains `]:` as a link or footnote definition does, protects itself and every line after it through the next blank line, and a line containing a tab or a NUL character is neither moved nor joined onto. Keeping too much is better than changing the document.

**How it decides, and how this was checked.** The tool reads the document with markdown-it-py, a widely used CommonMark parser, and removes only the line breaks it reports as ordinary soft breaks inside a paragraph, checking each removal against the original text so that only the next line's indentation and block quote markers go with it. Then it reads the result again, and keeps a paragraph's joins only if the document reads exactly as before, soft breaks aside.

With `--verify-with-marko`, that second reading is also done with marko, an independent CommonMark parser, and both must agree. That check was once on for every run, because no parser is perfect: before version 4.3.0, markdown-it-py ended an HTML block early at a blank line inside a list item, and marko caught it. The bundled 4.3.0 has the fix, and the whole test suite passes on it with marko switched off, so the check is now optional: it made every run about three times slower and required marko everywhere, for a case the pinned parser already handles. The test suite checks that case directly, and still compares marko's reading with the default results on a mixed sample document, so an upgrade of the bundled parser that reintroduced such a bug would be caught before release. `--verify-with-marko` is there for anyone who wants the second opinion on their own files.

As development-only checks, the tool was also run over a generated stress test of several hundred thousand small documents, over 989 inputs from the test suites of [Prettier](https://github.com/prettier/prettier) and [mdformat](https://github.com/hukkin/mdformat) and the [CommonMark specification](https://spec.commonmark.org/)'s examples, and over a collection of real notes, comparing each before and after under [pandoc](https://pandoc.org/)'s CommonMark reader, a third implementation the tool doesn't use. The pattern behind each difference found became a regression test, seen to fail, and was fixed; the final runs found none. That is evidence for the inputs tried, not a guarantee for untested ones, which is why the dry run and `--show-diff` come first.

## Forced line breaks

In Markdown, a line ending in two or more spaces, or in a backslash, is a *forced* line break: it renders as a real break, not a space. By default the tool keeps both kinds.

Some converted emails end almost every wrapped line in two spaces, so those files can't be unwrapped by default. `--join-trailing-space-breaks` treats lines ending in two or more spaces as ordinary wrapped lines and removes the spaces when joining. It relaxes only that one rule: backslash breaks, code, tables, and every other protection still apply.

Be careful with this option: an email's signature, address block, or sign-off ("Thanks,") above a name also ends in two spaces, and those lines would be joined too. Use `--show-diff` to check before writing.

## Line endings

The tool reads LF and CRLF endings alike, including files that mix them. A file containing a carriage return that isn't followed by a line feed, the old Mac ending, is skipped and reported, never changed.

- **With the default `--line-ending native`**, a file is only written when it has lines to join. It's then written entirely with the operating system's native ending: CRLF on Windows, LF elsewhere. A file with nothing to join is left exactly as it is, whatever its line endings.
- **With `--line-ending lf` or `--line-ending crlf`**, you're asking for that ending, so a file is also rewritten when only its line endings differ, even if it has nothing to join. The report lists those files separately, as line-ending changes only.

A final newline is kept if the file had one, and not added if it didn't.

## Files it reads and writes

- **Encoding.** Files must be UTF-8. A UTF-8 byte-order mark is kept if present. A file that isn't valid UTF-8 is reported and left untouched.
- **Which files.** A file named on the command line is processed if it ends in `.md` or `.markdown`, even if its name starts with a dot. Folders are searched recursively for those files, skipping any file or folder whose name starts with a dot, such as `.git` or `.venv`. A file reached twice, for example by naming it and its folder, is processed once.
- **Only regular files.** Special files with a Markdown name, such as a named pipe, are skipped and reported, and never opened.
- **Symbolic links and Windows junctions** are never followed. A path that is a link, or goes through a linked folder, is skipped and reported, as is a link found in a folder if it has a Markdown name or leads to a folder. An absolute path through a system-level link, such as `/tmp` on macOS, is refused too; give the real path instead.
- **Unreadable folders** found during a search are reported as skipped, not silently left out.
- **Unchanged files** are never rewritten, so their modification times don't change.
- **Safe writing.** The new content is written to a temporary file in the same folder, flushed to disk, and only then swapped in for the original, in one step. Just before the swap, the tool checks that the original is still the same regular file it read, not replaced and not turned into a link, with the same bytes, so neither a save made by an editor while the tool ran nor a different file put in its place is overwritten; if anything changed, that file is skipped and reported. If anything fails before the swap, the original is left as it was. The file's permission bits are copied to the new file; other metadata, such as ownership, extended attributes, and hard links, may not be preserved. A change made in the instant between the check and the swap can't be caught, and a completed swap isn't guaranteed to survive a sudden power loss.
- **Not a defense against deliberate interference.** These checks protect against ordinary use, such as an editor saving a file during a run. They don't defend against something rearranging files or folders while the tool works on them: a folder replaced by a link mid-run, for example, or a folder moved during a write, which can leave the hidden temporary file behind in its new place without a report. So don't run with `--write` on a tree whose folders are being rearranged at the same time.
- **Several files** are processed one at a time, and each result is printed as soon as that file is done, so an interrupted run still shows which files were written. If one file fails, the others are still processed. A run across several files is not all-or-nothing.

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | Every file was processed successfully, whether or not anything needed changing; with `--check`, also that no file has lines to join. |
| `1` | A library the run needs couldn't be used (the bundled markdown-it-py or mdurl was missing or another copy was found instead, or marko wasn't installed for `--verify-with-marko`), so nothing was processed; or at least one path couldn't be processed: it was missing, unreadable, not UTF-8, a link, not a regular Markdown file, had a lone carriage return, changed during the run, or couldn't be written. The others were still processed. |
| `2` | The command line was wrong, for example an unknown option, no paths, or `--write` with `--check`. |
| `3` | Only with `--check`: every path was processed, and at least one file has lines to join. Nothing was written. |

## Running the tests

From the repository root:

```bash
uv run --locked pytest unwrap-markdown
```

The tests need the locked environment: they use marko, and they compare the bundled libraries with the versions `uv.lock` installs, byte for byte. See [vendor/README.md](vendor/README.md) for how the bundled copies are upgraded.
