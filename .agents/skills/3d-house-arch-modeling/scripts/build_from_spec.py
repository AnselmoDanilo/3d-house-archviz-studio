"""Portable CLI wrapper to run Blender 4.5 headless build and optionally sync viewer GLB."""

import argparse
import os
import shutil
import subprocess
import sys


DEFAULT_BLENDER_PATHS = [
    r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
]


def find_blender() -> str:
    found = shutil.which("blender")
    if found:
        return found
    for candidate in DEFAULT_BLENDER_PATHS:
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError("Blender executable not found. Install Blender 4.5 LTS or pass --blender.")


def main():
    parser = argparse.ArgumentParser(description="Run a deterministic Blender house build script headless.")
    parser.add_argument("build_script", help="Path to projects/<slug>/build_house.py")
    parser.add_argument("--blender", default=None, help="Explicit path to blender.exe")
    parser.add_argument("--sync-glb", default=None, help="Optional path to generated .glb to copy to viewer/public/models/casa_01.glb")
    parser.add_argument("--sync-spec", default=None, help="Optional path to spec JSON to copy to viewer/public/models/casa_01_spec.json")
    parser.add_argument("--viewer-dir", default=os.path.join(os.getcwd(), "viewer"), help="Path to viewer folder")
    args = parser.parse_args()

    blender_exe = args.blender or find_blender()
    cmd = [blender_exe, "--background", "--python", os.path.abspath(args.build_script)]
    print(f"[build_from_spec] Running: {' '.join(cmd)}")
    res = subprocess.run(cmd)
    if res.returncode != 0:
        sys.exit(res.returncode)

    models_dir = os.path.join(args.viewer_dir, "public", "models")
    if args.sync_glb and os.path.isfile(args.sync_glb):
        os.makedirs(models_dir, exist_ok=True)
        shutil.copy2(args.sync_glb, os.path.join(models_dir, "casa_01.glb"))
        print(f"[build_from_spec] Synced GLB -> {models_dir}")
    if args.sync_spec and os.path.isfile(args.sync_spec):
        os.makedirs(models_dir, exist_ok=True)
        shutil.copy2(args.sync_spec, os.path.join(models_dir, "casa_01_spec.json"))
        print(f"[build_from_spec] Synced spec -> {models_dir}")


if __name__ == "__main__":
    main()
