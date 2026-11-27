"""
Deterministic Blender 4.5 LTS builder for Casa 01 from casa_01_spec.json SSOT.
Run headless:
  blender --background --python projects/casa_01/build_house.py
"""

import json
import os
import sys
import bpy
import bmesh

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

from arch_kit.bmesh_utils import (
    get_or_create_collection,
    create_box,
    create_segmented_wall,
    add_box_to_bm,
    add_sloped_quad_slab_to_bm,
    finalize_bmesh_object,
)
from arch_kit.materials import build_material_library
from arch_kit.elements import (
    create_door,
    create_window,
    create_gable_roof_with_front_niche,
    create_metal_pergola,
    create_railing,
    create_staircase,
    create_ac_condenser,
    create_wall_sconces,
    create_neighborhood_context,
    create_interior_furniture_pack,
)
from arch_kit.render_qa import (
    setup_cycles_optix,
    create_arch_camera,
    render_qa_suite,
    export_deliverables,
)
from arch_kit.cinematic import (
    apply_commercial_mood,
    set_camera_dof,
    render_cinematic_reel_mp4,
)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"
    return scene


def build_site_and_terrain(spec, col_site, mats):
    """Build sloped concrete lot, left driveway ramp, right concrete access steps, rear yard, and perimeter walls."""
    lot = spec["lot"]
    x_min, x_max = lot["x_min"], lot["x_max"]
    y_min, y_max = lot["y_min"], lot["y_max"]
    z_yard = spec["levels"]["rear_yard_z"]

    bm_ground = bmesh.new()
    # Front garage apron / street approach (Z=0.0)
    add_box_to_bm(bm_ground, (0.0, y_min, -0.35), (x_max, 0.40, 0.0), mat_idx=0)
    # Left continuous concrete driveway ramp:
    # Segment 1: Y=-5.0..0.35 rises from Z=0.0 to Z=1.15
    add_sloped_quad_slab_to_bm(
        bm_ground,
        [(x_min, y_min, 0.0), (0.0, y_min, 0.0), (0.0, 0.35, 1.15), (x_min, 0.35, 1.15)],
        thickness=0.35,
        mat_idx=0,
    )
    # Segment 2: Y=0.35..10.60 rises from Z=1.15 to Z=2.30 (rear yard level)
    add_sloped_quad_slab_to_bm(
        bm_ground,
        [(x_min, 0.35, 1.15), (0.0, 0.35, 1.15), (0.0, 10.60, z_yard), (x_min, 10.60, z_yard)],
        thickness=0.35,
        mat_idx=0,
    )
    # Concrete retaining cheek wall separating left ramp from depressed front garage driveway
    add_sloped_quad_slab_to_bm(
        bm_ground,
        [(-0.18, y_min + 0.5, 0.15), (0.0, y_min + 0.5, 0.15), (0.0, 0.35, 1.35), (-0.18, 0.35, 1.35)],
        thickness=1.40,
        mat_idx=0,
    )
    # Right side walkway behind the right exterior concrete steps: Y=3.10..10.60 rises Z=1.55 -> Z=2.30
    add_sloped_quad_slab_to_bm(
        bm_ground,
        [(6.00, 3.10, 1.55), (x_max, 3.10, 1.55), (x_max, 10.60, z_yard), (6.00, 10.60, z_yard)],
        thickness=0.35,
        mat_idx=0,
    )
    # Rear full-width paved concrete backyard terrace (Y=10.60..y_max, gentle drainage slope)
    add_sloped_quad_slab_to_bm(
        bm_ground,
        [(x_min, 10.60, z_yard), (x_max, 10.60, z_yard), (x_max, y_max, z_yard + 0.20), (x_min, y_max, z_yard + 0.20)],
        thickness=0.45,
        mat_idx=0,
    )
    finalize_bmesh_object(bm_ground, "Site_Concrete_Ground_And_Ramps", col_site, mats["concrete_yard"], uv_scale=1.0, bevel_width=0.004)

    # Perimeter boundary walls (Muros laterais e de fundo)
    bm_muro = bmesh.new()
    mh = lot["boundary_wall_height"]
    # Left boundary wall (follows ramp slope + backyard)
    add_sloped_quad_slab_to_bm(
        bm_muro,
        [(x_min - 0.18, y_min, mh + 0.2), (x_min, y_min, mh + 0.2), (x_min, 10.60, z_yard + mh), (x_min - 0.18, 10.60, z_yard + mh)],
        thickness=mh + 1.2,
        mat_idx=0,
    )
    add_box_to_bm(bm_muro, (x_min - 0.18, 10.60, z_yard - 0.2), (x_min, y_max, z_yard + mh + 0.2), mat_idx=0)
    # Right boundary wall
    add_box_to_bm(bm_muro, (x_max, y_min, -0.2), (x_max + 0.18, 10.60, z_yard + mh), mat_idx=0)
    add_box_to_bm(bm_muro, (x_max, 10.60, z_yard - 0.2), (x_max + 0.18, y_max, z_yard + mh + 0.2), mat_idx=0)
    # Rear boundary wall
    add_box_to_bm(bm_muro, (x_min - 0.18, y_max, z_yard - 0.2), (x_max + 0.18, y_max + 0.18, z_yard + mh + 0.3), mat_idx=0)
    finalize_bmesh_object(bm_muro, "Site_Boundary_Walls", col_site, mats["wall_muro"], bevel_width=0.005)


