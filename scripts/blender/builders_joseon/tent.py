#!/usr/bin/env python3
"""
Joseon Dynasty Imjin War (1592) 3D RTS Asset Builder — `tent` (Round 2 Refined)
1단계 일반 움집 (조선 수혈 민가, 2x2m):
  - 반지하 황토벽·소나무 기둥·막돌 기단이 또렷이 드러나는 단정한 3단 우진각 이엉 지붕 (Flared 3-tier hipped thatch roof with high eave reveal)
  - 둥글게 엮은 용마름·새끼줄 결속·X자 고정목 및 3단 이엉 맞배 출입구 덧지붕 (Rounded woven straw ridge roll bound with ropes & crossed pegs + layered porch thatch roof)
  - 출입구 2/3를 덮은 통짜 엮은 거적문과 열려진 문틈으로 비치는 내부 화로 불빛 (Solid woven straw-mat curtain & warm interior firelight spilling onto threshold)
  - 밝은 단면이 드러난 장작단, 윤기 나는 유약 옹기 독, 그을음 묻은 적황토 아궁이와 가마솥, 둥근 자연석 돌담과 어두운 마당 흙/이끼 대비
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

ASSET_ID = "tent"
DEFAULT_ROUND = 2


# ==============================================================================
# PROCEDURAL BMESH SCULPTING HELPERS FOR JOSEON PIT-HOUSE (`움집`)
# ==============================================================================

def _add_rounded_cobble(
    name: str,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    seed: int = 0,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Create a plump, rounded river/field cobble boulder (`자연석 강돌/막돌`, 16 tris)
    with a domed organic crown so stacked dry-stone walls (`돌담`) never look flat-topped.
    """
    bm = bmesh.new()
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    n_seg = 6

    bot_v = []
    eq_v = []
    crown_v = []
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / float(n_seg) + 0.14 * math.sin(seed * 1.7)
        jw = 1.0 + 0.12 * math.sin(seed * 2.93 + i * 2.07)
        jd = 1.0 + 0.10 * math.cos(seed * 1.81 + i * 1.63)
        ca, sa = math.cos(ang), math.sin(ang)
        bot_v.append(bm.verts.new((rx * 0.72 * jw * ca, ry * 0.74 * jd * sa, -rz * 0.82)))
        eq_v.append(bm.verts.new((rx * jw * ca, ry * jd * sa, -rz * 0.04 + 0.06 * rz * math.sin(seed + i))))
        crown_v.append(bm.verts.new((rx * 0.56 * jw * ca, ry * 0.58 * jd * sa, rz * 0.74)))

    apex = bm.verts.new((0.08 * rx * math.sin(seed), 0.08 * ry * math.cos(seed), rz * 1.04))

    bm.faces.new(list(reversed(bot_v)))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((bot_v[i], bot_v[ni], eq_v[ni], eq_v[i]))
        bm.faces.new((eq_v[i], eq_v[ni], crown_v[ni], crown_v[i]))
        bm.faces.new((crown_v[i], crown_v[ni], apex))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _append_rope_tube(
    bm: bmesh.types.BMesh,
    pts: Sequence[Vector],
    rad: float = 0.015,
    closed: bool = True,
    mat_index: int = 0,
) -> None:
    """Append a crisp 4-sided diamond rope tube along `pts` into `bm`."""
    n_p = len(pts)
    if n_p < 2:
        return
    loops = []
    for k, p in enumerate(pts):
        if closed:
            tang = (pts[(k + 1) % n_p] - pts[(k - 1) % n_p]).normalized()
        elif k == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif k == n_p - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[k + 1] - pts[k - 1]).normalized()
        up_ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        side = tang.cross(up_ref).normalized()
        up_n = side.cross(tang).normalized()
        loops.append([
            bm.verts.new(p + up_n * rad),
            bm.verts.new(p + side * rad),
            bm.verts.new(p - up_n * (rad * 0.55)),
            bm.verts.new(p - side * rad),
        ])
    cnt = n_p if closed else (n_p - 1)
    for k in range(cnt):
        nk = (k + 1) % n_p
        a, b = loops[k], loops[nk]
        for s_i in range(4):
            ns = (s_i + 1) % 4
            bm.faces.new((a[s_i], a[ns], b[ns], b[s_i])).material_index = mat_index
    if not closed:
        bm.faces.new(list(reversed(loops[0]))).material_index = mat_index
        bm.faces.new(loops[-1]).material_index = mat_index


