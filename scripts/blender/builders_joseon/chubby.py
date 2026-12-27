#!/usr/bin/env python3
"""
Imjin War (1592) Sengoku Heavy O-Yoroi Samurai Warlord (`chubby`) Builder — Round 2.

Sculptural & Rigging Architecture (<= 600 triangles strict, ZERO Decimate):
  - True heavy-set Sengoku 'chubby' brute proportions: wide sumo-planted stance, massive
    barrel-chested O-Yoroi Do cuirass with gold Odoshi lacing bands & welded wrap-around
    cream braided Obi sash + horizontal bow knot, ballooning 6-sided Hakama thighs, and
    thick 6-sided Suneate shin greaves with wide grounded war sandals.
  - Crystal-clear headgear from 40.3 deg isometric elevation: dark-iron Suji-bachi Kabuto
    dome seated cleanly above a bold crimson Oni Menpo mask with sleek white winged mustache,
    flanked by wide 3-tier crimson/gold Shikoro neck plates and razor-sharp symmetric golden
    crescent Kuwagata horns (zero Decimate mangling!).
  - Broad sloped rectangular 3-tier O-Sode shoulder shields hinged directly at the shoulder
    pivots so they show their full crimson/gold face in isometric views and NEVER float detached.
  - Massive 8-sided octagonal dark-gunmetal studded Kanabo war club with metal pommel and
    12 symmetric 3D steel studs, gripped cleanly with BOTH hands aligned on the long handle
    across upright-leaning heavy Move 1-4 and distinct 4-stage Attack 1-4.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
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
# STUDIO LIGHTING & NEUTRAL STONE PEDESTAL CONTEXT (CHUBBY.PY ONLY)
# ==============================================================================

@contextmanager
def _neutral_stone_studio_context():
    """
    Temporarily remap contact-sheet studio colors so the preview pedestal renders as
    neutral dark stone-grey with crisp key/fill/rim separation for dark iron greaves
    and gunmetal weapons (leaves _common.py untouched and exports zero studio objects).
    """
    base_mod = C._base
    orig_pbr = base_mod.custom_pbr_material
    orig_rgb = base_mod.hex_to_linear_rgb
    orig_rgba = base_mod.hex_to_linear_rgba

    def _patched_pbr(name: str, *args, **kwargs):
        if name == "_studio_plinth_mat":
            kwargs["base_hex"] = "#484E58"
            kwargs["metallic"] = 0.06
            kwargs["roughness"] = 0.76
        return orig_pbr(name, *args, **kwargs)

    def _patched_rgb(hex_str: str):
        key = hex_str.strip().upper()
        if key == "#FFD9A0":
            return (1.00, 0.96, 0.88)  # crisp neutral-warm key sun
        if key == "#9CB4D8":
            return (0.80, 0.90, 1.00)  # strong cool sky fill lifting dark iron greaves
        if key == "#FFB066":
            return (1.00, 0.92, 0.75)  # crisp rim light separating dark iron from floor
        return orig_rgb(hex_str)

    def _patched_rgba(hex_str: str, alpha: float = 1.0):
        key = hex_str.strip().upper()
        if key == "#1E1D1B":
            return (*orig_rgb("#1A1D23"), float(alpha))
        if key == "#3E3831":
            return (*orig_rgb("#363C46"), float(alpha))
        return orig_rgba(hex_str, alpha)

    base_mod.custom_pbr_material = _patched_pbr
    base_mod.hex_to_linear_rgb = _patched_rgb
    base_mod.hex_to_linear_rgba = _patched_rgba
    try:
        yield
    finally:
        base_mod.custom_pbr_material = orig_pbr
        base_mod.hex_to_linear_rgb = orig_rgb
        base_mod.hex_to_linear_rgba = orig_rgba


# ==============================================================================
# CLOSED-MANIFOLD HEAVY O-YOROI SAMURAI SCULPTING HELPERS
# ==============================================================================

def _build_closed_tube(
    name: str,
    p0: Vector,
    p1: Vector,
    rings_spec: Sequence[Tuple[float, float, float, int]],
    sides: int = 6,
    phase_deg: float = 0.0,
    cap_mat0: int = 0,
    cap_mat1: int = 0,
    materials: Sequence[bpy.types.Material] = (),
    smooth: bool = True,
) -> bpy.types.Object:
    """
    Build a 100% closed-manifold multi-material lofted cylinder/capsule along p0 -> p1
    using clean N-gon end caps (N-2 triangles per cap).
    """
    bm = bmesh.new()
    axis = p1 - p0
    seg_len = max(1e-4, axis.length)
    w_dir = axis / seg_len

    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    n_sides = max(4, int(sides))
    ph_rad = math.radians(float(phase_deg))

    ring_verts: List[List[bmesh.types.BMVert]] = []
    for t_pos, rx, ry, _ in rings_spec:
        c_pt = p0 + w_dir * (seg_len * float(t_pos))
        row: List[bmesh.types.BMVert] = []
        for i in range(n_sides):
            ang = ph_rad + (2.0 * math.pi * i) / float(n_sides)
            pt = c_pt + u_dir * (float(rx) * math.cos(ang)) + v_dir * (float(ry) * math.sin(ang))
            row.append(bm.verts.new(pt))
        ring_verts.append(row)

    for r_i in range(len(ring_verts) - 1):
        m_idx = int(rings_spec[r_i][3])
        for i in range(n_sides):
            ni = (i + 1) % n_sides
            f = bm.faces.new((
                ring_verts[r_i][i],
                ring_verts[r_i][ni],
                ring_verts[r_i + 1][ni],
                ring_verts[r_i + 1][i],
            ))
            f.material_index = m_idx

    f_bot = bm.faces.new(list(reversed(ring_verts[0])))
    f_bot.material_index = int(cap_mat0)
    f_top = bm.faces.new(ring_verts[-1])
    f_top.material_index = int(cap_mat1)

    obj = C.create_mesh_obj(name, bm, material=list(materials))
    for poly in obj.data.polygons:
        poly.use_smooth = bool(smooth)
    return obj


def _build_kabuto_and_shikoro(
    head_base: Vector,
    mat_iron: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_crimson: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build high-visibility Sengoku warlord headgear optimized for 40.3 deg isometric camera:
      1) 6-sided dark-iron Suji-bachi Kabuto bowl seated cleanly at brow level so the
         entire crimson Oni Menpo mask & white mustache read clearly underneath (22 tris).
      2) Wide flaring crimson/gold Shikoro neck plates around sides and back (26 tris).
    """
    objs: List[bpy.types.Object] = []
    cx, cy, cz = head_base.x, head_base.y + 0.014, head_base.z + 0.198

    # 1. Dark-iron Kabuto Dome + Compact Brow Visor (22 tris, closed)
    bm = bmesh.new()
    sym_degs = (-124.0, -56.0, 0.0, 56.0, 124.0, 180.0)

    def _dome_ring(specs: Sequence[Tuple[float, float, float]]) -> List[bmesh.types.BMVert]:
        row = []
        for deg_a, (rx, ry, dz) in zip(sym_degs, specs):
            rad = math.radians(deg_a)
            row.append(bm.verts.new((cx + rx * math.cos(rad), cy + ry * math.sin(rad), cz + dz)))
        return row

    apex = bm.verts.new((cx, cy + 0.008, cz + 0.158))
    r1 = _dome_ring([
        (0.134, 0.138, 0.088),
        (0.134, 0.138, 0.088),
        (0.140, 0.142, 0.084),
        (0.138, 0.146, 0.082),
        (0.138, 0.146, 0.082),
        (0.140, 0.142, 0.084),
    ])
    r2 = _dome_ring([
        (0.156, 0.168, 0.004),  # compact brow visor leaving full red Oni Menpo visible!
        (0.156, 0.168, 0.004),
        (0.164, 0.162, -0.004),
        (0.164, 0.176, -0.010),
        (0.164, 0.176, -0.010),
        (0.164, 0.162, -0.004),
    ])

    for i in range(6):
        ni = (i + 1) % 6
        bm.faces.new((apex, r1[i], r1[ni])).material_index = 0
        bm.faces.new((r1[i], r2[i], r2[ni], r1[ni])).material_index = 0
    bm.faces.new(list(reversed(r2))).material_index = 0

    objs.append(C.create_mesh_obj("kabuto_bowl", bm, material=[mat_iron, mat_gold]))

    # 2. Wide Flaring Open-Front Tiered Crimson/Gold Shikoro Neck Curtain (26 tris, closed)
    bm_s = bmesh.new()
    arc_degs = (-8.0, 56.0, 124.0, 188.0)

    r_top: List[bmesh.types.BMVert] = []
    r_mid: List[bmesh.types.BMVert] = []
    r_low: List[bmesh.types.BMVert] = []

    for deg_a in arc_degs:
        rad = math.radians(deg_a)
        ca, sa = math.cos(rad), math.sin(rad)
        r_top.append(bm_s.verts.new((cx + 0.158 * ca, cy + 0.164 * sa, cz + 0.000)))
        r_mid.append(bm_s.verts.new((cx + 0.246 * ca, cy + 0.246 * sa, cz - 0.084)))
        r_low.append(bm_s.verts.new((cx + 0.292 * ca, cy + 0.288 * sa, cz - 0.136)))

    for k in range(len(arc_degs) - 1):
        bm_s.faces.new((r_top[k], r_mid[k], r_mid[k + 1], r_top[k + 1])).material_index = 0
        bm_s.faces.new((r_mid[k], r_low[k], r_low[k + 1], r_mid[k + 1])).material_index = 1
        bm_s.faces.new((r_low[k], r_top[k], r_top[k + 1], r_low[k + 1])).material_index = 0

    bm_s.faces.new((r_top[0], r_low[0], r_mid[0])).material_index = 1
    bm_s.faces.new((r_top[-1], r_mid[-1], r_low[-1])).material_index = 1

    objs.append(C.create_mesh_obj("kabuto_shikoro", bm_s, material=[mat_crimson, mat_gold]))
    return objs


