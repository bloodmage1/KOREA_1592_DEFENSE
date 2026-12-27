#!/usr/bin/env python3
"""
Joseon Dynasty Imjin War (1592) 3D Asset Builder — `wall_wood` (Round 1)
Historical Concept: 조선 야전 목책 · 녹각목 방벽 (1x1m, 반드시 <= 400 tris 엄수!)
  - 1x1m 다짐흙·자갈 야전 지반 기단 (0.96m x 0.96m, strictly within 1.0m x 1.0m footprint, exact min_y = 0.000)
  - 끝을 날카롭게 깎아 세운 적송(赤松) 통나무 말뚝 열 10기 (좌·우 굵은 기둥 말뚝 2기 + 밀착된 중앙 말뚝 8기, 틈새 없는 방벽)
  - 후면 상·하단 2단 가로 횡목(橫木) + 좌·우 사선 받침 버팀목 2기 + 지면 고정 말뚝 2기
  - 전·후면 삼밧줄/새끼줄(짚줄) 입체 결속 매듭 (상단 전면 가로 엮음줄 + 좌우·중앙 횡목 결속 + 버팀목 결속)
  - 전면 하단 사선으로 돌출된 뾰족한 X자 교차 녹각목(鹿角木 · 거마창) 가시 장애물 (전방 돌출창 6기 + 역방향 교차창 5기 + 결속 중심 횡목)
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

ASSET_ID = "wall_wood"
MAX_TRIS = 400


# ==============================================================================
# 1. PROCEDURAL JOSEON RED-PINE BARK, HEARTWOOD, BRAIDED ROPE & FIELD SOIL PBR
# ==============================================================================

def _build_red_pine_bark_material(
    name: str,
    base_hex: str = "#75472C",
    dark_hex: str = "#422515",
    light_hex: str = "#96603E",
    z_stretch: float = 0.14,
    front_rope_z: Optional[float] = None,
) -> bpy.types.Material:
    """
    Joseon red-pine (`적송`) rough bark shader with vertically elongated bark plates,
    fissure bump relief, optional curved upper braided straw-rope wrap band, and COLOR_0 AO.
    """
    mat = C.custom_pbr_material(
        name=name,
        base_hex=base_hex,
        metallic=0.0,
        roughness=0.82,
        noise_scale=18.0,
        color_var=0.26,
        rough_var=0.14,
        bump_strength=0.34,
        voronoi_mix=0.38,
        ao_mix=0.15,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    col_ramp = next((n for n in nodes if n.type == "VALTORGB"), None)
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    bump_node = next((n for n in nodes if n.type == "BUMP"), None)

    if tex_coord is not None:
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-760, 40)
        mapping.inputs["Scale"].default_value = (1.45, 1.45, float(z_stretch))
        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
        for n in nodes:
            if n.type in ("TEX_NOISE", "TEX_VORONOI"):
                links.new(mapping.outputs["Vector"], n.inputs["Vector"])

    if col_ramp is not None:
        col_ramp.color_ramp.elements[0].position = 0.20
        col_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb(dark_hex), 1.0)
        col_ramp.color_ramp.elements[1].position = 0.80
        col_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb(light_hex), 1.0)

    # Optional curved braided straw-rope wrap band hugging each inner cylindrical log at z = front_rope_z
    if front_rope_z is not None and tex_coord is not None and bsdf is not None and bump_node is not None:
        sep = nodes.new("ShaderNodeSeparateXYZ")
        sep.location = (-680, -340)
        links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

        dz = nodes.new("ShaderNodeMath")
        dz.operation = "SUBTRACT"
        dz.location = (-480, -340)
        links.new(sep.outputs["Z"], dz.inputs[0])
        dz.inputs[1].default_value = float(front_rope_z)

        abs_dz = nodes.new("ShaderNodeMath")
        abs_dz.operation = "ABSOLUTE"
        abs_dz.location = (-320, -340)
        links.new(dz.outputs["Value"], abs_dz.inputs[0])

        z_mask = nodes.new("ShaderNodeMapRange")
        z_mask.interpolation_type = "SMOOTHSTEP"
        z_mask.location = (-140, -340)
        z_mask.inputs["From Min"].default_value = 0.026
        z_mask.inputs["From Max"].default_value = 0.017
        links.new(abs_dz.outputs["Value"], z_mask.inputs["Value"])

        # Only wrap across the front half (y < +0.045) so rear stays clean bark between crossbeam knots
        y_gate = nodes.new("ShaderNodeMapRange")
        y_gate.interpolation_type = "SMOOTHSTEP"
        y_gate.location = (-140, -520)
        y_gate.inputs["From Min"].default_value = 0.052
        y_gate.inputs["From Max"].default_value = 0.025
        links.new(sep.outputs["Y"], y_gate.inputs["Value"])

        rope_mask = nodes.new("ShaderNodeMath")
        rope_mask.operation = "MULTIPLY"
        rope_mask.location = (40, -400)
        links.new(z_mask.outputs["Result"], rope_mask.inputs[0])
        links.new(y_gate.outputs["Result"], rope_mask.inputs[1])

        wave = nodes.new("ShaderNodeTexWave")
        wave.location = (-340, -180)
        wave.wave_type = "BANDS"
        wave.bands_direction = "DIAGONAL"
        wave.inputs["Scale"].default_value = 110.0
        wave.inputs["Distortion"].default_value = 1.6
        links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])

        rope_ramp = nodes.new("ShaderNodeValToRGB")
        rope_ramp.location = (-80, -180)
        rope_ramp.color_ramp.elements[0].position = 0.20
        rope_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#A8864F"), 1.0)
        rope_ramp.color_ramp.elements[1].position = 0.80
        rope_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#DFC38B"), 1.0)
        links.new(wave.outputs["Fac"], rope_ramp.inputs["Fac"])

        old_col = bsdf.inputs["Base Color"].links[0].from_socket
        mix_col = nodes.new("ShaderNodeMix")
        mix_col.data_type = "RGBA"
        mix_col.location = (220, 160)
        links.new(rope_mask.outputs["Value"], mix_col.inputs["Factor"])
        links.new(old_col, mix_col.inputs[6])
        links.new(rope_ramp.outputs["Color"], mix_col.inputs[7])
        links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

        rope_lift = nodes.new("ShaderNodeMath")
        rope_lift.operation = "MULTIPLY"
        rope_lift.location = (180, -360)
        links.new(rope_mask.outputs["Value"], rope_lift.inputs[0])
        rope_lift.inputs[1].default_value = 1.6

        old_h = bump_node.inputs["Height"].links[0].from_socket
        add_h = nodes.new("ShaderNodeMath")
        add_h.operation = "ADD"
        add_h.location = (320, -280)
        links.new(old_h, add_h.inputs[0])
        links.new(rope_lift.outputs["Value"], add_h.inputs[1])
        links.new(add_h.outputs["Value"], bump_node.inputs["Height"])

    return mat


def _build_hewn_heartwood_material(name: str = "joseon_hewn_heartwood") -> bpy.types.Material:
    """
    Freshly-axed golden-buff pine heartwood (`깎아낸 적송 속살`) for sharpened conical
    palisade tips, `녹각목` spear points, and sawn beam end-caps.
    """
    mat = C.custom_pbr_material(
        name=name,
        base_hex="#D8B178",
        metallic=0.0,
        roughness=0.64,
        noise_scale=22.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.16,
        voronoi_mix=0.10,
        ao_mix=0.12,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    col_ramp = next((n for n in nodes if n.type == "VALTORGB"), None)
    if tex_coord is not None:
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-760, 40)
        mapping.inputs["Scale"].default_value = (1.6, 1.6, 0.28)
        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
        for n in nodes:
            if n.type in ("TEX_NOISE", "TEX_VORONOI"):
                links.new(mapping.outputs["Vector"], n.inputs["Vector"])
    if col_ramp is not None:
        col_ramp.color_ramp.elements[0].position = 0.18
        col_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#B58950"), 1.0)
        col_ramp.color_ramp.elements[1].position = 0.82
        col_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#ECCB96"), 1.0)
    return mat


def _build_braided_hemp_rope_material(name: str = "joseon_hemp_rope") -> bpy.types.Material:
    """
    Finely-coiled golden-straw braided hemp/rice-straw rope (`삼밧줄 / 새끼줄`) with
    tight cordage wave relief + fibrous straw micro-grain.
    """
    mat = C.custom_pbr_material(
        name=name,
        base_hex="#C9A86E",
        metallic=0.0,
        roughness=0.82,
        noise_scale=58.0,
        color_var=0.18,
        rough_var=0.10,
        bump_strength=0.34,
        voronoi_mix=0.14,
        ao_mix=0.14,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    bump_node = next((n for n in nodes if n.type == "BUMP"), None)
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)

    if tex_coord is not None and bump_node is not None and bsdf is not None:
        wave = nodes.new("ShaderNodeTexWave")
        wave.location = (-560, -320)
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = 115.0
        wave.inputs["Distortion"].default_value = 1.8
        wave.inputs["Detail"].default_value = 3.0
        links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])

        old_h = bump_node.inputs["Height"].links[0].from_socket
        mix_h = nodes.new("ShaderNodeMix")
        mix_h.data_type = "FLOAT"
        mix_h.location = (-120, -240)
        mix_h.inputs["Factor"].default_value = 0.62
        links.new(old_h, mix_h.inputs[2])
        links.new(wave.outputs["Fac"], mix_h.inputs[3])
        links.new(mix_h.outputs[0], bump_node.inputs["Height"])
        bump_node.inputs["Strength"].default_value = 0.42

        old_c = bsdf.inputs["Base Color"].links[0].from_socket
        strand_ramp = nodes.new("ShaderNodeValToRGB")
        strand_ramp.location = (-260, -380)
        strand_ramp.color_ramp.elements[0].position = 0.22
        strand_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#A3814B"), 1.0)
        strand_ramp.color_ramp.elements[1].position = 0.78
        strand_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#DFC28B"), 1.0)
        links.new(wave.outputs["Fac"], strand_ramp.inputs["Fac"])

        mix_c = nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.location = (180, 140)
        mix_c.inputs["Factor"].default_value = 0.36
        links.new(old_c, mix_c.inputs[6])
        links.new(strand_ramp.outputs["Color"], mix_c.inputs[7])
        links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])

    return mat


def _build_lashed_beam_material(
    crossing_xs: Sequence[float],
    band_half_w: float = 0.032,
    base_hex: str = "#6D4127",
    name: str = "joseon_beam_lashed",
) -> bpy.types.Material:
    """
    Horizontal beam / `녹각목` spine shader: red-pine bark base with analytic high-relief
    finely-coiled straw/hemp rope bindings at specified X positions (zero extra tris, zero clipping!).
    """
    mat = _build_red_pine_bark_material(
        name=name,
        base_hex=base_hex,
        dark_hex="#3E2213",
        light_hex="#8E5838",
        z_stretch=0.95,
    )
    if not crossing_xs:
        return mat

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    tex_coord = next(n for n in nodes if n.type == "TEX_COORD")
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bump_node = next(n for n in nodes if n.type == "BUMP")

    sep_xyz = nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-820, -360)
    links.new(tex_coord.outputs["Object"], sep_xyz.inputs["Vector"])

    min_dx_sock = None
    for idx, cx in enumerate(crossing_xs):
        sub_n = nodes.new("ShaderNodeMath")
        sub_n.operation = "SUBTRACT"
        sub_n.location = (-620, -360 - idx * 75)
        links.new(sep_xyz.outputs["X"], sub_n.inputs[0])
        sub_n.inputs[1].default_value = float(cx)

        abs_n = nodes.new("ShaderNodeMath")
        abs_n.operation = "ABSOLUTE"
        abs_n.location = (-460, -360 - idx * 75)
        links.new(sub_n.outputs["Value"], abs_n.inputs[0])

        if min_dx_sock is None:
            min_dx_sock = abs_n.outputs["Value"]
        else:
            m_min = nodes.new("ShaderNodeMath")
            m_min.operation = "MINIMUM"
            m_min.location = (-300, -360 - idx * 75)
            links.new(min_dx_sock, m_min.inputs[0])
            links.new(abs_n.outputs["Value"], m_min.inputs[1])
            min_dx_sock = m_min.outputs["Value"]

    rope_mask = nodes.new("ShaderNodeMapRange")
    rope_mask.interpolation_type = "SMOOTHSTEP"
    rope_mask.location = (-100, -420)
    rope_mask.inputs["From Min"].default_value = float(band_half_w)
    rope_mask.inputs["From Max"].default_value = float(band_half_w * 0.68)
    links.new(min_dx_sock, rope_mask.inputs["Value"])

    wave = nodes.new("ShaderNodeTexWave")
    wave.location = (-320, -220)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 115.0
    wave.inputs["Distortion"].default_value = 1.6
    links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])

    rope_ramp = nodes.new("ShaderNodeValToRGB")
    rope_ramp.location = (-60, -220)
    rope_ramp.color_ramp.elements[0].position = 0.22
    rope_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#A3814B"), 1.0)
    rope_ramp.color_ramp.elements[1].position = 0.78
    rope_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#DFC28B"), 1.0)
    links.new(wave.outputs["Fac"], rope_ramp.inputs["Fac"])

    old_col = bsdf.inputs["Base Color"].links[0].from_socket
    mix_col = nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.location = (220, 180)
    links.new(rope_mask.outputs["Result"], mix_col.inputs["Factor"])
    links.new(old_col, mix_col.inputs[6])
    links.new(rope_ramp.outputs["Color"], mix_col.inputs[7])
    links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

    rope_lift = nodes.new("ShaderNodeMath")
    rope_lift.operation = "MULTIPLY"
    rope_lift.location = (60, -340)
    links.new(rope_mask.outputs["Result"], rope_lift.inputs[0])
    rope_lift.inputs[1].default_value = 1.75

    strand_mod = nodes.new("ShaderNodeMath")
    strand_mod.operation = "MULTIPLY"
    strand_mod.location = (60, -470)
    links.new(rope_mask.outputs["Result"], strand_mod.inputs[0])
    links.new(wave.outputs["Fac"], strand_mod.inputs[1])

    rope_h = nodes.new("ShaderNodeMath")
    rope_h.operation = "ADD"
    rope_h.location = (200, -400)
    links.new(rope_lift.outputs["Value"], rope_h.inputs[0])
    links.new(strand_mod.outputs["Value"], rope_h.inputs[1])

    old_h = bump_node.inputs["Height"].links[0].from_socket
    add_h = nodes.new("ShaderNodeMath")
    add_h.operation = "ADD"
    add_h.location = (330, -300)
    links.new(old_h, add_h.inputs[0])
    links.new(rope_h.outputs["Value"], add_h.inputs[1])
    links.new(add_h.outputs["Value"], bump_node.inputs["Height"])
    bump_node.inputs["Strength"].default_value = 0.42

    return mat


def _build_field_earth_material(name: str = "joseon_field_earth") -> bpy.types.Material:
    """
    Compacted Joseon field-loam earth bed (`야전 다짐흙·자갈 지반`) with scattered
    Voronoi grey-tan stones, clod bump relief, and darkened trench AO under the logs & stakes.
    """
    mat = C.custom_pbr_material(
        name=name,
        base_hex="#816748",
        metallic=0.0,
        roughness=0.92,
        noise_scale=18.0,
        color_var=0.26,
        rough_var=0.10,
        bump_strength=0.40,
        voronoi_mix=0.32,
        ao_mix=0.16,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (940, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (660, 0)
    bsdf.inputs["Base Color"].default_value = (*C.hex_to_linear_rgb("#816748"), 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.91
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-980, 0)

    soil_noise = nodes.new("ShaderNodeTexNoise")
    soil_noise.location = (-700, 220)
    soil_noise.inputs["Scale"].default_value = 17.0
    soil_noise.inputs["Detail"].default_value = 8.0
    soil_noise.inputs["Roughness"].default_value = 0.74
    links.new(tex_coord.outputs["Object"], soil_noise.inputs["Vector"])

    soil_ramp = nodes.new("ShaderNodeValToRGB")
    soil_ramp.location = (-430, 240)
    soil_ramp.color_ramp.elements[0].position = 0.20
    soil_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#54402B"), 1.0)
    soil_ramp.color_ramp.elements[1].position = 0.80
    soil_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#9E805B"), 1.0)
    links.new(soil_noise.outputs["Fac"], soil_ramp.inputs["Fac"])

    # Darkened earth trench contact shadow right along the palisade row (y ~ +0.025)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-700, 420)
    links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

    dy_wall = nodes.new("ShaderNodeMath")
    dy_wall.operation = "SUBTRACT"
    dy_wall.location = (-520, 420)
    links.new(sep.outputs["Y"], dy_wall.inputs[0])
    dy_wall.inputs[1].default_value = 0.025

    abs_dy = nodes.new("ShaderNodeMath")
    abs_dy.operation = "ABSOLUTE"
    abs_dy.location = (-360, 420)
    links.new(dy_wall.outputs["Value"], abs_dy.inputs[0])

    trench_ao = nodes.new("ShaderNodeMapRange")
    trench_ao.interpolation_type = "SMOOTHSTEP"
    trench_ao.location = (-180, 420)
    trench_ao.inputs["From Min"].default_value = 0.02
    trench_ao.inputs["From Max"].default_value = 0.14
    trench_ao.inputs["To Min"].default_value = 0.55
    trench_ao.inputs["To Max"].default_value = 1.00
    links.new(abs_dy.outputs["Value"], trench_ao.inputs["Value"])

    trench_dark = nodes.new("ShaderNodeMix")
    trench_dark.data_type = "RGBA"
    trench_dark.blend_type = "MULTIPLY"
    trench_dark.location = (20, 300)
    trench_dark.inputs["Factor"].default_value = 0.45
    links.new(soil_ramp.outputs["Color"], trench_dark.inputs[6])
    links.new(trench_ao.outputs["Result"], trench_dark.inputs[7])

    # Scattered grey-tan field pebbles via Voronoi cells
    vor_pebble = nodes.new("ShaderNodeTexVoronoi")
    vor_pebble.location = (-700, -110)
    vor_pebble.inputs["Scale"].default_value = 23.0
    vor_pebble.inputs["Randomness"].default_value = 0.95
    links.new(tex_coord.outputs["Object"], vor_pebble.inputs["Vector"])

    cell_gate = nodes.new("ShaderNodeMapRange")
    cell_gate.location = (-440, -250)
    cell_gate.inputs["From Min"].default_value = 0.65
    cell_gate.inputs["From Max"].default_value = 0.72
    links.new(vor_pebble.outputs["Color"], cell_gate.inputs["Value"])

    pebble_shape = nodes.new("ShaderNodeMapRange")
    pebble_shape.interpolation_type = "SMOOTHSTEP"
    pebble_shape.location = (-440, -60)
    pebble_shape.inputs["From Min"].default_value = 0.35
    pebble_shape.inputs["From Max"].default_value = 0.10
    links.new(vor_pebble.outputs["Distance"], pebble_shape.inputs["Value"])

    pebble_mask = nodes.new("ShaderNodeMath")
    pebble_mask.operation = "MULTIPLY"
    pebble_mask.location = (-190, -120)
    links.new(pebble_shape.outputs["Result"], pebble_mask.inputs[0])
    links.new(cell_gate.outputs["Result"], pebble_mask.inputs[1])

    mix_pebble = nodes.new("ShaderNodeMix")
    mix_pebble.data_type = "RGBA"
    mix_pebble.location = (200, 200)
    links.new(pebble_mask.outputs["Value"], mix_pebble.inputs["Factor"])
    links.new(trench_dark.outputs[2], mix_pebble.inputs[6])
    mix_pebble.inputs[7].default_value = (*C.hex_to_linear_rgb("#969085"), 1.0)

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (200, 380)
    vc_node.layer_name = "COLOR_0"

    ao_mix = nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.location = (420, 210)
    ao_mix.inputs["Factor"].default_value = 0.16
    links.new(mix_pebble.outputs[2], ao_mix.inputs[6])
    links.new(vc_node.outputs["Color"], ao_mix.inputs[7])
    links.new(ao_mix.outputs[2], bsdf.inputs["Base Color"])

    h_mix = nodes.new("ShaderNodeMix")
    h_mix.data_type = "FLOAT"
    h_mix.location = (120, -120)
    h_mix.inputs["Factor"].default_value = 0.58
    links.new(soil_noise.outputs["Fac"], h_mix.inputs[2])
    links.new(pebble_mask.outputs["Value"], h_mix.inputs[3])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (380, -140)
    bump.inputs["Strength"].default_value = 0.56
    bump.inputs["Distance"].default_value = 0.025
    links.new(h_mix.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ==============================================================================
# 2. CLEAN LOW-POLY BMESH SCULPTING HELPERS (EXACT TRIANGLE ACCOUNTING)
# ==============================================================================

def _build_earth_plinth(
    width_x: float,
    depth_y: float,
    height_z: float,
    curb_mat: bpy.types.Material,
    bed_mat: bpy.types.Material,
) -> bpy.types.Object:
    """
    1x1m compacted Joseon field-earth slab (10 tris: 4 battered side quads + 1 top quad).
    Exact min_z == 0.000, strictly within 1.0m x 1.0m footprint.
    """
    bm = bmesh.new()
    hx0, hy0 = 0.5 * float(width_x), 0.5 * float(depth_y)
    batter = 0.008
    hx1, hy1 = hx0 - batter, hy0 - batter

    bot = [
        bm.verts.new((-hx0, -hy0, 0.000)),
        bm.verts.new((+hx0, -hy0, 0.000)),
        bm.verts.new((+hx0, +hy0, 0.000)),
        bm.verts.new((-hx0, +hy0, 0.000)),
    ]
    top = [
        bm.verts.new((-hx1, -hy1, float(height_z))),
        bm.verts.new((+hx1, -hy1, float(height_z))),
        bm.verts.new((+hx1, +hy1, float(height_z))),
        bm.verts.new((-hx1, +hy1, float(height_z))),
    ]

    for i in range(4):
        ni = (i + 1) % 4
        f_side = bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
        f_side.material_index = 0
        f_side.smooth = False

    f_top = bm.faces.new(top)
    f_top.material_index = 1
    f_top.smooth = False

    return C.create_mesh_obj("earth_plinth", bm, material=[curb_mat, bed_mat])


def _build_field_stone_4(
    name: str,
    center_xyz: Tuple[float, float, float],
    rx: float,
    ry: float,
    height: float,
    rot_deg: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Low-poly 4-sided smooth-shaded rounded field pebble embedded in the dirt surface (4 tris)."""
    bm = bmesh.new()
    cx, cy, cz = center_xyz
    r0 = math.radians(rot_deg)
    ring = []
    for i in range(4):
        ang = r0 + (0.5 * math.pi * i)
        ring.append(bm.verts.new((cx + rx * math.cos(ang), cy + ry * math.sin(ang), cz)))
    apex = bm.verts.new((cx + rx * 0.08, cy - ry * 0.06, cz + height))
    for i in range(4):
        ni = (i + 1) % 4
        f = bm.faces.new((ring[i], ring[ni], apex))
        f.smooth = True
    return C.create_mesh_obj(name, bm, material=mat)


