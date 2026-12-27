#!/usr/bin/env python3
"""
Joseon / Imjin War (1592) 3D Environment Prop Builder: `prop_rock_cliff` (Round 6)
Historical Concept:
  한국 화강암 · 방상/주상절리 층암 절벽 암석 (1x1m, ~2,200-2,420 / 2,500 tris:
  풍화된 다면체 크라운과 불규칙 모서리 챔퍼/박리 단면을 지닌 자연스러운 한국 화강암 암주군 ·
  225° 배면 다중 버트레스 요철 및 135° 풍성한 양익 실루엣 · 암주별로 엇갈린 비정렬 수평 절리 단차 ·
  상면 화강암 입자/지의류/철분 풍화 변주 및 절리 다크 크레비스 AO · 어두운 부식토 기반의 도톰한 입체
  바위틈 이끼 쿠션 · 짙은 접지 AO와 모서리 풍화 암편(scree) 자갈이 흩뿌려진 마사토 바닥)
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C

ASSET_ID = "prop_rock_cliff"
DEFAULT_ROUND = 6


# ==============================================================================
# 1. KOREAN GRANITE (WEATHERED GRAIN, LICHEN/RUST, TRUE CREVICE AO) & MASATO PBR
#    Strictly 6 consolidated materials so Blender 5.3 Eevee evaluates 100% of
#    procedural bump, biotite/gravel speckles, lichen mottling, and rust streaks!
# ==============================================================================

def _init_mat_metadata(mat: bpy.types.Material, base_hex: str) -> Tuple[float, float, float]:
    base_lin = C.hex_to_linear_rgb(base_hex)
    mat["base_hex"] = base_hex
    mat["base_lin_r"] = float(base_lin[0])
    mat["base_lin_g"] = float(base_lin[1])
    mat["base_lin_b"] = float(base_lin[2])
    mat["is_emissive"] = 0
    return base_lin


def _build_korean_granite_material(
    name: str,
    base_hex: str,
    light_hex: str,
    dark_hex: str,
    biotite_hex: str,
    ochre_hex: str = "#A86634",
    lichen_hex: str = "#838C72",
    ridge_hex: str = "#EBF0F5",
    streak_offset: Tuple[float, float, float] = (0.14, -0.18, 0.0),
    streak_scale: Tuple[float, float, float] = (7.4, 7.4, 0.65),
    streak_strength: float = 0.86,
    lichen_strength: float = 0.22,
    upward_highlight: float = 0.10,
    roughness: float = 0.80,
    rough_span: float = 0.16,
    bump_strength: float = 0.56,
) -> bpy.types.Material:
    """
    Weathered Korean Granite Principled BSDF shader:
      - Preserves 100% full-contrast biotite/quartz mineral grain, rust/ochre staining,
        and sage-grey mountain lichen mottling on BOTH vertical walls and top crowns
      - Multiplies normalized COLOR_0 shading (`COLOR_0 / base_lin`) so baked dark crevice AO,
        damp moss-cleft staining, and convex ridge highlights render with full depth without
        washing top surfaces into smooth cream plaster.
    """
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])

    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True

    base_lin = _init_mat_metadata(mat, base_hex)
    light_lin = C.hex_to_linear_rgb(light_hex)
    dark_lin = C.hex_to_linear_rgb(dark_hex)
    bio_lin = C.hex_to_linear_rgb(biotite_hex)
    ochre_lin = C.hex_to_linear_rgb(ochre_hex)
    lichen_lin = C.hex_to_linear_rgb(lichen_hex)
    ridge_lin = C.hex_to_linear_rgb(ridge_hex)

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (1380, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (1080, 0)
    bsdf.inputs["Base Color"].default_value = (*base_lin, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = float(roughness)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1320, 0)

    # A. Macro & Medium Granite Lithology Breakup
    n_macro = nodes.new("ShaderNodeTexNoise")
    n_macro.location = (-1020, 360)
    n_macro.inputs["Scale"].default_value = 8.4
    n_macro.inputs["Detail"].default_value = 7.0
    n_macro.inputs["Roughness"].default_value = 0.68
    links.new(tex_coord.outputs["Object"], n_macro.inputs["Vector"])

    v_med = nodes.new("ShaderNodeTexVoronoi")
    v_med.location = (-1020, 110)
    v_med.inputs["Scale"].default_value = 21.0
    links.new(tex_coord.outputs["Object"], v_med.inputs["Vector"])

    mix_macro = nodes.new("ShaderNodeMix")
    mix_macro.data_type = "FLOAT"
    mix_macro.location = (-760, 250)
    mix_macro.inputs["Factor"].default_value = 0.44
    links.new(n_macro.outputs["Fac"], mix_macro.inputs[2])
    links.new(v_med.outputs["Distance"], mix_macro.inputs[3])

    ramp_granite = nodes.new("ShaderNodeValToRGB")
    ramp_granite.location = (-520, 320)
    ramp_granite.color_ramp.elements[0].position = 0.17
    ramp_granite.color_ramp.elements[0].color = (*dark_lin, 1.0)
    el_mid = ramp_granite.color_ramp.elements.new(0.49)
    el_mid.color = (*base_lin, 1.0)
    ramp_granite.color_ramp.elements[-1].position = 0.79
    ramp_granite.color_ramp.elements[-1].color = (*light_lin, 1.0)
    links.new(mix_macro.outputs[0], ramp_granite.inputs["Fac"])

    # B. Fine-Grained Biotite & Quartz Crystalline Micro-Grain (no coarse polka-dots!)
    v_speck = nodes.new("ShaderNodeTexVoronoi")
    v_speck.location = (-1020, -140)
    v_speck.inputs["Scale"].default_value = 148.0
    links.new(tex_coord.outputs["Object"], v_speck.inputs["Vector"])

    n_vein = nodes.new("ShaderNodeTexNoise")
    n_vein.location = (-1020, -250)
    n_vein.inputs["Scale"].default_value = 32.0
    n_vein.inputs["Detail"].default_value = 6.0
    n_vein.inputs["Roughness"].default_value = 0.72
    n_vein.inputs["Distortion"].default_value = 0.35
    links.new(tex_coord.outputs["Object"], n_vein.inputs["Vector"])

    n_grit = nodes.new("ShaderNodeTexNoise")
    n_grit.location = (-1020, -380)
    n_grit.inputs["Scale"].default_value = 175.0
    n_grit.inputs["Detail"].default_value = 5.0
    n_grit.inputs["Roughness"].default_value = 0.76
    links.new(tex_coord.outputs["Object"], n_grit.inputs["Vector"])

    mix_grain = nodes.new("ShaderNodeMix")
    mix_grain.data_type = "FLOAT"
    mix_grain.location = (-760, -180)
    mix_grain.inputs["Factor"].default_value = 0.52
    links.new(n_vein.outputs["Fac"], mix_grain.inputs[2])
    links.new(v_speck.outputs["Distance"], mix_grain.inputs[3])

    ramp_bio = nodes.new("ShaderNodeValToRGB")
    ramp_bio.location = (-520, 40)
    ramp_bio.color_ramp.elements[0].position = 0.21
    ramp_bio.color_ramp.elements[0].color = (*bio_lin, 1.0)
    el_bmid = ramp_bio.color_ramp.elements.new(0.42)
    el_bmid.color = (*base_lin, 1.0)
    ramp_bio.color_ramp.elements[-1].position = 0.76
    ramp_bio.color_ramp.elements[-1].color = (*light_lin, 1.0)
    links.new(mix_grain.outputs[0], ramp_bio.inputs["Fac"])

    mix_speck_col = nodes.new("ShaderNodeMix")
    mix_speck_col.data_type = "RGBA"
    mix_speck_col.blend_type = "MIX"
    mix_speck_col.location = (-230, 230)
    mix_speck_col.inputs["Factor"].default_value = 0.44
    links.new(ramp_granite.outputs["Color"], mix_speck_col.inputs[6])
    links.new(ramp_bio.outputs["Color"], mix_speck_col.inputs[7])

    # C. Iron-Oxide / Rust Weathering Runoff & Patchy Top Staining
    map_streak = nodes.new("ShaderNodeMapping")
    map_streak.location = (-1020, -600)
    map_streak.inputs["Location"].default_value = streak_offset
    map_streak.inputs["Scale"].default_value = streak_scale
    links.new(tex_coord.outputs["Object"], map_streak.inputs["Vector"])

    n_streak = nodes.new("ShaderNodeTexNoise")
    n_streak.location = (-780, -600)
    n_streak.inputs["Scale"].default_value = 1.75
    n_streak.inputs["Detail"].default_value = 6.0
    n_streak.inputs["Roughness"].default_value = 0.75
    n_streak.inputs["Distortion"].default_value = 0.48
    links.new(map_streak.outputs["Vector"], n_streak.inputs["Vector"])

    n_zone = nodes.new("ShaderNodeTexNoise")
    n_zone.location = (-780, -830)
    n_zone.inputs["Scale"].default_value = 3.1
    n_zone.inputs["Detail"].default_value = 4.0
    links.new(tex_coord.outputs["Object"], n_zone.inputs["Vector"])

    mix_streak_mask = nodes.new("ShaderNodeMix")
    mix_streak_mask.data_type = "FLOAT"
    mix_streak_mask.location = (-520, -660)
    mix_streak_mask.inputs["Factor"].default_value = 0.34
    links.new(n_streak.outputs["Fac"], mix_streak_mask.inputs[2])
    links.new(n_zone.outputs["Fac"], mix_streak_mask.inputs[3])

    ramp_streak = nodes.new("ShaderNodeValToRGB")
    ramp_streak.location = (-260, -600)
    ramp_streak.color_ramp.elements[0].position = 0.48
    ramp_streak.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_streak.color_ramp.elements[1].position = 0.64
    s_val = float(max(0.0, min(1.0, streak_strength)))
    ramp_streak.color_ramp.elements[1].color = (s_val, s_val, s_val, 1.0)
    links.new(mix_streak_mask.outputs[0], ramp_streak.inputs["Fac"])

    mix_ochre = nodes.new("ShaderNodeMix")
    mix_ochre.data_type = "RGBA"
    mix_ochre.blend_type = "MIX"
    mix_ochre.location = (20, 210)
    mix_ochre.inputs[7].default_value = (*ochre_lin, 1.0)
    links.new(ramp_streak.outputs["Color"], mix_ochre.inputs["Factor"])
    links.new(mix_speck_col.outputs[2], mix_ochre.inputs[6])

    # D. Subtle Mountain Lichen / Weathered Crust Mottling (breaks up uniform top value)
    n_lichen = nodes.new("ShaderNodeTexNoise")
    n_lichen.location = (-520, -900)
    n_lichen.inputs["Scale"].default_value = 13.5
    n_lichen.inputs["Detail"].default_value = 5.0
    n_lichen.inputs["Roughness"].default_value = 0.76
    links.new(tex_coord.outputs["Object"], n_lichen.inputs["Vector"])

    ramp_lichen = nodes.new("ShaderNodeValToRGB")
    ramp_lichen.location = (-260, -880)
    ramp_lichen.color_ramp.elements[0].position = 0.54
    ramp_lichen.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_lichen.color_ramp.elements[1].position = 0.70
    l_val = float(max(0.0, min(1.0, lichen_strength)))
    ramp_lichen.color_ramp.elements[1].color = (l_val, l_val, l_val, 1.0)
    links.new(n_lichen.outputs["Fac"], ramp_lichen.inputs["Fac"])

    mix_lichen = nodes.new("ShaderNodeMix")
    mix_lichen.data_type = "RGBA"
    mix_lichen.blend_type = "MIX"
    mix_lichen.location = (240, 210)
    mix_lichen.inputs[7].default_value = (*lichen_lin, 1.0)
    links.new(ramp_lichen.outputs["Color"], mix_lichen.inputs["Factor"])
    links.new(mix_ochre.outputs[2], mix_lichen.inputs[6])

    # E. Subtle Upward Rock-Lip Accent (kept low so top grain is never bleached!)
    geom_node = nodes.new("ShaderNodeNewGeometry")
    geom_node.location = (-260, -1120)
    sep_n = nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-40, -1120)
    links.new(geom_node.outputs["Normal"], sep_n.inputs["Vector"])

    ramp_lip = nodes.new("ShaderNodeValToRGB")
    ramp_lip.location = (180, -1100)
    ramp_lip.color_ramp.elements[0].position = 0.35
    ramp_lip.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_lip.color_ramp.elements[1].position = 0.86
    uh = float(max(0.0, min(1.0, upward_highlight)))
    ramp_lip.color_ramp.elements[1].color = (uh, uh, uh, 1.0)
    links.new(sep_n.outputs["Z"], ramp_lip.inputs["Fac"])

    mix_lip = nodes.new("ShaderNodeMix")
    mix_lip.data_type = "RGBA"
    mix_lip.blend_type = "MIX"
    mix_lip.location = (450, 210)
    mix_lip.inputs[7].default_value = (*ridge_lin, 1.0)
    links.new(ramp_lip.outputs["Color"], mix_lip.inputs["Factor"])
    links.new(mix_lichen.outputs[2], mix_lip.inputs[6])

    # F. Full-Contrast Normalized COLOR_0 Shading Multiplier (`albedo * (COLOR_0 / base_lin)`)
    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (240, 470)
    vc_node.layer_name = "COLOR_0"

    div_base = nodes.new("ShaderNodeVectorMath")
    div_base.operation = "DIVIDE"
    div_base.location = (460, 470)
    div_base.inputs[1].default_value = (
        max(0.04, float(base_lin[0])),
        max(0.04, float(base_lin[1])),
        max(0.04, float(base_lin[2])),
    )
    links.new(vc_node.outputs["Color"], div_base.inputs[0])

    mul_shade = nodes.new("ShaderNodeVectorMath")
    mul_shade.operation = "MULTIPLY"
    mul_shade.location = (740, 260)
    links.new(mix_lip.outputs[2], mul_shade.inputs[0])
    links.new(div_base.outputs["Vector"], mul_shade.inputs[1])
    links.new(mul_shade.outputs["Vector"], bsdf.inputs["Base Color"])

    # G. Wide Mineral/Lichen Roughness Variation + Crisp Crystalline Micro-Bump
    mix_rough_src = nodes.new("ShaderNodeMix")
    mix_rough_src.data_type = "FLOAT"
    mix_rough_src.location = (450, -50)
    mix_rough_src.inputs["Factor"].default_value = 0.45
    links.new(mix_macro.outputs[0], mix_rough_src.inputs[2])
    links.new(n_grit.outputs["Fac"], mix_rough_src.inputs[3])

    ramp_rough = nodes.new("ShaderNodeValToRGB")
    ramp_rough.location = (700, -50)
    r_lo = max(0.45, roughness - rough_span)
    r_hi = min(0.97, roughness + rough_span)
    ramp_rough.color_ramp.elements[0].position = 0.22
    ramp_rough.color_ramp.elements[0].color = (r_lo, r_lo, r_lo, 1.0)
    ramp_rough.color_ramp.elements[1].position = 0.78
    ramp_rough.color_ramp.elements[1].color = (r_hi, r_hi, r_hi, 1.0)
    links.new(mix_rough_src.outputs[0], ramp_rough.inputs["Fac"])
    links.new(ramp_rough.outputs["Color"], bsdf.inputs["Roughness"])

    mix_bump_h = nodes.new("ShaderNodeMix")
    mix_bump_h.data_type = "FLOAT"
    mix_bump_h.location = (450, -280)
    mix_bump_h.inputs["Factor"].default_value = 0.46
    links.new(mix_macro.outputs[0], mix_bump_h.inputs[2])
    links.new(n_grit.outputs["Fac"], mix_bump_h.inputs[3])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (740, -240)
    bump.inputs["Strength"].default_value = float(bump_strength)
    bump.inputs["Distance"].default_value = 0.030
    links.new(mix_bump_h.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_masato_gravel_material(name: str = "mat_masato_buff") -> bpy.types.Material:
    """
    Warm Korean decomposed granite `마사토` scree apron (#C5A87A) with high-contrast
    dual-scale quartz/biotite gravel grains + full-strength `COLOR_0` rock-contact AO collar.
    """
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])

    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    base_lin = _init_mat_metadata(mat, "#C5A87A")
    pale_pebble = C.hex_to_linear_rgb("#F0E1BF")
    dark_pebble = C.hex_to_linear_rgb("#4D3A24")

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (1040, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (760, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.92
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-960, 0)

    n_soil = nodes.new("ShaderNodeTexNoise")
    n_soil.location = (-700, 240)
    n_soil.inputs["Scale"].default_value = 17.0
    n_soil.inputs["Detail"].default_value = 6.0
    n_soil.inputs["Roughness"].default_value = 0.74
    links.new(tc.outputs["Object"], n_soil.inputs["Vector"])

    v_coarse = nodes.new("ShaderNodeTexVoronoi")
    v_coarse.location = (-700, 0)
    v_coarse.inputs["Scale"].default_value = 50.0
    links.new(tc.outputs["Object"], v_coarse.inputs["Vector"])

    v_fine = nodes.new("ShaderNodeTexVoronoi")
    v_fine.location = (-700, -220)
    v_fine.inputs["Scale"].default_value = 116.0
    links.new(tc.outputs["Object"], v_fine.inputs["Vector"])

    mix_vor = nodes.new("ShaderNodeMix")
    mix_vor.data_type = "FLOAT"
    mix_vor.location = (-460, -90)
    mix_vor.inputs["Factor"].default_value = 0.50
    links.new(v_coarse.outputs["Distance"], mix_vor.inputs[2])
    links.new(v_fine.outputs["Distance"], mix_vor.inputs[3])

    mix_pat = nodes.new("ShaderNodeMix")
    mix_pat.data_type = "FLOAT"
    mix_pat.location = (-240, 80)
    mix_pat.inputs["Factor"].default_value = 0.68
    links.new(n_soil.outputs["Fac"], mix_pat.inputs[2])
    links.new(mix_vor.outputs[0], mix_pat.inputs[3])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-20, 160)
    ramp.color_ramp.elements[0].position = 0.19
    ramp.color_ramp.elements[0].color = (*dark_pebble, 1.0)
    el_m = ramp.color_ramp.elements.new(0.46)
    el_m.color = (*base_lin, 1.0)
    ramp.color_ramp.elements[-1].position = 0.74
    ramp.color_ramp.elements[-1].color = (*pale_pebble, 1.0)
    links.new(mix_pat.outputs[0], ramp.inputs["Fac"])

    vc = nodes.new("ShaderNodeVertexColor")
    vc.location = (-20, 410)
    vc.layer_name = "COLOR_0"

    div_b = nodes.new("ShaderNodeVectorMath")
    div_b.operation = "DIVIDE"
    div_b.location = (220, 410)
    div_b.inputs[1].default_value = (
        max(0.04, float(base_lin[0])),
        max(0.04, float(base_lin[1])),
        max(0.04, float(base_lin[2])),
    )
    links.new(vc.outputs["Color"], div_b.inputs[0])

    mul_vc = nodes.new("ShaderNodeVectorMath")
    mul_vc.operation = "MULTIPLY"
    mul_vc.location = (470, 200)
    links.new(ramp.outputs["Color"], mul_vc.inputs[0])
    links.new(div_b.outputs["Vector"], mul_vc.inputs[1])
    links.new(mul_vc.outputs["Vector"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (470, -140)
    bump.inputs["Strength"].default_value = 0.62
    bump.inputs["Distance"].default_value = 0.026
    links.new(mix_pat.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_moss_tuft_material(name: str = "mat_crevice_moss_tuft") -> bpy.types.Material:
    """
    Plush 3D Korean crevice moss cushion shader (#506427) with dark damp humus/soil roots
    (driven by `COLOR_0`) transitioning into cellular olive-green moss crowns.
    """
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])

    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    base_lin = _init_mat_metadata(mat, "#506427")
    dark_moss = C.hex_to_linear_rgb("#2C3814")
    bright_moss = C.hex_to_linear_rgb("#7C8F3B")

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (880, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (600, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.92
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-740, 0)

    n_m = nodes.new("ShaderNodeTexNoise")
    n_m.location = (-480, 140)
    n_m.inputs["Scale"].default_value = 56.0
    n_m.inputs["Detail"].default_value = 6.0
    n_m.inputs["Roughness"].default_value = 0.76
    links.new(tc.outputs["Object"], n_m.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-200, 160)
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (*dark_moss, 1.0)
    el_m = ramp.color_ramp.elements.new(0.52)
    el_m.color = (*base_lin, 1.0)
    ramp.color_ramp.elements[-1].position = 0.80
    ramp.color_ramp.elements[-1].color = (*bright_moss, 1.0)
    links.new(n_m.outputs["Fac"], ramp.inputs["Fac"])

    vc = nodes.new("ShaderNodeVertexColor")
    vc.location = (-200, 400)
    vc.layer_name = "COLOR_0"

    div_b = nodes.new("ShaderNodeVectorMath")
    div_b.operation = "DIVIDE"
    div_b.location = (70, 400)
    div_b.inputs[1].default_value = (
        max(0.03, float(base_lin[0])),
        max(0.03, float(base_lin[1])),
        max(0.03, float(base_lin[2])),
    )
    links.new(vc.outputs["Color"], div_b.inputs[0])

    mul_vc = nodes.new("ShaderNodeVectorMath")
    mul_vc.operation = "MULTIPLY"
    mul_vc.location = (330, 180)
    links.new(ramp.outputs["Color"], mul_vc.inputs[0])
    links.new(div_b.outputs["Vector"], mul_vc.inputs[1])
    links.new(mul_vc.outputs["Vector"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (330, -140)
    bump.inputs["Strength"].default_value = 0.54
    bump.inputs["Distance"].default_value = 0.022
    links.new(n_m.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ==============================================================================
# 2. WEATHERED NATURAL GRANITE CRAG, SCREE MASATO & 3D CREVICE MOSS HELPERS
# ==============================================================================

def _make_flat_shaded(obj: bpy.types.Object) -> bpy.types.Object:
    if obj and obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = False
    return obj


def _rock_noise_3d(x: float, y: float, z: float, seed: int = 0) -> Tuple[float, float, float]:
    """Deterministic multi-frequency 3D rock fracture displacement vector in [-1, 1]^3."""
    s = float(seed) * 1.618
    nx = (
        0.58 * math.sin(x * 13.7 + y * 9.3 + z * 11.1 + s)
        + 0.42 * math.cos(y * 23.1 - z * 19.7 + x * 7.9 - s * 1.3)
    )
    ny = (
        0.58 * math.cos(x * 11.9 - y * 14.3 + z * 10.7 - s * 0.9)
        + 0.42 * math.sin(z * 21.3 + x * 18.5 + y * 8.3 + s * 1.7)
    )
    nz = (
        0.60 * math.sin(x * 15.3 + y * 16.7 - z * 9.5 + s * 1.1)
        + 0.40 * math.cos(x * 24.7 - y * 20.9 + z * 14.1 - s * 0.7)
    )
    return (nx, ny, nz)


def _cliff_warp_xy(x0: float, y0: float, z: float) -> Tuple[float, float]:
    """
    Broad-shouldered natural granite cliff batter + coherent 3D rock-mass waviness
    so columns taper organically upward while keeping shared interior fissures tight.
    """
    zn = max(0.0, min(1.0, z / 1.00))
    apex_x, apex_y = -0.06, +0.07
    batter = 1.018 - 0.082 * (zn ** 1.08)
    bx = apex_x + (x0 - apex_x) * batter
    by = apex_y + (y0 - apex_y) * batter

    wx = 0.012 * math.sin(y0 * 8.4 + z * 6.2) + 0.007 * math.cos(x0 * 11.5 - z * 7.4)
    wy = 0.012 * math.cos(x0 * 8.1 + z * 5.9) + 0.007 * math.sin(y0 * 10.8 + z * 7.1)
    atten = 0.25 + 0.75 * math.sin(zn * math.pi)
    return (bx + wx * atten, by + wy * atten)


def _ensure_ccw_2d(
    vid_loop: Sequence[str],
    vmap: Dict[str, Tuple[float, float]],
) -> List[str]:
    pts = [vmap[v] for v in vid_loop]
    area2 = 0.0
    m = len(pts)
    for i in range(m):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % m]
        area2 += x0 * y1 - x1 * y0
    if area2 < 0.0:
        return list(reversed(vid_loop))
    return list(vid_loop)


def _add_masato_mounded_pad(
    name: str,
    half_extent: float,
    mat_sand: bpy.types.Material,
) -> bpy.types.Object:
    """
    1x1m warm Korean `마사토` scree apron grounded flush at z = 0.000 (`11x11` grid = 282 tris)
    providing ~9.5cm vertex spacing for crisp rock-base & boulder contact AO collars.
    """
    bm = bmesh.new()
    n = 11
    he = float(half_extent)

    top_grid: List[List[bmesh.types.BMVert]] = []
    for iy in range(n):
        fy = -1.0 + (2.0 * iy) / float(n - 1)
        row: List[bmesh.types.BMVert] = []
        for ix in range(n):
            fx = -1.0 + (2.0 * ix) / float(n - 1)
            r = math.hypot(fx + 0.03, fy - 0.03)
            ang = math.atan2(fy, fx)
            mound = max(0.0, 1.0 - min(1.0, r / 1.10)) ** 1.40
            undul = (
                0.0065 * math.sin(ang * 4.0 + r * 4.2)
                + 0.0045 * math.cos(fx * 6.3 - fy * 5.8)
                + 0.0030 * math.sin(fx * 11.2 + fy * 10.4)
            )
            is_border = (ix in (0, n - 1)) or (iy in (0, n - 1))

            rim_in = 0.005 if is_border else 0.0
            px = fx * (he - rim_in)
            py = fy * (he - rim_in)
            pz = (0.015 if is_border else 0.023) + 0.058 * mound + (0.0 if is_border else undul)
            row.append(bm.verts.new((px, py, max(0.012, pz))))
        top_grid.append(row)

    for iy in range(n - 1):
        for ix in range(n - 1):
            v00 = top_grid[iy][ix]
            v10 = top_grid[iy][ix + 1]
            v11 = top_grid[iy + 1][ix + 1]
            v01 = top_grid[iy + 1][ix]
            if (ix + iy) % 2 == 0:
                bm.faces.new((v00, v10, v11))
                bm.faces.new((v00, v11, v01))
            else:
                bm.faces.new((v00, v10, v01))
                bm.faces.new((v10, v11, v01))

    perim_top: List[bmesh.types.BMVert] = []
    for ix in range(n - 1):
        perim_top.append(top_grid[0][ix])
    for iy in range(n - 1):
        perim_top.append(top_grid[iy][n - 1])
    for ix in range(n - 1, 0, -1):
        perim_top.append(top_grid[n - 1][ix])
    for iy in range(n - 1, 0, -1):
        perim_top.append(top_grid[iy][0])

    perim_bot: List[bmesh.types.BMVert] = []
    for vt in perim_top:
        sx = math.copysign(he, vt.co.x) if abs(vt.co.x) > he - 0.025 else vt.co.x
        sy = math.copysign(he, vt.co.y) if abs(vt.co.y) > he - 0.025 else vt.co.y
        perim_bot.append(bm.verts.new((sx, sy, 0.0)))

    np_cnt = len(perim_top)
    for k in range(np_cnt):
        nk = (k + 1) % np_cnt
        bm.faces.new((perim_bot[k], perim_bot[nk], perim_top[nk], perim_top[k]))

    c0, c1, c2, c3 = perim_bot[0], perim_bot[n - 1], perim_bot[2 * (n - 1)], perim_bot[3 * (n - 1)]
    bm.faces.new((c3, c2, c1, c0))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=mat_sand)
    return _make_flat_shaded(obj)


def _add_asymmetric_fissure_core(
    name: str,
    mat_fissure: bpy.types.Material,
) -> bpy.types.Object:
    """Dark inner crevice spine (#1A1D20) backing all deep vertical & recessed granite seams."""
    bm = bmesh.new()
    prof_pts = [
        (-0.29, +0.27, 0.44, 0.78),
        (-0.04, +0.26, 0.42, 0.74),
        (+0.22, +0.23, 0.36, 0.56),
        (+0.30, +0.02, 0.32, 0.52),
        (+0.23, -0.21, 0.22, 0.34),
        (-0.02, -0.27, 0.20, 0.32),
        (-0.26, -0.22, 0.24, 0.38),
        (-0.32, +0.02, 0.44, 0.74),
    ]
    r0 = [bm.verts.new((x * 0.94, y * 0.94, 0.02)) for x, y, _, _ in prof_pts]
    r1 = [bm.verts.new((x * 0.85, y * 0.85, zm)) for x, y, zm, _ in prof_pts]
    r2 = [bm.verts.new((x * 0.68, y * 0.68, zt)) for x, y, _, zt in prof_pts]

    m = len(prof_pts)
    for ra, rb in ((r0, r1), (r1, r2)):
        for i in range(m):
            ni = (i + 1) % m
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
    bm.faces.new(r2)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=mat_fissure)
    return _make_flat_shaded(obj)


def _add_weathered_granite_crag_column(
    name: str,
    vid_loop: Sequence[str],
    vmap: Dict[str, Tuple[float, float]],
    neighbor_heights: Sequence[float],
    height: float,
    top_tilt: Tuple[float, float] = (0.0, 0.0),
    strata_fracs: Sequence[float] = (),
    seam_gap: float = 0.0026,
    arris_chamfer: float = 0.015,
    seed: int = 1,
    materials: Sequence[bpy.types.Material] = (),
) -> bpy.types.Object:
    """
    Build a weathered, multi-faceted natural Korean granite crag column (`한국 화강암 층암 암주`):
      - Exterior cliff walls >13.5cm subdivide along width into dihedral crag facets / vertical
        sub-flutes so wide cliff walls never look like flat architectural concrete slabs.
      - Intermediate crag-belly rings + coherent 3D rock cleavage displacement deform faces
        naturally while keeping interior seams tight.
      - Jogged, non-planar horizontal strata ledges (`2.2-3.6 cm` 3D rock shelf offset + dark
        undercut recess) vary independently per column so strata cracks never form straight stripes.
      - Every column top eliminates the flat tabletop look via:
          (1) broad `2.4-4.2 cm` angled multi-planar weathered shoulder/chamfer facets,
          (2) spalled corner chip facet on exposed exterior corners, and
          (3) a raised, broken multi-planar tilted crown dome split across off-center cleavage planes,
          plus variable arris chamfers on exposed vertical corners.

    Material indices in `materials`:
      0 = `mat_granite_wall`
      1 = `mat_granite_top`
      2 = `mat_fissure`
    """
    bm = bmesh.new()
    raw_pts = [vmap[vid] for vid in vid_loop]
    m_raw = len(raw_pts)
    cx0 = sum(p[0] for p in raw_pts) / float(m_raw)
    cy0 = sum(p[1] for p in raw_pts) / float(m_raw)

    # Expand wide exposed exterior edges (`neighbor_heights[i] < 0.05`) with a craggy mid-wall
    # dihedral vertex (protruding rock rib or indented vertical sub-fissure groove)
    pts0: List[Tuple[float, float]] = []
    edge_nh: List[float] = []
    is_mid_flute: List[bool] = []
    for i in range(m_raw):
        ni = (i + 1) % m_raw
        p0 = raw_pts[i]
        p1 = raw_pts[ni]
        nh = float(neighbor_heights[i])
        pts0.append(p0)
        edge_nh.append(nh)
        is_mid_flute.append(False)

        elen = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if nh < 0.05 and elen > 0.132:
            t_split = 0.44 + 0.14 * math.sin(seed * 2.7 + i * 1.9)
            mx = p0[0] + (p1[0] - p0[0]) * t_split
            my = p0[1] + (p1[1] - p0[1]) * t_split
            # Outward edge normal in 2D (CCW loop -> outward is +(dy, -dx))
            edx, edy = (p1[0] - p0[0]) / elen, (p1[1] - p0[1]) / elen
            onx, ony = edy, -edx
            # Alternate between craggy dihedral rib (+1.5..+2.2cm) and vertical rock flute (-1.6..-2.3cm)
            flute_sign = -1.0 if ((seed + i) % 2 == 0) else +0.85
            jog = flute_sign * (0.016 + 0.006 * abs(math.cos(seed * 3.1 + i * 2.1)))
            pts0.append((mx + onx * jog, my + ony * jog))
            edge_nh.append(nh)
            is_mid_flute.append(flute_sign < 0.0)

    m = len(pts0)
    h = float(height)
    bz = 0.015

    # Build vertical tiers with intermediate crag-belly rings + jogged 3D strata steps
    # tuple: (z_val, seam_ins, outer_offset, undercut_depth, lateral_shift_xy, crag_amp, tag)
    valid_fs = sorted([f for f in strata_fracs if 0.22 <= f <= 0.80])
    n_tiers = len(valid_fs) + 1
    base_protrude = 0.022 * (n_tiers - 1)

    z_specs: List[Tuple[float, float, float, float, Tuple[float, float], float, str]] = []
    z_specs.append((bz, 0.001, -base_protrude - 0.012, 0.0, (0.0, 0.0), 0.005, "wall"))

    cur_inward = -base_protrude
    lat_x, lat_y = 0.0, 0.0
    prev_tier_z = bz

    for s_idx, sf in enumerate(valid_fs):
        cz = bz + (h - bz) * float(sf)
        if cz <= prev_tier_z + 0.11 or cz >= h - 0.11:
            continue
        # Intermediate craggy belly ring inside this tier if tier span >= 0.20m
        if (cz - prev_tier_z) >= 0.20:
            z_mid_tier = 0.5 * (prev_tier_z + cz - 0.012)
            belly_off = cur_inward - 0.007 * math.sin(seed * 1.7 + s_idx * 2.3)
            z_specs.append((z_mid_tier, seam_gap * 0.95, belly_off, 0.0, (lat_x, lat_y), 0.012, "wall_mid"))

        pitch_in = 0.015 if (s_idx % 2 == 0) else -0.005
        cur_top_off = cur_inward + pitch_in
        z_specs.append((cz - 0.012, seam_gap, cur_top_off, 0.0, (lat_x, lat_y), 0.009, "shelf_lip"))
        z_specs.append((cz + 0.001, seam_gap, cur_top_off + 0.030, 0.013, (lat_x, lat_y), 0.006, "undercut"))

        cur_inward = cur_top_off + 0.023
        lat_x += 0.010 * math.cos(seed * 2.3 + s_idx * 1.9)
        lat_y += 0.010 * math.sin(seed * 2.3 + s_idx * 1.9)
        prev_tier_z = cz + 0.015
        z_specs.append((prev_tier_z, seam_gap * 1.04, cur_inward, 0.0, (lat_x, lat_y), 0.010, "wall"))

    # Upper tier intermediate crag ring before the weathered shoulder rim
    shoulder_drop = 0.019 + 0.007 * ((seed % 3) * 0.5)
    rim_z = max(prev_tier_z + 0.06, h - shoulder_drop)
    if (rim_z - prev_tier_z) >= 0.19:
        z_up_mid = 0.5 * (prev_tier_z + rim_z)
        z_specs.append((z_up_mid, seam_gap * 1.05, cur_inward - 0.005, 0.0, (lat_x, lat_y), 0.011, "wall_mid"))

    crown_pitch = 0.010 if (seed % 2 == 0) else 0.003
    rim_inward = cur_inward + crown_pitch
    z_specs.append((rim_z, seam_gap * 1.18, rim_inward, 0.0, (lat_x, lat_y), 0.009, "rim"))

    inward_dirs: List[Tuple[float, float]] = []
    for px, py in pts0:
        dx, dy = cx0 - px, cy0 - py
        dl = math.hypot(dx, dy)
        inward_dirs.append((dx / dl, dy / dl) if dl > 1e-5 else (0.0, 0.0))

    # Pick one exposed exterior vertex per column for a heavier weathered corner spall/chip
    outer_candidates = [
        vi for vi in range(m)
        if (h > max(edge_nh[(vi - 1) % m], edge_nh[vi]) + 0.15) and not is_mid_flute[vi]
    ]
    spall_vi = outer_candidates[seed % len(outer_candidates)] if outer_candidates else -1

    rings: List[List[bmesh.types.BMVert]] = []
    tags: List[str] = []
    z_vals: List[float] = []

    for r_i, (zv, s_ins, o_off, u_cut, l_shift, c_amp, btag) in enumerate(z_specs):
        row: List[bmesh.types.BMVert] = []
        is_rim = (btag == "rim")
        is_strata = btag in ("shelf_lip", "undercut")
        for vi, (px, py) in enumerate(pts0):
            prev_nh = edge_nh[(vi - 1) % m]
            curr_nh = edge_nh[vi]
            outer_full = (zv > max(prev_nh, curr_nh) + 0.025)
            outer_part = (zv > min(prev_nh, curr_nh) + 0.025)

            wx, wy = _cliff_warp_xy(px, py, zv)
            ix_d, iy_d = inward_dirs[vi]
            nx3, ny3, nz3 = _rock_noise_3d(px, py, zv, seed=seed)

            if outer_full:
                flute_in = 0.011 if (is_mid_flute[vi] and zv > 0.06) else 0.0
                spall_in = 0.016 if (is_rim and vi == spall_vi) else 0.0
                use_ins = s_ins + o_off + u_cut + flute_in + spall_in
                sx_lat = l_shift[0] + nx3 * c_amp
                sy_lat = l_shift[1] + ny3 * c_amp
            elif outer_part:
                use_ins = s_ins + 0.32 * max(0.0, o_off)
                sx_lat = 0.35 * (l_shift[0] + nx3 * c_amp)
                sy_lat = 0.35 * (l_shift[1] + ny3 * c_amp)
            else:
                # Subtle coherent crack waviness even on interior seams
                use_ins = s_ins
                sx_lat = nx3 * 0.0035
                sy_lat = ny3 * 0.0035

            fx = wx + ix_d * use_ins + sx_lat
            fy = wy + iy_d * use_ins + sy_lat

            rel_x, rel_y = px - cx0, py - cy0
            # Diagonal/jogged strata crack tilt so strata lines never run dead-horizontal!
            strata_jog = (
                0.024 * math.sin(seed * 2.1 + vi * 1.85) + 0.012 * nz3
            ) if (is_strata and (outer_full or outer_part)) else (0.008 * nz3 if r_i > 0 else 0.0)

            cap_tilt = (rel_x * top_tilt[0] + rel_y * top_tilt[1]) * (1.0 if is_rim else 0.25)
            spall_drop = (-0.032 if (is_rim and vi == spall_vi) else 0.0)
            rim_jitter = (0.014 * math.sin(seed * 3.4 + vi * 2.3) if is_rim else 0.0)
            fz = max(0.012, zv + cap_tilt + strata_jog + spall_drop + rim_jitter)

            row.append(bm.verts.new((fx, fy, fz)))
        rings.append(row)
        tags.append(btag)
        z_vals.append(zv)

    exposed_vert_edges: List[bmesh.types.BMEdge] = []

    for ri in range(len(rings) - 1):
        btag = tags[ri]
        z_top_b = z_vals[ri + 1]
        z_mid = 0.5 * (z_vals[ri] + z_top_b)
        for i in range(m):
            ni = (i + 1) % m
            nh = edge_nh[i]
            hidden_seam = (z_top_b <= nh + 0.012)

            if hidden_seam:
                m_idx = 2
            elif btag == "shelf_lip":
                m_idx = 1 if (z_mid > nh + 0.03) else 0
            elif btag == "undercut":
                m_idx = 2 if (z_mid > nh + 0.03) else 0
            else:
                m_idx = 0

            v00, v10, v11, v01 = rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]
            # Triangulate non-planar crag quads cleanly along alternating rock cleavage diagonals
            if btag in ("wall", "wall_mid") and (z_mid > nh + 0.03):
                if (i + ri + seed) % 2 == 0:
                    bm.faces.new((v00, v10, v11)).material_index = m_idx
                    bm.faces.new((v00, v11, v01)).material_index = m_idx
                else:
                    bm.faces.new((v00, v10, v01)).material_index = m_idx
                    bm.faces.new((v10, v11, v01)).material_index = m_idx
            else:
                bm.faces.new((v00, v10, v11, v01)).material_index = m_idx

        if btag in ("wall", "wall_mid"):
            for i in range(m):
                if is_mid_flute[i]:
                    continue
                prev_nh = edge_nh[(i - 1) % m]
                curr_nh = edge_nh[i]
                if z_vals[ri] > max(prev_nh, curr_nh) + 0.04:
                    ev = bm.edges.get((rings[ri][i], rings[ri + 1][i]))
                    if ev is not None:
                        exposed_vert_edges.append(ev)

    # --------------------------------------------------------------------------
    # BROAD MULTI-PLANAR BROKEN SLAB CROWN + WEATHERED SHOULDER CHAMFER FACETS
    # (Eliminates flat razor-sharp tabletops while keeping sturdy blocky Korean
    #  orthorhombic granite slab tops — NEVER pointy tent/pyramid roofs!)
    # --------------------------------------------------------------------------
    rim_r = rings[-1]
    rim_center = sum((v.co for v in rim_r), Vector((0.0, 0.0, 0.0))) / float(m)

    off_ang = seed * 2.15
    crown_center_xy = Vector((
        rim_center.x + 0.012 * math.cos(off_ang),
        rim_center.y + 0.012 * math.sin(off_ang),
    ))

    crown_r: List[bmesh.types.BMVert] = []
    for i in range(m):
        rc = rim_r[i].co
        prev_nh = edge_nh[(i - 1) % m]
        curr_nh = edge_nh[i]
        is_ext_corner = (h > max(prev_nh, curr_nh) + 0.12)
        # Crisp 19-26% weathered rock chamfer shoulder (34% on spalled chip corner)
        # so 74-81% of the top stays a broad, multi-planar fractured granite slab!
        inset_fac = (0.22 if i != spall_vi else 0.34) if is_ext_corner else 0.16
        cx_i = rc.x + (crown_center_xy.x - rc.x) * inset_fac
        cy_i = rc.y + (crown_center_xy.y - rc.y) * inset_fac

        _, _, nz_c = _rock_noise_3d(cx_i, cy_i, h, seed=seed + 17)
        cleave_step = 0.008 * math.sin(seed * 2.1 + i * 2.3) + 0.006 * nz_c
        cz_i = max(
            rc.z + 0.008,
            h + (cx_i - cx0) * top_tilt[0] + (cy_i - cy0) * top_tilt[1] + cleave_step,
        )
        crown_r.append(bm.verts.new((cx_i, cy_i, cz_i)))

    # Angled weathered shoulder facets around entire column top perimeter
    for i in range(m):
        ni = (i + 1) % m
        nh = edge_nh[i]
        sh_mat = 1 if (h > nh + 0.06) else 0
        if (i + seed) % 2 == 0:
            bm.faces.new((rim_r[i], rim_r[ni], crown_r[ni])).material_index = sh_mat
            bm.faces.new((rim_r[i], crown_r[ni], crown_r[i])).material_index = sh_mat
        else:
            bm.faces.new((rim_r[i], rim_r[ni], crown_r[i])).material_index = sh_mat
            bm.faces.new((rim_r[ni], crown_r[ni], crown_r[i])).material_index = sh_mat

    # Low stepped cleavage fracture vertex splitting the broad slab top into `m` subtly tilted planes
    crown_med = sum((v.co for v in crown_r), Vector((0.0, 0.0, 0.0))) / float(m)
    avg_crown_z = sum(v.co.z for v in crown_r) / float(m)
    slab_step = 0.007 + 0.005 * math.sin(seed * 3.1)
    v_apex = bm.verts.new((
        crown_med.x + 0.018 * math.cos(off_ang + 1.1),
        crown_med.y + 0.018 * math.sin(off_ang + 1.1),
        avg_crown_z + slab_step,
    ))
    for i in range(m):
        ni = (i + 1) % m
        bm.faces.new((crown_r[i], crown_r[ni], v_apex)).material_index = 1

    # Variable chamfer on exposed vertical cliff arrises + subtle organic vertex jitter post-bevel
    if arris_chamfer > 1e-4 and exposed_vert_edges:
        bm.edges.ensure_lookup_table()
        valid_ev = [e for e in exposed_vert_edges if e.is_valid]
        if valid_ev:
            bw = float(arris_chamfer) * (0.85 + 0.30 * abs(math.sin(seed * 1.8)))
            res_b = bmesh.ops.bevel(
                bm,
                geom=valid_ev,
                offset=bw,
                segments=1,
                profile=0.5,
                affect="EDGES",
            )
            bevel_verts = set()
            for fn in res_b.get("faces", []):
                fn.material_index = 0 if fn.normal.z < 0.45 else 1
                for bv in fn.verts:
                    bevel_verts.add(bv)
            for bv in bevel_verts:
                if bv.co.z > 0.04:
                    jx, jy, jz = _rock_noise_3d(bv.co.x, bv.co.y, bv.co.z, seed=seed + 31)
                    bv.co.x += jx * 0.0035
                    bv.co.y += jy * 0.0035
                    bv.co.z += jz * 0.0035

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=list(materials))
    return _make_flat_shaded(obj)


