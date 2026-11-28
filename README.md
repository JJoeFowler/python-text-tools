# python-text-tools

Small, focused Python tools for working with text files. Each tool does one job, changes nothing it doesn't need to, and runs with Python's standard library alone. Once you have a compatible Python, there's nothing else to install.

## Tools

| Tool | What it does |
|------|--------------|
| *None yet* | The first tool, `unwrap-markdown`, is in development. |

Each tool lives in its own folder, with a README explaining how to use it.

## Requirements

Python 3.14 or newer. No other packages are needed to run the tools.

## Using a tool

The repo currently holds only its foundations; no tool has been released yet. Once one is, download a tagged version from the [Releases](https://github.com/JJoeFowler/python-text-tools/releases) page or clone the repo, follow the tool's own README, and run its script directly. Check first that your Python is 3.14 or newer. For example, once `unwrap-markdown` exists, from the repo's root folder:

```bash
# Linux and macOS (use whichever command runs your Python 3.14 or newer)
python3.14 --version
python3.14 unwrap-markdown/src/unwrap_markdown.py --help
```

```powershell
# Windows, using the Python launcher
py -3.14 --version
py -3.14 unwrap-markdown\src\unwrap_markdown.py --help
```

Tools that change files do a dry run by default: they report what they would change and write nothing until you ask them to.

`main` is the stable release branch, and version tags identify each published release. Before the first release, `main` holds only the project's foundations. `develop` collects finished work that hasn't been released yet.

## Contributing

Questions, bug reports, and ideas are welcome in [GitHub Issues](https://github.com/JJoeFowler/python-text-tools/issues). Please report security problems privately, through the **Security** tab, rather than in a public issue.

To contribute a change, start with [CONTRIBUTING.md](CONTRIBUTING.md). The full rules for commits, pull requests, merges, and releases are in [commit-message-how-to.md](commit-message-how-to.md).

## License

[MIT](LICENSE). Copyright (c) 2026 Joe Fowler.