def _add_earthen_homestead_base(
    mat_dark_soil: bpy.types.Material,
    mat_moss_earth: bpy.types.Material,
    mat_packed_path: bpy.types.Material,
    mat_soil_rim: bpy.types.Material,
    mat_dark_pit: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build the 1.92m x 1.92m dark earthy/mossy homestead base (`반지하 마당 흙터`),
    creating strong value & hue separation against the golden thatch roof and buff mud walls.
    """
    objs: List[bpy.types.Object] = []

    # Subdivided 3x3 top yard grid so mossy peripheral patches & worn earthen center vary naturally
    bm = bmesh.new()
    hw0, hd0 = 0.96, 0.96
    hw1, hd1 = 0.944, 0.944
    z0, z_mid, z_top = 0.0, 0.070, 0.092

    pts_b = [(-hw0, -hd0), (hw0, -hd0), (hw0, hd0), (-hw0, hd0)]
    pts_m = [(-hw0 * 0.995, -hd0 * 0.995), (hw0 * 0.995, -hd0 * 0.995), (hw0 * 0.995, hd0 * 0.995), (-hw0 * 0.995, hd0 * 0.995)]
    vb = [bm.verts.new((x, y, z0)) for x, y in pts_b]
    vm = [bm.verts.new((x, y, z_mid)) for x, y in pts_m]

    bm.faces.new(list(reversed(vb))).material_index = 3
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((vb[k], vb[nk], vm[nk], vm[k])).material_index = 3

    # 3x3 top grid (`[-hw1, -0.45, +0.45, +hw1]`) with mossy corner/edge variation
    xs = [-hw1, -0.48, 0.48, hw1]
    ys = [-hd1, -0.48, 0.48, hd1]
    tgrid = []
    for iy, yy in enumerate(ys):
        row = []
        for ix, xx in enumerate(xs):
            zz = z_top + (0.003 if (1 <= ix <= 2 and 1 <= iy <= 2) else 0.0)
            row.append(bm.verts.new((xx, yy, zz)))
        tgrid.append(row)

    for iy in range(3):
        for ix in range(3):
            f = bm.faces.new((tgrid[iy][ix], tgrid[iy][ix + 1], tgrid[iy + 1][ix + 1], tgrid[iy + 1][ix]))
            # Corner patches get subtle damp mossy earth; front walk gets worn path; rest gets dark soil
            if (ix in (0, 2)) and (iy in (0, 2)) and not (ix == 2 and iy == 2):
                f.material_index = 1  # mossy earth
            elif ix == 1 and iy == 2:
                f.material_index = 2  # packed front path
            else:
                f.material_index = 0  # dark homestead soil

    # Connect perimeter bevel between vm and outer ring of tgrid
    top_perim = [
        tgrid[0][0], tgrid[0][1], tgrid[0][2], tgrid[0][3],
        tgrid[1][3], tgrid[2][3], tgrid[3][3],
        tgrid[3][2], tgrid[3][1], tgrid[3][0],
        tgrid[2][0], tgrid[1][0],
    ]
    side_map = [
        (vm[0], vm[1], [tgrid[0][0], tgrid[0][1], tgrid[0][2], tgrid[0][3]]),
        (vm[1], vm[2], [tgrid[0][3], tgrid[1][3], tgrid[2][3], tgrid[3][3]]),
        (vm[2], vm[3], [tgrid[3][3], tgrid[3][2], tgrid[3][1], tgrid[3][0]]),
        (vm[3], vm[0], [tgrid[3][0], tgrid[2][0], tgrid[1][0], tgrid[0][0]]),
    ]
    for v_start, v_end, t_list in side_map:
        vm_sub = [v_start]
        for s_k in (1, 2):
            p_interp = v_start.co.lerp(v_end.co, s_k / 3.0)
            vm_sub.append(bm.verts.new(p_interp))
        vm_sub.append(v_end)
        # Split bottom quad edge too? Better: fan cleanly from v_start/v_end without T-junctions
        # Actually, to stay 100% manifold without T-junctions, add triangles connecting v_start..v_end
        bm.faces.new((v_start, t_list[1], t_list[0])).material_index = 3
        bm.faces.new((v_start, v_end, t_list[2], t_list[1])).material_index = 3
        bm.faces.new((v_end, t_list[3], t_list[2])).material_index = 3
        for extra_v in vm_sub[1:-1]:
            bm.verts.remove(extra_v)

    objs.append(C.create_mesh_obj(
        "homestead_earth_plinth",
        bm,
        material=[mat_dark_soil, mat_moss_earth, mat_packed_path, mat_soil_rim],
    ))

    # Recessed dark semi-subterranean pit floor inside the house
    objs.append(C.add_chamfered_beam(
        "pit_interior_floor",
        size=(0.86, 0.72, 0.024),
        center=(0.0, -0.04, z_top - 0.003),
        chamfer=0.005,
        bevel_long_only=False,
        material=mat_dark_pit,
    ))
    return objs


def _add_pithouse_walls_and_framing(
    mat_mud_wall: bpy.types.Material,
    mat_pine: bpy.types.Material,
    mat_raw_wood: bpy.types.Material,
    mat_granite_light: bpy.types.Material,
    mat_granite_mid: bpy.types.Material,
    mat_mortar: bpy.types.Material,
    mat_dark_pit: bpy.types.Material,
    mat_ember: bpy.types.Material,
    mat_fire_spill: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build taller, clearly revealed buff-ochre mud walls (`황토벽`), dark red-pine vertical
    posts (`소나무 기둥`), and a 2-course rounded fieldstone foundation (`막돌 기단`) so the
    wall structure reads unmistakably beneath the raised eaves across all 4 angles.
    """
    objs: List[bpy.types.Object] = []
    cy = -0.08
    z_base = 0.092
    z_stone_top = 0.275
    z_wall_top = 0.625   # Raised wall height for crisp eave clearance & full wall reveal!
    hw, hd = 0.61, 0.49  # Slightly trimmer wall footprint so roof overhang is crisp
    wall_t = 0.11

    # Continuous dark mortar/rubble footing core behind the 2-course rounded fieldstones
    for tag, sx, sy, cx_c, cy_c in (
        ("back",  2.0 * hw, 0.12, 0.0, cy - hd + 0.04),
        ("west",  0.12, 2.0 * hd - 0.02, -hw + 0.04, cy),
        ("east",  0.12, 2.0 * hd - 0.02, +hw - 0.04, cy),
        ("fw",    0.38, 0.12, -0.42, cy + hd - 0.04),
        ("fe",    0.42, 0.12, +0.40, cy + hd - 0.04),
    ):
        objs.append(C.add_chamfered_beam(
            f"plinth_mortar_{tag}",
            size=(sx, sy, z_stone_top - z_base - 0.01),
            center=(cx_c, cy_c, 0.5 * (z_base + z_stone_top)),
            chamfer=0.014,
            bevel_long_only=False,
            material=mat_mortar,
        ))

    # Warm buff-ochre mud plaster upper walls (`황토벽`)
    mud_z0 = z_stone_top - 0.02
    mud_h = z_wall_top - mud_z0
    mud_cz = 0.5 * (mud_z0 + z_wall_top)
    for tag, sx, sy, cx_w, cy_w in (
        ("back",  2.0 * hw - 0.02, wall_t, 0.0, cy - hd + 0.5 * wall_t),
        ("west",  wall_t, 2.0 * hd - 0.04, -hw + 0.5 * wall_t, cy),
        ("east",  wall_t, 2.0 * hd - 0.04, +hw - 0.5 * wall_t, cy),
        ("fw",    0.38, wall_t, -0.42, cy + hd - 0.5 * wall_t),
        ("fe",    0.42, wall_t, +0.40, cy + hd - 0.5 * wall_t),
    ):
        objs.append(C.add_chamfered_beam(
            f"mud_wall_{tag}",
            size=(sx, sy, mud_h),
            center=(cx_w, cy_w, mud_cz),
            chamfer=0.014,
            bevel_long_only=False,
            material=mat_mud_wall,
        ))

    # Dark recessed pit-house interior room behind the entrance doorway
    objs.append(C.add_chamfered_beam(
        "interior_dark_room",
        size=(0.56, 0.16, 0.48),
        center=(-0.02, cy + hd - 0.20, z_base + 0.25),
        chamfer=0.006,
        bevel_long_only=False,
        material=mat_dark_pit,
    ))
    # Glowing interior fire pit & warm firelight spilling onto the open -X side of the doorway!
    objs.append(C.add_tapered_cylinder(
        "interior_hearth_coals",
        r_bottom=0.095,
        r_top=0.065,
        height=0.065,
        vertices=7,
        center=(-0.15, cy + hd + 0.02, z_base + 0.036),
        bevel_width=0.010,
        material=mat_ember,
    ))
    objs.append(C.add_chamfered_beam(
        "doorway_firelight_backdrop",
        size=(0.15, 0.03, 0.34),
        center=(-0.15, cy + hd - 0.08, z_base + 0.20),
        chamfer=0.004,
        bevel_long_only=False,
        material=mat_fire_spill,
    ))

    # 2-Course Rounded Fieldstone Foundation (`막돌 기단`) protruding crisply around the wall base
    s_idx = 0

    def _place_plinth_cobbles(p0: Tuple[float, float], p1: Tuple[float, float], count: int, skip_door: bool = False):
        nonlocal s_idx
        v0, v1 = Vector(p0), Vector(p1)
        seg = v1 - v0
        seg_len = seg.length
        normal_out = Vector((seg.y, -seg.x)).normalized()
        ang_z = math.degrees(math.atan2(seg.y, seg.x))
        unit_w = seg_len / float(count)

        for course in range(2):
            zz = z_base + (0.048 if course == 0 else 0.130)
            n_c = count if course == 0 else (count - 1)
            for k in range(n_c):
                t = (k + (0.5 if course == 0 else 1.0)) / float(count)
                if t <= 0.05 or t >= 0.95:
                    continue
                pt = v0 + seg * t + normal_out * (0.018 if course == 0 else 0.012)
                if skip_door and (-0.28 < pt.x < 0.24):
                    continue
                s_idx += 1
                rw = unit_w * (0.52 if course == 0 else 0.49)
                rh = 0.050 if course == 0 else 0.045
                mat_s = mat_granite_light if ((s_idx + course) % 2 == 0) else mat_granite_mid
                objs.append(_add_rounded_cobble(
                    f"plinth_cobble_{s_idx}",
                    center=(pt.x, pt.y, zz),
                    radii=(rw, 0.048, rh),
                    rot_deg=(0.0, 0.0, ang_z + ((s_idx % 3) - 1) * 5.0),
                    seed=s_idx,
                    material=mat_s,
                ))

    _place_plinth_cobbles((-hw, cy - hd), (+hw, cy - hd), 7, skip_door=False)  # Back (-Y)
    _place_plinth_cobbles((+hw, cy - hd), (+hw, cy + hd), 6, skip_door=False)  # East (+X)
    _place_plinth_cobbles((+hw, cy + hd), (-hw, cy + hd), 7, skip_door=True)   # Front (+Y)
    _place_plinth_cobbles((-hw, cy + hd), (-hw, cy - hd), 6, skip_door=False)  # West (-X)

    # Prominent Exposed Dark Red-Pine Vertical Posts (`소나무 기둥`) & Mid/Top Wall Beams (`인방/도리`)
    post_coords = [
        (-hw + 0.015, cy - hd + 0.015),
        (+hw - 0.015, cy - hd + 0.015),
        (-hw + 0.015, cy + hd - 0.015),
        (+hw - 0.015, cy + hd - 0.015),
        (-0.22, cy - hd + 0.012),
        (+0.22, cy - hd + 0.012),
        (-hw + 0.012, cy),
        (+hw - 0.012, cy),
        (-0.23, cy + hd - 0.012),
        (+0.19, cy + hd - 0.012),
    ]
    for idx, (px, py) in enumerate(post_coords):
        objs.append(C.add_chamfered_beam(
            f"wall_timber_post_{idx}",
            size=(0.070, 0.070, z_wall_top - z_base + 0.02),
            center=(px, py, 0.5 * (z_base + z_wall_top)),
            chamfer=0.012,
            material=mat_pine,
        ))

    # Horizontal timber band along top of stone plinth (`하인방`) & top eave plate (`도리`)
    for z_b, bh, tag in ((z_stone_top + 0.012, 0.036, "sill"), (z_wall_top - 0.018, 0.052, "plate")):
        objs.append(C.add_chamfered_beam(
            f"wall_beam_back_{tag}",
            size=(2.0 * hw + 0.03, 0.055, bh),
            center=(0.0, cy - hd + 0.018, z_b),
            chamfer=0.007,
            material=mat_pine,
        ))
        objs.append(C.add_chamfered_beam(
            f"wall_beam_west_{tag}",
            size=(0.055, 2.0 * hd + 0.03, bh),
            center=(-hw + 0.018, cy, z_b),
            chamfer=0.007,
            material=mat_pine,
        ))
        objs.append(C.add_chamfered_beam(
            f"wall_beam_east_{tag}",
            size=(0.055, 2.0 * hd + 0.03, bh),
            center=(+hw - 0.018, cy, z_b),
            chamfer=0.007,
            material=mat_pine,
        ))

    # Rear (-Y) & East (+X) Small Timber-Framed Lattice Windows (`봉창`, readable in NE, SE, NW views!)
    wy = cy - hd - 0.005
    wz = 0.5 * (z_stone_top + z_wall_top) + 0.01
    objs.append(C.add_chamfered_beam(
        "rear_win_dark",
        size=(0.32, 0.02, 0.17),
        center=(0.0, wy + 0.012, wz),
        chamfer=0.003,
        bevel_long_only=False,
        material=mat_dark_pit,
    ))
    for fn, sx, sz, fx, fz in (
        ("t", 0.36, 0.028, 0.0, wz + 0.085),
        ("b", 0.36, 0.028, 0.0, wz - 0.085),
        ("l", 0.028, 0.19, -0.165, wz),
        ("r", 0.028, 0.19, +0.165, wz),
    ):
        objs.append(C.add_chamfered_beam(
            f"rear_win_frame_{fn}",
            size=(sx, 0.036, sz),
            center=(fx, wy, fz),
            chamfer=0.005,
            material=mat_pine,
        ))
    for si in range(3):
        objs.append(C.add_chamfered_beam(
            f"rear_win_mullion_{si}",
            size=(0.020, 0.022, 0.15),
            center=(-0.075 + si * 0.075, wy - 0.002, wz),
            chamfer=0.004,
            material=mat_raw_wood,
        ))

    return objs


def _add_flared_hipped_thatch_roof(
    mat_straw_bright: bpy.types.Material,
    mat_reed_mid: bpy.types.Material,
    mat_undercut_dark: bpy.types.Material,
    mat_rope_dark: bpy.types.Material,
    mat_yongmareum: bpy.types.Material,
    mat_pine: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sculpt a crisp, non-bulbous 4-sloped hipped Korean thatch roof (`3단 우진각 이엉 지붕`):
      - Straight-to-slightly-flared hipped slopes (NO dome/mushroom bulge!)
      - Pulled-in eave overhang (`hw=0.755, hd=0.625`) & raised eave clearance (`z_eave=0.585`)
        so mud walls, timber posts, and rounded stone plinth read clearly from all 4 angles
      - Deep dark tier-undercut shadows & fibrous straw-bundle streak variation
      - Rounded woven straw `용마름` ridge mat wrapped with 7 `새끼줄` rope loops & 5 crossed pegs (`고정목`)
    """
    objs: List[bpy.types.Object] = []
    cx, cy = 0.0, -0.08
    hw_eave = 0.755   # Pulled inward ~11% from 0.855 for clean wall & prop reveal!
    hd_eave = 0.625   # Pulled inward ~13% from 0.725!
    z_eave = 0.580    # Raised ~8.5cm so mud walls & timber posts read crisply underneath!
    roof_h = 0.560    # Crown reaches z = 1.14m (+ rounded 용마름 crest at ~1.23m)
    ridge_hw = 0.37

    n_az = 24

    def _hipped_rect_unit(idx: int, n_total: int = 24) -> Tuple[float, float]:
        # True 4-sided hipped roof contour with softly rounded hip corners (p=5.2, zero mushroom dome!)
        ang = (2.0 * math.pi * idx) / float(n_total)
        ca, sa = math.cos(ang), math.sin(ang)
        p_exp = 5.2
        denom = (abs(ca) ** p_exp + abs(sa) ** p_exp) ** (1.0 / p_exp)
        return (ca / max(1e-5, denom), uy := sa / max(1e-5, denom))

    def _hip_slope_pt(s_down: float, idx: int, flare_extra: float = 0.0, z_offset: float = 0.0) -> Vector:
        """
        `s_down` in [0..1]: 0.0 = top ridge, 1.0 = outer eave.
        Height profile uses gentle concave flare `(1 - s_down) ** 1.12` (straight/slightly flared at eaves!).
        """
        ux, uy = _hipped_rect_unit(idx, n_az)
        flare_sc = s_down + flare_extra
        px = ux * (ridge_hw * (1.0 - s_down) + hw_eave * flare_sc)
        py = uy * (0.040 * (1.0 - s_down) + hd_eave * flare_sc)
        # Straight-to-gently-flared concave Korean hipped roof slope (NEVER convex/bulbous!)
        z_frac = (max(0.0, 1.0 - s_down)) ** 1.10
        pz = z_eave + roof_h * z_frac + z_offset
        return Vector((cx + px, cy + py, pz))

    # 3 Clean Stepped Overlapping Hipped Thatch Courses (`3단 이엉`)
    # Each course has:
    #   ring 0: recessed dark undercut soffit lip (`mat_undercut_dark`, index 2)
    #   ring 1: flared thick cut-straw outer eave edge
    #   ring 2: straight mid-course slope
    #   ring 3: upper course tuck under the tier above
    course_specs = [
        # (s_tuck_under, s_outer_lip, s_mid, s_top_tuck, flare_lip, z_lip_boost)
        (0.92, 1.015, 0.82, 0.65, 0.025, 0.024),   # Bottom eave course (flared!)
        (0.66, 0.720, 0.53, 0.36, 0.022, 0.030),   # Middle thatch course
        (0.37, 0.425, 0.22, 0.05, 0.018, 0.032),   # Upper crown thatch course
    ]

    bm_roof = bmesh.new()
    for c_i, (s_und, s_lip, s_mid, s_top, fl_lip, z_b) in enumerate(course_specs):
        r0 = [bm_roof.verts.new(_hip_slope_pt(s_und, i, flare_extra=-0.015, z_offset=-0.012)) for i in range(n_az)]
        r1 = [bm_roof.verts.new(_hip_slope_pt(s_lip, i, flare_extra=fl_lip, z_offset=z_b)) for i in range(n_az)]
        r2 = [bm_roof.verts.new(_hip_slope_pt(s_mid, i, flare_extra=0.006, z_offset=z_b * 0.65)) for i in range(n_az)]
        r3 = [bm_roof.verts.new(_hip_slope_pt(s_top, i, flare_extra=0.0, z_offset=0.005)) for i in range(n_az)]
        rings = [r0, r1, r2, r3]

        for rk in range(3):
            for i in range(n_az):
                ni = (i + 1) % n_az
                f = bm_roof.faces.new((rings[rk][i], rings[rk][ni], rings[rk + 1][ni], rings[rk + 1][i]))
                if rk == 0:
                    # Deep dark tier-undercut shadow lip!
                    f.material_index = 2
                else:
                    # Fibrous straw streak contrast alternating golden straw & weathered reed bundles
                    f.material_index = 0 if ((i + c_i) % 2 == 0) else 1

        if c_i == 0:
            bm_roof.faces.new(list(reversed(r0))).material_index = 2
        if c_i == 2:
            bm_roof.faces.new(r3).material_index = 0

    roof_obj = C.create_mesh_obj(
        "main_flared_hipped_thatch",
        bm_roof,
        material=[mat_straw_bright, mat_reed_mid, mat_undercut_dark],
    )
    C.set_smooth_curved(roof_obj, z_thresh=0.96)
    objs.append(roof_obj)

    # Exposed round pine rafter tails (`서까래`) under the flared main eaves
    for i in range(16):
        ux, uy = _hipped_rect_unit(i, 16)
        if uy > 0.72 and abs(ux) < 0.48:
            continue
        px = cx + ux * (hw_eave * 0.92)
        py = cy + uy * (hd_eave * 0.92)
        az_d = math.degrees(math.atan2(py - cy, px - cx))
        objs.append(C.add_tapered_cylinder(
            f"main_rafter_tail_{i}",
            r_bottom=0.021,
            r_top=0.018,
            height=0.14,
            vertices=5,
            center=(px, py, z_eave - 0.016),
            rot_deg=(0.0, 74.0, az_d),
            bevel_width=0.0,
            material=mat_pine,
        ))

    # Rounded Woven Straw `용마름` Ridge Mat (`용마름` — organic arched woven straw cylinder/mat, NOT a flat box!)
    z_crest = z_eave + roof_h + 0.015
    ridge_len = 0.86
    bm_ym = bmesh.new()
    n_rx = 9
    # Cross-section profile of woven straw saddle mat: wide draped skirts + plump rounded top arch
    ym_prof = [
        (-0.155, -0.055),
        (-0.115, +0.010),
        (-0.062, +0.062),
        (0.000,  +0.084),
        (+0.062, +0.062),
        (+0.115, +0.010),
        (+0.155, -0.055),
    ]
    ym_top_loops = []
    ym_bot_loops = []
    for ix in range(n_rx):
        u = -0.5 + ix / float(n_rx - 1)
        px = cx + u * ridge_len
        # Subtle traditional Korean concave ridge curve (`용마루 현수곡선`: slightly lifted ends)
        z_curve = z_crest + 0.022 * ((2.0 * abs(u)) ** 2.0)
        # Taper slightly rounded at gable tips
        w_sc = 0.84 + 0.16 * math.cos(u * math.pi * 0.85)
        t_row, b_row = [], []
        for py_off, pz_off in ym_prof:
            t_row.append(bm_ym.verts.new((px, cy + py_off * w_sc, z_curve + pz_off)))
            b_row.append(bm_ym.verts.new((px, cy + py_off * w_sc * 0.88, z_curve + pz_off - 0.032)))
        ym_top_loops.append(t_row)
        ym_bot_loops.append(b_row)

    n_yp = len(ym_prof)
    for ix in range(n_rx - 1):
        for j in range(n_yp - 1):
            m_i = 0 if ((ix + j) % 3 != 0) else 1
            bm_ym.faces.new((
                ym_top_loops[ix][j],
                ym_top_loops[ix + 1][j],
                ym_top_loops[ix + 1][j + 1],
                ym_top_loops[ix][j + 1],
            )).material_index = m_i
            bm_ym.faces.new((
                ym_bot_loops[ix][j + 1],
                ym_bot_loops[ix + 1][j + 1],
                ym_bot_loops[ix + 1][j],
                ym_bot_loops[ix][j],
            )).material_index = 1
        # Front & back thick woven skirt lips
        bm_ym.faces.new((ym_bot_loops[ix][0], ym_bot_loops[ix + 1][0], ym_top_loops[ix + 1][0], ym_top_loops[ix][0])).material_index = 1
        bm_ym.faces.new((ym_top_loops[ix][-1], ym_top_loops[ix + 1][-1], ym_bot_loops[ix + 1][-1], ym_bot_loops[ix][-1])).material_index = 1

    # Close left (-X) and right (+X) rounded ends of `용마름`
    for j in range(n_yp - 1):
        bm_ym.faces.new((ym_bot_loops[0][j], ym_top_loops[0][j], ym_top_loops[0][j + 1], ym_bot_loops[0][j + 1])).material_index = 0
        bm_ym.faces.new((ym_top_loops[-1][j], ym_bot_loops[-1][j], ym_bot_loops[-1][j + 1], ym_top_loops[-1][j + 1])).material_index = 0

    ym_obj = C.create_mesh_obj("yongmareum_woven_mat", bm_ym, material=[mat_yongmareum, mat_reed_mid])
    for p in ym_obj.data.polygons:
        p.use_smooth = True
    objs.append(ym_obj)

    # Dark `새끼줄` Rope Grid:
    #  - 3 Horizontal perimeter courses
    #  - 5 Front-to-back transverse hold-down ropes arching over the rounded `용마름`
    #  - 7 Tight `새끼줄` binding rings wrapping around the rounded `용마름` mat
    bm_ropes = bmesh.new()
    for s_r, z_boost in ((0.88, 0.022), (0.60, 0.026), (0.31, 0.026)):
        ring_pts = [_hip_slope_pt(s_r, i, flare_extra=0.014, z_offset=z_boost) for i in range(n_az)]
        _append_rope_tube(bm_ropes, ring_pts, rad=0.015, closed=True)

    # 7 Rope bindings wrapping over the rounded `용마름` crest (breaks up any straight ridge silhouette!)
    for idx_r in range(7):
        u_r = -0.44 + (0.88 * idx_r) / 6.0
        px = cx + u_r * ridge_len
        zc = z_crest + 0.022 * ((2.0 * abs(u_r)) ** 2.0)
        wrap_pts = [
            Vector((px, cy + py_o * 1.04, zc + pz_o + 0.008))
            for py_o, pz_o in ym_prof
        ]
        _append_rope_tube(bm_ropes, wrap_pts, rad=0.014, closed=False)

    # 5 Transverse slope ropes + 4 diagonal hip ropes
    for x_frac in (-0.64, -0.32, 0.0, +0.32, +0.64):
        for sy in (-1.0, +1.0):
            # Skip center front slope where porch gable intersects
            if sy > 0 and abs(x_frac) < 0.45:
                continue
            pts_s = []
            for s_d in (0.98, 0.68, 0.39, 0.08):
                px = cx + x_frac * (ridge_hw * (1.0 - s_d) + hw_eave * 0.72 * s_d)
                py = cy + sy * (0.05 * (1.0 - s_d) + hd_eave * 0.99 * s_d)
                pz = z_eave + roof_h * ((1.0 - s_d) ** 1.10) + 0.028
                pts_s.append(Vector((px, py, pz)))
            _append_rope_tube(bm_ropes, pts_s, rad=0.013, closed=False)

    objs.append(C.create_mesh_obj("main_thatch_ropes", bm_ropes, material=mat_rope_dark))

    # Low-profile round side tie-poles tucked low on the `용마름` skirt (NOT boxy top beams!)
    for sy in (-1.0, +1.0):
        objs.append(C.add_tapered_cylinder(
            f"yongmareum_skirt_pole_{'n' if sy < 0 else 's'}",
            r_bottom=0.017,
            r_top=0.017,
            height=ridge_len + 0.05,
            vertices=6,
            center=(cx, cy + sy * 0.132, z_crest - 0.015),
            rot_deg=(0.0, 90.0, 0.0),
            bevel_width=0.002,
            material=mat_pine,
        ))

    # 5 Pairs of Crossed Wooden Ridge Pegs (`X자 고정목`) pinning the rounded `용마름` mat
    for idx, u_p in enumerate((-0.38, -0.19, 0.0, +0.19, +0.38)):
        px = cx + u_p * ridge_len
        zc = z_crest + 0.022 * ((2.0 * abs(u_p)) ** 2.0) + 0.052
        for sy, tilt in ((-1.0, 44.0), (+1.0, -44.0)):
            objs.append(C.add_tapered_cylinder(
                f"ridge_cross_peg_{idx}_{'a' if sy < 0 else 'b'}",
                r_bottom=0.020,
                r_top=0.015,
                height=0.25,
                vertices=5,
                center=(px, cy + sy * 0.042, zc),
                rot_deg=(tilt, 0.0, 0.0),
                bevel_width=0.002,
                material=mat_pine,
            ))

    return objs


def _add_aframe_entrance_and_mat_door(
    mat_pine: bpy.types.Material,
    mat_straw_bright: bpy.types.Material,
    mat_reed_mid: bpy.types.Material,
    mat_undercut_dark: bpy.types.Material,
    mat_rope_dark: bpy.types.Material,
    mat_mat_curtain: bpy.types.Material,
    mat_granite: bpy.types.Material,
    mat_fire_spill: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build the projecting +Y timber A-frame entrance porch (`나무 A자 출입구`) with:
      - Plump 3-tier stepped thatched gable roof (`3단 이엉 덧지붕`), dark tier-undercut shadows,
        `새끼줄` rope bindings, and a rounded woven `용마름` ridge roll with rope rings & crossed pegs
      - Solid woven straw-mat curtain (`거적문`) covering ~2/3 of the doorway width (NO cage bars!),
        leaving a clear 1/3 open gap on the -X side with warm interior firelight spilling onto the threshold!
    """
    objs: List[bpy.types.Object] = []
    px = -0.02
    y_back = 0.05
    y_front = 0.65
    z_ground = 0.092
    z_eave_p = 0.565
    z_peak_p = 0.875
    gable_hw = 0.40

    # Sturdy Red-Pine Front Entrance Posts (`기둥`), enclosed plank side walls, & stone footings
    for side_s, tag in ((-1.0, "w"), (+1.0, "e")):
        objs.append(C.add_chamfered_beam(
            f"porch_post_{tag}",
            size=(0.072, 0.072, z_eave_p - z_ground + 0.03),
            center=(px + side_s * 0.255, y_front - 0.035, 0.5 * (z_ground + z_eave_p) + 0.015),
            chamfer=0.012,
            material=mat_pine,
        ))
        objs.append(C.add_chamfered_beam(
            f"porch_vestibule_wall_{tag}",
            size=(0.046, 0.24, z_eave_p - z_ground - 0.01),
            center=(px + side_s * 0.245, y_front - 0.17, 0.5 * (z_ground + z_eave_p)),
            chamfer=0.006,
            material=mat_pine,
        ))
        objs.append(_add_rounded_cobble(
            f"porch_padstone_{tag}",
            center=(px + side_s * 0.255, y_front - 0.035, z_ground + 0.022),
            radii=(0.058, 0.058, 0.028),
            seed=55 + int(side_s + 2),
            material=mat_granite,
        ))

    # Horizontal lintel beam (`인방`), king-post (`동자주`), ridge pole (`종도리`), & A-frame bargeboards
    objs.append(C.add_chamfered_beam(
        "porch_lintel",
        size=(0.59, 0.064, 0.056),
        center=(px, y_front - 0.035, z_eave_p + 0.012),
        chamfer=0.008,
        material=mat_pine,
    ))
    objs.append(C.add_chamfered_beam(
        "porch_kingpost",
        size=(0.050, 0.050, z_peak_p - z_eave_p - 0.05),
        center=(px, y_front - 0.035, 0.5 * (z_eave_p + z_peak_p)),
        chamfer=0.007,
        material=mat_pine,
    ))
    objs.append(C.add_tapered_cylinder(
        "porch_ridge_pole",
        r_bottom=0.030,
        r_top=0.028,
        height=y_front - y_back + 0.14,
        vertices=6,
        center=(px, 0.5 * (y_back + y_front) + 0.04, z_peak_p - 0.015),
        rot_deg=(90.0, 0.0, 0.0),
        bevel_width=0.004,
        material=mat_pine,
    ))

    rdx = gable_hw
    rdz = z_peak_p - z_eave_p
    rlen = math.hypot(rdx, rdz) + 0.05
    rang = math.degrees(math.atan2(rdz, rdx))
    for side_s, tag in ((-1.0, "w"), (+1.0, "e")):
        objs.append(C.add_chamfered_beam(
            f"porch_aframe_rafter_{tag}",
            size=(rlen, 0.054, 0.050),
            center=(px + side_s * (0.5 * rdx), y_front + 0.008, z_eave_p + 0.5 * rdz - 0.010),
            rot_deg=(0.0, side_s * rang, 0.0),
            chamfer=0.008,
            material=mat_pine,
        ))

    # 3-Tier Cushioned & Stepped Porch Gable Thatch Courses (`3단 출입구 이엉 덧지붕`)
    # Each tier has a dark shaded undercut lip + thick rounded straw cushion so it NEVER looks like flat slabs!
    y_r0, y_r1 = y_back, y_front + 0.065
    y_rc = 0.5 * (y_r0 + y_r1)
    y_rl = y_r1 - y_r0
    porch_tiers = [
        (0.00, 0.42, 0.034, mat_reed_mid),
        (0.32, 0.72, 0.056, mat_straw_bright),
        (0.62, 1.00, 0.076, mat_straw_bright),
    ]
    for side_s, tag in ((-1.0, "w"), (+1.0, "e")):
        for t_i, (u0, u1, z_off, mat_top) in enumerate(porch_tiers):
            um = 0.5 * (u0 + u1)
            slab_w = math.hypot(gable_hw * (u1 - u0), rdz * (u1 - u0)) + 0.035
            cx_t = px + side_s * gable_hw * (1.0 - um)
            cz_t = z_eave_p + rdz * um + z_off
            # Upper golden/reed thatch cushion layer
            objs.append(C.add_chamfered_beam(
                f"porch_thatch_tier_{tag}_{t_i}",
                size=(slab_w, y_rl, 0.066),
                center=(cx_t, y_rc, cz_t),
                rot_deg=(0.0, side_s * rang, 0.0),
                chamfer=0.022,
                bevel_long_only=False,
                material=mat_top,
            ))
            # Dark tier-undercut shadow strip along outer step edge of each tier
            cx_lip = px + side_s * gable_hw * (1.0 - u0 - 0.02)
            cz_lip = z_eave_p + rdz * u0 + z_off - 0.022
            objs.append(C.add_chamfered_beam(
                f"porch_thatch_undercut_{tag}_{t_i}",
                size=(0.045, y_rl - 0.01, 0.030),
                center=(cx_lip, y_rc, cz_lip),
                rot_deg=(0.0, side_s * rang, 0.0),
                chamfer=0.008,
                bevel_long_only=False,
                material=mat_undercut_dark,
            ))

    # Porch Rounded Woven `용마름` Ridge Roll + `새끼줄` Rope Bindings + Crossed Wooden Pegs
    z_p_crest = z_peak_p + 0.072
    porch_ym = C.add_tapered_cylinder(
        "porch_yongmareum_roll",
        r_bottom=0.068,
        r_top=0.064,
        height=y_rl + 0.03,
        vertices=10,
        center=(px, y_rc, z_p_crest),
        rot_deg=(90.0, 0.0, 0.0),
        bevel_width=0.018,
        material=mat_mat_curtain,
    )
    C.set_smooth_curved(porch_ym, z_thresh=0.95)
    objs.append(porch_ym)

    bm_propes = bmesh.new()
    # 3 Transverse ropes draped across the porch gable slopes & ridge roll
    for y_rp in (y_r0 + 0.16, y_rc, y_r1 - 0.10):
        p_arch = [
            Vector((px - gable_hw * 1.02, y_rp, z_eave_p + 0.03)),
            Vector((px - gable_hw * 0.52, y_rp, z_eave_p + 0.52 * rdz + 0.07)),
            Vector((px, y_rp, z_p_crest + 0.072)),
            Vector((px + gable_hw * 0.52, y_rp, z_eave_p + 0.52 * rdz + 0.07)),
            Vector((px + gable_hw * 1.02, y_rp, z_eave_p + 0.03)),
        ]
        _append_rope_tube(bm_propes, p_arch, rad=0.013, closed=False)
    # Longitudinal mid-slope ropes on both porch slopes
    for side_s in (-1.0, +1.0):
        p_long = [
            Vector((px + side_s * gable_hw * 0.56, y_r0 + 0.02, z_eave_p + 0.44 * rdz + 0.068)),
            Vector((px + side_s * gable_hw * 0.56, y_r1 - 0.01, z_eave_p + 0.44 * rdz + 0.068)),
        ]
        _append_rope_tube(bm_propes, p_long, rad=0.013, closed=False)
    objs.append(C.create_mesh_obj("porch_thatch_ropes", bm_propes, material=mat_rope_dark))

    # 2 Pairs of crossed wooden ridge pegs (`X자 고정목`) on the porch `용마름`
    for idx, y_peg in enumerate((y_rc - 0.10, y_rc + 0.16)):
        for sx_p, tilt in ((-1.0, -40.0), (+1.0, +40.0)):
            objs.append(C.add_tapered_cylinder(
                f"porch_ridge_peg_{idx}_{'l' if sx_p < 0 else 'r'}",
                r_bottom=0.016,
                r_top=0.012,
                height=0.19,
                vertices=5,
                center=(px + sx_p * 0.03, y_peg, z_p_crest + 0.038),
                rot_deg=(0.0, tilt, 0.0),
                bevel_width=0.0,
                material=mat_pine,
            ))

    # Granite doorway threshold stone (`디딤돌`) + warm amber hearth-lit threshold stone on the open -X side
    objs.append(C.add_chamfered_beam(
        "porch_threshold_stone",
        size=(0.33, 0.15, 0.042),
        center=(px + 0.075, y_front - 0.01, z_ground + 0.018),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_granite,
    ))
    objs.append(C.add_chamfered_beam(
        "threshold_firelit_stone",
        size=(0.16, 0.15, 0.042),
        center=(px - 0.16, y_front - 0.01, z_ground + 0.018),
        chamfer=0.012,
        bevel_long_only=False,
        material=mat_fire_spill,
    ))

    # SOLID Woven Straw-Mat Door Curtain (`거적문`) covering ~2/3 of doorway width!
    # Doorway clear width: x in [-0.24, +0.20] (0.44m).
    # Curtain covers x in [-0.075, +0.205] (~64% = 2/3 width), leaving [-0.24, -0.075] unmistakably OPEN!
    y_mat = y_front - 0.028
    objs.append(C.add_tapered_cylinder(
        "geojeokmun_hanging_pole",
        r_bottom=0.018,
        r_top=0.018,
        height=0.46,
        vertices=6,
        center=(px, y_mat, z_eave_p - 0.018),
        rot_deg=(0.0, 90.0, 0.0),
        bevel_width=0.0,
        material=mat_pine,
    ))

    bm_curtain = bmesh.new()
    nx_c, nz_c = 6, 7
    x_c0, x_c1 = -0.075, +0.205
    z_c0, z_c1 = z_ground + 0.040, z_eave_p - 0.024
    th_c = 0.036
    fg, bg = [], []
    for iz in range(nz_c):
        vf = iz / float(nz_c - 1)
        zz = z_c0 + (z_c1 - z_c0) * vf
        rf, rb = [], []
        for ix in range(nx_c):
            uf = ix / float(nx_c - 1)  # 0 = open folded edge (-X), 1 = +X jamb
            xx = x_c0 + (x_c1 - x_c0) * uf
            # Gentle woven drape + slight outward curl along the pulled-aside -X edge
            drape_y = 0.040 * ((1.0 - uf) ** 1.6) * (1.0 - 0.55 * vf)
            weave_bump = 0.008 * (1.0 if (iz % 2 == 0) else -1.0)
            yy = y_mat + drape_y + weave_bump
            rf.append(bm_curtain.verts.new((xx, yy + 0.5 * th_c, zz)))
            rb.append(bm_curtain.verts.new((xx, yy - 0.5 * th_c, zz)))
        fg.append(rf)
        bg.append(rb)

    for iz in range(nz_c - 1):
        m_i = 2 if (iz in (1, 4)) else (0 if (iz % 2 == 0) else 1)
        for ix in range(nx_c - 1):
            # Explicit outward +Y normal on front `fg` face and -Y normal on back `bg` face
            bm_curtain.faces.new((fg[iz][ix + 1], fg[iz][ix], fg[iz + 1][ix], fg[iz + 1][ix + 1])).material_index = m_i
            bm_curtain.faces.new((bg[iz][ix], bg[iz][ix + 1], bg[iz + 1][ix + 1], bg[iz + 1][ix])).material_index = m_i
    for ix in range(nx_c - 1):
        bm_curtain.faces.new((fg[0][ix + 1], fg[0][ix], bg[0][ix], bg[0][ix + 1])).material_index = 0
        bm_curtain.faces.new((fg[-1][ix], fg[-1][ix + 1], bg[-1][ix + 1], bg[-1][ix])).material_index = 0
    for iz in range(nz_c - 1):
        bm_curtain.faces.new((fg[iz][0], bg[iz][0], bg[iz + 1][0], fg[iz + 1][0])).material_index = 0
        bm_curtain.faces.new((bg[iz][-1], fg[iz][-1], fg[iz + 1][-1], bg[iz + 1][-1])).material_index = 0

    objs.append(C.create_mesh_obj(
        "geojeokmun_solid_mat",
        bm_curtain,
        material=[mat_mat_curtain, mat_straw_bright, mat_rope_dark],
    ))

    # Rolled vertical straw hem edge on the pulled-back -X side of the `거적문`
    objs.append(C.add_tapered_cylinder(
        "geojeokmun_rolled_edge",
        r_bottom=0.026,
        r_top=0.022,
        height=z_c1 - z_c0,
        vertices=7,
        center=(x_c0 + 0.004, y_mat + 0.026, 0.5 * (z_c0 + z_c1)),
        rot_deg=(-2.0, -2.0, 0.0),
        bevel_width=0.005,
        material=mat_mat_curtain,
    ))

    return objs


def _add_onggi_jar(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    radius: float,
    height: float,
    mat_glaze_body: bpy.types.Material,
    mat_glaze_shoulder: bpy.types.Material,
    mat_lid: bpy.types.Material,
) -> bpy.types.Object:
    """
    Lathe-sculpt a glossy ceramic-glazed Korean `옹기 독` (`장독`) with bright specular
    shoulder highlight & glazed rim so it separates crisply from dark shadows.
    """
    bm = bmesh.new()
    segs = 12
    r = float(radius)
    h = float(height)
    prof = [
        (r * 0.56, 0.0, 0),
        (r * 0.93, h * 0.28, 0),
        (r * 1.00, h * 0.56, 1),   # Warm chestnut-amber glazed shoulder catches key light!
        (r * 0.73, h * 0.82, 1),
        (r * 0.81, h * 0.90, 0),
        (r * 0.83, h * 0.95, 2),
        (r * 0.22, h * 1.00, 2),
    ]
    rings = []
    rmats = []
    for rad, zz, mi in prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((rad * math.cos(th), rad * math.sin(th), zz)))
        rings.append(row)
        rmats.append(mi)

    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    top_knob = bm.verts.new((0.0, 0.0, h * 1.045))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], top_knob)).material_index = 2

    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation((float(center_xy[0]), float(center_xy[1]), float(base_z))),
        verts=list(bm.verts),
    )
    obj = C.create_mesh_obj(name, bm, material=[mat_glaze_body, mat_glaze_shoulder, mat_lid])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_outdoor_agung_hearth(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    rot_z: float,
    mat_burnt_clay: bpy.types.Material,
    mat_soot: bpy.types.Material,
    mat_granite: bpy.types.Material,
    mat_iron_pot: bpy.types.Material,
    mat_ember: bpy.types.Material,
    mat_cut_wood: bpy.types.Material,
    mat_bark: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Sculpt a warm burnt-terracotta clay exterior cooking hearth (`적황토 아궁이`)
    with dark charcoal soot scorch collar around the stoke hole, glowing coals,
    pale-tipped kindling sticks, and sunken cast-iron `가마솥` cauldron.
    """
    objs: List[bpy.types.Object] = []
    cx, cy = float(center_xy[0]), float(center_xy[1])
    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()

    def _to_world(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        v = Vector((cx, cy, base_z)) + (rot_m @ Vector((lx, ly, lz)))
        return (v.x, v.y, v.z)

    # Warm burnt-earth rounded clay stove body (`적황토 부뚜막`)
    stove_body = C.add_tapered_cylinder(
        f"{name}_clay_body",
        r_bottom=0.185,
        r_top=0.155,
        height=0.20,
        vertices=12,
        center=_to_world(0.0, 0.0, 0.10),
        bevel_width=0.032,
        material=mat_burnt_clay,
    )
    C.set_smooth_curved(stove_body, z_thresh=0.92)
    objs.append(stove_body)

    # Projecting clay firebox arch + dark soot-blackened scorch brow around stoke hole!
    objs.append(C.add_chamfered_beam(
        f"{name}_firebox_arch",
        size=(0.165, 0.10, 0.138),
        center=_to_world(0.0, 0.13, 0.069),
        rot_deg=(0.0, 0.0, rot_z),
        chamfer=0.034,
        bevel_long_only=False,
        material=mat_burnt_clay,
    ))
    objs.append(C.add_chamfered_beam(
        f"{name}_soot_scorch_collar",
        size=(0.135, 0.045, 0.118),
        center=_to_world(0.0, 0.166, 0.062),
        rot_deg=(0.0, 0.0, rot_z),
        chamfer=0.024,
        bevel_long_only=False,
        material=mat_soot,
    ))
    objs.append(C.add_chamfered_beam(
        f"{name}_stone_hearth_slab",
        size=(0.21, 0.12, 0.020),
        center=_to_world(0.0, 0.175, 0.009),
        rot_deg=(0.0, 0.0, rot_z),
        chamfer=0.006,
        bevel_long_only=False,
        material=mat_granite,
    ))

    # Bright glowing ember bed + 2 kindling sticks feeding into stoke hole
    objs.append(C.add_tapered_cylinder(
        f"{name}_embers",
        r_bottom=0.050,
        r_top=0.038,
        height=0.032,
        vertices=6,
        center=_to_world(0.0, 0.162, 0.024),
        bevel_width=0.006,
        material=mat_ember,
    ))
    for k_i, (kx, kang) in enumerate(((-0.024, -13.0), (+0.026, +12.0))):
        objs.append(C.add_tapered_cylinder(
            f"{name}_stick_{k_i}",
            r_bottom=0.014,
            r_top=0.012,
            height=0.14,
            vertices=5,
            center=_to_world(kx, 0.20, 0.024),
            rot_deg=(82.0, 0.0, rot_z + kang),
            bevel_width=0.0,
            material=mat_cut_wood if k_i == 0 else mat_bark,
        ))

    # Sunken dark cast-iron `가마솥` cauldron with specular rim & lid knob
    pot_rim = C.add_tapered_cylinder(
        f"{name}_gamasot_rim",
        r_bottom=0.122,
        r_top=0.136,
        height=0.024,
        vertices=12,
        center=_to_world(0.0, -0.006, 0.200),
        bevel_width=0.006,
        material=mat_iron_pot,
    )
    pot_lid = C.add_tapered_cylinder(
        f"{name}_gamasot_lid",
        r_bottom=0.116,
        r_top=0.082,
        height=0.028,
        vertices=12,
        center=_to_world(0.0, -0.006, 0.218),
        bevel_width=0.008,
        material=mat_iron_pot,
    )
    C.set_smooth_curved(pot_rim, z_thresh=0.92)
    objs.extend([pot_rim, pot_lid])
    return objs


def _add_wooden_bucket(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    mat_wood: bpy.types.Material,
    mat_hoop: bpy.types.Material,
    mat_dark: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Build a staved Joseon wooden water bucket (`나무 물통`) with upright handle ears & hoops."""
    cx, cy = float(center_xy[0]), float(center_xy[1])
    objs = [
        C.add_tapered_cylinder(
            f"{name}_staves",
            r_bottom=0.078,
            r_top=0.094,
            height=0.165,
            vertices=10,
            center=(cx, cy, base_z + 0.082),
            bevel_width=0.006,
            material=mat_wood,
        ),
        C.add_tapered_cylinder(
            f"{name}_hoop_1",
            r_bottom=0.084,
            r_top=0.087,
            height=0.018,
            vertices=10,
            center=(cx, cy, base_z + 0.048),
            bevel_width=0.002,
            material=mat_hoop,
        ),
        C.add_tapered_cylinder(
            f"{name}_hoop_2",
            r_bottom=0.091,
            r_top=0.095,
            height=0.018,
            vertices=10,
            center=(cx, cy, base_z + 0.128),
            bevel_width=0.002,
            material=mat_hoop,
        ),
        C.add_tapered_cylinder(
            f"{name}_interior",
            r_bottom=0.078,
            r_top=0.078,
            height=0.012,
            vertices=10,
            center=(cx, cy, base_z + 0.162),
            bevel_width=0.0,
            material=mat_dark,
        ),
    ]
    for sx, tag in ((-0.084, "l"), (+0.084, "r")):
        objs.append(C.add_chamfered_beam(
            f"{name}_ear_{tag}",
            size=(0.016, 0.028, 0.050),
            center=(cx + sx, cy, base_z + 0.175),
            chamfer=0.004,
            material=mat_wood,
        ))
    return objs


def _add_firewood_stack(
    center_xy: Tuple[float, float],
    base_z: float,
    mat_bark: bpy.types.Material,
    mat_cut_end: bpy.types.Material,
    mat_pine: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build a crisp 3-tier stack of distinct round & split half-round firewood logs (`장작단`)
    oriented along Y (perpendicular to the front mud wall!) so every pale tan cut-wood
    end face (`장작 단면`) faces directly toward +Y (front) and reads unmistakably at RTS pitch!
    """
    objs: List[bpy.types.Object] = []
    cx, cy = float(center_xy[0]), float(center_xy[1])

    def _firewood_log(
        lname: str,
        lx: float,
        ly: float,
        lz: float,
        r_log: float,
        length: float,
        yaw_deg: float,
        is_split_half: bool = False,
    ) -> bpy.types.Object:
        bm = bmesh.new()
        if is_split_half:
            # Half-round split log: curved bark bottom/side + bright split flat face & cut end caps!
            segs_arc = 5
            front_v, back_v = [], []
            hl = 0.5 * length
            for i in range(segs_arc + 1):
                ang = math.pi * (i / float(segs_arc))  # 0..pi upper dome or rotated split face
                px = r_log * 1.08 * math.cos(ang)
                pz = r_log * 0.95 * math.sin(ang) - r_log * 0.35
                front_v.append(bm.verts.new((px, +hl, pz)))
                back_v.append(bm.verts.new((px, -hl, pz)))
            # Curved bark quads (material 0 = bark)
            for i in range(segs_arc):
                bm.faces.new((back_v[i], back_v[i + 1], front_v[i + 1], front_v[i])).material_index = 0
            # Flat split heartwood underside/chord face (material 1 = pale cut wood!)
            bm.faces.new((back_v[-1], back_v[0], front_v[0], front_v[-1])).material_index = 1
            # Front (+Y) and Back (-Y) pale cut-wood end faces (material 1!)
            bm.faces.new(front_v).material_index = 1
            bm.faces.new(list(reversed(back_v))).material_index = 1
        else:
            # Distinct 8-sided round log oriented along Y with pale cut-wood end caps at ±Y!
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=8,
                radius1=r_log, radius2=r_log * 0.95, depth=length,
            )
            bm.normal_update()
            for f in bm.faces:
                # Assign pale tan cut-wood material (1) to both end-grain cap faces!
                is_end_cap = all(abs(v.co.z) > 0.42 * length for v in f.verts)
                f.material_index = 1 if is_end_cap else 0
            bmesh.ops.transform(
                bm,
                matrix=Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4(),
                verts=list(bm.verts),
            )

        rot_z_m = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation((lx, ly, lz)) @ rot_z_m, verts=list(bm.verts))
        return C.create_mesh_obj(lname, bm, material=[mat_bark, mat_cut_end])

    # 3 Tiers (`4 + 3 + 2` = 9 logs) stacked beside entrance, pointing forward along +Y so ALL 9 pale cut ends pop!
    tier_rows = [
        (4, 0.040, 0.040),
        (3, 0.104, 0.039),
        (2, 0.165, 0.037),
    ]
    log_i = 0
    for count, z_off, rad in tier_rows:
        x_start = cx - 0.042 * (count - 1)
        for k in range(count):
            log_i += 1
            lx = x_start + k * 0.084
            ly_jit = cy + ((log_i % 3) - 1) * 0.014
            yaw_j = ((log_i * 5) % 3 - 1) * 3.0
            split_flag = (log_i in (2, 5, 8))
            objs.append(_firewood_log(
                f"firewood_log_{log_i}",
                lx=lx,
                ly=ly_jit,
                lz=base_z + z_off,
                r_log=rad,
                length=0.28,
                yaw_deg=yaw_j,
                is_split_half=split_flag,
            ))

    # Flanking vertical retaining stakes on -X and +X ends of the firewood stack
    for sx_s, tag in ((-0.18, "w"), (+0.18, "e")):
        objs.append(C.add_tapered_cylinder(
            f"firewood_stake_{tag}",
            r_bottom=0.018,
            r_top=0.016,
            height=0.22,
            vertices=6,
            center=(cx + sx_s, cy + 0.04, base_z + 0.11),
            bevel_width=0.003,
            material=mat_pine,
        ))
    return objs


def _add_yard_stone_walls_and_stake_fences(
    base_z: float,
    mat_cobble_light: bpy.types.Material,
    mat_cobble_mid: bpy.types.Material,
    mat_cobble_dark: bpy.types.Material,
    mat_mortar: bpy.types.Material,
    mat_pine: bpy.types.Material,
    mat_bamboo: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build organic, rounded stacked-cobble perimeter `돌담` walls (varied domed river stones
    with low hidden mortar core — NEVER flat-topped grey blocks!) and stout wooden fence posts.
    """
    objs: List[bpy.types.Object] = []
    lim = 0.865
    c_idx = 0
    cobble_mats = [mat_cobble_light, mat_cobble_mid, mat_cobble_dark]

    def _cobble_doldam_segment(tag: str, p0: Tuple[float, float], p1: Tuple[float, float], n_stones: int):
        nonlocal c_idx
        v0, v1 = Vector(p0), Vector(p1)
        seg = v1 - v0
        seg_len = seg.length
        mid = 0.5 * (v0 + v1)
        ang_z = math.degrees(math.atan2(seg.y, seg.x))
        unit_w = seg_len / float(n_stones)

        # Low recessed dark mortar spine (`height = 0.070`, well BELOW the domed top course cobbles!)
        objs.append(C.add_chamfered_beam(
            f"doldam_mortar_{tag}",
            size=(seg_len - 0.04, 0.068, 0.072),
            center=(mid.x, mid.y, base_z + 0.036),
            rot_deg=(0.0, 0.0, ang_z),
            chamfer=0.012,
            bevel_long_only=False,
            material=mat_mortar,
        ))

        for course in range(2):
            cnt = n_stones if course == 0 else max(2, n_stones - 1)
            for k in range(cnt):
                t = (k + (0.5 if course == 0 else 0.96)) / float(n_stones)
                if t >= 0.97:
                    continue
                pt = v0 + seg * t
                c_idx += 1
                h_var = 1.0 + 0.15 * math.sin(c_idx * 2.3)
                zz = base_z + (0.040 if course == 0 else 0.102 * h_var)
                rw = unit_w * (0.54 if course == 0 else 0.50)
                rd = 0.056 if course == 0 else 0.048
                rh = (0.044 if course == 0 else 0.042) * h_var
                roll = ((c_idx % 3) - 1) * 6.0
                objs.append(_add_rounded_cobble(
                    f"doldam_cobble_{c_idx}",
                    center=(pt.x, pt.y, zz),
                    radii=(rw, rd, rh),
                    rot_deg=(roll, -roll * 0.5, ang_z + ((c_idx % 5) - 2) * 6.0),
                    seed=300 + c_idx,
                    material=cobble_mats[(c_idx + course) % 3],
                ))

    # Front-East (+X, +Y) L-corner rounded cobble `돌담`
    _cobble_doldam_segment("fe_x", (0.35, lim), (lim, lim), 4)
    _cobble_doldam_segment("fe_y", (lim, lim), (lim, 0.44), 3)

    # Front-West (-X, +Y) cobble `돌담` beside entrance walkway
    _cobble_doldam_segment("fw_x", (-0.80, lim), (-0.36, lim), 3)

    # Back-East (+X, -Y) & Back-West (-X, -Y) corner cobble `돌담`
    _cobble_doldam_segment("be_y", (lim, -0.46), (lim, -lim), 3)
    _cobble_doldam_segment("bw_y", (-lim, -0.46), (-lim, -lim), 3)
    _cobble_doldam_segment("bw_x", (-lim, -lim), (-0.46, -lim), 3)

    # Stout blunt-topped wooden fence posts (`말뚝`) & horizontal pole rails
    fence_runs = [
        ((-lim, 0.84), (-lim, -0.42), 4),
        ((lim, 0.40), (lim, -0.42), 3),
        ((-0.42, -lim), (0.84, -lim), 4),
    ]
    f_idx = 0
    for p0, p1, n_posts in fence_runs:
        v0, v1 = Vector(p0), Vector(p1)
        seg = v1 - v0
        run_len = seg.length
        ang_z = math.degrees(math.atan2(seg.y, seg.x))
        for k in range(n_posts):
            t = k / float(max(1, n_posts - 1))
            pt = v0 + seg * t
            f_idx += 1
            objs.append(C.add_tapered_cylinder(
                f"fence_post_{f_idx}",
                r_bottom=0.026,
                r_top=0.024,
                height=0.19,
                vertices=6,
                center=(pt.x, pt.y, base_z + 0.095),
                bevel_width=0.005,
                material=mat_pine,
            ))
        mid = 0.5 * (v0 + v1)
        objs.append(C.add_tapered_cylinder(
            f"fence_rail_{f_idx}",
            r_bottom=0.013,
            r_top=0.013,
            height=run_len + 0.02,
            vertices=5,
            center=(mid.x, mid.y, base_z + 0.136),
            rot_deg=(0.0, 90.0, ang_z),
            bevel_width=0.0,
            material=mat_bamboo,
        ))

    return objs


# ==============================================================================
# MASTER ASSET BUILDER ENTRYPOINT (`build_tent`)
# ==============================================================================

def build_tent(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, ground, validate, audit, export `.glb`, and optionally render Studio Eevee
    contact sheet for Imjin War (1592) Joseon Tier-1 Pit-House (`tent` / `1단계 일반 움집`).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # --------------------------------------------------------------------------
    # Distinct High-Contrast Value & Hue PBR Palette (Round 2 Critic Tuned)
    # --------------------------------------------------------------------------
    # 1. Thatch Courses: golden sunlit straw + mid weathered reed + deep undercut shadow + dark rope
    mat_straw_bright = C.custom_pbr_material(
        "mat_thatch_straw_sunlit",
        base_hex="#D2AA5E",
        metallic=0.0,
        roughness=0.86,
        noise_scale=30.0,
        color_var=0.28,
        rough_var=0.12,
        bump_strength=0.34,
        voronoi_mix=0.20,
    )
    mat_reed_mid = C.custom_pbr_material(
        "mat_thatch_reed_streak",
        base_hex="#A47E43",
        metallic=0.0,
        roughness=0.90,
        noise_scale=28.0,
        color_var=0.28,
        rough_var=0.12,
        bump_strength=0.34,
        voronoi_mix=0.24,
    )
    mat_undercut_dark = C.custom_pbr_material(
        "mat_thatch_tier_undercut",
        base_hex="#5A4323",
        metallic=0.0,
        roughness=0.94,
        noise_scale=24.0,
        color_var=0.22,
        rough_var=0.10,
        bump_strength=0.30,
        voronoi_mix=0.22,
    )
    mat_yongmareum = C.custom_pbr_material(
        "mat_yongmareum_straw",
        base_hex="#DFBA73",
        metallic=0.0,
        roughness=0.84,
        noise_scale=28.0,
        color_var=0.22,
        rough_var=0.10,
        bump_strength=0.28,
        voronoi_mix=0.16,
    )
    mat_rope_dark = C.custom_pbr_material(
        "mat_saekkijul_dark_rope",
        base_hex="#5C4224",
        metallic=0.0,
        roughness=0.88,
        noise_scale=30.0,
        color_var=0.20,
        rough_var=0.10,
        bump_strength=0.26,
        voronoi_mix=0.15,
    )

    # 2. Ground Soil: darkened damp homestead earth + mossy corner soil + worn path + dark rim
    mat_dark_soil = C.custom_pbr_material(
        "mat_homestead_dark_soil",
        base_hex="#5C4834",
        metallic=0.0,
        roughness=0.92,
        noise_scale=18.0,
        color_var=0.28,
        rough_var=0.12,
        bump_strength=0.30,
        voronoi_mix=0.38,
    )
    mat_moss_earth = C.custom_pbr_material(
        "mat_homestead_moss_earth",
        base_hex="#4C4B33",
        metallic=0.0,
        roughness=0.90,
        noise_scale=20.0,
        color_var=0.28,
        rough_var=0.12,
        bump_strength=0.30,
        voronoi_mix=0.40,
    )
    mat_packed_path = C.custom_pbr_material(
        "mat_homestead_packed_path",
        base_hex="#735B41",
        metallic=0.0,
        roughness=0.88,
        noise_scale=18.0,
        color_var=0.22,
        rough_var=0.12,
        bump_strength=0.24,
        voronoi_mix=0.30,
    )
    mat_soil_rim = C.custom_pbr_material(
        "mat_homestead_soil_rim",
        base_hex="#423121",
        metallic=0.0,
        roughness=0.94,
        noise_scale=18.0,
        color_var=0.22,
        rough_var=0.10,
        bump_strength=0.28,
        voronoi_mix=0.30,
    )

    # 3. Walls vs Agungi Clay vs Firewood Cut Ends: distinct hue & value separation!
    mat_mud_wall = C.custom_pbr_material(
        "mat_hwangto_buff_wall",
        base_hex="#C8A06E",
        metallic=0.0,
        roughness=0.84,
        noise_scale=16.0,
        color_var=0.20,
        rough_var=0.12,
        bump_strength=0.24,
        voronoi_mix=0.24,
    )
    mat_burnt_clay = C.custom_pbr_material(
        "mat_agungi_burnt_clay",
        base_hex="#B5653B",
        metallic=0.0,
        roughness=0.82,
        noise_scale=18.0,
        color_var=0.24,
        rough_var=0.12,
        bump_strength=0.24,
        voronoi_mix=0.28,
    )
    mat_soot = C.custom_pbr_material(
        "mat_agungi_soot_black",
        base_hex="#1D1917",
        metallic=0.0,
        roughness=0.95,
        noise_scale=24.0,
        color_var=0.18,
        rough_var=0.10,
        bump_strength=0.22,
        voronoi_mix=0.30,
    )
    mat_pine = C.custom_pbr_material(
        "mat_joseon_dark_pine",
        base_hex="#5A321E",
        metallic=0.0,
        roughness=0.66,
        noise_scale=16.0,
        color_var=0.22,
        rough_var=0.14,
        bump_strength=0.22,
        voronoi_mix=0.10,
    )
    mat_bark = C.custom_pbr_material(
        "mat_firewood_dark_bark",
        base_hex="#52301F",
        metallic=0.0,
        roughness=0.88,
        noise_scale=22.0,
        color_var=0.26,
        rough_var=0.12,
        bump_strength=0.34,
        voronoi_mix=0.40,
    )
    mat_cut_wood = C.custom_pbr_material(
        "mat_firewood_pale_cut_end",
        base_hex="#E8C78E",
        metallic=0.0,
        roughness=0.68,
        noise_scale=24.0,
        color_var=0.14,
        rough_var=0.10,
        bump_strength=0.14,
        voronoi_mix=0.10,
    )
    mat_bucket_wood = C.get_pbr_material("raw_timber")
    mat_charred = C.get_pbr_material("charred_wood")
    mat_bamboo = C.get_pbr_material("bamboo_shaft")

    # 4. Fieldstone Cobbles (3 cool/warm grey tones) & Specular Glazed Onggi Ceramic
    mat_cobble_light = C.custom_pbr_material(
        "mat_cobble_granite_light",
        base_hex="#ABA59B",
        metallic=0.02,
        roughness=0.78,
        noise_scale=15.0,
        color_var=0.22,
        rough_var=0.14,
        bump_strength=0.26,
        voronoi_mix=0.40,
    )
    mat_cobble_mid = C.custom_pbr_material(
        "mat_cobble_granite_mid",
        base_hex="#827E76",
        metallic=0.02,
        roughness=0.80,
        noise_scale=16.0,
        color_var=0.22,
        rough_var=0.14,
        bump_strength=0.28,
        voronoi_mix=0.42,
    )
    mat_cobble_dark = C.get_pbr_material("dark_granite")

    mat_onggi_body = C.custom_pbr_material(
        "mat_onggi_gloss_chestnut",
        base_hex="#68361C",
        metallic=0.10,
        roughness=0.14,
        noise_scale=18.0,
        color_var=0.16,
        rough_var=0.08,
        bump_strength=0.04,
        voronoi_mix=0.10,
    )
    mat_onggi_shoulder = C.custom_pbr_material(
        "mat_onggi_gloss_highlight",
        base_hex="#8A4B28",
        metallic=0.12,
        roughness=0.11,
        noise_scale=18.0,
        color_var=0.14,
        rough_var=0.06,
        bump_strength=0.03,
        voronoi_mix=0.08,
    )
    mat_onggi_lid = C.custom_pbr_material(
        "mat_onggi_ceramic_lid",
        base_hex="#4D2917",
        metallic=0.08,
        roughness=0.18,
        noise_scale=18.0,
        color_var=0.14,
        rough_var=0.08,
        bump_strength=0.04,
        voronoi_mix=0.10,
    )

    mat_iron_pot = C.get_pbr_material("cast_iron")
    mat_ember = C.get_pbr_material("ember_coal")
    mat_fire_spill = C.custom_pbr_material(
        "mat_firelight_threshold_spill",
        base_hex="#E58B35",
        metallic=0.0,
        roughness=0.68,
        noise_scale=16.0,
        color_var=0.16,
        rough_var=0.10,
        bump_strength=0.08,
        voronoi_mix=0.12,
        emission_hex="#FF7A1F",
        emission_strength=1.45,
    )

    parts: List[bpy.types.Object] = []
    z_yard = 0.092

    # 1. Dark Earthy/Mossy 2x2m Homestead Base (`반지하 마당 흙터`)
    parts.extend(_add_earthen_homestead_base(
        mat_dark_soil=mat_dark_soil,
        mat_moss_earth=mat_moss_earth,
        mat_packed_path=mat_packed_path,
        mat_soil_rim=mat_soil_rim,
        mat_dark_pit=mat_soot,
    ))

    # 2. Revealed Buff-Ochre Mud Walls, Vertical Pine Posts & Rounded Fieldstone Foundation
    parts.extend(_add_pithouse_walls_and_framing(
        mat_mud_wall=mat_mud_wall,
        mat_pine=mat_pine,
        mat_raw_wood=mat_bucket_wood,
        mat_granite_light=mat_cobble_light,
        mat_granite_mid=mat_cobble_mid,
        mat_mortar=mat_cobble_dark,
        mat_dark_pit=mat_soot,
        mat_ember=mat_ember,
        mat_fire_spill=mat_fire_spill,
    ))

    # 3. Flared 3-Tier Hipped Thatch Roof (`우진각 이엉`) + Rounded Woven `용마름` Mat & Crossed Pegs
    parts.extend(_add_flared_hipped_thatch_roof(
        mat_straw_bright=mat_straw_bright,
        mat_reed_mid=mat_reed_mid,
        mat_undercut_dark=mat_undercut_dark,
        mat_rope_dark=mat_rope_dark,
        mat_yongmareum=mat_yongmareum,
        mat_pine=mat_pine,
    ))

    # 4. Projecting Timber A-Frame Porch with 3-Tier Thatch Roof & Solid 2/3 `거적문` Mat Curtain
    parts.extend(_add_aframe_entrance_and_mat_door(
        mat_pine=mat_pine,
        mat_straw_bright=mat_straw_bright,
        mat_reed_mid=mat_reed_mid,
        mat_undercut_dark=mat_undercut_dark,
        mat_rope_dark=mat_rope_dark,
        mat_mat_curtain=mat_yongmareum,
        mat_granite=mat_cobble_light,
        mat_fire_spill=mat_fire_spill,
    ))

    # 5. Front-East Burnt-Clay `아궁이` Hearth (with soot scorch & iron `가마솥`, pulled inward from fence!)
    parts.extend(_add_outdoor_agung_hearth(
        name="front_agung",
        center_xy=(0.48, 0.50),
        base_z=z_yard,
        rot_z=14.0,
        mat_burnt_clay=mat_burnt_clay,
        mat_soot=mat_soot,
        mat_granite=mat_cobble_mid,
        mat_iron_pot=mat_iron_pot,
        mat_ember=mat_ember,
        mat_cut_wood=mat_cut_wood,
        mat_bark=mat_bark,
    ))

    # 6. Rear Clay Hearth & Specular Glazed `옹기 독` Jars (pulled cleanly inward with generous fence clearance!)
    parts.extend(_add_outdoor_agung_hearth(
        name="rear_agung",
        center_xy=(-0.28, -0.66),
        base_z=z_yard,
        rot_z=180.0,
        mat_burnt_clay=mat_burnt_clay,
        mat_soot=mat_soot,
        mat_granite=mat_cobble_mid,
        mat_iron_pot=mat_iron_pot,
        mat_ember=mat_ember,
        mat_cut_wood=mat_cut_wood,
        mat_bark=mat_bark,
    ))
    parts.append(_add_onggi_jar(
        "onggi_jar_large_rear",
        center_xy=(-0.58, -0.66),
        base_z=z_yard,
        radius=0.138,
        height=0.30,
        mat_glaze_body=mat_onggi_body,
        mat_glaze_shoulder=mat_onggi_shoulder,
        mat_lid=mat_onggi_lid,
    ))
    parts.append(_add_onggi_jar(
        "onggi_jar_med_east",
        center_xy=(0.68, -0.50),
        base_z=z_yard,
        radius=0.118,
        height=0.25,
        mat_glaze_body=mat_onggi_body,
        mat_glaze_shoulder=mat_onggi_shoulder,
        mat_lid=mat_onggi_lid,
    ))

    # 7. Stacked Split/Round Firewood (`장작단`) with Pale Cut-Wood Ends Facing +Y beside Entrance!
    parts.extend(_add_firewood_stack(
        center_xy=(-0.51, 0.56),
        base_z=z_yard,
        mat_bark=mat_bark,
        mat_cut_end=mat_cut_wood,
        mat_pine=mat_pine,
    ))

    # 8. Staved Wooden Water Bucket (`나무 물통`, pulled inward with clean fence clearance)
    parts.extend(_add_wooden_bucket(
        "water_bucket_ne",
        center_xy=(0.38, -0.68),
        base_z=z_yard,
        mat_wood=mat_bucket_wood,
        mat_hoop=mat_charred,
        mat_dark=mat_soot,
    ))

    # 9. Rounded Stacked-Cobble Dry-Stone `돌담` & Stout Wooden Fence Posts
    parts.extend(_add_yard_stone_walls_and_stake_fences(
        base_z=z_yard,
        mat_cobble_light=mat_cobble_light,
        mat_cobble_mid=mat_cobble_mid,
        mat_cobble_dark=mat_cobble_dark,
        mat_mortar=mat_soil_rim,
        mat_pine=mat_pine,
        mat_bamboo=mat_bamboo,
    ))

    # Merge into one clean grounded multi-material Mesh object within <= 2500 tris
    tent_mesh = C.join_and_ground_meshes(
        parts,
        name="JoseonPitHouseTent",
        target_max_tris=min(max_tris, 2480),
        keep_sharp_angle=0.65,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    tent_mesh.data.validate(clean_customdata=False)
    tent_mesh.data.update()

    if out_sheet_path:
        C._base.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[tent_mesh],
            title="JOSEON DYNASTY (1592) - TIER-1 PIT-HOUSE DWELLING [2X2M]",
            subtitle="IMJIN WAR FOLK ARCHITECTURE  |  CHOGA UMJIP / AGUNGI / ONGGI",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[tent_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    args_after = list(argv[list(argv).index("--") + 1 :]) if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon 1592 `tent` (1단계 일반 움집) GLB + contact sheet.")
    parser.add_argument("--round", type=int, default=DEFAULT_ROUND, help="Round number for default output naming.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb file path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact sheet .png file path.")
    return parser.parse_args(args_after)


if __name__ == "__main__":
    cli = _parse_cli_args(sys.argv)
    artifacts_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    glb_out = cli.out_glb or os.path.join(artifacts_dir, f"{ASSET_ID}_round_{cli.round}.glb")
    sheet_out = cli.out_sheet or os.path.join(artifacts_dir, f"{ASSET_ID}_round_{cli.round}_compare.png")
    build_tent(out_glb_path=glb_out, out_sheet_path=sheet_out)
