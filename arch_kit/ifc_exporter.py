"""OpenBIM IFC4 exporter from declarative house_spec.json using IfcOpenShell API."""

import json
import math
import os
import sys
import numpy as np
import ifcopenshell
import ifcopenshell.api


def _placement_matrix(x: float, y: float, z: float, angle_z: float = 0.0):
    c, s = math.cos(angle_z), math.sin(angle_z)
    m = np.eye(4, dtype=float)
    m[0, 0] = c
    m[0, 1] = -s
    m[1, 0] = s
    m[1, 1] = c
    m[0, 3] = x
    m[1, 3] = y
    m[2, 3] = z
    return m


def _create_box_element(model, body, storey, ifc_class, name, p_min, p_max, pset_name=None, props=None):
    x0, y0, z0 = p_min
    x1, y1, z1 = p_max
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if dx <= 1e-4 or dy <= 1e-4 or dz <= 1e-4:
        return None
    elem = ifcopenshell.api.run("root.create_entity", model, ifc_class=ifc_class, name=name)
    profile = model.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=float(dx), YDim=float(dy))
    rep = ifcopenshell.api.run("geometry.add_profile_representation", model, context=body, profile=profile, depth=float(dz))
    ifcopenshell.api.run("geometry.assign_representation", model, product=elem, representation=rep)
    mat = _placement_matrix(x0 + dx * 0.5, y0 + dy * 0.5, z0, 0.0)
    ifcopenshell.api.run("geometry.edit_object_placement", model, product=elem, matrix=mat)
    if ifc_class == "IfcSpace":
        ifcopenshell.api.run("aggregate.assign_object", model, products=[elem], relating_object=storey)
    else:
        ifcopenshell.api.run("spatial.assign_container", model, relating_structure=storey, products=[elem])
    if pset_name and props:
        pset = ifcopenshell.api.run("pset.add_pset", model, product=elem, name=pset_name)
        ifcopenshell.api.run("pset.edit_pset", model, pset=pset, properties=props)
    return elem


