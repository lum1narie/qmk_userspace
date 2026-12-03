{ keyboard ? null, keymap ? null }:
let
  hasKeyboard = keyboard != null;
  hasKeymap = keymap != null;
  source = builtins.path {
    path = ./.;
    name = "qmk-userspace-source";
    filter = path: type:
      let name = builtins.baseNameOf (toString path);
      in !(builtins.elem name [ ".git" ".cache" "__pycache__" ]);
  };
  flake = builtins.getFlake ("git+file://" + toString ./.);
in if hasKeyboard != hasKeymap then
  throw "both --argstr keyboard and --argstr keymap are required"
else {
  package = flake.lib.buildFirmware { inherit keyboard keymap; userspaceSource = source; };
}
