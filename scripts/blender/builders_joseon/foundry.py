#!/usr/bin/env python3
"""
Joseon Royal Cannon & Weapons Foundry (`foundry` — 조선 군기시 · 화포 주조소)
Imjin War (1592) Operating 3x3m RTS Building Builder for Blender 5.3.1.

Historical & Architectural Features:
  - Dressed Joseon granite foundation terrace (`장대석 기단`, <= 3.0x3.0m) with a
    genuinely recessed rectangular casting pit (`주조 구덩이`).
  - Traditional Korean timber pavilion (`기둥·창방·대들보·서까래·단청`) shifted cleanly to
    cover the blast furnace & fuel bay while leaving the sunlit SW front-left corner open
    for the wooden foot/lever bellows, topped by a concave-sloped Korean `맞배지붕` Giwa
    tile roof with raised `숫기와` tile ribs, `용마루` main ridge, and `군기시` banner.
  - Battered stone-and-brick blast furnace (`석조·전돌 고로 용광로`) with arched glowing
    firebox hearth, protruding forehearth tapping basin, and roof-piercing stone chimney
    with recessed dark soot flue.
  - Unobstructed sunlit traditional wooden lever/foot bellows (`전통 목제 발풀무 풍구`)
    with a long bright-pine rocking pump lever, vertical push-rod, and hinged pleated
    leather-and-timber wedge chamber feeding an iron blast tuyere into the furnace.
  - Rigged A-frame trunnion crucible crane (`주조 도가니 크레인`) whose trunnion axle stays
    seated in the iron bearings while tilting 64° (> 55°) to pour a vivid fiery orange-gold
    molten bronze stream (`주홍빛 쇳물 줄기`) into two upright banded clay cannon molds
    (`천자/승자총통 거푸집`) inside the recessed casting pit.
  - Completed Joseon `천자총통` multi-ringed (`죽절`) cast-bronze cannon barrel on a
    notched pine rack, blacksmith iron anvil (`모루`) + hammer, open-rimmed water quench
    trough (`냉각 수조`), charcoal ember basket (`숯 바구니`), firewood stack, and ingots.

Required NLA Tracks:
  - `Idle`: Subtle forge breathing (gentle bellows motion, hearth fire pulse, crane sway).
  - `Operate`: 4-stage production cycle sampled across the 4 bottom contact-sheet frames:
      Frame 01 (f=1)  : Pre-heat / Bellows lever raised high, crucible upright.
      Frame 02 (f=13) : Bellows slammed down compressing chamber + roaring hearth & chimney flare.
      Frame 03 (f=25) : Crucible tilted 64° forward pouring vivid molten bronze stream into molds.
      Frame 04 (f=37) : Crucible recovering upright while filled cannon molds glow fiery orange.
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
# PROCEDURAL JOSEON FOUNDRY GEOMETRY HELPERS
# ==============================================================================

def _add_matbae_ribbed_giwa_roof(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    span_x: float,
    span_y: float,
    rise_z: float,
    thickness: float,
    n_ribs: int,
    mat_tile: bpy.types.Material,
    mat_ridge: bpy.types.Material,
    mat_timber: bpy.types.Material,
    mat_dancheong: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build an authentic Joseon workshop `맞배지붕` (Korean concave-curved gable Giwa roof)
    whose main ridge runs along Y, with concave `현수선` slope across X, subtle upward
    eave curve (`앙곡`) along Y, raised `숫기와` tile ribs, `용마루` ridge + finials,
    and carved `박공널` gable bargeboards.
    """
    objs: List[bpy.types.Object] = []
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hx = 0.5 * float(span_x)
    hy = 0.5 * float(span_y)
    hz = float(rise_z)
    th = float(thickness)

    bm = bmesh.new()
    nx, ny = 9, 7
    top_g: List[List[bmesh.types.BMVert]] = []
    bot_g: List[List[bmesh.types.BMVert]] = []

    def _roof_z(ux: float, vy: float) -> float:
        ax = abs(ux)
        ay = abs(vy)
        slope = hz * ((1.0 - ax) ** 1.32)
        lift = 0.055 * (ay ** 2.0) * (0.35 + 0.65 * ax)
        return slope + lift

    for iy in range(ny):
        vy = -1.0 + (2.0 * iy) / float(ny - 1)
        rt, rb = [], []
        for ix in range(nx):
            ux = -1.0 + (2.0 * ix) / float(nx - 1)
            pz = _roof_z(ux, vy)
            flare_x = 1.0 + 0.025 * (abs(vy) ** 2.0)
            px = cx + ux * hx * flare_x
            py = cy + vy * hy
            rt.append(bm.verts.new((px, py, base_z + pz + th)))
            rb.append(bm.verts.new((px * 0.995 + cx * 0.005, py, base_z + pz)))
        top_g.append(rt)
        bot_g.append(rb)

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            ft = bm.faces.new((top_g[iy][ix], top_g[iy][ix + 1], top_g[iy + 1][ix + 1], top_g[iy + 1][ix]))
            ft.material_index = 0
            fb = bm.faces.new((bot_g[iy][ix], bot_g[iy + 1][ix], bot_g[iy + 1][ix + 1], bot_g[iy][ix + 1]))
            fb.material_index = 3 if ix in (0, nx - 2) else 2

    # Perimeter fascia edges
    perim: List[Tuple[int, int]] = []
    for ix in range(nx - 1):
        perim.append((0, ix))
    for iy in range(ny - 1):
        perim.append((iy, nx - 1))
    for ix in range(nx - 1, 0, -1):
        perim.append((ny - 1, ix))
    for iy in range(ny - 1, 0, -1):
        perim.append((iy, 0))
    for k in range(len(perim)):
        iy0, ix0 = perim[k]
        iy1, ix1 = perim[(k + 1) % len(perim)]
        fe = bm.faces.new((bot_g[iy0][ix0], bot_g[iy1][ix1], top_g[iy1][ix1], top_g[iy0][ix0]))
        fe.material_index = 1

    # Raised `숫기와` tile roll ribs running down each slope (-X and +X)
    rib_hw = 0.023
    rib_h = 0.028
    for r_i in range(n_ribs):
        vy = -0.92 + (1.84 * r_i) / float(max(1, n_ribs - 1))
        py = cy + vy * hy
        flare_x = 1.0 + 0.025 * (abs(vy) ** 2.0)
        for side in (-1.0, 1.0):
            u_samples = (0.04, 0.36, 0.68, 1.01)
            loops_rib = []
            for us in u_samples:
                ux = side * us
                pz = base_z + _roof_z(min(1.0, abs(ux)) * side, vy) + th
                px = cx + ux * hx * flare_x
                v0 = bm.verts.new((px, py - rib_hw, pz - 0.005))
                v1 = bm.verts.new((px, py + rib_hw, pz - 0.005))
                v2 = bm.verts.new((px, py + rib_hw * 0.68, pz + rib_h))
                v3 = bm.verts.new((px, py - rib_hw * 0.68, pz + rib_h))
                loops_rib.append((v0, v1, v2, v3))
            for s_i in range(len(loops_rib) - 1):
                a, b = loops_rib[s_i], loops_rib[s_i + 1]
                for q in (
                    (a[3], a[2], b[2], b[3]),
                    (a[1], a[2], b[2], b[1]),
                    (a[3], b[3], b[0], a[0]),
                ):
                    bm.faces.new(q).material_index = 1
            ec = loops_rib[-1]
            bm.faces.new((ec[0], ec[1], ec[2], ec[3])).material_index = 1

    # Main `용마루` ridge stack running along Y with upturned `망와` ends
    ridge_pts = [
        (-1.03, hz + th + 0.055),
        (-0.55, hz + th + 0.010),
        (0.00, hz + th + 0.000),
        (+0.55, hz + th + 0.010),
        (+1.03, hz + th + 0.055),
    ]
    r_loops = []
    rw = 0.058
    rh = 0.092
    for vy, rz in ridge_pts:
        py = cy + vy * hy
        pz = base_z + rz
        v0 = bm.verts.new((cx - rw, py, pz - 0.02))
        v1 = bm.verts.new((cx + rw, py, pz - 0.02))
        v2 = bm.verts.new((cx + rw * 0.72, py, pz + rh))
        v3 = bm.verts.new((cx - rw * 0.72, py, pz + rh))
        r_loops.append((v0, v1, v2, v3))
    for i in range(len(r_loops) - 1):
        a, b = r_loops[i], r_loops[i + 1]
        for q in (
            (a[3], a[2], b[2], b[3]),
            (a[1], a[2], b[2], b[1]),
            (a[3], b[3], b[0], a[0]),
            (a[0], a[1], b[1], b[0]),
        ):
            bm.faces.new(q).material_index = 1
    bm.faces.new((r_loops[0][0], r_loops[0][3], r_loops[0][2], r_loops[0][1])).material_index = 1
    bm.faces.new((r_loops[-1][0], r_loops[-1][1], r_loops[-1][2], r_loops[-1][3])).material_index = 1

    roof_obj = C.create_mesh_obj(
        name, bm, material=[mat_tile, mat_ridge, mat_timber, mat_dancheong]
    )
    C.set_smooth_curved(roof_obj, z_thresh=0.96)
    objs.append(roof_obj)

    # Carved `박공널` timber gable bargeboards at Y = cy - hy and Y = cy + hy
    for sy_i, sy in enumerate((-1.0, 1.0)):
        gy = cy + sy * (hy - 0.025)
        for side_i, side in enumerate((-1.0, 1.0)):
            p0 = Vector((cx, gy, base_z + hz + 0.02))
            p1 = Vector((cx + side * hx * 1.02, gy, base_z + 0.03))
            mid = 0.5 * (p0 + p1)
            dvec = p1 - p0
            blen = dvec.length
            ang_y = math.degrees(math.atan2(-dvec.z, dvec.x))
            objs.append(C.add_chamfered_beam(
                f"{name}_barge_{sy_i}_{side_i}",
                size=(blen, 0.045, 0.095),
                center=(mid.x, mid.y, mid.z - 0.03),
                rot_deg=(0.0, ang_y, 0.0),
                chamfer=0.010,
                material=mat_timber,
            ))

    return objs


