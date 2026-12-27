#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Defense Tower Builder: `ballista_tower` (Round 2 Refined)
Historical Concept: 조선 신기전 화차 포루 (Joseon Singijeon Hwacha Bastion, 2x2m Operating Defense Tower)
- Battered dressed-granite `치성` bastion masonry with staggered ashlar joints, corner quoins,
  fortified double-door portal, glowing `화등` lantern, 7 recessed `총안` arrow slits, & rear ladder.
- Cool weathered grey-brown planked watchtower deck with dark plank seams, framed by 4 L-shaped
  `여장` corner merlons topped with overhanging ridged Joseon `기와` (giwa tile) roofs and heavy
  fortress-grade timber parapet railings.
- Dark forged charcoal-iron 360° circular slew track & ash-oak turntable mounting a rich oiled-chestnut
  1592 Joseon 2-wheeled Singijeon Hwacha (`신기전 화차`) pitched +22° nose-UP at rest, featuring an
  8x7 (56-cell) deep-dark honeycomb launcher matrix bristling with 21 collinear ochre-paper & bright
  steel Singijeon warheads (+0.26m porcupine protrusion) and straight rear bamboo/feather shafts.
- 10-Bone Mechanical Armature (`Root`, `Turntable`, `Carriage`, `Wheel_L`, `Wheel_R`, `LauncherBox`,
  `FuseSpark`, `Rockets_WaveA`, `Rockets_WaveB`, `Rockets_WaveC`) with `Idle`, `Operate`, & `Attack` NLA clips.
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
# LEAN, ZERO-DECIMATE PROCEDURAL BMESH HELPERS
# ==============================================================================

def _make_box_matrix(
    center: Vector,
    fwd_ax: Vector,
    side_ax: Vector,
    up_ax: Vector,
) -> Matrix:
    """Build an exact right-handed 4x4 transform matrix from orthonormal (fwd, side, up) axes."""
    return Matrix((
        (fwd_ax.x, side_ax.x, up_ax.x, center.x),
        (fwd_ax.y, side_ax.y, up_ax.y, center.y),
        (fwd_ax.z, side_ax.z, up_ax.z, center.z),
        (0.0, 0.0, 0.0, 1.0),
    ))