def _add_sharp_talus_boulder(
    name: str,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    mat_wall: bpy.types.Material,
    mat_top: bpy.types.Material,
    seed: int = 1,
) -> bpy.types.Object:
    """Weathered multi-faceted cleaved granite talus boulder with broken crown ridge (16 tris)."""
    bm = bmesh.new()
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    n_sides = 6
    base_v: List[bmesh.types.BMVert] = []
    sh_v: List[bmesh.types.BMVert] = []
    for k in range(n_sides):
        ang = (2.0 * math.pi * k) / float(n_sides) + 0.18 * math.sin(seed * 1.9 + k * 2.1)
        rj = 0.82 + 0.32 * ((math.sin(seed * 4.3 + k * 2.7) + 1.0) * 0.5)
        bx = rx * rj * math.cos(ang)
        by = ry * rj * math.sin(ang)
        base_v.append(bm.verts.new((bx, by, -0.38 * rz)))
        sh_z = (0.48 + 0.24 * math.cos(seed * 2.3 + k * 1.7)) * rz
        sh_v.append(bm.verts.new((bx * 0.74, by * 0.74, sh_z)))

    apex = bm.verts.new((
        0.14 * rx * math.cos(seed * 1.7),
        0.14 * ry * math.sin(seed * 1.7),
        0.96 * rz,
    ))

    for k in range(n_sides):
        nk = (k + 1) % n_sides
        bm.faces.new((base_v[k], base_v[nk], sh_v[nk], sh_v[k])).material_index = 0
        bm.faces.new((sh_v[k], sh_v[nk], apex)).material_index = 1 if (k % 3 != 0) else 0

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_wall, mat_top])
    return _make_flat_shaded(obj)


