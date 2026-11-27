"""Scaffold a new 3D house project folder from the skill SSOT template."""

import argparse
import json
import os
import shutil


SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE_SPEC = os.path.join(SKILL_ROOT, "resources", "house_spec.template.json")


BUILD_STUB = '''"""Deterministic Blender 4.5 builder for {project_name}."""

import os
import sys

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from projects.casa_01.build_house import build_casa_01

if __name__ == "__main__":
    project_dir = os.path.dirname(os.path.abspath(__file__))
    spec_file = os.path.join(project_dir, "house_spec.json")
    output_folder = os.path.join(project_dir, "output")
    build_casa_01(spec_file, output_folder, render_samples=48)
'''


def scaffold_project(slug: str, projects_root: str) -> str:
    proj_dir = os.path.join(projects_root, slug)
    refs_dir = os.path.join(proj_dir, "references")
    out_dir = os.path.join(proj_dir, "output")
    os.makedirs(refs_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    spec_dest = os.path.join(proj_dir, "house_spec.json")
    if not os.path.exists(spec_dest):
        with open(TEMPLATE_SPEC, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["project_name"] = slug
        with open(spec_dest, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    build_dest = os.path.join(proj_dir, "build_house.py")
    if not os.path.exists(build_dest):
        with open(build_dest, "w", encoding="utf-8") as f:
            f.write(BUILD_STUB.format(project_name=slug))

    print(f"[new_house_project] Created project scaffold at: {proj_dir}")
    return proj_dir


def main():
    parser = argparse.ArgumentParser(description="Create a new 3D house project folder from SSOT template.")
    parser.add_argument("slug", help="Short project folder name (e.g., casa_02_sobrado)")
    parser.add_argument(
        "--projects-root",
        default=os.path.join(os.getcwd(), "projects"),
        help="Root directory containing house projects (default: ./projects)",
    )
    args = parser.parse_args()
    scaffold_project(args.slug, args.projects_root)


if __name__ == "__main__":
    main()
