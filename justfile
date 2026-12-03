build:
    cd '{{ justfile_directory() }}' && mkdir -p .cache/qmk/firmware && nix build --impure --file ./firmware.nix --out-link .cache/qmk/firmware/all

build-target keyboard keymap:
    case {{ quote(keyboard) }} in ''|/*|*//*|.|..|./*|*/.|*/./*|../*|*/..|*/../*|*\\*) echo 'invalid keyboard path' >&2; exit 1;; esac
    case {{ quote(keymap) }} in ''|*/*|.|..|../*|*/..|*/../*|*\\*) echo 'invalid keymap path' >&2; exit 1;; esac
    cd '{{ justfile_directory() }}' && mkdir -p {{ quote(".cache/qmk/firmware/targets/" + keyboard) }} && nix build --impure --file ./firmware.nix --argstr keyboard {{ quote(keyboard) }} --argstr keymap {{ quote(keymap) }} --out-link {{ quote(".cache/qmk/firmware/targets/" + keyboard + "/" + keymap) }}

build-dev keyboard keymap:
    cd '{{ justfile_directory() }}' && python3 ./build-dev.py {{ quote(keyboard) }} {{ quote(keymap) }}
