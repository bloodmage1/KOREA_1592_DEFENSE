#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Dynasty 3D RTS Asset Builder: `pyro_mech` (Round 2)
조선 신기전·중갑 화통군 (Joseon Heavy Singijeon & Flame Trooper)

Round 2 Upgrades Addressing Independent Critic Feedback:
  1. Stocky Juggernaut Proportions & Wide Braced Stance: broadened shoulder span, deeper barrel
     chest, thicker armored thighs/greaves/vambraces, and wide-planted A-stance boots (`x = ±0.22m`).
  2. Authentic Joseon Heavy Armor (`두정갑 & 첨주 투구`): zero chest-box clipping, crisp faceted
     2-piece layered shoulder plates (`견갑`) with warm brass rim bands, split riveted side/front
     tasset flaps (`패갑`) revealing the warm ochre-brown `전포` under-tunic front & back, sculpted
     dark-iron demon facial mask (`안면 보호 면갑`), and thicker high-arcing black horsehair plume (`상모`).
  3. Signature Multi-Barrel Singijeon / Daehwatong Cannon: enlarged front circular brass heat-shield
     disc (`방열 방패판`, ~2.22x barrel-bundle diameter) clearly behind the 6-barrel cluster, bold top
     horizontal crossbar handle gripped by the left gauntlet, tightly routed hip-hugging copper fuel
     hose blended between `Chest` and `Cannon` (zero floating loop in `Die`), and animated `MuzzleFX`
     flame-jet / Singijeon volley burst cone climaxing in `ATTACK 2`.
  4. High-Contrast Eevee PBR Separation: balanced metallic/roughness so charcoal-iron plates retain
     3D diffuse-specular volume against gleaming warm brass trim and reddish-copper dorsal tanks.
  5. Heavy Armored Gait & Natural Collapse: grounded stomping `MOVE 1..4` cycle (heel contact ->
     deep knee-bend weight drop -> upright under-hip passing -> push-off high point, zero sprinter
     rear kick), clear `IDLE 1..2` torso/cannon sway, wide planted feet in `ATTACK 1..2`, and
     asymmetrical splayed-knee prone collapse in `DEATH 2`.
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
# CLEAN LOW-TRIANGLE SCULPTED BMESH HELPERS (ZERO DECIMATE NEEDED)
# ==============================================================================

def _smooth_all(obj: bpy.types.Object) -> bpy.types.Object:
    if obj and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def _make_tapered_box(
    name: str,
    size_bot: Tuple[float, float],
    size_top: Tuple[float, float],
    height: float,
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_bot: bool = True,
    cap_top: bool = True,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Clean 8-vert sculpted tapered block/plate/bar."""
    bm = bmesh.new()
    hbx, hby = 0.5 * float(size_bot[0]), 0.5 * float(size_bot[1])
    htx, hty = 0.5 * float(size_top[0]), 0.5 * float(size_top[1])
    hz = 0.5 * float(height)

    vb = [
        bm.verts.new((-hbx, -hby, -hz)),
        bm.verts.new((+hbx, -hby, -hz)),
        bm.verts.new((+hbx, +hby, -hz)),
        bm.verts.new((-hbx, +hby, -hz)),
    ]
    vt = [
        bm.verts.new((-htx, -hty, +hz)),
        bm.verts.new((+htx, -hty, +hz)),
        bm.verts.new((+htx, +hty, +hz)),
        bm.verts.new((-htx, -hty, +hz))[0] if False else bm.verts.new((-htx, +hty, +hz)),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((vb[i], vb[ni], vt[ni], vt[i]))
    if cap_bot:
        bm.faces.new(list(reversed(vb)))
    if cap_top:
        bm.faces.new(vt)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _make_profiled_tube(
    name: str,
    rings_spec: Sequence[Tuple[Tuple[float, float, float], float, float, int]],
    sides: int = 8,
    cap_start: bool = True,
    cap_end: bool = True,
    materials: Sequence[bpy.types.Material] = (),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    offset: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> bpy.types.Object:
    """Loft a multi-material 3D lathe/tube along local ring centers."""
    bm = bmesh.new()
    n_s = max(4, int(sides))
    loops: List[List[bmesh.types.BMVert]] = []
    mat_indices: List[int] = []

    for c_xyz, rx, ry, midx in rings_spec:
        cx, cy, cz = float(c_xyz[0]), float(c_xyz[1]), float(c_xyz[2])
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            row.append(bm.verts.new((cx + float(rx) * math.cos(ang), cy + float(ry) * math.sin(ang), cz)))
        loops.append(row)
        mat_indices.append(int(midx))

    for r_i in range(len(loops) - 1):
        m_i = mat_indices[r_i]
        for i in range(n_s):
            ni = (i + 1) % n_s
            f = bm.faces.new((loops[r_i][i], loops[r_i][ni], loops[r_i + 1][ni], loops[r_i + 1][i]))
            f.material_index = m_i

    if cap_start and len(loops) > 0:
        f0 = bm.faces.new(list(reversed(loops[0])))
        f0.material_index = mat_indices[0]
    if cap_end and len(loops) > 0:
        f1 = bm.faces.new(loops[-1])
        f1.material_index = mat_indices[-1]

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(offset)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=list(materials) if materials else None)
    return _smooth_all(obj) if smooth else obj


def _make_directed_limb(
    name: str,
    p0: Sequence[float],
    p1: Sequence[float],
    profile: Sequence[Tuple[float, float, int]],
    sides: int = 5,
    ellipticity: Tuple[float, float] = (1.0, 1.0),
    caps: Tuple[bool, bool] = (False, False),
    materials: Sequence[bpy.types.Material] = (),
) -> bpy.types.Object:
    """Build a thick anatomical/armored limb along p0 -> p1 with multi-material bands."""
    bm = bmesh.new()
    v0 = Vector((float(p0[0]), float(p0[1]), float(p0[2])))
    v1 = Vector((float(p1[0]), float(p1[1]), float(p1[2])))
    ax = v1 - v0
    length = max(1e-4, ax.length)
    w_dir = ax / length

    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    n_s = max(4, int(sides))
    ex, ey = float(ellipticity[0]), float(ellipticity[1])

    loops: List[List[bmesh.types.BMVert]] = []
    m_idxs: List[int] = []
    for t_val, rad, midx in profile:
        cpt = v0 + w_dir * (float(t_val) * length)
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            pt = cpt + u_dir * (float(rad) * ex * math.cos(ang)) + v_dir * (float(rad) * ey * math.sin(ang))
            row.append(bm.verts.new(pt))
        loops.append(row)
        m_idxs.append(int(midx))

    for ri in range(len(loops) - 1):
        mi = m_idxs[ri]
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((loops[ri][i], loops[ri][ni], loops[ri + 1][ni], loops[ri + 1][i])).material_index = mi

    if caps[0]:
        bm.faces.new(list(reversed(loops[0]))).material_index = m_idxs[0]
    if caps[1]:
        bm.faces.new(loops[-1]).material_index = m_idxs[-1]

    obj = C.create_mesh_obj(name, bm, material=list(materials) if materials else None)
    return _smooth_all(obj)


def _make_curved_armor_shell(
    name: str,
    radius_x: float,
    radius_y: float,
    arc_deg_start: float,
    arc_deg_end: float,
    local_z_bands: Sequence[Tuple[float, float, int]],
    arc_segs: int = 3,
    thick: float = 0.024,
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    materials: Sequence[bpy.types.Material] = (),
    smooth: bool = False,
) -> bpy.types.Object:
    """
    Create a crisp faceted or curved Joseon lamellar/brigandine armor plate (`견갑 / 패갑 / 드림`)
    with a turned-in bottom brass rim flange centered around local z=0 BEFORE rotation & translation.
    """
    bm = bmesh.new()
    n_a = max(2, int(arc_segs))
    a0 = math.radians(float(arc_deg_start))
    a1 = math.radians(float(arc_deg_end))

    outer_rows: List[List[bmesh.types.BMVert]] = []
    m_idxs: List[int] = []

    for z_off, sc, midx in local_z_bands:
        ro = []
        for i in range(n_a + 1):
            t = i / float(n_a)
            ang = a0 + (a1 - a0) * t
            ca, sa = math.cos(ang), math.sin(ang)
            xo = float(radius_x) * float(sc) * ca
            yo = float(radius_y) * float(sc) * sa
            ro.append(bm.verts.new((xo, yo, float(z_off))))
        outer_rows.append(ro)
        m_idxs.append(int(midx))

    n_r = len(outer_rows)
    for r_i in range(n_r - 1):
        mi = m_idxs[r_i]
        for i in range(n_a):
            f = bm.faces.new((outer_rows[r_i][i], outer_rows[r_i][i + 1], outer_rows[r_i + 1][i + 1], outer_rows[r_i + 1][i]))
            f.material_index = mi
            f.smooth = True

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=list(materials) if materials else None)
    return _smooth_all(obj) if smooth else obj


def _make_tube_along_points(
    name: str,
    pts: Sequence[Tuple[float, float, float]],
    radius: float,
    sides: int = 4,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Clean low-triangle 3D hose/pipe along polyline points."""
    bm = bmesh.new()
    v_pts = [Vector(p) for p in pts]
    n_s = max(4, int(sides))
    loops: List[List[bmesh.types.BMVert]] = []

    prev_u = Vector((1.0, 0.0, 0.0))
    for idx, pt in enumerate(v_pts):
        if idx == 0:
            tang = (v_pts[1] - v_pts[0]).normalized()
        elif idx == len(v_pts) - 1:
            tang = (v_pts[-1] - v_pts[-2]).normalized()
        else:
            tang = ((v_pts[idx + 1] - pt).normalized() + (pt - v_pts[idx - 1]).normalized()).normalized()
            if tang.length < 1e-4:
                tang = (v_pts[idx + 1] - v_pts[idx - 1]).normalized()

        u_vec = (prev_u - tang * prev_u.dot(tang))
        if u_vec.length < 1e-4:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            u_vec = ref.cross(tang)
        u_vec.normalize()
        v_vec = tang.cross(u_vec).normalized()
        prev_u = u_vec

        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            row.append(bm.verts.new(pt + u_vec * (radius * math.cos(ang)) + v_vec * (radius * math.sin(ang))))
        loops.append(row)

    for ri in range(len(loops) - 1):
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((loops[ri][i], loops[ri][ni], loops[ri + 1][ni], loops[ri + 1][i]))

    obj = C.create_mesh_obj(name, bm, material=material)
    return _smooth_all(obj)


# ==============================================================================
# JUGGERNAUT SKELETON & COORDINATE-SAFE POSE MATH
# ==============================================================================

def _build_pyro_skeleton() -> List[C.BoneDef]:
    """
    15 standard HUMANOID_15_BONES + `Cannon` + `MuzzleFX` + `Plume` (18 joints),
    built with stocky heavy-juggernaut shoulder breadth (`±0.285m`), wide planted
    combat A-stance legs (`hip ±0.155m -> knee ±0.195m -> ankle ±0.225m`), and
    exact two-handed Daehwatong cannon grip (left fist on top crossbar, right fist on rear grip).
    """
    bones = list(C.HUMANOID_15_BONES(scale_h=1.70, width_mult=1.32, hunch_deg=4.0))
    custom_overrides: Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float], Optional[str], bool]] = {
        "Root": ((0.0, 0.0, 0.0), (0.0, 0.0, 0.26), None, False),
        "Pelvis": ((0.0, 0.01, 0.81), (0.0, 0.00, 0.98), "Root", False),
        "Spine": ((0.0, 0.00, 0.98), (0.0, -0.02, 1.16), "Pelvis", True),
        "Chest": ((0.0, -0.02, 1.16), (0.0, -0.04, 1.39), "Spine", True),
        "Head": ((0.0, -0.04, 1.39), (0.0, -0.05, 1.66), "Chest", True),
        # Broad stocky Left Arm reaching across to grip the top horizontal crossbar handle (+0.03, -0.34, 0.99)
        "L_UpperArm": ((+0.285, -0.02, 1.32), (+0.345, -0.15, 1.05), "Chest", False),
        "L_ForeArm": ((+0.345, -0.15, 1.05), (+0.045, -0.34, 0.98), "L_UpperArm", True),
        "Weapon_L": ((+0.045, -0.34, 0.98), (+0.045, -0.48, 0.98), "L_ForeArm", True),
        # Broad stocky Right Arm bracing rear breech handle (-0.125, -0.18, 0.87)
        "R_UpperArm": ((-0.285, -0.01, 1.32), (-0.355, +0.02, 1.03), "Chest", False),
        "R_ForeArm": ((-0.355, +0.02, 1.03), (-0.125, -0.18, 0.87), "R_UpperArm", True),
        "Weapon_R": ((-0.125, -0.18, 0.87), (-0.125, -0.34, 0.87), "R_ForeArm", True),
        # Wide, grounded juggernaut A-stance legs with athletic knee bend
        "L_Thigh": ((+0.165, 0.01, 0.81), (+0.212, -0.04, 0.44), "Pelvis", False),
        "L_Calf": ((+0.212, -0.04, 0.44), (+0.242, +0.01, 0.08), "L_Thigh", True),
        "R_Thigh": ((-0.165, 0.01, 0.81), (-0.212, -0.04, 0.44), "Pelvis", False),
        "R_Calf": ((-0.198 if False else -0.212, -0.04, 0.44), (-0.242, +0.01, 0.08), "R_Thigh", True),
    }

    out_bones: List[C.BoneDef] = []
    for bname, h, t, par, conn in bones:
        if bname in custom_overrides:
            nh, nt, npar, nconn = custom_overrides[bname]
            out_bones.append((bname, nh, nt, npar, nconn))
        else:
            out_bones.append((bname, h, t, par, conn))

    # Multi-barrel Daehwatong cannon pivoted right at the rear breech / hose junction
    out_bones.append(("Cannon", (-0.015, -0.17, 0.855), (-0.015, -0.90, 0.845), "Chest", False))
    # Dynamic muzzle flame-jet / Singijeon rocket burst bone (scales dramatically during ATTACK 1..3!)
    out_bones.append(("MuzzleFX", (-0.015, -0.88, 0.845), (-0.015, -0.98, 0.845), "Cannon", False))
    # Dynamic high-arcing horsehair plume bone
    out_bones.append(("Plume", (0.0, -0.03, 1.70), (0.0, +0.24, 1.56), "Head", False))
    return out_bones


