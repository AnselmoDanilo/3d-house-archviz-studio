"""High-level parametric architectural components built with BMesh."""

import math
import bpy
import bmesh
from mathutils import Vector

from .bmesh_utils import (
    add_box_to_bm,
    add_oriented_box_to_bm,
    add_sloped_quad_slab_to_bm,
    add_cylinder_to_bm,
    finalize_bmesh_object,
)


def _wall_basis(start_2d, end_2d):
    p0 = Vector((start_2d[0], start_2d[1], 0.0))
    p1 = Vector((end_2d[0], end_2d[1], 0.0))
    d = p1 - p0
    u = d.normalized()
    n = Vector((-u.y, u.x, 0.0))
    return p0, u, n


def _add_local_box(bm, origin: Vector, u: Vector, n: Vector, u0, u1, n0, n1, z0, z1, mat_idx=0):
    """Add a box in a wall-local frame (u along wall, n perpendicular to wall, z vertical)."""
    if u1 <= u0 or n1 <= n0 or z1 <= z0:
        return
    corners = [
        origin + u * u0 + n * n0 + Vector((0, 0, z0)),
        origin + u * u1 + n * n0 + Vector((0, 0, z0)),
        origin + u * u1 + n * n1 + Vector((0, 0, z0)),
        origin + u * u0 + n * n1 + Vector((0, 0, z0)),
        origin + u * u0 + n * n0 + Vector((0, 0, z1)),
        origin + u * u1 + n * n0 + Vector((0, 0, z1)),
        origin + u * u1 + n * n1 + Vector((0, 0, z1)),
        origin + u * u0 + n * n1 + Vector((0, 0, z1)),
    ]
    verts = [bm.verts.new(c) for c in corners]
    for idx in [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (2, 3, 7, 6),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
    ]:
        f = bm.faces.new([verts[i] for i in idx])
        f.material_index = mat_idx


def create_door(
    name: str,
    wall_start,
    wall_end,
    offset: float,
    width: float,
    height: float,
    z_base: float,
    wall_thick: float,
    style: str,
    collection,
    mats: dict,
):
    """
    Build a complete architectural door inside a wall opening:
    styles: 'interior_white', 'entry_white', 'rear_grille_glass', 'sliding_balcony_black'
    """
    p0, u, n = _wall_basis(wall_start, wall_end)
    origin = p0 + u * offset
    bm = bmesh.new()

    if style == "sliding_balcony_black":
        # Multi-panel black aluminum sliding glass door (3 panels)
        frame_mat, glass_mat, thresh_mat = mats["black_metal"], mats["glass_smoked"], mats["black_granite"]
        ft = 0.055  # outer frame width
        fd = min(wall_thick + 0.01, 0.14)
        # Granite sill threshold
        _add_local_box(bm, origin, u, n, -0.02, width + 0.02, -wall_thick * 0.56, wall_thick * 0.56, z_base - 0.002, z_base + 0.022, 2)
        # Outer frame
        _add_local_box(bm, origin, u, n, 0.0, ft, -fd * 0.5, fd * 0.5, z_base + 0.02, z_base + height, 0)
        _add_local_box(bm, origin, u, n, width - ft, width, -fd * 0.5, fd * 0.5, z_base + 0.02, z_base + height, 0)
        _add_local_box(bm, origin, u, n, 0.0, width, -fd * 0.5, fd * 0.5, z_base + height - ft, z_base + height, 0)
        # 3 sliding panels with slight depth stagger
        inner_w = width - 2 * ft
        pw = inner_w / 3.0
        pf = 0.045
        for i in range(3):
            u_a = ft + i * pw - (0.01 if i > 0 else 0.0)
            u_b = ft + (i + 1) * pw + (0.01 if i < 2 else 0.0)
            track_n = (-0.025, 0.0, 0.025)[i]
            # Panel stiles & rails
            _add_local_box(bm, origin, u, n, u_a, u_a + pf, track_n - 0.018, track_n + 0.018, z_base + 0.022, z_base + height - ft, 0)
            _add_local_box(bm, origin, u, n, u_b - pf, u_b, track_n - 0.018, track_n + 0.018, z_base + 0.022, z_base + height - ft, 0)
            _add_local_box(bm, origin, u, n, u_a, u_b, track_n - 0.018, track_n + 0.018, z_base + 0.022, z_base + 0.022 + pf, 0)
            _add_local_box(bm, origin, u, n, u_a, u_b, track_n - 0.018, track_n + 0.018, z_base + height - ft - pf, z_base + height - ft, 0)
            # Smoked glass pane
            _add_local_box(bm, origin, u, n, u_a + pf, u_b - pf, track_n - 0.004, track_n + 0.004, z_base + 0.022 + pf, z_base + height - ft - pf, 1)
        return finalize_bmesh_object(bm, name, collection, [frame_mat, glass_mat, thresh_mat], bevel_width=0.002)

    elif style == "rear_grille_glass":
        # White aluminum kitchen back door: bottom louvers, top glass with security bars
        frame_mat, glass_mat, hw_mat = mats["white_wood"], mats["glass_clear"], mats["stainless"]
        ft = 0.045
        hd = wall_thick * 0.5
        # Jambs & header
        _add_local_box(bm, origin, u, n, 0.0, ft, -hd, hd, z_base, z_base + height, 0)
        _add_local_box(bm, origin, u, n, width - ft, width, -hd, hd, z_base, z_base + height, 0)
        _add_local_box(bm, origin, u, n, 0.0, width, -hd, hd, z_base + height - ft, z_base + height, 0)
        # Door leaf rails/stiles
        lf = 0.055
        _add_local_box(bm, origin, u, n, ft, ft + lf, -0.022, 0.022, z_base + 0.01, z_base + height - ft, 0)
        _add_local_box(bm, origin, u, n, width - ft - lf, width - ft, -0.022, 0.022, z_base + 0.01, z_base + height - ft, 0)
        _add_local_box(bm, origin, u, n, ft, width - ft, -0.022, 0.022, z_base + 0.01, z_base + 0.88, 0)  # solid/louver lower half
        _add_local_box(bm, origin, u, n, ft, width - ft, -0.022, 0.022, z_base + height - ft - lf, z_base + height - ft, 0)
        # Upper glass pane
        _add_local_box(bm, origin, u, n, ft + lf, width - ft - lf, -0.004, 0.004, z_base + 0.88, z_base + height - ft - lf, 1)
        # Security grille bars (vertical + horizontal)
        for k in range(1, 4):
            ux = ft + lf + (width - 2 * (ft + lf)) * (k / 4.0)
            _add_local_box(bm, origin, u, n, ux - 0.008, ux + 0.008, -0.018, 0.018, z_base + 0.88, z_base + height - ft - lf, 0)
        for zh in (1.22, 1.58):
            _add_local_box(bm, origin, u, n, ft + lf, width - ft - lf, -0.018, 0.018, z_base + zh - 0.008, z_base + zh + 0.008, 0)
        # Handle
        _add_local_box(bm, origin, u, n, width - ft - 0.10, width - ft - 0.04, -0.045, 0.045, z_base + 0.98, z_base + 1.06, 2)
        return finalize_bmesh_object(bm, name, collection, [frame_mat, glass_mat, hw_mat], bevel_width=0.002)

    else:
        # Standard white hinged wood/aluminum door with black handle & dark granite threshold
        frame_mat = mats["white_wood"]
        hw_mat = mats["stainless"] if style == "entry_white" else mats["black_metal"]
        thresh_mat = mats["black_granite"]
        ft = 0.04
        hd = wall_thick * 0.5 + 0.006
        # Dark granite threshold (soleira)
        _add_local_box(bm, origin, u, n, 0.0, width, -wall_thick * 0.54, wall_thick * 0.54, z_base - 0.001, z_base + 0.016, 2)
        # Frame (batente) + trim (guarnição)
        _add_local_box(bm, origin, u, n, 0.0, ft, -hd, hd, z_base + 0.016, z_base + height, 0)
        _add_local_box(bm, origin, u, n, width - ft, width, -hd, hd, z_base + 0.016, z_base + height, 0)
        _add_local_box(bm, origin, u, n, 0.0, width, -hd, hd, z_base + height - ft, z_base + height, 0)
        # Trim casing protruding 1.2cm on both sides
        for side in (-1, 1):
            ns0 = side * hd if side > 0 else side * (hd + 0.012)
            ns1 = side * (hd + 0.012) if side > 0 else side * hd
            _add_local_box(bm, origin, u, n, -0.045, ft, ns0, ns1, z_base + 0.016, z_base + height + 0.045, 0)
            _add_local_box(bm, origin, u, n, width - ft, width + 0.045, ns0, ns1, z_base + 0.016, z_base + height + 0.045, 0)
            _add_local_box(bm, origin, u, n, -0.045, width + 0.045, ns0, ns1, z_base + height - ft, z_base + height + 0.045, 0)
        # Door leaf
        _add_local_box(bm, origin, u, n, ft + 0.003, width - ft - 0.003, -0.019, 0.019, z_base + 0.02, z_base + height - ft - 0.003, 0)
        # Door handle / pull bar
        if style == "entry_white":
            # Vertical stainless pull bar
            _add_local_box(bm, origin, u, n, width - ft - 0.12, width - ft - 0.095, -0.055, 0.055, z_base + 0.85, z_base + 1.35, 1)
        else:
            # Matte black lever handle
            _add_local_box(bm, origin, u, n, width - ft - 0.14, width - ft - 0.04, -0.052, 0.052, z_base + 1.00, z_base + 1.025, 1)
        return finalize_bmesh_object(bm, name, collection, [frame_mat, hw_mat, thresh_mat], bevel_width=0.0015)