def _add_oriented_box(
    name: str,
    size_xyz: Tuple[float, float, float],
    transform: Matrix,
    material: bpy.types.Material,
    cap_x: bool = True,
    cap_x_neg: bool = True,
    cap_y: bool = True,
    cap_z: bool = True,
    cap_z_bot: bool = True,
    bevel_w: float = 0.0,
) -> bpy.types.Object:
    """Create a clean box transformed by an explicit Matrix, optionally omitting buried faces."""
    bm = bmesh.new()
    hx, hy, hz = 0.5 * float(size_xyz[0]), 0.5 * float(size_xyz[1]), 0.5 * float(size_xyz[2])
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
    if cap_z:
        if cap_z_bot:
            bm.faces.new((v[0], v[3], v[2], v[1]))
        bm.faces.new((v[4], v[5], v[6], v[7]))
    if cap_y:
        bm.faces.new((v[0], v[1], v[5], v[4]))
        bm.faces.new((v[2], v[3], v[7], v[6]))
    if cap_x:
        bm.faces.new((v[1], v[2], v[6], v[5]))
        if cap_x_neg:
            bm.faces.new((v[3], v[0], v[4], v[7]))

    if bevel_w > 1e-4 and cap_x and cap_y and cap_z:
        bw = min(float(bevel_w), 0.35 * min(float(size_xyz[0]), float(size_xyz[1]), float(size_xyz[2])))
        if bw > 1e-4:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bw, segments=1, profile=0.5, affect="EDGES")

    bmesh.ops.transform(bm, matrix=transform, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _build_battered_frustum_band(
    name: str,
    hw_bot: float,
    hw_top: float,
    z0: float,
    z1: float,
    material: bpy.types.Material,
    cap_bot: bool = False,
    cap_top: bool = False,
) -> bpy.types.Object:
    """Create a 4-sided battered masonry band without wasted internal hidden cap faces."""
    bm = bmesh.new()
    vb = [
        bm.verts.new((-hw_bot, -hw_bot, z0)),
        bm.verts.new((+hw_bot, -hw_bot, z0)),
        bm.verts.new((+hw_bot, +hw_bot, z0)),
        bm.verts.new((-hw_bot, +hw_bot, z0)),
    ]
    vt = [
        bm.verts.new((-hw_top, -hw_top, z1)),
        bm.verts.new((+hw_top, -hw_top, z1)),
        bm.verts.new((+hw_top, +hw_top, z1)),
        bm.verts.new((-hw_top, +hw_top, z1)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((vb[k], vb[nk], vt[nk], vt[k]))
    if cap_bot:
        bm.faces.new(list(reversed(vb)))
    if cap_top:
        bm.faces.new(vt)
    return C.create_mesh_obj(name, bm, material=material)


def _build_circular_ring(
    name: str,
    r_inner: float,
    r_outer: float,
    z0: float,
    z1: float,
    segments: int,
    mat_outer: bpy.types.Material,
    mat_top: Optional[bpy.types.Material] = None,
    cap_inner: bool = True,
) -> bpy.types.Object:
    """Create a clean circular slew track or turntable ring (omitting hidden underside cap)."""
    bm = bmesh.new()
    segs = max(8, int(segments))
    top_idx = 1 if (mat_top is not None and mat_top != mat_outer) else 0

    vi_b, vo_b, vi_t, vo_t = [], [], [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / float(segs)
        ca, sa = math.cos(ang), math.sin(ang)
        vi_b.append(bm.verts.new((r_inner * ca, r_inner * sa, z0)))
        vo_b.append(bm.verts.new((r_outer * ca, r_outer * sa, z0)))
        vi_t.append(bm.verts.new((r_inner * ca, r_inner * sa, z1)))
        vo_t.append(bm.verts.new((r_outer * ca, r_outer * sa, z1)))

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((vo_b[i], vo_b[ni], vo_t[ni], vo_t[i])).material_index = 0
        if cap_inner:
            bm.faces.new((vi_b[ni], vi_b[i], vi_t[i], vi_t[ni])).material_index = 0
        bm.faces.new((vi_t[i], vo_t[i], vo_t[ni], vi_t[ni])).material_index = top_idx

    mats = [mat_outer, mat_top] if top_idx == 1 else [mat_outer]
    obj = C.create_mesh_obj(name, bm, material=mats)
    return C.set_smooth_curved(obj, z_thresh=0.85)


def _build_recessed_arrow_slit(
    name: str,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    mat_stone: bpy.types.Material,
    mat_dark: bpy.types.Material,
) -> bpy.types.Object:
    """Create a 3D splayed stone fortress arrow-slit (`총안`, 10 tris) facing local +X."""
    bm = bmesh.new()
    ow, oh = 0.082, 0.142
    iw, ih = 0.028, 0.096
    v_out = [
        bm.verts.new((+0.022, -ow, -oh)),
        bm.verts.new((+0.022, +ow, -oh)),
        bm.verts.new((+0.022, +ow, +oh)),
        bm.verts.new((+0.022, -ow, +oh)),
    ]
    v_in = [
        bm.verts.new((-0.014, -iw, -ih)),
        bm.verts.new((-0.014, +iw, -ih)),
        bm.verts.new((-0.014, +iw, +ih)),
        bm.verts.new((-0.014, -iw, +ih)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((v_out[k], v_out[nk], v_in[nk], v_in[k])).material_index = 0
    bm.faces.new((v_in[0], v_in[1], v_in[2], v_in[3])).material_index = 1

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_stone, mat_dark])


def _build_giwa_corner_merlon(
    name: str,
    sx: float,
    sy: float,
    corner_xy: float,
    z_deck: float,
    mat_granite: bpy.types.Material,
    mat_giwa: bpy.types.Material,
    mat_giwa_ridge: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build an authentic Joseon L-shaped corner fortress merlon (`치성 여장`) topped with
    a dark charcoal-slate `기와` (giwa tile) overhanging roof coping, transverse `수키와`
    convex tile roll ribs, and raised `마루 / 망와` ridge crest (~76 tris per corner).
    """
    bm = bmesh.new()
    arm = 0.45
    th = 0.155
    h_stone = 0.22

    # 1. Unified 6-point L-polygon stone merlon wall (material_index = 0)
    # In local quadrant (+1, +1) at corner (c, c), then mirrored carefully with outward normals
    c = float(corner_xy)
    pts_stone = [
        (sx * c, sy * c),
        (sx * (c - arm), sy * c),
        (sx * (c - arm), sy * (c - th)),
        (sx * (c - th), sy * (c - th)),
        (sx * (c - th), sy * (c - arm)),
        (sx * c, sy * (c - arm)),
    ]
    vb = [bm.verts.new((px, py, z_deck)) for px, py in pts_stone]
    vt = [bm.verts.new((px, py, z_deck + h_stone)) for px, py in pts_stone]
    for k in range(6):
        nk = (k + 1) % 6
        bm.faces.new((vb[k], vb[nk], vt[nk], vt[k])).material_index = 0

    # 2. Mitered L-shaped overhanging dark Giwa tile coping roof (material_index = 1, ridge = 2)
    ov = 0.034  # eave drip overhang
    z_eave = z_deck + h_stone - 0.008
    z_fascia = z_eave + 0.026
    z_peak = z_eave + 0.088
    mid_c = c - 0.5 * th

    pts_out = [
        (sx * (c + ov), sy * (c + ov)),
        (sx * (c - arm - ov), sy * (c + ov)),
        (sx * (c - arm - ov), sy * (c - th - ov)),
        (sx * (c - th - ov), sy * (c - th - ov)),
        (sx * (c - th - ov), sy * (c - arm - ov)),
        (sx * (c + ov), sy * (c - arm - ov)),
    ]
    r_pts = [
        bm.verts.new((sx * (c - arm - ov * 0.6), sy * mid_c, z_peak)),
        bm.verts.new((sx * mid_c, sy * mid_c, z_peak + 0.018)),
        bm.verts.new((sx * mid_c, sy * (c - arm - ov * 0.6), z_peak)),
    ]
    ve_b = [bm.verts.new((px, py, z_eave)) for px, py in pts_out]
    ve_t = [bm.verts.new((px, py, z_fascia)) for px, py in pts_out]

    for k in range(6):
        nk = (k + 1) % 6
        bm.faces.new((ve_b[k], ve_b[nk], ve_t[nk], ve_t[k])).material_index = 1

    # Pitched Giwa tile roof slopes meeting cleanly at the L-ridge spine
    bm.faces.new((ve_t[0], ve_t[1], r_pts[0], r_pts[1])).material_index = 1
    bm.faces.new((ve_t[2], ve_t[3], r_pts[1], r_pts[0])).material_index = 1
    bm.faces.new((ve_t[1], ve_t[2], r_pts[0])).material_index = 2
    bm.faces.new((ve_t[5], ve_t[0], r_pts[1], r_pts[2])).material_index = 1
    bm.faces.new((ve_t[3], ve_t[4], r_pts[2], r_pts[1])).material_index = 1
    bm.faces.new((ve_t[4], ve_t[5], r_pts[2])).material_index = 2

    # 3. Raised Joseon `용마루 / 수키와` tile ridge & transverse roll ribs (material_index = 2)
    def _add_tile_rib(p0: Vector, p1: Vector, hw_rib: float, h_rib: float):
        d = (p1 - p0)
        if d.length < 1e-4:
            return
        tang = d.normalized()
        perp = Vector((-tang.y, tang.x, 0.0)).normalized() * hw_rib
        up_v = Vector((0.0, 0.0, h_rib))
        a0 = bm.verts.new(p0 - perp)
        a1 = bm.verts.new(p0 + perp)
        a2 = bm.verts.new(p0 + up_v)
        b0 = bm.verts.new(p1 - perp)
        b1 = bm.verts.new(p1 + perp)
        b2 = bm.verts.new(p1 + up_v)
        bm.faces.new((a0, b0, b2, a2)).material_index = 2
        bm.faces.new((b1, a1, a2, b2)).material_index = 2
        bm.faces.new((a0, a2, a1)).material_index = 2
        bm.faces.new((b1, b2, b0)).material_index = 2

    _add_tile_rib(
        Vector((sx * (c - arm - ov * 0.6), sy * mid_c, z_peak - 0.004)),
        Vector((sx * (mid_c + 0.02), sy * mid_c, z_peak + 0.014)),
        hw_rib=0.026, h_rib=0.028,
    )
    _add_tile_rib(
        Vector((sx * mid_c, sy * (c - arm - ov * 0.6), z_peak - 0.004)),
        Vector((sx * mid_c, sy * (mid_c + 0.02), z_peak + 0.014)),
        hw_rib=0.026, h_rib=0.028,
    )
    for frac in (0.50,):
        pos_x = sx * (c - th - (arm - th) * frac)
        _add_tile_rib(
            Vector((pos_x, sy * (c + ov * 0.9), z_fascia - 0.002)),
            Vector((pos_x, sy * (c - th - ov * 0.9), z_fascia - 0.002)),
            hw_rib=0.018, h_rib=0.068,
        )
        pos_y = sy * (c - th - (arm - th) * frac)
        _add_tile_rib(
            Vector((sx * (c + ov * 0.9), pos_y, z_fascia - 0.002)),
            Vector((sx * (c - th - ov * 0.9), pos_y, z_fascia - 0.002)),
            hw_rib=0.018, h_rib=0.068,
        )

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return C.create_mesh_obj(name, bm, material=[mat_granite, mat_giwa, mat_giwa_ridge])


def _build_hwacha_wheel(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    width: float,
    n_rim: int,
    n_spokes: int,
    mat_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_bronze: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build an authentic Joseon artillery wheel (`수레바퀴`) with dark forged-iron outer tire
    and hub collars, rich oiled-chestnut wooden felloe & 8 radial spokes, and bronze axle cap.
    """
    bm = bmesh.new()
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    hw = 0.5 * float(width)
    r_tire = float(radius)
    r_wood_in = r_tire * 0.76
    segs = max(10, int(n_rim))

    # 1. Rim: outer face = forged iron tire (1), side & inner faces = chestnut felloe (0)
    va_l, va_r, vb_l, vb_r = [], [], [], []
    for i in range(segs):
        th = (2.0 * math.pi * i) / float(segs)
        ct, st = math.cos(th), math.sin(th)
        va_l.append(bm.verts.new((r_wood_in * ct, -hw * 0.88, r_wood_in * st)))
        va_r.append(bm.verts.new((r_wood_in * ct, +hw * 0.88, r_wood_in * st)))
        vb_l.append(bm.verts.new((r_tire * ct, -hw, r_tire * st)))
        vb_r.append(bm.verts.new((r_tire * ct, +hw, r_tire * st)))

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((vb_l[i], vb_r[i], vb_r[ni], vb_l[ni])).material_index = 1
        bm.faces.new((va_r[i], va_l[i], va_l[ni], va_r[ni])).material_index = 0
        bm.faces.new((va_l[i], vb_l[i], vb_l[ni], va_l[ni])).material_index = 0
        bm.faces.new((vb_r[i], va_r[i], va_r[ni], vb_r[ni])).material_index = 0

    # 2. Forged-iron banded hub + bronze linchpin cap (6-sided)
    hub_segs = 6
    hub_prof = [
        (-hw * 1.45, r_tire * 0.14, 2),
        (-hw * 1.15, r_tire * 0.23, 1),
        (+hw * 1.15, r_tire * 0.23, 1),
        (+hw * 1.45, r_tire * 0.14, 2),
    ]
    hub_rings: List[List[bmesh.types.BMVert]] = []
    for yy, rr, _ in hub_prof:
        row = []
        for i in range(hub_segs):
            th = (2.0 * math.pi * i) / float(hub_segs)
            row.append(bm.verts.new((rr * math.cos(th), yy, rr * math.sin(th))))
        hub_rings.append(row)

    for ri in range(len(hub_rings) - 1):
        midx = 1 if ri == 1 else 2
        for i in range(hub_segs):
            ni = (i + 1) % hub_segs
            bm.faces.new((
                hub_rings[ri][i], hub_rings[ri + 1][i],
                hub_rings[ri + 1][ni], hub_rings[ri][ni],
            )).material_index = midx
    bm.faces.new(list(reversed(hub_rings[0]))).material_index = 2
    bm.faces.new(hub_rings[-1]).material_index = 2

    # 3. 8 Radial wooden spokes (`바퀴살` — crisp 3-sided prism bars, 48 tris/wheel)
    sp_r0 = r_tire * 0.20
    sp_r1 = r_wood_in * 1.03
    sp_hw = r_tire * 0.056
    sp_hy = hw * 0.50
    for s_i in range(int(n_spokes)):
        ang = (2.0 * math.pi * s_i) / float(n_spokes)
        u = Vector((math.cos(ang), 0.0, math.sin(ang)))
        v = Vector((-math.sin(ang), 0.0, math.cos(ang)))
        p0, p1 = u * sp_r0, u * sp_r1
        cv = [
            bm.verts.new(p0 - v * sp_hw),
            bm.verts.new(p0 + v * sp_hw),
            bm.verts.new(p0 + Vector((0.0, -sp_hy, 0.0))),
            bm.verts.new(p0 + Vector((0.0, +sp_hy, 0.0))),
            bm.verts.new(p1 - v * (sp_hw * 0.80)),
            bm.verts.new(p1 + v * (sp_hw * 0.80)),
            bm.verts.new(p1 + Vector((0.0, -sp_hy * 0.85, 0.0))),
            bm.verts.new(p1 + Vector((0.0, +sp_hy * 0.85, 0.0))),
        ]
        for q in ((0, 2, 6, 4), (2, 1, 5, 6), (1, 3, 7, 5), (3, 0, 4, 7)):
            bm.faces.new([cv[idx] for idx in q]).material_index = 0

    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, cz)), verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron, mat_bronze])


def _build_collinear_singijeon_wave(
    name: str,
    pivot: Vector,
    fwd_ax: Vector,
    up_ax: Vector,
    full_offsets_yz: Sequence[Tuple[float, float, float]],
    front_only_offsets_yz: Sequence[Tuple[float, float, float]],
    mat_steel_tip: bpy.types.Material,
    mat_ochre_tube: bpy.types.Material,
    mat_flame: bpy.types.Material,
    mat_bamboo: bpy.types.Material,
    mat_feather: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build strictly collinear 4-sided Singijeon (`신기전`) rockets along `fwd_ax` (the exact
    launcher box barrel vector — zero angular kink!):
      - Rear straight bamboo guide shafts & white feather collars (`s = -0.325 .. -0.175`)
      - Front warm ochre-paper gunpowder propellant cylinders (`s = +0.165 .. +0.305`)
      - Sharp glinting forged-steel conical warheads (`s = +0.305 .. +0.445`, protruding +0.27m
        forward out of the 0.35m launcher box for an unmistakable porcupine silhouette!)
      - Disconnected fiery orange-yellow exhaust flame cones (`s = -0.135 .. +0.125`, 100% enclosed
        inside the 0.35m opaque launcher box at rest, trailing behind each rocket during Salvo!).
    """
    bm = bmesh.new()
    side_y = Vector((0.0, 1.0, 0.0))
    n_sides = 3  # zero-decimate 3-fletched collinear Singijeon rockets (24 tris w/ flame cone!)

    # Material indices: 0=steel_tip, 1=ochre_tube, 2=flame, 3=bamboo
    for idx_k, (dy, dz, dx_jolt) in enumerate(full_offsets_yz):
        base_c = pivot + side_y * float(dy) + up_ax * float(dz) + fwd_ax * float(dx_jolt)

        # Enclosed inside closed rear backboard (s=-0.18m) at rest; full rocket + flame emerges in Salvo!
        prof = [
            (-0.145, 0.013, 3),  # straight bamboo guide shaft inside box
            (+0.155, 0.022, 1),  # warm ochre-paper gunpowder propellant cylinder (+0.155..+0.345)
            (+0.345, 0.029, 0),  # glinting forged-steel warhead shoulder (+0.345..+0.515)
        ]
        rings: List[List[bmesh.types.BMVert]] = []
        for s_pos, rad, _ in prof:
            c_pt = base_c + fwd_ax * s_pos
            row = []
            for i in range(n_sides):
                ang = (2.0 * math.pi * i) / float(n_sides) + math.pi * 0.5
                pt = c_pt + side_y * (rad * math.cos(ang)) + up_ax * (rad * math.sin(ang))
                row.append(bm.verts.new(pt))
            rings.append(row)

        tip_v = bm.verts.new(base_c + fwd_ax * 0.518)   # +0.338m bold porcupine protrusion!
        tail_v = bm.verts.new(base_c + fwd_ax * (-0.155))

        for ri in range(len(rings) - 1):
            midx = prof[ri][2]
            for i in range(n_sides):
                ni = (i + 1) % n_sides
                bm.faces.new((
                    rings[ri][i], rings[ri][ni],
                    rings[ri + 1][ni], rings[ri + 1][i],
                )).material_index = midx

        for i in range(n_sides):
            ni = (i + 1) % n_sides
            bm.faces.new((rings[-1][i], rings[-1][ni], tip_v)).material_index = 0
            bm.faces.new((rings[0][ni], rings[0][i], tail_v)).material_index = 3

        # Bold fiery orange-gold exhaust flame plume (`s = -0.165 .. +0.135`, hidden inside box at rest!)
        c_fl = base_c + fwd_ax * (+0.115)
        fl_ring = []
        for i in range(n_sides):
            ang = (2.0 * math.pi * i) / float(n_sides)
            fl_ring.append(bm.verts.new(
                c_fl + side_y * (0.048 * math.cos(ang)) + up_ax * (0.048 * math.sin(ang))
            ))
        fl_tail = bm.verts.new(base_c + fwd_ax * (-0.165))
        fl_cap = bm.verts.new(base_c + fwd_ax * (+0.138))
        for i in range(n_sides):
            ni = (i + 1) % n_sides
            bm.faces.new((fl_ring[ni], fl_ring[i], fl_tail)).material_index = 2
            bm.faces.new((fl_ring[i], fl_ring[ni], fl_cap)).material_index = 2

    # Extra front-protruding porcupine warheads (`s = +0.155 .. +0.500`) filling additional cells
    for dy, dz, dx_jolt in front_only_offsets_yz:
        base_c = pivot + side_y * float(dy) + up_ax * float(dz) + fwd_ax * float(dx_jolt)
        r0, r1 = [], []
        for i in range(n_sides):
            ang = (2.0 * math.pi * i) / float(n_sides) + math.pi * 0.5
            u_off = side_y * math.cos(ang) + up_ax * math.sin(ang)
            r0.append(bm.verts.new(base_c + fwd_ax * 0.155 + u_off * 0.021))
            r1.append(bm.verts.new(base_c + fwd_ax * 0.340 + u_off * 0.028))
        tip_v = bm.verts.new(base_c + fwd_ax * 0.505)
        for i in range(n_sides):
            ni = (i + 1) % n_sides
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i])).material_index = 1
            bm.faces.new((r1[i], r1[ni], tip_v)).material_index = 0

    return C.create_mesh_obj(
        name,
        bm,
        material=[mat_steel_tip, mat_ochre_tube, mat_flame, mat_bamboo],
    )


def _build_fuse_spark_starburst(
    name: str,
    center: Vector,
    mat_spark: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build a 3-axis crossed diamond starburst (`24 tris`) placed inside `box_pivot` in REST pose
    (100% hidden at rest) that leaps out to the rear fuse manifold in Frame 02 (Elevate & Fuse Spark).
    """
    bm = bmesh.new()
    r_core = 0.032
    r_spike = 0.145
    axes = [
        (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))),
        (Vector((0.35, 0.85, 0.38)).normalized(), Vector((-0.85, 0.42, -0.31)).normalized(), Vector((-0.38, -0.31, 0.87)).normalized()),
    ]
    for ax_u, ax_v, ax_w in axes:
        p_pos = bm.verts.new(center + ax_u * r_spike)
        p_neg = bm.verts.new(center - ax_u * r_spike)
        ring = [
            bm.verts.new(center + ax_v * r_core),
            bm.verts.new(center + ax_w * r_core),
            bm.verts.new(center - ax_v * r_core),
            bm.verts.new(center - ax_w * r_core),
        ]
        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new((ring[i], ring[ni], p_pos))
            bm.faces.new((ring[ni], ring[i], p_neg))
    return C.create_mesh_obj(name, bm, material=mat_spark)