def _char_rot_deg(
    arm_obj: bpy.types.Object,
    bone_name: str,
    rx_deg: float = 0.0,
    ry_deg: float = 0.0,
    rz_deg: float = 0.0,
) -> Tuple[float, float, float]:
    bone = arm_obj.data.bones[bone_name]
    r_rest = bone.matrix_local.to_3x3()
    m_world = Euler(
        (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)),
        "XYZ",
    ).to_matrix()
    m_local = r_rest.inverted() @ m_world @ r_rest
    e_loc = m_local.to_euler("XYZ")
    return (math.degrees(e_loc.x), math.degrees(e_loc.y), math.degrees(e_loc.z))


def _char_loc(
    arm_obj: bpy.types.Object,
    bone_name: str,
    dx: float = 0.0,
    dy: float = 0.0,
    dz: float = 0.0,
) -> Tuple[float, float, float]:
    bone = arm_obj.data.bones[bone_name]
    r_rest = bone.matrix_local.to_3x3()
    v_loc = r_rest.inverted() @ Vector((float(dx), float(dy), float(dz)))
    return (float(v_loc.x), float(v_loc.y), float(v_loc.z))


# ==============================================================================
# HIGH-CONTRAST JOSEON EEVEE PBR MATERIALS
# ==============================================================================

def _build_materials() -> Dict[str, bpy.types.Material]:
    """
    Tuned specifically for BLENDER_EEVEE 3-Sun studio lighting against dark #1E1D1B world:
    moderated metallic on charcoal-iron plates preserves 3D diffuse-specular separation so
    armor never collapses into a dark monochrome mass, while warm brass & reddish-copper pop!
    """
    return {
        "gunmetal": C.custom_pbr_material(
            "mat_joseon_gunmetal",
            base_hex="#6D7684",
            metallic=0.46,
            roughness=0.43,
            noise_scale=22.0,
            color_var=0.18,
            rough_var=0.14,
            bump_strength=0.16,
            voronoi_mix=0.20,
        ),
        "dark_iron": C.custom_pbr_material(
            "mat_joseon_dark_iron",
            base_hex="#353A43",
            metallic=0.42,
            roughness=0.52,
            noise_scale=24.0,
            color_var=0.16,
            rough_var=0.14,
            bump_strength=0.18,
            voronoi_mix=0.22,
        ),
        "under_armor": C.custom_pbr_material(
            "mat_joseon_brigandine_cloth",
            base_hex="#464A54",
            metallic=0.08,
            roughness=0.78,
            noise_scale=26.0,
            color_var=0.16,
            rough_var=0.10,
            bump_strength=0.18,
            voronoi_mix=0.12,
        ),
        "brass": C.custom_pbr_material(
            "mat_joseon_bright_brass",
            base_hex="#EAB656",
            metallic=0.70,
            roughness=0.28,
            noise_scale=16.0,
            color_var=0.14,
            rough_var=0.10,
            bump_strength=0.08,
            voronoi_mix=0.10,
        ),
        "bronze": C.custom_pbr_material(
            "mat_joseon_daehwatong_bronze",
            base_hex="#B8874A",
            metallic=0.64,
            roughness=0.35,
            noise_scale=18.0,
            color_var=0.18,
            rough_var=0.12,
            bump_strength=0.12,
            voronoi_mix=0.16,
        ),
        "copper": C.custom_pbr_material(
            "mat_joseon_tank_copper",
            base_hex="#C86A3D",
            metallic=0.56,
            roughness=0.38,
            noise_scale=16.0,
            color_var=0.20,
            rough_var=0.14,
            bump_strength=0.14,
            voronoi_mix=0.18,
        ),
        "tunic": C.custom_pbr_material(
            "mat_joseon_ochre_coat",
            base_hex="#9E6F4B",
            metallic=0.0,
            roughness=0.84,
            noise_scale=24.0,
            color_var=0.18,
            rough_var=0.10,
            bump_strength=0.18,
            voronoi_mix=0.10,
        ),
        "leather": C.custom_pbr_material(
            "mat_joseon_heavy_leather",
            base_hex="#4E3626",
            metallic=0.03,
            roughness=0.56,
            noise_scale=20.0,
            color_var=0.16,
            rough_var=0.14,
            bump_strength=0.14,
            voronoi_mix=0.16,
        ),
        "plume": C.custom_pbr_material(
            "mat_joseon_horsehair",
            base_hex="#232022",
            metallic=0.05,
            roughness=0.62,
            noise_scale=30.0,
            color_var=0.14,
            rough_var=0.12,
            bump_strength=0.18,
            voronoi_mix=0.08,
        ),
        "gauge": C.custom_pbr_material(
            "mat_joseon_pressure_dial",
            base_hex="#F5EFE0",
            metallic=0.0,
            roughness=0.34,
            noise_scale=18.0,
            color_var=0.05,
            rough_var=0.08,
            bump_strength=0.02,
            voronoi_mix=0.04,
            emission_hex="#F5EFE0",
            emission_strength=0.40,
        ),
        "ember": C.custom_pbr_material(
            "mat_joseon_naphtha_fire",
            base_hex="#FF9E14",
            metallic=0.0,
            roughness=0.25,
            noise_scale=14.0,
            color_var=0.20,
            rough_var=0.10,
            bump_strength=0.04,
            voronoi_mix=0.24,
            emission_hex="#FF9210",
            emission_strength=2.6,
        ),
        "flame_core": C.custom_pbr_material(
            "mat_joseon_volley_core",
            base_hex="#FFE042",
            metallic=0.0,
            roughness=0.18,
            noise_scale=12.0,
            color_var=0.14,
            rough_var=0.08,
            bump_strength=0.02,
            voronoi_mix=0.18,
            emission_hex="#FFD836",
            emission_strength=3.5,
        ),
    }


