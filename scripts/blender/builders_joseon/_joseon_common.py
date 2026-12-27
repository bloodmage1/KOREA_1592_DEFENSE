#!/usr/bin/env python3
"""
Shared Joseon Dynasty & Sengoku Imjin War (1592) Blender 5.3.1 PBR Material Extensions
and Traditional Korean Architectural / Military BMesh Sculpting Helpers.
"""

from __future__ import annotations

import math
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple, Union

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders import _common as _base
from builders._common import (
    PROJECT_ROOT,
    LAYOUT_PATH,
    PBR_PRESETS,
    PBR_ALIASES,
    BoneDef,
    srgb_to_linear,
    linear_to_srgb,
    hex_to_srgb,
    hex_to_linear_rgb,
    hex_to_linear_rgba,
    scale_rgb,
    load_layout,
    get_asset_max_tris,
    reset_scene,
    custom_pbr_material,
    get_pbr_material,
    bake_material_and_ao_vertex_colors,
    create_mesh_obj,
    add_beveled_box,
    add_tapered_cylinder,
    add_ribbed_dome,
    add_gable_roof,
    add_curved_pipe,
    add_gear_wheel,
    add_smokestack,
    add_arched_window,
    add_lofted_capsule_limb,
    tag_rigid_bone,
    join_and_ground_meshes,
    HUMANOID_15_BONES,
    create_armature,
    skin_mesh_to_armature,
    skin_mesh_to_bones,
    register_nla_clip,
    set_armature_pose_frame,
    prepare_armature_for_glb_export,
    render_contact_sheet,
    audit_glb_binary,
    export_and_verify_glb,
)

# ==============================================================================
# 1. REGISTER JOSEON & SENGOKU IMJIN WAR (1592) PBR PRESETS
# ==============================================================================

