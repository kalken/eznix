# The three programs, as a scope: each one is a file here, called with `self.callPackage`, so it
# gets whatever it names (`version`, `python`, `eznix-terminal`, ...) from this set or from nixpkgs.
# `version` ends up in the page's status bar.
{
  lib,
  newScope,
  version ? "dev",
}:
lib.makeScope newScope (self: {
  inherit version;
  python = self.callPackage ./python.nix { };
  eznix = self.callPackage ./eznix.nix { };
  eznix-terminal = self.callPackage ./eznix-terminal.nix { };
  eznix-autocomplete = self.callPackage ./eznix-autocomplete.nix { };
})
