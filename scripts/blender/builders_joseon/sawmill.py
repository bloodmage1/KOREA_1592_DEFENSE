#!/usr/bin/env python3
"""
1592 Joseon Dynasty Timber Sawmill (`sawmill` — 조선 제재소 · 목재소)
Procedural Blender 5.3.1 BMesh Builder, Mechanical Armature Rigger, and NLA Animator.

Historical Concept (2x2m Footprint, <= 2500 Triangles):
  - Dressed Joseon `장대석` granite ashlar curb terrace + warm sandy-ochre workshop floor
  - Open-sided 4-column red-pine timber pavilion (`개방형 적송 기둥 맞배지붕 작업각`) on carved
    octagonal `주춧돌` plinths with exposed `서까래` rafters, `박공널` gable bargeboards,
    and concave Korean `기와` roof with raised `수키와` ribs & weathered terracotta repair tiles
  - Heavy notched timber log carriage (`통나무 받침 작업대`) & advancing kerfed red-pine trunk
  - Giant reciprocating Korean sash frame saw (`전통 거두리톱 / 틀톱 기계`) with 3 serrated
    steel blades, twisted `새끼줄` rope tensioner, overhead rocker lever (`상부 흔들 지렛대`),
    6-spoked flywheel crank (`물레 크랭크 바퀴`), and iron-strapped pitman connecting rod
  - Barked red-pine raw log pile (`적송 원목 더미`), freshly-sawn golden square lumber stack
    (`켠 각재 적재대`), X-sawbuck trestle, golden sawdust mound + active chip spray, staved
    wooden water bucket, and Joseon carpenter's axe & steel square.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders import _common as _base_common
from builders_joseon import _joseon_common as C


ASSET_ID = "sawmill"
REQUIRED_ANIMS = ["Idle", "Operate"]


# ==============================================================================
# CUSTOM BMESH SCULPTING HELPERS FOR 1592 JOSEON SAWMILL
# ==============================================================================

def _add_octagonal_juchutdol(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    r_bot: float = 0.088,
    r_top: float = 0.068,
    height: float = 0.075,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Carved Joseon octagonal granite column base stone (`주춧돌`)."""
    obj = C.add_tapered_cylinder(
        name=name,
        r_bottom=r_bot,
        r_top=r_top,
        height=height,
        vertices=8,
        center=(center_xy[0], center_xy[1], base_z + 0.5 * height),
        rot_deg=(0.0, 0.0, 22.5),
        bevel_width=0.010,
        material=material,
    )
    return obj


