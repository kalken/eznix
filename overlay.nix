# The overlay, usable without flakes: `overlays = [ (import /path/to/eznix/overlay.nix) ];`.
# Adds pkgs.eznix, and its parts as pkgs.eznix.autocomplete / pkgs.eznix.terminal (also
# pkgs.eznix-autocomplete, pkgs.eznix-terminal). The page's status bar shows "dev" for these;
# the modules build with the commit as the version.
final: _prev: {
  eznix-scope = final.callPackage ./nix/packages.nix { };
  inherit (final.eznix-scope) eznix eznix-terminal eznix-autocomplete;
}
