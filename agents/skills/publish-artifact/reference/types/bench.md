# Type: bench

Measured results: benchmark runs, A/B comparisons, performance investigations.

- **Slug:** the comparison or subject, for example `sglang-kvcr-vs-mooncake`, `two-tier-kv-fetch-ab`.
- **Main-page budget:** about 250 words of prose, tables excluded.
- **Charts:** 1-3, each answering one question.

## index.md outline

```markdown
---
(frontmatter: title states the finding with its key number)
---
One or two sentences: what was compared, on what hardware, model and workload. Define the main term once.

- <Result for the baseline: number + unit.>
- <Result for each option, compared with the baseline.>
- <Cost or tradeoff, if any.>

![<what the chart plots>](assets/<chart>.svg)

| Setup | <Metric 1> | <Metric 2> | n |
|---|---|---|---|
| <baseline> | | | |
| <option> | | | |

One or two sentences on why the result is what it is, only if it was measured. Say plainly when it was not.

![<second chart, if it answers a second question>](assets/<chart2>.svg)

## Limits

- <At most 3 items, each something that could change the conclusion: run count, sample size, single host, config difference.>

Setup, commands and full numbers: [details](details.md)
```

## details.md outline

Start with `# Details: <subject>` and `[Back to the report](./)`. Then:
- **Setup:** a table covering hardware, model, engine versions and commits, router or policy, and load.
- **Launch commands and configs:** exact commands, not wrapper scripts.
- **Proof the path works:** the log lines that show the mechanism did what you claim.
- **Full result tables:** with confidence intervals and per-bucket breakdowns.
- **Problems found:** only those that affect the numbers.
- **Where the raw data lives:** paths on the machine that ran it.
