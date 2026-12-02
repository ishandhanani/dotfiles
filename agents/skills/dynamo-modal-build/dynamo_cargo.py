#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["modal>=1.6"]
# ///
"""Run cargo commands for a Dynamo worktree on Modal, warm, shared by many agents.

One deployed app, `dynamo-cargo`, serves every caller. Nothing is built on the host and
no app is created per run.

  shared by everyone  the volume `dynamo-build-cache`: sccache for registry dependencies,
                      the cargo registry, and a base snapshot of a built tree (sources plus
                      target dir) that new slots start from;
  per slot            one container that keeps /src/dynamo and /build/target on local NVMe
                      between calls. A slot is a name, by default the worktree directory
                      name, so each worktree keeps its own warm incremental build and
                      agents on different worktrees never undo each other's work.

Each call packs the worktree (tracked plus untracked non-ignored files, minus top-level
recipes/, docs/, benchmarks/, container/), syncs it by checksum so only files whose content
changed get a new mtime (files the build generates in the tree are left alone), and runs the
command with `bash -c` in /src/dynamo. Workspace crates build incrementally; cargo rebuilds only what changed.

Deploy (once, and after editing this file):
    modal deploy <skill-dir>/dynamo_cargo.py

Run:
    DYNAMO_SRC=/path/to/worktree <skill-dir>/dynamo_cargo.py "cargo test -p dynamo-llm"

Environment:
    DYNAMO_SRC          worktree to build (default ~/dynamo)
    DYNAMO_CARGO_SLOT   slot name (default: basename of DYNAMO_SRC)
    DYNAMO_CARGO_LOG    where the complete output is written (default /tmp/dynamo_cargo.<slot>.<random>.log, unique per call)

Maintenance:
    dynamo_cargo.py --save-base     snapshot this slot's tree, target dirs and sync manifest as the
                                    shared base (do it from a slot that just built main)
    dynamo_cargo.py --refresh-base  build the canonical main targets and save the shared base in one
                                    remote call (set DYNAMO_BASE_CLEAN=1 for a full wipe first)
    dynamo_cargo.py --reset         delete this slot's source tree and target dirs
    dynamo_cargo.py --stats [days]  summarize local JSONL telemetry (default 7 days)

The script's exit code is the remote command's exit code. Calls to one slot run one at a
time; calls to different slots run in parallel. A slot's container stops after 8 idle
minutes; the next call restores the shared base (or starts cold if there is none).
"""

import base64
import datetime
import fcntl
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from collections import defaultdict

import modal

APP_NAME = "dynamo-cargo"
REGISTRY_TAR = "/cache/cargo_registry_dev.tar.zst"
BASE_TAR = "/cache/dev_base/base.tar.zst"
SKIP_TOP_DIRS = {"recipes", "docs", "benchmarks", "container"}
SRC_DIR = "/src/dynamo"
TARGET_DIR = "/build/target"
PY_TARGET_DIR = "/build/target-py"
# Paths the last sync wrote. Kept outside the target dir so `cargo clean` cannot drop it;
# the base snapshot carries it.
MANIFEST = "/build/dynamo_sync_manifest"
TELEMETRY_PATH = os.path.expanduser("~/.cache/dynamo-modal-build/runs.jsonl")
SCALEDOWN_WINDOW = 480
CONTAINER_HOURLY_RATE = 32 * 0.045 + 64 * 0.0076  # 32 vCPU + 64 GiB
BASE_BUILD_CMD = (
    "set -euo pipefail; "
    "cargo check --locked --workspace --all-targets && "
    "cargo clippy --locked --no-deps --workspace --all-targets && "
    "cargo test --locked -p dynamo-llm --lib --no-run && "
    "(cd lib/bindings/python && cargo check --locked)"
)

CARGO_WRAPPER = """#!/bin/bash
if [ -z "${CARGO_TARGET_DIR:-}" ]; then
  case "$PWD" in
    */lib/bindings/python*) export CARGO_TARGET_DIR=/build/target-py ;;
    *)
      case " $* " in
        *"lib/bindings/python"*) export CARGO_TARGET_DIR=/build/target-py ;;
        *) export CARGO_TARGET_DIR=/build/target ;;
      esac
      ;;
  esac
fi
exec /root/.cargo/bin/cargo "$@"
"""