# ==============================================================================
# SCULPTING SUB-ASSEMBLIES (STRICTLY <= 885 RAW TRIS, ZERO DECIMATE)
# ==============================================================================

def _build_head_helmet_plume(mats: Dict[str, bpy.types.Material]) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []
    hy = -0.045

    # 1. Sculpted Joseon Iron Facial Mask (`안면 보호 면갑`: distinct chin/cheek guard, dark visor band, & nose ridge!)
    mask = _make_profiled_tube(
        "head_demon_mask",
        rings_spec=[
            ((0.0, 0.0, 1.380), 0.092, 0.098, 1),  # solid lower iron chin & neck seal
            ((0.0, 0.0, 1.468), 0.118, 0.132, 0),  # sculpted gunmetal cheek & nose guard plate
            ((0.0, 0.0, 1.500), 0.110, 0.118, 0),  # dark recessed eye-slit visor band
            ((0.0, 0.0, 1.546), 0.116, 0.124, 1),  # upper brow tucked into helmet
        ],
        sides=6,
        cap_start=False,
        cap_end=False,
        materials=[mats["gunmetal"], mats["dark_iron"]],
        rot_deg=(0.0, 0.0, 30.0),
        offset=(0.0, hy - 0.014, 0.0),
    )
    C.tag_rigid_bone(mask, "Head")
    objs.append(mask)

    # Fierce glowing eye-slit quads flush on the mask visor recess
    bm_eyes = bmesh.new()
    for ex_s in (-1.0, +1.0):
        ev0 = bm_eyes.verts.new((ex_s * 0.018, hy - 0.132, 1.504))
        ev1 = bm_eyes.verts.new((ex_s * 0.062, hy - 0.106, 1.512))
        ev2 = bm_eyes.verts.new((ex_s * 0.062, hy - 0.106, 1.496))
        ev3 = bm_eyes.verts.new((ex_s * 0.018, hy - 0.132, 1.490))
        if ex_s > 0:
            bm_eyes.faces.new((ev0, ev1, ev2, ev3))
        else:
            bm_eyes.faces.new((ev1, ev0, ev3, ev2))
    eyes_obj = C.create_mesh_obj("head_eyes", bm_eyes, material=mats["flame_core"])
    C.tag_rigid_bone(eyes_obj, "Head")
    objs.append(eyes_obj)

    # 2. Joseon `첨주 투구` (Conical-Domed Steel Helmet with Brass Brow Band & Tall Finial Spike)
    helmet = _make_profiled_tube(
        "head_helmet_dome",
        rings_spec=[
            ((0.0, hy - 0.012, 1.536), 0.158, 0.172, 1),  # crisp brass brow rim above eyes
            ((0.0, hy - 0.004, 1.560), 0.144, 0.154, 0),  # lower charcoal-iron bowl
            ((0.0, hy + 0.003, 1.658), 0.104, 0.110, 0),  # conical-domed upper bowl
            ((0.0, hy + 0.006, 1.748), 0.016, 0.016, 1),  # tall `첨주` brass finial spike
        ],
        sides=8,
        cap_start=False,
        cap_end=True,
        materials=[mats["gunmetal"], mats["brass"]],
    )
    C.tag_rigid_bone(helmet, "Head")
    objs.append(helmet)

    # Flared riveted rear/side neck & cheek defense (`드림`)
    neck_guard = _make_curved_armor_shell(
        "head_neck_guard",
        radius_x=0.148,
        radius_y=0.154,
        arc_deg_start=-12.0,
        arc_deg_end=192.0,
        local_z_bands=[
            (-0.062, 1.22, 1),
            (+0.056, 0.96, 0),
        ],
        arc_segs=3,
        thick=0.018,
        center=(0.0, hy + 0.006, 1.480),
        materials=[mats["gunmetal"], mats["brass"]],
    )
    C.tag_rigid_bone(neck_guard, "Head")
    objs.append(neck_guard)

    crest = _make_tapered_box(
        "head_helmet_crest",
        size_bot=(0.022, 0.24),
        size_top=(0.012, 0.19),
        height=0.044,
        center=(0.0, hy - 0.005, 1.648),
        rot_deg=(-6.0, 0.0, 0.0),
        cap_bot=False,
        cap_top=True,
        material=mats["brass"],
    )
    C.tag_rigid_bone(crest, "Head")
    objs.append(crest)

    # 3. Thick, High-Arcing Black Horsehair Plume (`상모`, rising boldly to z=1.82m!)
    bm_p = bmesh.new()
    plume_pts = [
        (Vector((0.0, hy + 0.008, 1.735)), 0.030),
        (Vector((0.0, hy + 0.100, 1.820)), 0.068),
        (Vector((0.0, hy + 0.225, 1.700)), 0.056),
    ]
    p_loops: List[List[bmesh.types.BMVert]] = []
    n_ps = 4
    for idx, (pt, rad) in enumerate(plume_pts):
        if idx == 0:
            tang = (plume_pts[1][0] - plume_pts[0][0]).normalized()
        elif idx == len(plume_pts) - 1:
            tang = (plume_pts[-1][0] - plume_pts[-2][0]).normalized()
        else:
            tang = (plume_pts[idx + 1][0] - plume_pts[idx - 1][0]).normalized()
        u_v = Vector((1.0, 0.0, 0.0))
        v_v = tang.cross(u_v).normalized()
        row = []
        for i in range(n_ps):
            ang = (2.0 * math.pi * i) / float(n_ps)
            row.append(bm_p.verts.new(pt + u_v * (rad * 0.88 * math.cos(ang)) + v_v * (rad * math.sin(ang))))
        p_loops.append(row)

    for ri in range(len(p_loops) - 1):
        for i in range(n_ps):
            ni = (i + 1) % n_ps
            bm_p.faces.new((p_loops[ri][i], p_loops[ri][ni], p_loops[ri + 1][ni], p_loops[ri + 1][i]))
    tip_v = bm_p.verts.new(Vector((0.0, hy + 0.305, 1.535)))
    for i in range(n_ps):
        ni = (i + 1) % n_ps
        bm_p.faces.new((p_loops[-1][i], p_loops[-1][ni], tip_v))

    plume_obj = _smooth_all(C.create_mesh_obj("head_plume", bm_p, material=mats["plume"]))
    C.tag_rigid_bone(plume_obj, "Plume")
    objs.append(plume_obj)

    return objs


def _build_torso_and_coat(mats: Dict[str, bpy.types.Material]) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    # Broad Barrel-Chested `두정갑` Cuirass (ZERO intersecting chest boxes -> ZERO chest clipping!)
    torso = _make_profiled_tube(
        "body_torso_cuirass",
        rings_spec=[
            ((0.0, 0.005, 0.76), 0.205, 0.160, 3),   # thick lower hip base
            ((0.0, -0.005, 0.92), 0.236, 0.184, 1),  # wide brass-trimmed war belt (`전대`)
            ((0.0, -0.014, 1.01), 0.244, 0.192, 0),  # lower brigandine breastplate
            ((0.0, -0.026, 1.23), 0.282, 0.218, 0),  # massive juggernaut barrel chest
            ((0.0, -0.036, 1.35), 0.224, 0.170, 1),  # clean upper brass collar trim
            ((0.0, -0.042, 1.41), 0.138, 0.122, 2),  # dark leather neck seal
        ],
        sides=7,
        cap_start=False,
        cap_end=False,
        materials=[mats["gunmetal"], mats["brass"], mats["leather"], mats["tunic"]],
    )
    objs.append(torso)

    # Flush brass central brigandine sternum strip + brass belt buckle (zero top-shelf clipping)
    chest_rib = _make_tapered_box(
        "chest_brass_rib",
        size_bot=(0.038, 0.025),
        size_top=(0.042, 0.025),
        height=0.29,
        center=(0.0, -0.212, 1.18),
        rot_deg=(6.0, 0.0, 0.0),
        cap_bot=False,
        cap_top=False,
        material=mats["brass"],
    )
    C.tag_rigid_bone(chest_rib, "Chest")
    objs.append(chest_rib)

    # Wide, rich warm-brown `전포` cloth under-tunic aprons clearly visible front & back
    for side_name, y_pos, tilt_x in (("front", -0.148, -6.0), ("back", +0.155, +8.0)):
        apron = _make_tapered_box(
            f"coat_apron_{side_name}",
            size_bot=(0.30, 0.030),
            size_top=(0.23, 0.028),
            height=0.45,
            center=(0.0, y_pos, 0.67),
            rot_deg=(tilt_x, 0.0, 0.0),
            cap_bot=True,
            cap_top=False,
            material=mats["tunic"],
        )
        objs.append(apron)

    return objs