def _add_angular_scree_pebble(
    name: str,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    rot_z_deg: float,
    mat_rock: bpy.types.Material,
    seed: int = 1,
) -> bpy.types.Object:
    """Crisp 5-face angular granite scree stone / gravel chip scattered across bare masato corners (6 tris)."""
    bm = bmesh.new()
    rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
    base = []
    for k in range(4):
        ang = (0.5 * math.pi * k) + 0.24 * math.sin(seed * 2.9 + k * 1.9)
        rj = 0.80 + 0.34 * abs(math.cos(seed * 3.7 + k * 2.3))
        base.append(bm.verts.new((rx * rj * math.cos(ang), ry * rj * math.sin(ang), -0.35 * rz)))
    top_a = bm.verts.new((-0.24 * rx, +0.10 * ry, 0.92 * rz))
    top_b = bm.verts.new((+0.28 * rx, -0.12 * ry, 0.78 * rz))

    bm.faces.new((base[0], base[1], top_a))
    bm.faces.new((base[1], base[2], top_a))
    bm.faces.new((base[2], base[3], top_b, top_a))
    bm.faces.new((base[3], base[0], top_b))
    bm.faces.new((base[0], top_a, top_b))

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    rot_m = Euler((0.08 * math.sin(seed), 0.08 * math.cos(seed), math.radians(rot_z_deg)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=mat_rock)
    return _make_flat_shaded(obj)


def _add_3d_crevice_moss_cushion(
    name: str,
    corner_xy: Tuple[float, float],
    ledge_z: float,
    arm_a_xy: Tuple[float, float],
    arm_b_xy: Tuple[float, float],
    climb_height: float,
    width: float,
    thickness: float,
    mat_moss: bpy.types.Material,
    mat_humus: bpy.types.Material,
    seed: int = 1,
) -> Tuple[bpy.types.Object, Vector]:
    """
    Continuous L-shaped 3D organic crevice moss cushion (`바위 절리 틈을 따라 퍼진 입체 이끼 쿠션`, 30 tris):
      - One continuous lofted L-ribbon cushion with dark damp humus/soil skirt tucked directly
        into the vertical/horizontal rock seam (hugging the rock cleft naturally — NEVER 3
        disconnected round green balls or flat paper stickers!).
    """
    bm = bmesh.new()
    wx_c, wy_c = _cliff_warp_xy(corner_xy[0], corner_xy[1], ledge_z)
    wx_a, wy_a = _cliff_warp_xy(arm_a_xy[0], arm_a_xy[1], ledge_z)
    wx_b, wy_b = _cliff_warp_xy(arm_b_xy[0], arm_b_xy[1], ledge_z)

    pc = Vector((wx_c, wy_c, ledge_z))
    pa = Vector((wx_a, wy_a, ledge_z))
    pb = Vector((wx_b, wy_b, ledge_z))

    # 7-point ragged organic spine from arm_a -> inner cleft corner -> arm_b
    # with scalloped width & undulating tuft peaks so it NEVER looks like a straight green boomerang!
    spine = [
        pa.lerp(pc, 0.14),
        pa.lerp(pc, 0.44),
        pa.lerp(pc, 0.74),
        pc,
        pc.lerp(pb, 0.28),
        pc.lerp(pb, 0.58),
        pc.lerp(pb, 0.86),
    ]
    w_scales = [0.38, 0.92, 0.68, 1.14, 0.72, 0.90, 0.36]
    h_scales = [0.36, 0.94, 0.64, 1.12, 0.66, 0.88, 0.34]

    hw = 0.5 * float(width)
    th = float(thickness)
    cl_h = float(climb_height)

    dir_a = (pa - pc).normalized() if (pa - pc).length > 1e-4 else Vector((1.0, 0.0, 0.0))
    dir_b = (pb - pc).normalized() if (pb - pc).length > 1e-4 else Vector((0.0, 1.0, 0.0))
    into_wall = -(dir_a + dir_b)
    if into_wall.length > 1e-4:
        into_wall.normalize()
    else:
        into_wall = Vector((0.0, 0.0, 0.0))

    sections: List[Tuple[bmesh.types.BMVert, ...]] = []
    for idx, (sp, ws, hs) in enumerate(zip(spine, w_scales, h_scales)):
        if idx == 0:
            tang = (spine[1] - spine[0]).normalized()
        elif idx == len(spine) - 1:
            tang = (spine[-1] - spine[-2]).normalized()
        else:
            tang = (spine[idx + 1] - spine[idx - 1]).normalized()
        perp = Vector((-tang.y, tang.x, 0.0))
        if perp.dot(into_wall) < 0.0:
            perp = -perp

        jit_w = 0.78 + 0.42 * abs(math.sin(seed * 3.7 + idx * 2.5))
        jit_h = 0.76 + 0.44 * abs(math.cos(seed * 4.1 + idx * 2.1))
        lat_jog = 0.008 * math.sin(seed * 2.3 + idx * 3.1)
        sp_j = sp + perp * lat_jog
        cur_w = hw * ws * jit_w
        cur_h = th * hs * jit_h
        wall_climb = cl_h * (1.0 if idx == 3 else (0.62 if idx in (2, 4) else (0.45 if idx in (1, 5) else 0.18)))

        # 4-vert organic cross-section: damp humus skirt -> plump tufted moss crest -> climbing wall root
        v_out_bot = bm.verts.new(sp_j - perp * (cur_w * 1.08) + Vector((0.0, 0.0, -0.015)))
        v_crest = bm.verts.new(sp_j - perp * (cur_w * 0.18) + Vector((0.0, 0.0, cur_h + wall_climb * 0.38)))
        v_wall_top = bm.verts.new(sp_j + perp * (cur_w * 0.92) + Vector((0.0, 0.0, wall_climb * 0.88)))
        v_wall_bot = bm.verts.new(sp_j + perp * (cur_w * 0.95) + Vector((0.0, 0.0, -0.018)))
        sections.append((v_out_bot, v_crest, v_wall_top, v_wall_bot))

    for i in range(len(sections) - 1):
        s0, s1 = sections[i], sections[i + 1]
        # Outer damp humus-to-moss cushion slope (triangulated unevenly for organic tuft facets)
        if (i + seed) % 2 == 0:
            bm.faces.new((s0[0], s1[0], s1[1])).material_index = 1 if (i in (0, 5)) else 0
            bm.faces.new((s0[0], s1[1], s0[1])).material_index = 0
        else:
            bm.faces.new((s0[0], s1[0], s0[1])).material_index = 1 if (i in (0, 5)) else 0
            bm.faces.new((s1[0], s1[1], s0[1])).material_index = 0
        # Plump upper moss crest climbing into rock cleft
        bm.faces.new((s0[1], s1[1], s1[2], s0[2])).material_index = 0
        # Hidden back anchor against rock seam
        bm.faces.new((s0[2], s1[2], s1[3], s0[3])).material_index = 1

    sa, sb = sections[0], sections[-1]
    bm.faces.new((sa[0], sa[1], sa[2], sa[3])).material_index = 0
    bm.faces.new((sb[3], sb[2], sb[1], sb[0])).material_index = 0

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=[mat_moss, mat_humus])
    return _make_flat_shaded(obj), pc


