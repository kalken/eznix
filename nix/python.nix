{ stdenv, python3 }:
let
  # nixpkgs builds python-pam against its own libpam, which on macOS is a bare OpenPAM in the Nix
  # store: the library path it's patched to doesn't exist there (so every login just failed), and
  # even a working one would know nothing of the system's own /etc/pam.d. Point it at the system
  # library instead. pam_misc is Linux-PAM only; python-pam copes with it being absent.
  python-pam =
    ps:
    if !stdenv.hostPlatform.isDarwin then
      ps.python-pam
    else
      ps.python-pam.overridePythonAttrs (_: {
        postPatch = ''
          substituteInPlace src/pam/__internals.py \
            --replace-fail 'find_library("pam")' '"/usr/lib/libpam.dylib"' \
            --replace-fail 'find_library("pam_misc")' 'None'
        '';
        buildInputs = [ ];
        doCheck = false;
      });
in
# python-pam: system-password login. cryptography: --generate-ca.
python3.withPackages (ps: [
  (python-pam ps)
  ps.cryptography
])
