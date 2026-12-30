# The overlay, usable without flakes: `overlays = [ (import /path/to/eznix/overlay.nix) ];`.
# Adds pkgs.eznix, and its parts as pkgs.eznix.autocomplete / pkgs.eznix.terminal (also
# pkgs.eznix-autocomplete, pkgs.eznix-terminal). The flake's overlay is this one with the
# commit as the version shown in the page; here it is "dev".
final: _prev: {
  eznix-scope = final.callPackage ./nix/packages.nix { };
  inherit (final.eznix-scope) eznix eznix-terminal eznix-autocomplete;
}
