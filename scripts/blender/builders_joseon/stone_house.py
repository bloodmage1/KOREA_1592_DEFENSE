#!/usr/bin/env python3
"""
1592 Joseon Dynasty Tier-3 Noble Giwa Hanok (`stone_house`) Procedural Builder — Round 2.

Historical Concept:
  3단계 한옥 기와집 / 양반가 (2x2m footprint, <= 2500 triangles, 100% zero decimation):
  - 장대석 화강암 기단 (Dressed granite foundation terrace with grounded contact reveal)
  - 사고석 화방벽·백회벽과 적송 기둥 (3-course staggered multi-tone granite masonry over
    recessed dark mortar grooves, bright white lime plaster upper walls, red-pine pillars)
  - ㄱ자 대칭 회첨골 팔작 흑기와 지붕 (Clean 45° L-mitered intersecting Paljak black Giwa
    roofs with upward-curved 버선코 corner hip ridges terminating cleanly at eave tips,
    dense continuous ridge-to-eave dark-charcoal 수키와 tile ribs, and bright white 백회
    합각벽 gable triangles framed by dark red-pine 박공 bargeboards & struts)
  - 대청마루·사랑채 누마루 계자난간·한지 창호 (Elevated wooden veranda, compact 섬돌 stone
    steps, balustrade railings, warm Hanji lattice sliding doors)
  - 기와 돌담과 두석 장식 솟을대문, 마당 장독대·원형 돌우물 (Multi-tone stone courtyard walls
    with overhanging dark Giwa tile coping, recessed oiled-pine Sosul-daemun doors with
    dark wrought-iron Duseok hinges/studs, Onggi jars, and centered circular stone well)
"""

from __future__ import annotations

import argparse
import math
import os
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


ASSET_ID = "stone_house"


# ==============================================================================
# ZERO-DECIMATION ARCHITECTURAL BMESH PRIMITIVES
# ==============================================================================

def add_box(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_z: float = 0.0,
    material: Optional[bpy.types.Material] = None,
    cull_bottom: bool = False,
    cull_top: bool = False,
    cull_sides: Sequence[str] = (),
) -> bpy.types.Object:
    """Crisp architectural box with selective face culling for buried interior faces."""
    bm = bmesh.new()
    sx, sy, sz = float(size[0]) * 0.5, float(size[1]) * 0.5, float(size[2]) * 0.5
    v0 = bm.verts.new((-sx, -sy, -sz))
    v1 = bm.verts.new((+sx, -sy, -sz))
    v2 = bm.verts.new((+sx, +sy, -sz))
    v3 = bm.verts.new((-sx, +sy, -sz))
    v4 = bm.verts.new((-sx, -sy, +sz))
    v5 = bm.verts.new((+sx, -sy, +sz))
    v6 = bm.verts.new((+sx, +sy, +sz))
    v7 = bm.verts.new((-sx, +sy, +sz))

    cset = set(cull_sides)
    if "-y" not in cset:
        bm.faces.new((v0, v1, v5, v4))
    if "+x" not in cset:
        bm.faces.new((v1, v2, v6, v5))
    if "+y" not in cset:
        bm.faces.new((v2, v3, v7, v6))
    if "-x" not in cset:
        bm.faces.new((v3, v0, v4, v7))
    if not cull_top and "+z" not in cset:
        bm.faces.new((v4, v5, v6, v7))
    if not cull_bottom and "-z" not in cset:
        bm.faces.new((v3, v2, v1, v0))

    rot_m = Euler((0.0, 0.0, math.radians(float(rot_z))), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def append_oriented_quad(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    width: float,
    height: float,
    axis: str,
    normal_sign: float,
    mat_idx: int,
) -> None:
    """Append a verified outward-normal quad on plane perpendicular to `axis` ('X' or 'Y')."""
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    hw, hh = 0.5 * float(width), 0.5 * float(height)
    if axis == "Y":
        if normal_sign > 0:
            verts = (
                bm.verts.new((cx + hw, cy, cz - hh)),
                bm.verts.new((cx - hw, cy, cz - hh)),
                bm.verts.new((cx - hw, cy, cz + hh)),
                bm.verts.new((cx + hw, cy, cz + hh)),
            )
        else:
            verts = (
                bm.verts.new((cx - hw, cy, cz - hh)),
                bm.verts.new((cx + hw, cy, cz - hh)),
                bm.verts.new((cx + hw, cy, cz + hh)),
                bm.verts.new((cx - hw, cy, cz + hh)),
            )
    else:
        if normal_sign > 0:
            verts = (
                bm.verts.new((cx, cy - hw, cz - hh)),
                bm.verts.new((cx, cy + hw, cz - hh)),
                bm.verts.new((cx, cy + hw, cz + hh)),
                bm.verts.new((cx, cy - hw, cz + hh)),
            )
        else:
            verts = (
                bm.verts.new((cx, cy + hw, cz - hh)),
                bm.verts.new((cx, cy - hw, cz - hh)),
                bm.verts.new((cx, cy - hw, cz + hh)),
                bm.verts.new((cx, cy + hw, cz + hh)),
            )
    bm.faces.new(verts).material_index = mat_idx


def append_v_mullion(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    length: float,
    half_thick: float,
    proud: float,
    axis: str,
    normal_sign: float,
    vertical: bool,
    mat_idx: int,
) -> None:
    """Append a crisp 2-quad (4-tri) beveled V-profile timber mullion / strut."""
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    hl = 0.5 * float(length)
    ht = float(half_thick)
    pr = float(proud) * float(normal_sign)

    if axis == "Y":
        if vertical:
            v_l0 = bm.verts.new((cx - ht, cy, cz - hl))
            v_l1 = bm.verts.new((cx - ht, cy, cz + hl))
            v_c0 = bm.verts.new((cx, cy + pr, cz - hl))
            v_c1 = bm.verts.new((cx, cy + pr, cz + hl))
            v_r0 = bm.verts.new((cx + ht, cy, cz - hl))
            v_r1 = bm.verts.new((cx + ht, cy, cz + hl))
            if normal_sign > 0:
                bm.faces.new((v_r0, v_c0, v_c1, v_r1)).material_index = mat_idx
                bm.faces.new((v_c0, v_l0, v_l1, v_c1)).material_index = mat_idx
            else:
                bm.faces.new((v_l0, v_c0, v_c1, v_l1)).material_index = mat_idx
                bm.faces.new((v_c0, v_r0, v_r1, v_c1)).material_index = mat_idx
        else:
            v_b0 = bm.verts.new((cx - hl, cy, cz - ht))
            v_b1 = bm.verts.new((cx + hl, cy, cz - ht))
            v_c0 = bm.verts.new((cx - hl, cy + pr, cz))
            v_c1 = bm.verts.new((cx + hl, cy + pr, cz))
            v_t0 = bm.verts.new((cx - hl, cy, cz + ht))
            v_t1 = bm.verts.new((cx + hl, cy, cz + ht))
            if normal_sign > 0:
                bm.faces.new((v_b1, v_b0, v_c0, v_c1)).material_index = mat_idx
                bm.faces.new((v_c1, v_c0, v_t0, v_t1)).material_index = mat_idx
            else:
                bm.faces.new((v_b0, v_b1, v_c1, v_c0)).material_index = mat_idx
                bm.faces.new((v_c0, v_c1, v_t1, v_t0)).material_index = mat_idx
    else:
        if vertical:
            v_l0 = bm.verts.new((cx, cy - ht, cz - hl))
            v_l1 = bm.verts.new((cx, cy - ht, cz + hl))
            v_c0 = bm.verts.new((cx + pr, cy, cz - hl))
            v_c1 = bm.verts.new((cx + pr, cy, cz + hl))
            v_r0 = bm.verts.new((cx, cy + ht, cz - hl))
            v_r1 = bm.verts.new((cx, cy + ht, cz + hl))
            if normal_sign > 0:
                bm.faces.new((v_l0, v_c0, v_c1, v_l1)).material_index = mat_idx
                bm.faces.new((v_c0, v_r0, v_r1, v_c1)).material_index = mat_idx
            else:
                bm.faces.new((v_r0, v_c0, v_c1, v_r1)).material_index = mat_idx
                bm.faces.new((v_c0, v_l0, v_l1, v_c1)).material_index = mat_idx
        else:
            v_b0 = bm.verts.new((cx, cy - hl, cz - ht))
            v_b1 = bm.verts.new((cx, cy + hl, cz - ht))
            v_c0 = bm.verts.new((cx + pr, cy - hl, cz))
            v_c1 = bm.verts.new((cx + pr, cy + hl, cz))
            v_t0 = bm.verts.new((cx, cy - hl, cz + ht))
            v_t1 = bm.verts.new((cx, cy + hl, cz + ht))
            if normal_sign > 0:
                bm.faces.new((v_b0, v_b1, v_c1, v_c0)).material_index = mat_idx
                bm.faces.new((v_c0, v_c1, v_t1, v_t0)).material_index = mat_idx
            else:
                bm.faces.new((v_b1, v_b0, v_c0, v_c1)).material_index = mat_idx
                bm.faces.new((v_c1, v_c0, v_t0, v_t1)).material_index = mat_idx


def add_pine_pillar(
    name: str,
    x: float,
    y: float,
    z0: float,
    z1: float,
    radius: float,
    mat_wood: bpy.types.Material,
    mat_base: Optional[bpy.types.Material] = None,
    base_h: float = 0.026,
    cull_sides: Sequence[str] = (),
) -> List[bpy.types.Object]:
    """Joseon `방주` red-pine structural timber column on optional dark granite `주춧돌`."""
    objs: List[bpy.types.Object] = []
    z_col0 = z0
    if mat_base is not None and base_h > 0.005:
        objs.append(add_box(
            f"{name}_base",
            size=(radius * 2.35, radius * 2.35, base_h),
            center=(x, y, z0 + 0.5 * base_h),
            material=mat_base,
            cull_bottom=True,
            cull_sides=cull_sides,
        ))
        z_col0 = z0 + base_h * 0.95

    objs.append(add_box(
        name,
        size=(radius * 1.80, radius * 1.80, z1 - z_col0),
        center=(x, y, 0.5 * (z_col0 + z1)),
        material=mat_wood,
        cull_bottom=True,
        cull_top=True,
        cull_sides=cull_sides,
    ))
    return objs


def add_coursed_wall_masonry(
    name: str,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    z0: float,
    z1: float,
    depth: float,
    n_courses: int,
    n_stones_per_course: int,
    stone_mats: Sequence[bpy.types.Material],
    through_wall: bool = False,
    normal_sign: float = 1.0,
    seed_offset: int = 0,
) -> bpy.types.Object:
    """
    Staggered running-bond multi-tone Joseon granite masonry (`사고석 화방벽 / 돌담`)
    with deep dark recessed mortar grooves.
    """
    bm = bmesh.new()
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    seg_len = math.hypot(dx, dy)
    if seg_len < 1e-4:
        return C.create_mesh_obj(name, bm, material=list(stone_mats))

    ux, uy = dx / seg_len, dy / seg_len
    nx, ny = uy * normal_sign, -ux * normal_sign

    mortar_gap = 0.018
    total_h = float(z1 - z0)
    course_pitch = total_h / float(n_courses)
    stone_h = max(0.030, course_pitch - mortar_gap)
    n_mats = len(stone_mats)
    n_st = max(2, int(n_stones_per_course))

    for ci in range(n_courses):
        cz0 = z0 + ci * course_pitch + 0.45 * mortar_gap
        cz1 = cz0 + stone_h

        cuts = [0.0]
        for k in range(1, n_st):
            base_t = k / float(n_st)
            shift = (0.34 / float(n_st)) * (1.0 if (ci % 2 == 1) else (-0.18 if ci == 2 else 0.0))
            cuts.append(max(0.08, min(0.92, base_t + shift)))
        cuts.append(1.0)

        for si in range(len(cuts) - 1):
            sa = cuts[si] * seg_len + 0.5 * mortar_gap
            sb = cuts[si + 1] * seg_len - 0.5 * mortar_gap
            if sb - sa < 0.030:
                continue

            midx = (ci * 3 + si * 5 + seed_offset) % n_mats
            proud = float(depth) + 0.003 * (((ci + si + seed_offset) % 3) - 1)

            if through_wall:
                hd = 0.5 * proud
                b_in_a = bm.verts.new((x0 + ux * sa - nx * hd, y0 + uy * sa - ny * hd, cz0))
                b_in_b = bm.verts.new((x0 + ux * sb - nx * hd, y0 + uy * sb - ny * hd, cz0))
                b_out_b = bm.verts.new((x0 + ux * sb + nx * hd, y0 + uy * sb + ny * hd, cz0))
                b_out_a = bm.verts.new((x0 + ux * sa + nx * hd, y0 + uy * sa + ny * hd, cz0))

                t_in_a = bm.verts.new((x0 + ux * sa - nx * hd, y0 + uy * sa - ny * hd, cz1))
                t_in_b = bm.verts.new((x0 + ux * sb - nx * hd, y0 + uy * sb - ny * hd, cz1))
                t_out_b = bm.verts.new((x0 + ux * sb + nx * hd, y0 + uy * sb + ny * hd, cz1))
                t_out_a = bm.verts.new((x0 + ux * sa + nx * hd, y0 + uy * sa + ny * hd, cz1))

                for q in (
                    (b_out_a, b_out_b, t_out_b, t_out_a),
                    (b_in_b, b_in_a, t_in_a, t_in_b),
                    (b_in_a, b_out_a, t_out_a, t_in_a),
                    (b_out_b, b_in_b, t_in_b, t_out_b),
                    (t_out_a, t_out_b, t_in_b, t_in_a),
                ):
                    bm.faces.new(q).material_index = midx
            else:
                b_back_a = bm.verts.new((x0 + ux * sa, y0 + uy * sa, cz0))
                b_back_b = bm.verts.new((x0 + ux * sb, y0 + uy * sb, cz0))
                b_fr_b = bm.verts.new((x0 + ux * sb + nx * proud, y0 + uy * sb + ny * proud, cz0 + 0.002))
                b_fr_a = bm.verts.new((x0 + ux * sa + nx * proud, y0 + uy * sa + ny * proud, cz0 + 0.002))

                t_back_a = bm.verts.new((x0 + ux * sa, y0 + uy * sa, cz1))
                t_back_b = bm.verts.new((x0 + ux * sb, y0 + uy * sb, cz1))
                t_fr_b = bm.verts.new((x0 + ux * sb + nx * proud, y0 + uy * sb + ny * proud, cz1 - 0.002))
                t_fr_a = bm.verts.new((x0 + ux * sa + nx * proud, y0 + uy * sa + ny * proud, cz1 - 0.002))

                for q in (
                    (b_fr_a, b_fr_b, t_fr_b, t_fr_a),
                    (b_back_a, b_fr_a, t_fr_a, t_back_a),
                    (b_fr_b, b_back_b, t_back_b, t_fr_b),
                    (t_fr_a, t_fr_b, t_back_b, t_back_a),
                ):
                    bm.faces.new(q).material_index = midx

    return C.create_mesh_obj(name, bm, material=list(stone_mats))


def add_onggi_jar(
    name: str,
    cx: float,
    cy: float,
    base_z: float,
    radius: float,
    height: float,
    mat_jar: bpy.types.Material,
) -> bpy.types.Object:
    """Plump lathe-turned Joseon `옹기` glazed earthenware jar (25 tris)."""
    bm = bmesh.new()
    segs = 5
    prof = [
        (radius * 0.62, 0.00),
        (radius * 1.02, height * 0.46),
        (radius * 0.76, height * 0.86),
    ]
    rings = []
    for rr, zz in prof:
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            row.append(bm.verts.new((cx + rr * math.cos(ang), cy + rr * math.sin(ang), base_z + zz)))
        rings.append(row)

    apex = bm.verts.new((cx, cy, base_z + height * 1.04))
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], apex))

    obj = C.create_mesh_obj(name, bm, material=[mat_jar])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def add_curved_giwa_ridge(
    name: str,
    pts_3d: Sequence[Tuple[float, float, float]],
    half_w: float,
    height: float,
    mat_ridge: bpy.types.Material,
    taper_end: float = 1.0,
    cap_start: bool = False,
) -> bpy.types.Object:
    """
    Lean, dark-charcoal Korean Giwa ridge (`용마루 / 추녀마루 / 내림마루`) with pitched crest
    and tip taper so corner hip ridges terminate cleanly AT the eave tip.
    """
    bm = bmesh.new()
    pts = [Vector(p) for p in pts_3d]
    loops = []
    n_pts = len(pts)
    for idx, pt in enumerate(pts):
        if idx == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif idx == n_pts - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[idx + 1] - pts[idx - 1]).normalized()
        side = Vector((-tang.y, tang.x, 0.0))
        if side.length < 1e-4:
            side = Vector((0.0, 1.0, 0.0))
        else:
            side.normalize()

        t_frac = idx / float(max(1, n_pts - 1))
        sc = 1.0 + (float(taper_end) - 1.0) * (t_frac ** 1.4)
        hw = half_w * sc
        hh = height * sc

        vr = bm.verts.new(pt - side * hw + Vector((0.0, 0.0, -0.008)))
        vl = bm.verts.new(pt + side * hw + Vector((0.0, 0.0, -0.008)))
        vt = bm.verts.new(pt + Vector((0.0, 0.0, hh)))
        loops.append((vr, vl, vt))

    for i in range(n_pts - 1):
        a, b = loops[i], loops[i + 1]
        bm.faces.new((a[1], a[2], b[2], b[1]))
        bm.faces.new((a[2], a[0], b[0], b[2]))

    if cap_start:
        a0 = loops[0]
        bm.faces.new((a0[0], a0[2], a0[1]))
    a1 = loops[-1]
    bm.faces.new((a1[0], a1[1], a1[2]))

    return C.create_mesh_obj(name, bm, material=[mat_ridge])