def _add_crucible_pot(
    name: str,
    pivot: Tuple[float, float, float],
    mat_clay: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_molten_edge: bpy.types.Material,
    mat_molten_hot: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sculpt a thick-walled refractory casting crucible with a V-shaped `-Y` pouring spout,
    twin wrought-iron trunnion bands, horizontal trunnion axle seated in the A-frame
    bearings, and a vivid two-tone fiery orange-gold molten bronze bath inside.
    """
    objs: List[bpy.types.Object] = []
    px, py, pz = float(pivot[0]), float(pivot[1]), float(pivot[2])
    z_bot = pz - 0.30
    h = 0.54
    segs = 14

    bm = bmesh.new()
    outer_prof = [
        (0.00, 0.175, 0.00),
        (0.10, 0.235, 0.00),
        (0.32, 0.265, 0.02),
        (0.48, 0.255, 0.08),
        (0.54, 0.250, 0.125),
    ]
    outer_rings: List[List[bmesh.types.BMVert]] = []
    for dz, rad, spout in outer_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            ca, sa = math.cos(th), math.sin(th)
            spout_fac = max(0.0, -sa) ** 3.0
            vx = px + rad * ca * (1.0 - 0.24 * spout_fac * (spout / 0.125 if spout > 0 else 0.0))
            vy = py + rad * sa - spout * spout_fac
            vz = z_bot + dz - 0.016 * spout_fac * (dz / h)
            row.append(bm.verts.new((vx, vy, vz)))
        outer_rings.append(row)

    # Inner cavity wall + concentric molten bronze rings (vermilion rim -> bright golden core)
    inner_prof = [
        (0.54, 0.205, 0.105),
        (0.44, 0.200, 0.055),
        (0.445, 0.115, 0.025),
    ]
    inner_rings: List[List[bmesh.types.BMVert]] = []
    for dz, rad, spout in inner_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            ca, sa = math.cos(th), math.sin(th)
            spout_fac = max(0.0, -sa) ** 3.0
            vx = px + rad * ca * (1.0 - 0.26 * spout_fac)
            vy = py + rad * sa - spout * spout_fac
            vz = z_bot + dz - 0.016 * spout_fac
            row.append(bm.verts.new((vx, vy, vz)))
        inner_rings.append(row)

    for ri in range(len(outer_rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((
                outer_rings[ri][i], outer_rings[ri][ni],
                outer_rings[ri + 1][ni], outer_rings[ri + 1][i],
            )).material_index = 0

    for i in range(segs):
        ni = (i + 1) % segs
        # Rim
        bm.faces.new((
            outer_rings[-1][i], outer_rings[-1][ni],
            inner_rings[0][ni], inner_rings[0][i],
        )).material_index = 0
        # Inner upper wall
        bm.faces.new((
            inner_rings[0][i], inner_rings[0][ni],
            inner_rings[1][ni], inner_rings[1][i],
        )).material_index = 0
        # Molten outer vermilion-orange ring
        bm.faces.new((
            inner_rings[1][i], inner_rings[1][ni],
            inner_rings[2][ni], inner_rings[2][i],
        )).material_index = 2

    bm.faces.new(list(reversed(outer_rings[0]))).material_index = 0
    molten_center = bm.verts.new((px, py - 0.015, z_bot + 0.448))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((inner_rings[2][i], inner_rings[2][ni], molten_center)).material_index = 3

    pot_obj = C.create_mesh_obj(
        name, bm, material=[mat_clay, mat_iron, mat_molten_edge, mat_molten_hot]
    )
    C.set_smooth_curved(pot_obj, z_thresh=0.92)
    objs.append(pot_obj)

    # Wrought-iron reinforcing trunnion hoops + horizontal trunnion axle bar
    for bi, bz in enumerate((z_bot + 0.17, z_bot + 0.31)):
        br = 0.258 if bi == 0 else 0.274
        objs.append(C.add_tapered_cylinder(
            f"{name}_band_{bi}", br, br, 0.044, vertices=14,
            center=(px, py, bz), bevel_width=0.006, material=mat_iron,
        ))
    objs.append(C.add_tapered_cylinder(
        f"{name}_trunnion_axle", 0.030, 0.030, 0.86, vertices=8,
        center=(px, py, pz), rot_deg=(0.0, 90.0, 0.0), bevel_width=0.004, material=mat_iron,
    ))
    objs.append(C.add_curved_pipe(
        f"{name}_bail",
        points=[
            (px - 0.28, py, pz + 0.01),
            (px - 0.26, py + 0.05, pz + 0.36),
            (px + 0.26, py + 0.05, pz + 0.36),
            (px + 0.28, py, pz + 0.01),
        ],
        radius=0.020,
        bevel_res=1,
        add_flanges=False,
        pipe_mat=mat_iron,
    ))

    return objs


def _add_joseon_bronze_cannon(
    name: str,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    mat_bronze: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_bore: bpy.types.Material,
) -> bpy.types.Object:
    """
    Sculpt an authentic 1592 Joseon `천자총통` (Cheonja-chongtong) cast-bronze cannon
    barrel featuring multi-ringed bamboo-node reinforcing bands (`죽절`), thicker
    powder chamber breech (`약실`), cascabel knob, trunnions, flared muzzle, and recessed bore.
    """
    bm = bmesh.new()
    segs = 12
    prof = [
        (-0.55, 0.055, 0),
        (-0.49, 0.092, 0),
        (-0.46, 0.128, 0),
        (-0.18, 0.124, 0),
        (-0.14, 0.105, 0),
        (+0.44, 0.094, 0),
        (+0.48, 0.118, 1),
        (+0.53, 0.118, 1),
        (+0.53, 0.064, 2),
        (+0.36, 0.058, 2),
    ]
    rings = []
    rmats = []
    for zz, rr, mi in prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((rr * math.cos(th), rr * math.sin(th), zz)))
        rings.append(row)
        rmats.append(mi)

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 2

    for rz, rr in ((-0.36, 0.138), (-0.22, 0.136), (-0.04, 0.116), (+0.12, 0.112), (+0.28, 0.108)):
        bm_r = bmesh.new()
        bmesh.ops.create_cone(
            bm_r, cap_ends=True, cap_tris=False, segments=segs,
            radius1=rr, radius2=rr, depth=0.032,
        )
        bmesh.ops.transform(bm_r, matrix=Matrix.Translation((0.0, 0.0, rz)), verts=list(bm_r.verts))
        me_tmp = bpy.data.meshes.new("_cring")
        bm_r.to_mesh(me_tmp)
        bm_r.free()
        pfc = len(bm.faces)
        bm.from_mesh(me_tmp)
        bm.faces.ensure_lookup_table()
        for fi in range(pfc, len(bm.faces)):
            bm.faces[fi].material_index = 1
        bpy.data.meshes.remove(me_tmp)

    bm_t = bmesh.new()
    bmesh.ops.create_cone(
        bm_t, cap_ends=True, cap_tris=False, segments=8,
        radius1=0.034, radius2=0.034, depth=0.31,
    )
    bmesh.ops.transform(
        bm_t,
        matrix=Matrix.Translation((0.0, 0.0, -0.09)) @ Euler((0.0, math.radians(90.0), 0.0), "XYZ").to_matrix().to_4x4(),
        verts=list(bm_t.verts),
    )
    me_t = bpy.data.meshes.new("_ctrun")
    bm_t.to_mesh(me_t)
    bm_t.free()
    bm.from_mesh(me_t)
    bpy.data.meshes.remove(me_t)

    to_y = Euler((math.radians(-90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    w_rot = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ w_rot @ to_y, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_bronze, mat_gold, mat_bore])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_blacksmith_anvil(
    name: str,
    pos: Tuple[float, float, float],
    rot_z: float,
    mat_iron: bpy.types.Material,
    mat_steel: bpy.types.Material,
    mat_wood: bpy.types.Material,
    mat_band: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Build a traditional iron blacksmith anvil (`모루`) on a banded oak/pine timber block."""
    objs: List[bpy.types.Object] = []
    px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])

    objs.append(C.add_tapered_cylinder(
        f"{name}_stump", 0.165, 0.155, 0.24, vertices=10,
        center=(px, py, pz + 0.12), bevel_width=0.012, material=mat_wood,
    ))
    objs.append(C.add_tapered_cylinder(
        f"{name}_stump_band", 0.164, 0.164, 0.032, vertices=10,
        center=(px, py, pz + 0.17), bevel_width=0.004, material=mat_band,
    ))

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((0.24, 0.16, 0.055, 1.0)), verts=list(bm.verts))
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.0, 0.268)), verts=list(bm.verts))

    bm_w = bmesh.new()
    bmesh.ops.create_cube(bm_w, size=1.0)
    bmesh.ops.transform(bm_w, matrix=Matrix.Diagonal((0.16, 0.11, 0.08, 1.0)), verts=list(bm_w.verts))
    bmesh.ops.transform(bm_w, matrix=Matrix.Translation((0.0, 0.0, 0.33)), verts=list(bm_w.verts))

    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0)
    bmesh.ops.transform(bm_f, matrix=Matrix.Diagonal((0.28, 0.145, 0.075, 1.0)), verts=list(bm_f.verts))
    bmesh.ops.bevel(bm_f, geom=list(bm_f.edges), offset=0.010, segments=1, profile=0.5, affect="EDGES")
    bmesh.ops.transform(bm_f, matrix=Matrix.Translation((-0.02, 0.0, 0.40)), verts=list(bm_f.verts))

    bm_h = bmesh.new()
    bmesh.ops.create_cone(
        bm_h, cap_ends=True, cap_tris=False, segments=8,
        radius1=0.058, radius2=0.016, depth=0.17,
    )
    bmesh.ops.transform(
        bm_h,
        matrix=Matrix.Translation((0.19, 0.0, 0.40)) @ Euler((0.0, math.radians(90.0), 0.0), "XYZ").to_matrix().to_4x4(),
        verts=list(bm_h.verts),
    )

    for sub_bm, midx in ((bm_w, 0), (bm_f, 1), (bm_h, 1)):
        me_s = bpy.data.meshes.new("_anv_sub")
        sub_bm.to_mesh(me_s)
        sub_bm.free()
        pfc = len(bm.faces)
        bm.from_mesh(me_s)
        bm.faces.ensure_lookup_table()
        for fi in range(pfc, len(bm.faces)):
            bm.faces[fi].material_index = midx
        bpy.data.meshes.remove(me_s)

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((px, py, pz)) @ rot_m, verts=list(bm.verts))
    objs.append(C.create_mesh_obj(f"{name}_body", bm, material=[mat_iron, mat_steel]))

    objs.append(C.add_chamfered_beam(
        f"{name}_hammer_shaft",
        size=(0.22, 0.024, 0.024),
        center=(px - 0.02, py + 0.04, pz + 0.452),
        rot_deg=(0.0, 0.0, rot_z + 32.0),
        chamfer=0.005,
        material=mat_wood,
    ))
    objs.append(C.add_chamfered_beam(
        f"{name}_hammer_head",
        size=(0.055, 0.095, 0.048),
        center=(px + 0.04, py + 0.075, pz + 0.458),
        rot_deg=(0.0, 0.0, rot_z + 32.0),
        chamfer=0.008,
        bevel_long_only=False,
        material=mat_steel,
    ))

    return objs