def export_house_to_ifc(spec_path: str, out_ifc_path: str):
    """Build a valid IFC4 OpenBIM file from a house_spec.json SSOT."""
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    model = ifcopenshell.api.run("project.create_file", version="IFC4")
    project = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name=spec["project_name"])
    ifcopenshell.api.run("unit.assign_unit", model)

    model3d = ifcopenshell.api.run("context.add_context", model, context_type="Model")
    body = ifcopenshell.api.run(
        "context.add_context",
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model3d,
    )

    site = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcSite", name="Terreno_Casa_01")
    building = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuilding", name=spec["project_name"])
    storey_garage = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuildingStorey", name="Nivel_0_Garagem")
    storey_main = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuildingStorey", name="Nivel_1_Pavimento_Principal")

    ifcopenshell.api.run("aggregate.assign_object", model, products=[site], relating_object=project)
    ifcopenshell.api.run("aggregate.assign_object", model, products=[building], relating_object=site)
    ifcopenshell.api.run("aggregate.assign_object", model, products=[storey_garage, storey_main], relating_object=building)

    z_main = float(spec["levels"]["main_floor_z"])
    ifcopenshell.api.run("geometry.edit_object_placement", model, product=storey_garage, matrix=_placement_matrix(0, 0, 0.0))
    ifcopenshell.api.run("geometry.edit_object_placement", model, product=storey_main, matrix=_placement_matrix(0, 0, z_main))

    # Slabs
    for s in spec.get("slabs", []):
        target_storey = storey_garage if s.get("storey") == "garage" else storey_main
        z_off = 0.0 if target_storey == storey_garage else z_main
        _create_box_element(
            model,
            body,
            target_storey,
            "IfcSlab",
            s["name"],
            (s["x_min"], s["y_min"], s["z_min"] - z_off),
            (s["x_max"], s["y_max"], s["z_max"] - z_off),
            "Pset_SlabCommon",
            {"IsExternal": bool(s.get("external", True))},
        )

    # Walls + Openings (IfcWall + IfcOpeningElement + IfcDoor / IfcWindow)
    wall_count = 0
    opening_count = 0
    for w in spec.get("walls", []):
        target_storey = storey_garage if w.get("storey") == "garage" else storey_main
        z_off = 0.0 if target_storey == storey_garage else z_main
        x0, y0 = w["start"]
        x1, y1 = w["end"]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-4:
            continue
        angle = math.atan2(dy, dx)
        thick = float(w["thickness"])
        height = float(w["height"])
        z_rel = float(w["z_base"]) - z_off

        wall = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcWall", name=w["name"])
        rep = ifcopenshell.api.run(
            "geometry.add_wall_representation",
            model,
            context=body,
            length=length,
            height=height,
            thickness=thick,
        )
        ifcopenshell.api.run("geometry.assign_representation", model, product=wall, representation=rep)
        # Offset normal so wall centerline aligns with [start, end]
        nx = -math.sin(angle) * (thick * 0.5)
        ny = math.cos(angle) * (thick * 0.5)
        mat = _placement_matrix(x0 - nx, y0 - ny, z_rel, angle)
        ifcopenshell.api.run("geometry.edit_object_placement", model, product=wall, matrix=mat)
        ifcopenshell.api.run("spatial.assign_container", model, relating_structure=target_storey, products=[wall])
        pset = ifcopenshell.api.run("pset.add_pset", model, product=wall, name="Pset_WallCommon")
        ifcopenshell.api.run(
            "pset.edit_pset",
            model,
            pset=pset,
            properties={"IsExternal": bool(w.get("external", False)), "LoadBearing": bool(w.get("external", False))},
        )
        wall_count += 1

        # Add openings + doors/windows semantically linked to wall
        ux, uy = dx / length, dy / length
        for idx, op in enumerate(w.get("openings", [])):
            ow = float(op["width"])
            oh = float(op["height"])
            sill = float(op.get("sill", 0.0))
            off = float(op["offset"])
            op_elem = ifcopenshell.api.run(
                "root.create_entity", model, ifc_class="IfcOpeningElement", name=f"{w['name']}_Op_{idx+1}"
            )
            op_prof = model.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=ow, YDim=thick + 0.08)
            op_rep = ifcopenshell.api.run(
                "geometry.add_profile_representation", model, context=body, profile=op_prof, depth=oh
            )
            ifcopenshell.api.run("geometry.assign_representation", model, product=op_elem, representation=op_rep)
            cx = x0 + ux * (off + ow * 0.5)
            cy = y0 + uy * (off + ow * 0.5)
            ifcopenshell.api.run(
                "geometry.edit_object_placement",
                model,
                product=op_elem,
                matrix=_placement_matrix(cx, cy, z_rel + sill, angle),
            )
            ifcopenshell.api.run("feature.add_feature", model, feature=op_elem, element=wall)

            kind = op.get("kind", "opening")
            if kind in ("door", "window"):
                cls = "IfcDoor" if kind == "door" else "IfcWindow"
                fill = ifcopenshell.api.run("root.create_entity", model, ifc_class=cls, name=op.get("name", f"{cls}_{opening_count+1}"))
                fill_prof = model.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=ow, YDim=max(0.06, thick * 0.5))
                fill_rep = ifcopenshell.api.run(
                    "geometry.add_profile_representation", model, context=body, profile=fill_prof, depth=oh
                )
                ifcopenshell.api.run("geometry.assign_representation", model, product=fill, representation=fill_rep)
                ifcopenshell.api.run(
                    "geometry.edit_object_placement",
                    model,
                    product=fill,
                    matrix=_placement_matrix(cx, cy, z_rel + sill, angle),
                )
                ifcopenshell.api.run("spatial.assign_container", model, relating_structure=target_storey, products=[fill])
                ifcopenshell.api.run("feature.add_filling", model, opening=op_elem, element=fill)
            opening_count += 1

    # Roof & Pergola semantic elements
    r = spec["roof"]
    _create_box_element(
        model,
        body,
        storey_main,
        "IfcRoof",
        "Telhado_Duas_Aguas_Principal",
        (r["x_min"] - r["overhang_x"], r["y_min"] - r["overhang_front"], r["z_eave"] - z_main),
        (r["x_max"] + r["overhang_x"], r["y_max"] + r["overhang_back"], r["z_eave"] + r["ridge_rise"] - z_main),
    )
    p = spec["pergola"]
    _create_box_element(
        model,
        body,
        storey_main,
        "IfcRoof",
        "Pergolado_Metalico_Fundos",
        (p["x_min"], p["y_attach"], p["z_low"] - z_main),
        (p["x_max"], p["y_attach"] + p["depth"], p["z_high"] - z_main),
    )

    # Rooms as IfcSpace with floor areas
    for rm in spec.get("rooms", []):
        _create_box_element(
            model,
            body,
            storey_main,
            "IfcSpace",
            rm["name"],
            (rm["x_min"], rm["y_min"], 0.0),
            (rm["x_max"], rm["y_max"], float(spec["levels"]["ceiling_height"])),
        )

    os.makedirs(os.path.dirname(out_ifc_path), exist_ok=True)
    model.write(out_ifc_path)
    print(f"[ifc_exporter] Wrote valid IFC4 file: {out_ifc_path} (walls={wall_count}, openings={opening_count}, spaces={len(spec.get('rooms', []))})")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python -m arch_kit.ifc_exporter <spec.json> <output.ifc>")
        sys.exit(1)
    export_house_to_ifc(sys.argv[1], sys.argv[2])
