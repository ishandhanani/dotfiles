{ config, pkgs, lib, ... }:

{
  programs.git = {
    enable = true;
    
    # User information
    userName = "Ishan Dhanani";  # Update with your name
    userEmail = "82981111+ishandhanani@users.noreply.github.com";  # GitHub private address; no real email in commits
    
    # Core settings
    extraConfig = {
      core = {
        editor = "vim";
        fsmonitor = true;
        untrackedCache = true;
      };
      
      init = {
        defaultBranch = "main";
      };
      
      pull = {
        rebase = false;
      };
      
      push = {
        default = "simple";
      };

      commit.gpgsign = true;
      gpg.format = "ssh";
      # ssh-keygen signs with this key from the ssh-agent.
      user.signingkey = "~/.ssh/id_ed2551.pub";

      url = {
        "git@github.com:" = {
          insteadOf = "https://github.com/";
        };
      };
    };
    
    # Basic ignore patterns
    ignores = [
      ".DS_Store"
      "*.swp"
      "*~"
      ".env"
      "node_modules/"
      "__pycache__/"
      "*.pyc"
    ];
  };

  programs.git.delta = {
    enable = true;  # Better git diffs
    options = {
      navigate = true;
      line-numbers = true;
      side-by-side = true;
    };
  };

  programs.gh-dash = {
    enable = true;  # GitHub CLI
  };
}