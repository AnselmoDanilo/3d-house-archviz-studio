"""Low-level BMesh architectural geometry primitives with real-world metric UVs."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix


def get_or_create_collection(name: str, parent=None):
    """Return an existing Blender collection or create and link a new one."""
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        if parent is None:
            bpy.context.scene.collection.children.link(col)
        else:
            parent.children.link(col)
    return col


def apply_metric_box_uvs(bm: bmesh.types.BMesh, uv_scale: float = 1.0):
    """Project real-world metric box UVs (1 UV unit = 1 meter * uv_scale)."""
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)


def finalize_bmesh_object(
    bm: bmesh.types.BMesh,
    name: str,
    collection,
    material=None,
    uv_scale: float = 1.0,
    bevel_width: float = 0.0,
    bevel_segments: int = 2,
    smooth: bool = False,
):
    """Recalculate normals, project metric UVs, create Mesh/Object, and optionally bevel."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    apply_metric_box_uvs(bm, uv_scale=uv_scale)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.scale = (1.0, 1.0, 1.0)

    if material is not None:
        if isinstance(material, (list, tuple)):
            for mat in material:
                obj.data.materials.append(mat)
        else:
            obj.data.materials.append(material)

    if bevel_width > 0.0:
        mod = obj.modifiers.new(name="MicroBevel", type="BEVEL")
        mod.width = bevel_width
        mod.segments = bevel_segments
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(30.0)
        mod.harden_normals = False

    return obj


