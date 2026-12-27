#!/usr/bin/env python3
"""
Imjin War (1592) Sengoku Teppo Ashigaru Arquebusier (`spitter`) Procedural Builder & Rigger — Round 3.

Round 3 Refinements (Strict <= 600 Triangles, ZERO Decimate, min_y = 0.000):
  1) Zero Z-fighting anywhere: replaced twisted side-quads on Sode/Kusazuri plates with true
     24-28mm thick parallel-offset manifold armor plates, and offset the left-hip Wakizashi
     scabbard >= 35mm clear of the back-left Kusazuri tasset.
  2) True two-handed rifle carry across all 4 Turntable views (45°/135°/225°/315°), Idle 1-2,
     Move 1-4, and Attack 1-4: Left arm reaches high and forward across the chest (`elbow z ~1.16m`,
     never hanging down by the left hip!) to grip the mid-barrel wooden fore-stock (`0.46-0.52m`).
  3) Charcoal-steel lacquered iron albedo (`Okegawa-do`, `Sode`, `Kusazuri`) calibrated so 3D armor
     facets catch directional studio light cleanly (zero crushed pure-black voids or neon-red stripes).
  4) Refined `Jingasa` & `Tanegashima` details: thin dark-crimson outer brim lip, higher/tilted
     seating revealing face & cheek-weld, elongated `-0.33m` curved wooden Tanegashima buttstock
     protruding behind the right hand, proud-mounted gleaming brass receiver lockplate, and a
     compact glowing orange-amber ember tip on the front-left waist matchcord.
  5) Sharp `ATTACK 1 (CHEEK AIM)` vs `ATTACK 2 (MATCH FIRE)` contrast: horizontal lifted right
     elbow & extended forward left hand on `ATTACK 1`, followed by a deeper braced crouch, initial
     breech kick, and a 6-tri emissive muzzle flash mesh bursting on `ATTACK 2` (hidden inside the
     barrel bore in all other frames).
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

from builders_joseon import _joseon_common as C


# ==============================================================================
# CRISP FACETED ZERO-Z-FIGHTING BMESH HELPERS (<= 600 TRIS, ZERO DECIMATE)
# ==============================================================================

def _set_shading(obj: bpy.types.Object, smooth: bool = False) -> bpy.types.Object:
    for p in obj.data.polygons:
        p.use_smooth = smooth
    return obj


def _add_prism_limb(
    name: str,
    p0: Sequence[float],
    p1: Sequence[float],
    profile: Sequence[Tuple[float, float, int]],
    sides: int = 5,
    phase_rad: float = 0.0,
    ellipticity: Tuple[float, float] = (1.0, 1.0),
    cap_domes: Tuple[float, float] = (0.42, 0.42),
    cap_ends: Tuple[bool, bool] = (True, True),
    materials: Sequence[bpy.types.Material] = (),
    smooth: bool = False,
) -> bpy.types.Object:
    """
    Faceted low-segment prism limb or armor torso along p0 -> p1 with overlapping
    joint end-domes and sharp material boundaries.
    """
    bm = bmesh.new()
    v0 = Vector((float(p0[0]), float(p0[1]), float(p0[2])))
    v1 = Vector((float(p1[0]), float(p1[1]), float(p1[2])))
    axis = v1 - v0
    seg_len = max(1e-4, axis.length)
    w_dir = axis / seg_len

    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    ex, ey = float(ellipticity[0]), float(ellipticity[1])
    n_s = max(3, int(sides))

    rings: List[List[bmesh.types.BMVert]] = []
    for t_val, rad, _ in profile:
        c_pt = v0 + w_dir * (seg_len * float(t_val))
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s) + float(phase_rad)
            pt = c_pt + u_dir * (rad * ex * math.cos(ang)) + v_dir * (rad * ey * math.sin(ang))
            row.append(bm.verts.new(pt))
        rings.append(row)

    r_first = float(profile[0][1])
    r_last = float(profile[-1][1])
    m_first = int(profile[0][2])
    m_last = int(profile[-1][2])

    if cap_ends[0]:
        if cap_domes[0] > 0.01:
            p_start = bm.verts.new(v0 + w_dir * (seg_len * float(profile[0][0]) - r_first * float(cap_domes[0])))
            for i in range(n_s):
                ni = (i + 1) % n_s
                bm.faces.new((p_start, rings[0][ni], rings[0][i])).material_index = m_first
        else:
            bm.faces.new(list(reversed(rings[0]))).material_index = m_first

    for r_i in range(len(rings) - 1):
        m_idx = int(profile[r_i][2])
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((rings[r_i][i], rings[r_i][ni], rings[r_i + 1][ni], rings[r_i + 1][i])).material_index = m_idx

    if cap_ends[1]:
        if cap_domes[1] > 0.01:
            p_end = bm.verts.new(v0 + w_dir * (seg_len * float(profile[-1][0]) + r_last * float(cap_domes[1])))
            for i in range(n_s):
                ni = (i + 1) % n_s
                bm.faces.new((rings[-1][i], rings[-1][ni], p_end)).material_index = m_last
        else:
            bm.faces.new(rings[-1]).material_index = m_last

    obj = C.create_mesh_obj(name, bm, material=list(materials))
    return _set_shading(obj, smooth)


def _add_waraji_tabi_foot(
    name: str,
    ankle_x: float,
    ankle_y: float,
    mat_tabi: bpy.types.Material,
    mat_straw: bpy.types.Material,
    mat_strap: bpy.types.Material,
) -> bpy.types.Object:
    """
    Japanese split-toe white `Tabi` sock over a golden woven straw `Waraji` sandal sole
    (z = 0.000..0.030m) with raised crossed straw sandal straps over the instep (22 tris).
    """
    bm = bmesh.new()
    quad_sole = [
        (-0.052, +0.064),
        (+0.052, +0.064),
        (+0.058, -0.152),
        (-0.058, -0.152),
    ]
    quad_mid = [
        (-0.050, +0.062, 0.030),
        (+0.050, +0.062, 0.030),
        (+0.055, -0.150, 0.030),
        (-0.055, -0.150, 0.030),
    ]
    quad_top = [
        (-0.034, +0.042, 0.080),
        (+0.034, +0.042, 0.080),
        (+0.030, -0.122, 0.044),
        (-0.030, -0.122, 0.044),
    ]
    vb = [bm.verts.new((ankle_x + x, ankle_y + y, 0.0)) for x, y in quad_sole]
    vm = [bm.verts.new((ankle_x + x, ankle_y + y, z)) for x, y, z in quad_mid]
    vt = [bm.verts.new((ankle_x + x, ankle_y + y, z)) for x, y, z in quad_top]

    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((vb[i], vb[ni], vm[ni], vm[i])).material_index = 1
        bm.faces.new((vm[i], vm[ni], vt[ni], vt[i])).material_index = 0
    bm.faces.new(list(reversed(vb))).material_index = 1
    bm.faces.new(vt).material_index = 0

    # Raised Waraji sandal strap chevron (> 8mm proud of Tabi top so zero Z-fighting! 2 tris)
    st_l = bm.verts.new((ankle_x - 0.046, ankle_y - 0.025, 0.038))
    st_r = bm.verts.new((ankle_x + 0.046, ankle_y - 0.025, 0.038))
    st_f = bm.verts.new((ankle_x, ankle_y - 0.126, 0.058))
    st_top = bm.verts.new((ankle_x, ankle_y - 0.035, 0.086))
    bm.faces.new((st_l, st_f, st_top)).material_index = 2
    bm.faces.new((st_f, st_r, st_top)).material_index = 2

    return _set_shading(C.create_mesh_obj(name, bm, material=[mat_tabi, mat_straw, mat_strap]), False)


def _add_clean_armor_plate(
    name: str,
    top_center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    w_top: float,
    w_bot: float,
    height: float,
    thick: float,
    include_back_face: bool,
    mat_lacquer: bpy.types.Material,
    mat_crimson: bpy.types.Material,
) -> bpy.types.Object:
    """
    True parallel-offset thick armor plate (`thick >= 0.026m` everywhere between front & back
    planes, ZERO twisted bowtie quads, ZERO coplanar Z-fighting at any angle!).
      - Front upper quad: charcoal-lacquer iron (2 tris)
      - Front stepped lower quad: crimson-laced hem (2 tris, stepped +5mm outward!)
      - Top, bottom, and side thickness bevels (10 tris) + optional back quad (2 tris).
    Exact cost: 16 tris (`include_back_face=True` for Sode) or 14 tris (`False` for Kusazuri).
    """
    bm = bmesh.new()
    th = max(0.024, float(thick))
    h_mid = -0.68 * height
    h_bot = -height
    w_mid = w_top * 0.32 + w_bot * 0.68

    # Front plane at y = -0.5*th (lower crimson tier stepped outward -5mm for crisp 3D relief!)
    vt_f0 = bm.verts.new((-0.5 * w_top, -0.5 * th, 0.0))
    vt_f1 = bm.verts.new((+0.5 * w_top, -0.5 * th, 0.0))
    vm_f0 = bm.verts.new((-0.5 * w_mid, -0.5 * th - 0.005, h_mid))
    vm_f1 = bm.verts.new((+0.5 * w_mid, -0.5 * th - 0.005, h_mid))
    vb_f0 = bm.verts.new((-0.5 * w_bot, -0.5 * th - 0.007, h_bot))
    vb_f1 = bm.verts.new((+0.5 * w_bot, -0.5 * th - 0.007, h_bot))

    # Parallel back plane full `th` (+26..33mm) behind front plane -> impossible to Z-fight!
    vt_b0 = bm.verts.new((-0.46 * w_top, +0.5 * th, 0.0))
    vt_b1 = bm.verts.new((+0.46 * w_top, +0.5 * th, 0.0))
    vb_b0 = bm.verts.new((-0.46 * w_bot, +0.5 * th, h_bot))
    vb_b1 = bm.verts.new((+0.46 * w_bot, +0.5 * th, h_bot))

    bm.faces.new((vt_f0, vm_f0, vm_f1, vt_f1)).material_index = 0  # Front upper charcoal lacquer
    bm.faces.new((vm_f0, vb_f0, vb_f1, vm_f1)).material_index = 1  # Front lower crimson hem
    bm.faces.new((vt_b0, vt_f0, vt_f1, vt_b1)).material_index = 0  # Top thickness rim
    bm.faces.new((vb_f0, vb_b0, vb_b1, vb_f1)).material_index = 1  # Bottom thickness rim
    # Planar left side (quad + tri, zero bowtie!)
    bm.faces.new((vt_b0, vb_b0, vm_f0, vt_f0)).material_index = 0
    bm.faces.new((vm_f0, vb_b0, vb_f0)).material_index = 1
    # Planar right side (quad + tri, zero bowtie!)
    bm.faces.new((vt_f1, vm_f1, vb_b1, vt_b1)).material_index = 0
    bm.faces.new((vm_f1, vb_f1, vb_b1)).material_index = 1

    if include_back_face:
        bm.faces.new((vt_b1, vt_b0, vb_b0, vb_b1)).material_index = 0

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(top_center)) @ rot_m, verts=list(bm.verts))
    return _set_shading(C.create_mesh_obj(name, bm, material=[mat_lacquer, mat_crimson]), False)


def _add_head_jingasa_shikoro(
    head_base: Vector,
    mat_skin: bpy.types.Material,
    mat_lacquer: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    mat_hood: bpy.types.Material,
    mat_brass: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build:
      1) Warm skin-toned faceted head (`mat_skin`) with clear jaw/nose/cheek-weld visibility
         and dark mustache accent — 24 tris
      2) Sleek 10-sided conical charcoal-lacquer `Jingasa` seated slightly higher (`+0.175m`)
         and tilted `-10°` back with a thin subtle crimson rim lip (`r * 0.962`) & brass finial — 39 tris
      3) Seamless 3-panel flared crimson `Shikoro` neck-guard skirt covering sides & back — 20 tris.
    """
    objs: List[bpy.types.Object] = []

    # 1. Warm Skin-Toned Head (24 tris)
    bm_head = bmesh.new()
    n_h = 5
    h_rings_spec = [
        (head_base.z - 0.010, head_base.y - 0.012, 0.060),
        (head_base.z + 0.050, head_base.y - 0.036, 0.088),
        (head_base.z + 0.132, head_base.y - 0.038, 0.094),
    ]
    h_rings = []
    for zz, cy, rad in h_rings_spec:
        row = []
        for i in range(n_h):
            ang = -0.5 * math.pi + (2.0 * math.pi * i) / float(n_h)
            row.append(bm_head.verts.new((rad * 0.86 * math.cos(ang), cy + rad * 1.08 * math.sin(ang), zz)))
        h_rings.append(row)
    crown = bm_head.verts.new((0.0, head_base.y - 0.015, head_base.z + 0.198))
    for ri in range(len(h_rings) - 1):
        for i in range(n_h):
            ni = (i + 1) % n_h
            bm_head.faces.new((h_rings[ri][i], h_rings[ri][ni], h_rings[ri + 1][ni], h_rings[ri + 1][i])).material_index = 0
    for i in range(n_h):
        ni = (i + 1) % n_h
        bm_head.faces.new((h_rings[-1][i], h_rings[-1][ni], crown)).material_index = 0

    # Mustache wedge (> 10mm proud of upper lip so zero Z-fighting! 4 tris)
    my = head_base.y - 0.138
    mz = head_base.z + 0.078
    mv_c = bm_head.verts.new((0.0, my - 0.012, mz + 0.012))
    mv_b = bm_head.verts.new((0.0, my + 0.008, mz - 0.006))
    mv_l = bm_head.verts.new((+0.048, my + 0.020, mz - 0.010))
    mv_r = bm_head.verts.new((-0.048, my + 0.020, mz - 0.010))
    bm_head.faces.new((mv_c, mv_b, mv_l)).material_index = 1
    bm_head.faces.new((mv_c, mv_r, mv_b)).material_index = 1
    bm_head.faces.new((mv_c, mv_l, mv_r)).material_index = 1
    bm_head.faces.new((mv_b, mv_r, mv_l)).material_index = 1

    objs.append(_set_shading(C.create_mesh_obj("head_face", bm_head, material=[mat_skin, mat_lacquer]), False))

    # 2. Sleek 10-Sided Conical Jingasa seated higher (+0.175m) & tilted -10.5 deg back,
    #    with a thin refined crimson outer lip (`0.962 * r`, ~9mm instead of bulky red ring!)
    bm = bmesh.new()
    segs = 10
    r = 0.264
    h = 0.164
    hat_c = Vector((0.0, head_base.y + 0.004, head_base.z + 0.175))
    ring_rim = [
        bm.verts.new((r * math.cos(2.0 * math.pi * i / segs), r * math.sin(2.0 * math.pi * i / segs), 0.0))
        for i in range(segs)
    ]
    ring_inner = [
        bm.verts.new((r * 0.962 * math.cos(2.0 * math.pi * i / segs), r * 0.962 * math.sin(2.0 * math.pi * i / segs), 0.008))
        for i in range(segs)
    ]
    apex = bm.verts.new((0.0, 0.0, h * 0.94))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((ring_rim[i], ring_rim[ni], ring_inner[ni], ring_inner[i])).material_index = 1
        bm.faces.new((ring_inner[i], ring_inner[ni], apex)).material_index = 0

    # Brass tehen finial pyramid on apex (3 tris, offset +10mm above cone surface)
    fin_top = bm.verts.new((0.0, 0.0, h * 1.07))
    fin_ring = [
        bm.verts.new((0.042 * math.cos(2.0 * math.pi * k / 3.0), 0.042 * math.sin(2.0 * math.pi * k / 3.0), h * 0.86))
        for k in range(3)
    ]
    for k in range(3):
        bm.faces.new((fin_ring[k], fin_ring[(k + 1) % 3], fin_top)).material_index = 2

    # Dark underside cone offset +10mm inside brim so zero Z-fighting with top slope (6 tris)
    u_segs = 6
    under_rim = [
        bm.verts.new((r * 0.88 * math.cos(2.0 * math.pi * i / u_segs), r * 0.88 * math.sin(2.0 * math.pi * i / u_segs), 0.012))
        for i in range(u_segs)
    ]
    under_c = bm.verts.new((0.0, 0.0, 0.078))
    for i in range(u_segs):
        ni = (i + 1) % u_segs
        bm.faces.new((under_rim[ni], under_rim[i], under_c)).material_index = 0

    rot_m = Euler((math.radians(-10.5), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(hat_c) @ rot_m, verts=list(bm.verts))
    objs.append(_set_shading(C.create_mesh_obj("jingasa_helmet", bm, material=[mat_lacquer, mat_crimson, mat_brass]), False))

    # 3. Seamless 3-Panel Flared Crimson `Shikoro` Neck-Guard Skirt (`thick = 35mm`, 20 tris)
    bm_sh = bmesh.new()
    sh_angles = [-18.0, 54.0, 126.0, 198.0]
    vt_list, vo_list, vi_list = [], [], []
    for ad in sh_angles:
        ar = math.radians(ad)
        ca, sa = math.cos(ar), math.sin(ar)
        vt_list.append(bm_sh.verts.new((0.122 * ca, head_base.y + 0.122 * sa, hat_c.z - 0.004)))
        vo_list.append(bm_sh.verts.new((0.205 * ca, head_base.y + 0.205 * sa, head_base.z - 0.018)))
        vi_list.append(bm_sh.verts.new((0.155 * ca, head_base.y + 0.155 * sa, head_base.z - 0.004)))
    for k in range(len(sh_angles) - 1):
        bm_sh.faces.new((vt_list[k], vo_list[k], vo_list[k + 1], vt_list[k + 1]))
        bm_sh.faces.new((vo_list[k], vi_list[k], vi_list[k + 1], vo_list[k + 1]))
        bm_sh.faces.new((vt_list[k + 1], vi_list[k + 1], vi_list[k], vt_list[k]))
    bm_sh.faces.new((vt_list[0], vi_list[0], vo_list[0]))
    bm_sh.faces.new((vt_list[-1], vo_list[-1], vi_list[-1]))
    objs.append(_set_shading(C.create_mesh_obj("shikoro_neck_guard", bm_sh, material=mat_hood), False))

    return objs


def _add_closed_strap_loop(
    name: str,
    waypoints: Sequence[Tuple[float, float, float]],
    radius: float,
    material: bpy.types.Material,
    closed: bool = True,
) -> bpy.types.Object:
    """3-sided crisp low-poly bandolier strap or matchcord loop."""
    bm = bmesh.new()
    pts = [Vector(p) for p in waypoints]
    n = len(pts)
    loops = []
    for i, pt in enumerate(pts):
        if closed:
            tang = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        else:
            if i == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[i + 1] - pts[i - 1]).normalized()
        out_dir = Vector((pt.x, pt.y, 0.0))
        out_dir = Vector((0.0, -1.0, 0.0)) if out_dir.length < 1e-4 else out_dir.normalized()
        side = tang.cross(out_dir)
        side = Vector((1.0, 0.0, 0.0)) if side.length < 1e-4 else side.normalized()
        out_n = side.cross(tang).normalized()

        v0 = bm.verts.new(pt - side * (radius * 1.35) - out_n * (radius * 0.20))
        v1 = bm.verts.new(pt + side * (radius * 1.35) - out_n * (radius * 0.20))
        v2 = bm.verts.new(pt + out_n * (radius * 1.20))
        loops.append((v0, v1, v2))

    seg_count = n if closed else (n - 1)
    for i in range(seg_count):
        ni = (i + 1) % n
        a, b = loops[i], loops[ni]
        for k in range(3):
            nk = (k + 1) % 3
            bm.faces.new((a[k], a[nk], b[nk], b[k]))

    if not closed:
        bm.faces.new((loops[0][2], loops[0][1], loops[0][0]))
        bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2]))

    return _set_shading(C.create_mesh_obj(name, bm, material=material), False)


