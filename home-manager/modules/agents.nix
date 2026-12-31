{ config, lib, pkgs, ... }:

# AI agent CLIs that are distributed outside nixpkgs

let
  darwinSystemPath = lib.optionalString pkgs.stdenv.isDarwin ":/usr/bin:/bin:/usr/sbin:/sbin";
in
{
  home.activation.installAgentCLIs = lib.hm.dag.entryAfter [ "writeBoundary" "linkGeneration" ] ''
    export PATH="$HOME/.local/bin:${pkgs.coreutils}/bin:${pkgs.curl}/bin:${pkgs.gzip}/bin:${pkgs.gnutar}/bin:${pkgs.gawk}/bin:${pkgs.git}/bin${darwinSystemPath}:$PATH"
    export CI=1
    set -eo pipefail

    INSTALL_DIR="$HOME/.local/bin"
    run mkdir -p "$INSTALL_DIR"

    install_claude() {
      if command -v claude >/dev/null 2>&1; then
        echo "✅ Claude already installed, skipping"
        return 0
      fi

      echo "📦 Installing Claude..."
      curl -fsSL https://claude.ai/install.sh | ${pkgs.bash}/bin/bash
    }

    install_devin() {
      if command -v devin >/dev/null 2>&1; then
        echo "✅ Devin already installed, skipping"
        return 0
      fi

      echo "📦 Installing Devin..."
      if curl -fsSL https://cli.devin.ai/install.sh | ${pkgs.bash}/bin/bash; then
        return 0
      fi

      if command -v devin >/dev/null 2>&1; then
        echo "Devin binary installed; skipping interactive setup"
        return 0
      fi

      echo "Devin installer failed"
      return 1
    }

    install_cursor() {
      if command -v cursor-agent >/dev/null 2>&1; then
        echo "✅ Cursor already installed, skipping"
        return 0
      fi

      echo "📦 Installing Cursor..."
      curl https://cursor.com/install -fsS | ${pkgs.bash}/bin/bash
    }

    install_codex() {
      if command -v codex >/dev/null 2>&1; then
        echo "✅ Codex already installed, skipping"
        return 0
      fi

      if [ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]; then
        echo "⚠️ Codex from ishandhanani/codex is only built for Linux x86-64, skipping"
        return 0
      fi

      echo "📦 Installing Codex from ishandhanani/codex..."

      asset_suffix="linux-x86-64"
      tags=$(curl -fsSL "https://api.github.com/repos/ishandhanani/codex/tags?per_page=100" \
        | ${pkgs.jq}/bin/jq -r '.[].name' \
        | grep '^enforce-us-v' \
        | sort -rV)

      if [ -z "$tags" ]; then
        echo "❌ No Codex releases found"
        exit 1
      fi

      tmp=$(mktemp -d)
      downloaded=0
      while IFS= read -r tag; do
        tag_stripped=''${tag#enforce-us-v}
        version=$(echo "$tag_stripped" | cut -d- -f1)
        suffix=$(echo "$tag_stripped" | cut -s -d- -f2)
        suffix_part=''${suffix:+-$suffix}
        asset_name="codex-''${version}-enforce-us''${suffix_part}-''${asset_suffix}.tar.gz"

        release_body=$(curl -fsSL "https://api.github.com/repos/ishandhanani/codex/releases/tags/$tag" \
          | ${pkgs.jq}/bin/jq -r '.body // empty')
        expected_sha=$(printf '%s\n' "$release_body" | grep -F "$asset_name" | grep -oE '[0-9a-f]{64}' | head -n1)
        if [ -z "$expected_sha" ]; then
          echo "⚠️ No SHA-256 published for $asset_name, skipping $tag"
          continue
        fi

        url="https://github.com/ishandhanani/codex/releases/download/$tag/$asset_name"
        echo "📦 Trying $asset_name..."
        if ! curl -fsSL "$url" -o "$tmp/codex.tar.gz" 2>/dev/null; then
          continue
        fi
        actual_sha=$(sha256sum "$tmp/codex.tar.gz" | cut -d' ' -f1)
        if [ "$actual_sha" != "$expected_sha" ]; then
          echo "❌ SHA-256 mismatch for $asset_name"
          rm -rf "$tmp"
          exit 1
        fi
        downloaded=1
        break
      done <<< "$tags"

      if [ "$downloaded" -ne 1 ]; then
        echo "❌ No SHA-verified Codex asset found for $asset_suffix"
        rm -rf "$tmp"
        exit 1
      fi

      tar -xzf "$tmp/codex.tar.gz" -C "$tmp"

      codex_bin=$(find "$tmp" -maxdepth 2 -type f -name "codex" | head -n1)
      if [ -z "$codex_bin" ]; then
        echo "❌ codex binary not found in archive"
        rm -rf "$tmp"
        exit 1
      fi
      cp "$codex_bin" "$INSTALL_DIR/codex"
      chmod +x "$INSTALL_DIR/codex"

      host_bin=$(find "$tmp" -maxdepth 2 -type f -name "codex-code-mode-host" | head -n1)
      if [ -n "$host_bin" ]; then
        cp "$host_bin" "$INSTALL_DIR/codex-code-mode-host"
        chmod +x "$INSTALL_DIR/codex-code-mode-host"
      fi

      rm -rf "$tmp"
      echo "✅ Codex $version installed"
    }

    if [[ -n "''${DRY_RUN:-}" ]]; then
      echo "Would install missing agent CLIs"
    else
      install_claude
      install_devin
      install_cursor
      install_codex
    fi

    echo "✅ Agent CLIs check complete"
  '';
}
