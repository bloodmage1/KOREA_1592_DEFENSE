#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Asset Builder — `ruin_2x2` (Round 2 Refinement)
Historical Concept: 왜군 방화·약탈 민가 소형 폐허 (War-Burned Joseon Choga/Hanok House Ruin, 2x2m)
  - Jagged fire-eaten Choga straw thatch (`타다 남은 초가지붕`) with dark soot/charred transition band,
    tiered frayed straw eaves, subtle `새끼줄` rope cords, slim frayed `용마름` ridge, and frayed charred rear-eave remnants
  - Near-black charcoal rafters (`검게 탄 서까래`), fractured V-sagging `대들보` cross-beam, and bare charred `사립문` gate frame
  - Weathered ochre mud walls (`황토벽`) with jagged collapsed wattle-and-daub breaches (`외엮기 심재`), soot plumes above, & rubble below
  - Lowered collapsed SE courtyard `토담` wall with irregular tumbled fieldstones/mud chunks so glossy dark-brown broken `옹기` jars
    and ceramic shards read clearly in both NE (45°) and SE (135°) views
  - Low organic cool-ash & dark-charcoal firepit mound + burned `마루` dotted with intense incandescent vermilion-orange & yellow-core coals
  - Strict zero-green-slime historical 1592 palette; footprint <= 2.0m x 2.0m; triangles <= 2500; |min_y| <= 0.018.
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
# GEOMETRY SCULPTING HELPERS
# ==============================================================================

def _place_bm(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    rot_m = Euler(
        (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])),
        "XYZ",
    ).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))


def _add_scorched_compound_pad(
    mat_earth: bpy.types.Material,
    mat_soot_ground: bpy.types.Material,
    mat_cool_ash: bpy.types.Material,
    mat_curb: bpy.types.Material,
) -> bpy.types.Object:
    """
    2x2m (`1.92m x 1.92m`) grounded compound pad (`min_z = 0.0`) with distinct dark soot &
    cool-grey ash zones beneath the burned roof half, around the courtyard firepit, and near breaches
    to break up warm ochre monochrome.
    """
    bm = bmesh.new()
    nx, ny = 9, 9
    hw, hd = 0.955, 0.955
    top_h = 0.036

    top_v: List[List[bmesh.types.BMVert]] = []
    bot_v: List[List[bmesh.types.BMVert]] = []

    for iy in range(ny):
        fy = -1.0 + (2.0 * iy) / float(ny - 1)
        rt, rb = [], []
        for ix in range(nx):
            fx = -1.0 + (2.0 * ix) / float(nx - 1)
            px = fx * hw
            py = fy * hd
            is_edge = (ix in (0, nx - 1)) or (iy in (0, ny - 1))
            if is_edge:
                zz = top_h * 0.66
            else:
                undul = 0.007 * math.sin(px * 4.1 + py * 2.7) + 0.005 * math.cos(px * 3.2 - py * 4.5)
                zz = top_h + undul
            rt.append(bm.verts.new((px, py, zz)))
            rb.append(bm.verts.new((px * 1.006, py * 1.006, 0.0)))
        top_v.append(rt)
        bot_v.append(rb)

    # Material indices: 0=weathered earth, 1=near-black soot ground, 2=cool grey ash, 3=dark stone curb
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v00, v10 = top_v[iy][ix], top_v[iy][ix + 1]
            v11, v01 = top_v[iy + 1][ix + 1], top_v[iy + 1][ix]
            cx = 0.25 * (v00.co.x + v10.co.x + v11.co.x + v01.co.x)
            cy = 0.25 * (v00.co.y + v10.co.y + v11.co.y + v01.co.y)
            f_top = bm.faces.new((v00, v10, v11, v01))

            dist_pit = math.hypot(cx - 0.35, cy + 0.22)
            under_burned_roof = (-0.94 < cx < 0.16 and -0.88 < cy < 0.12)
            near_breach = (cx < -0.75 and 0.12 < cy < 0.65) or (-0.70 < cx < -0.15 and cy > 0.72)

            if dist_pit < 0.28 or (-0.82 < cx < 0.08 and -0.78 < cy < 0.04):
                f_top.material_index = 1  # deep black soot under burned room & fire core
            elif dist_pit < 0.50 or under_burned_roof or near_breach:
                f_top.material_index = 2  # cool grey ash halo around firepit & burned eaves
            elif abs(cx) > 0.84 or abs(cy) > 0.84:
                f_top.material_index = 3
            else:
                f_top.material_index = 0

            f_bot = bm.faces.new((bot_v[iy][ix], bot_v[iy + 1][ix], bot_v[iy + 1][ix + 1], bot_v[iy][ix + 1]))
            f_bot.material_index = 3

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
        f_side = bm.faces.new((bot_v[iy0][ix0], bot_v[iy1][ix1], top_v[iy1][ix1], top_v[iy0][ix0]))
        f_side.material_index = 3

    return C.create_mesh_obj(
        "compound_pad",
        bm,
        material=[mat_earth, mat_soot_ground, mat_cool_ash, mat_curb],
    )


