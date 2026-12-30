{
  writeShellApplication,
  nix,
  python3,
}:
# The generator of the editor's suggestions, usable by itself on any flake:
#   eznix-autocomplete --flake DIR --output DIR
# (The modules put a command of the same name on PATH that already knows both.)
writeShellApplication {
  name = "eznix-autocomplete";
  runtimeInputs = [
    nix
    python3
  ];
  meta.mainProgram = "eznix-autocomplete";
  # The shipped plugins are given as the folder the generator looks in: what only some systems
  # have (kernels, Homebrew, home-manager) is a plugin of its own.
  text = ''exec python3 "${../bin/eznix-autocomplete.py}" --plugins-dir "${../plugins}" "$@"'';
}