def _add_korean_matbae_giwa_roof(
    name: str,
    center_xy: Tuple[float, float],
    width_x: float,
    length_y: float,
    base_z: float,
    rise_h: float,
    mat_giwa: bpy.types.Material,
    mat_ridge: bpy.types.Material,
    mat_patch: bpy.types.Material,
    mat_timber: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sculpt an authentic Korean `맞배지붕` (concave gable Giwa roof, ridge running along Y)
    with upward gable-end curve (`앙곡`), raised `수키와` tile ribs, `수막새` eave tips,
    scattered weathered terracotta repair tiles, `용마루` ridge + `망와` finials, and
    `박공널` timber gable bargeboards.
    """
    objs: List[bpy.types.Object] = []
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hw = 0.5 * float(width_x)
    hl = 0.5 * float(length_y)
    hh = float(rise_h)
    thick = 0.055

    bm = bmesh.new()
    # Materials: 0 = giwa_tile, 1 = giwa_ridge, 2 = mat_patch (weathered repair tiles), 3 = mat_timber (soffit)
    # 7 tile bays per slope aligned directly with the 8 `수키와` ribs!
    n_bays = 6
    u_left = [-1.0 + (0.96 * i) / float(n_bays) for i in range(n_bays + 1)]   # -1.0 .. -0.04
    u_right = [+0.04 + (0.96 * i) / float(n_bays) for i in range(n_bays + 1)]  # +0.04 .. +1.0
    u_vals = u_left + u_right
    ny = 6

    v_vals = [-1.0 + (2.0 * j) / float(ny - 1) for j in range(ny)]

    top_g: List[List[bmesh.types.BMVert]] = []
    bot_g: List[List[bmesh.types.BMVert]] = []

    for v in v_vals:
        av = abs(v)
        # Subtle Korean `앙곡` upward lift toward -Y and +Y gable verges
        gable_lift = 0.046 * (av ** 2.1)
        y_flare = 1.0 + 0.024 * (av ** 2.0)
        row_t, row_b = [], []
        for u in u_vals:
            au = abs(u)
            # Concave catenary roof curve (`현수선 곡면`: steeper near ridge, flaring out toward eaves)
            slope_z = hh * ((1.0 - au) ** 1.32)
            eave_kick = 0.022 * (au ** 2.4)
            px = cx + u * hw
            py = cy + v * hl * y_flare
            pz = base_z + slope_z + gable_lift + eave_kick
            row_t.append(bm.verts.new((px, py, pz + thick)))
            row_b.append(bm.verts.new((px * 0.992 + cx * 0.008, py * 0.995 + cy * 0.005, pz)))
        top_g.append(row_t)
        bot_g.append(row_b)

    # Subtle scattered weathered wood/clay replacement tiles tucked naturally between `수키와` ribs
    patch_cells = {
        (2, 1), (3, 3),                   # -X slope scattered single tiles
        (9, 3), (10, 3), (10, 4),         # +X slope upper-right cluster (matches Nano Banana sheet!)
        (8, 1), (9, 1),                   # +X slope lower-left weathered tiles
    }

    ncols = len(u_vals)
    for j in range(ny - 1):
        for i in range(ncols - 1):
            ft = bm.faces.new((top_g[j][i], top_g[j][i + 1], top_g[j + 1][i + 1], top_g[j + 1][i]))
            ft.material_index = 2 if (i, j) in patch_cells else 0
            fb = bm.faces.new((bot_g[j][i], bot_g[j + 1][i], bot_g[j + 1][i + 1], bot_g[j][i + 1]))
            fb.material_index = 3

    # Perimeter fascia edges
    for j in range(ny - 1):
        # -X eave edge (i = 0)
        bm.faces.new((bot_g[j][0], top_g[j][0], top_g[j + 1][0], bot_g[j + 1][0])).material_index = 1
        # +X eave edge (i = ncols - 1)
        ic = ncols - 1
        bm.faces.new((bot_g[j][ic], bot_g[j + 1][ic], top_g[j + 1][ic], top_g[j][ic])).material_index = 1

    for i in range(ncols - 1):
        # -Y gable verge (j = 0)
        bm.faces.new((bot_g[0][i], bot_g[0][i + 1], top_g[0][i + 1], top_g[0][i])).material_index = 1
        # +Y gable verge (j = ny - 1)
        jr = ny - 1
        bm.faces.new((bot_g[jr][i], top_g[jr][i], top_g[jr][i + 1], bot_g[jr][i + 1])).material_index = 1

    # Raised `수키와` round tile ribs running down both slopes (7 ribs per slope)
    n_ribs = 7
    for r_idx in range(n_ribs):
        v_rib = -0.90 + (1.80 * r_idx) / float(n_ribs - 1)
        av = abs(v_rib)
        gable_lift = 0.048 * (av ** 2.1)
        py = cy + v_rib * hl * (1.0 + 0.025 * (av ** 2.0))
        rib_hw = 0.019
        rib_h = 0.024

        for side in (-1.0, 1.0):
            u_steps = (0.04, 0.36, 0.68, 1.01)
            loops = []
            for us in u_steps:
                slope_z = hh * ((1.0 - min(1.0, us)) ** 1.32) + 0.022 * (min(1.0, us) ** 2.4)
                px = cx + side * us * hw
                pz = base_z + slope_z + gable_lift + thick - 0.004
                v0 = bm.verts.new((px, py - rib_hw, pz))
                v1 = bm.verts.new((px, py + rib_hw, pz))
                v2 = bm.verts.new((px, py + rib_hw * 0.65, pz + rib_h))
                v3 = bm.verts.new((px, py - rib_hw * 0.65, pz + rib_h))
                loops.append((v0, v1, v2, v3))
            for k in range(len(loops) - 1):
                a, b = loops[k], loops[k + 1]
                if side > 0:
                    bm.faces.new((a[3], a[2], b[2], b[3])).material_index = 1
                    bm.faces.new((a[1], b[1], b[2], a[2])).material_index = 1
                    bm.faces.new((a[0], a[3], b[3], b[0])).material_index = 1
                else:
                    bm.faces.new((a[2], a[3], b[3], b[2])).material_index = 1
                    bm.faces.new((a[2], b[2], b[1], a[1])).material_index = 1
                    bm.faces.new((a[3], a[0], b[0], b[3])).material_index = 1
            # Eave end cap (`수막새`)
            end_l = loops[-1]
            if side > 0:
                bm.faces.new((end_l[0], end_l[1], end_l[2], end_l[3])).material_index = 1
            else:
                bm.faces.new((end_l[1], end_l[0], end_l[3], end_l[2])).material_index = 1

    # Main `용마루` ridge beam along Y with upturned `망와` finials at -Y and +Y ends
    ridge_pts = [
        (-1.03, hh + thick + 0.055, 0.085),
        (-0.90, hh + thick + 0.020, 0.068),
        (-0.45, hh + thick - 0.004, 0.064),
        (0.00, hh + thick - 0.010, 0.064),
        (+0.45, hh + thick - 0.004, 0.064),
        (+0.90, hh + thick + 0.020, 0.068),
        (+1.03, hh + thick + 0.055, 0.085),
    ]
    r_loops = []
    rw = 0.052
    for vr, zr_base, rh in ridge_pts:
        py = cy + vr * hl
        pz = base_z + zr_base
        v_bl = bm.verts.new((cx - rw, py, pz - 0.015))
        v_br = bm.verts.new((cx + rw, py, pz - 0.015))
        v_tr = bm.verts.new((cx + rw * 0.74, py, pz + rh))
        v_tl = bm.verts.new((cx - rw * 0.74, py, pz + rh))
        r_loops.append((v_bl, v_br, v_tr, v_tl))
    for k in range(len(r_loops) - 1):
        a, b = r_loops[k], r_loops[k + 1]
        bm.faces.new((a[3], a[2], b[2], b[3])).material_index = 1
        bm.faces.new((a[1], b[1], b[2], a[2])).material_index = 1
        bm.faces.new((a[0], a[3], b[3], b[0])).material_index = 1
    bm.faces.new((r_loops[0][0], r_loops[0][1], r_loops[0][2], r_loops[0][3])).material_index = 1
    bm.faces.new((r_loops[-1][1], r_loops[-1][0], r_loops[-1][3], r_loops[-1][2])).material_index = 1

    roof_obj = C.create_mesh_obj(name, bm, material=[mat_giwa, mat_ridge, mat_patch, mat_timber])
    C.set_smooth_curved(roof_obj, z_thresh=0.96)
    objs.append(roof_obj)

    # Gable timber bargeboards (`박공널`) & end verge rafters at -Y and +Y ends
    slope_deg = math.degrees(math.atan2(hh - 0.02, hw))
    barge_len = math.hypot(hw * 1.02, hh)
    for sy_idx, sy in enumerate((-1.0, 1.0)):
        gy = cy + sy * (hl * 0.99)
        for sx_idx, sx in enumerate((-1.0, 1.0)):
            objs.append(C.add_chamfered_beam(
                f"{name}_barge_{sy_idx}_{sx_idx}",
                size=(barge_len, 0.036, 0.075),
                center=(cx + sx * 0.50 * hw, gy, base_z + 0.48 * hh + 0.01),
                rot_deg=(0.0, sx * slope_deg, 0.0),
                chamfer=0.008,
                material=mat_timber,
            ))

    # Projecting eave rafters (`서까래`) visible beneath -X and +X eaves
    for r_i in range(6):
        ry = cy + (-0.82 + (1.64 * r_i) / 5.0) * hl
        for sx_idx, sx in enumerate((-1.0, 1.0)):
            objs.append(C.add_chamfered_beam(
                f"{name}_rafter_{r_i}_{sx_idx}",
                size=(barge_len * 1.02, 0.042, 0.042),
                center=(cx + sx * 0.51 * hw, ry, base_z + 0.46 * hh - 0.015),
                rot_deg=(0.0, sx * slope_deg, 0.0),
                chamfer=0.010,
                material=mat_timber,
            ))

    return objs


def _add_barked_pine_log(
    name: str,
    center: Tuple[float, float, float],
    length_y: float,
    r_front: float,
    r_back: float,
    rot_deg: Tuple[float, float, float],
    mat_bark: bpy.types.Material,
    mat_cut: bpy.types.Material,
    segs: int = 9,
) -> bpy.types.Object:
    """Barked red-pine log along Y with bright freshly-cut golden heartwood end faces."""
    bm = bmesh.new()
    hl = 0.5 * float(length_y)
    bevel_inset = 0.014
    rings_spec = [
        (-hl, r_front * 0.88, 1),
        (-hl + bevel_inset, r_front, 0),
        (0.0, 0.5 * (r_front + r_back) * 1.02, 0),
        (+hl - bevel_inset, r_back, 0),
        (+hl, r_back * 0.88, 1),
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    for yy, rr, _ in rings_spec:
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / float(segs)
            # Slight organic trunk irregularity
            wobble = 1.0 + 0.035 * math.sin(ang * 3.0 + yy * 5.0)
            row.append(bm.verts.new((rr * wobble * math.cos(ang), yy, rr * wobble * math.sin(ang))))
        rings.append(row)

    for ri in range(len(rings) - 1):
        mat_i = 1 if (ri == 0 or ri == len(rings) - 2) else 0
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri + 1][i], rings[ri + 1][ni], rings[ri][ni])).material_index = mat_i

    bm.faces.new(rings[0]).material_index = 1
    bm.faces.new(list(reversed(rings[-1]))).material_index = 1

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_bark, mat_cut])
    for p in obj.data.polygons:
        p.use_smooth = abs(p.normal.y) < 0.85
    return obj


def _add_kerfed_active_log(
    name: str,
    center: Tuple[float, float, float],
    length_y: float,
    radius: float,
    mat_bark: bpy.types.Material,
    mat_cut: bpy.types.Material,
) -> bpy.types.Object:
    """
    Active red-pine log on the sawmill carriage with a deep lengthwise saw-kerf channel
    already sliced into its front (-Y) half, exposing golden sawn interior wood.
    """
    bm = bmesh.new()
    hl = 0.5 * float(length_y)
    r = float(radius)

    # Cross-section angles around Y axis (0 = +Z top, clockwise around +Y)
    # Split top (+Z) into left/right lips so we can indent a lengthwise saw kerf on the front half!
    kerf_hw = 0.022
    kerf_depth = r * 1.05
    y_stations = [-hl, -hl + 0.016, -0.06, +0.02, +hl - 0.016, +hl]

    # 12-vertex profile per Y station:
    # idx 0: right kerf bottom, idx 1: right kerf lip, idx 2..10: outer bark circle, idx 10: left kerf lip, idx 11: left kerf bottom
    outer_angles = [
        math.radians(14),
        math.radians(48),
        math.radians(90),
        math.radians(132),
        math.radians(180),
        math.radians(228),
        math.radians(270),
        math.radians(312),
        math.radians(346),
    ]

    rings: List[List[bmesh.types.BMVert]] = []
    for st_i, yy in enumerate(y_stations):
        end_scale = 0.90 if (st_i == 0 or st_i == len(y_stations) - 1) else 1.0
        # Front half (yy <= -0.02) has deep open saw kerf; rear half closes smoothly
        is_kerfed = yy < -0.01
        kd = kerf_depth if is_kerfed else 0.012
        khw = kerf_hw if is_kerfed else 0.005

        pts_xz: List[Tuple[float, float]] = [
            (+khw * 0.65, (r - kd) * end_scale),
            (+khw, r * 0.985 * end_scale),
        ]
        for ang in outer_angles:
            pts_xz.append((r * end_scale * math.sin(ang), r * end_scale * math.cos(ang)))
        pts_xz.extend([
            (-khw, r * 0.985 * end_scale),
            (-khw * 0.65, (r - kd) * end_scale),
        ])

        row = [bm.verts.new((px, yy, pz)) for (px, pz) in pts_xz]
        rings.append(row)

    n_prof = len(rings[0])
    for ri in range(len(rings) - 1):
        is_cap_bevel = (ri == 0 or ri == len(rings) - 2)
        for i in range(n_prof):
            ni = (i + 1) % n_prof
            # Indices 11->0, 0->1, 10->11 are interior golden kerf walls!
            is_kerf_wall = i in (0, 10, 11)
            f = bm.faces.new((rings[ri][i], rings[ri + 1][i], rings[ri + 1][ni], rings[ri][ni]))
            f.material_index = 1 if (is_cap_bevel or is_kerf_wall) else 0

    # Front (-Y) and back (+Y) end-grain faces (split into left & right of kerf so polygon stays convex)
    r0 = rings[0]
    bm.faces.new([r0[0], r0[1], r0[2], r0[3], r0[4], r0[5], r0[6]]).material_index = 1
    bm.faces.new([r0[6], r0[7], r0[8], r0[9], r0[10], r0[11], r0[0]]).material_index = 1

    r_last = rings[-1]
    bm.faces.new(list(reversed([r_last[0], r_last[1], r_last[2], r_last[3], r_last[4], r_last[5], r_last[6]]))).material_index = 1
    bm.faces.new(list(reversed([r_last[6], r_last[7], r_last[8], r_last[9], r_last[10], r_last[11], r_last[0]]))).material_index = 1

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_bark, mat_cut])
    for p in obj.data.polygons:
        p.use_smooth = (p.material_index == 0)
    return obj


def _add_serrated_saw_blade(
    name: str,
    x_pos: float,
    y_center: float,
    z_bot: float,
    z_top: float,
    blade_depth_y: float,
    n_teeth: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Vertical steel frame-saw blade with triangular cutting teeth facing -Y."""
    bm = bmesh.new()
    ht = 0.0045
    y_back = y_center + 0.5 * blade_depth_y
    y_front = y_center - 0.5 * blade_depth_y
    tooth_tip_y = y_front - 0.018

    h_span = z_top - z_bot
    dz = h_span / float(n_teeth)

    # Build spine strip + serrated tooth triangles
    for side_x in (-ht, +ht):
        pass

    back_l: List[bmesh.types.BMVert] = []
    back_r: List[bmesh.types.BMVert] = []
    front_l: List[bmesh.types.BMVert] = []
    front_r: List[bmesh.types.BMVert] = []

    for i in range(n_teeth * 2 + 1):
        zz = z_bot + 0.5 * dz * i
        yy = tooth_tip_y if (i % 2 == 1) else y_front
        back_l.append(bm.verts.new((x_pos - ht, y_back, zz)))
        back_r.append(bm.verts.new((x_pos + ht, y_back, zz)))
        front_l.append(bm.verts.new((x_pos - ht * 0.45, yy, zz)))
        front_r.append(bm.verts.new((x_pos + ht * 0.45, yy, zz)))

    n_pts = len(back_l)
    for i in range(n_pts - 1):
        bm.faces.new((back_l[i], back_l[i + 1], front_l[i + 1], front_l[i]))
        bm.faces.new((back_r[i], front_r[i], front_r[i + 1], back_r[i + 1]))
        bm.faces.new((back_l[i], back_r[i], back_r[i + 1], back_l[i + 1]))
        bm.faces.new((front_l[i], front_l[i + 1], front_r[i + 1], front_r[i]))

    bm.faces.new((back_l[0], front_l[0], front_r[0], back_r[0]))
    bm.faces.new((back_l[-1], back_r[-1], front_r[-1], front_l[-1]))

    return C.create_mesh_obj(name, bm, material=material)


def _add_spoked_crank_wheel(
    name: str,
    axle_center: Tuple[float, float, float],
    radius: float,
    rim_thickness_x: float,
    crank_pin_x: float,
    crank_radius: float,
    mat_wood: bpy.types.Material,
    mat_dark_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_brass: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build the spoked wooden flywheel & eccentric crank mechanism (`물레 크랭크 바퀴`)
    in the Y-Z plane centered at `axle_center`:
      - 14-segment chamfered wooden felloe rim + outer forged iron tire band
      - Iron-collared central wooden hub + axle shaft
      - 6 chamfered wooden spokes
      - Heavy forged iron counterweight crescent at 180° (bottom in rest) +
        reinforced crank throw arm & gleaming brass eccentric crank pin at 0° (top in rest)
        so 0° / 90° / 180° / 270° rotation quadrants read unmistakably!
    """
    objs: List[bpy.types.Object] = []
    cx, cy, cz = axle_center
    n_seg = 14
    r_outer = float(radius)
    r_inner = r_outer - 0.052
    r_tire = r_outer + 0.011
    hx = 0.5 * float(rim_thickness_x)

    # 1. Rim + Outer Iron Tire Band in a clean multi-material BMesh (warm oak felloe + thin iron tire)
    bm = bmesh.new()
    # mat 0: mat_wood, mat 1: mat_iron
    loops = []
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / float(n_seg)
        sy = math.sin(ang)
        sz = math.cos(ang)  # 0 rad = +Z (12 o'clock)
        # Subtle wooden counterweight thickening opposite crank pin (around 180°)
        is_cweight = abs(i - (n_seg // 2)) <= 1
        r_in_cur = (r_inner - 0.032) if is_cweight else r_inner

        v_il = bm.verts.new((cx - hx * 0.92, cy - r_in_cur * sy, cz + r_in_cur * sz))
        v_ir = bm.verts.new((cx + hx * 0.92, cy - r_in_cur * sy, cz + r_in_cur * sz))
        v_ol = bm.verts.new((cx - hx, cy - r_outer * sy, cz + r_outer * sz))
        v_or = bm.verts.new((cx + hx, cy - r_outer * sy, cz + r_outer * sz))
        v_tl = bm.verts.new((cx - hx * 1.03, cy - r_tire * sy, cz + r_tire * sz))
        v_tr = bm.verts.new((cx + hx * 1.03, cy - r_tire * sy, cz + r_tire * sz))
        loops.append((v_il, v_ir, v_ol, v_or, v_tl, v_tr, is_cweight))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        a = loops[i]
        b = loops[ni]
        # Keep side faces warm timber so wheel spokes & rim read crisply in sunlight; outer tread is forged iron!
        bm.faces.new((a[0], a[1], b[1], b[0])).material_index = 0
        bm.faces.new((a[0], b[0], b[2], a[2])).material_index = 0
        bm.faces.new((a[1], a[3], b[3], b[1])).material_index = 0
        bm.faces.new((a[4], b[4], b[5], a[5])).material_index = 1
        bm.faces.new((a[2], b[2], b[4], a[4])).material_index = 1
        bm.faces.new((a[3], a[5], b[5], b[3])).material_index = 1

    objs.append(C.create_mesh_obj(f"{name}_rim", bm, material=[mat_wood, mat_iron]))

    # 2. Central Hub & Axle Shaft (oriented along X)
    objs.append(C.add_tapered_cylinder(
        f"{name}_hub", 0.068, 0.068, rim_thickness_x + 0.045, vertices=10,
        center=(cx, cy, cz), rot_deg=(0.0, 90.0, 0.0), bevel_width=0.008, material=mat_dark_wood,
    ))
    objs.append(C.add_tapered_cylinder(
        f"{name}_axle", 0.032, 0.032, rim_thickness_x + 0.17, vertices=8,
        center=(cx, cy, cz), rot_deg=(0.0, 90.0, 0.0), bevel_width=0.005, material=mat_iron,
    ))

    # 3. 6 Spokes (angle 0° spoke is reinforced Crank Throw Arm!)
    n_spokes = 6
    spoke_len = r_inner - 0.045
    for s_i in range(n_spokes):
        ang_deg = (360.0 * s_i) / float(n_spokes)
        ang_rad = math.radians(ang_deg)
        mid_r = 0.045 + 0.5 * spoke_len
        sy = -mid_r * math.sin(ang_rad)
        sz = +mid_r * math.cos(ang_rad)
        is_crank_spoke = (s_i == 0)
        objs.append(C.add_chamfered_beam(
            f"{name}_spoke_{s_i}",
            size=(0.042 if is_crank_spoke else 0.032, 0.052 if is_crank_spoke else 0.036, spoke_len),
            center=(cx - (0.012 if is_crank_spoke else 0.0), cy + sy, cz + sz),
            rot_deg=(ang_deg, 0.0, 0.0),
            chamfer=0.006,
            material=mat_brass if is_crank_spoke else mat_wood,
        ))

    # 4. Eccentric Brass Crank Pin & Outer Hand-Crank Handle at 0° (12 o'clock: cy, cz + crank_radius)
    pin_span_x = abs(cx - crank_pin_x) + 0.055
    pin_mid_x = 0.5 * (cx + crank_pin_x) - 0.010
    objs.append(C.add_tapered_cylinder(
        f"{name}_crank_pin", 0.026, 0.026, pin_span_x, vertices=8,
        center=(pin_mid_x, cy, cz + crank_radius), rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.005, material=mat_brass,
    ))
    # Outer manual starting crank handle on +X face of wheel so wheel angle is doubly obvious
    objs.append(C.add_tapered_cylinder(
        f"{name}_outer_handle", 0.020, 0.018, 0.095, vertices=8,
        center=(cx + hx + 0.048, cy, cz + crank_radius), rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.004, material=mat_brass,
    ))

    return objs


def _add_sawdust_mound(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    rx: float,
    ry: float,
    height: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Low, wide granular conical sawdust drift (`톱밥 더미`) at realistic ~26° angle of repose."""
    bm = bmesh.new()
    segs = 12
    ring_specs = [
        (1.08, 0.00),
        (0.80, 0.24),
        (0.46, 0.64),
        (0.18, 0.92),
    ]
    rings = []
    for sc, zf in ring_specs:
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / float(segs)
            lump = 1.0 + 0.13 * math.sin(ang * 3.0 + 0.6) + 0.08 * math.cos(ang * 5.0)
            px = center_xy[0] + rx * sc * lump * math.cos(ang)
            py = center_xy[1] + ry * sc * lump * math.sin(ang)
            pz = base_z + height * zf
            row.append(bm.verts.new((px, py, pz)))
        rings.append(row)

    apex = bm.verts.new((center_xy[0] - 0.04 * rx, center_xy[1] + 0.04 * ry, base_z + height))
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], apex))
    bm.faces.new(list(reversed(rings[0])))

    obj = C.create_mesh_obj(name, bm, material=material)
    return obj


