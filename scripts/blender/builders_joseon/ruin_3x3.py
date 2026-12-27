#!/usr/bin/env python3
"""
Joseon Dynasty / Imjin War (1592) 3D Asset Builder — `ruin_3x3` (Round 4)
Historical Concept: 왜군 방화·약탈 관청/공방 대형 폐허 (3x3m)
  1. Full-thickness vertical-shaft cylindrical Joseon pillar stumps (`탄 기둥 그루터기`, constant `r = 0.088m`
     all the way up to `86%` height — ZERO conical taper!) seated on low weathered `#7E7A72` `주초석` pads
     and topped with multi-splinter broken crowns.
  2. Asymmetric `~1.1-bay` corner surviving `팔작지붕` pavilion (`(-X, -Y)` corner, `1.24m x 1.32m`), opening
     a clear sightline in ALL 4 views (including `NW 315°`) into the collapsed courtyard and burning `마룻대` beams.
  3. Soot-stained warm grey-charcoal weathered plaster walls under the corner roof with a partially collapsed
     upper bay exposing charred internal `외엮기` wood lath slats (zero brand-new cream-white panels).
  4. Expanded, vivid central glowing ember bed (`중앙 이글거리는 화염 잔불`) beneath crossed pitch-black `마룻대`
     beams: bright yellow-orange hot core coals + flame-orange seams + deep crimson ember rim + warm firelight bounce
     onto beams and open rafters.
  5. Dark slate-charcoal `흑기와` (`#232830` – `#383F49`) curved & tabular tile shard clusters contrasting crisply
     against the pale granite `기단`, plus `2.3x` denser corrugated `수키와` tile ribs (~8.5cm spacing) on the roof.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
from typing import List, Optional, Sequence, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C


ASSET_ID = "ruin_3x3"


# ==============================================================================
# PROCEDURAL BMESH HELPERS FOR ROUND 4 JOSEON GIWA HALL RUIN
# ==============================================================================

def _add_sharp_box(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Watertight 12-triangle rectangular timber/stone block."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Diagonal((float(size[0]), float(size[1]), float(size[2]), 1.0)),
        verts=list(bm.verts),
    )
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_top_chamfer_stone(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    chamfer: float = 0.013,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Watertight dressed granite block (`장대석`) with crisp top-long-edge bevels (16 tris)."""
    return C.add_chamfered_beam(
        name=name,
        size=size,
        center=center,
        rot_deg=rot_deg,
        chamfer=chamfer,
        bevel_long_only=True,
        material=material,
    )


