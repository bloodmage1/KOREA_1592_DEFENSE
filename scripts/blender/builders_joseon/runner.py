#!/usr/bin/env python3
"""
Imjin War (1592) Sengoku Katana Shock Raider (`runner`) — Procedural 3D Sculpt & 16-Bone Rig (Round 2).

Historical Concept:
  왜군 가타나 발도 돌격병 (Sengoku Katana Shock Raider / Arson Assault Runner)
  - Strict budget: <= 600 triangles (hand-sculpted low-segment BMesh parts ~592 tris, zero decimation)
  - Tall vibrant crimson Sashimono back banner (`붉은 가문 문장 사시모노 등깃발`, sagittal Y-Z war flag with
    double-sided 4-diamond Takeda-bishi kamon inside white ring) contrasting against dark charcoal-iron armor
  - Dark charcoal/black lacquered iron Sengoku cuirass (`경량 흑철색 흉갑 도(胴)`), curved `소데` shoulder guards,
    4 `구사즈리` thigh tassets, `고테` forearm bracers & `스네아테` shin guards with thin deep-crimson lacing accents
  - Exposed muscular bare skin on biceps/elbows between `소데` shoulder plates and `고테` bracers
  - `촌마게` topknot + raised forehead white `하치마키` headband exposing brow/face skin beneath + fluttering tails
  - Proud 3D off-white `오비` waist sash, slate-navy baggy `하카마` trousers, white `타비` socks & `와라지` sandals
  - Two-tone gleaming curved Japanese `가타나` sword (`Weapon_R`: dark gunmetal `mune` spine + razor-bright `ha` bevel)
    with analytical dual-arm 2-bone IK + black-lacquered hip `사야` scabbard (`Pelvis`)
  - 4 NLA tracks (`Idle`, `Move`, `Attack`, `Die`) with true biomechanical `Passing` pose, trailing hip-carried
    sprint katana (zero shin clipping), distinct mid-swing `Attack 2` vs deep low crouch `Attack 3`, and clean
    non-clipping `Death 1` stagger -> fully grounded `Death 2` prone collapse.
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
# LOW-BUDGET SCULPTED BMESH HELPERS (CLEAN QUADS/TRIS, SMOOTH NORMALS, MULTI-MAT)
# ==============================================================================

def _loft_profile_rings(
    name: str,
    rings_spec: Sequence[Tuple[Vector, float, float, int]],
    sides: int = 6,
    u_axis: Vector = Vector((1.0, 0.0, 0.0)),
    v_axis: Vector = Vector((0.0, 1.0, 0.0)),
    cap_start: bool = True,
    cap_end: bool = True,
    cap_start_mat: int = 0,
    cap_end_mat: int = 0,
    materials: Sequence[bpy.types.Material] = (),
    smooth: bool = True,
    face_mat_fn=None,
) -> bpy.types.Object:
    """Loft K cross-section elliptical rings (center_vec, rx, ry, band_mat_idx) with `sides` vertices."""
    bm = bmesh.new()
    u = u_axis.normalized()
    v = v_axis.normalized()
    n_s = max(3, int(sides))

    loops: List[List[bmesh.types.BMVert]] = []
    for c_pt, rx, ry, _ in rings_spec:
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            pt = Vector(c_pt) + u * (float(rx) * math.cos(ang)) + v * (float(ry) * math.sin(ang))
            row.append(bm.verts.new(pt))
        loops.append(row)

    for r_i in range(len(loops) - 1):
        default_mat = int(rings_spec[r_i][3])
        for i in range(n_s):
            ni = (i + 1) % n_s
            f = bm.faces.new((loops[r_i][i], loops[r_i][ni], loops[r_i + 1][ni], loops[r_i + 1][i]))
            if face_mat_fn is not None:
                ang_mid = (2.0 * math.pi * (i + 0.5)) / float(n_s)
                f.material_index = int(face_mat_fn(r_i, i, ang_mid, default_mat))
            else:
                f.material_index = default_mat

    if cap_start and len(loops) > 0:
        f0 = bm.faces.new(list(reversed(loops[0])))
        f0.material_index = int(cap_start_mat)
    if cap_end and len(loops) > 0:
        f1 = bm.faces.new(loops[-1])
        f1.material_index = int(cap_end_mat)

    obj = C.create_mesh_obj(name, bm, material=list(materials) if materials else None)
    for p in obj.data.polygons:
        p.use_smooth = bool(smooth)
    return obj


def _build_limb_from_segment(
    name: str,
    p0: Vector,
    p1: Vector,
    profile: Sequence[Tuple[float, float, float, int]],
    sides: int = 5,
    cap_start: bool = True,
    cap_end: bool = True,
    materials: Sequence[bpy.types.Material] = (),
    smooth: bool = True,
) -> bpy.types.Object:
    """Build a tapered anatomical limb along segment p0 -> p1 with sealed joint domes."""
    seg = p1 - p0
    seg_len = max(1e-4, seg.length)
    w_dir = seg / seg_len
    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    rings_spec = [
        (p0 + w_dir * (float(t) * seg_len), float(rx), float(ry), int(midx))
        for t, rx, ry, midx in profile
    ]
    return _loft_profile_rings(
        name=name,
        rings_spec=rings_spec,
        sides=sides,
        u_axis=u_dir,
        v_axis=v_dir,
        cap_start=cap_start,
        cap_end=cap_end,
        cap_start_mat=int(profile[0][3]),
        cap_end_mat=int(profile[-1][3]),
        materials=materials,
        smooth=smooth,
    )


def _add_kusazuri_tasset(
    name: str,
    top_center: Vector,
    bot_center: Vector,
    half_w_top: float,
    half_w_bot: float,
    thickness: float,
    side_axis: Vector,
    out_axis: Vector,
    materials: Sequence[bpy.types.Material],
) -> bpy.types.Object:
    """
    Sengoku laminar thigh armor plate (`Kusazuri`):
      - Upper 76%: dark charcoal-iron lacquer (mat 0)
      - Lower 24%: thin deep-crimson lacing border (mat 1)
    Exact triangle count: 12 tris.
    """
    bm = bmesh.new()
    s_ax = side_axis.normalized()
    o_ax = out_axis.normalized()

    mid_center = 0.24 * top_center + 0.76 * bot_center
    hw_mid = 0.24 * half_w_top + 0.76 * half_w_bot

    def _row(c: Vector, hw: float, flare_out: float):
        p_l_out = c - s_ax * hw + o_ax * flare_out
        p_r_out = c + s_ax * hw + o_ax * flare_out
        p_l_in = p_l_out - o_ax * thickness
        p_r_in = p_r_out - o_ax * thickness
        return (
            bm.verts.new(p_l_out),
            bm.verts.new(p_r_out),
            bm.verts.new(p_l_in),
            bm.verts.new(p_r_in),
        )

    r_top = _row(top_center, half_w_top, 0.0)
    r_mid = _row(mid_center, hw_mid, 0.012)
    r_bot = _row(bot_center, half_w_bot, 0.020)

    bm.faces.new((r_top[0], r_mid[0], r_mid[1], r_top[1])).material_index = 0
    bm.faces.new((r_mid[0], r_bot[0], r_bot[1], r_mid[1])).material_index = 1
    bm.faces.new((r_top[2], r_bot[2], r_mid[0], r_top[0])).material_index = 0
    bm.faces.new((r_mid[0], r_bot[2], r_bot[0])).material_index = 1
    bm.faces.new((r_top[1], r_mid[1], r_bot[3], r_top[3])).material_index = 0
    bm.faces.new((r_mid[1], r_bot[1], r_bot[3])).material_index = 1
    bm.faces.new((r_bot[0], r_bot[2], r_bot[3], r_bot[1])).material_index = 1

    return C.create_mesh_obj(name, bm, material=list(materials))


def _add_curved_sode_pauldron(
    name: str,
    shoulder_pt: Vector,
    elbow_pt: Vector,
    side_sign: float,
    materials: Sequence[bpy.types.Material],
) -> bpy.types.Object:
    """
    Arched wrap-around Sengoku `Sode` shoulder guard tucked deeply over the shoulder pivot.
    Upper 76%: dark charcoal-iron lacquer (mat 0); lower 24% & lacing lip: deep crimson (mat 1).
    Exact triangle count: 16 tris.
    """
    bm = bmesh.new()
    sx = float(side_sign)
    arm_dir = (elbow_pt - shoulder_pt).normalized()
    stations = [
        (shoulder_pt + Vector((-sx * 0.052, 0.0, +0.044)), 0.076, 0.076),
        (shoulder_pt + arm_dir * 0.110 + Vector((-sx * 0.010, 0.0, 0.0)), 0.084, 0.082),
        (shoulder_pt + arm_dir * 0.152 + Vector((-sx * 0.002, 0.0, 0.0)), 0.088, 0.084),
    ]
    angles = (-0.86, 0.0, +0.86)

    outer_grid: List[List[bmesh.types.BMVert]] = []
    inner_grid: List[List[bmesh.types.BMVert]] = []
    for c_pt, rx_a, ry_a in stations:
        o_row, i_row = [], []
        for ang in angles:
            off_out = Vector((sx * rx_a * math.cos(ang), ry_a * math.sin(ang), 0.012 * math.cos(ang)))
            off_in = off_out * 0.82
            o_row.append(bm.verts.new(c_pt + off_out))
            i_row.append(bm.verts.new(c_pt + off_in))
        outer_grid.append(o_row)
        inner_grid.append(i_row)

    for r_i in range(2):
        midx = 0 if r_i == 0 else 1
        for c_i in range(2):
            if sx > 0:
                q_out = (outer_grid[r_i][c_i], outer_grid[r_i + 1][c_i], outer_grid[r_i + 1][c_i + 1], outer_grid[r_i][c_i + 1])
            else:
                q_out = (outer_grid[r_i][c_i + 1], outer_grid[r_i + 1][c_i + 1], outer_grid[r_i + 1][c_i], outer_grid[r_i][c_i])
            bm.faces.new(q_out).material_index = midx

    for c_i in range(2):
        if sx > 0:
            q_top = (inner_grid[0][c_i], outer_grid[0][c_i], outer_grid[0][c_i + 1], inner_grid[0][c_i + 1])
            q_bot = (outer_grid[2][c_i], inner_grid[2][c_i], inner_grid[2][c_i + 1], outer_grid[2][c_i + 1])
        else:
            q_top = (inner_grid[0][c_i + 1], outer_grid[0][c_i + 1], outer_grid[0][c_i], inner_grid[0][c_i])
            q_bot = (outer_grid[2][c_i + 1], inner_grid[2][c_i + 1], inner_grid[2][c_i], outer_grid[2][c_i])
        bm.faces.new(q_top).material_index = 1
        bm.faces.new(q_bot).material_index = 1

    return C.create_mesh_obj(name, bm, material=list(materials))


def _add_foot_tabi_waraji(
    name: str,
    ankle_pt: Vector,
    side_sign: float,
    mat_tabi: bpy.types.Material,
    mat_waraji: bpy.types.Material,
) -> bpy.types.Object:
    """Sculpted Sengoku foot with tan straw `waraji` sole and white `tabi` sock. 18 tris."""
    bm = bmesh.new()
    cx = float(ankle_pt.x)
    cy = float(ankle_pt.y)
    plan = [
        (cx - 0.036 * side_sign, cy + 0.058),
        (cx + 0.034 * side_sign, cy + 0.058),
        (cx + 0.036 * side_sign, cy - 0.125),
        (cx - 0.038 * side_sign, cy - 0.125),
    ]
    if side_sign < 0:
        plan = list(reversed(plan))

    sole_bot = [bm.verts.new((x, y, 0.000)) for x, y in plan]
    sole_mid = [bm.verts.new((x, y, 0.024)) for x, y in plan]
    upper_pts = [
        (cx - 0.030 * side_sign, cy + 0.042, 0.082),
        (cx + 0.030 * side_sign, cy + 0.042, 0.082),
        (cx + 0.026 * side_sign, cy - 0.110, 0.040),
        (cx - 0.028 * side_sign, cy - 0.110, 0.040),
    ]
    if side_sign < 0:
        upper_pts = list(reversed(upper_pts))
    sock_top = [bm.verts.new(p) for p in upper_pts]

    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((sole_bot[i], sole_bot[ni], sole_mid[ni], sole_mid[i])).material_index = 1
        bm.faces.new((sole_mid[i], sole_mid[ni], sock_top[ni], sock_top[i])).material_index = 0

    bm.faces.new(list(reversed(sole_bot))).material_index = 1

    obj = C.create_mesh_obj(name, bm, material=[mat_tabi, mat_waraji])
    for p in obj.data.polygons:
        p.use_smooth = p.material_index == 0
    return obj


KATANA_REST_PITCH_DEG = 64.0


def _katana_rest_axes() -> Tuple[Vector, Vector, Vector]:
    """Orthonormal right-handed basis (side_x, up_n, fwd) where side_x.cross(up_n) == fwd."""
    pitch_rad = math.radians(KATANA_REST_PITCH_DEG)
    fwd = Vector((0.0, -math.cos(pitch_rad), math.sin(pitch_rad))).normalized()
    up_n = Vector((0.0, math.sin(pitch_rad), math.cos(pitch_rad))).normalized()
    side_x = Vector((1.0, 0.0, 0.0))
    return fwd, up_n, side_x


def _add_curved_katana(
    wrist_pt: Vector,
    mat_steel_edge: bpy.types.Material,
    mat_steel_spine: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_grip: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Two-tone gleaming curved Sengoku Japanese Katana (`일본도 가타나`) along `Weapon_R`:
      - Gunmetal `mune` spine + razor-bright high-specular `ha/hamon` cutting bevel
      - Rear `tsuka` extends 0.22m behind right wrist for left-hand two-handed grip.
    Exact triangle count: 10 (tsuka) + 12 (tsuba) + 20 (2-band curved blade + kissaki) = 42 tris.
    """
    objs: List[bpy.types.Object] = []
    fwd, up_n, side_x = _katana_rest_axes()
    tsuba_pt = wrist_pt + fwd * 0.058

    tsuka = _loft_profile_rings(
        "katana_tsuka",
        [
            (tsuba_pt - fwd * 0.242, 0.017, 0.023, 0),
            (tsuba_pt - fwd * 0.005, 0.018, 0.024, 0),
        ],
        sides=4,
        u_axis=side_x,
        v_axis=up_n,
        cap_start=True,
        cap_end=False,
        cap_start_mat=1,
        materials=[mat_grip, mat_gold],
        smooth=False,
    )
    objs.append(tsuka)

    tsuba = _loft_profile_rings(
        "katana_tsuba",
        [
            (tsuba_pt - fwd * 0.008, 0.050, 0.058, 0),
            (tsuba_pt + fwd * 0.010, 0.050, 0.058, 0),
        ],
        sides=4,
        u_axis=(side_x + up_n).normalized(),
        v_axis=(up_n - side_x).normalized(),
        cap_start=True,
        cap_end=True,
        materials=[mat_gold],
        smooth=False,
    )
    objs.append(tsuba)

    # Two-tone Shinogi-Zukuri Katana Blade:
    # Faces (0->1) & (3->0) = mat 1 (gunmetal mune spine)
    # Faces (1->2) & (2->3) + kissaki tip = mat 0 (gleaming razor-bright ha cutting edge!)
    bm = bmesh.new()
    blade_stations = [
        (0.010, 0.000, 0.0110, +0.022, -0.032),
        (0.440, 0.022, 0.0095, +0.020, -0.029),
        (0.815, 0.074, 0.0070, +0.016, -0.023),
    ]
    b_loops: List[List[bmesh.types.BMVert]] = []
    for d_f, lift, htx, sp_u, ed_d in blade_stations:
        c = tsuba_pt + fwd * d_f + up_n * lift
        v_spine = bm.verts.new(c + up_n * sp_u)
        v_right = bm.verts.new(c - side_x * htx + up_n * (0.24 * sp_u))
        v_edge = bm.verts.new(c + up_n * ed_d)
        v_left = bm.verts.new(c + side_x * htx + up_n * (0.24 * sp_u))
        b_loops.append([v_spine, v_right, v_edge, v_left])

    kissaki_tip = bm.verts.new(tsuba_pt + fwd * 0.930 + up_n * 0.106)

    for r_i in range(len(b_loops) - 1):
        for k in range(4):
            nk = (k + 1) % 4
            f = bm.faces.new((b_loops[r_i][k], b_loops[r_i][nk], b_loops[r_i + 1][nk], b_loops[r_i + 1][k]))
            f.material_index = 0 if k in (1, 2) else 1

    for k in range(4):
        nk = (k + 1) % 4
        f_tip = bm.faces.new((b_loops[-1][k], b_loops[-1][nk], kissaki_tip))
        f_tip.material_index = 0 if k in (1, 2) else 1

    blade = C.create_mesh_obj("katana_blade", bm, material=[mat_steel_edge, mat_steel_spine])
    for p in blade.data.polygons:
        p.use_smooth = False
    objs.append(blade)

    return objs