def create_window(
    name: str,
    wall_start,
    wall_end,
    offset: float,
    width: float,
    sill: float,
    height: float,
    z_base: float,
    wall_thick: float,
    style: str,
    collection,
    mats: dict,
):
    """
    Build a recessed architectural window:
    styles: 'white_venetian_3leaf', 'black_sliding_kitchen', 'black_maxim_ar'
    """
    p0, u, n = _wall_basis(wall_start, wall_end)
    origin = p0 + u * offset
    z0 = z_base + sill
    z1 = z0 + height
    bm = bmesh.new()

    is_black = style.startswith("black")
    frame_mat = mats["black_metal"] if is_black else mats["white_wood"]
    glass_mat = mats["glass_smoked"] if is_black else mats["glass_clear"]
    sill_mat = mats["black_granite"] if is_black else mats["white_plaster"]

    ft = 0.042
    fd = min(wall_thick * 0.65, 0.09)
    # Recessed granite/plaster sill ledge
    _add_local_box(bm, origin, u, n, -0.02, width + 0.02, -wall_thick * 0.56, wall_thick * 0.56, z0 - 0.025, z0 + 0.005, 2)
    # Outer frame
    _add_local_box(bm, origin, u, n, 0.0, ft, -fd * 0.5, fd * 0.5, z0, z1, 0)
    _add_local_box(bm, origin, u, n, width - ft, width, -fd * 0.5, fd * 0.5, z0, z1, 0)
    _add_local_box(bm, origin, u, n, 0.0, width, -fd * 0.5, fd * 0.5, z0, z0 + ft, 0)
    _add_local_box(bm, origin, u, n, 0.0, width, -fd * 0.5, fd * 0.5, z1 - ft, z1, 0)

    if style == "white_venetian_3leaf":
        # Brazilian 3-leaf bedroom window: solid louvered shutters on sides, glass + grille center
        inner_w = width - 2 * ft
        side_w = inner_w * 0.27
        # Left & right white louvered panels
        _add_local_box(bm, origin, u, n, ft, ft + side_w, -0.015, 0.015, z0 + ft, z1 - ft, 0)
        _add_local_box(bm, origin, u, n, width - ft - side_w, width - ft, -0.015, 0.015, z0 + ft, z1 - ft, 0)
        # Center glass + mullions + exterior bars
        _add_local_box(bm, origin, u, n, ft + side_w, width - ft - side_w, -0.004, 0.004, z0 + ft, z1 - ft, 1)
        mid = width * 0.5
        _add_local_box(bm, origin, u, n, mid - 0.016, mid + 0.016, -0.018, 0.018, z0 + ft, z1 - ft, 0)
        for r in (0.33, 0.66):
            zh = z0 + ft + (height - 2 * ft) * r
            _add_local_box(bm, origin, u, n, ft + side_w, width - ft - side_w, -0.014, 0.014, zh - 0.007, zh + 0.007, 0)
    elif style == "black_sliding_kitchen":
        # Wide 2-panel black aluminum window
        mid = width * 0.5
        _add_local_box(bm, origin, u, n, mid - 0.022, mid + 0.022, -0.022, 0.022, z0 + ft, z1 - ft, 0)
        _add_local_box(bm, origin, u, n, ft, width - ft, -0.005, 0.005, z0 + ft, z1 - ft, 1)
    else:
        # Small square black maxim-ar bathroom window
        _add_local_box(bm, origin, u, n, ft, width - ft, -0.005, 0.005, z0 + ft, z1 - ft, 1)
        mid_z = (z0 + z1) * 0.5
        _add_local_box(bm, origin, u, n, ft, width - ft, -0.014, 0.014, mid_z - 0.01, mid_z + 0.01, 0)

    return finalize_bmesh_object(bm, name, collection, [frame_mat, glass_mat, sill_mat], bevel_width=0.0015)


