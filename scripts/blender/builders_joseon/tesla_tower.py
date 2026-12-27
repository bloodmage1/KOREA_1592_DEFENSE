#!/usr/bin/env python3
"""
Joseon Dynasty Imjin War (1592) 3D Asset Builder — `tesla_tower` (Round 2 Refined)
Historical Concept: 조선 봉수대 (영역 확장 연대, 1x1m, <= 400 tris 엄수)
  - 장대석 화강암 기단 (0.96m x 0.96m, strictly within 1x1m foundation footprint)
  - ~76.5° 사다리꼴 기울기 화강암 석축 연대 (트라이플래너 줄눈 화강암 블록 셰이더 + 돌출 갑석 코니스)
  - 우측면(+X) 일체형 경사 석축 돌계단과 상부 바닥과 완전히 평탄하게 이어지는 계단참
  - 상부 성가퀴(여장·타) 흉벽과 계단참 ㄱ자 보호 난간
  - 어두운 적갈색 벽돌 팔각 화덕(그을음 아치형 4면 화구 잉걸불)과 무쇠 질감 봉화 화로(가마솥)
  - 균열 잉걸불 숯 바닥·교차된 숯 장작·고대비 주홍빛/황금빛 봉화 불꽃 및 화로 상부 화염 반사광
  - 좌전방 모서리 붉은 오방 군령기(84% 홍색 바탕 + 얇은 남색 3톱니 화염단 테두리, 대각선 외향 ~30° 전개)와 밝은 강철 창촉 깃대
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import List, Optional, Sequence, Tuple

import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C

ASSET_ID = "tesla_tower"


# ==============================================================================
# 1. PROCEDURAL JOSEON ASHLAR, KILN BRICK, CAST IRON, FIRE & BANNER SHADERS
# ==============================================================================

def _set_bsdf_extra(bsdf: bpy.types.Node, spec_level: Optional[float] = None, coat_w: float = 0.0, coat_r: float = 0.25) -> None:
    if spec_level is not None:
        for k in ("Specular IOR Level", "Specular"):
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = float(spec_level)
                break
    if coat_w > 0.0:
        for k in ("Coat Weight", "Clearcoat"):
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = float(coat_w)
                break
        for k in ("Coat Roughness", "Clearcoat Roughness"):
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = float(coat_r)
                break


def _make_ashlar_granite_material(
    name: str,
    stone_dark_hex: str = "#8C8E8B",
    stone_light_hex: str = "#B2B3AE",
    mortar_hex: str = "#434542",
    export_base_hex: str = "#9E9F9A",
    brick_width: float = 0.125,
    row_height: float = 0.062,
    mortar_size: float = 0.0065,
    roughness: float = 0.78,
    bump_strength: float = 0.36,
    moss_base: bool = True,
) -> bpy.types.Material:
    """
    Crisp triplanar procedural Joseon ashlar granite block shader:
      - Staggered running-bond horizontal stone courses on all ±X and ±Y sloped walls
      - Dressed rectangular paving blocks on horizontal surfaces (|Nz| > 0.72)
      - Per-stone cool Joseon granite grey variation + micro mineral grain + recessed mortar bump
      - Subtle lower-wall mossy weathering near plinth contact when `moss_base=True`.
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (980, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (700, 0)
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = float(roughness)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb(export_base_hex)
    mat["base_hex"] = export_base_hex
    mat["base_lin_r"] = float(base_lin[0])
    mat["base_lin_g"] = float(base_lin[1])
    mat["base_lin_b"] = float(base_lin[2])
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1320, 120)
    geom = nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1320, -180)

    # Hand-dressed chisel edge micro-wobble on object coordinates
    wobble_noise = nodes.new("ShaderNodeTexNoise")
    wobble_noise.location = (-1100, 320)
    wobble_noise.inputs["Scale"].default_value = 15.0
    wobble_noise.inputs["Detail"].default_value = 3.0
    links.new(tex_coord.outputs["Object"], wobble_noise.inputs["Vector"])

    wobble_sub = nodes.new("ShaderNodeVectorMath")
    wobble_sub.operation = "ADD"
    wobble_sub.location = (-900, 320)
    wobble_sub.inputs[1].default_value = (-0.5, -0.5, -0.5)
    links.new(wobble_noise.outputs["Color"], wobble_sub.inputs[0])

    wobble_scale = nodes.new("ShaderNodeVectorMath")
    wobble_scale.operation = "SCALE"
    wobble_scale.location = (-720, 320)
    wobble_scale.inputs["Scale"].default_value = 0.008
    links.new(wobble_sub.outputs["Vector"], wobble_scale.inputs[0])

    obj_wobbled = nodes.new("ShaderNodeVectorMath")
    obj_wobbled.operation = "ADD"
    obj_wobbled.location = (-540, 180)
    links.new(tex_coord.outputs["Object"], obj_wobbled.inputs[0])
    links.new(wobble_scale.outputs["Vector"], obj_wobbled.inputs[1])

    sep_p = nodes.new("ShaderNodeSeparateXYZ")
    sep_p.location = (-360, 180)
    links.new(obj_wobbled.outputs["Vector"], sep_p.inputs["Vector"])

    sep_n = nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-900, -180)
    links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    abs_nx = nodes.new("ShaderNodeMath")
    abs_nx.operation = "ABSOLUTE"
    abs_nx.location = (-700, -100)
    links.new(sep_n.outputs["X"], abs_nx.inputs[0])

    abs_ny = nodes.new("ShaderNodeMath")
    abs_ny.operation = "ABSOLUTE"
    abs_ny.location = (-700, -220)
    links.new(sep_n.outputs["Y"], abs_ny.inputs[0])

    abs_nz = nodes.new("ShaderNodeMath")
    abs_nz.operation = "ABSOLUTE"
    abs_nz.location = (-700, -340)
    links.new(sep_n.outputs["Z"], abs_nz.inputs[0])

    # Choose Y on ±X walls, X on ±Y walls so courses always run horizontally along Z
    use_y = nodes.new("ShaderNodeMath")
    use_y.operation = "GREATER_THAN"
    use_y.location = (-500, -140)
    links.new(abs_nx.outputs["Value"], use_y.inputs[0])
    links.new(abs_ny.outputs["Value"], use_y.inputs[1])

    u_wall = nodes.new("ShaderNodeMix")
    u_wall.data_type = "FLOAT"
    u_wall.location = (-160, 80)
    links.new(use_y.outputs["Value"], u_wall.inputs[0])
    links.new(sep_p.outputs["X"], u_wall.inputs[2])
    links.new(sep_p.outputs["Y"], u_wall.inputs[3])

    vec_wall = nodes.new("ShaderNodeCombineXYZ")
    vec_wall.location = (20, 120)
    links.new(u_wall.outputs[0], vec_wall.inputs["X"])
    links.new(sep_p.outputs["Z"], vec_wall.inputs["Y"])

    vec_top = nodes.new("ShaderNodeCombineXYZ")
    vec_top.location = (20, -40)
    links.new(sep_p.outputs["X"], vec_top.inputs["X"])
    links.new(sep_p.outputs["Y"], vec_top.inputs["Y"])

    c1_lin = C.hex_to_linear_rgb(stone_dark_hex)
    c2_lin = C.hex_to_linear_rgb(stone_light_hex)
    cm_lin = C.hex_to_linear_rgb(mortar_hex)

    brick_wall = nodes.new("ShaderNodeTexBrick")
    brick_wall.location = (200, 220)
    brick_wall.offset = 0.5
    brick_wall.offset_frequency = 2
    brick_wall.inputs["Color1"].default_value = (*c1_lin, 1.0)
    brick_wall.inputs["Color2"].default_value = (*c2_lin, 1.0)
    brick_wall.inputs["Mortar"].default_value = (*cm_lin, 1.0)
    brick_wall.inputs["Scale"].default_value = 1.0
    brick_wall.inputs["Mortar Size"].default_value = float(mortar_size)
    brick_wall.inputs["Mortar Smooth"].default_value = 0.26
    brick_wall.inputs["Bias"].default_value = 0.0
    brick_wall.inputs["Brick Width"].default_value = float(brick_width)
    brick_wall.inputs["Row Height"].default_value = float(row_height)
    links.new(vec_wall.outputs["Vector"], brick_wall.inputs["Vector"])

    brick_top = nodes.new("ShaderNodeTexBrick")
    brick_top.location = (200, -80)
    brick_top.offset = 0.5
    brick_top.offset_frequency = 2
    brick_top.inputs["Color1"].default_value = (*c1_lin, 1.0)
    brick_top.inputs["Color2"].default_value = (*c2_lin, 1.0)
    brick_top.inputs["Mortar"].default_value = (*cm_lin, 1.0)
    brick_top.inputs["Scale"].default_value = 1.0
    brick_top.inputs["Mortar Size"].default_value = float(mortar_size * 0.9)
    brick_top.inputs["Mortar Smooth"].default_value = 0.24
    brick_top.inputs["Bias"].default_value = 0.1
    brick_top.inputs["Brick Width"].default_value = float(brick_width * 1.35)
    brick_top.inputs["Row Height"].default_value = float(brick_width * 1.15)
    links.new(vec_top.outputs["Vector"], brick_top.inputs["Vector"])

    is_horiz = nodes.new("ShaderNodeMath")
    is_horiz.operation = "GREATER_THAN"
    is_horiz.location = (-500, -340)
    is_horiz.inputs[1].default_value = 0.72
    links.new(abs_nz.outputs["Value"], is_horiz.inputs[0])

    mix_bcol = nodes.new("ShaderNodeMix")
    mix_bcol.data_type = "RGBA"
    mix_bcol.blend_type = "MIX"
    mix_bcol.location = (390, 180)
    links.new(is_horiz.outputs["Value"], mix_bcol.inputs[0])
    links.new(brick_wall.outputs["Color"], mix_bcol.inputs[6])
    links.new(brick_top.outputs["Color"], mix_bcol.inputs[7])

    mix_bfac = nodes.new("ShaderNodeMix")
    mix_bfac.data_type = "FLOAT"
    mix_bfac.location = (390, -60)
    links.new(is_horiz.outputs["Value"], mix_bfac.inputs[0])
    links.new(brick_wall.outputs["Fac"], mix_bfac.inputs[2])
    links.new(brick_top.outputs["Fac"], mix_bfac.inputs[3])

    # Fine granite mineral grain overlay
    grain = nodes.new("ShaderNodeTexNoise")
    grain.location = (20, 360)
    grain.inputs["Scale"].default_value = 52.0
    grain.inputs["Detail"].default_value = 6.0
    grain.inputs["Roughness"].default_value = 0.68
    links.new(tex_coord.outputs["Object"], grain.inputs["Vector"])

    grain_ramp = nodes.new("ShaderNodeValToRGB")
    grain_ramp.location = (200, 420)
    grain_ramp.color_ramp.elements[0].position = 0.20
    grain_ramp.color_ramp.elements[0].color = (0.86, 0.87, 0.88, 1.0)
    grain_ramp.color_ramp.elements[1].position = 0.80
    grain_ramp.color_ramp.elements[1].color = (1.12, 1.12, 1.11, 1.0)
    links.new(grain.outputs["Fac"], grain_ramp.inputs["Fac"])

    col_grained = nodes.new("ShaderNodeMix")
    col_grained.data_type = "RGBA"
    col_grained.blend_type = "MULTIPLY"
    col_grained.location = (520, 260)
    col_grained.inputs[0].default_value = 0.65
    links.new(mix_bcol.outputs[2], col_grained.inputs[6])
    links.new(grain_ramp.outputs["Color"], col_grained.inputs[7])
    cur_color_socket = col_grained.outputs[2]

    # Subtle mossy slate darkening near plinth contact (z = 0.05..0.20)
    if moss_base:
        sep_raw = nodes.new("ShaderNodeSeparateXYZ")
        sep_raw.location = (-360, 440)
        links.new(tex_coord.outputs["Object"], sep_raw.inputs["Vector"])

        z_ramp = nodes.new("ShaderNodeValToRGB")
        z_ramp.location = (-140, 480)
        z_ramp.color_ramp.elements[0].position = 0.06
        z_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
        z_ramp.color_ramp.elements[1].position = 0.24
        z_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        links.new(sep_raw.outputs["Z"], z_ramp.inputs["Fac"])

        moss_lin = C.hex_to_linear_rgb("#646C5E")
        moss_mix = nodes.new("ShaderNodeMix")
        moss_mix.data_type = "RGBA"
        moss_mix.blend_type = "MIX"
        moss_mix.location = (540, 420)
        moss_mix.inputs[7].default_value = (*moss_lin, 1.0)
        links.new(z_ramp.outputs["Color"], moss_mix.inputs[0])
        links.new(cur_color_socket, moss_mix.inputs[6])

        moss_amt = nodes.new("ShaderNodeMix")
        moss_amt.data_type = "RGBA"
        moss_amt.blend_type = "MIX"
        moss_amt.location = (620, 320)
        moss_amt.inputs[0].default_value = 0.42
        links.new(cur_color_socket, moss_amt.inputs[6])
        links.new(moss_mix.outputs[2], moss_amt.inputs[7])
        cur_color_socket = moss_amt.outputs[2]

    # Blend 14% COLOR_0 vertex AO
    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (390, 460)
    vc_node.layer_name = "COLOR_0"

    ao_mix = nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MIX"
    ao_mix.location = (560, 120)
    ao_mix.inputs[0].default_value = 0.14
    links.new(cur_color_socket, ao_mix.inputs[6])
    links.new(vc_node.outputs["Color"], ao_mix.inputs[7])
    links.new(ao_mix.outputs[2], bsdf.inputs["Base Color"])

    # Height map: raised stone face (1 - mortar_fac) + fine granite grain
    inv_mortar = nodes.new("ShaderNodeMath")
    inv_mortar.operation = "SUBTRACT"
    inv_mortar.location = (390, -220)
    inv_mortar.inputs[0].default_value = 1.0
    links.new(mix_bfac.outputs[0], inv_mortar.inputs[1])

    h_mix = nodes.new("ShaderNodeMix")
    h_mix.data_type = "FLOAT"
    h_mix.location = (490, -220)
    h_mix.inputs[0].default_value = 0.16
    links.new(inv_mortar.outputs["Value"], h_mix.inputs[2])
    links.new(grain.outputs["Fac"], h_mix.inputs[3])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (560, -160)
    bump.inputs["Strength"].default_value = float(bump_strength)
    bump.inputs["Distance"].default_value = 0.016
    links.new(h_mix.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_stoke_arch_material(name: str = "bongsu_stoke_arch") -> bpy.types.Material:
    """
    UV-mapped arched stoke-hole shader (`아궁이 화구`):
      - Charred dark soot brick arch frame around the top & sides
      - Deep crimson-orange glowing coal heart inside the recessed arch bottom.
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (760, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (480, 0)
    soot_lin = C.hex_to_linear_rgb("#130C0A")
    bsdf.inputs["Base Color"].default_value = (*soot_lin, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.96
    _set_bsdf_extra(bsdf, spec_level=0.04)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    em_meta = C.hex_to_linear_rgb("#D83206")
    mat["base_hex"] = "#240D08"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = soot_lin
    mat["is_emissive"] = 1
    mat["em_lin_r"], mat["em_lin_g"], mat["em_lin_b"] = em_meta

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-720, 0)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-520, 0)
    links.new(tc.outputs["UV"], sep.inputs["Vector"])

    # dx = (u - 0.5) * 2.0, dy = max(0, (v - 0.22) * 1.42), r = sqrt(dx^2 + dy^2)
    u_sub = nodes.new("ShaderNodeMath")
    u_sub.operation = "SUBTRACT"
    u_sub.location = (-340, 120)
    u_sub.inputs[1].default_value = 0.5
    links.new(sep.outputs["X"], u_sub.inputs[0])

    dx = nodes.new("ShaderNodeMath")
    dx.operation = "MULTIPLY"
    dx.location = (-180, 120)
    dx.inputs[1].default_value = 2.1
    links.new(u_sub.outputs["Value"], dx.inputs[0])

    dx2 = nodes.new("ShaderNodeMath")
    dx2.operation = "MULTIPLY"
    dx2.location = (-20, 120)
    links.new(dx.outputs["Value"], dx2.inputs[0])
    links.new(dx.outputs["Value"], dx2.inputs[1])

    v_sub = nodes.new("ShaderNodeMath")
    v_sub.operation = "SUBTRACT"
    v_sub.location = (-340, -80)
    v_sub.inputs[1].default_value = 0.16
    links.new(sep.outputs["Y"], v_sub.inputs[0])

    dy = nodes.new("ShaderNodeMath")
    dy.operation = "MULTIPLY"
    dy.location = (-180, -80)
    dy.inputs[1].default_value = 1.32
    links.new(v_sub.outputs["Value"], dy.inputs[0])

    dy2 = nodes.new("ShaderNodeMath")
    dy2.operation = "MULTIPLY"
    dy2.location = (-20, -80)
    links.new(dy.outputs["Value"], dy2.inputs[0])
    links.new(dy.outputs["Value"], dy2.inputs[1])

    r_sum = nodes.new("ShaderNodeMath")
    r_sum.operation = "ADD"
    r_sum.location = (120, 20)
    links.new(dx2.outputs["Value"], r_sum.inputs[0])
    links.new(dy2.outputs["Value"], r_sum.inputs[1])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (240, 20)
    c_hot = C.hex_to_linear_rgb("#FF5A08")
    c_mid = C.hex_to_linear_rgb("#A81802")
    ramp.color_ramp.elements[0].position = 0.16
    ramp.color_ramp.elements[0].color = (*c_hot, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.48)
    e_mid.color = (*c_mid, 1.0)
    ramp.color_ramp.elements[-1].position = 0.68
    ramp.color_ramp.elements[-1].color = (0.0, 0.0, 0.0, 1.0)
    links.new(r_sum.outputs["Value"], ramp.inputs["Fac"])

    links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.15
    return mat


def _make_cast_iron_material(name: str = "bongsu_cast_iron") -> bpy.types.Material:
    """
    Dark charcoal cast-iron cauldron shader (`#24262B`–`#464A54` studio-calibrated metallic iron
    with Coat specular sheen so the curved bowl & rolled lip catch warm firelight & sky highlights).
    """
    mat = C.custom_pbr_material(
        name,
        base_hex="#464A54",
        metallic=0.58,
        roughness=0.35,
        noise_scale=24.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.11,
        voronoi_mix=0.22,
    )
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        _set_bsdf_extra(bsdf, spec_level=0.65, coat_w=0.40, coat_r=0.26)
    return mat


def _make_crackle_ember_material(name: str = "bongsu_crackle_ember") -> bpy.types.Material:
    """
    Self-emissive Voronoi-crackle charcoal & glowing crimson-orange ember bed (`#C82808`–`#FF5500`
    veins between dark `#1B0704` coal chunks; zero dielectric sun washout!).
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (640, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (380, 0)
    bsdf.inputs["Base Color"].default_value = (0.012, 0.003, 0.001, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.96
    _set_bsdf_extra(bsdf, spec_level=0.0)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    em_meta = C.hex_to_linear_rgb("#E83C08")
    mat["base_hex"] = "#8A2206"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = em_meta
    mat["is_emissive"] = 1
    mat["em_lin_r"], mat["em_lin_g"], mat["em_lin_b"] = em_meta

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-680, 0)
    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-460, 100)
    vor.inputs["Scale"].default_value = 34.0
    links.new(tc.outputs["Object"], vor.inputs["Vector"])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-460, -120)
    noise.inputs["Scale"].default_value = 22.0
    noise.inputs["Detail"].default_value = 4.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    mix_f = nodes.new("ShaderNodeMix")
    mix_f.data_type = "FLOAT"
    mix_f.location = (-240, 20)
    mix_f.inputs[0].default_value = 0.35
    links.new(vor.outputs["Distance"], mix_f.inputs[2])
    links.new(noise.outputs["Fac"], mix_f.inputs[3])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-40, 20)
    c_bright = C.hex_to_linear_rgb("#FF6208")
    c_red = C.hex_to_linear_rgb("#C82406")
    c_coal = C.hex_to_linear_rgb("#180502")
    ramp.color_ramp.elements[0].position = 0.14
    ramp.color_ramp.elements[0].color = (*c_bright, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.42)
    e_mid.color = (*c_red, 1.0)
    ramp.color_ramp.elements[-1].position = 0.68
    ramp.color_ramp.elements[-1].color = (*c_coal, 1.0)
    links.new(mix_f.outputs[0], ramp.inputs["Fac"])

    links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.35
    return mat


