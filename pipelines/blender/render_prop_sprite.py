"""
Blender 5.3 Static Structure / Trap / Prop -> StarCraft 2.5D Isometric Sprite
-----------------------------------------------------------------------------
Batch-renders all .glb models in `assets/models_3d/props/` into crisp
48-degree orthographic 2.5D PNG sprites in `godot/assets/props/`.

Usage:
  blender --background --python pipelines/blender/render_prop_sprite.py -- \
    --in-dir assets/models_3d/props --out-dir godot/assets/props
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector


PROP_SIZES = {
    "building_gatehouse": 256,
    "building_wall_segment": 256,
    "building_keep": 256,
    "building_barracks": 256,
    "building_granary": 192,
    "building_watchtower": 192,
    "building_village_house": 192,
    "trap_barricade": 128,
    "trap_oil_barrel": 128,
    "trap_boiling_pot": 128,
    "prop_pine_tree": 192,
    "prop_rock_boulder": 160,
    "prop_landing_boat": 224,
}


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--in-dir", default="assets/models_3d/props")
    p.add_argument("--out-dir", default="godot/assets/props")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def render_single_glb(glb_path, out_png, size_px):
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(glb_path))

    root = bpy.data.objects.new("PropRoot", None)
    bpy.context.collection.objects.link(root)
    meshes = []
    for obj in list(bpy.context.scene.objects):
        if obj == root:
            continue
        if obj.type == "MESH":
            meshes.append(obj)
        if obj.parent is None:
            obj.parent = root

    bpy.context.view_layer.update()
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for m in meshes:
        for c in m.bound_box:
            wc = m.matrix_world @ Vector(c)
            min_v.x = min(min_v.x, wc.x); min_v.y = min(min_v.y, wc.y); min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x); max_v.y = max(max_v.y, wc.y); max_v.z = max(max_v.z, wc.z)

    dims = max_v - min_v
    max_dim = max(0.01, dims.x, dims.y, dims.z)
    scale = 2.0 / max_dim
    center = (min_v + max_v) * 0.5
    root.scale = (scale, scale, scale)
    root.location = (-center.x * scale, -center.y * scale, -min_v.z * scale)
    bpy.context.view_layer.update()

    # Crisp 48-degree StarCraft: Remastered isometric orthographic camera
    cam_data = bpy.data.cameras.new("PropCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.45
    cam_obj = bpy.data.objects.new("PropCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -5.0, (dims.z * scale) * 0.45 + 4.4)
    cam_obj.rotation_euler = (math.radians(48.0), 0.0, 0.0)
    bpy.context.scene.camera = cam_obj

    # Warm NW Key Sun + Cool Sky Fill
    key_data = bpy.data.lights.new("KeySun", type="SUN")
    key_data.energy = 4.2
    key_data.color = (1.0, 0.96, 0.88)
    key_obj = bpy.data.objects.new("KeySun", key_data)
    bpy.context.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(42), math.radians(15), math.radians(-35))

    fill_data = bpy.data.lights.new("FillSun", type="SUN")
    fill_data.energy = 1.6
    fill_data.color = (0.80, 0.88, 1.0)
    fill_obj = bpy.data.objects.new("FillSun", fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(65), math.radians(-20), math.radians(145))

    scene = bpy.context.scene
    avail = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in avail else "BLENDER_EEVEE"
    scene.render.resolution_x = size_px
    scene.render.resolution_y = size_px
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.25

    scene.render.filepath = os.path.abspath(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"[OK] Rendered {os.path.basename(out_png)} ({size_px}px)")


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    if not os.path.exists(args.in_dir):
        print(f"[WARN] Input dir not found: {args.in_dir}")
        return
    for fname in sorted(os.listdir(args.in_dir)):
        if not fname.endswith(".glb"):
            continue
        prop_id = fname[:-4]
        size_px = PROP_SIZES.get(prop_id, 192)
        render_single_glb(
            os.path.join(args.in_dir, fname),
            os.path.join(args.out_dir, f"{prop_id}.png"),
            size_px,
        )


if __name__ == "__main__":
    main()