app = modal.App(APP_NAME)
cache_vol = modal.Volume.from_name("dynamo-build-cache", create_if_missing=True)

img = (
    modal.Image.from_registry("ubuntu:22.04", add_python="3.12")
    .apt_install(
        "build-essential",
        "ca-certificates",
        "clang",
        "cmake",
        "curl",
        "git",
        "libclang-dev",
        "libnuma-dev",
        "libssl-dev",
        "libudev-dev",
        "mold",
        "patchelf",
        "pkg-config",
        "unzip",
        "zstd",
    )
    .run_commands(
        "curl -LsSf https://astral.sh/uv/install.sh | sh",
        "curl --proto '=https' -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain 1.96.1 --profile minimal",
        "curl -L https://github.com/mozilla/sccache/releases/download/v0.14.0/sccache-v0.14.0-x86_64-unknown-linux-musl.tar.gz | tar xz --strip-components=1 -C /usr/local/bin --wildcards '*/sccache'",
        "curl -L -o /tmp/protoc.zip https://github.com/protocolbuffers/protobuf/releases/download/v25.8/protoc-25.8-linux-x86_64.zip && unzip -o /tmp/protoc.zip -d /usr/local && rm /tmp/protoc.zip",
        "/root/.cargo/bin/rustup component add clippy rustfmt",
    )
    .apt_install("rsync")
    .run_commands(
        "curl -LsSf https://github.com/nextest-rs/nextest/releases/download/cargo-nextest-0.9.152/cargo-nextest-0.9.152-x86_64-unknown-linux-musl.tar.gz | tar xz -C /usr/local/bin",
        f"echo {base64.b64encode(CARGO_WRAPPER.encode()).decode()} | base64 -d > /usr/local/bin/cargo && chmod +x /usr/local/bin/cargo",
    )
    .env(
        {
            "PATH": "/usr/local/bin:/root/.cargo/bin:/root/.local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin",
            "SCCACHE_DIR": "/cache/sccache",
            "SCCACHE_CACHE_SIZE": "200G",
            "SCCACHE_IDLE_TIMEOUT": "0",
            "CARGO_HOME": "/build/cargo",
            "CARGO_REGISTRIES_CRATES_IO_PROTOCOL": "sparse",
            "RUSTC_WRAPPER": "sccache",
            # CARGO_INCREMENTAL is deliberately NOT set: sccache passes incremental
            # workspace compiles through uncached while caching registry dependencies.
            # Callers can override with CARGO_INCREMENTAL=0 per command when desired.
            "CARGO_PROFILE_DEV_DEBUG": "line-tables-only",
            "CARGO_PROFILE_TEST_DEBUG": "line-tables-only",
            "CARGO_TERM_COLOR": "never",
            # Same flags as the repo's .cargo/config.toml plus mold; env RUSTFLAGS replaces the config's.
            "RUSTFLAGS": "-C link-arg=-fuse-ld=mold -C target-cpu=x86-64-v3 -C force-frame-pointers=yes --cfg tokio_unstable",
            "PCRE2_SYS_STATIC": "1",
        }
    )
)


def _count_files(path: str) -> int:
    total = 0
    for _, _, files in os.walk(path):
        total += len(files)
    return total