def _add_yellowish_olive_grass_clump(
    name: str,
    base_pos: Tuple[float, float, float],
    height: float,
    outward_az_deg: float,
    material: bpy.types.Material,
    n_blades: int = 6,
) -> bpy.types.Object:
    """Dry yellowish-olive Korean mountain grass clump placed outside base talus boulders."""
    bm = bmesh.new()
    h = float(height)
    rel_angles = [-95.0, -56.0, -20.0, +18.0, +58.0, +98.0, +145.0]
    leans = [0.62, 0.48, 0.66, 0.44, 0.64, 0.52, 0.40]
    h_mults = [0.86, 0.98, 0.84, 1.00, 0.90, 0.94, 0.82]

    for idx in range(min(len(rel_angles), max(5, int(n_blades)))):
        az = math.radians(outward_az_deg + rel_angles[idx])
        lean = leans[idx]
        bh = h * h_mults[idx]
        hw = 0.019

        dx, dy = math.cos(az), math.sin(az)
        sx, sy = -dy, dx

        v_bl = bm.verts.new((dx * 0.008 - sx * hw, dy * 0.008 - sy * hw, -0.008))
        v_br = bm.verts.new((dx * 0.008 + sx * hw, dy * 0.008 + sy * hw, -0.008))
        v_mid = bm.verts.new((dx * (bh * lean * 0.46), dy * (bh * lean * 0.46), bh * 0.56))
        v_tip = bm.verts.new((dx * (bh * lean), dy * (bh * lean), bh * 0.96))

        bm.faces.new((v_bl, v_br, v_mid))
        bm.faces.new((v_bl, v_mid, v_tip))

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(base_pos)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    return _make_flat_shaded(obj)


