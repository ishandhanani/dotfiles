{ pkgs, lib, ... }:

# bb-handoff moves your bb threads between two Linux boxes, one of which runs bb at a time
# (workbox by day, devbox from the phone at night). It moves conversations only: bb's state
# plus the Claude and Codex sessions behind each thread. Code does not move; push it first.
#
# Both boxes keep that state under /home/ubuntu, devbox's home. On a box whose user is not
# ubuntu, `bb-handoff setup` points bb there; /home/ubuntu must be a bind mount of your home
# (one line in /etc/fstab, see README). Saved paths then mean the same thing on either box.
let
  bb-handoff = pkgs.writeShellApplication {
    name = "bb-handoff";
    runtimeInputs = [ pkgs.rsync pkgs.openssh pkgs.coreutils pkgs.gnugrep ];
    text = ''
      usage() {
        cat <<'EOF'
      bb-handoff push <host>    move your threads from this box to <host>; bb stops here, starts there
      bb-handoff pull <host>    move them from <host> to this box; bb stops there, starts here
      bb-handoff status <host>  where bb is running, and which version
      bb-handoff setup          on a box whose user is not ubuntu, run bb from /home/ubuntu
      Code does not move. Commit and push your branches before you hand off.
      EOF
      }

      cmd=''${1:-}
      host=''${2:-}

      # What moves, relative to the home directory on each box. Everything else stays put.
      bb_rules=(
        --exclude=/logs/ --exclude=/runtime/ --exclude=/worktrees/ --exclude=/bin/
        --exclude='/daemon.lock*' --exclude=/.config.json.lock --exclude=/config.json
        --exclude=/bb-app-runtime.json --exclude=/bb-app-update-shim.json
        --exclude=/desktop-browser-broker.json
      )
      claude_rules=(
        --include='/projects/***' --include='/file-history/***' --include='/plans/***'
        --include='/todos/***' --include=/history.jsonl --exclude='*'
      )
      codex_rules=(
        --include='/sessions/***' --include='/archived_sessions/***'
        --include=/session_index.jsonl --include=/history.jsonl
        --include='/state_*.sqlite*' --include='/thread_history_*.sqlite*' --exclude='*'
      )

      # The bb version a box's service runs, read from the package next to its entry point.
      # Single quotes on purpose: it expands on whichever box runs it.
      # shellcheck disable=SC2016
      version_cmd='e=$(systemctl --user show -p ExecStart --value bb-app | grep -o "/[^ ]*/dist/bb-app\.js" | head -1); grep -o "\"version\": *\"[^\"]*\"" "''${e%/dist/bb-app.js}/package.json" | grep -o "[0-9][^\"]*"'

      here() { bash -c "$1"; }
      there() { ssh -o BatchMode=yes "$host" "$1"; }
      running_here() { systemctl --user is-active --quiet bb-app; }
      running_there() { there 'systemctl --user is-active --quiet bb-app'; }

      need_host() {
        [[ -n $host ]] || { usage; exit 2; }
        local a b
        a=$(here "$version_cmd") || { echo "bb-app.service is not installed here." >&2; exit 1; }
        b=$(there "$version_cmd") || { echo "bb-app.service is not installed on $host." >&2; exit 1; }
        if [[ $a != "$b" ]]; then
          echo "bb versions differ (here $a, $host $b). Run the same version on both first." >&2
          exit 1
        fi
      }

      # copy <from> <to>: each is "" for this box or "host:" for the other.
      copy() {
        there 'mkdir -p ~/.bb ~/.claude ~/.codex'
        rsync -a --delete "''${bb_rules[@]}" "''${1:-$HOME/}.bb/" "''${2:-$HOME/}.bb/"
        rsync -a --delete "''${claude_rules[@]}" "''${1:-$HOME/}.claude/" "''${2:-$HOME/}.claude/"
        rsync -a --delete "''${codex_rules[@]}" "''${1:-$HOME/}.codex/" "''${2:-$HOME/}.codex/"
      }

      stopped_note() {
        echo "Interrupted. bb is stopped on both boxes; rerun the same command, or start it with" >&2
        echo "'systemctl --user enable --now bb-app' on the box that should own your threads." >&2
      }

      case $cmd in
        push)
          need_host
          running_there && { echo "bb is running on $host. Pull from it first, or stop it there." >&2; exit 1; }
          echo "Stopping bb here; any turn still running is interrupted."
          systemctl --user disable --now bb-app
          trap stopped_note ERR
          copy "" "$host:"
          there 'systemctl --user enable --now bb-app'
          trap - ERR
          echo "Your threads are on $host now, and bb is running there."
          ;;
        pull)
          need_host
          running_here && { echo "bb is running here. Push from this box, or stop it first." >&2; exit 1; }
          echo "Stopping bb on $host; any turn still running is interrupted."
          there 'systemctl --user disable --now bb-app'
          trap stopped_note ERR
          copy "$host:" ""
          systemctl --user enable --now bb-app
          trap - ERR
          echo "Your threads are here now, and bb is running."
          ;;
        status)
          need_host
          echo "here:  $(running_here && echo running || echo stopped), bb $(here "$version_cmd")"
          echo "$host: $(running_there && echo running || echo stopped), bb $(there "$version_cmd")"
          ;;
        setup)
          [[ $HOME == /home/ubuntu ]] && { echo "This box already lives in /home/ubuntu."; exit 0; }
          [[ -d /home/ubuntu/.bb && /home/ubuntu/.bb -ef "$HOME/.bb" ]] || {
            echo "/home/ubuntu is not a bind mount of $HOME. See the dotfiles README." >&2
            exit 1
          }
          d="$HOME/.config/systemd/user/bb-app.service.d"
          mkdir -p "$d"
          printf '[Service]\nEnvironment=HOME=/home/ubuntu\nWorkingDirectory=/home/ubuntu\n' > "$d/home.conf"
          systemctl --user daemon-reload
          echo "bb now runs from /home/ubuntu. Restart it to apply: systemctl --user restart bb-app"
          ;;
        *) usage; exit 2 ;;
      esac
    '';
  };
in
{
  home.packages = lib.optional pkgs.stdenv.isLinux bb-handoff;
}