def _sh(script: str, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", script], **kwargs)


@app.cls(
    image=img,
    volumes={"/cache": cache_vol},
    cpu=32,
    memory=65536,
    timeout=4 * 3600,
    scaledown_window=SCALEDOWN_WINDOW,
    max_containers=1,
)
class Cargo:
    slot: str = modal.parameter(default="default")

    def _reload(self) -> None:
        try:
            cache_vol.reload()
        except Exception as exc:  # a stale view only costs cache hits
            print(f"[dynamo-cargo] volume reload skipped: {exc}", flush=True)

    def _run_local(self, src_zst: bytes, cmd: str) -> tuple[int, bytes]:
        t0 = time.time()
        log_path = "/tmp/dynamo_cargo.log"
        self._reload()

        # A new container starts from the shared base snapshot when there is one.
        state = "warm"
        if not os.path.isdir(os.path.join(TARGET_DIR, "debug")):
            state = "cold"
            if os.path.exists(BASE_TAR):
                _sh(f"zstd -d -T0 -c {BASE_TAR} | tar -x -C /", check=True)
                state = f"restored base in {time.time() - t0:.0f}s"

        # Sync the worktree. Only files whose content changed are rewritten and get a new
        # mtime, so cargo's fingerprints stay valid for everything else.
        t_sync = time.time()
        incoming = "/tmp/incoming"
        shutil.rmtree(incoming, ignore_errors=True)
        os.makedirs(incoming)
        os.makedirs(SRC_DIR, exist_ok=True)
        subprocess.run(["bash", "-c", f"zstd -d -T0 | tar -x -C {incoming}"], input=src_zst, check=True)
        # Delete only paths that an earlier sync put there and the worktree no longer has.
        # A plain `rsync --delete` would also remove files the build generates inside the
        # source tree (the C bindings header, for one) and force their build scripts to rerun.
        # os.walk lists symlinks to directories in `dirs` and does not follow them.
        current = set()
        for root, dirs, files in os.walk(incoming):
            names = files + [d for d in dirs if os.path.islink(os.path.join(root, d))]
            for name in names:
                current.add(os.path.relpath(os.path.join(root, name), incoming))
        previous = set()
        if os.path.exists(MANIFEST):
            with open(MANIFEST) as fp:
                previous = set(fp.read().splitlines())
        removed = sorted(previous - current)
        for rel in removed:
            try:
                os.remove(os.path.join(SRC_DIR, rel))
            except (FileNotFoundError, IsADirectoryError):
                pass
        # mrsync cannot replace a non-empty directory with a file or symlink: clear those first.
        for rel in current:
            dst = os.path.join(SRC_DIR, rel)
            if os.path.isdir(dst) and not os.path.islink(dst):
                shutil.rmtree(dst)
        sync = subprocess.run(
            ["rsync", "-rlpc", "--itemize-changes", f"{incoming}/", f"{SRC_DIR}/"],
            check=True,
            capture_output=True,
            text=True,
        )
        changed = [line for line in sync.stdout.splitlines() if line and not line.startswith(".")]
        changed += [f"*deleting   {rel}" for rel in removed]
        os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
        with open(MANIFEST, "w") as fp:
            fp.write("\n".join(sorted(current)))
        shutil.rmtree(incoming, ignore_errors=True)

        os.makedirs("/build/cargo", exist_ok=True)
        if not os.path.isdir("/build/cargo/registry") and os.path.exists(REGISTRY_TAR):
            _sh(f"zstd -d -T0 -c {REGISTRY_TAR} | tar -x -C /build/cargo", check=True)
        subprocess.run(["sccache", "--zero-stats"], check=False, capture_output=True)
        header = (
            f"[dynamo-cargo] slot {self.slot}: container {state}; synced {len(changed)} changed paths "
            f"in {time.time() - t_sync:.1f}s; running: {cmd}\n"
        )

        t1 = time.time()
        with open(log_path, "wb") as log:
            log.write(header.encode())
            for line in changed[:40]:
                log.write(f"[dynamo-cargo]   {line}\n".encode())
            log.flush()
            proc = subprocess.run(["bash", "-c", cmd], cwd=SRC_DIR, stdout=log, stderr=subprocess.STDOUT)
            tail = f"[dynamo-cargo] exit {proc.returncode} after {time.time() - t1:.1f}s\n"
            stats = subprocess.run(["sccache", "--show-stats"], capture_output=True, text=True, check=False).stdout
            for line in stats.splitlines():
                if any(k in line for k in ("Compile requests  ", "Cache hits  ", "Cache misses  ", "Non-cacheable calls")):
                    tail += f"[dynamo-cargo] {line.strip()}\n"
            log.write(tail.encode())

        saved_registry = False
        if not os.path.exists(REGISTRY_TAR) and os.path.isdir("/build/cargo/registry/cache"):
            res = _sh(
                f"tar -c -C /build/cargo registry/cache registry/index | zstd -3 -T0 -o {REGISTRY_TAR}.tmp -f"
                f" && mv {REGISTRY_TAR}.tmp {REGISTRY_TAR}",
                check=False,
            )
            saved_registry = res.returncode == 0
        misses_m = re.search(r"Cache misses\s+(\d+)", stats)
        misses = int(misses_m.group(1)) if misses_m else 0
        if misses > 0 or saved_registry:
            subprocess.run(["sccache", "--stop-server"], check=False, capture_output=True)
            try:
                cache_vol.commit()
            except Exception as exc:
                print(f"[dynamo-cargo] volume commit failed: {exc}", flush=True)
        log_zst = subprocess.run(["zstd", "-3", "-T0", "-c", log_path], check=True, capture_output=True).stdout
        return proc.returncode, log_zst

    @modal.method()
    def run(self, src_zst: bytes, cmd: str) -> tuple[int, bytes]:
        return self._run_local(src_zst, cmd)

    def _save_base_local(self) -> str:
        if not os.path.isdir(TARGET_DIR) or not os.path.isdir(SRC_DIR):
            return "nothing to save: this slot has no built tree (run a build in it first)"
        t0 = time.time()
        self._reload()
        subprocess.run(["sccache", "--stop-server"], check=False, capture_output=True)
        if os.path.isdir("/build/cargo/registry/cache"):
            _sh(
                f"tar -c -C /build/cargo registry/cache registry/index | zstd -3 -T0 -o {REGISTRY_TAR}.tmp -f"
                f" && mv {REGISTRY_TAR}.tmp {REGISTRY_TAR}",
                check=False,
            )
        os.makedirs(os.path.dirname(BASE_TAR), exist_ok=True)
        paths = [SRC_DIR.lstrip("/"), TARGET_DIR.lstrip("/"), MANIFEST.lstrip("/")]
        if os.path.isdir(PY_TARGET_DIR):
            paths.append(PY_TARGET_DIR.lstrip("/"))
        _sh(
            f"tar -c -C / {' '.join(paths)} | zstd -1 -T0 -o {BASE_TAR}.tmp -f"
            f" && mv {BASE_TAR}.tmp {BASE_TAR}",
            check=True,
        )
        cache_vol.commit()
        size = os.path.getsize(BASE_TAR) / 1e9
        du_targets = [TARGET_DIR] + ([PY_TARGET_DIR] if os.path.isdir(PY_TARGET_DIR) else [])
        raw = subprocess.run(["du", "-sch", *du_targets], capture_output=True, text=True).stdout.splitlines()[-1].split()[0]
        return f"saved base snapshot: {size:.1f} GB compressed (target dirs {raw}) in {time.time() - t0:.0f}s"

    @modal.method()
    def save_base(self) -> str:
        """Snapshot this slot's source tree and target dirs as the base new slots start from."""
        return self._save_base_local()

    @modal.method()
    def refresh_base(self, src_zst: bytes, clean: bool = False) -> tuple[int, str, bytes]:
        """Build the canonical main targets and save the shared base snapshot in one call."""
        if clean:
            shutil.rmtree(SRC_DIR, ignore_errors=True)
            shutil.rmtree(TARGET_DIR, ignore_errors=True)
            shutil.rmtree(PY_TARGET_DIR, ignore_errors=True)
            if os.path.exists(MANIFEST):
                os.remove(MANIFEST)
            os.makedirs(os.path.join(TARGET_DIR, "debug"), exist_ok=True)
        code, log_zst = self._run_local(src_zst, BASE_BUILD_CMD)
        if code != 0:
            return code, f"base build failed with exit {code}", log_zst
        msg = self._save_base_local()
        return 0, msg, log_zst

    @modal.method()
    def reset(self) -> str:
        shutil.rmtree(SRC_DIR, ignore_errors=True)
        shutil.rmtree(TARGET_DIR, ignore_errors=True)
        shutil.rmtree(PY_TARGET_DIR, ignore_errors=True)
        if os.path.exists(MANIFEST):
            os.remove(MANIFEST)
        return f"slot {self.slot}: source tree and target dirs deleted"


def _pack_worktree(src_root: str) -> bytes:
    listing = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=src_root, check=True, capture_output=True
    ).stdout
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for rel in listing.decode().split("\0"):
            if not rel or rel.split("/", 1)[0] in SKIP_TOP_DIRS:
                continue
            path = os.path.join(src_root, rel)
            if os.path.islink(path) or os.path.isfile(path):
                tar.add(path, arcname=rel, recursive=False)
    return subprocess.run(["zstd", "-3", "-T0"], input=buf.getvalue(), check=True, capture_output=True).stdout


def _record_telemetry(slot: str, src: str, cmd: str, code: int, total_s: float, log_bytes: bytes) -> None:
    try:
        head = log_bytes[:4096].decode("utf-8", errors="replace")
        tail = log_bytes[-4096:].decode("utf-8", errors="replace")
        m_hdr = re.search(r"\[dynamo-cargo\] slot [^:]+: container ([^;]+); synced (\d+) changed paths in ([\d.]+)s;", head)
        state_raw = m_hdr.group(1) if m_hdr else "unknown"
        m_rest = re.search(r"restored base in (\d+)s", state_raw)
        container = "warm" if state_raw == "warm" else ("restored" if m_rest else ("cold" if state_raw == "cold" else state_raw))
        m_exit = re.search(r"\[dynamo-cargo\] exit \d+ after ([\d.]+)s", tail)
        stats = {k: int(v) for k, v in re.findall(r"\[dynamo-cargo\] (Compile requests|Cache hits|Cache misses|Non-cacheable calls)\s+(\d+)", tail)}
        rec = {
            "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "slot": slot,
            "src": src,
            "container": container,
            "restore_s": int(m_rest.group(1)) if m_rest else 0,
            "changed_paths": int(m_hdr.group(2)) if m_hdr else 0,
            "sync_s": float(m_hdr.group(3)) if m_hdr else 0.0,
            "cmd_s": float(m_exit.group(1)) if m_exit else 0.0,
            "total_s": round(total_s, 1),
            "exit_code": code,
            "compile_requests": stats.get("Compile requests", 0),
            "cache_hits": stats.get("Cache hits", 0),
            "cache_misses": stats.get("Cache misses", 0),
            "non_cacheable": stats.get("Non-cacheable calls", 0),
            "cmd": cmd[:500],
        }
        os.makedirs(os.path.dirname(TELEMETRY_PATH), exist_ok=True)
        with open(TELEMETRY_PATH, "a") as fp:
            fcntl.flock(fp, fcntl.LOCK_EX)
            fp.write(json.dumps(rec) + "\n")
            fp.flush()
    except Exception:
        pass