def _build_sharpened_palisade_log(
    name: str,
    idx: int,
    cx: float,
    cy: float,
    z_base: float,
    z_shoulder: float,
    z_tip: float,
    rx: float,
    ry: float,
    sides: int,
    start_deg: float,
    lean_xy: Tuple[float, float],
    bark_mat: bpy.types.Material,
    tip_mat: bpy.types.Material,
) -> bpy.types.Object:
    """
    Vertical peeled/rough Joseon red-pine palisade log (`3 * sides` tris):
      - Smooth-shaded cylindrical bark trunk (`sides` quads)
      - Flat-shaded freshly-axed golden-buff heartwood conical point (`sides` triangles)
      - Open bottom embedded into the compacted earth bed.
    """
    bm = bmesh.new()
    s_rad = math.radians(float(start_deg))
    lx, ly = float(lean_xy[0]), float(lean_xy[1])

    bot_ring: List[bmesh.types.BMVert] = []
    sh_ring: List[bmesh.types.BMVert] = []

    for i in range(int(sides)):
        ang = s_rad + (2.0 * math.pi * i) / float(sides)
        ca, sa = math.cos(ang), math.sin(ang)
        jit = 1.0 + 0.024 * math.sin(ang * 2.0 + idx * 1.7)
        bot_ring.append(bm.verts.new((
            cx + rx * jit * ca,
            cy + ry * jit * sa,
            z_base,
        )))
        z_sh_i = z_shoulder + 0.008 * math.cos(ang + idx * 1.4)
        sh_ring.append(bm.verts.new((
            cx + lx * 0.72 + rx * 0.94 * jit * ca,
            cy + ly * 0.72 + ry * 0.94 * jit * sa,
            z_sh_i,
        )))

    apex = bm.verts.new((cx + lx, cy + ly, z_tip))

    for i in range(int(sides)):
        ni = (i + 1) % int(sides)
        f_trunk = bm.faces.new((bot_ring[i], bot_ring[ni], sh_ring[ni], sh_ring[i]))
        f_trunk.material_index = 0
        f_trunk.smooth = True

        f_tip = bm.faces.new((sh_ring[i], sh_ring[ni], apex))
        f_tip.material_index = 1
        f_tip.smooth = False

    return C.create_mesh_obj(name, bm, material=[bark_mat, tip_mat])