def _bake_crevice_moss_and_scree_contact_ao(
    mesh_obj: bpy.types.Object,
    fissure_mat_name: str,
    top_mat_name: str,
    masato_mat_name: str,
    moss_mat_name: str,
    moss_anchors: Sequence[Vector],
    boulder_xyr: Sequence[Tuple[float, float, float]],
) -> None:
    """
    Precision 3D `COLOR_0` Ambient Occlusion & Weathering Baker:
      1. Top-face & vertical-wall Crevice AO: darkens BOTH top crown/ledge vertices AND vertical
         seam vertices wherever a vertex borders a fissure/joint OR sits tucked near taller rock!
      2. Damp soil/humus AO around every 3D moss cushion: stains moss roots dark humus-olive and
         darkens surrounding granite cleft vertices within 7.5 cm.
      3. Grounded Masato Contact AO: computes exact XY proximity from every `11x11` masato sand
         vertex to the irregular cliff base footprint AND every talus boulder, painting crisp dark
         contact shadow collars right where rock meets sand.
    """
    me = mesh_obj.data
    ca = me.color_attributes.get("COLOR_0")
    if ca is None or len(me.loops) == 0:
        return

    n_verts = len(me.vertices)
    n_loops = len(me.loops)
    v_co = np.zeros(n_verts * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v_co)
    v_co = v_co.reshape((n_verts, 3))

    rgba = np.zeros(n_loops * 4, dtype=np.float32)
    ca.data.foreach_get("color", rgba)
    rgba = rgba.reshape((n_loops, 4))

    mat_names = [m.name if m else "" for m in me.materials]
    fissure_slots = {idx for idx, mn in enumerate(mat_names) if mn == fissure_mat_name}
    top_slots = {idx for idx, mn in enumerate(mat_names) if mn == top_mat_name}
    masato_slots = {idx for idx, mn in enumerate(mat_names) if mn == masato_mat_name}
    moss_slots = {idx for idx, mn in enumerate(mat_names) if mn == moss_mat_name}
    rock_slots = {
        idx for idx, mn in enumerate(mat_names)
        if idx not in masato_slots and idx not in moss_slots and "grass" not in mn
    }

    touches_fissure = np.zeros(n_verts, dtype=bool)
    rock_foot_pts: List[Tuple[float, float]] = []
    high_rock_pts: List[Tuple[float, float, float]] = []

    for poly in me.polygons:
        mi = poly.material_index
        if mi in fissure_slots:
            for vi in poly.vertices:
                touches_fissure[vi] = True
        if mi in rock_slots:
            c = poly.center
            if c.z < 0.14:
                rock_foot_pts.append((float(c.x), float(c.y)))
            if c.z > 0.25 and mi not in top_slots:
                high_rock_pts.append((float(c.x), float(c.y), float(c.z)))

    rock_foot_arr = np.array(rock_foot_pts, dtype=np.float32) if rock_foot_pts else np.zeros((0, 2), dtype=np.float32)
    high_rock_arr = np.array(high_rock_pts, dtype=np.float32) if high_rock_pts else np.zeros((0, 3), dtype=np.float32)
    moss_arr = (
        np.array([(float(p.x), float(p.y), float(p.z)) for p in moss_anchors], dtype=np.float32)
        if moss_anchors else np.zeros((0, 3), dtype=np.float32)
    )
    boulder_arr = (
        np.array(boulder_xyr, dtype=np.float32)
        if boulder_xyr else np.zeros((0, 3), dtype=np.float32)
    )

    for poly in me.polygons:
        ls = poly.loop_start
        le = ls + poly.loop_total
        mi = poly.material_index
        p_nz = float(poly.normal.z)

        if mi in fissure_slots:
            rgba[ls:le, 0:3] *= 0.26
            continue

        if mi in moss_slots:
            # Dark damp soil/humus base transitioning to bright lush moss tips on upper lobes
            z_vals_p = [float(v_co[me.loops[li].vertex_index, 2]) for li in range(ls, le)]
            z_lo = min(z_vals_p)
            for li in range(ls, le):
                vi = me.loops[li].vertex_index
                px, py, pz = float(v_co[vi, 0]), float(v_co[vi, 1]), float(v_co[vi, 2])
                # Proximity to nearest moss cleft anchor -> darker deep inside the rock corner
                rel_h = pz - z_lo
                if moss_arr.shape[0] > 0:
                    dz_anchor = float(np.min(np.abs(pz - moss_arr[:, 2])))
                    root_fac = max(0.0, min(1.0, (pz - (pz - dz_anchor) + 0.015) / 0.048))
                else:
                    root_fac = min(1.0, rel_h / 0.03)
                shade = 0.34 + 0.84 * max(0.0, min(1.0, (rel_h + 0.008) / 0.036 if rel_h > 0 else root_fac * 0.35))
                if p_nz < 0.25:
                    shade *= 0.62
                rgba[li, 0:3] *= shade
            continue

        if mi in masato_slots:
            for li in range(ls, le):
                vi = me.loops[li].vertex_index
                vx, vy, vz = float(v_co[vi, 0]), float(v_co[vi, 1]), float(v_co[vi, 2])
                ao = 1.0
                if vz > 0.006:
                    # Exact distance to nearest main cliff foot wall
                    if rock_foot_arr.shape[0] > 0:
                        d_cliff = float(np.min(np.hypot(rock_foot_arr[:, 0] - vx, rock_foot_arr[:, 1] - vy)))
                        if d_cliff < 0.135:
                            ao = min(ao, 0.28 + 0.72 * ((d_cliff / 0.135) ** 1.15))
                    # Exact distance to every talus boulder & scree stone
                    if boulder_arr.shape[0] > 0:
                        d_b = np.hypot(boulder_arr[:, 0] - vx, boulder_arr[:, 1] - vy) - boulder_arr[:, 2] * 0.65
                        min_db = float(np.min(d_b))
                        if min_db < 0.065:
                            t_b = max(0.0, min_db / 0.065)
                            ao = min(ao, 0.36 + 0.64 * (t_b ** 1.1))
                rgba[li, 0:3] *= ao
            continue

        # Granite walls, angled crown shoulders, and top crown facets
        for li in range(ls, le):
            vi = me.loops[li].vertex_index
            vx, vy, vz = float(v_co[vi, 0]), float(v_co[vi, 1]), float(v_co[vi, 2])
            mult = 1.0

            # 1. Seam / fissure adjacency AO (applies to BOTH vertical walls AND top faces!)
            if touches_fissure[vi]:
                mult *= (0.58 if p_nz >= 0.45 else 0.54)

            # 2. Top-ledge & crown crevice AO near adjacent taller rock walls!
            if p_nz > 0.32 and high_rock_arr.shape[0] > 0:
                taller_mask = high_rock_arr[:, 2] > (vz + 0.045)
                if np.any(taller_mask):
                    pts_t = high_rock_arr[taller_mask]
                    d_xy = np.hypot(pts_t[:, 0] - vx, pts_t[:, 1] - vy)
                    min_d = float(np.min(d_xy))
                    if min_d < 0.105:
                        ledge_ao = 0.42 + 0.58 * ((min_d / 0.105) ** 1.10)
                        mult *= ledge_ao

            # 3. Damp humus/moisture staining on rock clefts surrounding 3D moss cushions
            if moss_arr.shape[0] > 0:
                d_m = np.sqrt(
                    (moss_arr[:, 0] - vx) ** 2
                    + (moss_arr[:, 1] - vy) ** 2
                    + ((moss_arr[:, 2] - vz) * 1.35) ** 2
                )
                min_dm = float(np.min(d_m))
                if min_dm < 0.082:
                    damp = 0.44 + 0.56 * (min_dm / 0.082)
                    mult *= damp

            # 4. Crisp grounded rock-to-masato base contact AO
            if vz < 0.115:
                foot_ao = 0.32 + 0.68 * max(0.0, min(1.0, (vz - 0.016) / 0.099))
                mult *= foot_ao
            elif (mi in top_slots) and (0.20 < p_nz < 0.86) and math.hypot(vx, vy) > 0.25 and mult > 0.88:
                # Subtle weathered highlight on exposed outer beveled granite shoulders
                mult *= 1.10

            rgba[li, 0:3] = np.clip(rgba[li, 0:3] * mult, 0.0, 1.0)

    ca.data.foreach_set("color", np.clip(rgba, 0.0, 1.0).ravel())
    me.update()


