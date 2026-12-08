# mci (fast remote Cargo on Modal)

`mci` runs Dynamo's Rust checks, lints, tests, and arbitrary Cargo commands on Modal Sandboxes. Source lives in `ishandhanani/toolbox` under `mci/`, with binaries installed at `~/.local/bin/mci` and `~/.local/bin/mci-ctl`.

Run non-compiling checks (`cargo fmt --all -- --check`, `cargo metadata`, `cargo tree`, `cargo machete`) **locally** on the host.

## Commands

| Command | What it runs | Typical warm time |
|---|---|---|
| `mci check` | `cargo check --locked -p <changed...>` (+ `lib/bindings/python` if changed) | 2.5–5.8 s (0.1 s cached) |
| `mci check --rdeps` | Same, widened to reverse-dependency crates | 6–20 s |
| `mci check --all-targets` | Workspace-wide `cargo check --all-targets` | 3–12 s |
| `mci lint` | `cargo clippy --locked --no-deps -p <changed...> -- -D warnings` | 2.6–9.1 s (0.1 s cached) |
| `mci lint --rdeps` | Clippy widened to reverse-dependency crates | 8–25 s |
| `mci test` | Unit tests (`--lib`) of `src/`-changed crates + any edited integration tests (`--test <name>`) | 2–15 s |
| `mci test --all-targets` | All unit + integration test binaries of changed crates | crate-dependent |
| `mci test --lib -E '<expr>'` | Filtered unit tests (`cargo test` fast path for simple single-crate filters, ~1.1 s no-op) | 1.1–10 s |
| `mci test -p <crate> --test <name>` | Named integration test(s) (repeatable `--test a --test b`) | 5–15 s |
| `mci gate` | Full workspace `clippy --all-targets -- -D warnings` + `lib/bindings/python` clippy | 8.3 s cold no-op |
| `mci gate --test` | Full `gate` clippy + full workspace `cargo nextest run` | full suite |
| `mci cargo <args...>` | Any Cargo command on the warm slot (e.g. `mci cargo test --release -p dynamo-kv-indexer ...`) | depends on command |
| `mci warm` | Boot, mount base, and sync this worktree's slot in background | returns immediately |
| `mci plan <intent>` | Print planned command without executing | ~70 ms |
| `mci stats [days]` | Summarize `~/.cache/mci/runs.jsonl` | instant |

Common flags on `check`, `lint`, `test`:
- `--src <path>` (or `DYNAMO_SRC`, default `.`): worktree to build.
- `--slot <name>` (or `MCI_SLOT`, default worktree basename): sandbox slot name. Use `--slot scratch` for 1-shot PR reviews.
- `-p, --package <crate>` (repeatable): explicit crate selection; bypasses git diff and works on clean trees.
- `--since <ref>`: override git merge-base ref.
- `--log <path>` (or `MCI_LOG`): override output log file (default is a unique `/tmp/mci.<slot>.<pid>.log`).
- `-- <args...>`: extra passthrough arguments to Cargo / nextest.

## How it works

```text
agent (N worktrees in parallel)
  │  mci check | lint | test | gate | cargo
  ▼
mci ── Unix socket ──▶ mci daemon (pooled TLS connections across calls, 0.14 s RTT)
  │  blake3 manifest (~45 ms) + 1-RTT delta upload (~35-85 ms)
  │  per-slot local flock serializes cold ensure (warm + check never race)
  ▼
Modal Sandbox per slot (16..64 vCPU burst, 32..64 GiB burst, 2 h idle)
  │  ONE atomic /mci snapshot mounted in ~1.5-2 s (src, target, target-py, cargo, manifest.json)
  │  mci-agent: single slot_lock for sync+exec, killpg process-group cleanup on disconnect
```

- **Unified workspace feature shape:** every command runs with Cargo's `resolver.feature-unification=workspace` (via Cargo's channel override, without touching `rustc`). Switching between `-p dynamo-llm`, `-p dynamo-runtime`, `-p dynamo-kv-router`, and `--workspace` rebuilds **0** dependencies.
- **Bindings isolation:** `/usr/local/bin/cargo` inside the sandbox routes `lib/bindings/python` to `/mci/target-py` and root workspace commands to `/mci/target`.
- **Debug info:** `CARGO_PROFILE_DEV_DEBUG=0` and `CARGO_PROFILE_TEST_DEBUG=0` keep test binaries ~3.6x smaller and link much faster while preserving `file:line` in panic messages.
- **No `sccache` FUSE bottleneck:** pre-built `/mci` snapshots hold all compiled dependencies locally on the mount, and 64-core bursts compile any newly added dependency faster directly than fetching over Modal Volume FUSE.
- **Fresh base:** a BB automation refreshes `mci-dynamo-base` every 4 hours when `origin/main` moves (~2.5 min incremental build + ~6 s atomic diff snapshot), with a weekly clean rebuild on Sundays.

## Maintenance

```bash
mci-ctl list                                        # list live Modal slot sandboxes
mci-ctl terminate <slot>                            # stop a slot sandbox
mci-ctl status <slot>                               # check running/exit status
mci-ctl image                                       # rebuild & publish mci-slot-image
mci-ctl agent ~/toolbox/mci                         # rebuild & install mci-agent on Volume V2
~/toolbox/mci/scripts/refresh-base.sh ~/dynamo      # incremental base refresh (~2.5 min)
~/toolbox/mci/scripts/refresh-base.sh --clean ~/dynamo  # 3-stage clean base rebuild
```