def _add_ember_tip(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """6-triangle compact glowing orange-amber matchcord ember tip."""
    bm = bmesh.new()
    cx, cy, cz = center
    r = float(radius)
    vt = bm.verts.new((cx, cy, cz + r * 1.25))
    vb = bm.verts.new((cx, cy, cz - r * 1.25))
    ring = [
        bm.verts.new((cx + r * math.cos(2.0 * math.pi * k / 3.0), cy + r * math.sin(2.0 * math.pi * k / 3.0), cz))
        for k in range(3)
    ]
    for i in range(3):
        ni = (i + 1) % 3
        bm.faces.new((ring[i], ring[ni], vt))
        bm.faces.new((ring[ni], ring[i], vb))
    return _set_shading(C.create_mesh_obj(name, bm, material=material), False)


def _add_ammo_pouch(
    name: str,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot_z_deg: float,
    mat_pouch: bpy.types.Material,
    mat_brass: bpy.types.Material,
) -> bpy.types.Object:
    """12-triangle Sengoku leather Dou-ran cartridge box."""
    bm = bmesh.new()
    hw, hd, hh = 0.5 * size[0], 0.5 * size[1], 0.5 * size[2]
    verts = [
        bm.verts.new((-hw, -hd, -hh)),
        bm.verts.new((+hw, -hd, -hh)),
        bm.verts.new((+hw * 1.08, +hd * 1.14, -hh * 0.92)),
        bm.verts.new((-hw * 1.08, +hd * 1.14, -hh * 0.92)),
        bm.verts.new((-hw * 1.05, -hd * 0.95, +hh)),
        bm.verts.new((+hw * 1.05, -hd * 0.95, +hh)),
        bm.verts.new((+hw * 1.14, +hd * 1.20, +hh * 0.85)),
        bm.verts.new((-hw * 1.14, +hd * 1.20, +hh * 0.85)),
    ]
    faces = [
        ((verts[4], verts[5], verts[6], verts[7]), 1),
        ((verts[0], verts[3], verts[2], verts[1]), 0),
        ((verts[2], verts[3], verts[7], verts[6]), 0),
        ((verts[0], verts[1], verts[5], verts[4]), 0),
        ((verts[1], verts[2], verts[6], verts[5]), 0),
        ((verts[3], verts[0], verts[4], verts[7]), 0),
    ]
    for vs, midx in faces:
        bm.faces.new(vs).material_index = midx
    rot_m = Euler((math.radians(-10.0), 0.0, math.radians(rot_z_deg)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return _set_shading(C.create_mesh_obj(name, bm, material=[mat_pouch, mat_brass]), False)


def _add_wakizashi(
    hip_pos: Tuple[float, float, float],
    mat_lacquer: bpy.types.Material,
    mat_brass: bpy.types.Material,
    mat_crimson: bpy.types.Material,
) -> bpy.types.Object:
    """
    14-triangle Wakizashi backup sword in black-lacquered scabbard mounted >= 35mm
    OUTSIDE the back-left Kusazuri tasset so zero scabbard Z-fighting ever occurs!
    """
    bm = bmesh.new()
    stations = [
        (-0.15, 0.017, 0.024),
        (-0.01, 0.028, 0.036),
        (+0.46, 0.012, 0.018),
    ]
    rings = []
    for zz, rx, rz_h in stations:
        cz = 0.016 * (zz * zz)
        rings.append([
            bm.verts.new((0.0, cz + rz_h, zz)),
            bm.verts.new((-rx, cz - rz_h * 0.7, zz)),
            bm.verts.new((+rx, cz - rz_h * 0.7, zz)),
        ])
    band_mats = [2, 0]
    for ri in range(len(stations) - 1):
        midx = band_mats[ri]
        for i in range(3):
            ni = (i + 1) % 3
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = midx
    bm.faces.new((rings[0][2], rings[0][1], rings[0][0])).material_index = 1
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2])).material_index = 1

    dir_vec = Vector((+0.26, +0.80, -0.54)).normalized()
    rot_q = Vector((0.0, 0.0, 1.0)).rotation_difference(dir_vec)
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation(Vector(hip_pos)) @ rot_q.to_matrix().to_4x4(),
        verts=list(bm.verts),
    )
    return _set_shading(C.create_mesh_obj("wakizashi_sword", bm, material=[mat_lacquer, mat_brass, mat_crimson]), False)