def _render_contact_sheet_clean_square_base(
    out_png_path: str,
    target_objs: Sequence[bpy.types.Object],
    max_tris_badge: int,
    square_half_extent: float,
) -> str:
    """Clamp temporary circular studio plinth strictly underneath the 1x1m square masato pad."""
    orig_create_cone = bmesh.ops.create_cone
    safe_r = float(square_half_extent) * 0.92

    def _clamped_plinth_cone(bm, *args, **kwargs):
        if kwargs.get("segments") == 32 and kwargs.get("depth") == 0.028:
            kwargs = dict(kwargs)
            kwargs["radius1"] = min(float(kwargs.get("radius1", safe_r)), safe_r)
            kwargs["radius2"] = min(float(kwargs.get("radius2", safe_r)), safe_r * 0.98)
        return orig_create_cone(bm, *args, **kwargs)

    bmesh.ops.create_cone = _clamped_plinth_cone
    try:
        return C._base.render_contact_sheet(
            out_png_path=out_png_path,
            target_objs=target_objs,
            title="KOREAN GRANITE CLIFF OUTCROP (PROP_ROCK_CLIFF - 1X1M)",
            subtitle="IMJIN WAR 1592 / WEATHERED GRANITE CRAGS & SCREE",
            mode="static_ortho",
            max_tris_badge=max_tris_badge,
        )
    finally:
        bmesh.ops.create_cone = orig_create_cone


# ==============================================================================
# 3. MASTER ASSET BUILDER (ROUND 6)
# ==============================================================================