def _build_post_rope_collar(
    name: str,
    idx: int,
    cx: float,
    cy: float,
    z_center: float,
    height: float,
    rx: float,
    ry: float,
    sides: int,
    start_deg: float,
    lean_xy: Tuple[float, float],
    z_shoulder: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """
    Snug `sides`-gon concentric rope collar (`2 * sides` tris; 10 tris when sides=5)
    matching the exact polygon orientation & lean of a vertical palisade post so
    there is zero polygon clipping and zero hollow air gap.
    """
    bm = bmesh.new()
    s_rad = math.radians(float(start_deg))
    t_mid = max(0.0, min(1.0, (z_center - 0.052) / max(0.2, z_shoulder - 0.052)))
    ox = cx + float(lean_xy[0]) * 0.72 * t_mid
    oy = cy + float(lean_xy[1]) * 0.72 * t_mid
    taper = 1.0 - 0.06 * t_mid
    hz = 0.5 * float(height)

    bot_ring: List[bmesh.types.BMVert] = []
    top_ring: List[bmesh.types.BMVert] = []

    for i in range(int(sides)):
        ang = s_rad + (2.0 * math.pi * i) / float(sides)
        ca, sa = math.cos(ang), math.sin(ang)
        jit = 1.0 + 0.024 * math.sin(ang * 2.0 + idx * 1.7)
        rr_x = (rx * taper * jit) + 0.0085
        rr_y = (ry * taper * jit) + 0.0085
        bot_ring.append(bm.verts.new((ox + rr_x * ca, oy + rr_y * sa, z_center - hz)))
        top_ring.append(bm.verts.new((ox + rr_x * ca, oy + rr_y * sa, z_center + hz)))

    for i in range(int(sides)):
        ni = (i + 1) % int(sides)
        f = bm.faces.new((bot_ring[i], bot_ring[ni], top_ring[ni], top_ring[i]))
        f.smooth = True

    return C.create_mesh_obj(name, bm, material=mat)


def _build_sharpened_angled_stake(
    name: str,
    p_base: Tuple[float, float, float],
    p_tip: Tuple[float, float, float],
    r_base: float,
    r_shoulder: float,
    tip_frac: float,
    sides: int,
    roll_deg: float,
    bark_mat: bpy.types.Material,
    tip_mat: bpy.types.Material,
) -> bpy.types.Object:
    """
    Angled sharpened `녹각목 / 거마창` wooden pike (`3 * sides` tris; 9 tris when sides=3):
      - Smooth-shaded red-pine bark shaft from buried ground root to shoulder
      - Flat-shaded bright golden-buff heartwood sharpened point.
    """
    bm = bmesh.new()
    v0 = Vector(p_base)
    v1 = Vector(p_tip)
    axis = (v1 - v0).normalized()
    v_sh = v0.lerp(v1, 1.0 - float(tip_frac))

    up_ref = Vector((0.0, 0.0, 1.0)) if abs(axis.z) < 0.94 else Vector((1.0, 0.0, 0.0))
    u_vec = up_ref.cross(axis).normalized()
    v_vec = axis.cross(u_vec).normalized()

    roll_rad = math.radians(float(roll_deg))
    bot_ring: List[bmesh.types.BMVert] = []
    sh_ring: List[bmesh.types.BMVert] = []

    for i in range(int(sides)):
        ang = roll_rad + (2.0 * math.pi * i) / float(sides)
        radial = u_vec * math.cos(ang) + v_vec * math.sin(ang)
        bot_ring.append(bm.verts.new(v0 + radial * float(r_base)))
        sh_ring.append(bm.verts.new(v_sh + radial * float(r_shoulder)))

    apex = bm.verts.new(v1)

    for i in range(int(sides)):
        ni = (i + 1) % int(sides)
        f_shaft = bm.faces.new((bot_ring[i], bot_ring[ni], sh_ring[ni], sh_ring[i]))
        f_shaft.material_index = 0
        f_shaft.smooth = True

        f_tip = bm.faces.new((sh_ring[i], sh_ring[ni], apex))
        f_tip.material_index = 1
        f_tip.smooth = False

    return C.create_mesh_obj(name, bm, material=[bark_mat, tip_mat])


def _build_round_timber_pole(
    name: str,
    p_a: Tuple[float, float, float],
    p_b: Tuple[float, float, float],
    r_a: float,
    r_b: float,
    sides: int,
    roll_deg: float,
    cap_a: bool,
    cap_b: bool,
    bark_mat: bpy.types.Material,
    cut_mat: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Low-poly round timber crossbeam, diagonal buttress strut, ground peg, or concentric
    rope sleeve with smooth-shaded cylinder and optional flat pale sawn-wood end caps.
    """
    bm = bmesh.new()
    va = Vector(p_a)
    vb = Vector(p_b)
    axis = (vb - va).normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(axis.z) < 0.94 else Vector((0.0, -1.0, 0.0))
    u_vec = up_ref.cross(axis).normalized()
    v_vec = axis.cross(u_vec).normalized()

    roll_rad = math.radians(float(roll_deg))
    ring_a: List[bmesh.types.BMVert] = []
    ring_b: List[bmesh.types.BMVert] = []

    for i in range(int(sides)):
        ang = roll_rad + (2.0 * math.pi * i) / float(sides)
        radial = u_vec * math.cos(ang) + v_vec * math.sin(ang)
        ring_a.append(bm.verts.new(va + radial * float(r_a)))
        ring_b.append(bm.verts.new(vb + radial * float(r_b)))

    for i in range(int(sides)):
        ni = (i + 1) % int(sides)
        f = bm.faces.new((ring_a[i], ring_a[ni], ring_b[ni], ring_b[i]))
        f.material_index = 0
        f.smooth = True

    cap_idx = 1 if (cut_mat is not None) else 0
    if cap_a:
        fa = bm.faces.new(list(reversed(ring_a)))
        fa.material_index = cap_idx
        fa.smooth = False
    if cap_b:
        fb = bm.faces.new(ring_b)
        fb.material_index = cap_idx
        fb.smooth = False

    mats = [bark_mat, cut_mat] if cut_mat is not None else [bark_mat]
    return C.create_mesh_obj(name, bm, material=mats)


def _enforce_mesh_outward_normals(mesh_obj: bpy.types.Object) -> None:
    """
    Ensure every disconnected sub-shell in the joined mesh has outward-facing normals
    (prevents open-ended 3/4/5-quad sleeves from ever inverting during recalc_face_normals).
    """
    me = mesh_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    visited = set()
    for seed_f in bm.faces:
        if seed_f.index in visited:
            continue
        comp_faces = []
        stack = [seed_f]
        visited.add(seed_f.index)
        while stack:
            cf = stack.pop()
            comp_faces.append(cf)
            for e in cf.edges:
                for lf in e.link_faces:
                    if lf.index not in visited:
                        visited.add(lf.index)
                        stack.append(lf)

        comp_verts = {v for f in comp_faces for v in f.verts}
        if not comp_verts:
            continue
        centroid = sum((v.co for v in comp_verts), Vector((0.0, 0.0, 0.0))) / float(len(comp_verts))

        score = 0.0
        for f in comp_faces:
            f.normal_update()
            score += (f.calc_center_median() - centroid).dot(f.normal) * f.calc_area()
        if score < 0.0:
            for f in comp_faces:
                f.normal_flip()

    bm.to_mesh(me)
    bm.free()
    me.update()


# ==============================================================================
# 3. MAIN ASSET ASSEMBLY (`build_wall_wood`)
# ==============================================================================

def build_wall_wood(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, ground, audit, and export Joseon Imjin War (1592) `wall_wood` (1x1m, <= 400 tris).
    Exact deterministic triangle count: 398 / 400 tris.
    """
    C.reset_scene()
    max_tris = min(MAX_TRIS, C.get_asset_max_tris(ASSET_ID))

    z_beam_hi = 0.775
    z_beam_lo = 0.265
    y_beam_rear = +0.102

    # Forward & counter pike X coordinates along the front `녹각목` spine
    fwd_pike_xs = [-0.365, -0.219, -0.073, +0.073, +0.219, +0.365]
    cnt_pike_xs = [-0.292, -0.146,  0.000, +0.146, +0.292]
    all_spine_crossings = sorted(fwd_pike_xs + cnt_pike_xs)

    # Materials
    mat_earth_bed = _build_field_earth_material("joseon_wall_earth_bed")
    mat_earth_curb = C.custom_pbr_material(
        name="joseon_wall_earth_curb",
        base_hex="#685036",
        metallic=0.0,
        roughness=0.91,
        noise_scale=20.0,
        color_var=0.24,
        rough_var=0.10,
        bump_strength=0.36,
        voronoi_mix=0.28,
        ao_mix=0.16,
        reuse_existing=False,
    )
    mat_field_stone = C.custom_pbr_material(
        name="joseon_field_pebble",
        base_hex="#7E766A",
        metallic=0.0,
        roughness=0.86,
        noise_scale=22.0,
        color_var=0.20,
        rough_var=0.12,
        bump_strength=0.26,
        voronoi_mix=0.35,
        ao_mix=0.16,
        reuse_existing=False,
    )

    # Outer post / strut bark (clean bark; carries real 3D rope sleeves)
    mat_bark_outer_a = _build_red_pine_bark_material(
        "joseon_red_pine_outer_a",
        base_hex="#78492D",
        dark_hex="#462716",
        light_hex="#9A6340",
        z_stretch=0.14,
        front_rope_z=None,
    )
    mat_bark_outer_b = _build_red_pine_bark_material(
        "joseon_red_pine_outer_b",
        base_hex="#643C24",
        dark_hex="#3A2012",
        light_hex="#865335",
        z_stretch=0.15,
        front_rope_z=None,
    )

    # Inner palisade logs: carry curved braided-straw rope wrap over each front belly at z_beam_hi
    mat_bark_inner_a = _build_red_pine_bark_material(
        "joseon_red_pine_inner_a",
        base_hex="#78492D",
        dark_hex="#462716",
        light_hex="#9A6340",
        z_stretch=0.14,
        front_rope_z=z_beam_hi,
    )
    mat_bark_inner_b = _build_red_pine_bark_material(
        "joseon_red_pine_inner_b",
        base_hex="#643C24",
        dark_hex="#3A2012",
        light_hex="#865335",
        z_stretch=0.15,
        front_rope_z=z_beam_hi,
    )

    mat_heartwood = _build_hewn_heartwood_material("joseon_hewn_heartwood")
    mat_hemp_rope = _build_braided_hemp_rope_material("joseon_hemp_rope")

    # Horizontal rear crossbeams & front `녹각목` spine with zero-clipping braided rope bindings
    mat_crossbeam_lashed = _build_lashed_beam_material(
        crossing_xs=[-0.402, 0.000, +0.402],
        band_half_w=0.044,
        base_hex="#724429",
        name="joseon_crossbeam_lashed",
    )
    mat_spine_lashed = _build_lashed_beam_material(
        crossing_xs=all_spine_crossings,
        band_half_w=0.024,
        base_hex="#6B3F26",
        name="joseon_spine_lashed",
    )

    parts: List[bpy.types.Object] = []

    # 1. 1x1m Compacted Earth & Pebble Field Plinth (0.96m x 0.96m, exact min_z = 0.000) -> 10 tris
    plinth_h = 0.072
    parts.append(
        _build_earth_plinth(
            width_x=0.960,
            depth_y=0.960,
            height_z=plinth_h,
            curb_mat=mat_earth_curb,
            bed_mat=mat_earth_bed,
        )
    )

    # 1b. Rounded 3D Field Stone on Rear Dirt Courtyard -> 4 tris
    parts.append(
        _build_field_stone_4(
            "field_stone_courtyard",
            center_xyz=(+0.095, +0.275, 0.066),
            rx=0.044,
            ry=0.036,
            height=0.022,
            rot_deg=32.0,
            mat=mat_field_stone,
        )
    )

    # 2. 10 Tightly-Packed Sharpened Red-Pine Palisade Logs (10 x 15 = 150 tris)
    log_specs = [
        # (cx,    cy,     rx,    ry,    z_sh,  z_tip, deg,   lean_xy,            use_aged)
        (-0.402, +0.025, 0.056, 0.058, 0.985, 1.190, 18.0, (-0.004, -0.002), False),
        (-0.310, +0.022, 0.048, 0.049, 0.892, 1.072, 54.0, (+0.002, -0.004), True),
        (-0.222, +0.027, 0.047, 0.048, 0.916, 1.098, 12.0, (-0.002, +0.003), False),
        (-0.133, +0.023, 0.048, 0.049, 0.880, 1.056, 42.0, (+0.003, -0.003), True),
        (-0.044, +0.026, 0.047, 0.048, 0.908, 1.088,  6.0, (-0.002, +0.002), False),
        (+0.044, +0.023, 0.048, 0.049, 0.922, 1.104, 36.0, (+0.002, -0.003), True),
        (+0.133, +0.027, 0.047, 0.048, 0.886, 1.064, 20.0, (-0.003, +0.003), False),
        (+0.222, +0.022, 0.048, 0.049, 0.912, 1.092, 48.0, (+0.002, -0.002), True),
        (+0.310, +0.026, 0.047, 0.048, 0.890, 1.068, 14.0, (-0.002, +0.002), False),
        (+0.402, +0.025, 0.056, 0.058, 0.990, 1.195, 30.0, (+0.004, -0.002), True),
    ]
    for idx, (cx, cy, rx, ry, z_sh, z_tip, s_deg, lean_xy, is_aged) in enumerate(log_specs):
        is_outer = idx in (0, 9)
        if is_outer:
            b_mat = mat_bark_outer_b if is_aged else mat_bark_outer_a
        else:
            b_mat = mat_bark_inner_b if is_aged else mat_bark_inner_a
        parts.append(
            _build_sharpened_palisade_log(
                name=f"palisade_log_{idx:02d}",
                idx=idx,
                cx=cx,
                cy=cy,
                z_base=0.052,
                z_shoulder=z_sh,
                z_tip=z_tip,
                rx=rx,
                ry=ry,
                sides=5,
                start_deg=s_deg,
                lean_xy=lean_xy,
                bark_mat=b_mat,
                tip_mat=mat_heartwood,
            )
        )

    # 3. Rear Horizontal Crossbeams (Upper z=0.775m, Lower z=0.265m) -> 2 x 12 = 24 tris
    parts.append(
        _build_round_timber_pole(
            name="rear_crossbeam_upper",
            p_a=(-0.468, y_beam_rear, z_beam_hi),
            p_b=(+0.468, y_beam_rear, z_beam_hi),
            r_a=0.039,
            r_b=0.038,
            sides=4,
            roll_deg=45.0,
            cap_a=True,
            cap_b=True,
            bark_mat=mat_crossbeam_lashed,
            cut_mat=mat_heartwood,
        )
    )
    parts.append(
        _build_round_timber_pole(
            name="rear_crossbeam_lower",
            p_a=(-0.468, y_beam_rear, z_beam_lo),
            p_b=(+0.468, y_beam_rear, z_beam_lo),
            r_a=0.037,
            r_b=0.038,
            sides=4,
            roll_deg=45.0,
            cap_a=True,
            cap_b=True,
            bark_mat=mat_crossbeam_lashed,
            cut_mat=mat_heartwood,
        )
    )

    # 4. 2 Rear Diagonal Buttress Struts (16 tris) + 2 Rear Corner 4-Sided Ground Pegs (20 tris) -> 36 tris
    strut_specs = [
        ((-0.326, +0.104, 0.740), (-0.346, +0.396, 0.052)),
        ((+0.326, +0.104, 0.740), (+0.346, +0.396, 0.052)),
    ]
    for s_i, (p_top, p_bot) in enumerate(strut_specs):
        parts.append(
            _build_round_timber_pole(
                name=f"rear_buttress_strut_{s_i}",
                p_a=p_top,
                p_b=p_bot,
                r_a=0.035,
                r_b=0.038,
                sides=4,
                roll_deg=45.0,
                cap_a=False,
                cap_b=False,
                bark_mat=mat_bark_outer_b if s_i == 0 else mat_bark_outer_a,
                cut_mat=None,
            )
        )

    for p_i, px in enumerate((-0.418, +0.418)):
        parts.append(
            _build_round_timber_pole(
                name=f"rear_anchor_peg_{p_i}",
                p_a=(px, +0.405, 0.052),
                p_b=(px, +0.405, 0.180),
                r_a=0.025,
                r_b=0.023,
                sides=4,
                roll_deg=45.0,
                cap_a=False,
                cap_b=True,
                bark_mat=mat_bark_outer_a,
                cut_mat=mat_heartwood,
            )
        )

    # 5. Front Lower X-Crossed `녹각목 / 거마창` Cheval-de-Frise Spiked Obstacle
    #    5a. Central horizontal `녹각목` spine pole (lowered to z=0.186 so forward pikes jut boldly forward) -> 12 tris
    y_spine = -0.242
    z_spine = 0.186
    parts.append(
        _build_round_timber_pole(
            name="front_nokgakmok_spine",
            p_a=(-0.438, y_spine, z_spine),
            p_b=(+0.438, y_spine, z_spine),
            r_a=0.032,
            r_b=0.032,
            sides=4,
            roll_deg=45.0,
            cap_a=True,
            cap_b=True,
            bark_mat=mat_spine_lashed,
            cut_mat=mat_heartwood,
        )
    )

    #    5b. 6 Forward-Upward Sharpened Pikes (aggressive ~31 deg forward-upward pike angle so full shaft &
    #        gleaming golden-tan spear tips read boldly in 40.3 deg ortho view!) -> 6 x 9 = 54 tris
    for f_i, fx in enumerate(fwd_pike_xs):
        dz_jit = 0.008 * ((f_i % 2) * 2 - 1)
        parts.append(
            _build_sharpened_angled_stake(
                name=f"nokgakmok_fwd_pike_{f_i}",
                p_base=(fx, -0.048, 0.056),
                p_tip=(fx, -0.454, 0.312 + dz_jit),
                r_base=0.027,
                r_shoulder=0.023,
                tip_frac=0.36,
                sides=3,
                roll_deg=90.0,
                bark_mat=mat_bark_outer_a if (f_i % 2 == 0) else mat_bark_outer_b,
                tip_mat=mat_heartwood,
            )
        )

    #    5c. 5 Staggered Counter-Pikes (steep ~51 deg upward-backward X-crossing angle) -> 5 x 9 = 45 tris
    for c_i, cx in enumerate(cnt_pike_xs):
        dz_jit = 0.008 * (((c_i + 1) % 2) * 2 - 1)
        parts.append(
            _build_sharpened_angled_stake(
                name=f"nokgakmok_counter_pike_{c_i}",
                p_base=(cx, -0.368, 0.054),
                p_tip=(cx, -0.102, 0.384 + dz_jit),
                r_base=0.026,
                r_shoulder=0.022,
                tip_frac=0.35,
                sides=3,
                roll_deg=90.0,
                bark_mat=mat_bark_outer_b if (c_i % 2 == 0) else mat_bark_outer_a,
                tip_mat=mat_heartwood,
            )
        )

    # 6. Zero-Clipping Concentric 3D Braided Hemp / Straw Rope Lashings -> 64 tris
    #    6a. Front V-groove bridging rope bar at z_beam_hi (connects the curved log-belly wraps into a
    #        continuous scalloped weave across all 10 logs!) -> 8 tris
    parts.append(
        _build_round_timber_pole(
            name="rope_front_upper_bridge",
            p_a=(-0.415, -0.009, z_beam_hi),
            p_b=(+0.415, -0.009, z_beam_hi),
            r_a=0.019,
            r_b=0.019,
            sides=4,
            roll_deg=45.0,
            cap_a=False,
            cap_b=False,
            bark_mat=mat_hemp_rope,
            cut_mat=None,
        )
    )

    #    6b. 4 Snug 5-Sided Concentric Rope Collars around Left & Right Outer Anchor Posts
    #        (Upper & Lower; zero hollow air gap, zero polygon clipping!) -> 4 x 10 = 40 tris
    for post_idx in (0, 9):
        cx, cy, rx, ry, z_sh, _, s_deg, lean_xy, _ = log_specs[post_idx]
        for lvl_tag, z_lvl in (("hi", z_beam_hi), ("lo", z_beam_lo)):
            parts.append(
                _build_post_rope_collar(
                    name=f"rope_outer_post_{post_idx}_{lvl_tag}",
                    idx=post_idx,
                    cx=cx,
                    cy=cy,
                    z_center=z_lvl,
                    height=0.070,
                    rx=rx,
                    ry=ry,
                    sides=5,
                    start_deg=s_deg,
                    lean_xy=lean_xy,
                    z_shoulder=z_sh,
                    mat=mat_hemp_rope,
                )
            )

    #    6c. 2 Snug 4-Sided Concentric Rope Collars on Rear Diagonal Buttress Struts -> 2 x 8 = 16 tris
    for s_i, (p_top, p_bot) in enumerate(strut_specs):
        vt = Vector(p_top)
        vb = Vector(p_bot)
        c_a = vt.lerp(vb, 0.10)
        c_b = vt.lerp(vb, 0.21)
        parts.append(
            _build_round_timber_pole(
                name=f"rope_strut_collar_{s_i}",
                p_a=tuple(c_a),
                p_b=tuple(c_b),
                r_a=0.0435,
                r_b=0.0440,
                sides=4,
                roll_deg=45.0,
                cap_a=False,
                cap_b=False,
                bark_mat=mat_hemp_rope,
                cut_mat=None,
            )
        )

    # Join, ground (exact min.z == 0.000, strictly within 1x1m), enforce outward normals, bake COLOR_0 AO
    wall_mesh = C.join_and_ground_meshes(
        parts,
        name="JoseonWallWood",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=False,
    )
    _enforce_mesh_outward_normals(wall_mesh)
    C.bake_material_and_ao_vertex_colors(wall_mesh)

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[wall_mesh],
            title="JOSEON FIELD PALISADE & NOKGAKMOK (WALL_WOOD)",
            subtitle="IMJIN WAR 1592 / 1X1M PALISADE & NOKGAKMOK",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[wall_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    extra = list(argv[argv.index("--") + 1:]) if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon Field Palisade (wall_wood) GLB & contact sheet.")
    parser.add_argument("--out-glb", type=str, default="")
    parser.add_argument("--out-sheet", type=str, default="")
    parser.add_argument("--round", type=int, default=1)
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    art_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    os.makedirs(art_dir, exist_ok=True)
    glb_out = args.out_glb or os.path.join(art_dir, f"{ASSET_ID}_round_{args.round}.glb")
    sheet_out = args.out_sheet or os.path.join(art_dir, f"{ASSET_ID}_round_{args.round}_compare.png")
    build_wall_wood(out_glb_path=glb_out, out_sheet_path=sheet_out)