def create_gable_roof_with_front_niche(
    name: str,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    z_eave: float,
    ridge_rise: float,
    overhang_x: float,
    overhang_front: float,
    overhang_back: float,
    collection,
    mats: dict,
):
    """
    Build the exact Brazilian gabled roof seen on Casa 01:
    - Two pitched terracotta ceramic roof slopes with overhang
    - White sloped bargeboards/fascia
    - Front sculpted gable canopy with horizontal white soffit + recessed triangular gable niche + 3 recessed LED spots
    - Rear grey stucco gable infill + small attic hatch
    """
    objs = []
    xm = (x_min + x_max) * 0.5
    rx0, rx1 = x_min - overhang_x, x_max + overhang_x
    ry0, ry1 = y_min - overhang_front, y_max + overhang_back
    half_w_roof = rx1 - xm
    slope = ridge_rise / max(1e-4, (x_max - x_min) * 0.5)
    z_ridge = z_eave + ridge_rise
    z_eave_tip = z_ridge - slope * half_w_roof
    roof_thick = 0.14

    # 1. Terracotta Ceramic Tile Slopes + Real 3D Corrugated Clay Tile Ribs & Semicircular Ridge!
    bm_roof = bmesh.new()
    # Base watertight ceramic deck
    add_sloped_quad_slab_to_bm(
        bm_roof,
        [(rx0, ry0, z_eave_tip + roof_thick), (xm, ry0, z_ridge + roof_thick), (xm, ry1, z_ridge + roof_thick), (rx0, ry1, z_eave_tip + roof_thick)],
        thickness=0.07,
        mat_idx=0,
    )
    add_sloped_quad_slab_to_bm(
        bm_roof,
        [(xm, ry0, z_ridge + roof_thick), (rx1, ry0, z_eave_tip + roof_thick), (rx1, ry1, z_eave_tip + roof_thick), (xm, ry1, z_ridge + roof_thick)],
        thickness=0.07,
        mat_idx=0,
    )
    # Real 3D corrugated Spanish/Colonial clay tile ribs along both slopes (every 0.24m)
    roof_len = ry1 - ry0
    n_ribs = max(12, int(round(roof_len / 0.24)))
    for i in range(n_ribs + 1):
        ry = ry0 + 0.06 + (roof_len - 0.12) * (i / n_ribs)
        # Left slope rib
        add_cylinder_to_bm(
            bm_roof,
            (rx0 + 0.02, ry, z_eave_tip + roof_thick + 0.015),
            (xm - 0.04, ry, z_ridge + roof_thick + 0.015),
            radius=0.042,
            segments=7,
            mat_idx=0,
        )
        # Right slope rib
        add_cylinder_to_bm(
            bm_roof,
            (xm + 0.04, ry, z_ridge + roof_thick + 0.015),
            (rx1 - 0.02, ry, z_eave_tip + roof_thick + 0.015),
            radius=0.042,
            segments=7,
            mat_idx=0,
        )
    # Sculpted semicircular terracotta ridge cap (cumeeira)
    add_cylinder_to_bm(
        bm_roof,
        (xm, ry0 - 0.02, z_ridge + roof_thick + 0.03),
        (xm, ry1 + 0.02, z_ridge + roof_thick + 0.03),
        radius=0.105,
        segments=12,
        mat_idx=0,
    )
    # Lateral dark metallic eaves gutters (calhas)
    add_box_to_bm(bm_roof, (rx0 - 0.08, ry0, z_eave_tip - 0.03), (rx0 + 0.02, ry1, z_eave_tip + 0.08), mat_idx=1)
    add_box_to_bm(bm_roof, (rx1 - 0.02, ry0, z_eave_tip - 0.03), (rx1 + 0.08, ry1, z_eave_tip + 0.08), mat_idx=1)
    objs.append(finalize_bmesh_object(bm_roof, f"{name}_Tiles", collection, [mats["ceramic_tile"], mats["black_metal"]], uv_scale=1.0, bevel_width=0.002))

    # 2. White Underside Eaves + Sculpted Front Canopy + White Sloped Bargeboards
    bm_fascia = bmesh.new()
    # White roof deck soffit underneath tiles
    add_sloped_quad_slab_to_bm(
        bm_fascia,
        [(rx0, ry0, z_eave_tip + 0.06), (xm, ry0, z_ridge + 0.06), (xm, ry1, z_ridge + 0.06), (rx0, ry1, z_eave_tip + 0.06)],
        thickness=0.08,
        mat_idx=0,
    )
    add_sloped_quad_slab_to_bm(
        bm_fascia,
        [(xm, ry0, z_ridge + 0.06), (rx1, ry0, z_eave_tip + 0.06), (rx1, ry1, z_eave_tip + 0.06), (xm, ry1, z_ridge + 0.06)],
        thickness=0.08,
        mat_idx=0,
    )
    # Front horizontal soffit slab over the balcony (projects out to ry0 + 0.05)
    add_box_to_bm(bm_fascia, (rx0, ry0, z_eave - 0.12), (rx1, y_min + 0.15, z_eave + 0.06), mat_idx=0)
    # Crisp white pitched front bargeboard frame (creates the architectural recessed gable triangle!)
    barge_depth = 0.24
    barge_thick = 0.16
    add_sloped_quad_slab_to_bm(
        bm_fascia,
        [(rx0, ry0, z_eave_tip + 0.08), (xm, ry0, z_ridge + 0.08), (xm, ry0 + barge_depth, z_ridge + 0.08), (rx0, ry0 + barge_depth, z_eave_tip + 0.08)],
        thickness=barge_thick,
        mat_idx=0,
    )
    add_sloped_quad_slab_to_bm(
        bm_fascia,
        [(xm, ry0, z_ridge + 0.08), (rx1, ry0, z_eave_tip + 0.08), (rx1, ry0 + barge_depth, z_eave_tip + 0.08), (xm, ry0 + barge_depth, z_ridge + 0.08)],
        thickness=barge_thick,
        mat_idx=0,
    )
    # Recessed ceiling/soffit trim inside peak of front gable niche (sits cleanly beneath ridge tiles)
    add_box_to_bm(bm_fascia, (xm - 0.55, ry0, z_ridge - 0.12), (xm + 0.55, ry0 + barge_depth, z_ridge + 0.02), mat_idx=0)
    # Rear white bargeboard trim
    add_sloped_quad_slab_to_bm(
        bm_fascia,
        [(rx0, ry1 - 0.16, z_eave_tip + 0.07), (xm, ry1 - 0.16, z_ridge + 0.07), (xm, ry1, z_ridge + 0.07), (rx0, ry1, z_eave_tip + 0.07)],
        thickness=0.14,
        mat_idx=0,
    )
    add_sloped_quad_slab_to_bm(
        bm_fascia,
        [(xm, ry1 - 0.16, z_ridge + 0.07), (rx1, ry1 - 0.16, z_eave_tip + 0.07), (rx1, ry1, z_eave_tip + 0.07), (xm, ry1, z_ridge + 0.07)],
        thickness=0.14,
        mat_idx=0,
    )
    # 3 recessed LED soffit light squares under the front canopy
    for frac in (0.22, 0.50, 0.78):
        lx = x_min + (x_max - x_min) * frac
        ly = y_min - overhang_front * 0.52
        add_box_to_bm(bm_fascia, (lx - 0.09, ly - 0.09, z_eave - 0.132), (lx + 0.09, ly + 0.09, z_eave - 0.115), mat_idx=1)

    objs.append(finalize_bmesh_object(bm_fascia, f"{name}_Fascia_Soffit", collection, [mats["white_plaster"], mats["led_warm"]], bevel_width=0.004))

    # 3. Front Recessed Gable Wall & Rear Gable Wall (matching grey stucco)
    bm_gable = bmesh.new()
    for gy, thick in ((y_min, 0.18), (y_max - 0.18, 0.18)):
        # Build triangular gable wall as prism in XZ extruded along Y
        v0 = bm_gable.verts.new((x_min, gy, z_eave - 0.02))
        v1 = bm_gable.verts.new((x_max, gy, z_eave - 0.02))
        v2 = bm_gable.verts.new((xm, gy, z_ridge + 0.04))
        v3 = bm_gable.verts.new((x_min, gy + thick, z_eave - 0.02))
        v4 = bm_gable.verts.new((x_max, gy + thick, z_eave - 0.02))
        v5 = bm_gable.verts.new((xm, gy + thick, z_ridge + 0.04))
        for tri in [
            (v0, v1, v2),
            (v4, v3, v5),
            (v0, v3, v4, v1),
            (v1, v4, v5, v2),
            (v2, v5, v3, v0),
        ]:
            f = bm_gable.faces.new(tri)
            f.material_index = 0
    # Small square attic inspection hatch on rear gable
    add_box_to_bm(bm_gable, (xm - 0.24, y_max - 0.01, z_eave + 0.35), (xm + 0.24, y_max + 0.025, z_eave + 0.80), mat_idx=1)
    objs.append(finalize_bmesh_object(bm_gable, f"{name}_GableWalls", collection, [mats["stucco_grey"], mats["white_plaster"]], bevel_width=0.003))

    return objs


