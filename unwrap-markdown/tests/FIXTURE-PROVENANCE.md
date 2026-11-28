# Where the adapted test cases come from

Some regression cases in `test_unwrap_markdown_safety.py` were found by running other projects' Markdown test inputs through this tool and comparing how each document rendered before and after. This file records, for each case adapted from that material, where it came from and under what license, so the adaptation can be checked.

Only MIT-licensed material is adapted into this repository. Each adapted case is a short excerpt, shortened and changed to isolate one failure, not a copy of an upstream file. The external corpora themselves, and the markdown-it parser used to compare them, were used only for development checks and aren't part of this repository.

## Adapted from Prettier

Source: [prettier/prettier](https://github.com/prettier/prettier), revision `ecd7fc5529548a6f9df4f82dce9c023d8b696fd0`, files under `tests/format/markdown/`.

| Test case id | Upstream file | How it was changed |
|---|---|---|
| `html-attribute-over-three-lines-adapted-from-prettier` | `html/multiline-attribute.md` | One inline `<span>` with an attribute split over three lines, taken from the last paragraph and renamed from `unknown`. |
| `brackets-over-three-lines-adapted-from-prettier` | `wiki-link/multi-line.md` | The `test5` case, reduced to a bracket pair spanning three short lines. |
| `close-before-open-adapted-from-prettier` | `wiki-link/multi-line.md` | The `test15` case, reduced to a `]]` before a `[[` that spans a line break. |
| `quote-under-padded-item-adapted-from-prettier` | `list/followed-by-indented-things.md` | One padded list item with a quote under it. |
| `quote-in-nested-quoted-item-adapted-from-prettier` | `blockquote/list.md` | The first quoted list, reduced to one nested item and its quote. |
| `heading-underline-in-nested-item-adapted-from-prettier` | `heading/setext/child.md` | The nested-list heading, reduced to two list levels and the underline. |

Prettier's license notice, which applies to the adapted material:

> Copyright © James Long and contributors
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Adapted from mdformat

Source: [hukkin/mdformat](https://github.com/hukkin/mdformat), revision `56b24ef0c6cfdab501844925971204f858185547`, file `tests/data/wrap_width_50.md`.

| Test case id | Upstream case | How it was changed |
|---|---|---|
| `quote-in-numbered-item-adapted-from-mdformat` | The wrapping case with nested numbered items and a quote | Reduced to one numbered item holding a two-line quote. |

mdformat's license notice, which applies to the adapted material:

> MIT License
>
> Copyright (c) 2021 Taneli Hukkinen
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Found with the CommonMark specification, not copied from it

The [CommonMark specification](https://spec.commonmark.org/)'s examples, at revision `8a5f7646e9f67c3004f023d262b3e6b596afc2ed` of [commonmark/commonmark-spec](https://github.com/commonmark/commonmark-spec), are licensed CC-BY-SA 4.0, so none is copied into this repository. Two of them, examples 208 and 336, exposed bugs; the cases `definition-label-over-lines` and `code-span-over-three-lines` were written from scratch to reproduce the same failures. mdformat's `tests/data/commonmark_spec_v0.31.2.json` and Prettier's `commonmark-test-suite` folder hold copies of the same examples and were treated as CommonMark material, not as MIT.

## Written from scratch

Every other case in the test files was written for this repository, including those found by the generated stress test and by the independent reviews.
