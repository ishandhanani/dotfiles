# Type: pr

A walkthrough or review of one pull request, for content too long or too visual for GitHub: diagrams, per-component changes, measured validation.

- **The GitHub PR description stays the official summary.** Write or update it with the `gh-pr-description` skill, not here. Link this artifact from the PR only when the user asks.
- **Slug:** `<repo>-<number>`, for example `dynamo-15599`, `sglang-38891`. For a review of someone else's PR, add `-review`: `dynamo-15538-review`.
- **Main-page budget:** about 400 words of prose, tables and code excluded.
- **When the PR changes:** republish the same slug and bump `updated`. Name the head commit you describe in the first lines.

## index.md outline

```markdown
---
(frontmatter: title states what the PR does and its effect; sources lists the PR URL and the head commit)
---
PR: <link>. Head <short sha>. One or two sentences: the problem and the change.

- <What changes for users or operators, with numbers if any.>
- <Default behavior: changed or unchanged.>
- <Main risk or open question.>

<Diagram as an SVG in assets/, when the flow is not obvious from text.>

## What changed

| Component | Change | Where |
|---|---|---|
| <crate/module> | <one line> | [file.rs:123](https://github.com/<org>/<repo>/blob/<sha>/path/file.rs#L123) |

## How it was checked

| Check | Result |
|---|---|
| <test suite or command> | <passed n / measured number> |

## Open questions

- <Decision needed, and from whom.>

Commands, full test output and benchmark tables: [details](details.md)
```

For a review, replace "What changed" with "Findings": a table of severity, file:line link, the problem, and a suggested fix, most severe first.

## Rules

- **Link code at a commit SHA,** never a branch, so links do not drift.
- **No AI attribution or tooling chatter;** the same rules as PR descriptions apply.