JOSEON_PBR_PRESETS: Dict[str, dict] = {
    "korean_granite": dict(
        hex="#9B968C", metallic=0.02, roughness=0.80, noise_scale=14.0,
        color_var=0.22, rough_var=0.14, bump=0.26, voronoi_mix=0.40,
    ),
    "dark_granite": dict(
        hex="#5A5854", metallic=0.03, roughness=0.84, noise_scale=15.0,
        color_var=0.24, rough_var=0.14, bump=0.28, voronoi_mix=0.42,
    ),
    "giwa_tile": dict(
        hex="#2B3038", metallic=0.08, roughness=0.54, noise_scale=22.0,
        color_var=0.20, rough_var=0.16, bump=0.26, voronoi_mix=0.35,
    ),
    "giwa_ridge": dict(
        hex="#3E444E", metallic=0.06, roughness=0.60, noise_scale=18.0,
        color_var=0.18, rough_var=0.14, bump=0.22, voronoi_mix=0.30,
    ),
    "thatch_straw": dict(
        hex="#C69E58", metallic=0.0, roughness=0.88, noise_scale=26.0,
        color_var=0.24, rough_var=0.12, bump=0.30, voronoi_mix=0.18,
    ),
    "thatch_reed": dict(
        hex="#9D7D49", metallic=0.0, roughness=0.90, noise_scale=24.0,
        color_var=0.26, rough_var=0.12, bump=0.30, voronoi_mix=0.22,
    ),
    "ochre_mud": dict(
        hex="#B58650", metallic=0.0, roughness=0.86, noise_scale=16.0,
        color_var=0.22, rough_var=0.12, bump=0.24, voronoi_mix=0.25,
    ),
    "hanok_plaster": dict(
        hex="#E2DDD0", metallic=0.0, roughness=0.80, noise_scale=14.0,
        color_var=0.12, rough_var=0.10, bump=0.14, voronoi_mix=0.15,
    ),
    "dancheong_red": dict(
        hex="#A83227", metallic=0.04, roughness=0.46, noise_scale=16.0,
        color_var=0.16, rough_var=0.14, bump=0.12, voronoi_mix=0.10,
    ),
    "dancheong_green": dict(
        hex="#2F7E68", metallic=0.04, roughness=0.50, noise_scale=16.0,
        color_var=0.18, rough_var=0.14, bump=0.12, voronoi_mix=0.12,
    ),
    "dancheong_gold": dict(
        hex="#D6A646", metallic=0.90, roughness=0.28, noise_scale=16.0,
        color_var=0.16, rough_var=0.12, bump=0.08, voronoi_mix=0.10,
    ),
    "red_pine_timber": dict(
        hex="#6F3F27", metallic=0.0, roughness=0.64, noise_scale=16.0,
        color_var=0.22, rough_var=0.14, bump=0.22, voronoi_mix=0.10,
    ),
    "red_pine_bark": dict(
        hex="#7A432B", metallic=0.0, roughness=0.86, noise_scale=20.0,
        color_var=0.28, rough_var=0.14, bump=0.34, voronoi_mix=0.42,
    ),
    "korean_pine_needles": dict(
        hex="#234D33", metallic=0.0, roughness=0.80, noise_scale=26.0,
        color_var=0.24, rough_var=0.12, bump=0.28, voronoi_mix=0.32,
    ),
    "hanji_warm": dict(
        hex="#F2D89C", metallic=0.0, roughness=0.72, noise_scale=20.0,
        color_var=0.10, rough_var=0.10, bump=0.06, voronoi_mix=0.08,
        emission_hex="#F5B85E", emission_strength=1.45,
    ),
    "onggi_glaze": dict(
        hex="#4C2B1A", metallic=0.05, roughness=0.26, noise_scale=18.0,
        color_var=0.16, rough_var=0.12, bump=0.08, voronoi_mix=0.12,
    ),
    "straw_sack": dict(
        hex="#CAA96C", metallic=0.0, roughness=0.86, noise_scale=28.0,
        color_var=0.20, rough_var=0.10, bump=0.24, voronoi_mix=0.15,
    ),
    "joseon_crimson_armor": dict(
        hex="#942422", metallic=0.08, roughness=0.52, noise_scale=20.0,
        color_var=0.18, rough_var=0.14, bump=0.16, voronoi_mix=0.16,
    ),
    "joseon_indigo_vest": dict(
        hex="#23385A", metallic=0.02, roughness=0.76, noise_scale=22.0,
        color_var=0.18, rough_var=0.12, bump=0.16, voronoi_mix=0.10,
    ),
    "joseon_white_tunic": dict(
        hex="#D6D0C2", metallic=0.0, roughness=0.84, noise_scale=24.0,
        color_var=0.14, rough_var=0.10, bump=0.14, voronoi_mix=0.08,
    ),
    "jeonrip_felt": dict(
        hex="#1E2025", metallic=0.04, roughness=0.78, noise_scale=24.0,
        color_var=0.14, rough_var=0.12, bump=0.12, voronoi_mix=0.10,
    ),
    "bronze_cannon": dict(
        hex="#826338", metallic=0.88, roughness=0.35, noise_scale=18.0,
        color_var=0.20, rough_var=0.14, bump=0.12, voronoi_mix=0.16,
    ),
    "bamboo_shaft": dict(
        hex="#A39255", metallic=0.0, roughness=0.56, noise_scale=18.0,
        color_var=0.18, rough_var=0.12, bump=0.14, voronoi_mix=0.10,
    ),
    "feather_white": dict(
        hex="#ECE7DB", metallic=0.0, roughness=0.76, noise_scale=26.0,
        color_var=0.10, rough_var=0.10, bump=0.12, voronoi_mix=0.06,
    ),
    "ashigaru_lacquer": dict(
        hex="#1E1E23", metallic=0.34, roughness=0.32, noise_scale=18.0,
        color_var=0.16, rough_var=0.12, bump=0.10, voronoi_mix=0.12,
    ),
    "ashigaru_cloth": dict(
        hex="#3F3647", metallic=0.0, roughness=0.86, noise_scale=24.0,
        color_var=0.20, rough_var=0.12, bump=0.18, voronoi_mix=0.10,
    ),
    "sashimono_banner": dict(
        hex="#C93B2B", metallic=0.0, roughness=0.80, noise_scale=22.0,
        color_var=0.16, rough_var=0.10, bump=0.14, voronoi_mix=0.08,
    ),
    "samurai_crimson": dict(
        hex="#A31F1C", metallic=0.30, roughness=0.30, noise_scale=18.0,
        color_var=0.18, rough_var=0.12, bump=0.14, voronoi_mix=0.16,
    ),
    "samurai_gold": dict(
        hex="#DCA93B", metallic=0.93, roughness=0.25, noise_scale=16.0,
        color_var=0.15, rough_var=0.10, bump=0.08, voronoi_mix=0.10,
    ),
    "katana_steel": dict(
        hex="#CBD2DA", metallic=0.96, roughness=0.18, noise_scale=20.0,
        color_var=0.10, rough_var=0.08, bump=0.04, voronoi_mix=0.06,
    ),
    "ember_coal": dict(
        hex="#FF4F14", metallic=0.05, roughness=0.35, noise_scale=14.0,
        color_var=0.24, rough_var=0.14, bump=0.16, voronoi_mix=0.40,
        emission_hex="#FF4A10", emission_strength=4.6,
    ),
    "ash_charcoal": dict(
        hex="#1F1C1A", metallic=0.0, roughness=0.92, noise_scale=22.0,
        color_var=0.24, rough_var=0.12, bump=0.28, voronoi_mix=0.35,
    ),
    "sulfur_brine": dict(
        hex="#9E9B3E", metallic=0.05, roughness=0.34, noise_scale=16.0,
        color_var=0.26, rough_var=0.16, bump=0.14, voronoi_mix=0.38,
        emission_hex="#B5AD38", emission_strength=1.1,
    ),
}

