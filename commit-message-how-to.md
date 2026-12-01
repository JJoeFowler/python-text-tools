# Commit Message How-To

This guide says how commit messages, pull requests, merges, and releases are done in this repo. It applies equally to people and to AI assistants such as Claude and ChatGPT. It's the authoritative reference; [CONTRIBUTING.md](CONTRIBUTING.md) is the short introduction.

## The One Rule

**A commit message records why a change was made and how it works, not just what changed.**

The diff already shows what changed. Only the message can explain the problem being solved, the reasoning behind the approach, the alternatives that were turned down, and anything a reviewer should know. A message that only restates the diff ("Update unwrap.py", "Fix tests") has failed, however accurate it is.

The goal is the opposite of the one-line summaries that commit tools often generate automatically. A future reader, whether a person or an AI being caught up, should be able to understand the change from the message alone, without the conversation it came from.

## Approval Comes First

No change enters this repository's branches without the maintainer's explicit approval, and actions taken on the maintainer's behalf follow the procedure below.

**What needs approval.** AI assistants, and anyone else working directly in this repo on the maintainer's behalf, need explicit approval before each of these actions:

- creating a commit;
- pushing a branch or a tag;
- opening a pull request, or materially editing its description;
- merging a pull request;
- creating, pushing, or deleting a tag;
- publishing a release;
- deleting a branch (other than GitHub's automatic deletion of a feature branch after an approved merge), or rewriting anything that has already been pushed.

One approval can cover several actions in a row, such as "commit, push, and open the pull request", but only when the maintainer approves that named sequence. Approving a message or description doesn't, on its own, authorize anything else.

**What to show when asking.** The repository, the target branch or pull request, the action, the exact staged changes or commit range, the complete message or description, and the results of the checks. For a merge, include the repository, the pull request number, the base and head branch names and their commit SHAs, the combined tree SHA, the merge method, and the check results for that tree. For a tag, include the version and the exact commit it will point to. Check all of these again just before acting. If anything material changes, such as the content, the scope, the target, or a check result, stop and ask again. A merge approval covers exactly the approved base and head commits: if either has changed, even when the pull request's diff looks the same, check the combined result again and ask again. That doesn't require rebasing the feature branch. Never amend or rebase published commits, force-push, bypass a protection, include unrelated changes, or turn on auto-merge; if something seems to need history rewritten, stop and let the maintainer decide.

**Afterward**, report what happened: the commit SHA, the branch, the pull request number or tag, and whether verification passed. If something fails partway through, report what has already happened before attempting anything else.

**Saving the approved text.** Save the approved complete message as UTF-8 with LF line endings, no byte-order mark, and one final newline. Commit it locally with `git commit --cleanup=verbatim -F <approved-message-file>`. Plain `-F` lets git tidy whitespace and blank lines; `--cleanup=verbatim` keeps the text exactly as approved. Merges on GitHub use the same file, split into a subject and a body (see Merging on GitHub).

**Outside contributors** commit and push freely in their own forks, and open pull requests without asking first. Nothing they propose is merged until the maintainer has reviewed and approved it.

Placeholders in angle brackets throughout this guide, such as `<number>`, stand for real values; they aren't typed literally.

## Branches and Merging

This repo has two permanent branches:

- **`main`** is the released version: the one people clone, link to, and copy from. It only changes when the maintainer decides a set of work is ready.
- **`develop`** is where finished work collects before it's released.

**Nobody commits directly to `main` or `develop`.** Every change reaches them through a pull request that the maintainer reviews and approves.

### Protection settings

Both branches are protected by GitHub rulesets that:

- require a pull request for every change, with no bypass for anyone, including the maintainer;
- block force pushes and branch deletion;
- allow squash merges or merge commits into `develop`, and only merge commits into `main`;
- require zero approving reviews while there is a single maintainer, because GitHub doesn't let the author of a pull request approve it. The maintainer's explicit approval is still mandatory; it just isn't recorded as a GitHub review;
- require the automated checks, once they exist;
- require all review conversations to be resolved before merging.

On `develop`, GitHub Copilot also reviews each pull request automatically, including drafts but not every new push (re-request a review by hand when it's needed); this is advice, not a gate.

Rebase merges are turned off. Linear-history enforcement stays off on both `main` and `develop`, because merge commits are allowed on both.

**Don't require branches to be up to date.** Leave "Require branches to be up to date before merging" off on both branches. Each release merge commit exists only on `main`, never on `develop`, so requiring it on `main` would block the next release, and merging `main` back into `develop` isn't part of this workflow. On `develop`, the combined result is checked before merging instead. Don't use a merge queue or auto-merge, and keep `main` as the default branch.

**Branch cleanup.** GitHub's automatic deletion of merged branches is on, which removes merged feature branches in this repo; `main` and `develop` are protected from deletion. A branch in a contributor's fork belongs to them, so never try to delete it.

**Turning on required checks.** Required check names are added only after the workflows that report them are installed and have run successfully, or the first pull request would be blocked. Until then, including for the first commit, checks are reported as not yet available, never as passed. The development configuration, the automated checks, and the first testable code are added through the normal pull request workflow.

**When the setup phase ends.** The setup exception ends once the first testable tool, with its locked environment, has passed all four checks. Until then, each setup change is approved explicitly and any check that can't yet run is recorded as unavailable. Don't create a meaningless test just to make an empty repo look healthy.

**When CI is added.** The automated checks run on pull requests into both `develop` and `main`, and on pushes to both, on Linux and Windows, with Python 3.14 and 3.15. The oldest version tested is the supported minimum; add each newer Python release to the matrix, and remove an old one only after the maintainer approves raising the minimum. They run `uv sync --locked` and the four check commands, with no path filters, so every pull request reports. They run with read-only permissions and no secrets, never execute contributed code in a privileged `pull_request_target` workflow, and pin external actions to reviewed commit SHAs. Required check names are switched on only after real runs have succeeded.

**Test before relying on it.** In a throwaway repository with the same protection settings, run a feature squash into `develop`, a release into `main`, a second feature squash, and a second release, without ever merging `main` back into `develop`. Check that the second release contains only new work, that the checks report, and that direct pushes and the wrong merge method are refused. Then, in the real repo, check that the same protections are in place before the first normal change. Never create test commits or release tags in the real repo just to prove the settings work. The throwaway test can be reused for future repos with the same settings.

**First-commit exception.** The very first commit, and the creation of `main` and `develop`, have to happen before any protection can exist. The maintainer approves that initial set of files and its commit message, the branches are created, and protection is turned on and checked before any other work. This doesn't permit any later direct push.

### The workflow

1. **Start a feature branch from the latest `develop`.** Name it with the commit type, a slash, and a short lowercase description with dashes, such as `feat/unwrap-markdown`, `fix/crlf-handling`, `docs/contributing-guide`, or `style/normalize-line-endings`. Don't reuse a feature branch after it has been merged; start a new one.
2. **Commit on the feature branch.** Each commit follows this guide and, for work done in the repo itself, is approved before it's made.
3. **Open a pull request from the feature branch into `develop`.** The maintainer reviews and approves it, and chooses for each pull request how it's merged. A **squash merge** turns all of its commits into one commit on `develop`, which suits a branch of rough, work-in-progress commits. A **merge commit** keeps every commit, which suits a branch whose commits each already have a full, approved message. GitHub then deletes the feature branch automatically if it's in this repo; a branch in a contributor's fork is theirs to clean up.
4. **Release by opening a pull request from `develop` into `main`.** The maintainer reviews and approves it, and it's merged with a **merge commit**, never squashed. The release is then tagged.

### Why `develop` → `main` is never squashed

A feature branch is deleted once it's merged, so nothing ever needs to merge from it again, and squashing it is safe. `develop` lives forever. If it were squashed into `main`, git would never record that `develop`'s commits had reached `main`, and every later release pull request would show the old changes again, often with conflicts. A merge commit records that `develop`'s commits are now on `main`, so each release pull request shows only what's new since the last one.

### Pull request descriptions

A pull request description is an engineering handoff, not a release note. It must give a reviewer everything needed to evaluate the whole change, including the important reasoning and validation from its commits, and it must stand on its own, so that it can later be given to an AI assistant to restore the full context. It doesn't need to repeat every intermediate commit or match their combined length.

The repo's pull request template organizes it in this order: Summary, Related Work, Details, Why, What Changed, How It Works, Why This Approach, Files Changed, Acceptance Criteria, Testing, Security and Safety, Risks, and Additional Notes. Follow-up work and open questions go under Additional Notes. Release pull requests use the release summary instead (see The merge commit into `main`).

- **It's Markdown, not a commit message.** Write each ordinary prose paragraph as a single unwrapped line, with a blank line between paragraphs, and keep the Markdown structure of lists, code blocks, and tables.
- **Fill in each section that applies.** For a section that doesn't, write "Not applicable" and why. For something unresolved, write "TBD", what's missing, and who will resolve it. Type, scope, and platform checkboxes just mark what applies; leave the others unticked without explanation. Acceptance, test, and safety checkboxes are different: tick one only when its condition has been met on the revision under review, and explain any left unticked as failed, not run, or not applicable. Required checks must pass; during the approved setup phase, name any check that can't run yet and say why. Contributors leave the maintainer's reviewer checklist blank.
- **Keep validation performed separate from validation still needed.** Never claim a test that didn't happen.
- **Check the commit range before writing it.** Fetch the main repository first. For a feature pull request, run `git log origin/develop..HEAD --oneline` and `git diff --name-status origin/develop...HEAD` on the feature branch; in a fork, use `upstream` in place of `origin`. For a release pull request, run `git log origin/main..origin/develop --oneline`. The range must contain only the work expected for this pull request; stop if it contains anything unrelated. The base branch moving ahead isn't by itself a reason to rebase; update the branch only when conflicts or checks require it.
- **When reviewing an existing pull request, use its actual refs**, not your current checkout. Get its base and head SHAs from GitHub, fetch the head with `git fetch origin refs/pull/<number>/head`, check that it matches the reviewed head SHA, and use `git log <base-sha>..<head-sha> --oneline` and `git diff --name-status <base-sha>...<head-sha>`. For a release, also run `git diff --name-status origin/main...origin/develop`.
- **Link issues correctly.** GitHub only closes an issue automatically when the change reaches the default branch, `main`. Feature pull requests into `develop` say "Related to #12"; the release pull request lists `Closes #12` for each issue it completes.
- **Opening or materially editing a pull request on the maintainer's behalf needs approval**, like a commit. Outside contributors open and edit their own pull requests freely; merging always needs the maintainer's approval.

### The squash commit into `develop`

The squash commit is the permanent record of the feature on `develop` and `main`, so it follows every rule in this guide:

- **Never accept GitHub's suggested squash message as it stands.** The repo is set to prefill it with the pull request title and description. That's raw material, not a commit message: it's Markdown, with emoji headings, checkboxes, and unwrapped lines. Rewrite it in this guide's commit format before it's approved.
- **Write it from the net change.** Keep everything that still matters: the problem, the final approach, the significant alternatives and why they were rejected, the risks, the final validation, any earlier failures that explain the approach, and the open work. Leave out repetition and intermediate details that no longer affect understanding, and say so when a later result superseded an earlier one.
- **Files Changed lists the net result** of the whole pull request, not each intermediate step.
- **End the subject with the pull request number**, as in `feat(unwrap-markdown): add a dry-run mode (#12)`. The number counts toward the 72-character limit.
- **Keep everyone's credit.** Check the authors and co-author trailers in the pull request's actual range, for example with `git log --format=fuller <base-sha>..<head-sha>`, and keep one `Co-Authored-By` trailer for every material contributor, human or AI, without duplicates. Use the address each person has chosen to publish; if it's unclear, ask rather than guessing or copying a private one.
- **It goes through the same approval** as any other commit message.

### A merge commit into `develop`

When a feature branch is merged with a merge commit instead, its own commits are kept on `develop`, so each of them must already meet this guide. The merge commit's message is shorter. Replace GitHub's default subject ("Merge pull request #12 from …") with one in the usual form, ending with the pull request number, such as `feat(unwrap-markdown): add the unwrap-markdown tool (#12)`. Its body gives a Summary of the whole pull request, a Files Changed list of the net result, and the commits it brings in, one line each; the footer carries the trailers. It goes through the same approval as any other commit message.

### The merge commit into `main`

The full detail already lives in the squash commits on `develop`, and the merge brings all of them onto `main`, so the release merge commit is shorter. GitHub's default subject for a merge commit is "Merge pull request #12 from …/develop". Always replace it with `release: vX.Y.Z`, so that releases stand out in `main`'s history. The body:

- summarizes in a few sentences what the release adds or changes, and why it's ready;
- lists every pull request included since the previous release, one line each with its number and subject;
- lists `Closes #number` for each issue the release completes;
- names any breaking changes, and what users need to do about them;
- records the release's own validation: which required checks passed, on which revision, and anything left open, without repeating the individual features' test records;
- ends with the footer block, including a `BREAKING-CHANGE:` line if the release includes any breaking changes.

The release pull request's description carries the same information, in unwrapped Markdown, and serves as the draft of the merge commit; the approved merge message is then written in the commit format, wrapped and with its footer. The template's feature sections, such as How It Works and Acceptance Criteria, are deleted for a release rather than filled with filler.

### Merging on GitHub

Merges into protected branches happen on GitHub, so the approved message is handed to GitHub in two parts. `gh pr merge` takes the subject and the body separately; passing the complete message as the body would repeat the subject line.

1. **Split the approved file** into its subject and a body-only file. Work on bytes, so nothing converts LF to CRLF, and reject a malformed file rather than repairing it after approval. Run these examples from the repo's root folder, and keep every approved message, body file, set of release notes, and review packet in the ignored `.local/` folder, never staged. For example:

   ```python
   from pathlib import Path

   approved_message = Path(".local/approved-message.txt").read_bytes()
   approved_message.decode("utf-8")  # fails if the file isn't valid UTF-8
   if (
       approved_message.startswith(b"\xef\xbb\xbf")
       or b"\r" in approved_message
       or not approved_message.endswith(b"\n")
       or approved_message.endswith(b"\n\n")
   ):
       raise ValueError(
           "The approved message must be UTF-8 with LF endings and one final newline"
       )
   subject_bytes, separator, body_bytes = approved_message.partition(b"\n\n")
   if (
       not separator
       or not subject_bytes.strip()
       or b"\n" in subject_bytes
       or b"\x00" in approved_message
       or not body_bytes.strip()
       or body_bytes.startswith(b"\n")
   ):
       raise ValueError("Expected one subject line, one blank line, and a body")
   Path(".local/approved-body.txt").write_bytes(body_bytes)
   print(subject_bytes.decode("utf-8"))
   ```

2. **Check the pull request on GitHub just before merging**, not just your local copy:

   ```bash
   gh pr view <number> --repo JJoeFowler/python-text-tools --json state,isDraft,baseRefName,baseRefOid,headRefName,headRefOid,isCrossRepository,mergeStateStatus,statusCheckRollup
   ```

   It must be open, not a draft, target the approved branch, have the approved head and base, and pass its required checks. A release's head must be this repo's own `develop`, not a fork's branch with the same name. `--match-head-commit` below protects only the head, not the base, and nothing in the command line can lock the base. If either SHA differs from the approval, stop and ask again. Don't run any other merge in between.

   Fetch the base and the pull request's head from this repo, and check them against the approved SHAs. Compute the combined tree with `git merge-tree --write-tree <approved-base-sha> <approved-head-sha>`, and use its tree ID only if it succeeds; if it reports conflicts, stop. Review it with `git diff <approved-base-sha> <tree-id>` and `git diff --name-status <approved-base-sha> <tree-id>`. The passing CI runs must have tested this tree, not just the head, and must actually have run, not just show a skipped or neutral result. If CI hasn't tested the current combination, run the four checks in a throwaway checkout of the combined tree and record that as local validation; the GitHub checks must still pass. During the approved setup phase, report unavailable checks as described above.
3. **Merge**, using only the command for the approved method:
   - Squash into `develop`: `gh pr merge <number> --repo JJoeFowler/python-text-tools --squash --subject "<approved subject>" --body-file .local/approved-body.txt --match-head-commit <approved-head-sha>`
   - Merge commit into `develop`: the same command with `--merge` in place of `--squash`.
   - Release into `main`: `gh pr merge <number> --repo JJoeFowler/python-text-tools --merge --subject "release: vX.Y.Z" --body-file .local/approved-body.txt --match-head-commit <approved-head-sha>`. Never delete `develop`.
4. **Verify the result.** Get the resulting commit from the pull request itself, not from the tip of a branch, and fetch it:

   ```bash
   gh pr view <number> --repo JJoeFowler/python-text-tools --json state,mergedAt,mergeCommit,baseRefName,headRefName,headRefOid
   git fetch origin <approved-target-branch>
   git rev-parse --verify "<resulting-commit-sha>^{commit}"
   git rev-parse "<resulting-commit-sha>^{tree}"
   ```

   The state must be `MERGED`, and the commit must be on the intended branch. Its tree must match the combined tree that was checked. A squash commit must have exactly one parent, the approved base; a merge commit, into `develop` or `main`, must have exactly two, the approved base and then the approved head. A mismatch is an incident: report it at once, and stop all further merges, tags, and releases. To compare the stored message exactly, read it from the raw commit object, because `git log --format=%B` adds a newline of its own when it displays a message:

   ```python
   import subprocess
   from pathlib import Path

   commit_sha = "<resulting-commit-sha>"
   commit_object = subprocess.check_output(["git", "cat-file", "commit", commit_sha])
   # The commit's headers end at the first blank line; the message follows it.
   stored_message = commit_object.split(b"\n\n", 1)[1]
   if stored_message != Path(".local/approved-message.txt").read_bytes():
       raise ValueError("The stored commit message differs from the approved text")
   ```

   Report any difference to the maintainer, including any normalization GitHub applied. Never rewrite protected history to fix a message. For local commits, also check the commit message and tree against what was approved, because a hook can change either; if one did, stop before pushing and report it.

### Tagging a release

Version tags identify a release of the whole repository, not of a single tool. They use `vMAJOR.MINOR.PATCH`, and the next version number is decided as part of the release approval. `main` and its tags are the released versions; `develop` is unreleased work. Documented command-line options, defaults, exit codes, input and output behavior, and the minimum Python version are compatibility commitments: any incompatible change is described in the release notes, with what users need to do, even during `0.x` development.

**Releases take two approvals**, because the commit to tag doesn't exist until GitHub creates the merge. The first approves the merge. The second, after the merge commit has been verified, approves creating the tag on that commit, pushing it, and publishing the GitHub release; it can cover all three as one named sequence. If it covers only some of them, stop after those.

The version in the root `pyproject.toml` is development metadata, not the released version: it stays at `0.0.0`, and the tag and GitHub release identify each version.

After the release pull request has actually merged, verify the merge in the maintainer's clone, where `origin` is this repo (check with `git remote -v`). Confirm the pull request merged from this repo's `develop`, and check the merge commit's message and its two parents. Then confirm the version tag doesn't exist yet, locally or on GitHub:

```bash
gh pr view <number> --repo JJoeFowler/python-text-tools --json state,mergedAt,baseRefName,headRefName,headRepositoryOwner,mergeCommit
git fetch origin main --tags
git merge-base --is-ancestor <release-merge-sha> origin/main
git show --no-patch --format=fuller <release-merge-sha>
git rev-parse --verify --quiet refs/tags/v0.1.0
git ls-remote --exit-code --tags origin refs/tags/v0.1.0
```

The last two commands check that the tag is absent, and their exit statuses matter more than their output: the first must exit with status 1, and the second with status 2. Check each one on its own; don't chain them with `&&`. Any other failure, such as a network error, doesn't prove the tag is absent. If the tag already exists, stop and work out what happened, rather than moving it.

Then present the merge commit SHA and its tree, the version and tag name, the exact tag message, the release title and notes, and which of create, push, and publish you're asking to do. Once approved, create it on that exact commit, check it, push it, and confirm what GitHub now has:

```bash
git tag -a v0.1.0 <release-merge-sha> -m "v0.1.0"
git cat-file -p refs/tags/v0.1.0
git rev-parse "refs/tags/v0.1.0^{commit}"
git push origin refs/tags/v0.1.0
git ls-remote --tags origin refs/tags/v0.1.0 "refs/tags/v0.1.0^{}"
```

`git cat-file` shows the tagger identity to check before pushing. Record the tag's own SHA (`git rev-parse refs/tags/v0.1.0`) and the commit it points to; the remote listing must show both, with the commit matching the release merge. Check that no GitHub release already exists for this version before publishing. Never silently retry a step that may already have succeeded on GitHub. Never move, overwrite, or reuse a published tag; make a new release instead. If a step fails, report what has already happened. Publish the GitHub release from the existing, verified tag, with the approved notes:

```bash
gh release create v0.1.0 --repo JJoeFowler/python-text-tools --verify-tag --title "v0.1.0" --notes-file .local/approved-release-notes.md
gh release view v0.1.0 --repo JJoeFowler/python-text-tools --json tagName,name,body,isDraft,isPrerelease,url
```

The release notes are Markdown, not a commit message, so they aren't wrapped at 80 columns.

## Subject Line

Ordinary commits use one of these forms, based on [Conventional Commits](https://www.conventionalcommits.org/) with a few stricter local rules:

- `type: description`
- `type(tool): description`
- `type!: description` or `type(tool)!: description`, for a breaking change

The description is a specific, lowercase, imperative phrase: "add", "fix", "remove", not "added" or "adds". A blank line follows the subject.

- **72 characters or fewer.** Tools such as `git log --oneline` and GitHub's commit list show the subject alongside other information, and cut it off when it runs long.
- **Squash commits end with their pull request number**, as in `(#12)`, within the 72 characters.
- **Release merge commits are the only exception:** their subject is `release: vX.Y.Z`.
- **Make it specific.** Someone scanning `git log --oneline` should know what the commit is about.

### Types

| Type        | Use it for |
|-------------|------------|
| `feat:`     | A new tool, or a new capability in an existing tool. |
| `fix:`      | A bug fix. |
| `test:`     | Adding or improving tests, with no change to behavior. |
| `docs:`     | READMEs, this guide, and other documentation. |
| `style:`    | Formatting-only changes, such as whitespace, line breaks, or line endings, with no change in meaning. |
| `refactor:` | Restructuring code without changing what it does. |
| `perf:`     | A change made to improve speed or memory use. |
| `build:`    | `pyproject.toml`, `uv.lock`, dependencies, and the development environment. |
| `ci:`       | Automated checks, such as GitHub Actions. |
| `chore:`    | Housekeeping: `.gitignore`, `.gitattributes`, renames, file moves. |
| `revert:`   | Undoing an earlier commit. The body names the commit being reverted and explains why. |
| `release:`  | Only for the merge commit that brings `develop` into `main`. |

When a commit touches a single tool, name it in parentheses: `feat(unwrap-markdown): add a forced line-ending option`.

**Breaking changes.** An ordinary or squash commit that breaks documented behavior, such as renaming a command-line option or changing a default, puts `!` immediately before the colon, as in `feat(unwrap-markdown)!: rename --write to --apply`, and also has a `BREAKING-CHANGE:` line saying what breaks and what users need to do. That line goes at the start of the footer block at the end of the message (see Message Body). Conventional Commits allows either marker on its own; this repo requires both. Write it with a hyphen, `BREAKING-CHANGE:`, which Conventional Commits defines as the same as `BREAKING CHANGE:`. The hyphen matters: Git doesn't accept a space in a trailer's name, so a `BREAKING CHANGE:` line in the footer block stops Git from reading the block as trailers at all, and the `Co-Authored-By` lines after it are no longer recognized. If the explanation runs past one line, indent each continuation line by one space, which is how Git keeps a trailer going. A release merge keeps its plain `release: vX.Y.Z` subject, without `!`, and describes any breaking changes it includes in its body and in a `BREAKING-CHANGE:` footer line.

If a commit really fits two types, choose the one that matters most to a later reader. If it's really two unrelated changes, split it into two commits.

## Message Body

The body is plain text, wrapped at about 80 columns, so it reads comfortably in a terminal. File paths, URLs, and commands are never broken across lines, even when they run past 80 columns. Bullets are fine. Don't use tables or Markdown bold and italics, because commit messages are read as raw text.

These sections apply to ordinary commits and squash commits; release merge commits use the shorter structure in The merge commit into `main`. Each section heading is a title line, followed by a line of hyphens the same length and then a blank line. Use these sections, in this order:

1. **Summary**: two to four sentences on what the commit does and why it matters.
2. **Files Changed**: every file the commit touches, one per line, marked with git's status letters: `A` added, `M` modified, `D` deleted, `R` renamed (old path, then new).
3. **Why**: the problem or need behind the change, and the context a reader needs to make sense of it.
4. **What Changed**: what each file or area now does differently. Group small related files together when that reads better. Go file by file when the files do different things.
5. **How It Works**: the approach, any design decisions, and the alternatives that were considered and why they lost.
6. **Testing**: exactly what was checked: which tests ran, what was checked by hand, and what wasn't checked. Never claim a check that didn't happen.
7. **Follow-Up**: anything left open, needing a decision, or planned next. Write `None.` if nothing is left.

For a very small commit, such as a typo fix, sections that would only say "nothing" can be left out. Summary, Files Changed, and Why are always present, but in a small commit each can be a single sentence.

**The footer block** comes last, after a blank line: any `BREAKING-CHANGE:` line first, then the trailers (see AI Trailer), all together with no blank lines between them. To confirm Git reads the block, commit and run `git log -1 --format=%(trailers)`: it should list every line of the block.

## Length

A message is as long as it needs to be to explain the change properly, and no longer. The standard is the information a reader needs, not a word count.

- A one-line typo fix might need only a few sentences in total: one each for Summary, Files Changed, and Why.
- A bug fix usually needs a few paragraphs: what went wrong, why, and how the fix prevents it.
- A new tool or a significant design change needs a full explanation: the reasoning, the approach, the alternatives, and the testing.

When in doubt, err on the side of more explanation. Long doesn't mean padded, though: every sentence should tell the reader something true and useful. Never fill space with generic statements.

## AI Trailer

Every commit made by or with an AI assistant ends with a trailer naming it, so it's clear at a glance which assistant took part. Use the assistant's name, and its model when known; never guess a model or an email address:

```text
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

```text
Co-Authored-By: ChatGPT <noreply@openai.com>
```

These lines are this repo's attribution convention; they don't promise that GitHub will link them to an account.

- **Human co-authors keep their credit too**, with the address they've chosen to make public, which is often their GitHub-provided noreply address.
- **When several assistants contributed**, add one line for each, with the one that prepared the final commit first among the AI lines.
- **All trailers go together** at the very end of the message, in the footer block, with no blank lines between them. Git's trailer parsing and GitHub's co-author display both rely on that.
- **Don't publish other tool-generated lines** such as session links, conversation IDs, or tokens. This is a public repo, and such links can point to private conversations.

Commits with no AI involvement have no AI trailer; any human co-author trailers still apply.

## Privacy Before Pushing

This repo is public, and everything pushed to it stays visible, including commit metadata.

- **Commit identity.** Before making commits or annotated tags, configure the public name and GitHub-provided noreply address to attach to them: `git config --local user.name "<public name>"` and `git config --local user.email "<GitHub noreply address>"`. Another address may be used only if its owner has deliberately made it public. The maintainer's GitHub account keeps its email private and blocks pushes that would expose it. The identity GitHub uses for the squash and release commits it creates is checked during setup and after each merge.
- **Check the complete outgoing history, not just the final diff.** Look at every new commit's author, committer, message, trailers, and file changes, including content that was added and later removed, because it stays in history. `git log --format=fuller <base>..HEAD` shows identities and messages, and `git log -p --diff-merges=first-parent <base>..HEAD` shows each commit's changes, including merge commits, compared with their first parent. Check binary files and attachments separately. For an annotated tag, `git cat-file -p <tag>` shows its tagger.
- **For the very first commit**, which has no earlier history to compare against, review the entire staged tree, every staged file's contents, and the proposed identity and message. For a new branch, check every commit not already in this repo's history. Check the push URL too, and never show a URL containing credentials.
- **Check pull request text and attachments** for credentials, personal email addresses, private paths, and private data.
- **If something sensitive has already been pushed**, stop and tell the maintainer. Removing it in a later commit doesn't remove it from history.

## Examples

The examples below run from worst to best. The first three are all common, and all fall short in different ways. The last two are both good: one substantial and one small, because good doesn't mean long.

All the examples are hypothetical. They illustrate the structure of a commit message only: their option names, file names, commands, test counts, and results aren't the tools' real specification, a record of real commits or test runs, or promises about options and defaults. For those, read each tool's own README and tests.

---

### Bad example 1: the one-liner

This tells a future reader almost nothing:

```text
Update script
```

---

### Bad example 2: restating the diff

This is longer, but it only repeats what the diff already shows, with no why and no how:

```text
feat: add join-trailing-space-breaks option

Added a new flag to unwrap_markdown.py. Updated tests and README.
```

---

### Bad example 3: all the sections, but too thin

This is the easiest trap, because it looks like a proper message: it has every section, it's accurate, and it even mentions an alternative. But each section gets only a sentence or two, so a reader still can't tell why the old behavior was a real problem, how the change works in detail, or what could go wrong:

```text
feat(unwrap-markdown): add a forced line-ending option

Summary
-------

Adds a --line-ending option so the tool can be told to write LF or
CRLF, instead of always using the ending native to the operating
system it runs on.

Files Changed
-------------

M  unwrap-markdown/src/unwrap_markdown.py
M  unwrap-markdown/tests/test_unwrap_markdown_line_endings.py
M  unwrap-markdown/README.md

Why
---

The tool always writes the running system's native line ending. AI
assistants run it on Linux, though, and sometimes need to match a
file's existing CRLF endings. There was no way to ask for that.

What Changed
------------

- unwrap_markdown.py takes --line-ending with the values native
  (the default), lf, or crlf.
- test_unwrap_markdown_line_endings.py covers all three values.
- README.md documents the option.

How It Works
------------

The chosen ending is applied only when the file is written back. An
automatic mode that kept each file's existing ending was considered
and rejected as harder to predict.

Testing
-------

All tests and checks pass.

Follow-Up
---------

None.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

---

### Good example: a substantial change

This is the standard to aim for when a change can affect people's files. Each section is developed enough that a reader understands the problem, the design, the risks, and exactly what was and wasn't tested, without any other context. Like all the examples, it's hypothetical, including its test results:

```text
feat(unwrap-markdown): add an option to join trailing-space line breaks

Summary
-------

Adds a --join-trailing-space-breaks option. With it, lines that end in
two or more trailing spaces are joined like ordinary wrapped lines, and
the trailing spaces are removed. Without it, the tool behaves exactly as
before and keeps those lines as forced line breaks. The option exists
mainly so that Markdown converted from plain-text email, where nearly
every wrapped line ends in two spaces, can be unwrapped at all.

Files Changed
-------------

M  unwrap-markdown/src/unwrap_markdown.py
A  unwrap-markdown/tests/fixtures/trailing-space-breaks-before.md
A  unwrap-markdown/tests/fixtures/trailing-space-breaks-after.md
M  unwrap-markdown/tests/test_unwrap_markdown_forced_line_breaks.py
M  unwrap-markdown/README.md

Why
---

In Markdown, a line that ends in two or more spaces is a forced line
break: the renderer shows a visible break there instead of flowing the
text into the next line. The tool has always respected that, because a
writer who adds trailing spaces usually means it, for example in an
address block or a short poem.

Many email clients, and some email-to-Markdown converters, produce the
opposite situation. They hard-wrap every paragraph at a fixed width and
add two trailing spaces to every wrapped line, so the converted file
renders with a break at every one of those lines. In a test run on a
folder of 38 imported emails, 31 files were reported as "no changes"
even though almost every paragraph in them was hard-wrapped. The tool
was doing what it was designed to do, but it couldn't help with exactly
the files that most needed it.

What Changed
------------

unwrap-markdown/src/unwrap_markdown.py

- Adds the --join-trailing-space-breaks command-line flag. It is off by
  default, so existing behavior is unchanged unless it's asked for.
- The function that decides whether a line continues the paragraph
  before it, line_continues_paragraph, now takes a parameter saying
  whether trailing-space breaks should be joined. When they should, the
  trailing spaces are removed and the line is treated as an ordinary
  wrapped line.
- Backslash line breaks (a line ending in "\") are still always kept.
  They are rare in converted email and are almost always deliberate.
- The dry-run report gains a count, "trailing-space breaks joined", so
  the effect of the option is visible before anything is written.

unwrap-markdown/tests/fixtures/trailing-space-breaks-before.md and
unwrap-markdown/tests/fixtures/trailing-space-breaks-after.md

- A before-and-after pair modeled on a typical converted email: wrapped
  paragraphs with trailing spaces, a wrapped list item, a signature
  block, and one backslash break. The after file is what the tool must
  produce with the option on.

unwrap-markdown/tests/test_unwrap_markdown_forced_line_breaks.py

- Adds tests that run the fixture with the option on and off, with
  --line-ending set to match the fixture. With it off, the output bytes
  must be identical to the input bytes. With it on, they must equal the
  after file's bytes exactly.
- Adds a test that a backslash break survives with the option on.

unwrap-markdown/README.md

- Documents the option, what it's for, its main risk (below), and the
  recommendation to always review the dry run first.

How It Works
------------

The joining logic itself didn't need to change. The only question is
whether a line ending in trailing spaces counts as the end of a block
or as a wrapped line, so the option changes that one decision and
nothing else. Removing the trailing spaces at the join matters: leaving
them would put two spaces in the middle of the joined sentence.

Two alternatives were considered. Detecting "email-style" files
automatically, for example by joining trailing-space breaks only when
most lines in a file have them, was rejected because it would make the
tool's behavior depend on a guess that the user can't see or predict.
Always joining them was rejected because it would quietly destroy
deliberate line breaks in ordinary Markdown files. An explicit option
that is off by default keeps the normal behavior safe and makes the
email case a conscious choice.

The main risk is that some lines in an email really should stay
separate, such as a signature, an address, or a sign-off like "Thanks,"
above a name. With the option on, those get joined too, and the tool
can't reliably tell them apart from wrapped text. The README therefore
says to inspect the proposed changes in the dry run before writing, not
just the summary counts. If a deliberate block would be joined, leave
that file unchanged, protect the block with a backslash hard break,
which this option keeps, or edit the input before running the tool
again. Trailing spaces don't protect a break when this option is on.

Testing
-------

- uv run --locked pytest: all 46 tests pass, including the 3 new ones.
- uv run --locked ruff format --check ., uv run --locked ruff check .,
  and uv run --locked mypy .: all pass.
- Dry run on a copy of the 38-email folder with the option on: 33
  files would change. The proposed changes for five of them were
  compared by hand: paragraphs joined correctly, and two signature
  blocks would have been joined, as the risk above describes.
- Not tested on Windows, or with CRLF files that also have trailing
  spaces. The existing line-ending tests suggest that should work, but
  it hasn't been checked.

Follow-Up
---------

- Test on Windows with a CRLF email file before relying on the option
  there.
- Decide whether a later version should offer a way to protect
  specific blocks, such as signatures, from being joined.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

---

### Good example: a small change

A small change still explains why, just briefly. Sections that would only say "nothing" are left out:

```text
docs(unwrap-markdown): say that a dry run never writes files

Summary
-------

Clarifies in the README that the default dry run only reports changes,
without changing how the tool behaves.

Files Changed
-------------

M  unwrap-markdown/README.md

Why
---

The usage example didn't say that changing files needs an explicit
write option, so a reader could think the first command they ran had
already modified their files. The README now says so next to the
command.

Testing
-------

Checked the new wording against the tool's --help output. No code or
tests changed. The repo's required checks must still pass before the
pull request is merged.

Co-Authored-By: ChatGPT <noreply@openai.com>
```

---

## Checklist Before Showing a Draft

1. Does it explain why and how, not just what?
2. Does the subject use one of the allowed forms (with `!` for a breaking change, and `(#number)` for a squash), or the `release: vX.Y.Z` exception? Is it lowercase and imperative after the type, 72 characters or fewer, and followed by a blank line?
3. If an ordinary or squash commit breaks documented behavior, does it have both the `!` and a `BREAKING-CHANGE:` line, spelled with a hyphen, in the footer block? For a release, does it keep the `release: vX.Y.Z` subject and describe any breaking changes in its body and footer?
4. Does Files Changed list every file?
5. Could someone understand the change from the message alone?
6. Did every check listed under Testing actually happen?
7. Is the body wrapped at about 80 columns, with no paths or commands broken?
8. Does the footer block hold the AI trailer if an AI was involved, every human co-author, no session links or private data, and no blank lines inside it?
9. For a squash, does it keep everything that still matters from the pull request and its commits, and everyone's credit?
10. Is it going to the right place? Commits are made on a feature branch, and reach `develop` or `main` only through a pull request, never by a direct push.
11. Have the author, committer, and every trailer been checked for private email addresses?
12. Has the maintainer approved this exact text and the action it's for?