def _add_low_weathered_choseok(
    name: str,
    cx: float,
    cy: float,
    base_z: float,
    r_bot: float = 0.152,
    r_top: float = 0.130,
    height: float = 0.048,
    mat_stone: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Low-profile (`4.8cm`) weathered octagonal Joseon granite column base pad (`주초석`, `#7E7A72`)."""
    bm = bmesh.new()
    segs = 8
    v_bot, v_top = [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs + (math.pi / segs)
        ca, sa = math.cos(ang), math.sin(ang)
        v_bot.append(bm.verts.new((cx + r_bot * ca, cy + r_bot * sa, base_z)))
        v_top.append(bm.verts.new((cx + r_top * ca, cy + r_top * sa, base_z + height)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((v_bot[i], v_bot[ni], v_top[ni], v_top[i]))
    bm.faces.new(list(reversed(v_bot)))
    bm.faces.new(v_top)
    return C.create_mesh_obj(name, bm, material=mat_stone)


def _add_stout_pillar_stump(
    name: str,
    cx: float,
    cy: float,
    base_z: float,
    height: float,
    radius: float = 0.088,
    seed: int = 1,
    lean_deg: Tuple[float, float] = (0.0, 0.0),
    mat_lower: Optional[bpy.types.Material] = None,
    mat_char: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Full-thickness cylindrical Joseon timber column stump (`탄 기둥 그루터기`):
      - Strict 1.00x constant shaft radius (`radius = 0.088m`, 17.6cm diameter — ZERO conical taper!)
        from `z = 0` all the way up to `z_collar = height * 0.84`.
      - Topped above `z_collar` by a ragged multi-splinter broken wood crown with 4 stout outer teeth
        (keeping `0.94..1.00 * radius` girth!) alternating with deep V-notches around a recessed charred core.
    """
    rng = random.Random(seed)
    bm = bmesh.new()
    segs = 8

    # Constant-radius vertical column collar right below the jagged break crown!
    z_collar = max(0.14, height - 0.14)
    tooth_adds = [0.15, 0.10, 0.13, 0.08]
    rot_phase = rng.uniform(0.0, 2.0 * math.pi)

    r_base, r_col, r_crown, r_core = [], [], [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs + rot_phase
        ca, sa = math.cos(ang), math.sin(ang)
        # Exact constant column radius from base to upper collar (zero needle/cone taper!)
        r_base.append(bm.verts.new((radius * ca, radius * sa, 0.0)))
        r_col.append(bm.verts.new((radius * ca, radius * sa, z_collar)))

        if i % 2 == 0:
            # Stout full-width vertical wood splinter tooth
            dz = tooth_adds[(i // 2) % 4] * (0.85 + 0.30 * rng.random())
            rt = radius * (0.94 + 0.05 * rng.random())
            r_crown.append(bm.verts.new((rt * ca, rt * sa, z_collar + dz)))
        else:
            # Jagged notch step between splinter teeth
            dz_n = 0.015 + 0.025 * rng.random()
            rn = radius * 0.88
            r_crown.append(bm.verts.new((rn * ca, rn * sa, z_collar + dz_n)))

        r_core.append(bm.verts.new((radius * 0.34 * ca, radius * 0.34 * sa, max(0.08, z_collar - 0.035))))

    for i in range(segs):
        ni = (i + 1) % segs
        # Lower constant-thickness column drum
        bm.faces.new((r_base[i], r_base[ni], r_col[ni], r_col[i])).material_index = (0 if i % 2 == 0 else 1)
        # Jagged outer crown band
        bm.faces.new((r_col[i], r_col[ni], r_crown[ni], r_crown[i])).material_index = 1
        # Inner splinter fracture slope into charred heartwood core
        bm.faces.new((r_crown[i], r_crown[ni], r_core[ni], r_core[i])).material_index = 1

    bm.faces.new(list(reversed(r_base))).material_index = 0
    bm.faces.new(r_core).material_index = 1

    rot_m = Euler((math.radians(lean_deg[0]), math.radians(lean_deg[1]), 0.0), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, base_z)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_lower, mat_char])


def _add_sloped_cheek_wall(
    name: str,
    x_inner: float,
    x_outer: float,
    y_center: float,
    width_y: float,
    base_z: float,
    h_inner: float,
    h_outer: float,
    mat_granite: bpy.types.Material,
) -> bpy.types.Object:
    """Joseon stone stair cheek-block (`소맷돌`, watertight 16 tris)."""
    bm = bmesh.new()
    hy = 0.5 * width_y
    x_mid = x_inner + 0.25 * (x_outer - x_inner)

    pts_xz = [
        (x_inner, base_z),
        (x_outer, base_z),
        (x_outer, base_z + h_outer),
        (x_mid, base_z + h_inner),
        (x_inner, base_z + h_inner),
    ]
    vl = [bm.verts.new((px, y_center - hy, pz)) for px, pz in pts_xz]
    vr = [bm.verts.new((px, y_center + hy, pz)) for px, pz in pts_xz]

    bm.faces.new(list(reversed(vl)))
    bm.faces.new(vr)
    n = len(pts_xz)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((vl[i], vr[i], vr[ni], vl[ni]))

    return C.create_mesh_obj(name, bm, material=mat_granite)


def _add_soot_wall_remnant(
    name: str,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    base_z: float,
    heights_4: Tuple[float, float, float, float],
    thickness: float,
    mat_soot_wall: bpy.types.Material,
    mat_charred_crest: bpy.types.Material,
    mat_char_sill: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Soot-blackened collapsed Joseon perimeter wall remnant (`하인방` sill + jagged wall stub)."""
    objs: List[bpy.types.Object] = []
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    span_vec = v1 - v0
    full_len = span_vec.length
    if full_len < 0.24:
        return objs
    dir_u = span_vec / full_len
    perp_v = Vector((-dir_u.y, dir_u.x, 0.0))
    rot_z = math.degrees(math.atan2(dir_u.y, dir_u.x))

    inset = 0.092
    usable_len = max(0.14, full_len - 2.0 * inset)
    mid_xy = 0.5 * (v0 + v1)

    sill_h = 0.058
    objs.append(_add_sharp_box(
        f"{name}_hainbang",
        size=(usable_len, thickness * 1.15, sill_h),
        center=(mid_xy.x, mid_xy.y, base_z + 0.5 * sill_h),
        rot_deg=(0.0, 0.0, rot_z),
        material=mat_char_sill,
    ))

    bm = bmesh.new()
    z_bot = base_z + sill_h - 0.003
    ht = 0.5 * thickness
    hl = 0.5 * usable_len
    u_fracs = [-1.0, -0.32, +0.34, +1.0]

    fb, ft, bb, bt = [], [], [], []
    for uf, hh in zip(u_fracs, heights_4):
        pt_c = mid_xy + dir_u * (uf * hl)
        z_t = z_bot + max(0.015, hh)
        fb.append(bm.verts.new((pt_c.x - perp_v.x * ht, pt_c.y - perp_v.y * ht, z_bot)))
        ft.append(bm.verts.new((pt_c.x - perp_v.x * (ht * 0.90), pt_c.y - perp_v.y * (ht * 0.90), z_t)))
        bb.append(bm.verts.new((pt_c.x + perp_v.x * ht, pt_c.y + perp_v.y * ht, z_bot)))
        bt.append(bm.verts.new((pt_c.x + perp_v.x * (ht * 0.90), pt_c.y + perp_v.y * (ht * 0.90), z_t)))

    for i in range(3):
        is_breach = (heights_4[i] < 0.045 or heights_4[i + 1] < 0.045)
        m_side = 1 if is_breach else 0
        bm.faces.new((fb[i], fb[i + 1], ft[i + 1], ft[i])).material_index = m_side
        bm.faces.new((bb[i + 1], bb[i], bt[i], bt[i + 1])).material_index = m_side
        bm.faces.new((ft[i], ft[i + 1], bt[i + 1], bt[i])).material_index = 1
        bm.faces.new((bb[i], bb[i + 1], fb[i + 1], fb[i])).material_index = 2

    bm.faces.new((bb[0], fb[0], ft[0], bt[0])).material_index = 2
    bm.faces.new((fb[-1], bb[-1], bt[-1], ft[-1])).material_index = 2

    objs.append(C.create_mesh_obj(
        f"{name}_remnant", bm, material=[mat_soot_wall, mat_charred_crest, mat_char_sill]
    ))
    return objs


def _build_compact_corner_paljak_roof(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    width_x: float,
    length_y: float,
    roof_h: float,
    eave_lift: float,
    mat_pan_tile: bpy.types.Material,
    mat_sukiwa_rib: bpy.types.Material,
    mat_lime_mortar: bpy.types.Material,
    mat_soffit: bpy.types.Material,
    mat_char: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Asymmetric `~1.1-bay` corner surviving Korean `팔작지붕` Giwa roof (`1.24m x 1.30m`):
      - Leaves the entire `+Y` half of the rear `-X` side OPEN so `NW 315°` clearly sees the
        central collapsed courtyard, glowing ember hearth, and burning `마룻대` ridgebeams!
      - DOUBLED `수키와` tile rib density (~8.0cm spacing: 13 ribs on `-X`, 9 ribs on `-Y` hip,
        9 stepped ribs on `+X` = 31 closely-packed ribs!) so every slope reads as corrugated tiled Giwa!
      - Includes jagged stair-stepped `+Y / +X` collapse edge AND a burned-through `-X` slope hole.
    """
    objs: List[bpy.types.Object] = []
    bm = bmesh.new()

    cx, cy = center_xy
    hw = 0.5 * width_x
    hl = 0.5 * length_y
    gable_ratio = 0.44
    th = 0.066

    nx, ny = 9, 9  # 8 x 8 cells over compact 1.24m x 1.30m corner roof
    top_g: List[List[bmesh.types.BMVert]] = []
    bot_g: List[List[bmesh.types.BMVert]] = []

    def _roof_pt(ux: float, vy: float) -> Vector:
        ax, ay = abs(ux), abs(vy)
        gy = max(0.0, (ay - gable_ratio) / max(1e-4, 1.0 - gable_ratio))
        r_dist = min(1.0, max(ax, gy * 0.92 + ax * 0.16))
        slope_z = roof_h * ((1.0 - r_dist) ** 1.38)
        corner_fac = (ax ** 1.6) * (ay ** 1.6)
        edge_fac = max(ax, ay) ** 2.2
        z_lift = eave_lift * (0.24 * edge_fac + 0.96 * corner_fac)
        flare = 1.0 + 0.048 * corner_fac
        px = cx + ux * hw * flare
        py = cy + vy * hl * flare
        pz = base_z + slope_z + z_lift
        return Vector((px, py, pz))

    for iy in range(ny):
        vy = -1.0 + (2.0 * iy) / float(ny - 1)
        rt, rb = [], []
        for ix in range(nx):
            ux = -1.0 + (2.0 * ix) / float(nx - 1)
            p = _roof_pt(ux, vy)
            is_eave = (ix == 0 or ix == nx - 1 or iy == 0)
            drip_drop = -0.014 if is_eave else 0.0
            rt.append(bm.verts.new((p.x, p.y, p.z + th + (0.008 if is_eave else 0.0))))
            rb.append(bm.verts.new((cx + (p.x - cx) * 0.982, cy + (p.y - cy) * 0.982, p.z + drip_drop)))
        top_g.append(rt)
        bot_g.append(rb)

    # Cell mask (ix in 0..7, iy in 0..7):
    def _cell_alive(ix: int, iy: int) -> bool:
        # Burned-through jagged hole on `-X` slope (`NW 315°` & `SW 225°`)
        if (ix, iy) in ((1, 4), (2, 4), (2, 5)):
            return False
        # Jagged broken `+Y` end (`iy == 7`)
        if iy == 7:
            return ix in (0, 1)
        if iy == 6 and ix >= 3:
            return False
        # Stair-stepped `+X` courtyard collapse (`NE 45°` & `SE 135°`)
        if ix == 4:
            return iy <= 5
        if ix == 5:
            return iy <= 4
        if ix == 6:
            return iy <= 3
        if ix == 7:
            return iy <= 2
        return True

    alive = [[_cell_alive(ix, iy) for ix in range(nx - 1)] for iy in range(ny - 1)]

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            if not alive[iy][ix]:
                continue
            adj_dead = (
                (iy > 0 and not alive[iy - 1][ix])
                or (iy + 1 < ny - 1 and not alive[iy + 1][ix])
                or (ix > 0 and not alive[iy][ix - 1])
                or (ix + 1 < nx - 1 and not alive[iy][ix + 1])
                or (iy == ny - 2)
            )
            bm.faces.new((top_g[iy][ix], top_g[iy][ix + 1], top_g[iy + 1][ix + 1], top_g[iy + 1][ix])).material_index = 0
            bm.faces.new((bot_g[iy][ix], bot_g[iy + 1][ix], bot_g[iy + 1][ix + 1], bot_g[iy][ix + 1])).material_index = (4 if adj_dead else 3)

            if iy == 0 or not alive[iy - 1][ix]:
                bm.faces.new((bot_g[iy][ix], bot_g[iy][ix + 1], top_g[iy][ix + 1], top_g[iy][ix])).material_index = (1 if iy == 0 else 4)
            if iy == ny - 2 or not alive[iy + 1][ix]:
                bm.faces.new((bot_g[iy + 1][ix + 1], bot_g[iy + 1][ix], top_g[iy + 1][ix], top_g[iy + 1][ix + 1])).material_index = 4
            if ix == 0 or not alive[iy][ix - 1]:
                bm.faces.new((bot_g[iy + 1][ix], bot_g[iy][ix], top_g[iy][ix], top_g[iy + 1][ix])).material_index = (1 if ix == 0 else 4)
            if ix == nx - 2 or not alive[iy][ix + 1]:
                bm.faces.new((bot_g[iy][ix + 1], bot_g[iy + 1][ix + 1], top_g[iy + 1][ix + 1], top_g[iy][ix + 1])).material_index = (1 if (ix == nx - 2 and iy <= 2) else 4)

    def _add_sukiwa_rib(pts: Sequence[Vector], half_w: float, h_rib: float, mat_idx: int = 1):
        if len(pts) < 2:
            return
        loops = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            vl = bm.verts.new(pt - side * half_w + Vector((0.0, 0.0, -0.004)))
            vr = bm.verts.new(pt + side * half_w + Vector((0.0, 0.0, -0.004)))
            vt = bm.verts.new(pt + Vector((0.0, 0.0, h_rib)))
            loops.append((vl, vr, vt))
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[0], b[0], b[2], a[2])).material_index = mat_idx
            bm.faces.new((a[2], b[2], b[1], a[1])).material_index = mat_idx
            bm.faces.new((a[1], b[1], b[0], a[0])).material_index = mat_idx
        bm.faces.new((loops[0][0], loops[0][2], loops[0][1])).material_index = mat_idx
        bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2])).material_index = mat_idx

    def _add_yangseong_ridge(pts: Sequence[Vector], half_w: float, h_ridge: float):
        if len(pts) < 2:
            return
        loops = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            v_bl = bm.verts.new(pt - side * half_w + Vector((0.0, 0.0, -0.008)))
            v_br = bm.verts.new(pt + side * half_w + Vector((0.0, 0.0, -0.008)))
            v_tr = bm.verts.new(pt + side * (half_w * 0.76) + Vector((0.0, 0.0, h_ridge)))
            v_tl = bm.verts.new(pt - side * (half_w * 0.76) + Vector((0.0, 0.0, h_ridge)))
            loops.append((v_bl, v_br, v_tr, v_tl))
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[3], a[2], b[2], b[3])).material_index = 1
            bm.faces.new((a[1], b[1], b[2], a[2])).material_index = 2
            bm.faces.new((a[0], a[3], b[3], b[0])).material_index = 2
            bm.faces.new((a[0], b[0], b[1], a[1])).material_index = 2
        bm.faces.new((loops[0][0], loops[0][1], loops[0][2], loops[0][3])).material_index = 1
        bm.faces.new((loops[-1][0], loops[-1][3], loops[-1][2], loops[-1][1])).material_index = 4

    # 1. `용마루` main ridge with pale ash-grey `양성` lime-mortar cheeks (snapped at vy = +0.44)
    ridge_pts = []
    for vy_s in (-gable_ratio - 0.06, -0.18, +0.12, +0.42):
        p = _roof_pt(0.0, vy_s)
        lift_end = 0.048 if vy_s < -gable_ratio else 0.0
        ridge_pts.append(Vector((p.x, p.y, p.z + th + lift_end)))
    _add_yangseong_ridge(ridge_pts, half_w=0.060, h_ridge=0.080)

    # 2. Two `-Y` `추녀마루` hip ridges
    p_gable_s = _roof_pt(0.0, -gable_ratio) + Vector((0.0, 0.0, th + 0.02))
    for sx in (-1.0, +1.0):
        p_m = _roof_pt(sx * 0.50, -0.74) + Vector((0.0, 0.0, th))
        p_e = _roof_pt(sx * 1.015, -1.015) + Vector((0.0, 0.0, th + 0.020))
        _add_yangseong_ridge([p_gable_s, p_m, p_e], half_w=0.046, h_ridge=0.056)

    # 3. DOUBLED DENSITY `수키와` ribs (~8cm spacing across ALL intact slopes!)
    # 3A. 13 closely-spaced `수키와` ribs along `-X` slope (interrupted cleanly across burned hole vy in [0.0..+0.42])
    nx_rib_vys = (-0.84, -0.70, -0.56, -0.42, -0.28, -0.14, -0.02, +0.12, +0.26, +0.40, +0.54, +0.68, +0.82)
    for vy_r in nx_rib_vys:
        if -0.01 <= vy_r <= 0.43:
            # Lower eave stub surviving below the burned `-X` roof hole
            _add_sukiwa_rib([
                _roof_pt(-0.76, vy_r) + Vector((0.0, 0.0, th)),
                _roof_pt(-1.015, vy_r) + Vector((0.0, 0.0, th + 0.005)),
            ], half_w=0.020, h_rib=0.028, mat_idx=1)
        elif vy_r > 0.55:
            _add_sukiwa_rib([
                _roof_pt(-0.50, vy_r) + Vector((0.0, 0.0, th)),
                _roof_pt(-1.015, vy_r) + Vector((0.0, 0.0, th + 0.005)),
            ], half_w=0.020, h_rib=0.028, mat_idx=1)
        else:
            ux_in = -0.06 if vy_r >= -gable_ratio else (-0.06 - 0.85 * (-gable_ratio - vy_r))
            _add_sukiwa_rib([
                _roof_pt(max(-0.85, ux_in), vy_r) + Vector((0.0, 0.0, th)),
                _roof_pt(-0.56, vy_r) + Vector((0.0, 0.0, th)),
                _roof_pt(-1.015, vy_r) + Vector((0.0, 0.0, th + 0.005)),
            ], half_w=0.020, h_rib=0.028, mat_idx=1)

    # 3B. 9 closely-spaced `수키와` ribs fanning down the `-Y` hip slope
    for ux_r in (-0.80, -0.60, -0.40, -0.20, 0.00, +0.20, +0.40, +0.60, +0.80):
        vy_top = -gable_ratio - 0.03 - 0.48 * abs(ux_r)
        _add_sukiwa_rib([
            _roof_pt(ux_r * 0.76, max(-0.92, vy_top)) + Vector((0.0, 0.0, th)),
            _roof_pt(ux_r * 0.98, -1.015) + Vector((0.0, 0.0, th + 0.005)),
        ], half_w=0.019, h_rib=0.027, mat_idx=1)

    # 3C. 9 closely-spaced `수키와` ribs along the stair-stepped `+X` courtyard slope
    px_rib_specs = [
        (-0.80, +1.015), (-0.66, +1.015), (-0.52, +1.015), (-0.38, +0.98),
        (-0.24, +0.74), (-0.10, +0.74), (+0.04, +0.50), (+0.18, +0.48), (+0.32, +0.24),
    ]
    for vy_px, ux_end in px_rib_specs:
        ux_in = +0.06 if vy_px >= -gable_ratio else (+0.06 + 0.80 * (-gable_ratio - vy_px))
        if ux_end > ux_in + 0.08:
            _add_sukiwa_rib([
                _roof_pt(ux_in, vy_px) + Vector((0.0, 0.0, th)),
                _roof_pt(ux_end, vy_px) + Vector((0.0, 0.0, th)),
            ], half_w=0.020, h_rib=0.028, mat_idx=1)

    for v in list(bm.verts):
        if not v.link_faces:
            bm.verts.remove(v)

    roof_obj = C.create_mesh_obj(
        name, bm, material=[mat_pan_tile, mat_sukiwa_rib, mat_lime_mortar, mat_soffit, mat_char]
    )
    objs.append(roof_obj)
    return objs


