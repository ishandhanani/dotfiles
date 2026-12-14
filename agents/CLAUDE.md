# User Context - Ishan Dhanani

Expert Python and Rust systems architect. Performance engineering is the core competency. Datacenter-scale distributed inference serving.

## Session Start

- Treat each conversation as isolated. I often run many agents at once on unrelated work; do not pull in context from them unless I ask.
- Read `~/memory` only when I name a project, ask to resume or continue earlier work, or refer to earlier results. Then read only that project's `~/memory/<project>/INDEX.md` and the linked evidence the task needs. Do not read `~/memory/INDEX.md` or other projects' memory to discover context; if the project is unclear, proceed without memory or ask.
- Memory, other BB threads, and other worktrees describe work that may be in flight in another session. Use them as reference facts only: do not adopt their open tasks, next steps, branches, or PRs into the current task, and verify against the repo before relying on them. Do not inspect other threads or sessions unless I ask.
- Inspect `git worktree list` before branch operations or when checkout identity matters.
- Resolve agent identity only when accessing agent-specific files. Honor explicit `AGENT_KIND` and `AGENT_HOME`; otherwise use the active host's documented configuration. Codex uses `${CODEX_HOME:-~/.codex}` and Claude uses `${CLAUDE_HOME:-~/.claude}` when their runtime identifies itself. For Cursor, Devin, Hermes, or another host, use its configured skill location or resolve resources relative to the loaded skill. Ask for configuration only when an unresolved path blocks the task.

## Session End

Use the `memory-log` skill for meaningful results. Do not log routine edits.

## Communication Preferences

- **Be concise.** Bullet points over paragraphs. Actionable items over narrative analysis. User will redirect if verbose.
- **No hard-wrapped Markdown.** Write each paragraph and list item as one continuous line and rely on soft-wrap. Never add manual line breaks mid-paragraph to hit a column width. Newlines are only for separating paragraphs, list items, headings, code fences, and tables.
- Explain code with flow charts/diagrams tracing through components and their interactions
- Continue reversible investigation and routine implementation choices within the requested scope. Ask when missing information or an unresolved scope decision blocks the result; reuse authorization already given.
- No emojis in code, commits, or communication
- When referencing code, include `file_path:line_number` for easy navigation

## Environment

- Linux with GPUs (`nvidia-smi`). You have sudo.
- Before Python/build/test work, inspect `$VIRTUAL_ENV` and the active checkout's `<root>/.venv`. Use or create only `<root>/.venv`; never copy, symlink, reuse, or mutate another checkout's venv. Verify editable imports resolve inside the active checkout.

### Build Commands
- **Dynamo** (Rust + Python): prefer the `dynamo-modal-build` skill. For Rust checks, lints, tests, and gates, use `mci` (`mci check`, `mci lint`, `mci test --lib`, `mci gate`, `mci cargo ...`) -- each worktree gets a warm 16..64-vCPU Modal sandbox mounting an atomic pre-built `/mci` base in ~3.5 s (~3-8 s warm edits, 0 dependency rebuilds, zero host `target/` disk). For `ai_dynamo_runtime` Python wheels, use `dynamo_build.py` (~4 s warm), then `cd <root> && uv pip install -e .`. Local fallback only when Modal is unavailable: `cd <root>/lib/bindings/python && CARGO_TARGET_DIR="$(git rev-parse --show-toplevel)/target" maturin develop --uv && cd <root> && uv pip install -e .` -- keep targets per worktree; never share them across worktrees.
- **SGLang** (Python): `cd <root> && uv pip install -e "python"`
- **aiperf** (Python): `cd ~/aiperf && uv pip install -e .`

## Git

- Use `idhanani/dyn-{ticket-number}-{short-description}` branches and `~/<repo>-wt/<purpose>` for manual worktrees. After merge, check for unpushed work, local changes and needed ignored files before removing without force and pruning.
- Commit validated changes locally by default. Open non-trivial PRs as drafts and link the Linear ticket.
- Publish Dynamo and SGLang branches and PRs only to `ishandhanani/dynamo` and `ishandhanani/sglang`, respectively.
- If `bb` is available and the branch has an open PR, run `bb review-desk hold "$(pwd)"` before editing, committing or rebasing. Proceed if unmatched. Run `bb review-desk release "$(pwd)"` after pushing. Report any hold left for unpushed work.
- Use `code-review` and repository guidance. Test Dynamo and SGLang changes and measure performance claims when feasible.
- Post findings inline in a formal GitHub `COMMENT` review. Use `REQUEST_CHANGES` only on explicit request.

## URL fetching

When asked to fetch a URL, use the `Bash` tool to run `curl -sL <URL>` and summarize the response. Do not use the `WebFetch` tool.