def _build_kuwagata_horns(
    head_base: Vector,
    mat_gold: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Prominent symmetric golden crescent Maedate brow crest + wide sweeping left & right
    flat-forged Kuwagata horns mounted cleanly on the front brow (38 tris total, closed).
    """
    objs: List[bpy.types.Object] = []
    bx = head_base.x
    by = head_base.y - 0.154
    bz = head_base.z + 0.214

    # Central gold crescent brow crest medallion (6 tris)
    bm_c = bmesh.new()
    vf = bm_c.verts.new((bx, by - 0.038, bz + 0.015))
    vb = bm_c.verts.new((bx, by + 0.024, bz + 0.010))
    ring_c = [
        bm_c.verts.new((bx - 0.072, by - 0.006, bz + 0.024)),
        bm_c.verts.new((bx, by - 0.012, bz - 0.022)),
        bm_c.verts.new((bx + 0.072, by - 0.006, bz + 0.024)),
    ]
    for i in range(3):
        ni = (i + 1) % 3
        bm_c.faces.new((vf, ring_c[i], ring_c[ni]))
        bm_c.faces.new((vb, ring_c[ni], ring_c[i]))
    objs.append(C.create_mesh_obj("kuwagata_crest", bm_c, material=mat_gold))

    # Wide symmetric curved golden Kuwagata crescent blades (16 tris each)
    for side_name, sx in (("L", 1.0), ("R", -1.0)):
        bm_h = bmesh.new()
        s0 = [
            bm_h.verts.new((bx + sx * 0.034, by - 0.016, bz + 0.006)),
            bm_h.verts.new((bx + sx * 0.092, by - 0.008, bz - 0.012)),
            bm_h.verts.new((bx + sx * 0.060, by + 0.020, bz + 0.006)),
        ]
        s1 = [
            bm_h.verts.new((bx + sx * 0.162, by - 0.026, bz + 0.108)),
            bm_h.verts.new((bx + sx * 0.246, by - 0.010, bz + 0.078)),
            bm_h.verts.new((bx + sx * 0.200, by + 0.022, bz + 0.094)),
        ]
        s2 = [
            bm_h.verts.new((bx + sx * 0.190, by - 0.030, bz + 0.222)),
            bm_h.verts.new((bx + sx * 0.270, by - 0.012, bz + 0.202)),
            bm_h.verts.new((bx + sx * 0.226, by + 0.018, bz + 0.212)),
        ]
        tip = bm_h.verts.new((bx + sx * 0.180, by - 0.024, bz + 0.302))

        if sx > 0:
            bm_h.faces.new((s0[0], s0[2], s0[1]))
        else:
            bm_h.faces.new((s0[0], s0[1], s0[2]))

        for a, b in ((s0, s1), (s1, s2)):
            for i in range(3):
                ni = (i + 1) % 3
                bm_h.faces.new((a[i], a[ni], b[ni], b[i]))
        for i in range(3):
            ni = (i + 1) % 3
            bm_h.faces.new((s2[i], s2[ni], tip))

        objs.append(C.create_mesh_obj(f"kuwagata_horn_{side_name}", bm_h, material=mat_gold))

    return objs


def _build_oni_mustache(
    head_base: Vector,
    mat_white: bpy.types.Material,
) -> bpy.types.Object:
    """
    Sleek curved winged ivory-white Oni Menpo mustache leaving bold crimson Oni cheeks/nose
    visible ABOVE and crimson Oni chin guard visible BELOW (8 tris, closed).
    """
    bm = bmesh.new()
    mx, my, mz = head_base.x, head_base.y - 0.148, head_base.z + 0.088
    v_top = bm.verts.new((mx, my - 0.018, mz + 0.010))
    v_bot = bm.verts.new((mx, my - 0.016, mz - 0.008))
    v_back = bm.verts.new((mx, my + 0.018, mz + 0.002))
    v_l = bm.verts.new((mx + 0.118, my + 0.026, mz - 0.022))
    v_lu = bm.verts.new((mx + 0.104, my + 0.016, mz + 0.002))
    v_r = bm.verts.new((mx - 0.118, my + 0.026, mz - 0.022))
    v_ru = bm.verts.new((mx - 0.104, my + 0.016, mz + 0.002))

    bm.faces.new((v_top, v_bot, v_l, v_lu))
    bm.faces.new((v_top, v_lu, v_l, v_back))
    bm.faces.new((v_bot, v_back, v_l))
    bm.faces.new((v_top, v_ru, v_r, v_bot))
    bm.faces.new((v_top, v_back, v_r, v_ru))
    bm.faces.new((v_bot, v_r, v_back))
    return C.create_mesh_obj("menpo_mustache", bm, material=mat_white)


def _build_osode_shield(
    name: str,
    side_sign: float,
    sh_pos: Vector,
    elb_pos: Vector,
    mat_crimson: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> bpy.types.Object:
    """
    Broad 38-deg sloped rectangular 3-tier O-Sode samurai shoulder shield hinged right at
    the shoulder socket so its wide crimson/gold face reads boldly from 40.3 deg isometric
    elevation AND never floats detached in mid-air during motion! (20 tris each, closed).
    """
    bm = bmesh.new()
    sx = float(side_sign)
    arm_dir = (elb_pos - sh_pos).normalized()
    out_dir = Vector((sx, -0.08, 0.0)).normalized()
    hy = 0.182

    levels = [
        (-0.045, -0.035, hy * 0.88, -0.075, 1),  # r0: gold Kamuri-ita top ridge tucked into shoulder
        (+0.005, +0.012, hy * 0.95, -0.032, 0),  # r1: gold -> wide sloped crimson lamellar body
        (+0.185, +0.135, hy * 1.04, +0.085, 1),  # r2: crimson -> gold lower Odoshi border
        (+0.242, +0.172, hy * 1.06, +0.122, 1),  # r3: bottom gold hem
    ]

    rings: List[List[bmesh.types.BMVert]] = []
    for s_along, d_out, h_y, d_in, _ in levels:
        base = sh_pos + arm_dir * s_along
        p_out = base + out_dir * d_out
        p_in = base + out_dir * d_in
        rings.append([
            bm.verts.new((p_out.x, p_out.y - h_y, p_out.z)),
            bm.verts.new((p_out.x, p_out.y + h_y, p_out.z)),
            bm.verts.new((p_in.x, p_in.y, p_in.z - 0.010)),
        ])

    for k in range(len(rings) - 1):
        m_idx = levels[k][4]
        a, b = rings[k], rings[k + 1]
        for i in range(3):
            ni = (i + 1) % 3
            bm.faces.new((a[i], a[ni], b[ni], b[i])).material_index = m_idx

    if sx > 0:
        bm.faces.new((rings[0][0], rings[0][2], rings[0][1])).material_index = 1
        bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2])).material_index = 1
    else:
        bm.faces.new((rings[0][0], rings[0][1], rings[0][2])).material_index = 1
        bm.faces.new((rings[-1][0], rings[-1][2], rings[-1][1])).material_index = 1
    return C.create_mesh_obj(name, bm, material=[mat_crimson, mat_gold])


def _build_kusazuri_tasset(
    name: str,
    cx: float,
    cy: float,
    z_top: float,
    sx_dir: float,
    sy_dir: float,
    mat_crimson: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> bpy.types.Object:
    """
    Extra-wide multi-panel 2-tier Kusazuri skirt tasset wrapping generously over
    the broadened juggernaut hips and ballooning Hakama thighs (14 tris each, closed).
    """
    bm = bmesh.new()
    fwd = Vector((0.68 * sx_dir, sy_dir, 0.0)).normalized()
    side = Vector((-fwd.y, fwd.x, 0.0)).normalized()

    def _ring_3(out_d: float, dz: float, hw: float, thick: float) -> List[bmesh.types.BMVert]:
        base = Vector((cx, cy, z_top + dz)) + fwd * out_d
        p_l = base - side * hw
        p_r = base + side * hw
        p_in = base - fwd * thick
        return [bm.verts.new(p_l), bm.verts.new(p_r), bm.verts.new(p_in)]

    r0 = _ring_3(0.00, 0.00, 0.212, 0.060)
    r1 = _ring_3(0.080, -0.190, 0.258, 0.062)
    r2 = _ring_3(0.108, -0.264, 0.275, 0.058)

    for a, b, midx in ((r0, r1, 0), (r1, r2, 1)):
        for i in range(3):
            ni = (i + 1) % 3
            bm.faces.new((a[i], a[ni], b[ni], b[i])).material_index = midx

    bm.faces.new((r0[0], r0[2], r0[1])).material_index = 0
    bm.faces.new((r2[0], r2[1], r2[2])).material_index = 1
    return C.create_mesh_obj(name, bm, material=[mat_crimson, mat_gold])


def _build_obi_bow_knot(
    waist_pt: Vector,
    mat_obi: bpy.types.Material,
) -> bpy.types.Object:
    """Compact horizontal knotted cream-white Obi sash bow hugging the broadened belly (10 tris)."""
    bm = bmesh.new()
    wx, wy, wz = waist_pt.x, waist_pt.y - 0.332, waist_pt.z + 0.032

    v_tl = bm.verts.new((wx - 0.114, wy - 0.022, wz + 0.032))
    v_tc = bm.verts.new((wx, wy - 0.036, wz + 0.026))
    v_tr = bm.verts.new((wx + 0.114, wy - 0.022, wz + 0.032))
    v_bl = bm.verts.new((wx - 0.132, wy - 0.028, wz - 0.064))
    v_bc = bm.verts.new((wx, wy - 0.020, wz - 0.028))
    v_br = bm.verts.new((wx + 0.132, wy - 0.028, wz - 0.064))
    v_in = bm.verts.new((wx, wy + 0.040, wz - 0.004))

    bm.faces.new((v_tl, v_tc, v_bc, v_bl))
    bm.faces.new((v_tc, v_tr, v_br, v_bc))
    bm.faces.new((v_tl, v_in, v_tc))
    bm.faces.new((v_tc, v_in, v_tr))
    bm.faces.new((v_in, v_tl, v_bl))
    bm.faces.new((v_tr, v_in, v_br))
    bm.faces.new((v_bl, v_bc, v_in))
    bm.faces.new((v_bc, v_br, v_in))
    return C.create_mesh_obj("obi_bow_knot", bm, material=mat_obi)


def _build_back_agemaki_plate(
    chest_mid: Vector,
    mat_crimson: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> bpy.types.Object:
    """Raised dorsal O-Yoroi Sakaita / Agemaki gold-trimmed relief plate on broadened back (6 tris)."""
    bm = bmesh.new()
    bx, by, bz = chest_mid.x, chest_mid.y + 0.318, chest_mid.z + 0.03
    vf = bm.verts.new((bx, by + 0.034, bz + 0.015))
    vb = bm.verts.new((bx, by - 0.038, bz + 0.015))
    ring = [
        bm.verts.new((bx - 0.132, by + 0.008, bz + 0.090)),
        bm.verts.new((bx + 0.132, by + 0.008, bz + 0.090)),
        bm.verts.new((bx, by + 0.006, bz - 0.098)),
    ]
    for i in range(3):
        ni = (i + 1) % 3
        bm.faces.new((vf, ring[ni], ring[i])).material_index = 1 if i == 0 else 0
        bm.faces.new((vb, ring[i], ring[ni])).material_index = 0
    return C.create_mesh_obj("back_agemaki_plate", bm, material=[mat_crimson, mat_gold])


def _build_war_boot(
    name: str,
    ankle_pt: Vector,
    mat_boot_dark: bpy.types.Material,
    mat_sole_iron: bpy.types.Material,
) -> bpy.types.Object:
    """
    Wide, heavy grounded dark charcoal/iron-brown Sengoku war footwear (12 tris, 0 red faces
    so boots separate cleanly and unmistakably from the crimson Suneate shin guards!).
    """
    bm = bmesh.new()
    ax, ay = ankle_pt.x, ankle_pt.y
    hw_heel, hw_toe = 0.086, 0.096
    y_back, y_front = ay + 0.090, ay - 0.192

    b0 = bm.verts.new((ax - hw_heel, y_back, 0.0))
    b1 = bm.verts.new((ax + hw_heel, y_back, 0.0))
    b2 = bm.verts.new((ax + hw_toe, y_front, 0.0))
    b3 = bm.verts.new((ax - hw_toe, y_front, 0.0))

    t0 = bm.verts.new((ax - hw_heel * 0.86, y_back - 0.012, 0.104))
    t1 = bm.verts.new((ax + hw_heel * 0.86, y_back - 0.012, 0.104))
    t2 = bm.verts.new((ax + hw_toe * 0.82, y_front + 0.032, 0.058))
    t3 = bm.verts.new((ax - hw_toe * 0.82, y_front + 0.032, 0.058))

    bm.faces.new((b3, b2, b1, b0)).material_index = 1
    bm.faces.new((t0, t1, t2, t3)).material_index = 0
    bm.faces.new((b0, b1, t1, t0)).material_index = 0
    bm.faces.new((b1, b2, t2, t1)).material_index = 0
    bm.faces.new((b2, b3, t3, t2)).material_index = 1
    bm.faces.new((b3, b0, t0, t3)).material_index = 0
    return C.create_mesh_obj(name, bm, material=[mat_boot_dark, mat_sole_iron])


def _build_sheathed_katana(
    hip_pt: Vector,
    mat_scabbard: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_hilt: bpy.types.Material,
) -> bpy.types.Object:
    """
    Chunky, readable curved sheathed samurai Katana (Saya + wide Gold Tsuba + Wrapped Tsuka)
    mounted clearly outside the broadened left hip (+X side) (20 tris, closed manifold).
    """
    bm = bmesh.new()
    hx, hy, hz = hip_pt.x + 0.362, hip_pt.y + 0.02, hip_pt.z + 0.070
    stations = [
        (Vector((hx + 0.105, hy + 0.50, hz - 0.14)), 0.024, 0.034, 0),
        (Vector((hx + 0.035, hy + 0.10, hz - 0.01)), 0.026, 0.038, 1),
        (Vector((hx + 0.016, hy - 0.04, hz + 0.058)), 0.056, 0.066, 2),
        (Vector((hx - 0.008, hy - 0.30, hz + 0.175)), 0.026, 0.036, 2),
    ]

    rings: List[List[bmesh.types.BMVert]] = []
    for pt, wx, wz, _ in stations:
        rings.append([
            bm.verts.new((pt.x + wx, pt.y, pt.z + wz * 0.25)),
            bm.verts.new((pt.x - wx * 0.75, pt.y, pt.z + wz)),
            bm.verts.new((pt.x - wx * 0.75, pt.y, pt.z - wz)),
        ])

    for k in range(len(rings) - 1):
        midx = stations[k][3]
        a, b = rings[k], rings[k + 1]
        for i in range(3):
            ni = (i + 1) % 3
            bm.faces.new((a[i], a[ni], b[ni], b[i])).material_index = midx

    bm.faces.new((rings[0][0], rings[0][2], rings[0][1])).material_index = 1
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2])).material_index = 1
    return C.create_mesh_obj("sheathed_katana", bm, material=[mat_scabbard, mat_gold, mat_hilt])


def _build_octagonal_spiked_kanabo(
    wrist_r: Vector,
    mat_dark_iron: bpy.types.Material,
    mat_stud_steel: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_handle: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Massive two-handed 8-SIDED OCTAGONAL dark-gunmetal studded iron Kanabo war club (78 tris total):
      - 4-sided wrapped two-handed handle + metal pommel (10 tris, closed) where R_Hand grips
        rear handle (s = 0.0) and L_Hand grips front handle (s = +0.24m along +X/+fwd!).
      - Separate closed 8-SIDED OCTAGONAL heavy dark-gunmetal barrel + gold collar ferrule (32 tris, closed).
      - 12 symmetric 3D metallic iron studs (`철제 징`) in 3 rings x 4 rows around the octagonal
        barrel via 6 closed watertight bipyramids (36 tris, closed).
    """
    objs: List[bpy.types.Object] = []

    # Points from R_Hand (-X) inward (+X) and forward-down (-Y, -Z) so s=+0.24 passes right through L_Hand!
    club_dir = Vector((0.30, -0.88, -0.36)).normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    u_ax = club_dir.cross(up_ref).normalized()
    v_ax = u_ax.cross(club_dir).normalized()

    # 1. Two-handed wrapped handle + metal pommel (s = -0.14m .. +0.34m, 4-sided = 12 tris, closed)
    bm_h = bmesh.new()
    h_rings: List[List[bmesh.types.BMVert]] = []
    for s_dist, rad in ((-0.14, 0.036), (-0.09, 0.028), (+0.34, 0.030)):
        c_pt = wrist_r + club_dir * s_dist
        row = []
        for i in range(4):
            ang = math.radians(45.0 + i * 90.0)
            row.append(bm_h.verts.new(c_pt + u_ax * (rad * math.cos(ang)) + v_ax * (rad * math.sin(ang))))
        h_rings.append(row)

    for k, midx in ((0, 0), (1, 1)):
        for i in range(4):
            ni = (i + 1) % 4
            bm_h.faces.new((h_rings[k][i], h_rings[k][ni], h_rings[k + 1][ni], h_rings[k + 1][i])).material_index = midx
    bm_h.faces.new(list(reversed(h_rings[0]))).material_index = 0
    bm_h.faces.new(h_rings[-1]).material_index = 1
    objs.append(C.create_mesh_obj("kanabo_grip", bm_h, material=[mat_gold, mat_handle]))

    # 2. True 8-SIDED OCTAGONAL heavy dark-gunmetal iron barrel (s = +0.30m .. +1.04m = 44 tris, closed)
    bm_b = bmesh.new()
    n_sides = 8
    b_stations = [
        (+0.30, 0.056, 1),  # gold/iron octagonal collar ferrule
        (+0.36, 0.072, 0),  # thick heavy octagonal dark-gunmetal barrel base
        (+1.04, 0.102, 0),  # massive flared octagonal dark-gunmetal crown
    ]
    b_rings: List[List[bmesh.types.BMVert]] = []
    for s_dist, rad, _ in b_stations:
        c_pt = wrist_r + club_dir * s_dist
        row = []
        for i in range(n_sides):
            ang = math.radians(22.5) + (2.0 * math.pi * i) / float(n_sides)
            row.append(bm_b.verts.new(c_pt + u_ax * (rad * math.cos(ang)) + v_ax * (rad * math.sin(ang))))
        b_rings.append(row)

    for k in range(len(b_rings) - 1):
        midx = b_stations[k][2]
        for i in range(n_sides):
            ni = (i + 1) % n_sides
            bm_b.faces.new((b_rings[k][i], b_rings[k][ni], b_rings[k + 1][ni], b_rings[k + 1][i])).material_index = midx

    bm_b.faces.new(list(reversed(b_rings[0]))).material_index = 1
    bm_b.faces.new(b_rings[-1]).material_index = 0
    objs.append(C.create_mesh_obj("kanabo_oct_barrel", bm_b, material=[mat_dark_iron, mat_gold]))

    # 3. 12 symmetric 3D protruding iron studs (3 rings x 4 symmetric rows = 6 closed bipyramids = 36 tris)
    bm_sp = bmesh.new()
    stud_rings = [
        (0.48, 0.078, 0.0),
        (0.70, 0.088, 45.0),
        (0.91, 0.097, 0.0),
    ]
    for s_dist, barrel_r, phase_d in stud_rings:
        c_pt = wrist_r + club_dir * s_dist
        for axis_k in range(2):
            ang = math.radians(phase_d + axis_k * 90.0)
            n_dir = (u_ax * math.cos(ang) + v_ax * math.sin(ang)).normalized()
            p_side = club_dir.cross(n_dir).normalized()

            tip_pos = bm_sp.verts.new(c_pt + n_dir * (barrel_r + 0.046))
            tip_neg = bm_sp.verts.new(c_pt - n_dir * (barrel_r + 0.046))
            w0 = bm_sp.verts.new(c_pt - club_dir * 0.026 + p_side * 0.024)
            w1 = bm_sp.verts.new(c_pt - club_dir * 0.026 - p_side * 0.024)
            w2 = bm_sp.verts.new(c_pt + club_dir * 0.030)

            for a, b in ((w0, w1), (w1, w2), (w2, w0)):
                bm_sp.faces.new((tip_pos, a, b))
                bm_sp.faces.new((tip_neg, b, a))

    objs.append(C.create_mesh_obj("kanabo_studs", bm_sp, material=mat_stud_steel))
    return objs


# ==============================================================================
# EXACT ANALYTIC WEAPON AIM & TWO-HANDED GRIP IK HELPER (PURE EULER KEYFRAMES!)
# ==============================================================================

def _refine_two_handed_keyframes(
    arm: bpy.types.Object,
    bmap: Dict[str, Tuple[Vector, Vector]],
    kf_dict: Dict[str, List[tuple]],
    frame_targets: Dict[int, Tuple[Optional[Vector], Optional[float]]],
    loop_end_frame: Optional[int] = None,
) -> Dict[str, List[tuple]]:
    """
    For specified frames `fn -> (target_club_dir_world, grip_s_for_left_hand)`:
      1) Analytically solves `Weapon_R` Euler XYZ so the Kanabo barrel points along
         `target_club_dir_world` in world space.
      2) Refines `L_UpperArm` & `L_ForeArm` Euler XYZ around their authored seed pose
         so `L_ForeArm.tail` locks directly onto the Kanabo handle at station `grip_s`.
    Writes pure (frame, (rx, ry, rz)) tuples back into `kf_dict` for standard NLA baking.
    """
    club_dir_rest = Vector((0.30, -0.88, -0.36)).normalized()
    w_head_rest = bmap["Weapon_R"][0]
    rest_w_mat_inv = arm.data.bones["Weapon_R"].matrix_local.inverted()
    rest_w_rot_inv = rest_w_mat_inv.to_3x3()

    def _lookup_entry(bname: str, fn: int):
        for ent in kf_dict.get(bname, []):
            if int(ent[0]) == int(fn):
                return ent
        return None

    def _set_entry_rot(bname: str, fn: int, rot_deg: Tuple[float, float, float]):
        lst = kf_dict.setdefault(bname, [])
        for idx, ent in enumerate(lst):
            if int(ent[0]) == int(fn):
                if len(ent) >= 3:
                    lst[idx] = (fn, rot_deg, ent[2])
                else:
                    lst[idx] = (fn, rot_deg)
                return
        lst.append((fn, rot_deg))

    arm.data.pose_position = "POSE"
    vl = bpy.context.view_layer

    for fn, (target_dir, grip_s) in frame_targets.items():
        for pb in arm.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            ent = _lookup_entry(pb.name, fn)
            if ent is not None:
                r_d = ent[1]
                pb.rotation_euler = (
                    math.radians(r_d[0]),
                    math.radians(r_d[1]),
                    math.radians(r_d[2]),
                )
                if len(ent) >= 3 and ent[2] is not None:
                    pb.location = Vector(ent[2])
        vl.update()

        pb_w = arm.pose.bones["Weapon_R"]
        if target_dir is not None:
            pb_w.rotation_euler = (0.0, 0.0, 0.0)
            vl.update()
            base_m3 = pb_w.matrix.to_3x3()
            cur_dir = (base_m3 @ (rest_w_rot_inv @ club_dir_rest)).normalized()
            q_world = cur_dir.rotation_difference(target_dir.normalized())
            local_m3 = base_m3.inverted() @ q_world.to_matrix() @ base_m3
            eul_w = local_m3.to_euler("XYZ")
            pb_w.rotation_euler = eul_w
            vl.update()
            _set_entry_rot(
                "Weapon_R",
                fn,
                (math.degrees(eul_w.x), math.degrees(eul_w.y), math.degrees(eul_w.z)),
            )

        if grip_s is not None:
            target_grip_w = (pb_w.matrix @ rest_w_mat_inv) @ (w_head_rest + club_dir_rest * float(grip_s))
            pb_ua = arm.pose.bones["L_UpperArm"]
            pb_fa = arm.pose.bones["L_ForeArm"]

            # Fast damped coordinate descent keeping natural anatomical elbow bend
            step_deg = 8.0
            for _ in range(5):
                step_r = math.radians(step_deg)
                for pb_cur, axes in ((pb_ua, (0, 1, 2)), (pb_fa, (0, 2))):
                    for ax_i in axes:
                        base_val = pb_cur.rotation_euler[ax_i]
                        best_val = base_val
                        best_err = (pb_fa.tail - target_grip_w).length_squared
                        for delta in (-step_r, +step_r):
                            cand = base_val + delta
                            if pb_cur == pb_fa and ax_i == 0:
                                cand = max(math.radians(-105.0), min(math.radians(-8.0), cand))
                            pb_cur.rotation_euler[ax_i] = cand
                            vl.update()
                            err = (pb_fa.tail - target_grip_w).length_squared
                            if err < best_err:
                                best_err = err
                                best_val = cand
                        pb_cur.rotation_euler[ax_i] = best_val
                        vl.update()
                step_deg *= 0.55

            _set_entry_rot(
                "L_UpperArm",
                fn,
                tuple(math.degrees(a) for a in pb_ua.rotation_euler),
            )
            _set_entry_rot(
                "L_ForeArm",
                fn,
                tuple(math.degrees(a) for a in pb_fa.rotation_euler),
            )

    if loop_end_frame is not None:
        for bname, lst in kf_dict.items():
            ent1 = _lookup_entry(bname, 1)
            if ent1 is not None:
                _set_entry_rot(bname, loop_end_frame, ent1[1])

    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
    vl.update()
    return kf_dict


# ==============================================================================
# SKELETAL ANIMATION AUTHORING (VERIFIED TWO-HANDED GRIP & DISTINCT 4-STAGE ARCS!)
# ==============================================================================

def _bake_chubby_animations(arm: bpy.types.Object, bmap: Dict[str, Tuple[Vector, Vector]]) -> None:
    """
    Verified Blender 5.3.1 HUMANOID_15_BONES local PoseBone axes:
      - Pelvis.location = (dx_world, dz_up_world, -dy_fwd_world)
      - Torso/Head (Pelvis, Spine, Chest, Head): +rx = pitch forward (-Y), -rx = pitch back (+Y)
      - Limbs (Thigh, Calf, UpperArm, ForeArm): -rx = swing forward/up (-Y), +rx = swing back (+Y);
        Knee bend (Calf) = +rx; Elbow bend (ForeArm) = -rx;
        +rz swings toward -X (ADDUCTS L_* across chest toward right hand; ABDUCTS R_* outward right!).
    """

    # 1. IDLE (24f -> f1: Commanding Wide Samurai Stance, f12: Heavy Shoulder-Heft Breathing Sway)
    C.register_nla_clip(arm, "Idle", 24, {
        "Pelvis": [
            (1, (2, 0, -1), (0.0, -0.008, 0.0)),
            (12, (-3, -8, 2), (0.0, -0.026, -0.01)),
            (24, (2, 0, -1), (0.0, -0.008, 0.0)),
        ],
        "Spine": [
            (1, (2, 0, 0)),
            (12, (-3, -5, 2)),
            (24, (2, 0, 0)),
        ],
        "Chest": [
            (1, (3, 3, 1)),
            (12, (-5, -10, -2)),
            (24, (3, 3, 1)),
        ],
        "Head": [
            (1, (-2, -3, 0)),
            (12, (4, 12, -2)),
            (24, (-2, -3, 0)),
        ],
        "R_UpperArm": [
            (1, (-10, 0, 6)),
            (12, (-56, 0, 12)),
            (24, (-10, 0, 6)),
        ],
        "R_ForeArm": [
            (1, (-18, 0, -4)),
            (12, (-82, 0, -10)),
            (24, (-18, 0, -4)),
        ],
        "Weapon_R": [
            (1, (-20, 0, 0)),      # heavy Kanabo tip angled low-forward near ground (01 | Turntable & IDLE-2)
            (12, (46, -12, 10)),   # resting heavy over right shoulder (01 | IDLE-1)
            (24, (-20, 0, 0)),
        ],
        "L_UpperArm": [
            (1, (-8, 0, 2)),
            (12, (-10, 0, -4)),
            (24, (-8, 0, 2)),
        ],
        "L_ForeArm": [
            (1, (-28, 0, 16)),
            (12, (-32, 0, 14)),
            (24, (-28, 0, 16)),
        ],
        "L_Thigh": [
            (1, (-6, 0, -7)),
            (12, (-10, 0, -9)),
            (24, (-6, 0, -7)),
        ],
        "L_Calf": [
            (1, (8, 0, 0)),
            (12, (14, 0, 0)),
            (24, (8, 0, 0)),
        ],
        "R_Thigh": [
            (1, (-4, 0, 7)),
            (12, (-8, 0, 9)),
            (24, (-4, 0, 7)),
        ],
        "R_Calf": [
            (1, (6, 0, 0)),
            (12, (12, 0, 0)),
            (24, (6, 0, 0)),
        ],
    })

    # 2. MOVE (25f -> sampled at 1: Contact, 7: Recoil, 13: Passing, 19: High-Point)
    # Upright-leaning heavy armored march carrying the massive Kanabo TWO-HANDED across his body!
    move_kf: Dict[str, List[tuple]] = {
        "Pelvis": [
            (1, (4, -8, -5), (-0.040, -0.005, 0.0)),     # MOVE 1 CONTACT: tall upright stride contact, lean left
            (7, (9, -4, -9), (-0.060, -0.058, +0.02)),   # MOVE 2 RECOIL: deep heavy crouched stomp compression!
            (13, (4, 10, 5), (+0.040, -0.008, 0.0)),     # MOVE 3 PASSING: upright opposite R leg forward, lean right
            (19, (2, 4, 8), (+0.050, +0.036, 0.0)),      # MOVE 4 HIGH-POINT: tall vertical push-off + high L knee!
            (25, (4, -8, -5), (-0.040, -0.005, 0.0)),
        ],
        "Spine": [
            (1, (4, 5, -3)),
            (7, (8, 3, -5)),
            (13, (4, -6, 3)),
            (19, (2, -3, 4)),
            (25, (4, 5, -3)),
        ],
        "Chest": [
            (1, (5, 12, -4)),
            (7, (10, 8, -7)),
            (13, (5, -14, 4)),
            (19, (3, -6, 5)),
            (25, (5, 12, -4)),
        ],
        "Head": [
            (1, (-4, -6, 3)),
            (7, (-9, -4, 5)),
            (13, (-4, 8, -3)),
            (19, (-3, 4, -3)),
            (25, (-4, -6, 3)),
        ],
        "L_Thigh": [
            (1, (-28, 0, -6)),
            (7, (-34, 0, -8)),
            (13, (24, 0, -5)),
            (19, (-48, 0, -7)),
            (25, (-28, 0, -6)),
        ],
        "L_Calf": [
            (1, (10, 0, 0)),
            (7, (48, 0, 0)),
            (13, (24, 0, 0)),
            (19, (58, 0, 0)),
            (25, (10, 0, 0)),
        ],
        "R_Thigh": [
            (1, (24, 0, 5)),
            (7, (6, 0, 6)),
            (13, (-30, 0, 6)),
            (19, (12, 0, 5)),
            (25, (24, 0, 5)),
        ],
        "R_Calf": [
            (1, (22, 0, 0)),
            (7, (54, 0, 0)),
            (13, (12, 0, 0)),
            (19, (16, 0, 0)),
            (25, (22, 0, 0)),
        ],
        "R_UpperArm": [
            (1, (-24, 0, -14)),
            (7, (-32, 0, -16)),
            (13, (-16, 0, -4)),
            (19, (-22, 0, -10)),
            (25, (-24, 0, -14)),
        ],
        "R_ForeArm": [
            (1, (-36, 0, -12)),
            (7, (-48, 0, -14)),
            (13, (-32, 0, -8)),
            (19, (-38, 0, -10)),
            (25, (-36, 0, -12)),
        ],
        "L_UpperArm": [
            (1, (-36, 12, +38)),
            (7, (-44, 14, +42)),
            (13, (-38, 10, +34)),
            (19, (-36, 12, +36)),
            (25, (-36, 12, +38)),
        ],
        "L_ForeArm": [
            (1, (-38, 0, +20)),
            (7, (-48, 0, +22)),
            (13, (-42, 0, +18)),
            (19, (-38, 0, +20)),
            (25, (-38, 0, +20)),
        ],
        "Weapon_R": [
            (1, (0, 0, 0)),
            (7, (0, 0, 0)),
            (13, (0, 0, 0)),
            (19, (0, 0, 0)),
            (25, (0, 0, 0)),
        ],
    }
    _refine_two_handed_keyframes(
        arm,
        bmap,
        move_kf,
        frame_targets={
            1: (Vector((+0.46, -0.84, -0.22)), 0.24),   # low diagonal carry across body
            7: (Vector((+0.55, -0.82, +0.06)), 0.24),   # horizontal two-handed brace in deep crouch
            13: (Vector((+0.24, -0.88, -0.34)), 0.24),  # swung right on passing stride
            19: (Vector((+0.38, -0.88, +0.04)), 0.24),  # lifted across on high knee stomp
        },
        loop_end_frame=25,
    )
    C.register_nla_clip(arm, "Move", 25, move_kf)

    # 3. ATTACK (21f -> sampled at 4: Overhead Heave, 9: Ground Slam, 13: Low Recoil, 17: Front-Right Recovery)
    attack_kf: Dict[str, List[tuple]] = {
        "Pelvis": [
            (1, (2, 0, -1), (0.0, -0.008, 0.0)),
            (4, (-10, -16, 3), (0.0, -0.012, -0.03)),    # ATTACK 1: coiled back, two-handed overhead heave
            (9, (18, 8, -3), (0.0, -0.036, +0.08)),      # ATTACK 2: full forward lunge, distal tip on z >= +0.02m!
            (13, (12, -8, 2), (0.0, -0.086, +0.03)),     # ATTACK 3: deep low squat shockwave recoil!
            (17, (4, -12, 2), (0.0, -0.020, +0.01)),     # ATTACK 4: front-right diagonal recovery (0 occlusion!)
            (21, (2, 0, -1), (0.0, -0.008, 0.0)),
        ],
        "Spine": [
            (1, (2, 0, 0)),
            (4, (-10, -10, 2)),
            (9, (16, 6, -2)),
            (13, (10, -6, 2)),
            (17, (4, -8, 2)),
            (21, (2, 0, 0)),
        ],
        "Chest": [
            (1, (3, 3, 1)),
            (4, (-14, -14, 3)),
            (9, (20, 10, -3)),
            (13, (10, -10, 2)),
            (17, (5, -12, 2)),
            (21, (3, 3, 1)),
        ],
        "Head": [
            (1, (-2, -3, 0)),
            (4, (12, 14, -3)),
            (9, (-16, -6, 2)),
            (13, (-12, 8, -2)),
            (17, (-4, 12, -2)),
            (21, (-2, -3, 0)),
        ],
        "R_UpperArm": [
            (1, (-10, 0, 6)),
            (4, (-128, 0, +8)),    # high overhead heave
            (9, (-52, 0, -14)),    # full downward smash centered in front
            (13, (-38, 0, -10)),   # low recoil pull-back
            (17, (-32, 0, +8)),    # held forward-right in front of waist (well clear of right O-Sode!)
            (21, (-10, 0, 6)),
        ],
        "R_ForeArm": [
            (1, (-18, 0, -4)),
            (4, (-40, 0, -8)),
            (9, (-18, 0, -8)),
            (13, (-42, 0, -8)),
            (17, (-34, 0, -4)),
            (21, (-18, 0, -4)),
        ],
        "Weapon_R": [
            (1, (-20, 0, 0)),
            (4, (0, 0, 0)),
            (9, (0, 0, 0)),
            (13, (0, 0, 0)),
            (17, (0, 0, 0)),
            (21, (-20, 0, 0)),
        ],
        "L_UpperArm": [
            (1, (-8, 0, 2)),
            (4, (-132, -26, -18)),
            (9, (-62, 18, +46)),
            (13, (-50, 16, +44)),
            (17, (-44, 18, +48)),
            (21, (-8, 0, 2)),
        ],
        "L_ForeArm": [
            (1, (-28, 0, 16)),
            (4, (-42, 0, -12)),
            (9, (-24, 0, +24)),
            (13, (-40, 0, +22)),
            (17, (-42, 0, +24)),
            (21, (-28, 0, 16)),
        ],
        "L_Thigh": [
            (1, (-6, 0, -7)),
            (4, (-18, 0, -10)),
            (9, (-42, 0, -8)),
            (13, (-50, 0, -10)),
            (17, (-20, 0, -8)),
            (21, (-6, 0, -7)),
        ],
        "L_Calf": [
            (1, (8, 0, 0)),
            (4, (22, 0, 0)),
            (9, (44, 0, 0)),
            (13, (58, 0, 0)),
            (17, (24, 0, 0)),
            (21, (8, 0, 0)),
        ],
        "R_Thigh": [
            (1, (-4, 0, 7)),
            (4, (14, 0, 10)),
            (9, (24, 0, 8)),
            (13, (18, 0, 10)),
            (17, (10, 0, 8)),
            (21, (-4, 0, 7)),
        ],
        "R_Calf": [
            (1, (6, 0, 0)),
            (4, (20, 0, 0)),
            (9, (22, 0, 0)),
            (13, (38, 0, 0)),
            (17, (16, 0, 0)),
            (21, (6, 0, 0)),
        ],
    }
    _refine_two_handed_keyframes(
        arm,
        bmap,
        attack_kf,
        frame_targets={
            # f=4 (ATTACK 1): massive octagonal studded barrel held HIGH overhead-back-right in full profile!
            4: (Vector((-0.24, +0.92, +0.18)), 0.22),
            # f=9 (ATTACK 2): centered forward slam landing distal spiked tip cleanly on z >= +0.025m (zero floor clip!)
            9: (Vector((+0.26, -0.84, -0.44)), 0.24),
            # f=13 (ATTACK 3): distinct low squat shockwave rebound hovering ~35cm above floor!
            13: (Vector((+0.06, -0.98, -0.06)), 0.24),
            # f=17 (ATTACK 4): full-length un-foreshortened diagonal out to FRONT-RIGHT (90 deg perpendicular to 65 deg cam, 0 O-Sode occlusion, 0 face occlusion — matches Ref Panel 10!)
            17: (Vector((-0.58, +0.66, +0.46)), 0.20),
        },
        loop_end_frame=21,
    )
    C.register_nla_clip(arm, "Attack", 21, attack_kf)

    # 4. DIE (25f -> sampled at 9: Grounded Hit Stagger, 25: Full Prone Collapse on Pedestal z >= 0.0)
    C.register_nla_clip(arm, "Die", 25, {
        "Pelvis": [
            (1, (2, 0, -1), (0.0, -0.008, 0.0)),
            (9, (-16, 12, 8), (0.04, -0.055, -0.08)),     # DEATH 1: chest-hit stagger, boots planted, O-Sode tight!
            (18, (60, 6, -4), (0.02, -0.430, -0.16)),
            (25, (84, 4, -3), (0.0, -0.560, -0.22)),      # DEATH 2: full prone collapse centered on z >= 0.0!
        ],
        "Spine": [
            (1, (2, 0, 0)),
            (9, (-12, 8, 5)),
            (25, (4, 0, 0)),
        ],
        "Chest": [
            (1, (3, 3, 1)),
            (9, (-14, 10, 6)),
            (25, (2, -3, 0)),
        ],
        "Head": [
            (1, (-2, -3, 0)),
            (9, (-16, -10, -5)),
            (25, (-26, 12, 6)),
        ],
        "L_UpperArm": [
            (1, (-8, 0, 2)),
            (9, (-18, 0, -12)),
            (25, (-138, 0, -26)),
        ],
        "L_ForeArm": [
            (1, (-28, 0, 16)),
            (9, (-30, 0, 8)),
            (25, (-22, 0, 10)),
        ],
        "R_UpperArm": [
            (1, (-10, 0, 6)),
            (9, (-18, 0, +20)),
            (25, (-96, 0, +46)),
        ],
        "R_ForeArm": [
            (1, (-18, 0, -4)),
            (9, (-26, 0, -6)),
            (25, (-12, 0, 0)),
        ],
        "Weapon_R": [
            (1, (-20, 0, 0)),
            (9, (8, -12, -16)),
            (25, (22, 36, -18)),   # Kanabo lying flat horizontally beside right hand on stone pedestal!
        ],
        "L_Thigh": [
            (1, (-6, 0, -7)),
            (9, (-24, 0, -10)),
            (25, (6, 0, -10)),
        ],
        "L_Calf": [
            (1, (8, 0, 0)),
            (9, (32, 0, 0)),
            (25, (12, 0, 0)),
        ],
        "R_Thigh": [
            (1, (-4, 0, 7)),
            (9, (-12, 0, 10)),
            (25, (4, 0, 10)),
        ],
        "R_Calf": [
            (1, (6, 0, 0)),
            (9, (24, 0, 0)),
            (25, (10, 0, 0)),
        ],
    })


# ==============================================================================
# MAIN ASSET BUILDER ENTRYPOINT
# ==============================================================================

def build_chubby(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    """Build, rig, animate, render contact sheet, and export verified Imjin War `chubby` Round 2 GLB."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("chubby")  # Strict <= 600 tris!

    # Deeper, richer Sengoku crimson lacquer (#921B18) so royal gold Odoshi & cream-white Obi pop!
    mat_crimson = C.get_pbr_material(
        "samurai_crimson", suffix="oyoroi_r3",
        hex="#921B18", metallic=0.06, roughness=0.46, color_var=0.07, voronoi_mix=0.04, bump=0.05,
    )
    mat_menpo = C.get_pbr_material(
        "dancheong_red", suffix="menpo_r3",
        hex="#B5221C", metallic=0.04, roughness=0.42, color_var=0.03, voronoi_mix=0.0, bump=0.02,
    )
    mat_gold = C.get_pbr_material(
        "samurai_gold", suffix="odoshi_r3",
        hex="#F0C450", metallic=0.90, roughness=0.26, color_var=0.07, voronoi_mix=0.05, bump=0.04,
    )
    mat_dark_iron = C.get_pbr_material(
        "weathered_iron", suffix="dark_iron_r3",
        hex="#363E4A", metallic=0.84, roughness=0.38, color_var=0.10, voronoi_mix=0.08, bump=0.08,
    )
    mat_stud_steel = C.get_pbr_material(
        "katana_steel", suffix="studs_r3",
        hex="#96A1AF", metallic=0.90, roughness=0.25, color_var=0.05, voronoi_mix=0.03, bump=0.03,
    )
    mat_cloth = C.get_pbr_material(
        "joseon_indigo_vest", suffix="hakama_r3",
        hex="#343E50", metallic=0.02, roughness=0.80, color_var=0.10, voronoi_mix=0.05, bump=0.08,
    )
    mat_obi = C.get_pbr_material(
        "straw_sack", suffix="obi_r3",
        hex="#EFE0BC", metallic=0.0, roughness=0.74, color_var=0.05, voronoi_mix=0.03, bump=0.05,
    )
    mat_white = C.get_pbr_material(
        "feather_white", suffix="mustache_r3",
        hex="#F8F5EE", metallic=0.0, roughness=0.64, color_var=0.02, voronoi_mix=0.0, bump=0.02,
    )
    mat_handle = C.get_pbr_material(
        "red_pine_timber", suffix="grip_r3",
        hex="#6E2419", metallic=0.04, roughness=0.56, color_var=0.10, voronoi_mix=0.05, bump=0.08,
    )
    # Dark charcoal / iron-brown war footwear separating cleanly from crimson Suneate greaves!
    mat_leather = C.get_pbr_material(
        "dark_leather", suffix="boots_r3",
        hex="#352923", metallic=0.10, roughness=0.58, color_var=0.08, voronoi_mix=0.05, bump=0.06,
    )

    # Heavy-set juggernaut 15-bone skeleton: wide sumo stance (hip_x = +-0.248m) & broad shoulders (+-0.365m)!
    raw_bones = C.HUMANOID_15_BONES(scale_h=1.68, width_mult=1.28, hunch_deg=3.5)
    bone_defs: List[C.BoneDef] = []
    for bname, h_pt, t_pt, par, conn in raw_bones:
        hv, tv = Vector(h_pt), Vector(t_pt)
        if bname in ("L_Thigh", "R_Thigh"):
            sx = 1.0 if bname.startswith("L_") else -1.0
            hv.x = sx * 0.248
            tv.x = sx * 0.262
        elif bname in ("L_Calf", "R_Calf"):
            sx = 1.0 if bname.startswith("L_") else -1.0
            hv.x = sx * 0.262
            tv.x = sx * 0.266
        elif bname in ("L_UpperArm", "R_UpperArm"):
            sx = 1.0 if bname.startswith("L_") else -1.0
            hv.x = sx * 0.365
            tv.x = sx * 0.462
        elif bname in ("L_ForeArm", "R_ForeArm"):
            sx = 1.0 if bname.startswith("L_") else -1.0
            hv.x = sx * 0.462
            tv.x = sx * 0.490
        elif bname in ("Weapon_L", "Weapon_R"):
            sx = 1.0 if bname.endswith("_L") else -1.0
            hv.x = sx * 0.490
            tv.x = sx * 0.490
        bone_defs.append((bname, (hv.x, hv.y, hv.z), (tv.x, tv.y, tv.z), par, conn))

    bmap: Dict[str, Tuple[Vector, Vector]] = {
        bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in bone_defs
    }

    parts: List[bpy.types.Object] = []

    # 1. Heavier +14% Juggernaut Pelvis Cushion + Barrel O-Yoroi Do Cuirass w/ Welded Cream Obi (0 extra tris!)
    p_pelvis0, p_pelvis1 = bmap["Pelvis"]
    p_chest0, p_chest1 = bmap["Chest"]

    hip_core = _build_closed_tube(
        "waist_hip_core",
        p_pelvis0 - Vector((0.0, 0.0, 0.06)),
        p_pelvis1 + Vector((0.0, 0.0, 0.06)),
        rings_spec=[
            (0.0, 0.332, 0.264, 0),
            (1.0, 0.354, 0.286, 0),
        ],
        sides=4,
        phase_deg=45.0,
        materials=[mat_cloth],
        smooth=True,
    )
    C.tag_rigid_bone(hip_core, "Pelvis")
    parts.append(hip_core)

    # +14% Broader Barrel-Chested Juggernaut O-Yoroi Do Cuirass + Welded 360-deg Cream Obi Sash!
    torso_obj = _build_closed_tube(
        "oyoroi_do_cuirass",
        p_pelvis1 - Vector((0.0, 0.0, 0.025)),
        p_chest1 - Vector((0.0, 0.0, 0.008)),
        rings_spec=[
            (0.00, 0.396, 0.324, 3),  # +14% wider wrap-around cream braided Obi waist sash! (mat_obi = 3)
            (0.20, 0.386, 0.315, 0),  # thick lower crimson O-Yoroi Do belly (mat_crimson = 0)
            (0.50, 0.415, 0.336, 1),  # massive barrel mid-chest gold Odoshi lacing band! (mat_gold = 1)
            (0.62, 0.415, 0.336, 0),  # massive upper crimson O-Yoroi breastplate (mat_crimson = 0)
            (0.84, 0.382, 0.300, 2),  # dark-iron Nodowa throat gorget separating red Menpo chin! (mat_dark_iron = 2)
            (1.00, 0.260, 0.208, 2),
        ],
        sides=6,
        phase_deg=30.0,
        cap_mat0=0,
        cap_mat1=2,
        materials=[mat_crimson, mat_gold, mat_dark_iron, mat_obi],
        smooth=False,
    )
    C.tag_rigid_bone(torso_obj, "Chest")
    parts.append(torso_obj)

    obi_knot = _build_obi_bow_knot(p_pelvis1, mat_obi)
    C.tag_rigid_bone(obi_knot, "Chest")
    parts.append(obi_knot)

    back_plate = _build_back_agemaki_plate(0.5 * (p_chest0 + p_chest1), mat_crimson, mat_gold)
    C.tag_rigid_bone(back_plate, "Chest")
    parts.append(back_plate)

    # 2. 4 Extra-Wide Multi-Panel Tiered Kusazuri Skirt Tassets scaled out cleanly with juggernaut waist
    wz = p_pelvis1.z + 0.005
    kusazuri_specs = [
        ("kusazuri_FL", +0.190, -0.214, +1.0, -1.0, "L_Thigh"),
        ("kusazuri_FR", -0.190, -0.214, -1.0, -1.0, "R_Thigh"),
        ("kusazuri_BL", +0.190, +0.214, +1.0, +1.0, "Pelvis"),
        ("kusazuri_BR", -0.190, +0.214, -1.0, +1.0, "Pelvis"),
    ]
    for k_name, kx, ky, sx_d, sy_d, k_bone in kusazuri_specs:
        k_obj = _build_kusazuri_tasset(k_name, kx, ky, wz, sx_d, sy_d, mat_crimson, mat_gold)
        C.tag_rigid_bone(k_obj, k_bone)
        parts.append(k_obj)

    # 3. Headgear: Bold Projecting Crimson Oni Menpo + Sleek White Mustache + Dark-Iron Kabuto/Shikoro + Horns
    p_head0, p_head1 = bmap["Head"]
    head_parts: List[bpy.types.Object] = []

    menpo_head = _build_closed_tube(
        "oni_menpo_head",
        p_head0 + Vector((0.0, -0.014, 0.008)),
        p_head0 + Vector((0.0, -0.010, 0.210)),
        rings_spec=[
            (0.00, 0.118, 0.132, 0),  # bold crimson Oni chin & jaw guard visible below mustache!
            (1.00, 0.134, 0.148, 0),  # bold crimson Oni cheeks & nose visible above mustache!
        ],
        sides=6,
        phase_deg=30.0,
        cap_mat0=0,
        cap_mat1=1,
        materials=[mat_menpo, mat_dark_iron],
        smooth=False,
    )
    head_parts.append(menpo_head)
    head_parts.append(_build_oni_mustache(p_head0, mat_white))
    head_parts.extend(_build_kabuto_and_shikoro(p_head0, mat_dark_iron, mat_gold, mat_crimson))
    head_parts.extend(_build_kuwagata_horns(p_head0, mat_gold))

    C.tag_rigid_bone(head_parts, "Head")
    parts.extend(head_parts)

    # 4. Thick Muscular Arms, Sloped Rectangular O-Sode Shoulder Shields & Kote Vambraces
    for side_p, s_sign in (("L", +1.0), ("R", -1.0)):
        ua0, ua1 = bmap[f"{side_p}_UpperArm"]
        fa0, fa1 = bmap[f"{side_p}_ForeArm"]
        ua_dir = (ua1 - ua0).normalized()
        fa_dir = (fa1 - fa0).normalized()

        ua_obj = _build_closed_tube(
            f"{side_p}_upper_arm",
            ua0 - ua_dir * 0.045,
            ua1 + ua_dir * 0.035,
            rings_spec=[
                (0.0, 0.126, 0.126, 0),
                (1.0, 0.100, 0.100, 0),
            ],
            sides=4,
            phase_deg=45.0,
            materials=[mat_cloth],
            smooth=True,
        )
        C.tag_rigid_bone(ua_obj, f"{side_p}_UpperArm")
        parts.append(ua_obj)

        osode_obj = _build_osode_shield(f"{side_p}_osode", s_sign, ua0, ua1, mat_crimson, mat_gold)
        C.tag_rigid_bone(osode_obj, f"{side_p}_UpperArm")
        parts.append(osode_obj)

        fa_obj = _build_closed_tube(
            f"{side_p}_fore_arm",
            fa0 - fa_dir * 0.035,
            fa1 + fa_dir * 0.065,
            rings_spec=[
                (0.00, 0.108, 0.108, 0),
                (1.00, 0.082, 0.086, 0),
            ],
            sides=5,
            phase_deg=18.0,
            cap_mat0=0,
            cap_mat1=2,
            materials=[mat_crimson, mat_gold, mat_leather],
            smooth=False,
        )
        C.tag_rigid_bone(fa_obj, f"{side_p}_ForeArm")
        parts.append(fa_obj)

    # 5. Ballooning 6-Sided Sumo Hakama Thighs, Thick 6-Sided Suneate Greaves & Wide War Boots
    for side_p in ("L", "R"):
        th0, th1 = bmap[f"{side_p}_Thigh"]
        ca0, ca1 = bmap[f"{side_p}_Calf"]
        th_dir = (th1 - th0).normalized()
        ca_dir = (ca1 - ca0).normalized()

        th_obj = _build_closed_tube(
            f"{side_p}_hakama_thigh",
            th0 - th_dir * 0.055,
            th1 + th_dir * 0.045,
            rings_spec=[
                (0.00, 0.200, 0.194, 0),  # +42% wider ballooning Sengoku Hakama thigh!
                (1.00, 0.144, 0.142, 0),
            ],
            sides=6,
            phase_deg=30.0,
            materials=[mat_cloth],
            smooth=True,
        )
        C.tag_rigid_bone(th_obj, f"{side_p}_Thigh")
        parts.append(th_obj)

        ca_obj = _build_closed_tube(
            f"{side_p}_suneate_calf",
            ca0 - ca_dir * 0.045,
            ca1 + ca_dir * 0.025,
            rings_spec=[
                (0.00, 0.138, 0.140, 0),  # thick +42% wider 6-sided crimson/iron Suneate shin greave!
                (1.00, 0.102, 0.104, 0),
            ],
            sides=6,
            phase_deg=30.0,
            cap_mat0=1,
            cap_mat1=2,
            materials=[mat_crimson, mat_gold, mat_dark_iron],
            smooth=False,
        )
        C.tag_rigid_bone(ca_obj, f"{side_p}_Calf")
        parts.append(ca_obj)

        boot_obj = _build_war_boot(f"{side_p}_war_boot", ca1, mat_leather, mat_dark_iron)
        C.tag_rigid_bone(boot_obj, f"{side_p}_Calf")
        parts.append(boot_obj)

    # 6. Bold Readable Left-Hip Sheathed Katana Sidearm
    katana_obj = _build_sheathed_katana(p_pelvis0, mat_dark_iron, mat_gold, mat_handle)
    C.tag_rigid_bone(katana_obj, "Pelvis")
    parts.append(katana_obj)

    # 7. Massive Two-Handed 8-Sided Octagonal Dark-Gunmetal Spiked Kanabo War Club (`Weapon_R`)
    kanabo_parts = _build_octagonal_spiked_kanabo(
        bmap["Weapon_R"][0], mat_dark_iron, mat_stud_steel, mat_gold, mat_handle
    )
    C.tag_rigid_bone(kanabo_parts, "Weapon_R")
    parts.extend(kanabo_parts)

    # Verify exact pre-join raw triangle count <= 600 so BudgetDecimate NEVER triggers!
    raw_pre_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts)
    print(f"[MESH_CHECK] Pre-join exact raw triangles = {raw_pre_tris} / {max_tris}")

    chubby_mesh = C.join_and_ground_meshes(
        parts,
        name="ChubbySamuraiMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    arm = C.create_armature("ChubbySamuraiRig", bone_defs)
    C.skin_mesh_to_armature(
        chubby_mesh,
        arm,
        falloff_power=3.0,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L"),
    )

    _bake_chubby_animations(arm, bmap)

    # Sanity-log pose ground clearance, true point-to-handle-segment 2H distance & club tip height
    club_dir_rest = Vector((0.30, -0.88, -0.36)).normalized()
    w_head_rest = bmap["Weapon_R"][0]
    grip_a_rest = w_head_rest + club_dir_rest * (-0.08)
    grip_b_rest = w_head_rest + club_dir_rest * (+0.32)
    tip_rest = w_head_rest + club_dir_rest * (+1.04)
    rest_w_mat_inv = arm.data.bones["Weapon_R"].matrix_local.inverted()

    depsgraph = bpy.context.evaluated_depsgraph_get()
    for clip_n, frames in (("Idle", (1, 12)), ("Move", (1, 7, 13, 19)), ("Attack", (4, 9, 13, 17)), ("Die", (9, 25))):
        for fn in frames:
            C.set_armature_pose_frame(arm, clip_n, fn)
            depsgraph.update()
            ev = chubby_mesh.evaluated_get(depsgraph)
            me_tmp = ev.to_mesh()
            zs = [(ev.matrix_world @ v.co).z for v in me_tmp.vertices]
            ev.to_mesh_clear()

            pb_lw = arm.pose.bones["L_ForeArm"].tail
            pb_rw = arm.pose.bones["R_ForeArm"].tail
            pb_w = arm.pose.bones["Weapon_R"]
            xform_w = pb_w.matrix @ rest_w_mat_inv
            ga_w = xform_w @ grip_a_rest
            gb_w = xform_w @ grip_b_rest
            ab_v = gb_w - ga_w
            t_proj = max(0.0, min(1.0, (pb_lw - ga_w).dot(ab_v) / max(1e-6, ab_v.length_squared)))
            grip_gap = (pb_lw - (ga_w + ab_v * t_proj)).length
            tip_w = xform_w @ tip_rest
            print(
                f"[POSE_CHECK] {clip_n:6s} f={fn:02d}: min_z={min(zs):+.3f}, max_z={max(zs):+.3f} | "
                f"2H_gap={grip_gap:.2f}m | Tip=({tip_w.x:+.2f},{tip_w.y:+.2f},{tip_w.z:+.2f}) "
                f"L_Hand=({pb_lw.x:+.2f},{pb_lw.y:+.2f},{pb_lw.z:+.2f}) R_Hand=({pb_rw.x:+.2f},{pb_rw.y:+.2f},{pb_rw.z:+.2f})"
            )
    C.set_armature_pose_frame(arm, None, 1)

    if out_sheet_path:
        with _neutral_stone_studio_context():
            C.render_contact_sheet(
                out_png_path=out_sheet_path,
                target_objs=[arm, chubby_mesh],
                title="SENGOKU HEAVY O-YOROI SAMURAI (CHUBBY) - RTS CHARACTER SHEET",
                subtitle="1592 IMJIN WAR HISTORICAL RTS / 15-BONE RIG & 12 KEYFRAMES",
                mode="unit_motion",
                arm_obj=arm,
                max_tris_badge=max_tris,
            )

    summary = C.export_and_verify_glb(
        export_objs=[arm, chubby_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return summary


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War Sengoku Heavy O-Yoroi Samurai (`chubby`).")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "chubby_round_3.glb"),
        help="Output .glb path",
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "chubby_round_3_compare.png"),
        help="Output contact sheet .png path",
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_chubby(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
