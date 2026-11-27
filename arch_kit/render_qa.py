"""Cycles OptiX RTX GPU setup, 2-point architectural cameras, QA rendering, and glTF export."""

import math
import os
import bpy
from mathutils import Vector


def setup_cycles_optix(scene, samples: int = 64, res_x: int = 1280, res_y: int = 800):
    """Configure Cycles on NVIDIA OptiX GPU with OpenImageDenoise and AgX color management."""
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 8

    # Enable OPTIX GPU (fallback to CUDA/CPU gracefully)
    prefs = bpy.context.preferences.addons["cycles"].preferences
    gpu_ready = False
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            for d in prefs.devices:
                if d.type == backend:
                    d.use = True
                    gpu_ready = True
                elif d.type == "CPU":
                    d.use = False
            if gpu_ready:
                scene.cycles.device = "GPU"
                print(f"[render_qa] Cycles GPU enabled: {backend}")
                break
        except Exception:
            continue
    if not gpu_ready:
        scene.cycles.device = "CPU"
        print("[render_qa] Cycles fallback to CPU")

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX modern architectural color management
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.48


def setup_architectural_lighting(scene, light_col, z_floor: float):
    """Configure realistic physical Nishita Sky daylight + warm interior fill lights."""
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("ArchWorld")
        scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (400, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (150, 0)
    bg.inputs["Strength"].default_value = 0.55

    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.location = (-180, 0)
    sky.sky_type = "NISHITA"
    sky.sun_disc = True
    sky.sun_size = math.radians(2.2)  # slightly soft sun like partly cloudy day
    sky.sun_intensity = 0.65
    sky.sun_elevation = math.radians(42.0)
    sky.sun_rotation = math.radians(215.0)  # front-left/side natural daylight
    sky.air_density = 1.4
    sky.dust_density = 1.6
    sky.ozone_density = 1.2

    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Warm interior ceiling LED panel area lights so rooms are bright & realistic
    interior_lights = [
        ("Light_Living", (3.0, 1.65, z_floor + 2.74), 1.2, 1.2, 110.0, (1.0, 0.96, 0.90)),
        ("Light_Corridor", (2.65, 5.20, z_floor + 2.74), 0.5, 1.2, 45.0, (1.0, 0.97, 0.92)),
        ("Light_Kitchen", (1.65, 8.20, z_floor + 2.74), 1.0, 1.2, 110.0, (1.0, 0.98, 0.95)),
        ("Light_Bathroom", (1.05, 4.45, z_floor + 2.74), 0.5, 0.5, 45.0, (1.0, 0.98, 0.95)),
        ("Light_Bedroom1", (4.55, 5.05, z_floor + 2.74), 0.8, 0.8, 80.0, (1.0, 0.95, 0.88)),
        ("Light_Bedroom2", (4.55, 8.65, z_floor + 2.74), 0.9, 0.9, 85.0, (1.0, 0.95, 0.88)),
        ("Light_Garage", (1.90, 2.20, 2.10), 1.4, 1.4, 65.0, (0.95, 0.97, 1.0)),
    ]
    for name, pos, sx, sy, energy, color in interior_lights:
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = pos
        lo.rotation_euler = (0.0, 0.0, 0.0)  # points straight down (-Z)
        light_col.objects.link(lo)


def create_arch_camera(
    name: str,
    location,
    target,
    collection,
    lens: float = 24.0,
    level_vertical: bool = True,
    shift_y: float = 0.0,
    ortho: bool = False,
    ortho_scale: float = 16.0,
):
    """Create a 2-point architectural perspective (or orthographic) camera aiming at target."""
    cam_data = bpy.data.cameras.new(name)
    if ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
        cam_data.shift_y = shift_y
    cam_data.clip_start = 0.05
    cam_data.clip_end = 250.0

    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(location)
    direction = Vector(target) - Vector(location)
    if level_vertical and not ortho:
        horiz = Vector((direction.x, direction.y, 0.0))
        if horiz.length > 1e-4:
            rot_quat = horiz.to_track_quat("-Z", "Y")
            cam_obj.rotation_euler = rot_quat.to_euler()
    else:
        rot_quat = direction.to_track_quat("-Z", "Y")
        cam_obj.rotation_euler = rot_quat.to_euler()

    collection.objects.link(cam_obj)
    return cam_obj


def render_qa_suite(scene, cameras, output_dir: str, roof_collection=None):
    """Render every camera in `cameras` list [(cam_obj, filename, hide_roof_bool)]."""
    os.makedirs(output_dir, exist_ok=True)
    rendered = []
    for cam_obj, filename, hide_roof in cameras:
        if roof_collection is not None:
            roof_collection.hide_render = hide_roof
            for obj in roof_collection.objects:
                obj.hide_render = hide_roof
        scene.camera = cam_obj
        out_path = os.path.join(output_dir, filename)
        scene.render.filepath = out_path
        print(f"[render_qa] Rendering {filename} (hide_roof={hide_roof})...")
        bpy.ops.render.render(write_still=True)
        rendered.append(out_path)
    if roof_collection is not None:
        roof_collection.hide_render = False
        for obj in roof_collection.objects:
            obj.hide_render = False
    return rendered


def export_deliverables(blend_path: str, glb_path: str):
    """Save .blend source and export glTF 2.0 (.glb) for interactive Three.js viewing."""
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[render_qa] Saved Blender file: {blend_path}")

    # Export clean GLB with modifiers applied, UVs & PBR materials preserved
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_apply=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_yup=True,
    )
    print(f"[render_qa] Exported glTF GLB: {glb_path}")