def build_finishes_and_cladding(spec, col_fin, mats):
    """Add kitchen/bathroom/laundry marble tile cladding, baseboards, and ceiling crown moldings."""
    z_fl = spec["levels"]["main_floor_z"] + 0.015
    z_ceil = spec["levels"]["ceiling_z"]

    # 1. Rear exterior laundry marble backsplash panel (seen behind washing machine in 09.41.09)
    create_box(
        "Finish_Rear_Laundry_Marble_Panel",
        (1.45, 10.598, z_fl),
        (3.85, 10.618, z_fl + 1.85),
        col_fin,
        mats["porcelain_marble"],
        bevel_width=0.002,
    )

    # 2. Kitchen full-height marble wall cladding (all 4 kitchen walls, completely covering lintels/jambs!)
    bm_k = bmesh.new()
    # Kitchen right wall (X=3.14)
    add_box_to_bm(bm_k, (3.136, 5.77, z_fl), (3.148, 10.42, z_ceil - 0.02))
    # Kitchen front divider wall (Y=5.77, X=0.18..2.12)
    add_box_to_bm(bm_k, (0.18, 5.772, z_fl), (2.12, 5.784, z_ceil - 0.02))
    # Kitchen rear wall around and above rear door (Y=10.41)
    add_box_to_bm(bm_k, (0.18, 10.408, z_fl), (0.54, 10.420, z_ceil - 0.02))
    add_box_to_bm(bm_k, (1.46, 10.408, z_fl), (3.14, 10.420, z_ceil - 0.02))
    add_box_to_bm(bm_k, (0.54, 10.408, z_fl + 2.10), (1.46, 10.420, z_ceil - 0.02))
    # Kitchen left wall around, below, and above window
    add_box_to_bm(bm_k, (0.182, 5.77, z_fl), (0.194, 7.09, z_ceil - 0.02))
    add_box_to_bm(bm_k, (0.182, 8.71, z_fl), (0.194, 10.42, z_ceil - 0.02))
    add_box_to_bm(bm_k, (0.182, 7.09, z_fl), (0.194, 8.71, z_fl + 1.03))
    add_box_to_bm(bm_k, (0.182, 7.09, z_fl + 2.10), (0.194, 8.71, z_ceil - 0.02))
    # Bathroom marble walls
    add_box_to_bm(bm_k, (0.182, 3.38, z_fl), (0.194, 5.62, z_ceil - 0.02))
    add_box_to_bm(bm_k, (0.18, 3.372, z_fl), (2.00, 3.384, z_ceil - 0.02))
    add_box_to_bm(bm_k, (0.18, 5.616, z_fl), (2.00, 5.628, z_ceil - 0.02))
    finalize_bmesh_object(bm_k, "Finish_Kitchen_Bath_Marble_Walls", col_fin, mats["porcelain_marble"], uv_scale=1.0, bevel_width=0.001)

    # 3. White gypsum ceiling crown moldings (moldura de gesso) in Living Room & Bedrooms
    bm_m = bmesh.new()
    m_h, m_d = 0.08, 0.06
    for rm_x0, rm_x1, rm_y0, rm_y1 in [
        (0.18, 5.82, 0.18, 3.23),  # Living Room
        (3.29, 5.82, 3.37, 6.73),  # Bedroom 1
        (3.29, 5.82, 6.87, 10.42),  # Master Bedroom
    ]:
        add_box_to_bm(bm_m, (rm_x0, rm_y0, z_ceil - m_h), (rm_x1, rm_y0 + m_d, z_ceil))
        add_box_to_bm(bm_m, (rm_x0, rm_y1 - m_d, z_ceil - m_h), (rm_x1, rm_y1, z_ceil))
        add_box_to_bm(bm_m, (rm_x0, rm_y0, z_ceil - m_h), (rm_x0 + m_d, rm_y1, z_ceil))
        add_box_to_bm(bm_m, (rm_x1 - m_d, rm_y0, z_ceil - m_h), (rm_x1, rm_y1, z_ceil))
    finalize_bmesh_object(bm_m, "Finish_Ceiling_Crown_Moldings", col_fin, mats["white_plaster"], bevel_width=0.005)


