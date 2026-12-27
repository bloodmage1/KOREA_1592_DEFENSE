"""
Blender 2.5D Isometric Sprite Sheet Renderer (StarCraft 1 Style Pipeline)
-----------------------------------------------------------------------
Runs headlessly via Blender 5.3+:
  blender --background --python pipelines/blender/render_unit_sprites.py -- --unit joseon_spearman --out godot/assets/sprites

Generates:
  - Procedural low-poly 3D unit (or imports .blend/.glb if provided)
  - Renders 8 directions (S, SW, W, NW, N, NE, E, SE) x animation frames
  - Outputs individual PNG frames + metadata JSON for Godot SpriteFrames
"""

import argparse
import json
import math
import os
import sys

import bpy


DIRECTIONS = ["S", "SW", "W", "NW", "N", "NE", "E", "SE"]


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser()
    parser.add_argument("--unit", default="joseon_spearman", help="Unit preset name")
    parser.add_argument("--out", default="godot/assets/sprites", help="Output directory")
    parser.add_argument("--size", type=int, default=96, help="Sprite frame size in pixels")
    parser.add_argument("--frames", type=int, default=4, help="Animation frames per direction")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, color_rgba, roughness=0.7):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def create_humanoid_unit(unit_name):
    """Builds a stylized low-poly unit suitable for crisp 2.5D isometric readability."""
    is_japan = unit_name.startswith("japan")
    primary_color = (0.72, 0.14, 0.14, 1.0) if is_japan else (0.14, 0.34, 0.68, 1.0)
    armor_color = (0.18, 0.18, 0.20, 1.0) if is_japan else (0.28, 0.30, 0.34, 1.0)
    skin_color = (0.85, 0.68, 0.54, 1.0)
    wood_color = (0.42, 0.25, 0.12, 1.0)
    metal_color = (0.75, 0.78, 0.82, 1.0)

    mat_primary = make_material("Primary", primary_color)
    mat_armor = make_material("Armor", armor_color, roughness=0.5)
    mat_skin = make_material("Skin", skin_color)
    mat_wood = make_material("Wood", wood_color)
    mat_metal = make_material("Metal", metal_color, roughness=0.3)

    root = bpy.data.objects.new(f"{unit_name}_root", None)
    bpy.context.collection.objects.link(root)

    # Torso
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22, depth=0.65, location=(0, 0, 0.85))
    torso = bpy.context.active_object
    torso.data.materials.append(mat_primary)
    torso.parent = root

    # Head
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.16, location=(0, 0, 1.32))
    head = bpy.context.active_object
    head.data.materials.append(mat_skin)
    head.parent = root

    # Helmet / Hat (Joseon Jeonrip vs Japanese Jingasa)
    if is_japan:
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.30, radius2=0.04, depth=0.16, location=(0, 0, 1.48))
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.27, radius2=0.14, depth=0.18, location=(0, 0, 1.47))
    hat = bpy.context.active_object
    hat.data.materials.append(mat_armor)
    hat.parent = root

    # Legs (animated for walk cycle)
    legs = []
    for idx, x_off in enumerate((-0.09, 0.09)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.07, depth=0.50, location=(x_off, 0, 0.28))
        leg = bpy.context.active_object
        leg.data.materials.append(mat_armor)
        leg.parent = root
        legs.append(leg)

    # Weapon (Spear or Arquebus)
    if "arquebus" in unit_name or "gun" in unit_name:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=6, radius=0.03, depth=1.1, location=(0.24, -0.30, 0.95), rotation=(math.radians(85), 0, 0)
        )
        weapon = bpy.context.active_object
        weapon.data.materials.append(mat_wood)
        weapon.parent = root
    else:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=6, radius=0.025, depth=1.8, location=(0.25, -0.15, 1.05), rotation=(math.radians(35), 0, 0)
        )
        shaft = bpy.context.active_object
        shaft.data.materials.append(mat_wood)
        shaft.parent = root

        bpy.ops.mesh.primitive_cone_add(
            vertices=4, radius1=0.05, radius2=0.005, depth=0.28, location=(0.25, -0.72, 1.85), rotation=(math.radians(-55), 0, 0)
        )
        tip = bpy.context.active_object
        tip.data.materials.append(mat_metal)
        tip.parent = root

    return root, legs


def setup_isometric_camera_and_lights(size_px):
    # Isometric orthographic camera (StarCraft 1 style ~35-45 deg elevation)
    cam_data = bpy.data.cameras.new("IsoCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 3.0
    cam_obj = bpy.data.objects.new("IsoCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -6.0, 5.0)
    cam_obj.rotation_euler = (math.radians(50), 0.0, 0.0)
    bpy.context.scene.camera = cam_obj

    # Key sunlight
    sun_data = bpy.data.lights.new(name="KeySun", type="SUN")
    sun_data.energy = 3.5
    sun_obj = bpy.data.objects.new(name="KeySun", object_data=sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(-30))

    # Fill light
    fill_data = bpy.data.lights.new(name="FillSun", type="SUN")
    fill_data.energy = 1.2
    fill_obj = bpy.data.objects.new(name="FillSun", object_data=fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(60), math.radians(-25), math.radians(140))

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [
        e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
    ] else "BLENDER_EEVEE"
    scene.render.resolution_x = size_px
    scene.render.resolution_y = size_px
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"


def render_unit(args):
    clear_scene()
    setup_isometric_camera_and_lights(args.size)
    root, legs = create_humanoid_unit(args.unit)

    unit_dir = os.path.join(args.out, args.unit)
    os.makedirs(unit_dir, exist_ok=True)

    metadata = {
        "unit": args.unit,
        "frame_size": args.size,
        "directions": DIRECTIONS,
        "frames_per_direction": args.frames,
        "files": {},
    }

    for d_idx, d_name in enumerate(DIRECTIONS):
        angle_rad = math.radians(d_idx * 45.0)
        root.rotation_euler = (0.0, 0.0, angle_rad)
        metadata["files"][d_name] = []

        for f_idx in range(args.frames):
            phase = (f_idx / max(1, args.frames)) * 2.0 * math.pi
            swing = math.sin(phase) * math.radians(22.0)
            legs[0].rotation_euler = (swing, 0.0, 0.0)
            legs[1].rotation_euler = (-swing, 0.0, 0.0)

            filename = f"{args.unit}_{d_name}_{f_idx:02d}.png"
            out_path = os.path.abspath(os.path.join(unit_dir, filename))
            bpy.context.scene.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            metadata["files"][d_name].append(filename)

    meta_path = os.path.join(unit_dir, "sprite_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)
    print(f"[OK] Rendered {args.unit} -> {unit_dir}")


if __name__ == "__main__":
    render_unit(parse_args())
