# python-text-tools

Small, focused Python tools for working with text files. Each tool does one job and changes nothing it doesn't need to. Tools use well-established libraries rather than reinventing what those libraries already do well; each tool's README lists what it needs and gives the exact command to run it. unwrap-markdown uses markdown-it-py to understand Markdown, and edits the original text directly, without rendering or reformatting it; it carries its own copy of the library, so it runs with nothing installed.

## Tools

| Tool | What it does |
|------|--------------|
| [unwrap-markdown](unwrap-markdown/README.md) | Joins safely identified hard-wrapped prose in Markdown paragraphs, list items, and block quotes, and leaves anything ambiguous unchanged. Dry run by default. |
| [check-test-comments](check-test-comments/README.md) | Checks that each Python test marks its Arrange, Act, and Assert sections with explaining comments, as [STYLE.md](STYLE.md) requires. Checks the layout only, not the quality of the comments. |

Each tool lives in its own folder, with a README explaining how to use it.

## Requirements

Python 3.14 or newer. To develop or test the tools, also [uv](https://docs.astral.sh/uv/), which installs the exact library versions recorded in `uv.lock`. What each tool needs to run is listed in its README.

## Using a tool

The first tool, `unwrap-markdown`, is on the `develop` branch; no release has been published yet. For a stable version, use a tagged release from the [Releases](https://github.com/JJoeFowler/python-text-tools/releases) page once one exists. unwrap-markdown bundles the library it needs, so any Python 3.14 or newer runs it straight from a checkout, with nothing to install:

```bash
python unwrap-markdown/src/unwrap_markdown.py --help
```

You can also create the locked environment once and run a tool through it, which is how the tests run and what a tool's optional extras may need. The same commands work on Linux, macOS, and Windows:

```bash
uv sync --locked
uv run --locked python unwrap-markdown/src/unwrap_markdown.py --help
```

If a tool needs a library that isn't available, it says what to do and stops without touching any file. **If a tool fails, report the error rather than working around it**, whether you're a person or an AI assistant: rewriting a tool, or doing its job some other way, loses the protections it exists to provide.

Tools that change files do a dry run by default: they report what they would change and write nothing until you ask them to.

`main` is the stable release branch, and version tags identify each published release. Before the first release, `main` holds only the project's foundations. `develop` collects finished work that hasn't been released yet.

## Our coding standard, and why

The code here is written mostly by AI assistants and reviewed by a person, so it's held to a higher documentation standard than most projects. Every docstring is a specification: detailed enough that someone could implement the function from it alone, including the non-obvious reasons it's written the way it is. Comments explain why, not what. Tests name the behavior, condition, and expected result, explain in their docstring why the case is necessary, and give separate Arrange, Act, and Assert comments that explain what each step does and why. A label with a few words after it isn't enough.

The point is reviewability. When AI writes code, its reasoning is lost unless it's written down, and code that looks clean can hide subtle mistakes. With the intent stated next to the code, a reviewer, human or AI, can compare what the code was meant to do with what it actually does, which is far faster and more reliable than reverse-engineering it. See [STYLE.md](STYLE.md) for the full standard.

## Contributing

Questions, bug reports, and ideas are welcome in [GitHub Issues](https://github.com/JJoeFowler/python-text-tools/issues). Please report security problems privately, through the **Security** tab, rather than in a public issue.

To contribute a change, start with [CONTRIBUTING.md](CONTRIBUTING.md). The full rules for commits, pull requests, merges, and releases are in [commit-message-how-to.md](commit-message-how-to.md).

## License

[MIT](LICENSE). Copyright (c) 2026 Joe Fowler.