def build_casa_01(spec_path: str, out_dir: str, render_samples: int = 64):
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    scene = reset_scene()
    mats = build_material_library()

    # Semantic Collections
    col_site = get_or_create_collection("00_Terrain_Site")
    col_slabs = get_or_create_collection("01_Structure_Slabs")
    col_ext = get_or_create_collection("02_Walls_Exterior")
    col_int = get_or_create_collection("03_Walls_Interior")
    col_ops = get_or_create_collection("04_Doors_Windows")
    col_roof = get_or_create_collection("05_Roof_Pergola")
    col_stairs = get_or_create_collection("06_Stairs_Railings")
    col_fin = get_or_create_collection("07_Finishes_MEP")
    col_furn = get_or_create_collection("08_Furniture_Props")
    col_cam = get_or_create_collection("09_Cameras_Lights")

    # 1. Terrain & Perimeter Walls
    build_site_and_terrain(spec, col_site, mats)

    # 2. Structural & Finish Slabs
    for s in spec["slabs"]:
        target_col = col_roof if s.get("in_roof_collection") else col_slabs
        create_box(
            s["name"],
            (s["x_min"], s["y_min"], s["z_min"]),
            (s["x_max"], s["y_max"], s["z_max"]),
            target_col,
            mats[s["material"]],
            uv_scale=1.0,
            bevel_width=0.003,
        )

    # 3. Walls + Embedded Doors & Windows
    for w in spec["walls"]:
        target_col = col_ext if w.get("external") else col_int
        create_segmented_wall(
            w["name"],
            w["start"],
            w["end"],
            w["z_base"],
            w["height"],
            w["thickness"],
            w.get("openings", []),
            target_col,
            mats[w["material"]],
            bevel_width=0.002,
        )
        for op in w.get("openings", []):
            kind = op.get("kind", "opening")
            if kind == "door":
                create_door(
                    op["name"],
                    w["start"],
                    w["end"],
                    op["offset"],
                    op["width"],
                    op["height"],
                    w["z_base"],
                    w["thickness"],
                    op.get("style", "interior_white"),
                    col_ops,
                    mats,
                )
            elif kind == "window":
                create_window(
                    op["name"],
                    w["start"],
                    w["end"],
                    op["offset"],
                    op["width"],
                    op.get("sill", 1.05),
                    op["height"],
                    w["z_base"],
                    w["thickness"],
                    op.get("style", "white_venetian_3leaf"),
                    col_ops,
                    mats,
                )

    # 4. Gable Roof + Sculpted Front Canopy + Rear Black Steel Pergola
    r = spec["roof"]
    create_gable_roof_with_front_niche(
        "Roof_Main_Gable",
        r["x_min"],
        r["x_max"],
        r["y_min"],
        r["y_max"],
        r["z_eave"],
        r["ridge_rise"],
        r["overhang_x"],
        r["overhang_front"],
        r["overhang_back"],
        col_roof,
        mats,
    )
    p = spec["pergola"]
    create_metal_pergola(
        "Pergola_Rear_Black_Steel",
        p["x_min"],
        p["x_max"],
        p["y_attach"],
        p["depth"],
        p["z_floor"],
        p["z_high"],
        p["z_low"],
        p["post_xs"],
        col_roof,
        mats,
    )

    # 5. Front Balcony Railing (NBR 14718 black vertical pickets)
    z_main = spec["levels"]["main_floor_z"]
    create_railing(
        "Railing_Front_Balcony",
        [(0.04, 0.0), (0.04, -1.40), (5.96, -1.40), (5.96, 0.0)],
        z_base=z_main + 0.01,
        height=1.06,
        picket_spacing=0.105,
        collection=col_stairs,
        material=mats["black_metal"],
    )

    # 6. Left Entrance 6-Step Staircase + Top Landing + Handrail (matches photo 09.41.09 (1))
    create_staircase(
        "Stairs_Left_Main_Entry",
        x_min=-0.92,
        x_max=0.0,
        y_start=0.45,
        y_end=2.02,
        z_start=1.15,
        z_end=z_main,
        num_steps=6,
        collection=col_stairs,
        tread_mat=mats["porcelain_marble"],
        side_mat=mats["dark_grey"],
        rail_mat=mats["black_metal"],
        add_left_handrail=True,
    )
    # Landing outside left entry door (Y=2.02..3.00)
    create_box("Stairs_Left_Landing", (-0.92, 2.02, 1.10), (0.0, 3.00, z_main), col_stairs, mats["dark_grey"], bevel_width=0.003)
    create_box("Stairs_Left_Landing_Top", (-0.93, 2.02, z_main - 0.02), (0.0, 3.01, z_main + 0.01), col_stairs, mats["porcelain_marble"], bevel_width=0.002)
    create_railing(
        "Railing_Left_Landing",
        [(-0.88, 2.02), (-0.88, 2.96), (-0.04, 2.96)],
        z_base=z_main + 0.01,
        height=0.92,
        picket_spacing=0.18,
        collection=col_stairs,
        material=mats["black_metal"],
    )

    # 7. Right Exterior 8-Step Wide Concrete Access Staircase (matches photo 09.41.09 (3))
    create_staircase(
        "Stairs_Right_Yard_Access",
        x_min=6.00,
        x_max=7.80,
        y_start=0.35,
        y_end=3.10,
        z_start=0.0,
        z_end=1.55,
        num_steps=8,
        collection=col_stairs,
        tread_mat=mats["concrete_yard"],
        side_mat=mats["concrete_yard"],
        rail_mat=mats["concrete_yard"],
        add_left_handrail=False,
    )

    # 8. Finishes, Marble Wall Cladding, Crown Moldings, Sconces, & 3 Exterior AC Condensers
    build_finishes_and_cladding(spec, col_fin, mats)
    create_wall_sconces(col_fin, mats)
    create_ac_condenser("AC_Condenser_Right_1_Low", (6.00, 1.55, 3.15), "+X", col_fin, mats)
    create_ac_condenser("AC_Condenser_Right_2_High", (6.00, 1.55, 4.08), "+X", col_fin, mats)
    create_ac_condenser("AC_Condenser_Right_3_Rear", (6.00, 7.20, 4.15), "+X", col_fin, mats)

    # 9. Cinematic Staged Furniture Pack + Organic Potted Plants + Neighborhood Horizon Context
    create_interior_furniture_pack(col_furn, mats, z_main + 0.015)
    col_ctx = get_or_create_collection("10_Neighborhood_Context")
    create_neighborhood_context(col_ctx, mats)

    # 10. Cycles OptiX GPU + Commercial Mood Engine + Cameras
    setup_cycles_optix(scene, samples=render_samples, res_x=1280, res_y=800)

    cam_front_left = create_arch_camera(
        "Cam_01_Front_Left", (-2.10, -5.80, 1.80), (2.9, 1.8, 3.2), col_cam, lens=18.0, level_vertical=True, shift_y=0.14
    )
    cam_front_right = create_arch_camera(
        "Cam_02_Front_Right", (7.25, -5.80, 1.65), (2.8, 1.8, 3.3), col_cam, lens=18.0, level_vertical=True, shift_y=0.15
    )
    cam_rear_pergola = create_arch_camera(
        "Cam_03_Rear_Pergola", (-1.85, 19.0, 3.85), (3.0, 11.2, 3.6), col_cam, lens=23.0, level_vertical=True, shift_y=0.02
    )
    cam_top_plan = create_arch_camera(
        "Cam_04_Top_Cutaway", (2.90, 5.80, 24.0), (2.90, 5.80, 2.4), col_cam, ortho=True, ortho_scale=19.8
    )
    cam_living = create_arch_camera(
        "Cam_05_Interior_Living", (0.75, 1.45, z_main + 1.45), (5.2, 1.65, z_main + 1.35), col_cam, lens=21.0, level_vertical=True
    )
    set_camera_dof(cam_living, (4.8, 2.1, z_main + 1.2), fstop=4.5, enable=True)
    cam_kitchen = create_arch_camera(
        "Cam_06_Interior_Kitchen", (2.55, 6.25, z_main + 1.48), (0.85, 9.65, z_main + 1.25), col_cam, lens=22.0, level_vertical=True
    )
    set_camera_dof(cam_kitchen, (0.9, 8.8, z_main + 1.1), fstop=4.5, enable=True)

    # Set default Daylight Editorial mood and export .blend + .glb (with real 2K PBR maps embedded!)
    apply_commercial_mood(scene, col_cam, "daylight", z_floor=z_main)
    blend_path = os.path.join(out_dir, "casa_01.blend")
    glb_path = os.path.join(out_dir, "casa_01.glb")
    export_deliverables(blend_path, glb_path)

    # Render Commercial Pack across all 3 Moods (Daylight Editorial, Golden Hour, Blue Hour Luxury!)
    comm_dir = os.path.join(out_dir, "commercial")
    os.makedirs(comm_dir, exist_ok=True)

    # Mood A: Daylight Editorial (updates QA baseline + hero interiors)
    qa_dir = os.path.join(out_dir, "qa_renders")
    render_qa_suite(
        scene,
        [
            (cam_front_left, "01_front_left.png", False),
            (cam_rear_pergola, "03_rear_pergola.png", False),
            (cam_top_plan, "04_top_cutaway_plan.png", True),
            (cam_living, "05_interior_living.png", False),
            (cam_kitchen, "06_interior_kitchen.png", False),
        ],
        output_dir=qa_dir,
        roof_collection=col_roof,
    )

    # Mood B: Golden Hour Sunset Commercial Heroes
    apply_commercial_mood(scene, col_cam, "golden_hour", z_floor=z_main)
    render_qa_suite(
        scene,
        [
            (cam_front_left, "01_facade_golden_hour.png", False),
            (cam_rear_pergola, "02_pergola_golden_hour.png", False),
            (cam_living, "03_living_golden_hour.png", False),
            (cam_kitchen, "04_kitchen_golden_hour.png", False),
        ],
        output_dir=comm_dir,
        roof_collection=col_roof,
    )

    # Mood C: Blue Hour Luxury Twilight (spots + sconces + glowing warm interiors!)
    apply_commercial_mood(scene, col_cam, "blue_hour", z_floor=z_main)
    render_qa_suite(
        scene,
        [
            (cam_front_left, "05_facade_left_blue_hour.png", False),
            (cam_front_right, "06_facade_right_blue_hour.png", False),
            (cam_rear_pergola, "07_pergola_blue_hour.png", False),
        ],
        output_dir=comm_dir,
        roof_collection=col_roof,
    )

    # Render Cinematic Blue Hour Drone/Gimbal Reel MP4 (60 frames @ 24fps, 1280x720 H.264)
    reel_mp4 = os.path.join(comm_dir, "casa_01_reel_bluehour.mp4")
    render_cinematic_reel_mp4(
        scene,
        col_cam,
        reel_mp4,
        p_start=(-2.05, -5.90, 1.75),
        p_end=(7.15, -5.90, 2.05),
        t_start=(2.85, 1.80, 3.20),
        t_end=(2.95, 1.80, 3.30),
        num_frames=60,
        fps=24,
        res_x=1280,
        res_y=720,
        samples=20,
    )
    print("[build_house] Casa 01 Cinematic Commercial Pack + Reel MP4 complete!")


if __name__ == "__main__":
    project_dir = os.path.dirname(os.path.abspath(__file__))
    spec_file = os.path.join(project_dir, "casa_01_spec.json")
    output_folder = os.path.join(project_dir, "output")
    build_casa_01(spec_file, output_folder, render_samples=64)