def create_metal_pergola(
    name: str,
    x_min: float,
    x_max: float,
    y_attach: float,
    depth: float,
    z_floor: float,
    z_high: float,
    z_low: float,
    post_xs,
    collection,
    mats: dict,
):
    """Build the rear covered veranda black steel pergola (posts, beams, rafters, pitched roof, gutter)."""
    bm = bmesh.new()
    y_end = y_attach + depth
    ps = 0.075  # 75mm square steel posts

    # Vertical front posts
    for px in post_xs:
        add_box_to_bm(bm, (px - ps * 0.5, y_end - ps, z_floor), (px + ps * 0.5, y_end, z_low), mat_idx=0)
    # Front horizontal header beam & rain gutter
    add_box_to_bm(bm, (x_min - 0.20, y_end - 0.11, z_low - 0.11), (x_max + 0.20, y_end + 0.04, z_low + 0.02), mat_idx=0)
    # Rear wall ledger beam
    add_box_to_bm(bm, (x_min, y_attach, z_high - 0.11), (x_max, y_attach + 0.08, z_high), mat_idx=0)
    # Downspout on left corner (x_min)
    add_cylinder_to_bm(bm, (x_min + 0.06, y_end - 0.04, z_floor), (x_min + 0.06, y_end - 0.04, z_low), radius=0.038, segments=10, mat_idx=0)
    # Sloped rafters
    num_rafters = 7
    for i in range(num_rafters):
        rx = x_min + (x_max - x_min) * (i / (num_rafters - 1))
        add_sloped_quad_slab_to_bm(
            bm,
            [
                (rx - 0.03, y_attach, z_high),
                (rx + 0.03, y_attach, z_high),
                (rx + 0.03, y_end + 0.22, z_low - 0.02),
                (rx - 0.03, y_end + 0.22, z_low - 0.02),
            ],
            thickness=0.09,
            mat_idx=0,
        )
    # Sloped roof deck sheet
    add_sloped_quad_slab_to_bm(
        bm,
        [
            (x_min - 0.15, y_attach, z_high + 0.05),
            (x_max + 0.15, y_attach, z_high + 0.05),
            (x_max + 0.15, y_end + 0.25, z_low + 0.03),
            (x_min - 0.15, y_end + 0.25, z_low + 0.03),
        ],
        thickness=0.04,
        mat_idx=1,
    )
    # 3 recessed warm LED downlight bars under pergola center beam
    for lx in (1.50, 3.00, 4.50):
        add_box_to_bm(bm, (lx - 0.07, y_attach + depth * 0.48 - 0.07, (z_high + z_low) * 0.5 - 0.10), (lx + 0.07, y_attach + depth * 0.48 + 0.07, (z_high + z_low) * 0.5 - 0.06), mat_idx=2)
    return finalize_bmesh_object(bm, name, collection, [mats["black_metal"], mats["pergola_roof"], mats["led_warm"]], bevel_width=0.002)


def create_railing(
    name: str,
    points_2d,
    z_base: float,
    height: float,
    picket_spacing: float,
    collection,
    material,
):
    """Build a vertical-picket black steel guardrail along a 2D polyline (NBR 14718)."""
    bm = bmesh.new()
    for i in range(len(points_2d) - 1):
        p0 = Vector((points_2d[i][0], points_2d[i][1], 0.0))
        p1 = Vector((points_2d[i + 1][0], points_2d[i + 1][1], 0.0))
        seg = p1 - p0
        L = seg.length
        if L < 1e-4:
            continue
        u = seg / L
        # Top handrail & bottom rail
        add_oriented_box_to_bm(bm, p0, p1, 0.042, z_base + height - 0.04, z_base + height)
        add_oriented_box_to_bm(bm, p0, p1, 0.026, z_base + 0.06, z_base + 0.085)
        # Main posts every ~1.2m + ends
        n_posts = max(1, int(round(L / 1.25)))
        for k in range(n_posts + 1):
            pk = p0 + u * (L * k / n_posts)
            add_box_to_bm(bm, (pk.x - 0.02, pk.y - 0.02, z_base), (pk.x + 0.02, pk.y + 0.02, z_base + height))
        # Slim vertical pickets
        n_pickets = max(2, int(L / picket_spacing))
        for k in range(1, n_pickets):
            pk = p0 + u * (L * k / n_pickets)
            add_box_to_bm(bm, (pk.x - 0.007, pk.y - 0.007, z_base + 0.07), (pk.x + 0.007, pk.y + 0.007, z_base + height - 0.04))

    return finalize_bmesh_object(bm, name, collection, material, bevel_width=0.001)


def create_staircase(
    name: str,
    x_min: float,
    x_max: float,
    y_start: float,
    y_end: float,
    z_start: float,
    z_end: float,
    num_steps: int,
    collection,
    tread_mat,
    side_mat,
    rail_mat=None,
    add_left_handrail: bool = False,
):
    """Build a concrete/porcelain staircase rising from (y_start, z_start) to (y_end, z_end)."""
    bm = bmesh.new()
    dy = (y_end - y_start) / num_steps
    dz = (z_end - z_start) / num_steps
    y_dir = 1.0 if y_end >= y_start else -1.0

    for i in range(num_steps):
        ya = y_start + i * dy
        yb = y_start + (i + 1) * dy
        y0, y1 = min(ya, yb), max(ya, yb)
        zt = z_start + (i + 1) * dz
        # Solid step body (mat 1)
        add_box_to_bm(bm, (x_min, y0, z_start - 0.10), (x_max, y1, zt - 0.025), mat_idx=1)
        # White/porcelain tread cap with subtle nosing (mat 0)
        add_box_to_bm(bm, (x_min - 0.01, y0 - (0.015 if y_dir > 0 else 0.0), zt - 0.025), (x_max + 0.01, y1 + (0.015 if y_dir < 0 else 0.0), zt), mat_idx=0)
        # Dark nosing strip on front edge of each step (matches photo 09.41.09 (1))
        if y_dir > 0:
            add_box_to_bm(bm, (x_min, y0 - 0.016, zt - 0.026), (x_max, y0 + 0.035, zt + 0.002), mat_idx=2)
        else:
            add_box_to_bm(bm, (x_min, y1 - 0.035, zt - 0.026), (x_max, y1 + 0.016, zt + 0.002), mat_idx=2)

    if add_left_handrail and rail_mat is not None:
        # Outer left-side handrail (at x_min + 0.04)
        rx = x_min + 0.04
        for yp, zp in ((y_start + dy * 0.4, z_start + dz), (y_end - dy * 0.4, z_end)):
            add_box_to_bm(bm, (rx - 0.018, yp - 0.018, zp), (rx + 0.018, yp + 0.018, zp + 0.92), mat_idx=2)
        add_cylinder_to_bm(bm, (rx, y_start, z_start + 0.92), (rx, y_end, z_end + 0.92), radius=0.020, segments=10, mat_idx=2)
        add_cylinder_to_bm(bm, (rx, y_start, z_start + 0.48), (rx, y_end, z_end + 0.48), radius=0.012, segments=8, mat_idx=2)

    mats_list = [tread_mat, side_mat, rail_mat if rail_mat else side_mat]
    return finalize_bmesh_object(bm, name, collection, mats_list, bevel_width=0.002)


