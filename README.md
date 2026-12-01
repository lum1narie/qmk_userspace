# QMK Userspace

## Reproducible Linux build with Nix

The flake pins QMK Firmware to `261e936c14c7b732a2fd6c9bd2a5ac4f405a987f`
and fetches all of its Git submodules. Nix stores the source in the Nix store,
then the shell hook copies it to a temporary writable build tree outside this
repository. `flake.lock` pins both QMK and nixpkgs.

From a fresh clone, with Nix flakes enabled, enter the userspace directory and
run:

```sh
nix develop
cd "$QMK_FIRMWARE"
qmk compile -e BUILD_DIR="$TMPDIR/qmk-build" -kb ergodox_ez/base -km lum1narie
qmk compile -e BUILD_DIR="$TMPDIR/qmk-build" -kb ergodox_ez/base -km shingeta_skk
```

The development shell supplies the QMK CLI, Python, AVR and ARM toolchains,
and the common AVR/DFU flashing utilities. It materializes the Nix-pinned QMK
source as a temporary writable build tree, sets `QMK_USERSPACE` to the clone,
and keeps intermediate files in `$TMPDIR`. Run QMK from `$QMK_FIRMWARE` because
its CLI uses the current directory as the firmware root. The resulting `.hex`
files are copied into the userspace root.

The keycode updates follow definitions and documentation at the pinned QMK
revision (`quantum/keycodes.h`, `docs/features/mouse_keys.md`,
`docs/features/rgblight.md`, and `docs/features/rgb_matrix.md`):

| Previous keycode | Replacement | Action |
| --- | --- | --- |
| `KC_BTN1` / `KC_BTN2` | `MS_BTN1` / `MS_BTN2` | Mouse buttons 1 and 2 |
| `KC_MS_U` / `KC_MS_D` | `MS_UP` / `MS_DOWN` | Move pointer up / down |
| `KC_MS_L` / `KC_MS_R` | `MS_LEFT` / `MS_RGHT` | Move pointer left / right |
| `RGB_MOD` | `UG_NEXT` | Next RGB lighting mode |
| `RGB_VAD` / `RGB_VAI` | `UG_VALD` / `UG_VALU` | Decrease / increase brightness |
| `RGB_TOG` | `UG_TOGG` | Toggle RGB lighting |
| `RGB_HUD` / `RGB_HUI` | `UG_HUED` / `UG_HUEU` | Decrease / increase hue |

`shingeta_skk` enables RGB lighting to retain those controls. `LTO_ENABLE` keeps
the enabled feature set within the ErgoDox EZ's 32,256-byte flash limit.

This is a template repository which allows for an external set of QMK keymaps to be defined and compiled. This is useful for users who want to maintain their own keymaps without having to fork the [main QMK repository](https://github.com/qmk/qmk_firmware). You must still fork the main QMK repository if writing firmware for a *new* keyboard.

## Howto configure your build targets

1. Run the normal `qmk setup` procedure if you haven't already done so -- see [QMK Docs](https://docs.qmk.fm/#/newbs) for details.
1. Fork this repository
1. Clone your fork to your local machine
1. Enable userspace in QMK config using `qmk config user.overlay_dir="$(realpath qmk_userspace)"`
1. Add a new keymap for your board using `qmk new-keymap`
    * This will create a new keymap in the `keyboards` directory, in the same location that would normally be used in the main QMK repository. For example, if you wanted to add a keymap for the Planck, it will be created in `keyboards/planck/keymaps/<your keymap name>`
    * You can also create a new keymap using `qmk new-keymap -kb <your_keyboard> -km <your_keymap>`
    * Alternatively, add your keymap manually by placing it in the location specified above.
    * `layouts/<layout name>/<your keymap name>/keymap.*` is also supported if you prefer the layout system
1. Add your keymap(s) to the build by running `qmk userspace-add -kb <your_keyboard> -km <your_keymap>`
    * This will automatically update your `qmk.json` file
    * Corresponding `qmk userspace-remove -kb <your_keyboard> -km <your_keymap>` will delete it
    * Listing the build targets can be done with `qmk userspace-list`
1. Commit your changes

## Howto build with GitHub

1. In the GitHub Actions tab, enable workflows
1. Push your changes above to your forked GitHub repository
1. Look at the GitHub Actions for a new actions run
1. Wait for the actions run to complete
1. Inspect the Releases tab on your repository for the latest firmware build

## Howto build locally

1. Run the normal `qmk setup` procedure if you haven't already done so -- see [QMK Docs](https://docs.qmk.fm/#/newbs) for details.
1. Fork this repository
1. Clone your fork to your local machine
1. `cd` into this repository's clone directory
1. Set global userspace path: `qmk config user.overlay_dir="$(realpath .)"` -- you MUST be located in the cloned userspace location for this to work correctly
    * This will be automatically detected if you've `cd`ed into your userspace repository, but the above makes your userspace available regardless of your shell location.
1. Compile normally: `qmk compile -kb your_keyboard -km your_keymap` or `make your_keyboard:your_keymap`

Alternatively, if you configured your build targets above, you can use `qmk userspace-compile` to build all of your userspace targets at once.

## Extra info

If you wish to point GitHub actions to a different repository, a different branch, or even a different keymap name, you can modify `.github/workflows/build_binaries.yml` to suit your needs.

To override the `build` job, you can change the following parameters to use a different QMK repository or branch:
```
    with:
      qmk_repo: qmk/qmk_firmware
      qmk_ref: master
```

If you wish to manually manage `qmk_firmware` using git within the userspace repository, you can add `qmk_firmware` as a submodule in the userspace directory instead. GitHub Actions will automatically use the submodule at the pinned revision if it exists, otherwise it will use the default latest revision of `qmk_firmware` from the main repository.

This can also be used to control which fork is used, though only upstream `qmk_firmware` will have support for external userspace until other manufacturers update their forks.

1. (First time only) `git submodule add https://github.com/qmk/qmk_firmware.git`
1. (To update) `git submodule update --init --recursive`
1. Commit your changes to your userspace repository
