"""
Cinematic PBR Architectural Material Library v2.
Uses real scanned 2K CC0 PBR image textures (Poly Haven + bespoke 2K Calacatta & Botanical Art)
so materials look photorealistic in Blender Cycles OptiX AND export natively inside glTF (.glb)
for Three.js WebGL!
"""

import json
import os
import bpy

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANIFEST_PATH = os.path.join(WORKSPACE_ROOT, "assets_cc0", "manifest.json")


def _load_manifest():
    if os.path.isfile(MANIFEST_PATH):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"hdris": {}, "textures": {}, "art": {}}


def _load_image(path: str, colorspace: str = "sRGB"):
    if not path or not os.path.isfile(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def _new_material(name: str):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
    nt = mat.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (720, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (360, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def _build_pbr_image_material(
    name: str,
    tex_entry: dict,
    uv_scale: float = 0.5,
    tint_rgb=None,
    tint_factor: float = 0.0,
    rough_mult: float = 1.0,
    normal_strength: float = 0.65,
    coat_weight: float = 0.0,
    ao_dirt_strength: float = 0.0,
    fallback_rgb=(0.5, 0.5, 0.5),
    fallback_rough: float = 0.65,
):
    """Build a Cycles + glTF-compatible PBR material from real scanned image maps."""
    mat, nt, bsdf, out = _new_material(name)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-950, 0)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-740, 0)
    mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    # Base Color (Diffuse + optional Tint + optional AO contact dirt for Cycles)
    diff_img = _load_image(tex_entry.get("diffuse"), "sRGB") if tex_entry else None
    color_socket = None
    if diff_img:
        tex_d = nt.nodes.new("ShaderNodeTexImage")
        tex_d.image = diff_img
        tex_d.location = (-460, 260)
        nt.links.new(mapping.outputs["Vector"], tex_d.inputs["Vector"])
        color_socket = tex_d.outputs["Color"]

        if tint_rgb is not None and tint_factor > 0.0:
            mix_t = nt.nodes.new("ShaderNodeMix")
            mix_t.data_type = "RGBA"
            mix_t.blend_type = "MIX"
            mix_t.location = (-140, 260)
            mix_t.inputs["Factor"].default_value = tint_factor
            mix_t.inputs["B"].default_value = (*tint_rgb, 1.0)
            nt.links.new(color_socket, mix_t.inputs["A"])
            color_socket = mix_t.outputs["Result"]
    else:
        bsdf.inputs["Base Color"].default_value = (*(tint_rgb or fallback_rgb), 1.0)

    if color_socket is not None:
        if ao_dirt_strength > 0.0:
            # Physical contact grime/occlusion in crevices & ground junctions (Cycles)
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao.samples = 8
            ao.inputs["Distance"].default_value = 0.42
            ao.location = (-140, 480)
            nt.links.new(color_socket, ao.inputs["Color"])

            ao_mix = nt.nodes.new("ShaderNodeMix")
            ao_mix.data_type = "RGBA"
            ao_mix.blend_type = "MULTIPLY"
            ao_mix.location = (110, 260)
            ao_mix.inputs["Factor"].default_value = ao_dirt_strength
            nt.links.new(color_socket, ao_mix.inputs["A"])
            nt.links.new(ao.outputs["AO"], ao_mix.inputs["B"])
            nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(color_socket, bsdf.inputs["Base Color"])

    # Roughness
    rough_img = _load_image(tex_entry.get("roughness"), "Non-Color") if tex_entry else None
    if rough_img:
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.image = rough_img
        tex_r.location = (-460, -20)
        nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        if abs(rough_mult - 1.0) > 1e-3:
            math_r = nt.nodes.new("ShaderNodeMath")
            math_r.operation = "MULTIPLY"
            math_r.use_clamp = True
            math_r.location = (-140, -20)
            math_r.inputs[1].default_value = rough_mult
            nt.links.new(tex_r.outputs["Color"], math_r.inputs[0])
            nt.links.new(math_r.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = fallback_rough

    # Normal Map (OpenGL)
    norm_img = _load_image(tex_entry.get("normal"), "Non-Color") if tex_entry else None
    if norm_img:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = norm_img
        tex_n.location = (-460, -320)
        nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-140, -320)
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.06

    return mat


def _build_art_material(name: str, image_path: str):
    mat, nt, bsdf, _ = _new_material(name)
    img = _load_image(image_path, "sRGB")
    if img:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.location = (-200, 120)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.9, 0.89, 0.86, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    return mat


def build_material_library():
    """Create cinematic PBR architectural material library using real CC0 2K textures."""
    manifest = _load_manifest()
    tex = manifest.get("textures", {})
    art = manifest.get("art", {}).get("botanical", [])
    mats = {}

    # 1. Exterior Grey Stucco (real scanned plaster 2K + architectural mid-grey tint + AO contact grime)
    mats["stucco_grey"] = _build_pbr_image_material(
        "MAT_Exterior_Stucco_Grey",
        tex.get("stucco"),
        uv_scale=0.45,
        tint_rgb=(0.40, 0.41, 0.43),
        tint_factor=0.68,
        rough_mult=1.05,
        normal_strength=0.45,
        ao_dirt_strength=0.28,
        fallback_rgb=(0.38, 0.39, 0.40),
        fallback_rough=0.80,
    )

    # 2. Exterior White Fascia / Beiral & Gypsum Ceilings (real micro-plaster grain + warm architectural white)
    mats["white_plaster"] = _build_pbr_image_material(
        "MAT_White_Plaster",
        tex.get("stucco"),
        uv_scale=0.55,
        tint_rgb=(0.86, 0.86, 0.85),
        tint_factor=0.86,
        rough_mult=0.88,
        normal_strength=0.22,
        ao_dirt_strength=0.14,
        fallback_rgb=(0.86, 0.86, 0.85),
        fallback_rough=0.60,
    )

    # 3. Interior Light Grey Paint
    mats["interior_grey"] = _build_pbr_image_material(
        "MAT_Interior_Grey",
        tex.get("stucco"),
        uv_scale=0.65,
        tint_rgb=(0.54, 0.55, 0.56),
        tint_factor=0.82,
        rough_mult=0.92,
        normal_strength=0.18,
        ao_dirt_strength=0.15,
        fallback_rgb=(0.52, 0.53, 0.54),
        fallback_rough=0.68,
    )

    # 4. Boundary Concrete Wall / Muro Cinza Escuro (stronger plaster bump + weathering)
    mats["wall_muro"] = _build_pbr_image_material(
        "MAT_Boundary_Wall_Grey",
        tex.get("stucco"),
        uv_scale=0.38,
        tint_rgb=(0.24, 0.25, 0.26),
        tint_factor=0.65,
        rough_mult=1.10,
        normal_strength=0.72,
        ao_dirt_strength=0.42,
        fallback_rgb=(0.24, 0.25, 0.26),
        fallback_rough=0.86,
    )

    # 5. Weathered Concrete Driveway & Backyard Terrace (real scanned concrete_floor_worn_001 2K!)
    mats["concrete_yard"] = _build_pbr_image_material(
        "MAT_Concrete_Slab",
        tex.get("concrete"),
        uv_scale=0.32,
        tint_rgb=(0.39, 0.37, 0.33),
        tint_factor=0.25,
        rough_mult=1.05,
        normal_strength=0.85,
        ao_dirt_strength=0.38,
        fallback_rgb=(0.35, 0.33, 0.29),
        fallback_rough=0.88,
    )

    # 6. Calacatta Marble Porcelain Tile 60x60cm (real 2K seamless Diffuse + Roughness + Normal!)
    mats["porcelain_marble"] = _build_pbr_image_material(
        "MAT_Porcelain_Calacatta",
        tex.get("calacatta_tile"),
        uv_scale=1.0 / 1.20,  # 2x2 tiles per UV unit -> exact 0.60m x 0.60m tiles!
        tint_rgb=None,
        tint_factor=0.0,
        rough_mult=1.0,
        normal_strength=0.45,
        coat_weight=0.55,
        ao_dirt_strength=0.12,
        fallback_rgb=(0.88, 0.88, 0.87),
        fallback_rough=0.12,
    )

    # 7. Terracotta Ceramic Roof Tiles (real scanned clay_roof_tiles 2K!)
    mats["ceramic_tile"] = _build_pbr_image_material(
        "MAT_Ceramic_Roof_Tile",
        tex.get("roof_tile"),
        uv_scale=0.55,
        tint_rgb=(0.48, 0.19, 0.09),
        tint_factor=0.22,
        rough_mult=0.95,
        normal_strength=0.95,
        ao_dirt_strength=0.30,
        fallback_rgb=(0.46, 0.18, 0.08),
        fallback_rough=0.58,
    )

    # 8. Natural Light Oak Wood (real scanned oak_veneer_01 2K!)
    mats["wood_light"] = _build_pbr_image_material(
        "MAT_Wood_Light",
        tex.get("wood_oak"),
        uv_scale=0.85,
        tint_rgb=(0.56, 0.40, 0.26),
        tint_factor=0.20,
        rough_mult=0.95,
        normal_strength=0.55,
        coat_weight=0.18,
        fallback_rgb=(0.52, 0.37, 0.24),
        fallback_rough=0.45,
    )

    # 9. Sofa Velour / Linen Fabric (real fabric normal + roughness!)
    mats["sofa_fabric"] = _build_pbr_image_material(
        "MAT_Sofa_Fabric",
        tex.get("sofa_fabric"),
        uv_scale=2.2,
        tint_rgb=(0.46, 0.45, 0.44),
        tint_factor=1.0,
        rough_mult=1.0,
        normal_strength=0.45,
        fallback_rgb=(0.46, 0.45, 0.44),
        fallback_rough=0.90,
    )
    if "Sheen Weight" in mats["sofa_fabric"].node_tree.nodes["Principled BSDF"].inputs:
        mats["sofa_fabric"].node_tree.nodes["Principled BSDF"].inputs["Sheen Weight"].default_value = 0.65

    # 10. Accent Fabrics (Throw Pillows, Navy Blanket, Rug)
    for key, mname, rgba in [
        ("pillow_blush", "MAT_Pillow_Blush", (0.64, 0.43, 0.44, 1.0)),
        ("blanket_navy", "MAT_Blanket_Navy", (0.04, 0.07, 0.15, 1.0)),
        ("rug_warm", "MAT_Rug_Warm", (0.62, 0.59, 0.54, 1.0)),
        ("bed_linen", "MAT_Bed_Linen", (0.85, 0.84, 0.82, 1.0)),
    ]:
        mat, _, bsdf, _ = _new_material(mname)
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.90
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.55
        mats[key] = mat

    # 11. Black Granite, Matte Black Metal, Dark Grey Paint, White Wood, Stainless Steel
    mat, _, bsdf, _ = _new_material("MAT_Black_Granite")
    bsdf.inputs["Base Color"].default_value = (0.025, 0.026, 0.029, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.09
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.55
    mats["black_granite"] = mat

    mat, _, bsdf, _ = _new_material("MAT_Black_Metal")
    bsdf.inputs["Base Color"].default_value = (0.032, 0.034, 0.038, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.84
    bsdf.inputs["Roughness"].default_value = 0.30
    mats["black_metal"] = mat

    mat, _, bsdf, _ = _new_material("MAT_Dark_Grey_Paint")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.145, 0.155, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    mats["dark_grey"] = mat

    mat, _, bsdf, _ = _new_material("MAT_White_Wood_Metal")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.87, 0.88, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.26
    mats["white_wood"] = mat

    mat, _, bsdf, _ = _new_material("MAT_Pergola_Roof")
    bsdf.inputs["Base Color"].default_value = (0.055, 0.06, 0.07, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.58
    bsdf.inputs["Roughness"].default_value = 0.24
    mats["pergola_roof"] = mat

    mat, _, bsdf, _ = _new_material("MAT_Stainless_Steel")
    bsdf.inputs["Base Color"].default_value = (0.78, 0.79, 0.80, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Roughness"].default_value = 0.20
    mats["stainless"] = mat

    # 12. Architectural Glass (Cycles Shadow Ray Trick!)
    for key, mname, col, trans_w, shadow_col in [
        ("glass_clear", "MAT_Glass_Clear", (0.93, 0.97, 0.99, 1.0), 0.94, (0.96, 0.98, 0.99, 1.0)),
        ("glass_smoked", "MAT_Glass_Smoked", (0.08, 0.11, 0.14, 1.0), 0.76, (0.72, 0.76, 0.80, 1.0)),
    ]:
        mat, nt, bsdf, out = _new_material(mname)
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["IOR"].default_value = 1.50
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = trans_w
        lp = nt.nodes.new("ShaderNodeLightPath")
        lp.location = (100, 320)
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.location = (320, 220)
        transp.inputs["Color"].default_value = shadow_col
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        mix_sh.location = (540, 120)
        nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
        nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
        mats[key] = mat

    # 13. Translucent Sheer Curtain (lets golden/daylight softly glow through folds!)
    mat, _, bsdf, _ = _new_material("MAT_Curtain_Sheer")
    bsdf.inputs["Base Color"].default_value = (0.93, 0.92, 0.90, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.82
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.32
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.25
    mats["curtain_sheer"] = mat

    # 14. Warm Architectural LED Emissive (triggers Fog Glow in Compositor & Bloom in Three.js!)
    mat, _, bsdf, _ = _new_material("MAT_LED_Warm")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.94, 0.82, 1.0)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.84, 0.56, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 18.0
    mats["led_warm"] = mat

    # 15. Organic Foliage with Subsurface Translucency + Planter Ceramic + Tree Bark
    mat, _, bsdf, _ = _new_material("MAT_Foliage_Green")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.24, 0.07, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.35
    mats["foliage"] = mat

    mat, _, bsdf, _ = _new_material("MAT_Tree_Bark")
    bsdf.inputs["Base Color"].default_value = (0.16, 0.11, 0.08, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    mats["bark"] = mat

    mat, _, bsdf, _ = _new_material("MAT_Ceramic_Pot")
    bsdf.inputs["Base Color"].default_value = (0.84, 0.82, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.32
    mats["ceramic_pot"] = mat

    # 16. Three Botanical Framed Art Prints
    mats["art_lavender"] = _build_art_material("MAT_Art_Lavender", art[0] if len(art) > 0 else "")
    mats["art_palm"] = _build_art_material("MAT_Art_Palm", art[1] if len(art) > 1 else "")
    mats["art_branches"] = _build_art_material("MAT_Art_Branches", art[2] if len(art) > 2 else "")

    return mats