def _add_dark_giwa_shard(
    name: str,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    length: float = 0.21,
    width: float = 0.15,
    thickness: float = 0.015,
    is_curved: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Thin (`1.5cm`) tabular or gently curved dark slate-charcoal `흑기와` (`#242A32` – `#3B434E`)
    roof tile shard (`12` tris broken tabular slab, `20` tris curved `암키와` pan tile).
    """
    bm = bmesh.new()
    hl = 0.5 * length
    hw = 0.5 * width
    th = max(0.010, thickness)

    if is_curved:
        sag = 0.015
        xs_f = [-hw, 0.0, +hw]
        xs_b = [-hw * 0.90, 0.0, +hw * 0.90]
        zs_b = [sag, 0.0, sag]

        fb = [bm.verts.new((x, -hl, z)) for x, z in zip(xs_f, zs_b)]
        ft = [bm.verts.new((x, -hl, z + th)) for x, z in zip(xs_f, zs_b)]
        bb = [bm.verts.new((x, +hl, z)) for x, z in zip(xs_b, zs_b)]
        bt = [bm.verts.new((x, +hl, z + th)) for x, z in zip(xs_b, zs_b)]

        for i in range(2):
            bm.faces.new((ft[i], ft[i + 1], bt[i + 1], bt[i]))
            bm.faces.new((bb[i], bb[i + 1], fb[i + 1], fb[i]))
            bm.faces.new((fb[i], fb[i + 1], ft[i + 1], ft[i]))
            bm.faces.new((bt[i], bt[i + 1], bb[i + 1], bb[i]))
        bm.faces.new((bb[0], fb[0], ft[0], bt[0]))
        bm.faces.new((fb[2], bb[2], bt[2], ft[2]))
    else:
        pts_xy = [
            (-hw, -hl),
            (+hw * 0.94, -hl * 0.86),
            (+hw * 0.78, +hl),
            (-hw * 0.88, +hl * 0.92),
        ]
        vb = [bm.verts.new((px, py, 0.0)) for px, py in pts_xy]
        vt = [bm.verts.new((px, py, th)) for px, py in pts_xy]
        bm.faces.new(list(reversed(vb)))
        bm.faces.new(vt)
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_dark_ash_mound(
    name: str,
    center: Tuple[float, float, float],
    rx: float,
    ry: float,
    height: float,
    seed: int,
    mat_primary: bpy.types.Material,
    mat_secondary: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """100% NON-EMISSIVE low craggy charcoal-ash or dark-giwa rubble bed (24 tris)."""
    rng = random.Random(seed)
    bm = bmesh.new()
    segs = 8
    outer_ring, mid_ring = [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        j1 = 0.82 + 0.28 * rng.random()
        j2 = 0.44 + 0.20 * rng.random()
        outer_ring.append(bm.verts.new((rx * j1 * math.cos(ang), ry * j1 * math.sin(ang), 0.0)))
        mid_ring.append(bm.verts.new((
            rx * j2 * math.cos(ang + 0.14),
            ry * j2 * math.sin(ang + 0.14),
            height * (0.62 + 0.26 * rng.random()),
        )))
    apex = bm.verts.new((0.0, 0.0, height))

    use_sec = mat_secondary is not None
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((outer_ring[i], outer_ring[ni], mid_ring[ni], mid_ring[i])).material_index = (1 if (use_sec and i % 2 == 1) else 0)
        bm.faces.new((mid_ring[i], mid_ring[ni], apex)).material_index = (1 if (use_sec and i % 3 == 0) else 0)
    bm.faces.new(list(reversed(outer_ring))).material_index = 0

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    mats = [mat_primary, mat_secondary] if use_sec else [mat_primary]
    return C.create_mesh_obj(name, bm, material=mats)


def _add_irregular_coal_chunk(
    name: str,
    center: Tuple[float, float, float],
    size_xyz: Tuple[float, float, float],
    rot_z: float,
    seed: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Irregular craggy 6-vert polyhedral glowing coal cluster / ember seam (8 tris)."""
    rng = random.Random(seed)
    bm = bmesh.new()
    sx, sy, sz = 0.5 * size_xyz[0], 0.5 * size_xyz[1], size_xyz[2]
    v_bot = bm.verts.new((0.0, 0.0, 0.0))
    v_top = bm.verts.new((sx * 0.16 * (rng.random() - 0.5), sy * 0.16 * (rng.random() - 0.5), sz))
    ring = [
        bm.verts.new((+sx * (0.82 + 0.36 * rng.random()), sy * 0.15 * (rng.random() - 0.5), sz * 0.46)),
        bm.verts.new((sx * 0.15 * (rng.random() - 0.5), +sy * (0.82 + 0.36 * rng.random()), sz * 0.52)),
        bm.verts.new((-sx * (0.82 + 0.36 * rng.random()), sy * 0.15 * (rng.random() - 0.5), sz * 0.44)),
        bm.verts.new((sx * 0.15 * (rng.random() - 0.5), -sy * (0.82 + 0.36 * rng.random()), sz * 0.50)),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((ring[i], ring[ni], v_top))
        bm.faces.new((ring[ni], ring[i], v_bot))

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_pitch_black_fallen_log(
    name: str,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float,
    seed: int,
    warm_underside: bool,
    mat_pitch_char: bpy.types.Material,
    mat_warm_under: bpy.types.Material,
    mat_ember_core: bpy.types.Material,
) -> bpy.types.Object:
    """
    Pitch-black (`#151312`) fallen charred `마룻대` ridge-beam with jagged splintered ends,
    warm orange firelight bounce along lower flanks, & glowing ember crack at fire crossing.
    """
    rng = random.Random(seed)
    bm = bmesh.new()
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = max(0.15, axis.length)
    w_dir = axis / length
    ref = Vector((0.0, 0.0, 1.0)) if abs(w_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    segs = 5
    stations = [0.0, 0.34, 0.66, 1.0]
    rings = []
    for si, t in enumerate(stations):
        c_pt = v0 + w_dir * (length * t)
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            ca, sa = math.cos(ang), math.sin(ang)
            end_j = 0.0
            if si == 0:
                end_j = -0.08 * ((i % 2) * (0.6 + 0.6 * rng.random()))
            elif si == len(stations) - 1:
                end_j = +0.09 * (((i + 1) % 2) * (0.6 + 0.6 * rng.random()))
            rad = radius * (0.88 + 0.16 * ((i + si) % 2))
            pt = c_pt + w_dir * end_j + u_dir * (rad * ca) + v_dir * (rad * sa)
            row.append(bm.verts.new(pt))
        rings.append(row)

    for si in range(len(rings) - 1):
        is_mid = (si == 1)
        for i in range(segs):
            ni = (i + 1) % segs
            f = bm.faces.new((rings[si][i], rings[si][ni], rings[si + 1][ni], rings[si + 1][i]))
            ang_mid = (2.0 * math.pi * (i + 0.5)) / segs
            sin_a = math.sin(ang_mid)
            # Keep top faces (`sin_a >= -0.05`) pitch-black `#151312` so logs silhouette crisply over the fire;
            # only downward-facing undersides/lower flanks catch warm orange fire-bounce & ember glow!
            if warm_underside and is_mid and sin_a < -0.45:
                f.material_index = 2
            elif warm_underside and sin_a < -0.05:
                f.material_index = 1
            else:
                f.material_index = 0

    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0
    return C.create_mesh_obj(name, bm, material=[mat_pitch_char, mat_warm_under, mat_ember_core])


# ==============================================================================
# MAIN ASSET BUILDER — `ruin_3x3` (ROUND 4)
# ==============================================================================

def build_ruin_3x3(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
    **kwargs,
) -> dict:
    """Build Imjin War (1592) 3x3m Burned Joseon Government Hall / Workshop Ruin (`ruin_3x3`)."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # --------------------------------------------------------------------------
    # HIGH-CONTRAST IMJIN WAR PBR PALETTE (ROUND 4)
    # --------------------------------------------------------------------------
    # 1. Pale Granite `기단` Plinth + Low Weathered `주초석` (`#7E7A72`)
    mat_granite = C.get_pbr_material("korean_granite")
    mat_dark_stone = C.get_pbr_material("dark_granite")
    mat_choseok_stone = C.custom_pbr_material(
        name="mat_weathered_choseok_7e7a72",
        base_hex="#7E7A72",
        metallic=0.02,
        roughness=0.84,
        noise_scale=18.0,
        color_var=0.24,
        bump_strength=0.26,
        voronoi_mix=0.40,
    )

    # 2. Scorched & Soot-Stained Warm Grey-Charcoal Plaster Walls (ZERO brand-new cream-white!)
    mat_scorched_plaster = C.custom_pbr_material(
        name="mat_scorched_grey_plaster",
        base_hex="#7C766E",
        metallic=0.0,
        roughness=0.88,
        noise_scale=18.0,
        color_var=0.28,
        bump_strength=0.24,
        voronoi_mix=0.28,
    )
    mat_soot_edge_plaster = C.custom_pbr_material(
        name="mat_soot_charcoal_plaster",
        base_hex="#4A4641",
        metallic=0.0,
        roughness=0.92,
        noise_scale=20.0,
        color_var=0.28,
        bump_strength=0.26,
        voronoi_mix=0.32,
    )

    # 3. Surviving `팔작지붕` Giwa Roof + Dark Slate-Charcoal `흑기와` Rubble Shards (`#222830` – `#3A424D`)
    #    (Dark slate-charcoal separates crisply against the pale `#9B968C` granite `기단`!)
    mat_roof_pan = C.custom_pbr_material(
        name="mat_giwa_cool_slate_pan",
        base_hex="#222C38",
        metallic=0.06,
        roughness=0.58,
        noise_scale=22.0,
        color_var=0.16,
        bump_strength=0.22,
        voronoi_mix=0.30,
    )
    mat_sukiwa_rib = C.custom_pbr_material(
        name="mat_sukiwa_cool_grey_rib",
        base_hex="#4F5C6B",
        metallic=0.06,
        roughness=0.54,
        noise_scale=20.0,
        color_var=0.18,
        bump_strength=0.20,
        voronoi_mix=0.28,
    )
    mat_ridge_mortar = C.custom_pbr_material(
        name="mat_ridge_lime_mortar",
        base_hex="#767E86",
        metallic=0.02,
        roughness=0.82,
        noise_scale=18.0,
        color_var=0.16,
        bump_strength=0.22,
        voronoi_mix=0.25,
    )

    # Dark Slate-Charcoal `흑기와` Rubble Shards (dark clay roof tiles — never pale grey!)
    mat_heukgiwa_bed = C.custom_pbr_material(
        name="mat_heukgiwa_rubble_bed",
        base_hex="#22272F",
        metallic=0.05,
        roughness=0.72,
        noise_scale=22.0,
        color_var=0.20,
        bump_strength=0.26,
        voronoi_mix=0.38,
    )
    mat_heukgiwa_dark = C.custom_pbr_material(
        name="mat_heukgiwa_shard_dark",
        base_hex="#252C35",
        metallic=0.07,
        roughness=0.52,
        noise_scale=20.0,
        color_var=0.18,
        bump_strength=0.20,
        voronoi_mix=0.28,
    )
    mat_heukgiwa_mid = C.custom_pbr_material(
        name="mat_heukgiwa_shard_mid",
        base_hex="#303843",
        metallic=0.07,
        roughness=0.54,
        noise_scale=20.0,
        color_var=0.18,
        bump_strength=0.20,
        voronoi_mix=0.28,
    )
    mat_heukgiwa_rim = C.custom_pbr_material(
        name="mat_heukgiwa_shard_rim",
        base_hex="#3D4652",
        metallic=0.06,
        roughness=0.56,
        noise_scale=18.0,
        color_var=0.16,
        bump_strength=0.18,
        voronoi_mix=0.26,
    )

    # 4. Pitch-Black Charred Timber (`#151312`), Warm Fire-Lit Rafters/Logs, & Soot Walls
    mat_pitch_char = C.custom_pbr_material(
        name="mat_pitch_black_char",
        base_hex="#151312",
        metallic=0.0,
        roughness=0.92,
        noise_scale=22.0,
        color_var=0.18,
        bump_strength=0.28,
        voronoi_mix=0.28,
    )
    mat_dark_ash = C.custom_pbr_material(
        name="mat_dark_ash_bed",
        base_hex="#1C1A19",
        metallic=0.0,
        roughness=0.95,
        noise_scale=24.0,
        color_var=0.22,
        bump_strength=0.30,
        voronoi_mix=0.38,
    )
    mat_warm_log_under = C.custom_pbr_material(
        name="mat_warm_firelit_timber",
        base_hex="#4A1E0D",
        metallic=0.0,
        roughness=0.78,
        noise_scale=20.0,
        color_var=0.20,
        bump_strength=0.24,
        voronoi_mix=0.22,
        emission_hex="#B53608",
        emission_strength=0.42,
    )
    mat_weathered_timber = C.custom_pbr_material(
        name="mat_dark_scorched_timber",
        base_hex="#322118",
        metallic=0.0,
        roughness=0.80,
        noise_scale=18.0,
        color_var=0.22,
        bump_strength=0.22,
        voronoi_mix=0.14,
    )
    mat_soot_wall = C.custom_pbr_material(
        name="mat_soot_wall_remnant",
        base_hex="#48443F",
        metallic=0.0,
        roughness=0.90,
        noise_scale=20.0,
        color_var=0.26,
        bump_strength=0.26,
        voronoi_mix=0.32,
    )
    mat_charred_crest = C.custom_pbr_material(
        name="mat_charred_crest",
        base_hex="#282421",
        metallic=0.0,
        roughness=0.94,
        noise_scale=22.0,
        color_var=0.22,
        bump_strength=0.28,
        voronoi_mix=0.36,
    )
    mat_d_green_soot = C.custom_pbr_material(
        name="mat_dancheong_green_soot",
        base_hex="#23463C",
        metallic=0.03,
        roughness=0.70,
        noise_scale=18.0,
        color_var=0.20,
        bump_strength=0.16,
        voronoi_mix=0.16,
    )

    # 5. Expanded Vivid Central Ember Hearth Palette (Hot Yellow-Orange Core + Flame-Orange + Crimson Rim!)
    mat_ember_crimson = C.custom_pbr_material(
        name="mat_ember_crimson_rim",
        base_hex="#A41804",
        metallic=0.02,
        roughness=0.42,
        noise_scale=18.0,
        color_var=0.22,
        bump_strength=0.18,
        voronoi_mix=0.38,
        emission_hex="#C82006",
        emission_strength=1.55,
    )
    mat_ember_orange = C.custom_pbr_material(
        name="mat_ember_flame_orange",
        base_hex="#EB5406",
        metallic=0.02,
        roughness=0.34,
        noise_scale=15.0,
        color_var=0.18,
        bump_strength=0.14,
        voronoi_mix=0.32,
        emission_hex="#FF5E0A",
        emission_strength=2.35,
    )
    mat_ember_yellow_gold = C.custom_pbr_material(
        name="mat_ember_vivid_yellow_orange",
        base_hex="#FFAA08",
        metallic=0.02,
        roughness=0.26,
        noise_scale=12.0,
        color_var=0.14,
        bump_strength=0.10,
        voronoi_mix=0.26,
        emission_hex="#FFB81C",
        emission_strength=3.25,
    )

    parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 1. PALE WEATHERED GRANITE PLINTH (`장대석 기단`) & 3-STEP STONE STAIRS (`돌계단·소맷돌`)
    # --------------------------------------------------------------------------
    plinth_cx, plinth_cy = -0.08, 0.00
    plinth_w, plinth_d, plinth_h = 2.32, 2.44, 0.32
    x_min_p = plinth_cx - 0.5 * plinth_w  # -1.24
    x_max_p = plinth_cx + 0.5 * plinth_w  # +1.08
    y_min_p = plinth_cy - 0.5 * plinth_d  # -1.22
    y_max_p = plinth_cy + 0.5 * plinth_d  # +1.22

    parts.append(_add_sharp_box(
        "plinth_core",
        size=(plinth_w - 0.08, plinth_d - 0.08, plinth_h - 0.010),
        center=(plinth_cx, plinth_cy, 0.5 * (plinth_h - 0.010)),
        material=mat_dark_stone,
    ))
    parts.append(_add_sharp_box(
        "courtyard_floor",
        size=(plinth_w - 0.28, plinth_d - 0.28, 0.028),
        center=(plinth_cx, plinth_cy, plinth_h - 0.010),
        material=mat_dark_ash,
    ))

    for idx, yc in enumerate((-0.78, 0.00, +0.78)):
        parts.append(_add_sharp_box(
            f"ashlar_px_low_{idx}",
            size=(0.16, 0.72, 0.160),
            center=(x_max_p - 0.06, yc, 0.080),
            material=mat_dark_stone if idx == 1 else mat_granite,
        ))
        parts.append(_add_top_chamfer_stone(
            f"ashlar_px_top_{idx}",
            size=(0.20, 0.73, 0.155),
            center=(x_max_p - 0.045, yc, 0.242),
            material=mat_granite,
        ))
        parts.append(_add_sharp_box(
            f"ashlar_nx_low_{idx}",
            size=(0.16, 0.72, 0.160),
            center=(x_min_p + 0.06, yc, 0.080),
            material=mat_granite if idx == 0 else mat_dark_stone,
        ))
        parts.append(_add_top_chamfer_stone(
            f"ashlar_nx_top_{idx}",
            size=(0.20, 0.73, 0.155),
            center=(x_min_p + 0.045, yc, 0.242),
            material=mat_granite if idx <= 1 else mat_dark_stone,
        ))

    for idx, xc in enumerate((-0.76, -0.08, +0.60)):
        parts.append(_add_sharp_box(
            f"ashlar_ny_low_{idx}",
            size=(0.64, 0.16, 0.160),
            center=(xc, y_min_p + 0.06, 0.080),
            material=mat_dark_stone if idx == 1 else mat_granite,
        ))
        parts.append(_add_top_chamfer_stone(
            f"ashlar_ny_top_{idx}",
            size=(0.65, 0.20, 0.155),
            center=(xc, y_min_p + 0.045, 0.242),
            material=mat_granite,
        ))
        parts.append(_add_sharp_box(
            f"ashlar_py_low_{idx}",
            size=(0.64, 0.16, 0.160),
            center=(xc, y_max_p - 0.06, 0.080),
            material=mat_dark_stone if idx >= 1 else mat_granite,
        ))
        if idx == 1:
            parts.append(_add_top_chamfer_stone(
                "ashlar_py_slumped",
                size=(0.46, 0.19, 0.14),
                center=(xc + 0.12, y_max_p + 0.07, 0.11),
                rot_deg=(24.0, 6.0, -9.0),
                material=mat_granite,
            ))
        else:
            parts.append(_add_top_chamfer_stone(
                f"ashlar_py_top_{idx}",
                size=(0.65, 0.20, 0.155),
                center=(xc, y_max_p - 0.045, 0.242),
                material=mat_granite if idx == 0 else mat_dark_stone,
            ))

    for q_idx, (qx, qy) in enumerate((
        (x_min_p + 0.09, y_min_p + 0.09),
        (x_max_p - 0.09, y_min_p + 0.09),
        (x_max_p - 0.09, y_max_p - 0.09),
        (x_min_p + 0.09, y_max_p - 0.09),
    )):
        parts.append(_add_top_chamfer_stone(
            f"corner_quoin_{q_idx}",
            size=(0.21, 0.21, plinth_h),
            center=(qx, qy, 0.5 * plinth_h),
            material=mat_granite,
        ))

    stair_yc = -0.02
    for s_idx, (sx, sd, sh) in enumerate((
        (1.12, 0.15, 0.285),
        (1.24, 0.15, 0.195),
        (1.35, 0.14, 0.100),
    )):
        parts.append(_add_top_chamfer_stone(
            f"stair_step_{s_idx}",
            size=(sd, 0.56, sh),
            center=(sx, stair_yc, 0.5 * sh),
            chamfer=0.010,
            material=mat_granite,
        ))

    for side_idx, sy_off in enumerate((-0.33, +0.33)):
        parts.append(_add_sloped_cheek_wall(
            f"stair_cheek_{side_idx}",
            x_inner=1.04,
            x_outer=1.43,
            y_center=stair_yc + sy_off,
            width_y=0.105,
            base_z=0.0,
            h_inner=0.365,
            h_outer=0.135,
            mat_granite=mat_granite,
        ))

    parts.append(_add_sharp_box(
        "stair_threshold",
        size=(0.18, 0.58, 0.040),
        center=(0.93, stair_yc, plinth_h + 0.016),
        material=mat_choseok_stone,
    ))

    # --------------------------------------------------------------------------
    # 2. ASYMMETRIC `~1.1-BAY` CORNER PAVILION COLUMNS (4) + 10 STOUT FULL-THICKNESS
    #    CYLINDRICAL BURNED PILLAR STUMPS (`탄 기둥 그루터기`) ON `주초석` BASES
    # --------------------------------------------------------------------------
    gx = [-1.04, -0.36, +0.28, +0.92]
    gy = [-1.04, -0.32, +0.36, +1.04]
    choseok_h = 0.048
    z_col_base = plinth_h + choseok_h - 0.004

    # ONLY 4 surviving columns forming the compact `(-X, -Y)` ~1.1-bay corner pavilion!
    surviving_cols = [
        (gx[0], gy[0], mat_weathered_timber),
        (gx[0], gy[1], mat_pitch_char),
        (gx[1], gy[0], mat_weathered_timber),
        (gx[1], gy[1], mat_pitch_char),
    ]
    col_top_z = 1.24
    col_h = col_top_z - z_col_base
    for idx, (cx, cy, cmat) in enumerate(surviving_cols):
        parts.append(_add_low_weathered_choseok(
            f"choseok_surv_{idx}", cx, cy, plinth_h, mat_stone=mat_choseok_stone
        ))
        col_obj = C.add_tapered_cylinder(
            f"col_surv_{idx}",
            r_bottom=0.088,
            r_top=0.084,
            height=col_h,
            vertices=8,
            center=(cx, cy, z_col_base + 0.5 * col_h),
            bevel_width=0.0,
            material=cmat,
        )
        parts.append(C.set_smooth_curved(col_obj))
        parts.append(_add_sharp_box(
            f"judu_surv_{idx}",
            size=(0.19, 0.19, 0.060),
            center=(cx, cy, col_top_z + 0.024),
            material=mat_weathered_timber if cmat == mat_weathered_timber else mat_pitch_char,
        ))

    # 10 Stout Full-Thickness Cylindrical Burned Pillar Stumps (`radius = 0.088m`, ZERO needle taper!)
    # Note `(gx[0], gy[2]) = (-1.04, +0.36)` is NOW an open burned stump so NW 315° sees into the burning hall!
    broken_pillars = [
        (gx[0], gy[2], 0.86, 100, (1.0, 0.8), mat_pitch_char),        # Rear-mid open stump (opens NW 315°!)
        (gx[0], gy[3], 1.22, 101, (1.2, -0.8), mat_weathered_timber), # Tallest corner post (top of NE 45°)
        (gx[1], gy[3], 0.88, 102, (-1.0, 1.4), mat_pitch_char),       # North-East mid-left post
        (gx[2], gy[3], 0.50, 103, (2.2, 1.8), mat_pitch_char),        # Short snapped stump near slumped stone
        (gx[3], gy[3], 0.82, 104, (-1.2, -1.0), mat_weathered_timber),# East corner post
        (gx[3], gy[2], 0.76, 105, (0.8, 1.2), mat_weathered_timber),  # Stair flank right post
        (gx[3], gy[1], 0.74, 106, (-0.8, 1.0), mat_pitch_char),       # Stair flank left post
        (gx[3], gy[0], 0.86, 107, (1.0, 1.2), mat_weathered_timber),  # Front-bottom corner post
        (gx[2], gy[0], 0.68, 108, (-1.5, -0.8), mat_pitch_char),      # South-West mid post
        (gx[1], gy[2], 0.46, 109, (1.8, -1.5), mat_pitch_char),       # Interior snapped stump near fire
    ]
    for idx, (cx, cy, sh, sd, lean, lmat) in enumerate(broken_pillars):
        parts.append(_add_low_weathered_choseok(
            f"choseok_brk_{idx}", cx, cy, plinth_h,
            mat_stone=mat_dark_stone if idx in (3, 9) else mat_choseok_stone,
        ))
        parts.append(_add_stout_pillar_stump(
            f"pillar_stump_{idx}",
            cx=cx,
            cy=cy,
            base_z=z_col_base,
            height=sh,
            radius=0.088,
            seed=sd,
            lean_deg=lean,
            mat_lower=lmat,
            mat_char=mat_pitch_char,
        ))

    # --------------------------------------------------------------------------
    # 3. WEATHERED, SCORCHED & PARTIALLY-COLLAPSED PLASTER WALLS UNDER `~1.1-BAY` ROOF
    # --------------------------------------------------------------------------
    # 3A. `-X` Corner Bay (`y in [-1.04 .. -0.32]`): scorched grey-charcoal plaster + PARTIALLY COLLAPSED upper panel!
    ym_c = 0.5 * (gy[0] + gy[1])
    c_len = (gy[1] - gy[0]) - 0.14
    parts.append(_add_sharp_box(
        "pav_sill_x0",
        size=(0.106, c_len + 0.02, 0.068),
        center=(gx[0], ym_c, plinth_h + 0.038),
        material=mat_pitch_char,
    ))
    # Lower wainscot split into weathered grey plaster (`-Y` half) & soot-blackened plaster (`+Y` half)
    parts.append(_add_sharp_box(
        "pav_wainscot_x0_a",
        size=(0.078, 0.52 * c_len, 0.26),
        center=(gx[0], ym_c - 0.24 * c_len, plinth_h + 0.19),
        material=mat_scorched_plaster,
    ))
    parts.append(_add_sharp_box(
        "pav_wainscot_x0_b",
        size=(0.076, 0.48 * c_len, 0.24),
        center=(gx[0], ym_c + 0.25 * c_len, plinth_h + 0.18),
        material=mat_soot_edge_plaster,
    ))
    parts.append(_add_sharp_box(
        "pav_midrail_x0",
        size=(0.104, c_len, 0.050),
        center=(gx[0], ym_c, plinth_h + 0.33),
        material=mat_pitch_char,
    ))
    # Upper `-X` wall: `-Y` side has scorched plaster remnant; `+Y` half is PARTIALLY COLLAPSED open exposing charred lath slats!
    parts.append(_add_sharp_box(
        "pav_upper_remnant_x0",
        size=(0.076, 0.44 * c_len, 0.48),
        center=(gx[0], gy[0] + 0.07 + 0.22 * c_len, plinth_h + 0.60),
        material=mat_scorched_plaster,
    ))
    parts.append(_add_sharp_box(
        "pav_upper_soot_jagged_x0",
        size=(0.074, 0.22 * c_len, 0.24),
        center=(gx[0], ym_c + 0.05, plinth_h + 0.47),
        rot_deg=(-14.0, 0.0, 0.0),
        material=mat_soot_edge_plaster,
    ))
    # Exposed charred internal bamboo/wood lath strips (`외엮기`) across the collapsed upper wall opening!
    parts.append(_add_sharp_box(
        "pav_lath_v_x0",
        size=(0.036, 0.032, 0.50),
        center=(gx[0], ym_c + 0.14, plinth_h + 0.60),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "pav_lath_h_x0",
        size=(0.036, 0.52 * c_len, 0.030),
        center=(gx[0], ym_c + 0.12, plinth_h + 0.64),
        rot_deg=(8.0, 0.0, 0.0),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "pav_toprail_x0",
        size=(0.102, c_len + 0.02, 0.056),
        center=(gx[0], ym_c, plinth_h + 0.88),
        material=mat_pitch_char,
    ))

    # 3B. `-Y` Gable Bay (`x in [-1.04 .. -0.36]`): scorched grey-charcoal plaster + dark mullions + broken crooked `창호`
    xm_sw = 0.5 * (gx[0] + gx[1])
    sw_len = (gx[1] - gx[0]) - 0.14
    parts.append(_add_sharp_box(
        "pav_sill_sw",
        size=(sw_len + 0.02, 0.106, 0.068),
        center=(xm_sw, gy[0], plinth_h + 0.038),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "pav_wainscot_sw",
        size=(sw_len, 0.078, 0.26),
        center=(xm_sw, gy[0], plinth_h + 0.19),
        material=mat_scorched_plaster,
    ))
    parts.append(_add_sharp_box(
        "pav_midrail_sw",
        size=(sw_len + 0.02, 0.104, 0.050),
        center=(xm_sw, gy[0], plinth_h + 0.33),
        material=mat_weathered_timber,
    ))
    parts.append(_add_sharp_box(
        "pav_upper_sw_left",
        size=(0.34 * sw_len, 0.076, 0.50),
        center=(gx[0] + 0.07 + 0.17 * sw_len, gy[0], plinth_h + 0.60),
        material=mat_scorched_plaster,
    ))
    parts.append(_add_sharp_box(
        "pav_upper_sw_right_soot",
        size=(0.30 * sw_len, 0.076, 0.50),
        center=(gx[1] - 0.07 - 0.15 * sw_len, gy[0], plinth_h + 0.60),
        material=mat_soot_edge_plaster,
    ))
    parts.append(_add_sharp_box(
        "pav_win_void_sw",
        size=(0.40 * sw_len, 0.055, 0.48),
        center=(xm_sw + 0.01, gy[0] + 0.01, plinth_h + 0.60),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "pav_win_brk_mull_sw",
        size=(0.032, 0.082, 0.42),
        center=(xm_sw + 0.01, gy[0] - 0.006, plinth_h + 0.58),
        rot_deg=(0.0, 14.0, 0.0),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "pav_toprail_sw",
        size=(sw_len + 0.02, 0.102, 0.056),
        center=(xm_sw, gy[0], plinth_h + 0.88),
        material=mat_pitch_char,
    ))

    # 3C. Low Soot-Blackened Broken Perimeter Wall Remnants (including `[gy[1]..gy[2]]` along `-X` so NW 315° is WIDE OPEN!)
    burned_wall_bays = [
        ((gx[0], gy[1]), (gx[0], gy[2]), (0.30, 0.11, 0.05, 0.18)),  # Low collapsed `-X` mid bay -> opens NW 315° view!
        ((gx[0], gy[2]), (gx[0], gy[3]), (0.20, 0.07, 0.05, 0.18)),
        ((gx[0], gy[3]), (gx[1], gy[3]), (0.20, 0.08, 0.05, 0.17)),
        ((gx[2], gy[3]), (gx[3], gy[3]), (0.09, 0.05, 0.10, 0.19)),
        ((gx[3], gy[3]), (gx[3], gy[2]), (0.19, 0.08, 0.06, 0.17)),
        ((gx[3], gy[1]), (gx[3], gy[0]), (0.18, 0.07, 0.08, 0.20)),
        ((gx[2], gy[0]), (gx[1], gy[0]), (0.15, 0.07, 0.11, 0.24)),
    ]
    for idx, (p_a, p_b, h4) in enumerate(burned_wall_bays):
        parts.extend(_add_soot_wall_remnant(
            f"broken_wall_{idx}",
            p0=p_a,
            p1=p_b,
            base_z=plinth_h + 0.004,
            heights_4=h4,
            thickness=0.092,
            mat_soot_wall=mat_soot_wall,
            mat_charred_crest=mat_charred_crest,
            mat_char_sill=mat_pitch_char,
        ))

    for br_idx, (p_a, p_b) in enumerate((
        ((gx[1], gy[3]), (gx[2], gy[3])),
        ((gx[3], gy[0]), (gx[2], gy[0])),
    )):
        va, vb = Vector((p_a[0], p_a[1], 0.0)), Vector((p_b[0], p_b[1], 0.0))
        mid = 0.5 * (va + vb)
        rz = math.degrees(math.atan2(vb.y - va.y, vb.x - va.x))
        parts.append(_add_sharp_box(
            f"breached_hainbang_{br_idx}",
            size=((vb - va).length - 0.18, 0.105, 0.056),
            center=(mid.x, mid.y, plinth_h + 0.030),
            rot_deg=(0.0, 0.0, rz),
            material=mat_pitch_char,
        ))

    # --------------------------------------------------------------------------
    # 4. COMPACT `~1.1-BAY` CORNER `팔작지붕` GIWA ROOF (`2.3x` DENSER `수키와` RIBS!)
    #    & FIRE-LIT OVERHANGING CHARRED RAFTERS
    # --------------------------------------------------------------------------
    parts.append(_add_sharp_box(
        "eave_beam_outer_x",
        size=(0.11, 1.04, 0.092),
        center=(gx[0], -0.64, col_top_z + 0.02),
        material=mat_weathered_timber,
    ))
    parts.append(_add_sharp_box(
        "dancheong_frieze_outer_x",
        size=(0.122, 0.96, 0.040),
        center=(gx[0], -0.66, col_top_z + 0.072),
        material=mat_d_green_soot,
    ))
    parts.append(_add_sharp_box(
        "eave_beam_inner_x",
        size=(0.11, 1.02, 0.092),
        center=(gx[1], -0.65, col_top_z + 0.02),
        material=mat_pitch_char,
    ))

    for b_idx, (by, bmat) in enumerate(((gy[0], mat_weathered_timber), (gy[1], mat_pitch_char))):
        parts.append(_add_sharp_box(
            f"daedeulbo_{b_idx}",
            size=(0.82, 0.11, 0.102),
            center=(-0.70, by, col_top_z + 0.05),
            material=bmat,
        ))
        parts.append(_add_sharp_box(
            f"dongjaju_{b_idx}",
            size=(0.080, 0.080, 0.38),
            center=(-0.70, by if b_idx == 1 else -0.84, col_top_z + 0.26),
            material=bmat,
        ))

    parts.append(_add_sharp_box(
        "hapgak_gable_panel",
        size=(0.40, 0.06, 0.18),
        center=(-0.70, -0.92, col_top_z + 0.34),
        material=mat_soot_edge_plaster,
    ))

    # Protruding charred `종도리` & `중도리` purlins jutting past `y = -0.02` out over the burned courtyard!
    parts.append(_add_sharp_box(
        "jongdori_ridgepole",
        size=(0.090, 1.08, 0.090),
        center=(-0.70, -0.42, col_top_z + 0.44),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "jungdori_courtyard",
        size=(0.080, 1.12, 0.080),
        center=(-0.50, -0.46, col_top_z + 0.24),
        material=mat_pitch_char,
    ))
    parts.append(_add_sharp_box(
        "jungdori_rear_hole",
        size=(0.080, 1.10, 0.080),
        center=(-0.90, -0.48, col_top_z + 0.24),
        material=mat_pitch_char,
    ))

    # Exposed charred `서까래` rafters (pitch-black charred wood illuminated naturally from below by warm bounce light!)
    for r_idx, ry in enumerate((-0.66, -0.50, -0.34, -0.18, -0.04)):
        parts.append(_add_sharp_box(
            f"rafter_nx_{r_idx}",
            size=(0.58, 0.046, 0.046),
            center=(-0.94, ry, col_top_z + 0.25),
            rot_deg=(0.0, -34.0, 2.0 * ((r_idx % 3) - 1)),
            material=mat_pitch_char,
        ))

    for r_idx, ry in enumerate((-0.62, -0.46, -0.30, -0.14, +0.02)):
        r_len = 0.64 if r_idx % 2 == 0 else 0.48
        cx_r = -0.70 + 0.5 * r_len * math.cos(math.radians(34.0))
        cz_r = (col_top_z + 0.44) - 0.5 * r_len * math.sin(math.radians(34.0))
        parts.append(_add_sharp_box(
            f"rafter_px_{r_idx}",
            size=(r_len, 0.046, 0.046),
            center=(cx_r, ry, cz_r),
            rot_deg=(0.0, +34.0, 3.0 * ((r_idx % 3) - 1)),
            material=mat_pitch_char,
        ))

    parts.extend(_build_compact_corner_paljak_roof(
        "surviving_corner_paljak_roof",
        center_xy=(-0.70, -0.64),
        base_z=col_top_z + 0.04,
        width_x=1.24,   # x spans [-1.32 .. -0.08]
        length_y=1.30,  # y spans [-1.29 .. +0.01] (~1.1 bays -> leaves y in [0.01..1.22] WIDE OPEN!)
        roof_h=0.49,
        eave_lift=0.11,
        mat_pan_tile=mat_roof_pan,
        mat_sukiwa_rib=mat_sukiwa_rib,
        mat_lime_mortar=mat_ridge_mortar,
        mat_soffit=mat_d_green_soot,
        mat_char=mat_pitch_char,
    ))

    # --------------------------------------------------------------------------
    # 5. EXPANDED & BRIGHTENED CENTRAL GLOWING EMBER BED (`중앙 이글거리는 화염 잔불`)
    #    (Vivid Yellow-Orange Core + Flame-Orange Seams + Crimson Rim + Black Clinkers)
    # --------------------------------------------------------------------------
    fire_cx, fire_cy = +0.10, +0.04

    parts.append(_add_dark_ash_mound(
        "central_dark_ash_bed",
        center=(fire_cx, fire_cy, plinth_h + 0.005),
        rx=0.72,
        ry=0.74,
        height=0.036,
        seed=301,
        mat_primary=mat_dark_ash,
        mat_secondary=mat_pitch_char,
    ))

    # 30 Expanded Multi-Tier Irregular Glowing Coal Clusters + 6 Black Charcoal Clinkers
    #   (Spans r ~ 0.48m around `(0.10, +0.04)` so vivid fire pops unmistakably from ALL 4 views!)
    ember_clusters = [
        # Tier A: 10 Vivid Yellow-Orange Hot Core Coals (`#FFB81C` @ 3.25) right around the X-crossed beams
        (fire_cx + 0.00, fire_cy + 0.00, plinth_h + 0.042, (0.14, 0.10, 0.064), +24.0, 601, mat_ember_yellow_gold),
        (fire_cx - 0.12, fire_cy + 0.08, plinth_h + 0.042, (0.13, 0.09, 0.062), -38.0, 602, mat_ember_yellow_gold),
        (fire_cx + 0.13, fire_cy - 0.08, plinth_h + 0.042, (0.13, 0.09, 0.062), -32.0, 603, mat_ember_yellow_gold),
        (fire_cx + 0.08, fire_cy + 0.13, plinth_h + 0.040, (0.12, 0.085, 0.058), +48.0, 604, mat_ember_yellow_gold),
        (fire_cx - 0.09, fire_cy - 0.13, plinth_h + 0.040, (0.12, 0.085, 0.058), +44.0, 605, mat_ember_yellow_gold),
        (fire_cx + 0.19, fire_cy + 0.05, plinth_h + 0.038, (0.11, 0.080, 0.056), +14.0, 606, mat_ember_yellow_gold),
        (fire_cx - 0.19, fire_cy - 0.04, plinth_h + 0.038, (0.11, 0.080, 0.056), -16.0, 607, mat_ember_yellow_gold),
        (fire_cx - 0.03, fire_cy + 0.19, plinth_h + 0.038, (0.11, 0.080, 0.056), +72.0, 608, mat_ember_yellow_gold),
        (fire_cx + 0.03, fire_cy - 0.19, plinth_h + 0.038, (0.11, 0.080, 0.056), -68.0, 609, mat_ember_yellow_gold),
        (fire_cx - 0.16, fire_cy + 0.18, plinth_h + 0.038, (0.11, 0.078, 0.054), -40.0, 610, mat_ember_yellow_gold),

        # Tier B: 10 Fiery Flame-Orange Ember Seams (`#FF5E0A` @ 2.35) radiating along & between the beams
        (fire_cx - 0.25, fire_cy + 0.22, plinth_h + 0.035, (0.17, 0.10, 0.056), -38.0, 611, mat_ember_orange),
        (fire_cx + 0.26, fire_cy - 0.20, plinth_h + 0.035, (0.17, 0.10, 0.056), -36.0, 612, mat_ember_orange),
        (fire_cx - 0.20, fire_cy - 0.23, plinth_h + 0.035, (0.16, 0.095, 0.054), +46.0, 613, mat_ember_orange),
        (fire_cx + 0.22, fire_cy + 0.23, plinth_h + 0.035, (0.16, 0.095, 0.054), +44.0, 614, mat_ember_orange),
        (fire_cx + 0.30, fire_cy + 0.08, plinth_h + 0.034, (0.15, 0.090, 0.052), +16.0, 615, mat_ember_orange),
        (fire_cx - 0.30, fire_cy - 0.06, plinth_h + 0.034, (0.15, 0.090, 0.052), -14.0, 616, mat_ember_orange),
        (fire_cx + 0.06, fire_cy + 0.30, plinth_h + 0.034, (0.15, 0.090, 0.052), +78.0, 617, mat_ember_orange),
        (fire_cx - 0.05, fire_cy - 0.30, plinth_h + 0.034, (0.15, 0.090, 0.052), -76.0, 618, mat_ember_orange),
        (fire_cx - 0.32, fire_cy + 0.10, plinth_h + 0.033, (0.14, 0.085, 0.050), -22.0, 619, mat_ember_orange),
        (fire_cx + 0.28, fire_cy - 0.07, plinth_h + 0.033, (0.14, 0.085, 0.050), +25.0, 620, mat_ember_orange),

        # Tier C: 10 Deep Crimson-Red Outer Ember Rim Clusters (`#C82006` @ 1.55)
        (fire_cx - 0.38, fire_cy + 0.31, plinth_h + 0.028, (0.16, 0.095, 0.048), -38.0, 621, mat_ember_crimson),
        (fire_cx + 0.39, fire_cy - 0.29, plinth_h + 0.028, (0.16, 0.095, 0.048), -40.0, 622, mat_ember_crimson),
        (fire_cx - 0.31, fire_cy - 0.32, plinth_h + 0.028, (0.15, 0.092, 0.048), +46.0, 623, mat_ember_crimson),
        (fire_cx + 0.33, fire_cy + 0.33, plinth_h + 0.028, (0.15, 0.092, 0.048), +48.0, 624, mat_ember_crimson),
        (fire_cx + 0.42, fire_cy + 0.10, plinth_h + 0.026, (0.14, 0.088, 0.045), +12.0, 625, mat_ember_crimson),
        (fire_cx - 0.42, fire_cy - 0.08, plinth_h + 0.026, (0.14, 0.088, 0.045), -15.0, 626, mat_ember_crimson),
        (fire_cx + 0.08, fire_cy + 0.42, plinth_h + 0.026, (0.14, 0.088, 0.045), +82.0, 627, mat_ember_crimson),
        (fire_cx - 0.06, fire_cy - 0.41, plinth_h + 0.026, (0.14, 0.088, 0.045), -80.0, 628, mat_ember_crimson),
        (fire_cx - 0.22, fire_cy + 0.38, plinth_h + 0.026, (0.13, 0.084, 0.044), -55.0, 629, mat_ember_crimson),
        (fire_cx + 0.22, fire_cy - 0.38, plinth_h + 0.026, (0.13, 0.084, 0.044), +58.0, 630, mat_ember_crimson),

        # Tier E: North-West Ember Trail along `fallen_marutdae_0` (`x in [-0.46..-0.12], y in [+0.28..+0.56]`)
        #         so `NW VIEW (315°)` ALSO sees vivid yellow-orange & crimson embers burning past the corner roof!
        (-0.34, +0.44, plinth_h + 0.036, (0.14, 0.090, 0.056), -36.0, 640, mat_ember_yellow_gold),
        (-0.22, +0.36, plinth_h + 0.038, (0.13, 0.088, 0.056), -40.0, 641, mat_ember_yellow_gold),
        (-0.44, +0.50, plinth_h + 0.032, (0.15, 0.092, 0.050), -34.0, 642, mat_ember_orange),
        (-0.28, +0.54, plinth_h + 0.030, (0.14, 0.086, 0.048), +22.0, 643, mat_ember_orange),
        (-0.14, +0.48, plinth_h + 0.032, (0.14, 0.086, 0.048), -52.0, 644, mat_ember_orange),
        (-0.50, +0.38, plinth_h + 0.028, (0.14, 0.084, 0.044), +18.0, 645, mat_ember_crimson),
        (-0.38, +0.60, plinth_h + 0.026, (0.13, 0.080, 0.044), -44.0, 646, mat_ember_crimson),

        # Tier D: 6 Pitch-Black Charcoal Clinkers (`#151312`) breaking up the glowing bed organically
        (fire_cx + 0.05, fire_cy - 0.04, plinth_h + 0.050, (0.09, 0.07, 0.054), +20.0, 631, mat_pitch_char),
        (fire_cx - 0.08, fire_cy - 0.03, plinth_h + 0.048, (0.09, 0.07, 0.052), -35.0, 632, mat_pitch_char),
        (fire_cx + 0.14, fire_cy + 0.12, plinth_h + 0.045, (0.10, 0.075, 0.050), +50.0, 633, mat_pitch_char),
        (fire_cx - 0.15, fire_cy - 0.14, plinth_h + 0.045, (0.10, 0.075, 0.050), -44.0, 634, mat_pitch_char),
        (fire_cx - 0.22, fire_cy + 0.06, plinth_h + 0.042, (0.10, 0.075, 0.048), +15.0, 635, mat_pitch_char),
        (fire_cx + 0.21, fire_cy - 0.14, plinth_h + 0.042, (0.10, 0.075, 0.048), -28.0, 636, mat_pitch_char),
    ]
    for idx, (ccx, ccy, ccz, csz, crz, csd, cmat) in enumerate(ember_clusters):
        parts.append(_add_irregular_coal_chunk(
            f"ember_coal_chunk_{idx}",
            center=(ccx, ccy, ccz),
            size_xyz=csz,
            rot_z=crz,
            seed=csd,
            material=cmat,
        ))

    # 4 Pitch-Black (`#151312`) Crisscrossing Fallen `마룻대` Ridge-Beams over the vivid glowing hearth
    #   (Visible from NW 315° too because the surviving roof stops at `y = +0.01`!)
    fallen_beams = [
        ((-0.44, +0.52, plinth_h + 0.23), (+0.64, -0.34, plinth_h + 0.085), 0.074, 401, True),
        ((-0.24, -0.46, plinth_h + 0.085), (+0.56, +0.50, plinth_h + 0.21), 0.070, 402, True),
        ((-0.56, +0.06, plinth_h + 0.42), (+0.08, +0.26, plinth_h + 0.12), 0.054, 403, True),
        ((+0.04, -0.68, plinth_h + 0.13), (+0.64, -0.54, plinth_h + 0.065), 0.048, 404, False),
    ]
    for idx, (pa, pb, rad, sd, w_under) in enumerate(fallen_beams):
        parts.append(_add_pitch_black_fallen_log(
            f"fallen_marutdae_{idx}",
            p0=pa,
            p1=pb,
            radius=rad,
            seed=sd,
            warm_underside=w_under,
            mat_pitch_char=mat_pitch_char,
            mat_warm_under=mat_warm_log_under,
            mat_ember_core=mat_ember_orange,
        ))

    # --------------------------------------------------------------------------
    # 6. DARK SLATE-CHARCOAL `흑기와` (`#242A32` – `#3D4652`) SHARD CLUSTERS
    #    (Crisp dark value separation against the pale granite `기단` inside & outside!)
    # --------------------------------------------------------------------------
    parts.append(_add_dark_ash_mound(
        "courtyard_heukgiwa_bed_ne",
        center=(+0.12, +0.68, plinth_h + 0.006),
        rx=0.52,
        ry=0.34,
        height=0.068,
        seed=302,
        mat_primary=mat_heukgiwa_bed,
        mat_secondary=mat_heukgiwa_dark,
    ))
    parts.append(_add_dark_ash_mound(
        "courtyard_heukgiwa_bed_sw",
        center=(+0.34, -0.64, plinth_h + 0.006),
        rx=0.46,
        ry=0.32,
        height=0.065,
        seed=303,
        mat_primary=mat_heukgiwa_bed,
        mat_secondary=mat_heukgiwa_dark,
    ))
    parts.append(_add_dark_ash_mound(
        "ext_heukgiwa_bed_ny",
        center=(-0.22, -1.30, 0.004),
        rx=0.52,
        ry=0.15,
        height=0.050,
        seed=501,
        mat_primary=mat_heukgiwa_bed,
        mat_secondary=mat_heukgiwa_dark,
    ))
    parts.append(_add_dark_ash_mound(
        "ext_heukgiwa_bed_py",
        center=(+0.14, +1.30, 0.004),
        rx=0.46,
        ry=0.15,
        height=0.048,
        seed=502,
        mat_primary=mat_heukgiwa_bed,
        mat_secondary=mat_heukgiwa_dark,
    ))
    parts.append(_add_dark_ash_mound(
        "ext_heukgiwa_bed_nx",
        center=(-1.31, +0.08, 0.004),
        rx=0.14,
        ry=0.48,
        height=0.046,
        seed=503,
        mat_primary=mat_heukgiwa_bed,
        mat_secondary=mat_heukgiwa_dark,
    ))

    rng_tiles = random.Random(1592)
    heukgiwa_mats = (mat_heukgiwa_dark, mat_heukgiwa_mid, mat_heukgiwa_rim)

    # 22 Courtyard dark slate-charcoal `흑기와` shards framing the ember bed
    courtyard_slabs = [
        (-0.56, +0.34, True), (-0.72, +0.52, False), (-0.80, +0.76, True), (-0.54, +0.84, False),
        (-0.24, +0.82, True), (+0.04, +0.84, False), (+0.34, +0.80, True), (+0.64, +0.72, False),
        (+0.72, +0.46, True), (+0.74, +0.18, False), (+0.72, -0.14, True), (+0.68, -0.44, False),
        (+0.66, -0.72, True), (+0.40, -0.80, False), (+0.12, -0.78, True), (-0.16, -0.72, False),
        (-0.74, +0.20, False), (-0.36, +0.62, False), (+0.48, +0.54, False), (+0.54, -0.58, False),
        (-0.04, -0.56, False), (-0.62, +0.68, False),
    ]
    for idx, (tx, ty, curved) in enumerate(courtyard_slabs):
        dist_fire = math.hypot(tx - fire_cx, ty - fire_cy)
        tz = plinth_h + (0.048 if dist_fire < 0.62 else 0.036) + 0.024 * rng_tiles.random()
        parts.append(_add_dark_giwa_shard(
            f"heukgiwa_in_{idx}",
            center=(tx, ty, tz),
            rot_deg=(
                -14.0 + 28.0 * rng_tiles.random(),
                -13.0 + 26.0 * rng_tiles.random(),
                360.0 * rng_tiles.random(),
            ),
            length=0.21 + 0.04 * rng_tiles.random(),
            width=0.15 + 0.02 * rng_tiles.random(),
            thickness=0.015,
            is_curved=curved,
            material=heukgiwa_mats[idx % 3],
        ))

    # 20 Exterior spilled dark slate-charcoal `흑기와` shards contrasting against pale granite `기단`
    ext_slabs = [
        (-0.56, -1.30, 0.024, True), (-0.38, -1.34, 0.038, False), (-0.22, -1.33, 0.048, True),
        (-0.06, -1.34, 0.038, False), (+0.12, -1.30, 0.026, True), (-0.28, -1.26, 0.054, False),
        (+0.44, -1.29, 0.022, False),
        (-0.52, +1.29, 0.022, False), (-0.10, +1.33, 0.036, True), (+0.08, +1.35, 0.046, False),
        (+0.24, +1.34, 0.042, True), (+0.42, +1.31, 0.030, False), (+0.16, +1.27, 0.054, False),
        (-1.31, -0.22, 0.026, False), (-1.34, -0.02, 0.042, True), (-1.33, +0.16, 0.046, False),
        (-1.31, +0.34, 0.032, True), (-1.30, +0.66, 0.024, False),
        (+1.15, -0.72, 0.022, True), (+1.16, +0.70, 0.022, False),
    ]
    for idx, (ex, ey, ez, curved) in enumerate(ext_slabs):
        parts.append(_add_dark_giwa_shard(
            f"heukgiwa_ext_{idx}",
            center=(ex, ey, ez),
            rot_deg=(
                -13.0 + 26.0 * rng_tiles.random(),
                -12.0 + 24.0 * rng_tiles.random(),
                360.0 * rng_tiles.random(),
            ),
            length=0.20 + 0.04 * rng_tiles.random(),
            width=0.145,
            thickness=0.015,
            is_curved=curved,
            material=heukgiwa_mats[(idx + 1) % 3],
        ))

    # --------------------------------------------------------------------------
    # 7. MERGE, VALIDATE, GROUND Z=0.000, RENDER WITH WARM HEARTH & RAFTER BOUNCE LIGHTS, & EXPORT GLB
    # --------------------------------------------------------------------------
    ruin_mesh = C.join_and_ground_meshes(
        parts,
        name=f"{ASSET_ID}_mesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    if ruin_mesh.data.validate(verbose=False):
        ruin_mesh.data.update()
        C.bake_material_and_ao_vertex_colors(ruin_mesh)

    if out_sheet_path:
        # Two unshadowed warm orange point lights during Studio Eevee render:
        #   1) Hearth core light bathing the crossed `마룻대` beams & surrounding coals
        #   2) Upper hearth bounce light bathing the open overhanging charred `서까래` rafters!
        # (Strictly deleted in `finally` before GLB export!)
        temp_fire_objs = []
        temp_fire_lights = []
        for lname, lhex, lenergy, lpos in (
            ("_hearth_core_point", "#FF5E10", 24.0, (fire_cx - 0.02, fire_cy - 0.02, plinth_h + 0.13)),
            ("_hearth_rafter_bounce", "#FF480C", 16.0, (fire_cx - 0.28, fire_cy - 0.06, plinth_h + 0.42)),
        ):
            ld = bpy.data.lights.new(lname, type="POINT")
            ld.color = C.hex_to_linear_rgb(lhex)
            ld.energy = lenergy
            if hasattr(ld, "shadow_soft_size"):
                ld.shadow_soft_size = 0.20
            if hasattr(ld, "use_shadow"):
                ld.use_shadow = False
            lo = bpy.data.objects.new(lname, ld)
            bpy.context.scene.collection.objects.link(lo)
            lo.location = lpos
            temp_fire_objs.append(lo)
            temp_fire_lights.append(ld)
        try:
            C.render_contact_sheet(
                out_png_path=out_sheet_path,
                target_objs=[ruin_mesh],
                title="WAR-BURNED JOSEON GIWA HALL RUIN (3X3M)",
                subtitle="IMJIN WAR 1592 | 4-VIEW ISOMETRIC TURNTABLE",
                mode="static_ortho",
                arm_obj=None,
                max_tris_badge=max_tris,
            )
        finally:
            for lo in temp_fire_objs:
                if lo.name in bpy.data.objects:
                    bpy.data.objects.remove(lo, do_unlink=True)
            for ld in temp_fire_lights:
                if ld.name in bpy.data.lights:
                    bpy.data.lights.remove(ld)

    audit = C.export_and_verify_glb(
        export_objs=[ruin_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description=f"Build Joseon 1592 asset {ASSET_ID}")
    parser.add_argument("--out-glb", required=True, help="Output .glb path")
    parser.add_argument("--out-sheet", default="", help="Optional output contact sheet .png path")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_ruin_3x3(
        out_glb_path=args.out_glb,
        out_sheet_path=args.out_sheet if args.out_sheet else None,
    )
