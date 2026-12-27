"""
Blender 5.3 Meshy GLB -> StarCraft: Remastered 2.5D Sprite Sheet Renderer
-------------------------------------------------------------------------
Imports a rigged & animated Meshy AI .glb model (with 2K PBR textures and
embedded animations: Idle, Walk, Attack/Archery Shoot, Death), optionally
attaches a weapon prop (e.g. Korean Gakgung bow) to the hand bone, and
renders crisp 8-direction isometric sprites for Godot 4!

Usage:
  blender --background --python pipelines/blender/render_glb_sprites.py -- \
    --glb assets/models_3d/joseon_archer.glb \
    --unit joseon_archer \
    --weapon bow \
    --out godot/assets/sprites \
    --size 128
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector


DIRECTIONS = ["S", "SW", "W", "NW", "N", "NE", "E", "SE"]


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--glb", required=True, help="Path to Meshy rigged/animated .glb")
    p.add_argument("--unit", required=True, help="Unit ID (e.g. joseon_archer)")
    p.add_argument("--weapon", default="none", choices=["none", "bow", "spear", "arquebus", "sword", "shield_sword"])
    p.add_argument("--out", default="godot/assets/sprites", help="Output root directory")
    p.add_argument("--size", type=int, default=128, help="Sprite resolution in px")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgba, roughness=0.45, metallic=0.1):
    mat = bpy.data.materials.new(name=name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def attach_bow_prop(armature):
    """Creates a clean traditional Korean Gakgung curved composite bow attached to LeftHand."""
    hand_bone = None
    for b in armature.pose.bones:
        lname = b.name.lower()
        if "lefthand" in lname or "left_hand" in lname or "hand_l" in lname:
            hand_bone = b.name
            break
    if not hand_bone:
        print("[WARN] LeftHand bone not found; skipping bow attachment.")
        return

    # Build curved Gakgung horn bow via a 3D Bezier curve with bevel
    curve_data = bpy.data.curves.new("GakgungBow", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.018
    curve_data.bevel_resolution = 4
    spline = curve_data.splines.new("POLY")
    pts = [
        (0.0, 0.05, -0.42),
        (0.0, -0.04, -0.22),
        (0.0, 0.02, 0.0),
        (0.0, -0.04, 0.22),
        (0.0, 0.05, 0.42),
    ]
    spline.points.add(len(pts) - 1)
    for i, (x, y, z) in enumerate(pts):
        spline.points[i].co = (x, y, z, 1.0)

    bow_obj = bpy.data.objects.new("GakgungBow", curve_data)
    bpy.context.collection.objects.link(bow_obj)
    bow_obj.data.materials.append(make_mat("BowWood", (0.28, 0.14, 0.06, 1.0), 0.4))

    # Bowstring
    str_data = bpy.data.curves.new("BowString", type="CURVE")
    str_data.dimensions = "3D"
    str_data.bevel_depth = 0.004
    ss = str_data.splines.new("POLY")
    ss.points.add(1)
    ss.points[0].co = (0.0, 0.05, -0.42, 1.0)
    ss.points[1].co = (0.0, 0.05, 0.42, 1.0)
    str_obj = bpy.data.objects.new("BowString", str_data)
    bpy.context.collection.objects.link(str_obj)
    str_obj.data.materials.append(make_mat("String", (0.85, 0.80, 0.68, 1.0), 0.7))
    str_obj.parent = bow_obj

    bow_obj.parent = armature
    bow_obj.parent_type = "BONE"
    bow_obj.parent_bone = hand_bone
    bow_obj.location = (0.0, 0.06, 0.0)
    bow_obj.rotation_euler = (math.radians(85), 0.0, math.radians(15))
    print(f"[OK] Attached Gakgung bow to bone '{hand_bone}'")


def find_hand_bone(armature, side="right"):
    keys = ["righthand", "right_hand", "hand_r"] if side == "right" else ["lefthand", "left_hand", "hand_l"]
    for b in armature.pose.bones:
        lname = b.name.lower()
        if any(k in lname for k in keys):
            return b.name
    return None


def attach_weapon_prop(armature, weapon_type):
    if weapon_type == "bow":
        attach_bow_prop(armature)
        return
    r_bone = find_hand_bone(armature, "right")
    l_bone = find_hand_bone(armature, "left")
    mat_wood = make_mat("WepWood", (0.30, 0.16, 0.08, 1.0), 0.5)
    mat_steel = make_mat("WepSteel", (0.78, 0.80, 0.84, 1.0), 0.25, 0.85)
    mat_gold = make_mat("WepGold", (0.85, 0.68, 0.22, 1.0), 0.3, 0.8)

    if weapon_type == "spear" and r_bone:
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.022, depth=2.3, location=(0, 0, 0))
        shaft = bpy.context.active_object
        shaft.data.materials.append(mat_wood)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.05, radius2=0.005, depth=0.32, location=(0, 0, 1.28))
        tip = bpy.context.active_object
        tip.data.materials.append(mat_steel)
        tip.parent = shaft
        shaft.parent = armature; shaft.parent_type = "BONE"; shaft.parent_bone = r_bone
        shaft.location = (0.0, 0.06, 0.25)
        shaft.rotation_euler = (math.radians(20), 0.0, 0.0)
        print(f"[OK] Attached spear to '{r_bone}'")

    elif weapon_type == "arquebus" and r_bone:
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.024, depth=1.25, location=(0, 0, 0))
        barrel = bpy.context.active_object
        barrel.data.materials.append(mat_steel)
        bpy.ops.mesh.primitive_cube_add(size=0.1, location=(0, -0.02, -0.32))
        stock = bpy.context.active_object
        stock.scale = (0.45, 0.6, 4.8)
        stock.data.materials.append(mat_wood)
        stock.parent = barrel
        barrel.parent = armature; barrel.parent_type = "BONE"; barrel.parent_bone = r_bone
        barrel.location = (0.0, 0.12, 0.15)
        barrel.rotation_euler = (math.radians(78), 0.0, math.radians(-10))
        print(f"[OK] Attached matchlock arquebus to '{r_bone}'")

    elif weapon_type in ("sword", "shield_sword") and r_bone:
        bpy.ops.mesh.primitive_cube_add(size=0.1, location=(0, 0, 0.42))
        blade = bpy.context.active_object
        blade.scale = (0.14, 0.45, 8.2)
        blade.data.materials.append(mat_steel)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.022, depth=0.24, location=(0, 0, -0.05))
        hilt = bpy.context.active_object
        hilt.data.materials.append(mat_gold)
        hilt.parent = blade
        blade.parent = armature; blade.parent_type = "BONE"; blade.parent_bone = r_bone
        blade.location = (0.0, 0.06, 0.0)
        blade.rotation_euler = (math.radians(75), 0.0, 0.0)
        print(f"[OK] Attached sword to '{r_bone}'")

    if weapon_type == "shield_sword" and l_bone:
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.34, depth=0.05, location=(0, 0, 0))
        shield = bpy.context.active_object
        shield.data.materials.append(make_mat("JoseonShield", (0.18, 0.28, 0.45, 1.0), 0.45, 0.35))
        shield.parent = armature; shield.parent_type = "BONE"; shield.parent_bone = l_bone
        shield.location = (0.0, 0.08, 0.0)
        shield.rotation_euler = (math.radians(90), 0.0, 0.0)
        print(f"[OK] Attached round shield to '{l_bone}'")


def classify_actions():
    """Maps Meshy embedded Blender Actions to idle / walk / attack / death buckets."""
    buckets = {"idle": None, "walk": None, "attack": None, "death": None}
    all_actions = list(bpy.data.actions)
    print(f"[INFO] Found {len(all_actions)} actions:", [a.name for a in all_actions])

    for act in all_actions:
        n = act.name.lower()
        if any(k in n for k in ["shoot", "archery", "attack", "fire", "slash", "stab", "사격", "공격"]):
            if buckets["attack"] is None:
                buckets["attack"] = act
        elif any(k in n for k in ["walk", "run", "걷기", "달리기"]):
            if buckets["walk"] is None or "walk" in n or "걷기" in n:
                buckets["walk"] = act
        elif any(k in n for k in ["death", "die", "fall", "죽기", "사망"]):
            if buckets["death"] is None:
                buckets["death"] = act
        elif any(k in n for k in ["idle", "stand", "wait", "대기"]):
            if buckets["idle"] is None:
                buckets["idle"] = act

    # Fallback: if any action exists and idle is None, assign first action
    if all_actions and buckets["idle"] is None:
        buckets["idle"] = all_actions[0]
    return buckets


def setup_scene_lighting_and_camera(size_px, model_height):
    # StarCraft: Remastered crisp orthographic camera (~42 deg isometric tilt)
    cam_data = bpy.data.cameras.new("RemasteredCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(2.2, model_height * 1.45)
    cam_obj = bpy.data.objects.new("RemasteredCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -5.0, model_height * 0.52 + 4.4)
    cam_obj.rotation_euler = (math.radians(48.0), 0.0, 0.0)
    bpy.context.scene.camera = cam_obj

    # Warm NW Key Sun (StarCraft classic top-left lighting)
    key_data = bpy.data.lights.new("KeySun", type="SUN")
    key_data.energy = 4.2
    key_data.color = (1.0, 0.96, 0.88)
    key_obj = bpy.data.objects.new("KeySun", key_data)
    bpy.context.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(42), math.radians(15), math.radians(-35))

    # Cool Sky Fill
    fill_data = bpy.data.lights.new("FillSun", type="SUN")
    fill_data.energy = 1.6
    fill_data.color = (0.78, 0.88, 1.0)
    fill_obj = bpy.data.objects.new("FillSun", fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(65), math.radians(-20), math.radians(145))

    # Crisp Rim Light for sharp silhouette separation against terrain
    rim_data = bpy.data.lights.new("RimSun", type="SUN")
    rim_data.energy = 1.8
    rim_data.color = (1.0, 0.95, 0.85)
    rim_obj = bpy.data.objects.new("RimSun", rim_data)
    bpy.context.collection.objects.link(rim_obj)
    rim_obj.rotation_euler = (math.radians(75), 0.0, math.radians(180))

    scene = bpy.context.scene
    avail_engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in avail_engines else "BLENDER_EEVEE"
    scene.render.resolution_x = size_px
    scene.render.resolution_y = size_px
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.25


def main():
    args = parse_args()
    clear_scene()

    glb_abs = os.path.abspath(args.glb)
    bpy.ops.import_scene.gltf(filepath=glb_abs)

    # Create turntable root parent for all imported top-level objects
    turntable = bpy.data.objects.new("TurntableRoot", None)
    bpy.context.collection.objects.link(turntable)

    armature = None
    meshes = []
    for obj in list(bpy.context.scene.objects):
        if obj == turntable:
            continue
        if obj.type == "ARMATURE":
            armature = obj
        elif obj.type == "MESH":
            meshes.append(obj)
        if obj.parent is None:
            obj.parent = turntable

    # Normalize model scale to ~1.8m tall and center feet at Z=0
    bpy.context.view_layer.update()
    min_z = 1e9
    max_z = -1e9
    for m in meshes:
        for corner in m.bound_box:
            wc = m.matrix_world @ Vector(corner)
            min_z = min(min_z, wc.z)
            max_z = max(max_z, wc.z)
    height = max(0.1, max_z - min_z)
    scale_factor = 1.8 / height
    turntable.scale = (scale_factor, scale_factor, scale_factor)
    turntable.location = (0.0, 0.0, -min_z * scale_factor)
    bpy.context.view_layer.update()

    if armature and args.weapon != "none":
        attach_weapon_prop(armature, args.weapon)

    setup_scene_lighting_and_camera(args.size, 1.8)
    buckets = classify_actions()

    unit_dir = os.path.join(args.out, args.unit)
    os.makedirs(unit_dir, exist_ok=True)

    # Animation sampling specs: state -> num_frames
    anim_specs = {
        "idle": 1,
        "walk": 4,
        "attack": 6,
    }

    meta = {
        "unit": args.unit,
        "source_glb": os.path.basename(args.glb),
        "frame_size": args.size,
        "directions": DIRECTIONS,
        "animations": {},
    }

    for state, num_frames in anim_specs.items():
        act = buckets.get(state)
        if armature and act:
            if not armature.animation_data:
                armature.animation_data_create()
            armature.animation_data.action = act
            f_start, f_end = act.frame_range
        else:
            f_start, f_end = (1.0, 1.0)

        meta["animations"][state] = {}
        for d_idx, d_name in enumerate(DIRECTIONS):
            # Rotate model around Z so index 0 faces South (-Y towards camera)
            turntable.rotation_euler = (0.0, 0.0, math.radians(d_idx * 45.0))
            meta["animations"][state][d_name] = []

            for i in range(num_frames):
                t = i / max(1, num_frames - 1) if num_frames > 1 else 0.0
                frame = int(round(f_start + t * (f_end - f_start)))
                bpy.context.scene.frame_set(frame)

                # Legacy filename compatibility for walk (unit_DIR_00.png) + state-tagged files
                if state == "walk":
                    fname = f"{args.unit}_{d_name}_{i:02d}.png"
                else:
                    fname = f"{args.unit}_{state}_{d_name}_{i:02d}.png"
                out_path = os.path.abspath(os.path.join(unit_dir, fname))
                bpy.context.scene.render.filepath = out_path
                bpy.ops.render.render(write_still=True)
                meta["animations"][state][d_name].append(fname)

    with open(os.path.join(unit_dir, "sprite_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"[OK] Rendered StarCraft 2.5D sprites for {args.unit} -> {unit_dir}")


if __name__ == "__main__":
    main()
