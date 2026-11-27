# Cinematic ArchViz & Commercial Realism Reference (v2)

## 1. Real Scanned PBR Textures & HDRIs (Zero Cost, CC0)
Use `arch_kit/assets_cc0.py` (`python -m arch_kit.assets_cc0`) to populate `assets_cc0/` via Poly Haven REST API:
- **HDRIs (`1k` for Three.js WebGL + `2k` for Blender Cycles):**
  - `daylight`: `kloofendal_48d_partly_cloudy_puresky`
  - `golden_hour`: `qwantani_sunset_puresky`
  - `blue_hour`: `kloppenheim_02_puresky` (tinted deep twilight cobalt)
- **2K PBR Textures:** `stucco` (`plastered_wall_02`), `concrete` (`concrete_floor_worn_001`), `roof_tile` (`clay_roof_tiles`), `wood_oak` (`oak_veneer_01`), `sofa_fabric` (`fabric_pattern_07`), plus bespoke 2K seamless `calacatta_tile` (0.60x0.60m porcelain) & 3 `botanical_prints`.
- **Dual-Engine Guarantee:** Using real image texture maps (`ImageTexture` -> `Principled BSDF`) ensures the **exact same PBR textures** render photorealistically in Cycles OptiX AND pack natively into `.glb` for Three.js!

## 2. Hero Modeling Details That Sell Commercial Realism
- **3D Roof Tiles:** Generate corrugated cylindrical clay ribs along both slopes + semicircular ridge cap (`cumeeira`) + metallic side gutters (`calhas`).
- **Architectural Lighting Fixtures:** Physical recessed LED soffit spotlights (`2800K`) + dual-beam exterior wall sconces (`arandelas`) + pergola downlights + kitchen under-cabinet LED strip.
- **Organic Staging & Context:** Tapered ceramic planters with multi-branch organic foliage (`Subsurface Weight = 0.35`), throw pillows & folded blanket on sofa, real UV-mapped artwork in picture frames, and distant neighboring houses/trees behind boundary walls to close the horizon.

## 3. Blender 4.5 Native Compositor Stack (`arch_kit/cinematic.py`)
Blender 4.5 uses node input sockets on Glare & Lens Distortion:
- `CompositorNodeGlare` (`FOG_GLOW`): set `inputs["Threshold"]`, `inputs["Strength"]`, `inputs["Size"]`.
- `CompositorNodeColorBalance` (`LIFT_GAMMA_GAIN`): subtle cool shadows, warm highlights on `AgX`.
- `CompositorNodeLensdist`: set `inputs["Fit"] = True`, `inputs["Distortion"] = -0.004`, `inputs["Dispersion"] = 0.0025`.

## 4. Three.js Commercial WebGL Upgrade
- Load `1k.hdr` via `RGBELoader` + `PMREMGenerator` for `scene.environment` & `scene.background`.
- Use `EffectComposer` -> `RenderPass` -> `UnrealBloomPass` (selective threshold `0.78–0.92`) -> `OutputPass`.
- Expose 1-click **Daylight / Golden Hour / Blue Hour** switcher controlling HDRI + physical Three.js fixture lights + LED `emissiveIntensity`.
