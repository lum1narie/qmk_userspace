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
    in {
      devShells.${system}.default = pkgs.mkShell {
        packages = with pkgs; [
          pkgs.qmk
          python3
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
          # Nix adds package include paths to these variables; QMK's AVR build
          # must use only its AVR compiler's sysroot.
          unset NIX_CFLAGS_COMPILE NIX_CXXFLAGS_COMPILE NIX_LDFLAGS
          export QMK_FIRMWARE="$(mktemp -d "''${TMPDIR:-/tmp}/qmk-firmware.XXXXXX")"
          cp -R --no-preserve=mode,ownership "${qmkFirmware}/." "$QMK_FIRMWARE/"
          chmod -R u+w "$QMK_FIRMWARE"
          export QMK_USERSPACE="$PWD"
          echo "QMK firmware: $QMK_FIRMWARE (source pinned by flake.lock)"
          echo "QMK userspace: $QMK_USERSPACE"
        '';
      };
    };
}