def create_ac_condenser(name: str, pos, facing_axis: str, collection, mats: dict):
    """Build a realistic exterior split-AC condenser unit on wall brackets."""
    x, y, z = pos
    bm = bmesh.new()
    # Unit body: 0.78m long x 0.28m deep x 0.54m tall
    if facing_axis == "+X":
        add_box_to_bm(bm, (x, y - 0.39, z), (x + 0.28, y + 0.39, z + 0.54), mat_idx=0)
        # Fan dark grille
        add_cylinder_to_bm(bm, (x + 0.275, y - 0.10, z + 0.27), (x + 0.292, y - 0.10, z + 0.27), radius=0.20, segments=16, mat_idx=1)
        # Wall brackets
        for dy in (-0.26, 0.26):
            add_box_to_bm(bm, (x - 0.02, y + dy - 0.02, z - 0.04), (x + 0.26, y + dy + 0.02, z), mat_idx=0)
            add_box_to_bm(bm, (x - 0.02, y + dy - 0.02, z - 0.26), (x + 0.02, y + dy + 0.02, z), mat_idx=0)
    return finalize_bmesh_object(bm, name, collection, [mats["white_wood"], mats["black_metal"]], bevel_width=0.003)


def create_wall_sconces(collection, mats: dict):
    """Build architectural matte-black dual-beam exterior LED sconces (arandelas)."""
    bm = bmesh.new()
    specs = [
        (-0.04, 1.40, 3.85, "X"),
        (-0.04, 5.80, 3.85, "X"),
        (6.04, 2.30, 2.25, "X"),
        (0.65, -0.04, 3.85, "Y"),
        (5.35, -0.04, 3.85, "Y"),
    ]
    for x, y, z, axis in specs:
        if axis == "X":
            add_box_to_bm(bm, (x - 0.045, y - 0.05, z - 0.11), (x + 0.045, y + 0.05, z + 0.11), mat_idx=0)
            add_box_to_bm(bm, (x - 0.038, y - 0.042, z - 0.116), (x + 0.038, y + 0.042, z - 0.108), mat_idx=1)
            add_box_to_bm(bm, (x - 0.038, y - 0.042, z + 0.108), (x + 0.038, y + 0.042, z + 0.116), mat_idx=1)
        else:
            add_box_to_bm(bm, (x - 0.05, y - 0.045, z - 0.11), (x + 0.05, y + 0.045, z + 0.11), mat_idx=0)
            add_box_to_bm(bm, (x - 0.042, y - 0.038, z - 0.116), (x + 0.042, y + 0.038, z - 0.108), mat_idx=1)
            add_box_to_bm(bm, (x - 0.042, y - 0.038, z + 0.108), (x + 0.042, y + 0.038, z + 0.116), mat_idx=1)
    return finalize_bmesh_object(bm, "Finish_Exterior_Wall_Sconces", collection, [mats["black_metal"], mats["led_warm"]], bevel_width=0.003)


def create_organic_potted_plant(name: str, pos, scale: float, collection, mats: dict):
    """Build a realistic tapered ceramic pot with organic multi-branch foliage clusters."""
    x, y, z = pos
    bm = bmesh.new()
    # Tapered circular ceramic pot
    r_bot = 0.13 * scale
    r_top = 0.18 * scale
    h_pot = 0.34 * scale
    segs = 18
    ring_b, ring_t, ring_in = [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ring_b.append(bm.verts.new((x + ca * r_bot, y + sa * r_bot, z)))
        ring_t.append(bm.verts.new((x + ca * r_top, y + sa * r_top, z + h_pot)))
        ring_in.append(bm.verts.new((x + ca * (r_top * 0.85), y + sa * (r_top * 0.85), z + h_pot - 0.04 * scale)))
    f_bot = bm.faces.new(list(reversed(ring_b)))
    f_bot.material_index = 0
    f_soil = bm.faces.new(ring_in)
    f_soil.material_index = 1
    for i in range(segs):
        j = (i + 1) % segs
        f1 = bm.faces.new([ring_b[i], ring_b[j], ring_t[j], ring_t[i]])
        f1.material_index = 0
        f2 = bm.faces.new([ring_t[i], ring_t[j], ring_in[j], ring_in[i]])
        f2.material_index = 0

    # Branching woody stems + organic layered foliage fronds/clusters
    stems = [
        ((0.0, 0.0, 0.28), (0.04, 0.03, 0.82), 0.17),
        ((0.0, 0.0, 0.28), (-0.12, 0.08, 0.72), 0.15),
        ((0.0, 0.0, 0.28), (0.13, -0.09, 0.68), 0.15),
        ((0.0, 0.0, 0.28), (-0.08, -0.13, 0.62), 0.14),
        ((0.0, 0.0, 0.28), (0.10, 0.12, 0.58), 0.13),
    ]
    for p0_rel, p1_rel, rad in stems:
        p0 = (x + p0_rel[0] * scale, y + p0_rel[1] * scale, z + p0_rel[2] * scale)
        p1 = (x + p1_rel[0] * scale, y + p1_rel[1] * scale, z + p1_rel[2] * scale)
        add_cylinder_to_bm(bm, p0, p1, radius=0.013 * scale, segments=7, mat_idx=1)
        # Multi-lobe organic leaf canopy cluster at stem tip
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad * scale)
        for v in ret["verts"]:
            # Slightly flatten & perturb organically so foliage looks natural, never spherical!
            ang = math.atan2(v.co.y, v.co.x)
            wobble = 1.0 + 0.18 * math.sin(ang * 3.0 + p1[0] * 7.0) + 0.12 * math.cos(v.co.z * 18.0)
            v.co.x = p1[0] + v.co.x * wobble * 1.15
            v.co.y = p1[1] + v.co.y * wobble * 1.15
            v.co.z = p1[2] + v.co.z * 0.78
            for f in v.link_faces:
                f.material_index = 2

    return finalize_bmesh_object(bm, name, collection, [mats["ceramic_pot"], mats["bark"], mats["foliage"]], smooth=True)


