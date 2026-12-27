#!/usr/bin/env python3
"""
Imjin War (1592) Sengoku Yari Ashigaru Spearman (`walker`) Builder — Round 2 Final.

Historical Concept:
  왜군 야리 아시가루 (적 기본 장창 졸병, <= 600 triangles strict budget — ~575 raw tris, ZERO Decimate!):
  - 금테 문양 검은 옻칠 진가사 삿갓 투구 (10-sided wide conical black-lacquered Jingasa war-hat with gold outer rim band & front gold clan mon crest, 100% rigidly bound to Head over brow)
  - 흑갈색 오케가와도 경갑 & 밀착 소데 어깨갑·쿠사즈리 드림갑 (Dark charcoal-walnut lacquered Okegawa-do cuirass with alternating dark/mid-brown horizontal plate bands, deltoid-hugging Sode shoulder plates, 4 Kusazuri tassets contrasting sharply against crimson Kosode sleeves and white Obi sash)
  - 흰색 허리띠 & 와키자시 옆칼, 붉은 코소데 소매, 남색 하카마 바지
  - 정강이 보호대 스네아테, 남색 타비 버선, 짚신 와라지 (Distinct sculpted low-poly foot wedges separating dark Tabi socks from tan Suneate shin guards and woven straw Waraji sandal soles)
  - 긴 대나무 자루 창 나가야리 (Long bamboo-shafted Nagayari spear with gleaming double-edged steel blade)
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
# LOW-TRIANGLE ANATOMICAL & HISTORICAL SENGOKU BMESH SCULPTING HELPERS
# ==============================================================================

def _set_smooth(obj: bpy.types.Object, smooth: bool = True) -> bpy.types.Object:
    if obj and obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = smooth
    return obj


def _add_sculpted_limb(
    name: str,
    p0: Vector,
    p1: Vector,
    r0: float,
    r_mid: float,
    r1: float,
    sides: int = 5,
    mid_t: float = 0.45,
    overlap0: float = 0.42,
    overlap1: float = 0.42,
    cap_start: str = "flat",   # "dome", "flat", "none"
    cap_end: str = "flat",     # "dome", "flat", "none"
    ellipticity: Tuple[float, float] = (1.0, 1.0),
    materials: Sequence[bpy.types.Material] = (),
    strip_mat_indices: Tuple[int, int] = (0, 0),
) -> bpy.types.Object:
    """
    Ultra-clean low-budget anatomical limb segment with joint overlap so shoulders,
    elbows, hips, and knees never gap under 45-60 deg flexion, staying strictly <= 600
    raw triangles so BudgetDecimate never runs and rigid bone weights remain 100% intact.
    """
    bm = bmesh.new()
    axis = p1 - p0
    length = max(1e-4, axis.length)
    w_dir = axis / length

    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    ex, ey = float(ellipticity[0]), float(ellipticity[1])
    n_s = max(4, int(sides))

    c0 = p0 - w_dir * (r0 * overlap0 * 0.42)
    cm = p0 + w_dir * (length * mid_t)
    c1 = p1 + w_dir * (r1 * overlap1 * 0.42)

    rings: List[List[bmesh.types.BMVert]] = []
    for center, rad in ((c0, r0), (cm, r_mid), (c1, r1)):
        loop = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            pt = center + u_dir * (rad * ex * math.cos(ang)) + v_dir * (rad * ey * math.sin(ang))
            loop.append(bm.verts.new(pt))
        rings.append(loop)

    for r_idx in range(2):
        midx = strip_mat_indices[r_idx] if r_idx < len(strip_mat_indices) else 0
        for i in range(n_s):
            ni = (i + 1) % n_s
            f = bm.faces.new((rings[r_idx][i], rings[r_idx][ni], rings[r_idx + 1][ni], rings[r_idx + 1][i]))
            f.material_index = midx

    if cap_start == "dome":
        pole0 = bm.verts.new(p0 - w_dir * (r0 * max(0.40, overlap0)))
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((pole0, rings[0][ni], rings[0][i])).material_index = strip_mat_indices[0]
    elif cap_start == "flat":
        bm.faces.new(list(reversed(rings[0]))).material_index = strip_mat_indices[0]

    if cap_end == "dome":
        pole1 = bm.verts.new(p1 + w_dir * (r1 * max(0.40, overlap1)))
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((rings[-1][i], rings[-1][ni], pole1)).material_index = strip_mat_indices[-1]
    elif cap_end == "flat":
        bm.faces.new(rings[-1]).material_index = strip_mat_indices[-1]

    mat_arg = list(materials) if materials else None
    return _set_smooth(C.create_mesh_obj(name, bm, material=mat_arg), True)


def _add_pelvis_hips(
    name: str,
    p0: Vector,
    p1: Vector,
    mat_pants: bpy.types.Material,
) -> bpy.types.Object:
    """Compact 6-sided hip core (16 tris)."""
    bm = bmesh.new()
    n_s = 6
    r_bot = [
        bm.verts.new((0.155 * math.cos(2 * math.pi * i / n_s), p0.y + 0.115 * math.sin(2 * math.pi * i / n_s), p0.z - 0.045))
        for i in range(n_s)
    ]
    r_top = [
        bm.verts.new((0.168 * math.cos(2 * math.pi * i / n_s), p1.y + 0.125 * math.sin(2 * math.pi * i / n_s), p1.z + 0.02))
        for i in range(n_s)
    ]
    for i in range(n_s):
        ni = (i + 1) % n_s
        bm.faces.new((r_bot[i], r_bot[ni], r_top[ni], r_top[i]))
    bm.faces.new(list(reversed(r_bot)))
    return _set_smooth(C.create_mesh_obj(name, bm, material=mat_pants), True)


def _add_okegawa_cuirass(
    name: str,
    p_waist: Vector,
    p_neck: Vector,
    mat_dark_walnut: bpy.types.Material,
    mat_mid_walnut: bpy.types.Material,
    mat_collar: bpy.types.Material,
) -> bpy.types.Object:
    """
    Sculpted Sengoku Okegawa-do horizontal-lame riveted cuirass (7-sided, 5 rings = 61 tris):
    Alternating dark charcoal-walnut & mid-walnut horizontal iron plate bands across
    the torso contrasting sharply against crimson Kosode sleeves and white Obi sash!
    """
    bm = bmesh.new()
    n_s = 7
    h_tot = max(0.18, p_neck.z - p_waist.z)
    prof = [
        (-0.01, 0.158, 0.120, 0.000),   # waist base tucked into Obi sash
        (0.32, 0.176, 0.134, -0.006),   # lame 1 (dark charcoal-walnut)
        (0.64, 0.206, 0.146, -0.011),   # lame 2 (mid-walnut riveted chest band)
        (0.92, 0.182, 0.120, -0.014),   # lame 3 (dark charcoal-walnut upper breastplate)
        (1.04, 0.096, 0.086, -0.016),   # crimson kosode neck collar
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    for tf, rx, ry, y_off in prof:
        cz = p_waist.z + h_tot * tf
        cy = p_waist.y + (p_neck.y - p_waist.y) * min(1.0, max(0.0, tf)) + y_off
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            row.append(bm.verts.new((rx * math.cos(ang), cy + ry * math.sin(ang), cz)))
        rings.append(row)

    # Alternating dark_walnut (0) / mid_walnut (1) / dark_walnut (0) / crimson collar (2)
    strip_mats = [0, 1, 0, 2]
    for r_i in range(len(rings) - 1):
        mi = strip_mats[r_i]
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((rings[r_i][i], rings[r_i][ni], rings[r_i + 1][ni], rings[r_i + 1][i])).material_index = mi

    bm.faces.new(rings[-1]).material_index = 2
    return _set_smooth(
        C.create_mesh_obj(name, bm, material=[mat_dark_walnut, mat_mid_walnut, mat_collar]),
        True,
    )


def _add_obi_sash(
    name: str,
    center: Vector,
    mat_sash: bpy.types.Material,
) -> bpy.types.Object:
    """Crisp off-white cloth obi waist sash + front tie knot (6-sided ring + knot = 32 tris)."""
    bm = bmesh.new()
    n_s = 6
    prof = [
        (-0.038, 0.168, 0.128),
        (0.000, 0.182, 0.140),
        (+0.038, 0.168, 0.128),
    ]
    rings = []
    for dz, rx, ry in prof:
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            row.append(bm.verts.new((center.x + rx * math.cos(ang), center.y + ry * math.sin(ang), center.z + dz)))
        rings.append(row)

    for r_i in range(2):
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((rings[r_i][i], rings[r_i][ni], rings[r_i + 1][ni], rings[r_i + 1][i]))

    kx, ky, kz = center.x, center.y - 0.146, center.z - 0.006
    hw, hd, hh = 0.046, 0.026, 0.042
    kv = [
        bm.verts.new((kx - hw, ky - hd, kz - hh)),
        bm.verts.new((kx + hw, ky - hd, kz - hh)),
        bm.verts.new((kx + hw * 0.85, ky + hd, kz)),
        bm.verts.new((kx - hw * 0.85, ky + hd, kz)),
        bm.verts.new((kx - hw * 0.9, ky - hd, kz + hh)),
        bm.verts.new((kx + hw * 0.9, ky - hd, kz + hh)),
    ]
    bm.faces.new((kv[0], kv[1], kv[5], kv[4]))
    bm.faces.new((kv[4], kv[5], kv[2], kv[3]))
    bm.faces.new((kv[0], kv[3], kv[2], kv[1]))
    bm.faces.new((kv[1], kv[2], kv[5]))
    bm.faces.new((kv[3], kv[0], kv[4]))

    return _set_smooth(C.create_mesh_obj(name, bm, material=mat_sash), False)


def _add_kusazuri_tasset(
    name: str,
    top_center: Vector,
    top_w: float,
    bot_w: float,
    height: float,
    thick: float,
    flare_y: float,
    rot_z_deg: float,
    mat_plate: bpy.types.Material,
    mat_mid_band: bpy.types.Material,
) -> bpy.types.Object:
    """Trapezoidal Sengoku Kusazuri armored skirt tasset (12 tris each)."""
    bm = bmesh.new()
    htw = 0.5 * top_w
    hbw = 0.5 * bot_w
    hmw = 0.5 * (top_w * 0.30 + bot_w * 0.70)
    ht = 0.5 * thick
    h = float(height)
    zm = -0.66 * h
    ym = flare_y * 0.66

    vt_fl = bm.verts.new((-htw, -ht, 0.0))
    vt_fr = bm.verts.new((+htw, -ht, 0.0))
    vt_br = bm.verts.new((+htw, +ht, 0.0))
    vt_bl = bm.verts.new((-htw, +ht, 0.0))

    vm_fl = bm.verts.new((-hmw, -ht + ym, zm))
    vm_fr = bm.verts.new((+hmw, -ht + ym, zm))

    vb_fl = bm.verts.new((-hbw, -ht * 0.85 + flare_y, -h))
    vb_fr = bm.verts.new((+hbw, -ht * 0.85 + flare_y, -h))
    vb_br = bm.verts.new((+hbw, +ht * 0.85 + flare_y, -h))
    vb_bl = bm.verts.new((-hbw, +ht * 0.85 + flare_y, -h))

    bm.faces.new((vt_fl, vm_fl, vm_fr, vt_fr)).material_index = 0
    bm.faces.new((vm_fl, vb_fl, vb_fr, vm_fr)).material_index = 1
    bm.faces.new((vt_br, vb_br, vb_bl, vt_bl)).material_index = 0
    bm.faces.new((vt_bl, vb_bl, vm_fl, vt_fl)).material_index = 0
    bm.faces.new((vm_fl, vb_bl, vb_fl)).material_index = 1
    bm.faces.new((vt_fr, vm_fr, vb_br, vt_br)).material_index = 0
    bm.faces.new((vm_fr, vb_fr, vb_br)).material_index = 1

    rot_m = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(top_center) @ rot_m, verts=list(bm.verts))
    return _set_smooth(C.create_mesh_obj(name, bm, material=[mat_plate, mat_mid_band]), False)


def _add_sode_shoulder(
    name: str,
    ua0: Vector,
    ua1: Vector,
    side_sign: float,
    mat_plate: bpy.types.Material,
    mat_mid_band: bpy.types.Material,
) -> bpy.types.Object:
    """
    Deltoid-hugging Sengoku Sode shoulder plate aligned along `ua0 -> ua1` upper-arm bone
    axis and closed flush into the sleeve (12 tris each) — zero wing flap or hollow gap!
    """
    bm = bmesh.new()
    arm_vec = ua1 - ua0
    arm_len = max(1e-4, arm_vec.length)
    d_down = arm_vec / arm_len
    d_out = Vector((side_sign, 0.0, 0.0))
    d_out = (d_out - d_down * d_out.dot(d_down)).normalized()
    d_fwd = d_down.cross(d_out).normalized()
    if d_fwd.y > 0.0:
        d_fwd = -d_fwd

    t0, t1, t2 = -0.042, 0.068, 0.172
    hw0, hw1, hw2 = 0.074, 0.086, 0.076
    ro0, ro1, ro2 = 0.078, 0.094, 0.086
    ri0, ri2 = 0.034, 0.044

    def _pt(t_along: float, r_out: float, y_fb: float) -> Vector:
        wrap_in = 0.016 * (abs(y_fb) / 0.084)
        return ua0 + d_down * t_along + d_out * (r_out - wrap_in) + d_fwd * y_fb

    v_out = [
        bm.verts.new(_pt(t0, ro0, +hw0)),
        bm.verts.new(_pt(t0, ro0, -hw0)),
        bm.verts.new(_pt(t1, ro1, +hw1)),
        bm.verts.new(_pt(t1, ro1, -hw1)),
        bm.verts.new(_pt(t2, ro2, +hw2)),
        bm.verts.new(_pt(t2, ro2, -hw2)),
    ]
    v_in = [
        bm.verts.new(_pt(t0 + 0.008, ri0, +hw0 * 0.85)),
        bm.verts.new(_pt(t0 + 0.008, ri0, -hw0 * 0.85)),
        bm.verts.new(_pt(t2, ri2, +hw2 * 0.85)),
        bm.verts.new(_pt(t2, ri2, -hw2 * 0.85)),
    ]

    bm.faces.new((v_out[0], v_out[2], v_out[3], v_out[1])).material_index = 0
    bm.faces.new((v_out[2], v_out[4], v_out[5], v_out[3])).material_index = 1
    bm.faces.new((v_out[0], v_out[1], v_in[1], v_in[0])).material_index = 0
    bm.faces.new((v_out[4], v_in[2], v_in[3], v_out[5])).material_index = 1
    bm.faces.new((v_out[0], v_in[0], v_in[2], v_out[4])).material_index = 0
    bm.faces.new((v_out[1], v_out[5], v_in[3], v_in[1])).material_index = 0
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    return _set_smooth(C.create_mesh_obj(name, bm, material=[mat_plate, mat_mid_band]), False)


def _add_jingasa_with_mon(
    name: str,
    base_center: Vector,
    radius: float,
    height: float,
    mat_lacquer: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_rim: bpy.types.Material,
    mat_liner: bpy.types.Material,
) -> bpy.types.Object:
    """
    Wide conical Sengoku Jingasa war-hat (+11% diameter, 10 segments, 73 tris):
      - Subtle antique gold/tan outer rim band around perimeter
      - Crisp conical black lacquer slope + subtle gold top finial
      - Bright gold Clan Mon crest (`가몬`) prominently on front (-Y) slope
      - Seated down over brow & 100% rigidly bound to Head!
    """
    bm = bmesh.new()
    segs = 10
    r = float(radius)
    h = float(height)

    # 3 rings -> 2 quad strips + apex fan + underside fan = 60 tris
    # mat indices: 0=lacquer, 1=bright_gold (mon crest), 2=liner, 3=subtle_gold_tan_rim
    prof = [
        (r, 0.000, 3),          # subtle antique gold/tan outer rim band
        (r * 0.945, 0.013, 0),  # crisp black-lacquered conical body
        (r * 0.11, h * 0.93, 3),
    ]
    rings = []
    for rad, zz, _ in prof:
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), zz)))
        rings.append(row)

    apex = bm.verts.new((0.0, 0.0, h * 1.03))
    inner_rim = [
        bm.verts.new((
            r * 0.96 * math.cos((2.0 * math.pi * i) / segs),
            r * 0.96 * math.sin((2.0 * math.pi * i) / segs),
            0.002,
        ))
        for i in range(segs)
    ]
    inner_apex = bm.verts.new((0.0, 0.0, h * 0.56))

    for ri in range(len(rings) - 1):
        mi = prof[ri][2]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = mi

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], apex)).material_index = 3
        bm.faces.new((inner_rim[ni], inner_rim[i], inner_apex)).material_index = 2

    # Prominent circular/pentagonal bright gold Clan Mon crest (`가몬`, 13 tris) on front (-Y) slope
    slope_ang = math.atan2(h, r * 0.94)
    crest_r_pos = r * 0.53
    crest_z_pos = h * (1.0 - 0.53 / 0.96) + 0.008
    crest_center = Vector((0.0, -crest_r_pos, crest_z_pos))
    n_dir = Vector((0.0, -math.sin(slope_ang), math.cos(slope_ang))).normalized()
    u_dir = Vector((1.0, 0.0, 0.0))
    v_dir = n_dir.cross(u_dir).normalized()

    mon_segs = 5
    mon_rad = 0.055
    base_loop = []
    top_loop = []
    for k in range(mon_segs):
        a = (2.0 * math.pi * k) / float(mon_segs)
        off = u_dir * (mon_rad * math.cos(a)) + v_dir * (mon_rad * math.sin(a))
        base_loop.append(bm.verts.new(crest_center - n_dir * 0.008 + off * 1.05))
        top_loop.append(bm.verts.new(crest_center + n_dir * 0.012 + off * 0.92))
    for k in range(mon_segs):
        nk = (k + 1) % mon_segs
        bm.faces.new((base_loop[k], base_loop[nk], top_loop[nk], top_loop[k])).material_index = 1
    bm.faces.new(top_loop).material_index = 1

    rot_m = Euler((math.radians(-3.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(base_center) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_lacquer, mat_gold, mat_liner, mat_rim])
    for poly in obj.data.polygons:
        poly.use_smooth = (poly.material_index == 0)
    return obj


def _add_waraji_foot(
    name: str,
    ankle_pt: Vector,
    mat_tabi: bpy.types.Material,
    mat_straw: bpy.types.Material,
) -> bpy.types.Object:
    """
    Distinct sculpted low-poly Sengoku foot wedge (18 tris each):
      - Broad flat woven-straw `Waraji` sandal sole platform (`z = 0.000..0.024m`)
      - Dark charcoal-navy `Tabi` sock upper (`z = 0.024..0.082m`) separating tan Suneate
        shin guard above from golden-straw sandal sole below!
    """
    bm = bmesh.new()
    cx = ankle_pt.x
    y_heel = ankle_pt.y + 0.062
    y_toe = ankle_pt.y - 0.168

    b_hl = bm.verts.new((cx + 0.048, y_heel, 0.0))
    b_hr = bm.verts.new((cx - 0.048, y_heel, 0.0))
    b_tr = bm.verts.new((cx - 0.052, y_toe, 0.0))
    b_tl = bm.verts.new((cx + 0.052, y_toe, 0.0))

    m_hl = bm.verts.new((cx + 0.048, y_heel, 0.024))
    m_hr = bm.verts.new((cx - 0.048, y_heel, 0.024))
    m_tr = bm.verts.new((cx - 0.050, y_toe + 0.004, 0.024))
    m_tl = bm.verts.new((cx + 0.050, y_toe + 0.004, 0.024))

    u_hl = bm.verts.new((cx + 0.036, y_heel - 0.014, 0.082))
    u_hr = bm.verts.new((cx - 0.036, y_heel - 0.014, 0.082))
    u_tr = bm.verts.new((cx - 0.036, y_toe + 0.026, 0.044))
    u_tl = bm.verts.new((cx + 0.036, y_toe + 0.026, 0.044))

    # Straw Waraji sole bottom + 4 woven-straw sandal edges
    bm.faces.new((b_hl, b_tl, b_tr, b_hr)).material_index = 1
    bm.faces.new((b_hl, b_hr, m_hr, m_hl)).material_index = 1
    bm.faces.new((b_tr, b_tl, m_tl, m_tr)).material_index = 1
    bm.faces.new((b_tl, b_hl, m_hl, m_tl)).material_index = 1
    bm.faces.new((b_hr, b_tr, m_tr, m_hr)).material_index = 1

    # Dark Tabi sock upper (4 side/instep faces; top buried inside shin guard omitted)
    bm.faces.new((m_hl, m_hr, u_hr, u_hl)).material_index = 0
    bm.faces.new((m_tr, m_tl, u_tl, u_tr)).material_index = 0
    bm.faces.new((m_tl, m_hl, u_hl, u_tl)).material_index = 0
    bm.faces.new((m_hr, m_tr, u_tr, u_hr)).material_index = 0
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    return _set_smooth(C.create_mesh_obj(name, bm, material=[mat_tabi, mat_straw]), False)


def _add_fist_hand(
    name: str,
    p0: Vector,
    p1: Vector,
    mat_skin: bpy.types.Material,
) -> bpy.types.Object:
    """Compact 4-sided gripping fist (10 tris each)."""
    bm = bmesh.new()
    axis = p1 - p0
    w_dir = axis.normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    r0 = [bm.verts.new(p0 + u_dir * (0.042 * math.cos(math.pi * 0.5 * k)) + v_dir * (0.038 * math.sin(math.pi * 0.5 * k))) for k in range(4)]
    r1 = [bm.verts.new(p1 + u_dir * (0.038 * math.cos(math.pi * 0.5 * k)) + v_dir * (0.034 * math.sin(math.pi * 0.5 * k))) for k in range(4)]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
    bm.faces.new(r1)
    return _set_smooth(C.create_mesh_obj(name, bm, material=mat_skin), True)


def _add_wakizashi_sidearm(
    name: str,
    hip_pt: Vector,
    mat_lacquer: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> bpy.types.Object:
    """Black-lacquered Wakizashi scabbard & gold-mounted hilt tucked at left waist (20 tris)."""
    bm = bmesh.new()
    prof = [
        (-0.38, 0.011, 0.018, 0),
        (+0.03, 0.024, 0.032, 1),
        (+0.18, 0.013, 0.020, 1),
    ]
    rings = []
    for zz, rx, ry, _ in prof:
        rings.append([
            bm.verts.new((+rx, 0.0, zz)),
            bm.verts.new((0.0, +ry, zz)),
            bm.verts.new((-rx, 0.0, zz)),
            bm.verts.new((0.0, -ry, zz)),
        ])
    for ri in range(len(rings) - 1):
        mi = prof[ri][3]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((rings[ri][k], rings[ri][nk], rings[ri + 1][nk], rings[ri + 1][k])).material_index = mi
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 1

    rot_m = Euler((math.radians(-52.0), math.radians(-8.0), math.radians(6.0)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(hip_pt) @ rot_m, verts=list(bm.verts))
    return _set_smooth(C.create_mesh_obj(name, bm, material=[mat_lacquer, mat_gold]), False)


def _add_nagayari_spear(
    name: str,
    grip_origin: Vector,
    shaft_dir: Vector,
    mat_bamboo: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_steel: bpy.types.Material,
) -> bpy.types.Object:
    """Authentic Sengoku Nagayari (long bamboo spear + gleaming steel blade, 40 tris)."""
    bm = bmesh.new()
    w_dir = shaft_dir.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(w_dir.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    n_s = 4
    shaft_prof = [
        (-0.46, 0.019, 1),
        (-0.34, 0.024, 0),
        (+1.05, 0.022, 2),
        (+1.20, 0.027, 2),
    ]
    s_rings = []
    for dist, rad, _ in shaft_prof:
        c = grip_origin + w_dir * dist
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s) + math.pi * 0.25
            row.append(bm.verts.new(c + u_dir * (rad * math.cos(ang)) + v_dir * (rad * math.sin(ang))))
        s_rings.append(row)

    for ri in range(len(s_rings) - 1):
        mi = shaft_prof[ri][2]
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((s_rings[ri][i], s_rings[ri][ni], s_rings[ri + 1][ni], s_rings[ri + 1][i])).material_index = mi
    bm.faces.new(list(reversed(s_rings[0]))).material_index = 1
    bm.faces.new(s_rings[-1]).material_index = 2

    b_base_c = grip_origin + w_dir * 1.19
    b_wide_c = grip_origin + w_dir * 1.28
    b_tip = bm.verts.new(grip_origin + w_dir * 1.58)

    r_base = [
        bm.verts.new(b_base_c + u_dir * 0.018),
        bm.verts.new(b_base_c + v_dir * 0.014),
        bm.verts.new(b_base_c - u_dir * 0.018),
        bm.verts.new(b_base_c - v_dir * 0.014),
    ]
    r_wide = [
        bm.verts.new(b_wide_c + u_dir * 0.045),
        bm.verts.new(b_wide_c + v_dir * 0.018),
        bm.verts.new(b_wide_c - u_dir * 0.045),
        bm.verts.new(b_wide_c - v_dir * 0.018),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((r_base[k], r_base[nk], r_wide[nk], r_wide[k])).material_index = 3
        bm.faces.new((r_wide[k], r_wide[nk], b_tip)).material_index = 3

    obj = C.create_mesh_obj(name, bm, material=[mat_bamboo, mat_iron, mat_gold, mat_steel])
    for poly in obj.data.polygons:
        poly.use_smooth = (poly.material_index != 3)
    return obj


# ==============================================================================
# POSE SOLVER: CHARACTER-SPACE BODY + 2-BONE ANALYTICAL ARM IK FOR TWO-HANDED SPEAR
# ==============================================================================

def _char_rot_to_bone_euler_deg(
    arm_obj: bpy.types.Object,
    bone_name: str,
    char_rot_deg: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    bone = arm_obj.data.bones[bone_name]
    m_rest = bone.matrix_local.to_3x3()
    r_char = Euler(
        (
            math.radians(float(char_rot_deg[0])),
            math.radians(float(char_rot_deg[1])),
            math.radians(float(char_rot_deg[2])),
        ),
        "XYZ",
    ).to_matrix()
    r_local = m_rest.inverted() @ r_char @ m_rest
    e_loc = r_local.to_euler("XYZ")
    return (math.degrees(e_loc.x), math.degrees(e_loc.y), math.degrees(e_loc.z))


def _world_vec_to_bone_loc(
    arm_obj: bpy.types.Object,
    bone_name: str,
    world_delta: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    bone = arm_obj.data.bones[bone_name]
    m_rest = bone.matrix_local.to_3x3()
    v_loc = m_rest.inverted() @ Vector(world_delta)
    return (float(v_loc.x), float(v_loc.y), float(v_loc.z))


def _solve_two_bone_arm_ik(
    arm_obj: bpy.types.Object,
    side: str,
    target_wrist_world: Vector,
    pole_offset_world: Vector,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    pb_chest = arm_obj.pose.bones["Chest"]
    b_chest = arm_obj.data.bones["Chest"]
    pb_ua = arm_obj.pose.bones[f"{side}_UpperArm"]
    b_ua = arm_obj.data.bones[f"{side}_UpperArm"]
    pb_fa = arm_obj.pose.bones[f"{side}_ForeArm"]
    b_fa = arm_obj.data.bones[f"{side}_ForeArm"]

    pb_ua.rotation_euler = (0.0, 0.0, 0.0)
    pb_fa.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    s_pos = pb_ua.head.copy()
    l1 = float(b_ua.length)
    l2 = float(b_fa.length)

    vec = target_wrist_world - s_pos
    raw_d = vec.length
    d = max(abs(l1 - l2) + 0.008, min((l1 + l2) * 0.985, raw_d))
    u = (vec / raw_d) if raw_d > 1e-5 else Vector((0.0, -1.0, 0.0))

    cos_a = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    perp = pole_offset_world - u * pole_offset_world.dot(u)
    if perp.length < 1e-5:
        perp = u.cross(Vector((0.0, 0.0, 1.0)))
    perp.normalize()

    elbow_pos = s_pos + (u * cos_a + perp * sin_a) * l1
    wrist_pos = s_pos + u * d

    m_ua_base = pb_chest.matrix.to_3x3() @ (b_chest.matrix_local.to_3x3().inverted() @ b_ua.matrix_local.to_3x3())
    y_ua_base = Vector((m_ua_base[0][1], m_ua_base[1][1], m_ua_base[2][1])).normalized()
    y_ua_goal = (elbow_pos - s_pos).normalized()
    q_ua = y_ua_base.rotation_difference(y_ua_goal)
    r_ua_local = m_ua_base.inverted() @ (q_ua.to_matrix() @ m_ua_base)
    e_ua = r_ua_local.to_euler("XYZ")
    pb_ua.rotation_euler = e_ua
    bpy.context.view_layer.update()

    m_fa_base = pb_ua.matrix.to_3x3() @ (b_ua.matrix_local.to_3x3().inverted() @ b_fa.matrix_local.to_3x3())
    y_fa_base = Vector((m_fa_base[0][1], m_fa_base[1][1], m_fa_base[2][1])).normalized()
    y_fa_goal = (wrist_pos - pb_fa.head).normalized()
    q_fa = y_fa_base.rotation_difference(y_fa_goal)
    r_fa_local = m_fa_base.inverted() @ (q_fa.to_matrix() @ m_fa_base)
    e_fa = r_fa_local.to_euler("XYZ")
    pb_fa.rotation_euler = e_fa
    bpy.context.view_layer.update()

    return (
        (math.degrees(e_ua.x), math.degrees(e_ua.y), math.degrees(e_ua.z)),
        (math.degrees(e_fa.x), math.degrees(e_fa.y), math.degrees(e_fa.z)),
    )


def _solve_pose_snapshot(
    arm_obj: bpy.types.Object,
    mesh_obj: Optional[bpy.types.Object],
    char_rots: Dict[str, Tuple[float, float, float]],
    pelvis_world_loc: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    spear_ik: Optional[Tuple[Vector, Vector, float]] = None,
    r_hand_ik_only: Optional[Vector] = None,
    spear_world_dir_override: Optional[Vector] = None,
    spear_world_offset: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    auto_ground_collapse: bool = False,
) -> Dict[str, Tuple[Tuple[float, float, float], Optional[Tuple[float, float, float]]]]:
    arm_obj.data.pose_position = "POSE"
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)

    out: Dict[str, Tuple[Tuple[float, float, float], Optional[Tuple[float, float, float]]]] = {}

    p_loc_local = _world_vec_to_bone_loc(arm_obj, "Pelvis", pelvis_world_loc)
    pb_pelvis = arm_obj.pose.bones["Pelvis"]
    pb_pelvis.location = p_loc_local

    for bname, crot in char_rots.items():
        if bname == "Weapon_R":
            continue
        loc_eul_deg = _char_rot_to_bone_euler_deg(arm_obj, bname, crot)
        pb = arm_obj.pose.bones[bname]
        pb.rotation_euler = tuple(math.radians(a) for a in loc_eul_deg)
        out[bname] = (loc_eul_deg, p_loc_local if bname == "Pelvis" else None)

    if "Pelvis" not in out:
        out["Pelvis"] = ((0.0, 0.0, 0.0), p_loc_local)

    bpy.context.view_layer.update()

    target_spear_dir: Optional[Vector] = spear_world_dir_override
    if spear_ik is not None:
        rear_grip, sp_dir, grip_span = spear_ik
        sp_dir_n = sp_dir.normalized()
        front_grip = rear_grip + sp_dir_n * float(grip_span)

        r_ua_deg, r_fa_deg = _solve_two_bone_arm_ik(
            arm_obj, "R", rear_grip, pole_offset_world=Vector((-0.18, +0.22, -0.62)),
        )
        l_ua_deg, l_fa_deg = _solve_two_bone_arm_ik(
            arm_obj, "L", front_grip, pole_offset_world=Vector((+0.16, +0.08, -0.72)),
        )
        out["R_UpperArm"] = (r_ua_deg, None)
        out["R_ForeArm"] = (r_fa_deg, None)
        out["L_UpperArm"] = (l_ua_deg, None)
        out["L_ForeArm"] = (l_fa_deg, None)

        p_r = arm_obj.pose.bones["R_ForeArm"].tail.copy()
        p_l = arm_obj.pose.bones["L_ForeArm"].tail.copy()
        if (p_l - p_r).length > 0.12:
            target_spear_dir = (p_l - p_r).normalized()
        else:
            target_spear_dir = sp_dir_n
    elif r_hand_ik_only is not None:
        r_ua_deg, r_fa_deg = _solve_two_bone_arm_ik(
            arm_obj, "R", r_hand_ik_only, pole_offset_world=Vector((-0.36, +0.28, -0.36)),
        )
        out["R_UpperArm"] = (r_ua_deg, None)
        out["R_ForeArm"] = (r_fa_deg, None)

    pb_weap = arm_obj.pose.bones["Weapon_R"]
    pb_rfa = arm_obj.pose.bones["R_ForeArm"]
    b_weap = arm_obj.data.bones["Weapon_R"]
    b_rfa = arm_obj.data.bones["R_ForeArm"]

    if target_spear_dir is not None:
        y_axis = target_spear_dir.normalized()
        up_ref = Vector((0.0, 0.0, 1.0)) if abs(y_axis.z) < 0.94 else Vector((1.0, 0.0, 0.0))
        x_axis = y_axis.cross(up_ref).normalized()
        z_axis = x_axis.cross(y_axis).normalized()
        m_target = Matrix((
            (x_axis.x, y_axis.x, z_axis.x),
            (x_axis.y, y_axis.y, z_axis.y),
            (x_axis.z, y_axis.z, z_axis.z),
        ))

        m_base = pb_rfa.matrix.to_3x3() @ (b_rfa.matrix_local.to_3x3().inverted() @ b_weap.matrix_local.to_3x3())
        r_weap_local = m_base.inverted() @ m_target
        e_w = r_weap_local.to_euler("XYZ")
        pb_weap.rotation_euler = e_w

        w_loc_local = None
        if any(abs(v) > 1e-5 for v in spear_world_offset):
            v_wl = m_base.inverted() @ Vector(spear_world_offset)
            pb_weap.location = (float(v_wl.x), float(v_wl.y), float(v_wl.z))
            w_loc_local = (float(v_wl.x), float(v_wl.y), float(v_wl.z))

        out["Weapon_R"] = ((math.degrees(e_w.x), math.degrees(e_w.y), math.degrees(e_w.z)), w_loc_local)

    bpy.context.view_layer.update()

    if auto_ground_collapse and mesh_obj is not None:
        dg = bpy.context.evaluated_depsgraph_get()
        eval_obj = mesh_obj.evaluated_get(dg)
        me_eval = eval_obj.to_mesh()
        if len(me_eval.vertices) > 0:
            xs = [v.co.x for v in me_eval.vertices]
            ys = [v.co.y for v in me_eval.vertices]
            zs = [v.co.z for v in me_eval.vertices]
            shift_world = Vector((
                -0.5 * (min(xs) + max(xs)),
                -0.5 * (min(ys) + max(ys)),
                -min(zs) + 0.006,
            ))
            eval_obj.to_mesh_clear()
            refined_world_loc = (
                pelvis_world_loc[0] + shift_world.x,
                pelvis_world_loc[1] + shift_world.y,
                pelvis_world_loc[2] + shift_world.z,
            )
            p_loc_refined = _world_vec_to_bone_loc(arm_obj, "Pelvis", refined_world_loc)
            pb_pelvis.location = p_loc_refined
            out["Pelvis"] = (out["Pelvis"][0], p_loc_refined)
            bpy.context.view_layer.update()
        else:
            eval_obj.to_mesh_clear()

    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    return out


def _snapshots_to_clip_dict(
    frame_snaps: Sequence[Tuple[int, Dict[str, Tuple[Tuple[float, float, float], Optional[Tuple[float, float, float]]]]]],
) -> Dict[str, List[tuple]]:
    all_bones: List[str] = []
    for _, snap in frame_snaps:
        for b in snap.keys():
            if b not in all_bones:
                all_bones.append(b)

    clip_dict: Dict[str, List[tuple]] = {}
    for b in all_bones:
        has_loc = any((b in snap and snap[b][1] is not None) for _, snap in frame_snaps)
        entries: List[tuple] = []
        for fnum, snap in frame_snaps:
            rot_deg, loc_val = snap.get(b, ((0.0, 0.0, 0.0), None))
            if has_loc:
                entries.append((int(fnum), rot_deg, loc_val if loc_val is not None else (0.0, 0.0, 0.0)))
            else:
                entries.append((int(fnum), rot_deg))
        clip_dict[b] = entries
    return clip_dict


# ==============================================================================
# MAIN BUILDER ENTRYPOINT
# ==============================================================================

def build_walker(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """Build, rig, animate, render contact sheet, and verify GLB for Imjin War `walker`."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("walker") or 600

    # ------------------------------------------------------------------
    # 1. High-Contrast Sengoku Yari Ashigaru PBR Palette (Sharp Armor vs Cloth Separation!)
    # ------------------------------------------------------------------
    mat_jingasa = C.custom_pbr_material(
        "mat_walker_jingasa", base_hex="#2B2A31", metallic=0.30, roughness=0.28,
        noise_scale=18.0, color_var=0.10, rough_var=0.08, bump_strength=0.08, voronoi_mix=0.10,
    )
    mat_gold = C.custom_pbr_material(
        "mat_walker_gold", base_hex="#E6B84E", metallic=0.50, roughness=0.26,
        noise_scale=16.0, color_var=0.12, rough_var=0.08, bump_strength=0.06, voronoi_mix=0.08,
    )
    mat_jingasa_rim = C.custom_pbr_material(
        "mat_walker_jingasa_rim", base_hex="#9E7E46", metallic=0.36, roughness=0.36,
        noise_scale=18.0, color_var=0.12, rough_var=0.10, bump_strength=0.06, voronoi_mix=0.08,
    )
    mat_cuirass_dark = C.custom_pbr_material(
        "mat_walker_okegawa_dark", base_hex="#432E28", metallic=0.26, roughness=0.33,
        noise_scale=20.0, color_var=0.12, rough_var=0.10, bump_strength=0.16, voronoi_mix=0.14,
    )
    mat_cuirass_mid = C.custom_pbr_material(
        "mat_walker_okegawa_mid", base_hex="#634338", metallic=0.20, roughness=0.35,
        noise_scale=20.0, color_var=0.14, rough_var=0.10, bump_strength=0.16, voronoi_mix=0.14,
    )
    mat_armor_trim = C.custom_pbr_material(
        "mat_walker_iron_trim", base_hex="#242126", metallic=0.36, roughness=0.32,
        noise_scale=18.0, color_var=0.10, rough_var=0.08, bump_strength=0.10, voronoi_mix=0.10,
    )
    mat_sleeves = C.custom_pbr_material(
        "mat_walker_kosode_red", base_hex="#C23E2F", metallic=0.0, roughness=0.78,
        noise_scale=22.0, color_var=0.14, rough_var=0.10, bump_strength=0.14, voronoi_mix=0.08,
    )
    mat_sash = C.get_pbr_material("joseon_white_tunic")
    mat_pants = C.custom_pbr_material(
        "mat_walker_hakama_indigo", base_hex="#385076", metallic=0.0, roughness=0.78,
        noise_scale=22.0, color_var=0.16, rough_var=0.10, bump_strength=0.14, voronoi_mix=0.08,
    )
    mat_tabi = C.custom_pbr_material(
        "mat_walker_tabi_dark", base_hex="#263147", metallic=0.0, roughness=0.82,
        noise_scale=22.0, color_var=0.12, rough_var=0.10, bump_strength=0.12, voronoi_mix=0.08,
    )
    mat_shinguard = C.custom_pbr_material(
        "mat_walker_suneate", base_hex="#9A764A", metallic=0.16, roughness=0.46,
        noise_scale=20.0, color_var=0.18, rough_var=0.12, bump_strength=0.16, voronoi_mix=0.14,
    )
    mat_bracer = C.custom_pbr_material(
        "mat_walker_kote", base_hex="#3B2C27", metallic=0.14, roughness=0.46,
        noise_scale=20.0, color_var=0.14, rough_var=0.10, bump_strength=0.14, voronoi_mix=0.12,
    )
    mat_sandal = C.custom_pbr_material(
        "mat_walker_waraji", base_hex="#CAA96C", metallic=0.0, roughness=0.84,
        noise_scale=26.0, color_var=0.18, rough_var=0.10, bump_strength=0.20, voronoi_mix=0.14,
    )
    mat_skin = C.custom_pbr_material(
        "mat_walker_skin", base_hex="#DDA981", metallic=0.0, roughness=0.66,
        noise_scale=20.0, color_var=0.08, rough_var=0.08, bump_strength=0.05, voronoi_mix=0.05,
    )
    mat_bamboo = C.custom_pbr_material(
        "mat_walker_bamboo", base_hex="#C6AD66", metallic=0.0, roughness=0.46,
        noise_scale=18.0, color_var=0.16, rough_var=0.10, bump_strength=0.12, voronoi_mix=0.08,
    )
    mat_steel = C.custom_pbr_material(
        "mat_walker_yari_steel", base_hex="#E6EDF5", metallic=0.38, roughness=0.26,
        noise_scale=20.0, color_var=0.08, rough_var=0.08, bump_strength=0.04, voronoi_mix=0.05,
    )

    # ------------------------------------------------------------------
    # 2. 15-Bone Humanoid Skeleton (Flush Athletic Shoulders & Hips)
    # ------------------------------------------------------------------
    scale_h = 1.68
    bone_defs = list(C.HUMANOID_15_BONES(scale_h=scale_h, width_mult=0.64, hunch_deg=2.5))
    spear_rest_dir = Vector((0.26, -0.76, 0.59)).normalized()
    for idx, bdef in enumerate(bone_defs):
        if bdef[0] == "Weapon_R":
            wh = Vector(bdef[1])
            wt = wh + spear_rest_dir * (0.24 * scale_h)
            bone_defs[idx] = ("Weapon_R", (wh.x, wh.y, wh.z), (wt.x, wt.y, wt.z), bdef[3], bdef[4])

    bmap: Dict[str, Tuple[Vector, Vector]] = {
        bname: (Vector(bh), Vector(bt)) for bname, bh, bt, _, _ in bone_defs
    }

    # ------------------------------------------------------------------
    # 3. Sculpt Multi-Part Sengoku Yari Ashigaru Mesh (~575 raw tris, ZERO Decimate!)
    # ------------------------------------------------------------------
    parts: List[bpy.types.Object] = []

    p_pel0, p_pel1 = bmap["Pelvis"]
    parts.append(_add_pelvis_hips("pelvis_hips", p_pel0, p_pel1, mat_pants))

    p_waist = bmap["Spine"][0]
    p_neck = bmap["Chest"][1]
    cuirass_obj = _add_okegawa_cuirass(
        "okegawa_cuirass", p_waist, p_neck,
        mat_dark_walnut=mat_cuirass_dark,
        mat_mid_walnut=mat_cuirass_mid,
        mat_collar=mat_sleeves,
    )
    C.tag_rigid_bone(cuirass_obj, "Chest")
    parts.append(cuirass_obj)

    obi_obj = _add_obi_sash("obi_sash", Vector((0.0, p_waist.y - 0.004, p_waist.z + 0.014)), mat_sash)
    C.tag_rigid_bone(obi_obj, "Pelvis")
    parts.append(obi_obj)

    tz = p_waist.z - 0.012
    tf_l = _add_kusazuri_tasset(
        "tasset_front_L", Vector((+0.082, p_waist.y - 0.118, tz)),
        top_w=0.142, bot_w=0.168, height=0.205, thick=0.024, flare_y=-0.032,
        rot_z_deg=-8.0, mat_plate=mat_cuirass_dark, mat_mid_band=mat_cuirass_mid,
    )
    C.tag_rigid_bone(tf_l, "L_Thigh")
    parts.append(tf_l)

    tf_r = _add_kusazuri_tasset(
        "tasset_front_R", Vector((-0.082, p_waist.y - 0.118, tz)),
        top_w=0.142, bot_w=0.168, height=0.205, thick=0.024, flare_y=-0.032,
        rot_z_deg=+8.0, mat_plate=mat_cuirass_dark, mat_mid_band=mat_cuirass_mid,
    )
    C.tag_rigid_bone(tf_r, "R_Thigh")
    parts.append(tf_r)

    tb_l = _add_kusazuri_tasset(
        "tasset_back_L", Vector((+0.082, p_waist.y + 0.116, tz)),
        top_w=0.142, bot_w=0.166, height=0.195, thick=0.024, flare_y=-0.028,
        rot_z_deg=188.0, mat_plate=mat_cuirass_dark, mat_mid_band=mat_cuirass_mid,
    )
    C.tag_rigid_bone(tb_l, "Pelvis")
    parts.append(tb_l)

    tb_r = _add_kusazuri_tasset(
        "tasset_back_R", Vector((-0.082, p_waist.y + 0.116, tz)),
        top_w=0.142, bot_w=0.166, height=0.195, thick=0.024, flare_y=-0.028,
        rot_z_deg=172.0, mat_plate=mat_cuirass_dark, mat_mid_band=mat_cuirass_mid,
    )
    C.tag_rigid_bone(tb_r, "Pelvis")
    parts.append(tb_r)

    wak_obj = _add_wakizashi_sidearm(
        "wakizashi_saya",
        Vector((+0.180, p_waist.y + 0.015, p_waist.z + 0.005)),
        mat_lacquer=mat_jingasa,
        mat_gold=mat_gold,
    )
    C.tag_rigid_bone(wak_obj, "Pelvis")
    parts.append(wak_obj)

    p_head0, p_head1 = bmap["Head"]
    head_obj = _add_sculpted_limb(
        "head_face", p_head0 - Vector((0.0, 0.0, 0.018)), p_head0 + (p_head1 - p_head0) * 0.74,
        r0=0.070, r_mid=0.102, r1=0.084, sides=7, mid_t=0.52,
        cap_start="none", cap_end="flat", ellipticity=(0.93, 1.04),
        materials=[mat_skin, mat_armor_trim], strip_mat_indices=(0, 1),
    )
    C.tag_rigid_bone(head_obj, "Head")
    parts.append(head_obj)

    jingasa_base = Vector((0.0, p_head0.y - 0.012, p_head0.z + 0.138))
    jingasa_obj = _add_jingasa_with_mon(
        "jingasa_helmet", jingasa_base, radius=0.308, height=0.186,
        mat_lacquer=mat_jingasa, mat_gold=mat_gold, mat_rim=mat_jingasa_rim, mat_liner=mat_armor_trim,
    )
    C.tag_rigid_bone(jingasa_obj, "Head")
    parts.append(jingasa_obj)

    for side, s_sign in (("L", +1.0), ("R", -1.0)):
        ua0, ua1 = bmap[f"{side}_UpperArm"]
        fa0, fa1 = bmap[f"{side}_ForeArm"]
        th0, th1 = bmap[f"{side}_Thigh"]
        ca0, ca1 = bmap[f"{side}_Calf"]

        ua0_tucked = ua0 + Vector((-0.024 * s_sign, 0.0, 0.010))
        parts.append(_add_sculpted_limb(
            f"{side}_upper_arm", ua0_tucked, ua1,
            r0=0.064, r_mid=0.067, r1=0.052, sides=5, mid_t=0.48,
            cap_start="none", cap_end="flat",
            materials=[mat_sleeves],
        ))

        sode_obj = _add_sode_shoulder(
            f"{side}_sode", ua0, ua1,
            side_sign=s_sign, mat_plate=mat_cuirass_dark, mat_mid_band=mat_cuirass_mid,
        )
        C.tag_rigid_bone(sode_obj, f"{side}_UpperArm")
        parts.append(sode_obj)

        parts.append(_add_sculpted_limb(
            f"{side}_forearm", fa0, fa1,
            r0=0.054, r_mid=0.051, r1=0.041, sides=4, mid_t=0.42,
            cap_start="flat", cap_end="none",
            materials=[mat_bracer, mat_armor_trim], strip_mat_indices=(0, 1),
        ))
        f_dir = (fa1 - fa0).normalized()
        hand_obj = _add_fist_hand(f"{side}_hand", fa1 - f_dir * 0.012, fa1 + f_dir * 0.066, mat_skin)
        C.tag_rigid_bone(hand_obj, f"{side}_ForeArm")
        parts.append(hand_obj)

        parts.append(_add_sculpted_limb(
            f"{side}_thigh", th0 + Vector((0.0, 0.0, 0.025)), th1,
            r0=0.098, r_mid=0.110, r1=0.073, sides=5, mid_t=0.52,
            cap_start="none", cap_end="flat", ellipticity=(1.04, 1.08),
            materials=[mat_pants],
        ))

        parts.append(_add_sculpted_limb(
            f"{side}_calf", ca0, ca1,
            r0=0.071, r_mid=0.069, r1=0.050, sides=5, mid_t=0.38,
            cap_start="flat", cap_end="none",
            materials=[mat_armor_trim, mat_shinguard], strip_mat_indices=(0, 1),
        ))

        foot_obj = _add_waraji_foot(f"{side}_foot", ca1, mat_tabi=mat_tabi, mat_straw=mat_sandal)
        C.tag_rigid_bone(foot_obj, f"{side}_Calf")
        parts.append(foot_obj)

    weap_h, weap_t = bmap["Weapon_R"]
    yari_obj = _add_nagayari_spear(
        "nagayari_spear",
        grip_origin=weap_h,
        shaft_dir=(weap_t - weap_h).normalized(),
        mat_bamboo=mat_bamboo,
        mat_iron=mat_armor_trim,
        mat_gold=mat_gold,
        mat_steel=mat_steel,
    )
    C.tag_rigid_bone(yari_obj, "Weapon_R")
    parts.append(yari_obj)

    # ------------------------------------------------------------------
    # 4. Join (< 600 raw tris -> 0 Decimate!), Ground, Bake AO + VC, Skin
    # ------------------------------------------------------------------
    walker_mesh = C.join_and_ground_meshes(
        parts,
        name="WalkerYariAshigaruMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    arm_obj = C.create_armature("WalkerYariAshigaruRig", bone_defs)
    C.skin_mesh_to_armature(
        walker_mesh,
        arm_obj,
        falloff_power=3.0,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L"),
    )

    # ------------------------------------------------------------------
    # 5. Author 4 Dramatic Two-Handed Nagayari NLA Animation Clips
    # ------------------------------------------------------------------
    # IDLE (24f): Poised two-handed diagonal yari combat guard with tucked natural elbows
    idle_snap_1 = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (3.0, 0.0, -12.0),
            "Spine": (3.0, 0.0, -4.0),
            "Chest": (4.0, 0.0, -4.0),
            "Head": (-6.0, -2.0, 20.0),
            "L_Thigh": (-14.0, -5.0, 8.0),
            "L_Calf": (18.0, 0.0, 0.0),
            "R_Thigh": (12.0, 6.0, -10.0),
            "R_Calf": (14.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, 0.0, -0.020),
        spear_ik=(
            Vector((-0.18, +0.02, 0.85)),
            Vector((+0.30, -0.78, +0.55)),
            0.44,
        ),
    )
    idle_snap_2 = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (6.0, 0.0, -20.0),
            "Spine": (5.0, 0.0, -6.0),
            "Chest": (7.0, 0.0, -7.0),
            "Head": (-9.0, 3.0, 30.0),
            "L_Thigh": (-22.0, -5.0, 8.0),
            "L_Calf": (28.0, 0.0, 0.0),
            "R_Thigh": (16.0, 6.0, -10.0),
            "R_Calf": (22.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, -0.020, -0.056),
        spear_ik=(
            Vector((-0.19, +0.00, 0.81)),
            Vector((+0.28, -0.82, +0.50)),
            0.44,
        ),
    )
    C.register_nla_clip(
        arm_obj, "Idle", 24,
        _snapshots_to_clip_dict([
            (1, idle_snap_1),
            (12, idle_snap_2),
            (24, idle_snap_1),
        ]),
    )

    # MOVE (24f, sampled at frames 1, 6, 12, 18):
    # True symmetric anti-phase 4-stage march with 20-25 deg forward torso lean
    move_1_l_contact = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (8.0, -2.0, -14.0),
            "Spine": (7.0, 0.0, -5.0),
            "Chest": (7.0, 0.0, -8.0),
            "Head": (-14.0, 0.0, 22.0),
            "L_Thigh": (-42.0, -4.0, 0.0),
            "L_Calf": (8.0, 0.0, 0.0),
            "R_Thigh": (32.0, 4.0, 0.0),
            "R_Calf": (10.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, 0.0, -0.038),
        spear_ik=(
            Vector((-0.20, +0.02, 0.85)),
            Vector((+0.18, -0.86, +0.48)),
            0.40,
        ),
    )
    move_2_l_recoil_r_pass = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (10.0, -3.0, -4.0),
            "Spine": (7.0, 0.0, -2.0),
            "Chest": (8.0, 0.0, -2.0),
            "Head": (-16.0, 0.0, 8.0),
            "L_Thigh": (-14.0, -3.0, 0.0),
            "L_Calf": (32.0, 0.0, 0.0),
            "R_Thigh": (-22.0, 4.0, 0.0),
            "R_Calf": (58.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, -0.01, -0.072),
        spear_ik=(
            Vector((-0.20, -0.06, 0.81)),
            Vector((+0.16, -0.90, +0.40)),
            0.40,
        ),
    )
    move_3_r_contact = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (8.0, 2.0, 14.0),
            "Spine": (7.0, 0.0, 6.0),
            "Chest": (7.0, 0.0, 10.0),
            "Head": (-14.0, 0.0, -24.0),
            "L_Thigh": (34.0, -4.0, 0.0),
            "L_Calf": (10.0, 0.0, 0.0),
            "R_Thigh": (-44.0, 4.0, 0.0),
            "R_Calf": (8.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, 0.0, -0.036),
        spear_ik=(
            Vector((-0.17, -0.18, 0.86)),
            Vector((+0.14, -0.89, +0.43)),
            0.38,
        ),
    )
    move_4_r_highpoint_l_drive = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (7.0, 2.0, -2.0),
            "Spine": (6.0, 0.0, -2.0),
            "Chest": (7.0, 0.0, -3.0),
            "Head": (-13.0, 0.0, 8.0),
            "L_Thigh": (-44.0, -4.0, 0.0),
            "L_Calf": (60.0, 0.0, 0.0),
            "R_Thigh": (4.0, 3.0, 0.0),
            "R_Calf": (14.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, 0.01, +0.016),
        spear_ik=(
            Vector((-0.19, -0.03, 0.90)),
            Vector((+0.18, -0.82, +0.54)),
            0.40,
        ),
    )
    C.register_nla_clip(
        arm_obj, "Move", 24,
        _snapshots_to_clip_dict([
            (1, move_1_l_contact),
            (6, move_2_l_recoil_r_pass),
            (12, move_3_r_contact),
            (18, move_4_r_highpoint_l_drive),
            (24, move_1_l_contact),
        ]),
    )

    # ATTACK (21f -> at_span=20, sampled at exact frames 4, 9, 13, 17):
    atk_1_pullback = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (1.0, 0.0, -32.0),
            "Spine": (-3.0, 0.0, -12.0),
            "Chest": (-4.0, 0.0, -16.0),
            "Head": (4.0, 0.0, 52.0),
            "L_Thigh": (-24.0, -5.0, 10.0),
            "L_Calf": (28.0, 0.0, 0.0),
            "R_Thigh": (26.0, 7.0, -14.0),
            "R_Calf": (40.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, +0.18, -0.062),
        spear_ik=(
            Vector((-0.25, +0.34, 0.88)),
            Vector((+0.12, -0.98, +0.16)),
            0.38,
        ),
    )
    atk_2_thrust = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (11.0, 0.0, -4.0),
            "Spine": (7.0, 0.0, 4.0),
            "Chest": (8.0, 0.0, 8.0),
            "Head": (-16.0, 0.0, -8.0),
            "L_Thigh": (-46.0, -5.0, 4.0),
            "L_Calf": (48.0, 0.0, 0.0),
            "R_Thigh": (32.0, 6.0, -6.0),
            "R_Calf": (14.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, -0.08, -0.075),
        spear_ik=(
            Vector((-0.20, -0.12, 0.91)),
            Vector((+0.10, -0.985, +0.14)),
            0.38,
        ),
    )
    atk_3_extension = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (15.0, 0.0, 12.0),
            "Spine": (10.0, 0.0, 10.0),
            "Chest": (11.0, 0.0, 16.0),
            "Head": (-22.0, 0.0, -32.0),
            "L_Thigh": (-58.0, -5.0, 4.0),
            "L_Calf": (58.0, 0.0, 0.0),
            "R_Thigh": (44.0, 6.0, -6.0),
            "R_Calf": (10.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, -0.28, -0.112),
        spear_ik=(
            Vector((-0.11, -0.52, 0.96)),
            Vector((+0.06, -0.99, +0.12)),
            0.24,
        ),
    )
    atk_4_recovery = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (5.0, 0.0, -14.0),
            "Spine": (4.0, 0.0, -4.0),
            "Chest": (5.0, 0.0, -6.0),
            "Head": (-8.0, 0.0, 20.0),
            "L_Thigh": (-22.0, -5.0, 6.0),
            "L_Calf": (26.0, 0.0, 0.0),
            "R_Thigh": (16.0, 6.0, -8.0),
            "R_Calf": (18.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.0, -0.04, -0.034),
        spear_ik=(
            Vector((-0.19, -0.03, 0.86)),
            Vector((+0.24, -0.80, +0.55)),
            0.42,
        ),
    )
    C.register_nla_clip(
        arm_obj, "Attack", 21,
        _snapshots_to_clip_dict([
            (1, idle_snap_1),
            (4, atk_1_pullback),
            (9, atk_2_thrust),
            (13, atk_3_extension),
            (17, atk_4_recovery),
            (21, idle_snap_1),
        ]),
    )

    # DIE (24f -> di_span=23, sampled at exact frames 8 and 24):
    die_1_stagger = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (-12.0, 9.0, 12.0),
            "Spine": (-10.0, 5.0, 6.0),
            "Chest": (-12.0, 7.0, 8.0),
            "Head": (-8.0, 6.0, -10.0),
            "L_UpperArm": (-20.0, -54.0, 0.0),
            "L_ForeArm": (-18.0, -16.0, 0.0),
            "L_Thigh": (-34.0, -14.0, 0.0),
            "L_Calf": (28.0, 0.0, 0.0),
            "R_Thigh": (14.0, 8.0, 0.0),
            "R_Calf": (28.0, 0.0, 0.0),
        },
        pelvis_world_loc=(0.05, +0.09, -0.055),
        r_hand_ik_only=Vector((-0.48, -0.10, 0.94)),
        spear_world_dir_override=Vector((-0.16, +0.16, +0.974)),
    )

    die_2_collapse = _solve_pose_snapshot(
        arm_obj, walker_mesh,
        char_rots={
            "Pelvis": (84.0, 12.0, -8.0),
            "Spine": (3.0, -4.0, 4.0),
            "Chest": (2.0, -5.0, 4.0),
            "Head": (8.0, -12.0, 22.0),
            "L_UpperArm": (-62.0, -34.0, 0.0),
            "L_ForeArm": (-40.0, 0.0, 0.0),
            "R_UpperArm": (-28.0, 34.0, 0.0),
            "R_ForeArm": (-24.0, 0.0, 0.0),
            "L_Thigh": (-14.0, -24.0, 18.0),
            "L_Calf": (46.0, 0.0, -10.0),
            "R_Thigh": (6.0, 10.0, -12.0),
            "R_Calf": (10.0, 0.0, 8.0),
        },
        pelvis_world_loc=(0.0, +0.30, -0.71),
        spear_world_dir_override=Vector((0.06, -0.998, 0.008)),
        spear_world_offset=(-0.10, 0.0, -0.025),
        auto_ground_collapse=True,
    )
    C.register_nla_clip(
        arm_obj, "Die", 24,
        _snapshots_to_clip_dict([
            (1, idle_snap_1),
            (8, die_1_stagger),
            (18, die_2_collapse),
            (24, die_2_collapse),
        ]),
    )

    # ------------------------------------------------------------------
    # 6. Render Studio Eevee Unit-Motion Contact Sheet & Verify GLB
    # ------------------------------------------------------------------
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, walker_mesh],
            title="SENGOKU YARI ASHIGARU SPEARMAN (WALKER) - CONTACT SHEET",
            subtitle="1592 IMJIN WAR HISTORICAL RTS / 3D MODEL & 12-POSE SKELETAL KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm_obj,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, walker_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War `walker` GLB & contact sheet.")
    parser.add_argument("--out-glb", required=True, help="Output .glb path")
    parser.add_argument("--out-sheet", default=None, help="Optional output contact sheet .png path")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_walker(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
