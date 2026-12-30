# The editor: the server and the page (plugins included).
{
  lib,
  stdenv,
  makeWrapper,
  version,
  python,
  eznix-terminal,
  eznix-autocomplete,
}:
stdenv.mkDerivation {
  pname = "eznix";
  inherit version;
  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [
      ../bin/eznix.py
      ../bin/eznix-autocomplete.py
      ../webroot
      ../plugins
      ../templates
    ];
  };
  nativeBuildInputs = [ makeWrapper ];
  # pkgs.eznix.autocomplete, pkgs.eznix.terminal: the parts, for installing one by itself.
  passthru = {
    autocomplete = eznix-autocomplete;
    terminal = eznix-terminal;
  };
  meta = {
    description = "Web-based Nix configuration editor for NixOS, nix-darwin and home-manager";
    license = lib.licenses.mit;
    mainProgram = "eznix";
  };
  installPhase = ''
    mkdir -p $out/share/eznix
    cp bin/eznix.py $out/share/eznix/
    # Run by hand (nix run), the Autocomplete button calls it from here (_autocomplete_command()).
    cp bin/eznix-autocomplete.py $out/share/eznix/
    cp -r webroot $out/share/eznix/webroot
    cp -r plugins $out/share/eznix/plugins
    # What the system plugin offers as a new system.
    cp -r templates $out/share/eznix/templates
    # Run by hand (nix run), eznix starts its own terminal and looks for it next to itself.
    ln -s ${eznix-terminal}/share/eznix-terminal/eznix-terminal.py $out/share/eznix/eznix-terminal.py
    echo -n "${version}" > $out/share/eznix/webroot/VERSION
    makeWrapper ${python}/bin/python3 $out/bin/eznix --add-flags $out/share/eznix/eznix.py
  '';
}
