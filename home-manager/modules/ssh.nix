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

  # Mac: public keys only. Config files reference these; 1Password supplies the private halves.
  home.file = lib.mkIf isDarwin {
    ".ssh/id_ed2551.pub".source = ../../ssh/id_ed2551.pub;
    ".ssh/id_ed25519.pub".source = ../../ssh/id_ed25519.pub;
  };

  # Linux boxes: the 1Password CLI, to fetch keys after `op signin` on a new machine.
  home.packages = lib.optionals isLinux [ pkgs._1password-cli ];

  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
    includes = [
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
        identityFile = if isDarwin then "~/.ssh/id_ed2551.pub" else "~/.ssh/id_ed2551";
        identitiesOnly = true;
        addKeysToAgent = lib.mkIf isLinux "yes";
      };
    };
  };

  # Ensure SSH control socket directory exists
  home.activation.sshSocketDir = ''
    mkdir -p ~/.ssh/sockets
  '';

  # Linux keeps a local ssh-agent and loads the key from disk, as before.
  services.ssh-agent.enable = isLinux;

  # Linux: add your key automatically on login if agent is running and key not already loaded
  home.activation.sshAddKeyLinux = lib.mkIf isLinux ''
    if [ -f ~/.ssh/id_ed2551 ]; then
      # Check if agent is running and key is not already loaded
      if ! ssh-add -l >/dev/null 2>&1 | grep -q id_ed2551; then
        eval "$(ssh-agent -s)" >/dev/null 2>&1 || true
        ssh-add ~/.ssh/id_ed2551 >/dev/null 2>&1 || true
      fi
    fi
  '';
}