PBR_PRESETS.update(JOSEON_PBR_PRESETS)


# ==============================================================================
# 2. TRADITIONAL KOREAN ARCHITECTURAL & COSTUME BMESH HELPERS
# ==============================================================================

def set_smooth_curved(obj: bpy.types.Object, z_thresh: float = 0.86) -> bpy.types.Object:
    if obj and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = abs(p.normal.z) < z_thresh
    return obj


def add_chamfered_beam(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    chamfer: float = 0.012,
    bevel_long_only: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Low-triangle architectural timber beam or granite ashlar block with selective bevels."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)), verts=list(bm.verts))

    max_dim = max(sx, sy, sz)
    min_dim = min(sx, sy, sz)
    bw = min(float(chamfer), 0.36 * min_dim)
    if bw > 1e-4:
        if bevel_long_only and max_dim > 1.35 * min_dim:
            if sx >= sy and sx >= sz:
                edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 0.5 * sx]
            elif sy >= sx and sy >= sz:
                edges = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) > 0.5 * sy]
            else:
                edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.5 * sz]
        else:
            edges = [
                e for e in bm.edges
                if not (e.verts[0].co.z < -0.45 * sz and e.verts[1].co.z < -0.45 * sz)
            ]
        if edges:
            bmesh.ops.bevel(bm, geom=edges, offset=bw, segments=1, profile=0.5, affect="EDGES")

    rot_m = Euler(
        (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])),
        "XYZ",
    ).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return create_mesh_obj(name, bm, material=material)


