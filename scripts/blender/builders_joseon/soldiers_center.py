#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Dynasty 3D Asset Builder — `soldiers_center` (Round 2 Refined)
조선 훈련도감 · 진관 병영 (3x3m Military Barracks & Drill Compound):
  - 단청 팔작지붕 장청 본채 (Corrugated 수키와/암키와 Giwa roof, sharp 박공 bargeboards & 합각 gables,
    dressed 장대석 granite masonry plinth with block joints, crimson 계자난간 & warm 분합문)
  - 돌담·회벽·목책 프레임 외벽 & 기와 담장 (Ashlar granite stone courses, bay-framed plaster, corrugated Giwa coping)
  - 솟을 군문 & 따뜻한 호박색 초롱불 (Elevated Giwa gatehouse + 6 warm glowing amber lanterns)
  - 밝은 진홍색 수자기 군기 한 쌍 (Twin vivid crimson/indigo command banners with gleaming gold 帥 emblem)
  - 밝은 황토 모래 연병장 마당 및 교련/무기 거치대:
      * 지붕 달린 환도 무기고 거치대 (Covered saber & polearm shelter)
      * 3기의 타원형 등패 거치대 (Three distinct domed oval Joseon rattan shields with rim trim & gold boss)
      * 굵은 장창 수직 거치대 (Thick RTS-readable Joseon long pikes with wide gleaming steel 창날 blades)
      * 짚 허수아비 창술 교련대 2기 (Two straw spear-training dummies)
      * 활 과녁 및 꽂힌 화살 (Flush concentric Joseon archery bullseye easel with embedded arrows)
      * 연병장 화롯불 3기 (Three cast-iron fire braziers with flickering ember flames)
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
# PROCEDURAL JOSEON SHADERS (CORRUGATED GIWA TILES & ASHLAR GRANITE MASONRY)
# ==============================================================================

def _make_corrugated_giwa_material(name: str = "mat_joseon_giwa_corrugated") -> bpy.types.Material:
    """
    Normal-aware tri-planar Korean `수키와 / 암키와` corrugated roof tile shader:
      - Automatically aligns semicircular `수키와` ribs down the slope fall-line
        (along X for front/back Y-slopes; along Y for left/right X-hip & side-wall slopes)
      - High-contrast albedo stripes (#1D222B trough -> #6C788A sunlit ridge crest)
      - Strong 3D procedural Bump normal grooves + transverse tile lap joints.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (860, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (560, 0)
    bsdf.inputs["Metallic"].default_value = 0.10
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#434C58")
    mat["base_hex"] = "#434C58"
    mat["base_lin_r"] = float(base_lin[0])
    mat["base_lin_g"] = float(base_lin[1])
    mat["base_lin_b"] = float(base_lin[2])
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1180, 120)
    sep_xyz = nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-960, 120)
    links.new(tex_coord.outputs["Object"], sep_xyz.inputs["Vector"])

    # Detect slope orientation via Geometry Normal (|Nx| > |Ny| -> hip/side slope)
    geom = nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1180, -180)
    sep_n = nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-960, -180)
    links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    abs_nx = nodes.new("ShaderNodeMath")
    abs_nx.operation = "ABSOLUTE"
    abs_nx.location = (-760, -140)
    links.new(sep_n.outputs["X"], abs_nx.inputs[0])

    abs_ny = nodes.new("ShaderNodeMath")
    abs_ny.operation = "ABSOLUTE"
    abs_ny.location = (-760, -260)
    links.new(sep_n.outputs["Y"], abs_ny.inputs[0])

    is_x_slope = nodes.new("ShaderNodeMath")
    is_x_slope.operation = "GREATER_THAN"
    is_x_slope.location = (-560, -200)
    links.new(abs_nx.outputs["Value"], is_x_slope.inputs[0])
    links.new(abs_ny.outputs["Value"], is_x_slope.inputs[1])

    # Select rib coordinate (X on front/back slopes, Y on hip/side slopes)
    rib_coord = nodes.new("ShaderNodeMix")
    rib_coord.data_type = "FLOAT"
    rib_coord.location = (-360, 120)
    links.new(is_x_slope.outputs["Value"], rib_coord.inputs["Factor"])
    links.new(sep_xyz.outputs["X"], rib_coord.inputs[2])
    links.new(sep_xyz.outputs["Y"], rib_coord.inputs[3])

    # Select down-slope lap coordinate (Y on front/back slopes, X on hip/side slopes)
    lap_coord = nodes.new("ShaderNodeMix")
    lap_coord.data_type = "FLOAT"
    lap_coord.location = (-360, -40)
    links.new(is_x_slope.outputs["Value"], lap_coord.inputs["Factor"])
    links.new(sep_xyz.outputs["Y"], lap_coord.inputs[2])
    links.new(sep_xyz.outputs["X"], lap_coord.inputs[3])

    # Corrugated `수키와` cosine wave: period ~ 0.094m (26 crisp tile ribs across 2.44m roof)
    mul_rib = nodes.new("ShaderNodeMath")
    mul_rib.operation = "MULTIPLY"
    mul_rib.location = (-160, 140)
    mul_rib.inputs[1].default_value = 66.8
    links.new(rib_coord.outputs[0], mul_rib.inputs[0])

    cos_rib = nodes.new("ShaderNodeMath")
    cos_rib.operation = "COSINE"
    cos_rib.location = (10, 140)
    links.new(mul_rib.outputs["Value"], cos_rib.inputs[0])

    # Remap [-1, 1] -> [0, 1]
    rib_01 = nodes.new("ShaderNodeMapRange")
    rib_01.location = (170, 140)
    rib_01.inputs["From Min"].default_value = -1.0
    rib_01.inputs["From Max"].default_value = 1.0
    rib_01.inputs["To Min"].default_value = 0.0
    rib_01.inputs["To Max"].default_value = 1.0
    links.new(cos_rib.outputs["Value"], rib_01.inputs["Value"])

    # Transverse tile row steps: period ~ 0.16m
    mul_lap = nodes.new("ShaderNodeMath")
    mul_lap.operation = "MULTIPLY"
    mul_lap.location = (-160, -60)
    mul_lap.inputs[1].default_value = 39.2
    links.new(lap_coord.outputs[0], mul_lap.inputs[0])

    cos_lap = nodes.new("ShaderNodeMath")
    cos_lap.operation = "COSINE"
    cos_lap.location = (10, -60)
    links.new(mul_lap.outputs["Value"], cos_lap.inputs[0])

    # Micro weathering noise
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-160, -240)
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 4.0
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    # Combine rib profile (0.80) + lap step (0.10) + weathering noise (0.10)
    add_lap = nodes.new("ShaderNodeMath")
    add_lap.operation = "MULTIPLY_ADD"
    add_lap.location = (170, -80)
    add_lap.inputs[1].default_value = 0.12
    links.new(cos_lap.outputs["Value"], add_lap.inputs[0])
    links.new(rib_01.outputs["Result"], add_lap.inputs[2])

    mix_weath = nodes.new("ShaderNodeMix")
    mix_weath.data_type = "FLOAT"
    mix_weath.location = (330, 80)
    mix_weath.inputs["Factor"].default_value = 0.14
    links.new(add_lap.outputs["Value"], mix_weath.inputs[2])
    links.new(noise.outputs["Fac"], mix_weath.inputs[3])

    # High-contrast Giwa albedo ramp (deep charcoal 암키와 pan -> bright slate-silver 수키와 roll)
    col_ramp = nodes.new("ShaderNodeValToRGB")
    col_ramp.location = (330, 300)
    cr = col_ramp.color_ramp
    cr.elements[0].position = 0.18
    cr.elements[0].color = (*C.hex_to_linear_rgb("#1B2028"), 1.0)
    mid_el = cr.elements.new(0.52)
    mid_el.color = (*C.hex_to_linear_rgb("#3C4552"), 1.0)
    cr.elements[2].position = 0.84
    cr.elements[2].color = (*C.hex_to_linear_rgb("#738092"), 1.0)
    links.new(mix_weath.outputs[0], col_ramp.inputs["Fac"])
    links.new(col_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness contrast (glossier on smooth convex 수키와 crests, rougher in mortar troughs)
    rough_ramp = nodes.new("ShaderNodeValToRGB")
    rough_ramp.location = (330, -120)
    rough_ramp.color_ramp.elements[0].position = 0.20
    rough_ramp.color_ramp.elements[0].color = (0.66, 0.66, 0.66, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.82
    rough_ramp.color_ramp.elements[1].color = (0.36, 0.36, 0.36, 1.0)
    links.new(mix_weath.outputs[0], rough_ramp.inputs["Fac"])
    links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    # Crisp 3D corrugated Bump normal
    bump = nodes.new("ShaderNodeBump")
    bump.location = (360, -300)
    bump.inputs["Strength"].default_value = 0.88
    bump.inputs["Distance"].default_value = 0.045
    links.new(mix_weath.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_granite_masonry_material(name: str = "mat_joseon_granite_masonry") -> bpy.types.Material:
    """
    Korean `장대석 / 돌담 석축` dressed granite ashlar masonry material:
      - Uses U = X + Y, V = Z mapping into ShaderNodeTexBrick so ALL X- and Y-facing walls
        and plinth faces display crisp horizontal stone courses, staggered vertical joints,
        block-to-block value variation, and bumped mortar grooves.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (820, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (520, 0)
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.78
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#9E988E")
    mat["base_hex"] = "#9E988E"
    mat["base_lin_r"] = float(base_lin[0])
    mat["base_lin_g"] = float(base_lin[1])
    mat["base_lin_b"] = float(base_lin[2])
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-980, 80)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-780, 80)
    links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

    add_xy = nodes.new("ShaderNodeMath")
    add_xy.operation = "ADD"
    add_xy.location = (-580, 120)
    links.new(sep.outputs["X"], add_xy.inputs[0])
    links.new(sep.outputs["Y"], add_xy.inputs[1])

    comb = nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-380, 80)
    links.new(add_xy.outputs["Value"], comb.inputs["X"])
    links.new(sep.outputs["Z"], comb.inputs["Y"])

    brick = nodes.new("ShaderNodeTexBrick")
    brick.location = (-160, 120)
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 0.24
    brick.inputs["Row Height"].default_value = 0.082
    brick.inputs["Mortar Size"].default_value = 0.016
    brick.inputs["Mortar Smooth"].default_value = 0.18
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Color1"].default_value = (*C.hex_to_linear_rgb("#7A756C"), 1.0)
    brick.inputs["Color2"].default_value = (*C.hex_to_linear_rgb("#BCB5A8"), 1.0)
    brick.inputs["Mortar"].default_value = (*C.hex_to_linear_rgb("#363430"), 1.0)
    links.new(comb.outputs["Vector"], brick.inputs["Vector"])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-160, -180)
    noise.inputs["Scale"].default_value = 24.0
    noise.inputs["Detail"].default_value = 5.0
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    granite_speck = nodes.new("ShaderNodeValToRGB")
    granite_speck.location = (60, -160)
    granite_speck.color_ramp.elements[0].position = 0.25
    granite_speck.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#858077"), 1.0)
    granite_speck.color_ramp.elements[1].position = 0.78
    granite_speck.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#B5AFA2"), 1.0)
    links.new(noise.outputs["Fac"], granite_speck.inputs["Fac"])

    mix_col = nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.location = (280, 120)
    mix_col.inputs["Factor"].default_value = 0.32
    links.new(brick.outputs["Color"], mix_col.inputs[6])
    links.new(granite_speck.outputs["Color"], mix_col.inputs[7])
    links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

    # Invert brick Fac so stone faces are raised (1.0) and mortar seams are recessed (0.0)
    inv_mortar = nodes.new("ShaderNodeMath")
    inv_mortar.operation = "SUBTRACT"
    inv_mortar.location = (80, -320)
    inv_mortar.inputs[0].default_value = 1.0
    links.new(brick.outputs["Fac"], inv_mortar.inputs[1])

    mix_bump_h = nodes.new("ShaderNodeMix")
    mix_bump_h.data_type = "FLOAT"
    mix_bump_h.location = (240, -280)
    mix_bump_h.inputs["Factor"].default_value = 0.22
    links.new(inv_mortar.outputs["Value"], mix_bump_h.inputs[2])
    links.new(noise.outputs["Fac"], mix_bump_h.inputs[3])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (360, -220)
    bump.inputs["Strength"].default_value = 0.78
    bump.inputs["Distance"].default_value = 0.035
    links.new(mix_bump_h.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ==============================================================================
# LOW-POLY CHAMFERED JOSEON ARCHITECTURAL & PROP HELPERS
# ==============================================================================

def _add_wall_roof_strip(
    name: str,
    length: float,
    width: float,
    pitch_h: float,
    center: Tuple[float, float, float],
    along_y: bool,
    mat_tile: bpy.types.Material,
    mat_ridge: bpy.types.Material,
) -> bpy.types.Object:
    """Create a traditional Korean `담장 기와` pitched coping roof strip with raised bright ridge roll."""
    bm = bmesh.new()
    hl = 0.5 * float(length)
    hw = 0.5 * float(width)
    ph = float(pitch_h)
    eave_h = 0.026
    rw = 0.035
    rh = 0.034

    v_bl_f = bm.verts.new((-hl, -hw, 0.0))
    v_br_f = bm.verts.new((+hl, -hw, 0.0))
    v_br_b = bm.verts.new((+hl, +hw, 0.0))
    v_bl_b = bm.verts.new((-hl, +hw, 0.0))

    v_el_f = bm.verts.new((-hl, -hw, eave_h))
    v_er_f = bm.verts.new((+hl, -hw, eave_h))
    v_er_b = bm.verts.new((+hl, +hw, eave_h))
    v_el_b = bm.verts.new((-hl, +hw, eave_h))

    v_rl_f = bm.verts.new((-hl, -rw, ph))
    v_rr_f = bm.verts.new((+hl, -rw, ph))
    v_rr_b = bm.verts.new((+hl, +rw, ph))
    v_rl_b = bm.verts.new((-hl, +rw, ph))

    v_tl_f = bm.verts.new((-hl, -rw * 0.68, ph + rh))
    v_tr_f = bm.verts.new((+hl, -rw * 0.68, ph + rh))
    v_tr_b = bm.verts.new((+hl, +rw * 0.68, ph + rh))
    v_tl_b = bm.verts.new((-hl, +rw * 0.68, ph + rh))

    # Slopes (corrugated giwa_tile = 0)
    bm.faces.new((v_el_f, v_er_f, v_rr_f, v_rl_f)).material_index = 0
    bm.faces.new((v_er_b, v_el_b, v_rl_b, v_rr_b)).material_index = 0
    bm.faces.new((v_bl_b, v_br_b, v_br_f, v_bl_f)).material_index = 0

    # Eave & raised ridge trim (lifted giwa_ridge = 1) — clean quads only
    for q in (
        (v_bl_f, v_br_f, v_er_f, v_el_f),
        (v_br_b, v_bl_b, v_el_b, v_er_b),
        (v_rl_f, v_rr_f, v_tr_f, v_tl_f),
        (v_rr_b, v_rl_b, v_tl_b, v_tr_b),
        (v_tl_f, v_tr_f, v_tr_b, v_tl_b),
        (v_bl_f, v_el_f, v_el_b, v_bl_b),
        (v_el_f, v_rl_f, v_rl_b, v_el_b),
        (v_rl_f, v_tl_f, v_tl_b, v_rl_b),
        (v_br_b, v_er_b, v_er_f, v_br_f),
        (v_er_b, v_rr_b, v_rr_f, v_er_f),
        (v_rr_b, v_tr_b, v_tr_f, v_rr_f),
    ):
        bm.faces.new(q).material_index = 1

    rot_z = 90.0 if along_y else 0.0
    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_tile, mat_ridge])


