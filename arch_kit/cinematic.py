"""
Cinematic Commercial ArchViz Lighting, Blender 4.5 GPU Compositor (Fog Glow / Grade / Optics),
3 Commercial Moods (Daylight Editorial, Golden Hour, Blue Hour Twilight), and MP4 Reel Renderer.
"""

import glob
import json
import math
import os
import shutil
import subprocess
import bpy
from mathutils import Vector

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANIFEST_PATH = os.path.join(WORKSPACE_ROOT, "assets_cc0", "manifest.json")


def _load_hdri_path(mood: str, res: str = "2k"):
    if not os.path.isfile(MANIFEST_PATH):
        return None
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    return manifest.get("hdris", {}).get(mood, {}).get(res)


def setup_cinematic_compositor(scene, glare_strength: float = 0.25, glare_threshold: float = 1.15):
    """Build a Blender 4.5 native commercial ArchViz Compositor stack (Fog Glow + Optics + Grade)."""
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    rl.location = (-600, 0)

    # Selective Fog Glow on bright warm LEDs & sun reflections (Blender 4.5 socket API)
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.location = (-260, 0)
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    if "Threshold" in glare.inputs:
        glare.inputs["Threshold"].default_value = glare_threshold
    if "Strength" in glare.inputs:
        glare.inputs["Strength"].default_value = glare_strength
    if "Size" in glare.inputs:
        glare.inputs["Size"].default_value = 0.72

    # Gentle editorial color polish (Lift/Gamma/Gain on AgX)
    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.location = (40, 0)
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.992, 0.995, 1.004)   # subtle cool cinema shadow depth
    cb.gamma = (1.005, 1.000, 0.994)  # subtle warm midtone richness
    cb.gain = (1.015, 1.008, 0.995)   # crisp warm highlights

    # Ultra-subtle real camera lens dispersion (Blender 4.5 socket API)
    lens = nt.nodes.new("CompositorNodeLensdist")
    lens.location = (320, 0)
    if "Fit" in lens.inputs:
        lens.inputs["Fit"].default_value = True
    if "Distortion" in lens.inputs:
        lens.inputs["Distortion"].default_value = -0.004
    elif "Distort" in lens.inputs:
        lens.inputs["Distort"].default_value = -0.004
    if "Dispersion" in lens.inputs:
        lens.inputs["Dispersion"].default_value = 0.0025

    comp = nt.nodes.new("CompositorNodeComposite")
    comp.location = (600, 0)

    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], lens.inputs["Image"])
    nt.links.new(lens.outputs["Image"], comp.inputs["Image"])


def _clear_lights_in_collection(light_col):
    for obj in list(light_col.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)


