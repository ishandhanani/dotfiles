# Cargo commands

`dynamo_cargo.py` runs compiling Rust commands for a Dynamo worktree on Modal: `cargo check`, `clippy`, `test`, `nextest`, or several chained with `&&`. One deployed app, `dynamo-cargo`, serves every caller, so no app is created per run.

Run non-compiling checks (`cargo fmt --all -- --check`, `cargo metadata`, `cargo tree`, `cargo machete`) **locally** when `cargo`/`rustfmt` are on the host instead of waking a 32-vCPU Modal container.

## Run

```bash
# Inner edit loop: stay narrow on the touched crate
DYNAMO_SRC=/path/to/worktree <skill-dir>/dynamo_cargo.py "cargo check -p dynamo-llm && cargo nextest run -p dynamo-llm --lib -E 'test(http::)'"

# Batch multiple integration tests in ONE cargo invocation (never a bash for-loop of cargo test)
DYNAMO_SRC=/path/to/worktree <skill-dir>/dynamo_cargo.py "cargo nextest run -p dynamo-llm --test http-service --test http_metrics"

# Pre-push gate: workspace clippy + bindings once before pushing
DYNAMO_SRC=/path/to/worktree <skill-dir>/dynamo_cargo.py "cargo clippy --locked --no-deps --workspace --all-targets -- -D warnings && (cd lib/bindings/python && cargo check --locked)"

# One-off check or PR review: reuse the shared scratch slot instead of minting a new container
DYNAMO_SRC=/path/to/worktree DYNAMO_CARGO_SLOT=scratch <skill-dir>/dynamo_cargo.py "cargo test -p dynamo-kv-router --lib"
```

- The command runs with `bash -c` in `/src/dynamo`. A `/usr/local/bin/cargo` wrapper automatically routes `lib/bindings/python` commands to `/build/target-py` and root workspace commands to `/build/target`, so checking bindings never thrashes the main workspace's target dir.
- `cargo-nextest` (`0.9.152`) is installed in the image; prefer `cargo nextest run` over `cargo test` for faster parallel test execution and clean failure output.
- The complete output goes to a log file (default `/tmp/dynamo_cargo.<slot>.<random>.log`, unique per call, or `DYNAMO_CARGO_LOG`). The script prints the path. There is no live stream.
- Every run appends a JSONL telemetry record to `~/.cache/dynamo-modal-build/runs.jsonl`. Summarize usage, estimated active/idle cost, and `sccache` hit rates with `<skill-dir>/dynamo_cargo.py --stats [days]`.
- The script's exit code is the remote command's exit code.
- What is sent: tracked plus untracked non-ignored files, minus top-level `recipes/`, `docs/`, `benchmarks/`, `container/`. Uncommitted edits are included, so the run reflects the working tree, not `HEAD`.

| Variable | Meaning | Default |
|---|---|---|
| `DYNAMO_SRC` | Worktree to build | `~/dynamo` |
| `DYNAMO_CARGO_SLOT` | Slot name (`scratch` for 1–2 shot checks) | basename of `DYNAMO_SRC` |
| `DYNAMO_CARGO_LOG` | Where the complete output is written | `/tmp/dynamo_cargo.<slot>.<random>.log` |
| `DYNAMO_BASE_CLEAN` | Set to `1` with `--refresh-base` to wipe target dirs before rebuilding | unset |

## How it stays warm

```text
caller A (worktree x) ──┐                         ┌─ slot x: /src/dynamo + /build/target + /build/target-py
caller B (worktree y) ──┼─> deployed app ─────────┼─ slot y: /src/dynamo + /build/target + /build/target-py
caller C (1-shot)     ──┘   dynamo-cargo          └─ scratch: shared slot for one-off checks
                                  │
                                  └─ volume dynamo-build-cache: sccache, cargo registry, base snapshot
```

- **Slot.** A name, by default the worktree directory name. Each slot is one 32-vCPU / 64 GiB container that keeps its source tree and target dirs on local NVMe between calls. Calls to one slot run one at a time; calls to different slots run in parallel.
- **Sync.** Each call syncs the worktree by checksum. Only files whose content changed get a new mtime, so cargo rebuilds only what depends on them. Files that the build generates inside the tree are left alone; files you delete from the worktree are deleted remotely using `/build/dynamo_sync_manifest`.
- **Incremental + `sccache`.** Workspace crates build incrementally (`CARGO_INCREMENTAL` stays unset — see benchmark below). Registry dependencies come from the shared `sccache` (~98.8% hit rate). When a run has `0` cache misses, `sccache` stays hot in RAM and the volume commit is skipped.
- **Base snapshot.** A new slot, or one whose container stopped, restores the shared snapshot of a built `main` tree (`/build/target`, `/build/target-py`, `/src/dynamo`, manifest) and syncs only the delta. Refreshed nightly via BB automation (`--refresh-base`).
- **Idle.** A slot's container stops after 8 idle minutes (`scaledown_window=480`). Containers are billed while idle (`$1.93/hr`).

