{
  description = "Pinned QMK build environment for qmk_userspace";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    qmkFirmware = {
      url = "git+https://github.com/qmk/qmk_firmware.git?rev=261e936c14c7b732a2fd6c9bd2a5ac4f405a987f&submodules=1";
      flake = false;
    };
  };

  outputs = { self, nixpkgs, qmkFirmware }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs {
        inherit system;
        config.allowUnsupportedSystem = true;
      };
      buildPython = pkgs.python3.withPackages (pythonPackages: [ pythonPackages.hjson ]);
      buildFirmware = { keyboard ? null, keymap ? null, userspaceSource ? self }:
        if (keyboard == null) != (keymap == null) then
          throw "keyboard and keymap must be specified together"
        else
        pkgs.stdenvNoCC.mkDerivation {
          pname = if keyboard == null then "qmk-firmware-all" else "qmk-firmware-${builtins.replaceStrings [ "/" ] [ "-" ] keyboard}-${keymap}";
          version = "261e936";
          src = userspaceSource;
          dontUnpack = true;
          nativeBuildInputs = with pkgs; [ buildPython qmk gnumake pkgsCross.avr.buildPackages.gcc pkgsCross.avr.buildPackages.binutils pkgsCross.avr.libc pkgsCross.arm-embedded.buildPackages.gcc ];
          QMK_FIRMWARE_SOURCE = qmkFirmware;
          QMK_USERSPACE_SOURCE = userspaceSource;
          BUILD_KEYBOARD = if keyboard == null then "" else keyboard;
          BUILD_KEYMAP = if keymap == null then "" else keymap;
          buildPhase = ''
            runHook preBuild
            unset NIX_CFLAGS_COMPILE NIX_CXXFLAGS_COMPILE NIX_LDFLAGS
            export SKIP_VERSION=yes
            export SOURCE_DATE_EPOCH=1
            export TZ=UTC
            export LC_ALL=C.UTF-8
            export HOME="$TMPDIR/home"
            export XDG_CACHE_HOME="$TMPDIR/cache"
            mkdir -p "$HOME" "$XDG_CACHE_HOME" "$TMPDIR/work"
            python "$QMK_USERSPACE_SOURCE/build_firmware.py" \
              --qmk-source "$QMK_FIRMWARE_SOURCE" \
              --userspace-source "$QMK_USERSPACE_SOURCE" \
              --work "$TMPDIR/work" \
              --output "$out" \
              ''${BUILD_KEYBOARD:+--keyboard "$BUILD_KEYBOARD"} \
              ''${BUILD_KEYMAP:+--keymap "$BUILD_KEYMAP"}
            runHook postBuild
          '';
          installPhase = "true";
          dontFixup = true;
        };
    in {
      packages.${system}.default = buildFirmware { };
      lib.buildFirmware = buildFirmware;
      devShells.${system}.default = pkgs.mkShell {
        packages = with pkgs; [
          just
          qmk
          buildPython
          git
          gnumake
          pkgsCross.avr.buildPackages.gcc
          pkgsCross.avr.buildPackages.binutils
          pkgsCross.avr.libc
          avrdude
          dfu-programmer
          dfu-util
          pkgsCross.arm-embedded.buildPackages.gcc
        ];

        shellHook = ''
          unset NIX_CFLAGS_COMPILE NIX_CXXFLAGS_COMPILE NIX_LDFLAGS
          export SKIP_VERSION=yes
          export SOURCE_DATE_EPOCH=1
          export TZ=UTC
          export QMK_WORK="$PWD/.cache/qmk/work/dev"
          mkdir -p "$QMK_WORK/qmk" "$QMK_WORK/cache" "$QMK_WORK/home"
          export XDG_CACHE_HOME="$QMK_WORK/cache"
          export QMK_FIRMWARE="$QMK_WORK/qmk"
          export QMK_USERSPACE="$PWD"
          for entry in "${qmkFirmware}"/* "${qmkFirmware}"/.[!.]*; do
            [ -e "$entry" ] || continue
            ln -sfn "$entry" "$QMK_FIRMWARE/$(basename "$entry")"
          done
          export BUILD_DIR="$(mktemp -d "''${TMPDIR:-/tmp}/qmk-build.XXXXXX")"
          export QMK_HOME="$QMK_WORK/home"
          echo "QMK firmware: $QMK_FIRMWARE (source pinned by flake.lock)"
          echo "QMK userspace: $QMK_USERSPACE"
        '';
      };
    };
}
