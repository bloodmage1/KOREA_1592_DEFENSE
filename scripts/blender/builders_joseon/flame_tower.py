#!/usr/bin/env python3
"""
Joseon Imjin War (1592) 3D Asset Builder — `flame_tower` (Round 2 Polish)
조선 맹화유 화통 포루 (Maenghwayu Flame Bastion, 2x2m Operating Defense Tower)

Round 2 Refinements:
  1. [Flame Jet Climax - FRAME 03]: Separate per-bore `FlameJet_L/R` bones anchored directly inside
     each dragon's circular nozzle bore (0.000m air gap!) driving a 3-layer 1.30m forward-downward
     pressurized Maenghwayu oil-fire stream (bright yellow-white inner core + undulating vivid-orange
     mid-cone + flared crimson-amber outer fire tongues).
  2. [Recoil & Vent VFX - FRAME 04]: Zero-decimation manifold mesh (`RAW_TRIS < 2500` so Decimate
     never merges vertex groups or creates horn shards!) + clean curled `MuzzleLick_L/R` flames
     emerging strictly from front bores + soft grey-white `VentSmoke_L/R` puffs rising cleanly above
     the rear breeches/valves.
  3. [Suspended Ignition Braziers (점화 화로)]: Twin round wrought-iron cage ignition braziers with
     dark vertical iron ribs, chain brackets, and bright warm emissive coal/flame cores suspended
     directly beneath & slightly forward of the twin dragon chins (visible in all 8 panels!).
  4. [Bronze & Wood Material Value / Separation]: Warm Joseon cast golden-bronze (`#C69B55`,
     metallic=0.56, roughness=0.40) so curved barrel sides never turn pitch-black; weathered
     oak/chestnut staves (`#A87B50`) with dark iron hoops and satin aged-brass domes/pipes (`#C9A25B`).
  5. [Dragon Head Sculpture & Open Jaws]: Unified cast-bronze Joseon dragon heads featuring wide open
     upper & lower jaws framing a recessed dark circular nozzle bore (`화구`), upturned snout ridge,
     sculpted brows, and swept-back horns (zero blown-out white nose plates!).
  6. [Pump Linkage & Firing Pitch Dynamics]: Enlarged side pressurizing pump rocker lever assembly
     reciprocating +35° <-> -35° across Frames 01-04, paired with Frame 04's -0.22m axial barrel
     recoil, controlled +5.5° upward muzzle pitch kick, and flexing rear fuel hoses (`RearHoseFlex`).
"""

from __future__ import annotations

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
# CLEAN ZERO-DECIMATE ARCHITECTURAL & SCULPTURAL BMESH HELPERS
# ==============================================================================

def _count_raw_tris(objs: Sequence[bpy.types.Object]) -> int:
    total = 0
    for o in objs:
        if o is not None and o.type == "MESH":
            total += sum(max(0, len(p.vertices) - 2) for p in o.data.polygons)
    return total


def _add_box_fast(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_bottom: bool = True,
    cap_top: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Clean 8-12 triangle architectural timber/stone prism."""
    bm = bmesh.new()
    hw, hd, hh = 0.5 * float(size[0]), 0.5 * float(size[1]), 0.5 * float(size[2])
    vb = [
        bm.verts.new((-hw, -hd, -hh)),
        bm.verts.new((+hw, -hd, -hh)),
        bm.verts.new((+hw, +hd, -hh)),
        bm.verts.new((-hw, +hd, -hh)),
    ]
    vt = [
        bm.verts.new((-hw, -hd, +hh)),
        bm.verts.new((+hw, -hd, +hh)),
        bm.verts.new((+hw, +hd, +hh)),
        bm.verts.new((-hw, +hd, +hh)),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(vb)))
    if cap_top:
        bm.faces.new(vt)

    rm = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rm, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_prism3_fast(
    name: str,
    radius: float,
    length: float,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """6-triangle open-ended 3-sided wrought-iron bar/rib/chain."""
    bm = bmesh.new()
    hh = 0.5 * float(length)
    r = float(radius)
    vb, vt = [], []
    for i in range(3):
        ang = (2.0 * math.pi * i) / 3.0
        ca, sa = math.cos(ang), math.sin(ang)
        vb.append(bm.verts.new((r * ca, r * sa, -hh)))
        vt.append(bm.verts.new((r * ca, r * sa, +hh)))
    for i in range(3):
        ni = (i + 1) % 3
        bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
    rm = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rm, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_cyl_fast(
    name: str,
    r_bottom: float,
    r_top: float,
    height: float,
    segs: int = 6,
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_bottom: bool = False,
    cap_top: bool = True,
    smooth: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Compact cylinder/frustum with selective end caps to eliminate hidden interior triangles."""
    bm = bmesh.new()
    n_s = max(5, int(segs))
    hh = 0.5 * float(height)
    rb, rt = float(r_bottom), float(r_top)
    vb, vt = [], []
    for i in range(n_s):
        ang = (2.0 * math.pi * i) / float(n_s)
        ca, sa = math.cos(ang), math.sin(ang)
        vb.append(bm.verts.new((rb * ca, rb * sa, -hh)))
        vt.append(bm.verts.new((rt * ca, rt * sa, +hh)))
    for i in range(n_s):
        ni = (i + 1) % n_s
        bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(vb)))
    if cap_top:
        bm.faces.new(vt)

    rm = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rm, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    if smooth:
        C.set_smooth_curved(obj, z_thresh=0.88)
    return obj


