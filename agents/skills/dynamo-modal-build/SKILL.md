---
name: dynamo-modal-build
description: >-
  Build and test Dynamo on Modal instead of on the host, with one pre-built base shared by every agent and machine. Two pieces: `mci` for fast remote cargo (check, lint, test, gate, arbitrary cargo commands) and `dynamo_build.py` for ai_dynamo_runtime Python wheels. Use for rebuilding wheels, running Rust checks/lints/tests without a local target dir, and whenever several agents build Dynamo concurrently.
---

# Dynamo builds on Modal

Run Dynamo's compiling Rust builds on Modal. The host keeps no `target/` dir and runs non-compiling checks (`cargo fmt`, `cargo metadata`, `cargo tree`, `cargo machete`) locally.

| You want | Use | Reference |
|---|---|---|
| Rust check, lint, test, gate, or any cargo command | `mci` | [references/mci.md](references/mci.md) |
| An `ai_dynamo_runtime` Python wheel for a venv | `dynamo_build.py` | [references/wheel.md](references/wheel.md) |
| Legacy Modal Function fallback (if `mci` is unavailable) | `dynamo_cargo.py` | [references/cargo.md](references/cargo.md) |

Read the reference for the piece you need before running it.

## Default: `mci`

Run from inside any Dynamo worktree (or pass `--src /path/to/worktree`). `mci` mounts a pre-built atomic base snapshot (`/mci`) in ~2 s, syncs only changed files in ~75 ms, and keeps Cargo's workspace feature unification active so single-crate `-p` checks, lints, and tests rebuild **zero** dependencies.

```bash
mci warm                               # optional: pre-warm this worktree's slot in background
mci check                              # type-check changed crates (~2.5-5.8 s warm)
mci lint                               # clippy -D warnings on changed crates (~2.6-9.1 s warm)
mci test --lib                         # unit tests of changed crates (~5-15 s compile+link)
mci test --lib -E 'test(overlap)'      # filtered unit test (~2.8 s)
mci test -p dynamo-llm --test http-service
mci gate                               # full workspace clippy --all-targets + python bindings
mci gate --test                        # full clippy + full workspace nextest
mci cargo <any cargo args...>          # any custom cargo invocation on the same warm slot
```

- Output streams live and also writes to a unique per-call log file (`/tmp/mci.<slot>.<pid>.log`, or `MCI_LOG`), so concurrent agents never clobber each other's logs.
- One warm sandbox slot per worktree (named after the worktree basename, 2-hour idle window, 16..64 vCPU burst). For 1-shot PR reviews or quick checks, pass `--slot scratch`.
- Explicit `-p <crate>`, `--lib`, `--test <name>`, `-E <expr>`, and `--rdeps` work on both dirty and clean checkouts.
- Re-running an unchanged `check` or `lint` returns in ~0.1 s from the slot's result cache (tests are never cached).
- Inspect usage and timings with `mci stats [days]`.

## Rules

- Do not run `cargo build`, `cargo check`, `cargo test`, `cargo clippy`, or `maturin` on the host when Modal is available. A full Dynamo target dir is 35 to 70 GB.
- Run non-compiling checks **locally** when the toolchain is installed on the host: `cargo fmt --all -- --check`, `cargo metadata`, `cargo tree`, and `cargo machete` do not need a remote sandbox.
- Keep the inner edit loop narrow (`mci check`, `mci lint`, `mci test --lib -E '...'`). Reserve `mci gate` and `mci gate --test` for pre-push verification.
- Never override `RUSTFLAGS`, `CARGO_INCREMENTAL=0`, or `CARGO_PROFILE_*_DEBUG` in routine commands; matching the base build settings is what keeps rebuilds at 0 dependencies.
