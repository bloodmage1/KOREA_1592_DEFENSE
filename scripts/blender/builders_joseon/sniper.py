#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Dynasty Asset Builder — `sniper` (Round 4 Final Polish)
조선 승자총통 사수 (Joseon Seungja Hand-Cannon Marksman / Friendly Long-Range Gunner, <= 900 tris)

100% hand-crafted zero-Decimate BMesh topology (<= 890 / 900 raw triangles) resolving all Round 4 critic items:
  1. [Armor Sleeves & Torso]: Wide bell-flared navy `두정갑` upper-arm armor sleeves (`갑옷 소매/견갑`) with
     bold crimson elbow trim overlapping narrower crimson inner forearms, rooted smoothly into rounded
     sloped shoulders (zero thin stick cylinders or boxy torso corners).
  2. [Slow-Match Cord & Hwando]: Smooth 8-segment curved warm-hemp coiled slow-match loop (`화승 약선`)
     under the gun (`UnderCord` bone), unhooked (`scale -> 0.01`) in `IDLE 2` when held as a curved
     glowing-ember matchcord in the left hand while the Seungja cannon cradles snugly against the right
     hip/forearm; side `환도` scabbard angled steeply along the left hip skirt (`L_Skirt`) with zero
     backward stick protrusion.
  3. [Trousers & Skirt Split]: Puffed warm off-white cotton `바지` legs tapering into high dark `목화`
     ankle wraps/boots, framed by a clean narrow rear/front coat split.
  4. [Materials - Rivets & Muzzle Blast]: High-visibility warm gold-brass `두정` stud accents distributed
     across shoulder sleeves, back coat panels, chest, and skirts; warm off-white cotton `바지`; vivid
     saturated fiery orange-gold `ATTACK 2` muzzle blast (no pale pink/white desaturation).
  5. [Locomotion MOVE 1..4]: Distinct knee flexion (`20°-52°`) across contact/recoil/passing/high-point
     phases, `~9°` forward march torso lean, vertical pelvis bounce, shoulder counter-rotation, and heavy
     `승자총통` barrel sway.
  6. [Attack & Death Poses]: `ATTACK 2` keeps the `승자총통` braced high at shoulder/cheek level (no drop
     to hip height); `ATTACK 3` pitches the upper torso back `~28°` and lifts/unweights the front foot
     clearly off the ground; `DEATH 1` has a smooth natural left arm/wrist arc with zero 90° wrist kink.
"""

from __future__ import annotations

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
# 1. ZERO-DECIMATE LOW-POLY BMESH SCULPTING HELPERS
# ==============================================================================

def _add_lofted_tube(
    name: str,
    p0: Vector,
    p1: Vector,
    radii_t: Sequence[Tuple[float, float, int]],
    sides: int = 6,
    ellipticity: Tuple[float, float] = (1.0, 1.0),
    phase_offset_half: bool = False,
    cap_start: bool = True,
    cap_end: bool = True,
    materials: Sequence[bpy.types.Material] = (),
    smooth: bool = True,
    rigid_bone: Optional[str] = None,
) -> bpy.types.Object:
    """Budget-disciplined multi-material loft along p0 -> p1 with optional mirror-symmetric phase offset."""
    bm = bmesh.new()
    axis = p1 - p0
    length = max(1e-4, axis.length)
    w_dir = axis / length
    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    ex, ey = float(ellipticity[0]), float(ellipticity[1])
    n_s = max(3, int(sides))
    ph0 = 0.5 if phase_offset_half else 0.0

    rings: List[List[bmesh.types.BMVert]] = []
    span_mats: List[int] = []
    for t_val, rad, midx in radii_t:
        c_pt = p0 + w_dir * (length * float(t_val))
        row = []
        for s_i in range(n_s):
            ang = (2.0 * math.pi * (s_i + ph0)) / float(n_s)
            pt = c_pt + u_dir * (rad * ex * math.cos(ang)) + v_dir * (rad * ey * math.sin(ang))
            row.append(bm.verts.new(pt))
        rings.append(row)
        span_mats.append(int(midx))

    for ri in range(len(rings) - 1):
        midx = span_mats[ri]
        for s_i in range(n_s):
            ns = (s_i + 1) % n_s
            bm.faces.new((rings[ri][s_i], rings[ri][ns], rings[ri + 1][ns], rings[ri + 1][s_i])).material_index = midx

    if cap_start:
        p_s = bm.verts.new(p0 + w_dir * (length * float(radii_t[0][0]) - float(radii_t[0][1]) * 0.34))
        for s_i in range(n_s):
            ns = (s_i + 1) % n_s
            bm.faces.new((p_s, rings[0][ns], rings[0][s_i])).material_index = span_mats[0]
    if cap_end:
        p_e = bm.verts.new(p0 + w_dir * (length * float(radii_t[-1][0]) + float(radii_t[-1][1]) * 0.32))
        for s_i in range(n_s):
            ns = (s_i + 1) % n_s
            bm.faces.new((rings[-1][s_i], rings[-1][ns], p_e)).material_index = span_mats[-1]

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=list(materials))
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    if rigid_bone:
        C.tag_rigid_bone(obj, rigid_bone)
    return obj


def _add_brass_stud_plaques(
    name: str,
    studs: Sequence[Tuple[Vector, Vector]],
    size: float,
    material: bpy.types.Material,
    rigid_bone: Optional[str] = None,
) -> bpy.types.Object:
    """Create high-visibility warm gold-brass diamond `두정` stud plaques (2 tris each) proud of navy armor."""
    bm = bmesh.new()
    z_ref = Vector((0.0, 0.0, 1.0))
    hs = float(size)
    for pos, nrm in studs:
        nu = nrm.normalized()
        up = Vector((0.0, 1.0, 0.0)) if abs(nu.dot(z_ref)) > 0.92 else z_ref
        u = up.cross(nu).normalized() * hs
        v = nu.cross(u).normalized() * hs
        c = pos + nu * 0.007
        v0 = bm.verts.new(c - u)
        v1 = bm.verts.new(c - v)
        v2 = bm.verts.new(c + u)
        v3 = bm.verts.new(c + v)
        bm.faces.new((v0, v1, v2, v3))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=material)
    if rigid_bone:
        C.tag_rigid_bone(obj, rigid_bone)
    return obj


def _build_torso_collar_trim_and_harness(
    sp_h: Vector,
    ch_t: Vector,
    belt_z: float,
    mat_collar_white: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    mat_strap: bpy.types.Material,
    mat_stud_gold: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Build crisp `동정` V-collar, symmetrical center crimson trim, X-harness, clasps, and front/back `두정` studs."""
    objs: List[bpy.types.Object] = []
    ny, nz = float(ch_t.y), float(ch_t.z)

    # 1. Crisp Inner V-Collar (`동정`, 12 tris)
    bm_c = bmesh.new()
    c_top = [
        (-0.088, ny + 0.015, nz + 0.026),
        (-0.074, ny - 0.095, nz + 0.012),
        ( 0.000, ny - 0.166, nz - 0.046),
        (+0.074, ny - 0.095, nz + 0.012),
        (+0.088, ny + 0.015, nz + 0.026),
    ]
    c_bot = [
        (-0.110, ny + 0.015, nz - 0.010),
        (-0.098, ny - 0.120, nz - 0.030),
        ( 0.000, ny - 0.190, nz - 0.100),
        (+0.098, ny - 0.120, nz - 0.030),
        (+0.110, ny + 0.015, nz - 0.010),
    ]
    vt = [bm_c.verts.new(p) for p in c_top]
    vb = [bm_c.verts.new(p) for p in c_bot]
    for i in range(4):
        bm_c.faces.new((vt[i], vb[i], vb[i + 1], vt[i + 1]))
    vi = [bm_c.verts.new((c_top[i][0] * 0.70, c_top[i][1] + 0.026, c_top[i][2] + 0.005)) for i in (1, 2, 3)]
    for i in range(2):
        bm_c.faces.new((vi[i], vt[i + 1], vt[i + 2], vi[i + 1]))
    bmesh.ops.recalc_face_normals(bm_c, faces=list(bm_c.faces))
    objs.append(C.create_mesh_obj("sniper_dongjeong_collar", bm_c, material=mat_collar_white))

    # 2. Symmetrical Center-Opening Crimson Trim (`두정갑 앞섶 단`, 4 tris)
    bm_t = bmesh.new()
    hw = 0.018
    t_pts = [
        (belt_z + 0.024, -0.160),
        (0.5 * (belt_z + nz), -0.180),
        (nz - 0.092, -0.168),
    ]
    t_rows = [[bm_t.verts.new((-hw, yy, zz)), bm_t.verts.new((+hw, yy, zz))] for zz, yy in t_pts]
    for i in range(2):
        bm_t.faces.new((t_rows[i][0], t_rows[i][1], t_rows[i + 1][1], t_rows[i + 1][0]))
    bmesh.ops.recalc_face_normals(bm_t, faces=list(bm_t.faces))
    objs.append(C.create_mesh_obj("sniper_center_crimson_trim", bm_t, material=mat_crimson))

    # 3. Symmetrical Leather Harness (`혁대`: X-back + twin front straps) & Brass Clasps (20 tris)
    bm_s = bmesh.new()
    z_lo = belt_z + 0.020
    z_hi = nz - 0.024

    def _strap_ridge(pa: Vector, pb: Vector, n_out: Vector, hw_s: float = 0.020, h_s: float = 0.014):
        d = (pb - pa).normalized()
        side = d.cross(n_out).normalized() * hw_s
        crest = n_out.normalized() * h_s
        a0, a1, am = bm_s.verts.new(pa - side), bm_s.verts.new(pa + side), bm_s.verts.new(pa + crest)
        b0, b1, bm_v = bm_s.verts.new(pb - side), bm_s.verts.new(pb + side), bm_s.verts.new(pb + crest)
        bm_s.faces.new((a0, am, bm_v, b0)).material_index = 0
        bm_s.faces.new((am, a1, b1, bm_v)).material_index = 0

    _strap_ridge(Vector((-0.116, +0.144, z_lo)), Vector((+0.120, +0.146, z_hi)), Vector((0.0, +1.0, 0.0)))
    _strap_ridge(Vector((+0.116, +0.144, z_lo)), Vector((-0.120, +0.146, z_hi)), Vector((0.0, +1.0, 0.0)))
    _strap_ridge(Vector((-0.094, -0.156, z_lo)), Vector((-0.114, -0.144, z_hi)), Vector((0.0, -1.0, 0.0)))
    _strap_ridge(Vector((+0.094, -0.156, z_lo)), Vector((+0.114, -0.144, z_hi)), Vector((0.0, -1.0, 0.0)))

    for by, n_s, bw, bh, bz_c in (
        (-0.180, -1.0, 0.036, 0.030, belt_z),
        (+0.160, +1.0, 0.028, 0.028, 0.5 * (z_lo + z_hi)),
    ):
        v0 = bm_s.verts.new((-bw, by, bz_c))
        v1 = bm_s.verts.new((0.0, by + n_s * 0.008, bz_c - bh))
        v2 = bm_s.verts.new((+bw, by, bz_c))
        v3 = bm_s.verts.new((0.0, by + n_s * 0.008, bz_c + bh))
        f = bm_s.faces.new((v0, v1, v2, v3) if n_s < 0 else (v0, v3, v2, v1))
        f.material_index = 1

    bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces))
    objs.append(C.create_mesh_obj("sniper_harness_buckles", bm_s, material=[mat_strap, mat_stud_gold]))

    # 4. Prominent Gold-Brass `두정` Studs across Front Chest AND Back Coat Panels (14 studs = 28 tris)
    torso_studs: List[Tuple[Vector, Vector]] = []
    for sx in (-1.0, +1.0):
        # Front chest rows
        torso_studs.append((Vector((sx * 0.056, -0.170, belt_z + 0.11)), Vector((sx * 0.22, -1.0, 0.0))))
        torso_studs.append((Vector((sx * 0.058, -0.172, belt_z + 0.22)), Vector((sx * 0.22, -1.0, 0.0))))
        torso_studs.append((Vector((sx * 0.148, -0.132, belt_z + 0.18)), Vector((sx * 0.62, -0.8, 0.0))))
        # Upper & Lower Back Coat Panel rows (clearly visible in 135° BACK-RIGHT & 225° BACK-LEFT!)
        torso_studs.append((Vector((sx * 0.068, +0.154, belt_z + 0.09)), Vector((sx * 0.28, +1.0, 0.0))))
        torso_studs.append((Vector((sx * 0.136, +0.142, belt_z + 0.18)), Vector((sx * 0.55, +0.9, 0.05))))
        torso_studs.append((Vector((sx * 0.072, +0.148, belt_z + 0.29)), Vector((sx * 0.30, +1.0, 0.15))))
        torso_studs.append((Vector((sx * 0.142, +0.126, belt_z + 0.28)), Vector((sx * 0.60, +0.8, 0.18))))
    objs.append(_add_brass_stud_plaques("sniper_torso_studs", torso_studs, 0.022, mat_stud_gold))

    return objs