def create_neighborhood_context(collection, mats: dict):
    """Create tasteful neighboring clay-tile houses & organic background trees so horizon feels grounded."""
    bm_ctx = bmesh.new()
    # Right neighbor house massing + terracotta pitched roof (beyond right wall X > 8.2m)
    add_box_to_bm(bm_ctx, (8.6, -2.5, 0.0), (15.0, 14.0, 4.9), mat_idx=0)
    add_sloped_quad_slab_to_bm(bm_ctx, [(8.2, -3.0, 4.9), (11.8, -3.0, 6.2), (11.8, 14.5, 6.2), (8.2, 14.5, 4.9)], thickness=0.22, mat_idx=1)
    add_sloped_quad_slab_to_bm(bm_ctx, [(11.8, -3.0, 6.2), (15.4, -3.0, 4.9), (15.4, 14.5, 4.9), (11.8, 14.5, 6.2)], thickness=0.22, mat_idx=1)

    # Left neighbor house massing + terracotta roof (beyond left wall X < -3.0m)
    add_box_to_bm(bm_ctx, (-9.5, -1.5, 0.0), (-3.2, 15.0, 6.2), mat_idx=0)
    add_sloped_quad_slab_to_bm(bm_ctx, [(-9.8, -2.0, 6.2), (-6.3, -2.0, 7.5), (-6.3, 15.5, 7.5), (-9.8, 15.5, 6.2)], thickness=0.22, mat_idx=1)
    add_sloped_quad_slab_to_bm(bm_ctx, [(-6.3, -2.0, 7.5), (-2.9, -2.0, 6.2), (-2.9, 15.5, 6.2), (-6.3, 15.5, 7.5)], thickness=0.22, mat_idx=1)

    # Distant rear neighborhood skyline roofs (beyond Y > 22m)
    for bx, by, bw, bd, bh in [
        (-8.0, 23.0, 8.0, 7.0, 4.6),
        (2.0, 25.0, 9.0, 7.0, 4.2),
        (12.0, 22.5, 7.5, 6.5, 4.9),
    ]:
        add_box_to_bm(bm_ctx, (bx, by, 1.5), (bx + bw, by + bd, bh), mat_idx=0)
        add_sloped_quad_slab_to_bm(bm_ctx, [(bx - 0.3, by - 0.3, bh), (bx + bw * 0.5, by - 0.3, bh + 1.2), (bx + bw * 0.5, by + bd + 0.3, bh + 1.2), (bx - 0.3, by + bd + 0.3, bh)], thickness=0.2, mat_idx=1)
        add_sloped_quad_slab_to_bm(bm_ctx, [(bx + bw * 0.5, by - 0.3, bh + 1.2), (bx + bw + 0.3, by - 0.3, bh), (bx + bw + 0.3, by + bd + 0.3, bh), (bx + bw * 0.5, by + bd + 0.3, bh + 1.2)], thickness=0.2, mat_idx=1)

    finalize_bmesh_object(bm_ctx, "Context_Neighbor_Houses", collection, [mats["stucco_grey"], mats["ceramic_tile"]], bevel_width=0.01)

    # Organic background trees peeking over rear & side boundary walls
    bm_tree = bmesh.new()
    tree_specs = [
        (-4.5, 19.5, 2.0, 4.6, 2.1),
        (10.2, 18.0, 2.0, 5.2, 2.3),
        (0.5, 22.0, 2.2, 5.0, 2.2),
        (8.8, 21.5, 2.2, 4.4, 1.9),
    ]
    for tx, ty, tz, th, rad in tree_specs:
        add_cylinder_to_bm(bm_tree, (tx, ty, tz), (tx, ty, tz + th * 0.72), radius=0.18, segments=8, mat_idx=0)
        for ox, oy, oz, rscale in [(0, 0, th, 1.0), (-0.8, 0.5, th - 0.5, 0.78), (0.9, -0.4, th - 0.4, 0.82), (0.2, 0.8, th - 0.7, 0.72)]:
            ret = bmesh.ops.create_icosphere(bm_tree, subdivisions=2, radius=rad * rscale)
            for v in ret["verts"]:
                ang = math.atan2(v.co.y, v.co.x)
                wob = 1.0 + 0.16 * math.sin(ang * 3.0 + tx)
                v.co.x = tx + ox + v.co.x * wob
                v.co.y = ty + oy + v.co.y * wob
                v.co.z = tz + oz + v.co.z * 0.82
                for f in v.link_faces:
                    f.material_index = 1
    finalize_bmesh_object(bm_tree, "Context_Background_Trees", collection, [mats["bark"], mats["foliage"]], smooth=True)


