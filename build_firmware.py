#!/usr/bin/env python3
"""Discover and build QMK firmware targets from this userspace."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import subprocess
import sys


FIRMWARE_SUFFIXES = {".hex", ".bin", ".uf2"}


def valid_name(value, allow_slashes=False):
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)
    return (not path.is_absolute() and not windows_path.is_absolute() and not windows_path.drive and
            (allow_slashes or len(parts) == 1))


def link_tree(source, destination, skip=()):
    destination.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.name in skip or item.suffix.lower() in FIRMWARE_SUFFIXES:
            continue
        target = destination / item.name
        resolved_item = item.resolve()
        if target.is_symlink() and target.resolve() == resolved_item:
            continue
        if target.exists() or target.is_symlink():
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            else:
                target.unlink()
        target.symlink_to(resolved_item, target_is_directory=item.is_dir())


def read_json(path):
    try:
        import hjson
        return hjson.loads(path.read_text())
    except Exception as exc:
        raise RuntimeError(f"cannot read {path}: {exc}") from exc


def keyboard_metadata(qmk):
    root = qmk / "keyboards"
    keyboards = set()
    community_layouts = {}
    for config in root.rglob("keyboard.json"):
        name = config.parent.relative_to(root).as_posix()
        keyboards.add(name)
        metadata = read_json(config)
        for layout in metadata.get("community_layouts", []):
            community_layouts.setdefault(layout, set()).add(name)
    for rules in root.rglob("rules.mk"):
        keyboards.add(rules.parent.relative_to(root).as_posix())

    aliases = {}
    alias_file = qmk / "data/mappings/keyboard_aliases.hjson"
    if alias_file.exists():
        try:
            import hjson
            raw = hjson.loads(alias_file.read_text())
            aliases = raw.get("keyboard_aliases", raw)
        except Exception as exc:
            raise RuntimeError(f"cannot parse {alias_file}: {exc}") from exc

    def canonical(name):
        visited = set()
        while name in aliases and name not in visited:
            visited.add(name)
            value = aliases[name]
            name = value.get("target", value.get("keyboard", value.get("alias", ""))) if isinstance(value, dict) else value
            if not isinstance(name, str) or not name:
                raise RuntimeError(f"invalid keyboard alias for {next(iter(visited))}")
        return name

    return keyboards, community_layouts, canonical


def discover_targets(userspace, qmk):
    keyboards, community_layouts, canonical = keyboard_metadata(qmk)
    targets = {}

    def add(keyboard, keymap, source, kind, origin):
        keyboard = canonical(keyboard)
        if not valid_name(keyboard, allow_slashes=True) or not valid_name(keymap):
            raise RuntimeError(f"invalid target from {origin}: {keyboard}:{keymap}")
        if keyboard not in keyboards:
            raise RuntimeError(f"cannot resolve keyboard {keyboard!r} for {origin}")
        key = (keyboard, keymap)
        current = targets.get(key)
        record = {"source": source.resolve(), "kind": kind, "origin": origin}
        if current and (current["source"], current["kind"]) != (record["source"], record["kind"]):
            raise RuntimeError(f"ambiguous target {keyboard}:{keymap} from {current['origin']} and {origin}")
        targets.setdefault(key, record)

    qmk_config = read_json(userspace / "qmk.json")
    registrations = qmk_config.get("build_targets", [])
    if not isinstance(registrations, list):
        raise RuntimeError("qmk.json build_targets must be a list")
    registration_pairs = []
    for entry in registrations:
        if isinstance(entry, (list, tuple)) and len(entry) == 2:
            keyboard, keymap = entry
            if not valid_name(keyboard, allow_slashes=True) or not valid_name(keymap):
                raise RuntimeError(f"invalid qmk.json build target: {entry!r}")
            registration_pairs.append((canonical(keyboard), keymap))
            continue
        if not isinstance(entry, str) or not valid_name(entry, allow_slashes=True):
            raise RuntimeError(f"invalid qmk.json build target: {entry!r}")

        json_path = (userspace / Path(*PurePosixPath(entry).parts)).resolve()
        try:
            json_path.relative_to(userspace.resolve())
        except ValueError as exc:
            raise RuntimeError(f"qmk.json target escapes userspace: {entry!r}") from exc
        if json_path.suffix != ".json" or not json_path.is_file():
            raise RuntimeError(f"qmk.json JSON target does not exist: {entry!r}")
        data = read_json(json_path)
        if not isinstance(data, dict) or "layers" not in data or not data.get("keyboard"):
            raise RuntimeError(f"qmk.json JSON target is not a Configurator keymap: {entry!r}")

        # A keymap.json inside a keymap directory is a directory target; its
        # directory name, rules.mk, and config.h define the build as a whole.
        if json_path.name == "keymap.json" and json_path.parent.parent.name == "keymaps":
            registration_pairs.append((canonical(data["keyboard"]), json_path.parent.name))
        else:
            add(data["keyboard"], data.get("keymap") or "default_json", json_path, "json", entry)

    keyboard_root = userspace / "keyboards"
    for keymap_file in sorted(userspace.glob("keyboards/**/keymaps/*/keymap.c")) + sorted(userspace.glob("keyboards/**/keymaps/*/keymap.json")):
        directory = keymap_file.parent
        relative = directory.relative_to(keyboard_root).as_posix()
        path_keyboard, marker, keymap = relative.partition("/keymaps/")
        if not marker:
            continue
        candidates = [path_keyboard[:i] for i, char in enumerate(path_keyboard) if char == "/"]
        candidates.append(path_keyboard)
        data = read_json(keymap_file) if keymap_file.name == "keymap.json" else {}
        selected_keyboard = data.get("keyboard")
        if selected_keyboard:
            resolved_keyboards = [selected_keyboard]
        else:
            resolved_keyboard = next((canonical(candidate) for candidate in reversed(candidates)
                                      if canonical(candidate) in keyboards), None)
            if resolved_keyboard:
                resolved_keyboards = [resolved_keyboard]
            else:
                # A source below a common userspace keyboard directory has no
                # implicit QMK machine identity. Only explicit registrations
                # can bind it to a concrete keyboard revision.
                parent = canonical(path_keyboard)
                resolved_keyboards = sorted({keyboard for keyboard, registered_keymap in registration_pairs
                                             if registered_keymap == keymap and
                                             keyboard.startswith(parent + "/")})
        if not resolved_keyboards:
            raise RuntimeError(f"cannot determine keyboard for {keymap_file}")
        for resolved_keyboard in resolved_keyboards:
            add(resolved_keyboard, keymap, directory, "directory", str(directory))

    layouts_root = userspace / "layouts"
    if layouts_root.exists():
        for layout_dir in sorted(layouts_root.iterdir()):
            if not layout_dir.is_dir():
                continue
            for keymap_dir in sorted(layout_dir.iterdir()):
                if not keymap_dir.is_dir():
                    continue
                sources = [keymap_dir / filename for filename in ("keymap.c", "keymap.json") if (keymap_dir / filename).is_file()]
                if not sources:
                    continue
                resolved_keyboards = sorted(community_layouts.get(layout_dir.name, ()))
                if not resolved_keyboards:
                    raise RuntimeError(f"cannot determine keyboard for {keymap_dir}")
                for keyboard in resolved_keyboards:
                    add(keyboard, keymap_dir.name, keymap_dir, "directory", str(keymap_dir))

    # Every registration must have a source; it does not broaden a common
    # directory source to unregistered keyboard revisions.
    for keyboard, keymap in registration_pairs:
        canonical_keyboard = canonical(keyboard)
        matches = [record for key, record in targets.items() if key == (canonical_keyboard, keymap)]
        if not matches:
            raise RuntimeError(f"{keyboard}:{keymap} is registered in qmk.json but has no userspace source")

    # qmk.json may use an alias; the normalized target table is the single source
    # for both all-target and selected builds.
    return targets


def firmware_files(root):
    return sorted(path for path in root.iterdir() if path.is_file() and path.suffix.lower() in FIRMWARE_SUFFIXES)


def build_one(args, target, record):
    keyboard, keymap = target
    # Give each target a clean writable QMK and userspace root. All source entries
    # remain symlinks into the immutable inputs.
    identity = f"{keyboard}\0{keymap}"
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", f"{keyboard}_{keymap}") + "_" + hashlib.sha256(identity.encode()).hexdigest()[:12]
    target_root = args.work / safe
    qmk_root = target_root / "qmk"
    userspace_root = target_root / "userspace"
    build_root = target_root / "build"
    qmk_home = target_root / "home"
    for path in (target_root, qmk_root, userspace_root, build_root, qmk_home):
        path.mkdir(parents=True, exist_ok=True)
    link_tree(args.qmk_source.resolve(), qmk_root)
    link_tree(args.userspace_source.resolve(), userspace_root, skip=(".git", ".cache"))
    qmk_root.chmod(0o755)
    userspace_root.chmod(0o755)

    env = os.environ.copy()
    env.update({"QMK_FIRMWARE": str(qmk_root), "QMK_USERSPACE": str(userspace_root),
                "QMK_HOME": str(qmk_home), "BUILD_DIR": str(build_root),
                "SKIP_VERSION": "yes", "SOURCE_DATE_EPOCH": "1", "TZ": "UTC"})
    if record["kind"] == "json":
        json_file = userspace_root / record["source"].relative_to(args.userspace_source.resolve())
        command = ["qmk", "compile", "-e", f"BUILD_DIR={build_root}", str(json_file)]
        subprocess.run(command, cwd=qmk_root, env=env, check=True)
    else:
        source = userspace_root / record["source"].relative_to(args.userspace_source.resolve())
        command = ["qmk", "compile", "-kb", keyboard, "-km", keymap]
        command.extend(("-e", f"BUILD_DIR={build_root}"))
        for index in range(1, 6):
            command.extend(("-e", f"MAIN_KEYMAP_PATH_{index}={source}"))
        subprocess.run(command, cwd=qmk_root, env=env, check=True)

    produced = firmware_files(userspace_root)
    if not produced:
        raise RuntimeError(f"build succeeded but produced no firmware for {keyboard}:{keymap}")
    destination = args.output / "firmware" / keyboard / keymap
    destination.mkdir(parents=True, exist_ok=True)
    for artifact in produced:
        shutil.copy2(artifact, destination / artifact.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qmk-source", type=Path, required=True)
    parser.add_argument("--userspace-source", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--keyboard")
    parser.add_argument("--keymap")
    args = parser.parse_args()
    if (args.keyboard is None) != (args.keymap is None):
        parser.error("--keyboard and --keymap must be provided together")
    if args.keyboard is not None and (not valid_name(args.keyboard, True) or not valid_name(args.keymap)):
        parser.error("keyboard/keymap must be relative names without '..'")

    args.output.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    qmk_source = args.qmk_source.resolve()
    targets = discover_targets(args.userspace_source.resolve(), qmk_source)
    if args.keyboard is not None:
        _, _, canonical = keyboard_metadata(qmk_source)
        args.keyboard = canonical(args.keyboard)
    selected = [(target, record) for target, record in sorted(targets.items())
                if args.keyboard is None or target == (args.keyboard, args.keymap)]
    if args.keyboard is not None and not selected:
        raise RuntimeError(f"unknown firmware target {args.keyboard}:{args.keymap}")
    if not selected:
        raise RuntimeError("no firmware targets found")
    for target, record in selected:
        build_one(args, target, record)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"firmware build failed: {exc}", file=sys.stderr)
        sys.exit(1)