def _add_area(col, name, pos, sx, sy, energy, color, rot_euler=(0.0, 0.0, 0.0)):
    ld = bpy.data.lights.new(name=name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx
    ld.size_y = sy
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    lo.location = pos
    lo.rotation_euler = rot_euler
    col.objects.link(lo)
    return lo


def _add_spot(col, name, pos, target, energy, color, spot_deg=68.0, blend=0.45, radius=0.06):
    ld = bpy.data.lights.new(name=name, type="SPOT")
    ld.energy = energy
    ld.color = color
    ld.spot_size = math.radians(spot_deg)
    ld.spot_blend = blend
    ld.shadow_soft_size = radius
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(pos)
    direction = Vector(target) - Vector(pos)
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(lo)
    return lo


def apply_commercial_mood(scene, light_col, mood: str, z_floor: float = 2.35):
    """
    Switch the entire house lighting atmosphere between:
      - 'daylight'    : Bright architectural magazine daylight with real Poly Haven sky HDRI
      - 'golden_hour' : Warm low-angle sunset HDRI + soft accent LEDs
      - 'blue_hour'   : Deep luxury twilight cobalt HDRI + dramatic 2700K facade spots, sconces & glowing interiors!
    """
    _clear_lights_in_collection(light_col)

    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("ArchWorld")
        scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (500, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (240, 0)

    hdri_path = _load_hdri_path(mood, "2k")
    if hdri_path and os.path.isfile(hdri_path):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-680, 0)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-440, 0)
        rot_z = {"daylight": math.radians(135), "golden_hour": math.radians(52), "blue_hour": math.radians(190)}.get(mood, 0.0)
        mp.inputs["Rotation"].default_value = (0.0, 0.0, rot_z)
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.location = (-160, 0)
        env.image = bpy.data.images.load(hdri_path, check_existing=True)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])

        if mood == "blue_hour":
            # Deep rich twilight cobalt sky tone for maximum warm-vs-cool contrast
            hue_tint = nt.nodes.new("ShaderNodeMix")
            hue_tint.data_type = "RGBA"
            hue_tint.blend_type = "MULTIPLY"
            hue_tint.location = (60, 0)
            hue_tint.inputs["Factor"].default_value = 0.72
            hue_tint.inputs["B"].default_value = (0.18, 0.30, 0.62, 1.0)
            nt.links.new(env.outputs["Color"], hue_tint.inputs["A"])
            nt.links.new(hue_tint.outputs["Result"], bg.inputs["Color"])
            bg.inputs["Strength"].default_value = 0.42
        elif mood == "golden_hour":
            bg.inputs["Strength"].default_value = 0.95
            nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        else:
            bg.inputs["Strength"].default_value = 1.05
            nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(10.0 if mood == "golden_hour" else 42.0)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.55

    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Warm & editorial color temperatures
    warm_2800k = (1.0, 0.78, 0.48)
    warm_3200k = (1.0, 0.87, 0.68)
    neutral_4000k = (1.0, 0.96, 0.90)

    # Mood-specific exposure, emissive LED strength, and physical lights
    led_mat = bpy.data.materials.get("MAT_LED_Warm")
    if mood == "blue_hour":
        scene.view_settings.exposure = -0.10
        int_scale = 2.6
        spot_power = 420.0
        sconce_power = 150.0
        pergola_power = 220.0
        if led_mat and "Emission Strength" in led_mat.node_tree.nodes["Principled BSDF"].inputs:
            led_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 32.0
        setup_cinematic_compositor(scene, glare_strength=0.38, glare_threshold=0.95)
    elif mood == "golden_hour":
        scene.view_settings.exposure = -0.35
        int_scale = 1.65
        spot_power = 260.0
        sconce_power = 95.0
        pergola_power = 140.0
        if led_mat and "Emission Strength" in led_mat.node_tree.nodes["Principled BSDF"].inputs:
            led_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 20.0
        setup_cinematic_compositor(scene, glare_strength=0.22, glare_threshold=1.25)
    else:  # daylight
        scene.view_settings.exposure = -0.25
        int_scale = 1.25
        spot_power = 80.0
        sconce_power = 25.0
        pergola_power = 50.0
        if led_mat and "Emission Strength" in led_mat.node_tree.nodes["Principled BSDF"].inputs:
            led_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 8.0
        setup_cinematic_compositor(scene, glare_strength=0.14, glare_threshold=1.60)

    # 1. Three physical front soffit LED spotlights (dramatic light cones on front balcony!)
    for idx, frac in enumerate((0.22, 0.50, 0.78)):
        lx = 6.0 * frac
        _add_spot(
            light_col,
            f"LGT_Soffit_Spot_{idx+1}",
            (lx, -0.45, 5.05),
            (lx, -0.25, 2.35),
            energy=spot_power,
            color=warm_2800k,
            spot_deg=66.0,
            blend=0.52,
            radius=0.05,
        )

    # 2. Architectural dual-beam exterior wall sconces (up/down wash on facade & stairs!)
    sconce_positions = [
        ("Sconce_Entry", (-0.08, 1.40, 3.85), (-0.08, 1.40, 2.35)),
        ("Sconce_Ramp", (-0.08, 5.80, 3.85), (-0.08, 5.80, 2.35)),
        ("Sconce_RightStairs", (6.10, 2.30, 2.25), (6.10, 2.30, 0.80)),
        ("Sconce_BalconyLeft", (0.65, -0.08, 3.85), (0.65, -0.08, 2.35)),
        ("Sconce_BalconyRight", (5.35, -0.08, 3.85), (5.35, -0.08, 2.35)),
    ]
    for sname, spos, stgt in sconce_positions:
        _add_spot(light_col, f"LGT_{sname}_Down", spos, stgt, energy=sconce_power, color=warm_2800k, spot_deg=72.0, blend=0.55)
        up_tgt = (spos[0], spos[1], spos[2] + 1.5)
        _add_spot(light_col, f"LGT_{sname}_Up", spos, up_tgt, energy=sconce_power * 0.65, color=warm_2800k, spot_deg=68.0, blend=0.60)

    # 3. Rear Pergola Warm Gourmet Downlights (makes rear terrace glow!)
    for px in (1.50, 3.00, 4.50):
        _add_spot(
            light_col,
            f"LGT_Pergola_Spot_{px:.1f}",
            (px, 12.0, 4.62),
            (px, 12.0, 2.35),
            energy=pergola_power,
            color=warm_2800k,
            spot_deg=82.0,
            blend=0.55,
            radius=0.08,
        )

    # 4. Warm Interior Room Lights (visible glowing through glass in Blue Hour & bright for interiors!)
    room_col = warm_3200k if mood == "blue_hour" else neutral_4000k
    _add_area(light_col, "LGT_Living_Ceiling", (3.0, 1.65, z_floor + 2.74), 1.4, 1.4, 140.0 * int_scale, room_col)
    _add_area(light_col, "LGT_Corridor", (2.65, 5.20, z_floor + 2.74), 0.5, 1.4, 55.0 * int_scale, room_col)
    _add_area(light_col, "LGT_Kitchen_Ceiling", (1.65, 8.20, z_floor + 2.74), 1.1, 1.4, 145.0 * int_scale, room_col)
    _add_area(light_col, "LGT_Kitchen_UnderCounter", (0.50, 7.95, z_floor + 1.35), 0.25, 1.8, 35.0 * int_scale, warm_2800k)
    _add_area(light_col, "LGT_Bathroom", (1.05, 4.45, z_floor + 2.74), 0.5, 0.5, 55.0 * int_scale, neutral_4000k)
    _add_area(light_col, "LGT_Bedroom1", (4.55, 5.05, z_floor + 2.74), 0.9, 0.9, 95.0 * int_scale, warm_3200k)
    _add_area(light_col, "LGT_Bedroom2", (4.55, 8.65, z_floor + 2.74), 1.0, 1.0, 105.0 * int_scale, warm_3200k)
    _add_area(light_col, "LGT_Garage", (1.85, 2.20, 2.12), 1.6, 1.6, 110.0 * int_scale, warm_3200k)


