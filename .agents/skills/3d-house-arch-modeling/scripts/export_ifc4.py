"""Portable CLI wrapper to export OpenBIM IFC4 from any house_spec.json using workspace .venv."""

import argparse
import os
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description="Export OpenBIM IFC4 file from a house_spec.json SSOT.")
    parser.add_argument("spec_json", help="Path to house_spec.json")
    parser.add_argument("out_ifc", help="Destination .ifc file path")
    parser.add_argument(
        "--workspace",
        default=os.getcwd(),
        help="Workspace containing arch_kit/ and .venv/ (default: current directory)",
    )
    args = parser.parse_args()

    venv_py = os.path.join(args.workspace, ".venv", "Scripts", "python.exe")
    py_exe = venv_py if os.path.isfile(venv_py) else sys.executable
    cmd = [py_exe, "-m", "arch_kit.ifc_exporter", os.path.abspath(args.spec_json), os.path.abspath(args.out_ifc)]
    print(f"[export_ifc4] Running: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=args.workspace)
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