# ==============================================================================
# MAIN ASSET BUILDER: `ballista_tower`
# ==============================================================================

def build_ballista_tower(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("ballista_tower")

    # --------------------------------------------------------------------------
    # 1. HIGH-CONTRAST JOSEON FORTRESS & HWACHA PBR PALETTE (distinct values!)
    # --------------------------------------------------------------------------
    mat_granite = C.get_pbr_material("korean_granite")
    mat_light_granite = C.custom_pbr_material(
        "mat_joseon_light_granite",
        base_hex="#B7B1A4",
        metallic=0.02,
        roughness=0.76,
        noise_scale=14.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.35,
    )
    mat_dark_granite = C.get_pbr_material("dark_granite")
    mat_charcoal = C.custom_pbr_material(
        "mat_deep_honeycomb_void",
        base_hex="#141312",
        metallic=0.0,
        roughness=0.95,
        noise_scale=20.0,
        color_var=0.10,
        rough_var=0.08,
        bump_strength=0.10,
        voronoi_mix=0.20,
    )

    # Authentic dark charcoal-slate Korean Giwa merlon roof tiles
    mat_giwa = C.custom_pbr_material(
        "mat_merlon_giwa_slate",
        base_hex="#232830",
        metallic=0.10,
        roughness=0.46,
        noise_scale=22.0,
        color_var=0.18,
        rough_var=0.14,
        bump_strength=0.24,
        voronoi_mix=0.32,
    )
    mat_giwa_ridge = C.custom_pbr_material(
        "mat_merlon_giwa_ridge",
        base_hex="#39404C",
        metallic=0.08,
        roughness=0.52,
        noise_scale=18.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.20,
        voronoi_mix=0.28,
    )

    # Sharp wood value/hue separation:
    # (1) Cooler weathered grey-brown deck planks & dark ash-oak turntable disc
    mat_weathered_deck = C.custom_pbr_material(
        "mat_weathered_grey_deck",
        base_hex="#7A7064",
        metallic=0.0,
        roughness=0.82,
        noise_scale=16.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.14,
    )
    mat_turntable_wood = C.custom_pbr_material(
        "mat_ash_turntable_oak",
        base_hex="#585047",
        metallic=0.0,
        roughness=0.76,
        noise_scale=16.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.20,
        voronoi_mix=0.12,
    )
    # (2) Rich warm oiled chestnut/red-pine on Hwacha box, spoked wheels & heavy railings
    mat_chestnut = C.custom_pbr_material(
        "mat_hwacha_oiled_chestnut",
        base_hex="#7D4224",
        metallic=0.0,
        roughness=0.50,
        noise_scale=16.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.18,
        voronoi_mix=0.10,
    )
    mat_dark_pine = C.get_pbr_material("red_pine_timber")

    # (3) Dark forged charcoal-iron hardware vs bright glinting steel & ochre rocket warheads
    mat_forged_iron = C.custom_pbr_material(
        "mat_forged_charcoal_iron",
        base_hex="#26292E",
        metallic=0.88,
        roughness=0.42,
        noise_scale=20.0,
        color_var=0.16,
        rough_var=0.14,
        bump_strength=0.14,
        voronoi_mix=0.20,
    )
    mat_bright_steel = C.custom_pbr_material(
        "mat_singijeon_bright_steel",
        base_hex="#CCD4DE",
        metallic=0.94,
        roughness=0.22,
        noise_scale=20.0,
        color_var=0.10,
        rough_var=0.08,
        bump_strength=0.05,
        voronoi_mix=0.08,
    )
    mat_ochre_tube = C.custom_pbr_material(
        "mat_singijeon_ochre_paper",
        base_hex="#D8AA5E",
        metallic=0.0,
        roughness=0.68,
        noise_scale=22.0,
        color_var=0.14,
        rough_var=0.10,
        bump_strength=0.12,
        voronoi_mix=0.10,
    )
    mat_bronze = C.get_pbr_material("bronze_cannon")
    mat_gold = C.get_pbr_material("dancheong_gold")
    mat_bamboo = C.get_pbr_material("bamboo_shaft")
    mat_feather = C.get_pbr_material("feather_white")

    # Saturated golden-orange lantern, fuse spark, & rocket exhaust flame shaders
    mat_lantern = C.custom_pbr_material(
        "mat_bastion_lantern_amber",
        base_hex="#FF8C14",
        metallic=0.0,
        roughness=0.30,
        noise_scale=16.0,
        color_var=0.10,
        rough_var=0.08,
        bump_strength=0.02,
        voronoi_mix=0.08,
        emission_hex="#FF7A08",
        emission_strength=2.2,
    )
    mat_flame = C.custom_pbr_material(
        "mat_singijeon_exhaust_flame",
        base_hex="#FF5A04",
        metallic=0.0,
        roughness=0.22,
        noise_scale=14.0,
        color_var=0.18,
        rough_var=0.08,
        bump_strength=0.02,
        voronoi_mix=0.22,
        emission_hex="#FF4E00",
        emission_strength=2.15,
    )
    mat_spark = C.custom_pbr_material(
        "mat_fuse_ignition_spark",
        base_hex="#FFA010",
        metallic=0.0,
        roughness=0.18,
        noise_scale=16.0,
        color_var=0.16,
        rough_var=0.08,
        bump_strength=0.02,
        voronoi_mix=0.20,
        emission_hex="#FF8C00",
        emission_strength=2.5,
    )

    root_parts: List[bpy.types.Object] = []
    turntable_parts: List[bpy.types.Object] = []
    carriage_parts: List[bpy.types.Object] = []
    wheel_l_parts: List[bpy.types.Object] = []
    wheel_r_parts: List[bpy.types.Object] = []
    box_parts: List[bpy.types.Object] = []
    spark_parts: List[bpy.types.Object] = []
    rockets_a_parts: List[bpy.types.Object] = []
    rockets_b_parts: List[bpy.types.Object] = []
    rockets_c_parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 2. BATTERED JOSEON GRANITE BASTION (`치성 포루 석축 기단`, 2x2m Footprint)
    # --------------------------------------------------------------------------
    root_parts.append(_build_battered_frustum_band(
        "plinth_base",
        hw_bot=0.96, hw_top=0.945,
        z0=0.00, z1=0.09,
        material=mat_light_granite,
        cap_bot=True, cap_top=True,
    ))

    z_wall_bot = 0.09
    z_wall_top = 0.97
    hw_w0 = 0.935
    hw_w1 = 0.818
    batter_deg = math.degrees(math.atan2(hw_w0 - hw_w1, z_wall_top - z_wall_bot))

    def _wall_hw_at(zz: float) -> float:
        t = max(0.0, min(1.0, (zz - z_wall_bot) / (z_wall_top - z_wall_bot)))
        return hw_w0 + (hw_w1 - hw_w0) * t

    course_z = [0.09, 0.31, 0.53, 0.75, 0.97]
    for ci in range(len(course_z) - 1):
        za = course_z[ci]
        zb = course_z[ci + 1]
        zm = zb - 0.018
        c_mat = mat_granite if (ci % 2 == 0) else mat_light_granite
        root_parts.append(_build_battered_frustum_band(
            f"bastion_course_{ci}",
            hw_bot=_wall_hw_at(za), hw_top=_wall_hw_at(zm),
            z0=za, z1=zm,
            material=c_mat,
            cap_bot=False, cap_top=(ci == 3),
        ))
        if ci < 3:
            root_parts.append(_build_battered_frustum_band(
                f"bastion_mortar_{ci}",
                hw_bot=_wall_hw_at(zm) - 0.010, hw_top=_wall_hw_at(zb) - 0.010,
                z0=zm, z1=zb,
                material=mat_dark_granite,
            ))

    # Staggered vertical granite ashlar joint grooves (`성돌 세로 줄눈`, open top/bot caps)
    for ci, offsets_lat in ((0, (-0.36, +0.36)), (1, (0.0,)), (2, (-0.36, +0.36))):
        zc_m = 0.5 * (course_z[ci] + course_z[ci + 1]) - 0.009
        ch_m = (course_z[ci + 1] - course_z[ci]) - 0.022
        hw_m = _wall_hw_at(zc_m)
        for lat in offsets_lat:
            for sy_w in (-1.0, 1.0):
                m_y = Matrix.Translation((lat, sy_w * (hw_m - 0.001), zc_m)) @ Euler(
                    (math.radians(sy_w * batter_deg), 0.0, 0.0), "XYZ"
                ).to_matrix().to_4x4()
                root_parts.append(_add_oriented_box(
                    f"vjoint_y_{ci}_{int(sy_w)}_{int(lat * 100)}",
                    (0.018, 0.018, ch_m), m_y, mat_dark_granite, cap_z=False,
                ))
            for sx_w in (-1.0, 1.0):
                if sx_w > 0 and abs(lat) < 0.34 and ci < 3:
                    continue
                m_x = Matrix.Translation((sx_w * (hw_m - 0.001), lat, zc_m)) @ Euler(
                    (0.0, math.radians(-sx_w * batter_deg), 0.0), "XYZ"
                ).to_matrix().to_4x4()
                root_parts.append(_add_oriented_box(
                    f"vjoint_x_{ci}_{int(sx_w)}_{int(lat * 100)}",
                    (0.018, 0.018, ch_m), m_x, mat_dark_granite, cap_z=False,
                ))

    # 3-Course Interlocking Corner Quoin Stones (`모서리 성돌`)
    n_quoins = 3
    qz_step = (z_wall_top - z_wall_bot) / float(n_quoins)
    for qi in range(n_quoins):
        zc = z_wall_bot + (qi + 0.5) * qz_step
        hw_c = _wall_hw_at(zc) + 0.014
        lx = 0.28 if (qi % 2 == 0) else 0.19
        ly = 0.19 if (qi % 2 == 0) else 0.28
        q_mat = mat_light_granite if (qi % 2 == 0) else mat_granite
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                mq = Matrix.Translation((
                    sx * (hw_c - 0.5 * lx + 0.008),
                    sy * (hw_c - 0.5 * ly + 0.008),
                    zc,
                )) @ Euler((
                    math.radians(sy * batter_deg * 0.65),
                    math.radians(-sx * batter_deg * 0.65),
                    0.0,
                ), "XYZ").to_matrix().to_4x4()
                root_parts.append(_add_oriented_box(
                    f"quoin_{qi}_{int(sx)}_{int(sy)}",
                    (lx, ly, qz_step * 0.86), mq, q_mat, cap_z_bot=False,
                ))

    # Upper projecting granite cordon belt (`돌림띠 / 눈썹석`, z = 0.97 .. 1.06)
    root_parts.append(_add_oriented_box(
        "cordon_shadow_band", (1.68, 1.68, 0.034),
        Matrix.Translation((0.0, 0.0, 0.985)), mat_dark_granite, cap_z=False,
    ))
    root_parts.append(_add_oriented_box(
        "cordon_cap_slab", (1.74, 1.74, 0.062),
        Matrix.Translation((0.0, 0.0, 1.032)), mat_light_granite, cap_z_bot=False,
    ))

    # --------------------------------------------------------------------------
    # 3. FRONT PORTAL (+X), GLOWING LANTERN, 7 ARROW SLITS, & REAR LADDER (-X)
    # --------------------------------------------------------------------------
    door_h = 0.62
    x_door_base = _wall_hw_at(0.35)
    root_parts.append(_add_oriented_box(
        "portal_recess", (0.08, 0.44, door_h),
        Matrix.Translation((x_door_base - 0.01, 0.0, 0.09 + 0.5 * door_h)),
        mat_charcoal, cap_z=False,
    ))
    for sy_j in (-1.0, 1.0):
        mj = Matrix.Translation((x_door_base + 0.018, sy_j * 0.245, 0.09 + 0.5 * door_h)) @ Euler(
            (0.0, math.radians(-batter_deg * 0.85), 0.0), "XYZ"
        ).to_matrix().to_4x4()
        root_parts.append(_add_oriented_box(
            f"portal_jamb_{int(sy_j)}", (0.11, 0.095, door_h + 0.02), mj, mat_light_granite, cap_z_bot=False,
        ))
    root_parts.append(_add_oriented_box(
        "portal_lintel", (0.12, 0.62, 0.095),
        Matrix.Translation((_wall_hw_at(0.09 + door_h + 0.04) + 0.025, 0.0, 0.09 + door_h + 0.042)),
        mat_light_granite, cap_z_bot=False,
    ))
    root_parts.append(_add_oriented_box(
        "portal_step", (0.08, 0.56, 0.09),
        Matrix.Translation((0.935, 0.0, 0.045)), mat_granite, cap_z_bot=False,
    ))
    for sy_d in (-1.0, 1.0):
        md = Matrix.Translation((x_door_base + 0.012, sy_d * 0.10, 0.09 + 0.5 * door_h)) @ Euler(
            (0.0, math.radians(-batter_deg * 0.85), 0.0), "XYZ"
        ).to_matrix().to_4x4()
        root_parts.append(_add_oriented_box(
            f"door_leaf_{int(sy_d)}", (0.045, 0.19, door_h - 0.02), md, mat_chestnut,
        ))
        root_parts.append(C.add_tapered_cylinder(
            f"door_knocker_{int(sy_d)}",
            r_bottom=0.024, r_top=0.020, height=0.022, vertices=6,
            center=(x_door_base + 0.040, sy_d * 0.048, 0.39),
            rot_deg=(0.0, 90.0, 0.0),
            bevel_width=0.0,
            material=mat_gold,
        ))
    for hz in (0.23, 0.55):
        root_parts.append(_add_oriented_box(
            f"door_strap_{int(hz * 100)}", (0.022, 0.38, 0.032),
            Matrix.Translation((_wall_hw_at(hz) + 0.032, 0.0, hz)),
            mat_forged_iron, cap_y=False,
        ))

    # Glowing Joseon Bastion Lantern (`화등`) left of doorway
    lx_wall = _wall_hw_at(0.68)
    lx_hang = lx_wall + 0.075
    ly_hang = -0.47
    root_parts.append(_add_oriented_box(
        "lantern_bracket_arm", (0.11, 0.024, 0.024),
        Matrix.Translation((lx_wall + 0.042, ly_hang, 0.72)),
        mat_forged_iron, cap_x=False,
    ))
    root_parts.append(C.add_tapered_cylinder(
        "lantern_roof",
        r_bottom=0.078, r_top=0.018, height=0.052, vertices=5,
        center=(lx_hang, ly_hang, 0.692),
        bevel_width=0.0,
        material=mat_giwa,
    ))
    root_parts.append(C.add_tapered_cylinder(
        "lantern_glow_core",
        r_bottom=0.050, r_top=0.054, height=0.125, vertices=5,
        center=(lx_hang, ly_hang, 0.608),
        bevel_width=0.0,
        material=mat_lantern,
    ))
    root_parts.append(C.add_tapered_cylinder(
        "lantern_base_cap",
        r_bottom=0.036, r_top=0.056, height=0.028, vertices=5,
        center=(lx_hang, ly_hang, 0.534),
        bevel_width=0.0,
        material=mat_forged_iron,
    ))

    # 7 Recessed Splayed Fortress Arrow Slits (`총안`)
    z_slit = 0.57
    w_slit = _wall_hw_at(z_slit)
    for sname, pos_xyz, rot_xyz in (
        ("slit_fx", (w_slit, +0.52, z_slit), (0.0, -batter_deg, 0.0)),
        ("slit_ry0", (-0.37, -w_slit, z_slit), (0.0, -batter_deg, -90.0)),
        ("slit_ry1", (+0.37, -w_slit, z_slit), (0.0, -batter_deg, -90.0)),
        ("slit_ly0", (-0.37, +w_slit, z_slit), (0.0, -batter_deg, +90.0)),
        ("slit_ly1", (+0.37, +w_slit, z_slit), (0.0, -batter_deg, +90.0)),
        ("slit_bx0", (-w_slit, -0.46, z_slit), (0.0, -batter_deg, 180.0)),
        ("slit_bx1", (-w_slit, +0.46, z_slit), (0.0, -batter_deg, 180.0)),
    ):
        root_parts.append(_build_recessed_arrow_slit(
            sname, pos_xyz, rot_xyz, mat_light_granite, mat_charcoal,
        ))

    # Rear Wooden Access Ladder (`목조 사다리`) leaning against -X wall
    lad_x_bot, lad_z_bot = -0.945, 0.02
    lad_x_top, lad_z_top = -0.825, 1.24
    lad_dx = lad_x_top - lad_x_bot
    lad_dz = lad_z_top - lad_z_bot
    lad_len = math.hypot(lad_dx, lad_dz)
    lad_tilt_deg = math.degrees(math.atan2(lad_dx, lad_dz))
    lad_cx, lad_cz = 0.5 * (lad_x_bot + lad_x_top), 0.5 * (lad_z_bot + lad_z_top)
    for sy_l in (-0.13, +0.13):
        ml = Matrix.Translation((lad_cx, sy_l, lad_cz)) @ Euler(
            (0.0, math.radians(lad_tilt_deg), 0.0), "XYZ"
        ).to_matrix().to_4x4()
        root_parts.append(_add_oriented_box(
            f"ladder_rail_{'L' if sy_l > 0 else 'R'}", (0.044, 0.038, lad_len), ml, mat_chestnut,
        ))
    for r_i in range(5):
        tf = 0.14 + 0.74 * (r_i / 4.0)
        mr = Matrix.Translation((lad_x_bot + lad_dx * tf, 0.0, lad_z_bot + lad_dz * tf))
        root_parts.append(_add_oriented_box(
            f"ladder_rung_{r_i}", (0.024, 0.25, 0.024), mr, mat_weathered_deck, cap_y=False,
        ))

    # --------------------------------------------------------------------------
    # 4. WEATHERED GREY-BROWN DECK, GIWA-TILED MERLONS (`여장`), & FORTRESS RAILS
    # --------------------------------------------------------------------------
    z_deck = 1.06
    # Dark charcoal seam bed + 6 cool weathered grey-brown deck planks (clear seam contrast!)
    root_parts.append(_add_oriented_box(
        "deck_seam_bed", (1.64, 1.64, 0.018),
        Matrix.Translation((0.0, 0.0, z_deck + 0.006)),
        mat_charcoal, cap_z_bot=False,
    ))
    n_planks = 5
    plank_span = 1.58
    pw_each = plank_span / float(n_planks)
    for pi in range(n_planks):
        py = -0.5 * plank_span + (pi + 0.5) * pw_each
        root_parts.append(_add_oriented_box(
            f"deck_plank_{pi}", (1.58, pw_each - 0.024, 0.026),
            Matrix.Translation((0.0, py, z_deck + 0.018)),
            mat_weathered_deck, cap_z_bot=False,
        ))

    # 4 Corner L-Shaped Fortress Merlons with Ridged Dark Giwa Tile Copings (`치성 여장 + 기와지붕`)
    corner_edge = 0.820
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            root_parts.append(_build_giwa_corner_merlon(
                f"merlon_{'F' if sx > 0 else 'B'}{'L' if sy > 0 else 'R'}",
                sx=sx, sy=sy,
                corner_xy=corner_edge,
                z_deck=z_deck + 0.022,
                mat_granite=mat_granite,
                mat_giwa=mat_giwa,
                mat_giwa_ridge=mat_giwa_ridge,
            ))

    # Heavy Fortress-Grade Timber Parapet Railings (`목조 망루 중후한 난간`) on -Y and +Y flanks
    gap_span = 2.0 * (corner_edge - 0.45)  # 0.74m span between merlons
    for sy_r in (-1.0, 1.0):
        ry = sy_r * (corner_edge - 0.075)
        tag_s = "L" if sy_r > 0 else "R"
        # Heavy top handrail (6.6cm wide x 5.6cm high) & heavy lower rail
        for rz, rw, rh in ((z_deck + 0.095, 0.056, 0.046), (z_deck + 0.235, 0.068, 0.056)):
            root_parts.append(_add_oriented_box(
                f"railing_bar_{tag_s}_{int(rz * 100)}",
                (gap_span + 0.04, rw, rh),
                Matrix.Translation((0.0, ry, rz)),
                mat_dark_pine, cap_x=False,
            ))
        # Beefy 6.8cm square fortress posts (`동자주`)
        for bx in (-0.21, +0.21):
            root_parts.append(_add_oriented_box(
                f"railing_post_{tag_s}_{int(bx * 100)}",
                (0.068, 0.068, 0.22),
                Matrix.Translation((bx, ry, z_deck + 0.13)),
                mat_chestnut, cap_z=False,
            ))

    # Front (+X) dark forged-iron reinforced firing embrasure curb
    root_parts.append(_add_oriented_box(
        "front_embrasure_curb", (0.10, gap_span + 0.02, 0.048),
        Matrix.Translation((corner_edge - 0.072, 0.0, z_deck + 0.044)),
        mat_forged_iron, cap_y=False,
    ))
    # Rear (-X) heavy newel posts framing the ladder opening + iron caps
    for sy_g in (-1.0, 1.0):
        root_parts.append(_add_oriented_box(
            f"rear_ladder_post_{int(sy_g)}", (0.068, 0.068, 0.25),
            Matrix.Translation((-(corner_edge - 0.075), sy_g * 0.21, z_deck + 0.145)),
            mat_dark_pine, cap_z_bot=False,
        ))

    # Static 360° Dark Forged Charcoal-Iron Slew Track Ring bolted to center of deck
    z_track_top = z_deck + 0.056
    root_parts.append(_build_circular_ring(
        "traverse_track_ring",
        r_inner=0.50,
        r_outer=0.61,
        z0=z_deck + 0.026,
        z1=z_track_top,
        segments=10,
        mat_outer=mat_forged_iron,
        mat_top=mat_forged_iron,
        cap_inner=False,
    ))

    # Deck Munition Props tucked into rear merlon pockets
    mc_m = Matrix.Translation((-0.60, +0.60, z_deck + 0.105)) @ Euler(
        (0.0, 0.0, math.radians(-18.0)), "XYZ"
    ).to_matrix().to_4x4()
    root_parts.append(_add_oriented_box("ammo_crate_body", (0.21, 0.16, 0.15), mc_m, mat_chestnut, cap_z_bot=False))
    ml_m = Matrix.Translation((-0.60, +0.60, z_deck + 0.172)) @ Euler(
        (0.0, 0.0, math.radians(-18.0)), "XYZ"
    ).to_matrix().to_4x4()
    root_parts.append(_add_oriented_box("ammo_crate_lid_iron", (0.225, 0.175, 0.028), ml_m, mat_forged_iron, cap_z_bot=False))

    qx, qy = -0.61, -0.60
    root_parts.append(C.add_tapered_cylinder(
        "spare_quiver_tub",
        r_bottom=0.070, r_top=0.084, height=0.19, vertices=6,
        center=(qx, qy, z_deck + 0.12),
        bevel_width=0.0,
        material=mat_forged_iron,
    ))
    for si, (ox, oy, tx, ty) in enumerate((
        (-0.02, -0.015, 5.0, -6.0),
        (+0.020, +0.015, -4.0, 6.0),
    )):
        root_parts.append(C.add_tapered_cylinder(
            f"spare_rocket_shaft_{si}",
            r_bottom=0.012, r_top=0.015, height=0.26, vertices=4,
            center=(qx + ox, qy + oy, z_deck + 0.27),
            rot_deg=(tx, ty, 0.0),
            bevel_width=0.0,
            material=mat_ochre_tube,
        ))
        root_parts.append(C.add_tapered_cylinder(
            f"spare_rocket_head_{si}",
            r_bottom=0.021, r_top=0.002, height=0.08, vertices=4,
            center=(qx + ox, qy + oy, z_deck + 0.43),
            rot_deg=(tx, ty, 0.0),
            bevel_width=0.0,
            material=mat_bright_steel,
        ))

    # --------------------------------------------------------------------------
    # 5. ROTATING TURNTABLE (`Turntable` Bone — Dark Iron Rim & Ash-Oak Platform)
    # --------------------------------------------------------------------------
    z_turn_base = z_track_top - 0.004
    z_turn_top = z_turn_base + 0.038
    turntable_parts.append(_build_circular_ring(
        "turntable_swivel_ring",
        r_inner=0.12,
        r_outer=0.53,
        z0=z_turn_base,
        z1=z_turn_top,
        segments=10,
        mat_outer=mat_forged_iron,
        mat_top=mat_turntable_wood,
    ))
    turntable_parts.append(C.add_tapered_cylinder(
        "turntable_kingpin",
        r_bottom=0.13, r_top=0.10, height=0.050, vertices=6,
        center=(0.0, 0.0, z_turn_base + 0.025),
        bevel_width=0.0,
        material=mat_bronze,
    ))
    for sy_t in (-1.0, 1.0):
        turntable_parts.append(_add_oriented_box(
            f"turntable_recoil_rail_{int(sy_t)}",
            (0.82, 0.074, 0.026),
            Matrix.Translation((-0.02, sy_t * 0.375, z_turn_top + 0.011)),
            mat_forged_iron, cap_z_bot=False,
        ))

    # --------------------------------------------------------------------------
    # 6. JOSEON SINGIJEON HWACHA CARRIAGE & WHEELS (`Carriage`, `Wheel_L`, `Wheel_R`)
    # --------------------------------------------------------------------------
    wheel_r = 0.270
    axle_x = +0.08
    axle_z = z_turn_top + 0.015 + wheel_r  # ~1.435m
    wheel_y = 0.380

    carriage_parts.append(_add_oriented_box(
        "hwacha_axle_beam",
        (0.090, 2.0 * wheel_y + 0.14, 0.090),
        Matrix.Translation((axle_x, 0.0, axle_z)),
        mat_forged_iron,
    ))

    trunnion_z = axle_z + 0.295  # ~1.730m (elevates rocket box proudly above merlons!)
    cheek_y = 0.305
    for sy_c in (-1.0, 1.0):
        tag_c = "L" if sy_c > 0 else "R"
        carriage_parts.append(_add_oriented_box(
            f"hwacha_cheek_post_{tag_c}",
            (0.095, 0.070, 0.37),
            Matrix.Translation((axle_x, sy_c * cheek_y, axle_z + 0.155)),
            mat_chestnut, cap_z_bot=False,
        ))
        carriage_parts.append(C.add_tapered_cylinder(
            f"hwacha_trunnion_cap_{tag_c}",
            r_bottom=0.050, r_top=0.050, height=0.082, vertices=6,
            center=(axle_x, sy_c * cheek_y, trunnion_z),
            rot_deg=(90.0, 0.0, 0.0),
            bevel_width=0.0,
            material=mat_forged_iron,
        ))
        # Sloping rear trail poles (`끌채`)
        p_front = Vector((axle_x + 0.16, sy_c * 0.25, axle_z + 0.02))
        p_rear = Vector((-0.41, sy_c * 0.225, z_turn_top + 0.034))
        t_vec = p_front - p_rear
        t_len = t_vec.length
        t_mid = 0.5 * (p_front + p_rear)
        t_fwd = t_vec.normalized()
        t_side = Vector((0.0, 1.0, 0.0)).cross(Vector((t_fwd.x, 0.0, t_fwd.z)).normalized())
        # Build orthonormal frame along trail pole
        u_tr = t_fwd
        v_tr = Vector((0.0, 1.0, 0.0))
        v_tr = (v_tr - u_tr * v_tr.dot(u_tr)).normalized()
        w_tr = u_tr.cross(v_tr).normalized()
        carriage_parts.append(_add_oriented_box(
            f"hwacha_trail_beam_{tag_c}",
            (t_len, 0.064, 0.072),
            _make_box_matrix(t_mid, u_tr, v_tr, w_tr),
            mat_chestnut,
        ))
        # Diagonal brace from cheek post to trail beam
        b_mid = Vector((axle_x - 0.13, sy_c * 0.265, axle_z + 0.08))
        el_br = math.radians(-38.0)
        fb = Vector((math.cos(el_br), 0.0, -math.sin(el_br)))
        ub = Vector((math.sin(el_br), 0.0, math.cos(el_br)))
        carriage_parts.append(_add_oriented_box(
            f"hwacha_brace_{tag_c}",
            (0.34, 0.046, 0.050),
            _make_box_matrix(b_mid, fb, Vector((0.0, 1.0, 0.0)), ub),
            mat_dark_pine, cap_x=False,
        ))

    carriage_parts.append(_add_oriented_box(
        "hwacha_front_crossbar", (0.068, 0.55, 0.056),
        Matrix.Translation((axle_x + 0.15, 0.0, axle_z + 0.015)),
        mat_dark_pine, cap_y=False,
    ))
    carriage_parts.append(_add_oriented_box(
        "hwacha_rear_recoil_shoe", (0.096, 0.53, 0.058),
        Matrix.Translation((-0.39, 0.0, z_turn_top + 0.030)),
        mat_forged_iron, cap_z_bot=False,
    ))

    wheel_l_parts.append(_build_hwacha_wheel(
        "hwacha_wheel_L",
        center=(axle_x, +wheel_y, axle_z),
        radius=wheel_r, width=0.074, n_rim=10, n_spokes=8,
        mat_wood=mat_chestnut, mat_iron=mat_forged_iron, mat_bronze=mat_bronze,
    ))
    wheel_r_parts.append(_build_hwacha_wheel(
        "hwacha_wheel_R",
        center=(axle_x, -wheel_y, axle_z),
        radius=wheel_r, width=0.074, n_rim=10, n_spokes=8,
        mat_wood=mat_chestnut, mat_iron=mat_forged_iron, mat_bronze=mat_bronze,
    ))

    # --------------------------------------------------------------------------
    # 7. +38° NOSE-UP 100-ROCKET HONEYCOMB BOX (`LauncherBox`) & SINGIJEON VOLLEY
    # --------------------------------------------------------------------------
    # Note: From the 40.3° isometric camera, rest_elev_deg = 38.0° projects cleanly nose-UP
    # across all 4 turntable panels AND matches authentic Joseon high-angle rocket artillery!
    rest_elev_deg = 38.0
    box_pivot = Vector((axle_x, 0.0, trunnion_z))
    el_rad = math.radians(rest_elev_deg)
    fwd_ax = Vector((math.cos(el_rad), 0.0, +math.sin(el_rad)))   # points +X and steeply UPWARD +Z!
    side_ax = Vector((0.0, 1.0, 0.0))
    up_ax = Vector((-math.sin(el_rad), 0.0, +math.cos(el_rad)))   # leans back -X and UPWARD +Z!

    # Authentic Joseon `신기전 총통가틀` proportions: wide & tall chest, compact barrel depth
    box_len = 0.36   # along barrel axis (half = 0.180m)
    box_wy = 0.56    # wide 100-rocket frame across Y
    box_hz = 0.44    # tall launch rack perpendicular to barrel

    # Deep dark recessed honeycomb void core (`#141312`) + closed wooden rear fuse-chamber door!
    box_parts.append(_add_oriented_box(
        "launcher_dark_core",
        (0.030, box_wy - 0.056, box_hz - 0.056),
        _make_box_matrix(box_pivot + fwd_ax * (0.5 * box_len - 0.045), fwd_ax, side_ax, up_ax),
        mat_charcoal, cap_y=False, cap_z=False,
    ))
    box_parts.append(_add_oriented_box(
        "launcher_rear_backboard",
        (0.026, box_wy - 0.048, box_hz - 0.048),
        _make_box_matrix(box_pivot - fwd_ax * (0.5 * box_len - 0.020), fwd_ax, side_ax, up_ax),
        mat_dark_pine, cap_y=False, cap_z=False,
    ))

    # Rich oiled-chestnut outer wooden casing slabs forming deep front & rear bezels
    wall_t = 0.036
    for s_tag, d_up, d_y, sx_b, sy_b, sz_b in (
        ("top", +0.5 * (box_hz - wall_t), 0.0, box_len, box_wy, wall_t),
        ("bot", -0.5 * (box_hz - wall_t), 0.0, box_len, box_wy, wall_t),
        ("left", 0.0, +0.5 * (box_wy - wall_t), box_len, wall_t, box_hz - 1.5 * wall_t),
        ("right", 0.0, -0.5 * (box_wy - wall_t), box_len, wall_t, box_hz - 1.5 * wall_t),
    ):
        c_pos = box_pivot + up_ax * d_up + side_ax * d_y
        box_parts.append(_add_oriented_box(
            f"launcher_casing_{s_tag}",
            (sx_b, sy_b, sz_b),
            _make_box_matrix(c_pos, fwd_ax, side_ax, up_ax),
            mat_chestnut,
        ))

    # Dark Forged Charcoal-Iron Corner & Perimeter Straps on Front and Rear of LauncherBox
    for band_tag, f_off in (("front", +0.5 * box_len - 0.020), ("rear", -0.5 * box_len + 0.020)):
        b_c = box_pivot + fwd_ax * f_off
        for st_name, u_off, y_off, sy_b, sz_b, cy_cap, cz_cap in (
            ("t", +0.5 * box_hz + 0.004, 0.0, box_wy + 0.018, 0.016, True, True),
            ("b", -0.5 * box_hz - 0.004, 0.0, box_wy + 0.018, 0.016, True, True),
            ("l", 0.0, +0.5 * box_wy + 0.004, 0.016, box_hz + 0.018, True, False),
            ("r", 0.0, -0.5 * box_wy - 0.004, 0.016, box_hz + 0.018, True, False),
        ):
            p_st = b_c + up_ax * u_off + side_ax * y_off
            box_parts.append(_add_oriented_box(
                f"launcher_iron_{band_tag}_{st_name}",
                (0.038, sy_b, sz_b),
                _make_box_matrix(p_st, fwd_ax, side_ax, up_ax),
                mat_forged_iron,
                cap_y=cy_cap, cap_z=cz_cap,
            ))

    # Dense 8x7 (`56-Cell`!) Dark Honeycomb Launch Matrix (`총통가틀 격자판`) on Front Face
    inner_wy = box_wy - 2.0 * wall_t
    inner_hz = box_hz - 2.0 * wall_t
    front_grid_c = box_pivot + fwd_ax * (0.5 * box_len - 0.014)
    n_cols, n_rows = 8, 7
    for ci in range(1, n_cols):
        gy = -0.5 * inner_wy + (inner_wy * ci) / float(n_cols)
        p_m = front_grid_c + side_ax * gy
        box_parts.append(_add_oriented_box(
            f"honeycomb_v_{ci}",
            (0.024, 0.010, inner_hz),
            _make_box_matrix(p_m, fwd_ax, side_ax, up_ax),
            mat_dark_pine, cap_z=False, cap_x_neg=False,
        ))
    for ri in range(1, n_rows):
        gz = -0.5 * inner_hz + (inner_hz * ri) / float(n_rows)
        p_m = front_grid_c + up_ax * gz
        box_parts.append(_add_oriented_box(
            f"honeycomb_h_{ri}",
            (0.024, inner_wy, 0.010),
            _make_box_matrix(p_m, fwd_ax, side_ax, up_ax),
            mat_dark_pine, cap_y=False, cap_x_neg=False,
        ))

    # Rear Bronze Fuse Manifold (`화약 점화통`) across rear upper & lower fuse slots
    ign_c = box_pivot - fwd_ax * (0.5 * box_len + 0.016) + up_ax * (0.28 * box_hz)
    box_parts.append(_add_oriented_box(
        "launcher_fuse_manifold",
        (0.040, box_wy * 0.86, 0.040),
        _make_box_matrix(ign_c, fwd_ax, side_ax, up_ax),
        mat_bronze,
    ))

    # Fuse Ignition Spark Cluster (`FuseSpark` Bone: hidden inside box_pivot at rest,
    # leaps out to rear fuse manifold in Frame 02 Elevate & Fuse Spark!)
    spark_parts.append(_build_fuse_spark_starburst("fuse_spark_burst", box_pivot, mat_spark))

    # 21 Porcupine Singijeon Rockets distributed across the 8x7 honeycomb matrix:
    #   - 15 full collinear rockets split across 3 staggered salvo waves (5 in WaveA, 5 in WaveB, 5 in WaveC)
    #   - 6 extra front warheads attached to WaveC for maximum porcupine density in rest/aim!
    cell_dy = inner_wy / float(n_cols)
    cell_dz = inner_hz / float(n_rows)
    full_cells = [
        (0, 0), (3, 0), (6, 0),
        (1, 1), (4, 1), (7, 1),
        (0, 3), (3, 3), (5, 3),
        (1, 4), (4, 4), (7, 4),
        (0, 6), (3, 6), (6, 6),
    ]
    extra_front_cells = [
        (5, 0), (2, 2), (6, 2), (2, 5), (5, 5), (7, 6),
    ]
    wave_a_full: List[Tuple[float, float, float]] = []
    wave_b_full: List[Tuple[float, float, float]] = []
    wave_c_full: List[Tuple[float, float, float]] = []
    wave_c_extra: List[Tuple[float, float, float]] = []

    for idx_r, (c_idx, r_idx) in enumerate(full_cells):
        cy_cell = -0.5 * inner_wy + (c_idx + 0.5) * cell_dy
        cz_cell = -0.5 * inner_hz + (r_idx + 0.5) * cell_dz
        jolt = 0.016 * ((idx_r % 3) - 1)
        if idx_r % 3 == 0:
            wave_a_full.append((cy_cell, cz_cell, jolt))
        elif idx_r % 3 == 1:
            wave_b_full.append((cy_cell, cz_cell, jolt))
        else:
            wave_c_full.append((cy_cell, cz_cell, jolt))

    for idx_e, (c_idx, r_idx) in enumerate(extra_front_cells):
        cy_cell = -0.5 * inner_wy + (c_idx + 0.5) * cell_dy
        cz_cell = -0.5 * inner_hz + (r_idx + 0.5) * cell_dz
        wave_c_extra.append((cy_cell, cz_cell, 0.012 * ((idx_e % 2) - 0.5)))

    rockets_a_parts.append(_build_collinear_singijeon_wave(
        "singijeon_wave_a", box_pivot, fwd_ax, up_ax,
        full_offsets_yz=wave_a_full, front_only_offsets_yz=[],
        mat_steel_tip=mat_bright_steel, mat_ochre_tube=mat_ochre_tube,
        mat_flame=mat_flame, mat_bamboo=mat_bamboo, mat_feather=mat_feather,
    ))
    rockets_b_parts.append(_build_collinear_singijeon_wave(
        "singijeon_wave_b", box_pivot, fwd_ax, up_ax,
        full_offsets_yz=wave_b_full, front_only_offsets_yz=[],
        mat_steel_tip=mat_bright_steel, mat_ochre_tube=mat_ochre_tube,
        mat_flame=mat_flame, mat_bamboo=mat_bamboo, mat_feather=mat_feather,
    ))
    rockets_c_parts.append(_build_collinear_singijeon_wave(
        "singijeon_wave_c", box_pivot, fwd_ax, up_ax,
        full_offsets_yz=wave_c_full, front_only_offsets_yz=wave_c_extra,
        mat_steel_tip=mat_bright_steel, mat_ochre_tube=mat_ochre_tube,
        mat_flame=mat_flame, mat_bamboo=mat_bamboo, mat_feather=mat_feather,
    ))

    # --------------------------------------------------------------------------
    # 8. TAG RIGID BONES, VERIFY NATIVE TRIANGLE BUDGET, & BUILD 10-BONE ARMATURE
    # --------------------------------------------------------------------------
    C.tag_rigid_bone(root_parts, "Root")
    C.tag_rigid_bone(turntable_parts, "Turntable")
    C.tag_rigid_bone(carriage_parts, "Carriage")
    C.tag_rigid_bone(wheel_l_parts, "Wheel_L")
    C.tag_rigid_bone(wheel_r_parts, "Wheel_R")
    C.tag_rigid_bone(box_parts, "LauncherBox")
    C.tag_rigid_bone(spark_parts, "FuseSpark")
    C.tag_rigid_bone(rockets_a_parts, "Rockets_WaveA")
    C.tag_rigid_bone(rockets_b_parts, "Rockets_WaveB")
    C.tag_rigid_bone(rockets_c_parts, "Rockets_WaveC")

    all_parts = (
        root_parts
        + turntable_parts
        + carriage_parts
        + wheel_l_parts
        + wheel_r_parts
        + box_parts
        + spark_parts
        + rockets_a_parts
        + rockets_b_parts
        + rockets_c_parts
    )
    pre_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in all_parts)
    print(f"PRE_DECIMATE_NATIVE_TRIS:{pre_tris} (budget={max_tris})")

    tower_mesh = C.join_and_ground_meshes(
        all_parts,
        name="BallistaTowerMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    # Bone Layout:
    # Vertical bones (`tail = head + (0, 0, +L)`, roll = 0):
    #   - X_bone = +X_world (forward/backward recoil slide)
    #   - Y_bone = +Z_world (turntable yaw via rot_y)
    #   - Z_bone = -Y_world (elevation pitch UP via +rot_z; wheel rollback via +rot_z)
    # Barrel-aligned bones (`tail = head + fwd_ax * 0.25`):
    #   - Y_bone = fwd_ax (loc.y translates strictly collinearly along the elevated tubes!)
    r_tail = box_pivot + fwd_ax * 0.25
    bone_defs: List[C.BoneDef] = [
        ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.35), None, False),
        ("Turntable", (0.0, 0.0, z_turn_base), (0.0, 0.0, z_turn_base + 0.22), "Root", False),
        ("Carriage", (axle_x, 0.0, z_turn_top), (axle_x, 0.0, z_turn_top + 0.22), "Turntable", False),
        ("Wheel_L", (axle_x, +wheel_y, axle_z), (axle_x, +wheel_y, axle_z + 0.18), "Carriage", False),
        ("Wheel_R", (axle_x, -wheel_y, axle_z), (axle_x, -wheel_y, axle_z + 0.18), "Carriage", False),
        ("LauncherBox", (box_pivot.x, box_pivot.y, box_pivot.z), (box_pivot.x, box_pivot.y, box_pivot.z + 0.24), "Carriage", False),
        ("FuseSpark", (box_pivot.x, box_pivot.y, box_pivot.z), (box_pivot.x, box_pivot.y, box_pivot.z + 0.16), "LauncherBox", False),
        ("Rockets_WaveA", (box_pivot.x, box_pivot.y, box_pivot.z), (r_tail.x, r_tail.y, r_tail.z), "LauncherBox", False),
        ("Rockets_WaveB", (box_pivot.x, box_pivot.y, box_pivot.z), (r_tail.x, r_tail.y, r_tail.z), "LauncherBox", False),
        ("Rockets_WaveC", (box_pivot.x, box_pivot.y, box_pivot.z), (r_tail.x, r_tail.y, r_tail.z), "LauncherBox", False),
    ]
    arm_obj = C.create_armature("BallistaTowerRig", bone_defs)
    C.skin_mesh_to_armature(tower_mesh, arm_obj)

    # --------------------------------------------------------------------------
    # 9. AUTHOR NLA CLIPS: `Idle`, `Operate`, & `Attack` (Rest = +22° Nose-UP!)
    # --------------------------------------------------------------------------
    #`Idle` (24 frames): vigilant sentry scan (-10° <-> +12°), pitch +37° <-> +41° nose-UP!
    C.register_nla_clip(arm_obj, "Idle", 24, {
        "Turntable": [
            (1, (0.0, -10.0, 0.0)),
            (13, (0.0, +12.0, 0.0)),
            (24, (0.0, -10.0, 0.0)),
        ],
        "LauncherBox": [
            (1, (0.0, 0.0, -1.0)),   # +37.0° world pitch
            (13, (0.0, 0.0, +3.0)),  # +41.0° world pitch
            (24, (0.0, 0.0, -1.0)),
        ],
        "FuseSpark": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
            (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
        ],
        "Rockets_WaveA": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        ],
        "Rockets_WaveB": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        ],
        "Rockets_WaveC": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        ],
    })

    # `Operate` & `Attack` (33 frames -> quarter-cycle frames 1, 9, 17, 25):
    #   Frame 01 (f=1):  Turret slews -30°, box aims nose-UP at +19° (local -3°), carriage in battery (+0.03m)
    #   Frame 02 (f=9):  Turret sweeps to +35°, box elevates to +33° (local +11°), FuseSpark blazes at rear fuse manifold!
    #   Frame 03 (f=17): 3-WAVE STAGGERED SINGIJEON SALVO! WaveA (+1.10m), WaveB (+0.65m), WaveC (+0.26m) streak
    #                    forward along +35° barrel axis with fiery orange-yellow exhaust flame cones while Carriage
    #                    slides -0.22m backward (+0.03 -> -0.19m) and Wheels roll +50° backward!
    #   Frame 04 (f=25): Recoil damping & reset! Carriage at -0.07m returning forward, box resets to +19° nose-UP,
    #                    showing the crisp 8x7 (56-cell) empty dark honeycomb launch grid!
    operate_kfs = {
        "Turntable": [
            (1, (0.0, -30.0, 0.0)),
            (9, (0.0, +35.0, 0.0)),
            (17, (0.0, +34.0, 0.0)),
            (25, (0.0, +5.0, 0.0)),
            (33, (0.0, -30.0, 0.0)),
        ],
        "Carriage": [
            (1, (0.0, 0.0, 0.0), (+0.03, 0.0, 0.0)),
            (9, (0.0, 0.0, 0.0), (+0.03, 0.0, 0.0)),
            (14, (0.0, 0.0, 0.0), (+0.03, 0.0, 0.0)),
            (17, (0.0, 0.0, +4.5), (-0.19, 0.0, 0.0)),  # 0.22m crisp backward recoil slide!
            (25, (0.0, 0.0, +1.2), (-0.07, 0.0, 0.0)),
            (31, (0.0, 0.0, 0.0), (+0.03, 0.0, 0.0)),
            (33, (0.0, 0.0, 0.0), (+0.03, 0.0, 0.0)),
        ],
        "Wheel_L": [
            (1, (0.0, 0.0, -6.0)),
            (14, (0.0, 0.0, -6.0)),
            (17, (0.0, 0.0, +46.0)),
            (25, (0.0, 0.0, +17.0)),
            (31, (0.0, 0.0, -6.0)),
            (33, (0.0, 0.0, -6.0)),
        ],
        "Wheel_R": [
            (1, (0.0, 0.0, -6.0)),
            (14, (0.0, 0.0, -6.0)),
            (17, (0.0, 0.0, +46.0)),
            (25, (0.0, 0.0, +17.0)),
            (31, (0.0, 0.0, -6.0)),
            (33, (0.0, 0.0, -6.0)),
        ],
        "LauncherBox": [
            (1, (0.0, 0.0, +3.0)),    # +41.0° nose-UP (clearly upward even at -30° camera-facing slew!)
            (9, (0.0, 0.0, +8.0)),    # +46.0° steep salvo elevation
            (14, (0.0, 0.0, +8.5)),   # +46.5°
            (17, (0.0, 0.0, +10.0)),  # +48.0° salvo recoil peak
            (25, (0.0, 0.0, +1.0)),   # +39.0° nose-UP reset
            (33, (0.0, 0.0, +3.0)),   # +41.0° nose-UP loop end
        ],
        # FuseSpark (vertical bone child of LauncherBox: X=+X, Y=+Z, Z=-Y):
        # Blazes prominently at the rear upper fuse manifold in Frame 02!
        "FuseSpark": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
            (6, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
            (9, (20.0, 35.0, 15.0), (-0.21, +0.15, +0.18), (1.55, 1.55, 1.55)),
            (17, (45.0, 80.0, 25.0), (-0.20, +0.12, +0.10), (1.05, 1.05, 1.05)),
            (21, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
            (33, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.1, 0.1, 0.1)),
        ],
        "Rockets_WaveA": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (9, (0.0, 0.0, 0.0), (0.0, +0.02, 0.0), (1.0, 1.0, 1.0)),
            (12, (0.0, 0.0, 0.0), (0.0, +0.04, 0.0), (1.0, 1.0, 1.0)),
            (17, (0.0, 0.0, 0.0), (0.0, +1.10, 0.0), (1.0, 1.0, 1.0)),  # Lead salvo wave (+1.10m!)
            (20, (0.0, 0.0, 0.0), (0.0, +1.25, 0.0), (0.85, 0.85, 0.85)),
            (22, (0.0, 0.0, 0.0), (0.0, -0.04, 0.0), (0.08, 0.08, 0.08)),
            (28, (0.0, 0.0, 0.0), (0.0, -0.04, 0.0), (0.08, 0.08, 0.08)),
            (31, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (33, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        ],
        "Rockets_WaveB": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (9, (0.0, 0.0, 0.0), (0.0, +0.01, 0.0), (1.0, 1.0, 1.0)),
            (13, (0.0, 0.0, 0.0), (0.0, +0.03, 0.0), (1.0, 1.0, 1.0)),
            (17, (0.0, 0.0, 0.0), (0.0, +0.65, 0.0), (1.0, 1.0, 1.0)),  # Mid salvo wave (+0.65m!)
            (20, (0.0, 0.0, 0.0), (0.0, +0.92, 0.0), (0.85, 0.85, 0.85)),
            (22, (0.0, 0.0, 0.0), (0.0, -0.04, 0.0), (0.08, 0.08, 0.08)),
            (28, (0.0, 0.0, 0.0), (0.0, -0.04, 0.0), (0.08, 0.08, 0.08)),
            (31, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (33, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        ],
        "Rockets_WaveC": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (9, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (14, (0.0, 0.0, 0.0), (0.0, +0.02, 0.0), (1.0, 1.0, 1.0)),
            (17, (0.0, 0.0, 0.0), (0.0, +0.26, 0.0), (1.0, 1.0, 1.0)),  # Emerging wave (+0.26m!)
            (20, (0.0, 0.0, 0.0), (0.0, +0.60, 0.0), (0.85, 0.85, 0.85)),
            (22, (0.0, 0.0, 0.0), (0.0, -0.04, 0.0), (0.08, 0.08, 0.08)),
            (28, (0.0, 0.0, 0.0), (0.0, -0.04, 0.0), (0.08, 0.08, 0.08)),
            (31, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
            (33, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        ],
    }
    C.register_nla_clip(arm_obj, "Operate", 33, operate_kfs)
    C.register_nla_clip(arm_obj, "Attack", 33, operate_kfs)

    # --------------------------------------------------------------------------
    # 10. RENDER CONTACT SHEET (`operating_building`) & EXPORT VERIFIED `.GLB`
    # --------------------------------------------------------------------------
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, tower_mesh],
            title="JOSEON SINGIJEON HWACHA BASTION (2X2 DEFENSE TOWER)",
            subtitle="IMJIN WAR 1592 / BATTERED GRANITE FORTRESS & 100-ROCKET HWACHA",
            mode="operating_building",
            arm_obj=arm_obj,
            anim_frames=[
                ("01 SLEW -30° & AIM", "Operate", 1),
                ("02 ELEVATE & FUSE SPARK", "Operate", 9),
                ("03 ROCKET SALVO & RECOIL", "Operate", 17),
                ("04 RECOIL & RESET", "Operate", 25),
            ],
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, tower_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Operate"],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War Joseon ballista_tower (.glb + contact sheet)")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "ballista_tower_round_2.glb"),
        help="Output .glb file path",
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "ballista_tower_round_2_compare.png"),
        help="Output contact sheet .png file path",
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_ballista_tower(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