def build_prop_rock_cliff(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, render, audit, and export Joseon Imjin War `prop_rock_cliff` Round 6
    (1x1m weathered multi-buttressed Korean granite crag outcrop, ~2,250 / 2,500 tris).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris(ASSET_ID)

    # --------------------------------------------------------------------------
    # 1. SIX CONSOLIDATED KOREAN GRANITE, MASATO SCREE & MOSS PBR MATERIALS
    # --------------------------------------------------------------------------
    mat_granite_wall = _build_korean_granite_material(
        name="mat_korean_granite_slate_wall",
        base_hex="#82878C",
        light_hex="#B4B9BE",
        dark_hex="#525860",
        biotite_hex="#1F2227",
        ochre_hex="#A8612F",
        lichen_hex="#7A836B",
        ridge_hex="#E2E6EA",
        streak_offset=(0.14, -0.19, 0.03),
        streak_scale=(7.4, 7.4, 0.62),
        streak_strength=0.88,
        lichen_strength=0.18,
        upward_highlight=0.10,
        roughness=0.83,
        rough_span=0.14,
        bump_strength=0.58,
    )
    # Upgraded top-face granite: rich weathered warm-cool Korean granite grain (#B4B4AC)
    # with distinct biotite/quartz crystals, ochre rust flecks, sage lichen mottling, and wide
    # roughness breakup — ZERO smooth cream-plaster washout!
    mat_granite_top = _build_korean_granite_material(
        name="mat_korean_granite_weathered_top",
        base_hex="#B3B3AB",
        light_hex="#D6D5CC",
        dark_hex="#767873",
        biotite_hex="#23262B",
        ochre_hex="#9E6232",
        lichen_hex="#818A6E",
        ridge_hex="#ECEBE4",
        streak_offset=(-0.22, 0.17, 0.08),
        streak_scale=(5.2, 5.2, 3.6),
        streak_strength=0.44,
        lichen_strength=0.34,
        upward_highlight=0.07,
        roughness=0.77,
        rough_span=0.18,
        bump_strength=0.56,
    )
    mat_fissure = C.get_pbr_material(
        "dark_granite",
        suffix="deep_crevice",
        hex="#1B1E21",
        metallic=0.02,
        roughness=0.97,
        noise_scale=24.0,
        color_var=0.18,
        rough_var=0.08,
        bump=0.38,
        voronoi_mix=0.45,
    )
    mat_masato = _build_masato_gravel_material("mat_masato_buff")
    mat_moss = _build_moss_tuft_material("mat_crevice_moss_tuft")
    mat_grass = C.custom_pbr_material(
        "mat_yellowish_olive_grass",
        base_hex="#968A44",
        metallic=0.0,
        roughness=0.84,
        noise_scale=26.0,
        color_var=0.28,
        rough_var=0.10,
        bump_strength=0.22,
        voronoi_mix=0.22,
        ao_mix=0.12,
        reuse_existing=False,
    )

    rock_mats = (mat_granite_wall, mat_granite_top, mat_fissure)
    parts: List[bpy.types.Object] = []
    masato_half_ext = 0.484

    # --------------------------------------------------------------------------
    # 2. 1x1m `11x11` `마사토` SCREE BASE & DARK-CREVICE INNER SPINE
    # --------------------------------------------------------------------------
    parts.append(_add_masato_mounded_pad("masato_base", half_extent=masato_half_ext, mat_sand=mat_masato))
    parts.append(_add_asymmetric_fissure_core("asymmetric_fissure_core", mat_fissure=mat_fissure))

    # --------------------------------------------------------------------------
    # 3. 17 STAGGERED MULTI-BUTTRESSED WEATHERED GRANITE CRAG COLUMNS
    #    - Breaks up SW (225°) sheer back wall with 9cm recessed North cleft ravine,
    #      protruding 0.95m NW peak, jutting 0.61m NW mid-cliff buttress spur, and
    #      staggered 0.56m/0.79m NE pillars!
    #    - Breaks up SE (135°) uniform wedge ramp with jutting 0.56m (+X,+Y) front
    #      nose buttress flanked by bold 0.74m East shoulder & 0.53m East spur!
    #    - Independent jogged strata heights per column + multi-planar broken crowns!
    # --------------------------------------------------------------------------
    vmap: Dict[str, Tuple[float, float]] = {
        # Staggered NW / North / NE perimeter (radial depth staggers +/- 9 cm for 225° & 135°!)
        "NW_SPUR_W": (-0.395, +0.205),
        "NW_SPUR_N": (-0.360, +0.350),
        "NW_SPUR_E": (-0.235, +0.388),
        "N_PEAK_E":  (-0.082, +0.398),
        "N_CLEFT_W": (-0.062, +0.298),  # 10 cm recessed vertical ravine on 225°!
        "N_CLEFT_E": (+0.072, +0.292),  # 10 cm recessed vertical ravine on 225°!
        "NE_SH_N":   (+0.118, +0.358),  # NE high shoulder juts back outward!
        "NE_SH_E":   (+0.258, +0.335),
        "NE_BUTT_N": (+0.368, +0.285),  # Jutting 0.56m (+X,+Y) front nose in 135°!
        "NE_BUTT_E": (+0.392, +0.142),

        # Interior North fracture line
        "J_NW_OUT":  (-0.255, +0.205),
        "J_NW_IN":   (-0.095, +0.145),
        "J_N_MID":   (+0.065, +0.135),
        "J_NE_IN":   (+0.215, +0.135),

        # Staggered East perimeter (bold left shoulder in 135°, right flank in 45°)
        "E_SH_OUT":  (+0.398, -0.022),
        "E_SPUR_E":  (+0.385, -0.185),
        "E_SPUR_S":  (+0.285, -0.295),

        # Staggered West perimeter
        "W_HIGH_S":  (-0.408, -0.062),
        "W_SW_OUT":  (-0.378, -0.252),

        # Interior Central fracture line
        "J_W_MID":   (-0.195, -0.045),
        "J_C_NW":    (-0.045, -0.035),
        "J_C_E":     (+0.145, -0.020),
        "J_E_MID":   (+0.255, -0.055),

        # Interior South / SE mid-tier fracture line
        "J_SW_IN":   (-0.190, -0.210),
        "J_S_MID":   (-0.030, -0.175),
        "J_SE_IN":   (+0.075, -0.165),
        "J_SE_E":    (+0.220, -0.155),

        # Staggered South / SE outer base rim
        "S_SW_W":    (-0.335, -0.338),
        "S_SW_COR":  (-0.215, -0.362),
        "S_FRONT":   (+0.025, -0.382),
        "SE_NOSE":   (+0.235, -0.368),
    }

    raw_block_defs = [
        # (name, vid_loop, height, top_tilt, strata_fracs, seed)
        # --- A. CENTRAL SUMMIT CORE CRAGS (cohesive 0.90-0.93m granite summit dome!) ---
        ("blk_center_w_crag", ["J_W_MID", "J_C_NW", "J_N_MID", "J_NW_IN"], 0.93, (0.03, -0.02), (0.52,), 1),
        ("blk_center_e_crag", ["J_C_NW", "J_C_E", "J_NE_IN", "J_N_MID"], 0.90, (-0.03, 0.02), (0.44,), 2),
        ("blk_mid_s_tooth", ["J_SW_IN", "J_S_MID", "J_C_NW", "J_W_MID"], 0.70, (0.03, 0.03), (0.49,), 3),
        ("blk_mid_s2_tooth", ["J_S_MID", "J_SE_IN", "J_C_E", "J_C_NW"], 0.65, (-0.03, 0.03), (0.43,), 4),
        ("blk_mid_se_shelf", ["J_SE_IN", "J_SE_E", "J_E_MID", "J_C_E"], 0.71, (-0.03, 0.03), (0.51,), 5),

        # --- B. STAGGERED 225° REAR & 135° RIGHT/FRONT MULTI-BUTTRESS CLIFF COLUMNS ---
        ("blk_nw_main_peak", ["J_NW_OUT", "J_NW_IN", "N_CLEFT_W", "N_PEAK_E", "NW_SPUR_E"], 0.89, (0.03, -0.03), (0.32, 0.67), 6),
        ("blk_n_recessed_cleft", ["J_NW_IN", "J_N_MID", "N_CLEFT_E", "N_CLEFT_W"], 0.82, (-0.03, -0.03), (0.43,), 7),
        ("blk_ne_high_shoulder", ["J_N_MID", "J_NE_IN", "NE_SH_E", "NE_SH_N", "N_CLEFT_E"], 0.80, (-0.03, -0.03), (0.56,), 8),
        ("blk_ne_corner_buttress", ["J_NE_IN", "NE_BUTT_E", "NE_BUTT_N", "NE_SH_E"], 0.56, (-0.04, -0.03), (0.48,), 9),
        ("blk_nw_lower_spur", ["NW_SPUR_W", "J_NW_OUT", "NW_SPUR_E", "NW_SPUR_N"], 0.63, (0.04, -0.03), (0.47,), 10),

        # --- C. STOUT FULL-BODIED EAST & WEST SHOULDERS (balanced 135° & 45° flanks!) ---
        ("blk_e_shoulder", ["J_C_E", "J_E_MID", "E_SH_OUT", "NE_BUTT_E", "J_NE_IN"], 0.84, (-0.04, 0.02), (0.37, 0.70), 11),
        ("blk_e_lower_spur", ["J_SE_E", "E_SPUR_S", "E_SPUR_E", "E_SH_OUT", "J_E_MID"], 0.68, (-0.04, 0.03), (0.49,), 12),
        ("blk_w_high_buttress", ["W_HIGH_S", "J_W_MID", "J_NW_IN", "J_NW_OUT", "NW_SPUR_W"], 0.87, (0.04, 0.02), (0.44, 0.74), 13),
        ("blk_sw_buttress", ["W_SW_OUT", "J_SW_IN", "J_W_MID", "W_HIGH_S"], 0.78, (0.04, 0.03), (0.36, 0.68), 14),

        # --- D. 45° & 315° FOREGROUND STEPPED BUTTRESSES & TOE LEDGES ---
        ("blk_se_nose", ["J_SE_IN", "S_FRONT", "SE_NOSE", "E_SPUR_S", "J_SE_E"], 0.49, (-0.03, 0.03), (0.47,), 15),
        ("blk_s_toe_ledge", ["J_SW_IN", "S_SW_COR", "S_FRONT", "J_SE_IN", "J_S_MID"], 0.40, (0.03, 0.03), (), 16),
        ("blk_sw_toe_spur", ["W_SW_OUT", "S_SW_W", "S_SW_COR", "J_SW_IN"], 0.54, (0.04, 0.03), (0.52,), 17),
    ]

    block_defs = [
        (bname, _ensure_ccw_2d(vloop, vmap), bh, ttilt, sfracs, sd)
        for bname, vloop, bh, ttilt, sfracs, sd in raw_block_defs
    ]

    directed_edge_h: Dict[Tuple[str, str], float] = {}
    for _, vloop, bh, *_ in block_defs:
        ml = len(vloop)
        for idx in range(ml):
            directed_edge_h[(vloop[idx], vloop[(idx + 1) % ml])] = float(bh)

    for bname, vloop, bh, ttilt, sfracs, sd in block_defs:
        ml = len(vloop)
        n_heights = [
            directed_edge_h.get((vloop[(idx + 1) % ml], vloop[idx]), 0.0)
            for idx in range(ml)
        ]
        parts.append(_add_weathered_granite_crag_column(
            name=bname,
            vid_loop=vloop,
            vmap=vmap,
            neighbor_heights=n_heights,
            height=bh,
            top_tilt=ttilt,
            strata_fracs=sfracs,
            seed=sd,
            materials=rock_mats,
        ))

    # --------------------------------------------------------------------------
    # 4. CLEAVED TALUS BOULDERS & NATURAL ANGULAR SCREE PEBBLE APRON
    # --------------------------------------------------------------------------
    boulder_ao_records: List[Tuple[float, float, float]] = []

    talus_boulders = [
        # Cliff-toe buttress boulders bridging rock walls into the masato sand
        ((-0.34, +0.36, 0.062), (0.095, 0.074, 0.082), (14.0, -12.0, 132.0), 21),
        ((+0.01, +0.35, 0.056), (0.092, 0.070, 0.074), (-12.0, 10.0, 174.0), 22),
        ((+0.41, +0.06, 0.056), (0.090, 0.072, 0.076), (12.0, 14.0, -80.0), 23),
        ((-0.41, +0.05, 0.060), (0.094, 0.074, 0.080), (-14.0, -10.0, 96.0), 24),

        # Prominent base talus boulders around all 4 quadrants
        ((+0.21, -0.40, 0.048), (0.092, 0.070, 0.062), (14.0, -14.0, 26.0), 1),
        ((+0.02, -0.42, 0.036), (0.064, 0.048, 0.044), (-12.0, 16.0, 68.0), 2),
        ((+0.38, -0.24, 0.044), (0.078, 0.058, 0.052), (16.0, 10.0, -24.0), 3),
        ((-0.36, -0.35, 0.044), (0.082, 0.062, 0.054), (-15.0, -12.0, 115.0), 4),
        ((-0.18, -0.41, 0.034), (0.058, 0.044, 0.038), (10.0, -16.0, 44.0), 5),
        ((+0.29, +0.37, 0.042), (0.076, 0.058, 0.050), (-14.0, 12.0, 18.0), 6),
        ((-0.42, +0.22, 0.036), (0.064, 0.048, 0.042), (15.0, -10.0, -82.0), 7),
        ((-0.19, +0.41, 0.036), (0.062, 0.046, 0.040), (-10.0, 14.0, 52.0), 8),
    ]
    for idx, (pos, rad, rdeg, sd) in enumerate(talus_boulders):
        parts.append(_add_sharp_talus_boulder(
            f"talus_{idx}", pos, rad, rdeg, mat_granite_wall, mat_granite_top, seed=sd
        ))
        boulder_ao_records.append((pos[0], pos[1], max(rad[0], rad[1])))

    # 24 small angular scree gravel/pebble stones scattered across bare masato corners & edges
    scree_pebbles = [
        # South / SE corner scree cluster (front of 45°)
        ((+0.33, -0.39, 0.024), (0.036, 0.028, 0.024), 38.0, 101),
        ((+0.41, -0.36, 0.021), (0.028, 0.022, 0.019), 112.0, 102),
        ((+0.43, -0.43, 0.019), (0.024, 0.019, 0.016), -45.0, 103),
        ((+0.12, -0.43, 0.021), (0.029, 0.022, 0.018), 74.0, 104),
        ((+0.28, -0.44, 0.019), (0.023, 0.018, 0.016), 15.0, 105),
        ((+0.43, -0.14, 0.022), (0.031, 0.024, 0.020), -62.0, 106),

        # East / NE corner scree cluster (front of 135°)
        ((+0.42, +0.26, 0.023), (0.034, 0.026, 0.022), 128.0, 107),
        ((+0.40, +0.40, 0.021), (0.030, 0.023, 0.019), 54.0, 108),
        ((+0.44, +0.34, 0.019), (0.022, 0.018, 0.015), -18.0, 109),
        ((+0.20, +0.42, 0.022), (0.032, 0.025, 0.020), 88.0, 110),
        ((+0.35, +0.44, 0.019), (0.024, 0.019, 0.016), 162.0, 111),
        ((+0.44, -0.04, 0.020), (0.027, 0.021, 0.018), 29.0, 112),

        # North / NW corner scree cluster (front of 225°)
        ((-0.41, +0.38, 0.022), (0.034, 0.027, 0.022), -56.0, 113),
        ((-0.34, +0.43, 0.020), (0.027, 0.021, 0.018), 19.0, 114),
        ((-0.44, +0.30, 0.019), (0.024, 0.019, 0.016), 104.0, 115),
        ((-0.26, +0.44, 0.020), (0.026, 0.020, 0.017), -122.0, 116),
        ((-0.09, +0.42, 0.022), (0.030, 0.024, 0.020), 66.0, 117),
        ((-0.44, +0.12, 0.021), (0.028, 0.022, 0.018), -34.0, 118),

        # West / SW corner scree cluster (front of 315°)
        ((-0.43, -0.18, 0.023), (0.033, 0.026, 0.021), 144.0, 119),
        ((-0.42, -0.41, 0.021), (0.030, 0.024, 0.019), -78.0, 120),
        ((-0.30, -0.43, 0.020), (0.027, 0.021, 0.018), 42.0, 121),
        ((-0.44, -0.32, 0.019), (0.023, 0.018, 0.015), 95.0, 122),
        ((-0.09, -0.44, 0.020), (0.025, 0.020, 0.016), -14.0, 123),
        ((+0.44, +0.17, 0.019), (0.024, 0.019, 0.016), 71.0, 124),
    ]
    for idx, (spos, srad, srot, ssd) in enumerate(scree_pebbles):
        use_mat = mat_granite_top if (idx % 3 == 0) else mat_granite_wall
        parts.append(_add_angular_scree_pebble(f"scree_{idx}", spos, srad, srot, use_mat, seed=ssd))
        boulder_ao_records.append((spos[0], spos[1], max(srad[0], srad[1]) * 0.9))

    # --------------------------------------------------------------------------
    # 5. PLUMP 3D ORGANIC CREVICE MOSS CUSHIONS (WITH DARK HUMUS BASES) & GRASS
    # --------------------------------------------------------------------------
    moss_cleft_specs = [
        # (corner_xy, ledge_z, arm_a_xy, arm_b_xy, climb_h, width, thickness, seed)
        # 1. 45°/135° SE cleft behind 0.49m SE nose against 0.71m shelf & 0.68m East spur
        ((+0.210, -0.160), 0.490, (+0.270, -0.248), (+0.088, -0.168), 0.028, 0.056, 0.024, 1),
        # 2. 45°/315° South cleft on 0.40m toe ledge wedged into 0.70m & 0.65m rock teeth
        ((-0.025, -0.178), 0.400, (-0.152, -0.204), (+0.062, -0.168), 0.030, 0.058, 0.025, 2),
        # 3. 45°/135° mid-East cleft on 0.71m shelf wedged against 0.90m crag & 0.84m East shoulder
        ((+0.150, -0.025), 0.710, (+0.240, -0.052), (+0.075, -0.142), 0.028, 0.054, 0.023, 3),
        # 4. 45°/315° upper-West cleft on 0.70m tooth against 0.93m & 0.87m sheer crag walls
        ((-0.185, -0.050), 0.700, (-0.055, -0.038), (-0.188, -0.172), 0.030, 0.055, 0.024, 4),
        # 5. 135°/225° NE buttress cleft on 0.56m NE buttress against 0.80m NE high pillar & 0.84m E shoulder
        ((+0.222, +0.142), 0.560, (+0.252, +0.292), (+0.352, +0.142), 0.030, 0.056, 0.024, 5),
        # 6. 225°/315° NW mid-cliff cleft on 0.63m NW spur against 0.89m peak & 0.87m West crag!
        ((-0.252, +0.208), 0.630, (-0.238, +0.352), (-0.362, +0.206), 0.032, 0.058, 0.025, 6),
        # 7. 225° North ravine upper cleft on 0.82m recessed pillar against 0.93m summit & 0.89m NW crag
        ((-0.068, +0.265), 0.820, (+0.048, +0.272), (-0.088, +0.158), 0.026, 0.052, 0.022, 7),
        # 8. 315° SW toe spur cleft on 0.54m SW spur against 0.78m SW buttress wall
        ((-0.198, -0.214), 0.540, (-0.342, -0.244), (-0.204, -0.322), 0.028, 0.054, 0.023, 8),
        # 9. High summit fracture junction between 0.93m W-center, 0.90m E-center & 0.89m NW crag
        ((-0.045, +0.132), 0.895, (+0.055, +0.135), (-0.088, +0.022), 0.022, 0.048, 0.020, 9),
    ]
    moss_anchors: List[Vector] = []
    for idx, (cxy, lz, axy, bxy, cl_h, mw, mth, msd) in enumerate(moss_cleft_specs):
        m_obj, m_anchor = _add_3d_crevice_moss_cushion(
            f"moss_cushion_{idx}",
            corner_xy=cxy,
            ledge_z=lz,
            arm_a_xy=axy,
            arm_b_xy=bxy,
            climb_height=cl_h,
            width=mw,
            thickness=mth,
            mat_moss=mat_moss,
            mat_humus=mat_fissure,
            seed=msd,
        )
        parts.append(m_obj)
        moss_anchors.append(m_anchor)

    grass_clumps = [
        ((+0.39, -0.17, 0.034), 0.170, -22.0, 6),
        ((+0.12, -0.40, 0.034), 0.165, -75.0, 6),
        ((-0.34, -0.36, 0.034), 0.168, -135.0, 6),
        ((-0.31, +0.39, 0.034), 0.168, +128.0, 6),
        ((+0.34, +0.33, 0.034), 0.165, +42.0, 6),
        ((-0.42, -0.07, 0.034), 0.160, +175.0, 6),
    ]
    for idx, (gpos, gh, out_az, nbl) in enumerate(grass_clumps):
        parts.append(_add_yellowish_olive_grass_clump(
            f"grass_clump_{idx}", gpos, gh, out_az, mat_grass, n_blades=nbl
        ))

    # --------------------------------------------------------------------------
    # 6. JOIN, GROUND AT Z = 0.0000, BAKE CREVICE/CONTACT AO, RENDER & EXPORT
    # --------------------------------------------------------------------------
    cliff_obj = C.join_and_ground_meshes(
        parts,
        name=ASSET_ID,
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    _bake_crevice_moss_and_scree_contact_ao(
        cliff_obj,
        fissure_mat_name=mat_fissure.name,
        top_mat_name=mat_granite_top.name,
        masato_mat_name=mat_masato.name,
        moss_mat_name=mat_moss.name,
        moss_anchors=moss_anchors,
        boulder_xyr=boulder_ao_records,
    )
    _make_flat_shaded(cliff_obj)

    if out_sheet_path:
        _render_contact_sheet_clean_square_base(
            out_png_path=out_sheet_path,
            target_objs=[cliff_obj],
            max_tris_badge=max_tris,
            square_half_extent=masato_half_ext,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[cliff_obj],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        extra = list(argv[list(argv).index("--") + 1 :])
    else:
        exe_base = os.path.basename(argv[0]).lower() if argv else ""
        extra = [] if "blender" in exe_base else list(argv[1:])

    parser = argparse.ArgumentParser(description=f"Build Joseon 3D asset `{ASSET_ID}`.")
    parser.add_argument("--round", type=int, default=DEFAULT_ROUND, help="Round number for default output naming.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact sheet .png path.")
    parser.add_argument("--no-sheet", action="store_true", help="Skip rendering contact sheet.")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    art_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    glb_out = args.out_glb or os.path.join(art_dir, f"{ASSET_ID}_round_{args.round}.glb")
    if args.no_sheet:
        sheet_out: Optional[str] = None
    else:
        sheet_out = args.out_sheet or os.path.join(art_dir, f"{ASSET_ID}_round_{args.round}_compare.png")

    build_prop_rock_cliff(out_glb_path=glb_out, out_sheet_path=sheet_out)
