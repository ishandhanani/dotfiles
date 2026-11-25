{ config, pkgs, lib, ... }:

{
  programs.bash = {
    enable = true;
    enableCompletion = true;
    
    # Basic history configuration  
    historySize = 10000;
    historyFileSize = 20000;
    historyControl = [ "ignoredups" ];
    
    # Environment variables
    sessionVariables = {
      EDITOR = "nvim";
      VISUAL = "nvim";
      RUSTC_WRAPPER = "sccache";
    };
    
    # Shell aliases - same as zsh
    shellAliases = {
      # Git shortcuts
      ga = "git add";
      gc = "git commit";
      gps = "git push";
      gs = "git status";
      gpl = "git pull";
      gf = "git fetch";
      gcb = "git checkout -b";
      gp = "git push";
      gll = "git log --oneline";
      gd = "git diff";
      gco = "git checkout";

      # Basic aliases
      v = "nvim";
      d = "docker";
      dc = "docker compose";
      k = "kubectl";
      m = "make";
      c = "cursor .";

      # Tool aliases
      cat = "bat --style=plain --paging=never";

      # Networking
      myip = "curl -s icanhazip.com";

      # venv
      venv = "source .venv/bin/activate";
    };
    
    # Bash-specific configuration
    initExtra = ''
      # PATH is handled by sessionPath in home.nix
      export GPG_TTY="$(tty)"

      # Source external env if exists
      [ -f "$HOME/.local/bin/env" ] && . "$HOME/.local/bin/env"
      
      # Source Cargo environment if it exists
      [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"

      # Add yazi q alias to switch cwd
      function y() {
        local tmp="$(mktemp -t "yazi-cwd.XXXXXX")" cwd
        yazi "$@" --cwd-file="$tmp"
        IFS= read -r -d $'\0' cwd < "$tmp"
        [ -n "$cwd" ] && [ "$cwd" != "$PWD" ] && builtin cd -- "$cwd"
        rm -f -- "$tmp"
      }
      
      # Lazy-load AI functions for faster shell startup
      _ai_functions_loaded=0
      _load_ai_functions() {
        if [ "$_ai_functions_loaded" -eq 0 ]; then
          source ${../functions/ai-functions.sh} > /dev/null 2>&1 || true
          _ai_functions_loaded=1
        fi
      }

      # Create lazy-loading wrappers for AI commands
      gcai() {
        _load_ai_functions
        git_ai_commit "$@"
      }

      gprai() {
        _load_ai_functions
        gprai "$@"
      }

      # source local machine-specific configs 
      [ -f "$HOME/.bashrc.local" ] && . "$HOME/.bashrc.local"
    '';
  };

  programs.starship = {
    enable = true;
    enableBashIntegration = true;

    settings = {
      command_timeout = 500;
      aws.disabled = true;
      gcloud.disabled = true;
      git_status.disabled = true;
      format = "$all$custom$line_break$character";
      # VPN indicators. Each daemon creates its TUN device only while the
      # tunnel is up, so a shell builtin test on sysfs is enough: no external
      # process, no daemon round-trip.
      custom.tailscale = {
        when = "[ -d /sys/class/net/tailscale0 ]";
        format = "[🔗 tailscale]($style) ";
        style = "bold green";
      };
      custom.atmos = {
        when = "[ -d /sys/class/net/atmos ]";
        format = "[🛡️ atmos]($style) ";
        style = "bold cyan";
      };
    };
  };

  programs.atuin = {
    enable = true;
    enableBashIntegration = true;
  };
}