def set_camera_dof(cam_obj, focus_target, fstop: float = 4.0, enable: bool = True):
    cam_obj.data.dof.use_dof = enable
    if enable:
        dist = (Vector(focus_target) - cam_obj.location).length
        cam_obj.data.dof.focus_distance = max(0.5, dist)
        cam_obj.data.dof.aperture_fstop = fstop


def _find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_glob = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe")
    matches = glob.glob(winget_glob)
    return matches[0] if matches else None


def render_cinematic_reel_mp4(
    scene,
    cam_col,
    out_mp4_path: str,
    p_start,
    p_end,
    t_start,
    t_end,
    num_frames: int = 60,
    fps: int = 24,
    res_x: int = 1280,
    res_y: int = 720,
    samples: int = 24,
):
    """Render a smooth cinematic drone/gimbal sweep on RTX 3060 OptiX and encode H.264 MP4."""
    frames_dir = os.path.join(os.path.dirname(out_mp4_path), "_reel_frames")
    os.makedirs(frames_dir, exist_ok=True)

    cam_data = bpy.data.cameras.new("Cam_Cinematic_Reel")
    cam_data.lens = 20.0
    cam_data.shift_y = 0.11
    cam_obj = bpy.data.objects.new("Cam_Cinematic_Reel", cam_data)
    cam_col.objects.link(cam_obj)

    orig_x, orig_y, orig_samples = scene.render.resolution_x, scene.render.resolution_y, scene.cycles.samples
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.cycles.samples = samples
    scene.camera = cam_obj

    v_p0, v_p1 = Vector(p_start), Vector(p_end)
    v_t0, v_t1 = Vector(t_start), Vector(t_end)

    print(f"[cinematic] Rendering {num_frames}-frame cinematic reel ({res_x}x{res_y} @ {samples}spp OptiX)...")
    for i in range(num_frames):
        u = i / max(1, num_frames - 1)
        # Smooth cubic ease-in-out
        ease = u * u * (3.0 - 2.0 * u)
        pos = v_p0.lerp(v_p1, ease)
        # Gentle subtle gimbal arc outward for cinematic parallax
        pos.y -= math.sin(ease * math.pi) * 0.55
        tgt = v_t0.lerp(v_t1, ease)

        cam_obj.location = pos
        horiz = Vector((tgt.x - pos.x, tgt.y - pos.y, 0.0))
        if horiz.length > 1e-4:
            cam_obj.rotation_euler = horiz.to_track_quat("-Z", "Y").to_euler()

        scene.render.filepath = os.path.join(frames_dir, f"frame_{i:04d}.png")
        bpy.ops.render.render(write_still=True)

    # Restore scene render settings
    scene.render.resolution_x = orig_x
    scene.render.resolution_y = orig_y
    scene.cycles.samples = orig_samples

    ffmpeg = _find_ffmpeg()
    if ffmpeg:
        cmd = [
            ffmpeg, "-y",
            "-framerate", str(fps),
            "-i", os.path.join(frames_dir, "frame_%04d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-movflags", "+faststart",
            out_mp4_path,
        ]
        print(f"[cinematic] Encoding H.264 MP4 Reel -> {out_mp4_path}")
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        print(f"[cinematic] Saved Reel MP4: {out_mp4_path}")
    else:
        print("[cinematic] WARNING: FFmpeg not found; PNG frames left in _reel_frames")
    return out_mp4_path, frames_dir