def _add_irregular_rock_or_coal(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    seed: float,
    material: bpy.types.Material,
    flatten_bottom: float = 0.55,
) -> bpy.types.Object:
    """Crisp 20-triangle organic split fieldstone, fallen mud chunk, or glowing ember coal."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=0, radius=0.52)
    sx, sy, sz = size
    for idx, v in enumerate(bm.verts):
        jx = 1.0 + 0.22 * math.sin(seed * 7.3 + idx * 3.1)
        jy = 1.0 + 0.20 * math.cos(seed * 5.7 + idx * 2.3)
        jz = 1.0 + 0.18 * math.sin(seed * 4.1 - idx * 1.9)
        v.co.x *= sx * jx
        v.co.y *= sy * jy
        if v.co.z < 0.0:
            v.co.z *= sz * flatten_bottom
        else:
            v.co.z *= sz * jz
    _place_bm(bm, center=center, rot_deg=rot_deg)
    return C.create_mesh_obj(name, bm, material=material)


def _extrude_wall_poly_2d(
    name: str,
    loops_2d: Sequence[Sequence[Tuple[float, float]]],
    holes_2d: Sequence[Sequence[Tuple[float, float]]],
    thickness: float,
    plane: str,
    plane_coord: float,
    mat_main: bpy.types.Material,
    mat_edge: Optional[bpy.types.Material] = None,
    mat_soot_top: Optional[bpy.types.Material] = None,
    soot_zones_2d: Optional[Sequence[Tuple[float, float, float, float]]] = None,
) -> bpy.types.Object:
    """
    Build a solid 3D mud/plaster wall panel from 2D polygons (`XZ` at fixed `Y`, or `YZ` at fixed `X`).
    Supports jagged tops, gable slopes, jagged collapsed breaches, and localized soot darkening zones.
    """
    bm = bmesh.new()
    ht = 0.5 * float(thickness)
    mats = [mat_main]
    edge_idx = 0
    if mat_edge is not None:
        edge_idx = len(mats)
        mats.append(mat_edge)
    soot_idx = edge_idx
    if mat_soot_top is not None:
        soot_idx = len(mats)
        mats.append(mat_soot_top)

    boundary_edges: List[bmesh.types.BMEdge] = []
    for poly in list(loops_2d) + list(holes_2d):
        p_verts = []
        for u, v in poly:
            if plane == "XZ":
                p_verts.append(bm.verts.new((u, plane_coord - ht, v)))
            else:
                p_verts.append(bm.verts.new((plane_coord - ht, u, v)))
        for i in range(len(p_verts)):
            ni = (i + 1) % len(p_verts)
            boundary_edges.append(bm.edges.new((p_verts[i], p_verts[ni])))

    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=boundary_edges)

    def _pt_in_poly(pu: float, pv: float, poly: Sequence[Tuple[float, float]]) -> bool:
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            ui, vi = poly[i]
            uj, vj = poly[j]
            if ((vi > pv) != (vj > pv)) and (pu < (uj - ui) * (pv - vi) / ((vj - vi) + 1e-12) + ui):
                inside = not inside
            j = i
        return inside

    to_del = []
    for f in list(bm.faces):
        c = f.calc_center_median()
        cu, cv = (c.x, c.z) if plane == "XZ" else (c.y, c.z)
        for hpoly in holes_2d:
            if _pt_in_poly(cu, cv, hpoly):
                to_del.append(f)
                break
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    def _in_soot_zone(f_obj: bmesh.types.BMFace) -> bool:
        if not soot_zones_2d:
            return False
        c = f_obj.calc_center_median()
        cu, cv = (c.x, c.z) if plane == "XZ" else (c.y, c.z)
        for u0, u1, v0, v1 in soot_zones_2d:
            if u0 <= cu <= u1 and v0 <= cv <= v1:
                return True
        return False

    for f in bm.faces:
        f.material_index = soot_idx if _in_soot_zone(f) else 0

    front_faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=front_faces)
    ext_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    ext_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
    delta = Vector((0.0, float(thickness), 0.0)) if plane == "XZ" else Vector((float(thickness), 0.0, 0.0))
    bmesh.ops.translate(bm, verts=ext_verts, vec=delta)

    ext_set = set(ext_faces)
    front_set = set(front_faces)
    for f in bm.faces:
        if f in ext_set:
            f.material_index = soot_idx if _in_soot_zone(f) else 0
        elif f not in front_set:
            f.material_index = soot_idx if _in_soot_zone(f) else edge_idx

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return C.create_mesh_obj(name, bm, material=mats)


def _add_jagged_burned_choga_thatch(
    mat_thatch: bpy.types.Material,
    mat_reed: bpy.types.Material,
    mat_singed_straw: bpy.types.Material,
    mat_charred_straw: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sculpt an organic, non-boxy, tiered half-burned Choga straw thatch roof (`타다 남은 초가지붕`):
      - Broken up into layered overlapping straw eave tiers & deep jagged V-shaped fire cutaways
      - Distinct dark soot/charred material band (`mat_charred_straw` + `mat_singed_straw`) transitioning
        between golden straw and exposed near-black rafters
      - Delicate thin `새끼줄` straw rope ridges (`radius = 0.006m`) instead of thick bars
      - Slim, rough-textured `용마름` woven straw ridge cap frayed at the burned end
      - Crisp frayed charred straw-bundle remnants along the rear-left (`-X`) eave (no smooth melted lump!).
    """
    objs: List[bpy.types.Object] = []
    ridge_x = -0.42
    mats_thatch = [mat_thatch, mat_reed, mat_singed_straw, mat_charred_straw]

    def _roof_z(au: float) -> float:
        # Crisp Joseon thatch slope: pitched near ridge, slightly flared at eave (never a boxy loaf)
        return 1.445 - 0.575 * (au ** 1.06) + 0.018 * math.sin(au * math.pi)

    # 1. Main North Surviving Thatch with Deep Jagged Fire Cutaways & Dark Charred Band
    bm = bmesh.new()
    nu = 13  # high angular resolution across slope for jagged saw-tooth straw tongues!
    nv = 8   # packed rows near fire edge for crisp charred -> singed -> golden straw transition

    # Irregular per-column fire-edge Y positions (`su` from -1 at -X eave to +1 at +X eave):
    # Creates dramatic jagged V-notches & straw tongues jutting over the rafters!
    fire_y_profile = [
        0.05,  # iu=0: -X lower eave tongue
        0.22,  # iu=1: deep fire bite on -X lower slope
        0.10,  # iu=2: frayed straw tongue
        0.26,  # iu=3: fire notch
        0.13,  # iu=4: upper -X slope
        0.21,  # iu=5: near ridge -X
        0.15,  # iu=6: ridge
        0.28,  # iu=7: deep fire cutaway on +X upper slope
        0.14,  # iu=8: hanging straw tongue on +X mid slope
        0.36,  # iu=9: deep burned hole on +X mid-lower slope (exposes rafters in 45°/135°!)
        0.20,  # iu=10: straw tuft
        0.33,  # iu=11: burnt notch near +X eave
        0.16,  # iu=12: +X eave corner overhang
    ]
    # Non-uniform V fractions so rows 0..1 form a clear, jagged dark soot/charred transition band!
    tv_steps = [0.00, 0.14, 0.27, 0.43, 0.58, 0.73, 0.87, 1.00]

    top_g: List[List[bmesh.types.BMVert]] = []
    bot_g: List[List[bmesh.types.BMVert]] = []

    for iv, tv in enumerate(tv_steps):
        row_t, row_b = [], []
        for iu in range(nu):
            su = -1.0 + (2.0 * iu) / float(nu - 1)
            au = abs(su)

            y0 = fire_y_profile[iu]
            # Irregular frayed north gable eave (`+Y`) so eave isn't laser-straight
            y1 = 0.90 - 0.025 * au + 0.018 * math.sin(iu * 2.7)
            py = y0 + tv * (y1 - y0)

            # Slight organic eave flutter in X
            eave_flutter = 0.014 * math.sin(iv * 2.3 + iu * 1.7) if iu in (0, nu - 1) else 0.0
            px = ridge_x + su * (0.565 + eave_flutter)
            bz = _roof_z(au)

            # Tiered overlapping straw courses (`이엉 단차`) + thin frayed burnt edge
            fire_taper = 0.28 if iv == 0 else (0.58 if iv == 1 else min(1.0, 0.78 + 0.25 * tv))
            tier_ridge = 0.016 * ((1.0 - au * 3.0) % 1.0) if au > 0.15 else 0.006
            flutter_z = 0.010 * math.cos(iu * 3.1 + iv * 2.0)
            thick = (0.068 * fire_taper) + tier_ridge * fire_taper + flutter_z * 0.5

            row_t.append(bm.verts.new((px, py, bz + thick)))
            row_b.append(bm.verts.new((px * 0.994 + ridge_x * 0.006, py, bz - 0.005)))
        top_g.append(row_t)
        bot_g.append(row_b)

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            f_t = bm.faces.new((top_g[iv][iu], top_g[iv][iu + 1], top_g[iv + 1][iu + 1], top_g[iv + 1][iu]))
            if iv == 0:
                # Deep soot-blackened charred straw margin right against the exposed rafters
                f_t.material_index = 3
            elif iv == 1:
                # Scorched dark-brown / charcoal transition band
                f_t.material_index = 3 if (iu in (1, 7, 8, 9, 11)) else 2
            elif iv == 2 and iu in (8, 9, 10):
                # Extra scorch tongue licking up the +X courtyard-facing slope (matches 45°/135° Nano sheet!)
                f_t.material_index = 2
            elif iu in (0, nu - 2) or iv == nv - 2:
                # Weathered reed shade along lower eaves & gable fringe
                f_t.material_index = 1
            else:
                f_t.material_index = 0

            f_b = bm.faces.new((bot_g[iv][iu], bot_g[iv + 1][iu], bot_g[iv + 1][iu + 1], bot_g[iv][iu + 1]))
            f_b.material_index = 3 if iv <= 1 else 2

    per: List[Tuple[int, int]] = []
    for iu in range(nu - 1):
        per.append((0, iu))
    for iv in range(nv - 1):
        per.append((iv, nu - 1))
    for iu in range(nu - 1, 0, -1):
        per.append((nv - 1, iu))
    for iv in range(nv - 1, 0, -1):
        per.append((iv, 0))

    for k in range(len(per)):
        v0, u0 = per[k]
        v1, u1 = per[(k + 1) % len(per)]
        fe = bm.faces.new((bot_g[v0][u0], bot_g[v1][u1], top_g[v1][u1], top_g[v0][u0]))
        fe.material_index = 3 if (v0 == 0 or v1 == 0) else 1

    # Keep flat/faceted shading across jagged fire edge & tiered straw courses so it reads fibrous, NOT pillowy!
    thatch_main = C.create_mesh_obj("choga_thatch_north", bm, material=mats_thatch)
    for p in thatch_main.data.polygons:
        p.use_smooth = False
    objs.append(thatch_main)

    # 2. Subtle Thin `새끼줄` Straw Rope Cords (`radius = 0.0075m`, sitting cleanly atop thatch surface)
    for r_i, ry_rope in enumerate((0.42, 0.62, 0.80)):
        rope_pts = [
            (ridge_x - 0.56, ry_rope, _roof_z(0.98) + 0.082),
            (ridge_x - 0.28, ry_rope, _roof_z(0.49) + 0.088),
            (ridge_x, ry_rope, _roof_z(0.0) + 0.084),
            (ridge_x + 0.28, ry_rope, _roof_z(0.49) + 0.088),
            (ridge_x + 0.56, ry_rope, _roof_z(0.98) + 0.082),
        ]
        bm_rp = bmesh.new()
        r_rad = 0.0075
        p_vecs = [Vector(p) for p in rope_pts]
        rp_rings = []
        for idx_p, pv in enumerate(p_vecs):
            tang = (p_vecs[min(len(p_vecs) - 1, idx_p + 1)] - p_vecs[max(0, idx_p - 1)]).normalized()
            n1 = Vector((0.0, 1.0, 0.0))
            n2 = tang.cross(n1).normalized()
            rp_rings.append([
                bm_rp.verts.new(pv + n1 * r_rad),
                bm_rp.verts.new(pv + n2 * r_rad),
                bm_rp.verts.new(pv - n1 * r_rad),
                bm_rp.verts.new(pv - n2 * r_rad),
            ])
        for i_s in range(len(rp_rings) - 1):
            for k_s in range(4):
                nk_s = (k_s + 1) % 4
                bm_rp.faces.new((rp_rings[i_s][k_s], rp_rings[i_s][nk_s], rp_rings[i_s + 1][nk_s], rp_rings[i_s + 1][k_s]))
        bm_rp.faces.new(list(reversed(rp_rings[0])))
        bm_rp.faces.new(rp_rings[-1])
        bmesh.ops.recalc_face_normals(bm_rp, faces=list(bm_rp.faces))
        objs.append(C.create_mesh_obj(f"choga_rope_{r_i}", bm_rp, material=mat_singed_straw))

    for side_s, nm_s in ((-0.50, "w"), (+0.50, "e")):
        au = abs(side_s)
        rx = ridge_x + side_s * 0.565
        rz = _roof_z(au) + 0.088
        objs.append(C.add_chamfered_beam(
            f"choga_long_rope_{nm_s}",
            size=(0.013, 0.54, 0.012),
            center=(rx, 0.60, rz),
            chamfer=0.003,
            material=mat_singed_straw,
        ))

    # 3. Slim, Angular Woven `용마름` Ridge Cap (tapered & charred at south fire end, NOT a bulky cylinder!)
    bm_rg = bmesh.new()
    ny_r = 7
    r_loops: List[List[bmesh.types.BMVert]] = []
    # Crisp 5-point pitched saddle profile hugging the ridge peak
    prof_xz = [(-0.078, -0.015), (-0.048, +0.024), (0.0, +0.038), (+0.048, +0.024), (+0.078, -0.015)]
    for j in range(ny_r):
        ty = j / float(ny_r - 1)
        yy = 0.14 + ty * 0.77
        sc = 0.45 if j == 0 else (0.78 if j == 1 else 1.0)
        jit = 0.006 * math.sin(j * 3.1)
        ring = []
        for dx, dz in prof_xz:
            ring.append(bm_rg.verts.new((ridge_x + dx * sc + jit, yy, 1.505 + dz * sc)))
        r_loops.append(ring)

    for j in range(ny_r - 1):
        for i in range(len(prof_xz) - 1):
            f = bm_rg.faces.new((r_loops[j][i], r_loops[j + 1][i], r_loops[j + 1][i + 1], r_loops[j][i + 1]))
            f.material_index = 3 if j == 0 else (2 if j == 1 else (1 if (j % 2 == 1) else 0))
        bm_rg.faces.new((r_loops[j][0], r_loops[j][-1], r_loops[j + 1][-1], r_loops[j + 1][0])).material_index = 2
    bm_rg.faces.new(list(reversed(r_loops[0]))).material_index = 3
    bm_rg.faces.new(r_loops[-1]).material_index = 1
    ridge_obj = C.create_mesh_obj("choga_yongmareum", bm_rg, material=mats_thatch)
    objs.append(ridge_obj)

    # 4. Frayed Charred Straw Bundle Remnants along Rear-Left (`-X`) Eave (`225° / 315°` views)
    # Replaces the smooth melted lump with 6 distinct jagged, thin, scorched straw-sheaf remnants!
    eave_tufts = [
        # (y_center, y_width, slope_reach_up, tilt_z, mat_lower, mat_tip)
        (-0.80, 0.16, 0.24, -4.0, mat_reed, mat_singed_straw),
        (-0.65, 0.15, 0.30, +5.0, mat_singed_straw, mat_charred_straw),
        (-0.51, 0.13, 0.19, -6.0, mat_charred_straw, mat_charred_straw),
        (-0.37, 0.16, 0.26, +3.0, mat_reed, mat_charred_straw),
        (-0.22, 0.14, 0.21, -5.0, mat_singed_straw, mat_charred_straw),
        (-0.07, 0.13, 0.28, +4.0, mat_charred_straw, mat_charred_straw),
    ]
    for t_i, (ty_c, ty_w, reach, t_ang, m_lo, m_hi) in enumerate(eave_tufts):
        bm_t = bmesh.new()
        # Tapered jagged wedge sheaf lying along the -X eave slope (-47 deg)
        hw_y = 0.5 * ty_w
        v_eave_l = bm_t.verts.new((-0.975, ty_c - hw_y, 0.855))
        v_eave_r = bm_t.verts.new((-0.975, ty_c + hw_y, 0.855))
        v_mid_l = bm_t.verts.new((-0.975 + reach * 0.55, ty_c - hw_y * 0.82, 0.855 + reach * 0.58))
        v_mid_r = bm_t.verts.new((-0.975 + reach * 0.55, ty_c + hw_y * 0.82, 0.855 + reach * 0.58))
        # Jagged burnt upper tip
        v_tip = bm_t.verts.new((-0.975 + reach, ty_c + 0.02 * math.sin(t_i * 2.5), 0.855 + reach * 1.05))

        f0 = bm_t.faces.new((v_eave_l, v_eave_r, v_mid_r, v_mid_l))
        f0.material_index = 0
        f1 = bm_t.faces.new((v_mid_l, v_mid_r, v_tip))
        f1.material_index = 1

        # Extrude thin 2.6cm straw bundle thickness
        res = bmesh.ops.extrude_face_region(bm_t, geom=list(bm_t.faces))
        ext_v = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm_t, verts=ext_v, vec=Vector((-0.014, 0.004 * math.sin(t_ang), 0.026)))
        bmesh.ops.recalc_face_normals(bm_t, faces=list(bm_t.faces))
        objs.append(C.create_mesh_obj(f"rear_eave_straw_tuft_{t_i}", bm_t, material=[m_lo, m_hi]))

    return objs


