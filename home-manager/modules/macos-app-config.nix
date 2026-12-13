{ config, lib, pkgs, ... }:

let
  rectangle = builtins.fromJSON (builtins.readFile ../../rectangle/rectangle.json);
  unwrap = value:
    if value ? float then value.float + 0.0
    else if value == { } then { }
    else builtins.head (builtins.attrValues value);
  preferences = lib.mapAttrs (_: unwrap) rectangle.defaults // rectangle.shortcuts;
  writePreference = key: value:
    "run /usr/bin/defaults write ${lib.escapeShellArg rectangle.bundleId} ${lib.escapeShellArg key} ${lib.escapeShellArg (lib.generators.toPlist { escape = true; } value)}";
in {
  config = lib.mkIf pkgs.stdenv.isDarwin {
    xdg.configFile."zellij/config.kdl".source = ../../zellij/config.kdl;
    # Rex ships its CLI inside the app bundle; link it the way the rex-app cask does.
    home.file.".local/bin/rex".source = config.lib.file.mkOutOfStoreSymlink
      "/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex";

    # Write individual keys so unrelated app preferences survive an apply.
    home.activation.rectangleDefaults = lib.hm.dag.entryAfter [ "writeBoundary" ]
      (lib.concatStringsSep "\n" (lib.mapAttrsToList writePreference preferences));
  };
}