def _add_compound_wall_segment(
    parts: List[bpy.types.Object],
    name: str,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    base_z: float,
    mats: dict,
) -> None:
    """
    Build a 3-tier Joseon military compound wall segment from p0 to p1:
      - Stepped dressed granite masonry lower course (`돌담 하단 석축`)
      - White `회벽` plaster middle course framed with `적송` timber posts & beams
      - Overhanging pitched corrugated `기와` tile wall coping
    """
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    along_y = abs(dy) > abs(dx)
    seg_len = max(0.18, abs(dy) if along_y else abs(dx))
    cx = 0.5 * (p0[0] + p1[0])
    cy = 0.5 * (p0[1] + p1[1])

    toe_h = 0.065
    stone_h = 0.185
    plaster_h = 0.265
    beam_h = 0.042

    sx_toe = (0.172, seg_len + 0.01, toe_h) if along_y else (seg_len + 0.01, 0.172, toe_h)
    sx_stone = (0.148, seg_len, stone_h) if along_y else (seg_len, 0.148, stone_h)
    sx_sill = (0.158, seg_len + 0.01, 0.032) if along_y else (seg_len + 0.01, 0.158, 0.032)
    sx_plast = (0.105, seg_len - 0.01, plaster_h) if along_y else (seg_len - 0.01, 0.105, plaster_h)
    sx_beam = (0.138, seg_len + 0.01, beam_h) if along_y else (seg_len + 0.01, 0.138, beam_h)

    # 1. Stepped dark foundation toe + ashlar granite masonry wall base
    parts.append(C.add_chamfered_beam(
        f"{name}_toe", size=sx_toe,
        center=(cx, cy, base_z + 0.5 * toe_h),
        chamfer=0.010, material=mats["dark_granite"],
    ))
    parts.append(C.add_chamfered_beam(
        f"{name}_stone", size=sx_stone,
        center=(cx, cy, base_z + toe_h + 0.5 * stone_h),
        chamfer=0.010, material=mats["masonry"],
    ))
    z_sill = base_z + toe_h + stone_h
    parts.append(C.add_chamfered_beam(
        f"{name}_sill", size=sx_sill,
        center=(cx, cy, z_sill + 0.016),
        chamfer=0.007, material=mats["timber"],
    ))

    # 2. White Hanok plaster middle wall
    z_plaster = z_sill + 0.032
    parts.append(C.add_chamfered_beam(
        f"{name}_plaster", size=sx_plast,
        center=(cx, cy, z_plaster + 0.5 * plaster_h),
        chamfer=0.005, material=mats["plaster"],
    ))

    # Vertical timber pilasters + stone vertical joint blocks every ~0.46m
    n_bays = max(1, int(round(seg_len / 0.46)))
    for bi in range(n_bays + 1):
        t = bi / float(n_bays)
        px = p0[0] + dx * t
        py = p0[1] + dy * t
        p_size = (0.140, 0.056, plaster_h + 0.02) if along_y else (0.056, 0.140, plaster_h + 0.02)
        parts.append(C.add_chamfered_beam(
            f"{name}_post_{bi}", size=p_size,
            center=(px, py, z_plaster + 0.5 * plaster_h),
            chamfer=0.006, material=mats["timber"],
        ))

    # Top timber wall plate
    z_beam = z_plaster + plaster_h
    parts.append(C.add_chamfered_beam(
        f"{name}_plate", size=sx_beam,
        center=(cx, cy, z_beam + 0.5 * beam_h),
        chamfer=0.008, material=mats["timber"],
    ))

    # 3. Corrugated Giwa tile coping roof
    z_roof = z_beam + beam_h - 0.005
    parts.append(_add_wall_roof_strip(
        f"{name}_giwa",
        length=seg_len + 0.08,
        width=0.23,
        pitch_h=0.092,
        center=(cx, cy, z_roof),
        along_y=along_y,
        mat_tile=mats["giwa"],
        mat_ridge=mats["ridge"],
    ))


