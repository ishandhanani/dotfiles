{ config, pkgs, lib, ... }:

let
  # On macOS the 1Password app is the agent: keys never leave it, and use is approved with Touch ID.
  onePasswordAgent = "${config.home.homeDirectory}/Library/Group Containers/2BUA8C4S2C.com.1password/t/agent.sock";
in
{
  home.sessionVariables = lib.mkMerge [
    # Brev must write to the included local file, not the Nix-managed config.
    { BREV_SSH_CONFIG_FILE = "${config.home.homeDirectory}/.ssh/config.brev"; }
    # macOS: ssh-add, git signing and anything else that reads SSH_AUTH_SOCK talk to 1Password too.
    # Linux runs its own agent (below), so there the variable must stay undefined, not empty.
    (lib.mkIf pkgs.stdenv.isDarwin { SSH_AUTH_SOCK = onePasswordAgent; })
  ];

  # Private keys live only in 1Password (ssh vault). Only public keys are kept on disk;
  # config files reference these and the agent supplies the private halves: the 1Password
  # app on macOS, ssh-agent filled by ssh-agent-load (below) on Linux.
  home.file = {
    ".ssh/id_ed2551.pub".source = ../../ssh/id_ed2551.pub;
    ".ssh/id_ed25519.pub".source = ../../ssh/id_ed25519.pub;
  };

  home.packages = [ pkgs._1password-cli ];

  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
    # config.me and config.compute are host lists stored as 1Password notes (see README).
    # config.brev is Brev's; ssh ignores include files that do not exist.
    includes = [
      "~/.ssh/config.me"
      "~/.ssh/config.compute"
      "~/.ssh/config.brev"
      "~/.brev/ssh_config"
    ];
    matchBlocks = {
      "*" = {
        forwardAgent = false;
        compression = false;
        serverAliveInterval = 60;
        serverAliveCountMax = 3;
        hashKnownHosts = true;
        userKnownHostsFile = "~/.ssh/known_hosts";
        controlMaster = "auto";
        controlPath = "~/.ssh/sockets/%r@%h-%p";
        controlPersist = "600";
        identityAgent = lib.mkIf pkgs.stdenv.isDarwin "\"${onePasswordAgent}\"";
      };
      "github.com" = {
        hostname = "github.com";
        user = "git";
        identityFile = "~/.ssh/id_ed2551.pub";
        identitiesOnly = true;
      };
    };
  };

  # Ensure SSH control socket directory exists
  home.activation.sshSocketDir = ''
    mkdir -p ~/.ssh/sockets
  '';

  # Which keys the 1Password agent offers, in this order.
  xdg.configFile."1Password/ssh/agent.toml" = lib.mkIf pkgs.stdenv.isDarwin {
    text = ''
      [[ssh-keys]]
      item = "id_ed2551"
      vault = "ssh"

      [[ssh-keys]]
      item = "id_ed25519"
      vault = "ssh"
    '';
  };

  # Linux boxes have no 1Password app, so they run their own agent and fill it below.
  services.ssh-agent.enable = pkgs.stdenv.isLinux;

  # A Linux box with ~/.config/op/ssh-agent-token (a 1Password service account that can read only
  # the ssh vault) loads the key into its agent by itself: whenever the agent starts, and every
  # 10 minutes in case a restart emptied it. The key goes from op straight into the agent's memory.
  systemd.user.services.ssh-agent-load = lib.mkIf pkgs.stdenv.isLinux {
    Unit = {
      Description = "Load SSH keys from 1Password into the ssh-agent";
      After = [ "ssh-agent.service" ];
      Requires = [ "ssh-agent.service" ];
      ConditionPathExists = "%h/.config/op/ssh-agent-token";
    };
    Service = {
      Type = "oneshot";
      Environment = "SSH_AUTH_SOCK=%t/ssh-agent";
      ExecStart = toString (pkgs.writeShellScript "ssh-agent-load" ''
        set -euo pipefail
        for _ in $(${pkgs.coreutils}/bin/seq 20); do [ -S "$SSH_AUTH_SOCK" ] && break; ${pkgs.coreutils}/bin/sleep 0.5; done
        export OP_SERVICE_ACCOUNT_TOKEN="$(${pkgs.coreutils}/bin/cat "$HOME/.config/op/ssh-agent-token")"
        # Each key is an item of the same name in the ssh vault, with its public half linked above.
        for name in id_ed2551 id_ed25519; do
          key="$(${pkgs.coreutils}/bin/cut -d' ' -f2 "$HOME/.ssh/$name.pub")"
          ${pkgs.openssh}/bin/ssh-add -L 2>/dev/null | ${pkgs.gnugrep}/bin/grep -qF "$key" && continue
          ${pkgs._1password-cli}/bin/op read "op://ssh/$name/private key?ssh-format=openssh" \
            | ${pkgs.openssh}/bin/ssh-add -q -
        done
      '');
    };
    Install.WantedBy = [ "ssh-agent.service" ];
  };

  systemd.user.timers.ssh-agent-load = lib.mkIf pkgs.stdenv.isLinux {
    Unit.Description = "Reload SSH keys from 1Password if the ssh-agent lost them";
    Timer = {
      OnStartupSec = "1min";
      OnUnitActiveSec = "10min";
    };
    Install.WantedBy = [ "timers.target" ];
  };

  # bb installs its own user service, which would otherwise inherit the desktop's agent (GNOME
  # keyring or gpg-agent) instead of the one above, so its threads could not sign commits.
  xdg.configFile."systemd/user/bb-app.service.d/ssh-agent.conf" = lib.mkIf pkgs.stdenv.isLinux {
    text = ''
      [Service]
      Environment=SSH_AUTH_SOCK=%t/ssh-agent
    '';
  };
}
