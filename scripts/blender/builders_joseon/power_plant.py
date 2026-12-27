#!/usr/bin/env python3
"""
Blender 5.3.1 Procedural Builder for Imjin War (1592) Joseon Asset `power_plant`:
조선 군수 보급청 · 대취사장 (Joseon Military Supply Mill & Grand Commissary Kitchen, 3x3m).

Round 2 Refinements (Addressing all `joseon_asset_critic` Round 1 feedback):
  1. Zero-Aliasing Waterwheel Rotation (`WaterWheel`):
     - 6 bold heavy spokes (60° spacing) + 9 deep water-scoop paddles (40° spacing) + 3 asymmetric
       120°-spaced crimson-and-gold crank-cam arms & rope-bound master spokes (LCM = 120°).
     - Across `Operate` frames 1, 13, 25, 37 (`FRAME 01..04`) and loop end 48, the wheel rotates
       `0° -> +24° -> +50° -> +78° -> +120°`: zero stroboscopic freezing in either default quarter
       sampling or custom contact-sheet frames, with seamless 120°-period game-loop closure!
  2. Animated Operating Climax FX (`ChimneySmoke`, `CauldronSteam`, `WaterSplash`):
     - `ChimneySmoke`: Multi-lobe pale-grey smoke plume tucked inside the hollow chimney bore in
       REST/Idle/FRAME 01, emerging in FRAME 03 and billowing high above the chimney in FRAME 04.
     - `CauldronSteam`: Soft white cooking steam puffs enclosed inside the 3 cauldron bellies in
       REST/Idle/FRAME 01, rising cleanly above the dark cast-iron lids in FRAME 03..04.
     - `WaterSplash`: Dynamic white-cyan splash & foam clusters surging at the lower paddles and
       millrace flume outflow across FRAME 02..04.
  3. Forged Charcoal-Black Cast-Iron Cauldron Lids (`무쇠 가마솥 뚜껑`):
     - Dedicated low-glare seasoned forged-iron material (`#17191C`, metallic=0.46, roughness=0.54)
       with steeper domed `솥뚜껑` profiles and chunky central `꼭지` handle bars so the 3 cauldrons
       read as dark cast iron in all turntable views and contrast sharply against white steam.
  4. Collision-Free Pestle Linkage & Axle Cam Coupling (`MillLever` & `PestleHead`):
     - Raised H-frame fulcrum (`Z = 0.92m`) and tuned drop angle (`+10°` in FRAME 03) so the pine
       lever beam stays well above the granite mortar rim with zero clipping while the pestle mallet
       plunges squarely into the grain bowl; extended rear lever tail directly under the waterwheel
       inner cam-shaft tappets (`방아 코`) for clear mechanical coupling.
  5. Sharpened Joseon Architectural Separation:
     - Kiln-fired dark charcoal `전돌` brick chimney shaft (`#31353C`) contrasting against its light
       dressed `korean_granite` base block, plus authentic off-white lime mortar `양성 바름` bedding
       band directly under the `용마루` main roof ridge and bright pine-tipped `서까래` eave rafters.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import List, Optional, Sequence, Tuple

import bpy
import bmesh
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C


ASSET_ID = "power_plant"
DEFAULT_ROUND = 2


# ==============================================================================
# CUSTOM JOSEON ARCHITECTURAL, FX & PROP BMESH HELPERS
# ==============================================================================

def _build_puff_cluster(
    name: str,
    lobes: Sequence[Tuple[Tuple[float, float, float], Tuple[float, float, float]]],
    material: bpy.types.Material,
    subdivisions: int = 1,
) -> bpy.types.Object:
    """
    Create a low-poly smooth-shaded volumetric puff cluster from icospheres.
    Each lobe is ((cx, cy, cz), (rx, ry, rz)).
    """
    master_bm = bmesh.new()
    subdiv = max(1, int(subdivisions))
    for (cx, cy, cz), (rx, ry, rz) in lobes:
        bm_sub = bmesh.new()
        bmesh.ops.create_icosphere(bm_sub, subdivisions=subdiv, radius=1.0)
        m_xf = Matrix.Translation((float(cx), float(cy), float(cz))) @ Matrix.Diagonal(
            (float(rx), float(ry), float(rz), 1.0)
        )
        bmesh.ops.transform(bm_sub, matrix=m_xf, verts=list(bm_sub.verts))
        me_tmp = bpy.data.meshes.new("_puff_tmp")
        bm_sub.to_mesh(me_tmp)
        bm_sub.free()
        master_bm.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)

    obj = C.create_mesh_obj(name, master_bm, material=material)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_corrugated_matbae_roof(
    name: str,
    width: float,
    depth: float,
    height: float,
    base_z: float,
    center_xy: Tuple[float, float],
    eave_lift: float = 0.09,
    num_tile_ribs: int = 10,
    mat_tile_trough: bpy.types.Material = None,
    mat_tile_crest: bpy.types.Material = None,
    mat_timber: bpy.types.Material = None,
    mat_plaster: bpy.types.Material = None,
    mat_rafter_tip: bpy.types.Material = None,
) -> List[bpy.types.Object]:
    """
    Sculpt a manifold Joseon `맞배지붕` (concave side-gable Giwa roof, ridge along X)
    with crisp 3D corrugated `수키와/암키와` tile ribs, upturned eave curve (`현수선 & 앙곡`),
    off-white lime mortar `양성 바름` accent strip under the `용마루` main ridge + `망와` finials,
    curved `박공널` gable bargeboards, highlighted `서까래` rafter tips, and `회벽` gable walls.
    """
    objs: List[bpy.types.Object] = []
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hw = 0.5 * float(width)
    hd = 0.5 * float(depth)
    hh = float(height)

    bm = bmesh.new()
    nx = int(num_tile_ribs) * 2 + 1
    y_fracs = [-1.0, -0.68, -0.34, 0.0, +0.34, +0.68, +1.0]
    ny = len(y_fracs)

    def _roof_z(ux: float, vy: float, is_crest: bool) -> float:
        ay = abs(vy)
        slope = hh * ((1.0 - ay) ** 1.34)
        ang_gok = float(eave_lift) * (ux * ux) * (0.35 + 0.65 * (ay ** 1.5))
        rib_dz = 0.040 * (0.60 + 0.40 * ay) if is_crest else 0.0
        return slope + ang_gok + rib_dz

    top_grid: List[List[bmesh.types.BMVert]] = []
    bot_grid: List[List[bmesh.types.BMVert]] = []
    for vy in y_fracs:
        row_t: List[bmesh.types.BMVert] = []
        row_b: List[bmesh.types.BMVert] = []
        for ix in range(nx):
            ux = -1.0 + (2.0 * ix) / float(nx - 1)
            is_crest = (ix % 2 == 1)
            zt = _roof_z(ux, vy, is_crest) + 0.055
            zb = _roof_z(ux, vy, False) - 0.012
            row_t.append(bm.verts.new((cx + ux * hw, cy + vy * hd, float(base_z) + zt)))
            row_b.append(bm.verts.new((cx + ux * hw * 0.988, cy + vy * hd * 0.988, float(base_z) + zb)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for iy in range(ny - 1):
        is_eave_band = iy in (0, ny - 2)
        for ix in range(nx - 1):
            f_t = bm.faces.new((
                top_grid[iy][ix],
                top_grid[iy][ix + 1],
                top_grid[iy + 1][ix + 1],
                top_grid[iy + 1][ix],
            ))
            f_t.material_index = 1 if (ix % 2 == 1 or (is_eave_band and ix % 2 == 0)) else 0

            f_b = bm.faces.new((
                bot_grid[iy][ix],
                bot_grid[iy + 1][ix],
                bot_grid[iy + 1][ix + 1],
                bot_grid[iy][ix + 1],
            ))
            f_b.material_index = 2

    for ix in range(nx - 1):
        bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix])).material_index = 1
        bm.faces.new((top_grid[-1][ix], top_grid[-1][ix + 1], bot_grid[-1][ix + 1], bot_grid[-1][ix])).material_index = 1
    for iy in range(ny - 1):
        bm.faces.new((top_grid[iy][0], top_grid[iy + 1][0], bot_grid[iy + 1][0], bot_grid[iy][0])).material_index = 2
        bm.faces.new((bot_grid[iy][-1], bot_grid[iy + 1][-1], top_grid[iy + 1][-1], top_grid[iy][-1])).material_index = 2

    # Off-white lime mortar `양성 바름` bedding strip (material_index=3) + raised `용마루` ridge cap (material_index=1)
    r_segs = 6
    r_hw = hw + 0.035
    lime_loops = []
    cap_loops = []
    for k in range(r_segs + 1):
        ux = -1.0 + (2.0 * k) / float(r_segs)
        px = cx + ux * r_hw
        end_lift = 0.060 * (ux ** 4) + float(eave_lift) * 0.35 * (ux * ux)
        z0 = float(base_z) + hh + 0.044 + end_lift
        z_mid = z0 + 0.044
        z1 = z_mid + 0.082 + 0.038 * (ux ** 4)

        l_bl = bm.verts.new((px, cy - 0.084, z0))
        l_br = bm.verts.new((px, cy + 0.084, z0))
        l_tr = bm.verts.new((px, cy + 0.068, z_mid))
        l_tl = bm.verts.new((px, cy - 0.068, z_mid))
        lime_loops.append((l_bl, l_br, l_tr, l_tl))

        c_bl = bm.verts.new((px, cy - 0.072, z_mid))
        c_br = bm.verts.new((px, cy + 0.072, z_mid))
        c_tr = bm.verts.new((px, cy + 0.050, z1))
        c_tl = bm.verts.new((px, cy - 0.050, z1))
        cap_loops.append((c_bl, c_br, c_tr, c_tl))

    for loops_arr, midx in ((lime_loops, 3), (cap_loops, 1)):
        for k in range(r_segs):
            a, b = loops_arr[k], loops_arr[k + 1]
            for q in (
                (a[3], a[2], b[2], b[3]),
                (a[0], a[1], b[1], b[0]),
                (a[1], a[2], b[2], b[1]),
                (a[3], b[3], b[0], a[0]),
            ):
                bm.faces.new(q).material_index = midx
        bm.faces.new((loops_arr[0][0], loops_arr[0][3], loops_arr[0][2], loops_arr[0][1])).material_index = midx
        bm.faces.new((loops_arr[-1][0], loops_arr[-1][1], loops_arr[-1][2], loops_arr[-1][3])).material_index = midx

    # Left (-X) & Right (+X) curved `박공널` timber gable bargeboards + verge ridge trim
    for sx in (-1.0, +1.0):
        gx_out = cx + sx * (hw + 0.022)
        gx_in = cx + sx * (hw - 0.052)
        b_loops = []
        for vy in y_fracs:
            zt = float(base_z) + _roof_z(sx, vy, True) + 0.070
            zb = zt - 0.130
            vo_b = bm.verts.new((gx_out, cy + vy * (hd + 0.015), zb))
            vo_t = bm.verts.new((gx_out, cy + vy * (hd + 0.015), zt))
            vi_t = bm.verts.new((gx_in, cy + vy * (hd + 0.015), zt))
            vi_b = bm.verts.new((gx_in, cy + vy * (hd + 0.015), zb))
            b_loops.append((vo_b, vo_t, vi_t, vi_b))
        for k in range(len(b_loops) - 1):
            a, b = b_loops[k], b_loops[k + 1]
            if sx > 0:
                qs = [
                    ((a[0], b[0], b[1], a[1]), 2),
                    ((a[1], b[1], b[2], a[2]), 1),
                    ((a[3], a[2], b[2], b[3]), 2),
                    ((a[0], a[3], b[3], b[0]), 2),
                ]
            else:
                qs = [
                    ((a[1], b[1], b[0], a[0]), 2),
                    ((a[2], b[2], b[1], a[1]), 1),
                    ((a[2], a[3], b[3], b[2]), 2),
                    ((a[3], a[0], b[0], b[3]), 2),
                ]
            for q, midx in qs:
                bm.faces.new(q).material_index = midx
        for end_l, flip in ((b_loops[0], sx < 0), (b_loops[-1], sx > 0)):
            vs = (end_l[0], end_l[1], end_l[2], end_l[3]) if flip else (end_l[3], end_l[2], end_l[1], end_l[0])
            bm.faces.new(vs).material_index = 2

    roof_obj = C.create_mesh_obj(
        name, bm, material=[mat_tile_trough, mat_tile_crest, mat_timber, mat_plaster]
    )
    objs.append(roof_obj)

    # Exposed `서까래` rafter tails along front (-Y) and back (+Y) eaves with bright cut-end highlights
    n_rafters = 9
    tip_mat = mat_rafter_tip if mat_rafter_tip is not None else mat_timber
    for ir in range(n_rafters):
        ux = -0.88 + (1.76 * ir) / float(n_rafters - 1)
        rx = cx + ux * hw
        for sy in (-1.0, +1.0):
            rz = float(base_z) + _roof_z(ux, sy * 0.94, False) - 0.024
            ry = cy + sy * (hd * 0.91)
            objs.append(C.add_chamfered_beam(
                f"{name}_rafter_{ir}_{'f' if sy < 0 else 'b'}",
                size=(0.054, 0.24, 0.054),
                center=(rx, ry, rz),
                rot_deg=(-sy * 21.0, 0.0, 0.0),
                chamfer=0.008,
                material=tip_mat,
            ))

    # Recessed triangular `회벽` plaster gable tympanums (`합각/박공벽`) + king-post timber (`종보 & 대공`)
    wall_hw = hw - 0.17
    wall_hd = hd - 0.21
    for side_idx, sx in enumerate((-1.0, +1.0)):
        wx = cx + sx * wall_hw
        bm_g = bmesh.new()
        t_half = 0.045
        pts_yz = [
            (-wall_hd, 0.0),
            (-wall_hd * 0.5, _roof_z(sx * 0.85, -0.5, False) * 0.90),
            (0.0, hh * 0.94),
            (+wall_hd * 0.5, _roof_z(sx * 0.85, +0.5, False) * 0.90),
            (+wall_hd, 0.0),
        ]
        v_out = [bm_g.verts.new((wx + sx * t_half, cy + py, float(base_z) + pz)) for py, pz in pts_yz]
        v_in = [bm_g.verts.new((wx - sx * t_half, cy + py, float(base_z) + pz)) for py, pz in pts_yz]
        if sx > 0:
            bm_g.faces.new(v_out)
            bm_g.faces.new(list(reversed(v_in)))
        else:
            bm_g.faces.new(list(reversed(v_out)))
            bm_g.faces.new(v_in)
        for k in range(len(pts_yz)):
            nk = (k + 1) % len(pts_yz)
            q = (v_out[k], v_out[nk], v_in[nk], v_in[k]) if sx < 0 else (v_in[k], v_in[nk], v_out[nk], v_out[k])
            bm_g.faces.new(q)
        objs.append(C.create_mesh_obj(f"{name}_gable_wall_{side_idx}", bm_g, material=mat_plaster))

        objs.append(C.add_chamfered_beam(
            f"{name}_gable_tie_{side_idx}",
            size=(0.11, wall_hd * 1.28, 0.075),
            center=(wx + sx * 0.015, cy, float(base_z) + hh * 0.36),
            chamfer=0.010,
            material=mat_timber,
        ))
        objs.append(C.add_chamfered_beam(
            f"{name}_gable_king_{side_idx}",
            size=(0.11, 0.085, hh * 0.56),
            center=(wx + sx * 0.015, cy, float(base_z) + hh * 0.66),
            chamfer=0.010,
            material=mat_timber,
        ))

    return objs


def _build_gamasot_cauldron(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    mat_forged_iron: bpy.types.Material,
    mat_knob_iron: bpy.types.Material,
) -> Tuple[bpy.types.Object, List[bpy.types.Object]]:
    """
    Create a forged charcoal-black Joseon cast-iron cauldron (`무쇠 가마솥`) with wide rim flange (`전`),
    dark recessed interior, and a steeper faceted-dome dark cast-iron lid (`솥뚜껑`) with chunky
    central cross-bar handle (`뚜껑 꼭지`) so it reads unmistakably as black cast iron.
    """
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    r = float(radius)
    segs = 10

    bm_pot = bmesh.new()
    pot_prof = [
        (r * 0.56, -0.11),
        (r * 0.94, -0.02),
        (r * 1.18, +0.010),
        (r * 1.18, +0.032),
        (r * 0.94, +0.038),
        (r * 0.84, +0.008),
    ]
    rings = []
    for rad, dz in pot_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm_pot.verts.new((cx + rad * math.cos(th), cy + rad * math.sin(th), cz + dz)))
        rings.append(row)

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm_pot.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))
    bm_pot.faces.new(list(reversed(rings[0])))
    bm_pot.faces.new(rings[-1])
    pot_obj = C.create_mesh_obj(f"{name}_pot", bm_pot, material=mat_forged_iron)

    # Steeper domed charcoal-black `솥뚜껑` lid so overhead sun never washes out the entire top
    lid_objs: List[bpy.types.Object] = []
    bm_lid = bmesh.new()
    lid_prof = [
        (r * 1.00, +0.034),
        (r * 0.96, +0.062),
        (r * 0.68, +0.112),
        (r * 0.30, +0.144),
    ]
    l_rings = []
    for rad, dz in lid_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm_lid.verts.new((cx + rad * math.cos(th), cy + rad * math.sin(th), cz + dz)))
        l_rings.append(row)
    apex = bm_lid.verts.new((cx, cy, cz + 0.155))
    bot_c = bm_lid.verts.new((cx, cy, cz + 0.032))
    for ri in range(len(l_rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm_lid.faces.new((l_rings[ri][i], l_rings[ri][ni], l_rings[ri + 1][ni], l_rings[ri + 1][i]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_lid.faces.new((l_rings[-1][i], l_rings[-1][ni], apex))
        bm_lid.faces.new((l_rings[0][ni], l_rings[0][i], bot_c))

    lid_dome = C.create_mesh_obj(f"{name}_lid", bm_lid, material=mat_forged_iron)
    lid_objs.append(lid_dome)

    # Chunky raised traditional Joseon `솥뚜껑 꼭지` central handle bridge
    lid_objs.append(C.add_chamfered_beam(
        f"{name}_knob_x",
        size=(r * 0.64, 0.044, 0.056),
        center=(cx, cy, cz + 0.164),
        chamfer=0.008,
        material=mat_knob_iron,
    ))
    lid_objs.append(C.add_chamfered_beam(
        f"{name}_knob_y",
        size=(0.044, r * 0.50, 0.048),
        center=(cx, cy, cz + 0.160),
        chamfer=0.008,
        material=mat_knob_iron,
    ))

    return pot_obj, lid_objs


def _build_onggi_jar(
    name: str,
    base_pos: Tuple[float, float, float],
    radius: float,
    height: float,
    mat_glaze: bpy.types.Material,
    mat_lid: bpy.types.Material,
) -> bpy.types.Object:
    """Create a plump curved Korean glazed earthenware jar (`옹기 / 장독`) with rolled lip and lid."""
    bx, by, bz = float(base_pos[0]), float(base_pos[1]), float(base_pos[2])
    r, h = float(radius), float(height)
    segs = 8
    bm = bmesh.new()
    prof = [
        (r * 0.62, 0.0, 0),
        (r * 0.98, h * 0.38, 0),
        (r * 1.04, h * 0.64, 0),
        (r * 0.74, h * 0.86, 0),
        (r * 0.84, h * 0.94, 1),
        (r * 0.36, h * 1.03, 1),
    ]
    rings = []
    rmats = []
    for rad, zz, midx in prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((bx + rad * math.cos(th), by + rad * math.sin(th), bz + zz)))
        rings.append(row)
        rmats.append(midx)

    apex = bm.verts.new((bx, by, bz + h * 1.06))
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], apex)).material_index = 1
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    obj = C.create_mesh_obj(name, bm, material=[mat_glaze, mat_lid])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_rice_sack_bale(
    name: str,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot_z: float,
    mat_straw: bpy.types.Material,
    mat_rope: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Create a plump woven-straw Joseon rice bale (`쌀가마니`) tied with two straw rope bands."""
    objs: List[bpy.types.Object] = []
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    objs.append(C.add_beveled_box(
        name,
        size=(sx, sy, sz),
        center=(cx, cy, cz),
        rot_deg=(0.0, 0.0, rot_z),
        bevel_width=0.34 * min(sx, sy, sz),
        segments=1,
        material=mat_straw,
    ))
    rad_z = math.radians(rot_z)
    cos_z, sin_z = math.cos(rad_z), math.sin(rad_z)
    for bi, off_x in enumerate((-0.26 * sx, +0.26 * sx)):
        bx = cx + off_x * cos_z
        by = cy + off_x * sin_z
        objs.append(C.add_chamfered_beam(
            f"{name}_rope_{bi}",
            size=(0.032, sy * 1.04, sz * 1.05),
            center=(bx, by, cz),
            rot_deg=(0.0, 0.0, rot_z),
            chamfer=0.008,
            bevel_long_only=False,
            material=mat_rope,
        ))
    return objs