def _add_tanegashima_and_flash(
    weapon_bone_matrix: Matrix,
    flash_bone_matrix: Matrix,
    mat_stock: bpy.types.Material,
    mat_barrel: bpy.types.Material,
    mat_brass: bpy.types.Material,
    mat_flash: bpy.types.Material,
) -> Tuple[List[bpy.types.Object], bpy.types.Object]:
    """
    Build the Sengoku Tanegashima Matchlock Arquebus (`다네가시마 조총`):
      1) Elongated curved wooden cheek-buttstock (`-0.335m` behind grip!) + deep full-length
         wooden fore-stock (`+0.78m` forward) — 20 tris
      2) Thickened octagonal-faceted steel barrel with wide gleaming brass barrel band &
         flared brass muzzle — 36 tris
      3) Proud-mounted gleaming brass receiver lockplate (`x = -0.036..-0.056m`, >= 18mm proud
         of right stock face so zero Z-fighting!) — 8 tris
      4) 6-triangle emissive `MuzzleFlash` blast cone tucked inside the opaque barrel bore at
         scale=(1,1,1) and burst out ONLY on `ATTACK 2 (MATCH FIRE)`!
    """
    objs: List[bpy.types.Object] = []

    # 1. Elongated Curved Wooden Cheek-Buttstock (-0.335m behind grip!) & Deep Forestock (20 tris)
    bm_s = bmesh.new()
    poly_side = [
        (-0.335, -0.175, 0.036),  # 0: elongated curved cheek-butt bottom toe
        (-0.345, -0.045, 0.033),  # 1: elongated cheek-butt top heel
        (-0.015, +0.026, 0.034),  # 2: wrist comb at right trigger hand
        (+0.780, +0.024, 0.026),  # 3: front tip top of full-length forestock
        (+0.750, -0.032, 0.024),  # 4: front tip bottom of deep forestock
        (+0.030, -0.072, 0.034),  # 5: lower pistol-grip swell
    ]
    vl = [bm_s.verts.new((+hw, ly, lz)) for ly, lz, hw in poly_side]
    vr = [bm_s.verts.new((-hw, ly, lz)) for ly, lz, hw in poly_side]
    n_p = len(poly_side)
    for i in range(n_p):
        ni = (i + 1) % n_p
        bm_s.faces.new((vl[ni], vl[i], vr[i], vr[ni]))
    bm_s.faces.new((vl[0], vl[1], vl[2], vl[5]))
    bm_s.faces.new((vl[2], vl[3], vl[4], vl[5]))
    bm_s.faces.new((vr[0], vr[5], vr[2], vr[1]))
    bm_s.faces.new((vr[2], vr[5], vr[4], vr[3]))
    bmesh.ops.transform(bm_s, matrix=weapon_bone_matrix, verts=list(bm_s.verts))
    objs.append(_set_shading(C.create_mesh_obj("tanegashima_stock", bm_s, material=mat_stock), False))

    # 2. Thickened Steel Barrel + Wide Gleaming Brass Barrel Band + Flared Brass Muzzle (36 tris)
    bm_b = bmesh.new()
    bz = 0.048
    b_stations = [
        (-0.020, 0.039, 0),  # Breech & rear steel barrel
        (+0.540, 0.038, 1),  # Wide gleaming Brass Barrel Band (ahead of left hand!)
        (+0.640, 0.046, 0),  # Front steel barrel
        (+0.915, 0.038, 1),  # Flared gleaming Brass Muzzle collar
        (+1.025, 0.056, 1),  # Muzzle crown
    ]
    b_rings = []
    for ly, rad, _ in b_stations:
        row = []
        for i in range(4):
            ang = (2.0 * math.pi * i) / 4.0 + math.pi * 0.25
            row.append(bm_b.verts.new((rad * math.cos(ang), ly, bz + rad * math.sin(ang))))
        b_rings.append(row)
    for ri in range(len(b_stations) - 1):
        midx = b_stations[ri][2]
        for i in range(4):
            ni = (i + 1) % 4
            bm_b.faces.new((b_rings[ri][ni], b_rings[ri][i], b_rings[ri + 1][i], b_rings[ri + 1][ni])).material_index = midx
    bm_b.faces.new(b_rings[0]).material_index = 1
    bm_b.faces.new(list(reversed(b_rings[-1]))).material_index = 0
    bmesh.ops.transform(bm_b, matrix=weapon_bone_matrix, verts=list(bm_b.verts))
    objs.append(_set_shading(C.create_mesh_obj("tanegashima_barrel", bm_b, material=[mat_barrel, mat_brass]), False))

    # 3. Proud-Mounted Gleaming Brass Receiver Lockplate & Serpentine (`x = -0.036..-0.058`, 8 tris)
    bm_l = bmesh.new()
    v_f = [
        bm_l.verts.new((-0.036, +0.02, -0.032)),
        bm_l.verts.new((-0.058, +0.02, +0.008)),
        bm_l.verts.new((-0.048, +0.06, +0.080)),
    ]
    v_b = [
        bm_l.verts.new((-0.036, +0.26, -0.022)),
        bm_l.verts.new((-0.055, +0.26, +0.010)),
        bm_l.verts.new((-0.045, +0.22, +0.058)),
    ]
    for k in range(3):
        nk = (k + 1) % 3
        bm_l.faces.new((v_f[nk], v_f[k], v_b[k], v_b[nk]))
    bm_l.faces.new((v_f[0], v_f[1], v_f[2]))
    bm_l.faces.new((v_b[2], v_b[1], v_b[0]))
    bmesh.ops.transform(bm_l, matrix=weapon_bone_matrix, verts=list(bm_l.verts))
    objs.append(_set_shading(C.create_mesh_obj("tanegashima_brass_lock", bm_l, material=mat_brass), False))

    # 4. 6-Triangle Solid 3D Emissive Muzzle Flame Bipyramid (tucked inside opaque barrel bore at scale=1!)
    bm_fl = bmesh.new()
    fl_r = 0.016
    vt_fl = bm_fl.verts.new((0.0, +0.024, 0.0))
    vb_fl = bm_fl.verts.new((0.0, -0.010, 0.0))
    fl_ring = [
        bm_fl.verts.new((fl_r * math.cos(2.0 * math.pi * k / 3.0), +0.005, fl_r * math.sin(2.0 * math.pi * k / 3.0)))
        for k in range(3)
    ]
    for k in range(3):
        nk = (k + 1) % 3
        bm_fl.faces.new((fl_ring[k], fl_ring[nk], vt_fl))
        bm_fl.faces.new((fl_ring[nk], fl_ring[k], vb_fl))
    bmesh.ops.transform(bm_fl, matrix=flash_bone_matrix, verts=list(bm_fl.verts))
    flash_obj = _set_shading(C.create_mesh_obj("tanegashima_muzzle_flash", bm_fl, material=mat_flash), False)

    return objs, flash_obj


