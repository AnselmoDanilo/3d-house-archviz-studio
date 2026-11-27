---
name: 3d-house-arch-modeling
description: >-
  Use this skill when designing, reconstructing from photos/videos/floorplans, or generating
  parametric 3D houses using 100% open-source tools (Blender 4.5 LTS bpy/bmesh, Cycles OptiX GPU,
  IfcOpenShell OpenBIM IFC4, and Three.js glTF interactive 2D/3D web viewers). Enforces metric
  Single Source of Truth (house_spec.json), ABNT architectural standards, and mandatory multi-angle
  visual self-critique QA before delivery.
---

# 3D House Architectural Modeling (Open-Source + SSOT + Visual QA)

Runbook for building photorealistic, dimensionally accurate, and interactively navigable 3D houses
deterministically from code — whether starting from real-estate photos/WhatsApp videos, 2D floor
plans, or scratch architectural briefs.

## Prerequisites & Toolchain

- **Blender 4.5 LTS** (`C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`) with Cycles GPU (`OPTIX`/`CUDA`).
- **Python 3.11 `.venv`** matching Blender's embedded Python with `ifcopenshell`, `trimesh`, `shapely`, `pillow`, `numpy`.
- **Node.js + Vite + Three.js** (`viewer/`) for the interactive 2D/3D browser studio.
- **FFmpeg** for extracting walkthrough video keyframes.

## Standard 6-Step Workflow

### 1. Intake & Media Extraction (Photos / Video / Floorplan)
When starting from a WhatsApp `.zip` or folder of photos and video, extract all references and
video keyframes first using [extract_media.py](./scripts/extract_media.py):

```powershell
python .agents/skills/3d-house-arch-modeling/scripts/extract_media.py "<archive_or_video>" "projects/<slug>/references"
```

Inspect **all** exterior facades, interior rooms, and video transitions via `read_file` before writing
any geometry. Map every level (`Z`), wall thickness, opening (`door`/`window`), stair run, roof slope,
and finish material.

### 2. Scaffold Project & Define SSOT (`house_spec.json`)
Create a new project folder using [new_house_project.py](./scripts/new_house_project.py) or start from
[house_spec.template.json](./resources/house_spec.template.json) (see full real example in
[casa_01_spec.json](./examples/casa_01_spec.json)):

```powershell
python .agents/skills/3d-house-arch-modeling/scripts/new_house_project.py <slug>
```

**Non-negotiable modeling rules:**
- Metric `1.0 BU = 1.0 m`, Z-up (`+X` Right facing front, `+Y` Back, `+Z` Up).
- Follow Brazilian residential dimensions in [abnt_standards.md](./references/abnt_standards.md) when tape measures are not provided.
- Build openings via clean segmented piers/sills/lintels in `bmesh` (avoid destructive booleans).
- Keep object scale `(1, 1, 1)`, recalculate normals outward, apply real-world metric box UVs, add micro-bevels (`2–5 mm`), and prevent coplanar Z-fighting (offset finishes by `>= 4 mm`).
- Organize meshes into the 10 semantic collections (`00_Terrain_Site` through `09_Cameras_Lights`).

### 3. Deterministic Blender Build, `.blend`/`.glb` Export & Cycles QA Renders
Run the headless builder via [build_from_spec.py](./scripts/build_from_spec.py):

```powershell
python .agents/skills/3d-house-arch-modeling/scripts/build_from_spec.py projects/<slug>/build_house.py --sync-viewer projects/<slug>/casa_spec.json
```

### 4. Export OpenBIM IFC4
Generate a standards-compliant `.ifc` file from the exact same `house_spec.json` using
[export_ifc4.py](./scripts/export_ifc4.py):

```powershell
python .agents/skills/3d-house-arch-modeling/scripts/export_ifc4.py projects/<slug>/house_spec.json projects/<slug>/output/<slug>.ifc
```

### 5. Mandatory Visual Self-Critique QA Loop
Open **every** rendered PNG in `projects/<slug>/output/qa_renders/` (`01_front_left.png`,
`02_front_right.png`, `03_rear_pergola.png`, `04_top_cutaway_plan.png`, `05_interior_living.png`,
`06_interior_kitchen.png`) using `read_file` and verify:
- Cameras sit **inside** perimeter lot walls and use 2-point vertical perspective (`shift_y`).
- Roof ridges, bargeboards, railings, stair risers/treads, and openings align without clipping.
- Wall cladding covers lintels/jambs around doors and windows; curtains use smooth continuous wave meshes.
- Fix any discrepancy in `house_spec.json` or `arch_kit/`, rebuild, and re-verify before delivery.

### 6. Interactive 2D/3D Web Viewer Verification
Ensure the `.glb` and `spec.json` are synced to `viewer/public/models/`, verify `npm --prefix viewer run build` succeeds with zero errors, and confirm in a live browser that the GLB loads, `Planta 2D / Corte` hides roof/ceiling automatically, and room areas (`m²`) display cleanly.

## Reference Guides

- Dimensional & ABNT rules: [abnt_standards.md](./references/abnt_standards.md)
- Cinematic PBR, HDRI & Commercial Lighting: [cinematic_archviz.md](./references/cinematic_archviz.md)
- Known pitfalls & verified fixes: [troubleshooting.md](./references/troubleshooting.md)
- Starter JSON template: [house_spec.template.json](./resources/house_spec.template.json)
- Validated production example: [casa_01_spec.json](./examples/casa_01_spec.json)