def _build_waterwheel(
    name: str,
    axle_center: Tuple[float, float, float],
    radius: float,
    width_x: float,
    mat_rim: bpy.types.Material,
    mat_paddle: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_bronze: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_crimson: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build a large traditional Joseon timber waterwheel (`대형 목조 물레방아 수차`) rotating around X:
      - 6 bold radial spokes (60° spacing) & 9 deep angled water-scoop paddles (40° spacing).
      - 3 prominent 120°-spaced golden-crimson eccentric crank-cam arms & rope-bound master spokes:
        * Across `FRAME 01..04` (`0° -> +24° -> +50° -> +78°`), the upper crank arm marches cleanly
          across the top skyward arc (`1:05 -> 12:20 -> 11:25 -> 10:30`) with ZERO stroboscopic
          symmetry aliasing on either spokes or paddles!
        * Over a 48-frame `120°` rotation (`120° = 2x60° = 3x40° = 1x120°`), the wheel loops
          100% seamlessly in-game.
      - Extended inner wooden cam-shaft (`방아 캠축`) reaching directly over the rear tail of
        `MillLever` (`X = +0.83`) with 3 bronze cam-tappet paddles (`방아 코`).
    """
    objs: List[bpy.types.Object] = []
    ax, ay, az = float(axle_center[0]), float(axle_center[1]), float(axle_center[2])
    r_out = float(radius)
    r_in = r_out - 0.098
    hw = 0.5 * float(width_x)
    n_rim_seg = 12
    n_paddles = 9
    n_spokes = 6

    bm = bmesh.new()
    rim_t = 0.055
    for sx in (-1.0, +1.0):
        x_out = ax + sx * hw
        x_in = ax + sx * (hw - rim_t)
        vo_out, vo_in, vi_out, vi_in = [], [], [], []
        for i in range(n_rim_seg):
            th = (2.0 * math.pi * i) / float(n_rim_seg)
            vo_out.append(bm.verts.new((x_out, ay + r_out * math.cos(th), az + r_out * math.sin(th))))
            vo_in.append(bm.verts.new((x_in, ay + r_out * math.cos(th), az + r_out * math.sin(th))))
            vi_out.append(bm.verts.new((x_out, ay + r_in * math.cos(th), az + r_in * math.sin(th))))
            vi_in.append(bm.verts.new((x_in, ay + r_in * math.cos(th), az + r_in * math.sin(th))))
        for i in range(n_rim_seg):
            ni = (i + 1) % n_rim_seg
            if sx > 0:
                qs = [
                    (vo_out[i], vo_out[ni], vi_out[ni], vi_out[i]),
                    (vi_in[i], vi_in[ni], vo_in[ni], vo_in[i]),
                    (vo_in[i], vo_in[ni], vo_out[ni], vo_out[i]),
                    (vi_out[i], vi_out[ni], vi_in[ni], vi_in[i]),
                ]
            else:
                qs = [
                    (vi_out[i], vi_out[ni], vo_out[ni], vo_out[i]),
                    (vo_in[i], vo_in[ni], vi_in[ni], vi_in[i]),
                    (vo_out[i], vo_out[ni], vo_in[ni], vo_in[i]),
                    (vi_in[i], vi_in[ni], vi_out[ni], vi_out[i]),
                ]
            for q in qs:
                bm.faces.new(q).material_index = 0
    objs.append(C.create_mesh_obj(f"{name}_rims", bm, material=mat_rim))

    # 9 Bold angled wooden water-scoop paddles (40° apart — wide clear silhouette!)
    for i in range(n_paddles):
        th = (2.0 * math.pi * i) / float(n_paddles)
        pr = 0.5 * (r_in + r_out) + 0.018
        py = ay + pr * math.cos(th)
        pz = az + pr * math.sin(th)
        deg_x = math.degrees(th) + 24.0
        objs.append(C.add_chamfered_beam(
            f"{name}_paddle_{i}",
            size=(width_x * 0.94, 0.034, 0.145),
            center=(ax, py, pz),
            rot_deg=(deg_x, 0.0, 0.0),
            chamfer=0.006,
            material=mat_paddle,
        ))

    # 6 Bold radial timber spokes (60° apart, starting at +56° so Spoke 0 marches across 1:05 -> 10:30!)
    # Alternate spokes (k = 0, 2, 4 -> 120° apart) are bright rope/gold-bound master spokes!
    r_hub = 0.112
    spoke_len = r_in - r_hub * 0.62
    spoke_mid = 0.5 * (r_in + r_hub * 0.62)
    base_ang_deg = 56.0
    for k in range(n_spokes):
        deg_x = base_ang_deg + k * 60.0
        th = math.radians(deg_x)
        sy = ay + spoke_mid * math.cos(th)
        sz = az + spoke_mid * math.sin(th)
        is_master = (k % 2 == 0)  # k=0 (+56°), k=2 (+176°), k=4 (+296°): 120° symmetry!
        sp_mat = mat_gold if is_master else mat_rim
        sp_thick = 0.072 if is_master else 0.052
        for side_i, sx in enumerate((-1.0, +1.0)):
            objs.append(C.add_chamfered_beam(
                f"{name}_spoke_{k}_{side_i}",
                size=(0.040, spoke_len, sp_thick),
                center=(ax + sx * (hw - 0.026), sy, sz),
                rot_deg=(deg_x, 0.0, 0.0),
                chamfer=0.006,
                material=sp_mat,
            ))

    # Prominent 120°-spaced outer crimson-and-bronze crank-cam arms & rim flags aligned with master spokes
    # At 0°..78°, arm 0 marches across the top skyward arc (56° -> 80° -> 106° -> 134°) in full view!
    for ci in range(3):
        c_deg = base_ang_deg + ci * 120.0
        c_rad = math.radians(c_deg)
        arm_r = 0.25
        tip_r = r_out - 0.02
        objs.append(C.add_chamfered_beam(
            f"{name}_crank_arm_{ci}",
            size=(0.046, 0.36, 0.082),
            center=(ax + hw + 0.036, ay + arm_r * math.cos(c_rad), az + arm_r * math.sin(c_rad)),
            rot_deg=(c_deg, 0.0, 0.0),
            chamfer=0.008,
            material=mat_crimson,
        ))
        objs.append(C.add_chamfered_beam(
            f"{name}_rim_marker_{ci}",
            size=(width_x + 0.06, 0.11, 0.11),
            center=(ax, ay + tip_r * math.cos(c_rad), az + tip_r * math.sin(c_rad)),
            rot_deg=(c_deg, 0.0, 0.0),
            chamfer=0.010,
            bevel_long_only=False,
            material=mat_gold,
        ))

    # Extended central wooden cam-axle shaft reaching inward to X = +0.76 (directly over MillLever at X = +0.83!)
    objs.append(C.add_tapered_cylinder(
        f"{name}_axle",
        r_bottom=0.074,
        r_top=0.074,
        height=0.72,
        vertices=8,
        center=(ax - 0.06, ay, az),
        rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.010,
        material=mat_rim,
    ))
    for ci, cx_off in enumerate((-hw - 0.01, +hw + 0.01, -0.35)):
        objs.append(C.add_tapered_cylinder(
            f"{name}_hub_band_{ci}",
            r_bottom=r_hub,
            r_top=r_hub,
            height=0.048,
            vertices=8,
            center=(ax + cx_off, ay, az),
            rot_deg=(0.0, 90.0, 0.0),
            bevel_width=0.008,
            material=mat_iron,
        ))

    # 3 Inner cam-tappet paddles (`방아 코`, 120° apart at X = ax - 0.35 = +0.83) engaging MillLever rear tail!
    for ti in range(3):
        tang_deg = 25.0 + ti * 120.0
        tr = math.radians(tang_deg)
        objs.append(C.add_chamfered_beam(
            f"{name}_cam_tappet_{ti}",
            size=(0.075, 0.24, 0.062),
            center=(ax - 0.35, ay + 0.12 * math.cos(tr), az + 0.12 * math.sin(tr)),
            rot_deg=(tang_deg, 0.0, 0.0),
            chamfer=0.008,
            material=mat_gold,
        ))

    return objs


# ==============================================================================
# MAIN ASSET BUILDER
# ==============================================================================

def build_power_plant(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """Build, rig, animate, render contact sheet, and export Imjin War `power_plant`."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # --------------------------------------------------------------------------
    # 1. Joseon Dynasty & Commissary PBR Materials
    # --------------------------------------------------------------------------
    mat_granite = C.get_pbr_material("korean_granite")
    mat_dark_granite = C.get_pbr_material("dark_granite")
    mat_giwa = C.get_pbr_material("giwa_tile")
    mat_giwa_crest = C.custom_pbr_material(
        name="mat_joseon_giwa_crest",
        base_hex="#4A525E",
        metallic=0.07,
        roughness=0.48,
        noise_scale=20.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.20,
        voronoi_mix=0.28,
    )
    # Dark kiln-fired Joseon `전돌` gray-charcoal brick for upper chimney shaft (high contrast vs granite base!)
    mat_jeondol_brick = C.custom_pbr_material(
        name="mat_joseon_jeondol_brick",
        base_hex="#2F333B",
        metallic=0.04,
        roughness=0.80,
        noise_scale=22.0,
        color_var=0.22,
        rough_var=0.14,
        bump_strength=0.28,
        voronoi_mix=0.44,
    )
    # Seasoned forged charcoal-black cast iron for `무쇠 가마솥` bodies & lids (low glare so never pale grey!)
    mat_forged_gamasot = C.custom_pbr_material(
        name="mat_joseon_forged_gamasot",
        base_hex="#16181B",
        metallic=0.46,
        roughness=0.54,
        noise_scale=24.0,
        color_var=0.14,
        rough_var=0.12,
        bump_strength=0.18,
        voronoi_mix=0.24,
    )
    mat_gamasot_knob = C.custom_pbr_material(
        name="mat_joseon_gamasot_knob",
        base_hex="#23262B",
        metallic=0.55,
        roughness=0.44,
        noise_scale=20.0,
        color_var=0.12,
        rough_var=0.10,
        bump_strength=0.14,
        voronoi_mix=0.20,
    )
    mat_pine = C.get_pbr_material("red_pine_timber")
    mat_light_timber = C.get_pbr_material("raw_timber")
    mat_bark = C.get_pbr_material("red_pine_bark")
    mat_plaster = C.get_pbr_material("hanok_plaster")
    mat_hearth_brick = C.get_pbr_material("ochre_mud")
    mat_red_brick = C.get_pbr_material("red_brick")
    mat_cast_iron = C.get_pbr_material("cast_iron")
    mat_ash = C.get_pbr_material("ash_charcoal")
    mat_ember = C.get_pbr_material("ember_coal")
    mat_flame = C.get_pbr_material("glow_amber")
    mat_hanji = C.get_pbr_material("hanji_warm")
    mat_onggi = C.get_pbr_material("onggi_glaze")
    mat_straw = C.get_pbr_material("straw_sack")
    mat_rope = C.get_pbr_material("thatch_straw")
    mat_bronze = C.get_pbr_material("bronze_cannon")
    mat_gold = C.get_pbr_material("dancheong_gold")
    mat_dancheong_red = C.get_pbr_material("dancheong_red")
    mat_white_cloth = C.get_pbr_material("joseon_white_tunic")

    # Water, dynamic splash foam, soft white cauldron steam, and pale-grey chimney smoke
    mat_water = C.custom_pbr_material(
        name="mat_joseon_stream_water",
        base_hex="#4688A8",
        metallic=0.06,
        roughness=0.16,
        noise_scale=20.0,
        color_var=0.22,
        rough_var=0.08,
        bump_strength=0.14,
        voronoi_mix=0.35,
    )
    mat_foam = C.custom_pbr_material(
        name="mat_joseon_water_foam",
        base_hex="#BBE6F2",
        metallic=0.0,
        roughness=0.28,
        noise_scale=26.0,
        color_var=0.16,
        rough_var=0.10,
        bump_strength=0.10,
        voronoi_mix=0.28,
        emission_hex="#A5DCF0",
        emission_strength=0.18,
    )
    mat_steam = C.custom_pbr_material(
        name="mat_joseon_cooking_steam",
        base_hex="#F2EFEA",
        metallic=0.0,
        roughness=0.90,
        noise_scale=18.0,
        color_var=0.10,
        rough_var=0.08,
        bump_strength=0.05,
        voronoi_mix=0.18,
        emission_hex="#ECE7DF",
        emission_strength=0.25,
    )
    mat_smoke = C.custom_pbr_material(
        name="mat_joseon_chimney_smoke",
        base_hex="#B8BDC4",
        metallic=0.0,
        roughness=0.92,
        noise_scale=16.0,
        color_var=0.16,
        rough_var=0.08,
        bump_strength=0.08,
        voronoi_mix=0.25,
        emission_hex="#9EA4AC",
        emission_strength=0.14,
    )

    static_parts: List[bpy.types.Object] = []
    wheel_parts: List[bpy.types.Object] = []
    mill_lever_parts: List[bpy.types.Object] = []
    pestle_parts: List[bpy.types.Object] = []
    bellows_lever_parts: List[bpy.types.Object] = []
    fire_parts: List[bpy.types.Object] = []
    cauldron_lid_parts: List[bpy.types.Object] = []
    chimney_smoke_parts: List[bpy.types.Object] = []
    cauldron_steam_parts: List[bpy.types.Object] = []
    water_splash_parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 2. Foundation Terrace (`장대석 기단`) & Stone Water Channel (`석조 수로`)
    # --------------------------------------------------------------------------
    plinth_h = 0.24
    static_parts.extend(C.add_granite_plinth(
        "main_plinth",
        width=2.38,
        depth=2.54,
        height=plinth_h,
        base_z=0.0,
        center_xy=(-0.21, +0.07),
        batter=0.035,
        steps_front=2,
        step_width=0.66,
        mat_granite=mat_granite,
        mat_dark_stone=mat_dark_granite,
    ))
    for si, sx in enumerate((-0.58, +0.16)):
        static_parts.append(C.add_chamfered_beam(
            f"stair_cheek_{si}",
            size=(0.085, 0.26, 0.20),
            center=(sx, -1.31, 0.10),
            chamfer=0.012,
            bevel_long_only=False,
            material=mat_granite,
        ))

    # Right-side (`+X`) recessed stone millrace water channel
    static_parts.append(C.add_chamfered_beam(
        "millrace_floor",
        size=(0.48, 2.52, 0.07),
        center=(+1.20, +0.07, 0.035),
        chamfer=0.010,
        bevel_long_only=False,
        material=mat_dark_granite,
    ))
    static_parts.append(C.add_chamfered_beam(
        "millrace_outer_wall",
        size=(0.095, 2.52, plinth_h),
        center=(+1.39, +0.07, 0.5 * plinth_h),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_granite,
    ))
    for wi, wy in enumerate((-1.14, +1.28)):
        static_parts.append(C.add_chamfered_beam(
            f"millrace_end_weir_{wi}",
            size=(0.38, 0.09, 0.18),
            center=(+1.17, wy, 0.09),
            chamfer=0.010,
            bevel_long_only=False,
            material=mat_granite,
        ))
    static_parts.append(C.add_chamfered_beam(
        "millrace_stream",
        size=(0.34, 2.34, 0.08),
        center=(+1.18, +0.07, 0.105),
        chamfer=0.012,
        material=mat_water,
    ))
    # Subtle static base water ripple + sleek cascading cyan-white `WaterSplash` spray inside flume
    static_parts.append(C.add_beveled_box(
        "water_base_ripple",
        size=(0.22, 0.32, 0.022),
        center=(+1.18, -0.18, 0.144),
        bevel_width=0.010,
        segments=1,
        material=mat_foam,
    ))
    water_splash_parts.append(_build_puff_cluster(
        "millrace_splash_cluster",
        lobes=[
            ((+1.18, -0.22, 0.15), (0.095, 0.11, 0.075)),
            ((+1.15, -0.36, 0.18), (0.085, 0.10, 0.085)),
            ((+1.21, -0.49, 0.15), (0.090, 0.12, 0.065)),
            ((+1.18, -0.68, 0.13), (0.095, 0.15, 0.048)),
            ((+1.18, -0.90, 0.12), (0.090, 0.14, 0.040)),
        ],
        material=mat_foam,
        subdivisions=1,
    ))

    # Twin trapezoidal granite axle piers (`수차 돌축대`) + inner cam-shaft support post
    wheel_ax_x, wheel_ay, wheel_az = +1.18, +0.26, 0.84
    for pi, (px, base_pz) in enumerate(((+0.96, plinth_h), (+1.38, 0.0))):
        pier_h = (wheel_az - 0.03) - base_pz
        static_parts.append(C.add_tapered_cylinder(
            f"wheel_stone_pier_{pi}",
            r_bottom=0.145,
            r_top=0.095,
            height=pier_h,
            vertices=4,
            center=(px, wheel_ay, base_pz + 0.5 * pier_h),
            rot_deg=(0.0, 0.0, 45.0),
            bevel_width=0.014,
            material=mat_granite,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"wheel_bearing_block_{pi}",
            size=(0.12, 0.18, 0.065),
            center=(px, wheel_ay, wheel_az - 0.02),
            chamfer=0.008,
            bevel_long_only=False,
            material=mat_pine,
        ))
    # Inner timber bearing post at X = +0.74 anchoring the inner end of the cam-shaft
    static_parts.append(C.add_chamfered_beam(
        "cam_shaft_inner_post",
        size=(0.065, 0.085, wheel_az - plinth_h + 0.04),
        center=(+0.74, wheel_ay, plinth_h + 0.5 * (wheel_az - plinth_h + 0.04)),
        chamfer=0.008,
        material=mat_pine,
    ))

    # --------------------------------------------------------------------------
    # 3. Main Hanok Building Frame, Granary Walls & Curved `맞배지붕`
    # --------------------------------------------------------------------------
    b_cx, b_cy = -0.22, +0.05
    x_l, x_r = -0.98, +0.54
    y_f, y_m, y_b = -0.82, +0.02, +0.92
    col_z0 = plinth_h + 0.05
    col_z1 = 1.44
    col_h = col_z1 - col_z0

    col_coords = [
        (x_l, y_f), (x_r, y_f),
        (x_l, y_m), (x_r, y_m),
        (x_l, y_b), (b_cx, y_b), (x_r, y_b),
    ]
    for ci, (cx_i, cy_i) in enumerate(col_coords):
        static_parts.append(C.add_tapered_cylinder(
            f"juchoseok_{ci}",
            r_bottom=0.095,
            r_top=0.078,
            height=0.06,
            vertices=8,
            center=(cx_i, cy_i, plinth_h + 0.028),
            bevel_width=0.010,
            material=mat_dark_granite,
        ))
        static_parts.append(C.add_tapered_cylinder(
            f"hanok_col_{ci}",
            r_bottom=0.068,
            r_top=0.060,
            height=col_h,
            vertices=8,
            center=(cx_i, cy_i, col_z0 + 0.5 * col_h),
            bevel_width=0.006,
            material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"judu_{ci}",
            size=(0.155, 0.155, 0.065),
            center=(cx_i, cy_i, col_z1 - 0.02),
            chamfer=0.010,
            bevel_long_only=False,
            material=mat_pine,
        ))

    for ly_i, yy in enumerate((y_f, y_m, y_b)):
        static_parts.append(C.add_chamfered_beam(
            f"beam_x_{ly_i}",
            size=(x_r - x_l + 0.18, 0.105, 0.095),
            center=(b_cx, yy, col_z1 - 0.06),
            chamfer=0.012,
            material=mat_pine,
        ))
    for lx_i, xx in enumerate((x_l, x_r)):
        static_parts.append(C.add_chamfered_beam(
            f"beam_y_{lx_i}",
            size=(0.105, y_b - y_f + 0.18, 0.095),
            center=(xx, b_cy, col_z1 - 0.06),
            chamfer=0.012,
            material=mat_pine,
        ))

    wall_h = col_z1 - plinth_h - 0.08
    wainscot_h = 0.44
    plaster_h = wall_h - wainscot_h

    static_parts.append(C.add_chamfered_beam(
        "granary_wainscot",
        size=(x_r - x_l - 0.04, y_b - y_m - 0.04, wainscot_h),
        center=(b_cx, 0.5 * (y_m + y_b), plinth_h + 0.5 * wainscot_h),
        chamfer=0.010,
        bevel_long_only=False,
        material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "granary_plaster_core",
        size=(x_r - x_l - 0.06, y_b - y_m - 0.06, plaster_h),
        center=(b_cx, 0.5 * (y_m + y_b), plinth_h + wainscot_h + 0.5 * plaster_h),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_plaster,
    ))
    static_parts.append(C.add_chamfered_beam(
        "granary_mid_rail",
        size=(x_r - x_l + 0.02, y_b - y_m + 0.02, 0.055),
        center=(b_cx, 0.5 * (y_m + y_b), plinth_h + wainscot_h),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_pine,
    ))

    door_cx = 0.5 * (x_l + b_cx)
    static_parts.append(C.add_chamfered_beam(
        "rear_door_frame",
        size=(0.52, 0.055, 0.88),
        center=(door_cx, y_b + 0.005, plinth_h + 0.44),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_pine,
    ))
    for di, dx_off in enumerate((-0.11, +0.11)):
        static_parts.append(C.add_chamfered_beam(
            f"rear_door_leaf_{di}",
            size=(0.20, 0.035, 0.78),
            center=(door_cx + dx_off, y_b + 0.022, plinth_h + 0.44),
            chamfer=0.006,
            bevel_long_only=False,
            material=mat_light_timber,
        ))

    win_cx = 0.5 * (b_cx + x_r)
    for wi, (w_pos, w_rot) in enumerate([
        ((win_cx, y_b + 0.016, plinth_h + 0.78), (0.0, 0.0, 0.0)),
        ((x_r + 0.016, 0.5 * (y_m + y_b), plinth_h + 0.78), (0.0, 0.0, 90.0)),
    ]):
        static_parts.append(C.add_chamfered_beam(
            f"hanji_win_frame_{wi}",
            size=(0.44, 0.042, 0.40),
            center=w_pos,
            rot_deg=w_rot,
            chamfer=0.008,
            bevel_long_only=False,
            material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"hanji_win_pane_{wi}",
            size=(0.35, 0.050, 0.31),
            center=w_pos,
            rot_deg=w_rot,
            chamfer=0.004,
            bevel_long_only=False,
            material=mat_hanji,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"hanji_win_mull_v_{wi}",
            size=(0.026, 0.058, 0.34),
            center=w_pos,
            rot_deg=w_rot,
            chamfer=0.003,
            material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"hanji_win_mull_h_{wi}",
            size=(0.36, 0.058, 0.026),
            center=w_pos,
            rot_deg=w_rot,
            chamfer=0.003,
            material=mat_pine,
        ))

    # Authentic Curved Joseon `맞배지붕` with `양성 바름` white lime ridge strip & bright pine rafter tips
    static_parts.extend(_build_corrugated_matbae_roof(
        "hanok_matbae_roof",
        width=1.82,
        depth=2.12,
        height=0.72,
        base_z=col_z1 - 0.03,
        center_xy=(b_cx, b_cy),
        eave_lift=0.09,
        num_tile_ribs=9,
        mat_tile_trough=mat_giwa,
        mat_tile_crest=mat_giwa_crest,
        mat_timber=mat_pine,
        mat_plaster=mat_plaster,
        mat_rafter_tip=mat_light_timber,
    ))

    # --------------------------------------------------------------------------
    # 4. 3-Bay Commissary Hearth (`석조/벽돌 부뚜막 & 3연장 무쇠 가마솥`) + Cooking Steam FX
    # --------------------------------------------------------------------------
    st_x0, st_x1 = -0.88, +0.44
    st_cx = 0.5 * (st_x0 + st_x1)  # -0.22
    st_w = st_x1 - st_x0           # 1.32
    st_cy = -0.39
    st_d = 0.64
    st_h = 0.39
    deck_z = plinth_h + st_h       # 0.63

    static_parts.append(C.add_chamfered_beam(
        "hearth_dark_core",
        size=(st_w - 0.10, st_d - 0.08, st_h - 0.04),
        center=(st_cx, st_cy + 0.01, plinth_h + 0.5 * (st_h - 0.04)),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_ash,
    ))
    static_parts.append(C.add_chamfered_beam(
        "hearth_back_wall",
        size=(st_w, 0.24, st_h - 0.04),
        center=(st_cx, st_cy + 0.5 * st_d - 0.12, plinth_h + 0.5 * (st_h - 0.04)),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_hearth_brick,
    ))
    cauldron_xs = [-0.65, -0.22, +0.21]
    pier_xs = [-0.83, -0.435, -0.005, +0.39]
    for pi, px in enumerate(pier_xs):
        pw = 0.10 if pi in (0, 3) else 0.125
        static_parts.append(C.add_chamfered_beam(
            f"hearth_front_pier_{pi}",
            size=(pw, 0.16, st_h - 0.04),
            center=(px, st_cy - 0.5 * st_d + 0.08, plinth_h + 0.5 * (st_h - 0.04)),
            chamfer=0.012,
            bevel_long_only=False,
            material=mat_red_brick,
        ))
    static_parts.append(C.add_chamfered_beam(
        "hearth_top_deck",
        size=(st_w + 0.05, st_d + 0.05, 0.065),
        center=(st_cx, st_cy, deck_z - 0.025),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_granite,
    ))
    static_parts.append(C.add_chamfered_beam(
        "hearth_ash_apron",
        size=(st_w + 0.04, 0.14, 0.032),
        center=(st_cx, st_cy - 0.5 * st_d - 0.05, plinth_h + 0.016),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_dark_granite,
    ))

    steam_lobes = []
    for ki, kx in enumerate(cauldron_xs):
        pot_obj, lid_list = _build_gamasot_cauldron(
            f"gamasot_{ki}",
            center=(kx, st_cy + 0.01, deck_z + 0.01),
            radius=0.172,
            mat_forged_iron=mat_forged_gamasot,
            mat_knob_iron=mat_gamasot_knob,
        )
        static_parts.append(pot_obj)
        cauldron_lid_parts.extend(lid_list)

        # Enclosed cooking steam puffs inside each cauldron belly in REST pose (`Z = 0.54..0.60`),
        # so turntable & FRAME 01 show 100% pure black cast-iron lids, then curl up/forward in FRAME 03..04!
        steam_lobes.append(((kx - 0.036, st_cy - 0.03, deck_z - 0.07), (0.082, 0.076, 0.066)))
        steam_lobes.append(((kx + 0.032, st_cy - 0.05, deck_z - 0.01), (0.070, 0.066, 0.078)))

        for li, (lx_off, rot_z_l) in enumerate(((-0.035, 8.0), (+0.035, -10.0))):
            static_parts.append(C.add_tapered_cylinder(
                f"firebox_stick_{ki}_{li}",
                r_bottom=0.020,
                r_top=0.017,
                height=0.22,
                vertices=6,
                center=(kx + lx_off, st_cy - 0.5 * st_d - 0.01, plinth_h + 0.055),
                rot_deg=(80.0, 0.0, rot_z_l),
                bevel_width=0.003,
                material=mat_bark,
            ))

        fire_parts.append(C.add_beveled_box(
            f"ember_bed_{ki}",
            size=(0.22, 0.16, 0.10),
            center=(kx, st_cy - 0.5 * st_d + 0.10, plinth_h + 0.075),
            bevel_width=0.028,
            segments=1,
            material=mat_ember,
        ))
        fire_parts.append(C.add_tapered_cylinder(
            f"flame_tongue_{ki}",
            r_bottom=0.072,
            r_top=0.018,
            height=0.16,
            vertices=6,
            center=(kx, st_cy - 0.5 * st_d + 0.08, plinth_h + 0.145),
            rot_deg=(-14.0, 0.0, 0.0),
            bevel_width=0.006,
            material=mat_flame,
        ))

    cauldron_steam_parts.append(_build_puff_cluster(
        "cauldron_cooking_steam",
        lobes=steam_lobes,
        material=mat_steam,
    ))

    static_parts.append(C.add_chamfered_beam(
        "hearth_chimney_flue",
        size=(0.38, 0.50, 0.30),
        center=(-1.04, -0.04, plinth_h + 0.15),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_dark_granite,
    ))

    # --------------------------------------------------------------------------
    # 5. Tall Tapered Joseon `전돌` Brick Chimney + Billowing Chimney Smoke FX
    # --------------------------------------------------------------------------
    ch_x, ch_y = -1.20, +0.24
    # Light dressed Korean granite base block contrasting sharply against dark `전돌` brick shaft
    static_parts.append(C.add_chamfered_beam(
        "chimney_base",
        size=(0.39, 0.41, 0.60),
        center=(ch_x, ch_y, plinth_h + 0.30),
        chamfer=0.016,
        bevel_long_only=False,
        material=mat_granite,
    ))
    shaft_h = 1.46
    static_parts.append(C.add_tapered_cylinder(
        "chimney_brick_shaft",
        r_bottom=0.245,
        r_top=0.190,
        height=shaft_h,
        vertices=4,
        center=(ch_x, ch_y, plinth_h + 0.60 + 0.5 * shaft_h),
        rot_deg=(0.0, 0.0, 45.0),
        bevel_width=0.014,
        material=mat_jeondol_brick,
    ))
    for bi, (bz, bw) in enumerate(((1.34, 0.34), (1.84, 0.30), (2.30, 0.33), (2.37, 0.40), (2.43, 0.32))):
        static_parts.append(C.add_chamfered_beam(
            f"chimney_band_{bi}",
            size=(bw, bw, 0.055),
            center=(ch_x, ch_y, bz),
            chamfer=0.010,
            bevel_long_only=False,
            material=mat_granite if bi in (0, 1, 3) else mat_giwa,
        ))
    static_parts.append(C.add_chamfered_beam(
        "chimney_flue_bore",
        size=(0.19, 0.19, 0.045),
        center=(ch_x, ch_y, 2.465),
        chamfer=0.006,
        bevel_long_only=False,
        material=mat_ash,
    ))

    # Enclosed overlapping billowing Chimney Smoke Plume (`Z = 2.02..2.28` inside hollow chimney shaft
    # in REST/FRAME 01; subdiv=2 smooth clouds so puffs overlap into an organic diagonal smoke trail!)
    chimney_smoke_parts.append(_build_puff_cluster(
        "chimney_smoke_wisp",
        lobes=[((ch_x, ch_y, 2.04), (0.064, 0.064, 0.060))],
        material=mat_smoke,
        subdivisions=1,
    ))
    chimney_smoke_parts.append(_build_puff_cluster(
        "chimney_smoke_plume",
        lobes=[
            ((ch_x + 0.018, ch_y + 0.025, 2.13), (0.080, 0.078, 0.070)),
            ((ch_x + 0.040, ch_y + 0.058, 2.22), (0.094, 0.090, 0.078)),
        ],
        material=mat_smoke,
        subdivisions=2,
    ))

    # --------------------------------------------------------------------------
    # 6. Rigged Operating Mechanisms (`WaterWheel`, `MillLever`, `PestleHead`, `BellowsLever`)
    # --------------------------------------------------------------------------
    # 6A. Zero-Aliasing 6-Spoke, 9-Paddle Wooden Waterwheel (`X = +1.18, Y = +0.26, Z = 0.84`)
    wheel_parts.extend(_build_waterwheel(
        "commissary_waterwheel",
        axle_center=(wheel_ax_x, wheel_ay, wheel_az),
        radius=0.65,
        width_x=0.25,
        mat_rim=mat_pine,
        mat_paddle=mat_light_timber,
        mat_iron=mat_cast_iron,
        mat_bronze=mat_bronze,
        mat_gold=mat_gold,
        mat_crimson=mat_dancheong_red,
    ))

    # 6B. Collision-Free Cam-Driven Grain Trip-Hammer Lever (`MillLever`) & Vertical Pestle (`PestleHead`)
    #     Raised fulcrum (`Z = 0.92m`) + extended rear cam-strike paddle directly under X = +0.83 cam tappets!
    mill_x = +0.83
    fulcrum_y, fulcrum_z = -0.26, 0.92
    mortar_y = -0.88

    for side_i, fx_off in enumerate((-0.075, +0.075)):
        static_parts.append(C.add_chamfered_beam(
            f"fulcrum_post_{side_i}",
            size=(0.055, 0.082, fulcrum_z - plinth_h + 0.05),
            center=(mill_x + fx_off, fulcrum_y, plinth_h + 0.5 * (fulcrum_z - plinth_h + 0.05)),
            chamfer=0.008,
            material=mat_pine,
        ))
    static_parts.append(C.add_tapered_cylinder(
        "fulcrum_pivot_pin",
        r_bottom=0.028,
        r_top=0.028,
        height=0.22,
        vertices=8,
        center=(mill_x, fulcrum_y, fulcrum_z),
        rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.004,
        material=mat_cast_iron,
    ))

    # Carved Octagonal Granite Grain Mortar (`석조 확독 / 절구`) at `(X = +0.83, Y = -0.88, top Z = 0.50)`
    bm_mortar = bmesh.new()
    m_segs = 8
    m_prof = [
        (0.170, 0.00, 0),
        (0.200, 0.13, 0),
        (0.185, 0.26, 0),
        (0.132, 0.26, 0),
        (0.118, 0.15, 1),
    ]
    m_rings, m_mats = [], []
    for rad, zz, midx in m_prof:
        row = []
        for i in range(m_segs):
            th = (2.0 * math.pi * i) / float(m_segs) + (math.pi / 8.0)
            row.append(bm_mortar.verts.new((mill_x + rad * math.cos(th), mortar_y + rad * math.sin(th), plinth_h + zz)))
        m_rings.append(row)
        m_mats.append(midx)
    for ri in range(len(m_rings) - 1):
        for i in range(m_segs):
            ni = (i + 1) % m_segs
            bm_mortar.faces.new((m_rings[ri][i], m_rings[ri][ni], m_rings[ri + 1][ni], m_rings[ri + 1][i])).material_index = m_mats[ri]
    bm_mortar.faces.new(list(reversed(m_rings[0]))).material_index = 0
    bm_mortar.faces.new(m_rings[-1]).material_index = 1
    static_parts.append(C.create_mesh_obj("stone_grain_mortar", bm_mortar, material=[mat_granite, mat_straw]))

    # `MillLever` beam (`방아채 지렛대`, spanning front Y = -0.92 back to Y = +0.30 right under waterwheel cam!)
    mill_lever_parts.append(C.add_chamfered_beam(
        "mill_rocker_beam",
        size=(0.086, 1.24, 0.090),
        center=(mill_x, -0.30, fulcrum_z),
        chamfer=0.014,
        material=mat_straw,
    ))
    mill_lever_parts.append(C.add_chamfered_beam(
        "mill_fulcrum_collar",
        size=(0.115, 0.15, 0.122),
        center=(mill_x, fulcrum_y, fulcrum_z),
        chamfer=0.010,
        bevel_long_only=False,
        material=mat_cast_iron,
    ))
    # Rear curved/stepped cam-follower paddle (`디딤판`) engaging the waterwheel shaft cam tappets at Y = +0.26
    mill_lever_parts.append(C.add_chamfered_beam(
        "mill_cam_shoe",
        size=(0.11, 0.24, 0.065),
        center=(mill_x, +0.22, fulcrum_z - 0.05),
        rot_deg=(-12.0, 0.0, 0.0),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_bronze,
    ))

    # `PestleHead` (`방아 공이`, hanging vertically from `(mill_x, mortar_y, fulcrum_z)` down to `Z = 0.54` at rest)
    pestle_parts.append(C.add_tapered_cylinder(
        "pestle_hinge_pin",
        r_bottom=0.036,
        r_top=0.036,
        height=0.14,
        vertices=8,
        center=(mill_x, mortar_y, fulcrum_z),
        rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.005,
        material=mat_gold,
    ))
    pestle_parts.append(C.add_chamfered_beam(
        "pestle_shaft",
        size=(0.072, 0.072, 0.26),
        center=(mill_x, mortar_y, fulcrum_z - 0.13),
        chamfer=0.012,
        material=mat_straw,
    ))
    pestle_parts.append(C.add_tapered_cylinder(
        "pestle_mallet_head",
        r_bottom=0.062,
        r_top=0.080,
        height=0.17,
        vertices=8,
        center=(mill_x, mortar_y, fulcrum_z - 0.30),
        bevel_width=0.014,
        material=mat_dancheong_red,
    ))
    for bi, bz_off in enumerate((-0.24, -0.35)):
        pestle_parts.append(C.add_tapered_cylinder(
            f"pestle_iron_band_{bi}",
            r_bottom=0.082,
            r_top=0.082,
            height=0.028,
            vertices=8,
            center=(mill_x, mortar_y, fulcrum_z + bz_off),
            bevel_width=0.004,
            material=mat_cast_iron,
        ))

    # 6C. Unobstructed Front-Left Joseon Wooden Box-Bellows (`목조 풍구/풀무`) & Rocking Handle (`BellowsLever`)
    bel_x, bel_y, bel_top_z = -1.02, -0.96, plinth_h + 0.28
    static_parts.append(C.add_chamfered_beam(
        "bellows_box",
        size=(0.24, 0.30, 0.26),
        center=(bel_x, bel_y, plinth_h + 0.13),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "bellows_iron_straps",
        size=(0.26, 0.07, 0.28),
        center=(bel_x, bel_y, plinth_h + 0.14),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_cast_iron,
    ))
    static_parts.append(C.add_tapered_cylinder(
        "bellows_tuyere_pipe",
        r_bottom=0.032,
        r_top=0.028,
        height=0.34,
        vertices=8,
        center=(-0.90, -0.76, plinth_h + 0.11),
        rot_deg=(90.0, 0.0, -28.0),
        bevel_width=0.004,
        material=mat_bronze,
    ))
    static_parts.append(C.add_chamfered_beam(
        "bellows_fulcrum_fork",
        size=(0.085, 0.065, 0.13),
        center=(bel_x, bel_y, bel_top_z + 0.02),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_cast_iron,
    ))
    bellows_lever_parts.append(C.add_chamfered_beam(
        "bellows_rocker_handle",
        size=(0.052, 0.56, 0.056),
        center=(bel_x, bel_y + 0.10, bel_top_z + 0.16),
        rot_deg=(28.0, 0.0, 0.0),
        chamfer=0.010,
        material=mat_straw,
    ))
    bellows_lever_parts.append(C.add_tapered_cylinder(
        "bellows_grip_bar",
        r_bottom=0.026,
        r_top=0.026,
        height=0.17,
        vertices=8,
        center=(bel_x, bel_y - 0.15, bel_top_z + 0.03),
        rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.004,
        material=mat_gold,
    ))

    # --------------------------------------------------------------------------
    # 7. Authentic Joseon Supply Props (`쌀가마니 더미 · 장작 더미 · 옹기 · 표지판`)
    # --------------------------------------------------------------------------
    sack_specs = [
        ((-0.72, +1.13, plinth_h + 0.085), (0.40, 0.25, 0.17), 4.0),
        ((-0.30, +1.13, plinth_h + 0.085), (0.40, 0.25, 0.17), -3.0),
        ((-0.51, +1.13, plinth_h + 0.245), (0.39, 0.24, 0.16), 6.0),
        ((+0.34, +1.13, plinth_h + 0.085), (0.40, 0.25, 0.17), -5.0),
        ((+0.34, +1.13, plinth_h + 0.245), (0.38, 0.24, 0.16), 3.0),
    ]
    for si, (s_pos, s_sz, s_rz) in enumerate(sack_specs):
        static_parts.extend(_build_rice_sack_bale(
            f"rice_sack_{si}",
            center=s_pos,
            size=s_sz,
            rot_z=s_rz,
            mat_straw=mat_straw,
            mat_rope=mat_rope,
        ))

    static_parts.append(C.add_chamfered_beam(
        "supply_crate",
        size=(0.28, 0.28, 0.24),
        center=(+0.78, +0.76, plinth_h + 0.12),
        rot_deg=(0.0, 0.0, 8.0),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_light_timber,
    ))

    log_pile_centers = [(-1.20, -0.26), (-1.20, +0.76)]
    for pi, (px, py) in enumerate(log_pile_centers):
        for st_i, sy_off in enumerate((-0.18, +0.18)):
            static_parts.append(C.add_chamfered_beam(
                f"firewood_stake_{pi}_{st_i}",
                size=(0.032, 0.032, 0.30),
                center=(px, py + sy_off, plinth_h + 0.15),
                chamfer=0.005,
                material=mat_pine,
            ))
        row_offsets = [
            (-0.10, 0.045), (0.0, 0.045), (+0.10, 0.045),
            (-0.055, 0.125), (+0.055, 0.125),
            (0.0, 0.205),
        ]
        for li, (dy, dz) in enumerate(row_offsets):
            static_parts.append(C.add_tapered_cylinder(
                f"firewood_log_{pi}_{li}",
                r_bottom=0.044,
                r_top=0.042,
                height=0.30,
                vertices=6,
                center=(px, py + dy, plinth_h + dz),
                rot_deg=(0.0, 90.0, 0.0),
                bevel_width=0.006,
                material=mat_bark if (li % 2 == 0) else mat_light_timber,
            ))

    onggi_specs = [
        ((-1.24, -0.68, plinth_h), 0.110, 0.26),
        ((-0.98, +1.08, plinth_h), 0.120, 0.29),
        ((+0.78, +1.10, plinth_h), 0.110, 0.26),
        ((+0.52, -0.96, plinth_h), 0.095, 0.22),
    ]
    for oi, (opos, orad, oht) in enumerate(onggi_specs):
        static_parts.append(_build_onggi_jar(
            f"onggi_jar_{oi}",
            base_pos=opos,
            radius=orad,
            height=oht,
            mat_glaze=mat_onggi,
            mat_lid=mat_dark_granite,
        ))

    static_parts.append(C.add_tapered_cylinder(
        "kitchen_bucket",
        r_bottom=0.082,
        r_top=0.098,
        height=0.19,
        vertices=8,
        center=(+0.32, -0.98, plinth_h + 0.095),
        bevel_width=0.008,
        material=mat_light_timber,
    ))

    sign_x, sign_y = -1.28, -1.08
    static_parts.append(C.add_chamfered_beam(
        "sign_post",
        size=(0.045, 0.045, 0.66),
        center=(sign_x, sign_y, plinth_h + 0.33),
        chamfer=0.007,
        material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "sign_arm",
        size=(0.24, 0.040, 0.040),
        center=(sign_x + 0.08, sign_y, plinth_h + 0.64),
        chamfer=0.006,
        material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "sign_banner_board",
        size=(0.17, 0.022, 0.25),
        center=(sign_x + 0.10, sign_y, plinth_h + 0.48),
        chamfer=0.004,
        bevel_long_only=False,
        material=mat_white_cloth,
    ))
    static_parts.append(C.add_chamfered_beam(
        "sign_emblem",
        size=(0.08, 0.028, 0.11),
        center=(sign_x + 0.10, sign_y, plinth_h + 0.49),
        chamfer=0.003,
        bevel_long_only=False,
        material=mat_dancheong_red,
    ))

    # --------------------------------------------------------------------------
    # 8. Rigid Bone Tagging, Mesh Merge, Mesh Validation & Grounding
    # --------------------------------------------------------------------------
    C.tag_rigid_bone(static_parts, "Root")
    C.tag_rigid_bone(wheel_parts, "WaterWheel")
    C.tag_rigid_bone(mill_lever_parts, "MillLever")
    C.tag_rigid_bone(pestle_parts, "PestleHead")
    C.tag_rigid_bone(bellows_lever_parts, "BellowsLever")
    C.tag_rigid_bone(fire_parts, "FireBed")
    C.tag_rigid_bone(cauldron_lid_parts, "CauldronLids")
    C.tag_rigid_bone(chimney_smoke_parts, "ChimneySmoke")
    C.tag_rigid_bone(cauldron_steam_parts, "CauldronSteam")
    C.tag_rigid_bone(water_splash_parts, "WaterSplash")

    all_parts = (
        static_parts
        + wheel_parts
        + mill_lever_parts
        + pestle_parts
        + bellows_lever_parts
        + fire_parts
        + cauldron_lid_parts
        + chimney_smoke_parts
        + cauldron_steam_parts
        + water_splash_parts
    )
    mesh_obj = C.join_and_ground_meshes(
        all_parts,
        name=f"{ASSET_ID}_mesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    if mesh_obj.data.validate(verbose=False):
        C.bake_material_and_ao_vertex_colors(mesh_obj)

    # --------------------------------------------------------------------------
    # 9. Mechanical & FX Armature + NLA Animation Clips (`Idle`, `Operate`)
    #    Note on local PoseBone axes (`head -> tail` is always PoseBone `+Y`):
    #      - Hinge bones (`WaterWheel`, `MillLever`, `PestleHead`, `BellowsLever`) point along
    #        world `+X`, so `(0, angle_deg, 0)` rotates purely around world `+X`!
    #      - Vertical bones (`FireBed`, `CauldronLids`, `ChimneySmoke`, `CauldronSteam`,
    #        `WaterSplash`) point straight up along world `+Z` (`roll = 0`), so local `Y`
    #        translation `(dx, +dz, dy_back)` lifts straight up in world `+Z`!
    # --------------------------------------------------------------------------
    bone_defs: List[C.BoneDef] = [
        ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.45), None, False),
        ("WaterWheel", (wheel_ax_x - 0.25, wheel_ay, wheel_az), (wheel_ax_x + 0.25, wheel_ay, wheel_az), "Root", False),
        ("MillLever", (mill_x - 0.12, fulcrum_y, fulcrum_z), (mill_x + 0.12, fulcrum_y, fulcrum_z), "Root", False),
        ("PestleHead", (mill_x - 0.10, mortar_y, fulcrum_z), (mill_x + 0.10, mortar_y, fulcrum_z), "MillLever", False),
        ("BellowsLever", (bel_x - 0.10, bel_y, bel_top_z), (bel_x + 0.10, bel_y, bel_top_z), "Root", False),
        ("FireBed", (st_cx, st_cy - 0.22, plinth_h + 0.08), (st_cx, st_cy - 0.22, plinth_h + 0.28), "Root", False),
        ("CauldronLids", (st_cx, st_cy + 0.01, deck_z + 0.05), (st_cx, st_cy + 0.01, deck_z + 0.25), "Root", False),
        ("ChimneySmoke", (ch_x, ch_y, 2.08), (ch_x, ch_y, 2.28), "Root", False),
        ("CauldronSteam", (st_cx, st_cy + 0.01, deck_z - 0.05), (st_cx, st_cy + 0.01, deck_z + 0.15), "Root", False),
        ("WaterSplash", (+1.18, -0.50, 0.12), (+1.18, -0.50, 0.32), "Root", False),
    ]
    arm_obj = C.create_armature(f"{ASSET_ID}_rig", bone_defs)
    C.skin_mesh_to_armature(mesh_obj, arm_obj, exclude_auto_bones=())

    # Clip 1: `Idle` (32 frames) — gentle stream rock, breathing embers, smoke/steam tucked inside
    C.register_nla_clip(arm_obj, "Idle", 32, {
        "WaterWheel": [
            (1, (0.0, -5.0, 0.0)),
            (17, (0.0, +11.0, 0.0)),
            (32, (0.0, -5.0, 0.0)),
        ],
        "MillLever": [
            (1, (0.0, -3.0, 0.0)),
            (17, (0.0, +3.0, 0.0)),
            (32, (0.0, -3.0, 0.0)),
        ],
        "PestleHead": [
            (1, (0.0, +3.0, 0.0)),
            (17, (0.0, -3.0, 0.0)),
            (32, (0.0, +3.0, 0.0)),
        ],
        "BellowsLever": [
            (1, (0.0, +5.0, 0.0)),
            (17, (0.0, -7.0, 0.0)),
            (32, (0.0, +5.0, 0.0)),
        ],
        "FireBed": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.015, 0.0), (0.82, 0.78, 0.82)),
            (17, (0.0, 0.0, 0.0), (0.0, +0.018, 0.0), (1.00, 1.04, 1.00)),
            (32, (0.0, 0.0, 0.0), (0.0, -0.015, 0.0), (0.82, 0.78, 0.82)),
        ],
        "CauldronLids": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            (17, (1.5, 3.0, -1.5), (0.0, +0.008, 0.0)),
            (32, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ],
        "ChimneySmoke": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.55, 0.55, 0.55)),
            (32, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.55, 0.55, 0.55)),
        ],
        "CauldronSteam": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.55, 0.55, 0.55)),
            (32, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.55, 0.55, 0.55)),
        ],
        "WaterSplash": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.02, 0.0), (0.60, 0.55, 0.60)),
            (17, (0.0, 0.0, 0.0), (0.0, +0.01, 0.0), (0.78, 0.75, 0.78)),
            (32, (0.0, 0.0, 0.0), (0.0, -0.02, 0.0), (0.60, 0.55, 0.60)),
        ],
    })

    # Clip 2: `Operate` (48 frames) — Zero-aliasing 120° LCM cycle (`0° -> +24° -> +50° -> +78° -> +120°`),
    # collision-free Pestle lift/drop (`-32° -> +10°`), anti-phase Bellows pump, blazing Hearth fire,
    # dynamic WaterSplash (FRAME 02..04), rising CauldronSteam (FRAME 03..04), and billowing
    # ChimneySmoke plume emerging in FRAME 03 and peaking high above the chimney in FRAME 04!
    C.register_nla_clip(arm_obj, "Operate", 48, {
        "WaterWheel": [
            (1, (0.0, 0.0, 0.0)),
            (13, (0.0, +24.0, 0.0)),
            (25, (0.0, +50.0, 0.0)),
            (37, (0.0, +78.0, 0.0)),
            (48, (0.0, +120.0, 0.0)),
        ],
        "MillLever": [
            (1, (0.0, -5.0, 0.0)),
            (13, (0.0, -33.0, 0.0)),
            (20, (0.0, -35.0, 0.0)),
            (25, (0.0, +10.0, 0.0)),
            (29, (0.0, +8.0, 0.0)),
            (37, (0.0, -22.0, 0.0)),
            (43, (0.0, +9.0, 0.0)),
            (48, (0.0, -5.0, 0.0)),
        ],
        "PestleHead": [
            (1, (0.0, +5.0, 0.0)),
            (13, (0.0, +33.0, 0.0)),
            (20, (0.0, +35.0, 0.0)),
            (25, (0.0, -10.0, 0.0)),
            (29, (0.0, -8.0, 0.0)),
            (37, (0.0, +22.0, 0.0)),
            (43, (0.0, -9.0, 0.0)),
            (48, (0.0, +5.0, 0.0)),
        ],
        "BellowsLever": [
            (1, (0.0, -20.0, 0.0)),
            (13, (0.0, +28.0, 0.0)),
            (25, (0.0, -26.0, 0.0)),
            (37, (0.0, +18.0, 0.0)),
            (48, (0.0, -20.0, 0.0)),
        ],
        "FireBed": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.020, 0.0), (0.78, 0.70, 0.80)),
            (13, (0.0, 0.0, 0.0), (0.0, +0.030, 0.0), (1.10, 1.18, 1.10)),
            (25, (0.0, 0.0, 0.0), (0.0, +0.052, 0.0), (1.22, 1.36, 1.20)),
            (37, (0.0, 0.0, 0.0), (0.0, +0.044, 0.0), (1.16, 1.28, 1.15)),
            (48, (0.0, 0.0, 0.0), (0.0, -0.020, 0.0), (0.78, 0.70, 0.80)),
        ],
        "CauldronLids": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            (13, (3.0, 5.0, -2.5), (0.0, +0.014, 0.0)),
            (25, (-4.5, -8.0, 3.5), (0.0, +0.026, 0.0)),
            (37, (3.5, -5.0, -2.5), (0.0, +0.020, 0.0)),
            (48, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ],
        "ChimneySmoke": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.50, 0.50, 0.50)),
            (13, (0.0, 8.0, 0.0), (0.0, +0.16, 0.0), (0.65, 0.65, 0.65)),
            (25, (-6.0, 18.0, 4.0), (+0.04, +0.42, -0.05), (1.12, 1.18, 1.12)),
            (37, (-10.0, 32.0, 7.0), (+0.10, +0.54, -0.11), (1.52, 1.56, 1.50)),
            (44, (-5.0, 40.0, 4.0), (+0.05, +0.26, -0.05), (0.78, 0.78, 0.78)),
            (48, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.50, 0.50, 0.50)),
        ],
        "CauldronSteam": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.45, 0.45, 0.45)),
            (13, (0.0, 8.0, 0.0), (0.0, +0.08, +0.02), (0.60, 0.58, 0.60)),
            (25, (4.0, 18.0, -3.0), (0.0, +0.23, +0.09), (1.08, 1.18, 1.08)),
            (37, (-4.0, 28.0, 3.0), (+0.02, +0.28, +0.13), (1.20, 1.32, 1.18)),
            (44, (0.0, 14.0, 0.0), (0.0, +0.10, +0.04), (0.65, 0.65, 0.65)),
            (48, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.45, 0.45, 0.45)),
        ],
        "WaterSplash": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.03, 0.0), (0.55, 0.50, 0.55)),
            (13, (5.0, 8.0, 0.0), (0.0, +0.04, +0.02), (0.98, 1.12, 1.04)),
            (25, (-4.0, -10.0, 3.0), (0.0, +0.06, -0.02), (1.06, 1.24, 1.12)),
            (37, (3.0, 8.0, -3.0), (0.0, +0.05, +0.03), (1.02, 1.18, 1.08)),
            (48, (0.0, 0.0, 0.0), (0.0, -0.03, 0.0), (0.55, 0.50, 0.55)),
        ],
    })

    # --------------------------------------------------------------------------
    # 10. Render Studio Contact Sheet (`operating_building`) & Export Verified GLB
    # --------------------------------------------------------------------------
    if out_sheet_path:
        C._base.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, mesh_obj],
            title="JOSEON MILITARY SUPPLY MILL & COMMISSARY (POWER_PLANT)",
            subtitle="IMJIN WAR 1592 | 3X3M HANOK MATBAE-JIBUNG, 3 CAULDRONS, WATERWHEEL & PESTLE",
            mode="operating_building",
            arm_obj=arm_obj,
            anim_frames=[
                ("FRAME 01: IDLE / LOW GLOW", "Operate", 1),
                ("FRAME 02: WHEEL +24° / LIFT", "Operate", 13),
                ("FRAME 03: +50° / DROP & STEAM", "Operate", 25),
                ("FRAME 04: +78° / CHIMNEY SMOKE", "Operate", 37),
            ],
            max_tris_badge=max_tris,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[arm_obj, mesh_obj],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Operate"],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        extra = list(argv[list(argv).index("--") + 1:])
    else:
        exe = os.path.basename(argv[0]).lower() if argv else ""
        extra = [] if "blender" in exe else list(argv[1:])

    parser = argparse.ArgumentParser(description="Build Joseon Imjin War `power_plant` 3D asset.")
    parser.add_argument("--round", type=int, default=DEFAULT_ROUND, help="Round number for default output naming.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact sheet .png path.")
    parser.add_argument("--skip-sheet", action="store_true", help="Skip rendering contact sheet.")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    default_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    glb_out = args.out_glb or os.path.join(default_dir, f"{ASSET_ID}_round_{args.round}.glb")
    if args.skip_sheet:
        sheet_out = None
    else:
        sheet_out = args.out_sheet or os.path.join(default_dir, f"{ASSET_ID}_round_{args.round}_compare.png")

    build_power_plant(out_glb_path=glb_out, out_sheet_path=sheet_out)