def add_granite_plinth(
    name: str,
    width: float,
    depth: float,
    height: float,
    base_z: float = 0.0,
    center_xy: Tuple[float, float] = (0.0, 0.0),
    batter: float = 0.04,
    steps_front: int = 2,
    step_width: float = 0.45,
    mat_granite: Optional[bpy.types.Material] = None,
    mat_dark_stone: Optional[bpy.types.Material] = None,
) -> List[bpy.types.Object]:
    """
    Build a traditional Joseon dressed granite foundation terrace (`장대석 기단 / 월대`)
    with slight inward batter, corner quoins, top coping overhang, and front stairs (-Y).
    """
    if mat_granite is None:
        mat_granite = get_pbr_material("korean_granite")
    if mat_dark_stone is None:
        mat_dark_stone = get_pbr_material("dark_granite")

    objs: List[bpy.types.Object] = []
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hw0, hd0 = 0.5 * float(width), 0.5 * float(depth)
    hw1 = max(0.15, hw0 - float(batter))
    hd1 = max(0.15, hd0 - float(batter))
    h_core = max(0.05, float(height) * 0.80)
    h_cap = max(0.025, float(height) - h_core)

    bm = bmesh.new()
    v_bot = [
        bm.verts.new((-hw0, -hd0, 0.0)),
        bm.verts.new((+hw0, -hd0, 0.0)),
        bm.verts.new((+hw0, +hd0, 0.0)),
        bm.verts.new((-hw0, +hd0, 0.0)),
    ]
    v_top = [
        bm.verts.new((-hw1, -hd1, h_core)),
        bm.verts.new((+hw1, -hd1, h_core)),
        bm.verts.new((+hw1, +hd1, h_core)),
        bm.verts.new((-hw1, +hd1, h_core)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((v_bot[k], v_bot[nk], v_top[nk], v_top[k])).material_index = 0
    bm.faces.new(list(reversed(v_bot))).material_index = 0
    bm.faces.new(v_top).material_index = 0
    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, float(base_z))), verts=list(bm.verts))
    objs.append(create_mesh_obj(f"{name}_core", bm, material=mat_dark_stone))

    # Top `장대석` coping slab
    objs.append(add_chamfered_beam(
        f"{name}_cap",
        size=(2.0 * hw1 + 0.05, 2.0 * hd1 + 0.05, h_cap),
        center=(cx, cy, float(base_z) + h_core + 0.5 * h_cap),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_granite,
    ))

    # Front stairs (-Y)
    if steps_front > 0:
        for s_i in range(int(steps_front)):
            frac = (s_i + 1) / float(steps_front)
            sh = float(height) * frac
            sd = 0.14 * (int(steps_front) - s_i)
            objs.append(add_chamfered_beam(
                f"{name}_step_{s_i}",
                size=(float(step_width), sd, sh),
                center=(cx, cy - hd0 - 0.5 * sd + 0.02, float(base_z) + 0.5 * sh),
                chamfer=0.010,
                bevel_long_only=False,
                material=mat_granite,
            ))

    return objs