def _print_stats(days: int) -> int:
    if not os.path.exists(TELEMETRY_PATH):
        print(f"No telemetry yet at {TELEMETRY_PATH}")
        return 0
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    rows = []
    with open(TELEMETRY_PATH) as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                ts = datetime.datetime.strptime(rec["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
                if ts >= cutoff:
                    rec["_ts"] = ts.timestamp()
                    rows.append(rec)
            except Exception:
                continue
    if not rows:
        print(f"No runs in the last {days} days ({TELEMETRY_PATH})")
        return 0
    warm = [r for r in rows if r["container"] == "warm"]
    rest = [r for r in rows if r["container"] == "restored"]
    durs = sorted(r["cmd_s"] for r in rows)
    tot_cmd = sum(r["cmd_s"] for r in rows)
    tot_rest = sum(r["restore_s"] for r in rows)
    tot_sync = sum(r["sync_s"] for r in rows)
    req = sum(r["compile_requests"] for r in rows)
    hits = sum(r["cache_hits"] for r in rows)
    misses = sum(r["cache_misses"] for r in rows)
    nc = sum(r["non_cacheable"] for r in rows)
    by_slot = defaultdict(list)
    for r in rows:
        by_slot[r["slot"]].append(r)
    idle_s = 0.0
    for evs in by_slot.values():
        evs.sort(key=lambda r: r["_ts"])
        prev_end = None
        for r in evs:
            end = r["_ts"]
            start = end - r["cmd_s"] - r["restore_s"] - r["sync_s"]
            if prev_end is not None:
                idle_s += min(max(0.0, start - prev_end), SCALEDOWN_WINDOW)
            prev_end = end
        if prev_end is not None:
            idle_s += SCALEDOWN_WINDOW
    active_h = (tot_cmd + tot_rest + tot_sync) / 3600
    idle_h = idle_s / 3600
    print(f"dynamo-cargo telemetry (last {days}d): {len(rows)} runs across {len(by_slot)} slots")
    print(f"  containers: warm={len(warm)} ({100*len(warm)/len(rows):.1f}%), restored={len(rest)} ({100*len(rest)/len(rows):.1f}%)")
    print(f"  cmd time:   total={tot_cmd/60:.1f}m, median={durs[len(durs)//2]:.1f}s, p90={durs[int(len(durs)*0.9)]:.1f}s, restore={tot_rest/60:.1f}m")
    print(f"  est cost:   active={active_h:.2f}h (${active_h*CONTAINER_HOURLY_RATE:.2f}) + idle={idle_h:.2f}h (${idle_h*CONTAINER_HOURLY_RATE:.2f}) = ${(active_h+idle_h)*CONTAINER_HOURLY_RATE:.2f}")
    print(f"  sccache:    req={req}, hits={hits} ({100*hits/max(1,hits+misses):.1f}% cacheable, {100*hits/max(1,req):.1f}% all), misses={misses}, non-cacheable={nc}")
    for sl, grp in sorted(by_slot.items(), key=lambda kv: -sum(r["cmd_s"] for r in kv[1]))[:10]:
        gh = sum(r["cache_hits"] for r in grp)
        gm = sum(r["cache_misses"] for r in grp)
        print(f"    {sl:30s} runs={len(grp):3d} cmd={sum(r['cmd_s'] for r in grp)/60:5.1f}m hits={gh}/{gh+gm}")
    return 0


def _client(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "--stats":
        days = int(argv[1]) if len(argv) >= 2 else 7
        return _print_stats(days)
    if len(argv) != 1:
        print(__doc__.split("Deploy (once")[0].strip(), file=sys.stderr)
        print('\nusage: dynamo_cargo.py "<shell command>" | --save-base | --refresh-base | --reset | --stats [days]', file=sys.stderr)
        return 2
    src = os.path.abspath(os.path.expanduser(os.environ.get("DYNAMO_SRC", "~/dynamo")))
    slot = os.environ.get("DYNAMO_CARGO_SLOT") or os.path.basename(src.rstrip("/")) or "default"
    try:
        cargo = modal.Cls.from_name(APP_NAME, "Cargo")(slot=slot)
        if argv[0] == "--save-base":
            print(f"[dynamo-cargo] slot {slot}: {cargo.save_base.remote()}")
            return 0
        if argv[0] == "--refresh-base":
            clean = os.environ.get("DYNAMO_BASE_CLEAN") == "1"
            log_out = os.environ.get("DYNAMO_CARGO_LOG")
            if not log_out:
                fd, log_out = tempfile.mkstemp(prefix=f"dynamo_cargo.{slot}.refresh.", suffix=".log")
                os.close(fd)
            t0 = time.time()
            code, msg, log_zst = cargo.refresh_base.remote(_pack_worktree(src), clean)
            total_s = time.time() - t0
            log_bytes = subprocess.run(["zstd", "-d", "-c"], input=log_zst, check=True, capture_output=True).stdout
            with open(log_out, "wb") as fp:
                fp.write(log_bytes)
            _record_telemetry(slot, src, f"--refresh-base (clean={clean})", code, total_s, log_bytes)
            print(f"[dynamo-cargo] slot {slot}: {msg}; {total_s:.1f}s total; log: {log_out}")
            return code
        if argv[0] == "--reset":
            print(f"[dynamo-cargo] {cargo.reset.remote()}")
            return 0
        log_out = os.environ.get("DYNAMO_CARGO_LOG")
        if not log_out:
            fd, log_out = tempfile.mkstemp(prefix=f"dynamo_cargo.{slot}.", suffix=".log")
            os.close(fd)
        t0 = time.time()
        code, log_zst = cargo.run.remote(_pack_worktree(src), argv[0])
    except modal.exception.NotFoundError:
        print(f"[dynamo-cargo] app '{APP_NAME}' is not deployed: run `modal deploy {os.path.abspath(__file__)}`", file=sys.stderr)
        return 3
    total_s = time.time() - t0
    log_bytes = subprocess.run(["zstd", "-d", "-c"], input=log_zst, check=True, capture_output=True).stdout
    with open(log_out, "wb") as fp:
        fp.write(log_bytes)
    _record_telemetry(slot, src, argv[0], code, total_s, log_bytes)
    print(f"[dynamo-cargo] slot {slot}: exit {code}; {total_s:.1f}s total; log: {log_out}")
    return code


if __name__ == "__main__":
    sys.exit(_client(sys.argv[1:]))