def _add_molten_pour_stream(
    name: str,
    rest_offset: Vector,
    mat_hot_gold: bpy.types.Material,
    mat_vermilion: bpy.types.Material,
) -> bpy.types.Object:
    """
    Sculpt a thick, vivid parabolic molten bronze pouring stream arcing from the 64°-tilted
    crucible spout `(0.46, +0.135, 0.76)` straight down into Cannon Mold #1 `(0.46, -0.02, 0.58)`
    plus a glowing runner stream feeding Cannon Mold #2 `(0.46, -0.38, 0.58)`.

    Built shifted by `rest_offset` so in REST pose (top 4 turntable panels!) it sits
    100% hidden inside the solid stone blast furnace masonry, and translates cleanly by
    `-rest_offset` into full view during `Operate` Frame 25 (`FRAME 03 - POURING 64°`)!
    """
    bm = bmesh.new()
    segs = 8
    arc_pts = [
        (Vector((0.46, +0.155, 0.79)), 0.054, 0),
        (Vector((0.46, +0.095, 0.76)), 0.050, 0),
        (Vector((0.46, +0.035, 0.70)), 0.046, 0),
        (Vector((0.46, -0.010, 0.63)), 0.050, 1),
        (Vector((0.46, -0.020, 0.55)), 0.068, 1),
    ]
    rings = []
    rmats = []
    for idx, (pt, rad, mi) in enumerate(arc_pts):
        if idx == 0:
            tang = (arc_pts[1][0] - arc_pts[0][0]).normalized()
        elif idx == len(arc_pts) - 1:
            tang = (arc_pts[-1][0] - arc_pts[-2][0]).normalized()
        else:
            tang = (arc_pts[idx + 1][0] - arc_pts[idx - 1][0]).normalized()
        u_dir = Vector((1.0, 0.0, 0.0))
        v_dir = tang.cross(u_dir).normalized()
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            p = (pt + rest_offset) + u_dir * (rad * math.cos(th)) + v_dir * (rad * math.sin(th))
            row.append(bm.verts.new(p))
        rings.append(row)
        rmats.append(mi)

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 1

    # Glowing runner overflow stream connecting Mold #1 funnel to Mold #2 funnel
    bm_run = bmesh.new()
    bmesh.ops.create_cube(bm_run, size=1.0)
    bmesh.ops.transform(bm_run, matrix=Matrix.Diagonal((0.060, 0.36, 0.038, 1.0)), verts=list(bm_run.verts))
    bmesh.ops.bevel(bm_run, geom=list(bm_run.edges), offset=0.010, segments=1, profile=0.5, affect="EDGES")
    bmesh.ops.transform(
        bm_run,
        matrix=Matrix.Translation(Vector((0.46, -0.20, 0.598)) + rest_offset),
        verts=list(bm_run.verts),
    )
    me_r = bpy.data.meshes.new("_mrun")
    bm_run.to_mesh(me_r)
    bm_run.free()
    pfc = len(bm.faces)
    bm.from_mesh(me_r)
    bm.faces.ensure_lookup_table()
    for fi in range(pfc, len(bm.faces)):
        bm.faces[fi].material_index = 1
    bpy.data.meshes.remove(me_r)

    obj = C.create_mesh_obj(name, bm, material=[mat_hot_gold, mat_vermilion])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


# ==============================================================================
# MAIN BUILDER ENTRY POINT
# ==============================================================================

