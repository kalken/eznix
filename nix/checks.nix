# The flake's checks, as an attrset per system.
{ pkgs, self }:
{
  # lib.jsonDir over test/json: files merge, subfolders count, and what is excluded,
  # hidden or disabled stays out (each of those holds an option that doesn't exist).
  # Decided while evaluating, so `nix flake check --no-build` runs it. No raw expression
  # ("_expr") in there: those go through builtins.toFile, which the read-only evaluation
  # of `nix flake check` cannot do.
  json-dir =
    let
      inherit (pkgs) lib;
      got =
        (lib.evalModules {
          modules = [
            (self.lib.jsonDir {
              dir = ../test/json;
              exclude = [
                "skip.json"
                "vendor/"
              ];
            })
            {
              options.t.list = lib.mkOption { type = lib.types.listOf lib.types.int; };
              options.t.vals = lib.mkOption { type = lib.types.attrsOf lib.types.str; };
              config._module.args.pkgs = pkgs;
            }
          ];
        }).config.t;
      want = {
        list = [
          1
          2
        ];
        vals = {
          a = "from a";
          b = "from b";
        };
      };
    in
    if got // { list = lib.sort builtins.lessThan got.list; } == want then
      pkgs.emptyFile
    else
      throw "lib.jsonDir: got ${builtins.toJSON got}, wanted ${builtins.toJSON want}";

  # What `exclude` leaves out (nix/exclude.nix), against the cases of test/exclude.json:
  # the table test/test_server.py runs through the editor's own reading of the same
  # entries, which has to come to the same answers. A path is out when it or a folder
  # above it is matched, which is how json2nix.nix's walk comes to ask.
  exclude =
    let
      inherit (pkgs) lib;
      cases = builtins.fromJSON (builtins.readFile ../test/exclude.json);
      out =
        case:
        let
          names = builtins.filter (n: n != "") (lib.splitString "/" case.path);
          above = map (n: lib.concatStringsSep "/" (lib.take n names)) (lib.range 1 (builtins.length names));
        in
        lib.any (import ./exclude.nix { inherit lib; } case.exclude) above;
      wrong = builtins.filter (case: out case != case.out) cases;
    in
    if wrong == [ ] then pkgs.emptyFile else throw "exclude: wrong for ${builtins.toJSON wrong}";
}
