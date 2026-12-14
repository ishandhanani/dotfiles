#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_DIR="$SCRIPT_DIR"
CLAUDE_SRC="$SOURCE_DIR/CLAUDE.md"
CLAUDE_SETTINGS_SRC="$SOURCE_DIR/claude-settings.json"
CODEX_CONFIG_SRC="$SOURCE_DIR/codex-config.toml"
CLAUDE_STATUSLINE_SRC="$SOURCE_DIR/statusline-command.sh"
SKILLS_SRC="$SOURCE_DIR/skills"
LOCAL_SKILLS_SRC="$HOME/.local_skills"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

if [[ $# -gt 0 ]]; then
    echo "setup.sh takes no arguments and always installs Claude, Codex, Cursor, Devin, and Hermes (when present)."
    exit 1
fi

if [[ ! -f "$CLAUDE_SRC" ]]; then
    echo "Missing source file: $CLAUDE_SRC" >&2
    exit 1
fi

if [[ ! -d "$SKILLS_SRC" ]]; then
    echo "Missing skills directory: $SKILLS_SRC" >&2
    exit 1
fi

if [[ ! -f "$CLAUDE_SETTINGS_SRC" ]]; then
    echo "Missing source file: $CLAUDE_SETTINGS_SRC" >&2
    exit 1
fi

if ! command -v jq >/dev/null 2>&1; then
    echo "jq is required to merge $CLAUDE_SETTINGS_SRC into Claude settings" >&2
    exit 1
fi

if [[ ! -f "$CLAUDE_STATUSLINE_SRC" ]]; then
    echo "Missing source file: $CLAUDE_STATUSLINE_SRC" >&2
    exit 1
fi

backup_if_needed() {
    local target="$1"
    local backup_dir="$2"

    if [[ -L "$target" ]]; then
        rm "$target"
        return
    fi

    if [[ -e "$target" ]]; then
        mkdir -p "$backup_dir"
        mv "$target" "$backup_dir/"
    fi
}

create_link() {
    local src="$1"
    local dest="$2"
    local backup_dir="$3"

    if [[ ! -e "$src" ]]; then
        echo "Source not found: $src" >&2
        return 1
    fi

    backup_if_needed "$dest" "$backup_dir"
    mkdir -p "$(dirname "$dest")"
    ln -sfn "$src" "$dest"
    echo "Linked $dest -> $src"
}

each_skill_dir() {
    local label="$1" skill_dir
    for skill_dir in "$SKILLS_SRC"/* "$LOCAL_SKILLS_SRC"/*; do
        [[ "$label" == claude || "${skill_dir##*/}" != claude-full-permission ]] || continue
        if [[ -d "$skill_dir" ]]; then
            printf '%s\n' "$skill_dir"
        fi
    done
}

link_skills_into() {
    local label="$1"
    local target_skills_dir="$2"
    local backup_dir="$3"
    local skill_dir skill_name link target

    mkdir -p "$target_skills_dir"
    # Retire only dangling links created from this checkout, including old home aliases.
    for link in "$target_skills_dir"/*; do
        [[ -L "$link" && ! -e "$link" ]] || continue
        target="$(readlink "$link")"
        if [[ "$target" == /* && "${target##*/}" == "${link##*/}" && "${target%/*}" -ef "$SKILLS_SRC" ]]; then
            unlink "$link"
            echo "Removed stale skill link $link"
        fi
    done

    while IFS= read -r skill_dir; do
        skill_name="$(basename "$skill_dir")"
        create_link "$skill_dir" "$target_skills_dir/$skill_name" "$backup_dir"
    done < <(each_skill_dir "$label")
}

install_agent() {
    local label="$1"
    local target_dir="$2"
    local primary_instruction="$3"
    local backup_dir="$HOME/.$(basename "$target_dir")-backup-${TIMESTAMP}"

    echo ""
    echo "Setting up ${label} config..."
    echo "-----------------------------"
    mkdir -p "$target_dir"

    create_link "$CLAUDE_SRC" "$target_dir/$primary_instruction" "$backup_dir"
    link_skills_into "$label" "$target_dir/skills" "$backup_dir"

    echo ""
    echo "Installed in $target_dir:"
    echo "  $primary_instruction"
    while IFS= read -r skill_dir; do
        echo "  skills/$(basename "$skill_dir")"
    done < <(each_skill_dir "$label")

    if [[ -d "$backup_dir" ]]; then
        echo ""
        echo "Backed up previous ${label} files to: $backup_dir"
    fi
}

# Skills-only install for agents that discover ~/.…/skills without a CLAUDE.md home.
install_skills_home() {
    local label="$1"
    local target_skills_dir="$2"
    local backup_dir="$HOME/.${label}-backup-${TIMESTAMP}"

    echo ""
    echo "Setting up ${label} skills..."
    echo "-----------------------------"
    link_skills_into "$label" "$target_skills_dir" "$backup_dir"

    echo ""
    echo "Installed in $target_skills_dir:"
    while IFS= read -r skill_dir; do
        echo "  $(basename "$skill_dir")"
    done < <(each_skill_dir "$label")

    if [[ -d "$backup_dir" ]]; then
        echo ""
        echo "Backed up previous ${label} files to: $backup_dir"
    fi
}

install_claude_runtime_files() {
    local target_dir="$1"
    local backup_dir="$HOME/.$(basename "$target_dir")-backup-${TIMESTAMP}"

    local settings="$target_dir/settings.json"
    local merged

    # Claude Code reads only settings.json, which also holds machine-local keys
    # (permissions, hooks, model). Merge the tracked keys in; tracked keys win.
    if [[ -L "$target_dir/claude-settings.json" ]]; then
        rm "$target_dir/claude-settings.json"
    fi
    [[ -f "$settings" ]] || echo '{}' > "$settings"
    merged="$(mktemp "$settings.XXXXXX")"
    jq -s '.[0] * .[1]' "$settings" "$CLAUDE_SETTINGS_SRC" > "$merged"
    mv "$merged" "$settings"
    echo "Merged $CLAUDE_SETTINGS_SRC into $settings"

    create_link "$CLAUDE_STATUSLINE_SRC" "$target_dir/statusline-command.sh" "$backup_dir"

    echo "  settings.json (merged)"
    echo "  statusline-command.sh"
}

echo "Agent config setup"
echo "=================="
echo "Source: $SOURCE_DIR"

CLAUDE_DIR="${CLAUDE_HOME:-$HOME/.claude}"

install_agent "claude" "$CLAUDE_DIR" "CLAUDE.md"
install_claude_runtime_files "$CLAUDE_DIR"
install_agent "codex" "${CODEX_HOME:-$HOME/.codex}" "CLAUDE.md"

CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
backup_if_needed "$CODEX_DIR/AGENTS.md" "$HOME/.codex-backup-${TIMESTAMP}"
ln -sfn "$CODEX_DIR/CLAUDE.md" "$CODEX_DIR/AGENTS.md"
echo "Linked $CODEX_DIR/AGENTS.md -> $CODEX_DIR/CLAUDE.md"

# Codex rewrites config.toml itself (project trust, TUI state), so merge the
# managed settings in place instead of symlinking the file.
merge_codex_config() {
    local target="$1/config.toml"
    mkdir -p "$1"
    touch "$target"
    python3 - "$CODEX_CONFIG_SRC" "$target" <<'PY'
import re, sys
src, dst = sys.argv[1], sys.argv[2]
key_re = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=")
table_re = re.compile(r"^\s*\[([^]]+)\]")

def settings(path):
    table = ""
    for line in open(path):
        header = table_re.match(line)
        if header:
            table = header.group(1).strip()
        key = key_re.match(line)
        yield table, key.group(1) if key else None, line.rstrip("\n")

managed = {}
for table, key, line in settings(src):
    if key:
        managed.setdefault(table, {})[key] = line

lines = []
positions = {}
for table, key, line in settings(dst):
    if (table, key) in {("features", "multi_agent"), ("", "features.multi_agent")}:
        continue
    if table == "" and key and "." in key:
        table, key = key.rsplit(".", 1)
    if key in managed.get(table, {}):
        continue
    lines.append(line)
    if table in managed and table_re.match(line):
        positions[table] = len(lines)

for table, index in reversed(list(positions.items())):
    lines[index:index] = managed.pop(table, {}).values()
root = list(managed.pop("", {}).values())
for table, entries in managed.items():
    root.extend(f"{table}.{line}" for line in entries.values())
lines[:0] = root
out = "\n".join(lines) + "\n"
try:
    import tomllib
    tomllib.loads(out)
except ImportError:
    pass
open(dst, "w").write(out)
PY
    echo "Merged $CODEX_CONFIG_SRC into $target"
}

merge_codex_config "$CODEX_DIR"

# Cursor personal skills: ~/.cursor/skills (never ~/.cursor/skills-cursor).
install_skills_home "cursor" "$HOME/.cursor/skills"

# Devin user skills: primary documented global root.
# (~/.agents/skills is also scanned by Devin but is left for third-party /
# shared installs so we do not triple-list against ~/.claude compat.)
install_skills_home "devin" "$HOME/.config/devin/skills"

# Hermes discovers skills natively via skills.external_dirs (no per-skill
# symlinks). Point it at this repo's skills dir if hermes is installed.
configure_hermes() {
    if ! command -v hermes >/dev/null 2>&1; then
        echo ""
        echo "hermes not on PATH -- skipping hermes skills config."
        return
    fi
    echo ""
    echo "Setting up hermes config..."
    echo "-----------------------------"
    hermes config set skills.external_dirs "$SKILLS_SRC"
}

configure_hermes

echo ""
echo "Setup complete."