def _add_broken_onggi_jar(
    name: str,
    radius_belly: float,
    height: float,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    break_depth: float,
    break_angle_deg: float,
    mat_glaze: bpy.types.Material,
    mat_clay_core: bpy.types.Material,
) -> bpy.types.Object:
    """
    Sculpt an authentic hollow double-walled Joseon glazed `옹기` jar with plump belly,
    neck collar, rolled mouth lip, and a jagged smashed V-breach missing from the upper rim.
    """
    bm = bmesh.new()
    n_az = 12
    rb = float(radius_belly)
    hh = float(height)
    wall_t = max(0.016, rb * 0.11)
    brk_rad = math.radians(break_angle_deg)

    prof = [
        (0.56, 0.00),
        (0.84, 0.22),
        (1.00, 0.52),
        (0.88, 0.78),
        (0.68, 0.92),
        (0.76, 1.00),
    ]
    n_r = len(prof)

    out_rings: List[List[bmesh.types.BMVert]] = []
    in_rings: List[List[bmesh.types.BMVert]] = []

    for ri, (rf, zf) in enumerate(prof):
        ro = rb * rf
        row_o, row_i = [], []
        for k in range(n_az):
            ang = (2.0 * math.pi * k) / float(n_az)
            d_ang = abs(math.atan2(math.sin(ang - brk_rad), math.cos(ang - brk_rad)))
            notch = max(0.0, 1.0 - d_ang / 1.35)
            jag = 0.08 * math.sin(k * 3.7) * notch
            max_zf = 1.0 - float(break_depth) * (notch ** 1.3) + jag
            cur_zf = min(zf, max(0.18, max_zf))
            eff_ro = ro * (0.94 + 0.06 * (cur_zf / max(0.05, zf))) if zf > 0.05 else ro
            eff_ri = max(0.025, eff_ro - wall_t)
            zz_o = hh * cur_zf
            zz_i = max(wall_t * 1.1, hh * cur_zf - (0.005 if ri < n_r - 1 else 0.0))

            ca, sa = math.cos(ang), math.sin(ang)
            row_o.append(bm.verts.new((eff_ro * ca, eff_ro * sa, zz_o)))
            row_i.append(bm.verts.new((eff_ri * ca, eff_ri * sa, zz_i)))
        out_rings.append(row_o)
        in_rings.append(row_i)

    for ri in range(n_r - 1):
        for k in range(n_az):
            nk = (k + 1) % n_az
            bm.faces.new((out_rings[ri][k], out_rings[ri][nk], out_rings[ri + 1][nk], out_rings[ri + 1][k])).material_index = 0
            bm.faces.new((in_rings[ri][nk], in_rings[ri][k], in_rings[ri + 1][k], in_rings[ri + 1][nk])).material_index = 0

    for k in range(n_az):
        nk = (k + 1) % n_az
        ang_mid = (2.0 * math.pi * (k + 0.5)) / float(n_az)
        d_ang = abs(math.atan2(math.sin(ang_mid - brk_rad), math.cos(ang_mid - brk_rad)))
        is_fractured = d_ang < 1.15 and break_depth > 0.08
        fr = bm.faces.new((out_rings[-1][k], out_rings[-1][nk], in_rings[-1][nk], in_rings[-1][k]))
        fr.material_index = 1 if is_fractured else 0

    bm.faces.new(list(reversed(out_rings[0]))).material_index = 0
    bm.faces.new(in_rings[0]).material_index = 0

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    _place_bm(bm, center=center, rot_deg=rot_deg)
    obj = C.create_mesh_obj(name, bm, material=[mat_glaze, mat_clay_core])
    for p in obj.data.polygons:
        p.use_smooth = (p.material_index == 0)
    return obj


def _add_onggi_shard(
    name: str,
    radius: float,
    arc_deg: float,
    height: float,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    mat_glaze: bpy.types.Material,
    mat_clay_core: bpy.types.Material,
) -> bpy.types.Object:
    """Curved 3D broken Onggi pottery shard (`옹기 파편`, ~16 tris)."""
    bm = bmesh.new()
    n_seg = 4
    wt = 0.015
    arc_r = math.radians(arc_deg)
    vo_bot, vo_top, vi_bot, vi_top = [], [], [], []
    for i in range(n_seg + 1):
        t = i / float(n_seg)
        ang = -0.5 * arc_r + t * arc_r
        h_top = height * (0.42 + 0.58 * math.sin(t * math.pi))
        h_bot = height * 0.14 * math.sin(t * math.pi * 2.0)
        ca, sa = math.cos(ang), math.sin(ang)
        vo_bot.append(bm.verts.new((radius * ca, radius * sa, h_bot)))
        vo_top.append(bm.verts.new(((radius * 0.94) * ca, (radius * 0.94) * sa, h_top)))
        vi_bot.append(bm.verts.new(((radius - wt) * ca, (radius - wt) * sa, h_bot)))
        vi_top.append(bm.verts.new(((radius * 0.94 - wt) * ca, (radius * 0.94 - wt) * sa, h_top)))

    for i in range(n_seg):
        bm.faces.new((vo_bot[i], vo_bot[i + 1], vo_top[i + 1], vo_top[i])).material_index = 0
        bm.faces.new((vi_bot[i + 1], vi_bot[i], vi_top[i], vi_top[i + 1])).material_index = 0
        bm.faces.new((vo_top[i], vo_top[i + 1], vi_top[i + 1], vi_top[i])).material_index = 1
        bm.faces.new((vi_bot[i], vi_bot[i + 1], vo_bot[i + 1], vo_bot[i])).material_index = 1
    bm.faces.new((vi_bot[0], vo_bot[0], vo_top[0], vi_top[0])).material_index = 1
    bm.faces.new((vo_bot[-1], vi_bot[-1], vi_top[-1], vo_top[-1])).material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    _place_bm(bm, center=center, rot_deg=rot_deg)
    obj = C.create_mesh_obj(name, bm, material=[mat_glaze, mat_clay_core])
    for p in obj.data.polygons:
        p.use_smooth = (p.material_index == 0)
    return obj


