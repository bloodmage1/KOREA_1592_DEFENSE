#!/usr/bin/env python3
"""
Joseon Dynasty Imjin War (1592) 3D Asset Builder — `hunter_cottage`
조선 둔전 농막 · 어살 막사 (식량 채집소, 2x2m):
  - 돌담 경계석 마당 (2.0m x 2.0m stone-curbed ochre earth courtyard with mortar joints)
  - 막돌·돌초석 기단 위 통나무·황토 회벽 농막과 전면 툇마루·격자 창호문·살창
  - 용마름·새끼줄 격자·눌림돌(강돌 8기)·이엉 단차를 살린 두툼한 맞배형 초가지붕
  - 건조 생선(굴비)과 사슴고기 뒷다리가 걸린 A자 나무 덕장
  - 대나무 통발 3기와 박공벽에 걸린 그물코 어망
  - 마당 한켠 곡식 말리는 둥근 멍석
  - 각궁(사냥 활)·전통 화살통·미늘 작살 거치대, 옹기 항아리 및 장작더미
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import List, Optional, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C


# ==============================================================================
# LOW-TRIANGLE SCULPTURAL BMESH PRIMITIVES (100% MANIFOLD, ZERO RAW STACKING)
# ==============================================================================

def _add_chiseled_stone(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_z: float = 0.0,
    taper: float = 0.86,
    crown_h_frac: float = 0.28,
    cap_bottom: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Dressed Joseon curbstone / fieldstone block with battered sides (clean 10-tri prism)."""
    bm = bmesh.new()
    hx, hy, hz = 0.5 * size[0], 0.5 * size[1], 0.5 * size[2]
    v0 = [
        bm.verts.new((-hx, -hy, -hz)),
        bm.verts.new((+hx, -hy, -hz)),
        bm.verts.new((+hx, +hy, -hz)),
        bm.verts.new((-hx, +hy, -hz)),
    ]
    v2 = [
        bm.verts.new((-hx * taper, -hy * taper, +hz)),
        bm.verts.new((+hx * taper, -hy * taper, +hz)),
        bm.verts.new((+hx * taper, +hy * taper, +hz)),
        bm.verts.new((-hx * taper, +hy * taper, +hz)),
    ]

    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((v0[k], v0[nk], v2[nk], v2[k]))
    bm.faces.new(v2)
    if cap_bottom:
        bm.faces.new(list(reversed(v0)))

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_trim_bar(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_ends: bool = False,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Clean architectural beam / muntin / plank without wasteful hidden end-caps."""
    bm = bmesh.new()
    hx, hy, hz = 0.5 * size[0], 0.5 * size[1], 0.5 * size[2]
    v = [
        bm.verts.new((-hx, -hy, -hz)),
        bm.verts.new((+hx, -hy, -hz)),
        bm.verts.new((+hx, +hy, -hz)),
        bm.verts.new((-hx, +hy, -hz)),
        bm.verts.new((-hx, -hy, +hz)),
        bm.verts.new((+hx, -hy, +hz)),
        bm.verts.new((+hx, +hy, +hz)),
        bm.verts.new((-hx, +hy, +hz)),
    ]
    if cap_ends:
        quads = (
            (v[0], v[1], v[5], v[4]),
            (v[1], v[2], v[6], v[5]),
            (v[2], v[3], v[7], v[6]),
            (v[3], v[0], v[4], v[7]),
            (v[4], v[5], v[6], v[7]),
            (v[3], v[2], v[1], v[0]),
        )
    elif size[2] >= size[1] and size[2] >= size[0]:
        quads = (
            (v[0], v[1], v[5], v[4]),
            (v[1], v[2], v[6], v[5]),
            (v[2], v[3], v[7], v[6]),
            (v[3], v[0], v[4], v[7]),
        )
    elif size[1] >= size[0]:
        quads = (
            (v[1], v[2], v[6], v[5]),
            (v[3], v[0], v[4], v[7]),
            (v[4], v[5], v[6], v[7]),
            (v[3], v[2], v[1], v[0]),
        )
    else:
        quads = (
            (v[0], v[1], v[5], v[4]),
            (v[2], v[3], v[7], v[6]),
            (v[4], v[5], v[6], v[7]),
            (v[3], v[2], v[1], v[0]),
        )
    for q in quads:
        bm.faces.new(q)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_pole_between(
    name: str,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    r0: float,
    r1: float,
    segs: int = 5,
    cap_ends: bool = False,
    material: Optional[bpy.types.Material] = None,
    end_mat: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Oriented round/barked timber pole, rope, or bamboo shaft between two 3D points."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = max(1e-4, axis.length)
    quat = axis.normalized().to_track_quat("Z", "Y")

    bm = bmesh.new()
    n = max(4, int(segs))
    ring0, ring1 = [], []
    for i in range(n):
        ang = (2.0 * math.pi * i) / float(n)
        ca, sa = math.cos(ang), math.sin(ang)
        ring0.append(bm.verts.new((r0 * ca, r0 * sa, 0.0)))
        ring1.append(bm.verts.new((r1 * ca, r1 * sa, length)))

    for i in range(n):
        ni = (i + 1) % n
        f = bm.faces.new((ring0[i], ring0[ni], ring1[ni], ring1[i]))
        f.material_index = 0

    if cap_ends:
        cap_idx = 1 if end_mat is not None else 0
        f_b = bm.faces.new(list(reversed(ring0)))
        f_t = bm.faces.new(ring1)
        f_b.material_index = cap_idx
        f_t.material_index = cap_idx

    xf = Matrix.Translation(v0) @ quat.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=xf, verts=list(bm.verts))
    mats = [material, end_mat] if end_mat is not None else material
    obj = C.create_mesh_obj(name, bm, material=mats)
    return C.set_smooth_curved(obj, z_thresh=0.92)


def _add_river_boulder(
    name: str,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    seed: int = 1,
    cap_bottom: bool = False,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Organic rounded granite river stone (`눌림돌`) or moss clump (zero wasted tris)."""
    bm = bmesh.new()
    n_az = 5
    rings_spec = [
        (0.84, -0.42),
        (1.00, +0.24),
    ]
    rings = []
    for ri, (rr, zz) in enumerate(rings_spec):
        row = []
        for i in range(n_az):
            ang = (2.0 * math.pi * i) / float(n_az) + 0.16 * ri
            wob = 1.0 + 0.10 * math.sin(ang * 2.0 + seed * 1.7)
            row.append(bm.verts.new((
                radii[0] * rr * wob * math.cos(ang),
                radii[1] * rr * wob * math.sin(ang),
                radii[2] * zz,
            )))
        rings.append(row)

    v_top = bm.verts.new((0.0, 0.0, +radii[2] * 0.94))
    for i in range(n_az):
        ni = (i + 1) % n_az
        bm.faces.new((rings[0][i], rings[0][ni], rings[1][ni], rings[1][i]))
        bm.faces.new((rings[1][i], rings[1][ni], v_top))

    if cap_bottom:
        v_bot = bm.verts.new((0.0, 0.0, -radii[2] * 0.88))
        for i in range(n_az):
            ni = (i + 1) % n_az
            bm.faces.new((rings[0][ni], rings[0][i], v_bot))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


# ==============================================================================
# 1. 2x2m STONE-CURBED COURTYARD FOUNDATION (`돌담 마당`)
# ==============================================================================

def _build_courtyard(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    # Dark stone mortar sub-plinth under curb joints + packed ochre courtyard soil slab
    objs.append(_add_chiseled_stone(
        "courtyard_mortar_base",
        size=(1.91, 1.91, 0.082),
        center=(0.0, 0.0, 0.041),
        taper=0.99,
        crown_h_frac=0.15,
        cap_bottom=True,
        material=mats["dark_granite"],
    ))
    objs.append(_add_chiseled_stone(
        "courtyard_earth",
        size=(1.74, 1.74, 0.094),
        center=(0.0, 0.0, 0.047),
        taper=0.99,
        crown_h_frac=0.12,
        cap_bottom=False,
        material=mats["ochre_mud"],
    ))

    # Compacted sandy earth apron in front of veranda (+X yard)
    objs.append(_add_chiseled_stone(
        "courtyard_apron",
        size=(0.66, 1.32, 0.012),
        center=(0.49, 0.0, 0.096),
        taper=0.94,
        crown_h_frac=0.45,
        cap_bottom=False,
        material=mats["packed_sand"],
    ))

    # 4 corner quoins + 5 dressed granite curbstones per edge with visible mortar joints
    edge_coord = 0.895
    corner_sz = 0.145
    for idx, (sx, sy) in enumerate(((-1, -1), (+1, -1), (+1, +1), (-1, +1))):
        h_q = 0.124 if idx % 2 == 0 else 0.118
        objs.append(_add_chiseled_stone(
            f"curb_quoin_{idx}",
            size=(corner_sz, corner_sz, h_q),
            center=(sx * edge_coord, sy * edge_coord, 0.5 * h_q),
            taper=0.84,
            cap_bottom=False,
            material=mats["granite"] if idx % 2 == 0 else mats["dark_granite"],
        ))

    spans = [(-0.64, 0.295), (-0.32, 0.290), (0.00, 0.285), (0.315, 0.285), (0.635, 0.295)]
    for sy_i, sy in enumerate((-1.0, +1.0)):
        for k, (xc, xlen) in enumerate(spans):
            sh = 0.116 + 0.009 * ((k + sy_i) % 3 == 0) - 0.005 * ((k + sy_i) % 2)
            mat = mats["dark_granite"] if (k + sy_i) % 3 == 1 else mats["granite"]
            objs.append(_add_chiseled_stone(
                f"curb_y_{sy_i}_{k}",
                size=(xlen, 0.135, sh),
                center=(xc, sy * edge_coord, 0.5 * sh),
                taper=0.84,
                cap_bottom=False,
                material=mat,
            ))

    for sx_i, sx in enumerate((-1.0, +1.0)):
        for k, (yc, ylen) in enumerate(spans):
            sh = 0.116 + 0.008 * ((k + sx_i + 1) % 3 == 0) - 0.005 * ((k + sx_i) % 2)
            mat = mats["dark_granite"] if (k + sx_i) % 3 == 2 else mats["granite"]
            objs.append(_add_chiseled_stone(
                f"curb_x_{sx_i}_{k}",
                size=(0.135, ylen, sh),
                center=(sx * edge_coord, yc, 0.5 * sh),
                taper=0.84,
                cap_bottom=False,
                material=mat,
            ))

    # Subtle low-poly grass/moss tufts tucked against the stone curbstones
    moss_spots = [
        (0.76, -0.76, 0.098, (0.075, 0.065, 0.020)),
        (0.78, +0.76, 0.098, (0.065, 0.085, 0.022)),
        (-0.77, +0.75, 0.098, (0.085, 0.065, 0.020)),
        (-0.76, -0.75, 0.098, (0.075, 0.075, 0.020)),
        (0.26, +0.78, 0.098, (0.085, 0.055, 0.018)),
    ]
    for mi, (mx, my, mz, mr) in enumerate(moss_spots):
        objs.append(_add_river_boulder(
            f"moss_tuft_{mi}",
            center=(mx, my, mz),
            radii=mr,
            seed=mi + 10,
            cap_bottom=False,
            material=mats["moss"],
        ))

    return objs


# ==============================================================================
# 2. CABIN ON FIELDSTONE PLINTH + FRONT VERANDA (`돌초석 통나무 농막 & 툇마루`)
# ==============================================================================

def _build_cabin_and_veranda(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    z_ground = 0.094
    z_plinth = 0.235
    z_wall_top = 1.05
    z_ridge_wall = 1.56
    x_back, x_front = -0.75, -0.03
    x_mid_ridge = -0.35
    y_min, y_max = -0.67, +0.67

    # 2A. Fieldstone masonry plinth (`막돌 허튼층 기단`)
    objs.append(_add_chiseled_stone(
        "cabin_plinth_core",
        size=(0.74, 1.36, z_plinth - z_ground),
        center=(0.5 * (x_back + x_front), 0.0, 0.5 * (z_ground + z_plinth)),
        taper=0.96,
        cap_bottom=False,
        material=mats["dark_granite"],
    ))

    # Relief rubble stones protruding along back (-X) and gable (+/-Y) plinth faces
    for k, yc in enumerate((-0.52, -0.26, 0.0, +0.26, +0.52)):
        objs.append(_add_chiseled_stone(
            f"plinth_stone_back_{k}",
            size=(0.06, 0.21, 0.105),
            center=(x_back - 0.016, yc, z_ground + 0.058),
            taper=0.82,
            cap_bottom=False,
            material=mats["granite"] if k % 2 == 0 else mats["dark_granite"],
        ))
    for sy_i, sy in enumerate((-1.0, +1.0)):
        for k, xc in enumerate((-0.60, -0.39, -0.18)):
            objs.append(_add_chiseled_stone(
                f"plinth_stone_side_{sy_i}_{k}",
                size=(0.18, 0.06, 0.105),
                center=(xc, sy * (y_max + 0.016), z_ground + 0.058),
                taper=0.82,
                cap_bottom=False,
                material=mats["granite"] if (k + sy_i) % 2 == 0 else mats["dark_granite"],
            ))

    # 4 Granite pillar foundation stones (`주춧돌`) for veranda columns + front stepping stone (`디딤돌`)
    veranda_ys = (-0.64, -0.21, +0.21, +0.64)
    x_vcol = +0.21
    for idx, vy in enumerate(veranda_ys):
        objs.append(_add_chiseled_stone(
            f"juchutdol_{idx}",
            size=(0.11, 0.11, 0.075),
            center=(x_vcol, vy, z_ground + 0.036),
            taper=0.80,
            cap_bottom=False,
            material=mats["granite"],
        ))

    objs.append(_add_chiseled_stone(
        "didimdol_step",
        size=(0.17, 0.34, 0.074),
        center=(0.37, -0.12, z_ground + 0.036),
        taper=0.86,
        cap_bottom=False,
        material=mats["granite"],
    ))

    # 2B. Cabin ochre plaster walls with recessed dark doorway cavity + triangular gable walls
    bm_w = bmesh.new()
    wx0, wx1 = x_back + 0.02, x_front - 0.015
    wy0, wy1 = y_min + 0.02, y_max - 0.02
    wz0, wz1 = z_plinth, z_wall_top

    dy0, dy1 = -0.42, +0.16
    dz_top = 0.95
    recess_x = wx1 - 0.15

    def _add_quad(p0, p1, p2, p3, midx=0):
        v = [bm_w.verts.new(p) for p in (p0, p1, p2, p3)]
        bm_w.faces.new(v).material_index = midx

    def _add_tri(p0, p1, p2, midx=0):
        v = [bm_w.verts.new(p) for p in (p0, p1, p2)]
        bm_w.faces.new(v).material_index = midx

    # Back wall (-X)
    _add_quad((wx0, wy1, wz0), (wx0, wy0, wz0), (wx0, wy0, wz1), (wx0, wy1, wz1), 0)
    # South wall (-Y) + Gable triangle (-Y)
    _add_quad((wx0, wy0, wz0), (wx1, wy0, wz0), (wx1, wy0, wz1), (wx0, wy0, wz1), 0)
    _add_tri((wx0, wy0, wz1), (wx1, wy0, wz1), (x_mid_ridge, wy0, z_ridge_wall), 0)
    # North wall (+Y) + Gable triangle (+Y)
    _add_quad((wx1, wy1, wz0), (wx0, wy1, wz0), (wx0, wy1, wz1), (wx1, wy1, wz1), 0)
    _add_tri((wx1, wy1, wz1), (wx0, wy1, wz1), (x_mid_ridge, wy1, z_ridge_wall), 0)

    # Front wall (+X): left strip, upper header strip, right strip
    _add_quad((wx1, wy0, wz0), (wx1, dy0, wz0), (wx1, dy0, wz1), (wx1, wy0, wz1), 0)
    _add_quad((wx1, dy0, dz_top), (wx1, dy1, dz_top), (wx1, dy1, wz1), (wx1, dy0, wz1), 0)
    _add_quad((wx1, dy1, wz0), (wx1, wy1, wz0), (wx1, wy1, wz1), (wx1, dy1, wz1), 0)

    # Dark recessed doorway interior cavity
    _add_quad((recess_x, dy0, wz0), (recess_x, dy1, wz0), (recess_x, dy1, dz_top), (recess_x, dy0, dz_top), 1)
    _add_quad((wx1, dy0, wz0), (recess_x, dy0, wz0), (recess_x, dy0, dz_top), (wx1, dy0, dz_top), 1)
    _add_quad((recess_x, dy1, wz0), (wx1, dy1, wz0), (wx1, dy1, dz_top), (recess_x, dy1, dz_top), 1)
    _add_quad((wx1, dy0, wz0 + 0.02), (wx1, dy1, wz0 + 0.02), (recess_x, dy1, wz0 + 0.02), (recess_x, dy0, wz0 + 0.02), 2)

    objs.append(C.create_mesh_obj(
        "cabin_plaster_walls",
        bm_w,
        material=[mats["plaster"], mats["interior_dark"], mats["timber"]],
    ))

    # 2C. Heavy Red-Pine Timber Framing (`기둥 · 토대 · 중방 · 도리`)
    post_sz = 0.062
    cabin_posts_xy = [
        (x_back + 0.02, y_min + 0.02),
        (x_back + 0.02, 0.0),
        (x_back + 0.02, y_max - 0.02),
        (x_front - 0.02, y_min + 0.02),
        (x_front - 0.02, dy0),
        (x_front - 0.02, dy1),
        (x_front - 0.02, y_max - 0.02),
        (x_mid_ridge, y_min + 0.02),
        (x_mid_ridge, y_max - 0.02),
    ]
    for pi, (px, py) in enumerate(cabin_posts_xy):
        top_z = z_ridge_wall - 0.03 if abs(px - x_mid_ridge) < 0.02 else z_wall_top + 0.02
        objs.append(_add_trim_bar(
            f"cabin_post_{pi}",
            size=(post_sz, post_sz, top_z - z_plinth),
            center=(px, py, 0.5 * (z_plinth + top_z)),
            cap_ends=False,
            material=mats["timber"],
        ))

    for zi, zz in enumerate((z_plinth + 0.026, 0.62, z_wall_top)):
        objs.append(_add_trim_bar(
            f"beam_back_{zi}",
            size=(0.056, 1.35, 0.052),
            center=(x_back + 0.02, 0.0, zz),
            material=mats["timber"],
        ))
        for sy_i, sy in enumerate((-1.0, +1.0)):
            objs.append(_add_trim_bar(
                f"beam_side_{zi}_{sy_i}",
                size=(0.73, 0.056, 0.052),
                center=(0.5 * (x_back + x_front), sy * (y_max - 0.02), zz),
                material=mats["timber"],
            ))

    objs.append(_add_trim_bar(
        "beam_front_top",
        size=(0.062, 1.38, 0.058),
        center=(x_front - 0.02, 0.0, z_wall_top),
        cap_ends=True,
        material=mats["timber"],
    ))
    objs.append(_add_trim_bar(
        "beam_front_lintel",
        size=(0.064, 1.35, 0.048),
        center=(x_front - 0.02, 0.0, dz_top),
        material=mats["timber"],
    ))
    objs.append(_add_trim_bar(
        "beam_front_mid_r",
        size=(0.056, y_max - dy1, 0.046),
        center=(x_front - 0.02, 0.5 * (dy1 + y_max), 0.58),
        material=mats["timber"],
    ))
    for li, lz in enumerate((0.31, 0.40, 0.49)):
        objs.append(_add_pole_between(
            f"front_wainscot_log_{li}",
            (x_front - 0.01, dy1 + 0.02, lz),
            (x_front - 0.01, y_max - 0.03, lz),
            r0=0.036,
            r1=0.036,
            segs=6,
            cap_ends=False,
            material=mats["bark"],
        ))

    # 2D. Sliding Korean Lattice Door (`창호문`) + Mullion Window (`살창`)
    door_y0, door_y1 = -0.13, +0.15
    door_yc = 0.5 * (door_y0 + door_y1)
    door_w = door_y1 - door_y0
    door_h = dz_top - z_plinth - 0.04
    door_zc = z_plinth + 0.02 + 0.5 * door_h
    door_x = x_front - 0.045

    objs.append(_add_trim_bar(
        "changho_hanji",
        size=(0.016, door_w - 0.02, door_h - 0.02),
        center=(door_x, door_yc, door_zc),
        material=mats["hanji"],
    ))
    for sy_d in (door_y0 + 0.015, door_y1 - 0.015, door_yc):
        objs.append(_add_trim_bar(
            f"changho_v_{sy_d:+.2f}",
            size=(0.026, 0.020, door_h),
            center=(door_x + 0.005, sy_d, door_zc),
            material=mats["timber"],
        ))
    for sz_d in (z_plinth + 0.035, z_plinth + 0.25, z_plinth + 0.46, z_plinth + 0.67, dz_top - 0.03):
        objs.append(_add_trim_bar(
            f"changho_h_{sz_d:.2f}",
            size=(0.026, door_w, 0.018),
            center=(door_x + 0.005, door_yc, sz_d),
            material=mats["timber"],
        ))

    win_yc = 0.41
    win_w = 0.32
    win_zc = 0.765
    win_h = 0.29
    objs.append(_add_trim_bar(
        "salchang_backing",
        size=(0.020, win_w, win_h),
        center=(x_front - 0.035, win_yc, win_zc),
        material=mats["interior_dark"],
    ))
    for k in range(5):
        wy = (win_yc - 0.5 * win_w + 0.03) + k * ((win_w - 0.06) / 4.0)
        objs.append(_add_trim_bar(
            f"salchang_bar_{k}",
            size=(0.024, 0.017, win_h),
            center=(x_front - 0.02, wy, win_zc),
            material=mats["timber"],
        ))

    # 2E. Front Wooden Veranda (`툇마루`) + Veranda Posts & Eave Plate
    z_deck = 0.245
    objs.append(_add_trim_bar(
        "veranda_under_shadow",
        size=(0.24, 1.28, 0.11),
        center=(0.09, 0.0, z_ground + 0.055),
        material=mats["interior_dark"],
    ))
    for pi, px in enumerate((0.02, 0.10, 0.18)):
        objs.append(_add_trim_bar(
            f"veranda_plank_{pi}",
            size=(0.074, 1.34, 0.032),
            center=(px, 0.0, z_deck),
            cap_ends=True,
            material=mats["timber_warm"],
        ))
    objs.append(_add_trim_bar(
        "veranda_front_fascia",
        size=(0.042, 1.38, 0.048),
        center=(0.235, 0.0, z_deck - 0.004),
        cap_ends=True,
        material=mats["timber"],
    ))

    # Small firewood billets tucked neatly under right side of veranda (NE/SE detail!)
    for bi, by in enumerate((0.36, 0.43, 0.50)):
        objs.append(_add_pole_between(
            f"veranda_billet_{bi}",
            (0.11, by, z_ground + 0.028),
            (0.24, by, z_ground + 0.028),
            r0=0.024, r1=0.023, segs=5,
            cap_ends=True,
            material=mats["bark"],
            end_mat=mats["straw_rope"],
        ))

    z_vpurlin = 0.96
    for idx, vy in enumerate(veranda_ys):
        objs.append(_add_trim_bar(
            f"veranda_col_{idx}",
            size=(0.054, 0.054, z_vpurlin - (z_ground + 0.07)),
            center=(x_vcol, vy, 0.5 * (z_vpurlin + z_ground + 0.07)),
            cap_ends=False,
            material=mats["timber"],
        ))
    objs.append(_add_trim_bar(
        "veranda_eave_purlin",
        size=(0.058, 1.44, 0.058),
        center=(x_vcol, 0.0, z_vpurlin),
        cap_ends=True,
        material=mats["timber"],
    ))

    return objs


# ==============================================================================
# 3. GABLE CHOGA THATCHED ROOF (`맞배형 초가지붕 · 용마름 · 새끼줄 격자 · 눌림돌`)
# ==============================================================================

def _build_gable_thatch_roof(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    x_ridge = -0.35
    z_ridge = 1.63
    x_beave, z_beave = -0.89, 0.96
    x_feave, z_feave = +0.35, 0.88
    y_half = 0.83
    thick = 0.125

    def _roof_surface_point(u_slope: float, v_y: float) -> Tuple[float, float, float]:
        s = abs(u_slope)
        drop = (s ** 1.15)
        cushion = 0.028 * math.sin(math.pi * s)
        # Subtle layered straw thatch step relief (`이엉 켜 단차`)
        course_step = 0.012 * math.sin(s * math.pi * 3.0)
        if u_slope < 0.0:
            px = x_ridge + s * (x_beave - x_ridge)
            pz = z_ridge - drop * (z_ridge - z_beave) + cushion + course_step
        else:
            px = x_ridge + s * (x_feave - x_ridge)
            pz = z_ridge - drop * (z_ridge - z_feave) + cushion + course_step
        pz += 0.018 * (v_y * v_y - 0.5)
        py = v_y * y_half
        return (px, py, pz)

    bm = bmesh.new()
    u_samples = [-1.0, -0.68, -0.34, 0.0, +0.34, +0.68, +1.0]
    v_samples = [-1.0, -0.50, 0.0, +0.50, +1.0]

    nu = len(u_samples)
    nv = len(v_samples)
    top_g: List[List[bmesh.types.BMVert]] = []
    bot_g: List[List[bmesh.types.BMVert]] = []

    for iv, vv in enumerate(v_samples):
        rt, rb = [], []
        for iu, uu in enumerate(u_samples):
            px, py, pz = _roof_surface_point(uu, vv)
            is_eave = abs(uu) > 0.95
            edge_bulge = 1.16 if is_eave else 1.0
            # Rustic straw eave fringe wave along Y
            fringe = (0.012 * ((iv % 2) * 2 - 1)) if is_eave else 0.0
            t_here = thick * edge_bulge
            flare_x = (-0.024 - fringe) if uu < -0.9 else ((+0.024 + fringe) if uu > 0.9 else 0.0)
            rt.append(bm.verts.new((px + flare_x, py, pz + t_here)))
            rb.append(bm.verts.new((px * 0.99, py * 0.995, pz)))
        top_g.append(rt)
        bot_g.append(rb)

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            ft = bm.faces.new((top_g[iv][iu], top_g[iv][iu + 1], top_g[iv + 1][iu + 1], top_g[iv + 1][iu]))
            # Alternating subtle thatch course shading band at lower eaves
            ft.material_index = 1 if (iu == 0 or iu == nu - 2) else 0
            fb = bm.faces.new((bot_g[iv][iu], bot_g[iv + 1][iu], bot_g[iv + 1][iu + 1], bot_g[iv][iu + 1]))
            fb.material_index = 1

    perim: List[Tuple[int, int]] = []
    for iu in range(nu - 1):
        perim.append((0, iu))
    for iv in range(nv - 1):
        perim.append((iv, nu - 1))
    for iu in range(nu - 1, 0, -1):
        perim.append((nv - 1, iu))
    for iv in range(nv - 1, 0, -1):
        perim.append((iv, 0))

    for k in range(len(perim)):
        iv0, iu0 = perim[k]
        iv1, iu1 = perim[(k + 1) % len(perim)]
        fe = bm.faces.new((bot_g[iv0][iu0], bot_g[iv1][iu1], top_g[iv1][iu1], top_g[iv0][iu0]))
        fe.material_index = 1

    roof_obj = C.create_mesh_obj(
        "choga_gable_thatch",
        bm,
        material=[mats["thatch"], mats["thatch_reed"]],
    )
    for p in roof_obj.data.polygons:
        p.use_smooth = True
    objs.append(roof_obj)

    # Woven Straw Ridge Cap (`용마름`) running along Y at apex
    objs.append(_add_pole_between(
        "yongmareum_ridge",
        (x_ridge, -y_half - 0.025, z_ridge + thick + 0.022),
        (x_ridge, +y_half + 0.025, z_ridge + thick + 0.022),
        r0=0.072,
        r1=0.072,
        segs=7,
        cap_ends=True,
        material=mats["straw_rope"],
    ))

    # Full Transverse Straw Rope Grid (`새끼줄`) raised cleanly above convex thatch curve!
    rope_ys = (-0.64, -0.38, -0.13, +0.13, +0.38, +0.64)
    for ri, ry in enumerate(rope_ys):
        v_norm = ry / y_half
        pts_back = [_roof_surface_point(u, v_norm) for u in (-0.97, -0.50, -0.04)]
        pts_front = [_roof_surface_point(u, v_norm) for u in (+0.04, +0.50, +0.97)]
        for si, seg_pts in enumerate((pts_back, pts_front)):
            for k in range(len(seg_pts) - 1):
                a = (seg_pts[k][0], ry, seg_pts[k][2] + thick + 0.025)
                b = (seg_pts[k + 1][0], ry, seg_pts[k + 1][2] + thick + 0.025)
                objs.append(_add_pole_between(
                    f"thatch_rope_{ri}_{si}_{k}",
                    a, b,
                    r0=0.013, r1=0.013,
                    segs=4, cap_ends=False,
                    material=mats["straw_rope"],
                ))

    # Longitudinal binding ropes along lower slopes (where river stones sit)
    for si, u_pos in enumerate((-0.68, +0.68)):
        p_a = _roof_surface_point(u_pos, -0.99)
        p_b = _roof_surface_point(u_pos, +0.99)
        objs.append(_add_pole_between(
            f"thatch_long_rope_{si}",
            (p_a[0], p_a[1], p_a[2] + thick + 0.022),
            (p_b[0], p_b[1], p_b[2] + thick + 0.022),
            r0=0.015, r1=0.015,
            segs=4, cap_ends=False,
            material=mats["straw_rope"],
        ))

    # 8 River-Stone Roof Weights (`눌림돌`: 4 on front slope, 4 on back slope)
    stone_v_positions = (-0.64, -0.21, +0.21, +0.64)
    for si, (u_pos, tilt_y) in enumerate(((-0.68, -28.0), (+0.68, +26.0))):
        for ki, sv in enumerate(stone_v_positions):
            px, py, pz = _roof_surface_point(u_pos, sv / y_half)
            objs.append(_add_river_boulder(
                f"nullimdol_{si}_{ki}",
                center=(px, sv, pz + thick + 0.036),
                radii=(0.068, 0.058, 0.038),
                rot_deg=(0.0, tilt_y, (ki * 23.0) - 18.0),
                seed=si * 10 + ki,
                material=mats["granite"] if (si + ki) % 2 == 0 else mats["dark_granite"],
            ))

    # Exposed Gable Bargeboards (`박공 도리/풍판`) & Front Rafter Tips (`서까래`)
    for sy_i, sy in enumerate((-1.0, +1.0)):
        gy = sy * (y_half - 0.035)
        p_apex = _roof_surface_point(0.0, sy * 0.96)
        p_be = _roof_surface_point(-0.96, sy * 0.96)
        p_fe = _roof_surface_point(+0.96, sy * 0.96)
        objs.append(_add_pole_between(
            f"gable_barge_b_{sy_i}",
            (p_apex[0], gy, p_apex[2] - 0.02),
            (p_be[0], gy, p_be[2] - 0.02),
            r0=0.032, r1=0.028, segs=5, cap_ends=False,
            material=mats["timber"],
        ))
        objs.append(_add_pole_between(
            f"gable_barge_f_{sy_i}",
            (p_apex[0], gy, p_apex[2] - 0.02),
            (p_fe[0], gy, p_fe[2] - 0.02),
            r0=0.032, r1=0.028, segs=5, cap_ends=False,
            material=mats["timber"],
        ))

    for ri, ry in enumerate((-0.70, -0.35, 0.0, +0.35, +0.70)):
        p_in = _roof_surface_point(+0.62, ry / y_half)
        p_out = _roof_surface_point(+0.99, ry / y_half)
        objs.append(_add_pole_between(
            f"front_rafter_{ri}",
            (p_in[0], ry, p_in[2] - 0.022),
            (p_out[0], ry, p_out[2] - 0.022),
            r0=0.024, r1=0.020, segs=4, cap_ends=False,
            material=mats["timber"],
        ))

    return objs


# ==============================================================================
# 4. A-FRAME WOODEN FISH & VENISON DRYING RACK (`A자 나무 덕장`)
# ==============================================================================

def _add_dried_fish(
    name: str,
    center: Tuple[float, float, float],
    length: float = 0.23,
    hanging: bool = True,
    rot_z: float = 0.0,
    mat_fish: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """100% manifold sculpted fusiform dried fish (`건조 생선 / 굴비`) with 3D forked tail fin."""
    bm = bmesh.new()
    L = float(length)
    prof = [
        (0.009, 0.005, 0.00 * L),
        (0.032, 0.016, -0.24 * L),
        (0.034, 0.016, -0.52 * L),
        (0.009, 0.005, -0.82 * L),
        (0.030, 0.003, -0.98 * L),
    ]
    rings = []
    for rx, ry, zz in prof:
        row = [
            bm.verts.new((+rx, 0.0, zz)),
            bm.verts.new((0.0, +ry, zz)),
            bm.verts.new((-rx, 0.0, zz)),
            bm.verts.new((0.0, -ry, zz)),
        ]
        rings.append(row)

    # Indent center of tail fin notch cleanly without non-manifold shared edges
    v_nose = bm.verts.new((0.0, 0.0, +0.04 * L))
    v_tail_notch = bm.verts.new((0.0, 0.0, -0.90 * L))
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((rings[0][ni], rings[0][i], v_nose))
        bm.faces.new((rings[-1][i], rings[-1][ni], v_tail_notch))
    for ri in range(len(rings) - 1):
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))

    if hanging:
        rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    else:
        rot_m = Euler((math.radians(90.0), math.radians(85.0), math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=mat_fish)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_venison_haunch(
    name: str,
    top_pos: Tuple[float, float, float],
    mat_meat: bpy.types.Material,
    mat_bone: bpy.types.Material,
) -> bpy.types.Object:
    """Sculpted cured deer leg (`사슴고기 뒷다리`) hanging by its hock shank bone."""
    bm = bmesh.new()
    prof = [
        (0.015, 0.015, 0.00, 1),
        (0.024, 0.022, -0.07, 0),
        (0.072, 0.056, -0.21, 0),
        (0.068, 0.052, -0.33, 0),
        (0.038, 0.030, -0.39, 1),
    ]
    n_seg = 6
    rings = []
    rmats = []
    for rx, ry, zz, midx in prof:
        row = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / float(n_seg)
            ox = 0.010 * math.sin(zz * 9.0)
            row.append(bm.verts.new((rx * math.cos(ang) + ox, ry * math.sin(ang), zz)))
        rings.append(row)
        rmats.append(midx)

    v_top = bm.verts.new((0.0, 0.0, 0.015))
    v_bot = bm.verts.new((0.008, 0.0, -0.405))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((rings[0][ni], rings[0][i], v_top)).material_index = 1
        bm.faces.new((rings[-1][i], rings[-1][ni], v_bot)).material_index = 1
    for ri in range(len(rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(top_pos)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_meat, mat_bone])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_drying_rack(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    xc = 0.58
    dx = 0.19
    y_a, y_b = 0.19, 0.73
    z_base = 0.092
    z_cross = 0.72
    z_horn = 0.80

    for ti, ty in enumerate((y_a, y_b)):
        objs.append(_add_pole_between(
            f"rack_leg_l_{ti}",
            (xc - dx, ty, z_base),
            (xc + 0.045, ty, z_horn),
            r0=0.024, r1=0.019, segs=6,
            material=mats["bark"],
        ))
        objs.append(_add_pole_between(
            f"rack_leg_r_{ti}",
            (xc + dx, ty, z_base),
            (xc - 0.045, ty, z_horn),
            r0=0.024, r1=0.019, segs=6,
            material=mats["bark"],
        ))
        objs.append(_add_pole_between(
            f"rack_brace_{ti}",
            (xc - 0.14, ty, 0.27),
            (xc + 0.14, ty, 0.27),
            r0=0.016, r1=0.016, segs=5,
            material=mats["timber"],
        ))
        objs.append(_add_trim_bar(
            f"rack_lash_{ti}",
            size=(0.054, 0.050, 0.044),
            center=(xc, ty, z_cross),
            cap_ends=True,
            material=mats["straw_rope"],
        ))

    objs.append(_add_pole_between(
        "rack_ridge_pole",
        (xc, y_a - 0.08, z_cross + 0.015),
        (xc, y_b + 0.08, z_cross + 0.015),
        r0=0.022, r1=0.021, segs=6,
        material=mats["timber_warm"],
    ))

    # Lower slatted drying shelf + cross slats + 3 small flat-drying fish
    for si, sx in enumerate((xc - 0.09, xc + 0.09)):
        objs.append(_add_pole_between(
            f"rack_shelf_rail_{si}",
            (sx, y_a - 0.03, 0.285),
            (sx, y_b + 0.03, 0.285),
            r0=0.014, r1=0.014, segs=5,
            material=mats["bamboo"],
        ))
    for cy in (0.29, 0.46, 0.63):
        objs.append(_add_pole_between(
            f"rack_cross_slat_{cy:.2f}",
            (xc - 0.10, cy, 0.292),
            (xc + 0.10, cy, 0.292),
            r0=0.010, r1=0.010, segs=4, cap_ends=False,
            material=mats["bamboo"],
        ))
    for fi, fy in enumerate((0.31, 0.46, 0.61)):
        objs.append(_add_dried_fish(
            f"shelf_fish_{fi}",
            center=(xc + 0.07, fy, 0.312),
            length=0.17,
            hanging=False,
            rot_z=8.0 * (fi - 1),
            mat_fish=mats["dried_fish"],
        ))

    fish_ys = (0.28, 0.39, 0.50)
    for fi, fy in enumerate(fish_ys):
        objs.append(_add_pole_between(
            f"fish_cord_{fi}",
            (xc, fy, z_cross + 0.015),
            (xc, fy, z_cross - 0.055),
            r0=0.006, r1=0.006, segs=4, cap_ends=False,
            material=mats["straw_rope"],
        ))
        objs.append(_add_dried_fish(
            f"hanging_fish_{fi}",
            center=(xc, fy, z_cross - 0.055),
            length=0.23 + 0.015 * (fi % 2),
            hanging=True,
            rot_z=25.0 + 32.0 * fi,
            mat_fish=mats["dried_fish"],
        ))

    vy_meat = 0.63
    objs.append(_add_pole_between(
        "venison_cord",
        (xc, vy_meat, z_cross + 0.015),
        (xc, vy_meat, z_cross - 0.045),
        r0=0.008, r1=0.008, segs=4, cap_ends=False,
        material=mats["straw_rope"],
    ))
    objs.append(_add_venison_haunch(
        "hanging_venison",
        top_pos=(xc, vy_meat, z_cross - 0.045),
        mat_meat=mats["venison"],
        mat_bone=mats["plaster"],
    ))

    return objs


# ==============================================================================
# 5. STRAW MAT (`멍석`), CRISP BAMBOO TRAPS (`통발`), OPEN-MESH NET (`어망`),
#    ONGGl JARS (`옹기`), WEAPON RACKS (`각궁/작살 거치대`), & FIREWOOD
# ==============================================================================

def _build_straw_mat(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []
    cx, cy, cz = 0.56, -0.52, 0.096
    rad = 0.245
    n_seg = 10

    bm = bmesh.new()
    rings_spec = [
        (0.44 * rad, 0.026, 2),
        (0.76 * rad, 0.012, 0),
        (0.91 * rad, 0.024, 1),
        (1.00 * rad, 0.002, 1),
    ]
    rings = []
    rmats = []
    for rr, zz, midx in rings_spec:
        row = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / float(n_seg)
            row.append(bm.verts.new((cx + rr * math.cos(ang), cy + rr * math.sin(ang), cz + zz)))
        rings.append(row)
        rmats.append(midx)

    v_center = bm.verts.new((cx, cy, cz + 0.036))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((rings[0][i], rings[0][ni], v_center)).material_index = 2
    for ri in range(len(rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]

    obj = C.create_mesh_obj(
        "meongseok_straw_mat",
        bm,
        material=[mats["straw_rope"], mats["thatch_reed"], mats["thatch"]],
    )
    for p in obj.data.polygons:
        p.use_smooth = True
    objs.append(obj)
    return objs


def _add_bamboo_fish_trap(
    name: str,
    center: Tuple[float, float, float],
    radius: float = 0.105,
    height: float = 0.28,
    n_seg: int = 7,
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_bamboo: Optional[bpy.types.Material] = None,
    mat_hoop: Optional[bpy.types.Material] = None,
    mat_dark: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Crisp ribbed Joseon woven bamboo fish trap (`대나무 통발`) with protruding dark binding hoops."""
    bm = bmesh.new()
    r = float(radius)
    h = float(height)
    prof = [
        (r * 0.78, 0.00 * h, 0),
        (r * 0.96, 0.28 * h, 1),
        (r * 1.04, 0.36 * h, 0),
        (r * 0.98, 0.66 * h, 1),
        (r * 0.62, 0.98 * h, 1),
        (r * 0.24, 0.76 * h, 2),
    ]
    rings = []
    rmats = []
    for rad, zz, midx in prof:
        row = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / float(n_seg)
            row.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), zz)))
        rings.append(row)
        rmats.append(midx)

    v_bot = bm.verts.new((0.0, 0.0, 0.0))
    v_in = bm.verts.new((0.0, 0.0, 0.70 * h))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((rings[0][ni], rings[0][i], v_bot)).material_index = 0
        bm.faces.new((rings[-1][i], rings[-1][ni], v_in)).material_index = 2
    for ri in range(len(rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    # Keep flat-faceted longitudinal bamboo ribs for authentic woven basket texture!
    return C.create_mesh_obj(name, bm, material=[mat_bamboo, mat_hoop, mat_dark])


def _add_onggi_jar(
    name: str,
    center: Tuple[float, float, float],
    radius: float = 0.10,
    height: float = 0.24,
    mat_glaze: Optional[bpy.types.Material] = None,
    mat_rim: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Plump Korean dark-brown glazed earthenware jar (`옹기 독`) with rolled lip and lid."""
    bm = bmesh.new()
    n_seg = 7
    r = float(radius)
    h = float(height)
    prof = [
        (r * 0.64, 0.00 * h, 0),
        (r * 1.00, 0.42 * h, 0),
        (r * 0.98, 0.68 * h, 0),
        (r * 0.74, 0.90 * h, 1),
        (r * 0.36, 1.00 * h, 0),
    ]
    rings = []
    rmats = []
    for rad, zz, midx in prof:
        row = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / float(n_seg)
            row.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), zz)))
        rings.append(row)
        rmats.append(midx)

    v_top = bm.verts.new((0.0, 0.0, 1.04 * h))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((rings[-1][i], rings[-1][ni], v_top)).material_index = 0
    for ri in range(len(rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_glaze, mat_rim])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_fishing_net_and_traps(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    # 2 upright woven bamboo fish traps (`통발`) on -Y gable side + 1 horizontal trap on -X back walkway
    objs.append(_add_bamboo_fish_trap(
        "tongbal_upright_0",
        center=(-0.56, -0.78, 0.094),
        radius=0.102,
        height=0.29,
        n_seg=7,
        mat_bamboo=mats["bamboo"],
        mat_hoop=mats["timber"],
        mat_dark=mats["interior_dark"],
    ))
    objs.append(_add_bamboo_fish_trap(
        "tongbal_upright_1",
        center=(-0.31, -0.79, 0.094),
        radius=0.096,
        height=0.26,
        n_seg=7,
        rot_deg=(0.0, 0.0, 18.0),
        mat_bamboo=mats["bamboo"],
        mat_hoop=mats["timber"],
        mat_dark=mats["interior_dark"],
    ))
    objs.append(_add_bamboo_fish_trap(
        "tongbal_laid_back",
        center=(-0.81, +0.28, 0.184),
        radius=0.088,
        height=0.28,
        n_seg=7,
        rot_deg=(90.0, 0.0, 4.0),
        mat_bamboo=mats["bamboo"],
        mat_hoop=mats["timber"],
        mat_dark=mats["interior_dark"],
    ))

    # Open-Mesh Diamond Crisscross Fishing Net (`어망`) draped on -Y gable wall!
    # Plaster wall shows right through the diamond openings — true fishing net silhouette!
    ny_wall = -0.696
    x0, x1 = -0.66, -0.12

    def _net_pt(xf: float, zf: float) -> Tuple[float, float, float]:
        px = x0 + xf * (x1 - x0)
        sag = 0.085 * math.sin(math.pi * xf)
        pz = (0.45 + zf * 0.43) - sag * (0.35 + 0.65 * zf)
        py = ny_wall - 0.012 * math.sin(math.pi * xf) * (1.0 - 0.4 * zf)
        return (px, py, pz)

    # Sagged top & bottom border ropes
    for ri, zf_b in enumerate((1.0, 0.0)):
        p_l = _net_pt(0.0, zf_b)
        p_m = _net_pt(0.5, zf_b)
        p_r = _net_pt(1.0, zf_b)
        objs.append(_add_pole_between(f"net_hdr_l_{ri}", p_l, p_m, 0.011, 0.011, segs=4, cap_ends=False, material=mats["straw_rope"]))
        objs.append(_add_pole_between(f"net_hdr_r_{ri}", p_m, p_r, 0.011, 0.011, segs=4, cap_ends=False, material=mats["straw_rope"]))

    # Diagonal crisscross mesh cords forming open diamond netting
    diag_pairs = [
        ((0.00, 0.50), (0.28, 1.00)),
        ((0.00, 0.05), (0.56, 1.00)),
        ((0.20, 0.00), (0.82, 1.00)),
        ((0.48, 0.00), (1.00, 0.88)),
        ((0.74, 0.00), (1.00, 0.45)),
        ((0.00, 0.45), (0.26, 0.00)),
        ((0.00, 0.88), (0.52, 0.00)),
        ((0.18, 1.00), (0.80, 0.00)),
        ((0.44, 1.00), (1.00, 0.05)),
        ((0.72, 1.00), (1.00, 0.50)),
    ]
    for di, ((xa, za), (xb, zb)) in enumerate(diag_pairs):
        objs.append(_add_pole_between(
            f"net_cord_{di}",
            _net_pt(xa, za),
            _net_pt(xb, zb),
            r0=0.0065, r1=0.0065, segs=4, cap_ends=False,
            material=mats["straw_rope"] if di % 2 == 0 else mats["thatch_reed"],
        ))

    # 3 Stone net sinkers (`어망 추`) along bottom rope
    for si, xf_s in enumerate((0.22, 0.50, 0.78)):
        sp = _net_pt(xf_s, 0.0)
        objs.append(_add_river_boulder(
            f"net_sinker_{si}",
            center=(sp[0], sp[1] - 0.006, sp[2] - 0.018),
            radii=(0.020, 0.016, 0.022),
            seed=40 + si,
            material=mats["dark_granite"],
        ))

    return objs


def _build_hunting_gear_jars_and_firewood(mats: dict) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    # 5A. Primary Hunter's Bow & Harpoon Stand (`사냥 활/작살 거치대`) at front-left porch corner
    rx, ry = +0.08, -0.73
    z0 = 0.094
    for dx in (-0.08, +0.08):
        objs.append(_add_trim_bar(
            f"wrack_skid_{dx:+.2f}",
            size=(0.036, 0.16, 0.032),
            center=(rx + dx, ry, z0 + 0.016),
            cap_ends=True,
            material=mats["timber"],
        ))
        objs.append(_add_trim_bar(
            f"wrack_post_{dx:+.2f}",
            size=(0.032, 0.032, 0.56),
            center=(rx + dx, ry + 0.02, z0 + 0.29),
            rot_deg=(6.0, 0.0, 0.0),
            cap_ends=True,
            material=mats["timber"],
        ))
    objs.append(_add_trim_bar(
        "wrack_bar",
        size=(0.22, 0.028, 0.028),
        center=(rx, ry + 0.03, z0 + 0.48),
        cap_ends=True,
        material=mats["timber"],
    ))

    # Korean Double-Reflex Horn Bow (`각궁`) + taut bowstring
    bow_pts = [
        (rx - 0.10, ry - 0.05, z0 + 0.68),
        (rx - 0.13, ry - 0.02, z0 + 0.54),
        (rx - 0.09, ry + 0.01, z0 + 0.40),
        (rx - 0.13, ry - 0.02, z0 + 0.26),
        (rx - 0.10, ry - 0.05, z0 + 0.13),
    ]
    for bi in range(len(bow_pts) - 1):
        objs.append(_add_pole_between(
            f"gakgung_limb_{bi}",
            bow_pts[bi], bow_pts[bi + 1],
            r0=0.014, r1=0.013, segs=5,
            material=mats["onggi"] if bi in (1, 2) else mats["timber_warm"],
        ))
    objs.append(_add_pole_between(
        "gakgung_string",
        bow_pts[0], bow_pts[-1],
        r0=0.004, r1=0.004, segs=4, cap_ends=False,
        material=mats["straw_rope"],
    ))

    # 2 Barbed Fishing Harpoons / Hunting Spears (`미늘 작살 & 사냥창`)
    for hi, hx in enumerate((rx - 0.01, rx + 0.06)):
        p_bot = (hx, ry - 0.03, z0 + 0.02)
        p_top = (hx + 0.01 * hi, ry + 0.03, z0 + 0.80 + 0.04 * hi)
        objs.append(_add_pole_between(
            f"harpoon_shaft_{hi}",
            p_bot, p_top,
            r0=0.013, r1=0.011, segs=5,
            material=mats["bamboo"],
        ))
        objs.append(_add_pole_between(
            f"harpoon_tip_{hi}",
            p_top,
            (p_top[0], p_top[1] + 0.01, p_top[2] + 0.11),
            r0=0.018, r1=0.002, segs=4,
            material=mats["steel"],
        ))
        if hi == 0:
            objs.append(_add_pole_between(
                "harpoon_barb_l",
                (p_top[0], p_top[1] + 0.006, p_top[2] + 0.06),
                (p_top[0] - 0.026, p_top[1], p_top[2] + 0.02),
                r0=0.007, r1=0.002, segs=4,
                material=mats["steel"],
            ))
            objs.append(_add_pole_between(
                "harpoon_barb_r",
                (p_top[0], p_top[1] + 0.006, p_top[2] + 0.06),
                (p_top[0] + 0.026, p_top[1], p_top[2] + 0.02),
                r0=0.007, r1=0.002, segs=4,
                material=mats["steel"],
            ))

    # Bamboo Quiver (`화살통`) with white feather fletching
    q_bot = (rx + 0.11, ry - 0.01, z0 + 0.02)
    q_top = (rx + 0.09, ry + 0.02, z0 + 0.42)
    objs.append(_add_pole_between(
        "quiver_tube",
        q_bot, q_top,
        r0=0.026, r1=0.028, segs=6,
        material=mats["bamboo"],
    ))
    objs.append(_add_pole_between(
        "quiver_fletching",
        q_top,
        (q_top[0], q_top[1], q_top[2] + 0.10),
        r0=0.022, r1=0.026, segs=5,
        material=mats["feather"],
    ))

    # 5B. Secondary Spear Rack, Onggi Jar, & Stacked Firewood on +Y Gable Side (SE & SW views)
    objs.append(_add_onggi_jar(
        "onggi_front_north",
        center=(+0.02, +0.76, z0),
        radius=0.095,
        height=0.22,
        mat_glaze=mats["onggi"],
        mat_rim=mats["timber"],
    ))
    for si, sx in enumerate((-0.20, -0.13)):
        pt_b = (sx, +0.77, z0 + 0.01)
        pt_t = (sx, +0.69, z0 + 0.78 + 0.05 * si)
        objs.append(_add_pole_between(
            f"north_spear_{si}",
            pt_b, pt_t,
            r0=0.013, r1=0.011, segs=5,
            material=mats["bamboo"],
        ))
        objs.append(_add_pole_between(
            f"north_spear_tip_{si}",
            pt_t, (pt_t[0], pt_t[1] - 0.01, pt_t[2] + 0.10),
            r0=0.017, r1=0.002, segs=4,
            material=mats["steel"],
        ))

    log_coords = [
        (-0.60, +0.76, z0 + 0.035),
        (-0.51, +0.76, z0 + 0.035),
        (-0.42, +0.76, z0 + 0.035),
        (-0.555, +0.75, z0 + 0.095),
        (-0.465, +0.75, z0 + 0.095),
        (-0.51, +0.74, z0 + 0.152),
    ]
    for li, (lx, ly, lz) in enumerate(log_coords):
        objs.append(_add_pole_between(
            f"firewood_north_{li}",
            (lx, ly - 0.08, lz),
            (lx, ly + 0.08, lz),
            r0=0.034, r1=0.032, segs=4,
            cap_ends=True,
            material=mats["bark"],
            end_mat=mats["straw_rope"],
        ))

    # 5C. Pair of Dark Glazed Onggi Jars along Back (-X) Wall (SW & NW views)
    objs.append(_add_onggi_jar(
        "onggi_back_large",
        center=(-0.81, -0.34, z0),
        radius=0.092,
        height=0.25,
        mat_glaze=mats["onggi"],
        mat_rim=mats["timber"],
    ))
    objs.append(_add_onggi_jar(
        "onggi_back_med",
        center=(-0.81, -0.14, z0),
        radius=0.082,
        height=0.20,
        mat_glaze=mats["onggi"],
        mat_rim=mats["timber"],
    ))

    return objs


# ==============================================================================
# MAIN BUILDER ENTRY POINT
# ==============================================================================

def build_hunter_cottage(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """Build Joseon Imjin War (1592) 2x2m `hunter_cottage`, render contact sheet, and export verified GLB."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("hunter_cottage")

    mats = {
        "granite": C.get_pbr_material("korean_granite"),
        "dark_granite": C.get_pbr_material("dark_granite"),
        "ochre_mud": C.get_pbr_material("ochre_mud"),
        "packed_sand": C.custom_pbr_material(
            "joseon_courtyard_sand", base_hex="#C6A06B", metallic=0.0, roughness=0.88,
            noise_scale=18.0, color_var=0.18, rough_var=0.10, bump_strength=0.20, voronoi_mix=0.22,
        ),
        "moss": C.get_pbr_material("korean_pine_needles"),
        "plaster": C.custom_pbr_material(
            "joseon_warm_mud_plaster", base_hex="#D5BE97", metallic=0.0, roughness=0.84,
            noise_scale=16.0, color_var=0.18, rough_var=0.12, bump_strength=0.22, voronoi_mix=0.20,
        ),
        "timber": C.get_pbr_material("red_pine_timber"),
        "timber_warm": C.custom_pbr_material(
            "joseon_planed_pine", base_hex="#8C5434", metallic=0.0, roughness=0.62,
            noise_scale=16.0, color_var=0.18, rough_var=0.12, bump_strength=0.18, voronoi_mix=0.10,
        ),
        "bark": C.get_pbr_material("red_pine_bark"),
        "hanji": C.get_pbr_material("hanji_warm"),
        "interior_dark": C.get_pbr_material("ash_charcoal"),
        "thatch": C.get_pbr_material("thatch_straw"),
        "thatch_reed": C.get_pbr_material("thatch_reed"),
        "straw_rope": C.get_pbr_material("straw_sack"),
        "bamboo": C.get_pbr_material("bamboo_shaft"),
        "onggi": C.get_pbr_material("onggi_glaze"),
        "steel": C.get_pbr_material("katana_steel"),
        "feather": C.get_pbr_material("feather_white"),
        "dried_fish": C.custom_pbr_material(
            "joseon_dried_fish", base_hex="#BAC1C8", metallic=0.22, roughness=0.46,
            noise_scale=24.0, color_var=0.16, rough_var=0.12, bump_strength=0.14, voronoi_mix=0.18,
        ),
        "venison": C.custom_pbr_material(
            "joseon_cured_venison", base_hex="#9E3329", metallic=0.04, roughness=0.52,
            noise_scale=20.0, color_var=0.20, rough_var=0.14, bump_strength=0.18, voronoi_mix=0.24,
        ),
    }

    parts: List[bpy.types.Object] = []
    parts.extend(_build_courtyard(mats))
    parts.extend(_build_cabin_and_veranda(mats))
    parts.extend(_build_gable_thatch_roof(mats))
    parts.extend(_build_drying_rack(mats))
    parts.extend(_build_straw_mat(mats))
    parts.extend(_build_fishing_net_and_traps(mats))
    parts.extend(_build_hunting_gear_jars_and_firewood(mats))

    cottage_mesh = C.join_and_ground_meshes(
        parts,
        name="HunterCottageMesh",
        target_max_tris=max_tris,
    )
    cottage_mesh.data.validate(verbose=False)
    C.bake_material_and_ao_vertex_colors(cottage_mesh)

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[cottage_mesh],
            title="JOSEON DYNASTY HUNTER & FISHER COTTAGE - 2X2M RTS ASSET",
            subtitle="IMJIN WAR 1592 - DUNJEON FORAGING HUT, DRYING RACK & TRAPS",
            mode="static_ortho",
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[cottage_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


build = build_hunter_cottage


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon 1592 hunter_cottage GLB & ortho contact sheet.")
    parser.add_argument("--out-glb", required=True, help="Output binary .glb file path")
    parser.add_argument("--out-sheet", default="", help="Optional output contact sheet .png path")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_hunter_cottage(
        out_glb_path=args.out_glb,
        out_sheet_path=args.out_sheet or None,
    )