def _add_hanji_lantern(
    parts: List[bpy.types.Object],
    name: str,
    pos: Tuple[float, float, float],
    mats: dict,
) -> None:
    """Create a Joseon `초롱불` hanging lantern with rich warm glowing amber emission & dark frame."""
    x, y, z = pos
    # Top iron/lacquer mini roof canopy
    parts.append(C.add_tapered_cylinder(
        f"{name}_cap_top", 0.068, 0.022, 0.048, vertices=6,
        center=(x, y, z + 0.066), bevel_width=0.0, material=mats["lacquer"],
    ))
    # Warm glowing amber core (`초롱불`)
    parts.append(C.add_tapered_cylinder(
        f"{name}_amber_glow", 0.048, 0.052, 0.105, vertices=6,
        center=(x, y, z), bevel_width=0.0, material=mats["lantern_amber"],
    ))
    # Bottom crimson silk skirt / tassel ring
    parts.append(C.add_tapered_cylinder(
        f"{name}_cap_bot", 0.030, 0.050, 0.034, vertices=6,
        center=(x, y, z - 0.062), bevel_width=0.0, material=mats["crimson"],
    ))


def _add_sujagi_banner(
    parts: List[bpy.types.Object],
    name: str,
    base_pos: Tuple[float, float, float],
    mats: dict,
) -> None:
    """
    Create a tall Joseon military banner (`붉은 수자기 군기`) with lifted vibrant vermilion-crimson
    field, royal indigo panel, bright golden border trim, and gleaming gold `帥` command emblem.
    """
    bx, by, bz = base_pos
    pole_h = 1.68

    parts.append(C.add_chamfered_beam(
        f"{name}_base", size=(0.16, 0.16, 0.08),
        center=(bx, by, bz + 0.04), chamfer=0.012, bevel_long_only=False,
        material=mats["masonry"],
    ))
    for sx in (-1.0, 1.0):
        parts.append(C.add_chamfered_beam(
            f"{name}_brace_{int(sx+1)}", size=(0.028, 0.028, 0.34),
            center=(bx + sx * 0.06, by, bz + 0.18),
            rot_deg=(0.0, -sx * 16.0, 0.0), chamfer=0.004,
            material=mats["timber"],
        ))

    parts.append(C.add_tapered_cylinder(
        f"{name}_pole", 0.025, 0.018, pole_h, vertices=6,
        center=(bx, by, bz + 0.5 * pole_h), bevel_width=0.0,
        material=mats["timber"],
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_tuft", 0.034, 0.018, 0.06, vertices=6,
        center=(bx, by, bz + pole_h + 0.02), bevel_width=0.0,
        material=mats["crimson"],
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_finial", 0.022, 0.003, 0.14, vertices=6,
        center=(bx, by, bz + pole_h + 0.105), bevel_width=0.0,
        material=mats["gold"],
    ))

    cb_z = bz + pole_h - 0.10
    parts.append(C.add_chamfered_beam(
        f"{name}_yard", size=(0.36, 0.026, 0.026),
        center=(bx, by - 0.02, cb_z), chamfer=0.004,
        material=mats["timber"],
    ))

    # Waving Sujagi banner cloth (vibrant crimson border + royal indigo field)
    bm = bmesh.new()
    fw, fh = 0.29, 0.50
    nx, nz = 4, 5
    f_grid, b_grid = [], []
    for iz in range(nz):
        vz = cb_z - 0.015 - fh * (iz / float(nz - 1))
        rf, rb = [], []
        for ix in range(nx):
            ux = -0.5 + ix / float(nx - 1)
            px = bx + ux * fw
            wave = 0.020 * math.sin(ux * 3.2 + iz * 0.85)
            py = by - 0.025 + wave
            rf.append(bm.verts.new((px, py - 0.008, vz)))
            rb.append(bm.verts.new((px, py + 0.008, vz)))
        f_grid.append(rf)
        b_grid.append(rb)

    for iz in range(nz - 1):
        for ix in range(nx - 1):
            is_center = (ix == 1 and iz in (1, 2))
            midx = 1 if is_center else 0
            bm.faces.new((f_grid[iz][ix], f_grid[iz + 1][ix], f_grid[iz + 1][ix + 1], f_grid[iz][ix + 1])).material_index = midx
            bm.faces.new((b_grid[iz][ix], b_grid[iz][ix + 1], b_grid[iz + 1][ix + 1], b_grid[iz + 1][ix])).material_index = midx

    # 3 bottom crimson swallowtail streamers
    bot_z = cb_z - 0.015 - fh
    for ux in (-0.34, 0.0, +0.34):
        sx0 = bx + ux * fw
        vf0 = bm.verts.new((sx0 - 0.032, by - 0.033, bot_z + 0.005))
        vf1 = bm.verts.new((sx0 + 0.032, by - 0.033, bot_z + 0.005))
        vf2 = bm.verts.new((sx0 + 0.008, by - 0.045, bot_z - 0.080))
        vb0 = bm.verts.new((sx0 - 0.032, by - 0.017, bot_z + 0.005))
        vb1 = bm.verts.new((sx0 + 0.032, by - 0.017, bot_z + 0.005))
        vb2 = bm.verts.new((sx0 + 0.008, by - 0.029, bot_z - 0.080))
        bm.faces.new((vf0, vf2, vf1)).material_index = 0
        bm.faces.new((vb0, vb1, vb2)).material_index = 0

    parts.append(C.create_mesh_obj(
        f"{name}_cloth", bm,
        material=[mats["crimson"], mats["indigo"]],
    ))

    # Bright golden perimeter trim & central `帥` command medallion
    for sx_b in (-0.5 * fw, +0.5 * fw):
        parts.append(C.add_chamfered_beam(
            f"{name}_gold_trim_{'L' if sx_b < 0 else 'R'}",
            size=(0.022, 0.024, fh),
            center=(bx + sx_b, by - 0.025, cb_z - 0.015 - 0.5 * fh),
            chamfer=0.002, material=mats["gold"],
        ))
    parts.append(C.add_chamfered_beam(
        f"{name}_gold_trim_top",
        size=(fw + 0.02, 0.024, 0.022),
        center=(bx, by - 0.025, cb_z - 0.024),
        chamfer=0.002, material=mats["gold"],
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_emblem", 0.070, 0.070, 0.032, vertices=8,
        center=(bx, by - 0.025, cb_z - 0.25),
        rot_deg=(90.0, 0.0, 0.0), bevel_width=0.0,
        material=mats["gold"],
    ))


def _add_fire_brazier(
    parts: List[bpy.types.Object],
    name: str,
    pos: Tuple[float, float, float],
    mats: dict,
) -> None:
    """Create a 3-legged cast-iron courtyard fire brazier (`화롯불`) with glowing embers."""
    bx, by, bz = pos
    parts.append(C.add_tapered_cylinder(
        f"{name}_bowl", 0.075, 0.125, 0.11, vertices=8,
        center=(bx, by, bz + 0.145), bevel_width=0.01,
        material=mats["lacquer"],
    ))
    for li in range(3):
        ang = math.radians(30.0 + li * 120.0)
        lx = bx + 0.082 * math.cos(ang)
        ly = by + 0.082 * math.sin(ang)
        parts.append(C.add_chamfered_beam(
            f"{name}_leg_{li}", size=(0.026, 0.026, 0.13),
            center=(lx, ly, bz + 0.065), chamfer=0.004,
            material=mats["lacquer"],
        ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_charcoal", 0.108, 0.092, 0.032, vertices=7,
        center=(bx, by, bz + 0.195), bevel_width=0.0,
        material=mats["charcoal"],
    ))
    for fi, (fx, fy, fh, fr) in enumerate((
        (0.0, 0.0, 0.110, 0.054),
        (-0.032, 0.022, 0.078, 0.036),
        (0.030, -0.020, 0.072, 0.034),
    )):
        parts.append(C.add_tapered_cylinder(
            f"{name}_flame_{fi}", fr, 0.005, fh, vertices=5,
            center=(bx + fx, by + fy, bz + 0.20 + 0.5 * fh),
            bevel_width=0.0, material=mats["ember"],
        ))