def _make_gradient_flame_material(
    name: str,
    low_hex: str,
    mid_hex: str,
    high_hex: str,
    export_hex: str,
    strength: float,
    z_min: float = 0.80,
    z_max: float = 1.09,
) -> bpy.types.Material:
    """
    Pure fiery Z-gradient emission shader (zero white/blue sun diffuse reflection so flames
    never wash out to pastel peach!). Transitions smoothly from golden base -> vermilion body -> crimson tip.
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (660, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (400, 0)
    bsdf.inputs["Base Color"].default_value = (0.01, 0.002, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    _set_bsdf_extra(bsdf, spec_level=0.0)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    exp_lin = C.hex_to_linear_rgb(export_hex)
    mat["base_hex"] = export_hex
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = exp_lin
    mat["is_emissive"] = 1
    mat["em_lin_r"], mat["em_lin_g"], mat["em_lin_b"] = exp_lin

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-760, 0)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-560, 80)
    links.new(tc.outputs["Object"], sep.inputs["Vector"])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-560, -120)
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 3.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    z_sub = nodes.new("ShaderNodeMath")
    z_sub.operation = "SUBTRACT"
    z_sub.location = (-360, 80)
    z_sub.inputs[1].default_value = float(z_min)
    links.new(sep.outputs["Z"], z_sub.inputs[0])

    z_norm = nodes.new("ShaderNodeMath")
    z_norm.operation = "MULTIPLY"
    z_norm.location = (-200, 80)
    z_norm.inputs[1].default_value = 1.0 / max(0.05, float(z_max - z_min))
    links.new(z_sub.outputs["Value"], z_norm.inputs[0])

    n_mix = nodes.new("ShaderNodeMix")
    n_mix.data_type = "FLOAT"
    n_mix.location = (-40, 40)
    n_mix.inputs[0].default_value = 0.22
    links.new(z_norm.outputs["Value"], n_mix.inputs[2])
    links.new(noise.outputs["Fac"], n_mix.inputs[3])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (120, 40)
    c_lo = C.hex_to_linear_rgb(low_hex)
    c_md = C.hex_to_linear_rgb(mid_hex)
    c_hi = C.hex_to_linear_rgb(high_hex)
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[0].color = (*c_lo, 1.0)
    e_m = ramp.color_ramp.elements.new(0.52)
    e_m.color = (*c_md, 1.0)
    ramp.color_ramp.elements[-1].position = 0.90
    ramp.color_ramp.elements[-1].color = (*c_hi, 1.0)
    links.new(n_mix.outputs[0], ramp.inputs["Fac"])

    links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = float(strength)
    return mat


def _make_gunryeong_banner_material(
    name: str,
    base_hex: str,
    roughness: float = 0.76,
    metallic: float = 0.0,
) -> bpy.types.Material:
    """Woven Joseon military flag cloth with crisp linen micro-texture."""
    return C.custom_pbr_material(
        name,
        base_hex=base_hex,
        metallic=metallic,
        roughness=roughness,
        noise_scale=32.0,
        color_var=0.16,
        rough_var=0.10,
        bump_strength=0.14,
        voronoi_mix=0.06,
    )


# ==============================================================================
# 2. GEOMETRY SCULPTING HELPERS (EXACT OUTWARD NORMALS & <= 400 TRI BUDGET)
# ==============================================================================

def _make_quad(
    bm: bmesh.types.BMesh,
    v0: bmesh.types.BMVert,
    v1: bmesh.types.BMVert,
    v2: bmesh.types.BMVert,
    v3: bmesh.types.BMVert,
    outward_hint: Vector,
    mat_idx: int = 0,
    smooth: bool = False,
    uvs: Optional[Sequence[Tuple[float, float]]] = None,
) -> bmesh.types.BMFace:
    verts = [v0, v1, v2, v3]
    uv_list = list(uvs) if uvs is not None else None
    n = (verts[1].co - verts[0].co).cross(verts[2].co - verts[0].co)
    if n.dot(outward_hint) < 0.0:
        verts = [v0, v3, v2, v1]
        if uv_list is not None:
            uv_list = [uv_list[0], uv_list[3], uv_list[2], uv_list[1]]
    f = bm.faces.new(verts)
    f.material_index = int(mat_idx)
    f.smooth = bool(smooth)
    if uv_list is not None:
        uv_layer = bm.loops.layers.uv.verify()
        for lp, uv in zip(f.loops, uv_list):
            lp[uv_layer].uv = uv
    return f


def _make_tri(
    bm: bmesh.types.BMesh,
    v0: bmesh.types.BMVert,
    v1: bmesh.types.BMVert,
    v2: bmesh.types.BMVert,
    outward_hint: Vector,
    mat_idx: int = 0,
    smooth: bool = False,
) -> bmesh.types.BMFace:
    verts = (v0, v1, v2)
    n = (v1.co - v0.co).cross(v2.co - v0.co)
    if n.dot(outward_hint) < 0.0:
        verts = (v0, v2, v1)
    f = bm.faces.new(verts)
    f.material_index = int(mat_idx)
    f.smooth = bool(smooth)
    return f


def _make_ngon(
    bm: bmesh.types.BMesh,
    verts: Sequence[bmesh.types.BMVert],
    outward_hint: Vector,
    mat_idx: int = 0,
    smooth: bool = False,
) -> bmesh.types.BMFace:
    vlist = list(verts)
    c = sum((v.co for v in vlist), Vector((0.0, 0.0, 0.0))) / float(len(vlist))
    n = (vlist[0].co - c).cross(vlist[1].co - c)
    if n.dot(outward_hint) < 0.0:
        vlist.reverse()
    f = bm.faces.new(vlist)
    f.material_index = int(mat_idx)
    f.smooth = bool(smooth)
    return f


def _build_plinth(
    mat_cap: bpy.types.Material,
    mat_ashlar: bpy.types.Material,
    mat_dark: bpy.types.Material,
) -> bpy.types.Object:
    """
    Ground granite foundation terrace (`장대석 기단`, 0.96m x 0.96m, z = 0.000 -> 0.056).
    Exact cost: 20 triangles.
    """
    bm = bmesh.new()
    hw0 = 0.480
    hw1 = 0.466
    z0, z1, z2 = 0.000, 0.043, 0.056

    r0 = [bm.verts.new((-hw0, -hw0, z0)), bm.verts.new((+hw0, -hw0, z0)), bm.verts.new((+hw0, +hw0, z0)), bm.verts.new((-hw0, +hw0, z0))]
    r1 = [bm.verts.new((-hw0, -hw0, z1)), bm.verts.new((+hw0, -hw0, z1)), bm.verts.new((+hw0, +hw0, z1)), bm.verts.new((-hw0, +hw0, z1))]
    r2 = [bm.verts.new((-hw1, -hw1, z2)), bm.verts.new((+hw1, -hw1, z2)), bm.verts.new((+hw1, +hw1, z2)), bm.verts.new((-hw1, +hw1, z2))]

    side_dirs = [Vector((0.0, -1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((-1.0, 0.0, 0.0))]
    _make_quad(bm, r0[0], r0[1], r0[2], r0[3], Vector((0.0, 0.0, -1.0)), mat_idx=2)
    for k in range(4):
        nk = (k + 1) % 4
        _make_quad(bm, r0[k], r0[nk], r1[nk], r1[k], side_dirs[k], mat_idx=0)
        _make_quad(bm, r1[k], r1[nk], r2[nk], r2[k], side_dirs[k] + Vector((0.0, 0.0, 0.8)), mat_idx=0)
    _make_quad(bm, r2[0], r2[1], r2[2], r2[3], Vector((0.0, 0.0, 1.0)), mat_idx=1)

    return C.create_mesh_obj("bongsu_plinth", bm, material=[mat_cap, mat_ashlar, mat_dark], recalc_normals=False)


def _build_battered_tower(
    mat_ashlar: bpy.types.Material,
    mat_cap: bpy.types.Material,
    mat_deck: bpy.types.Material,
    mat_dark: bpy.types.Material,
) -> bpy.types.Object:
    """
    ~76.5° trapezoidal battered granite masonry bastion (`사다리꼴 화강암 석축 연대`)
    with projecting `갑석` cornice and paved upper terrace deck (`z = 0.612`).
    Exact cost: 26 triangles.
    """
    bm = bmesh.new()

    # ~76.8° inward batter: base [-0.410, +0.410] -> top under-cornice [-0.296, +0.296] (0.114m batter over 0.514m rise!)
    # Main tower +X top seam stops cleanly at x = +0.198 where the flush staircase landing begins (zero overlap!)
    rings_spec = [
        (0.054, -0.410, +0.268, -0.410, +0.410, 0),  # Base on plinth -> battered ashlar wall
        (0.568, -0.296, +0.184, -0.296, +0.296, 3),  # Top of ashlar -> dark under-cornice molding
        (0.586, -0.312, +0.198, -0.312, +0.312, 1),  # Projecting light granite cornice fascia
        (0.612, -0.312, +0.198, -0.312, +0.312, -1),  # Upper beacon terrace deck level
    ]

    rings: List[List[bmesh.types.BMVert]] = []
    for z, x0, x1, y0, y1, _ in rings_spec:
        rings.append([
            bm.verts.new((x0, y0, z)),
            bm.verts.new((x1, y0, z)),
            bm.verts.new((x1, y1, z)),
            bm.verts.new((x0, y1, z)),
        ])

    side_dirs = [Vector((0.0, -1.0, 0.22)), Vector((1.0, 0.0, 0.22)), Vector((0.0, 1.0, 0.22)), Vector((-1.0, 0.0, 0.22))]
    for ri in range(len(rings) - 1):
        m_idx = rings_spec[ri][5]
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(4):
            nk = (k + 1) % 4
            _make_quad(bm, ra[k], ra[nk], rb[nk], rb[k], side_dirs[k], mat_idx=m_idx)

    rt = rings[-1]
    _make_quad(bm, rt[0], rt[1], rt[2], rt[3], Vector((0.0, 0.0, 1.0)), mat_idx=2)

    return C.create_mesh_obj(
        "bongsu_tower_body",
        bm,
        material=[mat_ashlar, mat_cap, mat_deck, mat_dark],
        recalc_normals=False,
    )


def _build_staircase_and_landing(
    mat_cap: bpy.types.Material,
    mat_ashlar: bpy.types.Material,
    mat_deck: bpy.types.Material,
    mat_dark: bpy.types.Material,
) -> bpy.types.Object:
    """
    Integrated 7-step exterior granite staircase (`전면/우측면 돌계단`) along the ~76.5° battered +X face,
    terminating in a top landing at `z = 0.612` that abuts `x = +0.198` completely flush & same-material
    with the upper terrace deck (zero protruding white step block inside the parapet doorway!).
    Exact cost: 48 triangles.
    """
    bm = bmesh.new()

    z_base = 0.054
    z_top = 0.612
    x_seam = 0.198   # Exact flush seam with main tower deck at z = 0.612
    x_tuck = 0.184   # Lower steps tucked slightly into battered core so zero gap

    def _x_out(z: float) -> float:
        t = (z - z_base) / (z_top - z_base)
        return 0.410 - 0.100 * t  # 0.410 at base -> 0.310 at top landing (~77.5° batter matching tower!)

    n_steps = 7
    y_start = -0.405
    y_land_start = +0.118
    dy = (y_land_start - y_start) / float(n_steps)
    dz = (z_top - z_base) / float(n_steps)

    for k in range(n_steps):
        yk0 = y_start + k * dy
        yk1 = y_start + (k + 1) * dy
        zk0 = z_base + k * dz
        zk1 = z_base + (k + 1) * dz

        xo_bot = _x_out(z_base)
        xo_k0 = _x_out(zk0)
        xo_k1 = _x_out(zk1)
        xi_top = x_seam if k == n_steps - 1 else x_tuck

        # Riser (faces -Y)
        vr_bl = bm.verts.new((x_tuck, yk0, zk0))
        vr_br = bm.verts.new((xo_k0, yk0, zk0))
        vr_tr = bm.verts.new((xo_k1, yk0, zk1))
        vr_tl = bm.verts.new((xi_top, yk0, zk1))
        _make_quad(bm, vr_bl, vr_br, vr_tr, vr_tl, Vector((0.0, -1.0, 0.0)), mat_idx=3)

        # Tread (faces +Z)
        vt_br = bm.verts.new((xo_k1, yk1, zk1))
        vt_bl = bm.verts.new((xi_top, yk1, zk1))
        _make_quad(bm, vr_tl, vr_tr, vt_br, vt_bl, Vector((0.0, 0.0, 1.0)), mat_idx=0)

        # Outer +X battered ashlar wall slice under step k
        vw_f_bot = bm.verts.new((xo_bot, yk0, z_base))
        vw_b_bot = bm.verts.new((xo_bot, yk1, z_base))
        _make_quad(bm, vw_f_bot, vw_b_bot, vt_br, vr_tr, Vector((1.0, 0.0, 0.20)), mat_idx=1)

    # Flush top landing floor (`mat_deck`, exact z = 0.612, starts cleanly at x_seam = +0.198!)
    # Match the exact 3-ring cornice profile (z = 0.568 -> 0.586 -> 0.612) of `_build_battered_tower`
    # on the +Y back face so there is ZERO vertical seam or shadow crevice in SW VIEW (225°)!
    xo_bot = _x_out(z_base)
    xo_568 = _x_out(0.568)
    xo_top = _x_out(z_top)
    y_back_bot = 0.410
    y_back_568 = 0.296
    y_back_top = 0.312

    vl_fl = bm.verts.new((x_seam, y_land_start, z_top))
    vl_fr = bm.verts.new((xo_top, y_land_start, z_top))
    vl_br = bm.verts.new((xo_top, y_back_top, z_top))
    vl_bl = bm.verts.new((x_seam, y_back_top, z_top))
    _make_quad(bm, vl_fl, vl_fr, vl_br, vl_bl, Vector((0.0, 0.0, 1.0)), mat_idx=2)

    vb_bot_r = bm.verts.new((xo_bot, y_back_bot, z_base))
    vb_bot_l = bm.verts.new((x_tuck, y_back_bot, z_base))
    vb_front_bot = bm.verts.new((xo_bot, y_land_start, z_base))

    # Intermediate cornice rings on +Y back wall matching `_build_battered_tower` vertex-for-vertex
    vb_568_r = bm.verts.new((xo_568, y_back_568, 0.568))
    vb_568_l = bm.verts.new((0.184, y_back_568, 0.568))
    vb_586_r = bm.verts.new((xo_top, y_back_top, 0.586))
    vb_586_l = bm.verts.new((x_seam, y_back_top, 0.586))

    _make_quad(bm, vb_front_bot, vb_bot_r, vl_br, vl_fr, Vector((1.0, 0.0, 0.20)), mat_idx=1)
    _make_quad(bm, vb_bot_r, vb_bot_l, vb_568_l, vb_568_r, Vector((0.0, 1.0, 0.22)), mat_idx=1)
    _make_quad(bm, vb_568_r, vb_568_l, vb_586_l, vb_586_r, Vector((0.0, 1.0, 0.22)), mat_idx=3)
    _make_quad(bm, vb_586_r, vb_586_l, vl_bl, vl_br, Vector((0.0, 1.0, 0.0)), mat_idx=0)

    return C.create_mesh_obj(
        "bongsu_staircase",
        bm,
        material=[mat_cap, mat_ashlar, mat_deck, mat_dark],
        recalc_normals=False,
    )


def _build_parapet_and_merlons(
    mat_ashlar: bpy.types.Material,
    mat_cap: bpy.types.Material,
    mat_dark: bpy.types.Material,
) -> bpy.types.Object:
    """
    Mitered continuous fortress parapet base (`여장`) around the upper terrace & stair landing
    with open stair gateway + 8 granite-capped merlons (`성가퀴`).
    Exact cost: 34 + 80 = 114 triangles.
    """
    bm = bmesh.new()
    zb = 0.610
    zt = 0.664

    stations = [
        ((+0.198, +0.098), (+0.146, +0.098)),  # 0: East stair-guard doorway jamb
        ((+0.198, -0.310), (+0.146, -0.258)),  # 1: SE terrace corner
        ((-0.310, -0.310), (-0.258, -0.258)),  # 2: SW corner
        ((-0.310, +0.310), (-0.258, +0.258)),  # 3: NW corner
        ((+0.308, +0.310), (+0.256, +0.258)),  # 4: NE stair-landing corner
        ((+0.308, +0.196), (+0.256, +0.196)),  # 5: NE landing guard end
    ]

    sec_verts = []
    for (ox, oy), (ix, iy) in stations:
        sec_verts.append((
            bm.verts.new((ox, oy, zb)),
            bm.verts.new((ox, oy, zt)),
            bm.verts.new((ix, iy, zt)),
            bm.verts.new((ix, iy, zb)),
        ))

    seg_out_hints = [
        Vector((1.0, 0.0, 0.0)),
        Vector((0.0, -1.0, 0.0)),
        Vector((-1.0, 0.0, 0.0)),
        Vector((0.0, 1.0, 0.0)),
        Vector((1.0, 0.0, 0.0)),
    ]

    for i in range(len(sec_verts) - 1):
        a, b = sec_verts[i], sec_verts[i + 1]
        oh = seg_out_hints[i]
        _make_quad(bm, a[0], b[0], b[1], a[1], oh, mat_idx=0)
        _make_quad(bm, a[3], b[3], b[2], a[2], -oh, mat_idx=0)
        _make_quad(bm, a[1], b[1], b[2], a[2], Vector((0.0, 0.0, 1.0)), mat_idx=2)

    s0, s5 = sec_verts[0], sec_verts[-1]
    _make_quad(bm, s0[0], s0[1], s0[2], s0[3], Vector((0.0, 1.0, 0.0)), mat_idx=0)
    _make_quad(bm, s5[0], s5[1], s5[2], s5[3], Vector((0.0, -1.0, 0.0)), mat_idx=0)

    zm0, zm1 = 0.663, 0.715
    merlon_boxes = [
        (-0.312, -0.214, -0.312, -0.256),  # 1. SW corner merlon (flagpole mount)
        (-0.112, +0.002, -0.312, -0.256),  # 2. South mid merlon
        (+0.100, +0.200, -0.312, -0.256),  # 3. SE terrace corner merlon
        (-0.312, -0.256, -0.070, +0.070),  # 4. West center merlon
        (-0.312, -0.214, +0.256, +0.312),  # 5. NW corner merlon
        (-0.080, +0.060, +0.256, +0.312),  # 6. North center merlon
        (+0.208, +0.310, +0.256, +0.312),  # 7. NE landing corner merlon
        (+0.144, +0.200, -0.060, +0.100),  # 8. East stair-doorway guard merlon
    ]

    m_dirs = [Vector((0.0, -1.0, 0.0)), Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((-1.0, 0.0, 0.0))]
    for x0, x1, y0, y1 in merlon_boxes:
        vb = [bm.verts.new((x0, y0, zm0)), bm.verts.new((x1, y0, zm0)), bm.verts.new((x1, y1, zm0)), bm.verts.new((x0, y1, zm0))]
        vt = [bm.verts.new((x0, y0, zm1)), bm.verts.new((x1, y0, zm1)), bm.verts.new((x1, y1, zm1)), bm.verts.new((x0, y1, zm1))]
        for k in range(4):
            nk = (k + 1) % 4
            _make_quad(bm, vb[k], vb[nk], vt[nk], vt[k], m_dirs[k], mat_idx=0)
        _make_quad(bm, vt[0], vt[1], vt[2], vt[3], Vector((0.0, 0.0, 1.0)), mat_idx=1)

    return C.create_mesh_obj("bongsu_parapet", bm, material=[mat_ashlar, mat_cap, mat_dark], recalc_normals=False)


def _build_octagonal_hearth(
    cx: float,
    cy: float,
    mat_brick: bpy.types.Material,
    mat_cap: bpy.types.Material,
    mat_stoke_arch: bpy.types.Material,
) -> bpy.types.Object:
    """
    Octagonal dark red-brown kiln-brick beacon fire-hearth (`팔각 아궁이 화덕`, `#583428`)
    with dressed granite coping rim and 4 UV-arched soot-framed glowing stoke holes (`화구`).
    Exact cost: 46 triangles.
    """
    bm = bmesh.new()
    n_seg = 8
    z0, z1, z2 = 0.610, 0.690, 0.714
    r_brick = 0.142
    r_rim = 0.153

    ring_b, ring_m, ring_r0, ring_r1 = [], [], [], []
    for i in range(n_seg):
        ang = math.radians(22.5 + 45.0 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        ring_b.append(bm.verts.new((cx + r_brick * ca, cy + r_brick * sa, z0)))
        ring_m.append(bm.verts.new((cx + r_brick * ca, cy + r_brick * sa, z1)))
        ring_r0.append(bm.verts.new((cx + r_rim * ca, cy + r_rim * sa, z1)))
        ring_r1.append(bm.verts.new((cx + r_rim * ca, cy + r_rim * sa, z2)))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        mid_ang = math.radians(45.0 * (i + 1))
        out_dir = Vector((math.cos(mid_ang), math.sin(mid_ang), 0.0))
        _make_quad(bm, ring_b[i], ring_b[ni], ring_m[ni], ring_m[i], out_dir, mat_idx=0)
        _make_quad(bm, ring_r0[i], ring_r0[ni], ring_r1[ni], ring_r1[i], out_dir, mat_idx=1)

    _make_ngon(bm, ring_r1, Vector((0.0, 0.0, 1.0)), mat_idx=1)

    apothem = r_brick * math.cos(math.radians(22.5)) + 0.0022
    arch_uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for deg in (0.0, 90.0, 180.0, 270.0):
        ar = math.radians(deg)
        n_vec = Vector((math.cos(ar), math.sin(ar), 0.0))
        t_vec = Vector((-n_vec.y, n_vec.x, 0.0))
        p_center = Vector((cx, cy, 0.0)) + n_vec * apothem
        hw_b, hw_t = 0.040, 0.034
        v0 = bm.verts.new(p_center - t_vec * hw_b + Vector((0.0, 0.0, z0 + 0.002)))
        v1 = bm.verts.new(p_center + t_vec * hw_b + Vector((0.0, 0.0, z0 + 0.002)))
        v2 = bm.verts.new(p_center + t_vec * hw_t + Vector((0.0, 0.0, z1 - 0.008)))
        v3 = bm.verts.new(p_center - t_vec * hw_t + Vector((0.0, 0.0, z1 - 0.008)))
        _make_quad(bm, v0, v1, v2, v3, n_vec, mat_idx=2, uvs=arch_uvs)

    return C.create_mesh_obj(
        "bongsu_hearth",
        bm,
        material=[mat_brick, mat_cap, mat_stoke_arch],
        recalc_normals=False,
    )


def _build_iron_cauldron(
    cx: float,
    cy: float,
    mat_iron: bpy.types.Material,
    mat_ember: bpy.types.Material,
) -> bpy.types.Object:
    """
    7-sided dark charcoal cast-iron beacon cauldron (`무쇠 봉화 화로`) with curved bowl,
    gleaming smooth rolled rim lip, and recessed crackle-ember coal bed.
    Exact cost: 47 triangles.
    """
    bm = bmesh.new()
    n_seg = 7
    z_bot, z_belly, z_rim_out, z_pit = 0.708, 0.772, 0.832, 0.816
    r_bot, r_belly, r_rim_out, r_rim_in = 0.088, 0.136, 0.142, 0.112

    rb, rm, rto, rti = [], [], [], []
    step_deg = 360.0 / float(n_seg)
    for i in range(n_seg):
        ang = math.radians(12.0 + step_deg * i)
        ca, sa = math.cos(ang), math.sin(ang)
        rb.append(bm.verts.new((cx + r_bot * ca, cy + r_bot * sa, z_bot)))
        rm.append(bm.verts.new((cx + r_belly * ca, cy + r_belly * sa, z_belly)))
        rto.append(bm.verts.new((cx + r_rim_out * ca, cy + r_rim_out * sa, z_rim_out)))
        rti.append(bm.verts.new((cx + r_rim_in * ca, cy + r_rim_in * sa, z_pit)))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        mid_ang = math.radians(12.0 + step_deg * (i + 0.5))
        out_dir = Vector((math.cos(mid_ang), math.sin(mid_ang), 0.0))
        _make_quad(bm, rb[i], rb[ni], rm[ni], rm[i], out_dir + Vector((0.0, 0.0, -0.35)), mat_idx=0, smooth=True)
        _make_quad(bm, rm[i], rm[ni], rto[ni], rto[i], out_dir + Vector((0.0, 0.0, 0.12)), mat_idx=0, smooth=True)
        _make_quad(bm, rto[i], rto[ni], rti[ni], rti[i], Vector((0.0, 0.0, 1.0)) - out_dir * 0.25, mat_idx=0, smooth=True)

    _make_ngon(bm, rti, Vector((0.0, 0.0, 1.0)), mat_idx=1, smooth=False)

    return C.create_mesh_obj("bongsu_cauldron", bm, material=[mat_iron, mat_ember], recalc_normals=False)


def _build_beacon_fire(
    cx: float,
    cy: float,
    mat_charcoal: bpy.types.Material,
    mat_flame_outer: bpy.types.Material,
    mat_flame_core: bpy.types.Material,
) -> bpy.types.Object:
    """
    Crossed charred pine billets + high-contrast layered crimson/vermilion/golden beacon flames.
    Exact cost: 12 + 9 + 21 = 42 triangles.
    """
    bm = bmesh.new()

    # 1. Two crossed 3-sided dark charred logs sitting prominently over the glowing coals (12 tris)
    for yaw_deg, tilt_z in ((32.0, 0.004), (-58.0, 0.012)):
        yr = math.radians(yaw_deg)
        axis = Vector((math.cos(yr), math.sin(yr), 0.16)).normalized()
        side = Vector((-math.sin(yr), math.cos(yr), 0.0))
        up = axis.cross(side).normalized()
        p0 = Vector((cx, cy, 0.825 + tilt_z)) - axis * 0.094
        p1 = Vector((cx, cy, 0.825 + tilt_z)) + axis * 0.094
        rad = 0.022

        c0, c1 = [], []
        for s_i in range(3):
            a = math.radians(90.0 + 120.0 * s_i)
            off = side * (rad * math.cos(a)) + up * (rad * math.sin(a))
            c0.append(bm.verts.new(p0 + off))
            c1.append(bm.verts.new(p1 + off * 0.85))
        for s_i in range(3):
            ns = (s_i + 1) % 3
            mid_a = math.radians(150.0 + 120.0 * s_i)
            oh = side * math.cos(mid_a) + up * math.sin(mid_a)
            _make_quad(bm, c0[s_i], c0[ns], c1[ns], c1[s_i], oh, mat_idx=0)

    # 2. Central twisted 3-sided bright golden-yellow inner flame core spire (9 tris)
    core_b, core_m = [], []
    for i in range(3):
        a0 = math.radians(20.0 + 120.0 * i)
        a1 = math.radians(62.0 + 120.0 * i)
        core_b.append(bm.verts.new((cx + 0.048 * math.cos(a0), cy + 0.048 * math.sin(a0), 0.820)))
        core_m.append(bm.verts.new((cx + 0.005 + 0.031 * math.cos(a1), cy - 0.005 + 0.031 * math.sin(a1), 0.960)))
    core_tip = bm.verts.new((cx - 0.004, cy + 0.005, 1.110))

    for i in range(3):
        ni = (i + 1) % 3
        ma = math.radians(80.0 + 120.0 * i)
        oh = Vector((math.cos(ma), math.sin(ma), 0.25))
        _make_quad(bm, core_b[i], core_b[ni], core_m[ni], core_m[i], oh, mat_idx=2)
        _make_tri(bm, core_m[i], core_m[ni], core_tip, oh + Vector((0.0, 0.0, 0.4)), mat_idx=2)

    # 3. Dancing outer vermilion-crimson flame tongues (18 + 3 = 21 tris)
    for idx_t, (ang_deg, r_off, h_mid, h_tip) in enumerate((
        (28.0, 0.044, 0.928, 1.055),
        (152.0, 0.046, 0.920, 1.038),
    )):
        ar = math.radians(ang_deg)
        dir_xy = Vector((math.cos(ar), math.sin(ar), 0.0))
        tan_xy = Vector((-dir_xy.y, dir_xy.x, 0.0))
        base_c = Vector((cx, cy, 0.818)) + dir_xy * r_off
        mid_c = Vector((cx, cy, h_mid)) + dir_xy * (r_off * 1.05) + tan_xy * (0.012 if idx_t == 0 else -0.012)
        tip_pt = Vector((cx, cy, h_tip)) + dir_xy * (r_off * 0.46)

        tb = [
            bm.verts.new(base_c + dir_xy * 0.032),
            bm.verts.new(base_c - dir_xy * 0.018 + tan_xy * 0.038),
            bm.verts.new(base_c - dir_xy * 0.018 - tan_xy * 0.038),
        ]
        tm = [
            bm.verts.new(mid_c + dir_xy * 0.021),
            bm.verts.new(mid_c - dir_xy * 0.012 + tan_xy * 0.024),
            bm.verts.new(mid_c - dir_xy * 0.012 - tan_xy * 0.024),
        ]
        tt = bm.verts.new(tip_pt)
        f_hints = [
            dir_xy + tan_xy + Vector((0.0, 0.0, 0.2)),
            -dir_xy + Vector((0.0, 0.0, 0.2)),
            dir_xy - tan_xy + Vector((0.0, 0.0, 0.2)),
        ]
        for s_i in range(3):
            ns = (s_i + 1) % 3
            _make_quad(bm, tb[s_i], tb[ns], tm[ns], tm[s_i], f_hints[s_i], mat_idx=1)
            _make_tri(bm, tm[s_i], tm[ns], tt, f_hints[s_i] + Vector((0.0, 0.0, 0.4)), mat_idx=1)

    ar3 = math.radians(274.0)
    d3 = Vector((math.cos(ar3), math.sin(ar3), 0.0))
    t3 = Vector((-d3.y, d3.x, 0.0))
    bc3 = Vector((cx, cy, 0.818)) + d3 * 0.045
    l0 = bm.verts.new(bc3 + d3 * 0.034)
    l1 = bm.verts.new(bc3 - d3 * 0.016 + t3 * 0.038)
    l2 = bm.verts.new(bc3 - d3 * 0.016 - t3 * 0.038)
    lt = bm.verts.new(Vector((cx, cy, 1.012)) + d3 * 0.030)
    _make_tri(bm, l0, l1, lt, d3 + t3 + Vector((0.0, 0.0, 0.3)), mat_idx=1)
    _make_tri(bm, l1, l2, lt, -d3 + Vector((0.0, 0.0, 0.3)), mat_idx=1)
    _make_tri(bm, l2, l0, lt, d3 - t3 + Vector((0.0, 0.0, 0.3)), mat_idx=1)

    return C.create_mesh_obj("bongsu_fire", bm, material=[mat_charcoal, mat_flame_outer, mat_flame_core], recalc_normals=False)


def _build_command_flagpole(
    px: float,
    py: float,
    mat_pole: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_steel: bpy.types.Material,
    mat_flag_red: bpy.types.Material,
    mat_flag_indigo: bpy.types.Material,
) -> bpy.types.Object:
    """
    Joseon military command flagpole (`붉은 오방 군령기 깃대`) mounted on the SW corner merlon:
      - Tapered red-pine shaft (6 tris)
      - Bright gilt brass collar + gleaming polished steel spearhead finial (8 tris)
      - +33% horizontally lengthened S-wave banner (~0.29m x 0.20m) with ~84% crimson red cloth field
        and thin ~16% 3-tooth serrated dark-indigo border, yawed ~30° outward toward -Y from the
        SW tower diagonal (`f_dir = (-0.36, -0.933)`) so it shows a broad silhouette and NEVER
        overlaps the central beacon flame in `NW VIEW (315°)`! (36 tris)
    Exact cost: 50 triangles.
    """
    bm = bmesh.new()

    # 1. 3-sided smooth tapered pine pole (z = 0.710 -> 1.365, 6 tris)
    zb, zt = 0.710, 1.365
    rb, rt = 0.019, 0.015
    pb, pt = [], []
    for i in range(3):
        ang = math.radians(30.0 + 120.0 * i)
        ca, sa = math.cos(ang), math.sin(ang)
        pb.append(bm.verts.new((px + rb * ca, py + rb * sa, zb)))
        pt.append(bm.verts.new((px + rt * ca, py + rt * sa, zt)))
    for i in range(3):
        ni = (i + 1) % 3
        ma = math.radians(90.0 + 120.0 * i)
        _make_quad(bm, pb[i], pb[ni], pt[ni], pt[i], Vector((math.cos(ma), math.sin(ma), 0.0)), mat_idx=0, smooth=True)

    # 2. Bright gilt brass collar + gleaming steel spearhead finial (z = 1.350 -> 1.480, 8 tris)
    gs_base = bm.verts.new((px, py, 1.350))
    gs_ring = []
    for i in range(4):
        ang = math.radians(90.0 * i)
        gs_ring.append(bm.verts.new((px + 0.026 * math.cos(ang), py + 0.026 * math.sin(ang), 1.384)))
    sp_tip = bm.verts.new((px, py, 1.480))
    for i in range(4):
        ni = (i + 1) % 4
        ma = math.radians(45.0 + 90.0 * i)
        oh = Vector((math.cos(ma), math.sin(ma), 0.0))
        _make_tri(bm, gs_base, gs_ring[i], gs_ring[ni], oh + Vector((0.0, 0.0, -0.35)), mat_idx=1)
        _make_tri(bm, gs_ring[i], gs_ring[ni], sp_tip, oh + Vector((0.0, 0.0, 0.25)), mat_idx=2)

    # 3. Watertight 3D S-wave crimson & thin serrated dark-indigo banner (3x3x2 = 36 tris)
    # Yawed ~34° outward toward -Y from the 225° SW diagonal (`f_dir = (-0.18, -0.984)`):
    #   - Broad 82.3% silhouette in NE (45°) & SW (225°)
    #   - Clean 57% silhouette to the RIGHT of the pole in NW (315°), completely clear of the flame!
    f_dir = Vector((-0.18, -0.984, 0.0)).normalized()
    f_nrm = Vector((-f_dir.y, f_dir.x, 0.0)).normalized()

    # 4 columns x 4 vertical rows: Col 0 -> Col 1 -> Col 2 = 84% crimson red; Col 2 -> Col 3 = 16% thin serrated indigo border!
    col_specs = [
        (0.012, +0.000, [1.120, 1.186, 1.252, 1.318], True),   # Col 0: lashed to pole
        (0.132, +0.028, [1.106, 1.174, 1.242, 1.310], False),  # Col 1: S-wave belly crest (red)
        (0.258, -0.020, [1.090, 1.161, 1.232, 1.302], False),  # Col 2: S-wave trough / 84% red -> indigo seam
        (0.306, +0.008, [1.080, 1.154, 1.228, 1.300], True),   # Col 3: serrated 3-tooth indigo swallowtail edge
    ]

    front_grid: List[List[bmesh.types.BMVert]] = []
    back_grid: List[List[bmesh.types.BMVert]] = []

    for c_idx, (dist, w_off, z_vals, is_edge_col) in enumerate(col_specs):
        f_col, b_col = [], []
        for r_idx, zv in enumerate(z_vals):
            d_use = dist
            # Carve jagged serrated flame notches along the thin trailing dark-indigo border
            if c_idx == 3 and r_idx in (1, 2):
                d_use = dist - (0.032 if r_idx == 1 else 0.024)
            base_pt = Vector((px, py, zv)) + f_dir * d_use + f_nrm * w_off
            is_perim = is_edge_col or (r_idx == 0) or (r_idx == 3)
            if is_perim:
                v_shared = bm.verts.new(base_pt)
                f_col.append(v_shared)
                b_col.append(v_shared)
            else:
                f_col.append(bm.verts.new(base_pt + f_nrm * 0.0045))
                b_col.append(bm.verts.new(base_pt - f_nrm * 0.0045))
        front_grid.append(f_col)
        back_grid.append(b_col)

    for c_idx in range(3):
        m_idx = 4 if c_idx == 2 else 3
        for r_idx in range(3):
            _make_quad(
                bm,
                front_grid[c_idx][r_idx],
                front_grid[c_idx + 1][r_idx],
                front_grid[c_idx + 1][r_idx + 1],
                front_grid[c_idx][r_idx + 1],
                f_nrm,
                mat_idx=m_idx,
            )
            _make_quad(
                bm,
                back_grid[c_idx][r_idx],
                back_grid[c_idx + 1][r_idx],
                back_grid[c_idx + 1][r_idx + 1],
                back_grid[c_idx][r_idx + 1],
                -f_nrm,
                mat_idx=m_idx,
            )

    return C.create_mesh_obj(
        "bongsu_flagpole",
        bm,
        material=[mat_pole, mat_gold, mat_steel, mat_flag_red, mat_flag_indigo],
        recalc_normals=False,
    )


# ==============================================================================
# 3. MAIN BUILDER ENTRYPOINT
# ==============================================================================

def build_tesla_tower(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, render contact sheet (with warm beacon fire point-light bounce), and export/verify `.glb`
    for Imjin War (1592) Joseon Bongsudae Beacon Tower (`tesla_tower`, <= 400 tris).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # 1. Crisp Triplanar Ashlar Cool-Grey Joseon Granite Shaders
    mat_granite_ashlar = _make_ashlar_granite_material(
        "bongsu_granite_ashlar",
        stone_dark_hex="#8C8F8E",
        stone_light_hex="#B1B3AF",
        mortar_hex="#434644",
        export_base_hex="#9D9F9C",
        brick_width=0.124,
        row_height=0.062,
        mortar_size=0.0068,
        roughness=0.79,
        bump_strength=0.36,
        moss_base=True,
    )
    mat_granite_cap = _make_ashlar_granite_material(
        "bongsu_granite_cap",
        stone_dark_hex="#9D9F9C",
        stone_light_hex="#BEBDB8",
        mortar_hex="#525451",
        export_base_hex="#AEAFAC",
        brick_width=0.155,
        row_height=0.065,
        mortar_size=0.0055,
        roughness=0.75,
        bump_strength=0.28,
        moss_base=False,
    )
    mat_granite_deck = _make_ashlar_granite_material(
        "bongsu_granite_deck",
        stone_dark_hex="#737675",
        stone_light_hex="#8E908E",
        mortar_hex="#3B3D3B",
        export_base_hex="#7F817F",
        brick_width=0.135,
        row_height=0.135,
        mortar_size=0.0065,
        roughness=0.82,
        bump_strength=0.28,
        moss_base=False,
    )
    mat_dark_stone = C.get_pbr_material("dark_granite")

    # 2. Dark Weathered Red-Brown Brick Hearth (#583428) + Soot-Framed Glowing Stoke Arches
    mat_hearth_brick = _make_ashlar_granite_material(
        "bongsu_hearth_brick",
        stone_dark_hex="#4B2B20",
        stone_light_hex="#683D2F",
        mortar_hex="#211613",
        export_base_hex="#583428",
        brick_width=0.062,
        row_height=0.025,
        mortar_size=0.0040,
        roughness=0.84,
        bump_strength=0.30,
        moss_base=False,
    )
    mat_stoke_arch = _make_stoke_arch_material("bongsu_stoke_arch")

    # 3. Dark Charcoal Cast-Iron Brazier + Crackle Ember Bed + High-Contrast Vermilion/Gold Flames
    mat_cast_iron = _make_cast_iron_material("bongsu_cast_iron")
    mat_ember = _make_crackle_ember_material("bongsu_crackle_ember")
    mat_charcoal = C.get_pbr_material("ash_charcoal")

    mat_flame_outer = _make_gradient_flame_material(
        "bongsu_flame_outer",
        low_hex="#FF8C08",
        mid_hex="#FF4800",
        high_hex="#B81600",
        export_hex="#FF5A00",
        strength=1.45,
        z_min=0.82,
        z_max=1.05,
    )
    mat_flame_core = _make_gradient_flame_material(
        "bongsu_flame_core",
        low_hex="#FFE228",
        mid_hex="#FFB200",
        high_hex="#FF6200",
        export_hex="#FFC425",
        strength=1.90,
        z_min=0.82,
        z_max=1.11,
    )

    # 4. Flagpole, Bright Metallic Spear Finial & Crimson/Indigo Command Banner
    mat_pole = C.get_pbr_material("red_pine_timber")
    mat_gold = C.custom_pbr_material(
        "bongsu_bright_gold",
        base_hex="#F2C65C",
        metallic=0.56,
        roughness=0.26,
        noise_scale=20.0,
        color_var=0.12,
        rough_var=0.08,
        bump_strength=0.05,
        voronoi_mix=0.08,
    )
    mat_steel = C.custom_pbr_material(
        "bongsu_bright_steel",
        base_hex="#E6ECF2",
        metallic=0.54,
        roughness=0.22,
        noise_scale=22.0,
        color_var=0.08,
        rough_var=0.06,
        bump_strength=0.03,
        voronoi_mix=0.05,
    )
    mat_flag_red = _make_gunryeong_banner_material("bongsu_gunryeong_red", base_hex="#C22B20", roughness=0.76)
    mat_flag_indigo = _make_gunryeong_banner_material("bongsu_gunryeong_indigo", base_hex="#1D2C4A", roughness=0.80)

    parts: List[bpy.types.Object] = []
    parts.append(_build_plinth(mat_granite_cap, mat_granite_ashlar, mat_dark_stone))
    parts.append(_build_battered_tower(mat_granite_ashlar, mat_granite_cap, mat_granite_deck, mat_dark_stone))
    parts.append(_build_staircase_and_landing(mat_granite_cap, mat_granite_ashlar, mat_granite_deck, mat_dark_stone))
    parts.append(_build_parapet_and_merlons(mat_granite_ashlar, mat_granite_cap, mat_dark_stone))

    hearth_cx, hearth_cy = -0.056, 0.000
    parts.append(_build_octagonal_hearth(hearth_cx, hearth_cy, mat_hearth_brick, mat_granite_cap, mat_stoke_arch))
    parts.append(_build_iron_cauldron(hearth_cx, hearth_cy, mat_cast_iron, mat_ember))
    parts.append(_build_beacon_fire(hearth_cx, hearth_cy, mat_charcoal, mat_flame_outer, mat_flame_core))
    parts.append(_build_command_flagpole(-0.230, -0.296, mat_pole, mat_gold, mat_steel, mat_flag_red, mat_flag_indigo))

    tower_mesh = C.join_and_ground_meshes(
        parts,
        name="JoseonBongsudae",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    if out_sheet_path:
        # Temporary studio fire point light right above the brazier to cast warm orange bounce
        # across the iron cauldron lip, octagonal brick hearth, inner parapet floor, and merlons!
        fire_ldata = bpy.data.lights.new("_bongsu_fire_glow", type="POINT")
        fire_ldata.color = C.hex_to_linear_rgb("#FF6A14")
        fire_ldata.energy = 16.0
        if hasattr(fire_ldata, "shadow_soft_size"):
            fire_ldata.shadow_soft_size = 0.14
        if hasattr(fire_ldata, "use_shadow"):
            fire_ldata.use_shadow = True
        fire_lobj = bpy.data.objects.new("_bongsu_fire_glow", fire_ldata)
        bpy.context.scene.collection.objects.link(fire_lobj)
        fire_lobj.location = (hearth_cx, hearth_cy, 0.96)
        try:
            C._base.render_contact_sheet(
                out_png_path=out_sheet_path,
                target_objs=[tower_mesh],
                title="JOSEON BONGSUDAE BEACON TOWER (TESLA_TOWER)",
                subtitle="IMJIN WAR 1592 / 1X1M GRANITE BEACON PLATFORM & MILITARY FLAG",
                mode="static_ortho",
                arm_obj=None,
                max_tris_badge=max_tris,
            )
        finally:
            if fire_lobj.name in bpy.data.objects:
                bpy.data.objects.remove(fire_lobj, do_unlink=True)
            if fire_ldata.users == 0:
                bpy.data.lights.remove(fire_ldata)

    audit = C._base.export_and_verify_glb(
        export_objs=[tower_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    extra = list(argv[argv.index("--") + 1:]) if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon Bongsudae (tesla_tower) GLB & contact sheet.")
    parser.add_argument("--out-glb", type=str, default="")
    parser.add_argument("--out-sheet", type=str, default="")
    parser.add_argument("--round", type=int, default=2)
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    art_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    glb_out = args.out_glb or os.path.join(art_dir, f"{ASSET_ID}_round_{args.round}.glb")
    sheet_out = args.out_sheet or os.path.join(art_dir, f"{ASSET_ID}_round_{args.round}_compare.png")
    build_tesla_tower(out_glb_path=glb_out, out_sheet_path=sheet_out)
