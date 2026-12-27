#!/usr/bin/env python3
"""
Joseon Dynasty Imjin War (1592) 3D RTS Asset Builder — `quarry` (Round 2 Final)
조선 채석장 · 철장 (2x2m: 다면 절리 계단식 화강암 및 적철석 채굴 노두 · 정약용식 고각 붐대 거중기/녹로와
돌 집게에 공중 매달린 화강암 석재 · 선로 위 적철석 목제 광석 수레 · 기와 맞배지붕 대장간 모루 차양 · 화로)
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


# ==============================================================================
# ZERO-DECIMATE HIGH-CRAFT BMESH SCULPTING HELPERS
# ==============================================================================

def _add_prism_beam(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    top_taper: float = 0.04,
    cap_top: bool = True,
    cap_bot: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Lightweight structural timber/iron member with subtle top taper."""
    hx, hy, hz = 0.5 * float(size[0]), 0.5 * float(size[1]), 0.5 * float(size[2])
    tp = 1.0 - max(0.0, min(0.25, float(top_taper)))

    bm = bmesh.new()
    vb = [
        bm.verts.new((-hx, -hy, -hz)),
        bm.verts.new((+hx, -hy, -hz)),
        bm.verts.new((+hx, +hy, -hz)),
        bm.verts.new((-hx, +hy, -hz)),
    ]
    vt = [
        bm.verts.new((-hx * tp, -hy * tp, +hz)),
        bm.verts.new((+hx * tp, -hy * tp, +hz)),
        bm.verts.new((+hx * tp, +hy * tp, +hz)),
        bm.verts.new((-hx * tp, +hy * tp, +hz)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((vb[k], vb[nk], vt[nk], vt[k]))
    if cap_top:
        bm.faces.new(vt)
    if cap_bot:
        bm.faces.new(list(reversed(vb)))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_top_chamfer_beam(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    chamfer: float = 0.012,
    include_bottom: bool = False,
    cap_ends: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a timber beam or iron anvil face with beveled top long edges."""
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    hx, hy, hz = 0.5 * sx, 0.5 * sy, 0.5 * sz
    ch = min(float(chamfer), 0.35 * min(sx, sy), 0.45 * sz)

    bm = bmesh.new()
    if sx >= sy:
        p_prof = [
            (-hy, -hz),
            (+hy, -hz),
            (+hy, +hz - ch),
            (+(hy - ch), +hz),
            (-(hy - ch), +hz),
            (-hy, +hz - ch),
        ]
        neg_loop = [bm.verts.new((-hx, py, pz)) for py, pz in p_prof]
        pos_loop = [bm.verts.new((+hx, py, pz)) for py, pz in p_prof]
        bot_k = 0
    else:
        p_prof = [
            (-hx, -hz),
            (-hx, +hz - ch),
            (-(hx - ch), +hz),
            (+(hx - ch), +hz),
            (+hx, +hz - ch),
            (+hx, -hz),
        ]
        neg_loop = [bm.verts.new((px, -hy, pz)) for px, pz in p_prof]
        pos_loop = [bm.verts.new((px, +hy, pz)) for px, pz in p_prof]
        bot_k = 5

    n_p = len(p_prof)
    for k in range(n_p):
        if not include_bottom and k == bot_k:
            continue
        nk = (k + 1) % n_p
        bm.faces.new((neg_loop[k], pos_loop[k], pos_loop[nk], neg_loop[nk]))
    if cap_ends:
        bm.faces.new(list(reversed(neg_loop)))
        bm.faces.new(pos_loop)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_ashlar_tablet(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_z: float = 0.0,
    batter: float = 0.014,
    include_bottom: bool = False,
    skip_side_idx: Sequence[int] = (),
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a battered Joseon granite ashlar block / paver / slab (8–12 tris)."""
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    hx, hy, hz = 0.5 * sx, 0.5 * sy, 0.5 * sz
    bt = min(float(batter), 0.32 * min(sx, sy))

    bm = bmesh.new()
    vb = [
        bm.verts.new((-hx, -hy, -hz)),
        bm.verts.new((+hx, -hy, -hz)),
        bm.verts.new((+hx, +hy, -hz)),
        bm.verts.new((-hx, +hy, -hz)),
    ]
    vt = [
        bm.verts.new((-(hx - bt), -(hy - bt), +hz)),
        bm.verts.new((+(hx - bt), -(hy - bt), +hz)),
        bm.verts.new((+(hx - bt), +(hy - bt), +hz)),
        bm.verts.new((-(hx - bt), +(hy - bt), +hz)),
    ]
    skip_s = set(skip_side_idx)
    for k in range(4):
        if k in skip_s:
            continue
        nk = (k + 1) % 4
        bm.faces.new((vb[k], vb[nk], vt[nk], vt[k]))
    bm.faces.new(vt)
    if include_bottom:
        bm.faces.new(list(reversed(vb)))

    rot_m = Euler((0.0, 0.0, math.radians(float(rot_z))), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_chamfered_stone_block(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    chamfer: float = 0.020,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a suspended dressed granite ashlar block with top & bottom chamfer tables (28 tris)."""
    hx, hy, hz = 0.5 * float(size[0]), 0.5 * float(size[1]), 0.5 * float(size[2])
    ch = min(float(chamfer), 0.30 * min(hx, hy, hz))

    bm = bmesh.new()
    rings_spec = [
        (hx - ch, hy - ch, -hz),
        (hx, hy, -hz + ch),
        (hx, hy, +hz - ch),
        (hx - ch, hy - ch, +hz),
    ]
    rings = []
    for rx, ry, rz in rings_spec:
        rings.append([
            bm.verts.new((-rx, -ry, rz)),
            bm.verts.new((+rx, -ry, rz)),
            bm.verts.new((+rx, +ry, rz)),
            bm.verts.new((-rx, +ry, rz)),
        ])
    for r_i in range(3):
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((rings[r_i][k], rings[r_i][nk], rings[r_i + 1][nk], rings[r_i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_fractured_granite_mass(
    name: str,
    poly_xy: Sequence[Tuple[float, float]],
    z_range: Tuple[float, float],
    top_inset: float = 0.026,
    chamfer: float = 0.028,
    z_crest_jitter: Optional[Sequence[float]] = None,
    skip_edges: Sequence[int] = (),
    cleft_edges: Sequence[int] = (),
    mat_top: Optional[bpy.types.Material] = None,
    mat_cleft: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Create an irregular polygonal fractured granite rock mass (`다각형 절리 화강암 노두`)
    from a 2D polygon `poly_xy` with angular rock-cleavage faces, top cliff-crest
    bevels, optional per-vertex crest height variation, and darker crevice material slots
    on recessed fracture planes so it reads as hand-mined granite bedrock.
    """
    pts_2d = [Vector((float(p[0]), float(p[1]))) for p in poly_xy]
    n_v = len(pts_2d)
    if n_v < 3:
        raise ValueError("_add_fractured_granite_mass requires >= 3 polygon vertices.")

    area2 = 0.0
    for i in range(n_v):
        p0, p1 = pts_2d[i], pts_2d[(i + 1) % n_v]
        area2 += p0.x * p1.y - p1.x * p0.y
    if area2 < 0.0:
        pts_2d.reverse()

    centroid = sum(pts_2d, Vector((0.0, 0.0))) / float(n_v)
    z0, z1 = float(z_range[0]), float(z_range[1])
    ch = min(float(chamfer), 0.36 * max(0.03, z1 - z0))

    inward_dirs: List[Vector] = []
    for i in range(n_v):
        p_prev = pts_2d[(i - 1) % n_v]
        p_cur = pts_2d[i]
        p_next = pts_2d[(i + 1) % n_v]
        e0 = (p_cur - p_prev).normalized()
        e1 = (p_next - p_cur).normalized()
        n0 = Vector((-e0.y, e0.x))
        n1 = Vector((-e1.y, e1.x))
        bis = n0 + n1
        if bis.length < 1e-4:
            bis = (centroid - p_cur).normalized()
        else:
            bis.normalize()
            denom = max(0.55, bis.dot(n0))
            bis = bis / denom
        inward_dirs.append(bis)

    bm = bmesh.new()
    vb: List[bmesh.types.BMVert] = []
    vm: List[bmesh.types.BMVert] = []
    vt: List[bmesh.types.BMVert] = []

    use_bev = ch > 1e-4
    for i in range(n_v):
        p = pts_2d[i]
        ind = inward_dirs[i]
        zj = float(z_crest_jitter[i]) if (z_crest_jitter and i < len(z_crest_jitter)) else 0.0
        vb.append(bm.verts.new((p.x, p.y, z0)))
        if use_bev:
            pm = p + ind * (float(top_inset) * 0.65)
            pt = p + ind * (float(top_inset) + ch * 0.88)
            vm.append(bm.verts.new((pm.x, pm.y, z1 - ch + zj)))
            vt.append(bm.verts.new((pt.x, pt.y, z1 + zj)))
        else:
            pt = p + ind * float(top_inset)
            vt.append(bm.verts.new((pt.x, pt.y, z1 + zj)))

    skip_set = set(skip_edges)
    cleft_set = set(cleft_edges)
    has_cleft_mat = mat_cleft is not None and mat_top is not None

    for i in range(n_v):
        ni = (i + 1) % n_v
        m_idx = 1 if (has_cleft_mat and (i in cleft_set)) else 0
        if use_bev:
            if i not in skip_set:
                bm.faces.new((vb[i], vb[ni], vm[ni], vm[i])).material_index = m_idx
            bm.faces.new((vm[i], vm[ni], vt[ni], vt[i])).material_index = m_idx
        else:
            if i not in skip_set:
                bm.faces.new((vb[i], vb[ni], vt[ni], vt[i])).material_index = m_idx

    f_top = bm.faces.new(vt)
    f_top.material_index = 0
    bmesh.ops.triangulate(bm, faces=[f_top])

    mats = [m for m in (mat_top, mat_cleft) if m is not None]
    return C.create_mesh_obj(name, bm, material=mats if mats else None)


def _add_clean_disc_cyl(
    name: str,
    r_bot: float,
    r_top: float,
    height: float,
    segs: int,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_top: bool = True,
    cap_bot: bool = True,
    smooth_side: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a crisp cylinder/wheel/drum with optional selective end-capping."""
    bm = bmesh.new()
    n_s = max(5, int(segs))
    hz = 0.5 * float(height)
    rb = [
        bm.verts.new((r_bot * math.cos(2 * math.pi * i / n_s), r_bot * math.sin(2 * math.pi * i / n_s), -hz))
        for i in range(n_s)
    ]
    rt = [
        bm.verts.new((r_top * math.cos(2 * math.pi * i / n_s), r_top * math.sin(2 * math.pi * i / n_s), +hz))
        for i in range(n_s)
    ]
    for i in range(n_s):
        ni = (i + 1) % n_s
        bm.faces.new((rb[i], rb[ni], rt[ni], rt[i]))
    if cap_top:
        bm.faces.new(rt)
    if cap_bot:
        bm.faces.new(list(reversed(rb)))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    if smooth_side:
        for p in obj.data.polygons:
            if len(p.vertices) <= 4:
                p.use_smooth = True
    return obj


def _add_open_rope_coil(
    name: str,
    center: Tuple[float, float, float],
    r_major: float = 0.078,
    r_tube: float = 0.022,
    segs_ring: int = 8,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create an authentic hollow coiled hemp rope ring on the grey granite terrace (32 tris)."""
    bm = bmesh.new()
    tube_prof = [
        (-r_tube, 0.006),
        (0.0, r_tube * 1.45),
        (+r_tube, 0.006),
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    for i in range(segs_ring):
        ang = (2.0 * math.pi * i) / float(segs_ring)
        ca, sa = math.cos(ang), math.sin(ang)
        loop = []
        for dr, dz in tube_prof:
            rr = r_major + dr
            loop.append(bm.verts.new((rr * ca, rr * sa, dz)))
        rings.append(loop)

    for i in range(segs_ring):
        ni = (i + 1) % segs_ring
        a, b = rings[i], rings[ni]
        bm.faces.new((a[0], b[0], b[1], a[1]))
        bm.faces.new((a[1], b[1], b[2], a[2]))

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_rope_segment(
    name: str,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float = 0.014,
    sides: int = 5,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a taut 5-sided smooth-shaded hemp rope cylinder (10 tris)."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = max(0.005, diff.length)
    mid = 0.5 * (v0 + v1)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=False,
        segments=max(4, int(sides)),
        radius1=float(radius),
        radius2=float(radius),
        depth=length,
    )
    rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ rot_q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def _add_ore_nugget(
    name: str,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float] = (0.055, 0.048, 0.042),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    seed: int = 0,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a craggy angular 8-face fractured hematite ore boulder / coal chunk (8 tris)."""
    bm = bmesh.new()
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    n_eq = 4
    eq_verts = []
    for i in range(n_eq):
        ang = (2.0 * math.pi * i) / float(n_eq) + 0.28 * ((seed + i) % 3)
        jit = 0.88 + 0.28 * (((seed * 7 + i * 13) % 5) / 4.0)
        z_jit = rz * 0.22 * (((seed + i * 3) % 3) - 1)
        eq_verts.append(bm.verts.new((rx * jit * math.cos(ang), ry * jit * math.sin(ang), z_jit)))

    top_v = bm.verts.new((rx * 0.14, -ry * 0.10, rz))
    bot_v = bm.verts.new((-rx * 0.10, ry * 0.12, -rz * 0.80))

    for i in range(n_eq):
        ni = (i + 1) % n_eq
        bm.faces.new((eq_verts[i], eq_verts[ni], top_v))
        bm.faces.new((eq_verts[ni], eq_verts[i], bot_v))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_grooved_pulley(
    name: str,
    center: Tuple[float, float, float],
    radius: float = 0.068,
    thickness: float = 0.044,
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    segs: int = 6,
    mat_wood: Optional[bpy.types.Material] = None,
    mat_iron: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a traditional Joseon `거중기` grooved wooden pulley sheave with wrought-iron hub."""
    bm = bmesh.new()
    ht = 0.5 * float(thickness)
    r_out = float(radius)
    r_grv = r_out * 0.72

    prof = [
        (r_out, -ht),
        (r_grv, 0.0),
        (r_out, +ht),
    ]
    rings = []
    for rad, zz in prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((rad * math.cos(th), rad * math.sin(th), zz)))
        rings.append(row)

    c_bot = bm.verts.new((0.0, 0.0, -ht * 1.18))
    c_top = bm.verts.new((0.0, 0.0, +ht * 1.18))
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = 0
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[0][ni], rings[0][i], c_bot)).material_index = 1
        bm.faces.new((rings[-1][i], rings[-1][ni], c_top)).material_index = 1

    base_rot = Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    user_rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ user_rot @ base_rot, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_matbae_giwa_roof(
    name: str,
    width: float,
    depth: float,
    height: float,
    base_z: float,
    center_xy: Tuple[float, float],
    rot_z: float = 0.0,
    rib_count: int = 6,
    mat_tile: Optional[bpy.types.Material] = None,
    mat_ridge: Optional[bpy.types.Material] = None,
    mat_timber: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Create a taut, architectural Korean `맞배지붕` (gabled Giwa roof) with dignified
    gentle concave curvature, crisp raised grey `수키와` tile ribs, `용마루` ridge,
    and `박공판` timber bargeboards (~155 tris).
    """
    bm = bmesh.new()
    hw = 0.5 * float(width)
    hd = 0.5 * float(depth)
    hh = float(height)
    th = 0.048

    u_vals = [-1.0, 0.0, +1.0]
    v_vals = [-1.0, -0.50, 0.0, +0.50, +1.0]
    nx, ny = len(u_vals), len(v_vals)

    def _roof_z(ux: float, vy: float) -> float:
        ay = abs(vy)
        ax = abs(ux)
        slope = hh * ((1.0 - ay) ** 1.12)
        end_lift = 0.016 * (ax ** 2.0) * (0.25 + 0.75 * ay)
        return slope + end_lift

    top_g: List[List[bmesh.types.BMVert]] = []
    bot_g: List[List[bmesh.types.BMVert]] = []
    for vy in v_vals:
        rt, rb = [], []
        for ux in u_vals:
            pz = _roof_z(ux, vy)
            px = ux * hw
            py = vy * hd
            rt.append(bm.verts.new((px, py, pz + th)))
            rb.append(bm.verts.new((px * 0.99, py * 0.985, pz)))
        top_g.append(rt)
        bot_g.append(rb)

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            bm.faces.new((top_g[iy][ix], top_g[iy][ix + 1], top_g[iy + 1][ix + 1], top_g[iy + 1][ix])).material_index = 0
            bm.faces.new((bot_g[iy][ix], bot_g[iy + 1][ix], bot_g[iy + 1][ix + 1], bot_g[iy][ix + 1])).material_index = 2

    for iy_edge, rev in ((0, False), (ny - 1, True)):
        for ix in range(nx - 1):
            a0, a1 = bot_g[iy_edge][ix], bot_g[iy_edge][ix + 1]
            b0, b1 = top_g[iy_edge][ix], top_g[iy_edge][ix + 1]
            quad = (a1, a0, b0, b1) if rev else (a0, a1, b1, b0)
            bm.faces.new(quad).material_index = 1

    for ix_edge, rev in ((0, True), (nx - 1, False)):
        for iy in range(ny - 1):
            a0, a1 = bot_g[iy][ix_edge], bot_g[iy + 1][ix_edge]
            b0, b1 = top_g[iy][ix_edge], top_g[iy + 1][ix_edge]
            quad = (a1, a0, b0, b1) if rev else (a0, a1, b1, b0)
            bm.faces.new(quad).material_index = 2

    for sx in (-1.0, 1.0):
        gx = sx * hw * 0.78
        v_fl = bm.verts.new((gx, -hd * 0.76, 0.0))
        v_bk = bm.verts.new((gx, +hd * 0.76, 0.0))
        v_ap = bm.verts.new((gx, 0.0, _roof_z(0.78, 0.0)))
        tri = (v_fl, v_bk, v_ap) if sx > 0 else (v_bk, v_fl, v_ap)
        bm.faces.new(tri).material_index = 2

    def _add_tile_rib(pts: Sequence[Vector], half_w: float, rib_h: float, mat_idx: int):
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
            v_l = bm.verts.new(pt - side * half_w + Vector((0.0, 0.0, -0.004)))
            v_r = bm.verts.new(pt + side * half_w + Vector((0.0, 0.0, -0.004)))
            v_c = bm.verts.new(pt + Vector((0.0, 0.0, rib_h)))
            loops.append((v_l, v_r, v_c))
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[0], b[0], b[2], a[2])).material_index = mat_idx
            bm.faces.new((a[2], b[2], b[1], a[1])).material_index = mat_idx
        bm.faces.new((loops[0][0], loops[0][2], loops[0][1])).material_index = mat_idx
        bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2])).material_index = mat_idx

    ridge_pts = []
    for k, ux in enumerate((-1.03, -0.50, 0.0, 0.50, 1.03)):
        ux_c = max(-1.0, min(1.0, ux))
        zz = _roof_z(ux_c, 0.0) + th + (0.022 if k in (0, 4) else 0.0)
        ridge_pts.append(Vector((ux * hw, 0.0, zz)))
    _add_tile_rib(ridge_pts, half_w=0.044, rib_h=0.058, mat_idx=1)

    n_ribs = max(4, int(rib_count))
    for r_i in range(n_ribs):
        ux = -0.88 + (1.76 * r_i) / float(n_ribs - 1)
        px = ux * hw
        for sy in (-1.0, 1.0):
            rib_pts = [
                Vector((px, sy * 0.06 * hd, _roof_z(ux, 0.06) + th)),
                Vector((px, sy * 0.52 * hd, _roof_z(ux, 0.52) + th)),
                Vector((px, sy * 1.01 * hd, _roof_z(ux, 1.0) + th - 0.002)),
            ]
            _add_tile_rib(rib_pts, half_w=0.021, rib_h=0.027, mat_idx=1)

    rot_m = Euler((0.0, 0.0, math.radians(float(rot_z))), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation((float(center_xy[0]), float(center_xy[1]), float(base_z))) @ rot_m,
        verts=list(bm.verts),
    )
    obj = C.create_mesh_obj(name, bm, material=[mat_tile, mat_ridge, mat_timber])
    return C.set_smooth_curved(obj, z_thresh=0.95)


def _add_banded_bucket(
    name: str,
    base_pos: Tuple[float, float, float],
    r_bot: float = 0.056,
    r_top: float = 0.070,
    height: float = 0.135,
    mat_wood: Optional[bpy.types.Material] = None,
    mat_hoop: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a warm wooden stave bucket with crisp upper iron hoop band (28 tris)."""
    bm = bmesh.new()
    segs = 6
    prof = [
        (r_bot, 0.0, 0),
        (r_bot + (r_top - r_bot) * 0.74, height * 0.74, 1),
        (r_top, height, 0),
        (r_top * 0.76, height * 0.58, 0),
    ]
    rings = []
    rmats = []
    for rad, zz, midx in prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((rad * math.cos(th), rad * math.sin(th), zz)))
        rings.append(row)
        rmats.append(midx)

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    bm.faces.new(rings[-1]).material_index = 0

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(base_pos)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_hoop])
    C.set_smooth_curved(obj, z_thresh=0.88)
    return obj


# ==============================================================================
# MAIN QUARRY BUILDER — ROUND 2 (`2x2m`, `<= 2500` TRIS, ZERO DECIMATE)
# ==============================================================================

def build_quarry(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, audit, and export the refined Round 2 1592 Joseon Dynasty Granite Quarry & Iron-Ore Mine (`quarry`).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris("quarry")

    # --------------------------------------------------------------------------
    # 1. Color-Separated Joseon PBR Palette (Cool Grey Granite vs Tan Rope vs Dark Hematite)
    # --------------------------------------------------------------------------
    mat_pale_granite = C.get_pbr_material(
        "korean_granite", suffix="cool_light",
        hex="#C0C8D2", metallic=0.03, roughness=0.72, noise_scale=15.0,
        color_var=0.18, bump=0.26, voronoi_mix=0.42,
    )
    mat_mid_granite = C.get_pbr_material(
        "korean_granite", suffix="cool_mid",
        hex="#8E97A3", metallic=0.04, roughness=0.78, noise_scale=16.0,
        color_var=0.22, bump=0.28, voronoi_mix=0.45,
    )
    mat_cleft_granite = C.get_pbr_material(
        "dark_granite", suffix="cool_cleft",
        hex="#4E555F", metallic=0.05, roughness=0.84, noise_scale=17.0,
        color_var=0.24, bump=0.32, voronoi_mix=0.48,
    )
    mat_pit_abyss = C.get_pbr_material(
        "dark_granite", suffix="pit_abyss",
        hex="#202328", metallic=0.06, roughness=0.90, noise_scale=18.0,
        color_var=0.20, bump=0.30, voronoi_mix=0.45,
    )

    mat_hematite_rust = C.get_pbr_material(
        "iron_ore", suffix="deep_hematite",
        hex="#5D271F", metallic=0.48, roughness=0.48, noise_scale=18.0,
        color_var=0.26, bump=0.30, voronoi_mix=0.52,
    )
    mat_hematite_metal = C.get_pbr_material(
        "iron_ore", suffix="charcoal_ore",
        hex="#362423", metallic=0.64, roughness=0.42, noise_scale=20.0,
        color_var=0.24, bump=0.28, voronoi_mix=0.50,
    )

    mat_yard_loam = C.get_pbr_material(
        "ochre_mud", suffix="quarry_loam",
        hex="#94836E", roughness=0.88, color_var=0.20, bump=0.24,
    )

    mat_pine = C.get_pbr_material(
        "red_pine_timber", suffix="seasoned",
        hex="#855838", roughness=0.64, color_var=0.20, bump=0.22,
    )
    mat_dark_pine = C.get_pbr_material(
        "red_pine_timber", suffix="weathered",
        hex="#603D26", roughness=0.68, color_var=0.20, bump=0.24,
    )

    mat_hemp_rope = C.get_pbr_material(
        "straw_sack", suffix="flax_rope",
        hex="#CC9B50", roughness=0.76, color_var=0.18, bump=0.24,
    )

    mat_giwa = C.get_pbr_material(
        "giwa_tile", suffix="charcoal",
        hex="#2E353E", metallic=0.08, roughness=0.46, color_var=0.18,
    )
    mat_giwa_ridge = C.get_pbr_material(
        "giwa_ridge", suffix="sharp_grey",
        hex="#687382", metallic=0.10, roughness=0.48, color_var=0.16,
    )

    mat_wrought_iron = C.get_pbr_material(
        "weathered_iron", suffix="wrought_bright",
        hex="#757E8B", metallic=0.92, roughness=0.27, color_var=0.16,
    )
    mat_cast_iron = C.get_pbr_material(
        "cast_iron", suffix="dark_hardware",
        hex="#3E434B", metallic=0.84, roughness=0.42, color_var=0.18,
    )

    mat_charcoal = C.get_pbr_material(
        "ash_charcoal", suffix="coal",
        hex="#1A1A1C", roughness=0.92,
    )
    mat_ember_crimson = C.get_pbr_material(
        "ember_coal", suffix="crimson",
        hex="#CC2B0A", roughness=0.38,
        emission_hex="#DF340C", emission_strength=1.9,
    )
    mat_ember_amber = C.get_pbr_material(
        "ember_coal", suffix="amber_hot",
        hex="#F58214", roughness=0.30,
        emission_hex="#FF941C", emission_strength=2.6,
    )

    parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 2. 2x2m Dressed Cool-Grey Granite Ashlar Foundation (`장대석 기단`) & Timber Curb
    # --------------------------------------------------------------------------
    # Deep dark pit bedrock seal at exact z = 0.000..0.022 (side walls hidden inside plinth = 4 tris)
    parts.append(_add_ashlar_tablet(
        "foundation_pit_seal",
        size=(1.88, 1.88, 0.022),
        center=(0.0, 0.0, 0.011),
        batter=0.0,
        include_bottom=True,
        skip_side_idx=(0, 1, 2, 3),
        material=mat_pit_abyss,
    ))

    plinth_h = 0.136
    q_size = 0.23
    q_pos = 0.985 - 0.5 * q_size

    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            parts.append(_add_ashlar_tablet(
                f"plinth_quoin_{ix}_{iy}",
                size=(q_size, q_size, plinth_h),
                center=(sx * q_pos, sy * q_pos, 0.5 * plinth_h),
                batter=0.016,
                include_bottom=True,
                material=mat_pale_granite,
            ))

    # Side indices in _add_ashlar_tablet: 0=-Y, 1=+X, 2=+Y, 3=-X (skip hidden inner side!)
    side_centers = (-0.502, 0.0, +0.502)
    blk_len = 0.494
    blk_thk = 0.21
    edge_off = 0.980 - 0.5 * blk_thk
    for idx, sc in enumerate(side_centers):
        m_stone = mat_mid_granite if (idx == 1) else mat_pale_granite
        for sy, inner_k in ((-1.0, 2), (+1.0, 0)):
            parts.append(_add_ashlar_tablet(
                f"plinth_x_{sy:+.0f}_{idx}",
                size=(blk_len, blk_thk, plinth_h),
                center=(sc, sy * edge_off, 0.5 * plinth_h),
                batter=0.015,
                include_bottom=False,
                skip_side_idx=(inner_k,),
                material=m_stone,
            ))
        for sx, inner_k in ((-1.0, 1), (+1.0, 3)):
            parts.append(_add_ashlar_tablet(
                f"plinth_y_{sx:+.0f}_{idx}",
                size=(blk_thk, blk_len, plinth_h),
                center=(sx * edge_off, sc, 0.5 * plinth_h),
                batter=0.015,
                include_bottom=False,
                skip_side_idx=(inner_k,),
                material=m_stone,
            ))

    # Seasoned pine retaining curb frame (`목재 테두리 보`)
    curb_z = 0.156
    curb_h = 0.048
    curb_w = 0.074
    curb_pos = 0.905
    for sy in (-1.0, 1.0):
        parts.append(_add_prism_beam(
            f"timber_curb_x_{sy:+.0f}",
            size=(1.884, curb_w, curb_h),
            center=(0.0, sy * curb_pos, curb_z),
            top_taper=0.08,
            cap_bot=False,
            material=mat_pine,
        ))
    for sx in (-1.0, 1.0):
        parts.append(_add_prism_beam(
            f"timber_curb_y_{sx:+.0f}",
            size=(curb_w, 1.736, curb_h),
            center=(sx * curb_pos, 0.0, curb_z),
            top_taper=0.08,
            cap_bot=False,
            material=mat_pine,
        ))

    # --------------------------------------------------------------------------
    # 3. Lower Workyard Loam, Cool-Grey Flagstones & Deep Dark Excavated Chasm
    # --------------------------------------------------------------------------
    parts.append(_add_fractured_granite_mass(
        "yard_south_apron",
        poly_xy=[
            (-0.74, -0.88),
            (0.88, -0.88),
            (0.88, -0.15),
            (0.20, -0.15),
            (0.06, -0.19),
            (-0.18, -0.16),
            (-0.34, -0.23),
            (-0.74, -0.48),
        ],
        z_range=(0.020, 0.162),
        top_inset=0.0,
        chamfer=0.0,
        skip_edges=(0, 1, 2, 7),
        cleft_edges=(3, 4, 5, 6),
        mat_top=mat_yard_loam,
        mat_cleft=mat_pit_abyss,
    ))
    parts.append(_add_fractured_granite_mass(
        "yard_east_apron",
        poly_xy=[
            (0.20, -0.16),
            (0.88, -0.16),
            (0.88, 0.88),
            (0.25, 0.88),
            (0.24, 0.36),
            (0.18, 0.20),
            (0.22, 0.02),
        ],
        z_range=(0.020, 0.162),
        top_inset=0.0,
        chamfer=0.0,
        skip_edges=(0, 1, 2, 3),
        cleft_edges=(4, 5, 6),
        mat_top=mat_yard_loam,
        mat_cleft=mat_pit_abyss,
    ))

    # Cool light-grey dressed granite flagstones (`박석`) across the workyard
    flagstones = [
        (-0.15, -0.62, 0.26, 0.21, 6.0, mat_pale_granite),
        (0.44, -0.70, 0.26, 0.20, 4.0, mat_pale_granite),
        (0.69, -0.64, 0.24, 0.21, -5.0, mat_mid_granite),
        (0.46, -0.42, 0.26, 0.21, -10.0, mat_pale_granite),
        (0.71, -0.34, 0.24, 0.20, 12.0, mat_pale_granite),
        (0.46, -0.13, 0.26, 0.21, 5.0, mat_mid_granite),
        (0.54, 0.16, 0.29, 0.25, 3.0, mat_mid_granite),
    ]
    for f_i, (fx, fy, fw, fd, frot, fmat) in enumerate(flagstones):
        parts.append(_add_ashlar_tablet(
            f"flagstone_{f_i}",
            size=(fw, fd, 0.020),
            center=(fx, fy, 0.168),
            rot_z=frot,
            batter=0.008,
            include_bottom=False,
            material=fmat,
        ))

    # --------------------------------------------------------------------------
    # 4. Angular Fractured Granite Outcrop (`다면 절리 화강암 노두`) & Dark Pit Strata
    # --------------------------------------------------------------------------
    # ALL inner pit-facing cliff walls (`edges 2, 3, 4, 5`) are shaded in dark cool cleft granite
    # so the bright suspended granite block stands out cleanly against a dark excavated pit!
    parts.append(_add_fractured_granite_mass(
        "massif_west_crane_deck",
        poly_xy=[
            (-0.84, -0.48),
            (-0.54, -0.52),
            (-0.35, -0.38),
            (-0.39, -0.10),
            (-0.35, +0.16),
            (-0.39, +0.44),
            (-0.33, +0.76),
            (-0.58, +0.83),
            (-0.83, +0.72),
            (-0.79, +0.18),
            (-0.86, -0.14),
        ],
        z_range=(0.020, 0.565),
        top_inset=0.024,
        chamfer=0.028,
        cleft_edges=(2, 3, 4, 5, 8, 9),
        mat_top=mat_pale_granite,
        mat_cleft=mat_cleft_granite,
    ))

    # Watertight Outer West & Northwest Fractured Rock Buttresses (SW 225° & NW 315° views)
    parts.append(_add_fractured_granite_mass(
        "massif_outer_spur_sw",
        poly_xy=[
            (-0.90, -0.50),
            (-0.72, -0.53),
            (-0.74, -0.16),
            (-0.82, +0.06),
            (-0.90, -0.08),
        ],
        z_range=(0.14, 0.43),
        top_inset=0.020,
        chamfer=0.024,
        z_crest_jitter=(0.0, 0.012, -0.010, 0.015, -0.008),
        skip_edges=(1,),
        cleft_edges=(2, 3, 4),
        mat_top=mat_mid_granite,
        mat_cleft=mat_cleft_granite,
    ))
    parts.append(_add_fractured_granite_mass(
        "massif_outer_spur_w_mid",
        poly_xy=[
            (-0.90, +0.02),
            (-0.74, +0.08),
            (-0.73, +0.47),
            (-0.83, +0.58),
            (-0.90, +0.44),
        ],
        z_range=(0.14, 0.50),
        top_inset=0.022,
        chamfer=0.024,
        z_crest_jitter=(-0.010, 0.008, 0.014, -0.012, 0.006),
        skip_edges=(1,),
        cleft_edges=(0, 3),
        mat_top=mat_pale_granite,
        mat_cleft=mat_cleft_granite,
    ))
    parts.append(_add_fractured_granite_mass(
        "massif_outer_spur_nw_corner",
        poly_xy=[
            (-0.90, +0.49),
            (-0.72, +0.46),
            (-0.56, +0.74),
            (-0.63, +0.89),
            (-0.88, +0.89),
        ],
        z_range=(0.14, 0.46),
        top_inset=0.022,
        chamfer=0.024,
        z_crest_jitter=(0.010, -0.008, 0.012, 0.0, -0.010),
        skip_edges=(1,),
        cleft_edges=(0, 2, 3),
        mat_top=mat_mid_granite,
        mat_cleft=mat_cleft_granite,
    ))
    parts.append(_add_fractured_granite_mass(
        "massif_outer_ledge_n_back",
        poly_xy=[
            (-0.65, +0.72),
            (-0.22, +0.69),
            (-0.18, +0.89),
            (-0.62, +0.89),
        ],
        z_range=(0.14, 0.39),
        top_inset=0.020,
        chamfer=0.022,
        z_crest_jitter=(-0.008, 0.010, 0.006, -0.010),
        skip_edges=(0,),
        cleft_edges=(1, 2, 3),
        mat_top=mat_mid_granite,
        mat_cleft=mat_cleft_granite,
    ))

    # North Stepped Quarry Benches (pit-facing cliffs shaded dark cleft grey!)
    parts.append(_add_fractured_granite_mass(
        "massif_north_high_bench",
        poly_xy=[
            (-0.36, +0.43),
            (-0.16, +0.41),
            (+0.04, +0.47),
            (+0.06, +0.78),
            (-0.08, +0.88),
            (-0.35, +0.84),
        ],
        z_range=(0.020, 0.535),
        top_inset=0.022,
        chamfer=0.026,
        skip_edges=(5,),
        cleft_edges=(0, 1, 2, 3),
        mat_top=mat_pale_granite,
        mat_cleft=mat_cleft_granite,
    ))
    parts.append(_add_fractured_granite_mass(
        "massif_north_mid_bench",
        poly_xy=[
            (+0.02, +0.45),
            (+0.22, +0.42),
            (+0.29, +0.58),
            (+0.27, +0.88),
            (+0.02, +0.87),
        ],
        z_range=(0.020, 0.375),
        top_inset=0.020,
        chamfer=0.024,
        skip_edges=(4,),
        cleft_edges=(0, 1),
        mat_top=mat_mid_granite,
        mat_cleft=mat_cleft_granite,
    ))

    # Recessed Chiseled Pit Cliff Steps & Dark Hematite Lower Pit Strata
    parts.append(_add_fractured_granite_mass(
        "pit_cliff_step_sw",
        poly_xy=[
            (-0.39, -0.36),
            (-0.26, -0.28),
            (-0.29, -0.06),
            (-0.39, -0.02),
        ],
        z_range=(0.020, 0.27),
        top_inset=0.018,
        chamfer=0.020,
        skip_edges=(3,),
        cleft_edges=(0, 1, 2),
        mat_top=mat_cleft_granite,
        mat_cleft=mat_pit_abyss,
    ))
    parts.append(_add_fractured_granite_mass(
        "pit_cliff_step_nw_dark",
        poly_xy=[
            (-0.38, +0.20),
            (-0.27, +0.28),
            (-0.15, +0.37),
            (-0.16, +0.45),
            (-0.37, +0.45),
        ],
        z_range=(0.020, 0.25),
        top_inset=0.018,
        chamfer=0.020,
        skip_edges=(3, 4),
        cleft_edges=(0, 1, 2),
        mat_top=mat_cleft_granite,
        mat_cleft=mat_pit_abyss,
    ))
    parts.append(_add_fractured_granite_mass(
        "pit_cliff_step_ne_shelf",
        poly_xy=[
            (-0.14, +0.36),
            (+0.17, +0.33),
            (+0.24, +0.44),
            (-0.12, +0.46),
        ],
        z_range=(0.020, 0.19),
        top_inset=0.018,
        chamfer=0.018,
        skip_edges=(2, 3),
        cleft_edges=(0, 1),
        mat_top=mat_cleft_granite,
        mat_cleft=mat_pit_abyss,
    ))

    # Exposed Dark Rust-Red & Metallic Charcoal Hematite Iron-Ore Strata Shelves (`적철석 하부 암맥층`)
    parts.append(_add_fractured_granite_mass(
        "pit_hematite_strata_west",
        poly_xy=[
            (-0.38, -0.10),
            (-0.25, -0.04),
            (-0.23, +0.16),
            (-0.28, +0.28),
            (-0.38, +0.25),
        ],
        z_range=(0.020, 0.155),
        top_inset=0.016,
        chamfer=0.018,
        z_crest_jitter=(0.0, 0.012, -0.010, 0.008, 0.0),
        skip_edges=(4,),
        cleft_edges=(1, 2),
        mat_top=mat_hematite_rust,
        mat_cleft=mat_hematite_metal,
    ))
    parts.append(_add_fractured_granite_mass(
        "pit_hematite_strata_east",
        poly_xy=[
            (+0.07, +0.24),
            (+0.20, +0.19),
            (+0.22, -0.08),
            (+0.12, -0.13),
            (+0.11, +0.06),
        ],
        z_range=(0.020, 0.110),
        top_inset=0.015,
        chamfer=0.016,
        skip_edges=(1,),
        cleft_edges=(3, 4),
        mat_top=mat_hematite_metal,
        mat_cleft=mat_hematite_rust,
    ))

    # Craggy fractured hematite veins & dark ore boulders inside the deep pit chasm
    pit_vein_chunks = [
        ((-0.25, +0.08, 0.16), (0.070, 0.100, 0.075), (16, 24, -18), 1, mat_hematite_rust),
        ((-0.03, +0.34, 0.10), (0.100, 0.065, 0.068), (18, -14, 22), 2, mat_hematite_rust),
        ((-0.14, -0.13, 0.070), (0.092, 0.058, 0.052), (22, 10, -28), 3, mat_hematite_metal),
        ((-0.09, +0.05, 0.044), (0.072, 0.058, 0.036), (12, -18, 25), 4, mat_hematite_rust),
        ((+0.03, -0.03, 0.044), (0.065, 0.052, 0.034), (-14, 20, -32), 5, mat_hematite_metal),
    ]
    for pv_i, (vc, vrad, vrot, vseed, vmat) in enumerate(pit_vein_chunks):
        parts.append(_add_ore_nugget(f"pit_ore_chunk_{pv_i}", vc, vrad, vrot, vseed, vmat))

    # Southwest Corner Fractured Granite Pier & 5 Cool-Grey Cut Stone Stairs (`돌계단`)
    parts.append(_add_fractured_granite_mass(
        "granite_corner_sw_pier",
        poly_xy=[
            (-0.90, -0.89),
            (-0.65, -0.89),
            (-0.65, -0.52),
            (-0.78, -0.49),
            (-0.90, -0.55),
        ],
        z_range=(0.13, 0.51),
        top_inset=0.016,
        chamfer=0.022,
        skip_edges=(2, 3),
        cleft_edges=(1, 4),
        mat_top=mat_pale_granite,
        mat_cleft=mat_mid_granite,
    ))
    for s_i in range(5):
        sx = -0.61 + s_i * 0.082
        top_z = 0.50 - s_i * 0.068
        sh = max(0.06, top_z - 0.15)
        parts.append(_add_ashlar_tablet(
            f"quarry_stair_{s_i}",
            size=(0.092, 0.30, sh),
            center=(sx, -0.72, 0.15 + 0.5 * sh),
            batter=0.009,
            include_bottom=False,
            material=mat_pale_granite if (s_i % 2 == 0) else mat_mid_granite,
        ))
    parts.append(_add_fractured_granite_mass(
        "stair_cheek_curb",
        poly_xy=[
            (-0.67, -0.58),
            (-0.31, -0.58),
            (-0.33, -0.48),
            (-0.67, -0.49),
        ],
        z_range=(0.15, 0.41),
        top_inset=0.014,
        chamfer=0.018,
        skip_edges=(2, 3),
        cleft_edges=(0,),
        mat_top=mat_mid_granite,
        mat_cleft=mat_cleft_granite,
    ))

    # Stacks of Freshly Split Cool-Grey Granite Slabs (`채석 화강암 판석 더미`)
    slab_stacks = [
        ((-0.78, -0.70, 0.51), [
            (0.19, 0.23, 0.056, 4.0, mat_mid_granite),
            (0.17, 0.20, 0.052, -7.0, mat_pale_granite),
        ]),
        ((-0.16, 0.67, 0.535), [
            (0.24, 0.22, 0.058, -5.0, mat_pale_granite),
            (0.21, 0.19, 0.054, 8.0, mat_mid_granite),
        ]),
    ]
    for st_i, ((bx, by, bz), slabs) in enumerate(slab_stacks):
        cur_z = bz
        for sl_i, (sw, sd, sh, srot, smat) in enumerate(slabs):
            parts.append(_add_ashlar_tablet(
                f"slab_stack_{st_i}_{sl_i}",
                size=(sw, sd, sh),
                center=(bx, by, cur_z + 0.5 * sh),
                rot_z=srot,
                batter=0.009,
                include_bottom=False,
                material=smat,
            ))
            cur_z += sh

    # --------------------------------------------------------------------------
    # 5. Jeong Yak-yong High-Boom `거중기 / 녹로` Crane & Mid-Air Suspended Granite Block
    # --------------------------------------------------------------------------
    # Positioned at (-0.61, +0.08) with yaw = +9° so the high-pitched boom sweeps diagonally
    # UP AND RIGHT across NE VIEW (45°) (minimizing foreshortening and opening up the stay-rope
    # triangle!) and suspends the cool-grey stone block directly over the dark center of the pit!
    crane_base = Vector((-0.61, 0.08, 0.565))
    crane_yaw_deg = 9.0
    crane_rot = Euler((0.0, 0.0, math.radians(crane_yaw_deg)), "XYZ").to_matrix()

    def _c_pt(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        p = crane_base + crane_rot @ Vector((lx, ly, lz))
        return (p.x, p.y, p.z)

    def _add_crane_strut(
        sname: str,
        p0_loc: Tuple[float, float, float],
        p1_loc: Tuple[float, float, float],
        thickness: Tuple[float, float] = (0.056, 0.056),
        cap_ends: bool = True,
        mat: Optional[bpy.types.Material] = None,
    ) -> bpy.types.Object:
        w0 = Vector(_c_pt(*p0_loc))
        w1 = Vector(_c_pt(*p1_loc))
        diff = w1 - w0
        slen = max(0.02, diff.length)
        mid = 0.5 * (w0 + w1)
        rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
        eul = rot_q.to_euler("XYZ")
        return _add_prism_beam(
            sname,
            size=(thickness[0], thickness[1], slen),
            center=(mid.x, mid.y, mid.z),
            rot_deg=(math.degrees(eul.x), math.degrees(eul.y), math.degrees(eul.z)),
            top_taper=0.05,
            cap_top=cap_ends,
            cap_bot=cap_ends,
            material=mat or mat_pine,
        )

    # Mortised base sill frame (`하부 받침목`)
    for side_i, sy in enumerate((-0.22, +0.22)):
        parts.append(_add_crane_strut(
            f"crane_sill_long_{side_i}", (-0.23, sy, 0.030), (+0.23, sy, 0.030), (0.064, 0.060), True, mat_dark_pine,
        ))
    for cross_i, sx in enumerate((-0.19, +0.19)):
        parts.append(_add_crane_strut(
            f"crane_sill_cross_{cross_i}", (sx, -0.25, 0.032), (sx, +0.25, 0.032), (0.058, 0.058), True, mat_pine,
        ))

    # 4 Battered A-Frame Derrick Posts (`거중기 본체 기둥`, crown at `lz = 0.74 -> z = 1.305`)
    aframe_top_lz = 0.74
    for side_i, sy in enumerate((-1.0, +1.0)):
        y_bot = sy * 0.21
        y_top = sy * 0.14
        parts.append(_add_crane_strut(
            f"crane_leg_rear_{side_i}", (-0.19, y_bot, 0.035), (-0.03, y_top, aframe_top_lz), (0.058, 0.058), False, mat_pine,
        ))
        parts.append(_add_crane_strut(
            f"crane_leg_front_{side_i}", (+0.17, y_bot, 0.035), (+0.03, y_top, aframe_top_lz), (0.058, 0.058), False, mat_pine,
        ))
        parts.append(_add_crane_strut(
            f"crane_brace_{side_i}", (-0.16, y_bot * 0.94, 0.16), (+0.10, y_top * 1.12, 0.49), (0.040, 0.040), False, mat_dark_pine,
        ))

    for tb_i, sx in enumerate((-0.036, +0.036)):
        parts.append(_add_crane_strut(
            f"crane_top_beam_{tb_i}", (sx, -0.20, aframe_top_lz), (sx, +0.20, aframe_top_lz), (0.062, 0.054), True, mat_dark_pine,
        ))
    parts.append(_add_crane_strut(
        "crane_crown_iron", (0.0, -0.095, aframe_top_lz + 0.005), (0.0, +0.095, aframe_top_lz + 0.005), (0.105, 0.070), True, mat_wrought_iron,
    ))

    crown_pulley_pos = _c_pt(0.02, 0.0, aframe_top_lz - 0.075)
    parts.append(_add_grooved_pulley(
        "crane_crown_pulley",
        center=crown_pulley_pos,
        radius=0.074,
        thickness=0.056,
        rot_deg=(0.0, 0.0, crane_yaw_deg),
        segs=6,
        mat_wood=mat_pine,
        mat_iron=mat_wrought_iron,
    ))

    # Horizontal Wooden Winch Drum (`녹로 권양기 실패`) with Golden-Tan Hemp Rope Winding
    drum_c = _c_pt(-0.07, 0.0, 0.240)
    parts.append(_add_crane_strut(
        "winch_axle", (-0.07, -0.28, 0.240), (-0.07, +0.28, 0.240), (0.034, 0.034), True, mat_wrought_iron,
    ))
    parts.append(_add_clean_disc_cyl(
        "winch_rope_barrel",
        r_bot=0.102,
        r_top=0.102,
        height=0.30,
        segs=8,
        center=drum_c,
        rot_deg=(90.0, 0.0, crane_yaw_deg),
        cap_top=False,
        cap_bot=False,
        material=mat_hemp_rope,
    ))
    for fl_i, ly in enumerate((-0.160, +0.160)):
        parts.append(_add_clean_disc_cyl(
            f"winch_flange_{fl_i}",
            r_bot=0.146,
            r_top=0.146,
            height=0.028,
            segs=8,
            center=_c_pt(-0.07, ly, 0.240),
            rot_deg=(90.0, 0.0, crane_yaw_deg),
            material=mat_dark_pine,
        ))
    for sp_i, ang_d in enumerate((28.0, 118.0)):
        ar = math.radians(ang_d)
        dx, dz = 0.182 * math.cos(ar), 0.182 * math.sin(ar)
        parts.append(_add_crane_strut(
            f"winch_spoke_{sp_i}",
            (-0.07 - dx, -0.210, 0.240 - dz),
            (-0.07 + dx, -0.210, 0.240 + dz),
            (0.026, 0.026),
            True,
            mat_pine,
        ))

    # Commanding High-Pitched Twin-Spar Jib Boom (`고각 경사 붐대` -> `lx = +0.58, lz = 1.30`, world `z = 1.865`!)
    # Projects +0.56m ABOVE the A-frame top crossbeam (`lz = 0.74`) at a bold ~42° upward stay angle!
    boom_lx, boom_lz = 0.58, 1.30
    for side_i, sy in enumerate((-1.0, +1.0)):
        parts.append(_add_crane_strut(
            f"crane_boom_spar_{side_i}",
            (0.13, sy * 0.145, 0.05),
            (boom_lx, sy * 0.044, boom_lz),
            (0.054, 0.054),
            False,
            mat_pine,
        ))
    parts.append(_add_crane_strut(
        "crane_boom_tie_0", (0.28, -0.112, 0.46), (0.28, +0.112, 0.46), (0.036, 0.036), False, mat_dark_pine,
    ))
    parts.append(_add_crane_strut(
        "crane_boom_tie_1", (0.43, -0.080, 0.88), (0.43, +0.080, 0.88), (0.036, 0.036), False, mat_dark_pine,
    ))
    parts.append(_add_crane_strut(
        "crane_boom_head_iron", (boom_lx, -0.068, boom_lz), (boom_lx, +0.068, boom_lz), (0.078, 0.078), True, mat_wrought_iron,
    ))
    boom_sheave_pos = _c_pt(boom_lx, 0.0, boom_lz - 0.045)
    parts.append(_add_grooved_pulley(
        "crane_boom_pulley",
        center=boom_sheave_pos,
        radius=0.070,
        thickness=0.048,
        rot_deg=(0.0, 0.0, crane_yaw_deg),
        segs=6,
        mat_wood=mat_pine,
        mat_iron=mat_wrought_iron,
    ))

    # Upward-pitched Hemp Stay Ropes (`당김줄`)
    for side_i, sy in enumerate((-0.125, +0.125)):
        parts.append(_add_rope_segment(
            f"crane_stay_rope_{side_i}",
            _c_pt(-0.01, sy, aframe_top_lz + 0.01),
            _c_pt(boom_lx - 0.01, sy * 0.35, boom_lz + 0.005),
            radius=0.014,
            sides=5,
            material=mat_hemp_rope,
        ))
    parts.append(_add_rope_segment(
        "crane_haul_rope_up",
        _c_pt(-0.05, 0.0, 0.33),
        _c_pt(0.01, 0.0, aframe_top_lz - 0.04),
        radius=0.014,
        sides=5,
        material=mat_hemp_rope,
    ))
    parts.append(_add_rope_segment(
        "crane_haul_rope_out",
        _c_pt(0.03, 0.0, aframe_top_lz - 0.03),
        _c_pt(boom_lx - 0.01, 0.0, boom_lz - 0.02),
        radius=0.014,
        sides=5,
        material=mat_hemp_rope,
    ))

    # Long Vertical Hoist Drop, Movable Pulley (`움직도르래`), Wrought-Iron Scissor Tongs & Suspended Granite Block
    hx, hy, hz_tip = boom_sheave_pos
    lower_pulley_z = 1.33
    for r_i, dy_off in enumerate((-0.026, +0.026)):
        parts.append(_add_rope_segment(
            f"hoist_drop_rope_{r_i}",
            (hx, hy + dy_off, hz_tip - 0.01),
            (hx, hy + dy_off, lower_pulley_z + 0.01),
            radius=0.014,
            sides=5,
            material=mat_hemp_rope,
        ))
    parts.append(_add_grooved_pulley(
        "lower_movable_pulley",
        center=(hx, hy, lower_pulley_z),
        radius=0.062,
        thickness=0.046,
        rot_deg=(0.0, 0.0, crane_yaw_deg),
        segs=5,
        mat_wood=mat_pine,
        mat_iron=mat_wrought_iron,
    ))
    parts.append(_add_prism_beam(
        "lower_pulley_housing",
        size=(0.070, 0.074, 0.112),
        center=(hx, hy, lower_pulley_z - 0.01),
        rot_deg=(0.0, 0.0, crane_yaw_deg),
        top_taper=0.06,
        material=mat_dark_pine,
    ))

    # Suspended Cool Light-Grey Dressed Granite Block (`공중 매달린 화강암 석재` at z = 0.90 over dark pit center!)
    stone_c = (hx, hy, 0.90)
    parts.append(_add_chamfered_stone_block(
        "suspended_granite_block",
        size=(0.29, 0.27, 0.25),
        center=stone_c,
        rot_deg=(2.0, -1.5, crane_yaw_deg - 6.0),
        chamfer=0.020,
        material=mat_pale_granite,
    ))

    # Bright-Edged Wrought-Iron Scissor Stone-Tongs (`돌 집게`)
    tong_pivot = (hx, hy, 1.170)
    parts.append(_add_clean_disc_cyl(
        "tong_pivot_ring",
        r_bot=0.038,
        r_top=0.038,
        height=0.046,
        segs=6,
        center=(hx, hy, 1.200),
        rot_deg=(90.0, 0.0, crane_yaw_deg),
        material=mat_wrought_iron,
    ))
    tong_rot = Euler((0.0, 0.0, math.radians(crane_yaw_deg - 6.0)), "XYZ").to_matrix()
    for side_s in (-1.0, +1.0):
        p_piv = Vector(tong_pivot)
        p_elbow = Vector(stone_c) + tong_rot @ Vector((side_s * 0.170, 0.0, 0.148))
        p_grip = Vector(stone_c) + tong_rot @ Vector((side_s * 0.148, 0.0, 0.010))
        for seg_name, a_pt, b_pt in (
            (f"tong_upper_{side_s:+.0f}", p_piv, p_elbow),
            (f"tong_lower_{side_s:+.0f}", p_elbow, p_grip),
        ):
            d_v = b_pt - a_pt
            m_pt = 0.5 * (a_pt + b_pt)
            e_rot = Vector((0.0, 0.0, 1.0)).rotation_difference(d_v.normalized()).to_euler("XYZ")
            parts.append(_add_prism_beam(
                seg_name,
                size=(0.028, 0.036, d_v.length + 0.015),
                center=(m_pt.x, m_pt.y, m_pt.z),
                rot_deg=(math.degrees(e_rot.x), math.degrees(e_rot.y), math.degrees(e_rot.z)),
                cap_top=False,
                cap_bot=False,
                material=mat_wrought_iron,
            ))
        parts.append(_add_prism_beam(
            f"tong_pad_{side_s:+.0f}",
            size=(0.032, 0.088, 0.068),
            center=(p_grip.x, p_grip.y, p_grip.z),
            rot_deg=(0.0, 0.0, crane_yaw_deg - 6.0),
            material=mat_cast_iron,
        ))

    # --------------------------------------------------------------------------
    # 6. Wrought-Iron Rail Track & Wooden Minecart Heaped with Dark Metallic Hematite Ore
    # --------------------------------------------------------------------------
    track_x = 0.14
    y_track_0, y_track_1 = -0.84, -0.17
    track_len = y_track_1 - y_track_0
    track_mid_y = 0.5 * (y_track_0 + y_track_1)

    n_sleepers = 5
    for sl_i in range(n_sleepers):
        sy = y_track_0 + 0.03 + (track_len - 0.06) * (sl_i / float(n_sleepers - 1))
        parts.append(_add_prism_beam(
            f"rail_sleeper_{sl_i}",
            size=(0.39, 0.058, 0.028),
            center=(track_x, sy, 0.174),
            top_taper=0.08,
            cap_bot=False,
            material=mat_dark_pine,
        ))

    rail_gauge_half = 0.125
    for r_i, sx_off in enumerate((-rail_gauge_half, +rail_gauge_half)):
        parts.append(_add_prism_beam(
            f"iron_rail_{r_i}",
            size=(0.030, track_len, 0.034),
            center=(track_x + sx_off, track_mid_y, 0.201),
            top_taper=0.10,
            cap_bot=False,
            material=mat_wrought_iron,
        ))

    cart_x, cart_y = track_x, -0.52
    wheel_z = 0.270
    for ax_i, wy_off in enumerate((-0.145, +0.145)):
        parts.append(_add_prism_beam(
            f"cart_axle_{ax_i}",
            size=(0.34, 0.026, 0.026),
            center=(cart_x, cart_y + wy_off, wheel_z),
            cap_bot=False,
            material=mat_cast_iron,
        ))
        for side_i, wx_off in enumerate((-rail_gauge_half, +rail_gauge_half)):
            parts.append(_add_clean_disc_cyl(
                f"cart_wheel_{ax_i}_{side_i}",
                r_bot=0.070,
                r_top=0.063,
                height=0.034,
                segs=6,
                center=(cart_x + wx_off, cart_y + wy_off, wheel_z),
                rot_deg=(0.0, 90.0, 0.0),
                material=mat_wrought_iron,
            ))

    for ch_i, wx_off in enumerate((-0.10, +0.10)):
        parts.append(_add_prism_beam(
            f"cart_chassis_{ch_i}",
            size=(0.044, 0.46, 0.038),
            center=(cart_x + wx_off, cart_y, 0.296),
            cap_bot=False,
            material=mat_dark_pine,
        ))

    bm_cart = bmesh.new()
    bw0, bd0 = 0.145, 0.205
    bw1, bd1 = 0.185, 0.245
    iw1, id1 = 0.160, 0.220
    cz0, cz1, cz_in = 0.31, 0.53, 0.475
    v_cb = [
        bm_cart.verts.new((-bw0, -bd0, cz0)),
        bm_cart.verts.new((+bw0, -bd0, cz0)),
        bm_cart.verts.new((+bw0, +bd0, cz0)),
        bm_cart.verts.new((-bw0, +bd0, cz0)),
    ]
    v_ct = [
        bm_cart.verts.new((-bw1, -bd1, cz1)),
        bm_cart.verts.new((+bw1, -bd1, cz1)),
        bm_cart.verts.new((+bw1, +bd1, cz1)),
        bm_cart.verts.new((-bw1, +bd1, cz1)),
    ]
    v_ci = [
        bm_cart.verts.new((-iw1, -id1, cz_in)),
        bm_cart.verts.new((+iw1, -id1, cz_in)),
        bm_cart.verts.new((+iw1, +id1, cz_in)),
        bm_cart.verts.new((-iw1, +id1, cz_in)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm_cart.faces.new((v_cb[k], v_cb[nk], v_ct[nk], v_ct[k])).material_index = 0
        bm_cart.faces.new((v_ct[k], v_ct[nk], v_ci[nk], v_ci[k])).material_index = 0
    bm_cart.faces.new(v_ci).material_index = 1
    bmesh.ops.transform(bm_cart, matrix=Matrix.Translation((cart_x, cart_y, 0.0)), verts=list(bm_cart.verts))
    parts.append(C.create_mesh_obj("cart_hopper_body", bm_cart, material=[mat_pine, mat_hematite_metal]))

    for sx in (-1.0, 1.0):
        for sy_s in (-0.16, +0.16):
            parts.append(_add_prism_beam(
                f"cart_strap_{sx:+.0f}_{sy_s:+.2f}",
                size=(0.022, 0.028, 0.215),
                center=(cart_x + sx * 0.170, cart_y + sy_s, 0.42),
                rot_deg=(0.0, -sx * 10.0, 0.0),
                cap_top=False,
                cap_bot=False,
                material=mat_cast_iron,
            ))
        parts.append(_add_prism_beam(
            f"cart_rim_side_{sx:+.0f}",
            size=(0.034, 0.51, 0.028),
            center=(cart_x + sx * 0.182, cart_y, 0.532),
            cap_bot=False,
            material=mat_dark_pine,
        ))
    for sy in (-1.0, 1.0):
        parts.append(_add_prism_beam(
            f"cart_rim_end_{sy:+.0f}",
            size=(0.39, 0.034, 0.028),
            center=(cart_x, cart_y + sy * 0.242, 0.532),
            cap_bot=False,
            material=mat_dark_pine,
        ))

    cart_ores = [
        ((0.00, 0.00, 0.554), (0.094, 0.100, 0.074), (10, -8, 15), 1, mat_hematite_metal),
        ((-0.08, -0.10, 0.530), (0.076, 0.080, 0.060), (-18, 14, 35), 2, mat_hematite_rust),
        ((+0.08, -0.11, 0.526), (0.072, 0.076, 0.056), (22, -16, -25), 3, mat_hematite_metal),
        ((-0.07, +0.11, 0.530), (0.076, 0.078, 0.060), (-12, -20, 50), 4, mat_hematite_rust),
        ((+0.08, +0.10, 0.528), (0.074, 0.076, 0.058), (15, 18, -40), 5, mat_cleft_granite),
        ((0.00, -0.15, 0.518), (0.070, 0.064, 0.052), (25, 10, 12), 6, mat_hematite_rust),
        ((0.01, +0.15, 0.520), (0.070, 0.066, 0.054), (-14, 24, -18), 7, mat_hematite_metal),
    ]
    for o_i, (off, orad, orot, oseed, omat) in enumerate(cart_ores):
        parts.append(_add_ore_nugget(
            f"cart_ore_{o_i}",
            center=(cart_x + off[0], cart_y + off[1], off[2]),
            radii=orad,
            rot_deg=orot,
            seed=oseed,
            material=omat,
        ))

    # --------------------------------------------------------------------------
    # 7. Taut Korean `맞배지붕` Giwa Blacksmith Canopy, Specular Wrought-Iron Anvil & Multi-Ember Brazier
    # --------------------------------------------------------------------------
    shed_cx, shed_cy = 0.57, 0.59
    shed_w, shed_d = 0.56, 0.46
    shed_z0 = 0.185
    eave_z = 0.78

    parts.append(_add_ashlar_tablet(
        "shed_granite_pad",
        size=(shed_w + 0.06, shed_d + 0.06, 0.034),
        center=(shed_cx, shed_cy, 0.172),
        batter=0.010,
        include_bottom=False,
        material=mat_mid_granite,
    ))

    col_h = eave_z - shed_z0
    for ix, sx in enumerate((-1.0, 1.0)):
        for iy, sy in enumerate((-1.0, 1.0)):
            px = shed_cx + sx * (0.5 * shed_w - 0.035)
            py = shed_cy + sy * (0.5 * shed_d - 0.035)
            parts.append(_add_prism_beam(
                f"shed_col_{ix}_{iy}",
                size=(0.054, 0.054, col_h),
                center=(px, py, shed_z0 + 0.5 * col_h),
                top_taper=0.04,
                cap_top=False,
                cap_bot=False,
                material=mat_pine,
            ))

    for sy in (-1.0, 1.0):
        parts.append(_add_prism_beam(
            f"shed_beam_x_{sy:+.0f}",
            size=(shed_w + 0.08, 0.052, 0.052),
            center=(shed_cx, shed_cy + sy * (0.5 * shed_d - 0.035), eave_z),
            cap_bot=False,
            material=mat_dark_pine,
        ))
    for sx in (-1.0, 1.0):
        parts.append(_add_prism_beam(
            f"shed_beam_y_{sx:+.0f}",
            size=(0.050, shed_d + 0.04, 0.050),
            center=(shed_cx + sx * (0.5 * shed_w - 0.035), shed_cy, eave_z),
            cap_bot=False,
            material=mat_dark_pine,
        ))

    back_y = shed_cy + 0.5 * shed_d - 0.035
    for pl_i in range(4):
        pl_x = shed_cx - 0.165 + pl_i * 0.110
        parts.append(_add_prism_beam(
            f"shed_back_plank_{pl_i}",
            size=(0.104, 0.030, 0.31),
            center=(pl_x, back_y, 0.345),
            cap_top=False,
            cap_bot=False,
            material=mat_pine if (pl_i % 2 == 0) else mat_dark_pine,
        ))
    parts.append(_add_prism_beam(
        "shed_back_rail",
        size=(shed_w - 0.04, 0.046, 0.034),
        center=(shed_cx, back_y, 0.51),
        cap_bot=False,
        material=mat_dark_pine,
    ))
    east_x = shed_cx + 0.5 * shed_w - 0.04
    parts.append(_add_prism_beam(
        "shed_east_bench",
        size=(0.095, shed_d - 0.08, 0.032),
        center=(east_x - 0.02, shed_cy, 0.45),
        cap_bot=False,
        material=mat_pine,
    ))

    parts.append(_add_matbae_giwa_roof(
        "shed_matbae_giwa_roof",
        width=0.72,
        depth=0.64,
        height=0.23,
        base_z=eave_z + 0.015,
        center_xy=(shed_cx, shed_cy),
        rot_z=0.0,
        rib_count=6,
        mat_tile=mat_giwa,
        mat_ridge=mat_giwa_ridge,
        mat_timber=mat_dark_pine,
    ))

    # Blacksmith Oak Stump & Bright Specular Wrought-Iron Anvil (`모루`)
    anv_x, anv_y = shed_cx - 0.06, shed_cy - 0.08
    parts.append(_add_clean_disc_cyl(
        "anvil_oak_stump",
        r_bot=0.095,
        r_top=0.088,
        height=0.185,
        segs=7,
        center=(anv_x, anv_y, 0.282),
        cap_bot=False,
        material=mat_dark_pine,
    ))
    parts.append(_add_ashlar_tablet(
        "anvil_base",
        size=(0.185, 0.120, 0.048),
        center=(anv_x, anv_y, 0.398),
        batter=0.016,
        material=mat_cast_iron,
    ))
    parts.append(_add_top_chamfer_beam(
        "anvil_polished_face",
        size=(0.225, 0.098, 0.082),
        center=(anv_x + 0.012, anv_y, 0.460),
        chamfer=0.009,
        include_bottom=True,
        material=mat_wrought_iron,
    ))
    parts.append(_add_clean_disc_cyl(
        "anvil_polished_horn",
        r_bot=0.040,
        r_top=0.010,
        height=0.130,
        segs=6,
        center=(anv_x - 0.150, anv_y, 0.468),
        rot_deg=(0.0, -90.0, 0.0),
        cap_bot=False,
        material=mat_wrought_iron,
    ))

    # Multi-Tone Charcoal & Crimson/Amber Forge Brazier (`화로`)
    brz_x, brz_y = 0.56, 0.14
    parts.append(_add_clean_disc_cyl(
        "brazier_bowl",
        r_bot=0.078,
        r_top=0.122,
        height=0.105,
        segs=8,
        center=(brz_x, brz_y, 0.285),
        material=mat_cast_iron,
    ))
    for leg_i in range(3):
        la = math.radians(30.0 + 120.0 * leg_i)
        lx = brz_x + 0.074 * math.cos(la)
        ly = brz_y + 0.074 * math.sin(la)
        parts.append(_add_prism_beam(
            f"brazier_leg_{leg_i}",
            size=(0.024, 0.024, 0.095),
            center=(lx, ly, 0.215),
            rot_deg=(12.0 * math.sin(la), -12.0 * math.cos(la), 0.0),
            cap_top=False,
            cap_bot=False,
            material=mat_cast_iron,
        ))
    parts.append(_add_clean_disc_cyl(
        "brazier_charcoal_bed",
        r_bot=0.102,
        r_top=0.096,
        height=0.030,
        segs=8,
        center=(brz_x, brz_y, 0.336),
        cap_bot=False,
        material=mat_charcoal,
    ))
    brazier_coals = [
        ((-0.048, +0.022, 0.354), (0.032, 0.028, 0.023), 1, mat_charcoal),
        ((+0.046, -0.024, 0.354), (0.030, 0.028, 0.023), 2, mat_charcoal),
        ((-0.024, -0.022, 0.358), (0.034, 0.030, 0.025), 3, mat_ember_crimson),
        ((+0.024, +0.024, 0.359), (0.034, 0.030, 0.025), 4, mat_ember_crimson),
        ((-0.004, +0.004, 0.369), (0.027, 0.024, 0.022), 5, mat_ember_amber),
        ((+0.016, -0.006, 0.365), (0.021, 0.019, 0.019), 6, mat_ember_amber),
    ]
    for bc_i, (boff, brad, bseed, bmat) in enumerate(brazier_coals):
        parts.append(_add_ore_nugget(
            f"brazier_coal_{bc_i}",
            center=(brz_x + boff[0], brz_y + boff[1], boff[2]),
            radii=brad,
            rot_deg=(18.0 * bc_i, -14.0 * bc_i, 37.0 * bc_i),
            seed=bseed,
            material=bmat,
        ))

    # --------------------------------------------------------------------------
    # 8. Two Wooden Quarry Ladders, Stave Buckets, Hollow Hemp Rope Coil & Wrought-Iron Tools
    # --------------------------------------------------------------------------
    def _add_ladder(
        lname: str,
        bot_center: Tuple[float, float, float],
        top_center: Tuple[float, float, float],
        width: float = 0.15,
        n_rungs: int = 4,
    ):
        p_b = Vector(bot_center)
        p_t = Vector(top_center)
        axis_v = p_t - p_b
        llen = axis_v.length
        up_dir = axis_v.normalized()
        side_dir = Vector((-up_dir.y, up_dir.x, 0.0))
        if side_dir.length < 1e-4:
            side_dir = Vector((0.0, 1.0, 0.0))
        else:
            side_dir.normalize()

        rot_e = Vector((0.0, 0.0, 1.0)).rotation_difference(up_dir).to_euler("XYZ")
        rot_d = (math.degrees(rot_e.x), math.degrees(rot_e.y), math.degrees(rot_e.z))
        for s_i, sgn in enumerate((-0.5, +0.5)):
            rc = 0.5 * (p_b + p_t) + side_dir * (sgn * width)
            parts.append(_add_prism_beam(
                f"{lname}_rail_{s_i}",
                size=(0.026, 0.032, llen),
                center=(rc.x, rc.y, rc.z),
                rot_deg=rot_d,
                cap_bot=False,
                material=mat_pine,
            ))
        rung_e = Vector((0.0, 0.0, 1.0)).rotation_difference(side_dir).to_euler("XYZ")
        rung_d = (math.degrees(rung_e.x), math.degrees(rung_e.y), math.degrees(rung_e.z))
        for r_i in range(n_rungs):
            tf = 0.18 + 0.66 * (r_i / float(max(1, n_rungs - 1)))
            rp = p_b + axis_v * tf
            parts.append(_add_prism_beam(
                f"{lname}_rung_{r_i}",
                size=(0.020, 0.020, width),
                center=(rp.x, rp.y, rp.z),
                rot_deg=rung_d,
                cap_top=False,
                cap_bot=False,
                material=mat_dark_pine,
            ))

    _add_ladder("ladder_west", (-0.27, -0.35, 0.165), (-0.37, -0.35, 0.60), width=0.15, n_rungs=4)
    _add_ladder("ladder_north", (0.04, 0.31, 0.18), (-0.02, 0.44, 0.57), width=0.15, n_rungs=3)

    parts.append(_add_banded_bucket("bucket_crane_deck", (-0.42, 0.56, 0.565), 0.056, 0.068, 0.13, mat_pine, mat_cast_iron))
    parts.append(_add_banded_bucket("bucket_north_bench", (0.15, 0.68, 0.375), 0.054, 0.066, 0.125, mat_pine, mat_cast_iron))
    parts.append(_add_banded_bucket("basket_coal_shed", (0.33, 0.74, 0.19), 0.068, 0.086, 0.115, mat_hemp_rope, mat_dark_pine))
    parts.append(_add_ore_nugget("basket_coal_fill", (0.33, 0.74, 0.295), (0.062, 0.062, 0.032), (0, 0, 15), 9, mat_charcoal))

    parts.append(_add_open_rope_coil(
        "terrace_hemp_rope_coil",
        center=(-0.56, -0.35, 0.565),
        r_major=0.078,
        r_tube=0.022,
        segs_ring=8,
        material=mat_hemp_rope,
    ))

    # Wrought-Iron Sledgehammer & Pickaxe on Flagstone Yard
    parts.append(_add_prism_beam(
        "tool_hammer_handle",
        size=(0.24, 0.022, 0.020),
        center=(0.45, -0.13, 0.185),
        rot_deg=(0.0, 0.0, 28.0),
        cap_bot=False,
        material=mat_pine,
    ))
    parts.append(_add_prism_beam(
        "tool_hammer_head",
        size=(0.046, 0.094, 0.044),
        center=(0.54, -0.08, 0.195),
        rot_deg=(0.0, 0.0, 28.0),
        material=mat_wrought_iron,
    ))
    parts.append(_add_prism_beam(
        "tool_pick_handle",
        size=(0.26, 0.022, 0.020),
        center=(0.49, -0.34, 0.185),
        rot_deg=(0.0, 0.0, -36.0),
        cap_bot=False,
        material=mat_pine,
    ))
    parts.append(_add_prism_beam(
        "tool_pick_head",
        size=(0.034, 0.195, 0.032),
        center=(0.58, -0.40, 0.193),
        rot_deg=(0.0, 0.0, -36.0),
        material=mat_wrought_iron,
    ))

    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts if o and o.type == "MESH")
    print(f"[quarry] Raw pre-join triangle count: {raw_tris} / {max_tris}")

    # --------------------------------------------------------------------------
    # 9. Join, Ground (`min_y == 0.000`), Bake AO Vertex Colors, Render & Audit
    # --------------------------------------------------------------------------
    quarry_mesh = C.join_and_ground_meshes(
        parts,
        name="QuarryJoseonMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    if out_sheet_path:
        C._base.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[quarry_mesh],
            title="1592 JOSEON GRANITE QUARRY & IRON MINE (QUARRY)",
            subtitle="2x2M RTS ASSET / GEOJUNG-GI CRANE & IRON MINE",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[quarry_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        extra = list(argv[list(argv).index("--") + 1:])
    else:
        exe = os.path.basename(argv[0]).lower() if argv else ""
        extra = [] if "blender" in exe else list(argv[1:])

    parser = argparse.ArgumentParser(description="Build 1592 Joseon Quarry & Iron Mine GLB + Contact Sheet.")
    parser.add_argument(
        "--out-glb",
        type=str,
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "quarry_round_2.glb"),
        help="Output .glb path.",
    )
    parser.add_argument(
        "--out-sheet",
        type=str,
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "quarry_round_2_compare.png"),
        help="Output contact-sheet .png path.",
    )
    parser.add_argument(
        "--skip-sheet",
        action="store_true",
        help="Skip rendering the Eevee contact sheet.",
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    sheet_path = None if args.skip_sheet else (args.out_sheet or None)
    build_quarry(out_glb_path=args.out_glb, out_sheet_path=sheet_path)