def add_paljak_giwa_roof(
    name: str,
    width: float,
    depth: float,
    height: float,
    base_z: float,
    center_xy: Tuple[float, float] = (0.0, 0.0),
    rot_z: float = 0.0,
    eave_lift: float = 0.11,
    gable_ratio: float = 0.46,
    thickness: float = 0.075,
    mat_tile: Optional[bpy.types.Material] = None,
    mat_ridge: Optional[bpy.types.Material] = None,
    mat_soffit: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Create an authentic Korean `팔작지붕` (hip-and-gable Giwa roof) with:
      - Concave sweeping curved slope (`현수선 곡면`)
      - Upward-curved corner eaves (`추녀 앙곡 & 안허리곡`)
      - Upper triangular `합각` gable recessed panels
      - Raised `용마루` main ridge + 4 `내림마루 / 추녀마루` hip ribs + end finials (`망와/취두`).
    Width spans X (main ridge runs along X), Depth spans Y.
    """
    if mat_tile is None:
        mat_tile = get_pbr_material("giwa_tile")
    if mat_ridge is None:
        mat_ridge = get_pbr_material("giwa_ridge")
    if mat_soffit is None:
        mat_soffit = get_pbr_material("dancheong_green")

    bm = bmesh.new()
    hw = 0.5 * float(width)
    hd = 0.5 * float(depth)
    hh = float(height)
    th = max(0.035, float(thickness))
    ridge_hw = hw * max(0.24, min(0.76, float(gable_ratio)))

    # 7x7 grid over [-1..1]x[-1..1] sculpted into concave hip-and-gable profile
    nx, ny = 7, 7
    top_grid: List[List[bmesh.types.BMVert]] = []
    bot_grid: List[List[bmesh.types.BMVert]] = []

    for iy in range(ny):
        vy = -1.0 + (2.0 * iy) / float(ny - 1)
        row_t, row_b = [], []
        for ix in range(nx):
            ux = -1.0 + (2.0 * ix) / float(nx - 1)
            ax, ay = abs(ux), abs(vy)

            # Hip-and-gable height field: main ridge spans |x| <= gable_ratio at y=0
            gx = max(0.0, (ax - gable_ratio) / max(1e-4, 1.0 - gable_ratio))
            r_dist = max(ay, gx * 0.92 + ay * 0.16)
            r_clamped = min(1.0, r_dist)

            # Concave Korean giwa curve (steep near ridge, flaring gently toward eaves)
            slope_z = hh * ((1.0 - r_clamped) ** 1.38)

            # Upward corner eave lift (`앙곡` at corners ax*ay -> 1) + subtle `안허리곡` outward flare
            corner_fac = (ax ** 1.6) * (ay ** 1.6)
            edge_fac = max(ax, ay) ** 2.2
            z_lift = float(eave_lift) * (0.25 * edge_fac + 0.95 * corner_fac)

            flare = 1.0 + 0.045 * corner_fac
            px = ux * hw * flare
            py = vy * hd * flare
            pz = slope_z + z_lift

            row_t.append(bm.verts.new((px, py, pz + th)))
            row_b.append(bm.verts.new((px * 0.985, py * 0.985, pz)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            f_top = bm.faces.new((
                top_grid[iy][ix],
                top_grid[iy][ix + 1],
                top_grid[iy + 1][ix + 1],
                top_grid[iy + 1][ix],
            ))
            f_top.material_index = 0
            f_bot = bm.faces.new((
                bot_grid[iy][ix],
                bot_grid[iy + 1][ix],
                bot_grid[iy + 1][ix + 1],
                bot_grid[iy][ix + 1],
            ))
            f_bot.material_index = 2

    # Perimeter eave fascia connecting top_grid and bot_grid
    perim_indices: List[Tuple[int, int]] = []
    for ix in range(nx - 1):
        perim_indices.append((0, ix))
    for iy in range(ny - 1):
        perim_indices.append((iy, nx - 1))
    for ix in range(nx - 1, 0, -1):
        perim_indices.append((ny - 1, ix))
    for iy in range(ny - 1, 0, -1):
        perim_indices.append((iy, 0))

    n_per = len(perim_indices)
    for k in range(n_per):
        iy0, ix0 = perim_indices[k]
        iy1, ix1 = perim_indices[(k + 1) % n_per]
        f_edge = bm.faces.new((
            bot_grid[iy0][ix0],
            bot_grid[iy1][ix1],
            top_grid[iy1][ix1],
            top_grid[iy0][ix0],
        ))
        f_edge.material_index = 1

    # Helper to append a raised ridge strip along polyline in BMesh (material_index = 1)
    def _append_ridge_strip(pts_3d: Sequence[Vector], half_w: float, r_h: float):
        if len(pts_3d) < 2:
            return
        loops_r: List[Tuple[bmesh.types.BMVert, ...]] = []
        for idx, pt in enumerate(pts_3d):
            if idx == 0:
                tang = (pts_3d[1] - pts_3d[0]).normalized()
            elif idx == len(pts_3d) - 1:
                tang = (pts_3d[-1] - pts_3d[-2]).normalized()
            else:
                tang = (pts_3d[idx + 1] - pts_3d[idx - 1]).normalized()
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((0.0, 1.0, 0.0))
            else:
                side.normalize()
            v_bl = bm.verts.new(pt - side * half_w + Vector((0.0, 0.0, -0.01)))
            v_br = bm.verts.new(pt + side * half_w + Vector((0.0, 0.0, -0.01)))
            v_tr = bm.verts.new(pt + side * (half_w * 0.72) + Vector((0.0, 0.0, r_h)))
            v_tl = bm.verts.new(pt - side * (half_w * 0.72) + Vector((0.0, 0.0, r_h)))
            loops_r.append((v_bl, v_br, v_tr, v_tl))

        for i in range(len(loops_r) - 1):
            a, b = loops_r[i], loops_r[i + 1]
            for q in (
                (a[3], a[2], b[2], b[3]),
                (a[0], a[1], b[1], b[0]),
                (a[1], a[2], b[2], b[1]),
                (a[3], b[3], b[0], a[0]),
            ):
                bm.faces.new(q).material_index = 1
        bm.faces.new((loops_r[0][0], loops_r[0][3], loops_r[0][2], loops_r[0][1])).material_index = 1
        bm.faces.new((loops_r[-1][0], loops_r[-1][1], loops_r[-1][2], loops_r[-1][3])).material_index = 1

    # Main ridge (`용마루`) with upturned `취두` ends
    z_top = hh + th
    _append_ridge_strip([
        Vector((-ridge_hw - 0.05, 0.0, z_top + 0.05)),
        Vector((-ridge_hw * 0.5, 0.0, z_top - 0.005)),
        Vector((0.0, 0.0, z_top - 0.012)),
        Vector((+ridge_hw * 0.5, 0.0, z_top - 0.005)),
        Vector((+ridge_hw + 0.05, 0.0, z_top + 0.05)),
    ], half_w=0.055, r_h=0.085)

    # 4 corner hip ridges (`추녀마루`)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p_start = Vector((sx * ridge_hw, 0.0, z_top - 0.01))
            p_mid = Vector((sx * (0.5 * (ridge_hw + hw)), sy * 0.52 * hd, 0.42 * hh + th + 0.02))
            p_end = Vector((sx * hw * 1.045, sy * hd * 1.045, float(eave_lift) * 1.20 + th))
            _append_ridge_strip([p_start, p_mid, p_end], half_w=0.040, r_h=0.055)

    rot_m = Euler((0.0, 0.0, math.radians(float(rot_z))), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation((float(center_xy[0]), float(center_xy[1]), float(base_z))) @ rot_m,
        verts=list(bm.verts),
    )
    obj = create_mesh_obj(name, bm, material=[mat_tile, mat_ridge, mat_soffit])
    return set_smooth_curved(obj, z_thresh=0.95)


def add_choga_thatch_roof(
    name: str,
    width: float,
    depth: float,
    height: float,
    base_z: float,
    center_xy: Tuple[float, float] = (0.0, 0.0),
    rot_z: float = 0.0,
    mat_thatch: Optional[bpy.types.Material] = None,
    mat_rope: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Create a plump, warm rounded Korean `초가지붕` (rice-straw thatched roof) with
    thick rolled eave cushion, `용마름` woven ridge roll, and `새끼줄` rope grid bands.
    """
    if mat_thatch is None:
        mat_thatch = get_pbr_material("thatch_straw")
    if mat_rope is None:
        mat_rope = get_pbr_material("straw_sack")

    bm = bmesh.new()
    hw, hd, hh = 0.5 * float(width), 0.5 * float(depth), float(height)
    n_rings = 5
    n_az = 16

    rings: List[List[bmesh.types.BMVert]] = []
    # Slight tucked underside lip -> thick rounded eave -> plump convex dome -> ridge
    prof = [
        (0.92, -0.02),
        (1.02, 0.08),
        (0.86, 0.42),
        (0.56, 0.78),
        (0.24, 0.98),
    ]
    for sc, zf in prof:
        row = []
        for i in range(n_az):
            ang = (2.0 * math.pi * i) / float(n_az)
            # Superellipse rounded rectangle so thatch looks soft & organic, never boxy
            ca, sa = math.cos(ang), math.sin(ang)
            rx = math.copysign(abs(ca) ** 0.78, ca) * hw * sc
            ry = math.copysign(abs(sa) ** 0.78, sa) * hd * sc
            # Elongate slightly toward X ridge near top
            if zf > 0.7:
                rx = math.copysign(max(abs(rx), hw * 0.36 * abs(ca)), ca)
            row.append(bm.verts.new((rx, ry, hh * zf)))
        rings.append(row)

    apex_l = bm.verts.new((-hw * 0.26, 0.0, hh * 1.03))
    apex_r = bm.verts.new((+hw * 0.26, 0.0, hh * 1.03))

    for r_i in range(len(rings) - 1):
        for i in range(n_az):
            ni = (i + 1) % n_az
            f = bm.faces.new((rings[r_i][i], rings[r_i][ni], rings[r_i + 1][ni], rings[r_i + 1][i]))
            f.material_index = 1 if r_i == 2 and (i % 2 == 0) else 0

    top_r = rings[-1]
    for i in range(n_az):
        ni = (i + 1) % n_az
        ap = apex_r if (top_r[i].co.x + top_r[ni].co.x) >= 0.0 else apex_l
        bm.faces.new((top_r[i], top_r[ni], ap)).material_index = 1
    # Fill middle ridge triangles between apex_l and apex_r
    mid_top = min(range(n_az), key=lambda k: abs(top_r[k].co.x) + (0.0 if top_r[k].co.y > 0 else 10.0))
    mid_bot = min(range(n_az), key=lambda k: abs(top_r[k].co.x) + (0.0 if top_r[k].co.y < 0 else 10.0))
    try:
        bm.faces.new((apex_l, apex_r, top_r[mid_top])).material_index = 1
        bm.faces.new((apex_r, apex_l, top_r[mid_bot])).material_index = 1
    except ValueError:
        pass

    bm.faces.new(list(reversed(rings[0]))).material_index = 0

    rot_m = Euler((0.0, 0.0, math.radians(float(rot_z))), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation((float(center_xy[0]), float(center_xy[1]), float(base_z))) @ rot_m,
        verts=list(bm.verts),
    )
    obj = create_mesh_obj(name, bm, material=[mat_thatch, mat_rope])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def add_conical_hat(
    name: str,
    radius: float,
    height: float,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    brim_flat: float = 0.0,
    segments: int = 12,
    mat_main: Optional[bpy.types.Material] = None,
    mat_trim: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Create either a Joseon `전립` (brim_flat > 0: wide flat brim + domed crown)
    or a Japanese `진가사` (brim_flat == 0: sweeping conical war-hat with rim band).
    """
    if mat_main is None:
        mat_main = get_pbr_material("jeonrip_felt")
    if mat_trim is None:
        mat_trim = get_pbr_material("dancheong_red")

    bm = bmesh.new()
    segs = max(8, int(segments))
    r = float(radius)
    h = float(height)

    if brim_flat > 0.01:
        # Joseon Jeonrip: wide flat brim + rounded crown dome + top finial
        prof = [
            (r, 0.0, 1),
            (r * 0.96, 0.018, 0),
            (r * (1.0 - float(brim_flat)), 0.024, 1),
            (r * (1.0 - float(brim_flat)) * 0.92, h * 0.58, 0),
            (r * 0.22, h * 0.94, 0),
        ]
    else:
        # Sengoku Jingasa conical war-hat
        prof = [
            (r, 0.0, 1),
            (r * 0.72, h * 0.36, 0),
            (r * 0.34, h * 0.78, 0),
            (r * 0.10, h * 0.98, 1),
        ]

    rings: List[List[bmesh.types.BMVert]] = []
    ring_mats: List[int] = []
    for rad, zz, midx in prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((rad * math.cos(th), rad * math.sin(th), zz)))
        rings.append(row)
        ring_mats.append(midx)

    apex = bm.verts.new((0.0, 0.0, h))
    bot_center = bm.verts.new((0.0, 0.0, 0.005))

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = ring_mats[ri]

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], apex)).material_index = 1
        bm.faces.new((rings[0][ni], rings[0][i], bot_center)).material_index = 0

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = create_mesh_obj(name, bm, material=[mat_main, mat_trim])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj
