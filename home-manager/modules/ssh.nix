{ config, pkgs, lib, ... }:

{
  # Brev must write to the included local file, not the Nix-managed config.
  home.sessionVariables.BREV_SSH_CONFIG_FILE = "${config.home.homeDirectory}/.ssh/config.local";

  # Private keys live in 1Password and are loaded into the system ssh-agent with `op`.
  # Only public keys are kept on disk; config files reference these and the agent
  # supplies the private halves.
  home.file = {
    ".ssh/id_ed2551.pub".source = ../../ssh/id_ed2551.pub;
    ".ssh/id_ed25519.pub".source = ../../ssh/id_ed25519.pub;
  };

  home.packages = [ pkgs._1password-cli ];

  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
    # config.me and config.compute are host lists stored as 1Password notes (see README).
    # config.local is Brev's; ssh ignores include files that do not exist.
    includes = [
      "~/.ssh/config.me"
      "~/.ssh/config.compute"
      "~/.ssh/config.local"
      "~/.brev/ssh_config"
    ];
    matchBlocks = {
      "*" = {
        forwardAgent = false;
        compression = false;
        serverAliveInterval = 60;
        serverAliveCountMax = 3;
        hashKnownHosts = false;
        userKnownHostsFile = "~/.ssh/known_hosts";
        controlMaster = "auto";
        controlPath = "~/.ssh/sockets/%r@%h-%p";
        controlPersist = "600";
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

  # macOS already runs a launchd ssh-agent; Linux needs its own.
  services.ssh-agent.enable = pkgs.stdenv.isLinux;
}
