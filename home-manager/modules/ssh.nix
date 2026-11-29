{ config, pkgs, lib, ... }:

let
  isDarwin = pkgs.stdenv.isDarwin;
  isLinux = pkgs.stdenv.isLinux;

  # Mac: personal keys live only in 1Password and are served by its SSH agent.
  # The path contains a space, so ssh needs it quoted.
  onePasswordAgent = ''"~/Library/Group Containers/2BUA8C4S2C.com.1password/t/agent.sock"'';
in
{
  # Brev must write to the included local file, not the Nix-managed config.
  home.sessionVariables.BREV_SSH_CONFIG_FILE = "${config.home.homeDirectory}/.ssh/config.local";

  # Public keys only. Config files reference these; the agent supplies the private halves.
  home.file = {
    ".ssh/id_ed2551.pub".source = ../../ssh/id_ed2551.pub;
    ".ssh/id_ed25519.pub".source = ../../ssh/id_ed25519.pub;
  };

  # Linux boxes: the 1Password CLI, to load a key into the local ssh-agent after `op signin`.
  home.packages = lib.optionals isLinux [ pkgs._1password-cli ];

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
        addKeysToAgent = lib.mkIf isLinux "yes";
        compression = false;
        serverAliveInterval = 60;
        serverAliveCountMax = 3;
        hashKnownHosts = false;
        userKnownHostsFile = "~/.ssh/known_hosts";
        extraOptions = lib.optionalAttrs isDarwin {
          "IdentityAgent" = onePasswordAgent;
        };
        controlMaster = "auto";
        controlPath = "~/.ssh/sockets/%r@%h-%p";
        controlPersist = "600";
      };
      "github.com" = {
        hostname = "github.com";
        user = "git";
        identityFile = "~/.ssh/id_ed2551.pub";
        identitiesOnly = true;
        addKeysToAgent = lib.mkIf isLinux "yes";
      };
    };
  };

  # Ensure SSH control socket directory exists
  home.activation.sshSocketDir = ''
    mkdir -p ~/.ssh/sockets
  '';

  # Linux runs a local ssh-agent. The key is loaded into it from 1Password after each
  # boot (see README), so no private key is kept on disk.
  services.ssh-agent.enable = isLinux;
}