def _add_wooden_bucket(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    mat_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_water: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Staved wooden water bucket (`나무 물통`) with forged iron hoops and upright ears."""
    cx, cy = center_xy
    objs: List[bpy.types.Object] = []
    bm = bmesh.new()
    segs = 10
    r_bot, r_top, h = 0.072, 0.088, 0.145
    r_in = 0.074

    v_bot = [bm.verts.new((cx + r_bot * math.cos(2 * math.pi * i / segs), cy + r_bot * math.sin(2 * math.pi * i / segs), base_z)) for i in range(segs)]
    v_h1 = [bm.verts.new((cx + 0.078 * math.cos(2 * math.pi * i / segs), cy + 0.078 * math.sin(2 * math.pi * i / segs), base_z + 0.035)) for i in range(segs)]
    v_h2 = [bm.verts.new((cx + 0.081 * math.cos(2 * math.pi * i / segs), cy + 0.081 * math.sin(2 * math.pi * i / segs), base_z + 0.055)) for i in range(segs)]
    v_h3 = [bm.verts.new((cx + 0.086 * math.cos(2 * math.pi * i / segs), cy + 0.086 * math.sin(2 * math.pi * i / segs), base_z + 0.110)) for i in range(segs)]
    v_top = [bm.verts.new((cx + r_top * math.cos(2 * math.pi * i / segs), cy + r_top * math.sin(2 * math.pi * i / segs), base_z + h)) for i in range(segs)]
    v_in = [bm.verts.new((cx + r_in * math.cos(2 * math.pi * i / segs), cy + r_in * math.sin(2 * math.pi * i / segs), base_z + h - 0.025)) for i in range(segs)]

    bands = [(v_bot, v_h1, 0), (v_h1, v_h2, 1), (v_h2, v_h3, 0), (v_h3, v_top, 1), (v_top, v_in, 0)]
    for ra, rb, midx in bands:
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i])).material_index = midx

    bm.faces.new(v_in).material_index = 2
    bm.faces.new(list(reversed(v_bot))).material_index = 0
    bucket_obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron, mat_water])
    C.set_smooth_curved(bucket_obj)
    objs.append(bucket_obj)

    # Two upright bucket stave ears + crossbar handle
    for sx_idx, sx in enumerate((-1.0, 1.0)):
        objs.append(C.add_chamfered_beam(
            f"{name}_ear_{sx_idx}", size=(0.018, 0.026, 0.055),
            center=(cx + sx * 0.080, cy, base_z + h + 0.022),
            chamfer=0.004, material=mat_wood,
        ))
    objs.append(C.add_chamfered_beam(
        f"{name}_handle", size=(0.175, 0.016, 0.016),
        center=(cx, cy, base_z + h + 0.042),
        chamfer=0.004, material=mat_wood,
    ))
    return objs


def _world_delta_to_bone_loc(
    arm_obj: bpy.types.Object,
    bone_name: str,
    world_delta: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    """Convert a world-space (dx, dy, dz) offset into exact Bone Local Space for register_nla_clip."""
    bone = arm_obj.data.bones[bone_name]
    rot_inv = bone.matrix_local.to_3x3().inverted_safe()
    loc_v = rot_inv @ Vector(world_delta)
    return (round(float(loc_v.x), 5), round(float(loc_v.y), 5), round(float(loc_v.z), 5))


def _world_rot_to_bone_euler_deg(
    arm_obj: bpy.types.Object,
    bone_name: str,
    axis: str,
    angle_deg: float,
) -> Tuple[float, float, float]:
    """
    Convert a world-space rotation of `angle_deg` around World `axis` ('X', 'Y', or 'Z')
    into exact Bone Local XYZ Euler degrees. When the bone's head->tail points along +X,
    a World +X rotation maps cleanly to `(0.0, angle_deg, 0.0)` with zero Euler wrap!
    """
    bone = arm_obj.data.bones[bone_name]
    mb = bone.matrix_local.to_3x3()
    if axis == "X" and (mb.col[1] - Vector((1.0, 0.0, 0.0))).length < 1e-4:
        return (0.0, round(float(angle_deg), 4), 0.0)
    rw = Matrix.Rotation(math.radians(float(angle_deg)), 3, axis)
    rl = mb.inverted_safe() @ rw @ mb
    eul = rl.to_euler("XYZ")
    return (
        round(math.degrees(eul.x), 4),
        round(math.degrees(eul.y), 4),
        round(math.degrees(eul.z), 4),
    )


# ==============================================================================
# MAIN BUILDER: 1592 JOSEON SAWMILL
# ==============================================================================

def build_sawmill(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # --------------------------------------------------------------------------
    # 1. PBR Materials (High-Contrast Joseon Architectural & Lumber Palette)
    # --------------------------------------------------------------------------
    mat_granite = C.get_pbr_material("korean_granite")
    mat_dark_granite = C.get_pbr_material("dark_granite")
    mat_courtyard = C.custom_pbr_material(
        "mat_joseon_courtyard_earth",
        base_hex="#CBB082",
        metallic=0.0,
        roughness=0.86,
        noise_scale=18.0,
        color_var=0.18,
        rough_var=0.10,
        bump_strength=0.20,
        voronoi_mix=0.22,
    )
    mat_pine_timber = C.custom_pbr_material(
        "mat_joseon_red_pine",
        base_hex="#7A452A",
        metallic=0.0,
        roughness=0.62,
        noise_scale=16.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.22,
        voronoi_mix=0.10,
    )
    mat_dark_oak = C.custom_pbr_material(
        "mat_joseon_aged_oak",
        base_hex="#54301D",
        metallic=0.0,
        roughness=0.68,
        noise_scale=18.0,
        color_var=0.18,
        rough_var=0.14,
        bump_strength=0.22,
        voronoi_mix=0.12,
    )
    mat_pine_bark = C.custom_pbr_material(
        "mat_joseon_pine_bark",
        base_hex="#5E3522",
        metallic=0.0,
        roughness=0.86,
        noise_scale=22.0,
        color_var=0.24,
        rough_var=0.12,
        bump_strength=0.32,
        voronoi_mix=0.38,
    )
    mat_fresh_lumber = C.custom_pbr_material(
        "mat_joseon_fresh_lumber",
        base_hex="#E6C183",
        metallic=0.0,
        roughness=0.66,
        noise_scale=20.0,
        color_var=0.16,
        rough_var=0.10,
        bump_strength=0.16,
        voronoi_mix=0.08,
    )
    mat_sawdust = C.custom_pbr_material(
        "mat_joseon_sawdust_gold",
        base_hex="#EED296",
        metallic=0.0,
        roughness=0.88,
        noise_scale=32.0,
        color_var=0.16,
        rough_var=0.08,
        bump_strength=0.26,
        voronoi_mix=0.30,
    )
    mat_giwa = C.custom_pbr_material(
        "mat_joseon_giwa_slate",
        base_hex="#363D47",
        metallic=0.07,
        roughness=0.52,
        noise_scale=22.0,
        color_var=0.20,
        rough_var=0.15,
        bump_strength=0.24,
        voronoi_mix=0.32,
    )
    mat_giwa_ridge = C.custom_pbr_material(
        "mat_joseon_giwa_ridge",
        base_hex="#4D5560",
        metallic=0.06,
        roughness=0.58,
        noise_scale=18.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.20,
        voronoi_mix=0.28,
    )
    mat_clay_patch = C.custom_pbr_material(
        "mat_joseon_repair_tile",
        base_hex="#73553D",
        metallic=0.02,
        roughness=0.76,
        noise_scale=22.0,
        color_var=0.22,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.28,
    )
    mat_mech_oak = C.custom_pbr_material(
        "mat_joseon_mechanism_oak",
        base_hex="#AA6E42",
        metallic=0.0,
        roughness=0.58,
        noise_scale=16.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.18,
        voronoi_mix=0.10,
    )
    mat_steel = C.get_pbr_material("katana_steel")
    mat_iron = C.get_pbr_material("weathered_iron")
    mat_brass = C.get_pbr_material("dancheong_gold")
    mat_rope = C.get_pbr_material("straw_sack")
    mat_water = C.custom_pbr_material(
        "mat_bucket_water",
        base_hex="#4B6B78",
        metallic=0.12,
        roughness=0.14,
        noise_scale=14.0,
        color_var=0.10,
        rough_var=0.06,
        bump_strength=0.04,
        voronoi_mix=0.15,
    )

    parts: List[bpy.types.Object] = []

    def _add_static(objs_or_obj):
        if isinstance(objs_or_obj, (list, tuple)):
            for o in objs_or_obj:
                C.tag_rigid_bone(o, "Root")
                parts.append(o)
        else:
            C.tag_rigid_bone(objs_or_obj, "Root")
            parts.append(objs_or_obj)

    def _add_rigged(objs_or_obj, bone_name: str):
        if isinstance(objs_or_obj, (list, tuple)):
            for o in objs_or_obj:
                C.tag_rigid_bone(o, bone_name)
                parts.append(o)
        else:
            C.tag_rigid_bone(objs_or_obj, bone_name)
            parts.append(objs_or_obj)

    # --------------------------------------------------------------------------
    # 2. 2x2m Joseon Dressed Granite Terrace (`장대석 기단`) & Packed Earth Floor
    # --------------------------------------------------------------------------
    floor_z = 0.095
    # Underlying stone base pad (guarantees zero light leaks between ashlar curb stones)
    _add_static(C.add_chamfered_beam(
        "plinth_subbase",
        size=(1.90, 1.90, 0.088),
        center=(0.0, 0.0, 0.044),
        chamfer=0.010,
        bevel_long_only=False,
        material=mat_dark_granite,
    ))
    # Warm sandy-ochre workshop earthen floor
    _add_static(C.add_chamfered_beam(
        "courtyard_floor",
        size=(1.74, 1.74, 0.030),
        center=(0.0, 0.0, floor_z - 0.015),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_courtyard,
    ))

    # Individual dressed `장대석` granite curb blocks around the 1.94m x 1.94m perimeter
    curb_h = 0.106
    curb_w = 0.115
    edge_coord = 0.96 - 0.5 * curb_w  # 0.9025 (outer extent = ±0.96m inside 2x2m!)
    # 4 corner quoin blocks
    for sx_i, sx in enumerate((-1.0, 1.0)):
        for sy_i, sy in enumerate((-1.0, 1.0)):
            _add_static(C.add_chamfered_beam(
                f"curb_corner_{sx_i}_{sy_i}",
                size=(0.24, 0.24, curb_h),
                center=(sx * (0.96 - 0.12), sy * (0.96 - 0.12), 0.5 * curb_h),
                chamfer=0.012,
                bevel_long_only=False,
                material=mat_granite,
            ))
    # 2 long dressed `장대석` ashlar blocks along each of the 4 sides (authentic long granite curbstones!)
    seg_centers = (-0.365, +0.365)
    for idx, sc in enumerate(seg_centers):
        m_curb = mat_granite
        # -Y and +Y edges
        for sy_i, sy in enumerate((-1.0, 1.0)):
            _add_static(C.add_chamfered_beam(
                f"curb_x_{sy_i}_{idx}",
                size=(0.71, curb_w, curb_h),
                center=(sc, sy * edge_coord, 0.5 * curb_h),
                chamfer=0.011,
                material=m_curb,
            ))
        # -X and +X edges
        for sx_i, sx in enumerate((-1.0, 1.0)):
            _add_static(C.add_chamfered_beam(
                f"curb_y_{sx_i}_{idx}",
                size=(curb_w, 0.71, curb_h),
                center=(sx * edge_coord, sc, 0.5 * curb_h),
                chamfer=0.011,
                material=m_curb,
            ))

    # --------------------------------------------------------------------------
    # 3. Open-Sided 4-Post Red-Pine Timber Pavilion (`개방형 적송 기둥 작업각`)
    # --------------------------------------------------------------------------
    x_cols = (-0.43, +0.33)  # center_x = -0.05
    y_cols = (-0.64, +0.38)  # center_y = -0.13
    shed_cx = 0.5 * (x_cols[0] + x_cols[1])  # -0.05
    shed_cy = 0.5 * (y_cols[0] + y_cols[1])  # -0.13

    col_base_z = floor_z + 0.072  # 0.167
    col_top_z = 1.19
    col_h = col_top_z - col_base_z

    for xi, xc in enumerate(x_cols):
        for yi, yc in enumerate(y_cols):
            # Octagonal granite `주춧돌` plinth
            _add_static(_add_octagonal_juchutdol(
                f"juchutdol_{xi}_{yi}", (xc, yc), floor_z - 0.003,
                r_bot=0.088, r_top=0.068, height=0.075, material=mat_dark_granite,
            ))
            # Chamfered red-pine column (`기둥`)
            _add_static(C.add_chamfered_beam(
                f"column_{xi}_{yi}",
                size=(0.096, 0.096, col_h),
                center=(xc, yc, col_base_z + 0.5 * col_h),
                chamfer=0.018,
                material=mat_pine_timber,
            ))
            # Longitudinal & transverse diagonal knee braces (`귀잡이 / 까치발`)
            y_in = -1.0 if yc > shed_cy else +1.0
            x_in = -1.0 if xc > shed_cx else +1.0
            _add_static(C.add_chamfered_beam(
                f"brace_y_{xi}_{yi}",
                size=(0.048, 0.25, 0.052),
                center=(xc, yc + y_in * 0.11, col_top_z - 0.09),
                rot_deg=(-y_in * 42.0, 0.0, 0.0),
                chamfer=0.008,
                material=mat_dark_oak,
            ))
            _add_static(C.add_chamfered_beam(
                f"brace_x_{xi}_{yi}",
                size=(0.23, 0.048, 0.052),
                center=(xc + x_in * 0.10, yc, col_top_z - 0.10),
                rot_deg=(0.0, x_in * 42.0, 0.0),
                chamfer=0.008,
                material=mat_dark_oak,
            ))

    # Longitudinal `도리` plate beams along Y
    for xi, xc in enumerate(x_cols):
        _add_static(C.add_chamfered_beam(
            f"dori_beam_{xi}",
            size=(0.095, 1.26, 0.088),
            center=(xc, shed_cy, col_top_z + 0.040),
            chamfer=0.014,
            material=mat_pine_timber,
        ))

    # Transverse `대들보` tie beams at -Y and +Y gable bents + `동자주` king-posts + `종도리` ridge purlin
    ridge_purlin_z = 1.54
    for yi, yc in enumerate(y_cols):
        _add_static(C.add_chamfered_beam(
            f"daedeulbo_{yi}",
            size=(0.90, 0.092, 0.090),
            center=(shed_cx, yc, col_top_z + 0.025),
            chamfer=0.014,
            material=mat_pine_timber,
        ))
        kp_h = ridge_purlin_z - (col_top_z + 0.065)
        _add_static(C.add_chamfered_beam(
            f"kingpost_{yi}",
            size=(0.078, 0.078, kp_h),
            center=(shed_cx, yc, col_top_z + 0.065 + 0.5 * kp_h),
            chamfer=0.012,
            material=mat_dark_oak,
        ))

    _add_static(C.add_chamfered_beam(
        "ridge_purlin",
        size=(0.086, 1.32, 0.086),
        center=(shed_cx, shed_cy, ridge_purlin_z),
        chamfer=0.014,
        material=mat_pine_timber,
    ))

    # Korean `맞배지붕` concave Giwa roof with `수키와` ribs & terracotta repair patches
    _add_static(_add_korean_matbae_giwa_roof(
        name="pavilion_giwa_roof",
        center_xy=(shed_cx, shed_cy),
        width_x=1.16,
        length_y=1.38,
        base_z=1.19,
        rise_h=0.41,
        mat_giwa=mat_giwa,
        mat_ridge=mat_giwa_ridge,
        mat_patch=mat_clay_patch,
        mat_timber=mat_pine_timber,
    ))

    # --------------------------------------------------------------------------
    # 4. Log Carriage Trestle (`통나무 받침 작업대`) & Active Kerfed Log (`LogCarriage`)
    # --------------------------------------------------------------------------
    carr_x = -0.08
    # 3 heavy cross-sleepers (`받침 침목`)
    for s_i, sy in enumerate((-0.56, -0.10, +0.32)):
        _add_static(C.add_chamfered_beam(
            f"carriage_sleeper_{s_i}",
            size=(0.48, 0.095, 0.085),
            center=(carr_x, sy, floor_z + 0.042),
            chamfer=0.012,
            material=mat_dark_oak,
        ))
    # Twin longitudinal skid rails (`통나무 활주 레일`)
    rail_top_z = floor_z + 0.145  # 0.240
    for r_i, rx in enumerate((carr_x - 0.125, carr_x + 0.125)):
        _add_static(C.add_chamfered_beam(
            f"carriage_rail_{r_i}",
            size=(0.072, 1.06, 0.068),
            center=(rx, -0.13, floor_z + 0.080 + 0.031),
            chamfer=0.010,
            material=mat_pine_timber,
        ))
    # Wooden feed rollers under log
    for rl_i, rly in enumerate((-0.42, +0.16)):
        _add_static(C.add_tapered_cylinder(
            f"carriage_roller_{rl_i}",
            0.030, 0.030, 0.34, vertices=8,
            center=(carr_x, rly, rail_top_z + 0.008),
            rot_deg=(0.0, 90.0, 0.0), bevel_width=0.004, material=mat_dark_oak,
        ))

    # Active advancing kerfed red-pine log (`LogCarriage` bone)
    log_radius = 0.138
    log_center_z = rail_top_z + log_radius + 0.004  # 0.382
    log_center_y = -0.14
    _add_rigged(_add_kerfed_active_log(
        name="active_kerfed_pine_log",
        center=(carr_x, log_center_y, log_center_z),
        length_y=1.02,
        radius=log_radius,
        mat_bark=mat_pine_bark,
        mat_cut=mat_fresh_lumber,
    ), "LogCarriage")
    # Iron dogging clamp hooks riding with the log
    for dg_i, dgy in enumerate((-0.52, +0.26)):
        _add_rigged(C.add_chamfered_beam(
            f"log_dog_clamp_{dg_i}",
            size=(0.24, 0.028, 0.032),
            center=(carr_x, log_center_y + dgy, rail_top_z + 0.035),
            chamfer=0.005,
            material=mat_iron,
        ), "LogCarriage")

    # --------------------------------------------------------------------------
    # 5. Giant Frame Saw (`거두리톱 틀` — `SawFrame`), Guide Posts & `RockerArm`
    # --------------------------------------------------------------------------
    saw_y = -0.14
    guide_x_l = carr_x - 0.215  # -0.295
    guide_x_r = carr_x + 0.215  # +0.135

    # Stationary vertical slotted guide posts straddling the carriage
    guide_h = 1.09
    for gi, gx in enumerate((guide_x_l, guide_x_r)):
        _add_static(C.add_chamfered_beam(
            f"saw_guide_post_{gi}",
            size=(0.068, 0.084, guide_h),
            center=(gx, saw_y, floor_z + 0.5 * guide_h),
            chamfer=0.010,
            material=mat_dark_oak,
        ))
    # Top stationary guide cross-tie & overhead rocker pivot bracket
    _add_static(C.add_chamfered_beam(
        "saw_guide_header",
        size=(0.54, 0.078, 0.068),
        center=(carr_x, saw_y, floor_z + guide_h + 0.020),
        chamfer=0.010,
        material=mat_pine_timber,
    ))
    rocker_piv_y = +0.20
    rocker_piv_z = 1.16
    _add_static(C.add_chamfered_beam(
        "rocker_fulcrum_post",
        size=(0.12, 0.075, 0.16),
        center=(carr_x, rocker_piv_y, rocker_piv_z + 0.04),
        chamfer=0.010,
        material=mat_dark_oak,
    ))

    # Reciprocating Sash `SawFrame` (`거두리톱 틀` — warm bright seasoned oak so stroke pops!)
    sash_bot_z = 0.260
    sash_top_z = 0.875
    sash_mid_z = 0.5 * (sash_bot_z + sash_top_z)  # 0.5675
    stile_xl = carr_x - 0.170  # -0.250
    stile_xr = carr_x + 0.170  # +0.090
    sash_w = stile_xr - stile_xl + 0.056

    for si, sx in enumerate((stile_xl, stile_xr)):
        _add_rigged(C.add_chamfered_beam(
            f"sash_stile_{si}",
            size=(0.052, 0.058, sash_top_z - sash_bot_z + 0.09),
            center=(sx, saw_y, sash_mid_z + 0.02),
            chamfer=0.009,
            material=mat_mech_oak,
        ), "SawFrame")

    for ri, rz in enumerate((sash_bot_z, sash_top_z)):
        _add_rigged(C.add_chamfered_beam(
            f"sash_rail_{ri}",
            size=(sash_w, 0.062, 0.052),
            center=(carr_x, saw_y, rz),
            chamfer=0.009,
            material=mat_mech_oak,
        ), "SawFrame")

    # Traditional `새끼줄` twisted straw-rope tension cord + wooden toggle stick at top of frame saw
    _add_rigged(C.add_chamfered_beam(
        "sash_tension_rope",
        size=(sash_w - 0.04, 0.028, 0.028),
        center=(carr_x, saw_y, sash_top_z + 0.068),
        chamfer=0.007,
        material=mat_rope,
    ), "SawFrame")
    _add_rigged(C.add_chamfered_beam(
        "sash_tension_toggle",
        size=(0.026, 0.032, 0.105),
        center=(carr_x, saw_y, sash_top_z + 0.048),
        rot_deg=(18.0, 0.0, 0.0),
        chamfer=0.005,
        material=mat_pine_timber,
    ), "SawFrame")

    # 3 gleaming serrated steel saw blades tensioned inside the sash
    for bi, bx in enumerate((carr_x - 0.055, carr_x, carr_x + 0.055)):
        _add_rigged(_add_serrated_saw_blade(
            f"saw_steel_blade_{bi}",
            x_pos=bx,
            y_center=saw_y,
            z_bot=sash_bot_z + 0.024,
            z_top=sash_top_z - 0.024,
            blade_depth_y=0.046,
            n_teeth=5,
            material=mat_steel,
        ), "SawFrame")

    # Forged iron side drive-lug on +X side of SawFrame (at x = +0.135, coplanar with crank pin!)
    lug_x = +0.135
    lug_y = saw_y
    lug_z = 0.510
    _add_rigged(C.add_chamfered_beam(
        "sash_drive_lug",
        size=(0.095, 0.068, 0.062),
        center=(0.5 * (stile_xr + lug_x) + 0.01, lug_y, lug_z),
        chamfer=0.008,
        material=mat_iron,
    ), "SawFrame")

    # Overhead rocking balance beam (`상부 흔들 지렛대` — `RockerArm`)
    _add_rigged(C.add_chamfered_beam(
        "overhead_rocker_beam",
        size=(0.056, 0.54, 0.064),
        center=(carr_x, rocker_piv_y - 0.06, rocker_piv_z - 0.04),
        rot_deg=(18.0, 0.0, 0.0),
        chamfer=0.009,
        material=mat_pine_timber,
    ), "RockerArm")
    _add_rigged(C.add_chamfered_beam(
        "overhead_rocker_cweight",
        size=(0.11, 0.10, 0.095),
        center=(carr_x, rocker_piv_y + 0.18, rocker_piv_z + 0.03),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_dark_granite,
    ), "RockerArm")

    # --------------------------------------------------------------------------
    # 6. Spoked Flywheel Crank (`물레 크랭크` — `CrankWheel`) & `ConnectingRod`
    # --------------------------------------------------------------------------
    wheel_cx = +0.195
    wheel_cy = +0.55
    wheel_cz = 0.490
    wheel_r = 0.345
    crank_r = 0.165

    # Twin-sided A-frame timber axle stand (`물레 받침틀`) supporting the flywheel
    for side_i, post_x in enumerate((wheel_cx - 0.088, wheel_cx + 0.088)):
        for leg_i, ly_sign in enumerate((-1.0, 1.0)):
            _add_static(C.add_chamfered_beam(
                f"wheel_stand_leg_{side_i}_{leg_i}",
                size=(0.048, 0.056, 0.44),
                center=(post_x, wheel_cy + ly_sign * 0.105, floor_z + 0.20),
                rot_deg=(ly_sign * 15.0, 0.0, 0.0),
                chamfer=0.007,
                material=mat_dark_oak,
            ))
        # Iron axle pillow-block bearing cap
        _add_static(C.add_chamfered_beam(
            f"wheel_bearing_{side_i}",
            size=(0.058, 0.088, 0.064),
            center=(post_x, wheel_cy, wheel_cz - 0.012),
            chamfer=0.008,
            bevel_long_only=False,
            material=mat_iron,
        ))

    # Spoked wooden crank wheel (`CrankWheel` bone)
    _add_rigged(_add_spoked_crank_wheel(
        name="flywheel_crank",
        axle_center=(wheel_cx, wheel_cy, wheel_cz),
        radius=wheel_r,
        rim_thickness_x=0.072,
        crank_pin_x=lug_x,
        crank_radius=crank_r,
        mat_wood=mat_mech_oak,
        mat_dark_wood=mat_pine_timber,
        mat_iron=mat_iron,
        mat_brass=mat_brass,
    ), "CrankWheel")

    # Pitman Connecting Rod (`물레 지렛대 연접봉` — `ConnectingRod` bone)
    # Rest pose connects P_pin_rest (12 o'clock on wheel) -> P_lug_rest (on SawFrame)
    pin_rest = Vector((lug_x, wheel_cy, wheel_cz + crank_r))  # (+0.135, +0.55, 0.655)
    lug_rest = Vector((lug_x, lug_y, lug_z))                  # (+0.135, -0.14, 0.510)
    rod_vec = lug_rest - pin_rest                             # (0, -0.69, -0.145)
    rod_len = rod_vec.length
    rod_mid = 0.5 * (pin_rest + lug_rest)
    rod_pitch_deg = math.degrees(math.atan2(-rod_vec.z, -rod_vec.y))

    _add_rigged(C.add_chamfered_beam(
        "pitman_connecting_rod",
        size=(0.048, rod_len + 0.04, 0.064),
        center=(rod_mid.x, rod_mid.y, rod_mid.z),
        rot_deg=(rod_pitch_deg, 0.0, 0.0),
        chamfer=0.009,
        material=mat_mech_oak,
    ), "ConnectingRod")
    # Iron strap clevises at both ends of the pitman rod
    for end_i, end_pt in enumerate((pin_rest, lug_rest)):
        _add_rigged(C.add_chamfered_beam(
            f"pitman_clevis_{end_i}",
            size=(0.056, 0.085, 0.068),
            center=(end_pt.x, end_pt.y, end_pt.z),
            rot_deg=(rod_pitch_deg, 0.0, 0.0),
            chamfer=0.008,
            bevel_long_only=False,
            material=mat_iron,
        ), "ConnectingRod")

    # --------------------------------------------------------------------------
    # 7. Courtyard Lumber Stacks, Sawbuck, Sawdust Mound/Spray, Bucket & Tools
    # --------------------------------------------------------------------------
    # A. Front-Right Freshly-Sawn Golden Square Lumber Stack (`켠 각재 적재대`, +X side)
    lumber_cx = +0.63
    lumber_cy = -0.05
    for sk_i, sky in enumerate((lumber_cy - 0.24, lumber_cy + 0.24)):
        _add_static(C.add_chamfered_beam(
            f"lumber_skid_{sk_i}",
            size=(0.36, 0.055, 0.042),
            center=(lumber_cx, sky, floor_z + 0.021),
            chamfer=0.006,
            material=mat_dark_oak,
        ))
    # 3 tiers of crisp golden sawn square pine beams (3 + 3 + 2 = 8 beams)
    tier_specs = [
        # (tier_z, x_offsets, lengths_y)
        (floor_z + 0.042 + 0.044, (-0.115, 0.0, +0.115), (0.72, 0.75, 0.70)),
        (floor_z + 0.042 + 0.132, (-0.112, +0.002, +0.114), (0.74, 0.71, 0.73)),
        (floor_z + 0.042 + 0.220, (-0.060, +0.062), (0.70, 0.72)),
    ]
    for t_idx, (tz, x_offs, lens) in enumerate(tier_specs):
        for b_idx, (xo, blen) in enumerate(zip(x_offs, lens)):
            _add_static(C.add_chamfered_beam(
                f"sawn_beam_{t_idx}_{b_idx}",
                size=(0.104, blen, 0.086),
                center=(lumber_cx + xo, lumber_cy + (0.012 if (b_idx % 2 == 0) else -0.010), tz),
                rot_deg=(0.0, 0.0, 0.8 if (t_idx == 2 and b_idx == 0) else -0.5),
                chamfer=0.010,
                material=mat_fresh_lumber,
            ))

    # B. Back-Left Raw Barked Red-Pine Log Pile (`적송 원목 더미`, -X side)
    raw_cx = -0.68
    raw_cy = -0.14
    for rsk_i, rsky in enumerate((raw_cy - 0.24, raw_cy + 0.24)):
        _add_static(C.add_chamfered_beam(
            f"raw_log_skid_{rsk_i}",
            size=(0.38, 0.058, 0.040),
            center=(raw_cx, rsky, floor_z + 0.020),
            chamfer=0.006,
            material=mat_dark_oak,
        ))
    raw_logs = [
        # Bottom row (3 logs)
        (raw_cx - 0.125, raw_cy - 0.01, floor_z + 0.040 + 0.062, 0.74, 0.064, 0.060, 0.6),
        (raw_cx,         raw_cy + 0.02, floor_z + 0.040 + 0.065, 0.77, 0.066, 0.063, -0.5),
        (raw_cx + 0.126, raw_cy - 0.02, floor_z + 0.040 + 0.062, 0.72, 0.063, 0.060, 0.8),
        # Upper row (2 logs nested in valleys)
        (raw_cx - 0.064, raw_cy + 0.01, floor_z + 0.040 + 0.172, 0.73, 0.062, 0.058, -0.7),
        (raw_cx + 0.064, raw_cy - 0.01, floor_z + 0.040 + 0.170, 0.70, 0.060, 0.057, 0.9),
    ]
    for l_idx, (lx, ly, lz, llen, rf, rb, yaw) in enumerate(raw_logs):
        _add_static(_add_barked_pine_log(
            f"raw_pine_log_{l_idx}",
            center=(lx, ly, lz),
            length_y=llen,
            r_front=rf,
            r_back=rb,
            rot_deg=(0.0, 0.0, yaw),
            mat_bark=mat_pine_bark,
            mat_cut=mat_fresh_lumber,
            segs=8,
        ))

    # C. Wooden X-Sawbuck Trestle (`X자 톱질 받침대` at +Y end, visible in SW & NW views)
    sb_cx, sb_cy = -0.14, +0.71
    for end_i, dx in enumerate((-0.14, +0.14)):
        for cross_i, tilt in enumerate((-28.0, +28.0)):
            _add_static(C.add_chamfered_beam(
                f"sawbuck_leg_{end_i}_{cross_i}",
                size=(0.034, 0.038, 0.34),
                center=(sb_cx + dx, sb_cy, floor_z + 0.145),
                rot_deg=(tilt, 0.0, 12.0),
                chamfer=0.005,
                material=mat_pine_timber,
            ))
    _add_static(C.add_chamfered_beam(
        "sawbuck_spine",
        size=(0.34, 0.042, 0.042),
        center=(sb_cx, sb_cy, floor_z + 0.175),
        rot_deg=(0.0, 0.0, 12.0),
        chamfer=0.006,
        material=mat_dark_oak,
    ))

    # D. Golden Sawdust Mound (`톱밥 더미`) + Dynamic Cascading `SawdustSpray`
    _add_static(_add_sawdust_mound(
        "sawdust_pile_main",
        center_xy=(+0.13, -0.34),
        base_z=floor_z - 0.004,
        rx=0.28,
        ry=0.23,
        height=0.086,
        material=mat_sawdust,
    ))
    _add_static(_add_sawdust_mound(
        "sawdust_pile_under",
        center_xy=(carr_x + 0.04, saw_y - 0.05),
        base_z=floor_z - 0.004,
        rx=0.21,
        ry=0.18,
        height=0.058,
        material=mat_sawdust,
    ))

    # Dynamic Sawdust Spray Plume (`SawdustSpray` bone — tucked inside kerf in rest,
    # cascades vividly onto the golden sawdust mound at Frame 13 = 180° CRANK!)
    spray_origin = (carr_x + 0.05, saw_y - 0.08, 0.34)
    for sp_i, (off_xyz, sz_xyz, r_deg) in enumerate([
        ((0.03, -0.05, -0.02), (0.075, 0.16, 0.16), (-38.0, 16.0, -22.0)),
        ((0.09, -0.11, -0.08), (0.095, 0.19, 0.12), (-50.0, 22.0, -28.0)),
        ((-0.01, -0.08, -0.06), (0.068, 0.14, 0.11), (-44.0, -10.0, 14.0)),
    ]):
        _add_rigged(C.add_chamfered_beam(
            f"sawdust_spray_jet_{sp_i}",
            size=sz_xyz,
            center=(
                spray_origin[0] + off_xyz[0],
                spray_origin[1] + off_xyz[1],
                spray_origin[2] + off_xyz[2],
            ),
            rot_deg=r_deg,
            chamfer=0.016,
            bevel_long_only=False,
            material=mat_sawdust,
        ), "SawdustSpray")

    # E. Staved Wooden Water Bucket & Joseon Carpenter's Tools (+X, -Y front corner)
    _add_static(_add_wooden_bucket(
        "courtyard_water_bucket",
        center_xy=(+0.25, -0.68),
        base_z=floor_z - 0.002,
        mat_wood=mat_pine_timber,
        mat_iron=mat_iron,
        mat_water=mat_water,
    ))

    # Carpenter's Axe (`조선 목수 도끼`)
    _add_static(C.add_chamfered_beam(
        "carpenter_axe_haft",
        size=(0.026, 0.28, 0.022),
        center=(+0.44, -0.60, floor_z + 0.012),
        rot_deg=(0.0, 0.0, 32.0),
        chamfer=0.005,
        material=mat_dark_oak,
    ))
    _add_static(C.add_chamfered_beam(
        "carpenter_axe_head",
        size=(0.105, 0.058, 0.028),
        center=(+0.39, -0.51, floor_z + 0.016),
        rot_deg=(0.0, 0.0, 32.0),
        chamfer=0.005,
        bevel_long_only=False,
        material=mat_steel,
    ))

    # Steel Carpenter's Square (`철제 곡척`)
    _add_static(C.add_chamfered_beam(
        "carpenter_square_a",
        size=(0.18, 0.024, 0.010),
        center=(+0.05, -0.67, floor_z + 0.005),
        rot_deg=(0.0, 0.0, -18.0),
        chamfer=0.002,
        material=mat_iron,
    ))
    _add_static(C.add_chamfered_beam(
        "carpenter_square_b",
        size=(0.024, 0.14, 0.010),
        center=(-0.02, -0.59, floor_z + 0.005),
        rot_deg=(0.0, 0.0, -18.0),
        chamfer=0.002,
        material=mat_iron,
    ))

    # --------------------------------------------------------------------------
    # 8. Join Meshes, Ground Pivot (min_y = 0.000), Bake Vertex AO, Rig Armature
    # --------------------------------------------------------------------------
    sawmill_mesh = C.join_and_ground_meshes(
        parts,
        name="JoseonSawmillMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    # Point all Y-Z plane mechanism bones along World +X (`tail = head + (0.24, 0, 0)`)
    # so Bone Local +Y IS exact World +X (axle axis!) — pure in-plane rotation, zero yaw wobble!
    bone_defs: List[C.BoneDef] = [
        ("Root",          (0.0, 0.0, 0.0),                         (0.24, 0.0, 0.0),                         None,   False),
        ("CrankWheel",    (wheel_cx, wheel_cy, wheel_cz),          (wheel_cx + 0.24, wheel_cy, wheel_cz),    "Root", False),
        ("ConnectingRod", (pin_rest.x, pin_rest.y, pin_rest.z),    (pin_rest.x + 0.24, pin_rest.y, pin_rest.z), "Root", False),
        ("SawFrame",      (carr_x, saw_y, sash_mid_z),             (carr_x + 0.24, saw_y, sash_mid_z),       "Root", False),
        ("RockerArm",     (carr_x, rocker_piv_y, rocker_piv_z),    (carr_x + 0.24, rocker_piv_y, rocker_piv_z), "Root", False),
        ("LogCarriage",   (carr_x, log_center_y, log_center_z),    (carr_x, log_center_y + 0.24, log_center_z), "Root", False),
        ("SawdustSpray",  spray_origin,                            (spray_origin[0] + 0.20, spray_origin[1], spray_origin[2]), "Root", False),
    ]
    arm = C.create_armature("JoseonSawmillRig", bone_defs)

    C.skin_mesh_to_armature(
        sawmill_mesh,
        arm,
        exclude_auto_bones=("CrankWheel", "ConnectingRod", "SawFrame", "RockerArm", "LogCarriage", "SawdustSpray"),
    )

    # --------------------------------------------------------------------------
    # 9. Author Analytically Synchronized NLA Clips: `Idle` and `Operate`
    # --------------------------------------------------------------------------
    phi_rest = math.atan2(rod_vec.z, rod_vec.y)

    def _solve_linkage_at_crank_deg(theta_deg: float, saw_amp_z: float, saw_amp_y: float):
        """
        Compute exact world -> bone pose transforms for CrankWheel, SawFrame,
        ConnectingRod, and RockerArm at flywheel crank angle `theta_deg` around World +X:
          - 0°   = 12 o'clock (TOP)
          - 90°  = 9 o'clock  (FORWARD -Y toward saw)
          - 180° = 6 o'clock  (BOTTOM)
          - 270° = 3 o'clock  (BACK +Y)
        """
        th = math.radians(theta_deg)
        # Crank pin world offset relative to rest (where rest is 0° = top +crank_r)
        d_pin_y = -crank_r * math.sin(th)
        d_pin_z = crank_r * (math.cos(th) - 1.0)
        pin_cur = pin_rest + Vector((0.0, d_pin_y, d_pin_z))

        # SawFrame large vertical + horizontal cutting stroke
        d_saw_y = -saw_amp_y * math.sin(th)
        d_saw_z = saw_amp_z * math.cos(th)
        saw_rake_deg = 5.5 * math.sin(th)
        lug_cur = lug_rest + Vector((0.0, d_saw_y, d_saw_z))

        # Exact ConnectingRod translation (locked to crank pin) + pitch angle (pointing straight to lug_cur)
        cur_vec = lug_cur - pin_cur
        phi_cur = math.atan2(cur_vec.z, cur_vec.y)
        d_phi = math.degrees(phi_cur - phi_rest)
        while d_phi > 180.0:
            d_phi -= 360.0
        while d_phi < -180.0:
            d_phi += 360.0

        # Overhead RockerArm rocks up/down tracking the top of SawFrame
        rocker_deg = -math.degrees(math.atan2(d_saw_z, 0.34))

        return (
            _world_rot_to_bone_euler_deg(arm, "CrankWheel", "X", theta_deg),
            _world_rot_to_bone_euler_deg(arm, "SawFrame", "X", saw_rake_deg),
            _world_delta_to_bone_loc(arm, "SawFrame", (0.0, d_saw_y, d_saw_z)),
            _world_rot_to_bone_euler_deg(arm, "ConnectingRod", "X", d_phi),
            _world_delta_to_bone_loc(arm, "ConnectingRod", (0.0, d_pin_y, d_pin_z)),
            _world_rot_to_bone_euler_deg(arm, "RockerArm", "X", rocker_deg),
        )

    # --- Clip 1: `Idle` (24 frames — gentle tension sway / flywheel rocking ±15°, >0.05 dynamic range) ---
    idle_wheel_kf = []
    idle_saw_kf = []
    idle_rod_kf = []
    idle_rocker_kf = []
    idle_spray_kf = []
    for f, ang in ((1, -12.0), (7, +2.0), (13, +16.0), (19, +1.0), (24, -12.0)):
        w_rot, s_rot, s_loc, r_rot, r_loc, rk_rot = _solve_linkage_at_crank_deg(
            ang, saw_amp_z=0.032, saw_amp_y=0.025
        )
        idle_wheel_kf.append((f, w_rot))
        idle_saw_kf.append((f, s_rot, s_loc))
        idle_rod_kf.append((f, r_rot, r_loc))
        idle_rocker_kf.append((f, rk_rot))
        idle_spray_kf.append((f, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.15, 0.15, 0.15)))

    C.register_nla_clip(arm, "Idle", 24, {
        "CrankWheel": idle_wheel_kf,
        "SawFrame": idle_saw_kf,
        "ConnectingRod": idle_rod_kf,
        "RockerArm": idle_rocker_kf,
        "LogCarriage": [
            (1, (0.0, 0.0, 0.0), _world_delta_to_bone_loc(arm, "LogCarriage", (0.0, 0.0, 0.0))),
            (13, (0.0, 0.8, 0.0), _world_delta_to_bone_loc(arm, "LogCarriage", (0.0, -0.012, 0.0))),
            (24, (0.0, 0.0, 0.0), _world_delta_to_bone_loc(arm, "LogCarriage", (0.0, 0.0, 0.0))),
        ],
        "SawdustSpray": idle_spray_kf,
    })

    # --- Clip 2: `Operate` (Frames 1..25 -> Frame 1=0°, Frame 7=90°, Frame 13=180°, Frame 19=270°, Frame 25=360°) ---
    op_wheel_kf = []
    op_saw_kf = []
    op_rod_kf = []
    op_rocker_kf = []
    op_log_kf = []
    op_spray_kf = []

    # Dense 2-frame sampling (1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25) so circular crank
    # orbit and connecting rod linkage stay razor-locked throughout the entire 360° cycle!
    for f in range(1, 26, 2):
        phase = (f - 1) / 24.0
        theta_deg = 360.0 * phase
        w_rot, s_rot, s_loc, r_rot, r_loc, rk_rot = _solve_linkage_at_crank_deg(
            theta_deg, saw_amp_z=0.145, saw_amp_y=0.150
        )
        op_wheel_kf.append((f, w_rot))
        op_saw_kf.append((f, s_rot, s_loc))
        op_rod_kf.append((f, r_rot, r_loc))
        op_rocker_kf.append((f, rk_rot))

        # Log advances steadily along -Y across frames 1..21 (+0.15m -> -0.14m), then feeds back smoothly 21..25
        if f <= 21:
            feed_t = (f - 1) / 20.0
            log_dy = +0.15 - 0.29 * feed_t
        else:
            reset_t = (f - 21) / 4.0
            log_dy = -0.14 + 0.29 * reset_t
        shudder_roll = 1.6 * math.sin(math.radians(theta_deg * 2.0))
        op_log_kf.append((
            f,
            _world_rot_to_bone_euler_deg(arm, "LogCarriage", "Y", shudder_roll),
            _world_delta_to_bone_loc(arm, "LogCarriage", (0.0, log_dy, 0.0)),
        ))

        # SawdustSpray bursts forcefully on the power downstroke (peaking at Frame 13 = 180° CRANK!)
        downstroke = max(0.0, math.sin(math.radians(theta_deg - 45.0)))
        if 9 <= f <= 17:
            burst = 0.85 + 0.75 * downstroke
            sp_loc = _world_delta_to_bone_loc(arm, "SawdustSpray", (0.05 * burst, -0.10 * burst, -0.06 * burst))
            sp_sc = (burst, burst * 1.25, burst)
        else:
            sp_loc = _world_delta_to_bone_loc(arm, "SawdustSpray", (0.0, 0.0, 0.0))
            sp_sc = (0.14, 0.14, 0.14)
        op_spray_kf.append((f, (0.0, 0.0, 0.0), sp_loc, sp_sc))

    C.register_nla_clip(arm, "Operate", 25, {
        "CrankWheel": op_wheel_kf,
        "SawFrame": op_saw_kf,
        "ConnectingRod": op_rod_kf,
        "RockerArm": op_rocker_kf,
        "LogCarriage": op_log_kf,
        "SawdustSpray": op_spray_kf,
    })

    # --------------------------------------------------------------------------
    # 10. Render Studio Eevee Contact Sheet & Export Verified Binary .GLB
    # --------------------------------------------------------------------------
    if out_sheet_path:
        _base_common.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm, sawmill_mesh],
            title="HISTORICAL RTS ASSET: 1592 JOSEON TIMBER SAWMILL (2X2M)",
            subtitle="IMJIN WAR JOSEON ARCHITECTURE & OPERATING ANIMATION",
            mode="operating_building",
            arm_obj=arm,
            anim_frames=[
                ("FRAME 1 (0° CRANK)", "Operate", 1),
                ("FRAME 2 (90° CRANK)", "Operate", 7),
                ("FRAME 3 (180° CRANK)", "Operate", 13),
                ("FRAME 4 (270° CRANK)", "Operate", 19),
            ],
            max_tris_badge=max_tris,
        )

    audit = _base_common.export_and_verify_glb(
        export_objs=[arm, sawmill_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=REQUIRED_ANIMS,
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        extra = list(argv[list(argv).index("--") + 1:])
    else:
        exe = os.path.basename(argv[0]).lower() if argv else ""
        extra = [] if "blender" in exe else list(argv[1:])

    parser = argparse.ArgumentParser(description="Build 1592 Joseon Timber Sawmill (.glb + contact sheet)")
    parser.add_argument("--round", type=int, default=1, help="Round number for default output naming")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb path")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact sheet .png path")
    parser.add_argument("--skip-sheet", action="store_true", help="Skip rendering contact sheet")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    default_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    glb_out = args.out_glb or os.path.join(default_dir, f"{ASSET_ID}_round_{args.round}.glb")
    if args.skip_sheet:
        sheet_out = None
    else:
        sheet_out = args.out_sheet or os.path.join(default_dir, f"{ASSET_ID}_round_{args.round}_compare.png")

    build_sawmill(out_glb_path=glb_out, out_sheet_path=sheet_out)