def _build_head_and_wide_jeollip(
    head_base: Vector,
    mat_skin: bpy.types.Material,
    mat_beard: bpy.types.Material,
    mat_slate_iron: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_stud_gold: bpy.types.Material,
    mat_indigo: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    mat_plume: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Expressive bearded Joseon marksman head + wide outward-flared dark slate-iron `전립` (Jeollip) hat."""
    objs: List[bpy.types.Object] = []
    hx, hy, hz = float(head_base.x), float(head_base.y), float(head_base.z)

    objs.append(_add_lofted_tube(
        "sniper_neck",
        Vector((hx, hy, hz - 0.035)),
        Vector((hx, hy - 0.008, hz + 0.048)),
        [(0.0, 0.064, 0), (1.0, 0.058, 0)],
        sides=4, cap_start=False, cap_end=False, materials=[mat_skin],
    ))

    objs.append(_add_lofted_tube(
        "sniper_head",
        Vector((hx, hy - 0.020, hz + 0.022)),
        Vector((hx, hy - 0.018, hz + 0.195)),
        [(0.0, 0.074, 0), (0.45, 0.106, 0), (1.0, 0.088, 0)],
        sides=6, ellipticity=(0.94, 1.06), phase_offset_half=True, cap_start=True, cap_end=False,
        materials=[mat_skin], rigid_bone="Head",
    ))

    # Nose + Proud-Offset Mustache & Compact Chin Goatee (9 tris, zero goggle-blob splitting!)
    bm_b = bmesh.new()
    n0 = bm_b.verts.new((hx - 0.016, hy - 0.122, hz + 0.082))
    n1 = bm_b.verts.new((hx + 0.016, hy - 0.122, hz + 0.082))
    n2 = bm_b.verts.new((hx,         hy - 0.122, hz + 0.120))
    nt = bm_b.verts.new((hx,         hy - 0.144, hz + 0.085))
    for tri in ((n0, nt, n2), (nt, n1, n2), (n0, n1, nt)):
        bm_b.faces.new(tri).material_index = 0

    b_top_l = bm_b.verts.new((hx + 0.042, hy - 0.118, hz + 0.062))
    b_top_c = bm_b.verts.new((hx,         hy - 0.136, hz + 0.068))
    b_top_r = bm_b.verts.new((hx - 0.042, hy - 0.118, hz + 0.062))
    b_jaw_l = bm_b.verts.new((hx + 0.030, hy - 0.120, hz + 0.024))
    b_tip   = bm_b.verts.new((hx,         hy - 0.134, hz + 0.004))
    b_jaw_r = bm_b.verts.new((hx - 0.030, hy - 0.120, hz + 0.024))
    b_back  = bm_b.verts.new((hx,         hy - 0.092, hz + 0.020))
    for tri in (
        (b_top_r, b_jaw_r, b_top_c), (b_jaw_r, b_tip, b_top_c),
        (b_top_c, b_tip,   b_jaw_l), (b_top_c, b_jaw_l, b_top_l),
        (b_back,  b_tip,   b_jaw_r), (b_back,  b_jaw_l, b_tip),
    ):
        bm_b.faces.new(tri).material_index = 1
    bmesh.ops.recalc_face_normals(bm_b, faces=list(bm_b.faces))
    face_obj = C.create_mesh_obj("sniper_nose_beard", bm_b, material=[mat_skin, mat_beard])
    C.tag_rigid_bone(face_obj, "Head")
    objs.append(face_obj)

    # Wide, Outward-Flared Dark Forged Slate-Iron Jeollip (`철제 전립`, 7 segs = 63 + 12 = 75 tris)
    bm_h = bmesh.new()
    segs = 7
    bz = hz + 0.154
    tilt_m = Euler((math.radians(-11.0), 0.0, 0.0), "XYZ").to_matrix()
    center_h = Vector((hx, hy + 0.006, bz))

    profile = [
        (0.238, 0.244, -0.003),  # wide flared outer brass brim wire
        (0.220, 0.226,  0.006),  # wide slate-iron flat-flared brim shelf
        (0.132, 0.138,  0.024),  # crown base
        (0.118, 0.124,  0.088),  # slate-iron lower dome
        (0.066, 0.070,  0.136),  # slate-iron upper dome
        (0.024, 0.026,  0.156),  # brass finial socket (`첨주`)
    ]
    span_m = [1, 0, 0, 0, 1]
    rings = [
        [bm_h.verts.new(center_h + (tilt_m @ Vector((rx * math.cos((2.0 * math.pi * i) / segs),
                                                     ry * math.sin((2.0 * math.pi * i) / segs), dz))))
         for i in range(segs)]
        for rx, ry, dz in profile
    ]
    apex = bm_h.verts.new(center_h + (tilt_m @ Vector((0.0, 0.0, 0.220))))

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm_h.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = span_m[ri]
    for i in range(segs):
        ni = (i + 1) % segs
        bm_h.faces.new((rings[-1][i], rings[-1][ni], apex)).material_index = 1

    # 3 Meridian Brass Ribs (front, left, right; rear covered by plume = 12 tris)
    for rib_ang in (0.0, math.pi, 1.5 * math.pi):
        ca, sa = math.cos(rib_ang), math.sin(rib_ang)
        tx, ty = -sa * 0.008, ca * 0.008
        r_pts = [
            (0.135 * ca, 0.141 * sa, 0.024),
            (0.121 * ca, 0.127 * sa, 0.088),
            (0.027 * ca, 0.029 * sa, 0.154),
        ]
        rib_rows = [
            [bm_h.verts.new(center_h + (tilt_m @ Vector((px - tx, py - ty, pz)))),
             bm_h.verts.new(center_h + (tilt_m @ Vector((px + tx, py + ty, pz))))]
            for px, py, pz in r_pts
        ]
        for k in range(2):
            bm_h.faces.new((rib_rows[k][0], rib_rows[k][1], rib_rows[k + 1][1], rib_rows[k + 1][0])).material_index = 1

    bmesh.ops.recalc_face_normals(bm_h, faces=list(bm_h.faces))
    helm_obj = C.create_mesh_obj("sniper_helmet", bm_h, material=[mat_slate_iron, mat_gold])
    for p in helm_obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(helm_obj, "Head")
    objs.append(helm_obj)

    # Dark Navy Studded Neck & Ear Flaps (`드림`, 16 tris + 3 studs)
    bm_f = bmesh.new()
    n_arc = 5
    f_rows = [
        [bm_f.verts.new((hx + rad_s * math.cos(math.radians(-35.0 + 62.5 * k)),
                         hy + rad_s * 1.04 * math.sin(math.radians(-35.0 + 62.5 * k)), bz + dz))
         for k in range(n_arc)]
        for rad_s, dz in ((0.126, -0.006), (0.156, -0.095), (0.166, -0.128))
    ]
    for ri in range(2):
        for k in range(n_arc - 1):
            bm_f.faces.new((f_rows[ri][k], f_rows[ri + 1][k], f_rows[ri + 1][k + 1], f_rows[ri][k + 1])).material_index = ri
    bmesh.ops.recalc_face_normals(bm_f, faces=list(bm_f.faces))
    flap_obj = C.create_mesh_obj("sniper_neck_flaps", bm_f, material=[mat_indigo, mat_crimson])
    for p in flap_obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(flap_obj, "Head")
    objs.append(flap_obj)

    flap_studs = [
        (Vector((hx - 0.146, hy - 0.015, bz - 0.056)), Vector((-1.0, -0.2, 0.0))),
        (Vector((hx + 0.146, hy - 0.015, bz - 0.056)), Vector((+1.0, -0.2, 0.0))),
        (Vector((hx,         hy + 0.152, bz - 0.056)), Vector((0.0,  +1.0, 0.0))),
    ]
    objs.append(_add_brass_stud_plaques("sniper_flap_studs", flap_studs, 0.014, mat_stud_gold, rigid_bone="Head"))

    # Flowing Crimson Horsehair Plume (`상모`, 16 tris)
    bm_p = bmesh.new()
    plume_pts = [
        (center_h + (tilt_m @ Vector((0.0, 0.012, 0.195))), 0.022),
        (center_h + (tilt_m @ Vector((0.010, 0.105, 0.185))), 0.046),
    ]
    p_sides = 4
    p_rings = [
        [bm_p.verts.new(pt + Vector((rad * 0.85 * math.cos((2.0 * math.pi * s) / p_sides),
                                     rad * 0.65 * math.sin((2.0 * math.pi * s) / p_sides),
                                     rad * 0.90 * math.sin((2.0 * math.pi * s) / p_sides))))
         for s in range(p_sides)]
        for pt, rad in plume_pts
    ]
    ps = bm_p.verts.new(center_h + (tilt_m @ Vector((0.0, 0.0, 0.180))))
    pe = bm_p.verts.new(center_h + (tilt_m @ Vector((0.014, 0.195, 0.040))))
    for s in range(p_sides):
        ns = (s + 1) % p_sides
        bm_p.faces.new((ps, p_rings[0][ns], p_rings[0][s]))
        bm_p.faces.new((p_rings[-1][s], p_rings[-1][ns], pe))
        bm_p.faces.new((p_rings[0][s], p_rings[0][ns], p_rings[1][ns], p_rings[1][s]))
    bmesh.ops.recalc_face_normals(bm_p, faces=list(bm_p.faces))
    plume_obj = C.create_mesh_obj("sniper_plume", bm_p, material=mat_plume)
    for p in plume_obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(plume_obj, "Head")
    objs.append(plume_obj)

    return objs


def _build_flared_dujeonggap_armor_sleeve(
    side: str,
    x_sign: float,
    ua_h: Vector,
    ua_t: Vector,
    mat_indigo: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    mat_stud_gold: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build wide, bell-flared Joseon `두정갑` upper-arm armor sleeves (`갑옷 소매 / 견갑`):
      - Smooth rounded shoulder dome (`r = 0.082`) overlapping organically into the sloped chest shoulder
      - Widens & flares gracefully to a broad `r = 0.104` crimson-trimmed elbow cuff with inward return lip,
        dramatically overlapping the slimmer (`r = 0.052`) crimson inner cloth forearm!
      - 4 gleaming gold `두정` studs visible from front, side, and back turntable views!
    """
    objs: List[bpy.types.Object] = []
    axis = (ua_t - ua_h).normalized()
    p0 = ua_h + Vector((-x_sign * 0.042, 0.0, 0.015))
    p1 = ua_t + axis * 0.035

    sleeve = _add_lofted_tube(
        f"sniper_{side}_armor_sleeve",
        p0, p1,
        [
            (0.00, 0.066, 0),  # smooth rounded shoulder slope blending cleanly into chest cuirass
            (0.48, 0.092, 0),  # full armored upper sleeve body
            (0.74, 0.100, 1),  # flared crimson elbow border start
            (1.00, 0.106, 1),  # wide flared bell cuff rim overlapping narrower forearm!
        ],
        sides=5, ellipticity=(0.98, 1.04), cap_start=True, cap_end=True,
        materials=[mat_indigo, mat_crimson],
    )
    objs.append(sleeve)

    # 4 Gold-Brass `두정` Studs around the armored sleeve (front, outer-high, outer-low, back!)
    c_hi = p0.lerp(p1, 0.32)
    c_lo = p0.lerp(p1, 0.58)
    objs.append(_add_brass_stud_plaques(
        f"sniper_{side}_sleeve_studs",
        [
            (c_hi + Vector((x_sign * 0.088,  0.000, 0.012)), Vector((x_sign,  0.00, 0.25))),
            (c_lo + Vector((x_sign * 0.095,  0.000, 0.005)), Vector((x_sign,  0.00, 0.15))),
            (c_lo + Vector((x_sign * 0.052, -0.084, 0.005)), Vector((x_sign * 0.5, -0.88, 0.12))),
            (c_lo + Vector((x_sign * 0.052, +0.084, 0.005)), Vector((x_sign * 0.5, +0.88, 0.12))),
        ],
        0.020, mat_stud_gold, rigid_bone=f"{side}_UpperArm",
    ))
    return objs


def _build_dynamic_brigandine_skirts(
    waist_z: float,
    hem_z: float,
    mat_indigo: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    mat_stud_gold: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Full-wrap Left (`L_Skirt`) and Right (`R_Skirt`) center-split brigandine skirts (`두정갑 하단 자락`)
    with narrow lined front AND rear slits + high-visibility front/side/back gold `두정` studs.
    """
    objs: List[bpy.types.Object] = []
    z_hem_band = hem_z + 0.25 * (waist_z - hem_z)

    for side_name, x_sign in (("L", +1.0), ("R", -1.0)):
        bname = f"{side_name}_Skirt"
        bm = bmesh.new()
        n_arc = 4
        levels = [
            (waist_z + 0.032, 0.174, 0.154, 0.010),
            (z_hem_band,      0.242, 0.220, 0.013),
            (hem_z,           0.264, 0.240, 0.015),
        ]
        rows: List[List[bmesh.types.BMVert]] = []
        for zz, rx, ry, x_gap in levels:
            row = []
            for k in range(n_arc):
                # Wraps -88.5 deg (narrow front split) around hip to +88.5 deg (narrow rear split!)
                ang = math.radians(-88.5 + (177.0 * k) / float(n_arc - 1))
                ca, sa = math.cos(ang), math.sin(ang)
                row.append(bm.verts.new((x_sign * max(x_gap, rx * ca), ry * sa, zz)))
            rows.append(row)

        for li in range(len(rows) - 1):
            r0, r1 = rows[li], rows[li + 1]
            for k in range(n_arc - 1):
                if x_sign > 0:
                    bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1])).material_index = li
                else:
                    bm.faces.new((r0[k + 1], r1[k + 1], r1[k], r0[k])).material_index = li

        # Front crimson split return lip framing the center coat opening crisply
        in_e = [bm.verts.new((rows[li][0].co.x, rows[li][0].co.y * 0.84, rows[li][0].co.z)) for li in range(len(levels))]
        for li in range(len(levels) - 1):
            vo0, vo1 = rows[li][0], rows[li + 1][0]
            vi0, vi1 = in_e[li], in_e[li + 1]
            if x_sign > 0:
                bm.faces.new((vi0, vi1, vo1, vo0)).material_index = 1
            else:
                bm.faces.new((vo0, vo1, vi1, vi0)).material_index = 1

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        sk_obj = C.create_mesh_obj(f"sniper_skirt_{side_name}", bm, material=[mat_indigo, mat_crimson])
        for p in sk_obj.data.polygons:
            p.use_smooth = True
        C.tag_rigid_bone(sk_obj, bname)
        objs.append(sk_obj)

        # 6 High-Visibility Gold `두정` Studs per Skirt Panel (2 front, 2 side, 2 rear!)
        sk_studs = [
            (Vector((x_sign * 0.095, -0.184, 0.70)), Vector((x_sign * 0.42, -0.90, 0.12))),
            (Vector((x_sign * 0.110, -0.202, 0.54)), Vector((x_sign * 0.42, -0.90, 0.12))),
            (Vector((x_sign * 0.214, -0.045, 0.63)), Vector((x_sign * 0.95, -0.20, 0.12))),
            (Vector((x_sign * 0.224, +0.045, 0.53)), Vector((x_sign * 0.95, +0.20, 0.12))),
            (Vector((x_sign * 0.095, +0.186, 0.70)), Vector((x_sign * 0.42, +0.90, 0.12))),
            (Vector((x_sign * 0.110, +0.204, 0.54)), Vector((x_sign * 0.42, +0.90, 0.12))),
        ]
        objs.append(_add_brass_stud_plaques(f"sniper_skirt_studs_{side_name}", sk_studs, 0.022, mat_stud_gold, rigid_bone=bname))

    return objs


def _build_mokhwa_boot(
    name: str,
    ankle: Vector,
    mat_boot_dark: bpy.types.Material,
    mat_sole_welt: bpy.types.Material,
) -> bpy.types.Object:
    """Zero-Decimate Plump Rounded Joseon Military Boot (`화/목화`, 26 tris) with stone-white sole welt."""
    bm = bmesh.new()
    ax, ay = float(ankle.x), float(ankle.y)
    slices = [
        (+0.072, 0.056, 0.030, 0.150),
        (-0.025, 0.062, 0.030, 0.122),
        (-0.148, 0.050, 0.032, 0.068),
    ]
    rings = [
        [
            bm.verts.new((ax - hw,        ay + dy, 0.0)),
            bm.verts.new((ax + hw,        ay + dy, 0.0)),
            bm.verts.new((ax + hw * 1.04, ay + dy, z_welt)),
            bm.verts.new((ax,             ay + dy, zt)),
            bm.verts.new((ax - hw * 1.04, ay + dy, z_welt)),
        ]
        for dy, hw, z_welt, zt in slices
    ]
    for si in range(2):
        r0, r1 = rings[si], rings[si + 1]
        for k in range(5):
            nk = (k + 1) % 5
            bm.faces.new((r0[k], r0[nk], r1[nk], r1[k])).material_index = 1 if k in (0, 1, 4) else 0
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    rt = rings[-1]
    toe_tip = bm.verts.new((ax, ay - 0.172, 0.036))
    for k in range(5):
        nk = (k + 1) % 5
        bm.faces.new((rt[k], rt[nk], toe_tip)).material_index = 1 if k in (0, 1, 4) else 0
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=[mat_boot_dark, mat_sole_welt])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_seungja_cannon_matchcord_and_blast(
    grip_pos: Vector,
    mat_walnut: bpy.types.Material,
    mat_bronze: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_bore: bpy.types.Material,
    mat_hemp: bpy.types.Material,
    mat_blast_core: bpy.types.Material,
    mat_ember: bpy.types.Material,
    mat_smoke: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build the authentic 1592 Joseon Seungja Chongtong (`승자총통`):
      1. Sturdy dark-walnut wooden stock & tiller (`개머리판`, 22 tris).
      2. Heavy-caliber straight cylindrical cast-bronze barrel + 4 stepped bamboo-node rings (`마디`) +
         cylindrical muzzle collar + deep dark bore (115 tris).
      3. Smooth 8-segment curved warm-hemp coiled slow-match loop (`화승 약선`, 48 tris) on `UnderCord` bone
         (unhooked/hidden via bone scale during `IDLE 2` so zero duplicate loop appears!).
      4. Vivid fiery orange-gold `MuzzleFX` blast (16 tris) + `BreechFX` touch-hole smoke puff (8 tris).
    """
    objs: List[bpy.types.Object] = []
    gx, gy, gz = float(grip_pos.x), float(grip_pos.y), float(grip_pos.z)
    bz_c = gz + 0.066

    # 1. Sturdy Dark-Walnut Wooden Stock/Tiller (`개머리판`, 3 slices x 4 verts = 20 tris)
    bm_s = bmesh.new()
    stock_prof = [
        (+0.38, 0.038, -0.150, -0.002),
        (-0.02, 0.036, -0.038, +0.040),
        (-0.48, 0.038, -0.020, +0.056),
    ]
    s_rings = [
        [
            bm_s.verts.new((gx - hw * 0.88, gy + dy, gz + zb)),
            bm_s.verts.new((gx + hw * 0.88, gy + dy, gz + zb)),
            bm_s.verts.new((gx + hw,        gy + dy, gz + zt)),
            bm_s.verts.new((gx - hw,        gy + dy, gz + zt)),
        ]
        for dy, hw, zb, zt in stock_prof
    ]
    for si in range(len(s_rings) - 1):
        r0, r1 = s_rings[si], s_rings[si + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm_s.faces.new((r0[k], r0[nk], r1[nk], r1[k])).material_index = 0
    bm_s.faces.new(list(reversed(s_rings[0]))).material_index = 1
    bm_s.faces.new(s_rings[-1]).material_index = 1
    bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces))
    stock_obj = C.create_mesh_obj("sniper_seungja_stock", bm_s, material=[mat_walnut, mat_gold])
    C.tag_rigid_bone(stock_obj, "Weapon_R")
    objs.append(stock_obj)

    # 2. Straight Heavy-Caliber Cylindrical Bronze Barrel + 5 Stepped Collars (115 tris)
    bm_b = bmesh.new()
    segs = 5
    r_shaft = 0.056
    shaft_prof = [
        (-0.04, r_shaft, 0),
        (-0.96, r_shaft, 1),
        (-0.96, 0.038,   2),
    ]
    sh_rings = [
        [bm_b.verts.new((gx + rad * math.cos((2.0 * math.pi * i) / segs), gy + dy,
                         bz_c + rad * math.sin((2.0 * math.pi * i) / segs)))
         for i in range(segs)]
        for dy, rad, _ in shaft_prof
    ]
    breech_c = bm_b.verts.new((gx, gy - 0.025, bz_c))
    bore_c = bm_b.verts.new((gx, gy - 0.82, bz_c))

    for ri in range(len(sh_rings) - 1):
        midx = shaft_prof[ri][2]
        for i in range(segs):
            ni = (i + 1) % segs
            bm_b.faces.new((sh_rings[ri][i], sh_rings[ri + 1][i], sh_rings[ri + 1][ni], sh_rings[ri][ni])).material_index = midx
    for i in range(segs):
        ni = (i + 1) % segs
        bm_b.faces.new((sh_rings[0][ni], sh_rings[0][i], breech_c)).material_index = 0
        bm_b.faces.new((sh_rings[-1][i], sh_rings[-1][ni], bore_c)).material_index = 2

    collar_specs = [
        (-0.14,  -0.185, 0.070, 1),
        (-0.32,  -0.362, 0.069, 1),
        (-0.51,  -0.552, 0.069, 1),
        (-0.70,  -0.742, 0.069, 1),
        (-0.895, -0.962, 0.074, 1),
    ]
    for cy0, cy1, r_col, c_mat in collar_specs:
        r_rear = [
            bm_b.verts.new((gx + r_col * math.cos((2.0 * math.pi * i) / segs), gy + cy0,
                            bz_c + r_col * math.sin((2.0 * math.pi * i) / segs)))
            for i in range(segs)
        ]
        r_front = [
            bm_b.verts.new((gx + r_col * math.cos((2.0 * math.pi * i) / segs), gy + cy1,
                            bz_c + r_col * math.sin((2.0 * math.pi * i) / segs)))
            for i in range(segs)
        ]
        for i in range(segs):
            ni = (i + 1) % segs
            bm_b.faces.new((r_rear[i], r_front[i], r_front[ni], r_rear[ni])).material_index = c_mat
        bm_b.faces.new(list(reversed(r_rear))).material_index = c_mat
        if cy1 > -0.955:
            bm_b.faces.new(r_front).material_index = c_mat
        else:
            r_in_m = [
                bm_b.verts.new((gx + 0.040 * math.cos((2.0 * math.pi * i) / segs), gy + cy1,
                                bz_c + 0.040 * math.sin((2.0 * math.pi * i) / segs)))
                for i in range(segs)
            ]
            for i in range(segs):
                ni = (i + 1) % segs
                bm_b.faces.new((r_front[i], r_in_m[i], r_in_m[ni], r_front[ni])).material_index = c_mat

    bmesh.ops.recalc_face_normals(bm_b, faces=list(bm_b.faces))
    brl_obj = C.create_mesh_obj("sniper_seungja_barrel", bm_b, material=[mat_bronze, mat_gold, mat_bore])
    for p in brl_obj.data.polygons:
        p.use_smooth = abs(p.normal.y) < 0.75
    C.tag_rigid_bone(brl_obj, "Weapon_R")
    objs.append(brl_obj)

    # 3. Smooth 7-Segment Curved Coiled Hemp Slow-Match Loop (`화승 약선`, 42 tris) on `UnderCord` bone!
    # Round oval double-draped coil (NOT a stiff 5-gon angular white U-bracket!) in warm tan hemp!
    bm_mc = bmesh.new()
    n_ring, n_tube = 7, 3
    mc_center = Vector((gx + 0.025, gy - 0.22, gz - 0.088))
    mc_loops = []
    for i in range(n_ring):
        th = (2.0 * math.pi * i) / float(n_ring)
        # Organic helical rope coil offset in X so it reads as a round coiled rope hank
        ring_pt = mc_center + Vector((0.016 * math.sin(2.0 * th), 0.068 * math.cos(th), 0.078 * math.sin(th)))
        rad_n = Vector((0.0, math.cos(th), 1.15 * math.sin(th))).normalized()
        side_n = Vector((1.0, 0.0, 0.0))
        mc_loops.append([
            bm_mc.verts.new(ring_pt + side_n * (0.015 * math.cos((2.0 * math.pi * j) / n_tube))
                            + rad_n * (0.015 * math.sin((2.0 * math.pi * j) / n_tube)))
            for j in range(n_tube)
        ])
    for i in range(n_ring):
        ni = (i + 1) % n_ring
        for j in range(n_tube):
            nj = (j + 1) % n_tube
            bm_mc.faces.new((mc_loops[i][j], mc_loops[ni][j], mc_loops[ni][nj], mc_loops[i][nj]))
    bmesh.ops.recalc_face_normals(bm_mc, faces=list(bm_mc.faces))
    mc_obj = C.create_mesh_obj("sniper_understock_matchcord", bm_mc, material=mat_hemp)
    for p in mc_obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(mc_obj, "UnderCord")
    objs.append(mc_obj)

    # 4A. `MuzzleFX`: Vivid Fiery Gold Inner Core (0/90 deg) + Deep Fiery Orange Outer Spikes (45 deg, 16 tris)
    bm_fx = bmesh.new()
    fx_o = Vector((gx, gy - 0.952, bz_c))

    c_r = 0.021
    c_ring = [
        bm_fx.verts.new(fx_o + Vector((+c_r, -0.015, 0.0))),
        bm_fx.verts.new(fx_o + Vector((0.0,  -0.015, +c_r))),
        bm_fx.verts.new(fx_o + Vector((-c_r, -0.015, 0.0))),
        bm_fx.verts.new(fx_o + Vector((0.0,  -0.015, -c_r))),
    ]
    c_base = bm_fx.verts.new(fx_o + Vector((0.0, +0.002, 0.0)))
    c_tip = bm_fx.verts.new(fx_o + Vector((0.0, -0.050, 0.0)))
    for i in range(4):
        ni = (i + 1) % 4
        bm_fx.faces.new((c_base, c_ring[i], c_ring[ni])).material_index = 0
        bm_fx.faces.new((c_ring[ni], c_ring[i], c_tip)).material_index = 0

    for i in range(4):
        ang = (2.0 * math.pi * i) / 4.0 + (math.pi * 0.25)
        ca, sa = math.cos(ang), math.sin(ang)
        ta, tb = -sa * 0.0065, ca * 0.0065
        v_b0 = bm_fx.verts.new(fx_o + Vector((ca * 0.006 - ta, -0.003, sa * 0.006 - tb)))
        v_b1 = bm_fx.verts.new(fx_o + Vector((ca * 0.006 + ta, -0.003, sa * 0.006 + tb)))
        v_bc = bm_fx.verts.new(fx_o + Vector((ca * 0.016, -0.014, sa * 0.016)))
        v_sp = bm_fx.verts.new(fx_o + Vector((ca * 0.028, -0.068, sa * 0.028)))
        bm_fx.faces.new((v_b0, v_bc, v_sp)).material_index = 1
        bm_fx.faces.new((v_bc, v_b1, v_sp)).material_index = 1

    bmesh.ops.recalc_face_normals(bm_fx, faces=list(bm_fx.faces))
    fx_obj = C.create_mesh_obj("sniper_muzzle_blast_fx", bm_fx, material=[mat_blast_core, mat_ember])
    C.tag_rigid_bone(fx_obj, "MuzzleFX")
    objs.append(fx_obj)

    # 4B. `BreechFX`: Rising Breech Touch-Hole Ignition Smoke Puff clear of collar against dark sky (8 tris)
    bm_sm = bmesh.new()
    br_o = Vector((gx, gy - 0.25, bz_c + 0.058))
    pc = br_o + Vector((0.004, +0.004, 0.034))
    pt_v = bm_sm.verts.new(pc + Vector((0.0, 0.0, +0.032)))
    pb_v = bm_sm.verts.new(br_o)
    peq = [
        bm_sm.verts.new(pc + Vector((+0.022 * math.cos((2.0 * math.pi * k) / 4.0 + 0.4),
                                     +0.022 * math.sin((2.0 * math.pi * k) / 4.0 + 0.4), 0.0)))
        for k in range(4)
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm_sm.faces.new((peq[k], peq[nk], pt_v))
        bm_sm.faces.new((peq[nk], peq[k], pb_v))
    bmesh.ops.recalc_face_normals(bm_sm, faces=list(bm_sm.faces))
    sm_obj = C.create_mesh_obj("sniper_breech_smoke_fx", bm_sm, material=mat_smoke)
    for p in sm_obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(sm_obj, "BreechFX")
    objs.append(sm_obj)

    return objs


def _build_belt_gear_and_curved_lit_match(
    bmap: Dict[str, Tuple[Vector, Vector]],
    mat_hemp: bpy.types.Material,
    mat_leather: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    mat_blast_core: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build:
      1. Gunpowder flask (`화약통`) on back-left belt.
      2. Side `환도` scabbard steeped cleanly (~58° downward) hugging the left hip skirt (`L_Skirt` bone!)
         so it NEVER juts straight backward like a stiff stick!
      3. Graceful U-curved warm-hemp slow-match rope (`화승 약선`) rising from waist through left fist
         and ending in a compact fiery golden-orange glowing ember tip (`IDLE 2` & `ATTACK 2`).
    """
    objs: List[bpy.types.Object] = []

    # 1. Gourd Gunpowder Flask (`화약통`, 16 tris)
    objs.append(_add_lofted_tube(
        "sniper_powder_flask",
        Vector((+0.115, +0.165, 0.81)),
        Vector((+0.155, +0.130, 0.965)),
        [(0.0, 0.054, 0), (1.0, 0.018, 1)],
        sides=4, cap_start=True, cap_end=True, materials=[mat_hemp, mat_gold], rigid_bone="Pelvis",
    ))

    # 2. Steep Hip-Hugging `환도` Scabbard (~58° downward along left hip skirt, tagged `L_Skirt`, 20 tris)
    objs.append(_add_lofted_tube(
        "sniper_hwando",
        Vector((+0.218, -0.10, 0.92)),   # Hilt tucked cleanly at left waist belt
        Vector((+0.278, +0.19, 0.44)),   # Steep ~58° downward drape along left skirt contour (no stick overhang!)
        [(0.0, 0.021, 0), (0.24, 0.040, 1), (0.29, 0.024, 2), (1.0, 0.016, 2)],
        sides=4, ellipticity=(0.65, 1.25), cap_start=True, cap_end=True,
        materials=[mat_crimson, mat_gold, mat_leather], smooth=False, rigid_bone="L_Skirt",
    ))

    # 3. Graceful U-Curved Warm-Hemp Slow-Match Rope + Compact Glowing Golden-Orange Ember Tip (24 tris)
    bm_m = bmesh.new()
    wl = bmap["Weapon_L"][0]
    rope_pts = [
        (Vector((wl.x - 0.165, wl.y + 0.095, wl.z - 0.125)), 0.013, 0),  # anchored near waist/hip
        (Vector((wl.x - 0.068, wl.y + 0.010, wl.z - 0.210)), 0.014, 0),  # hanging U-loop belly
        (Vector((wl.x + 0.008, wl.y - 0.022, wl.z + 0.022)), 0.014, 0),  # emerging above left fist
        (Vector((wl.x + 0.028, wl.y - 0.048, wl.z + 0.066)), 0.024, 1),  # compact glowing ember bulb!
    ]
    r_sides = 3
    r_rings = []
    for idx, (pt, rad, _) in enumerate(rope_pts):
        tang = (rope_pts[min(3, idx + 1)][0] - rope_pts[max(0, idx - 1)][0]).normalized()
        u = Vector((1.0, 0.0, 0.0))
        v = tang.cross(u).normalized()
        u = v.cross(tang).normalized()
        r_rings.append([
            bm_m.verts.new(pt + u * (rad * math.cos((2.0 * math.pi * s) / r_sides))
                           + v * (rad * math.sin((2.0 * math.pi * s) / r_sides)))
            for s in range(r_sides)
        ])
    p_tail = bm_m.verts.new(rope_pts[0][0] + Vector((-0.02, 0.02, 0.01)))
    p_ember_tip = bm_m.verts.new(rope_pts[-1][0] + Vector((+0.012, -0.020, +0.024)))
    for s in range(r_sides):
        ns = (s + 1) % r_sides
        bm_m.faces.new((p_tail, r_rings[0][ns], r_rings[0][s])).material_index = 0
        bm_m.faces.new((r_rings[-1][s], r_rings[-1][ns], p_ember_tip)).material_index = 1
    for ri in range(len(r_rings) - 1):
        # First 2 spans are 100% warm-tan hemp rope; ONLY the short 4.5cm tip above the fist glows!
        midx = 1 if ri == len(r_rings) - 2 else 0
        for s in range(r_sides):
            ns = (s + 1) % r_sides
            bm_m.faces.new((r_rings[ri][s], r_rings[ri][ns], r_rings[ri + 1][ns], r_rings[ri + 1][s])).material_index = midx
    bmesh.ops.recalc_face_normals(bm_m, faces=list(bm_m.faces))
    m_obj = C.create_mesh_obj("sniper_curved_lit_match", bm_m, material=[mat_hemp, mat_blast_core])
    for p in m_obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(m_obj, "Weapon_L")
    objs.append(m_obj)

    return objs


# ==============================================================================
# 2. MINIMUM-TWIST TWO-HANDED IK, SKIRT TRACKING & GROUND-CONTACT SOLVER
# ==============================================================================

def _align_bone_swing_no_twist(
    arm_obj: bpy.types.Object,
    bone_name: str,
    target_dir: Vector,
) -> Tuple[float, float, float]:
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones[bone_name]
    cur_m = pb.matrix.copy()
    cur_3x3 = cur_m.to_3x3()
    cur_y = Vector((cur_3x3[0][1], cur_3x3[1][1], cur_3x3[2][1])).normalized()
    q_swing = cur_y.rotation_difference(target_dir.normalized())
    M_new = q_swing.to_matrix() @ cur_3x3
    for r in range(3):
        for c in range(3):
            cur_m[r][c] = M_new[r][c]
    pb.matrix = cur_m
    bpy.context.view_layer.update()
    return tuple(math.degrees(a) for a in pb.rotation_euler)


def _solve_two_bone_arm_ik(
    arm_obj: bpy.types.Object,
    upper_name: str,
    fore_name: str,
    target_wrist: Vector,
    pole_offset: Vector,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    bpy.context.view_layer.update()
    pb_u = arm_obj.pose.bones[upper_name]
    db_u = arm_obj.data.bones[upper_name]
    db_f = arm_obj.data.bones[fore_name]

    sh = pb_u.head.copy()
    L1 = (db_u.tail_local - db_u.head_local).length
    L2 = (db_f.tail_local - db_f.head_local).length

    vec = target_wrist - sh
    raw_d = max(1e-4, vec.length)
    d = min(L1 + L2 - 0.004, max(abs(L1 - L2) + 0.004, raw_d))
    dir_n = vec / raw_d

    cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
    alpha = math.acos(cos_a)

    pole_v = pole_offset - dir_n * pole_offset.dot(dir_n)
    if pole_v.length < 1e-4:
        pole_v = Vector((0.0, 1.0, 0.0)).cross(dir_n)
    perp_n = pole_v.normalized()

    elbow = sh + (dir_n * math.cos(alpha) + perp_n * math.sin(alpha)) * L1
    rot_u = _align_bone_swing_no_twist(arm_obj, upper_name, elbow - sh)

    elb_actual = arm_obj.pose.bones[fore_name].head.copy()
    rot_f = _align_bone_swing_no_twist(arm_obj, fore_name, target_wrist - elb_actual)
    return rot_u, rot_f


def _solve_weapon_r_orientation(
    arm_obj: bpy.types.Object,
    muzzle_dir: Vector,
    barrel_up: Vector = Vector((0.0, 0.0, 1.0)),
) -> Tuple[float, float, float]:
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones["Weapon_R"]
    db = arm_obj.data.bones["Weapon_R"]
    rest_3x3 = db.matrix_local.to_3x3()

    v_muz_rest = Vector((0.0, -1.0, 0.0))
    v_up_rest = Vector((0.0, 0.0, 1.0))
    v_side_rest = v_muz_rest.cross(v_up_rest).normalized()
    R_rest_w = Matrix((v_side_rest, v_muz_rest, v_up_rest)).transposed()

    muz = muzzle_dir.normalized()
    up_h = barrel_up.normalized()
    if abs(muz.dot(up_h)) > 0.96:
        up_h = Vector((0.0, 1.0, 0.0))
    side = muz.cross(up_h).normalized()
    up = side.cross(muz).normalized()
    R_tgt_w = Matrix((side, muz, up)).transposed()

    M_new = (R_tgt_w @ R_rest_w.inverted()) @ rest_3x3
    m4 = pb.matrix.copy()
    for r in range(3):
        for c in range(3):
            m4[r][c] = M_new[r][c]
    pb.matrix = m4
    bpy.context.view_layer.update()
    return tuple(math.degrees(a) for a in pb.rotation_euler)


def _solve_full_pose(
    arm_obj: bpy.types.Object,
    mesh_obj: bpy.types.Object,
    base_rots: Dict[str, Tuple[float, float, float]],
    pelvis_xy_shift: Tuple[float, float],
    r_grip_target: Vector,
    r_pole: Vector,
    muzzle_dir: Vector,
    barrel_up: Vector,
    l_hand_mode: str,
    l_hand_custom: Optional[Vector] = None,
    l_pole: Vector = Vector((+0.20, +0.02, -0.95)),
    weapon_l_rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    weapon_l_scale: Tuple[float, float, float] = (0.03, 0.03, 0.03),
    under_cord_scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    skirt_flare_deg: float = 6.0,
    muzzle_fx_scale: Tuple[float, float, float] = (0.01, 0.01, 0.01),
    breech_fx_scale: Tuple[float, float, float] = (0.01, 0.01, 0.01),
    target_min_z: float = 0.0,
) -> Dict[str, Tuple]:
    arm_obj.data.pose_position = "POSE"
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
        for tr in arm_obj.animation_data.nla_tracks:
            tr.mute = True

    lt_rot = base_rots.get("L_Thigh", (0.0, 0.0, 0.0))
    rt_rot = base_rots.get("R_Thigh", (0.0, 0.0, 0.0))
    l_sk_rot = (lt_rot[0] * 1.04 - 2.0, lt_rot[1], lt_rot[2] - abs(skirt_flare_deg))
    r_sk_rot = (rt_rot[0] * 1.04 - 2.0, rt_rot[1], rt_rot[2] + abs(skirt_flare_deg))

    full_rots = dict(base_rots)
    full_rots["L_Skirt"] = l_sk_rot
    full_rots["R_Skirt"] = r_sk_rot

    def _reset_and_set_torso(dz_val: float):
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        arm_obj.pose.bones["Pelvis"].location = (float(pelvis_xy_shift[0]), float(dz_val), float(pelvis_xy_shift[1]))
        arm_obj.pose.bones["MuzzleFX"].scale = muzzle_fx_scale
        arm_obj.pose.bones["BreechFX"].scale = breech_fx_scale
        arm_obj.pose.bones["UnderCord"].scale = under_cord_scale
        arm_obj.pose.bones["Weapon_L"].scale = weapon_l_scale
        for bname, rdeg in full_rots.items():
            arm_obj.pose.bones[bname].rotation_euler = tuple(math.radians(float(a)) for a in rdeg)
        bpy.context.view_layer.update()

    def _apply_arms(dz_shift: float):
        _reset_and_set_torso(dz_shift)
        rg = r_grip_target + Vector((0.0, 0.0, dz_shift))
        ru_rot, rf_rot = _solve_two_bone_arm_ik(arm_obj, "R_UpperArm", "R_ForeArm", rg, r_pole)
        wr_rot = _solve_weapon_r_orientation(arm_obj, muzzle_dir, barrel_up)
        wr_head = arm_obj.pose.bones["Weapon_R"].head.copy()
        muz_n = muzzle_dir.normalized()
        up_n = barrel_up.normalized()

        if l_hand_mode == "forestock":
            ltgt = wr_head + muz_n * 0.28 - up_n * 0.015
        elif l_hand_mode == "breech_ignite":
            ltgt = wr_head + muz_n * 0.14 + up_n * 0.095 + Vector((0.06, 0.0, 0.0))
        elif l_hand_mode == "reload_muzzle":
            ltgt = wr_head + muz_n * 0.42 + up_n * 0.068
        else:
            assert l_hand_custom is not None
            ltgt = l_hand_custom + Vector((0.0, 0.0, dz_shift))

        lu_rot, lf_rot = _solve_two_bone_arm_ik(arm_obj, "L_UpperArm", "L_ForeArm", ltgt, l_pole)
        arm_obj.pose.bones["Weapon_L"].rotation_euler = tuple(math.radians(float(a)) for a in weapon_l_rot)
        arm_obj.pose.bones["Weapon_L"].scale = weapon_l_scale
        bpy.context.view_layer.update()
        return ru_rot, rf_rot, wr_rot, lu_rot, lf_rot

    _apply_arms(0.0)

    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(dg)
    me_tmp = ev.to_mesh()
    cur_min_z = min((ev.matrix_world @ v.co).z for v in me_tmp.vertices)
    ev.to_mesh_clear()

    dz = float(target_min_z) - float(cur_min_z)
    ru_rot, rf_rot, wr_rot, lu_rot, lf_rot = _apply_arms(dz)

    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(dg)
    me_tmp = ev.to_mesh()
    cur_min_z2 = min((ev.matrix_world @ v.co).z for v in me_tmp.vertices)
    ev.to_mesh_clear()
    if abs(cur_min_z2 - target_min_z) > 0.003:
        dz2 = dz + (float(target_min_z) - float(cur_min_z2))
        ru_rot, rf_rot, wr_rot, lu_rot, lf_rot = _apply_arms(dz2)

    pb_pel = arm_obj.pose.bones["Pelvis"]
    out: Dict[str, Tuple] = {}
    for bname, rdeg in full_rots.items():
        if bname == "Pelvis":
            out["Pelvis"] = (rdeg, tuple(float(c) for c in pb_pel.location), None)
        else:
            out[bname] = (rdeg, None, None)
    if "Pelvis" not in out:
        out["Pelvis"] = ((0.0, 0.0, 0.0), tuple(float(c) for c in pb_pel.location), None)

    out["R_UpperArm"] = (ru_rot, None, None)
    out["R_ForeArm"] = (rf_rot, None, None)
    out["Weapon_R"] = (wr_rot, None, None)
    out["L_UpperArm"] = (lu_rot, None, None)
    out["L_ForeArm"] = (lf_rot, None, None)
    out["Weapon_L"] = (weapon_l_rot, None, weapon_l_scale)
    out["UnderCord"] = ((0.0, 0.0, 0.0), None, under_cord_scale)
    out["MuzzleFX"] = ((0.0, 0.0, 0.0), None, muzzle_fx_scale)
    out["BreechFX"] = ((0.0, 0.0, 0.0), None, breech_fx_scale)
    return out


def _bake_solved_poses_to_nla(
    arm_obj: bpy.types.Object,
    clip_name: str,
    frame_end: int,
    frame_pose_list: Sequence[Tuple[int, Dict[str, Tuple]]],
    extra_bone_kfs: Optional[Dict[str, List[tuple]]] = None,
) -> bpy.types.Action:
    tracks_dict: Dict[str, List[tuple]] = {}
    all_bones = sorted({b for _, pdict in frame_pose_list for b in pdict.keys()})
    for bname in all_bones:
        kfs = []
        for fnum, pdict in frame_pose_list:
            entry = pdict.get(bname, ((0.0, 0.0, 0.0), None, None))
            rot_deg = entry[0]
            loc_xyz = entry[1] if len(entry) > 1 else None
            sc_xyz = entry[2] if len(entry) > 2 else None
            if sc_xyz is not None:
                kfs.append((int(fnum), rot_deg, loc_xyz if loc_xyz is not None else (0.0, 0.0, 0.0), sc_xyz))
            elif loc_xyz is not None:
                kfs.append((int(fnum), rot_deg, loc_xyz))
            else:
                kfs.append((int(fnum), rot_deg))
        tracks_dict[bname] = kfs

    if extra_bone_kfs:
        tracks_dict.update(extra_bone_kfs)

    act = C.register_nla_clip(arm_obj, clip_name, frame_end, tracks_dict)
    for fc in getattr(act, "fcurves", []):
        if any(tag in fc.data_path for tag in ("MuzzleFX", "BreechFX", "UnderCord", "Weapon_L")) and "scale" in fc.data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    return act


# ==============================================================================
# 3. MAIN ASSET BUILDER (`build_sniper`)
# ==============================================================================

def build_sniper(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("sniper")

    # Authentic Historical Imjin War (1592) Joseon PBR Palette (tuned to Round 4 critic targets!)
    mat_indigo = C.get_pbr_material("joseon_indigo_vest", suffix="sniper", hex="#223042", metallic=0.02, roughness=0.75)
    mat_crimson = C.get_pbr_material("joseon_crimson_armor", suffix="sniper", hex="#942222", metallic=0.04, roughness=0.58)
    mat_collar_white = C.get_pbr_material("joseon_white_tunic", suffix="collar", hex="#E6E0D0", roughness=0.78)
    # Warm natural off-white cotton for `바지` trousers (not stark chalk-white!)
    mat_baji_cotton = C.get_pbr_material("joseon_white_tunic", suffix="baji_cotton", hex="#CCC2AE", roughness=0.86)
    mat_slate_iron = C.get_pbr_material("dark_steel", suffix="jeonrip_iron", hex="#383E48", metallic=0.58, roughness=0.45)
    mat_gold = C.get_pbr_material("dancheong_gold", suffix="sniper", hex="#EAB84B", metallic=0.90, roughness=0.24)
    # High-visibility warm gold-brass `두정` stud material (reads bright gold on chest, shoulders, AND shaded back!)
    mat_stud_gold = C.get_pbr_material(
        "dancheong_gold", suffix="dujeong_stud", hex="#F6C858", metallic=0.74, roughness=0.30,
        emission_hex="#D69E28", emission_strength=0.34,
    )
    mat_bronze = C.get_pbr_material("bronze_cannon", suffix="seungja", hex="#B68B4C", metallic=0.86, roughness=0.31)
    mat_walnut = C.get_pbr_material("red_pine_timber", suffix="walnut_stock", hex="#4D2918", roughness=0.54)
    mat_leather = C.get_pbr_material("dark_leather", suffix="sniper", hex="#4B3121", roughness=0.56)
    mat_strap = C.get_pbr_material("oiled_oak", suffix="harness", hex="#6C4329", roughness=0.55)
    # Rich warm tan/hemp slow-match cord (never chalk-white!)
    mat_hemp = C.get_pbr_material("straw_sack", suffix="matchcord", hex="#B68B48", roughness=0.84)
    mat_skin = C.get_pbr_material("skin_human", suffix="sniper", hex="#D6A687", roughness=0.55)
    mat_charcoal = C.get_pbr_material("ash_charcoal", suffix="sniper", hex="#201C1A", roughness=0.90)
    mat_boot_dark = C.get_pbr_material("dark_leather", suffix="mokhwa", hex="#242023", roughness=0.60)
    mat_sole_welt = C.get_pbr_material("korean_granite", suffix="sole_welt", hex="#C6BEB0", roughness=0.78)
    mat_plume = C.get_pbr_material("dancheong_red", suffix="plume", hex="#9E2422", roughness=0.60)
    # Dark diffuse albedo (`#1C0800` / `#180400`, roughness=1.0) eliminates white sun bounce so AgX renders
    # pure saturated fiery gold core (`#FFB000`) + deep fiery orange flame spikes (`#E84500`) with zero pale washout!
    mat_blast_core = C.get_pbr_material(
        "glow_amber", suffix="blast_core", hex="#1C0A00", roughness=1.0,
        emission_hex="#FFB000", emission_strength=1.55,
    )
    mat_ember = C.get_pbr_material(
        "ember_coal", suffix="blast_orange", hex="#180400", roughness=1.0,
        emission_hex="#E84500", emission_strength=1.02,
    )
    mat_smoke = C.get_pbr_material("hanok_plaster", suffix="breech_smoke", hex="#CFCAC0", roughness=0.92, emission_hex="#AEAAA0", emission_strength=0.16)

    bone_defs: List[C.BoneDef] = list(C.HUMANOID_15_BONES(scale_h=1.66, width_mult=0.88, hunch_deg=1.0))
    bmap: Dict[str, Tuple[Vector, Vector]] = {
        bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in bone_defs
    }
    belt_z = bmap["Spine"][0].z - 0.010
    l_th_h = bmap["L_Thigh"][0]
    r_th_h = bmap["R_Thigh"][0]
    wr_h = bmap["Weapon_R"][0]

    bone_defs.extend([
        ("L_Skirt",   (l_th_h.x, l_th_h.y, belt_z), (l_th_h.x + 0.02, l_th_h.y, 0.36), "Pelvis", False),
        ("R_Skirt",   (r_th_h.x, r_th_h.y, belt_z), (r_th_h.x - 0.02, r_th_h.y, 0.36), "Pelvis", False),
        ("UnderCord", (wr_h.x + 0.025, wr_h.y - 0.22, wr_h.z - 0.088), (wr_h.x + 0.025, wr_h.y - 0.22, wr_h.z - 0.168), "Weapon_R", False),
        ("MuzzleFX",  (wr_h.x, wr_h.y - 0.952, wr_h.z + 0.066), (wr_h.x, wr_h.y - 1.052, wr_h.z + 0.066), "Weapon_R", False),
        ("BreechFX",  (wr_h.x, wr_h.y - 0.250, wr_h.z + 0.120), (wr_h.x, wr_h.y - 0.250, wr_h.z + 0.190), "Weapon_R", False),
    ])

    parts: List[bpy.types.Object] = []

    # 1. Smooth Rounded-Shoulder 8-Sided Deep-Indigo `두정갑` Torso Cuirass (cap_end=False saves 8 hidden tris!)
    pel_h, _ = bmap["Pelvis"]
    sp_h, _ = bmap["Spine"]
    _, ch_t = bmap["Chest"]

    parts.append(_add_lofted_tube(
        "sniper_torso_cuirass",
        pel_h + Vector((0.0, 0.0, 0.02)),
        ch_t + Vector((0.0, 0.0, 0.020)),
        [(0.0, 0.154, 0), (0.64, 0.184, 0), (1.0, 0.098, 0)],
        sides=8, ellipticity=(1.22, 0.92), phase_offset_half=True,
        cap_start=False, cap_end=False, materials=[mat_indigo],
    ))
    parts.append(_add_lofted_tube(
        "sniper_belt",
        Vector((0.0, -0.004, belt_z - 0.028)),
        Vector((0.0, -0.004, belt_z + 0.028)),
        [(0.0, 0.186, 0), (1.0, 0.182, 0)],
        sides=6, ellipticity=(1.18, 0.98), phase_offset_half=True,
        cap_start=False, cap_end=False, materials=[mat_leather],
    ))
    parts.extend(_build_torso_collar_trim_and_harness(
        sp_h, ch_t, belt_z, mat_collar_white, mat_crimson, mat_strap, mat_stud_gold,
    ))

    # 2. Dynamic Center-Split Studded Brigandine Skirts (`두정갑 하단 자락` + 12 front/side/back gold `두정` studs)
    parts.extend(_build_dynamic_brigandine_skirts(
        waist_z=belt_z - 0.008, hem_z=0.365,
        mat_indigo=mat_indigo, mat_crimson=mat_crimson, mat_stud_gold=mat_stud_gold,
    ))

    # 3. Expressive Face, Clean Proud-Offset Beard & Wide-Brimmed Dark Slate-Iron `전립` Helmet
    parts.extend(_build_head_and_wide_jeollip(
        head_base=bmap["Head"][0],
        mat_skin=mat_skin, mat_beard=mat_charcoal, mat_slate_iron=mat_slate_iron,
        mat_gold=mat_gold, mat_stud_gold=mat_stud_gold,
        mat_indigo=mat_indigo, mat_crimson=mat_crimson, mat_plume=mat_plume,
    ))

    # 4. Wide Flared `두정갑` Armor Sleeves, Slimmer Crimson Forearms, Puffed `바지` Legs & Dark `목화` Ankle Wraps/Boots
    for side, x_sign in (("L", +1.0), ("R", -1.0)):
        ua_h, ua_t = bmap[f"{side}_UpperArm"]
        fa_h, fa_t = bmap[f"{side}_ForeArm"]
        th_h, th_t = bmap[f"{side}_Thigh"]
        ca_h, ca_t = bmap[f"{side}_Calf"]

        parts.extend(_build_flared_dujeonggap_armor_sleeve(
            side, x_sign, ua_h, ua_t, mat_indigo, mat_crimson, mat_stud_gold,
        ))

        # Narrower crimson inner cloth forearm emerging cleanly from inside the wide flared armor sleeve cuff!
        parts.append(_add_lofted_tube(
            f"sniper_{side}_forearm_hand",
            fa_h - (fa_t - fa_h) * 0.05, fa_t + (fa_t - fa_h) * 0.24,
            [(0.0, 0.052, 0), (0.72, 0.043, 1), (1.0, 0.034, 1)],
            sides=5, cap_start=False, cap_end=True, materials=[mat_crimson, mat_skin],
        ))

        # Puffed warm off-white cotton `바지` legs tapering into high dark `목화` ankle wraps/boot shafts!
        # (Trimmed hidden upper-thigh interior above z=0.60 to reallocate polygons cleanly!)
        parts.append(_add_lofted_tube(
            f"sniper_{side}_knee_baji",
            th_h.lerp(th_t, 0.42), th_t + Vector((0.0, 0.0, -0.02)),
            [(0.0, 0.072, 0), (1.0, 0.074, 0)],
            sides=3, cap_start=False, cap_end=False, materials=[mat_baji_cotton],
        ))
        parts.append(_add_lofted_tube(
            f"sniper_{side}_puffed_baji_mokhwa",
            ca_h + Vector((0.0, 0.0, 0.02)), ca_t + Vector((0.0, 0.0, 0.03)),
            [
                (0.00, 0.076, 0),  # knee fullness
                (0.44, 0.088, 0),  # puffed Joseon `바지` billow!
                (0.56, 0.056, 1),  # tapered tuck into high dark `목화` ankle wrap / boot shaft!
                (1.00, 0.052, 1),
            ],
            sides=5, cap_start=False, cap_end=False, materials=[mat_baji_cotton, mat_boot_dark],
        ))
        parts.append(_build_mokhwa_boot(f"sniper_{side}_boot", ca_t, mat_boot_dark, mat_sole_welt))

    # 5. Hip-Hugging `환도` Scabbard, Powder Flask & Curved Lit Matchcord Rope in `Weapon_L`
    parts.extend(_build_belt_gear_and_curved_lit_match(
        bmap=bmap, mat_hemp=mat_hemp, mat_leather=mat_leather,
        mat_gold=mat_gold, mat_crimson=mat_crimson, mat_blast_core=mat_blast_core,
    ))

    # 6. Straight Cylindrical 5-Ringed Bronze Seungja Cannon + Smooth 8-Seg Hemp Matchcord + Vivid MuzzleFX & BreechFX
    parts.extend(_build_seungja_cannon_matchcord_and_blast(
        grip_pos=bmap["Weapon_R"][0],
        mat_walnut=mat_walnut, mat_bronze=mat_bronze, mat_gold=mat_gold,
        mat_bore=mat_charcoal, mat_hemp=mat_hemp, mat_blast_core=mat_blast_core,
        mat_ember=mat_ember, mat_smoke=mat_smoke,
    ))

    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts if o.type == "MESH")
    print(f"RAW_PRE_JOIN_TRIS: {raw_tris} / {max_tris}")

    sniper_mesh = C.join_and_ground_meshes(
        parts,
        name="JoseonSniperMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    sniper_mesh.data.validate(verbose=False)
    sniper_mesh.data.update()

    arm = C.create_armature("JoseonSniperRig", bone_defs)
    C.skin_mesh_to_armature(
        sniper_mesh,
        arm,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L", "L_Skirt", "R_Skirt", "UnderCord", "MuzzleFX", "BreechFX"),
    )

    # ==========================================================================
    # 4 DRAMATIC HISTORICAL NLA CLIPS (Idle, Move, Attack, Die)
    # ==========================================================================
    down_r_pole = Vector((-0.18, +0.08, -0.95))
    down_l_pole = Vector((+0.18, +0.02, -0.95))
    fx_off = (0.01, 0.01, 0.01)
    wl_hidden = (0.03, 0.03, 0.03)
    wl_shown = (1.0, 1.0, 1.0)
    cord_shown = (1.0, 1.0, 1.0)
    cord_unhooked = (0.01, 0.01, 0.01)
    fx_muzzle_blast = (9.2, 10.5, 9.2)
    fx_breech_smoke = (5.4, 5.4, 6.2)

    # --- 1. IDLE (24f) ---
    # f1: Two-handed diagonal Seungja carry with smooth curved hemp matchcord loop hanging under stock (`UnderCord=1`)
    # f12: Unhooks matchcord (`UnderCord=0.01`, `Weapon_L=1.0` curved rope + glowing ember in left hand!) while
    #      cradling the heavy Seungja cannon snugly against his right forearm & hip (not floating weightlessly!)
    idle_f1 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (1, -8,  0),
            "Spine":  (2, -4,  0),
            "Chest":  (2, -4,  0),
            "Head":   (-12, +14, 0),
            "L_Thigh": (-7, 0, -5),
            "L_Calf":  (10, 0,  0),
            "R_Thigh": (7,  0, +5),
            "R_Calf":  (10, 0,  0),
        },
        pelvis_xy_shift=(0.0, 0.0),
        r_grip_target=Vector((-0.16, -0.18, 0.85)),
        r_pole=down_r_pole,
        muzzle_dir=Vector((+0.48, -0.83, +0.28)),
        barrel_up=Vector((-0.08, +0.28, +0.95)),
        l_hand_mode="forestock",
        l_pole=down_l_pole,
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=5.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    idle_f12 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (2, -10, 0),
            "Spine":  (2, -4,  0),
            "Chest":  (3, -4,  0),
            "Head":   (-6, -12, -2),
            "L_Thigh": (-11, 0, -5),
            "L_Calf":  (16,  0,  0),
            "R_Thigh": (7,   0, +5),
            "R_Calf":  (14,  0,  0),
        },
        pelvis_xy_shift=(0.0, 0.0),
        # Cradled tightly against right hip & ribcage/forearm (`x = -0.13, y = -0.06, z = 0.86`)!
        r_grip_target=Vector((-0.13, -0.06, 0.86)),
        r_pole=Vector((-0.24, +0.16, -0.92)),
        muzzle_dir=Vector((+0.18, -0.88, +0.43)),
        barrel_up=Vector((-0.12, +0.40, +0.91)),
        l_hand_mode="custom",
        l_hand_custom=Vector((+0.27, -0.28, 1.08)),
        l_pole=Vector((+0.22, +0.05, -0.92)),
        weapon_l_rot=(0.0, 0.0, 5.0),
        weapon_l_scale=wl_shown,
        under_cord_scale=cord_unhooked,  # Duplicate under-gun loop unhooked/hidden when held in left hand!
        skirt_flare_deg=5.5,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    _bake_solved_poses_to_nla(
        arm, "Idle", 24,
        [(1, idle_f1), (12, idle_f12), (24, idle_f1)],
        extra_bone_kfs={
            "UnderCord": [
                (1,  (0, 0, 0), (0, 0, 0), cord_shown),
                (7,  (0, 0, 0), (0, 0, 0), cord_shown),
                (9,  (0, 0, 0), (0, 0, 0), cord_unhooked),
                (15, (0, 0, 0), (0, 0, 0), cord_unhooked),
                (17, (0, 0, 0), (0, 0, 0), cord_shown),
                (24, (0, 0, 0), (0, 0, 0), cord_shown),
            ],
            "Weapon_L": [
                (1,  (0, 0, 0), (0, 0, 0), wl_hidden),
                (7,  (0, 0, 0), (0, 0, 0), wl_hidden),
                (9,  (0, 0, 5), (0, 0, 0), wl_shown),
                (15, (0, 0, 5), (0, 0, 0), wl_shown),
                (17, (0, 0, 0), (0, 0, 0), wl_hidden),
                (24, (0, 0, 0), (0, 0, 0), wl_hidden),
            ],
        },
    )

    # --- 2. MOVE (24f): Heavy March (`묵직한 보행`) with Distinct Knee Bends, ~9° Forward Lean, Bounce & Barrel Sway ---
    move_f1 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (4, +9,  +2),
            "Spine":  (3, -4,   0),
            "Chest":  (3, -12,  0),   # ~10 deg forward march lean + distinct shoulder counter-rotation!
            "Head":   (-12, +6, 0),
            "R_Thigh": (-30, 0, +4),  # MOVE 1 (Right Contact): Bent shock-ready front knee (+18 deg)
            "R_Calf":  (+18, 0,  0),
            "L_Thigh": (+18, 0, -4),  # Trailing Left push-off leg with clear +26 deg knee bend (zero straight-peg!)
            "L_Calf":  (+26, 0,  0),
        },
        pelvis_xy_shift=(0.0, 0.0),
        r_grip_target=Vector((-0.19, -0.15, 0.84)),
        r_pole=down_r_pole,
        muzzle_dir=Vector((+0.55, -0.78, +0.30)),  # Heavy Seungja barrel sway left!
        barrel_up=Vector((-0.08, +0.28, +0.96)),
        l_hand_mode="forestock",
        l_pole=down_l_pole,
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=8.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    move_f6 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (5, +4,  +2),
            "Spine":  (3, -2,   0),
            "Chest":  (4, -6,   0),   # Deep recoil lean (~12 deg) + pelvis vertical drop!
            "Head":   (-14, +4, 0),
            "R_Thigh": (-20, 0, +4),  # MOVE 2 (Recoil): Deep +42 deg weight-bearing front knee bend!
            "R_Calf":  (+42, 0,  0),
            "L_Thigh": (-6,  0, -4),  # Left swing knee flexing +50 deg under hip!
            "L_Calf":  (+50, 0,  0),
        },
        pelvis_xy_shift=(0.0, 0.0),
        r_grip_target=Vector((-0.18, -0.17, 0.78)),  # Heavy cannon dips on recoil impact!
        r_pole=down_r_pole,
        muzzle_dir=Vector((+0.48, -0.85, +0.21)),
        barrel_up=Vector((-0.08, +0.22, +0.97)),
        l_hand_mode="forestock",
        l_pole=down_l_pole,
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=9.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    move_f12 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (4, -9,  -2),
            "Spine":  (3, +4,   0),
            "Chest":  (3, +10,  0),   # Opposite shoulder counter-rotation!
            "Head":   (-12, +2, 0),
            "L_Thigh": (-30, 0, -4),  # MOVE 3 (Left Contact): Bent front knee (+18 deg)
            "L_Calf":  (+18, 0,  0),
            "R_Thigh": (+18, 0, +4),  # Trailing Right push-off leg with clear +26 deg knee bend!
            "R_Calf":  (+26, 0,  0),
        },
        pelvis_xy_shift=(0.0, 0.0),
        r_grip_target=Vector((-0.15, -0.20, 0.84)),
        r_pole=down_r_pole,
        muzzle_dir=Vector((+0.38, -0.88, +0.27)),  # Heavy Seungja barrel sway right!
        barrel_up=Vector((-0.08, +0.27, +0.96)),
        l_hand_mode="forestock",
        l_pole=down_l_pole,
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=8.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    move_f18 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (3, -2,   0),
            "Spine":  (3,  0,   0),
            "Chest":  (3, -3,   0),
            "Head":   (-11, +4, 0),
            "L_Thigh": (-8,  0, -4),  # MOVE 4 (High-Point Passing): Stance knee flexed +20 deg pushing upward!
            "L_Calf":  (+20, 0,  0),
            "R_Thigh": (-26, 0, +4),  # Right swing knee lifted forward with +52 deg knee flexion!
            "R_Calf":  (+52, 0,  0),
        },
        pelvis_xy_shift=(0.0, 0.0),
        r_grip_target=Vector((-0.18, -0.16, 0.89)),  # High-point vertical pelvis & cannon lift!
        r_pole=down_r_pole,
        muzzle_dir=Vector((+0.47, -0.83, +0.32)),
        barrel_up=Vector((-0.08, +0.30, +0.95)),
        l_hand_mode="forestock",
        l_pole=down_l_pole,
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=8.5,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.012,
    )
    _bake_solved_poses_to_nla(arm, "Move", 24, [
        (1,  move_f1),
        (6,  move_f6),
        (12, move_f12),
        (18, move_f18),
        (24, move_f1),
    ])

    # --- 3. ATTACK (24f) ---
    # ATTACK 1 (f4): Wide planted shooter stance, stock high at right cheek/shoulder (z=1.28), horizontal barrel!
    atk_f4 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (0, -20, 0),
            "Spine":  (0, -8,  0),
            "Chest":  (0, -8,  0),
            "Head":   (-2, +36, 0),
            "L_Thigh": (-22, 0, -9),
            "L_Calf":  (+22, 0,  0),
            "R_Thigh": (+20, 0, +10),
            "R_Calf":  (+16, 0,  0),
        },
        pelvis_xy_shift=(0.0, -0.02),
        r_grip_target=Vector((-0.14, -0.04, 1.28)),
        r_pole=Vector((-0.34, +0.24, -0.45)),
        muzzle_dir=Vector((+0.02, -0.997, +0.065)),
        barrel_up=Vector((0.0, +0.065, +0.998)),
        l_hand_mode="forestock",
        l_pole=Vector((+0.24, -0.06, -0.68)),
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=8.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    # ATTACK 2 (f10): Keeps `승자총통` BRACED HIGH AT SHOULDER/CHEEK LEVEL (`z = 1.25`, NO hip drop!)
    #                 with instant backward firing jolt + vivid fiery orange-gold muzzle flash & breech smoke!
    atk_f10 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (-4, -18, 0),
            "Spine":  (-3, -7,  0),
            "Chest":  (-4, -8,  0),
            "Head":   (-4, +32, 0),
            "L_Thigh": (-26, 0, -9),
            "L_Calf":  (+28, 0,  0),
            "R_Thigh": (+20, 0, +11),
            "R_Calf":  (+20, 0,  0),
        },
        pelvis_xy_shift=(0.0, +0.05),
        r_grip_target=Vector((-0.15, +0.02, 1.25)),  # Braced high at shoulder/cheek level on ignition & fire!
        r_pole=Vector((-0.34, +0.26, -0.45)),
        muzzle_dir=Vector((+0.04, -0.988, +0.145)),  # Crisp +8.3 deg firing jolt kick from shoulder level!
        barrel_up=Vector((0.0, +0.145, +0.989)),
        l_hand_mode="breech_ignite",
        l_pole=Vector((+0.26, -0.02, -0.62)),
        weapon_l_rot=(15.0, 10.0, -18.0),
        weapon_l_scale=(0.75, 0.75, 0.75),
        under_cord_scale=cord_shown,
        skirt_flare_deg=9.0,
        muzzle_fx_scale=fx_muzzle_blast,
        breech_fx_scale=fx_breech_smoke,
        target_min_z=0.0,
    )
    # ATTACK 3 (f14): Stronger ~28 deg backward upper-torso pitch + clearly lifted/unweighted front Left foot!
    atk_f14 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (-11, -12, -1),
            "Spine":  (-9,  -5,  -1),
            "Chest":  (-11, -5,  -1),  # ~31 deg strong backward upper-torso kickback!
            "Head":   (+10, +14,  0),  # +10 deg chin tuck keeps net head pitch ~ -21 deg (zero brim-to-back clip!)
            "L_Thigh": (-45, 0,  -7),  # Front Left leg kicked high & unweighted (~15cm off ground!)
            "L_Calf":  (+32, 0,   0),
            "R_Thigh": (+6,  0,  +8),  # Rear Right leg anchors firmly on ground!
            "R_Calf":  (+22, 0,   0),
        },
        pelvis_xy_shift=(0.0, +0.13),
        r_grip_target=Vector((-0.20, -0.02, 1.12)),
        r_pole=Vector((-0.38, +0.28, -0.40)),
        muzzle_dir=Vector((+0.16, -0.64, +0.75)),
        barrel_up=Vector((-0.05, +0.75, +0.66)),
        l_hand_mode="forestock",
        l_pole=Vector((+0.30, +0.04, -0.54)),
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=11.5,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    # ATTACK 4 (f19): Reload recovery
    atk_f19 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (10, -10, 0),
            "Spine":  (8,  -4,  0),
            "Chest":  (10, -4,  0),
            "Head":   (8,  +8,  0),
            "L_Thigh": (-20, 0, -6),
            "L_Calf":  (+22, 0,  0),
            "R_Thigh": (+16, 0, +6),
            "R_Calf":  (+16, 0,  0),
        },
        pelvis_xy_shift=(0.0, +0.02),
        r_grip_target=Vector((-0.19, -0.10, 0.84)),
        r_pole=down_r_pole,
        muzzle_dir=Vector((+0.28, -0.91, -0.30)),
        barrel_up=Vector((-0.05, -0.30, +0.95)),
        l_hand_mode="reload_muzzle",
        l_pole=down_l_pole,
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=7.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    _bake_solved_poses_to_nla(
        arm, "Attack", 24,
        [
            (1,  idle_f1),
            (4,  atk_f4),
            (10, atk_f10),
            (14, atk_f14),
            (19, atk_f19),
            (24, idle_f1),
        ],
        extra_bone_kfs={
            "MuzzleFX": [
                (1,  (0, 0, 0), (0, 0, 0), fx_off),
                (4,  (0, 0, 0), (0, 0, 0), fx_off),
                (9,  (0, 0, 0), (0, 0, 0), fx_off),
                (10, (0, 0, 0), (0, 0, 0), fx_muzzle_blast),
                (11, (0, 0, 0), (0, 0, 0), fx_off),
                (14, (0, 0, 0), (0, 0, 0), fx_off),
                (19, (0, 0, 0), (0, 0, 0), fx_off),
                (24, (0, 0, 0), (0, 0, 0), fx_off),
            ],
            "BreechFX": [
                (1,  (0, 0, 0), (0, 0, 0), fx_off),
                (4,  (0, 0, 0), (0, 0, 0), fx_off),
                (9,  (0, 0, 0), (0, 0, 0), fx_off),
                (10, (0, 0, 0), (0, 0, 0), fx_breech_smoke),
                (12, (0, 0, 0), (0, 0, 0), fx_off),
                (14, (0, 0, 0), (0, 0, 0), fx_off),
                (19, (0, 0, 0), (0, 0, 0), fx_off),
                (24, (0, 0, 0), (0, 0, 0), fx_off),
            ],
            "Weapon_L": [
                (1,  (0, 0, 0),        (0, 0, 0), wl_hidden),
                (8,  (0, 0, 0),        (0, 0, 0), wl_hidden),
                (10, (15, 10, -18),    (0, 0, 0), (0.75, 0.75, 0.75)),
                (12, (0, 0, 0),        (0, 0, 0), wl_hidden),
                (24, (0, 0, 0),        (0, 0, 0), wl_hidden),
            ],
        },
    )

    # --- 4. DIE (24f): Smooth Left-Wrist Hit Stagger (f8) -> Grounded Prone Collapse (f24) ---
    die_f8 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (-16, -14, +5),
            "Spine":  (-10, -8,  +4),
            "Chest":  (-12, -10, +4),
            "Head":   (+4,  +14, -4),
            "L_Thigh": (-26, 0, -10),
            "L_Calf":  (+30, 0,   0),
            "R_Thigh": (+16, 0, +10),
            "R_Calf":  (+26, 0,   0),
        },
        pelvis_xy_shift=(0.0, +0.08),
        r_grip_target=Vector((-0.36, +0.04, 0.78)),
        r_pole=Vector((-0.44, +0.30, +0.05)),
        muzzle_dir=Vector((-0.22, -0.84, -0.49)),
        barrel_up=Vector((0.0, -0.50, +0.86)),
        l_hand_mode="custom",
        # Natural gentle outward stagger arc + hidden Weapon_L match = ZERO 90° broken-wrist kink!
        l_hand_custom=Vector((+0.42, -0.18, 1.22)),
        l_pole=Vector((+0.30, +0.15, -0.55)),
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=9.0,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    die_f16 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (52, 8, 10),
            "Spine":  (10, 0, -4),
            "Chest":  (12, -4, -4),
            "Head":   (-10, 16, 8),
            "L_Thigh": (-14, 0, -8),
            "L_Calf":  (+36, 0,  0),
            "R_Thigh": (+8,  0, +8),
            "R_Calf":  (+26, 0,  0),
        },
        pelvis_xy_shift=(0.0, +0.12),
        r_grip_target=Vector((-0.26, -0.22, 0.42)),
        r_pole=Vector((-0.42, +0.20, +0.25)),
        muzzle_dir=Vector((+0.20, -0.96, -0.18)),
        barrel_up=Vector((0.0, -0.18, +0.98)),
        l_hand_mode="custom",
        l_hand_custom=Vector((+0.26, -0.36, 0.36)),
        l_pole=Vector((+0.40, +0.10, +0.25)),
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=7.5,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    die_f24 = _solve_full_pose(
        arm, sniper_mesh,
        base_rots={
            "Pelvis": (84, 8, 12),
            "Spine":  (4,  0, -4),
            "Chest":  (6, -4, -4),
            "Head":   (-16, 28, 12),
            "L_Thigh": (4, 0, -10),
            "L_Calf":  (14, 0,  0),
            "R_Thigh": (8, 0, +10),
            "R_Calf":  (18, 0,  0),
        },
        pelvis_xy_shift=(0.0, +0.24),
        r_grip_target=Vector((-0.25, -0.12, 0.14)),
        r_pole=Vector((-0.42, +0.10, +0.35)),
        muzzle_dir=Vector((+0.24, -0.97, -0.01)),
        barrel_up=Vector((+0.35, +0.08, +0.93)),
        l_hand_mode="custom",
        l_hand_custom=Vector((+0.22, -0.46, 0.12)),
        l_pole=Vector((+0.42, -0.10, +0.35)),
        weapon_l_scale=wl_hidden,
        under_cord_scale=cord_shown,
        skirt_flare_deg=6.5,
        muzzle_fx_scale=fx_off,
        breech_fx_scale=fx_off,
        target_min_z=0.0,
    )
    _bake_solved_poses_to_nla(arm, "Die", 24, [
        (1,  idle_f1),
        (8,  die_f8),
        (16, die_f16),
        (24, die_f24),
    ])

    C.set_armature_pose_frame(arm, None, 1)

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm, sniper_mesh],
            title="JOSEON SEUNGJA HAND-CANNON MARKSMAN (SNIPER) - CONTACT SHEET",
            subtitle="1592 IMJIN WAR HISTORICAL RTS / 3D MODEL & 12-POSE SKELETAL KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm, sniper_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return audit


def _parse_cli_and_run() -> None:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    out_glb = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "sniper_round_4.glb")
    out_sheet = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "sniper_round_4_compare.png")

    i = 0
    while i < len(extra):
        tok = extra[i]
        if tok == "--out-glb" and i + 1 < len(extra):
            out_glb = extra[i + 1]
            i += 2
        elif tok == "--out-sheet" and i + 1 < len(extra):
            out_sheet = extra[i + 1]
            i += 2
        else:
            i += 1

    build_sniper(out_glb_path=out_glb, out_sheet_path=out_sheet)


if __name__ == "__main__":
    _parse_cli_and_run()