def create_interior_furniture_pack(collection, mats: dict, z_floor: float):
    """Create cinematic staged architectural furniture & decor matching Casa 01's actual rooms."""
    objs = []

    # 1. Living room retractable plush sofa + blush/cream cushions + draped navy throw + woven rug
    bm = bmesh.new()
    sx0, sx1, sy0, sy1 = 3.35, 5.78, 1.95, 3.12
    # Warm textured area rug in front of sofa
    add_box_to_bm(bm, (2.95, 0.70, z_floor + 0.002), (5.65, 2.45, z_floor + 0.015), mat_idx=3)
    # Sofa frame
    add_box_to_bm(bm, (sx0, sy0, z_floor + 0.04), (sx1, sy1, z_floor + 0.40), mat_idx=0)
    add_box_to_bm(bm, (sx0, sy1 - 0.24, z_floor + 0.40), (sx1, sy1, z_floor + 0.90), mat_idx=0)
    add_box_to_bm(bm, (sx0, sy0, z_floor + 0.04), (sx0 + 0.24, sy1, z_floor + 0.62), mat_idx=0)
    add_box_to_bm(bm, (sx1 - 0.24, sy0, z_floor + 0.04), (sx1, sy1, z_floor + 0.62), mat_idx=0)
    # Plush seat cushions & backrest pillows
    for cx0, cx1 in ((sx0 + 0.25, sx0 + 1.20), (sx0 + 1.23, sx1 - 0.25)):
        add_box_to_bm(bm, (cx0, sy0 - 0.02, z_floor + 0.40), (cx1, sy1 - 0.25, z_floor + 0.54), mat_idx=0)
        add_box_to_bm(bm, (cx0 + 0.02, sy1 - 0.42, z_floor + 0.52), (cx1 - 0.02, sy1 - 0.23, z_floor + 0.92), mat_idx=0)
    # Blush pink throw pillow (right corner of sofa, seen in 09.41.29)
    add_box_to_bm(bm, (sx1 - 0.72, sy1 - 0.56, z_floor + 0.54), (sx1 - 0.28, sy1 - 0.36, z_floor + 0.88), mat_idx=1)
    # Draped navy blanket across center-right seat (seen in 09.41.29)
    add_box_to_bm(bm, (sx0 + 1.05, sy0 - 0.04, z_floor + 0.54), (sx0 + 1.85, sy0 + 0.75, z_floor + 0.63), mat_idx=2)
    objs.append(finalize_bmesh_object(
        bm,
        "Furn_Living_Sofa",
        collection,
        [mats["sofa_fabric"], mats["pillow_blush"], mats["blanket_navy"], mats["rug_warm"]],
        bevel_width=0.032,
        bevel_segments=3,
    ))

    # 2. Living room full-height continuous pleated white sheer curtain (smooth sine-wave fabric)
    bm = bmesh.new()
    n_samples = 140
    x_c0, x_c1 = 0.25, 5.75
    z_c0, z_c1 = z_floor + 0.015, z_floor + 2.75
    amp = 0.055
    thick = 0.008
    front_bot, front_top, back_bot, back_top = [], [], [], []
    for i in range(n_samples + 1):
        t = i / n_samples
        x = x_c0 + (x_c1 - x_c0) * t
        y = 0.28 + amp * math.sin(t * 28.0 * 2.0 * math.pi)
        front_bot.append(bm.verts.new((x, y, z_c0)))
        front_top.append(bm.verts.new((x, y, z_c1)))
        back_bot.append(bm.verts.new((x, y + thick, z_c0)))
        back_top.append(bm.verts.new((x, y + thick, z_c1)))
    for i in range(n_samples):
        bm.faces.new([front_bot[i], front_bot[i + 1], front_top[i + 1], front_top[i]])
        bm.faces.new([back_bot[i + 1], back_bot[i], back_top[i], back_top[i + 1]])
        bm.faces.new([front_top[i], front_top[i + 1], back_top[i + 1], back_top[i]])
    objs.append(finalize_bmesh_object(bm, "Furn_Living_Curtain", collection, mats["curtain_sheer"], smooth=True))

    # 3. Living room sideboard/buffet + split AC + 3 wooden frames + keyboard + glowing LED ceiling fixture
    bm = bmesh.new()
    add_box_to_bm(bm, (0.65, 2.72, z_floor + 0.14), (1.95, 3.12, z_floor + 0.86), mat_idx=0)  # white buffet
    for lx in (0.72, 1.88):
        for ly in (2.78, 3.06):
            add_box_to_bm(bm, (lx - 0.02, ly - 0.02, z_floor), (lx + 0.02, ly + 0.02, z_floor + 0.14), mat_idx=1)
    # Split AC indoor unit on right living wall (+X = 5.82)
    add_box_to_bm(bm, (5.58, 1.15, z_floor + 2.26), (5.82, 2.05, z_floor + 2.54), mat_idx=0)
    add_box_to_bm(bm, (5.575, 1.22, z_floor + 2.29), (5.585, 1.98, z_floor + 2.34), mat_idx=2)
    # 3 oak wooden outer frames below AC
    for fy in (1.02, 1.60, 2.18):
        add_box_to_bm(bm, (5.78, fy - 0.24, z_floor + 1.48), (5.82, fy + 0.24, z_floor + 2.14), mat_idx=1)
    # Ceiling recessed glowing LED panel in living room
    add_box_to_bm(bm, (2.82, 1.48, z_floor + 2.768), (3.18, 1.84, z_floor + 2.795), mat_idx=3)
    # Keyboard on stand near left living wall
    add_box_to_bm(bm, (0.24, 0.80, z_floor + 0.72), (0.62, 1.98, z_floor + 0.82), mat_idx=2)
    add_box_to_bm(bm, (0.38, 0.95, z_floor), (0.48, 1.00, z_floor + 0.72), mat_idx=2)
    add_box_to_bm(bm, (0.38, 1.78, z_floor), (0.48, 1.83, z_floor + 0.72), mat_idx=2)
    objs.append(finalize_bmesh_object(bm, "Furn_Living_Extras", collection, [mats["white_wood"], mats["wood_light"], mats["black_metal"], mats["led_warm"]], bevel_width=0.004))

    # 3b. Dedicated UV-mapped Botanical Art Canvases (exact 0..1 UV mapping for crisp prints!)
    for idx, (fy, mat_key) in enumerate([(1.02, "art_branches"), (1.60, "art_palm"), (2.18, "art_lavender")]):
        bm_a = bmesh.new()
        uv_layer = bm_a.loops.layers.uv.verify()
        px = 5.774
        v0 = bm_a.verts.new((px, fy + 0.205, z_floor + 1.515))
        v1 = bm_a.verts.new((px, fy - 0.205, z_floor + 1.515))
        v2 = bm_a.verts.new((px, fy - 0.205, z_floor + 2.105))
        v3 = bm_a.verts.new((px, fy + 0.205, z_floor + 2.105))
        face = bm_a.faces.new([v0, v1, v2, v3])
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for loop, uv in zip(face.loops, uvs):
            loop[uv_layer].uv = uv
        mesh_a = bpy.data.meshes.new(f"Furn_Art_Print_{idx+1}")
        bm_a.to_mesh(mesh_a)
        bm_a.free()
        obj_a = bpy.data.objects.new(f"Furn_Art_Print_{idx+1}", mesh_a)
        collection.objects.link(obj_a)
        obj_a.data.materials.append(mats[mat_key])
        objs.append(obj_a)

    # 4. Kitchen counter (black granite sink + curved black faucet + roller blind + kettle/bowl + LED)
    bm = bmesh.new()
    add_box_to_bm(bm, (0.18, 6.80, z_floor + 0.08), (0.75, 9.10, z_floor + 0.86), mat_idx=0)
    add_box_to_bm(bm, (0.18, 6.78, z_floor + 0.86), (0.80, 9.12, z_floor + 0.91), mat_idx=1)
    # Recessed stainless sink bowl + matte black gooseneck faucet
    add_box_to_bm(bm, (0.30, 7.65, z_floor + 0.905), (0.68, 8.22, z_floor + 0.916), mat_idx=2)
    add_cylinder_to_bm(bm, (0.25, 7.93, z_floor + 0.91), (0.25, 7.93, z_floor + 1.24), radius=0.014, segments=10, mat_idx=1)
    add_cylinder_to_bm(bm, (0.25, 7.93, z_floor + 1.24), (0.42, 7.93, z_floor + 1.24), radius=0.012, segments=10, mat_idx=1)
    add_cylinder_to_bm(bm, (0.42, 7.93, z_floor + 1.24), (0.42, 7.93, z_floor + 1.14), radius=0.011, segments=10, mat_idx=1)
    # Roller shade valence bar + warm accent LED strip underneath
    add_box_to_bm(bm, (0.19, 7.05, z_floor + 2.08), (0.28, 8.75, z_floor + 2.16), mat_idx=0)
    add_box_to_bm(bm, (0.20, 7.12, z_floor + 2.068), (0.25, 8.68, z_floor + 2.08), mat_idx=4)
    # 4-burner stove
    add_box_to_bm(bm, (0.22, 5.95, z_floor + 0.04), (0.82, 6.65, z_floor + 0.86), mat_idx=0)
    add_box_to_bm(bm, (0.22, 5.95, z_floor + 0.86), (0.82, 6.65, z_floor + 0.90), mat_idx=2)
    add_box_to_bm(bm, (0.22, 5.95, z_floor + 0.30), (0.83, 6.65, z_floor + 0.78), mat_idx=1)
    # White Brastemp refrigerator
    add_box_to_bm(bm, (0.92, 5.82, z_floor + 0.04), (1.62, 6.52, z_floor + 1.80), mat_idx=0)
    add_box_to_bm(bm, (1.58, 6.50, z_floor + 1.25), (1.63, 6.53, z_floor + 1.72), mat_idx=1)
    # Tall white pantry cabinet
    add_box_to_bm(bm, (2.56, 7.50, z_floor + 0.04), (3.06, 9.10, z_floor + 2.02), mat_idx=0)
    # Dining table + kettle + chairs
    add_box_to_bm(bm, (1.85, 9.35, z_floor + 0.74), (2.95, 10.15, z_floor + 0.78), mat_idx=0)
    add_box_to_bm(bm, (2.28, 9.65, z_floor), (2.52, 9.85, z_floor + 0.74), mat_idx=3)
    add_cylinder_to_bm(bm, (2.22, 9.75, z_floor + 0.78), (2.22, 9.75, z_floor + 0.96), radius=0.075, segments=14, mat_idx=0)  # electric kettle
    add_cylinder_to_bm(bm, (2.58, 9.80, z_floor + 0.78), (2.58, 9.80, z_floor + 0.86), radius=0.14, segments=14, mat_idx=2)   # fruit bowl
    for cx in (2.05, 2.65):
        add_box_to_bm(bm, (cx - 0.22, 8.88, z_floor + 0.44), (cx + 0.22, 9.32, z_floor + 0.48), mat_idx=1)
        add_box_to_bm(bm, (cx - 0.22, 8.88, z_floor + 0.48), (cx + 0.22, 8.94, z_floor + 0.84), mat_idx=1)
        add_box_to_bm(bm, (cx - 0.20, 8.90, z_floor), (cx - 0.15, 8.95, z_floor + 0.44), mat_idx=1)
        add_box_to_bm(bm, (cx + 0.15, 8.90, z_floor), (cx + 0.20, 8.95, z_floor + 0.44), mat_idx=1)
    objs.append(finalize_bmesh_object(bm, "Furn_Kitchen_Pack", collection, [mats["white_wood"], mats["black_granite"], mats["stainless"], mats["wood_light"], mats["led_warm"]], bevel_width=0.004))

    # 5. Bathroom fixtures
    bm = bmesh.new()
    add_box_to_bm(bm, (1.06, 4.30, z_floor + 0.02), (1.08, 5.55, z_floor + 1.98), mat_idx=1)
    add_box_to_bm(bm, (1.04, 4.30, z_floor + 1.95), (1.10, 5.55, z_floor + 2.02), mat_idx=2)
    add_box_to_bm(bm, (0.22, 3.66, z_floor), (0.44, 4.04, z_floor + 0.78), mat_idx=0)
    add_box_to_bm(bm, (0.44, 3.68, z_floor), (0.76, 4.02, z_floor + 0.42), mat_idx=0)
    add_box_to_bm(bm, (1.20, 3.46, z_floor + 0.45), (1.85, 3.92, z_floor + 0.86), mat_idx=0)
    objs.append(finalize_bmesh_object(bm, "Furn_Bathroom_Pack", collection, [mats["white_wood"], mats["glass_smoked"], mats["black_metal"]], bevel_width=0.005))

    # 6. Bedrooms
    bm = bmesh.new()
    add_box_to_bm(bm, (4.30, 3.50, z_floor + 0.06), (5.75, 4.45, z_floor + 0.48), mat_idx=1)
    add_box_to_bm(bm, (4.70, 5.85, z_floor + 0.04), (5.78, 6.62, z_floor + 0.92), mat_idx=0)
    add_box_to_bm(bm, (4.68, 5.83, z_floor + 0.92), (5.80, 6.64, z_floor + 0.95), mat_idx=2)
    add_box_to_bm(bm, (4.10, 8.75, z_floor + 0.06), (5.75, 10.35, z_floor + 0.56), mat_idx=1)
    add_box_to_bm(bm, (3.32, 8.30, z_floor + 0.02), (3.88, 10.30, z_floor + 2.25), mat_idx=0)
    add_box_to_bm(bm, (5.58, 7.45, z_floor + 2.22), (5.82, 8.30, z_floor + 2.50), mat_idx=0)
    objs.append(finalize_bmesh_object(bm, "Furn_Bedrooms_Pack", collection, [mats["white_wood"], mats["bed_linen"], mats["wood_light"]], bevel_width=0.01))

    # 7. Rear Covered Laundry Area + Outdoor Backyard Table & Full Chairs
    bm = bmesh.new()
    add_box_to_bm(bm, (2.30, 10.68, z_floor + 0.02), (2.96, 11.32, z_floor + 0.98), mat_idx=0)
    add_box_to_bm(bm, (2.34, 10.72, z_floor + 0.98), (2.92, 11.24, z_floor + 1.00), mat_idx=1)
    add_box_to_bm(bm, (1.45, 10.68, z_floor + 0.02), (2.15, 11.28, z_floor + 0.90), mat_idx=0)
    tx, ty = 2.00, 14.30
    z_yd = z_floor - 0.03
    add_box_to_bm(bm, (tx - 0.55, ty - 0.45, z_yd + 0.72), (tx + 0.55, ty + 0.45, z_yd + 0.76), mat_idx=1)
    for lx in (tx - 0.48, tx + 0.48):
        for ly in (ty - 0.38, ty + 0.38):
            add_box_to_bm(bm, (lx - 0.025, ly - 0.025, z_yd), (lx + 0.025, ly + 0.025, z_yd + 0.72), mat_idx=1)
    for cx, back_x in ((tx - 0.80, tx - 1.00), (tx + 0.80, tx + 1.00)):
        add_box_to_bm(bm, (cx - 0.22, ty - 0.22, z_yd + 0.42), (cx + 0.22, ty + 0.22, z_yd + 0.46), mat_idx=1)
        bx0, bx1 = min(back_x, back_x + (0.04 if back_x < cx else -0.04)), max(back_x, back_x + (0.04 if back_x < cx else -0.04))
        add_box_to_bm(bm, (bx0, ty - 0.22, z_yd + 0.46), (bx1, ty + 0.22, z_yd + 0.84), mat_idx=1)
        for lx in (cx - 0.20, cx + 0.16):
            for ly in (ty - 0.20, ty + 0.16):
                add_box_to_bm(bm, (lx, ly, z_yd), (lx + 0.04, ly + 0.04, z_yd + 0.42), mat_idx=1)
    objs.append(finalize_bmesh_object(bm, "Furn_Laundry_Yard_Pack", collection, [mats["white_wood"], mats["black_metal"]], bevel_width=0.005))

    # 8. Organic Sculpted Potted Plants (Right Stairs, Front Balcony Corner, Rear Pergola Corner)
    objs.append(create_organic_potted_plant("Plant_Right_Stairs", (6.24, 0.22, 0.0), 1.05, collection, mats))
    objs.append(create_organic_potted_plant("Plant_Balcony_Corner", (5.48, -0.95, z_floor), 1.15, collection, mats))
    objs.append(create_organic_potted_plant("Plant_Rear_Pergola", (5.42, 12.85, z_floor), 1.25, collection, mats))

    return objs