## Performance rules (measured)

- **Keep `CARGO_INCREMENTAL` unset for dev slots:** Benchmarked on `origin/main` (`0fd80f5d70`, 32 vCPU): `CARGO_INCREMENTAL=0` was 15% faster on a cold full workspace build (`1513s` vs `1774s`) and 56% smaller on disk (`10.4G` vs `23.7G`), but made a warm 1-line edit `cargo test -p dynamo-llm --lib --no-run` **4.7x slower** (`180s` vs `38s`).
- **Stay on one `-p` feature-unification shape while iterating:** Flip-flopping between `cargo check --workspace`, `cargo check -p dynamo-state-sync`, and `cargo check -p dynamo-llm` changes Cargo's feature unification set and forces ~500 `sccache` fetches over the volume (~150s even at 100% cache hit rate).
- **Avoid `--all-targets` and `--workspace` in the inner loop:** Over a week of factory runs, `--all-targets` accounted for 57% of total build time and `lib/bindings/python` accounted for 40%. Run narrow `-p <crate> --lib` checks while iterating and one full `clippy --workspace --all-targets` + `lib/bindings/python` pass before pushing.
- **Batch test targets:** Pass `--test a --test b --test c` (or `cargo nextest run -p <crate> --test a --test b`) in one Cargo invocation instead of a shell `for` loop.

### Flags & recompile traps

| Flag / env | Effect on cache & build time | Rule |
|---|---|---|
| `--lib` / `--test <name>` | Builds only the unit test or named integration test binary | Default in the inner edit loop |
| `--all-targets` | Builds all ~44 test binaries, examples, and benches (57% of weekly build time) | Only once at the pre-push gate (or on a single narrow crate) |
| `--workspace` | Rebuilds every crate and test target across the workspace | Reserve for final pre-push gate or cross-crate API refactors |
| `--features ...` / `--all-features` | Creates a distinct Cargo feature unification set (~500 `sccache` fetches + workspace recompile, ~150s+) | Run only when you changed feature-gated code; don't toggle back and forth mid-loop |
| Switching `-p` sets | Different `-p` combinations unify features differently (e.g., sidecars vs `dynamo-llm`) | Keep one consistent `-p` set while iterating (for sidecars, use the single sidecar `-p` set in `AGENTS.md`) |
| `--no-deps` on `clippy` | Prevents clippy from re-linting registry dependencies | Always pass `cargo clippy --locked --no-deps ...` |
| `--locked` | Prevents Cargo from mutating `Cargo.lock` remotely | Always pass `--locked` on checks, clippy, and tests |
| `--release` / `--profile profiling` | Separate profile directory and full uncached optimization pass | Never for routine dev/unit tests; only for perf work or wheels (`dynamo_build.py`) |
| `RUSTFLAGS=...` / `CARGO_INCREMENTAL=0` | Replaces image `RUSTFLAGS` (rebuilds every dep) or disables incremental (4.7x slower `dynamo-llm` tests) | Never override in dev commands |

## Maintenance

```bash
modal deploy <skill-dir>/dynamo_cargo.py                                     # once, and after editing the script
DYNAMO_SRC=<worktree on main> <skill-dir>/dynamo_cargo.py --refresh-base     # incremental main build + save base + refresh registry
DYNAMO_BASE_CLEAN=1 DYNAMO_SRC=<main> <skill-dir>/dynamo_cargo.py --refresh-base  # clean wipe + rebuild base
DYNAMO_SRC=<worktree on main> <skill-dir>/dynamo_cargo.py --save-base        # snapshot an already-built slot
DYNAMO_SRC=<worktree> <skill-dir>/dynamo_cargo.py --reset                    # delete this slot's tree and target dirs
<skill-dir>/dynamo_cargo.py --stats 7                                        # summarize last 7 days of JSONL telemetry
```

- Redeploying restarts every slot's container. The next call in each slot restores the base snapshot.

## Gotchas

- Never set `CARGO_INCREMENTAL=0` globally in the image environment: warm `dynamo-llm` test rebuilds regress from ~38s to ~180s.
- Env `RUSTFLAGS` replaces the repo's `.cargo/config.toml` flags. The image re-adds `target-cpu=x86-64-v3`, `force-frame-pointers` and `--cfg tokio_unstable`; keep them in sync with the repo.
- The image has `clippy`, `rustfmt`, `cargo-nextest`, `mold`, and `protoc`. It has no GPU, NIXL or CUDA toolkit, and no `cargo machete` (run `fmt`/`metadata`/`tree`/`machete` locally on the host).
- Two worktrees with the same directory name share a slot. Set `DYNAMO_CARGO_SLOT` to keep them apart, or `DYNAMO_CARGO_SLOT=scratch` for quick one-off runs.
- Take a baseline and its comparison run in the same slot when you compare timings; test results do not depend on the slot.
