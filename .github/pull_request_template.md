<!--
Feature pull requests go into `develop`. Only release pull requests go from `develop` into `main`, and they use the release summary described in commit-message-how-to.md instead of this template.

This description is an engineering handoff, not a release note. A reviewer, or an AI assistant being caught up later, should be able to understand from it alone what changed, why, how it works, what was deliberately left out, and what still needs checking. It also becomes the starting point for the squash commit message.

Write ordinary prose paragraphs as single unwrapped lines, including paragraphs inside list items, and keep the Markdown structure of lists, code, and tables. Fill in each section that applies and remove the example items. For a section that doesn't apply, write "Not applicable" and why. For anything unresolved, write "TBD", what's missing, and who will resolve it. Type, scope, and platform checkboxes just mark what applies; leave the others unticked without explanation. For acceptance criteria, tests, and safety checks, tick an item only when its condition has been met on the revision under review, and explain any left unticked as failed, not run, or not applicable. Required checks must pass; during the approved setup phase, name any check that can't run yet and say why. The reviewer checklist at the end is for the maintainer; contributors leave it blank.
-->

# 🚀 Pull Request

Please follow the [commit and pull request guide](https://github.com/JJoeFowler/python-text-tools/blob/main/commit-message-how-to.md).

## 📋 Summary

<!-- Two to four sentences: what this pull request does and the real reason it matters, not just which files moved. -->

## 🧩 Related Work

- **Issue(s):** <!-- e.g. "Related to #12", or "None". Feature pull requests target develop, so the issue is closed when the change is released to main. -->
- **Related pull requests:** <!-- Earlier or follow-up pull requests, or "None". -->

## 🔍 Details

- **Type of change:**
  - [ ] `feat`: new tool or capability
  - [ ] `fix`: bug fix
  - [ ] `test`: tests only
  - [ ] `docs`: documentation
  - [ ] `style`: formatting only, no change in meaning
  - [ ] `refactor`: restructuring with no change in behavior
  - [ ] `perf`: speed or memory
  - [ ] `build` / `ci` / `chore`: environment, automation, housekeeping
  - [ ] `revert`: undoes an earlier change (name the commit under Why)
  - [ ] ⚠️ **Breaking change** (explain under Additional Notes)

- **Tools affected:** <!-- e.g. unwrap-markdown, or "repo-wide". -->

- **Scope of changes:**
  - [ ] Code
  - [ ] Tests
  - [ ] Configuration (`pyproject.toml`, `uv.lock`, `.gitattributes`, and so on)
  - [ ] Documentation
  - [ ] CI

## ❓ Why

<!-- The problem, need, or failure behind this change. For a bug fix, the root cause: what went wrong, under what conditions, and why. Include the context a reader needs to make sense of it. -->

## 🛠️ What Changed

<!-- What each file or area now does differently, file by file or behavior by behavior. -->

## ⚙️ How It Works

<!-- The implementation in enough detail for a reviewer to check it against the diff: the approach, the key functions, and how edge cases are handled. -->

## 🤔 Why This Approach

<!-- The design decisions, the alternatives that were considered and why they lost, and anything deliberately left out of scope. -->

## 📁 Files Changed

<!-- Replace the example with the net file list for the whole pull request, using git's status letters: A added, M modified, D deleted, R renamed (old path -> new path). Keep it in the code block so the letters and paths line up. At final review, compare it with the combined result against the exact target base; the squash commit message lists what the squash actually changes. -->

```text
M  unwrap-markdown/src/unwrap_markdown.py
A  unwrap-markdown/tests/test_unwrap_markdown_example.py
```

## ✅ Acceptance Criteria

<!-- Specific, checkable conditions that must be true for this pull request to be complete, not generic statements like "it works". Tick each one only when it's actually met. -->

- [ ] Example criterion: replace this

## 🧪 Testing

- **Reviewed head SHA:**
- **Reviewed base SHA:**
- **Tested commit or combined tree SHA:**
- **CI run link(s), if any:**

**Checks** (tick only after the command actually ran and passed on the revision identified above; during the approved setup phase, name each check that can't run yet and say why):

- [ ] `uv run --locked ruff format --check .`
- [ ] `uv run --locked ruff check .`
- [ ] `uv run --locked mypy .`
- [ ] `uv run --locked pytest`

**Test cases performed:**

<!-- The cases actually tested, the command or manual steps, and the result. Include failures and skipped tests. Report automated check results separately from local results. Never claim a test that didn't happen. -->

- [ ] Example test case: replace this

**Platforms tested:**

- [ ] Windows
- [ ] Linux
- [ ] macOS
- **Python version(s):** <!-- e.g. 3.14.10 -->

**Validation still needed:**

<!-- What hasn't been tested yet, and why. Write "None" only if that's truly the case. -->

## 🔐 Security and Safety

- [ ] Every outgoing commit's file changes (including content added and later removed), author, committer, message, and trailers, and this description and its attachments, were checked for secrets, private data, personal email addresses, and private paths.
- [ ] No new runtime network access, or it's documented and the maintainer has approved it.
- [ ] No new runtime dependencies, or each one is named with its reason and license, meets the dependency rules in CONTRIBUTING.md, and its `uv.lock` change was approved.
- [ ] File-changing behavior stays opt-in, and the affected dry run, write scope, unchanged-file handling, and failure paths were reviewed and tested. If no file-changing behavior is affected, leave this unticked and say so.

## ⚠️ Risks

<!-- What could go wrong after this is merged, how likely it is, and how it would show up. Write "None known" if so. -->

## 📎 Additional Notes

<!-- Anything else a reviewer should know: breaking-change details and what users must do, follow-up work, open questions. -->

---

**Reviewer checklist** (for the maintainer only; contributors leave this blank):

- [ ] The repository, pull request number, actual base and head branches and SHAs, combined tree, and merge method match the approved change.
- [ ] The description matches the actual diff and commits.
- [ ] All required checks actually ran and passed for the approved combined result, with the tested revision, platforms, and any CI links recorded; during the approved setup phase only, unavailable checks are named and explained. Any remaining optional validation and risks are resolved or explicitly accepted.
- [ ] Code and tests follow STYLE.md: each docstring would let a newcomer implement the function, including its traps; comments explain why; names are full words; tests follow Arrange-Act-Assert.
- [ ] Every docstring and comment matches what the code actually does.
- [ ] The implementation, its docstrings, and the tests' independent expectations agree with the tool's README; uncertain behavior isn't merely documented as safe.
- [ ] For every changed test, the docstring, every Arrange, Act, and Assert explanation, and every parameter row's rationale were checked against the actual test data and assertions, and the test observes the behavior it claims to establish. A passing structural check wasn't taken as evidence that the explanations are meaningful.
- [ ] No documentation just restates a name; every test says why it exists, and every Arrange, Act, and Assert section explains its purpose rather than only labeling it.
- [ ] Tests cover the new or changed behavior.
- [ ] READMEs and other documentation are updated.
- [ ] The merge method and the final commit message have been approved.
