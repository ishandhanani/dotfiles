# Type: design

A proposal, DEP or RFC draft, or an explainer of how something works.

- **Slug:** the subject, for example `sglang-kvcr-cuda-copy`, `artifact-layout`.
- **Main-page budget:** about 600 words of prose, tables excluded.
- **Status:**
  - `current` while it is the live proposal or the accurate explanation.
  - After a decision, update the page to say what was decided.
  - When a newer design replaces it, republish it as `superseded` with `superseded_by`.

## index.md outline (proposal)

```markdown
---
(frontmatter: title states the proposal, not the topic: "Copy KVCR host memory to GPU with CUDA in the linker")
---
One or two sentences: the problem, with a number that shows it matters.

- <What we propose.>
- <Expected effect, marked "expected, not measured" until it is measured.>
- <What it costs or changes for others.>

<Diagram as an SVG in assets/: the flow before and after.>

## Proposal

<Short sections or bullets: components, interfaces, and the change in each. Code shapes in fenced blocks.>

## Alternatives

| Option | Pros | Cons | Why not |
|---|---|---|---|

## Open questions

- <Decision needed, and from whom.>

Background, measurements and references: [details](details.md)
```

## index.md outline (explainer)

Start with what the reader will understand by the end. Then a diagram, then a walk through the flow with `file:line` links at a commit SHA, then a short "common mistakes" list.

## Rules

- **Separate fact from proposal:** what exists today has a link to code or data; what is proposed is marked as proposed.
- **Do not duplicate a DEP.** If a DEP issue exists, link it in `sources` and keep the artifact for diagrams and detail the issue cannot hold.
