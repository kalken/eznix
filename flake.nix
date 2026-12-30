{
  description = "eznix — Nix configuration editor for NixOS, nix-darwin and home-manager";

  inputs = {
    # The current stable release, as in the templates. Only what `nix run github:kalken/eznix`
    # and the checks here are built with: a flake that uses eznix makes this follow its own.
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
  };

  outputs =
    { self, nixpkgs }:
    let
      # No x86_64-darwin: nixpkgs dropped it in 26.11, and listing it fails `nix flake check`.
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "aarch64-darwin"
      ];
      # f gets that system's nixpkgs with the overlay below applied.
      forAllSystems =
        f:
        nixpkgs.lib.genAttrs systems (
          system:
          f (
            import nixpkgs {
              inherit system;
              overlays = [ self.overlays.default ];
            }
          )
        );
    in
    {
      packages = forAllSystems (pkgs: {
        default = pkgs.eznix;
        inherit (pkgs) eznix eznix-terminal eznix-autocomplete;
      });

      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [
            (pkgs.callPackage ./nix/packages.nix { }).python
            pkgs.nix
            pkgs.nodejs
          ];
        };
      });

      checks = forAllSystems (pkgs: import ./nix/checks.nix { inherit pkgs self; });

      # pkgs.eznix, and its parts as pkgs.eznix.autocomplete / pkgs.eznix.terminal (also
      # pkgs.eznix-autocomplete, pkgs.eznix-terminal), for a configuration that wants one of
      # them without the modules.
      overlays.default =
        final: _prev:
        let
          p = final.callPackage ./nix/packages.nix { version = self.shortRev or "dev"; };
        in
        {
          inherit (p) eznix eznix-terminal eznix-autocomplete;
        };

      # The folder of *.json files eznix edits, as a module for `imports`:
      #   eznix.lib.jsonDir ./eznix
      #   eznix.lib.jsonDir { dir = ./eznix; exclude = [ "notes.json" "vendor" ]; }
      lib.jsonDir = arg: import ./nix/json2nix.nix (if builtins.isAttrs arg then arg else { dir = arg; });

      # A flake to start from, for a machine that has none: `nix flake init -t github:kalken/eznix#darwin`.
      # Each is a flake.nix and one JSON file in ./eznix with eznix switched on. The
      # configuration is called "default" in all of them, so no host name has to be filled in.
      templates = {
        darwin = {
          path = ./templates/darwin;
          description = "A nix-darwin flake edited in eznix, for ~/.config/nix-darwin";
          welcomeText = ''
            1. In eznix/system.json, replace YOUR-USER-NAME with your macOS user name.
            2. sudo nix run nix-darwin/nix-darwin-26.11#darwin-rebuild -- switch --flake "$HOME/.config/nix-darwin#default"
            3. Open http://localhost:9090 and log in with your macOS name and password.
          '';
        };
        nixos = {
          path = ./templates/nixos;
          description = "eznix added to an installed NixOS, for /etc/nixos (keeps configuration.nix)";
          welcomeText = ''
            1. In eznix/system.json, replace YOUR-USER-NAME with your user name.
            2. sudo nixos-rebuild switch --flake "/etc/nixos#default"
            3. Open http://localhost:9090 and log in with your name and password.
          '';
        };
        home = {
          path = ./templates/home;
          description = "A standalone home-manager flake edited in eznix, for ~/.config/home-manager";
          welcomeText = ''
            1. In eznix/home.json, replace YOUR-USER-NAME (three times) with your user name.
            2. Put a password for the editor in ~/.config/eznix-password (chmod 600).
            3. nix run home-manager/release-26.11 -- switch --flake "$HOME/.config/home-manager#default"
            4. Open http://localhost:9090 and log in with your name and that password.
          '';
        };
      };

      nixosModules.default = import ./nix/nixos.nix self;
      darwinModules.default = import ./nix/darwin.nix self;
      # Standalone home-manager, for a Linux distribution that isn't NixOS.
      homeModules.default = import ./nix/home.nix self;
      homeManagerModules.default = import ./nix/home.nix self;
    };
}
