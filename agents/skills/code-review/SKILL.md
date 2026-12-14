---
name: code-review
description: Review code, PRs, designs, or documents for material correctness, safety, and performance issues.
---

Review the named target. For an unspecified code change, compare the current branch with its merge base against the actual target branch.

- Trace changed contracts through callers. Check ownership, compatibility, error handling, and tests.
- Follow concurrent and distributed state through cancellation, partial failure, retry, and recovery. Check ordering, lock scope, and backpressure.
- Compare hot-path work and resource bounds under realistic load. Quantify regressions where practical and distinguish measurements from estimates.

Verify each finding with a concrete trace, focused test, or benchmark. Prioritize problems the change introduces or worsens. Skip speculative cases and style preferences.

Report findings once, highest severity first. Give the location, trigger, consequence, evidence, and smallest fix. State what you checked and any gaps, even when no issues remain.
