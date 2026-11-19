#!/usr/bin/env python3
"""Build every target in build.yaml and collect the firmware in firmware/.

Run from the repository root inside zmkfirmware/zmk-build-arm, after
`west init -l config && west update`. Supports the same build.yaml keys as
ZMK's GitHub workflow: top-level board/shield lists, plus `include` entries
with board, shield, snippet, cmake-args and artifact-name.
"""
import pathlib
import shlex
import shutil
import subprocess
import sys

import yaml

ROOT = pathlib.Path.cwd()
CONFIG_DIR = ROOT / "config"
OUT_DIR = ROOT / "firmware"


def as_list(value):
    return value if isinstance(value, list) else [value]


def load_targets(path):
    matrix = yaml.safe_load(path.read_text()) or {}
    targets = []
    if "board" in matrix:
        for board in as_list(matrix["board"]):
            for shield in as_list(matrix.get("shield", [None])):
                targets.append({"board": board, "shield": shield})
    targets += matrix.get("include") or []
    return targets


def artifact_name(target):
    # Same naming as ZMK's workflow: "<shield>-<board>-zmk".
    if target.get("artifact-name"):
        return target["artifact-name"]
    parts = [target.get("shield"), target["board"].replace("/", "_")]
    return "-".join(p for p in parts if p) + "-zmk"


def build(target, name):
    build_dir = ROOT / "build" / name.replace(" ", "_")
    cmd = ["west", "build", "-p", "-s", "zmk/app", "-d", str(build_dir), "-b", target["board"]]
    if target.get("snippet"):
        cmd += ["-S", target["snippet"]]
    cmd += ["--", f"-DZMK_CONFIG={CONFIG_DIR}"]
    if target.get("shield"):
        cmd.append(f"-DSHIELD={target['shield']}")
    if target.get("cmake-args"):
        cmd += shlex.split(target["cmake-args"])

    print(f"::group::Build {name}", flush=True)
    print("+ " + shlex.join(cmd), flush=True)
    result = subprocess.run(cmd)
    print("::endgroup::", flush=True)
    if result.returncode != 0:
        return False

    for ext in ("uf2", "bin"):
        firmware = build_dir / "zephyr" / f"zmk.{ext}"
        if firmware.exists():
            shutil.copy(firmware, OUT_DIR / f"{name}.{ext}")
            return True
    print(f"No zmk.uf2 or zmk.bin produced for {name}", flush=True)
    return False


def main():
    targets = load_targets(ROOT / "build.yaml")
    if not targets:
        sys.exit("build.yaml has no build targets")

    OUT_DIR.mkdir(exist_ok=True)
    failed = []
    for target in targets:
        name = artifact_name(target)
        if not build(target, name):
            failed.append(name)

    for path in sorted(OUT_DIR.iterdir()):
        print(f"built {path.name}")
    if failed:
        sys.exit("failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