def _build_limbs_and_armor(
    bmap: Dict[str, Tuple[Vector, Vector]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    objs: List[bpy.types.Object] = []

    for prefix, x_sign in (("L", +1.0), ("R", -1.0)):
        ua_h, ua_t = bmap[f"{prefix}_UpperArm"]
        fa_h, fa_t = bmap[f"{prefix}_ForeArm"]
        th_h, th_t = bmap[f"{prefix}_Thigh"]
        ca_h, ca_t = bmap[f"{prefix}_Calf"]

        # 1. Stocky armored upper arm
        ua_obj = _make_directed_limb(
            f"{prefix}_upper_arm",
            ua_h,
            ua_t,
            profile=[
                (0.0, 0.090, 0),
                (1.0, 0.076, 1),
            ],
            sides=5,
            caps=(False, False),
            materials=[mats["under_armor"], mats["leather"]],
        )
        objs.append(ua_obj)

        # 2. Authentic 2-Piece Faceted Layered Joseon Shoulder Plates (`견갑`) with Warm Brass Rim Bands
        arc_s, arc_e = (-78.0, +78.0) if x_sign > 0 else (102.0, 258.0)

        # Lower wide-flaring `견갑` plate over upper arm
        p_low = 0.42 * ua_h + 0.58 * ua_t
        pauldron_low = _make_curved_armor_shell(
            f"{prefix}_pauldron_lower",
            radius_x=0.142,
            radius_y=0.148,
            arc_deg_start=arc_s,
            arc_deg_end=arc_e,
            local_z_bands=[
                (-0.075, 1.22, 1),  # bold warm brass lower rim band
                (-0.042, 1.15, 0),  # charcoal-iron plate
                (+0.055, 0.92, 0),
            ],
            arc_segs=3,
            thick=0.024,
            center=(p_low.x * 0.98, p_low.y, p_low.z + 0.02),
            rot_deg=(0.0, -16.0 * x_sign, 0.0),
            materials=[mats["gunmetal"], mats["brass"]],
            smooth=False,
        )
        C.tag_rigid_bone(pauldron_low, f"{prefix}_UpperArm")
        objs.append(pauldron_low)

        # Upper overlapping `견갑` cap plate with brass border & brass shoulder stud ridge
        pauldron_top = _make_curved_armor_shell(
            f"{prefix}_pauldron_upper",
            radius_x=0.148,
            radius_y=0.154,
            arc_deg_start=arc_s,
            arc_deg_end=arc_e,
            local_z_bands=[
                (-0.068, 1.20, 1),  # upper tier warm brass overhang rim
                (-0.036, 1.14, 0),  # upper charcoal-iron shoulder plate
                (+0.072, 0.72, 1),  # top brass collar band
            ],
            arc_segs=3,
            thick=0.024,
            center=(ua_h.x * 0.95, ua_h.y, ua_h.z - 0.01),
            rot_deg=(0.0, -12.0 * x_sign, 0.0),
            materials=[mats["gunmetal"], mats["brass"]],
            smooth=False,
        )
        C.tag_rigid_bone(pauldron_top, f"{prefix}_UpperArm")
        objs.append(pauldron_top)

        # 3. Heavy Vambrace + Brass Wrist Cuff + Iron Gauntlet Fist
        fa_ext = fa_t + (fa_t - fa_h).normalized() * 0.055
        fa_obj = _make_directed_limb(
            f"{prefix}_forearm_gauntlet",
            fa_h,
            fa_ext,
            profile=[
                (0.0, 0.088, 0),   # thick elbow vambrace
                (0.68, 0.078, 1),  # warm brass wrist band
                (1.0, 0.072, 2),   # clenched iron gauntlet fist
            ],
            sides=5,
            caps=(False, True),
            materials=[mats["gunmetal"], mats["brass"], mats["dark_iron"]],
        )
        C.tag_rigid_bone(fa_obj, f"{prefix}_ForeArm")
        objs.append(fa_obj)

        # 4. Thick Thigh + Split Riveted Side Tasset Flaps (`패갑`) leaving clear front/back gaps for brown tunic!
        th_obj = _make_directed_limb(
            f"{prefix}_thigh",
            th_h,
            th_t,
            profile=[
                (0.0, 0.122, 0),
                (1.0, 0.096, 1),
            ],
            sides=5,
            caps=(False, False),
            materials=[mats["under_armor"], mats["leather"]],
        )
        objs.append(th_obj)

        # Span 132° around outer hip/thigh so front & back open cleanly over the brown cloth under-tunic!
        t_arc_s, t_arc_e = (-66.0, +66.0) if x_sign > 0 else (114.0, 246.0)
        t_mid = 0.54 * th_h + 0.46 * th_t
        tasset = _make_curved_armor_shell(
            f"{prefix}_thigh_tasset",
            radius_x=0.146,
            radius_y=0.168,
            arc_deg_start=t_arc_s,
            arc_deg_end=t_arc_e,
            local_z_bands=[
                (-0.185, 1.24, 1),  # bold brass bottom border
                (-0.135, 1.18, 0),  # faceted charcoal-iron `패갑` plate
                (+0.185, 0.94, 0),  # waist overlap
            ],
            arc_segs=3,
            thick=0.024,
            center=(t_mid.x * 0.94, t_mid.y, t_mid.z + 0.03),
            rot_deg=(0.0, -10.0 * x_sign, 0.0),
            materials=[mats["gunmetal"], mats["brass"]],
            smooth=False,
        )
        C.tag_rigid_bone(tasset, f"{prefix}_Thigh")
        objs.append(tasset)

        # 5. Thick Juggernaut Shin Greave + Bold Brass Knee Cop + Wide Armored Combat Boot
        ca_obj = _make_directed_limb(
            f"{prefix}_calf_greave",
            ca_h,
            ca_t,
            profile=[
                (0.0, 0.106, 1),   # bold brass knee cop (`무릎 장식`)
                (0.24, 0.098, 0),  # thick charcoal-iron greave
                (1.0, 0.078, 1),   # brass ankle rim
            ],
            sides=5,
            caps=(False, False),
            materials=[mats["gunmetal"], mats["brass"]],
        )
        C.tag_rigid_bone(ca_obj, f"{prefix}_Calf")
        objs.append(ca_obj)

        bm_boot = bmesh.new()
        bx, by = ca_t.x, ca_t.y
        hw_heel, hw_mid, hw_toe = 0.068, 0.078, 0.056
        v_sole = [
            bm_boot.verts.new((-hw_heel, +0.070, 0.0)),
            bm_boot.verts.new((+hw_heel, +0.070, 0.0)),
            bm_boot.verts.new((+hw_mid, -0.055, 0.0)),
            bm_boot.verts.new((0.0, -0.190, 0.0)),
            bm_boot.verts.new((-hw_mid, -0.055, 0.0)),
        ]
        v_top = [
            bm_boot.verts.new((-hw_heel * 0.90, +0.058, 0.120)),
            bm_boot.verts.new((+hw_heel * 0.90, +0.058, 0.120)),
            bm_boot.verts.new((+hw_mid * 0.90, -0.050, 0.102)),
            bm_boot.verts.new((0.0, -0.172, 0.064)),
            bm_boot.verts.new((-hw_mid * 0.90, -0.050, 0.102)),
        ]
        for i in range(5):
            ni = (i + 1) % 5
            f_side = bm_boot.faces.new((v_sole[i], v_sole[ni], v_top[ni], v_top[i]))
            f_side.material_index = 1 if i in (2, 3) else 0
        bm_boot.faces.new(list(reversed(v_sole))).material_index = 0
        bm_boot.faces.new((v_top[4], v_top[2], v_top[3])).material_index = 1

        yaw_boot = Euler((0.0, 0.0, math.radians(-14.0 * x_sign)), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm_boot, matrix=Matrix.Translation((bx, by, 0.0)) @ yaw_boot, verts=list(bm_boot.verts))
        boot_obj = _smooth_all(C.create_mesh_obj(f"{prefix}_armored_boot", bm_boot, material=[mats["leather"], mats["gunmetal"]]))
        C.tag_rigid_bone(boot_obj, f"{prefix}_Calf")
        objs.append(boot_obj)

    return objs


def _build_twin_dorsal_tanks(mats: Dict[str, bpy.types.Material]) -> Tuple[List[bpy.types.Object], bpy.types.Object]:
    """
    Twin dorsal warm reddish-copper & polished-brass naphtha/gunpowder tanks (`쌍열 맹화유/화약 철통`),
    crisp round white pressure gauge dial, and compact hip-hugging copper fuel hose.
    Returns (rigid_chest_objs, flexible_hose_obj).
    """
    objs: List[bpy.types.Object] = []
    ty = +0.225

    for side_lbl, tx in (("R", -0.128), ("L", +0.128)):
        tank = _make_profiled_tube(
            f"pack_tank_{side_lbl}",
            rings_spec=[
                ((tx, ty, 0.90), 0.076, 0.076, 1),  # polished brass bottom dome
                ((tx, ty, 0.98), 0.112, 0.112, 0),  # warm reddish-copper body
                ((tx, ty, 1.20), 0.114, 0.114, 1),  # polished brass mid strap ring
                ((tx, ty, 1.26), 0.112, 0.112, 0),  # warm reddish-copper upper body
                ((tx, ty, 1.44), 0.098, 0.098, 1),  # polished brass top dome
                ((tx, ty, 1.53), 0.036, 0.036, 1),  # brass top valve crown
            ],
            sides=5,
            cap_start=False,
            cap_end=True,
            materials=[mats["copper"], mats["brass"]],
        )
        C.tag_rigid_bone(tank, "Chest")
        objs.append(tank)

    top_manifold = _make_tapered_box(
        "pack_top_manifold",
        size_bot=(0.28, 0.034),
        size_top=(0.28, 0.034),
        height=0.034,
        center=(0.0, ty, 1.525),
        cap_bot=False,
        cap_top=True,
        material=mats["brass"],
    )
    C.tag_rigid_bone(top_manifold, "Chest")
    objs.append(top_manifold)

    strap = _make_tapered_box(
        "pack_harness",
        size_bot=(0.49, 0.15),
        size_top=(0.49, 0.15),
        height=0.056,
        center=(0.0, +0.185, 1.21),
        cap_bot=False,
        cap_top=True,
        material=mats["dark_iron"],
    )
    C.tag_rigid_bone(strap, "Chest")
    objs.append(strap)

    # Pristine 8-sided Round White-Faced Pressure Gauge Dial on BACK (+Y) of Right tank (-X)
    gauge = _make_profiled_tube(
        "pack_pressure_gauge",
        rings_spec=[
            ((0.0, 0.0, 0.000), 0.068, 0.068, 0),
            ((0.0, 0.0, 0.034), 0.056, 0.056, 1),
        ],
        sides=8,
        cap_start=False,
        cap_end=True,
        materials=[mats["brass"], mats["gauge"]],
        rot_deg=(-90.0, 0.0, 0.0),
        offset=(-0.128, ty + 0.102, 1.21),
    )
    C.tag_rigid_bone(gauge, "Chest")
    objs.append(gauge)

    needle = _make_tapered_box(
        "pack_gauge_needle",
        size_bot=(0.015, 0.008),
        size_top=(0.005, 0.008),
        height=0.050,
        center=(-0.120, ty + 0.139, 1.216),
        rot_deg=(0.0, 34.0, 0.0),
        cap_bot=False,
        cap_top=False,
        material=mats["ember"],
    )
    C.tag_rigid_bone(needle, "Chest")
    objs.append(needle)

    # Continuous solid hip-hugging copper fuel hose emerging inside right tank bottom -> into gun receiver!
    hose_obj = _make_tube_along_points(
        "pack_fuel_hose",
        pts=[
            (-0.128, ty - 0.01, 0.96),
            (-0.195, +0.08, 0.875),
            (-0.188, -0.05, 0.858),
            (-0.075, -0.17, 0.855),
        ],
        radius=0.027,
        sides=4,
        material=mats["copper"],
    )
    return objs, hose_obj


def _build_singijeon_flame_cannon(mats: Dict[str, bpy.types.Material]) -> List[bpy.types.Object]:
    """
    Signature Multi-Barrel Bronze Daehwatong / Singijeon Launcher:
      - Heavy bronze breech + underslung copper primer pod
      - Prominent U-shaped top horizontal brass crossbar handle gripped by Left Hand (`Weapon_L`)
      - Giant ~2.22x diameter Circular Brass Heat-Reflection Shield (`전면 황동 방열 방패판`, r=0.255m)
        clearly behind the 6-barrel front cluster
      - 6 outer bronze barrels + brass clamp collars + recessed ember core
      - Animated `MuzzleFX` multi-fin flame-jet & Singijeon rocket spearhead burst cone!
    """
    objs: List[bpy.types.Object] = []
    cx, cz = -0.015, 0.850

    # 1. Rear Bronze Breech Receiver (y = -0.13 .. -0.42)
    breech = _make_profiled_tube(
        "cannon_breech",
        rings_spec=[
            ((0.0, 0.0, 0.00), 0.066, 0.066, 1),
            ((0.0, 0.0, 0.06), 0.092, 0.092, 0),
            ((0.0, 0.0, 0.28), 0.098, 0.098, 1),
        ],
        sides=6,
        cap_start=True,
        cap_end=False,
        materials=[mats["bronze"], mats["brass"]],
        rot_deg=(90.0, 0.0, 0.0),
        offset=(cx, -0.13, cz),
    )
    C.tag_rigid_bone(breech, "Cannon")
    objs.append(breech)

    fuel_pod = _make_profiled_tube(
        "cannon_fuel_pod",
        rings_spec=[
            ((0.0, 0.0, 0.00), 0.048, 0.048, 1),
            ((0.0, 0.0, 0.17), 0.048, 0.048, 0),
        ],
        sides=4,
        cap_start=True,
        cap_end=True,
        materials=[mats["copper"], mats["brass"]],
        rot_deg=(90.0, 0.0, 0.0),
        offset=(cx - 0.080, -0.21, cz - 0.060),
    )
    C.tag_rigid_bone(fuel_pod, "Cannon")
    objs.append(fuel_pod)

    # Right-hand rear trigger handle
    r_grip = _make_tapered_box(
        "cannon_right_grip",
        size_bot=(0.125, 0.038),
        size_top=(0.125, 0.038),
        height=0.042,
        center=(-0.095, -0.18, 0.870),
        rot_deg=(0.0, -16.0, 0.0),
        cap_bot=False,
        cap_top=False,
        material=mats["leather"],
    )
    C.tag_rigid_bone(r_grip, "Cannon")
    objs.append(r_grip)

    # Prominent Top Horizontal Crossbar Handle (U-bracket + wide brass grip bar at z=0.985 gripped by Left Hand!)
    l_bar = _make_tapered_box(
        "cannon_top_crossbar",
        size_bot=(0.23, 0.036),
        size_top=(0.23, 0.036),
        height=0.036,
        center=(+0.015, -0.34, 0.985),
        cap_bot=True,
        cap_top=True,
        material=mats["brass"],
    )
    C.tag_rigid_bone(l_bar, "Cannon")
    objs.append(l_bar)

    for px_off in (-0.075, +0.105):
        post = _make_tapered_box(
            f"cannon_crossbar_post_{'L' if px_off > 0 else 'R'}",
            size_bot=(0.028, 0.030),
            size_top=(0.028, 0.030),
            height=0.105,
            center=(px_off, -0.34, 0.925),
            cap_bot=False,
            cap_top=False,
            material=mats["dark_iron"],
        )
        C.tag_rigid_bone(post, "Cannon")
        objs.append(post)

    # 2. Enlarged ~2.22x Diameter Circular Brass Heat-Reflection Shield (`전면 황동 방열 방패판`, r=0.260m!)
    shield = _make_profiled_tube(
        "cannon_brass_heat_shield",
        rings_spec=[
            ((0.0, 0.0, 0.000), 0.258, 0.258, 0),
            ((0.0, 0.0, 0.052), 0.134, 0.134, 1),
        ],
        sides=8,
        cap_start=True,
        cap_end=True,
        materials=[mats["brass"], mats["bronze"]],
        rot_deg=(90.0, 0.0, 0.0),
        offset=(cx, -0.412, cz),
    )
    C.tag_rigid_bone(shield, "Cannon")
    objs.append(shield)

    # 3. 6-Barrel Multi-Tube Bronze Cluster (`다연장 청동 대화통`, outer diameter ~0.232m -> shield is 2.22x!)
    bm_cluster = bmesh.new()
    n_barrels = 6
    ring_r = 0.078
    b_rad = 0.034
    b_sides = 4
    z0, z1 = 0.0, 0.45

    for b_i in range(n_barrels):
        ang_c = (2.0 * math.pi * b_i) / float(n_barrels) + (math.pi / 6.0)
        bx_c = ring_r * math.cos(ang_c)
        by_c = ring_r * math.sin(ang_c)
        v_base, v_tip = [], []
        for s_i in range(b_sides):
            sa = (2.0 * math.pi * s_i) / float(b_sides)
            v_base.append(bm_cluster.verts.new((bx_c + b_rad * math.cos(sa), by_c + b_rad * math.sin(sa), z0)))
            v_tip.append(bm_cluster.verts.new((bx_c + b_rad * math.cos(sa), by_c + b_rad * math.sin(sa), z1)))
        for s_i in range(b_sides):
            ns = (s_i + 1) % b_sides
            bm_cluster.faces.new((v_base[s_i], v_base[ns], v_tip[ns], v_tip[s_i])).material_index = 0
        bm_cluster.faces.new(v_tip).material_index = 1

    rot_c = Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm_cluster, matrix=Matrix.Translation((cx, -0.445, cz)) @ rot_c, verts=list(bm_cluster.verts))
    cluster_obj = _smooth_all(C.create_mesh_obj(
        "cannon_six_barrels",
        bm_cluster,
        material=[mats["bronze"], mats["dark_iron"]],
    ))
    C.tag_rigid_bone(cluster_obj, "Cannon")
    objs.append(cluster_obj)

    # Mid Brass Barrel-Clamp Collar Ring
    mid_ring = _make_profiled_tube(
        "cannon_mid_clamp_ring",
        rings_spec=[
            ((0.0, 0.0, 0.17), 0.116, 0.116, 0),
            ((0.0, 0.0, 0.21), 0.116, 0.116, 0),
        ],
        sides=8,
        cap_start=False,
        cap_end=False,
        materials=[mats["brass"]],
        rot_deg=(90.0, 0.0, 0.0),
        offset=(cx, -0.445, cz),
    )
    C.tag_rigid_bone(mid_ring, "Cannon")
    objs.append(mid_ring)

    # Front Brass Muzzle Crown + Recessed Glowing Naphtha Furnace Core
    muzzle_crown = _make_profiled_tube(
        "cannon_muzzle_crown_and_ember",
        rings_spec=[
            ((0.0, 0.0, 0.38), 0.120, 0.120, 0),
            ((0.0, 0.0, 0.44), 0.120, 0.120, 0),
            ((0.0, 0.0, 0.452), 0.074, 0.074, 1),
        ],
        sides=8,
        cap_start=False,
        cap_end=True,
        materials=[mats["brass"], mats["ember"]],
        rot_deg=(90.0, 0.0, 0.0),
        offset=(cx, -0.445, cz),
    )
    C.tag_rigid_bone(muzzle_crown, "Cannon")
    objs.append(muzzle_crown)

    # 4. Animated `MuzzleFX` Multi-Spike Fiery Naphtha Plume + Central Singijeon Rocket Streak!
    bm_fx = bmesh.new()
    n_sp = 4
    base_v = bm_fx.verts.new((0.0, 0.0, -0.008))
    for i in range(n_sp):
        ang = (2.0 * math.pi * i) / float(n_sp) + (math.pi / 4.0)
        ca, sa = math.cos(ang), math.sin(ang)
        px, py = -sa, ca
        v_r1 = bm_fx.verts.new((0.024 * ca + 0.019 * px, 0.024 * sa + 0.019 * py, 0.014))
        v_r2 = bm_fx.verts.new((0.024 * ca - 0.019 * px, 0.024 * sa - 0.019 * py, 0.014))
        v_tip = bm_fx.verts.new((0.072 * ca, 0.072 * sa, 0.062))
        bm_fx.faces.new((base_v, v_r1, v_tip)).material_index = 1
        bm_fx.faces.new((base_v, v_tip, v_r2)).material_index = 1
        bm_fx.faces.new((base_v, v_r2, v_r1)).material_index = 1

    # Central bright golden-orange Singijeon rocket spear streak shooting out ahead of the flame tongues!
    rk_r = 0.018
    rk_ring = [
        bm_fx.verts.new((rk_r * math.cos(0.5 * math.pi * k), rk_r * math.sin(0.5 * math.pi * k), 0.010))
        for k in range(4)
    ]
    rk_tip = bm_fx.verts.new((0.0, 0.0, 0.110))
    for k in range(4):
        nk = (k + 1) % 4
        bm_fx.faces.new((rk_ring[k], rk_ring[nk], rk_tip)).material_index = 0

    bmesh.ops.transform(bm_fx, matrix=Matrix.Translation((cx, -0.885, cz)) @ rot_c, verts=list(bm_fx.verts))
    fx_obj = C.create_mesh_obj("cannon_muzzle_fx", bm_fx, material=[mats["flame_core"], mats["ember"]])
    C.tag_rigid_bone(fx_obj, "MuzzleFX")
    objs.append(fx_obj)

    return objs


def _blend_fuel_hose_weights(mesh_obj: bpy.types.Object, hose_vert_indices: Sequence[int]) -> None:
    """
    Smoothly blend `pack_fuel_hose` vertex weights from `Chest` (at the rear tank underside y >= +0.10)
    to `Cannon` (at the front gun receiver y <= -0.10) so BOTH endpoints remain 100% locked
    without ever detaching into a floating loop during `Attack` or `Die`.
    """
    vg_chest = mesh_obj.vertex_groups.get("Chest")
    vg_cannon = mesh_obj.vertex_groups.get("Cannon")
    if vg_chest is None or vg_cannon is None or not hose_vert_indices:
        return

    me = mesh_obj.data
    for vg in mesh_obj.vertex_groups:
        vg.remove(list(hose_vert_indices))

    for vi in hose_vert_indices:
        vy = float(me.vertices[vi].co.y)
        # Map y in [-0.14 .. +0.16] -> w_chest in [0.0 .. 1.0]
        t = max(0.0, min(1.0, (vy - (-0.14)) / 0.30))
        w_chest = t * t * (3.0 - 2.0 * t)
        w_cannon = 1.0 - w_chest
        if w_chest > 0.01:
            vg_chest.add([vi], w_chest, "REPLACE")
        if w_cannon > 0.01:
            vg_cannon.add([vi], w_cannon, "REPLACE")


# ==============================================================================
# NLA ANIMATION AUTHORING (IDLE, MOVE, ATTACK, DIE)
# ==============================================================================

def _author_animations(arm: bpy.types.Object, mesh_obj: bpy.types.Object) -> None:
    R = lambda b, rx=0.0, ry=0.0, rz=0.0: _char_rot_deg(arm, b, rx, ry, rz)
    L = lambda b, dx=0.0, dy=0.0, dz=0.0: _char_loc(arm, b, dx, dy, dz)

    # Note on `MuzzleFX` local axes: MuzzleFX points along -Y (bone local Y = world -Y),
    # so `scale = (sx, sy_length, sz)` scales length along `sy_length` and radial spread along `sx, sz`!

    # 1. IDLE (24f) — Perceptible heavy-armored breathing & cannon scan weight sway (f=1 vs f=12)
    C.register_nla_clip(arm, "Idle", 24, {
        "Pelvis": [
            (1, R("Pelvis", 0.0, -1.5, -3.0), L("Pelvis", -0.015, 0.0, 0.0)),
            (12, R("Pelvis", 5.0, +2.5, +7.0), L("Pelvis", +0.025, 0.0, -0.055)),
            (24, R("Pelvis", 0.0, -1.5, -3.0), L("Pelvis", -0.015, 0.0, 0.0)),
        ],
        "Spine": [
            (1, R("Spine", -1.0, 0.0, -2.0)),
            (12, R("Spine", +4.0, 0.0, +5.0)),
            (24, R("Spine", -1.0, 0.0, -2.0)),
        ],
        "Chest": [
            (1, R("Chest", -2.0, -1.0, -3.0)),
            (12, R("Chest", +7.0, +2.0, +10.0)),
            (24, R("Chest", -2.0, -1.0, -3.0)),
        ],
        "Head": [
            (1, R("Head", 0.0, 0.0, -5.0)),
            (12, R("Head", -6.0, 0.0, +14.0)),
            (24, R("Head", 0.0, 0.0, -5.0)),
        ],
        "Plume": [
            (1, R("Plume", 0.0, 0.0, 0.0)),
            (12, R("Plume", -14.0, +6.0, -10.0)),
            (24, R("Plume", 0.0, 0.0, 0.0)),
        ],
        "Cannon": [
            (1, R("Cannon", 0.0, 0.0, 0.0)),
            (12, R("Cannon", -6.0, 0.0, +8.0)),
            (24, R("Cannon", 0.0, 0.0, 0.0)),
        ],
        "MuzzleFX": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.50, 0.35, 0.50)),
            (12, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.65, 0.50, 0.65)),
            (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.50, 0.35, 0.50)),
        ],
        "L_UpperArm": [
            (1, R("L_UpperArm", 0.0, 0.0, 0.0)),
            (12, R("L_UpperArm", -5.0, 0.0, +7.0)),
            (24, R("L_UpperArm", 0.0, 0.0, 0.0)),
        ],
        "R_UpperArm": [
            (1, R("R_UpperArm", 0.0, 0.0, 0.0)),
            (12, R("R_UpperArm", -5.0, 0.0, +7.0)),
            (24, R("R_UpperArm", 0.0, 0.0, 0.0)),
        ],
        "L_Thigh": [
            (1, R("L_Thigh", 0.0, 0.0, 0.0)),
            (12, R("L_Thigh", -9.0, 0.0, 0.0)),
            (24, R("L_Thigh", 0.0, 0.0, 0.0)),
        ],
        "L_Calf": [
            (1, R("L_Calf", 0.0, 0.0, 0.0)),
            (12, R("L_Calf", +16.0, 0.0, 0.0)),
            (24, R("L_Calf", 0.0, 0.0, 0.0)),
        ],
        "R_Thigh": [
            (1, R("R_Thigh", 0.0, 0.0, 0.0)),
            (12, R("R_Thigh", -7.0, 0.0, 0.0)),
            (24, R("R_Thigh", 0.0, 0.0, 0.0)),
        ],
        "R_Calf": [
            (1, R("R_Calf", 0.0, 0.0, 0.0)),
            (12, R("R_Calf", +14.0, 0.0, 0.0)),
            (24, R("R_Calf", 0.0, 0.0, 0.0)),
        ],
    })

    # 2. MOVE (24f) — Grounded Heavy Juggernaut Stomping March (sampled at f=1, 6, 12, 18)
    #   f=1  (CONTACT): Grounded heel-strike contact (R foot planted forward, L foot planted back — NO high kick!)
    #   f=6  (RECOIL): Heavy weight-drop knee bend (`dz = -0.082m`, deep front knee flexion, low trailing foot)
    #   f=12 (PASSING): Upright single-leg passing directly under hips (R leg sturdy under hip, L knee bent passing under hip!)
    #   f=18 (HIGH-POINT): Push-off high point (`dz = +0.024m`, L leg driving forward, R leg pushing off ground)
    C.register_nla_clip(arm, "Move", 24, {
        "Pelvis": [
            (1, R("Pelvis", 6.0, -3.5, -7.0), L("Pelvis", -0.02, 0.0, -0.028)),
            (6, R("Pelvis", 10.0, -4.5, -4.0), L("Pelvis", -0.03, 0.0, -0.082)),
            (12, R("Pelvis", 5.0, +2.0, +3.0), L("Pelvis", +0.01, 0.0, -0.018)),
            (18, R("Pelvis", 6.0, +4.0, +8.0), L("Pelvis", +0.03, 0.0, +0.024)),
            (24, R("Pelvis", 6.0, -3.5, -7.0), L("Pelvis", -0.02, 0.0, -0.028)),
        ],
        "Spine": [
            (1, R("Spine", 4.0, 0.0, +4.0)),
            (6, R("Spine", 6.0, 0.0, +2.0)),
            (12, R("Spine", 3.0, 0.0, -2.0)),
            (18, R("Spine", 4.0, 0.0, -5.0)),
            (24, R("Spine", 4.0, 0.0, +4.0)),
        ],
        "Chest": [
            (1, R("Chest", 6.0, +2.5, +9.0)),
            (6, R("Chest", 9.0, +3.5, +5.0)),
            (12, R("Chest", 5.0, -1.5, -4.0)),
            (18, R("Chest", 5.0, -3.0, -10.0)),
            (24, R("Chest", 6.0, +2.5, +9.0)),
        ],
        "Head": [
            (1, R("Head", -7.0, 0.0, -5.0)),
            (6, R("Head", -10.0, 0.0, -3.0)),
            (12, R("Head", -6.0, 0.0, +2.0)),
            (18, R("Head", -6.0, 0.0, +6.0)),
            (24, R("Head", -7.0, 0.0, -5.0)),
        ],
        "Plume": [
            (1, R("Plume", -10.0, 0.0, +8.0)),
            (6, R("Plume", +10.0, 0.0, +4.0)),
            (12, R("Plume", -8.0, 0.0, -4.0)),
            (18, R("Plume", -16.0, 0.0, -8.0)),
            (24, R("Plume", -10.0, 0.0, +8.0)),
        ],
        # Right Leg (-X): Heel-strike Contact (f=1) -> Deep Weight-Drop Bend (f=6) -> Tall Upright Stance Under Hip (f=12) -> Grounded Push-Off (f=18)
        "R_Thigh": [
            (1, R("R_Thigh", -34.0, 0.0, 0.0)),
            (6, R("R_Thigh", -24.0, 0.0, 0.0)),
            (12, R("R_Thigh", +2.0, 0.0, 0.0)),
            (18, R("R_Thigh", +24.0, 0.0, 0.0)),
            (24, R("R_Thigh", -34.0, 0.0, 0.0)),
        ],
        "R_Calf": [
            (1, R("R_Calf", +6.0, 0.0, 0.0)),
            (6, R("R_Calf", +44.0, 0.0, 0.0)),
            (12, R("R_Calf", +8.0, 0.0, 0.0)),
            (18, R("R_Calf", +12.0, 0.0, 0.0)),
            (24, R("R_Calf", +6.0, 0.0, 0.0)),
        ],
        # Left Leg (+X): Grounded Rear Support (f=1) -> Low Toe-Off Bend (f=6) -> High Bent Knee Passing Under Hips (f=12) -> Bold Stomp Reach (f=18)
        "L_Thigh": [
            (1, R("L_Thigh", +25.0, 0.0, 0.0)),
            (6, R("L_Thigh", +8.0, 0.0, 0.0)),
            (12, R("L_Thigh", -30.0, 0.0, 0.0)),
            (18, R("L_Thigh", -38.0, 0.0, 0.0)),
            (24, R("L_Thigh", +25.0, 0.0, 0.0)),
        ],
        "L_Calf": [
            (1, R("L_Calf", +10.0, 0.0, 0.0)),
            (6, R("L_Calf", +32.0, 0.0, 0.0)),
            (12, R("L_Calf", +48.0, 0.0, 0.0)),
            (18, R("L_Calf", +16.0, 0.0, 0.0)),
            (24, R("L_Calf", +10.0, 0.0, 0.0)),
        ],
        "Cannon": [
            (1, R("Cannon", -10.0, 0.0, -7.0)),
            (6, R("Cannon", -6.0, 0.0, -3.0)),
            (12, R("Cannon", -10.0, 0.0, +4.0)),
            (18, R("Cannon", -13.0, 0.0, +8.0)),
            (24, R("Cannon", -10.0, 0.0, -7.0)),
        ],
        "MuzzleFX": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.45, 0.30, 0.45)),
            (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.45, 0.30, 0.45)),
        ],
        "L_UpperArm": [
            (1, R("L_UpperArm", -8.0, 0.0, -6.0)),
            (6, R("L_UpperArm", -5.0, 0.0, -3.0)),
            (12, R("L_UpperArm", -8.0, 0.0, +4.0)),
            (18, R("L_UpperArm", -11.0, 0.0, +7.0)),
            (24, R("L_UpperArm", -8.0, 0.0, -6.0)),
        ],
        "R_UpperArm": [
            (1, R("R_UpperArm", -8.0, 0.0, -6.0)),
            (6, R("R_UpperArm", -5.0, 0.0, -3.0)),
            (12, R("R_UpperArm", -8.0, 0.0, +4.0)),
            (18, R("R_UpperArm", -11.0, 0.0, +7.0)),
            (24, R("R_UpperArm", -8.0, 0.0, -6.0)),
        ],
    })

    # 3. ATTACK (21f) — Wide Grounded Stance (both feet planted flat!) + Blazing `MuzzleFX` Volley Climax!
    #   f=4  (ATTACK 1): Wide low crouch brace & pilot flame ignition (`scale=(1.45, 2.30, 1.45)`)
    #   f=9  (ATTACK 2): Deep wide-planted firing surge + FULL BLAZING VOLLEY CONE (`scale=(3.10, 5.20, 3.10)`)
    #   f=13 (ATTACK 3): Violent upper-body backward recoil brace + glowing vent flare (`scale=(1.35, 1.40, 1.35)`)
    #   f=17 (ATTACK 4): Settling vent recovery (`scale=(0.60, 0.45, 0.60)`)
    C.register_nla_clip(arm, "Attack", 21, {
        "Pelvis": [
            (1, R("Pelvis", 0.0, 0.0, 0.0), L("Pelvis", 0.0, 0.0, 0.0)),
            (4, R("Pelvis", 5.0, 0.0, +8.0), L("Pelvis", 0.0, +0.02, -0.075)),
            (9, R("Pelvis", 8.0, 0.0, +12.0), L("Pelvis", 0.0, -0.06, -0.110)),
            (13, R("Pelvis", -12.0, 0.0, +6.0), L("Pelvis", 0.0, +0.08, -0.075)),
            (17, R("Pelvis", 3.0, 0.0, +2.0), L("Pelvis", 0.0, +0.02, -0.028)),
            (21, R("Pelvis", 0.0, 0.0, 0.0), L("Pelvis", 0.0, 0.0, 0.0)),
        ],
        "Spine": [
            (1, R("Spine", 0.0, 0.0, 0.0)),
            (4, R("Spine", 5.0, 0.0, +4.0)),
            (9, R("Spine", 7.0, 0.0, +4.0)),
            (13, R("Spine", -12.0, 0.0, +4.0)),
            (17, R("Spine", 3.0, 0.0, +1.0)),
            (21, R("Spine", 0.0, 0.0, 0.0)),
        ],
        "Chest": [
            (1, R("Chest", 0.0, 0.0, 0.0)),
            (4, R("Chest", 7.0, 0.0, +6.0)),
            (9, R("Chest", 9.0, 0.0, +6.0)),
            (13, R("Chest", -16.0, 0.0, +7.0)),
            (17, R("Chest", 4.0, 0.0, +2.0)),
            (21, R("Chest", 0.0, 0.0, 0.0)),
        ],
        "Head": [
            (1, R("Head", 0.0, 0.0, 0.0)),
            (4, R("Head", -14.0, 0.0, -8.0)),
            (9, R("Head", -18.0, 0.0, -10.0)),
            (13, R("Head", +10.0, 0.0, -6.0)),
            (17, R("Head", -5.0, 0.0, -2.0)),
            (21, R("Head", 0.0, 0.0, 0.0)),
        ],
        "Plume": [
            (1, R("Plume", 0.0, 0.0, 0.0)),
            (4, R("Plume", -8.0, 0.0, 0.0)),
            (9, R("Plume", -22.0, 0.0, -6.0)),
            (13, R("Plume", +28.0, 0.0, +8.0)),
            (17, R("Plume", -6.0, 0.0, 0.0)),
            (21, R("Plume", 0.0, 0.0, 0.0)),
        ],
        # Wide grounded legs: BOTH boots stay planted on z ≈ 0.00m (no hovering rear leg!)
        "L_Thigh": [
            (1, R("L_Thigh", 0.0, 0.0, 0.0)),
            (4, R("L_Thigh", -20.0, +8.0, 0.0)),
            (9, R("L_Thigh", -28.0, +10.0, 0.0)),
            (13, R("L_Thigh", -18.0, +8.0, 0.0)),
            (17, R("L_Thigh", -10.0, +4.0, 0.0)),
            (21, R("L_Thigh", 0.0, 0.0, 0.0)),
        ],
        "L_Calf": [
            (1, R("L_Calf", 0.0, 0.0, 0.0)),
            (4, R("L_Calf", +24.0, 0.0, 0.0)),
            (9, R("L_Calf", +34.0, 0.0, 0.0)),
            (13, R("L_Calf", +16.0, 0.0, 0.0)),
            (17, R("L_Calf", +12.0, 0.0, 0.0)),
            (21, R("L_Calf", 0.0, 0.0, 0.0)),
        ],
        "R_Thigh": [
            (1, R("R_Thigh", 0.0, 0.0, 0.0)),
            (4, R("R_Thigh", +14.0, -8.0, 0.0)),
            (9, R("R_Thigh", +20.0, -10.0, 0.0)),
            (13, R("R_Thigh", +14.0, -8.0, 0.0)),
            (17, R("R_Thigh", +7.0, -4.0, 0.0)),
            (21, R("R_Thigh", 0.0, 0.0, 0.0)),
        ],
        "R_Calf": [
            (1, R("R_Calf", 0.0, 0.0, 0.0)),
            (4, R("R_Calf", +14.0, 0.0, 0.0)),
            (9, R("R_Calf", +12.0, 0.0, 0.0)),
            (13, R("R_Calf", +32.0, 0.0, 0.0)),
            (17, R("R_Calf", +10.0, 0.0, 0.0)),
            (21, R("R_Calf", 0.0, 0.0, 0.0)),
        ],
        "Cannon": [
            (1, R("Cannon", 0.0, 0.0, 0.0), L("Cannon", 0.0, 0.0, 0.0)),
            (4, R("Cannon", -20.0, 0.0, -5.0), L("Cannon", 0.0, +0.02, +0.03)),
            (9, R("Cannon", -32.0, 0.0, -6.0), L("Cannon", 0.0, -0.04, +0.06)),
            (13, R("Cannon", +14.0, 0.0, -5.0), L("Cannon", 0.0, +0.02, +0.02)),
            (17, R("Cannon", -8.0, 0.0, -1.0), L("Cannon", 0.0, 0.0, +0.01)),
            (21, R("Cannon", 0.0, 0.0, 0.0), L("Cannon", 0.0, 0.0, 0.0)),
        ],
        "MuzzleFX": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.35, 0.25, 0.35)),
            (4, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.35, 2.10, 1.35)),   # ATTACK 1: Focused orange pilot flame jet
            (9, (0.0, 22.0, 0.0), (0.0, 0.0, 0.0), (2.85, 4.60, 2.85)),  # ATTACK 2: SPLAYED MULTI-SPIKE VOLLEY & ROCKET STREAK!
            (13, (0.0, -15.0, 0.0), (0.0, 0.0, 0.0), (1.20, 1.15, 1.20)),# ATTACK 3: Glowing orange recoil vent flare
            (17, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.55, 0.35, 0.55)),  # ATTACK 4: Vent recovery
            (21, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.35, 0.25, 0.35)),
        ],
        "L_UpperArm": [
            (1, R("L_UpperArm", 0.0, 0.0, 0.0)),
            (4, R("L_UpperArm", -16.0, 0.0, -4.0)),
            (9, R("L_UpperArm", -26.0, 0.0, -5.0)),
            (13, R("L_UpperArm", +10.0, 0.0, -5.0)),
            (17, R("L_UpperArm", -6.0, 0.0, -1.0)),
            (21, R("L_UpperArm", 0.0, 0.0, 0.0)),
        ],
        "R_UpperArm": [
            (1, R("R_UpperArm", 0.0, 0.0, 0.0)),
            (4, R("R_UpperArm", -14.0, 0.0, -4.0)),
            (9, R("R_UpperArm", -24.0, 0.0, -5.0)),
            (13, R("R_UpperArm", +10.0, 0.0, -5.0)),
            (17, R("R_UpperArm", -6.0, 0.0, -1.0)),
            (21, R("R_UpperArm", 0.0, 0.0, 0.0)),
        ],
    })

    # 4. DIE (24f) — Hit Stagger (`f=8`) -> Natural Asymmetrical Splayed-Knee Prone Collapse (`f=24`)
    def _build_die_dict(collapse_dz: float) -> dict:
        return {
            "Pelvis": [
                (1, R("Pelvis", 0.0, 0.0, 0.0), L("Pelvis", 0.0, 0.0, 0.0)),
                (8, R("Pelvis", -18.0, +9.0, +14.0), L("Pelvis", +0.03, +0.07, -0.07)),
                (17, R("Pelvis", +66.0, +6.0, +10.0), L("Pelvis", 0.0, +0.10, collapse_dz * 0.80)),
                (24, R("Pelvis", +88.0, +7.0, +14.0), L("Pelvis", 0.0, +0.18, collapse_dz)),
            ],
            "Spine": [
                (1, R("Spine", 0.0, 0.0, 0.0)),
                (8, R("Spine", -14.0, +5.0, +8.0)),
                (24, R("Spine", -2.0, -3.0, -4.0)),
            ],
            "Chest": [
                (1, R("Chest", 0.0, 0.0, 0.0)),
                (8, R("Chest", -16.0, +7.0, +12.0)),
                (24, R("Chest", -3.0, -4.0, -4.0)),
            ],
            "Head": [
                (1, R("Head", 0.0, 0.0, 0.0)),
                (8, R("Head", -20.0, -8.0, -14.0)),
                (24, R("Head", -22.0, +24.0, +18.0)),
            ],
            "Plume": [
                (1, R("Plume", 0.0, 0.0, 0.0)),
                (8, R("Plume", +24.0, 0.0, -12.0)),
                (24, R("Plume", +14.0, +14.0, 0.0)),
            ],
            "Cannon": [
                (1, R("Cannon", 0.0, 0.0, 0.0), L("Cannon", 0.0, 0.0, 0.0)),
                (8, R("Cannon", +10.0, 0.0, -6.0), L("Cannon", 0.0, 0.0, 0.0)),
                (24, R("Cannon", -84.0, -8.0, +6.0), L("Cannon", +0.06, +0.12, +0.24)),
            ],
            "MuzzleFX": [
                (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.45, 0.30, 0.45)),
                (24, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.35, 0.25, 0.35)),
            ],
            "L_UpperArm": [
                (1, R("L_UpperArm", 0.0, 0.0, 0.0)),
                (8, R("L_UpperArm", +12.0, -14.0, -10.0)),
                (24, R("L_UpperArm", -62.0, -12.0, 0.0)),
            ],
            "R_UpperArm": [
                (1, R("R_UpperArm", 0.0, 0.0, 0.0)),
                (8, R("R_UpperArm", +14.0, +16.0, +8.0)),
                (24, R("R_UpperArm", -52.0, +14.0, 0.0)),
            ],
            # Asymmetrical natural ground leg splay & knee bend resting cleanly on the ground plane!
            "L_Thigh": [
                (1, R("L_Thigh", 0.0, 0.0, 0.0)),
                (8, R("L_Thigh", -24.0, +6.0, 0.0)),
                (24, R("L_Thigh", -18.0, +26.0, -18.0)),
            ],
            "L_Calf": [
                (1, R("L_Calf", 0.0, 0.0, 0.0)),
                (8, R("L_Calf", +28.0, 0.0, 0.0)),
                (24, R("L_Calf", +46.0, -12.0, 0.0)),
            ],
            "R_Thigh": [
                (1, R("R_Thigh", 0.0, 0.0, 0.0)),
                (8, R("R_Thigh", +10.0, -6.0, 0.0)),
                (24, R("R_Thigh", -6.0, -18.0, +10.0)),
            ],
            "R_Calf": [
                (1, R("R_Calf", 0.0, 0.0, 0.0)),
                (8, R("R_Calf", +20.0, 0.0, 0.0)),
                (24, R("R_Calf", +22.0, +8.0, 0.0)),
            ],
        }

    dz_guess = -0.58
    C.register_nla_clip(arm, "Die", 24, _build_die_dict(dz_guess))

    C.set_armature_pose_frame(arm, "Die", 24)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(deps)
    tmp_me = ev.to_mesh()
    min_z_f24 = min((ev.matrix_world @ v.co).z for v in tmp_me.vertices)
    ev.to_mesh_clear()

    if arm.animation_data:
        for tr in list(arm.animation_data.nla_tracks):
            if tr.name == "Die":
                arm.animation_data.nla_tracks.remove(tr)

    dz_calibrated = dz_guess + (0.004 - float(min_z_f24))
    C.register_nla_clip(arm, "Die", 24, _build_die_dict(dz_calibrated))
    C.set_armature_pose_frame(arm, None, 1)