def _add_straw_dummy(
    parts: List[bpy.types.Object],
    name: str,
    pos: Tuple[float, float, float],
    rot_z: float,
    mats: dict,
) -> None:
    """Create a Joseon `짚 허수아비 창술 교련대` (straw spear-practice dummy on wooden stake)."""
    dx, dy, dz = pos
    rad = math.radians(rot_z)
    ca, sa = math.cos(rad), math.sin(rad)

    def _w(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        return (dx + lx * ca - ly * sa, dy + lx * sa + ly * ca, dz + lz)

    parts.append(C.add_chamfered_beam(
        f"{name}_base_a", size=(0.28, 0.045, 0.032),
        center=_w(0.0, 0.0, 0.016), rot_deg=(0.0, 0.0, rot_z),
        chamfer=0.005, material=mats["timber"],
    ))
    parts.append(C.add_chamfered_beam(
        f"{name}_base_b", size=(0.045, 0.28, 0.032),
        center=_w(0.0, 0.0, 0.016), rot_deg=(0.0, 0.0, rot_z),
        chamfer=0.005, material=mats["timber"],
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_post", 0.026, 0.022, 0.62, vertices=6,
        center=_w(0.0, 0.0, 0.31), bevel_width=0.0,
        material=mats["timber"],
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_torso", 0.074, 0.084, 0.28, vertices=8,
        center=_w(0.0, 0.0, 0.37), bevel_width=0.015,
        material=mats["straw"],
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_chest_band", 0.088, 0.088, 0.065, vertices=8,
        center=_w(0.0, 0.0, 0.40), bevel_width=0.0,
        material=mats["crimson"],
    ))
    parts.append(C.add_chamfered_beam(
        f"{name}_arm_bar", size=(0.38, 0.036, 0.036),
        center=_w(0.0, 0.0, 0.45), rot_deg=(0.0, 0.0, rot_z),
        chamfer=0.006, material=mats["rope"],
    ))
    for sx in (-0.13, +0.13):
        parts.append(C.add_tapered_cylinder(
            f"{name}_sleeve_{'L' if sx < 0 else 'R'}", 0.036, 0.032, 0.11, vertices=6,
            center=_w(sx, 0.0, 0.45), rot_deg=(0.0, 90.0, rot_z),
            bevel_width=0.0, material=mats["straw"],
        ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_head", 0.052, 0.048, 0.10, vertices=8,
        center=_w(0.0, 0.0, 0.575), bevel_width=0.014,
        material=mats["straw"],
    ))
    parts.append(C.add_conical_hat(
        f"{name}_hat", radius=0.080, height=0.050,
        center=_w(0.0, 0.0, 0.615), rot_deg=(0.0, 0.0, rot_z),
        brim_flat=0.35, segments=8,
        mat_main=mats["rope"], mat_trim=mats["crimson"],
    ))


def _add_covered_armory_rack(
    parts: List[bpy.types.Object],
    name: str,
    center: Tuple[float, float, float],
    mats: dict,
) -> None:
    """
    Create a lean-to timber canopy sheltering a Joseon `환도` (curved saber) rack
    along the front-left (-X) courtyard wall.
    """
    cx, cy, cz = center
    w, l = 0.36, 0.56

    for ix, sx in enumerate((-0.5 * w, +0.5 * w)):
        ph = 0.56 if ix == 0 else 0.45
        for iy, sy in enumerate((-0.5 * l, +0.5 * l)):
            parts.append(C.add_chamfered_beam(
                f"{name}_post_{ix}_{iy}", size=(0.038, 0.038, ph),
                center=(cx + sx, cy + sy, cz + 0.5 * ph),
                chamfer=0.005, material=mats["timber"],
            ))

    parts.append(C.add_chamfered_beam(
        f"{name}_roof", size=(w + 0.12, l + 0.12, 0.038),
        center=(cx + 0.01, cy, cz + 0.515),
        rot_deg=(0.0, 17.0, 0.0),
        chamfer=0.008, bevel_long_only=False,
        material=mats["timber"],
    ))
    for rib_i in range(4):
        ry = cy - 0.5 * l + (rib_i / 3.0) * l
        parts.append(C.add_chamfered_beam(
            f"{name}_rib_{rib_i}", size=(w + 0.13, 0.026, 0.022),
            center=(cx + 0.01, ry, cz + 0.536),
            rot_deg=(0.0, 17.0, 0.0),
            chamfer=0.004, material=mats["ridge"],
        ))

    for rz in (0.14, 0.30):
        parts.append(C.add_chamfered_beam(
            f"{name}_rail_{int(rz*100)}", size=(0.032, l - 0.04, 0.030),
            center=(cx - 0.02, cy, cz + rz),
            chamfer=0.004, material=mats["timber"],
        ))

    # 4 Joseon `환도` sabers resting angled on the rack
    for si in range(4):
        sy = cy - 0.19 + si * 0.126
        parts.append(C.add_chamfered_beam(
            f"{name}_hwando_scab_{si}", size=(0.026, 0.034, 0.34),
            center=(cx + 0.03, sy, cz + 0.21),
            rot_deg=(0.0, -14.0, 0.0), chamfer=0.004,
            material=mats["crimson"],
        ))
        parts.append(C.add_chamfered_beam(
            f"{name}_hwando_guard_{si}", size=(0.046, 0.046, 0.018),
            center=(cx - 0.012, sy, cz + 0.37),
            rot_deg=(0.0, -14.0, 0.0), chamfer=0.003, bevel_long_only=False,
            material=mats["gold"],
        ))
        parts.append(C.add_chamfered_beam(
            f"{name}_hwando_hilt_{si}", size=(0.022, 0.028, 0.11),
            center=(cx - 0.028, sy, cz + 0.425),
            rot_deg=(0.0, -14.0, 0.0), chamfer=0.003,
            material=mats["steel"],
        ))


def _create_oval_deungpae_shield(
    name: str,
    width: float,
    height: float,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    mat_rattan: bpy.types.Material,
    mat_rim: bpy.types.Material,
    mat_boss: bpy.types.Material,
) -> bpy.types.Object:
    """
    Sculpt a domed oval Joseon `등패` infantry shield facing +X in local space:
      - Raised outer dark/crimson timber rim band (`테두리`)
      - Convex woven rattan/bamboo body (`등나무 방패면`)
      - Raised gleaming golden central boss medallion (`방패 두정/문양`).
    """
    bm = bmesh.new()
    segs = 10
    ry = 0.5 * float(width)
    rz = 0.5 * float(height)

    # Concentric elliptical rings (x = dome height, y = width, z = height)
    # Rings: back_outer -> front_outer_rim -> front_inner_rim -> mid_dome -> boss_base -> boss_cap
    ring_specs = [
        (0.000, 1.00, 1.00),
        (0.026, 1.00, 1.00),
        (0.030, 0.82, 0.84),
        (0.044, 0.34, 0.30),
        (0.062, 0.24, 0.20),
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    for x_off, sy_f, sz_f in ring_specs:
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / float(segs)
            ca, sa = math.cos(ang), math.sin(ang)
            row.append(bm.verts.new((x_off, ry * sy_f * ca, rz * sz_f * sa)))
        rings.append(row)

    apex_front = bm.verts.new((0.072, 0.0, 0.0))
    apex_back = bm.verts.new((-0.004, 0.0, 0.0))

    # Ring-to-ring quads: 0->1 & 1->2 = rim (mat 1), 2->3 = rattan body (mat 0), 3->4 = gold boss (mat 2)
    ring_mats = [1, 1, 0, 2]
    for ri in range(len(rings) - 1):
        midx = ring_mats[ri]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = midx

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[-1][i], rings[-1][ni], apex_front)).material_index = 2
        bm.faces.new((rings[0][ni], rings[0][i], apex_back)).material_index = 0

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_rattan, mat_rim, mat_boss])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_deungpae_shield_rack(
    parts: List[bpy.types.Object],
    name: str,
    center: Tuple[float, float, float],
    mats: dict,
) -> None:
    """
    Create a Joseon shield rack holding 3 distinct oval `등패` shields leaning side-by-side
    with visible crimson/timber rim trim and gleaming gold central boss emblems.
    """
    cx, cy, cz = center
    rack_len = 0.80
    parts.append(C.add_chamfered_beam(
        f"{name}_rail_bot", size=(0.14, rack_len, 0.034),
        center=(cx + 0.03, cy, cz + 0.017), chamfer=0.005,
        material=mats["timber"],
    ))
    parts.append(C.add_chamfered_beam(
        f"{name}_rail_back", size=(0.036, rack_len - 0.02, 0.036),
        center=(cx - 0.05, cy, cz + 0.25), chamfer=0.005,
        material=mats["timber"],
    ))

    # 3 distinct oval Joseon `등패` shields side-by-side along the -X wall
    for idx, sy_off in enumerate((-0.26, 0.0, +0.26)):
        rim_mat = mats["crimson"] if idx == 1 else mats["timber"]
        parts.append(_create_oval_deungpae_shield(
            f"{name}_oval_deungpae_{idx}",
            width=0.23,
            height=0.42,
            center=(cx + 0.015, cy + sy_off, cz + 0.215),
            rot_deg=(0.0, -15.0, 0.0),
            mat_rattan=mats["straw"],
            mat_rim=rim_mat,
            mat_boss=mats["gold"],
        ))