def append_giwa_rib_to_bm(
    bm: bmesh.types.BMesh,
    p_start: Tuple[float, float, float],
    p_end: Tuple[float, float, float],
    half_w: float = 0.017,
    rib_h: float = 0.024,
    mat_idx: int = 0,
    cap_end: bool = True,
) -> None:
    """
    Append a continuous full-length ridge-to-eave dark-charcoal `수키와` tile roll rib (4-5 tris!).
    Because the underlying Korean roof deck is concave (`exponent 1.24`), this straight-crested
    rib rises proudly above the concave pan across 100% of the slope from ridge to eave drip!
    """
    p0 = Vector(p_start)
    p1 = Vector(p_end)
    tang = (p1 - p0).normalized()
    side = Vector((-tang.y, tang.x, 0.0))
    if side.length < 1e-4:
        side = Vector((0.0, 1.0, 0.0))
    else:
        side.normalize()

    vr0 = bm.verts.new(p0 - side * (half_w * 0.85) + Vector((0.0, 0.0, -0.012)))
    vl0 = bm.verts.new(p0 + side * (half_w * 0.85) + Vector((0.0, 0.0, -0.012)))
    vt0 = bm.verts.new(p0 + Vector((0.0, 0.0, rib_h * 0.92)))

    vr1 = bm.verts.new(p1 - side * half_w + Vector((0.0, 0.0, -0.010)))
    vl1 = bm.verts.new(p1 + side * half_w + Vector((0.0, 0.0, -0.010)))
    vt1 = bm.verts.new(p1 + Vector((0.0, 0.0, rib_h)))

    bm.faces.new((vl0, vt0, vt1, vl1)).material_index = mat_idx
    bm.faces.new((vt0, vr0, vr1, vt1)).material_index = mat_idx
    if cap_end:
        bm.faces.new((vr1, vl1, vt1)).material_index = mat_idx


# ==============================================================================
# SYMMETRIC 45° L-MITERED JOSEON PALJAK GIWA ROOF (`버선코` + FULL-LENGTH `수키와`)
# ==============================================================================

def _paljak_curve_z(s_norm: float, hh: float) -> float:
    sc = max(0.0, min(1.0, float(s_norm)))
    return float(hh) * ((1.0 - sc) ** 1.24)


def _beoseonko_lift(u_along: float, s_across: float, max_lift: float = 0.066) -> float:
    uc = max(0.0, (float(u_along) - 0.52) / 0.48)
    sc = max(0.0, min(1.0, float(s_across)))
    return float(max_lift) * (uc ** 1.85) * (sc ** 1.65)