# ==============================================================================
# TWO-BONE WORLD-SPACE ARM IK SOLVER WITH VERIFIED TWO-HANDED FORESTOCK GRIP
# ==============================================================================

def _make_bone_matrix(head_pos: Vector, y_dir: Vector, z_hint: Vector) -> Matrix:
    y_ax = y_dir.normalized()
    x_ax = y_ax.cross(z_hint)
    if x_ax.length < 1e-5:
        fallback = Vector((1.0, 0.0, 0.0)) if abs(y_ax.x) < 0.9 else Vector((0.0, 0.0, 1.0))
        x_ax = y_ax.cross(fallback)
    x_ax.normalize()
    z_ax = x_ax.cross(y_ax).normalized()
    m = Matrix.Identity(4)
    m[0][0], m[1][0], m[2][0] = x_ax.x, x_ax.y, x_ax.z
    m[0][1], m[1][1], m[2][1] = y_ax.x, y_ax.y, y_ax.z
    m[0][2], m[1][2], m[2][2] = z_ax.x, z_ax.y, z_ax.z
    m[0][3], m[1][3], m[2][3] = head_pos.x, head_pos.y, head_pos.z
    return m


def _solve_arm_ik_world(
    arm_obj: bpy.types.Object,
    side: str,
    wrist_target: Vector,
    pole_offset: Vector,
) -> Vector:
    """Solve 2-bone arm IK and return actual forearm unit direction."""
    pb_u = arm_obj.pose.bones[f"{side}_UpperArm"]
    pb_f = arm_obj.pose.bones[f"{side}_ForeArm"]
    bpy.context.view_layer.update()

    S = pb_u.head.copy()
    L1 = pb_u.bone.length
    L2 = pb_f.bone.length

    to_t = wrist_target - S
    dist_raw = max(1e-4, to_t.length)
    u_dir = to_t / dist_raw
    d = max(abs(L1 - L2) + 0.02, min((L1 + L2) * 0.992, dist_raw))

    cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    pole_v = pole_offset - u_dir * pole_offset.dot(u_dir)
    pole_v = Vector((0.0, 1.0, -0.4)).normalized() if pole_v.length < 1e-5 else pole_v.normalized()

    E = S + u_dir * (L1 * cos_a) + pole_v * (L1 * sin_a)
    T_eff = S + u_dir * d

    pb_u.matrix = _make_bone_matrix(S, (E - S).normalized(), pole_v)
    bpy.context.view_layer.update()

    E_actual = pb_f.head.copy()
    fore_dir = T_eff - E_actual
    fore_unit = u_dir if fore_dir.length < 1e-5 else fore_dir.normalized()
    pb_f.matrix = _make_bone_matrix(E_actual, fore_unit, pole_v)
    bpy.context.view_layer.update()
    return fore_unit


def _solve_pose_snapshot(
    arm_obj: bpy.types.Object,
    body_rots: Dict[str, Tuple[float, float, float]],
    pelvis_world_offset: Tuple[float, float, float],
    gun_grip_world: Vector,
    gun_barrel_dir: Vector,
    gun_up_hint: Vector = Vector((0.0, 0.0, 1.0)),
    left_hand_on_gun: bool = True,
    left_forestock_dist: float = 0.46,
    left_free_target: Optional[Vector] = None,
    r_pole: Vector = Vector((-0.18, +0.22, -0.42)),
    # Forward-elevated left elbow pole so L_UpperArm/L_ForeArm reach ACROSS chest (elbow z ~1.16m, NEVER down at hip!)
    l_pole: Vector = Vector((+0.30, -0.16, -0.22)),
    label_debug: str = "",
) -> Dict[str, Tuple[Tuple[float, float, float], Optional[Tuple[float, float, float]]]]:
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
        for tr in arm_obj.animation_data.nla_tracks:
            tr.mute = True
    arm_obj.data.pose_position = "POSE"

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    pb_pelvis = arm_obj.pose.bones["Pelvis"]
    pelvis_local_loc = pb_pelvis.bone.matrix_local.to_3x3().inverted() @ Vector(pelvis_world_offset)
    pb_pelvis.location = pelvis_local_loc

    for bname, rdeg in body_rots.items():
        pb = arm_obj.pose.bones[bname]
        pb.rotation_euler = Euler(
            (math.radians(rdeg[0]), math.radians(rdeg[1]), math.radians(rdeg[2])),
            "XYZ",
        )
    bpy.context.view_layer.update()

    _solve_arm_ik_world(arm_obj, "R", gun_grip_world, r_pole)

    pb_wr = arm_obj.pose.bones["Weapon_R"]
    wr_h = pb_wr.head.copy()
    b_dir = gun_barrel_dir.normalized()
    pb_wr.matrix = _make_bone_matrix(wr_h, b_dir, gun_up_hint)
    bpy.context.view_layer.update()

    if left_hand_on_gun:
        up_eff = gun_up_hint - b_dir * gun_up_hint.dot(b_dir)
        up_eff = Vector((0.0, 0.0, 1.0)) if up_eff.length < 1e-4 else up_eff.normalized()
        forestock_pt = pb_wr.head + b_dir * float(left_forestock_dist) - up_eff * 0.020
        f_dir = _solve_arm_ik_world(arm_obj, "L", forestock_pt, l_pole)
        f_dir = _solve_arm_ik_world(arm_obj, "L", forestock_pt - f_dir * 0.036, l_pole)
        l_elbow = arm_obj.pose.bones["L_ForeArm"].head
        palm_pos = arm_obj.pose.bones["L_ForeArm"].tail + f_dir * 0.036
        err_mm = (palm_pos - forestock_pt).length * 1000.0
        if label_debug:
            print(
                f"[spitter] {label_debug}: L-palm->forestock err={err_mm:.1f}mm, "
                f"L_elbow=({l_elbow.x:+.2f},{l_elbow.y:+.2f},{l_elbow.z:.2f}), "
                f"L_palm=({palm_pos.x:+.2f},{palm_pos.y:+.2f},{palm_pos.z:.2f})"
            )
    else:
        l_target = left_free_target if left_free_target is not None else Vector((+0.55, 0.0, 1.15))
        _solve_arm_ik_world(arm_obj, "L", l_target, l_pole)

    out: Dict[str, Tuple[Tuple[float, float, float], Optional[Tuple[float, float, float]]]] = {}
    recorded_bones = set(body_rots.keys()) | {
        "Pelvis", "R_UpperArm", "R_ForeArm", "Weapon_R", "L_UpperArm", "L_ForeArm",
    }
    pelvis_loc_tuple = (
        round(float(pelvis_local_loc.x), 4),
        round(float(pelvis_local_loc.y), 4),
        round(float(pelvis_local_loc.z), 4),
    )
    for bname in recorded_bones:
        pb = arm_obj.pose.bones[bname]
        e = pb.rotation_euler
        r_tuple = (
            round(math.degrees(e.x), 3),
            round(math.degrees(e.y), 3),
            round(math.degrees(e.z), 3),
        )
        loc_tuple = pelvis_loc_tuple if bname == "Pelvis" else None
        out[bname] = (r_tuple, loc_tuple)
    return out


