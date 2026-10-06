---
name: publish-artifact
description: Write a short, readable artifact (benchmark results, PR walkthrough, or design proposal) and publish it as a link others can open. Use when asked to share, host, or publish results, a report, a chart, a PR write-up, a design, or an HTML page. Publishing works only on a machine with a local publish config.
---

# Publish an artifact

An artifact is a page written for someone who was not in the session. Every artifact has one type, one folder, and the same layout, and it goes live only through `scripts/publish.py`.

## Before you start

- **Machine config:** publishing needs `~/.config/publish-artifact/config` (`ARTIFACT_DIR`, `ARTIFACT_URL`). If it is missing, this machine cannot publish. Say so and stop; do not set up hosting. Server details, when present, are in `~/.config/publish-artifact/server.md`.
- **Pick the type.** If none fits, stop and ask the user. Do not invent a type or squeeze the content into the wrong one.

| Type | For | Template |
|---|---|---|
| `bench` | Measured results: runs, A/B comparisons, performance | `reference/types/bench.md` |
| `pr` | Pull request walkthroughs and reviews too long for GitHub | `reference/types/pr.md` |
| `design` | Proposals, DEP and RFC drafts, explainers | `reference/types/design.md` |

Read only the template for your type. It has that type's outline, word budget and slug rule.

## Layout

```
<ARTIFACT_DIR>/
  index.html                        generated; never edit
  <type>/
    index.html                      generated; never edit
    <created>-<slug>/               for example bench/2026-10-05-sglang-kvcr-vs-mooncake/
      index.md                      the page; frontmatter, then the body
      details.md                    optional second page, linked once at the bottom of index.md
      assets/                       charts, chart specs, small data files (.svg .png .jpg .json .csv .html .txt)
```

The link is `<ARTIFACT_URL>/<type>/<created>-<slug>/`. Nothing else is allowed in the folder: no scripts, logs, run directories, or symlinks. Raw data stays where it was produced, and `details.md` says where.

## Frontmatter

`index.md` starts with this block. Quote any value that contains `: `.

```yaml
---
type: bench
title: "On SGLang, Mooncake cuts moved-turn time to first token 9x; KVCR fetch barely helps"
summary: "One line for the index page: the result with its key numbers."
created: 2026-10-05
updated: 2026-10-05
status: current
sources:
  - "https://github.com/ai-dynamo/dynamo/pull/15599"
  - "repo @ commit, image tags, where the raw data lives"
---
```

- **title:** states the finding or the proposal, at most 120 characters. The body has no `# ` heading, because the page shows the title.
- **summary:** one line, at most 200 characters, shown on the index page.
- **created:** fixed for the artifact's whole life. It is part of the folder name.
- **updated:** change it on every republish that changes content.
- **status:** `current` or `superseded`. A superseded artifact also needs `superseded_by: <type>/<created>-<slug>`.
- **sources:** what someone needs to check or reproduce the content.

## Steps

1. **Draft in your working directory,** for example `<work>/artifact/`, never inside `ARTIFACT_DIR`.
2. **Write `index.md`** from the type template, and `details.md` if needed.
3. **Make charts** with `scripts/bars.py spec.json assets/<name>.svg`; the spec format is at the top of the script. Keep the JSON spec next to the SVG in `assets/`. Render each chart and look at it before publishing:
   `google-chrome --headless=new --no-sandbox --hide-scrollbars --window-size=<svg width>,432 --screenshot=/tmp/check.png file://$PWD/assets/<name>.svg`
4. **Check:** `scripts/publish.py check <type> <slug> <draft-dir>`. Fix every error. Treat warnings (word budget, unused assets) as things to fix unless the user asked for that content.
5. **Publish:** `scripts/publish.py publish <type> <slug> <draft-dir>`. It copies the draft into place, rebuilds the index pages, and checks that the pages return 200.
6. **Look at the live page** with a headless Chrome screenshot of the printed link, then give the user the link.

## Rules

- **Only `publish.py` writes to `ARTIFACT_DIR`.** Do not copy, edit, move, or delete files there by hand, and never edit the generated `index.html` files.
- **Slug:** lowercase words joined by `-`, at most 6 words, naming the subject (`sglang-kvcr-vs-mooncake`). No date, and no state words such as `final`, `new`, `v2`, `draft`, `latest`.
- **Update or new:**
  - Same question with new data or fixes: republish the same slug with the same `created`, and bump `updated`. The link stays the same.
  - A different question: a new slug.
  - `publish.py` refuses a second artifact with an existing slug.
- **Retire, don't delete:** when an artifact is replaced, republish the old one with `status: superseded` and `superseded_by`. Delete an artifact only when the user asks.
- **Never publish** secrets, tokens, credentials, private keys, or session and agent chatter. `publish.py` scans for common secret formats, but you are still responsible.

## Writing rules (all types)

The reader was not in the session and has a few minutes.

- **Start with the answer:** the first lines after the frontmatter answer the question with numbers or a concrete decision.
- **Figures and tables over prose:** a chart or table before long text, and exact numbers in a table under the chart.
- **One second hop:** setup, commands, configs, raw tables and logs go in `details.md`, linked once at the bottom.
- **No process story:** leave out what was tried, what broke and how it was fixed, unless it changes how to read the result.
- **Plain words:** short sentences, numbers instead of adjectives. Define each term once and use the same name everywhere, including chart legends.
- **Units and counts:** every number has a unit, and where it matters, n and the number of runs.
- **Mark unmeasured claims:** say "expected, not measured" next to any estimate.

## Chart rules

- **Colors:** `scripts/bars.py` uses a validated palette in a fixed order. Keep the same series order in every chart of an artifact, so each setup keeps its color, and put the baseline first.
- **Labels:** the chart title says what is plotted, each panel carries its unit, and values are labeled on the bars.
- **Never a dual axis:** use two panels or two charts.
- **Other chart types** (CDF, time series): load the `dataviz` skill and write the SVG directly, since matplotlib may not be installed.