def add_box_to_bm(bm: bmesh.types.BMesh, p_min, p_max, mat_idx: int = 0):
    """Append an axis-aligned solid box from p_min=(x0,y0,z0) to p_max=(x1,y1,z1)."""
    x0, y0, z0 = p_min
    x1, y1, z1 = p_max
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        return []
    verts = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    face_indices = [
        (0, 3, 2, 1),  # bottom
        (4, 5, 6, 7),  # top
        (0, 1, 5, 4),  # front (-Y)
        (2, 3, 7, 6),  # back (+Y)
        (0, 4, 7, 3),  # left (-X)
        (1, 2, 6, 5),  # right (+X)
    ]
    faces = []
    for idx in face_indices:
        f = bm.faces.new([verts[i] for i in idx])
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_oriented_box_to_bm(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    thickness: float,
    z_bottom: float,
    z_top: float,
    mat_idx: int = 0,
):
    """Append a vertical box aligned from 2D point p0 to p1 with given thickness and height."""
    d = Vector((p1.x - p0.x, p1.y - p0.y, 0.0))
    length = d.length
    if length < 1e-5 or z_top <= z_bottom:
        return []
    u = d / length
    n = Vector((-u.y, u.x, 0.0)) * (thickness * 0.5)

    c0 = Vector((p0.x, p0.y, z_bottom)) - n
    c1 = Vector((p1.x, p1.y, z_bottom)) - n
    c2 = Vector((p1.x, p1.y, z_bottom)) + n
    c3 = Vector((p0.x, p0.y, z_bottom)) + n

    dz = Vector((0.0, 0.0, z_top - z_bottom))
    verts = [bm.verts.new(c) for c in (c0, c1, c2, c3, c0 + dz, c1 + dz, c2 + dz, c3 + dz)]
    face_indices = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (2, 3, 7, 6),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
    ]
    faces = []
    for idx in face_indices:
        f = bm.faces.new([verts[i] for i in idx])
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_prism_to_bm(bm: bmesh.types.BMesh, pts_2d, z_bottom: float, z_top: float, mat_idx: int = 0):
    """Extrude a 2D polygon [(x,y), ...] vertically from z_bottom to z_top."""
    if len(pts_2d) < 3 or z_top <= z_bottom:
        return []
    # Ensure counter-clockwise winding in XY
    area2 = 0.0
    for i in range(len(pts_2d)):
        x0, y0 = pts_2d[i]
        x1, y1 = pts_2d[(i + 1) % len(pts_2d)]
        area2 += (x0 * y1 - x1 * y0)
    pts = list(pts_2d) if area2 >= 0 else list(reversed(pts_2d))

    bot = [bm.verts.new((x, y, z_bottom)) for x, y in pts]
    top = [bm.verts.new((x, y, z_top)) for x, y in pts]

    faces = []
    f_bot = bm.faces.new(list(reversed(bot)))
    f_bot.material_index = mat_idx
    faces.append(f_bot)

    f_top = bm.faces.new(top)
    f_top.material_index = mat_idx
    faces.append(f_top)

    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new([bot[i], bot[j], top[j], top[i]])
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_sloped_quad_slab_to_bm(
    bm: bmesh.types.BMesh,
    top_corners,
    thickness: float,
    mat_idx: int = 0,
):
    """Create a slab/ramp from 4 top 3D corners [p0,p1,p2,p3] extruded vertically down by thickness."""
    p0, p1, p2, p3 = [Vector(p) for p in top_corners]
    dz = Vector((0.0, 0.0, -thickness))
    top = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
    bot = [bm.verts.new(p + dz) for p in (p0, p1, p2, p3)]

    faces = []
    for verts in [
        top,
        list(reversed(bot)),
        [bot[0], bot[1], top[1], top[0]],
        [bot[1], bot[2], top[2], top[1]],
        [bot[2], bot[3], top[3], top[2]],
        [bot[3], bot[0], top[0], top[3]],
    ]:
        f = bm.faces.new(verts)
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_cylinder_to_bm(
    bm: bmesh.types.BMesh,
    p0,
    p1,
    radius: float,
    segments: int = 12,
    mat_idx: int = 0,
):
    """Append a capped cylinder between 3D points p0 and p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-5:
        return []
    z_dir = axis / length
    up = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
    x_dir = up.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring0, ring1 = [], []
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        offset = (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * radius
        ring0.append(bm.verts.new(v0 + offset))
        ring1.append(bm.verts.new(v1 + offset))

    faces = []
    f0 = bm.faces.new(list(reversed(ring0)))
    f0.material_index = mat_idx
    faces.append(f0)
    f1 = bm.faces.new(ring1)
    f1.material_index = mat_idx
    faces.append(f1)
    for i in range(segments):
        j = (i + 1) % segments
        f = bm.faces.new([ring0[i], ring0[j], ring1[j], ring1[i]])
        f.material_index = mat_idx
        faces.append(f)
    return faces


def create_box(
    name: str,
    p_min,
    p_max,
    collection,
    material=None,
    uv_scale: float = 1.0,
    bevel_width: float = 0.003,
):
    """Create a standalone Blender mesh object box with metric UVs and optional micro-bevel."""
    bm = bmesh.new()
    add_box_to_bm(bm, p_min, p_max)
    return finalize_bmesh_object(
        bm,
        name=name,
        collection=collection,
        material=material,
        uv_scale=uv_scale,
        bevel_width=bevel_width,
    )


def create_segmented_wall(
    name: str,
    start_2d,
    end_2d,
    z_base: float,
    height: float,
    thickness: float,
    openings,
    collection,
    material=None,
    bevel_width: float = 0.002,
):
    """
    Build an architectural wall from start_2d to end_2d with exact rectangular openings
    (doors/windows) using clean segmented piers, sills, and lintels (zero boolean artifacts).

    Each opening dict: {"offset": dist_from_start_to_left_edge, "width": w, "sill": z_rel, "height": h}
    """
    p0 = Vector((start_2d[0], start_2d[1], 0.0))
    p1 = Vector((end_2d[0], end_2d[1], 0.0))
    d = p1 - p0
    total_len = d.length
    if total_len < 1e-4:
        return None
    u = d / total_len

    # Sort and clamp openings along the wall length
    ops = sorted(openings or [], key=lambda o: o["offset"])
    bm = bmesh.new()
    cursor = 0.0

    for op in ops:
        o_start = max(cursor, float(op["offset"]))
        o_end = min(total_len, o_start + float(op["width"]))
        sill = max(0.0, float(op.get("sill", 0.0)))
        o_top = min(height, sill + float(op["height"]))

        # Solid pier before opening
        if o_start - cursor > 1e-4:
            add_oriented_box_to_bm(
                bm, p0 + u * cursor, p0 + u * o_start, thickness, z_base, z_base + height
            )

        # Sill below opening
        if sill > 1e-4 and o_end - o_start > 1e-4:
            add_oriented_box_to_bm(
                bm, p0 + u * o_start, p0 + u * o_end, thickness, z_base, z_base + sill
            )

        # Lintel above opening
        if height - o_top > 1e-4 and o_end - o_start > 1e-4:
            add_oriented_box_to_bm(
                bm, p0 + u * o_start, p0 + u * o_end, thickness, z_base + o_top, z_base + height
            )

        cursor = max(cursor, o_end)

    # Trailing solid pier
    if total_len - cursor > 1e-4:
        add_oriented_box_to_bm(
            bm, p0 + u * cursor, p0 + u * total_len, thickness, z_base, z_base + height
        )

    return finalize_bmesh_object(
        bm,
        name=name,
        collection=collection,
        material=material,
        uv_scale=1.0,
        bevel_width=bevel_width,
    )
