"""
Blender 5.3 Single-State Animation Sprite Renderer (Attack / Death)
-------------------------------------------------------------------
Renders a single animation .glb (e.g. joseon_archer_attack.glb or
joseon_archer_death.glb) across all 8 isometric directions into
`godot/assets/sprites/<unit>/<unit>_<state>_<DIR>_<NN>.png`.
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

# Reuse lighting & weapon attachment helpers from render_glb_sprites
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_glb_sprites import (
    DIRECTIONS,
    attach_weapon_prop,
    clear_scene,
    setup_scene_lighting_and_camera,
)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--glb", required=True)
    p.add_argument("--unit", required=True)
    p.add_argument("--state", required=True, choices=["attack", "death"])
    p.add_argument("--weapon", default="none")
    p.add_argument("--frames", type=int, default=6)
    p.add_argument("--size", type=int, default=128)
    p.add_argument("--out", default="godot/assets/sprites")
    return p.parse_args(argv)


def main():
    args = parse_args()
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(args.glb))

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

    bpy.context.view_layer.update()
    min_z, max_z = 1e9, -1e9
    for m in meshes:
        for c in m.bound_box:
            wc = m.matrix_world @ Vector(c)
            min_z = min(min_z, wc.z)
            max_z = max(max_z, wc.z)
    height = max(0.1, max_z - min_z)
    scale_factor = 1.8 / height
    turntable.scale = (scale_factor, scale_factor, scale_factor)
    turntable.location = (0.0, 0.0, -min_z * scale_factor)
    bpy.context.view_layer.update()

    if armature and args.weapon != "none" and args.state != "death":
        attach_weapon_prop(armature, args.weapon)

    setup_scene_lighting_and_camera(args.size, 1.8)

    # Pick first embedded animation action
    all_actions = list(bpy.data.actions)
    if armature and all_actions:
        if not armature.animation_data:
            armature.animation_data_create()
        act = all_actions[0]
        armature.animation_data.action = act
        f_start, f_end = act.frame_range
    else:
        f_start, f_end = (1.0, 1.0)

    unit_dir = os.path.join(args.out, args.unit)
    os.makedirs(unit_dir, exist_ok=True)

    for d_idx, d_name in enumerate(DIRECTIONS):
        turntable.rotation_euler = (0.0, 0.0, math.radians(d_idx * 45.0))
        for i in range(args.frames):
            t = i / max(1, args.frames - 1) if args.frames > 1 else 0.0
            frame = int(round(f_start + t * (f_end - f_start)))
            bpy.context.scene.frame_set(frame)
            fname = f"{args.unit}_{args.state}_{d_name}_{i:02d}.png"
            bpy.context.scene.render.filepath = os.path.abspath(os.path.join(unit_dir, fname))
            bpy.ops.render.render(write_still=True)

    print(f"[OK] Rendered {args.unit} [{args.state}] ({args.frames}f x 8dir)")


if __name__ == "__main__":
    main()