def _create_spearhead_blade(
    name: str,
    width: float,
    length: float,
    center: Tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Create a wide, crisp 4-facet diamond steel Joseon `장창 창날` spearhead."""
    bm = bmesh.new()
    hw = 0.5 * float(width)
    ht = 0.36 * hw
    hl = float(length)

    v_base = bm.verts.new((0.0, 0.0, 0.0))
    v_l = bm.verts.new((-hw, 0.0, 0.28 * hl))
    v_r = bm.verts.new((+hw, 0.0, 0.28 * hl))
    v_f = bm.verts.new((0.0, -ht, 0.28 * hl))
    v_b = bm.verts.new((0.0, +ht, 0.28 * hl))
    v_tip = bm.verts.new((0.0, 0.0, hl))

    for tri in (
        (v_base, v_f, v_r),
        (v_base, v_r, v_b),
        (v_base, v_b, v_l),
        (v_base, v_l, v_f),
        (v_f, v_tip, v_r),
        (v_r, v_tip, v_b),
        (v_b, v_tip, v_l),
        (v_l, v_tip, v_f),
    ):
        bm.faces.new(tri)

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_jangchang_spear_rack(
    parts: List[bpy.types.Object],
    name: str,
    center: Tuple[float, float, float],
    rot_z: float,
    mats: dict,
) -> None:
    """
    Create an upright Joseon `장창` pike rack with 5 thick RTS-readable spear shafts,
    red horsehair tassels, and wide gleaming steel diamond spearheads (`창날`).
    """
    cx, cy, cz = center
    rad = math.radians(rot_z)
    ca, sa = math.cos(rad), math.sin(rad)

    def _w(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, cz + lz)

    rack_w = 0.56
    for sx in (-0.5 * rack_w, +0.5 * rack_w):
        parts.append(C.add_chamfered_beam(
            f"{name}_foot_{'L' if sx < 0 else 'R'}", size=(0.046, 0.20, 0.036),
            center=_w(sx, 0.0, 0.018), rot_deg=(0.0, 0.0, rot_z),
            chamfer=0.005, material=mats["timber"],
        ))
        parts.append(C.add_chamfered_beam(
            f"{name}_upright_{'L' if sx < 0 else 'R'}", size=(0.042, 0.046, 0.40),
            center=_w(sx, 0.0, 0.21), rot_deg=(0.0, 0.0, rot_z),
            chamfer=0.005, material=mats["timber"],
        ))
    for rz in (0.11, 0.35):
        parts.append(C.add_chamfered_beam(
            f"{name}_bar_{int(rz*100)}", size=(rack_w + 0.06, 0.044, 0.036),
            center=_w(0.0, 0.0, rz), rot_deg=(0.0, 0.0, rot_z),
            chamfer=0.004, material=mats["timber"],
        ))

    # 5 thick RTS-readable `장창` pikes rising boldly above the wall coping
    for i in range(5):
        lx = -0.21 + i * 0.105
        sh_h = 0.90 + (0.04 if i % 2 == 1 else 0.0)
        parts.append(C.add_tapered_cylinder(
            f"{name}_shaft_{i}", 0.029, 0.025, sh_h, vertices=6,
            center=_w(lx, 0.0, 0.02 + 0.5 * sh_h),
            bevel_width=0.0, material=mats["spear_wood"],
        ))
        parts.append(C.add_tapered_cylinder(
            f"{name}_tassel_{i}", 0.042, 0.024, 0.068, vertices=6,
            center=_w(lx, 0.0, 0.02 + sh_h + 0.015),
            bevel_width=0.0, material=mats["crimson"],
        ))
        parts.append(_create_spearhead_blade(
            f"{name}_blade_{i}",
            width=0.072,
            length=0.19,
            center=_w(lx, 0.0, 0.02 + sh_h + 0.040),
            material=mats["steel"],
        ))


def _add_archery_target(
    parts: List[bpy.types.Object],
    name: str,
    pos: Tuple[float, float, float],
    rot_z: float,
    mats: dict,
) -> None:
    """
    Create a traditional Joseon `활 과녁` (archery target board on angled A-frame easel)
    with flush concentric green/red/gold bullseye rings and 2 arrows embedded in the bullseye.
    """
    world_xf = Matrix.Translation(Vector(pos)) @ Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    tilt_xf = Matrix.Translation((0.0, 0.0, 0.34)) @ Euler((math.radians(-12.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()

    def _place_local(obj: bpy.types.Object, local_m: Matrix) -> bpy.types.Object:
        obj.data.transform(world_xf @ local_m)
        obj.data.update()
        return obj

    for sx in (-0.17, +0.17):
        leg = C.add_chamfered_beam(
            f"{name}_leg_{'L' if sx < 0 else 'R'}", size=(0.034, 0.034, 0.58),
            center=(0.0, 0.0, 0.0), chamfer=0.005, material=mats["timber"],
        )
        m_leg = Matrix.Translation((sx, 0.02, 0.28)) @ Euler((math.radians(-12.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
        parts.append(_place_local(leg, m_leg))

    prop = C.add_chamfered_beam(
        f"{name}_back_prop", size=(0.032, 0.032, 0.52),
        center=(0.0, 0.0, 0.0), chamfer=0.005, material=mats["timber"],
    )
    m_prop = Matrix.Translation((0.0, 0.17, 0.24)) @ Euler((math.radians(24.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    parts.append(_place_local(prop, m_prop))

    frm = C.add_chamfered_beam(
        f"{name}_frame", size=(0.40, 0.038, 0.46),
        center=(0.0, 0.0, 0.0), chamfer=0.008, bevel_long_only=False, material=mats["timber"],
    )
    parts.append(_place_local(frm, tilt_xf))

    face = C.add_chamfered_beam(
        f"{name}_white_face", size=(0.34, 0.044, 0.40),
        center=(0.0, -0.004, 0.0), chamfer=0.004, bevel_long_only=False, material=mats["plaster"],
    )
    parts.append(_place_local(face, tilt_xf))

    disc_rot = Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    for r_name, rad_c, y_off, mat_k in (
        ("ring_green", 0.140, -0.025, "dancheong_green"),
        ("ring_red", 0.092, -0.030, "dancheong_red"),
        ("bullseye_gold", 0.044, -0.035, "gold"),
    ):
        disc = C.add_tapered_cylinder(
            f"{name}_{r_name}", rad_c, rad_c, 0.012, vertices=10,
            center=(0.0, 0.0, 0.0), bevel_width=0.0, material=mats[mat_k],
        )
        parts.append(_place_local(disc, tilt_xf @ Matrix.Translation((0.0, y_off, 0.0)) @ disc_rot))

    for ai, (ax, az_off) in enumerate(((0.016, 0.015), (-0.030, -0.022))):
        arr = C.add_tapered_cylinder(
            f"{name}_arrow_{ai}", 0.009, 0.009, 0.22, vertices=5,
            center=(0.0, 0.0, 0.0), bevel_width=0.0, material=mats["spear_wood"],
        )
        parts.append(_place_local(arr, tilt_xf @ Matrix.Translation((ax, -0.13, az_off)) @ disc_rot))
        flt = C.add_chamfered_beam(
            f"{name}_fletch_{ai}", size=(0.028, 0.055, 0.028),
            center=(ax, -0.22, az_off), chamfer=0.002, bevel_long_only=False, material=mats["feather"],
        )
        parts.append(_place_local(flt, tilt_xf))


# ==============================================================================
# MAIN ASSET BUILDER — `build_soldiers_center`
# ==============================================================================

def build_soldiers_center(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    C.reset_scene()
    max_tris = 2500

    # Custom high-readability PBR materials tuned for 40.3° RTS camera clarity
    mats = {
        "giwa": _make_corrugated_giwa_material("mat_joseon_giwa_corrugated"),
        "masonry": _make_granite_masonry_material("mat_joseon_granite_masonry"),
        "granite": C.custom_pbr_material(
            "mat_joseon_granite_cap", base_hex="#B5AFA3", metallic=0.02, roughness=0.76,
            noise_scale=16.0, color_var=0.18, bump_strength=0.24, voronoi_mix=0.36, ao_mix=0.08,
        ),
        "dark_granite": C.custom_pbr_material(
            "mat_joseon_dark_granite", base_hex="#63605B", metallic=0.03, roughness=0.82,
            noise_scale=16.0, color_var=0.22, bump_strength=0.28, voronoi_mix=0.40, ao_mix=0.10,
        ),
        "ridge": C.custom_pbr_material(
            "mat_joseon_giwa_ridge_lifted", base_hex="#768191", metallic=0.12, roughness=0.42,
            noise_scale=18.0, color_var=0.14, bump_strength=0.22, voronoi_mix=0.24, ao_mix=0.06,
        ),
        "earth": C.custom_pbr_material(
            "mat_joseon_drill_yard_sand", base_hex="#E2CA9B", metallic=0.0, roughness=0.88,
            noise_scale=20.0, color_var=0.13, bump_strength=0.20, voronoi_mix=0.22, ao_mix=0.03,
        ),
        "plaster": C.custom_pbr_material(
            "mat_joseon_hanok_plaster", base_hex="#ECE7DA", metallic=0.0, roughness=0.78,
            noise_scale=14.0, color_var=0.10, bump_strength=0.12, voronoi_mix=0.12, ao_mix=0.08,
        ),
        "dancheong_red": C.custom_pbr_material(
            "mat_joseon_dancheong_red_lifted", base_hex="#C43D30", metallic=0.04, roughness=0.45,
            noise_scale=16.0, color_var=0.14, bump_strength=0.12, voronoi_mix=0.10, ao_mix=0.07,
        ),
        "dancheong_green": C.custom_pbr_material(
            "mat_joseon_dancheong_green_lifted", base_hex="#358E75", metallic=0.04, roughness=0.48,
            noise_scale=16.0, color_var=0.16, bump_strength=0.12, voronoi_mix=0.10, ao_mix=0.07,
        ),
        "gold": C.custom_pbr_material(
            "mat_joseon_gold_gleam", base_hex="#F7C948", metallic=0.82, roughness=0.22,
            noise_scale=16.0, color_var=0.12, bump_strength=0.08, voronoi_mix=0.08,
            emission_hex="#D9A124", emission_strength=0.22, ao_mix=0.04,
        ),
        "timber": C.custom_pbr_material(
            "mat_joseon_red_pine_lifted", base_hex="#8C5335", metallic=0.0, roughness=0.62,
            noise_scale=16.0, color_var=0.18, bump_strength=0.22, voronoi_mix=0.10, ao_mix=0.07,
        ),
        "spear_wood": C.custom_pbr_material(
            "mat_joseon_spear_shaft", base_hex="#B37D43", metallic=0.02, roughness=0.52,
            noise_scale=18.0, color_var=0.14, bump_strength=0.14, voronoi_mix=0.08, ao_mix=0.04,
        ),
        "lantern_amber": C.custom_pbr_material(
            "mat_joseon_chorong_amber", base_hex="#FF8400", metallic=0.0, roughness=0.88,
            noise_scale=18.0, color_var=0.06, bump_strength=0.04, voronoi_mix=0.04,
            emission_hex="#FF6E00", emission_strength=1.95, ao_mix=0.0,
        ),
        "hanji_door": C.custom_pbr_material(
            "mat_joseon_hanji_warm_door", base_hex="#F2C87C", metallic=0.0, roughness=0.72,
            noise_scale=20.0, color_var=0.08, bump_strength=0.06, voronoi_mix=0.06,
            emission_hex="#EB9E38", emission_strength=0.75, ao_mix=0.03,
        ),
        "straw": C.custom_pbr_material(
            "mat_joseon_rattan_straw", base_hex="#D4AA60", metallic=0.0, roughness=0.84,
            noise_scale=26.0, color_var=0.20, bump_strength=0.28, voronoi_mix=0.16, ao_mix=0.06,
        ),
        "rope": C.get_pbr_material("straw_sack"),
        "crimson": C.custom_pbr_material(
            "mat_joseon_sujagi_crimson", base_hex="#DC352B", metallic=0.04, roughness=0.56,
            noise_scale=20.0, color_var=0.14, bump_strength=0.14, voronoi_mix=0.10,
            emission_hex="#C4251C", emission_strength=0.28, ao_mix=0.03,
        ),
        "indigo": C.custom_pbr_material(
            "mat_joseon_sujagi_indigo", base_hex="#3E619C", metallic=0.02, roughness=0.68,
            noise_scale=20.0, color_var=0.14, bump_strength=0.14, voronoi_mix=0.10,
            emission_hex="#284272", emission_strength=0.16, ao_mix=0.04,
        ),
        "feather": C.get_pbr_material("feather_white"),
        "steel": C.custom_pbr_material(
            "mat_joseon_gleaming_steel", base_hex="#EDF2F7", metallic=0.82, roughness=0.16,
            noise_scale=20.0, color_var=0.08, bump_strength=0.04, voronoi_mix=0.06,
            emission_hex="#B8C8DC", emission_strength=0.16, ao_mix=0.02,
        ),
        "lacquer": C.get_pbr_material("ashigaru_lacquer"),
        "ember": C.custom_pbr_material(
            "mat_joseon_brazier_flame", base_hex="#FF4800", metallic=0.0, roughness=0.80,
            noise_scale=14.0, color_var=0.18, bump_strength=0.12, voronoi_mix=0.30,
            emission_hex="#FF5200", emission_strength=2.25, ao_mix=0.0,
        ),
        "charcoal": C.get_pbr_material("ash_charcoal"),
    }

    parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 1. BRIGHT SANDY-OCHRE DRILL YARD (`연병장 마당`, strictly inside 3.0m x 3.0m)
    # --------------------------------------------------------------------------
    base_h = 0.045
    parts.append(C.add_chamfered_beam(
        "courtyard_curb", size=(2.92, 2.92, base_h),
        center=(0.0, 0.0, 0.5 * base_h),
        chamfer=0.012, bevel_long_only=False,
        material=mats["masonry"],
    ))
    parts.append(C.add_chamfered_beam(
        "courtyard_earth", size=(2.78, 2.78, 0.016),
        center=(0.0, 0.0, base_h + 0.004),
        chamfer=0.005, bevel_long_only=False,
        material=mats["earth"],
    ))
    z0 = base_h + 0.010

    # Clean granite threshold slab ONLY under the front gate portal (no clutter mats in yard!)
    parts.append(C.add_chamfered_beam(
        "gate_threshold_slab", size=(0.82, 0.30, 0.016),
        center=(0.0, -1.27, z0 + 0.005),
        chamfer=0.005, bevel_long_only=False,
        material=mats["granite"],
    ))

    # --------------------------------------------------------------------------
    # 2. PERIMETER JOSEON COMPOUND WALLS (`돌담 석축 · 회벽 · 기와 담장`)
    # --------------------------------------------------------------------------
    wx = 1.33
    wy_front = -1.31
    wy_back = +1.33

    _add_compound_wall_segment(parts, "wall_front_L", (-wx, wy_front), (-0.43, wy_front), z0, mats)
    _add_compound_wall_segment(parts, "wall_front_R", (+0.43, wy_front), (+wx, wy_front), z0, mats)
    _add_compound_wall_segment(parts, "wall_left", (-wx, wy_front), (-wx, wy_back), z0, mats)
    _add_compound_wall_segment(parts, "wall_right", (+wx, wy_front), (+wx, wy_back), z0, mats)
    _add_compound_wall_segment(parts, "wall_back_L", (-wx, wy_back), (-1.02, wy_back), z0, mats)
    _add_compound_wall_segment(parts, "wall_back_R", (+1.02, wy_back), (+wx, wy_back), z0, mats)

    # 4 corner ashlar granite piers with contrasting cap stones
    for ci, (cx_p, cy_p) in enumerate((
        (-wx, wy_front), (+wx, wy_front), (-wx, wy_back), (+wx, wy_back),
    )):
        parts.append(C.add_chamfered_beam(
            f"corner_pier_{ci}", size=(0.180, 0.180, 0.60),
            center=(cx_p, cy_p, z0 + 0.30),
            chamfer=0.012, bevel_long_only=False,
            material=mats["masonry"],
        ))
        parts.append(C.add_chamfered_beam(
            f"corner_cap_{ci}", size=(0.245, 0.245, 0.058),
            center=(cx_p, cy_p, z0 + 0.628),
            chamfer=0.012, bevel_long_only=False,
            material=mats["ridge"],
        ))

    # --------------------------------------------------------------------------
    # 3. ELEVATED MILITARY GATEHOUSE (`솟을 군문`, centered at (0.0, -1.23))
    # --------------------------------------------------------------------------
    gy = -1.23
    gate_col_h = 0.86
    for gi, (gx_c, gy_c) in enumerate((
        (-0.40, gy - 0.10), (+0.40, gy - 0.10),
        (-0.40, gy + 0.10), (+0.40, gy + 0.10),
    )):
        parts.append(C.add_tapered_cylinder(
            f"gate_juchut_{gi}", 0.072, 0.058, 0.075, vertices=6,
            center=(gx_c, gy_c, z0 + 0.037), bevel_width=0.0,
            material=mats["granite"],
        ))
        parts.append(C.add_tapered_cylinder(
            f"gate_col_{gi}", 0.052, 0.046, gate_col_h, vertices=7,
            center=(gx_c, gy_c, z0 + 0.07 + 0.5 * gate_col_h), bevel_width=0.0,
            material=mats["dancheong_red"],
        ))

    for side_s in (-1.0, 1.0):
        parts.append(C.add_chamfered_beam(
            f"gate_jamb_{'L' if side_s < 0 else 'R'}", size=(0.045, 0.19, gate_col_h - 0.12),
            center=(side_s * 0.38, gy, z0 + 0.07 + 0.5 * (gate_col_h - 0.12)),
            chamfer=0.006, material=mats["timber"],
        ))
        parts.append(C.add_chamfered_beam(
            f"gate_door_{'L' if side_s < 0 else 'R'}", size=(0.18, 0.038, 0.64),
            center=(side_s * 0.34, gy + 0.08, z0 + 0.36),
            rot_deg=(0.0, 0.0, side_s * 82.0),
            chamfer=0.006, bevel_long_only=False,
            material=mats["timber"],
        ))

    parts.append(C.add_chamfered_beam(
        "gate_lintel", size=(0.94, 0.24, 0.065),
        center=(0.0, gy, z0 + 0.78), chamfer=0.008,
        material=mats["timber"],
    ))
    parts.append(C.add_chamfered_beam(
        "gate_dancheong_frieze", size=(1.00, 0.28, 0.085),
        center=(0.0, gy, z0 + 0.87), chamfer=0.010,
        material=mats["dancheong_green"],
    ))
    parts.append(C.add_chamfered_beam(
        "gate_dancheong_top", size=(1.04, 0.31, 0.048),
        center=(0.0, gy, z0 + 0.935), chamfer=0.008,
        material=mats["dancheong_red"],
    ))

    # Sweeping `솟을문 팔작지붕` with corrugated Giwa tiles & lifted ridge caps
    parts.append(C.add_paljak_giwa_roof(
        "gate_paljak_roof",
        width=1.24,
        depth=0.52,
        height=0.31,
        base_z=z0 + 0.95,
        center_xy=(0.0, gy),
        eave_lift=0.080,
        gable_ratio=0.52,
        thickness=0.058,
        mat_tile=mats["giwa"],
        mat_ridge=mats["ridge"],
        mat_soffit=mats["dancheong_green"],
    ))

    # 2 Warm glowing amber `초롱불` lanterns flanking the gate front pillars
    _add_hanji_lantern(parts, "gate_lantern_L", (-0.43, gy - 0.17, z0 + 0.65), mats)
    _add_hanji_lantern(parts, "gate_lantern_R", (+0.43, gy - 0.17, z0 + 0.65), mats)

    # --------------------------------------------------------------------------
    # 4. TWIN JOSEON COMMAND BANNERS (`붉은 수자기 군기`, flanking gate)
    # --------------------------------------------------------------------------
    _add_sujagi_banner(parts, "sujagi_L", (-0.82, wy_front - 0.02, z0), mats)
    _add_sujagi_banner(parts, "sujagi_R", (+0.82, wy_front - 0.02, z0), mats)

    # --------------------------------------------------------------------------
    # 5. MAIN BARRACKS & COMMAND HALL (`단청 팔작지붕 장청 본채`, at (0.0, +0.78))
    # --------------------------------------------------------------------------
    hy = +0.78
    plinth_h = 0.27
    parts.extend(C.add_granite_plinth(
        "main_hall_plinth",
        width=2.08,
        depth=1.06,
        height=plinth_h,
        base_z=z0,
        center_xy=(0.0, hy + 0.04),
        batter=0.028,
        steps_front=3,
        step_width=0.52,
        mat_granite=mats["granite"],
        mat_dark_stone=mats["masonry"],
    ))

    # Physical 3D `장대석` granite quoin/pilaster blocks along plinth front & rear courses
    for qi, qx in enumerate((-1.02, -0.50, +0.50, +1.02)):
        parts.append(C.add_chamfered_beam(
            f"plinth_quoin_f_{qi}", size=(0.085, 0.045, plinth_h * 0.80),
            center=(qx, hy - 0.48, z0 + 0.5 * plinth_h * 0.80),
            chamfer=0.008, bevel_long_only=False,
            material=mats["granite"] if qi % 2 == 0 else mats["dark_granite"],
        ))
        parts.append(C.add_chamfered_beam(
            f"plinth_quoin_b_{qi}", size=(0.085, 0.045, plinth_h * 0.80),
            center=(qx, hy + 0.56, z0 + 0.5 * plinth_h * 0.80),
            chamfer=0.008, bevel_long_only=False,
            material=mats["granite"] if qi % 2 == 1 else mats["dark_granite"],
        ))

    for sx in (-0.295, +0.295):
        parts.append(C.add_chamfered_beam(
            f"stair_cheek_{'L' if sx < 0 else 'R'}",
            size=(0.078, 0.44, 0.16),
            center=(sx, hy - 0.63, z0 + 0.11),
            rot_deg=(22.0, 0.0, 0.0),
            chamfer=0.010, bevel_long_only=False,
            material=mats["granite"],
        ))

    # Raised wooden veranda floor (`우물마루`)
    z_maru = z0 + plinth_h
    parts.append(C.add_chamfered_beam(
        "main_hall_maru", size=(1.98, 0.96, 0.042),
        center=(0.0, hy + 0.03, z_maru + 0.021),
        chamfer=0.008, bevel_long_only=False,
        material=mats["timber"],
    ))

    z_col_base = z_maru + 0.042
    col_h = 0.78
    col_xs = (-0.90, -0.45, 0.0, +0.45, +0.90)
    col_y_front = hy - 0.38
    col_y_back = hy + 0.44

    col_coords: List[Tuple[float, float]] = []
    for cx_i in col_xs:
        col_coords.append((cx_i, col_y_front))
        col_coords.append((cx_i, col_y_back))
    col_coords.append((-0.90, hy + 0.03))
    col_coords.append((+0.90, hy + 0.03))

    for idx, (ccx, ccy) in enumerate(col_coords):
        parts.append(C.add_tapered_cylinder(
            f"hall_juchut_{idx}", 0.068, 0.056, 0.048, vertices=6,
            center=(ccx, ccy, z_col_base + 0.024), bevel_width=0.0,
            material=mats["granite"],
        ))
        parts.append(C.add_tapered_cylinder(
            f"hall_col_{idx}", 0.052, 0.046, col_h, vertices=7,
            center=(ccx, ccy, z_col_base + 0.045 + 0.5 * col_h), bevel_width=0.0,
            material=mats["dancheong_red"],
        ))

    # Ornate front & side veranda `계자난간` balustrades
    rail_z = z_col_base + 0.21
    for side_s in (-1.0, 1.0):
        rx_mid = side_s * 0.60
        parts.append(C.add_chamfered_beam(
            f"front_rail_top_{'L' if side_s < 0 else 'R'}", size=(0.64, 0.036, 0.032),
            center=(rx_mid, col_y_front, rail_z), chamfer=0.005,
            material=mats["dancheong_red"],
        ))
        parts.append(C.add_chamfered_beam(
            f"front_rail_mid_{'L' if side_s < 0 else 'R'}", size=(0.64, 0.026, 0.024),
            center=(rx_mid, col_y_front, rail_z - 0.10), chamfer=0.004,
            material=mats["dancheong_green"],
        ))
        for bp_x in (side_s * 0.30, side_s * 0.60):
            parts.append(C.add_chamfered_beam(
                f"front_baluster_{int(bp_x*100)}", size=(0.034, 0.034, 0.22),
                center=(bp_x, col_y_front, z_col_base + 0.11), chamfer=0.004,
                material=mats["dancheong_red"],
            ))
        parts.append(C.add_chamfered_beam(
            f"side_rail_top_{'L' if side_s < 0 else 'R'}", size=(0.036, 0.42, 0.032),
            center=(side_s * 0.90, hy - 0.17, rail_z), chamfer=0.005,
            material=mats["dancheong_red"],
        ))
        parts.append(C.add_chamfered_beam(
            f"side_rail_mid_{'L' if side_s < 0 else 'R'}", size=(0.026, 0.42, 0.024),
            center=(side_s * 0.90, hy - 0.17, rail_z - 0.10), chamfer=0.004,
            material=mats["dancheong_green"],
        ))

    # Inner Command Room (`방 / 분합문`)
    room_y0 = hy - 0.04
    room_y1 = col_y_back - 0.01
    room_yc = 0.5 * (room_y0 + room_y1)
    room_d = room_y1 - room_y0
    room_h = col_h + 0.02

    parts.append(C.add_chamfered_beam(
        "hall_room_plaster", size=(1.76, room_d, room_h),
        center=(0.0, room_yc, z_col_base + 0.03 + 0.5 * room_h),
        chamfer=0.006, material=mats["plaster"],
    ))
    for bz_off, m_key in ((0.11, "timber"), (0.24, "dancheong_green"), (room_h - 0.04, "timber")):
        parts.append(C.add_chamfered_beam(
            f"hall_room_band_{int(bz_off*100)}", size=(1.80, room_d + 0.03, 0.040),
            center=(0.0, room_yc, z_col_base + 0.03 + bz_off),
            chamfer=0.005, material=mats["timber"] if m_key == "timber" else mats["dancheong_green"],
        ))

    for bi, bx_bay in enumerate((-0.675, -0.225, +0.225, +0.675)):
        parts.append(C.add_chamfered_beam(
            f"hall_door_frame_{bi}", size=(0.36, 0.036, 0.48),
            center=(bx_bay, room_y0 - 0.005, z_col_base + 0.52),
            chamfer=0.005, bevel_long_only=False,
            material=mats["timber"],
        ))
        parts.append(C.add_chamfered_beam(
            f"hall_door_hanji_{bi}", size=(0.29, 0.042, 0.41),
            center=(bx_bay, room_y0 - 0.006, z_col_base + 0.52),
            chamfer=0.003, bevel_long_only=False,
            material=mats["hanji_door"] if bi in (1, 2) else mats["plaster"],
        ))
        parts.append(C.add_chamfered_beam(
            f"hall_door_mullion_{bi}", size=(0.022, 0.048, 0.44),
            center=(bx_bay, room_y0 - 0.007, z_col_base + 0.52),
            chamfer=0.002, material=mats["timber"],
        ))
        parts.append(C.add_chamfered_beam(
            f"hall_rear_win_frame_{bi}", size=(0.30, 0.034, 0.22),
            center=(bx_bay, room_y1 + 0.006, z_col_base + 0.58),
            chamfer=0.004, bevel_long_only=False,
            material=mats["timber"],
        ))
        parts.append(C.add_chamfered_beam(
            f"hall_rear_win_pane_{bi}", size=(0.24, 0.040, 0.16),
            center=(bx_bay, room_y1 + 0.007, z_col_base + 0.58),
            chamfer=0.003, bevel_long_only=False,
            material=mats["hanji_door"] if bi in (1, 2) else mats["timber"],
        ))

    # Multi-layered `단청` Entablature & `공포` Bracket System
    z_ent = z_col_base + 0.045 + col_h
    parts.append(C.add_chamfered_beam(
        "hall_changbang_green", size=(1.92, 0.90, 0.068),
        center=(0.0, hy + 0.03, z_ent + 0.032),
        chamfer=0.008, bevel_long_only=False,
        material=mats["dancheong_green"],
    ))
    parts.append(C.add_chamfered_beam(
        "hall_pyeongbang_red", size=(2.02, 1.00, 0.062),
        center=(0.0, hy + 0.03, z_ent + 0.095),
        chamfer=0.008, bevel_long_only=False,
        material=mats["dancheong_red"],
    ))
    for b_idx, bx_p in enumerate(col_xs):
        parts.append(C.add_chamfered_beam(
            f"hall_gongpo_fb_{b_idx}", size=(0.14, 1.12, 0.058),
            center=(bx_p, hy + 0.03, z_ent + 0.135),
            chamfer=0.006, bevel_long_only=False,
            material=mats["dancheong_green"] if b_idx % 2 == 0 else mats["gold"],
        ))

    # Grand Sweeping `팔작지붕` Main Giwa Roof (corrugated shader + lifted silver-slate ridges)
    z_roof_main = z_ent + 0.145
    roof_yc = hy + 0.02
    parts.append(C.add_paljak_giwa_roof(
        "main_hall_paljak_roof",
        width=2.44,
        depth=1.22,
        height=0.58,
        base_z=z_roof_main,
        center_xy=(0.0, roof_yc),
        eave_lift=0.125,
        gable_ratio=0.46,
        thickness=0.078,
        mat_tile=mats["giwa"],
        mat_ridge=mats["ridge"],
        mat_soffit=mats["dancheong_green"],
    ))

    # Recessed `합각` gable triangles + exact-fit `박공` bargeboards framing the Paljak gable cutout
    for sx in (-1.0, 1.0):
        side_tag = "L" if sx < 0 else "R"
        gx_in, gx_out = sx * 0.50, sx * 0.548
        dy_b = 0.27
        zb = z_roof_main + 0.26
        zt = z_roof_main + 0.56

        bm_hg = bmesh.new()
        vi0 = bm_hg.verts.new((gx_in, roof_yc - dy_b, zb))
        vi1 = bm_hg.verts.new((gx_in, roof_yc + dy_b, zb))
        vi2 = bm_hg.verts.new((gx_in, roof_yc, zt))
        vo0 = bm_hg.verts.new((gx_out, roof_yc - dy_b, zb))
        vo1 = bm_hg.verts.new((gx_out, roof_yc + dy_b, zb))
        vo2 = bm_hg.verts.new((gx_out, roof_yc, zt))
        if sx > 0:
            bm_hg.faces.new((vo0, vo1, vo2)).material_index = 0
            bm_hg.faces.new((vi1, vi0, vi2)).material_index = 0
        else:
            bm_hg.faces.new((vo1, vo0, vo2)).material_index = 0
            bm_hg.faces.new((vi0, vi1, vi2)).material_index = 0
        for q_hg in ((vi0, vo0, vo1, vi1), (vi1, vo1, vo2, vi2), (vi2, vo2, vo0, vi0)):
            bm_hg.faces.new(q_hg).material_index = 1
        parts.append(C.create_mesh_obj(
            f"hall_hapgak_{side_tag}", bm_hg,
            material=[mats["plaster"], mats["timber"]],
        ))

        # Horizontal base tie-beam + angled `박공` bargeboards hugging the exact Paljak gable roof edge
        parts.append(C.add_chamfered_beam(
            f"hall_hapgak_sill_{side_tag}",
            size=(0.056, 2.0 * dy_b + 0.04, 0.036),
            center=(sx * 0.548, roof_yc, zb - 0.012),
            chamfer=0.005, material=mats["timber"],
        ))
        slope_len = math.hypot(dy_b + 0.02, zt - zb + 0.02)
        slope_deg = math.degrees(math.atan2(zt - zb, dy_b))
        for sy_g in (-1.0, 1.0):
            g_tag = "F" if sy_g < 0 else "B"
            yc_mid = roof_yc + sy_g * (0.5 * dy_b)
            zc_mid = 0.5 * (zb + zt)
            parts.append(C.add_chamfered_beam(
                f"hall_bakgong_{side_tag}_{g_tag}",
                size=(0.052, slope_len, 0.048),
                center=(sx * 0.558, yc_mid, zc_mid),
                rot_deg=(-sy_g * slope_deg, 0.0, 0.0),
                chamfer=0.006, material=mats["plaster"],
            ))
            parts.append(C.add_chamfered_beam(
                f"hall_naerim_{side_tag}_{g_tag}",
                size=(0.058, slope_len + 0.02, 0.038),
                center=(sx * 0.562, yc_mid, zc_mid + 0.034),
                rot_deg=(-sy_g * slope_deg, 0.0, 0.0),
                chamfer=0.006, material=mats["ridge"],
            ))

    # 4 Warm glowing amber `초롱불` lanterns hanging under the 4 upturned corner eaves
    for li, (lx_e, ly_e) in enumerate((
        (-1.08, hy - 0.48), (+1.08, hy - 0.48),
        (-1.08, hy + 0.52), (+1.08, hy + 0.52),
    )):
        _add_hanji_lantern(parts, f"hall_lantern_{li}", (lx_e, ly_e, z_roof_main - 0.03), mats)

    # --------------------------------------------------------------------------
    # 6. COURTYARD DRILL-GROUND & ARMORY PROPS (`연병장 무기 거치대 · 교련 기구`)
    # --------------------------------------------------------------------------
    # A. Covered `환도` saber & armory lean-to rack along front-left (-X) wall
    _add_covered_armory_rack(parts, "armory_shed", (-1.04, -0.82, z0), mats)

    # B. 3 Distinct oval `등패` shields on rack along mid-left (-X) wall (all 3 clearly visible!)
    _add_deungpae_shield_rack(parts, "shield_rack", (-1.15, +0.06, z0), mats)

    # C. Left straw spear-training dummy (`짚 허수아비`) at back-left courtyard
    _add_straw_dummy(parts, "dummy_left", (-0.82, +0.52, z0), rot_z=-35.0, mats=mats)

    # D. Upright `장창` pike rack (5 thick shafts + gleaming steel diamond blades)
    _add_jangchang_spear_rack(parts, "spear_rack", (+0.48, -0.96, z0), rot_z=0.0, mats=mats)

    # E. Right straw spear-training dummy (`짚 허수아비`) at mid-right courtyard
    _add_straw_dummy(parts, "dummy_right", (+0.80, -0.64, z0), rot_z=45.0, mats=mats)

    # F. Joseon `활 과녁` concentric bullseye archery target easel + stuck arrows
    _add_archery_target(parts, "archery_target", (+1.04, -0.20, z0), rot_z=-85.0, mats=mats)

    # G. 3 Glowing cast-iron courtyard fire braziers (`화롯불`)
    _add_fire_brazier(parts, "brazier_hall_L", (-0.58, +0.02, z0), mats)
    _add_fire_brazier(parts, "brazier_hall_R", (+0.58, +0.02, z0), mats)
    _add_fire_brazier(parts, "brazier_gate_R", (+0.98, -1.02, z0), mats)

    # --------------------------------------------------------------------------
    # 7. MERGE, GROUND PIVOT (min_y = 0.000), RENDER SHEET & EXPORT VERIFIED GLB
    # --------------------------------------------------------------------------
    merged = C.join_and_ground_meshes(
        parts,
        name="SoldiersCenterMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    merged.data.validate(verbose=False)
    merged.data.update()

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[merged],
            title="SOLDIERS_CENTER - JOSEON HUNRYEONDOGAM BARRACKS",
            subtitle="1592 IMJIN WAR 3X3M MILITARY COMPOUND",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )

    summary = C.export_and_verify_glb(
        export_objs=[merged],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return summary


def _parse_cli() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon soldiers_center GLB & contact sheet.")
    parser.add_argument("--out-glb", required=True, help="Output .glb file path")
    parser.add_argument("--out-sheet", default="", help="Optional output contact sheet .png path")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli()
    build_soldiers_center(
        out_glb_path=args.out_glb,
        out_sheet_path=args.out_sheet if args.out_sheet else None,
    )
