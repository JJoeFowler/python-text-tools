# Bundled libraries

unwrap-markdown carries its own copies of the two libraries it can't run without, so that any Python 3.14 or newer can run the script with nothing installed: on a fresh machine, in CI, or in an AI assistant's sandbox with no network. The script always imports these copies, ahead of any installed version (see `put_bundled_libraries_first` in [unwrap_markdown.py](../src/unwrap_markdown.py)), so every run uses the parser version the tests were run against.

| Folder | Library | Version | License | Source |
|--------|---------|---------|---------|--------|
| `markdown_it/` | [markdown-it-py](https://github.com/executablebooks/markdown-it-py) | 4.3.0 | MIT, plus the MIT license of markdown-it, the JavaScript parser it ports | the `markdown_it/` folder of release tag `v4.3.0`, commit `d504583a458edfa399ee800074244fceec288862` |
| `mdurl/` | [mdurl](https://github.com/executablebooks/mdurl) | 0.1.2 | MIT, including the node.js URL code it adapts | the `src/mdurl/` folder of release tag `0.1.2`, commit `596bf1c8752de45fa576a52c315d6d8cc5bb1a4e` |

Their license files are in [licenses](licenses/), exactly as published. marko, used only by `--verify-with-marko` and the tests, isn't bundled.

## Rules

- **Never edit these files.** They are the published libraries, byte for byte. A fix belongs upstream, or in the tool's own code as a workaround, as [STYLE.md](../../STYLE.md) describes for library bugs.
- **The versions must match `uv.lock`.** The tests check that each bundled version is the one `uv.lock` pins, and, in the locked environment, that every bundled file is identical to the package uv installed from PyPI and checked against the lock's hash. These folders are stored by Git without line-ending conversion (see `.gitattributes`), so the comparison holds on Windows too.
- **Ruff, mypy, Bandit, CodeQL, and pytest skip these folders.** They're other projects' code, already tested by those projects; mypy reads the libraries' types from the installed copies instead. CodeQL's exclusion is in `.github/codeql/codeql-config.yml`.

## Where the copies came from

The copies were taken from the projects' release tags on GitHub, because the session that bundled them had no access to PyPI. For mdurl 0.1.2, and for the previous markdown-it-py release, 4.2.0, the tag's files were compared with the PyPI wheel's installed files, themselves checked against the wheel's own record of hashes, and were identical. For markdown-it-py 4.3.0 the same comparison is made by the test suite, the first time it runs in the locked environment.

## Upgrading

Upgrade deliberately, as its own change, and only to a release that meets the dependency rules in [CONTRIBUTING.md](../../CONTRIBUTING.md#code-style):

1. Update the version in `uv.lock` (for example, `uv lock --upgrade-package markdown-it-py`), with the maintainer's approval, then `uv sync --locked`.
2. Replace the library's folder here with the package folder from the newly installed copy (in the environment's `site-packages`), leaving out `__pycache__`, and replace its license files from the same release.
3. Update the table above.
4. Run all four checks. The bundled-library tests confirm the copy matches the lock; the rest of the suite, including the tests that compare marko's reading with the default results, confirms the new parser still reads documents the way the tool relies on.
