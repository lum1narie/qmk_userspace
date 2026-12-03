#!/usr/bin/env python3
"""Build one checked-out userspace target from an active nix develop shell."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from build_firmware import discover_targets, firmware_files, keyboard_metadata, link_tree, valid_name


def main():
    if len(sys.argv) != 3:
        raise RuntimeError("usage: just build-dev <keyboard> <keymap>")
    keyboard, keymap = sys.argv[1:]
    if not valid_name(keyboard, True) or not valid_name(keymap):
        raise RuntimeError("keyboard/keymap must be relative names without '..'")
    checkout = Path.cwd().resolve()
    qmk_root = Path(os.environ.get("QMK_FIRMWARE", "")).resolve()
    if not qmk_root.is_dir():
        raise RuntimeError("QMK_FIRMWARE is not set; enter nix develop first")
    targets = discover_targets(checkout, qmk_root)
    _, _, canonical = keyboard_metadata(qmk_root)
    keyboard = canonical(keyboard)
    target = (keyboard, keymap)
    record = targets.get(target)
    if record is None:
        raise RuntimeError(f"unknown firmware target {keyboard}:{keymap}")

    work_root = checkout / ".cache/qmk/work/dev"
    userspace_root = work_root / "userspace"
    build_root = work_root / "build"
    qmk_home = work_root / "home"
    work_root.mkdir(parents=True, exist_ok=True)
    link_tree(checkout, userspace_root, skip=(".git", ".cache"))
    build_root.mkdir(parents=True, exist_ok=True)
    qmk_home.mkdir(parents=True, exist_ok=True)
    for artifact in firmware_files(userspace_root):
        artifact.unlink()
    env = os.environ.copy()
    env.update({"QMK_USERSPACE": str(userspace_root), "BUILD_DIR": str(build_root),
                "QMK_HOME": str(qmk_home), "SKIP_VERSION": "yes"})
    source = userspace_root / record["source"].relative_to(checkout)
    command = ["qmk", "compile", "-kb", keyboard, "-km", keymap]
    command.extend(("-e", f"BUILD_DIR={build_root}"))
    for index in range(1, 6):
        command.extend(("-e", f"MAIN_KEYMAP_PATH_{index}={source}"))
    subprocess.run(command, cwd=qmk_root, env=env, check=True)
    artifacts = firmware_files(userspace_root)
    if not artifacts:
        raise RuntimeError(f"build succeeded but produced no firmware for {keyboard}:{keymap}")
    destination = checkout / ".cache/qmk/firmware/dev" / keyboard / keymap
    destination.mkdir(parents=True, exist_ok=True)
    for artifact in artifacts:
        shutil.copy2(artifact, destination / artifact.name)
    print(f"firmware written to {destination}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"firmware build failed: {exc}", file=sys.stderr)
        sys.exit(1)