def _snapshots_to_clip_dict(
    frame_snaps: Sequence[Tuple[int, Dict[str, Tuple[Tuple[float, float, float], Optional[Tuple[float, float, float]]]]]],
) -> Dict[str, List[tuple]]:
    all_bones = sorted({b for _, s in frame_snaps for b in s.keys()})
    clip_dict: Dict[str, List[tuple]] = {}
    for bname in all_bones:
        seq: List[tuple] = []
        prev_e: Optional[Euler] = None
        for fnum, sdict in frame_snaps:
            rdeg, loc = sdict.get(bname, ((0.0, 0.0, 0.0), None))
            cur_e = Euler((math.radians(rdeg[0]), math.radians(rdeg[1]), math.radians(rdeg[2])), "XYZ")
            if prev_e is not None:
                cur_e.make_compatible(prev_e)
            prev_e = cur_e.copy()
            r_unwrapped = (
                round(math.degrees(cur_e.x), 3),
                round(math.degrees(cur_e.y), 3),
                round(math.degrees(cur_e.z), 3),
            )
            if loc is not None:
                seq.append((int(fnum), r_unwrapped, loc))
            else:
                seq.append((int(fnum), r_unwrapped))
        clip_dict[bname] = seq
    return clip_dict


# ==============================================================================
# MAIN BUILDER ENTRY POINT
# ==============================================================================