def _add_battered_box(
    name: str,
    bot_xy: Tuple[float, float],
    top_xy: Tuple[float, float],
    z0: float,
    z1: float,
    center_xy: Tuple[float, float] = (0.0, 0.0),
    cap_bottom: bool = False,
    cap_top: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Create a manifold battered quadrilateral frustum block (8-12 tris)."""
    bm = bmesh.new()
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hw0, hd0 = 0.5 * float(bot_xy[0]), 0.5 * float(bot_xy[1])
    hw1, hd1 = 0.5 * float(top_xy[0]), 0.5 * float(top_xy[1])

    vb = [
        bm.verts.new((cx - hw0, cy - hd0, float(z0))),
        bm.verts.new((cx + hw0, cy - hd0, float(z0))),
        bm.verts.new((cx + hw0, cy + hd0, float(z0))),
        bm.verts.new((cx - hw0, cy + hd0, float(z0))),
    ]
    vt = [
        bm.verts.new((cx - hw1, cy - hd1, float(z1))),
        bm.verts.new((cx + hw1, cy - hd1, float(z1))),
        bm.verts.new((cx + hw1, cy + hd1, float(z1))),
        bm.verts.new((cx - hw1, cy + hd1, float(z1))),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(vb)))
    if cap_top:
        bm.faces.new(vt)
    return C.create_mesh_obj(name, bm, material=material)


def _add_stone_block(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    chamfer: float = 0.014,
    cap_bottom: bool = False,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Dressed-granite block with top chamfered crown (18 tris when cap_bottom=False)."""
    bm = bmesh.new()
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    hw, hd, hh = 0.5 * sx, 0.5 * sy, 0.5 * sz
    ch = min(float(chamfer), 0.35 * min(sx, sy, sz))

    z_bot = cz - hh
    z_mid = cz + hh - ch
    z_top = cz + hh

    vb = [
        bm.verts.new((cx - hw, cy - hd, z_bot)),
        bm.verts.new((cx + hw, cy - hd, z_bot)),
        bm.verts.new((cx + hw, cy + hd, z_bot)),
        bm.verts.new((cx - hw, cy + hd, z_bot)),
    ]
    vm = [
        bm.verts.new((cx - hw, cy - hd, z_mid)),
        bm.verts.new((cx + hw, cy - hd, z_mid)),
        bm.verts.new((cx + hw, cy + hd, z_mid)),
        bm.verts.new((cx - hw, cy + hd, z_mid)),
    ]
    vt = [
        bm.verts.new((cx - (hw - ch), cy - (hd - ch), z_top)),
        bm.verts.new((cx + (hw - ch), cy - (hd - ch), z_top)),
        bm.verts.new((cx + (hw - ch), cy + (hd - ch), z_top)),
        bm.verts.new((cx - (hw - ch), cy + (hd - ch), z_top)),
    ]

    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((vb[i], vb[ni], vm[ni], vm[i]))
        bm.faces.new((vm[i], vm[ni], vt[ni], vt[i]))
    bm.faces.new(vt)
    if cap_bottom:
        bm.faces.new(list(reversed(vb)))

    return C.create_mesh_obj(name, bm, material=material)


def _add_crenel_merlon(
    name: str,
    center_xy: Tuple[float, float],
    z_base: float,
    width: float,
    depth: float,
    body_h: float,
    cap_h: float,
    mat_body: bpy.types.Material,
    mat_cap: bpy.types.Material,
) -> bpy.types.Object:
    """Compact 18-tri Joseon fortress merlon (`성가퀴`) with overhanging dark-granite capstone."""
    bm = bmesh.new()
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hw, hd = 0.5 * float(width), 0.5 * float(depth)
    ov = 0.016

    z0 = float(z_base)
    z1 = z0 + float(body_h)
    z2 = z1 + float(cap_h)

    r0 = [
        bm.verts.new((cx - hw, cy - hd, z0)),
        bm.verts.new((cx + hw, cy - hd, z0)),
        bm.verts.new((cx + hw, cy + hd, z0)),
        bm.verts.new((cx - hw, cy + hd, z0)),
    ]
    r1 = [
        bm.verts.new((cx - (hw + ov), cy - (hd + ov), z1)),
        bm.verts.new((cx + (hw + ov), cy - (hd + ov), z1)),
        bm.verts.new((cx + (hw + ov), cy + (hd + ov), z1)),
        bm.verts.new((cx - (hw + ov), cy + (hd + ov), z1)),
    ]
    r2 = [
        bm.verts.new((cx - (hw + 0.004), cy - (hd + 0.004), z2)),
        bm.verts.new((cx + (hw + 0.004), cy - (hd + 0.004), z2)),
        bm.verts.new((cx + (hw + 0.004), cy + (hd + 0.004), z2)),
        bm.verts.new((cx - (hw + 0.004), cy + (hd + 0.004), z2)),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((r0[i], r0[ni], r1[ni], r1[i])).material_index = 0
        bm.faces.new((r1[i], r1[ni], r2[ni], r2[i])).material_index = 1
    bm.faces.new(r2).material_index = 1
    return C.create_mesh_obj(name, bm, material=[mat_body, mat_cap])


def _add_clean_pipe(
    name: str,
    points: Sequence[Tuple[float, float, float]],
    radius: float = 0.028,
    sides: int = 4,
    flange_ends: Tuple[bool, bool] = (False, True),
    mat_pipe: Optional[bpy.types.Material] = None,
    mat_flange: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Ultra-clean smooth-shaded aged-brass pipe (16-24 tris total, mitered elbow + open buried ends)."""
    pts = [Vector(p) for p in points]

    bm = bmesh.new()
    n_s = max(4, int(sides))
    rings: List[List[bmesh.types.BMVert]] = []

    prev_u = None
    prev_t = None
    for idx, pt in enumerate(pts):
        if idx == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = ((pts[idx + 1] - pt).normalized() + (pt - pts[idx - 1]).normalized())
            if tang.length < 1e-4:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            else:
                tang.normalize()

        if prev_u is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.90 else Vector((1.0, 0.0, 0.0))
            u_dir = ref.cross(tang).normalized()
        else:
            rot_q = prev_t.rotation_difference(tang)
            u_dir = rot_q @ prev_u
            u_dir = u_dir - tang * u_dir.dot(tang)
            if u_dir.length < 1e-4:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.90 else Vector((1.0, 0.0, 0.0))
                u_dir = ref.cross(tang).normalized()
            else:
                u_dir.normalize()
        v_dir = tang.cross(u_dir).normalized()
        prev_u = u_dir
        prev_t = tang

        ring = []
        for s_i in range(n_s):
            ang = (2.0 * math.pi * s_i) / float(n_s)
            co = pt + (u_dir * math.cos(ang) + v_dir * math.sin(ang)) * float(radius)
            ring.append(bm.verts.new(co))
        rings.append(ring)

    for r_i in range(len(rings) - 1):
        for s_i in range(n_s):
            ns = (s_i + 1) % n_s
            bm.faces.new((rings[r_i][s_i], rings[r_i][ns], rings[r_i + 1][ns], rings[r_i + 1][s_i])).material_index = 0

    flange_idx = 1 if (mat_flange is not None and mat_pipe is not None) else 0
    end_specs = []
    if flange_ends[0]:
        end_specs.append((pts[0], -(pts[1] - pts[0]).normalized()))
    if flange_ends[1]:
        end_specs.append((pts[-1], (pts[-1] - pts[-2]).normalized()))

    for f_pt, f_out_dir in end_specs:
        rq = Vector((0.0, 0.0, 1.0)).rotation_difference(f_out_dir)
        m_tr = Matrix.Translation(f_pt) @ rq.to_matrix().to_4x4()
        rf = float(radius) * 1.55
        hf = max(0.016, float(radius) * 0.50)
        rb_v, rt_v = [], []
        for s_i in range(n_s):
            ang = (2.0 * math.pi * s_i) / float(n_s)
            ca, sa = math.cos(ang), math.sin(ang)
            rb_v.append(bm.verts.new(m_tr @ Vector((rf * ca, rf * sa, -hf))))
            rt_v.append(bm.verts.new(m_tr @ Vector((rf * ca, rf * sa, +hf * 0.35))))
        for s_i in range(n_s):
            ns = (s_i + 1) % n_s
            bm.faces.new((rb_v[s_i], rb_v[ns], rt_v[ns], rt_v[s_i])).material_index = flange_idx

    mats = [m for m in (mat_pipe, mat_flange) if m is not None]
    obj = C.create_mesh_obj(name, bm, material=mats if mats else None)
    for p in obj.data.polygons:
        if p.material_index == 0:
            p.use_smooth = True
    return obj


def _add_hooped_maenghwayu_barrel(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    radius: float,
    height: float,
    sides: int,
    mat_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_brass: bpy.types.Material,
) -> bpy.types.Object:
    """
    Weathered oak/chestnut Maenghwayu oil pressure barrel (`철테 두른 맹화유 압력통`)
    with low-profile flat wooden/iron top chime + compact aged-brass valve boss
    (replacing Round 1's tall shiny gold bulb!) and 3 bold dark-iron hoop bands.
    """
    bm = bmesh.new()
    cx, cy = float(center_xy[0]), float(center_xy[1])
    r = float(radius)
    h = float(height)
    segs = max(6, int(sides))

    # Flat-topped oak stave barrel with top iron chime & compact aged-brass fitting boss
    body_prof = [
        (0.89, 0.00, 0),
        (1.01, 0.48, 0),
        (0.90, 0.94, 0),
        (0.24, 1.00, 2),
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    m_ids: List[int] = []
    for rm, zf, midx in body_prof:
        row = []
        rr = r * rm
        zz = float(base_z) + h * zf
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((cx + rr * math.cos(th), cy + rr * math.sin(th), zz)))
        rings.append(row)
        m_ids.append(midx)

    for r_i in range(len(rings) - 1):
        mid = m_ids[r_i]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[r_i][i], rings[r_i][ni], rings[r_i + 1][ni], rings[r_i + 1][i])).material_index = mid
    bm.faces.new(rings[-1]).material_index = 2

    # 3 proud dark wrought-iron hoop straps (`철테`, mat 1)
    for z_lo, z_hi, r_mult in (
        (0.12, 0.22, 1.035),
        (0.44, 0.55, 1.070),
        (0.76, 0.86, 1.028),
    ):
        rh = r * r_mult
        zb = float(base_z) + h * z_lo
        zt = float(base_z) + h * z_hi
        hb, ht = [], []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            ca, sa = math.cos(th), math.sin(th)
            hb.append(bm.verts.new((cx + rh * ca, cy + rh * sa, zb)))
            ht.append(bm.verts.new((cx + rh * ca, cy + rh * sa, zt)))
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((hb[i], hb[ni], ht[ni], ht[i])).material_index = 1

    obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron, mat_brass])
    return C.set_smooth_curved(obj, z_thresh=0.86)


def _add_pressure_gauge(
    name: str,
    pos: Tuple[float, float, float],
    facing_y_sign: float,
    mat_brass: bpy.types.Material,
    mat_dial: bpy.types.Material,
    mat_iron: bpy.types.Material,
) -> bpy.types.Object:
    """Compact 16-tri round aged-brass pressure gauge (`압력계`) with Hanji dial and needle."""
    bm = bmesh.new()
    segs = 6
    r_outer = 0.086
    r_inner = 0.064
    depth = 0.042
    sy = float(facing_y_sign)

    r_back, r_front, r_dial = [], [], []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / float(segs)
        ca, sa = math.cos(ang), math.sin(ang)
        r_back.append(bm.verts.new((r_outer * ca, 0.0, r_outer * sa)))
        r_front.append(bm.verts.new((r_outer * ca, sy * depth, r_outer * sa)))
        r_dial.append(bm.verts.new((r_inner * ca, sy * (depth * 0.90), r_inner * sa)))

    for i in range(segs):
        ni = (i + 1) % segs
        if sy < 0:
            bm.faces.new((r_back[i], r_back[ni], r_front[ni], r_front[i])).material_index = 0
            bm.faces.new((r_front[i], r_front[ni], r_dial[ni], r_dial[i])).material_index = 0
        else:
            bm.faces.new((r_back[ni], r_back[i], r_front[i], r_front[ni])).material_index = 0
            bm.faces.new((r_front[ni], r_front[i], r_dial[i], r_dial[ni])).material_index = 0

    if sy < 0:
        bm.faces.new(list(reversed(r_dial))).material_index = 1
    else:
        bm.faces.new(r_dial).material_index = 1

    ny = sy * (depth * 0.98)
    nv = [
        bm.verts.new((-0.010, ny, -0.010)),
        bm.verts.new((+0.010, ny, -0.006)),
        bm.verts.new((+0.040, ny, +0.036)),
        bm.verts.new((+0.026, ny, +0.046)),
    ]
    if sy < 0:
        bm.faces.new(list(reversed(nv))).material_index = 2
    else:
        bm.faces.new(nv).material_index = 2

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(pos)), verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_brass, mat_dial, mat_iron])


def _add_bronze_dragon_cannon(
    name: str,
    y_offset: float,
    z_center: float,
    mat_bronze: bpy.types.Material,
    mat_brass_band: bpy.types.Material,
    mat_bore_dark: bpy.types.Material,
    mat_chin_warm: bpy.types.Material,
) -> bpy.types.Object:
    """
    Unified cast golden-bronze Joseon `청동 화통 화룡포` barrel & sculpted roaring Dragon Head (`용두`):
      - Cast golden-bronze barrel (x = -0.56 .. +0.44) with cascabel & 4 raised `죽절` bands
      - Recessed dark circular nozzle bore (`화구`, x = +0.44 .. +0.57) clearly visible inside open jaws
      - Distinct sculpted UPPER JAW & UPTURNED SNOUT RIDGE arching up (`z = +0.05..+0.13`) to tapered nose tip
      - Distinct sculpted OPEN LOWER JAW hinged down (`-24°`, dropping to `z = -0.115`) with warm under-chin
        firelight bounce from the suspended ignition brazier below
      - Sculpted brow ridges, swept-back bronze-gold horns (`용각`), side mane fins, and fangs.
      Zero flat specular nose plates!
    """
    bm = bmesh.new()
    yc = float(y_offset)
    zc = float(z_center)
    segs = 7

    # 1. Cast-bronze barrel body terminating into deep recessed dark circular nozzle bore (`화구`)
    barrel_specs = [
        (-0.55, 0.054, 1),  # cascabel knob
        (-0.46, 0.142, 0),  # breech
        (-0.08, 0.135, 0),  # mid chase
        (+0.40, 0.128, 0),  # dragon neck
        (+0.48, 0.092, 0),  # throat bronze lip
        (+0.49, 0.076, 2),  # dark circular nozzle bore rim
        (+0.43, 0.058, 2),  # deep dark bore interior
    ]
    b_segs = 6
    rings: List[List[bmesh.types.BMVert]] = []
    r_mats: List[int] = []
    for xp, rad, midx in barrel_specs:
        row = []
        for i in range(b_segs):
            th = (2.0 * math.pi * i) / float(b_segs)
            row.append(bm.verts.new((xp, yc + rad * math.cos(th), zc + rad * math.sin(th))))
        rings.append(row)
        r_mats.append(midx)

    for ri in range(len(rings) - 1):
        mid = r_mats[ri]
        for i in range(b_segs):
            ni = (i + 1) % b_segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = mid
    bm.faces.new(list(reversed(rings[0]))).material_index = 1
    bm.faces.new(rings[-1]).material_index = 2

    # 2. Three bold raised `죽절` reinforcing bands along the barrel
    for x0, x1, rad in (
        (-0.42, -0.35, 0.165),
        (-0.14, -0.07, 0.160),
        (+0.32, +0.39, 0.155),
    ):
        rb_v, rf_v = [], []
        for i in range(b_segs):
            th = (2.0 * math.pi * i) / float(b_segs)
            ca, sa = math.cos(th), math.sin(th)
            rb_v.append(bm.verts.new((x0, yc + rad * ca, zc + rad * sa)))
            rf_v.append(bm.verts.new((x1, yc + rad * ca, zc + rad * sa)))
        for i in range(b_segs):
            ni = (i + 1) % b_segs
            bm.faces.new((rb_v[i], rb_v[ni], rf_v[ni], rf_v[i])).material_index = 1

    # Helper to loft a 5-sided arched dragon jaw/snout in unified cast bronze (mat 0)
    def _add_arched_jaw(
        stations: Sequence[Tuple[float, float, float, float, float]],
        invert_arch: bool,
        mat_top: int,
        mat_under: int,
    ):
        j_rings = []
        for sx_p, sy_c, sz_base, half_w, arch_h in stations:
            s_dir = -1.0 if invert_arch else +1.0
            j_rings.append([
                bm.verts.new((sx_p, sy_c - half_w, sz_base)),
                bm.verts.new((sx_p, sy_c - half_w * 0.76, sz_base + s_dir * arch_h * 0.72)),
                bm.verts.new((sx_p, sy_c, sz_base + s_dir * arch_h)),
                bm.verts.new((sx_p, sy_c + half_w * 0.76, sz_base + s_dir * arch_h * 0.72)),
                bm.verts.new((sx_p, sy_c + half_w, sz_base)),
            ])
        for ri in range(len(j_rings) - 1):
            a, b = j_rings[ri], j_rings[ri + 1]
            if not invert_arch:
                for k in range(4):
                    bm.faces.new((a[k], a[k + 1], b[k + 1], b[k])).material_index = mat_top
                bm.faces.new((a[4], a[0], b[0], b[4])).material_index = 2
            else:
                for k in range(4):
                    bm.faces.new((a[k + 1], a[k], b[k], b[k + 1])).material_index = mat_under
                bm.faces.new((a[0], a[4], b[4], b[0])).material_index = 2
        r_last = j_rings[-1]
        if not invert_arch:
            bm.faces.new(r_last).material_index = mat_top
        else:
            bm.faces.new(list(reversed(r_last))).material_index = mat_under

    # 3. Sculpted Upper Cranium, Concave Snout Bridge & Upturned Roaring Dragon Nose (`상악`)
    _add_arched_jaw(
        stations=[
            (+0.38, yc, zc + 0.032, 0.148, 0.138),
            (+0.52, yc, zc + 0.066, 0.114, 0.100),
            (+0.65, yc, zc + 0.088, 0.098, 0.082),
            (+0.72, yc, zc + 0.124, 0.036, 0.036),
        ],
        invert_arch=False,
        mat_top=0,
        mat_under=2,
    )

    # 4. Sculpted Wide-Open Lower Jaw (`하악`, hinged boldly down -27° to frame the dark circular bore!)
    _add_arched_jaw(
        stations=[
            (+0.39, yc, zc - 0.038, 0.128, 0.088),
            (+0.55, yc, zc - 0.092, 0.094, 0.062),
            (+0.67, yc, zc - 0.104, 0.044, 0.034),
        ],
        invert_arch=True,
        mat_top=0,
        mat_under=3,
    )

    # 5. Compact 3-sided tapered Dragon Horns (`용각`), Cheek Mane & Fangs
    def _add_spike3(base_pts: Sequence[Tuple[float, float, float]], tip_pt: Tuple[float, float, float], midx: int):
        bv = [bm.verts.new(p) for p in base_pts]
        tv = bm.verts.new(tip_pt)
        for k in range(3):
            bm.faces.new((bv[k], bv[(k + 1) % 3], tv)).material_index = midx

    for s_n in (-1.0, 1.0):
        hy = yc + s_n * 0.086
        hz = zc + 0.135
        _add_spike3(
            [(+0.50, hy - 0.026, hz), (+0.50, hy + 0.026, hz), (+0.43, hy, hz + 0.032)],
            (+0.22, yc + s_n * 0.132, zc + 0.275),
            1,
        )
        my = yc + s_n * 0.124
        _add_spike3(
            [(+0.48, my, zc - 0.035), (+0.48, my, zc + 0.068), (+0.42, my + s_n * 0.022, zc + 0.018)],
            (+0.33, my + s_n * 0.056, zc + 0.036),
            0,
        )
        fy = yc + s_n * 0.066
        _add_spike3(
            [(+0.64, fy - 0.012, zc + 0.072), (+0.64, fy + 0.012, zc + 0.072), (+0.665, fy, zc + 0.072)],
            (+0.655, fy, zc + 0.014),
            1,
        )

    obj = C.create_mesh_obj(name, bm, material=[mat_bronze, mat_brass_band, mat_bore_dark, mat_chin_warm])
    for poly in obj.data.polygons:
        if poly.center.x < 0.42:
            poly.use_smooth = True
    return obj


def _add_pressurized_maenghwayu_stream(
    name: str,
    bore_origin: Tuple[float, float, float],
    y_flare_sign: float,
    mat_crimson_outer: bpy.types.Material,
    mat_orange_mid: bpy.types.Material,
    mat_yellow_core: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build a 3-layer pressurized Maenghwayu burning oil stream anchored directly at `bore_origin`
    (`dx = 0.0`, dead-center inside the dark circular dragon bore = ZERO air gap!):
      1. Bright yellow-white high-velocity inner core lance (`mat_yellow_core`, 0..62% length)
      2. Undulating 5-station curved vivid-orange mid-stream plume (`mat_orange_mid`, 0..92% length)
         arcing gently forward-downward like pressurized liquid oil fire
      3. Four flared crimson-amber outer flame tongues peeling off (`mat_crimson_outer`, 35..100% length)
    Compact 0.108m rest length stays recessed inside the open jaws in Rest pose, and scales
    `12.2x` along X (`1.32m` total stream!) in `Operate` Frame 03!
    """
    bm = bmesh.new()
    bx, by, bz = float(bore_origin[0]), float(bore_origin[1]), float(bore_origin[2])
    sy = float(y_flare_sign)

    # Layer 1: Bright yellow-white inner core lance (4-sided smooth cone, 0.00 -> 0.072m rest -> 0.89m scaled)
    n_c = 4
    c_r0, c_r1 = [], []
    for i in range(n_c):
        ang = (2.0 * math.pi * i) / float(n_c)
        c_r0.append(bm.verts.new((bx - 0.004, by + 0.011 * math.cos(ang), bz + 0.011 * math.sin(ang))))
        c_r1.append(bm.verts.new((bx + 0.036, by + sy * 0.002 + 0.016 * math.cos(ang), bz - 0.002 + 0.015 * math.sin(ang))))
    c_tip = bm.verts.new((bx + 0.072, by + sy * 0.005, bz - 0.006))
    for i in range(n_c):
        ni = (i + 1) % n_c
        bm.faces.new((c_r0[i], c_r0[ni], c_r1[ni], c_r1[i])).material_index = 2
        bm.faces.new((c_r1[i], c_r1[ni], c_tip)).material_index = 2

    # Layer 2: Multi-station undulating vivid-orange pressurized oil-fire mid-cone
    n_m = 5
    mid_stations = [
        (-0.005, 0.015, 0.000, 0.000, 0.00),
        (+0.024, 0.026, sy * 0.002, -0.002, 0.30),
        (+0.056, 0.038, sy * 0.005, -0.007, 0.65),
        (+0.084, 0.042, sy * 0.009, -0.012, 1.00),
    ]
    m_rings: List[List[bmesh.types.BMVert]] = []
    for dx, rad, dy, dz, twist in mid_stations:
        row = []
        for i in range(n_m):
            ang = (2.0 * math.pi * i) / float(n_m) + twist
            ripple = 1.14 if (i % 2 == 0) else 0.85
            row.append(bm.verts.new((
                bx + dx,
                by + dy + rad * ripple * math.cos(ang),
                bz + dz + rad * ripple * 0.90 * math.sin(ang),
            )))
        m_rings.append(row)

    m_tip = bm.verts.new((bx + 0.106, by + sy * 0.013, bz - 0.018))
    for ri in range(len(m_rings) - 1):
        for i in range(n_m):
            ni = (i + 1) % n_m
            m_idx = 2 if (ri == 0 and i % 2 == 0) else (1 if ri < 2 else (1 if i % 2 == 0 else 0))
            bm.faces.new((m_rings[ri][i], m_rings[ri][ni], m_rings[ri + 1][ni], m_rings[ri + 1][i])).material_index = m_idx
    for i in range(n_m):
        ni = (i + 1) % n_m
        bm.faces.new((m_rings[-1][i], m_rings[-1][ni], m_tip)).material_index = 0

    # Layer 3: Three flared crimson-amber outer licking flame tongues peeling off into the air
    tongue_dirs = [
        (0.034, +0.050, +0.022, 0.088),
        (0.046, -0.048, +0.018, 0.096),
        (0.054, sy * 0.056, -0.030, 0.108),
    ]
    for dx0, fy, fz, dx1 in tongue_dirs:
        v_b0 = bm.verts.new((bx + dx0, by + fy * 0.25, bz + fz * 0.25 + 0.012))
        v_b1 = bm.verts.new((bx + dx0, by + fy * 0.25, bz + fz * 0.25 - 0.012))
        v_b2 = bm.verts.new((bx + dx0 + 0.014, by + fy * 0.55 + 0.010, bz + fz * 0.55))
        v_tp = bm.verts.new((bx + dx1, by + fy, bz + fz))
        bm.faces.new((v_b0, v_b1, v_tp)).material_index = 0
        bm.faces.new((v_b1, v_b2, v_tp)).material_index = 1
        bm.faces.new((v_b2, v_b0, v_tp)).material_index = 0

    obj = C.create_mesh_obj(name, bm, material=[mat_crimson_outer, mat_orange_mid, mat_yellow_core])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_curled_muzzle_lick(
    name: str,
    hide_origin: Tuple[float, float, float],
    mat_orange: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> bpy.types.Object:
    """
    Small clean upward-curling muzzle flame lick (`0.052m` rest size tucked inside the opaque
    bronze barrel in Rest/Turntable views; translates forward to `x = +0.72` out of the front bore
    in Frame 04 and scales ~3.0x into a crisp curled muzzle flame without touching dragon horns!).
    """
    bm = bmesh.new()
    ox, oy, oz = float(hide_origin[0]), float(hide_origin[1]), float(hide_origin[2])
    n_s = 4
    stations = [
        (0.000, 0.000, 0.015),
        (0.022, +0.008, 0.020),
        (0.038, +0.028, 0.015),
    ]
    rings = []
    for dx, dz, rad in stations:
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            row.append(bm.verts.new((ox + dx, oy + rad * math.cos(ang), oz + dz + rad * math.sin(ang))))
        rings.append(row)
    tip = bm.verts.new((ox + 0.044, oy, oz + 0.056))
    for i in range(n_s):
        ni = (i + 1) % n_s
        bm.faces.new((rings[0][i], rings[0][ni], rings[1][ni], rings[1][i])).material_index = 1
        bm.faces.new((rings[1][i], rings[1][ni], rings[2][ni], rings[2][i])).material_index = 0
        bm.faces.new((rings[2][i], rings[2][ni], tip)).material_index = 0
    obj = C.create_mesh_obj(name, bm, material=[mat_orange, mat_gold])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_rear_vent_smoke_puff(
    name: str,
    hide_origin: Tuple[float, float, float],
    mat_smoke: bpy.types.Material,
) -> bpy.types.Object:
    """
    Soft sculpted 2-lobe grey-white vent steam puff (`0.045m` rest size enclosed inside the rear
    bronze barrel in Rest/Turntable views; rises to `z = +2.08m` above the rear breech valves in Frame 04!).
    """
    bm = bmesh.new()
    ox, oy, oz = float(hide_origin[0]), float(hide_origin[1]), float(hide_origin[2])

    for dx, dy, dz, rx, rz in (
        (0.000, -0.004, 0.000, 0.032, 0.026),
        (-0.014, +0.008, +0.018, 0.038, 0.030),
    ):
        n_s = 5
        r_mid = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            r_mid.append(bm.verts.new((ox + dx + rx * math.cos(ang), oy + dy + rx * math.sin(ang), oz + dz)))
        bot_v = bm.verts.new((ox + dx, oy + dy, oz + dz - rz * 0.85))
        top_v = bm.verts.new((ox + dx, oy + dy, oz + dz + rz * 0.90))
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((bot_v, r_mid[ni], r_mid[i]))
            bm.faces.new((r_mid[i], r_mid[ni], top_v))

    obj = C.create_mesh_obj(name, bm, material=mat_smoke)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


# ==============================================================================
# MAIN ASSET BUILDER
# ==============================================================================

def build_flame_tower(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("flame_tower")  # 2500

    # --------------------------------------------------------------------------
    # 1. JOSEON IMJIN WAR PBR MATERIALS (ROUND 2 CALIBRATED VALUES & SEPARATION)
    # --------------------------------------------------------------------------
    mat_granite = C.get_pbr_material("korean_granite", hex="#A8A398", roughness=0.78)
    mat_dark_stone = C.get_pbr_material("dark_granite", hex="#5E5C57", roughness=0.84)
    mat_brick = C.custom_pbr_material(
        "mat_heukjeondol_brick",
        base_hex="#4A5058",
        metallic=0.03,
        roughness=0.78,
        noise_scale=20.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.26,
        voronoi_mix=0.45,
    )
    mat_recess = C.get_pbr_material("ash_charcoal", hex="#141518", roughness=0.95)

    # Weathered warm oak/chestnut barrel staves & carriage timber (clear value separation vs dark iron hoops!)
    mat_wood = C.custom_pbr_material(
        "mat_weathered_chestnut",
        base_hex="#A87A4E",
        metallic=0.0,
        roughness=0.72,
        noise_scale=18.0,
        color_var=0.20,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.12,
        ao_mix=0.07,
    )
    mat_carriage_wood = C.custom_pbr_material(
        "mat_carriage_pine",
        base_hex="#8E5B38",
        metallic=0.0,
        roughness=0.66,
        noise_scale=16.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.20,
        voronoi_mix=0.10,
        ao_mix=0.10,
    )
    # Dark wrought iron (distinct dark charcoal-iron bands, cages, ladder, raceway)
    mat_iron = C.custom_pbr_material(
        "mat_joseon_wrought_iron",
        base_hex="#2D3137",
        metallic=0.48,
        roughness=0.54,
        noise_scale=20.0,
        color_var=0.16,
        rough_var=0.14,
        bump_strength=0.16,
        voronoi_mix=0.22,
    )
    mat_steel = C.get_pbr_material("katana_steel", hex="#D4DBE2", metallic=0.72, roughness=0.28)

    # Authentic Joseon cast golden-bronze (lighter warm albedo + metallic=0.56, roughness=0.40
    # so upper/side cylinder & dragon surfaces gleam warmly and NEVER turn pitch-black against dark bg!)
    mat_bronze = C.custom_pbr_material(
        "mat_joseon_golden_bronze",
        base_hex="#BF924C",
        metallic=0.56,
        roughness=0.40,
        noise_scale=18.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.12,
        voronoi_mix=0.15,
        ao_mix=0.10,
    )
    # Warm fire-lit golden-bronze underside on dragon lower chins (subtle warm glow from braziers below!)
    mat_chin_warm = C.custom_pbr_material(
        "mat_dragon_chin_fireglow",
        base_hex="#CF9E50",
        metallic=0.50,
        roughness=0.40,
        noise_scale=16.0,
        color_var=0.12,
        bump_strength=0.10,
        voronoi_mix=0.12,
        emission_hex="#FF7A14",
        emission_strength=0.45,
        ao_mix=0.05,
    )
    # Satin aged brass for pipes, fittings & jukjeol bands (warm antique brass, never mirror gold bulbs!)
    mat_brass = C.custom_pbr_material(
        "mat_aged_joseon_brass",
        base_hex="#D6B066",
        metallic=0.52,
        roughness=0.41,
        noise_scale=16.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.10,
        voronoi_mix=0.12,
        ao_mix=0.10,
    )
    mat_crimson = C.get_pbr_material("dancheong_red", hex="#B8382A", roughness=0.46)
    mat_dial = C.get_pbr_material("hanji_warm")

    # AgX-calibrated self-luminous fire shaders (zero dielectric specular Fresnel washout!)
    def _make_agx_fire_mat(mname: str, hex_col: str, em_str: float) -> bpy.types.Material:
        m = C.custom_pbr_material(
            mname,
            base_hex="#040100",
            metallic=0.0,
            roughness=1.0,
            noise_scale=14.0,
            color_var=0.10,
            bump_strength=0.0,
            voronoi_mix=0.25,
            emission_hex=hex_col,
            emission_strength=em_str,
            ao_mix=0.0,
        )
        if m.node_tree:
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            if bsdf is not None:
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.0
                if "IOR" in bsdf.inputs:
                    bsdf.inputs["IOR"].default_value = 1.0
        return m

    mat_ember = _make_agx_fire_mat("mat_brazier_ember", "#FF6808", 1.55)
    mat_fire_crimson = _make_agx_fire_mat("mat_maenghwayu_crimson", "#E63900", 1.15)
    mat_fire_orange = _make_agx_fire_mat("mat_maenghwayu_orange", "#FF8400", 1.65)
    mat_fire_yellow = _make_agx_fire_mat("mat_maenghwayu_yellow_core", "#FFE46B", 2.60)

    # Soft warm-lit grey-white translucent-feel vent steam material for Frame 04 rear breech vents
    mat_vent_smoke = C.custom_pbr_material(
        "mat_breech_vent_steam",
        base_hex="#A4ABB4",
        metallic=0.0,
        roughness=0.98,
        noise_scale=10.0,
        color_var=0.22,
        bump_strength=0.08,
        voronoi_mix=0.40,
        emission_hex="#8D949E",
        emission_strength=0.14,
        ao_mix=0.0,
    )

    parts: List[bpy.types.Object] = []

    def _add_static(obj: bpy.types.Object) -> bpy.types.Object:
        C.tag_rigid_bone(obj, "Root")
        parts.append(obj)
        return obj

    def _add_rigged(obj: bpy.types.Object, bone_name: str) -> bpy.types.Object:
        C.tag_rigid_bone(obj, bone_name)
        parts.append(obj)
        return obj

    # --------------------------------------------------------------------------
    # 2. GRANITE PLINTH, BATTERED HEUKJEONDOL BASTION & 12-MERLON PARAPET
    # --------------------------------------------------------------------------
    _add_static(_add_battered_box(
        "plinth_base", (1.84, 1.84), (1.78, 1.78), 0.00, 0.11,
        cap_bottom=True, cap_top=False, material=mat_dark_stone,
    ))
    _add_static(_add_stone_block(
        "plinth_coping", size=(1.82, 1.82, 0.055), center=(0.0, 0.0, 0.135),
        chamfer=0.015, cap_bottom=False, material=mat_granite,
    ))
    for sy in (-1.0, 1.0):
        _add_static(_add_box_fast(
            f"tank_pad_{'L' if sy < 0 else 'R'}",
            size=(1.12, 0.24, 0.14),
            center=(0.0, sy * 0.83, 0.07),
            cap_bottom=True,
            cap_top=True,
            material=mat_granite,
        ))

    _add_static(_add_battered_box(
        "bastion_brick_core", (1.52, 1.52), (1.34, 1.34), 0.16, 1.02,
        cap_bottom=False, cap_top=False, material=mat_brick,
    ))
    _add_static(_add_battered_box(
        "bastion_mid_belt", (1.47, 1.47), (1.45, 1.45), 0.52, 0.565,
        cap_bottom=False, cap_top=True, material=mat_dark_stone,
    ))

    # 16 stepped `화강암` corner quoin blocks (`귀틀석`)
    quoin_tiers = [
        (0.16, 0.37, 0.745, 0.21),
        (0.37, 0.58, 0.720, 0.20),
        (0.58, 0.80, 0.695, 0.19),
        (0.80, 1.02, 0.670, 0.18),
    ]
    for q_idx, (qz0, qz1, q_pos, q_w) in enumerate(quoin_tiers):
        qh = qz1 - qz0
        qcz = 0.5 * (qz0 + qz1)
        sx = q_w * (1.16 if q_idx % 2 == 0 else 0.94)
        sy = q_w * (0.94 if q_idx % 2 == 0 else 1.16)
        for cx_s in (-1.0, 1.0):
            for cy_s in (-1.0, 1.0):
                _add_static(_add_box_fast(
                    f"quoin_{q_idx}_{int(cx_s)}_{int(cy_s)}",
                    size=(sx, sy, qh - 0.005),
                    center=(cx_s * (q_pos - 0.5 * sx + 0.065), cy_s * (q_pos - 0.5 * sy + 0.065), qcz),
                    cap_bottom=False,
                    cap_top=(q_idx == 3),
                    material=mat_granite,
                ))

    _add_static(_add_battered_box(
        "bastion_cornice_flare", (1.38, 1.38), (1.56, 1.56), 1.01, 1.09,
        cap_bottom=False, cap_top=False, material=mat_dark_stone,
    ))
    _add_static(_add_box_fast(
        "bastion_deck_slab", size=(1.60, 1.60, 0.068), center=(0.0, 0.0, 1.122),
        cap_bottom=True, cap_top=True, material=mat_granite,
    ))

    parapet_r = 0.725
    parapet_t = 0.118
    for s_sign in (-1.0, 1.0):
        _add_static(_add_box_fast(
            f"parapet_sill_x_{int(s_sign)}",
            size=(1.56, parapet_t, 0.095),
            center=(0.0, s_sign * parapet_r, 1.195),
            cap_bottom=False,
            material=mat_brick,
        ))
        _add_static(_add_box_fast(
            f"parapet_sill_y_{int(s_sign)}",
            size=(parapet_t, 1.32, 0.095),
            center=(s_sign * parapet_r, 0.0, 1.195),
            cap_bottom=False,
            material=mat_brick,
        ))

    merlon_specs: List[Tuple[float, float, float, float]] = []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            merlon_specs.append((sx * 0.695, sy * 0.695, 0.18, 0.18))
    for m_off in (-0.23, +0.23):
        for s_sign in (-1.0, 1.0):
            merlon_specs.append((m_off, s_sign * parapet_r, 0.23, parapet_t))
            merlon_specs.append((s_sign * parapet_r, m_off, parapet_t, 0.23))

    for idx, (mx, my, mw, md) in enumerate(merlon_specs):
        _add_static(_add_crenel_merlon(
            f"merlon_{idx}",
            center_xy=(mx, my),
            z_base=1.240,
            width=mw,
            depth=md,
            body_h=0.115,
            cap_h=0.036,
            mat_body=mat_granite,
            mat_cap=mat_dark_stone,
        ))

    # --------------------------------------------------------------------------
    # 3. WALL DETAILS: FRONT LOOPHOLES (+X), REAR LADDER & PUMP CHESTS (-X)
    # --------------------------------------------------------------------------
    for sy in (-1.0, 1.0):
        tag = "L" if sy < 0 else "R"
        _add_static(_add_box_fast(
            f"front_loophole_frame_{tag}",
            size=(0.055, 0.155, 0.175),
            center=(0.715, sy * 0.34, 0.72),
            cap_bottom=True,
            material=mat_granite,
        ))
        _add_static(_add_box_fast(
            f"front_loophole_hole_{tag}",
            size=(0.062, 0.082, 0.102),
            center=(0.722, sy * 0.34, 0.72),
            cap_bottom=False,
            cap_top=False,
            material=mat_recess,
        ))
        _add_static(_add_clean_pipe(
            f"front_lower_pipe_{tag}",
            points=[
                (0.71, sy * 0.34, 0.31),
                (0.83, sy * 0.34, 0.31),
                (0.83, sy * 0.34, 0.15),
            ],
            radius=0.028,
            sides=4,
            flange_ends=(False, True),
            mat_pipe=mat_brass,
            mat_flange=mat_iron,
        ))

    for sy in (-1.0, 1.0):
        _add_static(_add_prism3_fast(
            f"rear_ladder_rail_{int(sy)}",
            radius=0.018,
            length=0.88,
            center=(-0.755, sy * 0.11, 0.60),
            material=mat_iron,
        ))
    for r_i in range(4):
        rz = 0.28 + r_i * 0.20
        _add_static(_add_prism3_fast(
            f"rear_ladder_rung_{r_i}",
            radius=0.014,
            length=0.22,
            center=(-0.760, 0.0, rz),
            rot_deg=(90.0, 0.0, 0.0),
            material=mat_iron,
        ))

    for sy in (-1.0, 1.0):
        tag = "L" if sy < 0 else "R"
        _add_static(_add_crenel_merlon(
            f"rear_manifold_box_{tag}",
            center_xy=(-0.80, sy * 0.39),
            z_base=0.15,
            width=0.18,
            depth=0.24,
            body_h=0.25,
            cap_h=0.036,
            mat_body=mat_bronze,
            mat_cap=mat_iron,
        ))
        _add_static(_add_clean_pipe(
            f"rear_standpipe_{tag}",
            points=[
                (-0.80, sy * 0.39, 0.43),
                (-0.80, sy * 0.39, 0.72),
                (-0.69, sy * 0.39, 0.72),
            ],
            radius=0.030,
            sides=4,
            flange_ends=(False, True),
            mat_pipe=mat_brass,
            mat_flange=mat_iron,
        ))

    _add_static(_add_clean_pipe(
        "rear_crossover_pipe",
        points=[(-0.81, -0.28, 0.28), (-0.81, +0.28, 0.28)],
        radius=0.026,
        sides=4,
        flange_ends=(False, False),
        mat_pipe=mat_brass,
        mat_flange=mat_iron,
    ))

    # --------------------------------------------------------------------------
    # 4. WEATHERED OAK MAENGHWAYU BARRELS & ENLARGED +/-35° RECIPROCATING PUMPS
    # --------------------------------------------------------------------------
    for sy, side_lbl in ((-1.0, "L"), (+1.0, "R")):
        for sx, b_lbl in ((-1.0, "A"), (+1.0, "B")):
            bx = sx * 0.36
            by = sy * 0.80
            _add_static(_add_hooped_maenghwayu_barrel(
                f"oil_barrel_{side_lbl}_{b_lbl}",
                center_xy=(bx, by),
                base_z=0.14,
                radius=0.140,
                height=0.50,
                sides=6,
                mat_wood=mat_wood,
                mat_iron=mat_iron,
                mat_brass=mat_brass,
            ))
            _add_static(_add_clean_pipe(
                f"barrel_top_pipe_{side_lbl}_{b_lbl}",
                points=[
                    (bx, by, 0.64),
                    (bx, by, 0.81),
                    (bx * 0.78, sy * 0.68, 0.81),
                ],
                radius=0.028,
                sides=4,
                flange_ends=(False, True),
                mat_pipe=mat_brass,
                mat_flange=mat_iron,
            ))

        _add_static(_add_pressure_gauge(
            f"pressure_gauge_{side_lbl}",
            pos=(0.0, sy * 0.695, 0.88),
            facing_y_sign=sy,
            mat_brass=mat_brass,
            mat_dial=mat_dial,
            mat_iron=mat_iron,
        ))

        pump_y = sy * 0.825
        _add_static(_add_cyl_fast(
            f"pump_cylinder_{side_lbl}",
            r_bottom=0.088,
            r_top=0.084,
            height=0.38,
            segs=6,
            center=(0.0, pump_y, 0.33),
            cap_bottom=False,
            cap_top=True,
            material=mat_brass,
        ))
        _add_static(_add_cyl_fast(
            f"pump_gland_{side_lbl}",
            r_bottom=0.102,
            r_top=0.102,
            height=0.052,
            segs=6,
            center=(0.0, pump_y, 0.52),
            cap_bottom=False,
            cap_top=True,
            material=mat_iron,
        ))
        _add_static(_add_clean_pipe(
            f"pump_manifold_{side_lbl}",
            points=[(-0.23, pump_y, 0.26), (+0.23, pump_y, 0.26)],
            radius=0.026,
            sides=4,
            flange_ends=(False, False),
            mat_pipe=mat_brass,
            mat_flange=mat_iron,
        ))
        _add_static(_add_box_fast(
            f"pump_fulcrum_post_{side_lbl}",
            size=(0.075, 0.22, 0.14),
            center=(-0.20, sy * 0.78, 0.69),
            cap_bottom=False,
            material=mat_iron,
        ))

        plunger_bone = f"PumpPlunger_{side_lbl}"
        _add_rigged(_add_cyl_fast(
            f"pump_piston_rod_{side_lbl}",
            r_bottom=0.034,
            r_top=0.034,
            height=0.34,
            segs=5,
            center=(0.0, pump_y, 0.58),
            cap_bottom=False,
            cap_top=False,
            material=mat_steel,
        ), plunger_bone)
        _add_rigged(_add_box_fast(
            f"pump_piston_clevis_{side_lbl}",
            size=(0.088, 0.088, 0.072),
            center=(0.0, pump_y, 0.72),
            cap_bottom=False,
            material=mat_brass,
        ), plunger_bone)

        arm_bone = f"PumpArm_{side_lbl}"
        arm_y = sy * 0.885
        _add_rigged(_add_box_fast(
            f"pump_lever_beam_{side_lbl}",
            size=(0.78, 0.058, 0.076),
            center=(+0.11, arm_y, 0.72),
            material=mat_brass,
        ), arm_bone)
        _add_rigged(_add_cyl_fast(
            f"pump_pivot_hub_{side_lbl}",
            r_bottom=0.064,
            r_top=0.064,
            height=0.088,
            segs=5,
            center=(-0.20, arm_y, 0.72),
            rot_deg=(90.0, 0.0, 0.0),
            cap_bottom=True,
            cap_top=True,
            material=mat_iron,
        ), arm_bone)
        _add_rigged(_add_cyl_fast(
            f"pump_handle_weight_{side_lbl}",
            r_bottom=0.088,
            r_top=0.078,
            height=0.135,
            segs=6,
            center=(+0.46, arm_y, 0.72),
            rot_deg=(90.0, 0.0, 0.0),
            cap_bottom=True,
            cap_top=True,
            material=mat_crimson,
        ), arm_bone)

    # --------------------------------------------------------------------------
    # 5. UPPER ROTATING TURRET CARRIAGE (`TurretYaw`) & FLEXING REAR HOSES (`RearHoseFlex`)
    # --------------------------------------------------------------------------
    _add_static(_add_cyl_fast(
        "turret_raceway_ring",
        r_bottom=0.55,
        r_top=0.53,
        height=0.045,
        segs=8,
        center=(0.0, 0.0, 1.18),
        cap_bottom=False,
        cap_top=True,
        material=mat_iron,
    ))

    _add_rigged(_add_cyl_fast(
        "turret_rotating_platter",
        r_bottom=0.50,
        r_top=0.47,
        height=0.075,
        segs=8,
        center=(0.0, 0.0, 1.235),
        cap_bottom=False,
        cap_top=True,
        material=mat_bronze,
    ), "TurretYaw")
    _add_rigged(_add_cyl_fast(
        "turret_upper_collar",
        r_bottom=0.43,
        r_top=0.41,
        height=0.045,
        segs=8,
        center=(0.0, 0.0, 1.285),
        cap_bottom=False,
        cap_top=True,
        material=mat_iron,
    ), "TurretYaw")

    for sy in (-1.0, 1.0):
        tag = "L" if sy < 0 else "R"
        yc_cheek = sy * 0.35
        _add_rigged(_add_box_fast(
            f"carriage_sill_{tag}",
            size=(0.66, 0.085, 0.085),
            center=(-0.02, yc_cheek, 1.335),
            cap_bottom=False,
            material=mat_carriage_wood,
        ), "TurretYaw")
        _add_rigged(_add_box_fast(
            f"carriage_front_strut_{tag}",
            size=(0.115, 0.080, 0.44),
            center=(+0.12, yc_cheek, 1.515),
            rot_deg=(0.0, -21.0, 0.0),
            material=mat_carriage_wood,
        ), "TurretYaw")
        _add_rigged(_add_box_fast(
            f"carriage_rear_strut_{tag}",
            size=(0.115, 0.080, 0.46),
            center=(-0.16, yc_cheek, 1.515),
            rot_deg=(0.0, +24.0, 0.0),
            material=mat_carriage_wood,
        ), "TurretYaw")
        _add_rigged(_add_box_fast(
            f"carriage_trunnion_cap_{tag}",
            size=(0.19, 0.10, 0.095),
            center=(-0.02, yc_cheek, 1.70),
            cap_bottom=False,
            material=mat_iron,
        ), "TurretYaw")

    _add_rigged(_add_box_fast(
        "carriage_front_transom",
        size=(0.10, 0.64, 0.085),
        center=(+0.18, 0.0, 1.36),
        cap_bottom=False,
        material=mat_carriage_wood,
    ), "TurretYaw")
    _add_rigged(_add_box_fast(
        "carriage_rear_transom",
        size=(0.12, 0.64, 0.095),
        center=(-0.24, 0.0, 1.37),
        cap_bottom=False,
        material=mat_carriage_wood,
    ), "TurretYaw")

    # Rear curved brass fuel hoses rigged to `RearHoseFlex` so they flex backward on Frame 04 recoil!
    for sy in (-1.0, 1.0):
        tag = "L" if sy < 0 else "R"
        _add_rigged(_add_clean_pipe(
            f"turret_fuel_hose_{tag}",
            points=[
                (-0.34, sy * 0.19, 1.29),
                (-0.56, sy * 0.22, 1.48),
                (-0.49, sy * 0.22, 1.69),
            ],
            radius=0.025,
            sides=5,
            flange_ends=(True, True),
            mat_pipe=mat_brass,
            mat_flange=mat_iron,
        ), "RearHoseFlex")

    # --------------------------------------------------------------------------
    # 6. TWIN SUSPENDED WROUGHT-IRON CAGE IGNITION BRAZIERS (`점화 화로` -> `BrazierSwing`)
    #    Suspended directly beneath & slightly forward of BOTH dragon chins (`x = +0.54, y = +-0.22`)
    #    so they read unmistakably in ALL 4 turntable views and ALL 4 operating frames!
    # --------------------------------------------------------------------------
    barrel_z = 1.785
    barrel_y_sep = 0.22
    braz_x = 0.54

    # Transverse iron suspension bracket beam cantilevered forward under the twin dragon necks
    _add_rigged(_add_box_fast(
        "brazier_forward_boom_L",
        size=(0.38, 0.042, 0.038),
        center=(+0.34, -barrel_y_sep, 1.625),
        rot_deg=(0.0, -4.0, 0.0),
        material=mat_iron,
    ), "CannonPitch")
    _add_rigged(_add_box_fast(
        "brazier_forward_boom_R",
        size=(0.38, 0.042, 0.038),
        center=(+0.34, +barrel_y_sep, 1.625),
        rot_deg=(0.0, -4.0, 0.0),
        material=mat_iron,
    ), "CannonPitch")
    _add_rigged(_add_box_fast(
        "brazier_cross_yoke",
        size=(0.040, 0.54, 0.036),
        center=(braz_x, 0.0, 1.615),
        material=mat_iron,
    ), "CannonPitch")

    for sy, b_tag in ((-1.0, "L"), (+1.0, "R")):
        by_c = sy * barrel_y_sep
        for ch_s in (-1.0, 1.0):
            _add_rigged(_add_prism3_fast(
                f"brazier_chain_{b_tag}_{int(ch_s)}",
                radius=0.014,
                length=0.145,
                center=(braz_x, by_c + ch_s * 0.068, 1.545),
                rot_deg=(ch_s * 11.0, 0.0, 0.0),
                material=mat_iron,
            ), "BrazierSwing")

        _add_rigged(_add_cyl_fast(
            f"brazier_bowl_{b_tag}",
            r_bottom=0.066,
            r_top=0.116,
            height=0.062,
            segs=6,
            center=(braz_x, by_c, 1.385),
            cap_bottom=True,
            cap_top=False,
            material=mat_iron,
        ), "BrazierSwing")
        _add_rigged(_add_cyl_fast(
            f"brazier_top_ring_{b_tag}",
            r_bottom=0.118,
            r_top=0.122,
            height=0.024,
            segs=6,
            center=(braz_x, by_c, 1.482),
            cap_bottom=False,
            cap_top=True,
            material=mat_iron,
        ), "BrazierSwing")

        _add_rigged(_add_cyl_fast(
            f"brazier_ember_core_{b_tag}",
            r_bottom=0.096,
            r_top=0.076,
            height=0.084,
            segs=5,
            center=(braz_x, by_c, 1.440),
            cap_bottom=False,
            cap_top=True,
            material=mat_ember,
        ), "BrazierSwing")
        _add_rigged(_add_cyl_fast(
            f"brazier_flame_tip_{b_tag}",
            r_bottom=0.056,
            r_top=0.014,
            height=0.072,
            segs=5,
            center=(braz_x, by_c, 1.495),
            cap_bottom=False,
            cap_top=False,
            material=mat_fire_yellow,
        ), "BrazierSwing")

        for r_k in range(4):
            ang = (2.0 * math.pi * r_k) / 4.0 + 0.40
            _add_rigged(_add_prism3_fast(
                f"brazier_rib_{b_tag}_{r_k}",
                radius=0.014,
                length=0.084,
                center=(braz_x + 0.108 * math.cos(ang), by_c + 0.108 * math.sin(ang), 1.440),
                material=mat_iron,
            ), "BrazierSwing")

    # --------------------------------------------------------------------------
    # 7. TWIN CAST GOLDEN-BRONZE DRAGON CANNONS & MULTI-STAGE FIRE/VENT VFX
    # --------------------------------------------------------------------------
    _add_rigged(_add_cyl_fast(
        "trunnion_cross_axle",
        r_bottom=0.045,
        r_top=0.045,
        height=0.80,
        segs=6,
        center=(-0.02, 0.0, 1.705),
        rot_deg=(90.0, 0.0, 0.0),
        cap_bottom=True,
        cap_top=True,
        material=mat_iron,
    ), "CannonPitch")
    _add_rigged(_add_box_fast(
        "cradle_recoil_slide_bed",
        size=(0.48, 0.56, 0.060),
        center=(-0.03, 0.0, 1.675),
        cap_bottom=False,
        material=mat_iron,
    ), "CannonPitch")
    _add_rigged(_add_box_fast(
        "cradle_guide_yoke",
        size=(0.16, 0.68, 0.095),
        center=(-0.02, 0.0, barrel_z - 0.02),
        cap_bottom=False,
        material=mat_iron,
    ), "CannonPitch")

    _add_rigged(_add_box_fast(
        "twin_barrel_front_strap",
        size=(0.095, 0.62, 0.070),
        center=(+0.16, 0.0, barrel_z),
        material=mat_brass,
    ), "BarrelsRecoil")

    for sy, tag in ((-1.0, "L"), (+1.0, "R")):
        by_b = sy * barrel_y_sep
        _add_rigged(_add_bronze_dragon_cannon(
            f"dragon_cannon_{tag}",
            y_offset=by_b,
            z_center=barrel_z,
            mat_bronze=mat_bronze,
            mat_brass_band=mat_brass,
            mat_bore_dark=mat_recess,
            mat_chin_warm=mat_chin_warm,
        ), "BarrelsRecoil")

        # Per-bore Pressurized Maenghwayu Oil-Fire Stream (`FlameJet_L/R`) anchored deep inside dark bore!
        _add_rigged(_add_pressurized_maenghwayu_stream(
            f"maenghwayu_stream_{tag}",
            bore_origin=(+0.49, by_b, barrel_z),
            y_flare_sign=sy,
            mat_crimson_outer=mat_fire_crimson,
            mat_orange_mid=mat_fire_orange,
            mat_yellow_core=mat_fire_yellow,
        ), f"FlameJet_{tag}")

        # Frame 04 clean curled Muzzle Lick Flame (`MuzzleLick_L/R`, hidden inside barrel in Rest pose!)
        _add_rigged(_add_curled_muzzle_lick(
            f"muzzle_lick_{tag}",
            hide_origin=(+0.34, by_b, barrel_z),
            mat_orange=mat_fire_orange,
            mat_gold=mat_fire_yellow,
        ), f"MuzzleLick_{tag}")

        # Frame 04 soft grey-white Rear Breech Vent Puff (`VentSmoke_L/R`, hidden inside breech in Rest pose!)
        _add_rigged(_add_rear_vent_smoke_puff(
            f"vent_smoke_{tag}",
            hide_origin=(-0.36, by_b, barrel_z),
            mat_smoke=mat_vent_smoke,
        ), f"VentSmoke_{tag}")

    # --------------------------------------------------------------------------
    # 8. MERGE, ASSERT ZERO-DECIMATE (< 2500 RAW TRIS), & GROUND
    # --------------------------------------------------------------------------
    raw_tris = _count_raw_tris(parts)
    print(f"RAW_TRIS_BEFORE_JOIN:{raw_tris}/{max_tris}")
    if raw_tris > max_tris:
        raise RuntimeError(
            f"Raw triangle count {raw_tris} exceeds {max_tris}! Must stay <= {max_tris} so Decimate never runs."
        )

    tower_mesh = C.join_and_ground_meshes(
        parts,
        name="FlameTowerMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    # --------------------------------------------------------------------------
    # 9. MECHANICAL & VFX ARMATURE RIGGING (16 STRICTLY VERTICAL +Z BONES)
    #    Universal bone local axes when head->tail is (0, 0, +L) with roll=0:
    #      local X = World +X  |  local Y = World +Z (yaw/vertical)  |  local Z = World -Y (pitch)
    # --------------------------------------------------------------------------
    bone_defs: List[C.BoneDef] = [
        ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.30), None, False),
        ("TurretYaw", (0.0, 0.0, 1.18), (0.0, 0.0, 1.48), "Root", False),
        ("RearHoseFlex", (-0.34, 0.0, 1.29), (-0.34, 0.0, 1.49), "TurretYaw", False),
        ("CannonPitch", (-0.02, 0.0, 1.705), (-0.02, 0.0, 1.955), "TurretYaw", False),
        ("BrazierSwing", (+0.54, 0.0, 1.615), (+0.54, 0.0, 1.815), "CannonPitch", False),
        ("BarrelsRecoil", (-0.02, 0.0, 1.785), (-0.02, 0.0, 2.035), "CannonPitch", False),
        ("FlameJet_L", (+0.49, -barrel_y_sep, barrel_z), (+0.49, -barrel_y_sep, barrel_z + 0.20), "BarrelsRecoil", False),
        ("FlameJet_R", (+0.49, +barrel_y_sep, barrel_z), (+0.49, +barrel_y_sep, barrel_z + 0.20), "BarrelsRecoil", False),
        ("MuzzleLick_L", (+0.34, -barrel_y_sep, barrel_z), (+0.34, -barrel_y_sep, barrel_z + 0.18), "BarrelsRecoil", False),
        ("MuzzleLick_R", (+0.34, +barrel_y_sep, barrel_z), (+0.34, +barrel_y_sep, barrel_z + 0.18), "BarrelsRecoil", False),
        ("VentSmoke_L", (-0.36, -barrel_y_sep, barrel_z), (-0.36, -barrel_y_sep, barrel_z + 0.18), "BarrelsRecoil", False),
        ("VentSmoke_R", (-0.36, +barrel_y_sep, barrel_z), (-0.36, +barrel_y_sep, barrel_z + 0.18), "BarrelsRecoil", False),
        ("PumpArm_L", (-0.20, -0.885, 0.72), (-0.20, -0.885, 0.94), "Root", False),
        ("PumpPlunger_L", (0.0, -0.825, 0.58), (0.0, -0.825, 0.80), "Root", False),
        ("PumpArm_R", (-0.20, +0.885, 0.72), (-0.20, +0.885, 0.94), "Root", False),
        ("PumpPlunger_R", (0.0, +0.825, 0.58), (0.0, +0.825, 0.80), "Root", False),
    ]
    arm_obj = C.create_armature("FlameTowerRig", bone_defs)
    C.skin_mesh_to_armature(tower_mesh, arm_obj)

    # --------------------------------------------------------------------------
    # 10. NLA ANIMATION CLIPS: `Idle`, `Operate`, `Attack`
    # --------------------------------------------------------------------------
    hidden_vfx_idle = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (13, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
    ]
    C.register_nla_clip(arm_obj, "Idle", 24, {
        "TurretYaw": [
            (1, (0.0, -16.0, 0.0)),
            (13, (0.0, +16.0, 0.0)),
            (24, (0.0, -16.0, 0.0)),
        ],
        "CannonPitch": [
            (1, (0.0, 0.0, +1.5)),
            (13, (0.0, 0.0, -3.5)),
            (24, (0.0, 0.0, +1.5)),
        ],
        "RearHoseFlex": [
            (1, (0.0, 0.0, +2.0)),
            (13, (0.0, 0.0, -3.0)),
            (24, (0.0, 0.0, +2.0)),
        ],
        "BrazierSwing": [
            (1, (-6.0, 0.0, -4.0)),
            (13, (+6.0, 0.0, +5.0)),
            (24, (-6.0, 0.0, -4.0)),
        ],
        "PumpArm_L": [
            (1, (0.0, 0.0, +18.0)),
            (13, (0.0, 0.0, -18.0)),
            (24, (0.0, 0.0, +18.0)),
        ],
        "PumpPlunger_L": [
            (1, (0.0, 0.0, 0.0), (0.0, +0.062, 0.0)),
            (13, (0.0, 0.0, 0.0), (0.0, -0.062, 0.0)),
            (24, (0.0, 0.0, 0.0), (0.0, +0.062, 0.0)),
        ],
        "PumpArm_R": [
            (1, (0.0, 0.0, -18.0)),
            (13, (0.0, 0.0, +18.0)),
            (24, (0.0, 0.0, -18.0)),
        ],
        "PumpPlunger_R": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.062, 0.0)),
            (13, (0.0, 0.0, 0.0), (0.0, +0.062, 0.0)),
            (24, (0.0, 0.0, 0.0), (0.0, -0.062, 0.0)),
        ],
        "FlameJet_L": hidden_vfx_idle,
        "FlameJet_R": hidden_vfx_idle,
        "MuzzleLick_L": hidden_vfx_idle,
        "MuzzleLick_R": hidden_vfx_idle,
        "VentSmoke_L": hidden_vfx_idle,
        "VentSmoke_R": hidden_vfx_idle,
    })

    # Operate (25 frames; sampled at frames 1, 7, 13, 19):
    #   f=1  (FRAME 01): Turret slewed -30°, PumpArm_L HIGH (+35° up-stroke), clean open jaws + glowing braziers
    #   f=7  (FRAME 02): Turret slewed +35°, PumpArm_L DOWN (-35° down-stroke), valves open & pressurize
    #   f=13 (FRAME 03): 1.32m 3-layer Maenghwayu oil-fire stream anchored inside open bores (0.000m air gap!),
    #                    aimed forward-downward (-9.5° pitch), PumpArm_L HIGH (+35° up-stroke)
    #   f=19 (FRAME 04): Strong -0.22m axial barrel recoil + controlled +5.5° upward muzzle kick + RearHoseFlex
    #                    + clean curled front MuzzleLick_L/R + soft grey-white rear VentSmoke_L/R puffs + PumpArm_L DOWN (-35°)
    flame_jet_kfs_L = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.16, 0.20, 0.20)),
        (7, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.25, 0.30, 0.30)),
        (10, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.30, 0.35, 0.35)),
        (13, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (13.4, 4.25, 4.00)),
        (15, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (10.2, 3.40, 3.20)),
        (17, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.18, 0.22, 0.22)),
        (19, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.16, 0.20, 0.20)),
        (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.16, 0.20, 0.20)),
    ]
    flame_jet_kfs_R = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.16, 0.20, 0.20)),
        (7, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.25, 0.30, 0.30)),
        (10, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.30, 0.35, 0.35)),
        (13, (22.0, 0.0, 0.0), (0.0, 0.0, 0.0), (13.0, 4.15, 4.10)),
        (15, (18.0, 0.0, 0.0), (0.0, 0.0, 0.0), (9.80, 3.30, 3.25)),
        (17, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.18, 0.22, 0.22)),
        (19, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.16, 0.20, 0.20)),
        (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.16, 0.20, 0.20)),
    ]
    # Moves strictly out to x = +0.34 + 0.37 = +0.71 (front bore opening, well ahead of horns/head!) on Frame 19
    muzzle_lick_kfs = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (17, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (19, (0.0, 0.0, +12.0), (+0.37, -0.01, 0.0), (3.10, 3.20, 2.90)),
        (22, (0.0, 0.0, +16.0), (+0.38, +0.02, 0.0), (1.40, 1.60, 1.40)),
        (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
    ]
    # Rises cleanly above rear breech valves (`loc.y` = World +Z = +0.30m -> z = 2.085m) on Frame 19
    vent_smoke_kfs = [
        (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (17, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (19, (0.0, 0.0, 0.0), (-0.08, +0.30, 0.0), (2.75, 2.95, 2.75)),
        (22, (0.0, 0.0, 0.0), (-0.12, +0.42, 0.0), (1.80, 2.10, 1.80)),
        (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
        (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.20, 0.20, 0.20)),
    ]

    operate_kfs = {
        "TurretYaw": [
            (1, (0.0, -30.0, 0.0)),
            (7, (0.0, +35.0, 0.0)),
            (13, (0.0, +9.0, 0.0)),
            (19, (0.0, +4.0, 0.0)),
            (25, (0.0, -30.0, 0.0)),
        ],
        "CannonPitch": [
            (1, (0.0, 0.0, +2.0)),
            (7, (0.0, 0.0, -7.0)),
            (13, (0.0, 0.0, -9.5)),
            (19, (0.0, 0.0, +5.5)),
            (25, (0.0, 0.0, +2.0)),
        ],
        "BarrelsRecoil": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            (7, (0.0, 0.0, 0.0), (+0.02, 0.0, 0.0)),
            (13, (0.0, 0.0, 0.0), (-0.04, 0.0, 0.0)),
            (19, (0.0, 0.0, 0.0), (-0.22, 0.0, 0.0)),
            (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ],
        "RearHoseFlex": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            (7, (0.0, 0.0, +4.0), (+0.01, 0.0, 0.0)),
            (13, (0.0, 0.0, -4.0), (-0.02, 0.0, 0.0)),
            (19, (0.0, 0.0, -18.0), (-0.09, -0.02, 0.0)),
            (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ],
        "BrazierSwing": [
            (1, (-10.0, 0.0, -6.0)),
            (7, (+12.0, 0.0, +12.0)),
            (13, (-4.0, 0.0, +8.0)),
            (19, (-8.0, 0.0, -18.0)),
            (25, (-10.0, 0.0, -6.0)),
        ],
        "FlameJet_L": flame_jet_kfs_L,
        "FlameJet_R": flame_jet_kfs_R,
        "MuzzleLick_L": muzzle_lick_kfs,
        "MuzzleLick_R": muzzle_lick_kfs,
        "VentSmoke_L": vent_smoke_kfs,
        "VentSmoke_R": vent_smoke_kfs,
        "PumpArm_L": [
            (1, (0.0, 0.0, +35.0)),
            (7, (0.0, 0.0, -35.0)),
            (13, (0.0, 0.0, +35.0)),
            (19, (0.0, 0.0, -35.0)),
            (25, (0.0, 0.0, +35.0)),
        ],
        "PumpPlunger_L": [
            (1, (0.0, 0.0, 0.0), (0.0, +0.115, 0.0)),
            (7, (0.0, 0.0, 0.0), (0.0, -0.115, 0.0)),
            (13, (0.0, 0.0, 0.0), (0.0, +0.115, 0.0)),
            (19, (0.0, 0.0, 0.0), (0.0, -0.115, 0.0)),
            (25, (0.0, 0.0, 0.0), (0.0, +0.115, 0.0)),
        ],
        "PumpArm_R": [
            (1, (0.0, 0.0, -35.0)),
            (7, (0.0, 0.0, +35.0)),
            (13, (0.0, 0.0, -35.0)),
            (19, (0.0, 0.0, +35.0)),
            (25, (0.0, 0.0, -35.0)),
        ],
        "PumpPlunger_R": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.115, 0.0)),
            (7, (0.0, 0.0, 0.0), (0.0, +0.115, 0.0)),
            (13, (0.0, 0.0, 0.0), (0.0, -0.115, 0.0)),
            (19, (0.0, 0.0, 0.0), (0.0, +0.115, 0.0)),
            (25, (0.0, 0.0, 0.0), (0.0, -0.115, 0.0)),
        ],
    }

    C.register_nla_clip(arm_obj, "Operate", 25, operate_kfs)
    C.register_nla_clip(arm_obj, "Attack", 25, operate_kfs)

    # --------------------------------------------------------------------------
    # 11. RENDER CONTACT SHEET & EXPORT / VERIFY BINARY .GLB
    # --------------------------------------------------------------------------
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, tower_mesh],
            title="JOSEON MAENGHWAYU FLAME BASTION (FLAME_TOWER) - 2X2 DEFENSE TOWER",
            subtitle="IMJIN WAR 1592 / GRANITE & HEUKJEONDOL BASTION / TWIN BRONZE DRAGON HWATONG",
            mode="operating_building",
            arm_obj=arm_obj,
            anim_frames=[
                ("FRAME 01: SLEW -30° & AIM", "Operate", 1),
                ("FRAME 02: SLEW +35° & PUMP", "Operate", 7),
                ("FRAME 03: MAENGHWAYU FLAME JET", "Operate", 13),
                ("FRAME 04: BARREL RECOIL & VENT", "Operate", 19),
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


def _parse_cli_and_run() -> None:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    out_glb = ""
    out_sheet = ""
    for i, tok in enumerate(extra):
        if tok == "--out-glb" and i + 1 < len(extra):
            out_glb = extra[i + 1]
        elif tok == "--out-sheet" and i + 1 < len(extra):
            out_sheet = extra[i + 1]

    if not out_glb:
        out_glb = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "flame_tower_round_2.glb")
    if not out_sheet:
        out_sheet = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "flame_tower_round_2_compare.png")

    build_flame_tower(out_glb_path=out_glb, out_sheet_path=out_sheet)


if __name__ == "__main__":
    _parse_cli_and_run()