def _add_hip_scabbard(
    hip_pt: Vector,
    mat_lacquer: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> bpy.types.Object:
    """Black-lacquered `Saya` scabbard tucked through the left `Obi` waist sash. 12 tris."""
    p_mouth = Vector((hip_pt.x + 0.162, -0.10, hip_pt.z + 0.11))
    p_kojiri_a = Vector((hip_pt.x + 0.226, +0.36, hip_pt.z - 0.25))
    p_kojiri_b = Vector((hip_pt.x + 0.236, +0.41, hip_pt.z - 0.29))

    dir_v = (p_kojiri_b - p_mouth).normalized()
    u_ax = Vector((1.0, 0.0, 0.0))
    v_ax = dir_v.cross(u_ax).normalized()

    bm = bmesh.new()
    r0, r1 = [], []
    for i in range(4):
        ang = (2.0 * math.pi * i) / 4.0
        r0.append(bm.verts.new(p_mouth + u_ax * (0.014 * math.cos(ang)) + v_ax * (0.023 * math.sin(ang))))
        r1.append(bm.verts.new(p_kojiri_a + u_ax * (0.012 * math.cos(ang)) + v_ax * (0.019 * math.sin(ang))))
    tip = bm.verts.new(p_kojiri_b)

    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((r0[i], r0[ni], r1[ni], r1[i])).material_index = 0
        bm.faces.new((r1[i], r1[ni], tip)).material_index = 1

    return C.create_mesh_obj("katana_saya", bm, material=[mat_lacquer, mat_gold])


def _add_sashimono_banner(
    mount_pt: Vector,
    mat_bamboo: bpy.types.Material,
    mat_banner: bpy.types.Material,
    mat_white: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sagittal (`Y-Z` plane) Sengoku `Sashimono` back-banner with double-sided 4-diamond
    Takeda clan crest (`Kamon`).
    """
    objs: List[bpy.types.Object] = []
    px = 0.0
    py = float(mount_pt.y)
    z0 = float(mount_pt.z) - 0.24
    z_top = float(mount_pt.z) + 0.80

    pole = _loft_profile_rings(
        "sashimono_pole",
        [
            (Vector((px, py - 0.01, z0)), 0.015, 0.015, 0),
            (Vector((px, py + 0.022, z_top + 0.025)), 0.015, 0.015, 0),
        ],
        sides=4,
        cap_start=False,
        cap_end=True,
        cap_end_mat=1,
        materials=[mat_bamboo, mat_gold],
        smooth=True,
    )
    objs.append(pole)

    by0 = py + 0.020
    by1 = py + 0.335
    cb_z = z_top - 0.022
    crossbar = _loft_profile_rings(
        "sashimono_crossbar",
        [
            (Vector((px, by0 - 0.01, cb_z)), 0.012, 0.012, 0),
            (Vector((px, by1 + 0.015, cb_z)), 0.012, 0.012, 1),
        ],
        sides=4,
        u_axis=Vector((1.0, 0.0, 0.0)),
        v_axis=Vector((0.0, 0.0, 1.0)),
        cap_start=False,
        cap_end=True,
        cap_end_mat=1,
        materials=[mat_bamboo, mat_gold],
        smooth=True,
    )
    objs.append(crossbar)

    fy0, fy1 = by0 + 0.012, by1
    bz_top = z_top - 0.035
    bz_mid = z_top - 0.315
    bz_bot = z_top - 0.595
    fx_mid = 0.006
    ht = 0.006

    bm_f = bmesh.new()
    rows_l, rows_r = [], []
    for zz in (bz_top, bz_bot):
        rows_l.append((bm_f.verts.new((fx_mid + ht, fy0, zz)), bm_f.verts.new((fx_mid + ht, fy1, zz))))
        rows_r.append((bm_f.verts.new((fx_mid - ht, fy0, zz)), bm_f.verts.new((fx_mid - ht, fy1, zz))))

    bm_f.faces.new((rows_l[0][0], rows_l[1][0], rows_l[1][1], rows_l[0][1])).material_index = 0
    bm_f.faces.new((rows_r[0][1], rows_r[1][1], rows_r[1][0], rows_r[0][0])).material_index = 0
    bm_f.faces.new((rows_r[0][0], rows_r[1][0], rows_l[1][0], rows_l[0][0])).material_index = 0
    bm_f.faces.new((rows_l[0][1], rows_l[1][1], rows_r[1][1], rows_r[0][1])).material_index = 0
    bm_f.faces.new((rows_r[0][0], rows_l[0][0], rows_l[0][1], rows_r[0][1])).material_index = 0
    bm_f.faces.new((rows_l[1][0], rows_r[1][0], rows_r[1][1], rows_l[1][1])).material_index = 0

    crest_cy = 0.5 * (fy0 + fy1) + 0.005
    crest_cz = bz_mid + 0.015
    r_outer, r_inner = 0.082, 0.065

    for side_x_dir in (-1.0, +1.0):
        x_ring = fx_mid + side_x_dir * (ht + 0.0025)
        x_in = fx_mid + side_x_dir * (ht + 0.0040)
        x_dia = fx_mid + side_x_dir * (ht + 0.0058)

        n_hex = 6
        v_out, v_in = [], []
        for k in range(n_hex):
            ang = (2.0 * math.pi * k) / float(n_hex) + math.pi / 6.0
            v_out.append(bm_f.verts.new((x_ring, crest_cy + r_outer * math.cos(ang), crest_cz + r_outer * math.sin(ang))))
            v_in.append(bm_f.verts.new((x_in, crest_cy + r_inner * math.cos(ang), crest_cz + r_inner * math.sin(ang))))

        if side_x_dir > 0:
            bm_f.faces.new(v_out).material_index = 1
            bm_f.faces.new(v_in).material_index = 0
        else:
            bm_f.faces.new(list(reversed(v_out))).material_index = 1
            bm_f.faces.new(list(reversed(v_in))).material_index = 0

        for dy, dz in ((0.0, +0.025), (0.0, -0.025), (-0.025, 0.0), (+0.025, 0.0)):
            dcy, dcz = crest_cy + dy, crest_cz + dz
            rd = 0.018
            dv = [
                bm_f.verts.new((x_dia, dcy + rd, dcz)),
                bm_f.verts.new((x_dia, dcy, dcz + rd)),
                bm_f.verts.new((x_dia, dcy - rd, dcz)),
                bm_f.verts.new((x_dia, dcy, dcz - rd)),
            ]
            if side_x_dir < 0:
                dv = list(reversed(dv))
            bm_f.faces.new(dv).material_index = 1

    banner = C.create_mesh_obj("sashimono_cloth", bm_f, material=[mat_banner, mat_white])
    objs.append(banner)
    return objs


# ==============================================================================
# CHARACTER-SPACE POSE HELPERS & ANALYTICAL DUAL-ARM 2-BONE KATANA IK SOLVER
# ==============================================================================

def _char_rot(arm_obj: bpy.types.Object, bone_name: str, rx_deg: float, ry_deg: float, rz_deg: float) -> Tuple[float, float, float]:
    m_rest = arm_obj.data.bones[bone_name].matrix_local.to_3x3()
    r_char = Euler(
        (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)),
        "XYZ",
    ).to_matrix()
    m_local = m_rest.inverted() @ r_char @ m_rest
    e_loc = m_local.to_euler("XYZ")
    return (math.degrees(e_loc.x), math.degrees(e_loc.y), math.degrees(e_loc.z))


def _char_loc(arm_obj: bpy.types.Object, bone_name: str, dx: float, dy: float, dz: float) -> Tuple[float, float, float]:
    m_rest = arm_obj.data.bones[bone_name].matrix_local.to_3x3()
    v_loc = m_rest.inverted() @ Vector((float(dx), float(dy), float(dz)))
    return (float(v_loc.x), float(v_loc.y), float(v_loc.z))


def _solve_2bone_limb_ik_in_place(
    arm_obj: bpy.types.Object,
    upper_name: str,
    lower_name: str,
    target_pos: Vector,
    pole_dir: Vector,
    end_reach_mult: float = 1.0,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Solve 2-bone analytical IK on currently posed parent chain without disturbing parent bones."""
    ua_pb = arm_obj.pose.bones[upper_name]
    fa_pb = arm_obj.pose.bones[lower_name]
    ua_pb.rotation_euler = (0.0, 0.0, 0.0)
    fa_pb.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    sh_pos = ua_pb.head.copy()
    l1 = (ua_pb.tail - ua_pb.head).length
    l2 = (fa_pb.tail - fa_pb.head).length * float(end_reach_mult)

    vec_to_t = target_pos - sh_pos
    dist = max(0.05, min(vec_to_t.length, (l1 + l2) * 0.992))
    dir_t = vec_to_t.normalized()

    cos_a = max(-0.995, min(0.995, (l1 * l1 + dist * dist - l2 * l2) / max(1e-6, 2.0 * l1 * dist)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    p_n = pole_dir.normalized()
    ortho = p_n - dir_t * p_n.dot(dir_t)
    if ortho.length < 1e-4:
        ortho = Vector((1.0, 0.0, -0.5))
    ortho.normalize()

    elb_pos = sh_pos + (dir_t * cos_a + ortho * sin_a) * l1

    cur_ua_dir = (ua_pb.tail - ua_pb.head).normalized()
    des_ua_dir = (elb_pos - sh_pos).normalized()
    q_ua = cur_ua_dir.rotation_difference(des_ua_dir)
    m_ua = ua_pb.matrix.to_3x3()
    e_ua = (m_ua.inverted() @ q_ua.to_matrix() @ m_ua).to_euler("XYZ")
    ua_pb.rotation_euler = e_ua
    bpy.context.view_layer.update()

    cur_fa_dir = (fa_pb.tail - fa_pb.head).normalized()
    des_fa_dir = (target_pos - fa_pb.head).normalized()
    q_fa = cur_fa_dir.rotation_difference(des_fa_dir)
    m_fa = fa_pb.matrix.to_3x3()
    e_fa = (m_fa.inverted() @ q_fa.to_matrix() @ m_fa).to_euler("XYZ")
    fa_pb.rotation_euler = e_fa
    bpy.context.view_layer.update()

    return (
        (math.degrees(e_ua.x), math.degrees(e_ua.y), math.degrees(e_ua.z)),
        (math.degrees(e_fa.x), math.degrees(e_fa.y), math.degrees(e_fa.z)),
    )


def _solve_katana_arms_pose(
    arm_obj: bpy.types.Object,
    pel_r: Tuple[float, float, float],
    pel_l: Tuple[float, float, float],
    sp_r: Tuple[float, float, float],
    ch_r: Tuple[float, float, float],
    right_wrist_world: Tuple[float, float, float],
    blade_dir_world: Tuple[float, float, float],
    spine_up_hint: Tuple[float, float, float] = (0.0, 0.0, 1.0),
    two_handed: bool = True,
    r_pole: Vector = Vector((-0.30, +0.18, -0.32)),
    l_pole: Vector = Vector((+0.30, +0.18, -0.32)),
    grip_back_dist: float = 0.148,
) -> Dict[str, Tuple[float, float, float]]:
    """
    Analytically solve R_UpperArm, R_ForeArm, Weapon_R (and L_UpperArm, L_ForeArm if two_handed)
    from exact metric 3D right_wrist_world + blade_dir_world + blade spine_up_hint!
    """
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)

    arm_obj.pose.bones["Pelvis"].rotation_euler = tuple(math.radians(a) for a in pel_r)
    arm_obj.pose.bones["Pelvis"].location = pel_l
    arm_obj.pose.bones["Spine"].rotation_euler = tuple(math.radians(a) for a in sp_r)
    arm_obj.pose.bones["Chest"].rotation_euler = tuple(math.radians(a) for a in ch_r)
    bpy.context.view_layer.update()

    rua_deg, rfa_deg = _solve_2bone_limb_ik_in_place(
        arm_obj, "R_UpperArm", "R_ForeArm", Vector(right_wrist_world), r_pole, end_reach_mult=1.0
    )

    w_pb = arm_obj.pose.bones["Weapon_R"]
    w_pb.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    m_w0 = w_pb.matrix.to_3x3()
    m_w_rest = arm_obj.data.bones["Weapon_R"].matrix_local.to_3x3()
    fwd_rest, up_rest, side_rest = _katana_rest_axes()
    s_cur = (m_w0 @ (m_w_rest.inverted() @ side_rest)).normalized()
    u_cur = (m_w0 @ (m_w_rest.inverted() @ up_rest)).normalized()
    f_cur = (m_w0 @ (m_w_rest.inverted() @ fwd_rest)).normalized()
    r_cur = Matrix((s_cur, u_cur, f_cur)).transposed()

    f_des = Vector(blade_dir_world).normalized()
    u_hint = Vector(spine_up_hint).normalized()
    s_des = u_hint.cross(f_des)
    if s_des.length < 1e-4:
        s_des = Vector((1.0, 0.0, 0.0)).cross(f_des)
    s_des.normalize()
    u_des = f_des.cross(s_des).normalized()
    r_des = Matrix((s_des, u_des, f_des)).transposed()

    r_delta = r_des @ r_cur.inverted()
    e_wr = (m_w0.inverted() @ r_delta @ m_w0).to_euler("XYZ")
    w_pb.rotation_euler = e_wr
    bpy.context.view_layer.update()
    wr_deg = (math.degrees(e_wr.x), math.degrees(e_wr.y), math.degrees(e_wr.z))

    out = {
        "R_UpperArm": rua_deg,
        "R_ForeArm": rfa_deg,
        "Weapon_R": wr_deg,
    }

    if two_handed:
        w_bone = arm_obj.data.bones["Weapon_R"]
        p_grip_arm_rest = w_bone.head_local - fwd_rest * float(grip_back_dist)
        p_grip_w_local = w_bone.matrix_local.inverted() @ p_grip_arm_rest
        grip_world = w_pb.matrix @ p_grip_w_local
        lua_deg, lfa_deg = _solve_2bone_limb_ik_in_place(
            arm_obj, "L_UpperArm", "L_ForeArm", grip_world, l_pole, end_reach_mult=1.04
        )
        out["L_UpperArm"] = lua_deg
        out["L_ForeArm"] = lfa_deg

    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    return out


# ==============================================================================
# MAIN BUILDER: `build_runner`
# ==============================================================================

def build_runner(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("runner")  # 600

    # Sengoku Imjin War (1592) PBR Color Hierarchy:
    #   - Predominantly dark charcoal/black lacquered iron armor (#2B2F39)
    #   - Thin deep blood-crimson lacing trims (#8E1E1D) so the vibrant crimson Sashimono (#CF3326) is the hero color
    #   - Exposed muscular bare skin on face, biceps/elbows, and fists (#DBA984)
    #   - Two-tone razor-bright gleaming steel katana blade (gunmetal spine + high-specular bright silver edge)
    mat_skin = C.get_pbr_material("skin_human", suffix="runner", hex="#DBA984", roughness=0.54)
    mat_hair = C.get_pbr_material("jeonrip_felt", suffix="runner_hair", hex="#1F1E23", roughness=0.72)
    mat_white = C.get_pbr_material("joseon_white_tunic", suffix="runner_white", hex="#F0EAD9", roughness=0.72)
    mat_lacquer = C.get_pbr_material("ashigaru_lacquer", suffix="runner_do", hex="#2C303A", metallic=0.48, roughness=0.30)
    mat_crimson = C.get_pbr_material("samurai_crimson", suffix="runner_lacing", hex="#8E1E1D", metallic=0.18, roughness=0.38)
    mat_banner = C.get_pbr_material("sashimono_banner", suffix="runner_flag", hex="#CF3326", roughness=0.74)
    mat_hakama = C.get_pbr_material("joseon_indigo_vest", suffix="runner_hakama", hex="#3C4B68", roughness=0.78)
    mat_bamboo = C.get_pbr_material("bamboo_shaft", suffix="runner_bamboo", hex="#C29D58", roughness=0.54)
    mat_gold = C.get_pbr_material("samurai_gold", suffix="runner_gold", hex="#EBB948", metallic=0.80, roughness=0.25)
    mat_steel_edge = C.get_pbr_material(
        "katana_steel", suffix="runner_edge",
        hex="#FAFCFF", metallic=0.46, roughness=0.08,
        emission_hex="#EEF5FF", emission_strength=0.48,
    )
    mat_steel_spine = C.get_pbr_material(
        "katana_steel", suffix="runner_spine",
        hex="#A2B0C4", metallic=0.52, roughness=0.18,
        emission_hex="#92A2BA", emission_strength=0.16,
    )
    mat_grip = C.get_pbr_material("dark_leather", suffix="runner_grip", hex="#442B25", roughness=0.60)

    # 16-Bone Skeleton: HUMANOID_15_BONES + Sashimono back-banner bone
    bone_defs = list(C.HUMANOID_15_BONES(scale_h=1.70, width_mult=0.96, hunch_deg=2.0))
    bmap: Dict[str, Tuple[Vector, Vector]] = {
        bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in bone_defs
    }
    chest_top = bmap["Chest"][1]
    sash_head = (0.0, chest_top.y + 0.125, chest_top.z - 0.08)
    sash_tail = (0.0, chest_top.y + 0.145, chest_top.z + 0.72)
    bone_defs.append(("Sashimono", sash_head, sash_tail, "Chest", False))
    bmap["Sashimono"] = (Vector(sash_head), Vector(sash_tail))

    parts: List[bpy.types.Object] = []

    # ------------------------------------------------------------------
    # 1. HEAD, RAISED FOREHEAD WHITE HACHIMAKI HEADBAND & CHONMAGE (`Head`)
    # ------------------------------------------------------------------
    head_h, head_t = bmap["Head"]
    head_dir = (head_t - head_h).normalized()

    def _head_face_mat(r_i: int, seg_i: int, ang_mid: float, default_mat: int) -> int:
        if r_i >= 2:
            return 1  # hair crown above forehead headband
        if math.sin(ang_mid) > 0.16:
            return 1  # back-of-head hair
        return 0      # exposed jaw, cheeks, eyes & brow skin beneath raised hachimaki!

    head_obj = _loft_profile_rings(
        "runner_head",
        [
            (head_h - head_dir * 0.020, 0.056, 0.058, 0),
            (head_h + head_dir * 0.085 + Vector((0.0, -0.012, 0.0)), 0.088, 0.099, 0),
            (head_h + head_dir * 0.188 + Vector((0.0, -0.006, 0.0)), 0.091, 0.099, 1),
            (head_h + head_dir * 0.258, 0.068, 0.075, 1),
        ],
        sides=6,
        cap_start=False,
        cap_end=True,
        cap_end_mat=1,
        materials=[mat_skin, mat_hair],
        smooth=True,
        face_mat_fn=_head_face_mat,
    )
    C.tag_rigid_bone(head_obj, "Head")
    parts.append(head_obj)

    # Raised white Hachimaki headband high on forehead (0.176..0.214) so brow & face skin read clearly below!
    hachimaki_band = _loft_profile_rings(
        "runner_hachimaki",
        [
            (head_h + head_dir * 0.176 + Vector((0.0, -0.005, 0.0)), 0.093, 0.101, 0),
            (head_h + head_dir * 0.195 + Vector((0.0, -0.004, 0.0)), 0.100, 0.108, 0),
            (head_h + head_dir * 0.214 + Vector((0.0, -0.003, 0.0)), 0.090, 0.098, 0),
        ],
        sides=6,
        cap_start=False,
        cap_end=False,
        materials=[mat_white],
        smooth=False,
    )
    C.tag_rigid_bone(hachimaki_band, "Head")
    parts.append(hachimaki_band)

    # Chonmage Sengoku topknot folded forward on crown (10 tris)
    crown_c = head_h + head_dir * 0.260
    chonmage = _loft_profile_rings(
        "runner_chonmage",
        [
            (crown_c + Vector((0.0, +0.025, +0.015)), 0.025, 0.025, 0),
            (crown_c + Vector((0.0, -0.058, +0.028)), 0.021, 0.021, 0),
        ],
        sides=4,
        u_axis=Vector((1.0, 0.0, 0.0)),
        v_axis=Vector((0.0, 0.0, 1.0)),
        cap_start=False,
        cap_end=True,
        materials=[mat_hair],
        smooth=True,
    )
    C.tag_rigid_bone(chonmage, "Head")
    parts.append(chonmage)

    knot_c = head_h + head_dir * 0.192 + Vector((0.0, +0.104, 0.0))
    bm_rib = bmesh.new()
    for sx in (-1.0, +1.0):
        off_n = Vector((0.0, +0.005, +0.003))
        v0f = bm_rib.verts.new(knot_c + Vector((sx * 0.005, 0.0, +0.014)) - off_n)
        v1f = bm_rib.verts.new(knot_c + Vector((sx * 0.018, 0.0, -0.012)) - off_n)
        v2f = bm_rib.verts.new(knot_c + Vector((sx * 0.076, +0.092, -0.072)))
        v3f = bm_rib.verts.new(knot_c + Vector((sx * 0.052, +0.100, -0.032)))
        v0b = bm_rib.verts.new(knot_c + Vector((sx * 0.005, 0.0, +0.014)) + off_n)
        v1b = bm_rib.verts.new(knot_c + Vector((sx * 0.018, 0.0, -0.012)) + off_n)
        bm_rib.faces.new((v0f, v1f, v2f, v3f))
        bm_rib.faces.new((v3f, v2f, v1b, v0b))
        bm_rib.faces.new((v0f, v3f, v0b))
        bm_rib.faces.new((v1b, v2f, v1f))
    ribbons = C.create_mesh_obj("runner_hachimaki_tails", bm_rib, material=[mat_white])
    C.tag_rigid_bone(ribbons, "Head")
    parts.append(ribbons)

    # ------------------------------------------------------------------
    # 2. DARK IRON `DO` CUIRASS WITH THIN DEEP-CRIMSON COLLAR LACING + WHITE `OBI`
    # ------------------------------------------------------------------
    pel_h, pel_t = bmap["Pelvis"]
    sp_t = bmap["Spine"][1]
    ch_t = bmap["Chest"][1]

    # Predominantly dark charcoal-iron Do cuirass with broad heroic shoulder yoke overlapping arm sockets
    torso_obj = _loft_profile_rings(
        "runner_torso_do",
        [
            (pel_h + Vector((0.0, 0.0, -0.045)), 0.144, 0.114, 2),  # 0->1: hip core (hakama)
            (pel_t + Vector((0.0, 0.0, +0.020)), 0.150, 0.118, 0),  # 1->2: lower dark iron Do cuirass
            (sp_t + Vector((0.0, 0.0, +0.105)), 0.218, 0.140, 0),   # 2->3: broad dark iron Do chest & shoulder cuirass
            (ch_t + Vector((0.0, 0.0, -0.026)), 0.228, 0.132, 1),   # 3->4: thin deep-crimson shoulder/collar lacing!
            (ch_t + Vector((0.0, 0.0, +0.018)), 0.106, 0.090, 2),   # 4: neck collar
        ],
        sides=6,
        cap_start=True,
        cap_end=False,
        cap_start_mat=2,
        materials=[mat_lacquer, mat_crimson, mat_hakama],
        smooth=True,
    )
    parts.append(torso_obj)

    obi_obj = _loft_profile_rings(
        "runner_obi_sash",
        [
            (pel_t + Vector((0.0, 0.0, -0.040)), 0.150, 0.120, 0),
            (pel_t + Vector((0.0, 0.0, +0.002)), 0.166, 0.136, 0),
            (pel_t + Vector((0.0, 0.0, +0.044)), 0.152, 0.122, 0),
        ],
        sides=6,
        cap_start=False,
        cap_end=False,
        materials=[mat_white],
        smooth=False,
    )
    parts.append(obi_obj)

    # ------------------------------------------------------------------
    # 3. 4 DARK-IRON `KUSAZURI` THIGH TASSETS WITH THIN CRIMSON HEM LACING
    # ------------------------------------------------------------------
    for side_prefix, sx in (("L", +1.0), ("R", -1.0)):
        th_h = bmap[f"{side_prefix}_Thigh"][0]
        front_top = Vector((sx * 0.086, -0.100, pel_t.z - 0.016))
        front_bot = Vector((sx * 0.118, -0.142, th_h.z - 0.172))
        t_front = _add_kusazuri_tasset(
            f"{side_prefix}_kusazuri_front",
            top_center=front_top,
            bot_center=front_bot,
            half_w_top=0.074,
            half_w_bot=0.086,
            thickness=0.013,
            side_axis=Vector((1.0, sx * 0.30, 0.0)),
            out_axis=Vector((sx * 0.30, -1.0, 0.12)),
            materials=[mat_lacquer, mat_crimson],
        )
        C.tag_rigid_bone(t_front, f"{side_prefix}_Thigh")
        parts.append(t_front)

        back_top = Vector((sx * 0.088, +0.095, pel_t.z - 0.016))
        back_bot = Vector((sx * 0.120, +0.134, th_h.z - 0.172))
        t_back = _add_kusazuri_tasset(
            f"{side_prefix}_kusazuri_back",
            top_center=back_top,
            bot_center=back_bot,
            half_w_top=0.074,
            half_w_bot=0.084,
            thickness=0.013,
            side_axis=Vector((-1.0, sx * 0.30, 0.0)),
            out_axis=Vector((sx * 0.32, +1.0, 0.12)),
            materials=[mat_lacquer, mat_crimson],
        )
        C.tag_rigid_bone(t_back, f"{side_prefix}_Thigh")
        parts.append(t_back)

    # ------------------------------------------------------------------
    # 4. ARMS: EXPOSED BARE SKIN BICEPS/ELBOWS BETWEEN `SODE` & DARK `KOTE`
    # ------------------------------------------------------------------
    for side_prefix, sx in (("L", +1.0), ("R", -1.0)):
        ua_h, ua_t = bmap[f"{side_prefix}_UpperArm"]
        fa_h, fa_t = bmap[f"{side_prefix}_ForeArm"]

        # Deeply tucked shoulder dome (8cm overlap inside broad Do chest yoke!) + bare muscular bicep/elbow!
        ua_root = ua_h + Vector((-sx * 0.095, 0.0, +0.026))
        ua_obj = _build_limb_from_segment(
            f"{side_prefix}_upper_arm",
            ua_root,
            ua_t,
            profile=[
                (0.00, 0.068, 0.068, 0),  # dark inner sleeve cap deeply seated inside chest shoulder
                (0.38, 0.060, 0.060, 1),  # bare muscular bicep skin!
                (1.10, 0.049, 0.049, 1),  # bare elbow dome!
            ],
            sides=5,
            cap_start=True,
            cap_end=True,
            materials=[mat_lacquer, mat_skin],
            smooth=True,
        )
        parts.append(ua_obj)

        sode = _add_curved_sode_pauldron(
            f"{side_prefix}_sode",
            shoulder_pt=ua_h,
            elbow_pt=ua_t,
            side_sign=sx,
            materials=[mat_lacquer, mat_crimson],
        )
        C.tag_rigid_bone(sode, f"{side_prefix}_UpperArm")
        parts.append(sode)

        # Forearm: bare elbow overlap -> dark charcoal-iron Kote bracer -> thin crimson wrist tie -> bare skin fist
        fa_obj = _build_limb_from_segment(
            f"{side_prefix}_forearm_kote",
            fa_h,
            fa_t,
            profile=[
                (-0.10, 0.049, 0.049, 0),  # dark kote upper cuff
                (0.76, 0.048, 0.048, 1),   # dark kote body -> thin deep-crimson wrist tie
                (0.94, 0.045, 0.047, 2),   # wrist -> bare skin fist
                (1.20, 0.038, 0.042, 2),
            ],
            sides=4,
            cap_start=True,
            cap_end=True,
            materials=[mat_lacquer, mat_crimson, mat_skin],
            smooth=True,
        )
        parts.append(fa_obj)

    # ------------------------------------------------------------------
    # 5. LEGS: DEEPLY TUCKED `HAKAMA` THIGHS, DARK IRON `SUNEATE` & `TABI` FEET
    # ------------------------------------------------------------------
    for side_prefix, sx in (("L", +1.0), ("R", -1.0)):
        th_h, th_t = bmap[f"{side_prefix}_Thigh"]
        ca_h, ca_t = bmap[f"{side_prefix}_Calf"]

        th_obj = _build_limb_from_segment(
            f"{side_prefix}_thigh_hakama",
            th_h + Vector((-sx * 0.018, 0.0, +0.052)),
            th_t,
            profile=[
                (0.00, 0.086, 0.090, 0),
                (0.54, 0.106, 0.112, 0),
                (1.06, 0.066, 0.068, 0),
            ],
            sides=5,
            cap_start=True,
            cap_end=True,
            materials=[mat_hakama],
            smooth=True,
        )
        parts.append(th_obj)

        # Dark charcoal-iron Suneate shin guard (dark knee guard + dark shin plate + thin crimson ankle tie)
        ca_obj = _build_limb_from_segment(
            f"{side_prefix}_calf_suneate",
            ca_h,
            ca_t,
            profile=[
                (-0.08, 0.065, 0.067, 0),  # dark iron knee poleyn
                (0.76, 0.052, 0.054, 1),   # dark iron shin -> thin crimson ankle tie
                (1.00, 0.045, 0.047, 1),
            ],
            sides=4,
            cap_start=True,
            cap_end=False,
            materials=[mat_lacquer, mat_crimson],
            smooth=True,
        )
        parts.append(ca_obj)

        foot_obj = _add_foot_tabi_waraji(
            f"{side_prefix}_foot",
            ankle_pt=ca_t,
            side_sign=sx,
            mat_tabi=mat_white,
            mat_waraji=mat_bamboo,
        )
        C.tag_rigid_bone(foot_obj, f"{side_prefix}_Calf")
        parts.append(foot_obj)

    # ------------------------------------------------------------------
    # 6. TWO-TONE GLEAMING KATANA (`Weapon_R`) + SCABBARD (`Pelvis`) + SASHIMONO
    # ------------------------------------------------------------------
    katana_objs = _add_curved_katana(
        wrist_pt=bmap["Weapon_R"][0],
        mat_steel_edge=mat_steel_edge,
        mat_steel_spine=mat_steel_spine,
        mat_gold=mat_gold,
        mat_grip=mat_grip,
    )
    C.tag_rigid_bone(katana_objs, "Weapon_R")
    parts.extend(katana_objs)

    saya_obj = _add_hip_scabbard(
        hip_pt=bmap["Pelvis"][0],
        mat_lacquer=mat_lacquer,
        mat_gold=mat_gold,
    )
    C.tag_rigid_bone(saya_obj, "Pelvis")
    parts.append(saya_obj)

    sashimono_objs = _add_sashimono_banner(
        mount_pt=bmap["Sashimono"][0],
        mat_bamboo=mat_bamboo,
        mat_banner=mat_banner,
        mat_white=mat_white,
        mat_gold=mat_gold,
    )
    C.tag_rigid_bone(sashimono_objs, "Sashimono")
    parts.extend(sashimono_objs)

    # ------------------------------------------------------------------
    # 7. JOIN, VERIFY STRICT <= 600 TRIANGLE BUDGET, SKIN TO 16-BONE ARMATURE
    # ------------------------------------------------------------------
    runner_mesh = C.join_and_ground_meshes(
        parts,
        name="RunnerMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    arm = C.create_armature("RunnerRig", bone_defs)
    C.skin_mesh_to_armature(
        runner_mesh,
        arm,
        falloff_power=3.1,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L", "Sashimono"),
    )

    def R(bname: str, rx: float, ry: float, rz: float) -> Tuple[float, float, float]:
        return _char_rot(arm, bname, rx, ry, rz)

    def L(bname: str, dx: float, dy: float, dz: float) -> Tuple[float, float, float]:
        return _char_loc(arm, bname, dx, dy, dz)

    # ------------------------------------------------------------------
    # 8. AUTHOR 4 DRAMATIC NLA ANIMATION CLIPS (`Idle`, `Move`, `Attack`, `Die`)
    # ------------------------------------------------------------------

    # 1) IDLE (25 frames -> sampled at f1 [Turntable + IDLE 1] & f13 [IDLE 2]):
    id1_pel_r, id1_pel_l = R("Pelvis", +4, 0, -10), L("Pelvis", 0.0, 0.0, -0.032)
    id1_sp_r, id1_ch_r = R("Spine", +3, 0, +4), R("Chest", +3, 0, +6)
    id1_arms = _solve_katana_arms_pose(
        arm, id1_pel_r, id1_pel_l, id1_sp_r, id1_ch_r,
        right_wrist_world=(-0.03, -0.33, 0.94),
        blade_dir_world=(+0.06, -0.76, +0.65),
        spine_up_hint=(-0.22, +0.60, +0.76),
        two_handed=True,
    )

    id2_pel_r, id2_pel_l = R("Pelvis", +6, 0, -6), L("Pelvis", 0.0, -0.01, -0.062)
    id2_sp_r, id2_ch_r = R("Spine", +5, 0, +3), R("Chest", +5, 0, +4)
    id2_arms = _solve_katana_arms_pose(
        arm, id2_pel_r, id2_pel_l, id2_sp_r, id2_ch_r,
        right_wrist_world=(-0.02, -0.35, 0.90),
        blade_dir_world=(+0.08, -0.79, +0.61),
        spine_up_hint=(-0.22, +0.58, +0.78),
        two_handed=True,
    )

    C.register_nla_clip(arm, "Idle", 25, {
        "Pelvis": [(1, id1_pel_r, id1_pel_l), (13, id2_pel_r, id2_pel_l), (25, id1_pel_r, id1_pel_l)],
        "Spine": [(1, id1_sp_r), (13, id2_sp_r), (25, id1_sp_r)],
        "Chest": [(1, id1_ch_r), (13, id2_ch_r), (25, id1_ch_r)],
        "Head": [
            (1, R("Head", -8, 0, 0)),
            (13, R("Head", -12, 0, +3)),
            (25, R("Head", -8, 0, 0)),
        ],
        "Sashimono": [
            (1, R("Sashimono", -6, 0, 0)),
            (13, R("Sashimono", -11, +3, +3)),
            (25, R("Sashimono", -6, 0, 0)),
        ],
        "R_UpperArm": [(1, id1_arms["R_UpperArm"]), (13, id2_arms["R_UpperArm"]), (25, id1_arms["R_UpperArm"])],
        "R_ForeArm": [(1, id1_arms["R_ForeArm"]), (13, id2_arms["R_ForeArm"]), (25, id1_arms["R_ForeArm"])],
        "Weapon_R": [(1, id1_arms["Weapon_R"]), (13, id2_arms["Weapon_R"]), (25, id1_arms["Weapon_R"])],
        "L_UpperArm": [(1, id1_arms["L_UpperArm"]), (13, id2_arms["L_UpperArm"]), (25, id1_arms["L_UpperArm"])],
        "L_ForeArm": [(1, id1_arms["L_ForeArm"]), (13, id2_arms["L_ForeArm"]), (25, id1_arms["L_ForeArm"])],
        "L_Thigh": [
            (1, R("L_Thigh", -20, -10, +8)),
            (13, R("L_Thigh", -26, -10, +8)),
            (25, R("L_Thigh", -20, -10, +8)),
        ],
        "L_Calf": [
            (1, R("L_Calf", +20, 0, 0)),
            (13, R("L_Calf", +26, 0, 0)),
            (25, R("L_Calf", +20, 0, 0)),
        ],
        "R_Thigh": [
            (1, R("R_Thigh", +4, +10, -10)),
            (13, R("R_Thigh", -2, +10, -10)),
            (25, R("R_Thigh", +4, +10, -10)),
        ],
        "R_Calf": [
            (1, R("R_Calf", +12, 0, 0)),
            (13, R("R_Calf", +20, 0, 0)),
            (25, R("R_Calf", +12, 0, 0)),
        ],
    })

    # 2) MOVE (25 frames -> sampled at f1 [CONTACT], f7 [RECOIL], f13 [PASSING], f19 [HIGH-POINT]):
    #    - 38°-42° forward Sengoku shock-sprint + trailing Sashimono
    #    - Katana hand swept back to right hip so blade trails backward-and-down (~32°-42° behind torso,
    #      100% clear of both legs with ZERO shin overlap!)
    #    - MOVE 3 (f13) is a true biomechanical PASSING pose: Left support leg planted under CoM (~20° knee bend)
    #      while Right recovery knee bends ~90° passing cleanly underneath the pelvis!
    mv1_pel_r, mv1_pel_l = R("Pelvis", +19, 0, -10), L("Pelvis", 0.0, 0.0, -0.05)
    mv1_sp_r, mv1_ch_r = R("Spine", +10, 0, +8), R("Chest", +10, 0, +10)
    mv1_r = _solve_katana_arms_pose(
        arm, mv1_pel_r, mv1_pel_l, mv1_sp_r, mv1_ch_r,
        right_wrist_world=(-0.25, +0.06, 0.86),
        blade_dir_world=(-0.16, +0.84, -0.52),
        spine_up_hint=(-0.55, +0.42, +0.72),
        two_handed=False,
    )

    mv2_pel_r, mv2_pel_l = R("Pelvis", +21, 0, -5), L("Pelvis", 0.0, -0.02, -0.105)
    mv2_sp_r, mv2_ch_r = R("Spine", +11, 0, +4), R("Chest", +11, 0, +6)
    mv2_r = _solve_katana_arms_pose(
        arm, mv2_pel_r, mv2_pel_l, mv2_sp_r, mv2_ch_r,
        right_wrist_world=(-0.25, +0.08, 0.80),
        blade_dir_world=(-0.18, +0.81, -0.56),
        spine_up_hint=(-0.55, +0.45, +0.70),
        two_handed=False,
    )

    mv3_pel_r, mv3_pel_l = R("Pelvis", +19, 0, +4), L("Pelvis", 0.0, 0.0, -0.038)
    mv3_sp_r, mv3_ch_r = R("Spine", +10, 0, -4), R("Chest", +10, 0, -6)
    mv3_r = _solve_katana_arms_pose(
        arm, mv3_pel_r, mv3_pel_l, mv3_sp_r, mv3_ch_r,
        right_wrist_world=(-0.26, +0.11, 0.86),
        blade_dir_world=(-0.18, +0.85, -0.49),
        spine_up_hint=(-0.55, +0.40, +0.73),
        two_handed=False,
    )

    mv4_pel_r, mv4_pel_l = R("Pelvis", +18, 0, +10), L("Pelvis", 0.0, +0.01, +0.045)
    mv4_sp_r, mv4_ch_r = R("Spine", +9, 0, -8), R("Chest", +10, 0, -10)
    mv4_r = _solve_katana_arms_pose(
        arm, mv4_pel_r, mv4_pel_l, mv4_sp_r, mv4_ch_r,
        right_wrist_world=(-0.25, +0.05, 0.92),
        blade_dir_world=(-0.16, +0.80, -0.58),
        spine_up_hint=(-0.55, +0.46, +0.70),
        two_handed=False,
    )

    C.register_nla_clip(arm, "Move", 25, {
        "Pelvis": [
            (1, mv1_pel_r, mv1_pel_l),
            (7, mv2_pel_r, mv2_pel_l),
            (13, mv3_pel_r, mv3_pel_l),
            (19, mv4_pel_r, mv4_pel_l),
            (25, mv1_pel_r, mv1_pel_l),
        ],
        "Spine": [(1, mv1_sp_r), (7, mv2_sp_r), (13, mv3_sp_r), (19, mv4_sp_r), (25, mv1_sp_r)],
        "Chest": [(1, mv1_ch_r), (7, mv2_ch_r), (13, mv3_ch_r), (19, mv4_ch_r), (25, mv1_ch_r)],
        "Head": [
            (1, R("Head", -28, 0, -6)),
            (7, R("Head", -30, 0, -3)),
            (13, R("Head", -27, 0, +4)),
            (19, R("Head", -25, 0, +7)),
            (25, R("Head", -28, 0, -6)),
        ],
        "Sashimono": [
            (1, R("Sashimono", -14, -3, 0)),
            (7, R("Sashimono", -22, +2, 0)),
            (13, R("Sashimono", -16, +3, 0)),
            (19, R("Sashimono", -24, -2, 0)),
            (25, R("Sashimono", -14, -3, 0)),
        ],
        # True 4-stage sprint cycle:
        #   f1 CONTACT:    L leg extended forward (-48°, knee +20°), R leg extended back (+42°, knee +44°)
        #   f7 RECOIL:     L stance leg absorbing load (-26°, knee +48°), R trail leg folding (+10°, knee +74°)
        #   f13 PASSING:   L support leg planted under CoM (+6°, knee +20°), R recovery knee bent ~90° (-32°, knee +90°) passing under hips!
        #   f19 HIGH-POINT: L push-off leg driving back (+38°, knee +28°), R lead knee driving high forward (-56°, knee +62°)
        "L_Thigh": [
            (1, R("L_Thigh", -48, -4, 0)),
            (7, R("L_Thigh", -26, -4, 0)),
            (13, R("L_Thigh", +6, -3, 0)),
            (19, R("L_Thigh", +38, -4, 0)),
            (25, R("L_Thigh", -48, -4, 0)),
        ],
        "L_Calf": [
            (1, R("L_Calf", +20, 0, 0)),
            (7, R("L_Calf", +48, 0, 0)),
            (13, R("L_Calf", +20, 0, 0)),
            (19, R("L_Calf", +28, 0, 0)),
            (25, R("L_Calf", +20, 0, 0)),
        ],
        "R_Thigh": [
            (1, R("R_Thigh", +42, +4, 0)),
            (7, R("R_Thigh", +10, +4, 0)),
            (13, R("R_Thigh", -32, +4, 0)),
            (19, R("R_Thigh", -56, +4, 0)),
            (25, R("R_Thigh", +42, +4, 0)),
        ],
        "R_Calf": [
            (1, R("R_Calf", +44, 0, 0)),
            (7, R("R_Calf", +74, 0, 0)),
            (13, R("R_Calf", +90, 0, 0)),
            (19, R("R_Calf", +62, 0, 0)),
            (25, R("R_Calf", +44, 0, 0)),
        ],
        # Free Left Arm pumps cleanly in anti-phase to legs!
        "L_UpperArm": [
            (1, R("L_UpperArm", +36, -10, 0)),
            (7, R("L_UpperArm", -10, -8, 0)),
            (13, R("L_UpperArm", -42, -8, -6)),
            (19, R("L_UpperArm", -60, -8, -10)),
            (25, R("L_UpperArm", +36, -10, 0)),
        ],
        "L_ForeArm": [
            (1, R("L_ForeArm", -44, 0, 0)),
            (7, R("L_ForeArm", -58, 0, 0)),
            (13, R("L_ForeArm", -68, +8, 0)),
            (19, R("L_ForeArm", -72, +12, 0)),
            (25, R("L_ForeArm", -44, 0, 0)),
        ],
        "R_UpperArm": [
            (1, mv1_r["R_UpperArm"]),
            (7, mv2_r["R_UpperArm"]),
            (13, mv3_r["R_UpperArm"]),
            (19, mv4_r["R_UpperArm"]),
            (25, mv1_r["R_UpperArm"]),
        ],
        "R_ForeArm": [
            (1, mv1_r["R_ForeArm"]),
            (7, mv2_r["R_ForeArm"]),
            (13, mv3_r["R_ForeArm"]),
            (19, mv4_r["R_ForeArm"]),
            (25, mv1_r["R_ForeArm"]),
        ],
        "Weapon_R": [
            (1, mv1_r["Weapon_R"]),
            (7, mv2_r["Weapon_R"]),
            (13, mv3_r["Weapon_R"]),
            (19, mv4_r["Weapon_R"]),
            (25, mv1_r["Weapon_R"]),
        ],
    })

    # 3) ATTACK (21 frames -> sampled at f4 [WINDUP], f9 [STRIKE], f13 [RECOIL], f17 [RECOVERY]):
    #    Strong silhouette contrast between ATTACK 2 (tall mid-swing chest-height diagonal cleave at -33°)
    #    and ATTACK 3 (deep low Zanshin crouch: pelvis -0.27m, ~76° front knee bend, torso pitched low over
    #    front thigh, blade swept nearly horizontal close to the ground)!
    at1_pel_r, at1_pel_l = R("Pelvis", -4, 0, -14), L("Pelvis", 0.0, +0.02, +0.06)
    at1_sp_r, at1_ch_r = R("Spine", -5, 0, -6), R("Chest", -6, 0, -8)
    at1_arms = _solve_katana_arms_pose(
        arm, at1_pel_r, at1_pel_l, at1_sp_r, at1_ch_r,
        right_wrist_world=(-0.02, -0.10, 1.80),
        blade_dir_world=(+0.06, +0.92, +0.38),
        spine_up_hint=(-0.25, -0.35, +0.90),
        two_handed=True,
        r_pole=Vector((-0.34, -0.26, +0.05)),
        l_pole=Vector((+0.34, -0.26, +0.05)),
    )

    #    f9 ATTACK 2: Tall mid-swing diagonal strike (arms extended forward at chest/waist z=1.06m, blade -33°!)
    at2_pel_r, at2_pel_l = R("Pelvis", +8, 0, +10), L("Pelvis", 0.0, -0.05, -0.04)
    at2_sp_r, at2_ch_r = R("Spine", +6, 0, +8), R("Chest", +7, 0, +12)
    at2_arms = _solve_katana_arms_pose(
        arm, at2_pel_r, at2_pel_l, at2_sp_r, at2_ch_r,
        right_wrist_world=(-0.02, -0.50, 1.06),
        blade_dir_world=(+0.08, -0.83, -0.55),
        spine_up_hint=(-0.30, -0.45, +0.84),
        two_handed=True,
    )

    #    f13 ATTACK 3: Much deeper low Zanshin crouch (pelvis dz=-0.27m, ~76° front knee, low horizontal blade!)
    at3_pel_r, at3_pel_l = R("Pelvis", +23, 0, +22), L("Pelvis", 0.0, -0.14, -0.27)
    at3_sp_r, at3_ch_r = R("Spine", +13, 0, +10), R("Chest", +15, 0, +12)
    at3_arms = _solve_katana_arms_pose(
        arm, at3_pel_r, at3_pel_l, at3_sp_r, at3_ch_r,
        right_wrist_world=(+0.10, -0.45, 0.46),
        blade_dir_world=(+0.24, -0.97, -0.04),
        spine_up_hint=(-0.35, -0.08, +0.93),
        two_handed=True,
    )

    #    f17 ATTACK 4: Crisp snap-recovery back to upright Chūdan guard
    at4_pel_r, at4_pel_l = R("Pelvis", +6, 0, -6), L("Pelvis", 0.0, -0.02, -0.04)
    at4_sp_r, at4_ch_r = R("Spine", +4, 0, +4), R("Chest", +4, 0, +6)
    at4_arms = _solve_katana_arms_pose(
        arm, at4_pel_r, at4_pel_l, at4_sp_r, at4_ch_r,
        right_wrist_world=(-0.03, -0.35, 0.93),
        blade_dir_world=(+0.06, -0.77, +0.63),
        spine_up_hint=(-0.22, +0.58, +0.78),
        two_handed=True,
    )

    C.register_nla_clip(arm, "Attack", 21, {
        "Pelvis": [
            (1, id1_pel_r, id1_pel_l),
            (4, at1_pel_r, at1_pel_l),
            (9, at2_pel_r, at2_pel_l),
            (13, at3_pel_r, at3_pel_l),
            (17, at4_pel_r, at4_pel_l),
            (21, id1_pel_r, id1_pel_l),
        ],
        "Spine": [(1, id1_sp_r), (4, at1_sp_r), (9, at2_sp_r), (13, at3_sp_r), (17, at4_sp_r), (21, id1_sp_r)],
        "Chest": [(1, id1_ch_r), (4, at1_ch_r), (9, at2_ch_r), (13, at3_ch_r), (17, at4_ch_r), (21, id1_ch_r)],
        "Head": [
            (1, R("Head", -8, 0, 0)),
            (4, R("Head", +10, 0, +12)),
            (9, R("Head", -12, 0, -10)),
            (13, R("Head", -30, 0, -18)),
            (17, R("Head", -9, 0, 0)),
            (21, R("Head", -8, 0, 0)),
        ],
        "Sashimono": [
            (1, R("Sashimono", -6, 0, 0)),
            (4, R("Sashimono", -14, -4, 0)),
            (9, R("Sashimono", +6, +3, 0)),
            (13, R("Sashimono", -18, +6, 0)),
            (17, R("Sashimono", -6, 0, 0)),
            (21, R("Sashimono", -6, 0, 0)),
        ],
        "R_UpperArm": [
            (1, id1_arms["R_UpperArm"]), (4, at1_arms["R_UpperArm"]), (9, at2_arms["R_UpperArm"]),
            (13, at3_arms["R_UpperArm"]), (17, at4_arms["R_UpperArm"]), (21, id1_arms["R_UpperArm"]),
        ],
        "R_ForeArm": [
            (1, id1_arms["R_ForeArm"]), (4, at1_arms["R_ForeArm"]), (9, at2_arms["R_ForeArm"]),
            (13, at3_arms["R_ForeArm"]), (17, at4_arms["R_ForeArm"]), (21, id1_arms["R_ForeArm"]),
        ],
        "Weapon_R": [
            (1, id1_arms["Weapon_R"]), (4, at1_arms["Weapon_R"]), (9, at2_arms["Weapon_R"]),
            (13, at3_arms["Weapon_R"]), (17, at4_arms["Weapon_R"]), (21, id1_arms["Weapon_R"]),
        ],
        "L_UpperArm": [
            (1, id1_arms["L_UpperArm"]), (4, at1_arms["L_UpperArm"]), (9, at2_arms["L_UpperArm"]),
            (13, at3_arms["L_UpperArm"]), (17, at4_arms["L_UpperArm"]), (21, id1_arms["L_UpperArm"]),
        ],
        "L_ForeArm": [
            (1, id1_arms["L_ForeArm"]), (4, at1_arms["L_ForeArm"]), (9, at2_arms["L_ForeArm"]),
            (13, at3_arms["L_ForeArm"]), (17, at4_arms["L_ForeArm"]), (21, id1_arms["L_ForeArm"]),
        ],
        "L_Thigh": [
            (1, R("L_Thigh", -20, -10, +8)),
            (4, R("L_Thigh", -48, -6, 0)),
            (9, R("L_Thigh", -38, -8, -6)),
            (13, R("L_Thigh", -74, -10, -12)),
            (17, R("L_Thigh", -24, -10, +6)),
            (21, R("L_Thigh", -20, -10, +8)),
        ],
        "L_Calf": [
            (1, R("L_Calf", +20, 0, 0)),
            (4, R("L_Calf", +58, 0, 0)),
            (9, R("L_Calf", +34, 0, 0)),
            (13, R("L_Calf", +78, 0, 0)),
            (17, R("L_Calf", +24, 0, 0)),
            (21, R("L_Calf", +20, 0, 0)),
        ],
        "R_Thigh": [
            (1, R("R_Thigh", +4, +10, -10)),
            (4, R("R_Thigh", +24, +8, 0)),
            (9, R("R_Thigh", +28, +10, -10)),
            (13, R("R_Thigh", +20, +14, -16)),
            (17, R("R_Thigh", +6, +10, -10)),
            (21, R("R_Thigh", +4, +10, -10)),
        ],
        "R_Calf": [
            (1, R("R_Calf", +12, 0, 0)),
            (4, R("R_Calf", +22, 0, 0)),
            (9, R("R_Calf", +16, 0, 0)),
            (13, R("R_Calf", +58, 0, 0)),
            (17, R("R_Calf", +14, 0, 0)),
            (21, R("R_Calf", +12, 0, 0)),
        ],
    })

    # 4) DIE (25 frames -> sampled at f9 [DEATH 1 IMPACT] & f25 [DEATH 2 COLLAPSE]):
    #    - f9 DEATH 1: Controlled ~24° backward stagger, Sashimono locked cleanly to spine mount,
    #      Left arm lowered to natural backward stagger flail, Right arm + Katana flung outward front-right
    #      100% clear of body!
    #    - f25 DEATH 2: Full prone collapse with BOTH shins/feet dropped onto the ground plane!
    di1_pel_r, di1_pel_l = R("Pelvis", -12, +2, +6), L("Pelvis", 0.0, +0.07, -0.05)
    di1_sp_r, di1_ch_r = R("Spine", -8, 0, +3), R("Chest", -8, -2, +4)
    di1_r = _solve_katana_arms_pose(
        arm, di1_pel_r, di1_pel_l, di1_sp_r, di1_ch_r,
        right_wrist_world=(-0.18, -0.46, 1.12),
        blade_dir_world=(+0.02, -0.44, +0.90),
        spine_up_hint=(-0.70, +0.55, +0.35),
        two_handed=False,
        r_pole=Vector((-0.38, +0.16, -0.28)),
    )

    di2_pel_r, di2_pel_l = R("Pelvis", +84, +4, +6), L("Pelvis", 0.0, +0.26, -0.73)
    di2_sp_r, di2_ch_r = R("Spine", +2, 0, -3), R("Chest", +2, 0, -5)
    di2_r = _solve_katana_arms_pose(
        arm, di2_pel_r, di2_pel_l, di2_sp_r, di2_ch_r,
        right_wrist_world=(-0.26, -0.54, 0.07),
        blade_dir_world=(+0.24, -0.97, +0.02),
        spine_up_hint=(-0.20, -0.05, +0.98),
        two_handed=False,
        r_pole=Vector((-0.40, +0.10, +0.15)),
    )

    C.register_nla_clip(arm, "Die", 25, {
        "Pelvis": [
            (1, id1_pel_r, id1_pel_l),
            (9, di1_pel_r, di1_pel_l),
            (18, R("Pelvis", +56, +5, +8), L("Pelvis", 0.0, +0.18, -0.48)),
            (25, di2_pel_r, di2_pel_l),
        ],
        "Spine": [(1, id1_sp_r), (9, di1_sp_r), (25, di2_sp_r)],
        "Chest": [(1, id1_ch_r), (9, di1_ch_r), (25, di2_ch_r)],
        "Head": [
            (1, R("Head", -8, 0, 0)),
            (9, R("Head", -18, +6, -10)),
            (25, R("Head", -16, +10, +28)),
        ],
        "Sashimono": [
            (1, R("Sashimono", -6, 0, 0)),
            (9, R("Sashimono", +2, -2, 0)),         # locked cleanly to upper-spine mount!
            (25, R("Sashimono", -8, +26, -6)),      # resting low & naturally along collapsed back
        ],
        "R_UpperArm": [(1, id1_arms["R_UpperArm"]), (9, di1_r["R_UpperArm"]), (25, di2_r["R_UpperArm"])],
        "R_ForeArm": [(1, id1_arms["R_ForeArm"]), (9, di1_r["R_ForeArm"]), (25, di2_r["R_ForeArm"])],
        "Weapon_R": [(1, id1_arms["Weapon_R"]), (9, di1_r["Weapon_R"]), (25, di2_r["Weapon_R"])],
        "L_UpperArm": [
            (1, id1_arms["L_UpperArm"]),
            (9, R("L_UpperArm", -18, -34, +10)),    # natural chest-level backward stagger flail!
            (25, R("L_UpperArm", -76, -32, 0)),
        ],
        "L_ForeArm": [
            (1, id1_arms["L_ForeArm"]),
            (9, R("L_ForeArm", -28, +8, 0)),
            (25, R("L_ForeArm", -54, +16, 0)),
        ],
        # DEATH 2 legs: NO positive upward Calf bend into mid-air! Both legs lie collapsed on the ground plane!
        "L_Thigh": [
            (1, R("L_Thigh", -20, -10, +8)),
            (9, R("L_Thigh", -28, -10, 0)),
            (25, R("L_Thigh", -5, -14, +24)),
        ],
        "L_Calf": [
            (1, R("L_Calf", +20, 0, 0)),
            (9, R("L_Calf", +34, 0, 0)),
            (25, R("L_Calf", +2, 0, 0)),
        ],
        "R_Thigh": [
            (1, R("R_Thigh", +4, +10, -10)),
            (9, R("R_Thigh", +14, +10, 0)),
            (25, R("R_Thigh", -6, +18, -62)),       # rolled sideways so gentle knee bend lies flat on floor!
        ],
        "R_Calf": [
            (1, R("R_Calf", +12, 0, 0)),
            (9, R("R_Calf", +32, 0, 0)),
            (25, R("R_Calf", +16, 0, 0)),
        ],
    })

    # ------------------------------------------------------------------
    # 9. RENDER STUDIO EEVEE CONTACT SHEET & EXPORT/VERIFY BINARY .GLB
    # ------------------------------------------------------------------
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm, runner_mesh],
            title="SENGOKU KATANA SHOCK RAIDER (RUNNER) - RTS REFERENCE SHEET",
            subtitle="1592 IMJIN WAR HISTORICAL RTS / 3D MODEL & 12-POSE SKELETAL KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm, runner_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return audit


def _parse_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War Sengoku Katana Shock Raider (runner)")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "runner_round_2.glb"),
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "runner_round_2_compare.png"),
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_args()
    build_runner(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