def _add_smoldering_ash_pit(
    center_xy: Tuple[float, float],
    base_z: float,
    radius: float,
    height: float,
    mat_ash_charcoal: bpy.types.Material,
    mat_cool_ash: bpy.types.Material,
    mat_ember_vermilion: bpy.types.Material,
    mat_ember_yellow: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sculpt a low, irregular cool-grey ash & dark-charcoal bed (`height = 0.068m` — NO steep
    origami pyramid and ZERO flat emissive triangle cutouts!) dotted with small, intense
    incandescent vermilion-orange and yellow-core glowing coal chunks nestled among charcoal clods.
    """
    objs: List[bpy.types.Object] = []
    cx, cy = center_xy

    # 1. Low organic 100%-ash-and-charcoal mound (outer cool grey ash -> inner dark charcoal bed)
    bm = bmesh.new()
    n_az = 16
    r_specs = [
        (1.08, 0.002),  # 0: feathered cool-ash skirt
        (0.78, 0.34),   # 1: bumpy grey cinder slope
        (0.46, 0.78),   # 2: dark charcoal bed
        (0.20, 0.94),   # 3: irregular central charcoal hollow
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    for ri, (rf, zf) in enumerate(r_specs):
        row = []
        for k in range(n_az):
            ang = (2.0 * math.pi * k) / float(n_az)
            wob = 1.0 + 0.16 * math.sin(k * 3.0 + ri * 1.9) + 0.09 * math.cos(k * 5.0 - ri)
            rr = radius * rf * wob
            zz = base_z + height * zf * (0.86 + 0.18 * math.sin(k * 2.0 + ri * 2.1))
            row.append(bm.verts.new((cx + rr * math.cos(ang), cy + rr * math.sin(ang), zz)))
        rings.append(row)

    center_v = bm.verts.new((cx + 0.01, cy - 0.01, base_z + height * 0.86))

    for ri in range(len(rings) - 1):
        for k in range(n_az):
            nk = (k + 1) % n_az
            f = bm.faces.new((rings[ri][k], rings[ri][nk], rings[ri + 1][nk], rings[ri + 1][k]))
            # Outer ring = cool grey ash (1); inner bed = dark charcoal (0) with mottled ash pockets
            if ri == 0:
                f.material_index = 1
            elif ri == 1:
                f.material_index = 1 if (k % 3 != 0) else 0
            else:
                f.material_index = 0

    for k in range(n_az):
        nk = (k + 1) % n_az
        bm.faces.new((rings[-1][k], rings[-1][nk], center_v)).material_index = 0

    bm.faces.new(list(reversed(rings[0]))).material_index = 1
    mound = C.create_mesh_obj("courtyard_ash_mound", bm, material=[mat_ash_charcoal, mat_cool_ash])
    for p in mound.data.polygons:
        p.use_smooth = True
    objs.append(mound)

    # 2. Cool-ash & dark-charcoal clods breaking up the perimeter
    perimeter_cinders = [
        (cx - 0.20, cy - 0.11, base_z + 0.025, (0.095, 0.075, 0.042), mat_cool_ash),
        (cx + 0.21, cy - 0.07, base_z + 0.025, (0.100, 0.075, 0.040), mat_ash_charcoal),
        (cx + 0.13, cy + 0.18, base_z + 0.025, (0.090, 0.080, 0.042), mat_cool_ash),
        (cx - 0.16, cy + 0.15, base_z + 0.024, (0.100, 0.075, 0.038), mat_ash_charcoal),
        (cx + 0.03, cy - 0.21, base_z + 0.022, (0.085, 0.070, 0.036), mat_cool_ash),
    ]
    for idx, (ex, ey, ez, esz, emat) in enumerate(perimeter_cinders):
        objs.append(_add_irregular_rock_or_coal(
            f"ash_cinder_{idx}",
            size=esz,
            center=(ex, ey, ez),
            rot_deg=(14.0 * idx, -19.0 * idx, 41.0 * idx),
            seed=idx + 2.7,
            material=emat,
        ))

    # 3. Prominent incandescent vermilion-orange & yellow-gold core ember coals nestled in the charcoal bed!
    ember_coals = [
        # Intense yellow-gold hot core coals at center crevices
        (cx - 0.03, cy - 0.02, base_z + height * 0.96, (0.072, 0.052, 0.038), mat_ember_yellow),
        (cx + 0.05, cy + 0.03, base_z + height * 0.94, (0.068, 0.050, 0.036), mat_ember_yellow),
        (cx + 0.01, cy - 0.08, base_z + height * 0.88, (0.062, 0.046, 0.034), mat_ember_yellow),
        (cx - 0.06, cy + 0.06, base_z + height * 0.86, (0.056, 0.042, 0.032), mat_ember_yellow),
        # Surrounding fiery vermilion-orange glowing coals dotted across the dark charcoal bed
        (cx - 0.10, cy + 0.02, base_z + height * 0.82, (0.088, 0.064, 0.040), mat_ember_vermilion),
        (cx + 0.10, cy - 0.04, base_z + height * 0.80, (0.090, 0.062, 0.040), mat_ember_vermilion),
        (cx - 0.05, cy - 0.11, base_z + height * 0.74, (0.082, 0.060, 0.038), mat_ember_vermilion),
        (cx + 0.05, cy + 0.10, base_z + height * 0.76, (0.080, 0.058, 0.038), mat_ember_vermilion),
        (cx - 0.13, cy - 0.05, base_z + height * 0.66, (0.072, 0.052, 0.034), mat_ember_vermilion),
        (cx + 0.13, cy + 0.05, base_z + height * 0.64, (0.070, 0.050, 0.034), mat_ember_vermilion),
    ]
    for idx, (ex, ey, ez, esz, emat) in enumerate(ember_coals):
        objs.append(_add_irregular_rock_or_coal(
            f"incandescent_coal_{idx}",
            size=esz,
            center=(ex, ey, ez),
            rot_deg=(21.0 * idx, -27.0 * idx, 53.0 * idx),
            seed=idx + 9.1,
            material=emat,
        ))

    return objs


# ==============================================================================
# MAIN ASSET BUILDER
# ==============================================================================

def build_ruin_2x2(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Sculpt, ground, bake vertex-color AO, optionally render 4-way ortho contact sheet,
    and export + binary-audit Imjin War `ruin_2x2` (`<= 2500` triangles, `|min_y| <= 0.018`).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris("ruin_2x2")

    # --------------------------------------------------------------------------
    # 1. AUTHENTIC 1592 JOSEON / IMJIN WAR PBR PALETTE (HIGH VALUE CONTRAST, ZERO GREEN!)
    # --------------------------------------------------------------------------
    mat_earth = C.custom_pbr_material(
        "joseon_weathered_soil",
        base_hex="#685643",
        metallic=0.0,
        roughness=0.92,
        noise_scale=18.0,
        color_var=0.22,
        bump_strength=0.26,
        voronoi_mix=0.32,
    )
    mat_cool_ash = C.custom_pbr_material(
        "joseon_cool_grey_ash",
        base_hex="#4C4A48",
        metallic=0.0,
        roughness=0.95,
        noise_scale=24.0,
        color_var=0.24,
        bump_strength=0.30,
        voronoi_mix=0.44,
    )
    mat_curb = C.get_pbr_material("dark_granite")
    mat_granite = C.get_pbr_material("korean_granite")

    # Sun-bleached warm Joseon mud plaster contrasting against dark soot & near-black charcoal rafters
    mat_ochre_wall = C.custom_pbr_material(
        "joseon_ochre_wall_weathered",
        base_hex="#C6A16E",
        metallic=0.0,
        roughness=0.86,
        noise_scale=15.0,
        color_var=0.20,
        bump_strength=0.24,
        voronoi_mix=0.24,
    )
    mat_ochre_broken = C.get_pbr_material("ochre_mud")
    mat_soot_plaster = C.custom_pbr_material(
        "joseon_wall_soot_scorch",
        base_hex="#2D241E",
        metallic=0.0,
        roughness=0.93,
        noise_scale=20.0,
        color_var=0.24,
        bump_strength=0.28,
        voronoi_mix=0.34,
    )

    # Weathered dark pine + near-black charcoal burned rafters (eliminates bright clean orange timber!)
    mat_weathered_timber = C.custom_pbr_material(
        "joseon_weathered_dark_pine",
        base_hex="#4A3525",
        metallic=0.0,
        roughness=0.78,
        noise_scale=18.0,
        color_var=0.20,
        bump_strength=0.24,
        voronoi_mix=0.14,
    )
    mat_charred_beam = C.custom_pbr_material(
        "joseon_near_black_rafter",
        base_hex="#1F1916",
        metallic=0.01,
        roughness=0.88,
        noise_scale=22.0,
        color_var=0.18,
        bump_strength=0.28,
        voronoi_mix=0.20,
    )
    mat_deep_charcoal = C.custom_pbr_material(
        "joseon_deep_soot_charcoal",
        base_hex="#151312",
        metallic=0.0,
        roughness=0.94,
        noise_scale=24.0,
        color_var=0.20,
        bump_strength=0.30,
        voronoi_mix=0.36,
    )

    mat_thatch = C.get_pbr_material("thatch_straw")
    mat_reed = C.get_pbr_material("thatch_reed")
    mat_singed_straw = C.custom_pbr_material(
        "joseon_singed_straw",
        base_hex="#43301F",
        metallic=0.0,
        roughness=0.92,
        noise_scale=26.0,
        color_var=0.24,
        bump_strength=0.30,
        voronoi_mix=0.26,
    )
    mat_wattle_dark = C.custom_pbr_material(
        "joseon_charred_wattle_stick",
        base_hex="#2B221A",
        metallic=0.0,
        roughness=0.86,
        noise_scale=22.0,
        color_var=0.18,
        bump_strength=0.20,
    )

    mat_onggi = C.custom_pbr_material(
        "joseon_onggi_lustrous",
        base_hex="#4F2B18",
        metallic=0.06,
        roughness=0.21,
        noise_scale=18.0,
        color_var=0.15,
        bump_strength=0.07,
        voronoi_mix=0.12,
    )
    mat_onggi_core = C.custom_pbr_material(
        "joseon_onggi_terracotta_fracture",
        base_hex="#825036",
        metallic=0.0,
        roughness=0.78,
        noise_scale=22.0,
        color_var=0.16,
        bump_strength=0.20,
    )

    # Dark-base incandescent coals: zero blue fill-light bounce (no salmon pink!), pure fiery vermilion & yellow-gold glow!
    mat_ember = C.custom_pbr_material(
        "joseon_incandescent_vermilion",
        base_hex="#180602",
        metallic=0.0,
        roughness=0.90,
        noise_scale=16.0,
        color_var=0.15,
        bump_strength=0.16,
        voronoi_mix=0.35,
        emission_hex="#FF4800",
        emission_strength=4.2,
        ao_mix=0.0,
    )
    mat_hot_core = C.custom_pbr_material(
        "joseon_incandescent_yellow_core",
        base_hex="#241002",
        metallic=0.0,
        roughness=0.85,
        noise_scale=14.0,
        color_var=0.12,
        bump_strength=0.10,
        voronoi_mix=0.25,
        emission_hex="#FFB814",
        emission_strength=5.6,
        ao_mix=0.0,
    )

    parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 2. COMPOUND GROUND PAD WITH DARK SOOT & COOL ASH CONTRAST ZONES
    # --------------------------------------------------------------------------
    parts.append(_add_scorched_compound_pad(
        mat_earth=mat_earth,
        mat_soot_ground=mat_deep_charcoal,
        mat_cool_ash=mat_cool_ash,
        mat_curb=mat_curb,
    ))

    # --------------------------------------------------------------------------
    # 3. COTTAGE GRANITE STONE FOUNDATION (`돌기단`)
    # --------------------------------------------------------------------------
    found_stones = [
        ((-0.66, -0.80, 0.088), (0.42, 0.13, 0.105), (0.0, 0.0, 0.5), mat_granite),
        ((-0.22, -0.80, 0.086), (0.42, 0.13, 0.105), (0.0, 1.0, -0.8), mat_curb),
        ((-0.68, +0.80, 0.088), (0.38, 0.13, 0.105), (0.0, -1.0, 1.0), mat_granite),
        ((-0.18, +0.80, 0.084), (0.36, 0.13, 0.100), (1.5, 0.0, -2.0), mat_curb),
        ((-0.84, -0.52, 0.088), (0.13, 0.46, 0.105), (0.0, 0.0, 0.0), mat_curb),
        ((-0.84, -0.02, 0.090), (0.13, 0.48, 0.110), (0.5, 0.0, 0.4), mat_granite),
        ((-0.84, +0.48, 0.086), (0.13, 0.48, 0.105), (-0.8, 0.0, -0.6), mat_granite),
        ((-0.01, +0.20, 0.088), (0.13, 0.34, 0.105), (0.0, 0.0, 0.0), mat_granite),
        ((-0.01, +0.66, 0.088), (0.13, 0.30, 0.105), (0.0, 0.0, 0.5), mat_curb),
        ((-0.42, +0.42, 0.078), (0.76, 0.72, 0.085), (0.0, 0.0, 0.0), mat_deep_charcoal),
    ]
    for idx, (f_pos, f_sz, f_rot, f_mat) in enumerate(found_stones):
        parts.append(C.add_chamfered_beam(
            f"cottage_plinth_{idx}",
            size=f_sz,
            center=f_pos,
            rot_deg=f_rot,
            chamfer=0.016,
            bevel_long_only=False,
            material=f_mat,
        ))

    # --------------------------------------------------------------------------
    # 4. SCORCHED OCHRE MUD WALLS WITH JAGGED WATTLE-AND-DAUB BREACHES & SOOT PLUMES
    # --------------------------------------------------------------------------
    # 4A. `-Y` South-West Gable Wall (`Y = -0.80`, square wooden window + soot-blackened burned gable top)
    parts.append(_extrude_wall_poly_2d(
        "wall_gable_sw",
        loops_2d=[[
            (-0.83, 0.13),
            (-0.01, 0.13),
            (-0.01, 0.90),
            (-0.14, 0.99),
            (-0.22, 0.92),  # jagged collapsed notch under burned roof
            (-0.31, 1.18),
            (-0.38, 1.14),
            (-0.43, 1.37),
            (-0.62, 1.16),
            (-0.68, 1.04),
            (-0.83, 0.94),
        ]],
        holes_2d=[[
            (-0.57, 0.43),
            (-0.27, 0.43),
            (-0.27, 0.70),
            (-0.57, 0.70),
        ]],
        thickness=0.085,
        plane="XZ",
        plane_coord=-0.80,
        mat_main=mat_ochre_wall,
        mat_edge=mat_soot_plaster,
    ))
    parts.append(C.add_chamfered_beam(
        "sw_win_dark_backing",
        size=(0.32, 0.03, 0.29),
        center=(-0.42, -0.75, 0.565),
        chamfer=0.004,
        material=mat_deep_charcoal,
    ))
    for w_nm, w_sz, w_c in (
        ("sw_win_sill", (0.37, 0.115, 0.035), (-0.42, -0.805, 0.42)),
        ("sw_win_lintel", (0.37, 0.11, 0.038), (-0.42, -0.805, 0.71)),
        ("sw_win_stile_l", (0.036, 0.105, 0.26), (-0.575, -0.805, 0.565)),
        ("sw_win_stile_r", (0.036, 0.105, 0.26), (-0.265, -0.805, 0.565)),
        ("sw_win_mullion", (0.022, 0.05, 0.24), (-0.45, -0.805, 0.56)),
    ):
        parts.append(C.add_chamfered_beam(w_nm, size=w_sz, center=w_c, chamfer=0.006, material=mat_charred_beam))

    # 4B. `+Y` Gable Wall (`Y = +0.80`, seen in 135° & 225°):
    # Deformed irregular 14-point jagged collapsed mud breach + soot darkening above + crisscrossing dark wattle sticks!
    parts.append(_extrude_wall_poly_2d(
        "wall_gable_ne_breached",
        loops_2d=[[
            (-0.83, 0.13),
            (-0.01, 0.13),
            (-0.01, 0.94),
            (-0.42, 1.40),
            (-0.83, 0.94),
        ]],
        holes_2d=[[
            (-0.66, 0.26),
            (-0.56, 0.29),  # inward jagged mud tooth
            (-0.49, 0.19),  # deep collapse toward plinth
            (-0.37, 0.25),
            (-0.27, 0.21),
            (-0.19, 0.34),
            (-0.24, 0.45),  # inward tooth
            (-0.16, 0.56),
            (-0.25, 0.72),
            (-0.34, 0.67),  # hanging mud tooth at top of breach
            (-0.43, 0.84),
            (-0.54, 0.76),
            (-0.63, 0.79),
            (-0.70, 0.55),
            (-0.62, 0.43),  # inward tooth
        ]],
        thickness=0.085,
        plane="XZ",
        plane_coord=+0.80,
        mat_main=mat_ochre_wall,
        mat_edge=mat_soot_plaster,
    ))
    # Localized soot scorch smudge directly above `+Y` jagged breach (avoids blackening entire gable peak!)
    parts.append(C.add_chamfered_beam(
        "ne_breach_soot_plume",
        size=(0.36, 0.092, 0.14),
        center=(-0.44, +0.80, 0.87),
        rot_deg=(0.0, -5.0, 0.0),
        chamfer=0.012,
        material=mat_soot_plaster,
    ))
    # Dark interior room shadow plane behind `+Y` breach so wattle sticks read crisply
    parts.append(C.add_chamfered_beam(
        "ne_breach_dark_interior",
        size=(0.64, 0.03, 0.76),
        center=(-0.43, +0.66, 0.52),
        chamfer=0.004,
        material=mat_deep_charcoal,
    ))
    # Thin crisscrossing dark wattle sticks (`외엮기 심재`) spanning the `+Y` jagged breach
    for b_i, (bx, bz, blen, bang) in enumerate((
        (-0.55, 0.52, 0.56, (0.0, 5.0, 0.0)),
        (-0.41, 0.50, 0.62, (0.0, -4.0, 0.0)),
        (-0.28, 0.48, 0.50, (0.0, 7.0, 0.0)),
        (-0.44, 0.64, 0.48, (0.0, 86.0, 0.0)),
        (-0.43, 0.46, 0.52, (0.0, 93.0, 0.0)),
        (-0.45, 0.31, 0.44, (0.0, 88.0, 0.0)),
    )):
        parts.append(C.add_chamfered_beam(
            f"ne_wattle_stick_{b_i}",
            size=(0.015, 0.015, blen),
            center=(bx, 0.80, bz),
            rot_deg=bang,
            chamfer=0.003,
            material=mat_wattle_dark,
        ))

    # 4C. `-X` Rear Wall (`X = -0.84`, seen in 225° & 315°):
    # Barred wooden lattice window in South bay + jagged non-convex collapsed mud breach in North bay with wattle sticks & soot plume!
    parts.append(_extrude_wall_poly_2d(
        "wall_back_nw",
        loops_2d=[[
            (-0.79, 0.13),
            (+0.79, 0.13),
            (+0.79, 0.94),
            (+0.16, 0.94),
            (+0.03, 0.78),  # burned collapse notch at mid-wall eave
            (-0.08, 0.88),
            (-0.22, 0.83),
            (-0.36, 0.92),
            (-0.79, 0.93),
        ]],
        holes_2d=[
            # South bay lattice window cutout
            [(-0.58, 0.44), (-0.22, 0.44), (-0.22, 0.73), (-0.58, 0.73)],
            # North bay 13-point jagged non-convex collapsed mud breach (replaces clean pentagon!)
            [
                (+0.16, 0.24),
                (+0.25, 0.27),  # inward tooth
                (+0.33, 0.17),  # collapsed down to stone plinth
                (+0.46, 0.22),
                (+0.55, 0.18),
                (+0.63, 0.32),
                (+0.57, 0.41),  # inward jagged tooth
                (+0.64, 0.51),
                (+0.53, 0.63),
                (+0.44, 0.56),  # hanging upper mud tooth
                (+0.35, 0.66),
                (+0.23, 0.57),
                (+0.19, 0.41),
            ],
        ],
        thickness=0.085,
        plane="YZ",
        plane_coord=-0.84,
        mat_main=mat_ochre_wall,
        mat_edge=mat_soot_plaster,
    ))
    # Localized soot scorch smudge directly above `-X` rear breach + under burned south eave
    parts.append(C.add_chamfered_beam(
        "nw_breach_soot_plume",
        size=(0.092, 0.34, 0.13),
        center=(-0.84, +0.41, 0.67),
        rot_deg=(4.0, 0.0, 0.0),
        chamfer=0.012,
        material=mat_soot_plaster,
    ))
    parts.append(C.add_chamfered_beam(
        "nw_eave_soot_strip",
        size=(0.090, 0.74, 0.09),
        center=(-0.84, -0.40, 0.88),
        chamfer=0.008,
        material=mat_soot_plaster,
    ))
    # Dark interior backing + crisscrossing dark wattle sticks (`외엮기 심재`) across the `-X` rear breach!
    parts.append(C.add_chamfered_beam(
        "nw_breach_dark_interior",
        size=(0.03, 0.54, 0.56),
        center=(-0.72, +0.40, 0.42),
        chamfer=0.004,
        material=mat_deep_charcoal,
    ))
    for rw_i, (ry_w, rz_w, r_len, r_ang) in enumerate((
        (+0.30, 0.41, 0.46, (6.0, 0.0, 0.0)),
        (+0.43, 0.40, 0.48, (-5.0, 0.0, 0.0)),
        (+0.54, 0.38, 0.40, (4.0, 0.0, 0.0)),
        (+0.41, 0.50, 0.46, (87.0, 0.0, 0.0)),
        (+0.40, 0.34, 0.48, (94.0, 0.0, 0.0)),
    )):
        parts.append(C.add_chamfered_beam(
            f"nw_rear_wattle_{rw_i}",
            size=(0.015, 0.015, r_len),
            center=(-0.84, ry_w, rz_w),
            rot_deg=r_ang,
            chamfer=0.003,
            material=mat_wattle_dark,
        ))

    # Rear lattice window (`살창`) frame & 3 vertical wooden bars
    parts.append(C.add_chamfered_beam(
        "back_win_dark",
        size=(0.03, 0.37, 0.30),
        center=(-0.79, -0.40, 0.585),
        chamfer=0.004,
        material=mat_deep_charcoal,
    ))
    for bw_nm, bw_sz, bw_c in (
        ("back_win_sill", (0.11, 0.41, 0.034), (-0.845, -0.40, 0.43)),
        ("back_win_lintel", (0.11, 0.41, 0.036), (-0.845, -0.40, 0.74)),
        ("back_win_l", (0.105, 0.034, 0.28), (-0.845, -0.585, 0.585)),
        ("back_win_r", (0.105, 0.034, 0.28), (-0.845, -0.215, 0.585)),
        ("back_bar_0", (0.024, 0.022, 0.27), (-0.85, -0.49, 0.585)),
        ("back_bar_1", (0.024, 0.022, 0.27), (-0.85, -0.40, 0.585)),
        ("back_bar_2", (0.024, 0.022, 0.27), (-0.85, -0.31, 0.585)),
    ):
        parts.append(C.add_chamfered_beam(
            bw_nm, size=bw_sz, center=bw_c, chamfer=0.005, material=mat_weathered_timber
        ))

    # 4D. `+X` Courtyard-Facing Room Wall (`X = -0.01`, North bay `Y in [+0.04, +0.79]` with soot above charred doorway)
    parts.append(_extrude_wall_poly_2d(
        "wall_front_room",
        loops_2d=[[
            (+0.04, 0.13),
            (+0.79, 0.13),
            (+0.79, 0.94),
            (+0.04, 0.94),
        ]],
        holes_2d=[[
            (+0.25, 0.13),
            (+0.56, 0.13),
            (+0.56, 0.80),
            (+0.25, 0.80),
        ]],
        thickness=0.085,
        plane="YZ",
        plane_coord=-0.01,
        mat_main=mat_ochre_wall,
        mat_edge=mat_soot_plaster,
        mat_soot_top=mat_soot_plaster,
        soot_zones_2d=[(+0.20, +0.62, 0.76, 0.95)],
    ))
    for dr_nm, dr_sz, dr_c, dr_rot in (
        ("room_door_stile_l", (0.105, 0.045, 0.70), (-0.01, +0.24, 0.48), (0.0, 0.0, 0.0)),
        ("room_door_stile_r", (0.105, 0.045, 0.70), (-0.01, +0.57, 0.48), (0.0, 0.0, 0.0)),
        ("room_door_lintel", (0.11, 0.40, 0.048), (-0.01, +0.405, 0.815), (0.0, 0.0, 0.0)),
        ("room_door_thresh", (0.12, 0.36, 0.04), (-0.01, +0.405, 0.15), (0.0, 0.0, 0.0)),
        ("room_door_ajar", (0.032, 0.24, 0.58), (-0.11, +0.30, 0.44), (6.0, -4.0, 38.0)),
    ):
        parts.append(C.add_chamfered_beam(
            dr_nm, size=dr_sz, center=dr_c, rot_deg=dr_rot, chamfer=0.007, material=mat_charred_beam
        ))

    # 4E. Interior Partition Wall (`Y = +0.04, X in [-0.82, -0.02]`, heavily soot-scorched on burned south face)
    parts.append(_extrude_wall_poly_2d(
        "wall_interior_partition",
        loops_2d=[[
            (-0.82, 0.13),
            (-0.02, 0.13),
            (-0.02, 0.92),
            (-0.24, 0.86),
            (-0.44, 1.15),
            (-0.64, 0.84),
            (-0.82, 0.92),
        ]],
        holes_2d=[],
        thickness=0.075,
        plane="XZ",
        plane_coord=+0.04,
        mat_main=mat_ochre_broken,
        mat_edge=mat_soot_plaster,
        mat_soot_top=mat_soot_plaster,
        soot_zones_2d=[(-0.82, -0.02, 0.72, 1.20)],
    ))

    # --------------------------------------------------------------------------
    # 5. RECESSED CHARRED `마루` VERANDA & INCANDESCENT VERMILION-ORANGE MARU COALS
    # --------------------------------------------------------------------------
    # Kept strictly inside cottage footprint (`X in [-0.80, -0.03]`) & darkened to scorched/charred wood
    # so ZERO bright orange planks ever protrude behind the bare charred `사립문` gate frame!
    for py_stone in (-0.74, -0.38, -0.03):
        parts.append(C.add_chamfered_beam(
            f"maru_pier_{py_stone:+.2f}",
            size=(0.10, 0.10, 0.14),
            center=(-0.03, py_stone, 0.105),
            chamfer=0.015,
            bevel_long_only=False,
            material=mat_granite,
        ))
    parts.append(C.add_chamfered_beam(
        "maru_front_fascia",
        size=(0.060, 0.74, 0.060),
        center=(-0.03, -0.39, 0.215),
        chamfer=0.008,
        material=mat_charred_beam,
    ))
    for p_i in range(7):
        py_b = -0.69 + p_i * 0.104
        # South-front maru planks (p_i <= 3) are burned back & charred dark so they NEVER project
        # behind the bare charred `사립문` gate lintel in the 45° orthographic sightline!
        is_collapsed_front = p_i in (0, 1, 2, 3)
        b_len = 0.38 if is_collapsed_front else 0.72
        b_cx = -0.60 if is_collapsed_front else -0.42
        b_cz = 0.208 if is_collapsed_front else 0.232
        b_rot = (0.0, 7.0 if p_i in (1, 3) else (-5.5 if p_i in (0, 2) else 0.0), 0.0)
        parts.append(C.add_chamfered_beam(
            f"maru_plank_{p_i}",
            size=(b_len, 0.088, 0.026),
            center=(b_cx, py_b, b_cz),
            rot_deg=b_rot,
            chamfer=0.005,
            material=mat_deep_charcoal if (p_i % 2 == 1) else mat_charred_beam,
        ))

    # Dark charcoal ash bed + intense incandescent vermilion-orange & yellow-core coals on the `마루`!
    parts.append(_add_irregular_rock_or_coal(
        "maru_ash_bed",
        size=(0.34, 0.34, 0.060),
        center=(-0.26, -0.44, 0.19),
        rot_deg=(0.0, 0.0, 15.0),
        seed=11.2,
        material=mat_deep_charcoal,
    ))
    for m_e, (mex, mey, mez, msz, mmat) in enumerate((
        (-0.22, -0.42, 0.232, (0.068, 0.052, 0.036), mat_hot_core),
        (-0.30, -0.48, 0.226, (0.088, 0.065, 0.040), mat_ember),
        (-0.18, -0.35, 0.225, (0.080, 0.060, 0.038), mat_ember),
        (-0.31, -0.36, 0.224, (0.075, 0.056, 0.036), mat_ember),
        (-0.24, -0.53, 0.222, (0.072, 0.054, 0.035), mat_ember),
    )):
        parts.append(_add_irregular_rock_or_coal(
            f"maru_ember_{m_e}",
            size=msz,
            center=(mex, mey, mez),
            rot_deg=(12.0 * m_e, -16.0 * m_e, 31.0 * m_e),
            seed=20.0 + m_e,
            material=mmat,
        ))

    # --------------------------------------------------------------------------
    # 6. NEAR-BLACK CHARCOAL TIMBER SKELETON, FRACTURED `대들보`, & RAFTERS
    # --------------------------------------------------------------------------
    post_specs = [
        ("post_sw", (-0.84, -0.80), 0.14, 0.96, mat_charred_beam),
        ("post_se", (-0.01, -0.80), 0.14, 0.96, mat_deep_charcoal),
        ("post_mid_w", (-0.84, +0.04), 0.14, 0.96, mat_charred_beam),
        ("post_mid_e", (-0.01, +0.04), 0.14, 0.96, mat_charred_beam),
        ("post_nw", (-0.84, +0.80), 0.14, 0.96, mat_weathered_timber),
        ("post_ne", (-0.01, +0.80), 0.14, 0.96, mat_weathered_timber),
    ]
    for p_nm, (px, py), z0, z1, p_mat in post_specs:
        parts.append(C.add_chamfered_beam(
            p_nm,
            size=(0.086, 0.086, z1 - z0),
            center=(px, py, 0.5 * (z0 + z1)),
            chamfer=0.014,
            material=p_mat,
        ))

    long_beams = [
        ("plate_west", (0.080, 1.74, 0.076), (-0.84, 0.00, 0.96), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("plate_east", (0.080, 1.74, 0.076), (-0.01, 0.00, 0.96), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("tie_sw", (0.90, 0.076, 0.074), (-0.425, -0.80, 0.95), (0.0, 0.0, 0.0), mat_charred_beam),
        ("tie_mid", (0.90, 0.080, 0.078), (-0.425, +0.04, 0.95), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("tie_ne", (0.90, 0.076, 0.074), (-0.425, +0.80, 0.95), (0.0, 0.0, 0.0), mat_weathered_timber),
        ("daedeulbo_broken_w", (0.48, 0.092, 0.092), (-0.63, -0.38, 0.86), (0.0, 22.0, 2.0), mat_deep_charcoal),
        ("daedeulbo_broken_e", (0.46, 0.092, 0.092), (-0.21, -0.38, 0.87), (0.0, -20.0, -3.0), mat_deep_charcoal),
        ("purlin_west", (0.064, 1.76, 0.064), (-0.64, 0.00, 1.19), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("purlin_east", (0.064, 1.76, 0.064), (-0.20, 0.00, 1.19), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("ridge_pole_south_burnt", (0.078, 1.04, 0.078), (-0.42, -0.40, 1.43), (1.4, 0.0, 0.0), mat_deep_charcoal),
        ("ridge_pole_north", (0.078, 0.86, 0.078), (-0.42, +0.49, 1.44), (0.0, 0.0, 0.0), mat_charred_beam),
        ("kingpost_sw", (0.066, 0.066, 0.44), (-0.42, -0.80, 1.19), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("kingpost_mid", (0.070, 0.070, 0.44), (-0.42, +0.04, 1.19), (0.0, 0.0, 0.0), mat_deep_charcoal),
        ("kingpost_ne", (0.066, 0.066, 0.44), (-0.42, +0.80, 1.19), (0.0, 0.0, 0.0), mat_weathered_timber),
    ]
    for b_nm, b_sz, b_c, b_rot, b_mat in long_beams:
        parts.append(C.add_chamfered_beam(
            b_nm, size=b_sz, center=b_c, rot_deg=b_rot, chamfer=0.010, material=b_mat
        ))

    # Near-black charcoal exposed rafters (`검게 탄 서까래`) extending under the jagged burned thatch edge
    rafter_ys = [-0.82, -0.66, -0.50, -0.34, -0.18, -0.02, +0.14, +0.28, +0.84]
    for r_idx, ry in enumerate(rafter_ys):
        r_mat = mat_weathered_timber if r_idx == 8 else mat_deep_charcoal
        if r_idx == 2:
            parts.append(C.add_chamfered_beam(
                f"rafter_w_{r_idx}_top",
                size=(0.36, 0.048, 0.048),
                center=(-0.54, ry, 1.30),
                rot_deg=(0.0, -49.0, 3.0),
                chamfer=0.007,
                material=mat_deep_charcoal,
            ))
        else:
            w_tilt = -47.0 + (2.5 if r_idx == 3 else 0.0)
            parts.append(C.add_chamfered_beam(
                f"rafter_w_{r_idx}",
                size=(0.79, 0.048, 0.048),
                center=(-0.685, ry, 1.155),
                rot_deg=(0.0, w_tilt, 0.0),
                chamfer=0.007,
                material=r_mat,
            ))

        if r_idx == 3:
            parts.append(C.add_chamfered_beam(
                f"rafter_e_{r_idx}_stub",
                size=(0.44, 0.048, 0.048),
                center=(-0.27, ry, 1.25),
                rot_deg=(0.0, 54.0, -5.0),
                chamfer=0.007,
                material=mat_deep_charcoal,
            ))
        elif r_idx == 4:
            parts.append(C.add_chamfered_beam(
                f"rafter_e_{r_idx}_lower",
                size=(0.48, 0.046, 0.046),
                center=(-0.06, ry, 1.01),
                rot_deg=(2.0, 44.0, 4.0),
                chamfer=0.007,
                material=mat_deep_charcoal,
            ))
        else:
            parts.append(C.add_chamfered_beam(
                f"rafter_e_{r_idx}",
                size=(0.79, 0.048, 0.048),
                center=(-0.155, ry, 1.155),
                rot_deg=(0.0, 47.0, 0.0),
                chamfer=0.007,
                material=r_mat,
            ))

    for l_idx, (lx, ly, lz, l_len, l_rot) in enumerate((
        (-0.77, -0.34, 1.05, 0.92, (0.0, -47.0, 0.0)),
        (-0.55, -0.42, 1.29, 0.80, (0.0, -47.0, 1.5)),
        (-0.29, -0.34, 1.29, 0.90, (0.0, 47.0, -1.0)),
        (-0.06, -0.22, 1.04, 0.82, (0.0, 47.0, 2.0)),
    )):
        parts.append(C.add_chamfered_beam(
            f"roof_lath_{l_idx}",
            size=(0.024, l_len, 0.022),
            center=(lx, ly, lz),
            rot_deg=l_rot,
            chamfer=0.004,
            material=mat_deep_charcoal,
        ))

    # --------------------------------------------------------------------------
    # 7. JAGGED CHARRED-TRANSITION CHOGA THATCH ROOF & FRAYED REAR-EAVE REMNANTS
    # --------------------------------------------------------------------------
    parts.extend(_add_jagged_burned_choga_thatch(
        mat_thatch=mat_thatch,
        mat_reed=mat_reed,
        mat_singed_straw=mat_singed_straw,
        mat_charred_straw=mat_deep_charcoal,
    ))

    # --------------------------------------------------------------------------
    # 8. BARE CHARRED GATE FRAME (`사립문 틀`) & COLLAPSED COURTYARD `토담` WALL
    # --------------------------------------------------------------------------
    # Bare charred post-and-lintel gate frame (`사립문 틀`) standing cleanly at `Y = -0.80, X in [+0.05, +0.39]`
    gate_parts = [
        ("gate_post_l", (0.072, 0.072, 0.82), (+0.06, -0.80, 0.45), (0.0, 0.5, 0.0), mat_deep_charcoal),
        ("gate_post_r", (0.072, 0.072, 0.80), (+0.38, -0.80, 0.44), (0.0, -1.8, 0.0), mat_charred_beam),
        ("gate_lintel_top", (0.44, 0.078, 0.066), (+0.22, -0.80, 0.84), (0.0, -1.2, 0.0), mat_charred_beam),
        ("gate_thresh_stone", (0.34, 0.10, 0.055), (+0.22, -0.80, 0.060), (0.0, 0.0, 0.0), mat_granite),
    ]
    for g_nm, g_sz, g_c, g_rot, g_mat in gate_parts:
        parts.append(C.add_chamfered_beam(
            g_nm, size=g_sz, center=g_c, rot_deg=g_rot, chamfer=0.010, material=g_mat
        ))

    # Lowered, jaggedly collapsed courtyard `토담` wall so broken Onggi jars & shards remain clearly
    # visible in BOTH NE VIEW (45°) and SE VIEW (135°)!
    parts.append(_extrude_wall_poly_2d(
        "todam_south_seg",
        loops_2d=[[
            (+0.40, 0.09),
            (+0.83, 0.09),
            (+0.83, 0.28),
            (+0.71, 0.23),
            (+0.60, 0.34),
            (+0.49, 0.31),
            (+0.40, 0.46),
        ]],
        holes_2d=[],
        thickness=0.095,
        plane="XZ",
        plane_coord=-0.80,
        mat_main=mat_ochre_wall,
        mat_edge=mat_ochre_broken,
    ))
    parts.append(_extrude_wall_poly_2d(
        "todam_east_south_seg",
        loops_2d=[[
            (-0.80, 0.09),
            (-0.46, 0.09),
            (-0.50, 0.17),
            (-0.64, 0.25),
            (-0.80, 0.28),
        ]],
        holes_2d=[],
        thickness=0.095,
        plane="YZ",
        plane_coord=+0.81,
        mat_main=mat_ochre_wall,
        mat_edge=mat_ochre_broken,
    ))
    # Lowered SE/NE corner wall (`Z = 0.16..0.34m`, NOT a 0.60m sightline blocker in 135°!)
    parts.append(_extrude_wall_poly_2d(
        "todam_east_north_low",
        loops_2d=[[
            (+0.32, 0.09),
            (+0.81, 0.09),
            (+0.81, 0.33),
            (+0.67, 0.29),
            (+0.55, 0.22),
            (+0.42, 0.24),
            (+0.32, 0.15),
        ]],
        holes_2d=[],
        thickness=0.095,
        plane="YZ",
        plane_coord=+0.81,
        mat_main=mat_ochre_wall,
        mat_edge=mat_ochre_broken,
    ))
    parts.append(_extrude_wall_poly_2d(
        "todam_north_collapsed",
        loops_2d=[[
            (+0.02, 0.10),
            (+0.82, 0.10),
            (+0.82, 0.33),
            (+0.66, 0.27),
            (+0.50, 0.21),  # deep collapsed notch revealing Onggi jars in 135° & 225°!
            (+0.36, 0.30),
            (+0.20, 0.42),
            (+0.02, 0.50),
        ]],
        holes_2d=[],
        thickness=0.095,
        plane="XZ",
        plane_coord=+0.80,
        mat_main=mat_ochre_wall,
        mat_edge=mat_ochre_broken,
    ))

    # Irregular tumbled fieldstones & rough broken mud chunks embedded along the collapsed `토담`
    # (replaces neat rectangular Lego-like wall blocks!)
    irregular_wall_stones = [
        ((+0.80, -0.79, 0.14), (0.17, 0.14, 0.12), (8.0, -6.0, 18.0), mat_granite),
        ((+0.81, -0.77, 0.25), (0.14, 0.12, 0.09), (-10.0, 9.0, -28.0), mat_curb),
        ((+0.67, -0.80, 0.12), (0.18, 0.13, 0.10), (4.0, 7.0, 6.0), mat_granite),
        ((+0.51, -0.80, 0.12), (0.17, 0.13, 0.10), (-5.0, -4.0, -9.0), mat_curb),
        ((+0.81, -0.60, 0.12), (0.13, 0.18, 0.10), (6.0, -5.0, 12.0), mat_granite),
        ((+0.81, -0.46, 0.13), (0.14, 0.15, 0.09), (-12.0, 8.0, 35.0), mat_ochre_broken),
        # Tumbled breach footing stones along the open east courtyard edge
        ((+0.80, -0.24, 0.075), (0.15, 0.12, 0.08), (11.0, -9.0, 27.0), mat_granite),
        ((+0.82, +0.02, 0.070), (0.14, 0.11, 0.075), (-8.0, 12.0, -44.0), mat_curb),
        ((+0.79, +0.22, 0.080), (0.15, 0.13, 0.085), (7.0, 6.0, 52.0), mat_ochre_broken),
        # Irregular fieldstones along lowered NE corner wall
        ((+0.81, +0.48, 0.12), (0.14, 0.18, 0.10), (-5.0, 4.0, 8.0), mat_granite),
        ((+0.81, +0.74, 0.14), (0.16, 0.16, 0.12), (6.0, -7.0, -15.0), mat_curb),
        ((+0.80, +0.79, 0.28), (0.14, 0.13, 0.09), (-9.0, 11.0, 24.0), mat_granite),
        ((+0.64, +0.80, 0.13), (0.18, 0.14, 0.10), (5.0, 4.0, -7.0), mat_granite),
        ((+0.46, +0.80, 0.12), (0.16, 0.13, 0.09), (-7.0, -6.0, 14.0), mat_curb),
        ((+0.22, +0.80, 0.13), (0.19, 0.14, 0.11), (3.0, 5.0, -4.0), mat_granite),
    ]
    for idx, (st_c, st_sz, st_rot, st_mat) in enumerate(irregular_wall_stones):
        parts.append(_add_irregular_rock_or_coal(
            f"todam_fieldstone_{idx}",
            size=st_sz,
            center=st_c,
            rot_deg=st_rot,
            seed=idx * 2.1 + 1.3,
            material=st_mat,
        ))

    # --------------------------------------------------------------------------
    # 9. LOW ORGANIC ASH MOUND, INCANDESCENT VERMILION/YELLOW COALS & FIREBRANDS
    # --------------------------------------------------------------------------
    pit_cx, pit_cy = +0.35, -0.24
    parts.extend(_add_smoldering_ash_pit(
        center_xy=(pit_cx, pit_cy),
        base_z=0.036,
        radius=0.28,
        height=0.068,
        mat_ash_charcoal=mat_deep_charcoal,
        mat_cool_ash=mat_cool_ash,
        mat_ember_vermilion=mat_ember,
        mat_ember_yellow=mat_hot_core,
    ))
    for fb_i, (fb_c, fb_sz, fb_rot) in enumerate((
        ((pit_cx - 0.06, pit_cy + 0.02, 0.098), (0.34, 0.040, 0.038), (3.0, -10.0, 34.0)),
        ((pit_cx + 0.06, pit_cy - 0.04, 0.102), (0.30, 0.038, 0.036), (-8.0, 9.0, -50.0)),
        ((pit_cx + 0.01, pit_cy + 0.09, 0.088), (0.25, 0.035, 0.034), (10.0, 6.0, 108.0)),
        ((pit_cx - 0.10, pit_cy - 0.08, 0.082), (0.23, 0.034, 0.034), (-6.0, -11.0, -14.0)),
    )):
        parts.append(C.add_chamfered_beam(
            f"pit_firebrand_{fb_i}",
            size=fb_sz,
            center=fb_c,
            rot_deg=fb_rot,
            chamfer=0.006,
            material=mat_deep_charcoal,
        ))

    # --------------------------------------------------------------------------
    # 10. SMASHED GLOSSY BROWN `옹기` JARS & SHARDS (UNOBSTRUCTED IN BOTH 45° & 135°!)
    # --------------------------------------------------------------------------
    # Jar 1: Foreground east courtyard jar (sits directly in open gap for crystal-clear 135° & 45° visibility!)
    parts.append(_add_broken_onggi_jar(
        "onggi_jar_foreground_east",
        radius_belly=0.148,
        height=0.285,
        center=(+0.60, +0.16, 0.052),
        rot_deg=(20.0, -14.0, -28.0),
        break_depth=0.44,
        break_angle_deg=-55.0,
        mat_glaze=mat_onggi,
        mat_clay_core=mat_onggi_core,
    ))
    # Jar 2: North-East jangdok jar rising well above the lowered `0.21–0.30m` collapsed north wall!
    parts.append(_add_broken_onggi_jar(
        "onggi_jar_north_east",
        radius_belly=0.144,
        height=0.280,
        center=(+0.40, +0.52, 0.052),
        rot_deg=(16.0, 15.0, 32.0),
        break_depth=0.40,
        break_angle_deg=-35.0,
        mat_glaze=mat_onggi,
        mat_clay_core=mat_onggi_core,
    ))
    # Jar 3: Tipped broken medium Onggi jar beside Jar 1 & 2
    parts.append(_add_broken_onggi_jar(
        "onggi_jar_small_tipped",
        radius_belly=0.098,
        height=0.185,
        center=(+0.63, +0.44, 0.082),
        rot_deg=(54.0, -20.0, -115.0),
        break_depth=0.35,
        break_angle_deg=15.0,
        mat_glaze=mat_onggi,
        mat_clay_core=mat_onggi_core,
    ))

    shard_specs = [
        ((+0.44, +0.14, 0.046), 0.12, 72.0, 0.11, (74.0, 12.0, -30.0)),
        ((+0.65, -0.03, 0.045), 0.11, 66.0, 0.10, (-68.0, 18.0, 44.0)),
        ((+0.27, +0.34, 0.046), 0.11, 68.0, 0.10, (70.0, -16.0, 115.0)),
        ((+0.50, +0.35, 0.045), 0.10, 60.0, 0.09, (-76.0, -8.0, -85.0)),
        ((+0.72, +0.28, 0.045), 0.10, 58.0, 0.09, (78.0, -10.0, 22.0)),
        ((+0.35, +0.02, 0.044), 0.09, 54.0, 0.08, (80.0, 6.0, 18.0)),
    ]
    for s_i, (s_pos, s_rad, s_arc, s_h, s_rot) in enumerate(shard_specs):
        parts.append(_add_onggi_shard(
            f"onggi_shard_{s_i}",
            radius=s_rad,
            arc_deg=s_arc,
            height=s_h,
            center=s_pos,
            rot_deg=s_rot,
            mat_glaze=mat_onggi,
            mat_clay_core=mat_onggi_core,
        ))

    # --------------------------------------------------------------------------
    # 11. FALLEN CHARRED PLANKS & BREACH RUBBLE PILES DIRECTLY BELOW WALL BREACHES
    # --------------------------------------------------------------------------
    fallen_planks = [
        ((-0.54, -0.89, 0.052), (0.36, 0.052, 0.024), (3.0, 2.0, 16.0), mat_charred_beam),
        ((-0.36, -0.91, 0.064), (0.32, 0.048, 0.022), (-4.0, 6.0, -28.0), mat_weathered_timber),
        ((-0.90, -0.22, 0.054), (0.048, 0.42, 0.026), (2.0, -3.0, 12.0), mat_charred_beam),
        ((-0.89, +0.08, 0.13), (0.044, 0.36, 0.040), (-26.0, 18.0, -8.0), mat_deep_charcoal),
    ]
    for fp_i, (fp_c, fp_sz, fp_rot, fp_mat) in enumerate(fallen_planks):
        parts.append(C.add_chamfered_beam(
            f"fallen_plank_{fp_i}",
            size=fp_sz,
            center=fp_c,
            rot_deg=fp_rot,
            chamfer=0.005,
            material=fp_mat,
        ))

    # Fallen mud/stone rubble piles directly below `+Y` SE gable breach, `-X` SW rear breach, & courtyard gaps
    rubble_specs = [
        # Directly below `+Y` gable breach (135° & 225°)
        ((-0.44, +0.88, 0.072), (0.16, 0.12, 0.090), (10.0, -12.0, 18.0), mat_ochre_broken),
        ((-0.28, +0.90, 0.064), (0.13, 0.10, 0.075), (-8.0, 6.0, -34.0), mat_granite),
        ((-0.58, +0.89, 0.064), (0.14, 0.10, 0.075), (15.0, 9.0, 50.0), mat_ochre_wall),
        ((-0.37, +0.92, 0.055), (0.11, 0.09, 0.060), (-14.0, -7.0, 12.0), mat_soot_plaster),
        # Directly below `-X` rear wall breach (225° & 315°)
        ((-0.90, +0.34, 0.068), (0.12, 0.15, 0.085), (-11.0, 14.0, 26.0), mat_ochre_broken),
        ((-0.91, +0.48, 0.062), (0.11, 0.13, 0.072), (9.0, -8.0, -38.0), mat_granite),
        ((-0.89, +0.23, 0.058), (0.10, 0.12, 0.065), (14.0, 7.0, 55.0), mat_ochre_wall),
        ((-0.92, +0.41, 0.052), (0.09, 0.10, 0.055), (-6.0, -12.0, 19.0), mat_soot_plaster),
        # Tumbled courtyard rubble
        ((+0.72, -0.36, 0.064), (0.13, 0.10, 0.072), (12.0, -8.0, 25.0), mat_ochre_broken),
        ((+0.56, +0.86, 0.062), (0.13, 0.10, 0.070), (-9.0, 11.0, -29.0), mat_granite),
        ((+0.47, -0.88, 0.060), (0.12, 0.09, 0.068), (6.0, -10.0, 22.0), mat_granite),
        ((+0.68, -0.88, 0.056), (0.11, 0.09, 0.062), (-12.0, 8.0, -18.0), mat_ochre_broken),
    ]
    for rb_i, (rb_c, rb_sz, rb_rot, rb_mat) in enumerate(rubble_specs):
        parts.append(_add_irregular_rock_or_coal(
            f"rubble_chunk_{rb_i}",
            size=rb_sz,
            center=rb_c,
            rot_deg=rb_rot,
            seed=rb_i * 1.9 + 0.7,
            material=rb_mat,
        ))

    # --------------------------------------------------------------------------
    # 12. MERGE, GROUND (`min_z = 0.000`), BAKE VERTEX COLORS + AO, RENDER & EXPORT
    # --------------------------------------------------------------------------
    ruin_mesh = C.join_and_ground_meshes(
        parts,
        name="Ruin2x2_JoseonHouse",
        target_max_tris=min(max_tris - 25, 2460),
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    ruin_mesh.data.validate(verbose=False)

    if out_sheet_path:
        C._base.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[ruin_mesh],
            title="WAR-BURNED JOSEON HOUSE RUIN (RUIN_2X2 - 2X2M)",
            subtitle="IMJIN WAR 1592 / CHOGA RUIN, ONGGI & EMBERS",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[ruin_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        extra = list(argv[list(argv).index("--") + 1 :])
    else:
        exe = os.path.basename(argv[0]).lower() if argv else ""
        extra = [] if "blender" in exe else list(argv[1:])

    parser = argparse.ArgumentParser(description="Build Joseon Imjin War 3D asset `ruin_2x2`.")
    parser.add_argument("--round", type=int, default=2, help="Round number for default staged artifact naming.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Optional output contact sheet .png path.")
    parser.add_argument("--no-sheet", action="store_true", help="Skip contact sheet rendering.")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    default_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    glb_out = args.out_glb or os.path.join(default_dir, f"ruin_2x2_round_{args.round}.glb")
    if args.no_sheet:
        sheet_out: Optional[str] = None
    else:
        sheet_out = args.out_sheet or os.path.join(default_dir, f"ruin_2x2_round_{args.round}_compare.png")

    build_ruin_2x2(out_glb_path=glb_out, out_sheet_path=sheet_out)