def build_symmetric_l_paljak_roof(
    mat_pan: bpy.types.Material,
    mat_rib: bpy.types.Material,
    mat_ridge: bpy.types.Material,
    mat_plaster: bpy.types.Material,
    mat_pine: bpy.types.Material,
    mat_soffit: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Watertight symmetric 45° L-mitered (`x = y`) Korean `팔작 흑기와 지붕`
    preserved at 100% geometric fidelity with ZERO decimation!
    """
    objs: List[bpy.types.Object] = []

    c_piv = -0.56
    end_pos = +0.80
    hd = 0.40
    base_z = 0.855
    hh = 0.288
    s_mid = 0.46
    s_up = 0.49
    th = 0.038
    max_lift = 0.066

    hip_in = (1.0 - s_mid) * hd     # 0.216
    col_end = end_pos - hip_in      # +0.584
    up_end = col_end + 0.038        # +0.622

    def _wing_point(wing: str, u_coord: float, s_signed: float) -> Tuple[float, float, float]:
        asv = abs(s_signed)
        u_end_norm = max(0.0, min(1.0, (u_coord - c_piv) / (end_pos - c_piv)))
        u_rear_norm = max(0.0, min(1.0, (-0.56 - u_coord) / hd)) if s_signed < 0 else 0.0
        z_lift = _beoseonko_lift(u_end_norm, asv, max_lift) + (0.044 * (u_rear_norm ** 1.7) * (asv ** 1.5))

        uc_flare = max(0.0, (u_end_norm - 0.58) / 0.42) ** 2.0
        flare_lat = 1.0 + 0.038 * uc_flare * (asv ** 1.6)
        u_flared = u_coord + (0.015 * uc_flare * (asv ** 1.6) if u_coord > col_end else 0.0)

        lat = c_piv + s_signed * hd * flare_lat
        zz = base_z + _paljak_curve_z(asv, hh) + z_lift + th
        if wing == "A":
            return (u_flared, lat, zz)
        return (lat, u_flared, zz)

    # 1. Clean smooth catenary roof shells (Wing A & Wing B)
    for wing in ("A", "B"):
        bm_low = bmesh.new()
        n_side = 3
        n_hip = 3
        stations: List[Tuple[float, float, float, float]] = []

        u_mit_rear_out = c_piv - hd
        u_mit_rear_in = c_piv - s_mid * hd
        u_mit_front_out = c_piv + hd
        u_mit_front_in = c_piv + s_mid * hd

        for i in range(n_side):
            t = i / float(n_side)
            stations.append((
                u_mit_rear_out + t * (end_pos - u_mit_rear_out), -1.0,
                u_mit_rear_in + t * (col_end - u_mit_rear_in), -s_mid,
            ))
        for i in range(n_hip):
            t = i / float(n_hip)
            stations.append((
                end_pos, -1.0 + 2.0 * t,
                col_end, -s_mid + 2.0 * s_mid * t,
            ))
        for i in range(n_side + 1):
            t = i / float(n_side)
            stations.append((
                end_pos - t * (end_pos - u_mit_front_out), +1.0,
                col_end - t * (col_end - u_mit_front_in), +s_mid,
            ))

        r_fracs = [0.0, 0.50, 1.0]
        top_rings: List[List[bmesh.types.BMVert]] = [[] for _ in r_fracs]
        bot_eave: List[bmesh.types.BMVert] = []
        bot_in: List[bmesh.types.BMVert] = []

        for uo, so, ui, si in stations:
            for rf_i, rf in enumerate(r_fracs):
                uu = uo + (ui - uo) * rf
                ss = so + (si - so) * rf
                px, py, pz = _wing_point(wing, uu, ss)
                top_rings[rf_i].append(bm_low.verts.new((px, py, pz)))
                if rf_i == 0:
                    bot_eave.append(bm_low.verts.new((px, py, pz - th)))
                elif rf_i == len(r_fracs) - 1:
                    bot_in.append(bm_low.verts.new((px, py, pz - th - 0.006)))

        flip_w = (wing == "B")
        for k in range(len(stations) - 1):
            nk = k + 1
            for rf_i in range(len(r_fracs) - 1):
                q = (top_rings[rf_i][k], top_rings[rf_i][nk], top_rings[rf_i + 1][nk], top_rings[rf_i + 1][k])
                bm_low.faces.new(tuple(reversed(q)) if flip_w else q).material_index = 0
            qf = (bot_eave[k], bot_eave[nk], top_rings[0][nk], top_rings[0][k])
            bm_low.faces.new(tuple(reversed(qf)) if flip_w else qf).material_index = 0
            qs = (bot_eave[nk], bot_eave[k], bot_in[k], bot_in[nk])
            bm_low.faces.new(tuple(reversed(qs)) if flip_w else qs).material_index = 1

        objs.append(C.create_mesh_obj(f"roof_{wing}_lower", bm_low, material=[mat_pan, mat_soffit]))

        bm_up = bmesh.new()
        n_u_up = 3
        s_grid = [-s_up, -0.24, 0.0, +0.24, +s_up]
        grid_up: List[List[bmesh.types.BMVert]] = []
        for iu in range(n_u_up + 1):
            tu = iu / float(n_u_up)
            g_lift = 0.018 * (tu ** 3.0)
            row = []
            for sv in s_grid:
                u_mit_sv = c_piv + sv * hd
                uu = u_mit_sv + tu * (up_end - u_mit_sv)
                px, py, pz = _wing_point(wing, uu, sv)
                row.append(bm_up.verts.new((px, py, pz + g_lift)))
            grid_up.append(row)

        for iu in range(n_u_up):
            for iv in range(len(s_grid) - 1):
                q = (grid_up[iu][iv], grid_up[iu][iv + 1], grid_up[iu + 1][iv + 1], grid_up[iu + 1][iv])
                bm_up.faces.new(q if not flip_w else tuple(reversed(q))).material_index = 0

        objs.append(C.create_mesh_obj(f"roof_{wing}_upper", bm_up, material=[mat_pan]))

    # Dense continuous ridge-to-eave dark-charcoal `수키와` ribs (`rib_pitch = 0.106m`, 100% intact!)
    bm_ribs = bmesh.new()
    rib_pitch = 0.106

    for wing in ("A", "B"):
        # Outer rear slope (s < 0)
        cur_u = c_piv - hd + 0.11
        while cur_u <= end_pos - 0.075:
            if cur_u < c_piv:
                s0 = (c_piv - cur_u) / hd + 0.012
            elif cur_u <= col_end + 0.01:
                s0 = 0.010
            else:
                s0 = s_mid + (1.0 - s_mid) * ((cur_u - col_end) / (end_pos - col_end)) + 0.012

            if s0 < 0.86:
                p0 = _wing_point(wing, cur_u, -s0)
                p1 = _wing_point(wing, cur_u, -1.008)
                append_giwa_rib_to_bm(bm_ribs, p0, p1, half_w=0.018, rib_h=0.024, mat_idx=0, cap_end=False)
            cur_u += rib_pitch

        # Courtyard inner slope (s > 0)
        cur_u = c_piv + 0.095
        while cur_u <= end_pos - 0.075:
            s_val_lim = (cur_u - c_piv) / hd
            if s_val_lim > 0.18:
                if cur_u <= col_end + 0.01:
                    s0 = 0.010
                else:
                    s0 = s_mid + (1.0 - s_mid) * ((cur_u - col_end) / (end_pos - col_end)) + 0.012
                s1 = min(1.008, s_val_lim - 0.012)
                if s1 > s0 + 0.12:
                    p0 = _wing_point(wing, cur_u, +s0)
                    p1 = _wing_point(wing, cur_u, +s1)
                    append_giwa_rib_to_bm(bm_ribs, p0, p1, half_w=0.018, rib_h=0.024, mat_idx=0, cap_end=False)
            cur_u += rib_pitch

        # Paljak hip end face (3 continuous ribs)
        for sf in (-0.48, 0.0, +0.48):
            p0 = _wing_point(wing, col_end + 0.005, sf * s_mid)
            p1 = _wing_point(wing, end_pos + 0.006, sf * 0.88)
            append_giwa_rib_to_bm(bm_ribs, p0, p1, half_w=0.017, rib_h=0.022, mat_idx=0, cap_end=False)

    objs.append(C.create_mesh_obj("roof_sutgiwa_ribs", bm_ribs, material=[mat_rib]))

    # 3. Crisp bright white `백회 합각벽` triangles framed by dark red-pine `박공` & struts
    z_hap_bot = base_z + _paljak_curve_z(s_mid, hh) + th * 0.75
    z_hap_top = base_z + hh + th + 0.010
    hap_hw = s_mid * hd * 0.98

    def _add_bright_hapgak(pname: str, wing: str):
        bm_h = bmesh.new()
        u_fr = col_end + 0.016
        u_bk = col_end - 0.012
        if wing == "A":
            vf_l = bm_h.verts.new((u_fr, c_piv - hap_hw, z_hap_bot))
            vf_r = bm_h.verts.new((u_fr, c_piv + hap_hw, z_hap_bot))
            vf_t = bm_h.verts.new((u_fr, c_piv, z_hap_top))
            vb_l = bm_h.verts.new((u_bk, c_piv - hap_hw, z_hap_bot))
            vb_r = bm_h.verts.new((u_bk, c_piv + hap_hw, z_hap_bot))
            vb_t = bm_h.verts.new((u_bk, c_piv, z_hap_top))
        else:
            vf_l = bm_h.verts.new((c_piv + hap_hw, u_fr, z_hap_bot))
            vf_r = bm_h.verts.new((c_piv - hap_hw, u_fr, z_hap_bot))
            vf_t = bm_h.verts.new((c_piv, u_fr, z_hap_top))
            vb_l = bm_h.verts.new((c_piv + hap_hw, u_bk, z_hap_bot))
            vb_r = bm_h.verts.new((c_piv - hap_hw, u_bk, z_hap_bot))
            vb_t = bm_h.verts.new((c_piv, u_bk, z_hap_top))

        bm_h.faces.new((vf_l, vf_r, vf_t)).material_index = 0
        bm_h.faces.new((vb_r, vb_t, vf_t, vf_r)).material_index = 0
        bm_h.faces.new((vb_t, vb_l, vf_l, vf_t)).material_index = 0

        axis_h = "X" if wing == "A" else "Y"
        cx_s = u_fr if wing == "A" else c_piv
        cy_s = c_piv if wing == "A" else u_fr
        append_v_mullion(bm_h, (cx_s, cy_s, z_hap_bot + 0.008), 2.0 * hap_hw, 0.010, 0.012, axis_h, +1.0, vertical=False, mat_idx=1)
        for frac in (-0.44, 0.0, +0.44):
            bh = (z_hap_top - z_hap_bot) * (1.0 - abs(frac) * 0.92)
            px_s = u_fr if wing == "A" else (c_piv + frac * hap_hw)
            py_s = (c_piv + frac * hap_hw) if wing == "A" else u_fr
            append_v_mullion(bm_h, (px_s, py_s, z_hap_bot + 0.5 * bh), bh, 0.010, 0.012, axis_h, +1.0, vertical=True, mat_idx=1)

        objs.append(C.create_mesh_obj(pname, bm_h, material=[mat_plaster, mat_pine]))

        for s_sign in (-1.0, +1.0):
            p_apex = _wing_point(wing, up_end - 0.005, 0.0)
            p_eave = _wing_point(wing, up_end - 0.005, s_sign * s_up * 1.02)
            objs.append(add_curved_giwa_ridge(
                f"{pname}_bakgong_{s_sign:+.0f}",
                [
                    (p_apex[0], p_apex[1], p_apex[2] - 0.010),
                    (p_eave[0], p_eave[1], p_eave[2] - 0.014),
                ],
                half_w=0.018,
                height=0.032,
                mat_ridge=mat_pine,
            ))

    _add_bright_hapgak("hapgak_east", "A")
    _add_bright_hapgak("hapgak_south", "B")

    # 4. Curved dark-charcoal ridges (`용마루`, `내림마루`, `버선코 추녀마루`, `회첨골`)
    z_peak = base_z + hh + th

    objs.append(add_curved_giwa_ridge(
        "yongmaru_A",
        [
            (c_piv - 0.012, c_piv, z_peak + 0.004),
            (0.06, c_piv, z_peak - 0.002),
            (up_end + 0.006, c_piv, z_peak + 0.018),
        ],
        half_w=0.032,
        height=0.048,
        mat_ridge=mat_ridge,
        cap_start=True,
    ))
    objs.append(add_curved_giwa_ridge(
        "yongmaru_B",
        [
            (c_piv, c_piv - 0.012, z_peak + 0.004),
            (c_piv, 0.06, z_peak - 0.002),
            (c_piv, up_end + 0.006, z_peak + 0.018),
        ],
        half_w=0.032,
        height=0.048,
        mat_ridge=mat_ridge,
        cap_start=True,
    ))

    for wing in ("A", "B"):
        for s_sign in (-1.0, +1.0):
            p_ap = _wing_point(wing, up_end, 0.0)
            p_ev = _wing_point(wing, up_end, s_sign * s_up)
            objs.append(add_curved_giwa_ridge(
                f"naerim_{wing}_{s_sign:+.0f}",
                [
                    (p_ap[0], p_ap[1], p_ap[2] + 0.016),
                    (p_ev[0], p_ev[1], p_ev[2] + 0.014),
                ],
                half_w=0.022,
                height=0.030,
                mat_ridge=mat_ridge,
                taper_end=0.80,
            ))

    for wing in ("A", "B"):
        for s_sign in (-1.0, +1.0):
            pts_hip = []
            for frac in (0.0, 0.50, 0.975):
                uu = col_end + frac * (end_pos - col_end)
                ss = s_sign * (s_mid + frac * (1.0 - s_mid))
                px, py, pz = _wing_point(wing, uu, ss)
                pts_hip.append((px, py, pz + 0.002))
            objs.append(add_curved_giwa_ridge(
                f"chunyeo_{wing}_{s_sign:+.0f}",
                pts_hip,
                half_w=0.022,
                height=0.030,
                mat_ridge=mat_ridge,
                taper_end=0.58,
            ))

    pts_outer_hip = []
    for frac in (0.0, 0.50, 0.975):
        uu = c_piv - frac * hd
        px, py, pz = _wing_point("A", uu, -frac)
        pts_outer_hip.append((px, py, pz + 0.002))
    objs.append(add_curved_giwa_ridge(
        "chunyeo_outer_L",
        pts_outer_hip,
        half_w=0.023,
        height=0.032,
        mat_ridge=mat_ridge,
        taper_end=0.58,
    ))

    pts_valley = []
    for frac in (0.02, 0.985):
        uu = c_piv + frac * hd
        px, py, pz = _wing_point("A", uu, +frac)
        pts_valley.append((px, py, pz - 0.002))
    objs.append(add_curved_giwa_ridge(
        "valley_hoecheom",
        pts_valley,
        half_w=0.020,
        height=0.016,
        mat_ridge=mat_pan,
        taper_end=0.75,
    ))

    bm_raf = bmesh.new()
    z_raf = base_z - 0.010
    for pos in (-0.64, -0.24, +0.16, +0.56):
        append_v_mullion(bm_raf, (pos, -0.88, z_raf), 0.12, 0.014, -0.016, "X", +1.0, vertical=False, mat_idx=0)
        append_v_mullion(bm_raf, (-0.88, pos, z_raf), 0.12, 0.014, -0.016, "Y", +1.0, vertical=False, mat_idx=0)
    objs.append(C.create_mesh_obj("roof_rafters", bm_raf, material=[mat_pine]))

    return objs


# ==============================================================================
# OVERHANGING DARK GIWA WALL COPING (`담장 기와`) & `솟을대문` GATE ROOF
# ==============================================================================

def add_courtyard_wall_giwa_cap(
    name: str,
    length: float,
    width: float,
    height: float,
    center: Tuple[float, float, float],
    rot_z: float,
    mat_pan: bpy.types.Material,
    mat_rib: bpy.types.Material,
    mat_ridge: bpy.types.Material,
    mat_mortar: bpy.types.Material,
) -> bpy.types.Object:
    """Overhanging dark-charcoal Giwa tile coping (`담장 기와`) with dense `수키와` ribs & ridge."""
    bm = bmesh.new()
    hl = 0.5 * float(length)
    hw = 0.5 * float(width)
    m_h = 0.015
    r_h = float(height)

    mw = hw * 0.65
    mb = [bm.verts.new((-hl, -mw, 0.0)), bm.verts.new((+hl, -mw, 0.0)), bm.verts.new((+hl, +mw, 0.0)), bm.verts.new((-hl, +mw, 0.0))]
    mt = [bm.verts.new((-hl, -mw * 1.06, m_h)), bm.verts.new((+hl, -mw * 1.06, m_h)), bm.verts.new((+hl, +mw * 1.06, m_h)), bm.verts.new((-hl, +mw * 1.06, m_h))]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((mb[k], mb[nk], mt[nk], mt[k])).material_index = 3

    th_c = 0.018
    t_l0 = bm.verts.new((-hl, -hw, m_h + th_c))
    t_l1 = bm.verts.new((+hl, -hw, m_h + th_c))
    t_c0 = bm.verts.new((-hl, 0.0, m_h + r_h + th_c))
    t_c1 = bm.verts.new((+hl, 0.0, m_h + r_h + th_c))
    t_r0 = bm.verts.new((-hl, +hw, m_h + th_c))
    t_r1 = bm.verts.new((+hl, +hw, m_h + th_c))

    b_l0 = bm.verts.new((-hl, -hw, m_h))
    b_l1 = bm.verts.new((+hl, -hw, m_h))
    b_r0 = bm.verts.new((-hl, +hw, m_h))
    b_r1 = bm.verts.new((+hl, +hw, m_h))

    bm.faces.new((t_l0, t_l1, t_c1, t_c0)).material_index = 0
    bm.faces.new((t_c0, t_c1, t_r1, t_r0)).material_index = 0
    bm.faces.new((b_l0, b_l1, t_l1, t_l0)).material_index = 0
    bm.faces.new((b_r1, b_r0, t_r0, t_r1)).material_index = 0
    bm.faces.new((b_l0, t_l0, t_c0, t_r0, b_r0)).material_index = 2
    bm.faces.new((b_r1, t_r1, t_c1, t_l1, b_l1)).material_index = 2

    n_ribs = max(2, int(round(length / 0.135)))
    for ri in range(n_ribs):
        xx = -hl + 0.04 + (ri / float(max(1, n_ribs - 1))) * max(0.02, 2.0 * hl - 0.08)
        append_giwa_rib_to_bm(bm, (xx, 0.0, m_h + r_h + th_c), (xx, -hw * 1.01, m_h + th_c), half_w=0.015, rib_h=0.017, mat_idx=1, cap_end=False)
        append_giwa_rib_to_bm(bm, (xx, 0.0, m_h + r_h + th_c), (xx, +hw * 1.01, m_h + th_c), half_w=0.015, rib_h=0.017, mat_idx=1, cap_end=False)

    append_giwa_rib_to_bm(
        bm,
        (-hl - 0.008, 0.0, m_h + r_h + th_c + 0.004),
        (+hl + 0.008, 0.0, m_h + r_h + th_c + 0.004),
        half_w=0.024,
        rib_h=0.024,
        mat_idx=2,
        cap_end=False,
    )

    rot_m = Euler((0.0, 0.0, math.radians(float(rot_z))), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_pan, mat_rib, mat_ridge, mat_mortar])


def add_soseul_gate_roof(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    mat_pan: bpy.types.Material,
    mat_rib: bpy.types.Material,
    mat_ridge: bpy.types.Material,
    mat_plaster: bpy.types.Material,
    mat_pine: bpy.types.Material,
    mat_soffit: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Overhanging dark-charcoal `솟을대문` Giwa roof with continuous `수키와` ribs."""
    objs: List[bpy.types.Object] = []
    bm = bmesh.new()
    cx, cy = center_xy
    hw_x = 0.175
    hl_y = 0.255
    hh = 0.128
    th = 0.028

    ny = 2
    xs = [-1.0, -0.48, 0.0, +0.48, +1.0]
    top_g, bot_g = [], []
    for iy in range(ny + 1):
        ty = -1.0 + (2.0 * iy) / float(ny)
        ay = abs(ty)
        row_t, row_b = [], []
        for ux in xs:
            ax = abs(ux)
            c_lift = 0.034 * (ax ** 1.6) * (ay ** 2.0) + 0.012 * (ay ** 2.5)
            sz = hh * ((1.0 - ax) ** 1.24)
            px = cx + ux * hw_x * (1.0 + 0.04 * ax * ay)
            py = cy + ty * hl_y * (1.0 + 0.025 * ay)
            pz = base_z + sz + c_lift
            row_t.append(bm.verts.new((px, py, pz + th)))
            row_b.append(bm.verts.new((px, py, pz)))
        top_g.append(row_t)
        bot_g.append(row_b)

    for iy in range(ny):
        for ix in range(len(xs) - 1):
            bm.faces.new((top_g[iy][ix], top_g[iy + 1][ix], top_g[iy + 1][ix + 1], top_g[iy][ix + 1])).material_index = 0
            bm.faces.new((bot_g[iy][ix], bot_g[iy][ix + 1], bot_g[iy + 1][ix + 1], bot_g[iy + 1][ix])).material_index = 1

    for iy in range(ny):
        bm.faces.new((bot_g[iy][0], bot_g[iy + 1][0], top_g[iy + 1][0], top_g[iy][0])).material_index = 0
        bm.faces.new((bot_g[iy + 1][-1], bot_g[iy][-1], top_g[iy][-1], top_g[iy + 1][-1])).material_index = 0
    for ix in range(len(xs) - 1):
        bm.faces.new((bot_g[0][ix + 1], bot_g[0][ix], top_g[0][ix], top_g[0][ix + 1])).material_index = 0
        bm.faces.new((bot_g[-1][ix], bot_g[-1][ix + 1], top_g[-1][ix + 1], top_g[-1][ix])).material_index = 0

    for ri in range(5):
        yy = (cy - hl_y + 0.042) + (ri / 4.0) * (2.0 * hl_y - 0.084)
        ay = abs(yy - cy) / hl_y
        for sx in (-1.0, +1.0):
            append_giwa_rib_to_bm(
                bm,
                (cx + sx * 0.02 * hw_x, yy, base_z + hh * 0.98 + th + 0.010 * (ay ** 2.5)),
                (cx + sx * 1.02 * hw_x, yy, base_z + th + 0.036 * (ay ** 2.0)),
                half_w=0.015,
                rib_h=0.020,
                mat_idx=2,
                cap_end=False,
            )

    objs.append(C.create_mesh_obj(name, bm, material=[mat_pan, mat_soffit, mat_rib]))

    z_gp = base_z + hh + th
    for sy in (-1.0, +1.0):
        yy_g = cy + sy * (hl_y - 0.025)
        bm_gt = bmesh.new()
        vl = bm_gt.verts.new((cx - hw_x * 0.72, yy_g, base_z + 0.015))
        vr = bm_gt.verts.new((cx + hw_x * 0.72, yy_g, base_z + 0.015))
        vt = bm_gt.verts.new((cx, yy_g, z_gp - 0.008))
        bm_gt.faces.new((vl, vr, vt) if sy < 0 else (vr, vl, vt))
        objs.append(C.create_mesh_obj(f"{name}_gable_{sy:+.0f}", bm_gt, material=mat_plaster))

        yy_b = cy + sy * hl_y * 1.01
        for sx in (-1.0, +1.0):
            objs.append(add_curved_giwa_ridge(
                f"{name}_barge_{sy:+.0f}_{sx:+.0f}",
                [(cx, yy_b, z_gp + 0.014), (cx + sx * hw_x * 1.02, yy_b, base_z + th + 0.036)],
                half_w=0.016,
                height=0.024,
                mat_ridge=mat_pine,
                taper_end=0.80,
            ))

    objs.append(add_curved_giwa_ridge(
        f"{name}_yongmaru",
        [(cx, cy - hl_y * 1.02, z_gp + 0.018), (cx, cy, z_gp - 0.002), (cx, cy + hl_y * 1.02, z_gp + 0.018)],
        half_w=0.022,
        height=0.036,
        mat_ridge=mat_ridge,
        cap_start=True,
    ))
    return objs


# ==============================================================================
# MAIN NOBLE GIWA HANOK (`stone_house`) BUILDER
# ==============================================================================

def build_stone_house(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, render Studio Eevee 2x2 turntable sheet (with invisible shadow-catcher disc),
    export binary `.glb`, and audit 1592 Joseon Dynasty Tier-3 Noble Giwa Hanok (`stone_house`).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # ------------------------------------------------------------------
    # 1. JOSEON DYNASTY NOBLE HANOK PBR MATERIALS
    # ------------------------------------------------------------------
    mat_stone_cool = C.custom_pbr_material(
        "mat_joseon_granite_cool",
        base_hex="#B5B0A6",
        metallic=0.02,
        roughness=0.78,
        noise_scale=16.0,
        color_var=0.18,
        rough_var=0.14,
        bump_strength=0.26,
        voronoi_mix=0.38,
    )
    mat_stone_buff = C.custom_pbr_material(
        "mat_joseon_granite_buff",
        base_hex="#CBB89A",
        metallic=0.02,
        roughness=0.76,
        noise_scale=15.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.25,
        voronoi_mix=0.36,
    )
    mat_stone_weathered = C.custom_pbr_material(
        "mat_joseon_granite_weathered",
        base_hex="#868076",
        metallic=0.03,
        roughness=0.82,
        noise_scale=18.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.28,
        voronoi_mix=0.40,
    )
    mat_stone_pale = C.custom_pbr_material(
        "mat_joseon_granite_pale",
        base_hex="#D6D0C2",
        metallic=0.02,
        roughness=0.75,
        noise_scale=16.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.34,
    )
    stone_palette = [mat_stone_cool, mat_stone_buff, mat_stone_weathered, mat_stone_pale]

    mat_dark_mortar = C.custom_pbr_material(
        "mat_joseon_dark_mortar",
        base_hex="#2B2723",
        metallic=0.01,
        roughness=0.92,
        noise_scale=22.0,
        color_var=0.16,
        rough_var=0.10,
        bump_strength=0.22,
        voronoi_mix=0.30,
    )
    mat_dark_granite = C.get_pbr_material("dark_granite")

    mat_plaster = C.custom_pbr_material(
        "mat_joseon_baekhoe_bright",
        base_hex="#F2EDE1",
        metallic=0.0,
        roughness=0.76,
        noise_scale=16.0,
        color_var=0.08,
        rough_var=0.08,
        bump_strength=0.10,
        voronoi_mix=0.10,
        emission_hex="#F0E9D9",
        emission_strength=0.08,
    )
    mat_lime_strip = C.custom_pbr_material(
        "mat_joseon_waguto_lime",
        base_hex="#E6E1D4",
        metallic=0.0,
        roughness=0.78,
        noise_scale=18.0,
        color_var=0.08,
        rough_var=0.08,
        bump_strength=0.10,
        voronoi_mix=0.12,
    )
    mat_pine = C.custom_pbr_material(
        "mat_joseon_dark_red_pine",
        base_hex="#59301A",
        metallic=0.0,
        roughness=0.64,
        noise_scale=18.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.22,
        voronoi_mix=0.10,
    )
    mat_gate_wood = C.custom_pbr_material(
        "mat_joseon_oiled_pine_door",
        base_hex="#683D22",
        metallic=0.0,
        roughness=0.56,
        noise_scale=18.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.20,
        voronoi_mix=0.10,
    )
    mat_maru = C.custom_pbr_material(
        "mat_joseon_maru_plank",
        base_hex="#9A6238",
        metallic=0.0,
        roughness=0.54,
        noise_scale=18.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.18,
        voronoi_mix=0.08,
    )
    mat_hanji = C.custom_pbr_material(
        "mat_joseon_hanji_paper",
        base_hex="#E5D1AA",
        metallic=0.0,
        roughness=0.76,
        noise_scale=24.0,
        color_var=0.08,
        rough_var=0.08,
        bump_strength=0.05,
        voronoi_mix=0.06,
        emission_hex="#E8C284",
        emission_strength=0.10,
    )
    mat_giwa_pan = C.custom_pbr_material(
        "mat_joseon_heukgiwa_pan",
        base_hex="#1F242C",
        metallic=0.08,
        roughness=0.54,
        noise_scale=24.0,
        color_var=0.14,
        rough_var=0.14,
        bump_strength=0.20,
        voronoi_mix=0.26,
    )
    mat_giwa_rib = C.custom_pbr_material(
        "mat_joseon_heukgiwa_rib",
        base_hex="#3F4856",
        metallic=0.11,
        roughness=0.40,
        noise_scale=22.0,
        color_var=0.14,
        rough_var=0.12,
        bump_strength=0.16,
        voronoi_mix=0.22,
    )
    mat_giwa_ridge = C.custom_pbr_material(
        "mat_joseon_heukgiwa_ridge",
        base_hex="#4A5362",
        metallic=0.09,
        roughness=0.44,
        noise_scale=20.0,
        color_var=0.14,
        rough_var=0.12,
        bump_strength=0.18,
        voronoi_mix=0.24,
    )
    mat_soffit = C.custom_pbr_material(
        "mat_joseon_eave_soffit",
        base_hex="#4B2918",
        metallic=0.0,
        roughness=0.68,
        noise_scale=18.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.16,
        voronoi_mix=0.10,
    )
    mat_iron_duseok = C.custom_pbr_material(
        "mat_joseon_wrought_duseok",
        base_hex="#181B1F",
        metallic=0.90,
        roughness=0.30,
        noise_scale=22.0,
        color_var=0.12,
        rough_var=0.10,
        bump_strength=0.10,
        voronoi_mix=0.14,
    )
    mat_madang = C.custom_pbr_material(
        "mat_joseon_madang_ochre",
        base_hex="#AD8655",
        metallic=0.0,
        roughness=0.88,
        noise_scale=18.0,
        color_var=0.22,
        rough_var=0.12,
        bump_strength=0.24,
        voronoi_mix=0.28,
    )
    mat_moss = C.custom_pbr_material(
        "mat_joseon_courtyard_moss",
        base_hex="#637445",
        metallic=0.0,
        roughness=0.90,
        noise_scale=22.0,
        color_var=0.22,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.30,
    )
    mat_onggi = C.get_pbr_material("onggi_glaze")
    mat_water = C.custom_pbr_material(
        "mat_joseon_well_water",
        base_hex="#1E313D",
        metallic=0.14,
        roughness=0.14,
        noise_scale=16.0,
        color_var=0.12,
        rough_var=0.08,
        bump_strength=0.04,
        voronoi_mix=0.15,
    )

    parts: List[bpy.types.Object] = []

    # ------------------------------------------------------------------
    # 2. MAIN 2x2m `장대석` GRANITE TERRACE & SUNLIT `마당` COURTYARD
    # ------------------------------------------------------------------
    z_terrace = 0.128
    parts.append(add_box(
        "terrace_contact_ao_skirt",
        size=(1.82, 1.86, 0.016),
        center=(-0.02, 0.0, 0.008),
        material=mat_dark_mortar,
        cull_top=True,
    ))
    parts.append(add_box(
        "base_terrace_core",
        size=(1.84, 1.88, 0.084),
        center=(-0.02, 0.0, 0.014 + 0.042),
        material=mat_dark_granite,
        cull_bottom=True,
        cull_top=True,
    ))
    parts.append(add_box(
        "base_terrace_cap_N",
        size=(1.86, 0.84, 0.030),
        center=(-0.02, -0.53, z_terrace - 0.015),
        material=mat_stone_cool,
        cull_bottom=True,
    ))
    parts.append(add_box(
        "base_terrace_cap_W",
        size=(0.82, 1.06, 0.030),
        center=(-0.54, +0.42, z_terrace - 0.015),
        material=mat_stone_cool,
        cull_bottom=True,
        cull_sides=("-y",),
    ))
    parts.append(add_box(
        "base_terrace_cap_E",
        size=(0.20, 1.06, 0.030),
        center=(+0.81, +0.42, z_terrace - 0.015),
        material=mat_stone_cool,
        cull_bottom=True,
        cull_sides=("-y",),
    ))
    parts.append(add_box(
        "base_terrace_cap_S",
        size=(0.84, 0.20, 0.030),
        center=(+0.29, +0.85, z_terrace - 0.015),
        material=mat_stone_cool,
        cull_bottom=True,
        cull_sides=("-x", "+x"),
    ))

    for qx, sx_c in ((-0.88, "+x"), (+0.84, "-x")):
        for qy, sy_c in ((-0.88, "+y"), (+0.88, "-y")):
            parts.append(add_box(
                f"terrace_quoin_{qx:+.2f}_{qy:+.2f}",
                size=(0.15, 0.15, 0.118),
                center=(qx, qy, 0.010 + 0.059),
                material=mat_stone_buff,
                cull_bottom=True,
                cull_sides=(sx_c, sy_c),
            ))

    # Full-coverage warm golden-ochre packed-earth `마당` courtyard (`[-0.14..+0.81] x [-0.14..+0.81]`)
    parts.append(add_box(
        "madang_earth_floor",
        size=(0.96, 0.96, 0.014),
        center=(+0.33, +0.33, z_terrace + 0.005),
        material=mat_madang,
        cull_bottom=True,
    ))

    wx, wy = +0.27, +0.36
    bm_moss = bmesh.new()
    m_verts = []
    for i in range(8):
        ang = (2.0 * math.pi * i) / 8.0
        rad = 0.20 + 0.020 * math.sin(i * 2.1)
        m_verts.append(bm_moss.verts.new((wx + rad * math.cos(ang), wy + rad * math.sin(ang), z_terrace + 0.014)))
    bm_moss.faces.new(m_verts)
    parts.append(C.create_mesh_obj("madang_well_moss", bm_moss, material=mat_moss))

    for idx, (sx, sy, rot) in enumerate([
        (+0.66, +0.36, 3.0),
        (+0.53, +0.32, -6.0),
    ]):
        parts.append(add_box(
            f"stepping_stone_{idx}",
            size=(0.085, 0.105, 0.012),
            center=(sx, sy, z_terrace + 0.011),
            rot_z=rot,
            material=mat_stone_cool,
            cull_bottom=True,
        ))

    # ------------------------------------------------------------------
    # 3. L-SHAPED RAISED HANOK SUB-PLINTH (`댓돌 기단`) & COMPACT `섬돌` STEPS
    # ------------------------------------------------------------------
    z_house_base = 0.242
    sub_h = z_house_base - z_terrace
    parts.append(add_box(
        "house_plinth_A_core",
        size=(1.60, 0.74, sub_h * 0.72),
        center=(-0.07, -0.50, z_terrace + 0.5 * sub_h * 0.72),
        material=mat_dark_granite,
        cull_bottom=True,
        cull_top=True,
    ))
    parts.append(add_box(
        "house_plinth_A_cap",
        size=(1.63, 0.77, sub_h * 0.30),
        center=(-0.07, -0.50, z_house_base - 0.5 * sub_h * 0.30),
        material=mat_stone_cool,
        cull_bottom=True,
    ))
    parts.append(add_box(
        "house_plinth_B_core",
        size=(0.74, 0.89, sub_h * 0.72),
        center=(-0.50, +0.33, z_terrace + 0.5 * sub_h * 0.72),
        material=mat_dark_granite,
        cull_bottom=True,
        cull_top=True,
        cull_sides=("-y",),
    ))
    parts.append(add_box(
        "house_plinth_B_cap",
        size=(0.77, 0.92, sub_h * 0.30),
        center=(-0.50, +0.33, z_house_base - 0.5 * sub_h * 0.30),
        material=mat_stone_cool,
        cull_bottom=True,
        cull_sides=("-y",),
    ))

    # Compact Joseon `섬돌` shoe-steps tucked tightly against Daecheong-maru edge (-0.12)
    parts.append(add_box("step_A_lo", (0.20, 0.078, 0.052), (+0.17, -0.078, z_terrace + 0.026), material=mat_stone_cool, cull_bottom=True, cull_sides=("-y",)))
    parts.append(add_box("step_A_hi", (0.18, 0.045, 0.100), (+0.17, -0.100, z_terrace + 0.050), material=mat_stone_pale, cull_bottom=True, cull_sides=("-y",)))
    parts.append(add_box("step_B_lo", (0.078, 0.20, 0.052), (-0.078, +0.13, z_terrace + 0.026), material=mat_stone_cool, cull_bottom=True, cull_sides=("-x",)))
    parts.append(add_box("step_B_hi", (0.045, 0.18, 0.100), (-0.100, +0.13, z_terrace + 0.050), material=mat_stone_pale, cull_bottom=True, cull_sides=("-x",)))

    # ------------------------------------------------------------------
    # 4. L-SHAPED MAIN & SARANG WALLS (3-Course Multi-Tone Masonry + White Plaster)
    # ------------------------------------------------------------------
    z_wainscot_top = 0.525
    z_wall_top = 0.845
    wainscot_h = z_wainscot_top - z_house_base
    upper_h = z_wall_top - z_wainscot_top

    parts.append(add_box(
        "wingA_mortar_core",
        size=(1.56, 0.57, wainscot_h),
        center=(-0.07, -0.565, z_house_base + 0.5 * wainscot_h),
        material=mat_dark_mortar,
        cull_bottom=True,
        cull_top=True,
    ))
    parts.append(add_box(
        "wingA_upper_plaster",
        size=(1.55, 0.56, upper_h),
        center=(-0.07, -0.565, z_wainscot_top + 0.5 * upper_h),
        material=mat_plaster,
        cull_bottom=True,
        cull_top=True,
    ))
    parts.append(add_box(
        "wingB_mortar_core",
        size=(0.57, 0.92, wainscot_h),
        center=(-0.565, +0.17, z_house_base + 0.5 * wainscot_h),
        material=mat_dark_mortar,
        cull_bottom=True,
        cull_top=True,
        cull_sides=("-y",),
    ))
    parts.append(add_box(
        "wingB_upper_plaster",
        size=(0.56, 0.91, upper_h),
        center=(-0.565, +0.17, z_wainscot_top + 0.5 * upper_h),
        material=mat_plaster,
        cull_bottom=True,
        cull_top=True,
        cull_sides=("-y",),
    ))

    # 3-course staggered multi-tone granite `사고석 화방벽` along -Y, -X, and +X walls
    parts.append(add_coursed_wall_masonry(
        "masonry_rear_ny",
        p0=(-0.83, -0.85),
        p1=(+0.69, -0.85),
        z0=z_house_base + 0.004,
        z1=z_wainscot_top - 0.004,
        depth=0.018,
        n_courses=3,
        n_stones_per_course=4,
        stone_mats=stone_palette,
        through_wall=False,
        normal_sign=+1.0,
        seed_offset=1,
    ))
    parts.append(add_coursed_wall_masonry(
        "masonry_rear_nx",
        p0=(-0.85, +0.61),
        p1=(-0.85, -0.83),
        z0=z_house_base + 0.004,
        z1=z_wainscot_top - 0.004,
        depth=0.018,
        n_courses=3,
        n_stones_per_course=4,
        stone_mats=stone_palette,
        through_wall=False,
        normal_sign=+1.0,
        seed_offset=4,
    ))
    parts.append(add_coursed_wall_masonry(
        "masonry_gable_px",
        p0=(+0.71, -0.83),
        p1=(+0.71, -0.30),
        z0=z_house_base + 0.004,
        z1=z_wainscot_top - 0.004,
        depth=0.018,
        n_courses=3,
        n_stones_per_course=2,
        stone_mats=stone_palette,
        through_wall=False,
        normal_sign=+1.0,
        seed_offset=7,
    ))

    # Horizontal red-pine `중방` waist beams & `창방/도리` upper eave beams (interior buried side culled)
    for z_bm, bh in ((z_wainscot_top + 0.010, 0.030), (z_wall_top - 0.018, 0.042)):
        parts.append(add_box(f"bm_A_ny_{z_bm:.2f}", (1.58, 0.038, bh), (-0.07, -0.848, z_bm), material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("+y",)))
        parts.append(add_box(f"bm_A_py_{z_bm:.2f}", (1.01, 0.038, bh), (+0.215, -0.282, z_bm), material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("-y",)))
        parts.append(add_box(f"bm_A_px_{z_bm:.2f}", (0.038, 0.59, bh), (+0.712, -0.565, z_bm), material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("-x",)))
        parts.append(add_box(f"bm_B_nx_{z_bm:.2f}", (0.038, 1.50, bh), (-0.848, -0.11, z_bm), material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("+x",)))
        parts.append(add_box(f"bm_B_px_{z_bm:.2f}", (0.038, 0.93, bh), (-0.282, +0.175, z_bm), material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("-x",)))
        parts.append(add_box(f"bm_B_py_{z_bm:.2f}", (0.59, 0.038, bh), (-0.565, +0.632, z_bm), material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("-y",)))

    # Red-pine structural pillars (`적송 기둥`) with buried interior pilaster face culled
    pillar_specs = [
        ((-0.85, -0.85), True, ()),
        ((-0.46, -0.85), False, ("+y",)),
        ((-0.07, -0.85), False, ("+y",)),
        ((+0.32, -0.85), False, ("+y",)),
        ((+0.71, -0.85), True, ()),
        ((+0.71, -0.565), False, ("-x",)),
        ((+0.71, -0.28), True, ()),
        ((+0.22, -0.28), False, ("-y",)),
        ((-0.28, -0.28), True, ()),
        ((-0.85, -0.46), False, ("+x",)),
        ((-0.85, -0.07), False, ("+x",)),
        ((-0.85, +0.28), False, ("+x",)),
        ((-0.85, +0.63), True, ()),
        ((-0.28, +0.63), True, ()),
        ((-0.28, +0.18), False, ("-x",)),
    ]
    for idx, ((px, py), has_base, c_sides) in enumerate(pillar_specs):
        parts.extend(add_pine_pillar(
            f"house_col_{idx}",
            px, py,
            z0=z_house_base,
            z1=z_wall_top + 0.01,
            radius=0.028,
            mat_wood=mat_pine,
            mat_base=mat_dark_granite if has_base else None,
            base_h=0.028,
            cull_sides=c_sides,
        ))

    # Verified outward-normal rear shuttered casement windows (`판장창`)
    bm_rwins = bmesh.new()
    for xx in (-0.26, +0.12, +0.51):
        append_oriented_quad(bm_rwins, (xx, -0.853, 0.685), 0.195, 0.140, "Y", -1.0, mat_idx=0)
        append_oriented_quad(bm_rwins, (xx, -0.857, 0.685), 0.158, 0.106, "Y", -1.0, mat_idx=1)
        append_v_mullion(bm_rwins, (xx, -0.857, 0.685), 0.112, 0.010, 0.010, "Y", -1.0, vertical=True, mat_idx=0)
    for yy in (-0.26, +0.10, +0.45):
        append_oriented_quad(bm_rwins, (-0.853, yy, 0.685), 0.195, 0.140, "X", -1.0, mat_idx=0)
        append_oriented_quad(bm_rwins, (-0.857, yy, 0.685), 0.158, 0.106, "X", -1.0, mat_idx=1)
        append_v_mullion(bm_rwins, (-0.857, yy, 0.685), 0.112, 0.010, 0.010, "X", -1.0, vertical=True, mat_idx=0)
    parts.append(C.create_mesh_obj("rear_windows_all", bm_rwins, material=[mat_pine, mat_gate_wood]))

    # ------------------------------------------------------------------
    # 5. COURTYARD `대청마루·툇마루`, `사랑채 누마루` RAILINGS & `한지 창호` DOORS
    # ------------------------------------------------------------------
    z_maru = 0.278
    parts.append(add_box("maru_deck_A", (1.00, 0.175, 0.032), (+0.22, -0.198, z_maru - 0.016), material=mat_maru, cull_bottom=True, cull_sides=("-y",)))
    parts.append(add_box("maru_trim_A", (1.01, 0.024, 0.040), (+0.22, -0.115, z_maru - 0.016), material=mat_pine, cull_bottom=True, cull_sides=("-y",)))
    parts.append(add_box("maru_deck_B", (0.175, 0.90, 0.032), (-0.198, +0.335, z_maru - 0.016), material=mat_maru, cull_bottom=True, cull_sides=("-x",)))
    parts.append(add_box("maru_trim_B", (0.024, 0.91, 0.040), (-0.115, +0.335, z_maru - 0.016), material=mat_pine, cull_bottom=True, cull_sides=("-x",)))
    parts.append(add_box("maru_deck_sarang", (0.58, 0.16, 0.032), (-0.57, +0.705, z_maru - 0.016), material=mat_maru, cull_bottom=True, cull_sides=("-y", "+x")))
    parts.append(add_box("maru_trim_sarang_y", (0.76, 0.024, 0.040), (-0.48, +0.780, z_maru - 0.016), material=mat_pine, cull_bottom=True, cull_sides=("-y",)))

    def _add_railing_run(rname: str, p0: Tuple[float, float], p1: Tuple[float, float], n_posts: int):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        ang_z = math.degrees(math.atan2(dy, dx))
        mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        r_h = 0.140
        parts.append(add_box(f"{rname}_top", (seg_len + 0.020, 0.024, 0.020), (mx, my, z_maru + r_h), rot_z=ang_z, material=mat_maru, cull_bottom=True, cull_sides=("-x", "+x")))
        parts.append(add_box(f"{rname}_mid", (seg_len + 0.012, 0.016, 0.014), (mx, my, z_maru + r_h * 0.48), rot_z=ang_z, material=mat_pine, cull_bottom=True, cull_top=True, cull_sides=("-x", "+x")))
        for i in range(n_posts):
            t = i / float(max(1, n_posts - 1))
            parts.append(add_box(
                f"{rname}_p_{i}",
                (0.018, 0.018, r_h),
                (x0 + dx * t, y0 + dy * t, z_maru + 0.5 * r_h),
                rot_z=ang_z,
                material=mat_pine,
                cull_bottom=True,
                cull_top=True,
                cull_sides=("-y",),
            ))

    _add_railing_run("rail_sarang_south", (-0.85, +0.775), (-0.12, +0.775), 4)
    _add_railing_run("rail_sarang_west", (-0.85, +0.64), (-0.85, +0.775), 2)
    _add_railing_run("rail_sarang_east", (-0.12, +0.28), (-0.12, +0.775), 3)
    _add_railing_run("rail_anchae_south", (+0.32, -0.12), (+0.71, -0.12), 3)

    # Verified outward-normal `한지 창호` double lattice door bays (5 wide bays = 130 tris!)
    bm_doors = bmesh.new()

    def _append_door_bay(cx: float, cy: float, width: float, axis: str):
        z_sill = z_maru + 0.078
        d_h = 0.41
        zc = z_sill + 0.5 * d_h
        ox = 0.004 if axis == "X" else 0.0
        oy = 0.004 if axis == "Y" else 0.0
        append_oriented_quad(bm_doors, (cx + ox, cy + oy, z_maru + 0.039), width, 0.078, axis, +1.0, mat_idx=1)
        append_oriented_quad(bm_doors, (cx + ox, cy + oy, zc), width, d_h, axis, +1.0, mat_idx=0)
        append_oriented_quad(bm_doors, (cx + ox * 2.0, cy + oy * 2.0, zc), width - 0.032, d_h - 0.030, axis, +1.0, mat_idx=2)
        for f_pos in (-0.25, 0.0, +0.25):
            ht = 0.008 if f_pos != 0.0 else 0.012
            dx_p = (f_pos * width) if axis == "Y" else 0.0
            dy_p = (f_pos * width) if axis == "X" else 0.0
            append_v_mullion(bm_doors, (cx + dx_p + ox * 2.2, cy + dy_p + oy * 2.2, zc), d_h - 0.020, ht, 0.011, axis, +1.0, vertical=True, mat_idx=0)
        append_v_mullion(bm_doors, (cx + ox * 2.2, cy + oy * 2.2, zc - 0.01 * d_h), width - 0.024, 0.009, 0.010, axis, +1.0, vertical=False, mat_idx=0)

    for xx in (-0.03, +0.46):
        _append_door_bay(xx, -0.280, 0.42, "Y")
    for yy in (-0.05, +0.40):
        _append_door_bay(-0.280, yy, 0.38, "X")
    _append_door_bay(-0.565, +0.626, 0.46, "Y")
    parts.append(C.create_mesh_obj("hanji_doors_all", bm_doors, material=[mat_pine, mat_gate_wood, mat_hanji]))

    # ------------------------------------------------------------------
    # 6. SYMMETRIC 45° L-MITERED `팔작 흑기와 지붕`
    # ------------------------------------------------------------------
    parts.extend(build_symmetric_l_paljak_roof(
        mat_pan=mat_giwa_pan,
        mat_rib=mat_giwa_rib,
        mat_ridge=mat_giwa_ridge,
        mat_plaster=mat_plaster,
        mat_pine=mat_pine,
        mat_soffit=mat_soffit,
    ))

    # ------------------------------------------------------------------
    # 7. COURTYARD `기와 돌담` (MULTI-TONE STONES + DARK GIWA COPING)
    # ------------------------------------------------------------------
    z_wall_base = z_terrace
    cw_h = 0.265

    def _add_courtyard_giwa_wall(wname: str, p0: Tuple[float, float], p1: Tuple[float, float], n_st_course: int, seed: int):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        wlen = math.hypot(dx, dy)
        ang = math.degrees(math.atan2(dy, dx))
        mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        parts.append(add_box(f"{wname}_foot", (wlen, 0.125, 0.038), (mx, my, z_wall_base + 0.019), rot_z=ang, material=mat_dark_granite, cull_bottom=True, cull_top=True))
        parts.append(add_box(f"{wname}_mortar", (wlen - 0.006, 0.090, cw_h - 0.034), (mx, my, z_wall_base + 0.034 + 0.5 * (cw_h - 0.034)), rot_z=ang, material=mat_dark_mortar, cull_bottom=True, cull_top=True))

        parts.append(add_coursed_wall_masonry(
            f"{wname}_stones",
            p0=p0,
            p1=p1,
            z0=z_wall_base + 0.036,
            z1=z_wall_base + cw_h - 0.004,
            depth=0.118,
            n_courses=2,
            n_stones_per_course=n_st_course,
            stone_mats=stone_palette,
            through_wall=True,
            seed_offset=seed,
        ))

        parts.append(add_courtyard_wall_giwa_cap(
            f"{wname}_giwa_cap",
            length=wlen + 0.04,
            width=0.205,
            height=0.052,
            center=(mx, my, z_wall_base + cw_h),
            rot_z=ang,
            mat_pan=mat_giwa_pan,
            mat_rib=mat_giwa_rib,
            mat_ridge=mat_giwa_ridge,
            mat_mortar=mat_lime_strip,
        ))

    _add_courtyard_giwa_wall("cwall_south", (-0.11, +0.81), (+0.82, +0.81), n_st_course=3, seed=1)
    _add_courtyard_giwa_wall("cwall_east_s", (+0.81, +0.58), (+0.81, +0.82), n_st_course=2, seed=4)
    _add_courtyard_giwa_wall("cwall_east_n", (+0.76, -0.28), (+0.81, +0.13), n_st_course=2, seed=7)

    # ------------------------------------------------------------------
    # 8. REFINED `솟을대문` GATEHOUSE (Recessed Oiled-Pine Doors + Dark Iron `두석`)
    # ------------------------------------------------------------------
    gx, gy = +0.80, +0.355
    gate_top_z = 0.640

    for sy in (-0.20, +0.20):
        parts.append(add_box(
            f"gate_post_base_{sy:+.2f}",
            size=(0.098, 0.092, 0.032),
            center=(gx, gy + sy, z_terrace + 0.016),
            material=mat_dark_granite,
            cull_bottom=True,
            cull_top=True,
        ))
        parts.append(add_box(
            f"gate_munseolju_{sy:+.2f}",
            size=(0.086, 0.076, gate_top_z - z_terrace - 0.030),
            center=(gx, gy + sy, z_terrace + 0.030 + 0.5 * (gate_top_z - z_terrace - 0.030)),
            material=mat_pine,
            cull_bottom=True,
            cull_top=True,
        ))

    parts.append(add_box("gate_threshold", (0.082, 0.38, 0.028), (gx, gy, z_terrace + 0.014), material=mat_pine, cull_bottom=True, cull_sides=("-y", "+y")))
    parts.append(add_box("gate_lintel_lo", (0.094, 0.44, 0.036), (gx, gy, gate_top_z - 0.068), material=mat_pine, cull_top=True, cull_sides=("-y", "+y")))
    parts.append(add_box("gate_lintel_hi", (0.130, 0.48, 0.042), (gx, gy, gate_top_z - 0.018), material=mat_pine, cull_top=True))
    parts.append(add_box("gate_transom", (0.056, 0.33, 0.030), (gx, gy, gate_top_z - 0.042), material=mat_plaster, cull_bottom=True, cull_top=True, cull_sides=("-y", "+y")))

    door_h = (gate_top_z - 0.086) - (z_terrace + 0.028)
    door_zc = z_terrace + 0.028 + 0.5 * door_h
    for side_y in (-0.082, +0.082):
        parts.append(add_box(
            f"gate_door_leaf_{side_y:+.2f}",
            size=(0.030, 0.156, door_h),
            center=(gx, gy + side_y, door_zc),
            material=mat_gate_wood,
            cull_bottom=True,
            cull_top=True,
            cull_sides=("-y", "+y"),
        ))
        c_side_h = "+y" if side_y < 0 else "-y"
        for hz in (-0.33, +0.33):
            parts.append(add_box(
                f"duseok_hinge_{side_y:+.2f}_{hz:+.2f}",
                size=(0.046, 0.076, 0.024),
                center=(gx, gy + side_y * 1.36, door_zc + hz * door_h),
                material=mat_iron_duseok,
                cull_bottom=True,
                cull_sides=(c_side_h,),
            ))
        parts.append(add_box(
            f"duseok_studbar_{side_y:+.2f}",
            size=(0.044, 0.115, 0.018),
            center=(gx, gy + side_y, door_zc + 0.19 * door_h),
            material=mat_iron_duseok,
            cull_bottom=True,
            cull_sides=("-y", "+y"),
        ))
        parts.append(add_box(
            f"duseok_knocker_{side_y:+.2f}",
            size=(0.050, 0.036, 0.046),
            center=(gx, gy + side_y * 0.36, door_zc - 0.015),
            material=mat_iron_duseok,
            cull_bottom=True,
        ))
    parts.append(add_box("gate_center_stile", (0.040, 0.016, door_h), (gx, gy, door_zc), material=mat_pine, cull_bottom=True, cull_top=True))

    parts.extend(add_soseul_gate_roof(
        "soseul_gate_roof",
        center_xy=(gx, gy),
        base_z=gate_top_z - 0.004,
        mat_pan=mat_giwa_pan,
        mat_rib=mat_giwa_rib,
        mat_ridge=mat_giwa_ridge,
        mat_plaster=mat_plaster,
        mat_pine=mat_pine,
        mat_soffit=mat_soffit,
    ))

    parts.append(add_box("gate_ext_step1", (0.115, 0.31, 0.056), (+0.912, gy, 0.028), material=mat_dark_granite, cull_bottom=True, cull_sides=("-x",)))
    parts.append(add_box("gate_ext_step2", (0.068, 0.31, 0.110), (+0.882, gy, 0.055), material=mat_stone_cool, cull_bottom=True, cull_sides=("-x",)))
    for sy in (-0.175, +0.175):
        parts.append(add_box(
            f"gate_cheek_{sy:+.2f}",
            size=(0.115, 0.040, 0.120),
            center=(+0.912, gy + sy, 0.060),
            material=mat_stone_buff,
            cull_bottom=True,
            cull_sides=("-x",),
        ))

    # ------------------------------------------------------------------
    # 9. COURTYARD PROPS: `장독대 옹기` & CENTERED CIRCULAR GRANITE `돌우물`
    # ------------------------------------------------------------------
    jx, jy = +0.59, +0.64
    parts.append(add_box("jangdokdae_slab", (0.26, 0.22, 0.036), (jx, jy, z_terrace + 0.018), material=mat_stone_cool, cull_bottom=True))
    z_jar = z_terrace + 0.036
    parts.append(add_onggi_jar("onggi_1", jx + 0.045, jy + 0.025, z_jar, radius=0.058, height=0.155, mat_jar=mat_onggi))
    parts.append(add_onggi_jar("onggi_2", jx - 0.060, jy + 0.030, z_jar, radius=0.046, height=0.128, mat_jar=mat_onggi))
    parts.append(add_onggi_jar("onggi_3", jx - 0.008, jy - 0.050, z_jar, radius=0.038, height=0.102, mat_jar=mat_onggi))

    bm_well = bmesh.new()
    w_segs = 8
    r_wo0, r_wo1, r_wi = 0.132, 0.126, 0.088
    w_h = 0.128
    z_mid_w = z_terrace + 0.062

    r0_o, r1_in, r2_o, r3_t, r_in_t, r_wat = [], [], [], [], [], []
    for i in range(w_segs):
        ang = (2.0 * math.pi * i) / w_segs
        ca, sa = math.cos(ang), math.sin(ang)
        r0_o.append(bm_well.verts.new((wx + r_wo0 * ca, wy + r_wo0 * sa, z_terrace + 0.010)))
        r1_in.append(bm_well.verts.new((wx + (r_wo1 - 0.008) * ca, wy + (r_wo1 - 0.008) * sa, z_mid_w)))
        r2_o.append(bm_well.verts.new((wx + r_wo0 * ca, wy + r_wo0 * sa, z_mid_w + 0.012)))
        r3_t.append(bm_well.verts.new((wx + r_wo0 * ca, wy + r_wo0 * sa, z_terrace + w_h)))
        r_in_t.append(bm_well.verts.new((wx + r_wi * ca, wy + r_wi * sa, z_terrace + w_h)))
        r_wat.append(bm_well.verts.new((wx + r_wi * ca, wy + r_wi * sa, z_terrace + w_h * 0.54)))

    for i in range(w_segs):
        ni = (i + 1) % w_segs
        bm_well.faces.new((r0_o[i], r0_o[ni], r1_in[ni], r1_in[i])).material_index = (i % 2)
        bm_well.faces.new((r1_in[i], r1_in[ni], r2_o[ni], r2_o[i])).material_index = 2
        bm_well.faces.new((r2_o[i], r2_o[ni], r3_t[ni], r3_t[i])).material_index = ((i + 1) % 2)
        bm_well.faces.new((r3_t[i], r3_t[ni], r_in_t[ni], r_in_t[i])).material_index = 0
        bm_well.faces.new((r_in_t[i], r_in_t[ni], r_wat[ni], r_wat[i])).material_index = 2
    bm_well.faces.new(r_wat).material_index = 3
    well_obj = C.create_mesh_obj("courtyard_well", bm_well, material=[mat_stone_cool, mat_stone_buff, mat_dark_mortar, mat_water])
    for p in well_obj.data.polygons:
        p.use_smooth = abs(p.normal.z) < 0.75
    parts.append(well_obj)

    for s_off in (-0.105, +0.105):
        parts.append(add_box(
            f"well_post_{s_off:+.2f}",
            (0.024, 0.024, 0.25),
            (wx + s_off * 0.707, wy - s_off * 0.707, z_terrace + w_h + 0.115),
            rot_z=-45.0,
            material=mat_pine,
            cull_bottom=True,
            cull_top=True,
        ))
    parts.append(add_box("well_crossbeam", (0.26, 0.028, 0.028), (wx, wy, z_terrace + w_h + 0.235), rot_z=-45.0, material=mat_pine, cull_bottom=True))
    parts.append(add_box("well_pulley_wheel", (0.022, 0.060, 0.060), (wx, wy, z_terrace + w_h + 0.195), rot_z=-45.0, material=mat_maru, cull_bottom=True, cull_top=True))
    parts.append(add_box("well_bucket", (0.048, 0.048, 0.054), (wx + 0.02, wy + 0.02, z_terrace + w_h + 0.035), rot_z=15.0, material=mat_gate_wood, cull_bottom=True))

    # ------------------------------------------------------------------
    # 10. VERIFY RAW TRIS <= MAX_TRIS (ZERO DECIMATION!), RENDER & EXPORT
    # ------------------------------------------------------------------
    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts if o.type == "MESH")
    print(f"[stone_house] Raw pre-join triangles: {raw_tris} / {max_tris}")
    if raw_tris > max_tris:
        top_consumers = sorted(
            ((sum(max(0, len(p.vertices) - 2) for p in o.data.polygons), o.name) for o in parts if o.type == "MESH"),
            reverse=True,
        )[:12]
        print(f"[stone_house] Top consumers: {top_consumers}")

    joined = C.join_and_ground_meshes(
        parts,
        name=ASSET_ID,
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=False,
    )
    if joined.data.validate(clean_customdata=False):
        joined.data.update()
    C.bake_material_and_ao_vertex_colors(joined)

    if out_sheet_path:
        orig_custom_pbr = C._base.custom_pbr_material

        def _transparent_studio_plinth_hook(name: str, *args, **kwargs):
            mat = orig_custom_pbr(name, *args, **kwargs)
            if name == "_studio_plinth_mat" and mat.node_tree is not None:
                if hasattr(mat, "surface_render_method"):
                    mat.surface_render_method = "BLENDED"
                nt = mat.node_tree
                nt.nodes.clear()
                out_n = nt.nodes.new("ShaderNodeOutputMaterial")
                tr_n = nt.nodes.new("ShaderNodeBsdfTransparent")
                tr_n.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
                nt.links.new(tr_n.outputs["BSDF"], out_n.inputs["Surface"])
            return mat

        C._base.custom_pbr_material = _transparent_studio_plinth_hook
        try:
            C._base.render_contact_sheet(
                out_png_path=out_sheet_path,
                target_objs=[joined],
                title="1592 JOSEON DYNASTY - TIER-3 NOBLE GIWA HANOK (STONE_HOUSE)",
                subtitle="2x2m TILE FOOTPRINT  |  L-SHAPED PALJAK GIWA ROOF & COURTYARD",
                mode="static_ortho",
                max_tris_badge=max_tris,
            )
        finally:
            C._base.custom_pbr_material = orig_custom_pbr

    audit = C._base.export_and_verify_glb(
        export_objs=[joined],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli() -> argparse.Namespace:
    argv = sys.argv
    script_args = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon Tier-3 Noble Giwa Hanok (stone_house).")
    parser.add_argument("--round", type=int, default=2, help="Round index for default artifact naming.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact sheet .png path.")
    return parser.parse_args(script_args)


if __name__ == "__main__":
    args = _parse_cli()
    default_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    out_glb = args.out_glb or os.path.join(default_dir, f"{ASSET_ID}_round_{args.round}.glb")
    out_sheet = args.out_sheet or os.path.join(default_dir, f"{ASSET_ID}_round_{args.round}_compare.png")
    build_stone_house(out_glb_path=out_glb, out_sheet_path=out_sheet)