def build_foundry(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("foundry")

    # --------------------------------------------------------------------------
    # 1. JOSEON & FORGE PBR MATERIALS (SATURATED FIERY ORANGE-GOLD, NO WHITE-OUT)
    # --------------------------------------------------------------------------
    mat_granite = C.get_pbr_material("korean_granite")
    mat_dark_granite = C.get_pbr_material("dark_granite")
    mat_furnace_stone = C.get_pbr_material("ashlar_stone")
    mat_brick = C.get_pbr_material("red_brick")
    mat_giwa = C.get_pbr_material("giwa_tile")
    mat_giwa_ridge = C.get_pbr_material("giwa_ridge")
    mat_pine = C.get_pbr_material("red_pine_timber")
    mat_light_pine = C.custom_pbr_material(
        "mat_foundry_light_pine",
        base_hex="#9A6C42", metallic=0.0, roughness=0.66,
        noise_scale=16.0, color_var=0.20, rough_var=0.12, bump_strength=0.18, voronoi_mix=0.10,
    )
    mat_bark = C.get_pbr_material("red_pine_bark")
    mat_dancheong_red = C.get_pbr_material("dancheong_red")
    mat_dancheong_green = C.get_pbr_material("dancheong_green")
    mat_gold = C.get_pbr_material("dancheong_gold")
    mat_iron = C.get_pbr_material("weathered_iron")
    mat_steel = C.get_pbr_material("dark_steel")
    mat_bronze = C.get_pbr_material("bronze_cannon")
    mat_clay_mold = C.get_pbr_material("ochre_mud")
    mat_crucible_clay = C.custom_pbr_material(
        "mat_foundry_crucible_clay",
        base_hex="#764A33", metallic=0.06, roughness=0.70,
        noise_scale=18.0, color_var=0.22, rough_var=0.14, bump_strength=0.22, voronoi_mix=0.28,
    )
    mat_leather = C.get_pbr_material("dark_leather")
    mat_charcoal = C.get_pbr_material("ash_charcoal")
    mat_banner = C.get_pbr_material("joseon_white_tunic")
    mat_quench_water = C.custom_pbr_material(
        "mat_foundry_quench_water",
        base_hex="#548DB0", metallic=0.10, roughness=0.14,
        noise_scale=18.0, color_var=0.14, rough_var=0.08, bump_strength=0.05, voronoi_mix=0.20,
    )
    # Rich saturated vermilion-orange & golden-amber molten bronze:
    # Keep diffuse Base Color dark crimson-amber so the 3.8-energy studio sun never washes
    # the Emission out to pale peach — yielding pure vivid fiery vermilion & gold (`주홍빛 쇳물`)!
    mat_ember_deep = C.custom_pbr_material(
        "mat_foundry_ember_deep",
        base_hex="#5A1200", metallic=0.0, roughness=0.55,
        noise_scale=16.0, color_var=0.24, rough_var=0.14, bump_strength=0.14, voronoi_mix=0.38,
        emission_hex="#E63600", emission_strength=1.65,
    )
    mat_molten_vermilion = C.custom_pbr_material(
        "mat_foundry_molten_vermilion",
        base_hex="#7A1C00", metallic=0.05, roughness=0.38,
        noise_scale=14.0, color_var=0.20, rough_var=0.10, bump_strength=0.05, voronoi_mix=0.28,
        emission_hex="#FF4800", emission_strength=2.15,
    )
    mat_molten_gold = C.custom_pbr_material(
        "mat_foundry_molten_gold",
        base_hex="#9E3800", metallic=0.08, roughness=0.30,
        noise_scale=12.0, color_var=0.16, rough_var=0.08, bump_strength=0.03, voronoi_mix=0.18,
        emission_hex="#FF8C08", emission_strength=2.65,
    )

    static_parts: List[bpy.types.Object] = []
    bellows_lever_parts: List[bpy.types.Object] = []
    bellows_lid_parts: List[bpy.types.Object] = []
    furnace_fire_parts: List[bpy.types.Object] = []
    chimney_flare_parts: List[bpy.types.Object] = []
    crucible_parts: List[bpy.types.Object] = []
    crane_beam_parts: List[bpy.types.Object] = []
    molten_stream_parts: List[bpy.types.Object] = []
    mold_pool_parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 2. RECESSED 3x3m JOSEON GRANITE TERRACE (`장대석 기단` + `주조 구덩이`)
    #    Footprint strictly within [-1.43, +1.43] x [-1.43, +1.43] (<= 3.0m)
    #    Recessed casting pit opening: X in [+0.16, +0.76], Y in [-0.58, +0.16]
    # --------------------------------------------------------------------------
    z_plinth_top = 0.22
    static_parts.append(C.add_chamfered_beam(
        "terrace_base", size=(2.86, 2.86, 0.06), center=(0.0, 0.0, 0.03),
        chamfer=0.012, bevel_long_only=False, material=mat_dark_granite,
    ))
    terrace_slabs = [
        ("terrace_west", (-0.63, 0.0, 0.14), (1.58, 2.82, 0.16)),
        ("terrace_east", (+1.09, 0.0, 0.14), (0.66, 2.82, 0.16)),
        ("terrace_pit_n", (+0.46, +0.785, 0.14), (0.60, 1.25, 0.16)),
        ("terrace_pit_s", (+0.46, -0.995, 0.14), (0.60, 0.83, 0.16)),
    ]
    for sname, sc, ss in terrace_slabs:
        static_parts.append(C.add_chamfered_beam(
            sname, size=ss, center=sc, chamfer=0.014, bevel_long_only=False, material=mat_granite,
        ))

    curb_specs = [
        ("curb_n", (0.0, +1.38, 0.228), (2.84, 0.09, 0.024)),
        ("curb_s", (0.0, -1.38, 0.228), (2.84, 0.09, 0.024)),
        ("curb_w", (-1.38, 0.0, 0.228), (0.09, 2.66, 0.024)),
        ("curb_e", (+1.38, 0.0, 0.228), (0.09, 2.66, 0.024)),
    ]
    for cname, cc, cs in curb_specs:
        static_parts.append(C.add_chamfered_beam(
            cname, size=cs, center=cc, chamfer=0.006, material=mat_dark_granite,
        ))

    pit_rims = [
        ("pit_rim_w", (+0.135, -0.21, 0.238), (0.06, 0.84, 0.042)),
        ("pit_rim_e", (+0.785, -0.21, 0.238), (0.06, 0.84, 0.042)),
        ("pit_rim_n", (+0.46, +0.185, 0.238), (0.60, 0.06, 0.042)),
        ("pit_rim_s", (+0.46, -0.605, 0.238), (0.60, 0.06, 0.042)),
    ]
    for pr_name, pr_c, pr_s in pit_rims:
        static_parts.append(C.add_chamfered_beam(
            pr_name, size=pr_s, center=pr_c, chamfer=0.008, material=mat_dark_granite,
        ))

    static_parts.append(C.add_chamfered_beam(
        "pit_sand_bed", size=(0.58, 0.72, 0.025), center=(+0.46, -0.21, 0.072),
        chamfer=0.005, bevel_long_only=False, material=mat_charcoal,
    ))

    # --------------------------------------------------------------------------
    # 3. TWO UPRIGHT BANDED CLAY CANNON MOLDS IN PIT (`청동 천자/승자총통 거푸집`)
    # --------------------------------------------------------------------------
    mold_ys = (-0.02, -0.38)
    for mi, my in enumerate(mold_ys):
        static_parts.append(C.add_tapered_cylinder(
            f"cannon_mold_{mi}", 0.136, 0.118, 0.54, vertices=12,
            center=(+0.46, my, 0.35), bevel_width=0.012, material=mat_clay_mold,
        ))
        static_parts.append(C.add_tapered_cylinder(
            f"cannon_mold_cup_{mi}", 0.116, 0.134, 0.065, vertices=12,
            center=(+0.46, my, 0.595), bevel_width=0.008, material=mat_clay_mold,
        ))
        # Dark recessed mold bore mouth in REST / Frame 01 / Frame 02
        static_parts.append(C.add_tapered_cylinder(
            f"cannon_mold_bore_{mi}", 0.084, 0.084, 0.016, vertices=10,
            center=(+0.46, my, 0.624), bevel_width=0.002, material=mat_charcoal,
        ))
        for bi, bz in enumerate((0.23, 0.43)):
            br = 0.136 - 0.012 * bi
            static_parts.append(C.add_tapered_cylinder(
                f"cannon_mold_band_{mi}_{bi}", br, br, 0.028, vertices=12,
                center=(+0.46, my, bz), bevel_width=0.004, material=mat_iron,
            ))

    static_parts.append(C.add_chamfered_beam(
        "mold_runner_trough", size=(0.095, 0.28, 0.045),
        center=(+0.46, -0.20, 0.580), chamfer=0.008, material=mat_clay_mold,
    ))

    # --------------------------------------------------------------------------
    # 4. JOSEON TIMBER PAVILION & CURVED RIBBED `맞배지붕` GIWA ROOF
    #    Centered at Y = +0.24 (spanning Y in [-0.88, +1.36]) so the SW front-left
    #    corner (`Y in [-1.34, -0.84]`) is 100% open & sunlit for the wooden bellows!
    # --------------------------------------------------------------------------
    pav_cy = +0.24
    y_south_col = -0.74
    y_north_col = +1.22
    pillar_coords = [
        (-1.24, y_south_col),
        (-1.24, pav_cy),
        (-1.24, y_north_col),
        (-0.14, y_south_col),
        (-0.14, y_north_col),
    ]
    z_eave = 1.66
    for pi, (px, py) in enumerate(pillar_coords):
        static_parts.append(C.add_tapered_cylinder(
            f"pillar_plinth_{pi}", 0.105, 0.088, 0.065, vertices=8,
            center=(px, py, z_plinth_top + 0.032), bevel_width=0.008, material=mat_dark_granite,
        ))
        col_h = z_eave - (z_plinth_top + 0.06)
        static_parts.append(C.add_chamfered_beam(
            f"pillar_{pi}", size=(0.125, 0.125, col_h),
            center=(px, py, z_plinth_top + 0.06 + 0.5 * col_h),
            chamfer=0.015, material=mat_pine,
        ))

    for bi, bx in enumerate((-1.24, -0.14)):
        static_parts.append(C.add_chamfered_beam(
            f"eave_purlin_{bi}", size=(0.13, 2.18, 0.12),
            center=(bx, pav_cy, z_eave + 0.02), chamfer=0.012, material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"dancheong_frieze_{bi}", size=(0.14, 2.10, 0.045),
            center=(bx, pav_cy, z_eave - 0.055), chamfer=0.006, material=mat_dancheong_green,
        ))

    for gi, gy in enumerate((y_south_col, y_north_col)):
        sgn = 1.0 if gy > pav_cy else -1.0
        static_parts.append(C.add_chamfered_beam(
            f"tie_beam_{gi}", size=(1.28, 0.13, 0.13),
            center=(-0.69, gy, z_eave + 0.03), chamfer=0.012, material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"kingpost_{gi}", size=(0.11, 0.11, 0.54),
            center=(-0.69, gy, z_eave + 0.33), chamfer=0.010, material=mat_dancheong_red,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"front_brace_{gi}", size=(0.08, 0.32, 0.08),
            center=(-0.14, gy - 0.15 * sgn, z_eave - 0.16),
            rot_deg=(38.0 * sgn, 0.0, 0.0),
            chamfer=0.008, material=mat_dancheong_red,
        ))

    static_parts.append(C.add_chamfered_beam(
        "ridge_purlin", size=(0.11, 2.26, 0.11),
        center=(-0.69, pav_cy, z_eave + 0.60), chamfer=0.012, material=mat_pine,
    ))
    for ri in range(5):
        ry = (pav_cy - 0.92) + (1.84 * ri) / 4.0
        for sx_i, sx in enumerate((-1.0, 1.0)):
            static_parts.append(C.add_chamfered_beam(
                f"rafter_{ri}_{sx_i}", size=(0.86, 0.055, 0.055),
                center=(-0.69 + sx * 0.41, ry, z_eave + 0.30),
                rot_deg=(0.0, sx * 36.0, 0.0),
                chamfer=0.006, material=mat_pine,
            ))

    static_parts.extend(_add_matbae_ribbed_giwa_roof(
        name="foundry_giwa_roof",
        center_xy=(-0.69, pav_cy),
        base_z=z_eave + 0.04,
        span_x=1.48,
        span_y=2.28,
        rise_z=0.66,
        thickness=0.066,
        n_ribs=9,
        mat_tile=mat_giwa,
        mat_ridge=mat_giwa_ridge,
        mat_timber=mat_pine,
        mat_dancheong=mat_dancheong_green,
    ))

    # Hanging `군기시` white cloth workshop banner on NW timber post
    static_parts.append(C.add_chamfered_beam(
        "banner_arm", size=(0.04, 0.22, 0.04),
        center=(-1.24, y_north_col + 0.11, 1.38), chamfer=0.005, material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "banner_cloth", size=(0.018, 0.16, 0.42),
        center=(-1.24, y_north_col + 0.12, 1.15), chamfer=0.004, bevel_long_only=False, material=mat_banner,
    ))
    static_parts.append(C.add_chamfered_beam(
        "banner_emblem", size=(0.022, 0.085, 0.16),
        center=(-1.24, y_north_col + 0.12, 1.17), chamfer=0.003, bevel_long_only=False, material=mat_dancheong_red,
    ))

    # --------------------------------------------------------------------------
    # 5. STONE & BRICK BLAST FURNACE (`석조·전돌 고로 용광로` + `굴뚝`)
    #    Centered at X = -0.72, Y = -0.14 under the shed; hearth mouth faces +X!
    # --------------------------------------------------------------------------
    fx, fy = -0.72, -0.14
    static_parts.append(C.add_chamfered_beam(
        "furnace_plinth", size=(0.98, 0.94, 0.24),
        center=(fx, fy, z_plinth_top + 0.12), chamfer=0.016, bevel_long_only=False, material=mat_dark_granite,
    ))
    bm_fur = bmesh.new()
    vb = [
        bm_fur.verts.new((fx - 0.46, fy - 0.44, z_plinth_top + 0.24)),
        bm_fur.verts.new((fx + 0.46, fy - 0.44, z_plinth_top + 0.24)),
        bm_fur.verts.new((fx + 0.46, fy + 0.44, z_plinth_top + 0.24)),
        bm_fur.verts.new((fx - 0.46, fy + 0.44, z_plinth_top + 0.24)),
    ]
    vt = [
        bm_fur.verts.new((fx - 0.36, fy - 0.34, 1.46)),
        bm_fur.verts.new((fx + 0.34, fy - 0.34, 1.46)),
        bm_fur.verts.new((fx + 0.34, fy + 0.34, 1.46)),
        bm_fur.verts.new((fx - 0.36, fy + 0.34, 1.46)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm_fur.faces.new((vb[k], vb[nk], vt[nk], vt[k])).material_index = 0
    bm_fur.faces.new(list(reversed(vb))).material_index = 0
    bm_fur.faces.new(vt).material_index = 1
    static_parts.append(C.create_mesh_obj("furnace_body", bm_fur, material=[mat_furnace_stone, mat_brick]))

    static_parts.append(C.add_chamfered_beam(
        "furnace_brick_band", size=(0.86, 0.82, 0.14),
        center=(fx - 0.01, fy, 0.96), chamfer=0.012, bevel_long_only=False, material=mat_brick,
    ))
    static_parts.append(C.add_chamfered_beam(
        "furnace_cap_slab", size=(0.78, 0.76, 0.08),
        center=(fx - 0.01, fy, 1.49), chamfer=0.012, bevel_long_only=False, material=mat_dark_granite,
    ))

    # Arched glowing firebox doorway on the +X face (`X = -0.25`)
    static_parts.append(C.add_arched_window(
        "furnace_hearth_arch",
        width=0.46, height=0.56, depth=0.14,
        pos=(-0.25, fy, z_plinth_top + 0.22),
        rot_z=90.0,
        frame_mat=mat_brick,
        glow_mat=mat_molten_vermilion,
    ))
    static_parts.append(C.add_chamfered_beam(
        "forehearth_box", size=(0.24, 0.42, 0.20),
        center=(-0.10, fy, z_plinth_top + 0.10), chamfer=0.012, bevel_long_only=False, material=mat_dark_granite,
    ))
    static_parts.append(C.add_chamfered_beam(
        "forehearth_embers", size=(0.15, 0.28, 0.05),
        center=(-0.09, fy, z_plinth_top + 0.20), chamfer=0.008, bevel_long_only=False, material=mat_ember_deep,
    ))

    # Roof-piercing square stone/brick chimney stack (`굴뚝`) with dark soot rim & recessed bore
    ch_x, ch_y = -0.84, fy
    static_parts.append(C.add_chamfered_beam(
        "furnace_chimney_shaft", size=(0.34, 0.34, 1.18),
        center=(ch_x, ch_y, 2.04), chamfer=0.014, material=mat_furnace_stone,
    ))
    # 4 stone collar rim bars framing a recessed dark soot flue (never a flat pink square!)
    for r_i, (rc, rs) in enumerate((
        ((ch_x, ch_y + 0.16, 2.63), (0.42, 0.10, 0.075)),
        ((ch_x, ch_y - 0.16, 2.63), (0.42, 0.10, 0.075)),
        ((ch_x - 0.16, ch_y, 2.63), (0.10, 0.22, 0.075)),
        ((ch_x + 0.16, ch_y, 2.63), (0.10, 0.22, 0.075)),
    )):
        static_parts.append(C.add_chamfered_beam(
            f"chimney_rim_{r_i}", size=rs, center=rc, chamfer=0.010, bevel_long_only=False, material=mat_granite,
        ))
    static_parts.append(C.add_chamfered_beam(
        "chimney_soot_bore", size=(0.22, 0.22, 0.04),
        center=(ch_x, ch_y, 2.61), chamfer=0.004, bevel_long_only=False, material=mat_charcoal,
    ))

    # Animated `FurnaceFire`: sits neatly inside hearth in REST pose; roars out in Frame 02!
    furnace_fire_parts.append(C.add_tapered_cylinder(
        "hearth_fire_core", 0.11, 0.035, 0.26, vertices=7,
        center=(-0.31, fy, 0.62), rot_deg=(0.0, 56.0, 0.0), bevel_width=0.006, material=mat_molten_gold,
    ))
    furnace_fire_parts.append(C.add_tapered_cylinder(
        "hearth_fire_lobe_l", 0.085, 0.025, 0.22, vertices=6,
        center=(-0.29, fy - 0.08, 0.58), rot_deg=(18.0, 48.0, 0.0), bevel_width=0.005, material=mat_molten_vermilion,
    ))
    furnace_fire_parts.append(C.add_tapered_cylinder(
        "hearth_fire_lobe_r", 0.085, 0.025, 0.22, vertices=6,
        center=(-0.29, fy + 0.08, 0.58), rot_deg=(-18.0, 48.0, 0.0), bevel_width=0.005, material=mat_molten_vermilion,
    ))

    # Animated `ChimneyFlare`: tucked BELOW `chimney_soot_bore` (`z=2.30`) in REST pose so top
    # turntable panels are 100% clean, then translates +0.44m UP in Frame 02 to erupt with sparks!
    chimney_flare_parts.append(C.add_tapered_cylinder(
        "chimney_flare_main", 0.10, 0.022, 0.28, vertices=7,
        center=(ch_x, ch_y, 2.30), bevel_width=0.005, material=mat_molten_gold,
    ))
    chimney_flare_parts.append(C.add_tapered_cylinder(
        "chimney_flare_outer", 0.125, 0.040, 0.20, vertices=7,
        center=(ch_x - 0.02, ch_y + 0.02, 2.26), rot_deg=(-10.0, -12.0, 0.0),
        bevel_width=0.005, material=mat_molten_vermilion,
    ))

    # --------------------------------------------------------------------------
    # 6. SUNLIT WOODEN LEVER / FOOT BELLOWS (`전통 목제 발풀무 풍구 기구`)
    #    Positioned in the open sunlit SW front-left terrace:
    #      X in [-1.26, -0.34], Y in [-1.32, -0.84] — 100% unobstructed in 45° NE!
    # --------------------------------------------------------------------------
    by = -1.08
    # Lower timber windbox & base skid
    static_parts.append(C.add_chamfered_beam(
        "bellows_base_box", size=(0.72, 0.44, 0.22),
        center=(-0.86, by, z_plinth_top + 0.11), chamfer=0.012, bevel_long_only=False, material=mat_pine,
    ))
    # Iron blast tuyere pipe curving from the bellows windbox straight into the furnace -Y wall
    static_parts.append(C.add_curved_pipe(
        "bellows_tuyere_pipe",
        points=[(-0.66, by + 0.18, 0.40), (-0.66, -0.56, 0.42)],
        radius=0.044, bevel_res=1, add_flanges=True,
        pipe_mat=mat_iron, flange_mat=mat_bronze,
    ))
    # Tall twin fulcrum posts at X = -1.20 + guide posts at X = -0.52
    for py_off in (-0.24, +0.24):
        static_parts.append(C.add_chamfered_beam(
            f"bellows_fulcrum_post_{py_off:+.2f}", size=(0.080, 0.080, 0.88),
            center=(-1.20, by + py_off, z_plinth_top + 0.44), chamfer=0.010, material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"bellows_guide_post_{py_off:+.2f}", size=(0.070, 0.070, 0.62),
            center=(-0.52, by + py_off, z_plinth_top + 0.31), chamfer=0.008, material=mat_pine,
        ))
    static_parts.append(C.add_tapered_cylinder(
        "bellows_fulcrum_axle", 0.034, 0.034, 0.56, vertices=8,
        center=(-1.20, by, 1.02), rot_deg=(90.0, 0.0, 0.0), bevel_width=0.004, material=mat_iron,
    ))
    static_parts.append(C.add_chamfered_beam(
        "bellows_guide_top_bar", size=(0.070, 0.54, 0.062),
        center=(-0.52, by, 0.82), chamfer=0.008, material=mat_pine,
    ))

    # Hinged `BellowsLid` (pivot at (-0.52, -1.08, 0.50)): dark leather accordion + bright warm pine lid
    bellows_lid_parts.append(C.add_chamfered_beam(
        "bellows_leather_fold", size=(0.60, 0.38, 0.16),
        center=(-0.86, by, 0.50), rot_deg=(0.0, -6.0, 0.0),
        chamfer=0.020, bevel_long_only=False, material=mat_leather,
    ))
    bellows_lid_parts.append(C.add_chamfered_beam(
        "bellows_top_board", size=(0.68, 0.42, 0.065),
        center=(-0.86, by, 0.60), rot_deg=(0.0, -8.0, 0.0),
        chamfer=0.010, bevel_long_only=False, material=mat_light_pine,
    ))
    bellows_lid_parts.append(C.add_chamfered_beam(
        "bellows_lid_strap", size=(0.085, 0.44, 0.072),
        center=(-0.90, by, 0.61), rot_deg=(0.0, -8.0, 0.0),
        chamfer=0.006, bevel_long_only=False, material=mat_iron,
    ))

    # Rocking `BellowsLever` (pivot at (-1.20, -1.08, 1.02)): 0.96m bright-pine lever + wide treadle handle + push-rod
    bellows_lever_parts.append(C.add_chamfered_beam(
        "bellows_pump_beam", size=(0.98, 0.082, 0.082),
        center=(-0.75, by, 1.02), chamfer=0.010, material=mat_light_pine,
    ))
    bellows_lever_parts.append(C.add_tapered_cylinder(
        "bellows_treadle_handle", 0.032, 0.032, 0.40, vertices=8,
        center=(-0.28, by, 1.02), rot_deg=(90.0, 0.0, 0.0), bevel_width=0.005, material=mat_light_pine,
    ))
    bellows_lever_parts.append(C.add_chamfered_beam(
        "bellows_lever_collar", size=(0.115, 0.115, 0.10),
        center=(-0.90, by, 1.02), chamfer=0.008, bevel_long_only=False, material=mat_iron,
    ))
    bellows_lever_parts.append(C.add_tapered_cylinder(
        "bellows_push_rod", 0.026, 0.026, 0.34, vertices=8,
        center=(-0.90, by, 0.84), bevel_width=0.004, material=mat_iron,
    ))

    # --------------------------------------------------------------------------
    # 7. TILTING CRUCIBLE CRANE (`주조 도가니 크레인`) & MOLTEN POUR STREAM
    #    Centered at (X = +0.46, Y = +0.50, Z = 0.95) so pure +64° X-rotation keeps
    #    the trunnion axle 100% seated in the A-frame bearings while tipping the
    #    pouring spout right over Cannon Mold #1 `(0.46, -0.02, 0.62)`!
    # --------------------------------------------------------------------------
    cx_cr, cy_cr, cz_trun = +0.46, +0.50, 0.95

    for si, sx_pos in enumerate((+0.08, +0.84)):
        static_parts.append(C.add_chamfered_beam(
            f"aframe_sill_{si}", size=(0.11, 0.64, 0.08),
            center=(sx_pos, cy_cr, z_plinth_top + 0.04), chamfer=0.010, material=mat_pine,
        ))
        for li, ly_sgn in enumerate((-1.0, 1.0)):
            static_parts.append(C.add_chamfered_beam(
                f"aframe_leg_{si}_{li}", size=(0.095, 0.095, 0.76),
                center=(sx_pos, cy_cr + ly_sgn * 0.145, z_plinth_top + 0.39),
                rot_deg=(-ly_sgn * 14.0, 0.0, 0.0),
                chamfer=0.010, material=mat_pine,
            ))
        static_parts.append(C.add_chamfered_beam(
            f"aframe_bearing_{si}", size=(0.125, 0.18, 0.11),
            center=(sx_pos, cy_cr, cz_trun - 0.02), chamfer=0.010, bevel_long_only=False, material=mat_iron,
        ))

    # Rear vertical crane mast post & brace supporting the pivoting `CraneBeam`
    static_parts.append(C.add_chamfered_beam(
        "crane_mast_post", size=(0.115, 0.115, 1.42),
        center=(cx_cr, +0.92, z_plinth_top + 0.71), chamfer=0.012, material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "crane_mast_brace", size=(0.085, 0.42, 0.085),
        center=(cx_cr, +1.08, z_plinth_top + 0.22), rot_deg=(42.0, 0.0, 0.0),
        chamfer=0.008, material=mat_pine,
    ))
    static_parts.append(C.add_chamfered_beam(
        "crane_mast_clevis", size=(0.15, 0.15, 0.12),
        center=(cx_cr, +0.92, 1.60), chamfer=0.010, bevel_long_only=False, material=mat_iron,
    ))

    # Pivoting `CraneBeam` (head at (0.46, 0.92, 1.60))
    crane_beam_parts.append(C.add_chamfered_beam(
        "crane_jib_beam", size=(0.09, 0.92, 0.09),
        center=(cx_cr, +0.80, 1.60), chamfer=0.010, material=mat_light_pine,
    ))
    crane_beam_parts.append(C.add_chamfered_beam(
        "crane_counterweight", size=(0.18, 0.16, 0.18),
        center=(cx_cr, +1.21, 1.54), chamfer=0.014, bevel_long_only=False, material=mat_iron,
    ))
    crane_beam_parts.append(C.add_tapered_cylinder(
        "crane_hook_chain", 0.018, 0.018, 0.28, vertices=6,
        center=(cx_cr, cy_cr + 0.05, 1.44), bevel_width=0.002, material=mat_iron,
    ))

    # Tilting `Crucible` pot (head/pivot at (0.46, 0.50, 0.95))
    crucible_parts.extend(_add_crucible_pot(
        "foundry_crucible",
        pivot=(cx_cr, cy_cr, cz_trun),
        mat_clay=mat_crucible_clay,
        mat_iron=mat_iron,
        mat_molten_edge=mat_molten_vermilion,
        mat_molten_hot=mat_molten_gold,
    ))

    # `MoltenStream`: in REST pose shifted by `stream_rest_offset = (-1.18, -0.04, +0.26)` so it sits
    # 100% hidden inside the opaque stone blast furnace at `(-0.72, -0.14, 0.95)` during all 4 top
    # REST turntable views! In `Operate` Frame 25 (`FRAME 03`), translating `MoltenStream` by
    # `(+1.18, +0.04, -0.26)` places it right between the 64°-tilted crucible spout & cannon molds!
    stream_rest_offset = Vector((-1.18, -0.04, +0.26))
    stream_deploy_loc = (+1.18, +0.04, -0.26)
    molten_stream_parts.append(_add_molten_pour_stream(
        "foundry_molten_stream",
        rest_offset=stream_rest_offset,
        mat_hot_gold=mat_molten_gold,
        mat_vermilion=mat_molten_vermilion,
    ))

    # `MoldPool`: in REST pose built 0.24m lower (`z = 0.388`, inside the solid 0.26m-diameter clay
    # cannon molds!) so top REST turntable views show clean dark empty mold bores; in `Operate`
    # Frames 25 & 37, translating `MoldPool` by `(0.0, 0.0, +0.24)` raises the glowing molten bronze
    # pools flush to the top mouths (`z = 0.628`) of both cannon molds!
    pool_deploy_dz = +0.24
    for mi, my in enumerate(mold_ys):
        mold_pool_parts.append(C.add_tapered_cylinder(
            f"mold_molten_outer_{mi}", 0.088, 0.094, 0.032, vertices=10,
            center=(+0.46, my, 0.626 - pool_deploy_dz), bevel_width=0.005, material=mat_molten_vermilion,
        ))
        mold_pool_parts.append(C.add_tapered_cylinder(
            f"mold_molten_inner_{mi}", 0.056, 0.060, 0.036, vertices=8,
            center=(+0.46, my, 0.628 - pool_deploy_dz), bevel_width=0.004, material=mat_molten_gold,
        ))

    # --------------------------------------------------------------------------
    # 8. JOSEON YARD PROPS: FINISHED BRONZE CANNON ON RACK, ANVIL, OPEN-RIMMED
    #    QUENCH TROUGH, CHARCOAL EMBER BASKET, FIREWOOD LOGS, AND BRONZE INGOTS
    # --------------------------------------------------------------------------
    # A) Completed Joseon `천자총통` bronze cannon resting on twin notched pine trestles
    can_x, can_y = +1.09, +0.06
    for ti, ty_off in enumerate((-0.28, +0.28)):
        static_parts.append(C.add_chamfered_beam(
            f"cannon_rack_sill_{ti}", size=(0.34, 0.09, 0.06),
            center=(can_x, can_y + ty_off, z_plinth_top + 0.03), chamfer=0.008, material=mat_pine,
        ))
        static_parts.append(C.add_chamfered_beam(
            f"cannon_rack_upright_{ti}", size=(0.28, 0.085, 0.22),
            center=(can_x, can_y + ty_off, z_plinth_top + 0.16), chamfer=0.010, material=mat_pine,
        ))
    static_parts.append(C.add_chamfered_beam(
        "cannon_rack_tie", size=(0.07, 0.62, 0.06),
        center=(can_x, can_y, z_plinth_top + 0.12), chamfer=0.006, material=mat_pine,
    ))
    static_parts.append(_add_joseon_bronze_cannon(
        "finished_cheonja_cannon",
        center=(can_x, can_y, z_plinth_top + 0.34),
        rot_deg=(0.0, 0.0, 0.0),
        mat_bronze=mat_bronze,
        mat_gold=mat_gold,
        mat_bore=mat_charcoal,
    ))

    # B) Blacksmith iron anvil (`모루`) + hammer on oak stump
    static_parts.extend(_add_blacksmith_anvil(
        "foundry_anvil",
        pos=(-0.05, -0.92, z_plinth_top),
        rot_z=-26.0,
        mat_iron=mat_iron,
        mat_steel=mat_steel,
        mat_wood=mat_pine,
        mat_band=mat_iron,
    ))

    # C) Charcoal & glowing ember basket (`숯 바구니`)
    bx_c, by_c = +0.50, -1.04
    static_parts.append(C.add_tapered_cylinder(
        "charcoal_tub", 0.165, 0.195, 0.22, vertices=10,
        center=(bx_c, by_c, z_plinth_top + 0.11), bevel_width=0.010, material=mat_pine,
    ))
    static_parts.append(C.add_tapered_cylinder(
        "charcoal_tub_band", 0.188, 0.188, 0.028, vertices=10,
        center=(bx_c, by_c, z_plinth_top + 0.14), bevel_width=0.004, material=mat_iron,
    ))
    static_parts.append(C.add_tapered_cylinder(
        "charcoal_heap", 0.175, 0.085, 0.095, vertices=9,
        center=(bx_c, by_c, z_plinth_top + 0.23), bevel_width=0.012, material=mat_charcoal,
    ))
    static_parts.append(C.add_tapered_cylinder(
        "charcoal_live_embers", 0.075, 0.035, 0.042, vertices=7,
        center=(bx_c - 0.02, by_c + 0.02, z_plinth_top + 0.265), bevel_width=0.006, material=mat_ember_deep,
    ))

    # D) Open-rimmed stone water quench trough (`냉각 수조`) with recessed reflective water
    qx, qy = +1.05, -0.94
    static_parts.append(C.add_chamfered_beam(
        "quench_floor", size=(0.38, 0.58, 0.09),
        center=(qx, qy, z_plinth_top + 0.045), chamfer=0.008, bevel_long_only=False, material=mat_dark_granite,
    ))
    for qi, (qc, qs) in enumerate((
        ((qx - 0.16, qy, z_plinth_top + 0.15), (0.06, 0.58, 0.13)),
        ((qx + 0.16, qy, z_plinth_top + 0.15), (0.06, 0.58, 0.13)),
        ((qx, qy - 0.26, z_plinth_top + 0.15), (0.26, 0.06, 0.13)),
        ((qx, qy + 0.26, z_plinth_top + 0.15), (0.26, 0.06, 0.13)),
    )):
        static_parts.append(C.add_chamfered_beam(
            f"quench_wall_{qi}", size=qs, center=qc, chamfer=0.008, material=mat_granite,
        ))
    static_parts.append(C.add_chamfered_beam(
        "quench_water_surface", size=(0.26, 0.46, 0.05),
        center=(qx, qy, z_plinth_top + 0.155), chamfer=0.004, bevel_long_only=False, material=mat_quench_water,
    ))

    # E) Split pine firewood log stack & bronze ingots stored under North end of pavilion
    log_positions = [
        (-0.88, +0.66, z_plinth_top + 0.055),
        (-0.88, +0.80, z_plinth_top + 0.055),
        (-0.88, +0.94, z_plinth_top + 0.055),
        (-0.88, +0.73, z_plinth_top + 0.155),
        (-0.88, +0.87, z_plinth_top + 0.155),
    ]
    for li, (lx, ly, lz) in enumerate(log_positions):
        static_parts.append(C.add_tapered_cylinder(
            f"firewood_log_{li}", 0.056, 0.054, 0.52, vertices=7,
            center=(lx, ly, lz), rot_deg=(0.0, 90.0, 0.0), bevel_width=0.006,
            material=mat_bark if li < 3 else mat_light_pine,
        ))
    for ii, (ix, iy, iz) in enumerate((
        (-0.44, +0.72, z_plinth_top + 0.045),
        (-0.44, +0.88, z_plinth_top + 0.045),
        (-0.44, +0.80, z_plinth_top + 0.125),
    )):
        static_parts.append(C.add_chamfered_beam(
            f"bronze_ingot_{ii}", size=(0.24, 0.12, 0.08),
            center=(ix, iy, iz), chamfer=0.012, bevel_long_only=False, material=mat_bronze,
        ))

    # --------------------------------------------------------------------------
    # 9. RIGID BONE TAGGING, UNIFIED MESH MERGE, & ARMATURE CREATION
    #    Every bone points along +Y (`tail = head + (0, 0.20, 0)`) with roll=0
    #    so bone local pose axes (X, Y, Z) match World (X, Y, Z) 1-to-1!
    # --------------------------------------------------------------------------
    C.tag_rigid_bone(static_parts, "Root")
    C.tag_rigid_bone(bellows_lever_parts, "BellowsLever")
    C.tag_rigid_bone(bellows_lid_parts, "BellowsLid")
    C.tag_rigid_bone(furnace_fire_parts, "FurnaceFire")
    C.tag_rigid_bone(chimney_flare_parts, "ChimneyFlare")
    C.tag_rigid_bone(crucible_parts, "Crucible")
    C.tag_rigid_bone(crane_beam_parts, "CraneBeam")
    C.tag_rigid_bone(molten_stream_parts, "MoltenStream")
    C.tag_rigid_bone(mold_pool_parts, "MoldPool")

    all_parts = (
        static_parts
        + bellows_lever_parts
        + bellows_lid_parts
        + furnace_fire_parts
        + chimney_flare_parts
        + crucible_parts
        + crane_beam_parts
        + molten_stream_parts
        + mold_pool_parts
    )

    foundry_mesh = C.join_and_ground_meshes(
        all_parts,
        name="FoundryMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    bone_defs: List[C.BoneDef] = [
        ("Root",         ( 0.00,  0.00, 0.00), ( 0.00, +0.25, 0.00), None,   False),
        ("BellowsLever", (-1.20, -1.08, 1.02), (-1.20, -0.88, 1.02), "Root", False),
        ("BellowsLid",   (-0.52, -1.08, 0.50), (-0.52, -0.88, 0.50), "Root", False),
        ("FurnaceFire",  (-0.29,  fy,   0.60), (-0.29, fy + 0.20, 0.60), "Root", False),
        ("ChimneyFlare", ( ch_x,  ch_y, 2.30), ( ch_x, ch_y + 0.20, 2.30), "Root", False),
        ("Crucible",     (cx_cr, cy_cr, cz_trun), (cx_cr, cy_cr + 0.20, cz_trun), "Root", False),
        ("CraneBeam",    (cx_cr, +0.92, 1.60), (cx_cr, +1.12, 1.60), "Root", False),
        ("MoltenStream", (-0.72, -0.14, 0.96), (-0.72, +0.06, 0.96), "Root", False),
        ("MoldPool",     (+0.46, -0.20, 0.39), (+0.46,  0.00, 0.39), "Root", False),
    ]
    arm_obj = C.create_armature("FoundryRig", bone_defs)
    C.skin_mesh_to_armature(foundry_mesh, arm_obj, exclude_auto_bones=())

    # --------------------------------------------------------------------------
    # 10. AUTHOR NLA ANIMATION CLIPS (`Idle` & `Operate`)
    # --------------------------------------------------------------------------
    zero_loc = (0.0, 0.0, 0.0)

    # `Idle` (25 frames): gentle bellows breathing + subtle furnace glow pulse + slight crane sway
    C.register_nla_clip(arm_obj, "Idle", 25, {
        "BellowsLever": [
            (1,  (0.0, -11.0, 0.0), zero_loc),
            (13, (0.0,  +9.0, 0.0), zero_loc),
            (25, (0.0, -11.0, 0.0), zero_loc),
        ],
        "BellowsLid": [
            (1,  (0.0, +9.0, 0.0), zero_loc),
            (13, (0.0, -7.0, 0.0), zero_loc),
            (25, (0.0, +9.0, 0.0), zero_loc),
        ],
        "FurnaceFire": [
            (1,  (0.0, 0.0, 0.0), (0.00, 0.0, 0.00), (0.90, 0.90, 0.90)),
            (13, (0.0, 8.0, 0.0), (0.08, 0.0, 0.01), (1.15, 1.10, 1.15)),
            (25, (0.0, 0.0, 0.0), (0.00, 0.0, 0.00), (0.90, 0.90, 0.90)),
        ],
        "ChimneyFlare": [
            (1,  (0.0, 0.0, 0.0), zero_loc),
            (25, (0.0, 0.0, 0.0), zero_loc),
        ],
        "Crucible": [
            (1,  (0.0, 0.0, 0.0), zero_loc),
            (13, (4.5, 0.0, 0.0), zero_loc),
            (25, (0.0, 0.0, 0.0), zero_loc),
        ],
        "CraneBeam": [
            (1,  ( 0.0, 0.0, 0.0), zero_loc),
            (13, (-2.5, 0.0, 0.0), zero_loc),
            (25, ( 0.0, 0.0, 0.0), zero_loc),
        ],
        "MoltenStream": [
            (1,  (0.0, 0.0, 0.0), zero_loc),
            (25, (0.0, 0.0, 0.0), zero_loc),
        ],
        "MoldPool": [
            (1,  (0.0, 0.0, 0.0), zero_loc),
            (25, (0.0, 0.0, 0.0), zero_loc),
        ],
    })

    # `Operate` (49 frames -> quarter samples at frames 1, 13, 25, 37):
    #   f=1  (FRAME 01 - PRE-HEAT)    : Sunlit bellows lever raised high (-26°), chamber expanded (+18°), crucible upright (0°).
    #   f=13 (FRAME 02 - BELLOWS PUMP): Bellows lever slammed down (+24°), chamber compressed (-14°), roaring hearth & chimney flame burst!
    #   f=25 (FRAME 03 - POURING 64°) : Crucible tilted +64° (>55°!) on its trunnion axle pouring bright orange-gold `MoltenStream` into glowing `MoldPool`!
    #   f=37 (FRAME 04 - MOLD GLOW)   : Crucible recovering (+14°), stream retracted, both cannon molds brimming with fiery glowing `MoldPool`!
    C.register_nla_clip(arm_obj, "Operate", 49, {
        "BellowsLever": [
            (1,  (0.0, -26.0, 0.0), zero_loc),
            (13, (0.0, +24.0, 0.0), zero_loc),
            (25, (0.0, -15.0, 0.0), zero_loc),
            (37, (0.0, +16.0, 0.0), zero_loc),
            (49, (0.0, -26.0, 0.0), zero_loc),
        ],
        "BellowsLid": [
            (1,  (0.0, +18.0, 0.0), zero_loc),
            (13, (0.0, -14.0, 0.0), zero_loc),
            (25, (0.0, +10.0, 0.0), zero_loc),
            (37, (0.0, -10.0, 0.0), zero_loc),
            (49, (0.0, +18.0, 0.0), zero_loc),
        ],
        "FurnaceFire": [
            (1,  (0.0,  0.0, 0.0), (0.00, 0.0, 0.00), (0.90, 0.90, 0.90)),
            (13, (0.0, 12.0, 0.0), (0.17, 0.0, 0.03), (1.45, 1.32, 1.40)),
            (25, (0.0,  5.0, 0.0), (0.07, 0.0, 0.01), (1.12, 1.08, 1.10)),
            (37, (0.0,  2.0, 0.0), (0.02, 0.0, 0.00), (0.96, 0.96, 0.96)),
            (49, (0.0,  0.0, 0.0), (0.00, 0.0, 0.00), (0.90, 0.90, 0.90)),
        ],
        "ChimneyFlare": [
            (1,  (0.0, 0.0,  0.0), zero_loc),
            (9,  (0.0, 0.0,  0.0), zero_loc),
            (13, (0.0, 0.0, 35.0), (0.0, 0.0, +0.44)),
            (19, (0.0, 0.0, 70.0), zero_loc),
            (49, (0.0, 0.0,  0.0), zero_loc),
        ],
        "Crucible": [
            (1,  ( 0.0, 0.0, 0.0), zero_loc),
            (13, (20.0, 0.0, 0.0), zero_loc),
            (25, (64.0, 0.0, 0.0), zero_loc),
            (37, (14.0, 0.0, 0.0), zero_loc),
            (49, ( 0.0, 0.0, 0.0), zero_loc),
        ],
        "CraneBeam": [
            (1,  (  0.0, 0.0, 0.0), zero_loc),
            (13, ( -7.0, 0.0, 0.0), zero_loc),
            (25, (-16.0, 0.0, 0.0), zero_loc),
            (37, ( -4.0, 0.0, 0.0), zero_loc),
            (49, (  0.0, 0.0, 0.0), zero_loc),
        ],
        "MoltenStream": [
            (1,  (0.0, 0.0, 0.0), zero_loc),
            (20, (0.0, 0.0, 0.0), zero_loc),
            (25, (0.0, 0.0, 0.0), stream_deploy_loc),
            (30, (0.0, 0.0, 0.0), zero_loc),
            (49, (0.0, 0.0, 0.0), zero_loc),
        ],
        "MoldPool": [
            (1,  (0.0, 0.0, 0.0), zero_loc),
            (20, (0.0, 0.0, 0.0), zero_loc),
            (25, (0.0, 0.0, 0.0), (0.0, 0.0, pool_deploy_dz)),
            (37, (0.0, 0.0, 0.0), (0.0, 0.0, pool_deploy_dz - 0.004)),
            (45, (0.0, 0.0, 0.0), zero_loc),
            (49, (0.0, 0.0, 0.0), zero_loc),
        ],
    })

    # --------------------------------------------------------------------------
    # 11. RENDER CONTACT SHEET & EXPORT / AUDIT BINARY .GLB
    # --------------------------------------------------------------------------
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, foundry_mesh],
            title="JOSEON ROYAL CANNON FOUNDRY (FOUNDRY)",
            subtitle="IMJIN WAR 1592 / 3X3M OPERATING BUILDING & NLA SEQUENCE",
            mode="operating_building",
            arm_obj=arm_obj,
            anim_frames=[
                ("FRAME 01 - PRE-HEAT", "Operate", 1),
                ("FRAME 02 - BELLOWS PUMP", "Operate", 13),
                ("FRAME 03 - POURING 64°", "Operate", 25),
                ("FRAME 04 - MOLD GLOW", "Operate", 37),
            ],
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, foundry_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Operate"],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon Imjin War 1592 Foundry GLB & Contact Sheet.")
    parser.add_argument("--out-glb", required=True, help="Output .glb file path")
    parser.add_argument("--out-sheet", default=None, help="Optional output contact sheet .png path")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_foundry(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