def build_spitter(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """Sculpt, rig, animate, render contact sheet, and export Imjin War `spitter` (.glb <= 600 tris)."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("spitter")  # 600

    # Calibrated Sengoku Ashigaru PBR Palette:
    # Charcoal-steel lacquered iron albedo (`#4C5568`, metallic=0.45, roughness=0.38) so all 3D
    # armor facets catch key/fill/rim light cleanly with rich plane separation!
    mat_lacquer = C.get_pbr_material("ashigaru_lacquer", suffix="charcoal_do", hex="#4C5568", metallic=0.45, roughness=0.38, color_var=0.12)
    mat_hakama = C.get_pbr_material("ashigaru_cloth", suffix="indigo_hakama", hex="#2D466E", metallic=0.0, roughness=0.88)
    mat_kyahan = C.get_pbr_material("ashigaru_cloth", suffix="taupe_kyahan", hex="#6B6256", metallic=0.0, roughness=0.84)
    mat_crimson = C.get_pbr_material("samurai_crimson", suffix="lacing", hex="#9E2622", metallic=0.08, roughness=0.48)
    mat_hood = C.get_pbr_material("sashimono_banner", suffix="shikoro", hex="#A4221D", roughness=0.80)
    mat_pouch = C.get_pbr_material("straw_sack", suffix="douran_leather", hex="#B88348", roughness=0.66)
    mat_matchcord = C.get_pbr_material("straw_sack", suffix="orange_cord", hex="#E68224", roughness=0.66)
    mat_straw = C.get_pbr_material("thatch_straw", suffix="waraji", hex="#D4A756", roughness=0.82)
    mat_strap = C.get_pbr_material("red_pine_timber", suffix="waraji_strap", hex="#7E4E24", roughness=0.78)
    mat_tabi = C.get_pbr_material("joseon_white_tunic", suffix="tabi", hex="#ECE6D6", roughness=0.80)
    mat_skin = C.get_pbr_material("skin_human", suffix="ashigaru_face", hex="#E2B290", roughness=0.52)
    mat_stock = C.get_pbr_material("red_pine_timber", suffix="gunstock", hex="#A85B2E", roughness=0.44)
    mat_barrel = C.get_pbr_material("dark_steel", suffix="gunbarrel", hex="#707D92", metallic=0.50, roughness=0.32)
    mat_brass = C.get_pbr_material("samurai_gold", suffix="gunbrass", hex="#F8CA52", metallic=0.46, roughness=0.28)
    # Saturated fiery orange-amber emission (strength 2.8-3.5 so EEVEE keeps rich orange hue without clipping to white!)
    mat_ember = C.get_pbr_material("ember_coal", suffix="hinawa_ember", hex="#FF5A10", emission_hex="#FF4E08", emission_strength=3.5)
    mat_flash = C.get_pbr_material("ember_coal", suffix="muzzle_flash", hex="#FF7E14", emission_hex="#FF7410", emission_strength=2.9)

    # 1. 15-Bone `HUMANOID_15_BONES` + 1 dynamic `MuzzleFlash` child bone on `Weapon_R` (16 joints)
    raw_bones = C.HUMANOID_15_BONES(scale_h=1.72, width_mult=0.84, hunch_deg=2.0)
    bone_defs: List[C.BoneDef] = []
    wr_head_pt = (-0.305, -0.090, 0.770)
    wr_tail_pt = (-0.195, -0.245, 1.040)
    for bname, h_pt, t_pt, par, conn in raw_bones:
        if bname == "L_UpperArm":
            bone_defs.append((bname, h_pt, (+0.320, +0.020, 1.050), par, conn))
        elif bname == "L_ForeArm":
            bone_defs.append((bname, (+0.320, +0.020, 1.050), (+0.305, -0.090, 0.770), par, conn))
        elif bname == "Weapon_L":
            bone_defs.append((bname, (+0.305, -0.090, 0.770), (+0.305, -0.230, 0.960), par, conn))
        elif bname == "R_UpperArm":
            bone_defs.append((bname, h_pt, (-0.320, +0.020, 1.050), par, conn))
        elif bname == "R_ForeArm":
            bone_defs.append((bname, (-0.320, +0.020, 1.050), wr_head_pt, par, conn))
        elif bname == "Weapon_R":
            bone_defs.append((bname, wr_head_pt, wr_tail_pt, par, conn))
        else:
            bone_defs.append((bname, h_pt, t_pt, par, conn))

    # Add `MuzzleFlash` bone tucked inside the opaque barrel bore (+0.96m along Weapon_R axis)
    wr_v0, wr_v1 = Vector(wr_head_pt), Vector(wr_tail_pt)
    wr_dir = (wr_v1 - wr_v0).normalized()
    # Barrel center is +0.048m along Weapon_R's local +Z axis; compute via临时 armature or exact cross:
    arm_tmp = C.create_armature("_tmp_wr", [("Weapon_R", wr_head_pt, wr_tail_pt, None, False)])
    wr_m_tmp = arm_tmp.data.bones["Weapon_R"].matrix_local.copy()
    bpy.data.objects.remove(arm_tmp, do_unlink=True)
    fl_head = wr_m_tmp @ Vector((0.0, +0.975, +0.048))
    fl_tail = wr_m_tmp @ Vector((0.0, +1.065, +0.048))
    bone_defs.append(("MuzzleFlash", tuple(fl_head), tuple(fl_tail), "Weapon_R", False))

    arm = C.create_armature("Spitter_Armature", bone_defs)
    bmap = {bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in bone_defs}

    parts: List[bpy.types.Object] = []

    # 2. Indigo Pelvis Core (8 tris) + Crimson Obi Sash (10 tris) + Charcoal-Lacquer Okegawa-do Cuirass (40 tris)
    parts.append(_add_prism_limb(
        "pelvis_indigo_core",
        bmap["Pelvis"][0] - Vector((0.0, 0.0, 0.055)),
        bmap["Pelvis"][1],
        profile=[(0.0, 0.135, 0), (1.0, 0.145, 0)],
        sides=4,
        phase_rad=math.pi * 0.25,
        ellipticity=(1.22, 0.92),
        cap_domes=(0.0, 0.0),
        cap_ends=(False, False),
        materials=[mat_hakama],
        smooth=False,
    ))

    parts.append(_add_prism_limb(
        "crimson_obi_sash",
        (0.0, -0.004, 0.955),
        (0.0, -0.004, 1.040),
        profile=[(0.0, 0.168, 0), (1.0, 0.164, 0)],
        sides=5,
        ellipticity=(1.26, 0.92),
        cap_domes=(0.0, 0.0),
        cap_ends=(False, False),
        materials=[mat_crimson],
        smooth=False,
    ))

    parts.append(_add_prism_limb(
        "okegawa_do_cuirass",
        (0.0, -0.005, 1.030),
        bmap["Chest"][1] + Vector((0.0, 0.0, 0.005)),
        profile=[
            (0.00, 0.150, 0),  # Lower charcoal-lacquer waist tier
            (0.45, 0.174, 1),  # Crimson-laced muna-ita rib band
            (0.58, 0.188, 0),  # Broad charcoal-lacquer breastplate & shoulder yoke
            (1.00, 0.162, 1),  # Crimson collar trim
        ],
        sides=6,
        ellipticity=(1.38, 0.88),
        cap_domes=(0.0, 0.16),
        cap_ends=(False, True),
        materials=[mat_lacquer, mat_crimson],
        smooth=False,
    ))

    # 2 Outward-Flared `Sode` Shoulder Shields seated +68mm high & flared -48° so lifted upper arms
    # NEVER graze or poke through the Sode plates in any pose!
    for side, sgn in (("L", +1.0), ("R", -1.0)):
        ua_h = bmap[f"{side}_UpperArm"][0]
        sode = _add_clean_armor_plate(
            f"{side}_sode_shield",
            top_center=(sgn * 0.280, ua_h.y - 0.022, ua_h.z + 0.068),
            rot_deg=(-48.0, 0.0, sgn * 82.0),
            w_top=0.205,
            w_bot=0.235,
            height=0.195,
            thick=0.028,
            include_back_face=True,
            mat_lacquer=mat_lacquer,
            mat_crimson=mat_crimson,
        )
        C.tag_rigid_bone(sode, "Chest")
        parts.append(sode)

    # 4 Outward-Flared Trapezoidal `Kusazuri` Armored Skirt Panels (ZERO Z-fighting! 14*4 = 56 tris)
    for k_name, kx, ky, rx, rz in (
        ("kusazuri_fl", +0.094, -0.145, -24.0, -16.0),
        ("kusazuri_fr", -0.094, -0.145, -24.0, +16.0),
        ("kusazuri_bl", +0.096, +0.140, -23.0, +196.0),
        ("kusazuri_br", -0.096, +0.140, -23.0, -196.0),
    ):
        parts.append(_add_clean_armor_plate(
            k_name,
            top_center=(kx, ky, 0.968),
            rot_deg=(rx, 0.0, rz),
            w_top=0.172,
            w_bot=0.208,
            height=0.220,
            thick=0.026,
            include_back_face=False,
            mat_lacquer=mat_lacquer,
            mat_crimson=mat_crimson,
        ))

    # Diagonal Leather Bandolier Cross-Strap (>= 14mm proud of cuirass so zero Z-fighting! 24 tris)
    strap_obj = _add_closed_strap_loop(
        "leather_bandolier",
        waypoints=[
            (+0.178, -0.008, 1.438),
            (-0.015, -0.190, 1.225),
            (-0.222, +0.010, 1.015),
            (+0.025, +0.182, 1.245),
        ],
        radius=0.023,
        material=mat_pouch,
        closed=True,
    )
    C.tag_rigid_bone(strap_obj, "Chest")
    parts.append(strap_obj)

    # 3. Skin-Toned Head + Sleek 10-Sided Jingasa + Seamless Crimson Shikoro (`Head` rigid, 87 tris)
    head_parts = _add_head_jingasa_shikoro(
        head_base=bmap["Head"][0],
        mat_skin=mat_skin,
        mat_lacquer=mat_lacquer,
        mat_crimson=mat_crimson,
        mat_hood=mat_hood,
        mat_brass=mat_brass,
    )
    C.tag_rigid_bone(head_parts, "Head")
    parts.extend(head_parts)

    # 4. Faceted Limbs: Indigo Sleeves, Charcoal-Iron Kote + Warm-Skin Hands, Billowing Indigo
    #    Hakama Puffs, Taupe Wrapped Kyahan Shins, and Straw Waraji Sandals over White Tabi!
    for side, sgn in (("L", +1.0), ("R", -1.0)):
        ua_h, ua_t = bmap[f"{side}_UpperArm"]
        fa_h, fa_t = bmap[f"{side}_ForeArm"]
        th_h, th_t = bmap[f"{side}_Thigh"]
        ca_h, ca_t = bmap[f"{side}_Calf"]

        # Faceted Indigo Upper Arm Sleeve (16 tris, tapered deltoid nested >= 35mm inside Sode hood!)
        parts.append(_add_prism_limb(
            f"{side}_upper_arm",
            ua_h + Vector((-sgn * 0.025, 0.0, -0.008)),
            ua_t,
            profile=[(0.0, 0.056, 0), (1.0, 0.060, 0)],
            sides=4,
            phase_rad=math.pi * 0.25,
            cap_domes=(0.35, 0.42),
            materials=[mat_hakama],
            smooth=False,
        ))

        # Charcoal-Iron `Kote` Forearm Bracer + Chunky Warm-Skin Gripping Hand (22 tris)
        fa_dir = (fa_t - fa_h).normalized()
        parts.append(_add_prism_limb(
            f"{side}_fore_arm_hand",
            fa_h,
            fa_t + fa_dir * 0.072,
            profile=[
                (0.00, 0.066, 0),  # Charcoal-iron Kote bracer
                (0.62, 0.058, 1),  # Bold visible warm-skin hand wrapping stock/forestock!
                (1.00, 0.050, 1),
            ],
            sides=4,
            phase_rad=math.pi * 0.25,
            cap_domes=(0.42, 0.0),
            materials=[mat_lacquer, mat_skin],
            smooth=False,
        ))

        # Billowing Matte-Indigo `Hakama` Trouser Puff (25 tris)
        parts.append(_add_prism_limb(
            f"{side}_hakama_puff",
            th_h,
            th_t,
            profile=[
                (0.00, 0.096, 0),
                (0.66, 0.130, 0),
                (1.00, 0.068, 0),
            ],
            sides=5,
            ellipticity=(1.06, 1.12),
            cap_domes=(0.40, 0.0),
            cap_ends=(True, False),
            materials=[mat_hakama],
            smooth=False,
        ))

        # Wrapped Taupe-Linen `Kyahan` Shin Gaiter with Crimson Knee Cord (20 tris)
        parts.append(_add_prism_limb(
            f"{side}_kyahan_shin",
            ca_h,
            ca_t,
            profile=[
                (0.00, 0.074, 1),
                (0.20, 0.072, 0),
                (1.00, 0.054, 0),
            ],
            sides=4,
            phase_rad=math.pi * 0.25,
            cap_domes=(0.35, 0.0),
            cap_ends=(True, False),
            materials=[mat_kyahan, mat_crimson],
            smooth=False,
        ))

        # Golden Straw `Waraji` Sandal with Crossed Straps over Split-Toe White `Tabi` (22 tris)
        foot = _add_waraji_tabi_foot(
            f"{side}_waraji_tabi",
            ankle_x=ca_t.x,
            ankle_y=ca_t.y,
            mat_tabi=mat_tabi,
            mat_straw=mat_straw,
            mat_strap=mat_strap,
        )
        C.tag_rigid_bone(foot, f"{side}_Calf")
        parts.append(foot)

    # 5. Waist Props: Leather `Dou-ran` Cartridge Box (12), Triangular `Kayaku-ire` Powder Flask (8),
    #    Hanging Waist Matchcord Loop (14) + Compact Glowing Orange-Amber Ember Tip (6),
    #    and Offset `Wakizashi` Scabbard >= 35mm clear of Kusazuri (14) (`Pelvis` rigid)
    pouch_r = _add_ammo_pouch("douran_pouch_r", (-0.118, +0.158, 0.945), (0.105, 0.078, 0.120), rot_z_deg=-26.0, mat_pouch=mat_pouch, mat_brass=mat_brass)
    pouch_b = _add_prism_limb(
        "kayaku_powder_flask",
        (+0.032, +0.164, 0.885),
        (+0.015, +0.160, 1.005),
        profile=[(0.0, 0.048, 0), (1.0, 0.022, 1)],
        sides=3,
        cap_domes=(0.0, 0.0),
        materials=[mat_pouch, mat_brass],
        smooth=False,
    )

    # Hanging Waist Matchcord Loop + Small Glowing Orange-Amber Ember Tip visible below front-left Kusazuri!
    matchcord = _add_closed_strap_loop(
        "hinawa_matchcord_loop",
        waypoints=[
            (+0.175, -0.140, 0.945),
            (+0.215, -0.185, 0.745),
            (+0.255, -0.160, 0.790),
        ],
        radius=0.021,
        material=mat_matchcord,
        closed=False,
    )
    ember_tip = _add_ember_tip("hinawa_ember_glow", (+0.260, -0.156, 0.806), radius=0.027, material=mat_ember)

    # Offset Wakizashi Scabbard (+0.228m in +X, clearing back-left Kusazuri by >= 35mm -> ZERO Z-fighting!)
    wakizashi = _add_wakizashi((+0.228, -0.015, 0.990), mat_lacquer=mat_lacquer, mat_brass=mat_brass, mat_crimson=mat_crimson)

    C.tag_rigid_bone([pouch_r, pouch_b, matchcord, ember_tip, wakizashi], "Pelvis")
    parts.extend([pouch_r, pouch_b, matchcord, ember_tip, wakizashi])

    # 6. Primary Weapon: Elongated-Buttstock Tanegashima (`Weapon_R`) + 6-Tri Emissive Muzzle Flash (`MuzzleFlash`)
    wr_rest_mat = arm.data.bones["Weapon_R"].matrix_local.copy()
    fl_rest_mat = arm.data.bones["MuzzleFlash"].matrix_local.copy()
    gun_parts, flash_obj = _add_tanegashima_and_flash(
        weapon_bone_matrix=wr_rest_mat,
        flash_bone_matrix=fl_rest_mat,
        mat_stock=mat_stock,
        mat_barrel=mat_barrel,
        mat_brass=mat_brass,
        mat_flash=mat_flash,
    )
    C.tag_rigid_bone(gun_parts, "Weapon_R")
    C.tag_rigid_bone(flash_obj, "MuzzleFlash")
    parts.extend([*gun_parts, flash_obj])

    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts)
    print(f"[spitter] Round 3 raw sculpted triangles before join: {raw_tris} / {max_tris}")
    if raw_tris > max_tris:
        raise RuntimeError(f"Raw triangles {raw_tris} exceeded {max_tris}! Must stay <= {max_tris} for ZERO Decimate.")

    spitter_mesh = C.join_and_ground_meshes(
        parts,
        name="Spitter_TeppoAshigaru",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    C.skin_mesh_to_armature(
        spitter_mesh,
        arm,
        falloff_power=3.1,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L", "MuzzleFlash"),
    )

    # ==========================================================================
    # 7. AUTHOR 4 VERIFIED HISTORICAL NLA TRACKS (IDLE, MOVE, ATTACK, DIE)
    # ==========================================================================
    # Two-Handed Carry Rule: `gun_grip_world` held clearly forward of right hip (-0.19, -0.23, 0.98)
    # with `left_forestock_dist = 0.47m` halfway down the barrel & `l_pole = (+0.30, -0.18, -0.20)`
    # so `L_UpperArm / L_ForeArm / L_Hand` reach HIGH AND ACROSS THE CHEST (`L_elbow z ~1.16m`,
    # NEVER hanging down by the left hip!) in every Turntable, Idle, Move, and Attack frame!

    # --- A. IDLE (24f -> Turntable & Idle 1/2): Crisp Two-Handed Diagonal Port-Arms ---
    idle_f1 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (1.0, -6.0, 0.0),
            "Spine": (2.0, -3.0, 0.0),
            "Chest": (2.0, -4.0, 0.0),
            "Head": (-5.0, +8.0, 0.0),
            "L_Thigh": (-10.0, 0.0, +5.0),
            "L_Calf": (+12.0, 0.0, 0.0),
            "R_Thigh": (+8.0, 0.0, -5.0),
            "R_Calf": (+8.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, -0.016),
        gun_grip_world=Vector((-0.19, -0.23, 0.99)),
        gun_barrel_dir=Vector((+0.64, -0.63, +0.44)),
        gun_up_hint=Vector((-0.16, -0.36, +0.92)),
        left_hand_on_gun=True,
        left_forestock_dist=0.47,
        l_pole=Vector((+0.26, -0.18, -0.30)),
        label_debug="IDLE_1_TURNTABLE",
    )
    idle_f13 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (3.0, +4.0, 2.0),
            "Spine": (3.0, +3.0, 0.0),
            "Chest": (4.0, +4.0, -2.0),
            "Head": (-3.0, -8.0, 2.0),
            "L_Thigh": (-14.0, 0.0, +5.0),
            "L_Calf": (+18.0, 0.0, 0.0),
            "R_Thigh": (+6.0, 0.0, -5.0),
            "R_Calf": (+14.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, -0.048),
        gun_grip_world=Vector((-0.17, -0.24, 0.95)),
        gun_barrel_dir=Vector((+0.57, -0.69, +0.44)),
        gun_up_hint=Vector((-0.14, -0.35, +0.93)),
        left_hand_on_gun=True,
        left_forestock_dist=0.47,
        l_pole=Vector((+0.26, -0.18, -0.30)),
        label_debug="IDLE_2",
    )
    idle_clip = _snapshots_to_clip_dict([(1, idle_f1), (13, idle_f13), (24, idle_f1)])
    idle_clip["MuzzleFlash"] = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
    ]
    C.register_nla_clip(arm, "Idle", 24, idle_clip)

    # --- B. MOVE (25f -> sampled at 1, 7, 13, 19): True L/R Anti-Phase Two-Handed Skirmish Run ---
    mv_f1 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (7.0, -10.0, +3.0),
            "Spine": (6.0, +6.0, 0.0),
            "Chest": (7.0, +12.0, -2.0),
            "Head": (-13.0, -6.0, 0.0),
            "L_Thigh": (-36.0, 0.0, +3.0),
            "L_Calf": (+10.0, 0.0, 0.0),
            "R_Thigh": (+30.0, 0.0, -3.0),
            "R_Calf": (+14.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, -0.036),
        gun_grip_world=Vector((-0.16, -0.25, 0.99)),
        gun_barrel_dir=Vector((+0.56, -0.71, +0.42)),
        left_hand_on_gun=True,
        left_forestock_dist=0.46,
        l_pole=Vector((+0.30, -0.18, -0.18)),
        label_debug="MOVE_1_L_FWD",
    )
    mv_f7 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (9.0, -3.0, +4.0),
            "Spine": (7.0, +2.0, 0.0),
            "Chest": (8.0, +5.0, -2.0),
            "Head": (-15.0, -3.0, 0.0),
            "L_Thigh": (-18.0, 0.0, +3.0),
            "L_Calf": (+38.0, 0.0, 0.0),
            "R_Thigh": (-8.0, 0.0, -3.0),
            "R_Calf": (+56.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, -0.080),
        gun_grip_world=Vector((-0.17, -0.24, 0.94)),
        gun_barrel_dir=Vector((+0.60, -0.68, +0.41)),
        left_hand_on_gun=True,
        left_forestock_dist=0.46,
        l_pole=Vector((+0.30, -0.18, -0.18)),
        label_debug="MOVE_2_RECOIL",
    )
    mv_f13 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (7.0, +10.0, -3.0),
            "Spine": (6.0, -6.0, 0.0),
            "Chest": (7.0, -12.0, +2.0),
            "Head": (-13.0, +6.0, 0.0),
            "R_Thigh": (-36.0, 0.0, -3.0),
            "R_Calf": (+10.0, 0.0, 0.0),
            "L_Thigh": (+30.0, 0.0, +3.0),
            "L_Calf": (+14.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, -0.036),
        gun_grip_world=Vector((-0.20, -0.22, 0.99)),
        gun_barrel_dir=Vector((+0.66, -0.62, +0.42)),
        left_hand_on_gun=True,
        left_forestock_dist=0.46,
        l_pole=Vector((+0.30, -0.18, -0.18)),
        label_debug="MOVE_3_R_FWD",
    )
    mv_f19 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (6.0, +3.0, -3.0),
            "Spine": (6.0, -2.0, 0.0),
            "Chest": (7.0, -5.0, +2.0),
            "Head": (-13.0, +3.0, 0.0),
            "R_Thigh": (+8.0, 0.0, -3.0),
            "R_Calf": (+20.0, 0.0, 0.0),
            "L_Thigh": (-30.0, 0.0, +3.0),
            "L_Calf": (+52.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, +0.018),
        gun_grip_world=Vector((-0.18, -0.23, 1.04)),
        gun_barrel_dir=Vector((+0.61, -0.66, +0.44)),
        left_hand_on_gun=True,
        left_forestock_dist=0.46,
        l_pole=Vector((+0.30, -0.18, -0.18)),
        label_debug="MOVE_4_HIGH",
    )
    move_clip = _snapshots_to_clip_dict([
        (1, mv_f1), (7, mv_f7), (13, mv_f13), (19, mv_f19), (25, mv_f1),
    ])
    move_clip["MuzzleFlash"] = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
    ]
    C.register_nla_clip(arm, "Move", 25, move_clip)

    # --- C. ATTACK (21f -> sampled at 4, 9, 13, 17):
    #     4: Cheek-Weld Aim (horizontal lifted R-elbow, extended forward L-hand at 0.50m, no flash) ->
    #     9: Match Fire (deeper wide braced crouch, initial breech kick + blazing 6-tri MuzzleFlash!) ->
    #     13: 26° Backward Recoil Kick onto bent rear leg -> 17: Lower Recovery ---
    atk_f4 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (1.0, -18.0, 0.0),
            "Spine": (1.0, -6.0, 0.0),
            "Chest": (2.0, -6.0, +2.0),
            "Head": (+5.0, +24.0, -9.0),   # Crisp cheek-weld right onto elongated wooden buttstock!
            "L_Thigh": (-16.0, 0.0, +6.0),
            "L_Calf": (+16.0, 0.0, 0.0),   # Both feet firmly planted
            "R_Thigh": (+14.0, 0.0, -6.0),
            "R_Calf": (+3.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, 0.0, -0.028),
        gun_grip_world=Vector((-0.09, -0.15, 1.35)),
        gun_barrel_dir=Vector((+0.02, -1.00, +0.00)),  # Dead-level horizontal aim
        gun_up_hint=Vector((-0.06, 0.0, +1.0)),
        left_hand_on_gun=True,
        left_forestock_dist=0.50,                      # Extended far forward under mid-barrel forestock!
        r_pole=Vector((-0.46, +0.08, +0.16)),          # Horizontal lifted right elbow!
        l_pole=Vector((+0.20, -0.05, -0.32)),
        label_debug="ATK_1_CHEEK_AIM",
    )
    # Frame 9: ATTACK 2 — Match Fire (much deeper wide crouch dz=-0.102m, initial +7° breech kick + blazing MuzzleFlash!)
    atk_f9 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (-2.0, -22.0, -1.0),
            "Spine": (-1.0, -8.0, 0.0),
            "Chest": (-2.0, -9.0, +2.0),
            "Head": (+2.0, +28.0, -8.0),
            "L_Thigh": (-30.0, 0.0, +9.0),
            "L_Calf": (+30.0, 0.0, 0.0),   # Deeper wide braced front knee, foot planted!
            "R_Thigh": (+27.0, 0.0, -10.0),
            "R_Calf": (+5.0, 0.0, 0.0),    # Wide braced rear leg, foot planted!
        },
        pelvis_world_offset=(0.0, +0.025, -0.102),
        gun_grip_world=Vector((-0.10, -0.11, 1.27)),   # Initial backward breech kick!
        gun_barrel_dir=Vector((+0.03, -0.992, +0.12)), # Slight +7° initial muzzle rise at ignition!
        gun_up_hint=Vector((-0.08, +0.10, +0.99)),
        left_hand_on_gun=True,
        left_forestock_dist=0.49,
        r_pole=Vector((-0.46, +0.12, +0.14)),
        l_pole=Vector((+0.20, -0.05, -0.32)),
        label_debug="ATK_2_MATCH_FIRE",
    )
    # Frame 13: ATTACK 3 — Full Recoil Kick (26° backward spine lean, +38° barrel kick, weight on bent rear leg!)
    atk_f13 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (-9.0, -12.0, -2.0),
            "Spine": (-8.0, -4.0, 0.0),
            "Chest": (-9.0, -6.0, -2.0),
            "Head": (-6.0, +14.0, +4.0),
            "L_Thigh": (-34.0, 0.0, +6.0),
            "L_Calf": (+12.0, 0.0, 0.0),
            "R_Thigh": (-8.0, 0.0, -7.0),
            "R_Calf": (+40.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, +0.105, -0.072),
        gun_grip_world=Vector((-0.11, -0.05, 1.19)),
        gun_barrel_dir=Vector((+0.12, -0.78, +0.61)),
        gun_up_hint=Vector((-0.14, +0.48, +0.86)),
        left_hand_on_gun=True,
        left_forestock_dist=0.40,
        r_pole=Vector((-0.36, +0.24, -0.18)),
        l_pole=Vector((+0.24, +0.06, -0.32)),
        label_debug="ATK_3_RECOIL",
    )
    # Frame 17: ATTACK 4 — Lower Recovery
    atk_f17 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (5.0, -12.0, 0.0),
            "Spine": (6.0, -5.0, 0.0),
            "Chest": (7.0, -4.0, +2.0),
            "Head": (+12.0, +10.0, -3.0),
            "L_Thigh": (-16.0, 0.0, +5.0),
            "L_Calf": (+18.0, 0.0, 0.0),
            "R_Thigh": (+14.0, 0.0, -5.0),
            "R_Calf": (+6.0, 0.0, 0.0),
        },
        pelvis_world_offset=(0.0, -0.01, -0.042),
        gun_grip_world=Vector((-0.15, -0.16, 0.98)),
        gun_barrel_dir=Vector((+0.28, -0.85, -0.44)),
        gun_up_hint=Vector((-0.10, -0.40, +0.91)),
        left_hand_on_gun=True,
        left_forestock_dist=0.43,
        l_pole=Vector((+0.28, -0.12, -0.24)),
        label_debug="ATK_4_RECOV",
    )
    atk_clip = _snapshots_to_clip_dict([
        (1, idle_f1), (4, atk_f4), (9, atk_f9), (13, atk_f13), (17, atk_f17), (21, idle_f1),
    ])
    # Burst 6-tri emissive MuzzleFlash out of the muzzle ONLY on Frame 9 (`ATTACK 2: MATCH FIRE`)!
    # Note: `MuzzleFlash` local +Y points straight forward out the barrel bore!
    atk_clip["MuzzleFlash"] = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (8, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (9, (0.0, 0.0, 0.0), (0.0, +0.12, 0.0), (5.5, 11.5, 5.5)),
        (10, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (21, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
    ]
    C.register_nla_clip(arm, "Attack", 21, atk_clip)

    # --- D. DIE (24f -> Frame 8 Clean Hit Stagger & Frame 24 Asymmetric Bent-Limb Collapse) ---
    die_f8 = _solve_pose_snapshot(
        arm,
        body_rots={
            "Pelvis": (-8.0, -10.0, +3.0),
            "Spine": (-7.0, -6.0, +2.0),
            "Chest": (-8.0, -8.0, +3.0),
            "Head": (-4.0, +12.0, -4.0),
            "L_Thigh": (-24.0, 0.0, +8.0),
            "L_Calf": (+34.0, 0.0, 0.0),
            "R_Thigh": (+8.0, 0.0, -8.0),
            "R_Calf": (+26.0, 0.0, 0.0),
        },
        pelvis_world_offset=(+0.02, +0.07, -0.068),
        gun_grip_world=Vector((-0.14, -0.40, 1.08)),
        gun_barrel_dir=Vector((+0.06, -0.48, +0.87)),
        gun_up_hint=Vector((-0.95, 0.0, +0.10)),
        left_hand_on_gun=False,
        left_free_target=Vector((+0.44, +0.14, 0.94)),
        r_pole=Vector((-0.36, +0.18, -0.28)),
        l_pole=Vector((+0.38, +0.26, -0.24)),
    )

    die_body_rots_24 = {
        "Pelvis": (+86.0, +5.0, +4.0),
        "Spine": (+2.0, -4.0, -3.0),
        "Chest": (-3.0, -6.0, -4.0),
        "Head": (-14.0, +46.0, +10.0),
        "L_Thigh": (-14.0, -68.0, +28.0),
        "L_Calf": (+58.0, 0.0, 0.0),
        "R_Thigh": (+2.0, +18.0, -10.0),
        "R_Calf": (+16.0, 0.0, 0.0),
    }
    die_world_dz = -0.710
    for _ in range(3):
        die_f24 = _solve_pose_snapshot(
            arm,
            body_rots=die_body_rots_24,
            pelvis_world_offset=(-0.03, +0.02, die_world_dz),
            gun_grip_world=Vector((-0.38, -0.14, 0.085)),
            gun_barrel_dir=Vector((-0.22, -0.975, +0.01)),
            gun_up_hint=Vector((-0.96, +0.22, +0.12)),
            left_hand_on_gun=False,
            left_free_target=Vector((+0.30, -0.48, 0.075)),
            r_pole=Vector((-0.52, +0.06, +0.08)),
            l_pole=Vector((+0.52, -0.18, +0.08)),
        )
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        eval_me = spitter_mesh.evaluated_get(dg).to_mesh()
        z_vals = [(spitter_mesh.matrix_world @ v.co).z for v in eval_me.vertices]
        cur_min_z = min(z_vals)
        cur_max_z = max(z_vals)
        spitter_mesh.evaluated_get(dg).to_mesh_clear()
        die_world_dz += (0.005 - cur_min_z)

    print(f"[spitter] Calibrated Die frame 24 prone world Z range: [{cur_min_z:+.4f}m .. {cur_max_z:+.4f}m] (pelvis_world_dz={die_world_dz:+.4f}m)")

    die_clip = _snapshots_to_clip_dict([
        (1, idle_f1), (8, die_f8), (18, die_f24), (24, die_f24),
    ])
    die_clip["MuzzleFlash"] = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
    ]
    C.register_nla_clip(arm, "Die", 24, die_clip)

    # 8. Render Studio Eevee Contact Sheet (`spitter_round_3_compare.png`)
    if out_sheet_path:
        anim_frames = [
            ("IDLE 1 (BREATHING)", "Idle", 1),
            ("IDLE 2 (SWAY)", "Idle", 13),
            ("MOVE 1 (CONTACT)", "Move", 1),
            ("MOVE 2 (RECOIL)", "Move", 7),
            ("MOVE 3 (PASSING)", "Move", 13),
            ("MOVE 4 (HIGH-POINT)", "Move", 19),
            ("ATTACK 1 (CHEEK AIM)", "Attack", 4),
            ("ATTACK 2 (MATCH FIRE)", "Attack", 9),
            ("ATTACK 3 (RECOIL KICK)", "Attack", 13),
            ("ATTACK 4 (RECOVERY)", "Attack", 17),
            ("DEATH 1 (STAGGER)", "Die", 8),
            ("DEATH 2 (COLLAPSE)", "Die", 24),
        ]
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm, spitter_mesh],
            title="SENGOKU TEPPO ASHIGARU ARQUEBUSIER (SPITTER) - CONTACT SHEET",
            subtitle="1592 IMJIN WAR HISTORICAL RTS / 3D MODEL & 12-POSE SKELETAL KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm,
            anim_frames=anim_frames,
            max_tris_badge=max_tris,
        )

    # 9. Export binary .glb and run strict chunk audit
    summary = C.export_and_verify_glb(
        export_objs=[arm, spitter_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return summary


def _parse_cli_args() -> Tuple[str, Optional[str]]:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War `spitter` (Teppo Ashigaru) GLB & contact sheet.")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "spitter_round_3.glb"),
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "spitter_round_3_compare.png"),
    )
    args = parser.parse_args(extra)
    return args.out_glb, (args.out_sheet if args.out_sheet else None)


if __name__ == "__main__":
    glb_out, sheet_out = _parse_cli_args()
    build_spitter(out_glb_path=glb_out, out_sheet_path=sheet_out)