# ==============================================================================
# PUBLIC ENTRYPOINT & CLI
# ==============================================================================

def build_pyro_mech(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    """Build, rig, animate, render Studio Eevee contact sheet, and export verified .GLB for `pyro_mech`."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("pyro_mech")

    mats = _build_materials()
    bone_defs = _build_pyro_skeleton()
    bmap = {bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in bone_defs}

    parts: List[bpy.types.Object] = []
    parts.extend(_build_head_helmet_plume(mats))
    parts.extend(_build_torso_and_coat(mats))
    parts.extend(_build_limbs_and_armor(bmap, mats))
    tank_objs, hose_obj = _build_twin_dorsal_tanks(mats)
    parts.extend(tank_objs)
    parts.extend(_build_singijeon_flame_cannon(mats))

    # Tag hose temporarily with a marker bone so we can apply smooth Chest<->Cannon endpoint weights cleanly!
    C.tag_rigid_bone(hose_obj, "Root")
    parts.append(hose_obj)

    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts if o.type == "MESH")
    print(f"PRE_JOIN_RAW_TRIS: {raw_tris}")

    mesh_obj = C.join_and_ground_meshes(
        parts,
        name="PyroMechMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    mesh_obj.data.validate(verbose=False)
    C.bake_material_and_ao_vertex_colors(mesh_obj)

    arm_obj = C.create_armature("PyroMechRig", bone_defs)
    C.skin_mesh_to_armature(
        mesh_obj,
        arm_obj,
        falloff_power=3.0,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L", "Cannon", "MuzzleFX", "Plume"),
    )

    # Blend the fuel hose vertices cleanly from `Chest` (tank bottom) to `Cannon` (gun breech)
    vg_root = mesh_obj.vertex_groups.get("Root")
    if vg_root is not None:
        hose_v_idxs = [
            v.index for v in mesh_obj.data.vertices
            if any(g.group == vg_root.index and g.weight > 0.5 for g in v.groups)
        ]
        _blend_fuel_hose_weights(mesh_obj, hose_v_idxs)

    _author_animations(arm_obj, mesh_obj)

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, mesh_obj],
            title="JOSEON HEAVY SINGIJEON & FLAME TROOPER (PYRO_MECH)",
            subtitle="1592 IMJIN WAR HISTORICAL RTS / 3D MODEL & 12-POSE SKELETAL KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm_obj,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, mesh_obj],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War 1592 `pyro_mech` GLB & Contact Sheet")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "pyro_mech_round_2.glb"),
        help="Output .glb path",
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "pyro_mech_round_2_compare.png"),
        help="Output contact sheet .png path",
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_pyro_mech(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
