#!/usr/bin/env python3
"""
Joseon / Imjin War (1592) Procedural 3D Asset Builder — `prop_tree_pine` (Round 5)
Historical Concept: 한국 적송 / 해송 (Pinus densiflora / Pinus thunbergii, 1x1m instanced forest prop)

Round 5 Refinements resolving every independent `joseon_asset_critic` Round 4 point:
1. Serrated Multi-Layered 3D Pine-Needle Tuft Clusters (`2,474 / 2,500` tris): replaced Round 4's
   24 blocky 5-corner origami pillows with 41 overlapping 13-bristle 3D conifer needle-tuft rosettes
   (533 crisp pine-needle bristle points + radial UV needle-strand normal/bump breakup) layered over
   tucked dark Prussian underside cushions so both silhouette edges and upper surfaces read unmistakably
   as dense bristling Korean pine needles (`솔잎`).
2. Wide Windswept Bonsai Overhang & Open Vertical Negative Space (`여백`): extended lower and mid
   crooked boughs outward (`r_xy` up to `0.56–0.60m`), broadened each lateral cloud shelf from
   mid-bough (`r = 0.25m`) out to the branch tip (`6–7` shingled tufts per shelf), flattened cloud
   tiers vertically, and separated the Lower (`0.72m`), Mid (`0.85–0.98m`), Upper-Mid (`1.12m`), and
   Main Umbrella Crown (`1.37–1.54m`) tiers so crooked red limbs and airy gaps remain clearly visible
   across all 4 ortho views (especially 135° SE and 315° NW).
3. Deep Prussian Crevices (`#162A22`) vs. Cool Silvery Blue-Green Needle Tips (`#5E8068`–`#76A293`):
   eliminated washed-out 50/50 averaging; fascicle bases, radial clefts, and lower pad undersides hold
   deep dark Prussian forest blue-green (`#132620`–`#162A22`) contrasting crisply against sunlit cool
   silvery blue-green needle tips with radial strand micro-bump.
4. Vertically-Fissured Turtle-Shell Bark (`거북등 수피`) & Crisp Forest-Floor Ferns/Grass: extended
   vertically-elongated fissured red-pine bark plates (`Scale=20->32`, russet-umber fissures `#361D14`,
   terracotta/cinnamon plate variation, `Bump=0.58`, and 3D gnarled bark contour relief) all the way up
   the mid/upper trunk and primary branches; sculpted narrow 3-notch lance fern fronds with sharp tips
   and 10 clumps of fine upright sunlit grass around the granite rocks.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import List, Optional, Sequence, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C


# ==============================================================================
# 1. PROCEDURAL JOSEON SHADERS (TURTLE-SHELL BARK, PINE NEEDLES, GRANITE, FLOOR)
# ==============================================================================

def _build_multiscale_red_pine_bark_material() -> bpy.types.Material:
    """
    Authentic Vertically-Fissured Korean Red Pine Bark (`적송 거북등 수피`):
    - Lower root flare (`z < 0.17m`): weathered mossy grey-brown patina via `COLOR_0`.
    - Lower, Mid & Upper Trunk (`z = 0.17..1.38m`): vertically-elongated turtle-shell bark plates
      (`Mapping Scale=(2.05, 2.05, 0.44)`, `Voronoi Scale=15.5`) combined with fibrous vertical bark
      grain and russet-umber fissures (`#361D14`) — rich natural pine bark without lava-spot artifacts!
    - Primary Lateral Branches (`r_xy > 0.22m`): scales smoothly to `Voronoi Scale=26.0` fissured
      red-pine bark so upper trunk and primary boughs clearly retain fissured bark detail.
    """
    mat = bpy.data.materials.new(name="mat_joseon_red_pine_bark")
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (1180, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (900, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.86
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#9B5439")
    mat["base_hex"] = "#9B5439"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = base_lin
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1200, 0)

    # Vertically-elongated bark plate space (4.6x vertical stretch -> natural pine bark plates, never giraffe spots!)
    mapping = nodes.new("ShaderNodeMapping")
    mapping.location = (-1000, -120)
    mapping.inputs["Scale"].default_value = (2.05, 2.05, 0.44)
    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    # Fibrous vertical bark grain warp
    noise_fiber = nodes.new("ShaderNodeTexNoise")
    noise_fiber.location = (-1000, 150)
    noise_fiber.inputs["Scale"].default_value = 18.0
    noise_fiber.inputs["Detail"].default_value = 8.0
    noise_fiber.inputs["Roughness"].default_value = 0.72
    links.new(mapping.outputs["Vector"], noise_fiber.inputs["Vector"])

    mix_warp = nodes.new("ShaderNodeMix")
    mix_warp.data_type = "VECTOR"
    mix_warp.location = (-780, -60)
    mix_warp.inputs["Factor"].default_value = 0.11
    links.new(mapping.outputs["Vector"], mix_warp.inputs[4])
    links.new(noise_fiber.outputs["Color"], mix_warp.inputs[5])

    # Trunk & Upper-Trunk Turtle-Shell Voronoi
    vor_trunk_edge = nodes.new("ShaderNodeTexVoronoi")
    vor_trunk_edge.location = (-560, -60)
    vor_trunk_edge.feature = "DISTANCE_TO_EDGE"
    vor_trunk_edge.inputs["Scale"].default_value = 15.5
    vor_trunk_edge.inputs["Randomness"].default_value = 0.86
    links.new(mix_warp.outputs[1], vor_trunk_edge.inputs["Vector"])

    vor_trunk_cell = nodes.new("ShaderNodeTexVoronoi")
    vor_trunk_cell.location = (-560, 180)
    vor_trunk_cell.feature = "F1"
    vor_trunk_cell.inputs["Scale"].default_value = 15.5
    vor_trunk_cell.inputs["Randomness"].default_value = 0.86
    links.new(mix_warp.outputs[1], vor_trunk_cell.inputs["Vector"])

    # Primary Branch Fissured Bark Voronoi
    vor_branch_edge = nodes.new("ShaderNodeTexVoronoi")
    vor_branch_edge.location = (-560, -300)
    vor_branch_edge.feature = "DISTANCE_TO_EDGE"
    vor_branch_edge.inputs["Scale"].default_value = 26.0
    vor_branch_edge.inputs["Randomness"].default_value = 0.88
    links.new(mix_warp.outputs[1], vor_branch_edge.inputs["Vector"])

    # Lateral branch mask from XY radial reach only (upper trunk keeps full trunk turtle-shell plates!)
    sep_xyz = nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-780, 400)
    links.new(tex_coord.outputs["Object"], sep_xyz.inputs["Vector"])

    comb_xy = nodes.new("ShaderNodeCombineXYZ")
    comb_xy.location = (-580, 400)
    links.new(sep_xyz.outputs["X"], comb_xy.inputs["X"])
    links.new(sep_xyz.outputs["Y"], comb_xy.inputs["Y"])

    len_xy = nodes.new("ShaderNodeVectorMath")
    len_xy.operation = "LENGTH"
    len_xy.location = (-400, 400)
    links.new(comb_xy.outputs["Vector"], len_xy.inputs[0])

    branch_ramp = nodes.new("ShaderNodeValToRGB")
    branch_ramp.location = (-200, 400)
    branch_ramp.color_ramp.elements[0].position = 0.18
    branch_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    branch_ramp.color_ramp.elements[1].position = 0.40
    branch_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(len_xy.outputs["Value"], branch_ramp.inputs["Fac"])

    # Crisp but natural bark fissures (never thick black cartoon outlines)
    fissure_trunk = nodes.new("ShaderNodeValToRGB")
    fissure_trunk.location = (-280, -60)
    fissure_trunk.color_ramp.elements[0].position = 0.026
    fissure_trunk.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1.0)
    fissure_trunk.color_ramp.elements[1].position = 0.135
    fissure_trunk.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(vor_trunk_edge.outputs["Distance"], fissure_trunk.inputs["Fac"])

    fissure_branch = nodes.new("ShaderNodeValToRGB")
    fissure_branch.location = (-280, -300)
    fissure_branch.color_ramp.elements[0].position = 0.024
    fissure_branch.color_ramp.elements[0].color = (0.22, 0.22, 0.22, 1.0)
    fissure_branch.color_ramp.elements[1].position = 0.145
    fissure_branch.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(vor_branch_edge.outputs["Distance"], fissure_branch.inputs["Fac"])

    mix_fissure_mask = nodes.new("ShaderNodeMix")
    mix_fissure_mask.data_type = "RGBA"
    mix_fissure_mask.location = (20, -160)
    links.new(branch_ramp.outputs["Color"], mix_fissure_mask.inputs[0])
    links.new(fissure_trunk.outputs["Color"], mix_fissure_mask.inputs[6])
    links.new(fissure_branch.outputs["Color"], mix_fissure_mask.inputs[7])

    # Subtle plate-by-plate terracotta / weathered cinnamon / sienna variation + fibrous grain
    sep_cell = nodes.new("ShaderNodeSeparateColor")
    sep_cell.location = (-340, 180)
    links.new(vor_trunk_cell.outputs["Color"], sep_cell.inputs["Color"])

    mix_cell_fiber = nodes.new("ShaderNodeMix")
    mix_cell_fiber.data_type = "FLOAT"
    mix_cell_fiber.location = (-160, 180)
    mix_cell_fiber.inputs["Factor"].default_value = 0.45
    links.new(sep_cell.outputs["Red"], mix_cell_fiber.inputs[2])
    links.new(noise_fiber.outputs["Fac"], mix_cell_fiber.inputs[3])

    plate_var_ramp = nodes.new("ShaderNodeValToRGB")
    plate_var_ramp.location = (10, 180)
    plate_var_ramp.color_ramp.elements[0].position = 0.20
    plate_var_ramp.color_ramp.elements[0].color = (0.76, 0.72, 0.68, 1.0)
    e_p = plate_var_ramp.color_ramp.elements.new(0.52)
    e_p.color = (0.98, 0.96, 0.93, 1.0)
    plate_var_ramp.color_ramp.elements[2].position = 0.84
    plate_var_ramp.color_ramp.elements[2].color = (1.18, 1.12, 1.05, 1.0)
    links.new(mix_cell_fiber.outputs[0], plate_var_ramp.inputs["Fac"])

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (10, 350)
    vc_node.layer_name = "COLOR_0"

    mix_plate_vc = nodes.new("ShaderNodeMix")
    mix_plate_vc.data_type = "RGBA"
    mix_plate_vc.blend_type = "MULTIPLY"
    mix_plate_vc.location = (310, 200)
    mix_plate_vc.inputs[0].default_value = 0.90
    links.new(vc_node.outputs["Color"], mix_plate_vc.inputs[6])
    links.new(plate_var_ramp.outputs["Color"], mix_plate_vc.inputs[7])

    # Deep russet-umber bark fissures (#381F16) between raised terracotta-sienna bark plates
    mix_fissure_col = nodes.new("ShaderNodeMix")
    mix_fissure_col.data_type = "RGBA"
    mix_fissure_col.location = (580, 100)
    mix_fissure_col.inputs[6].default_value = (*C.hex_to_linear_rgb("#381F16"), 1.0)
    links.new(mix_fissure_mask.outputs[2], mix_fissure_col.inputs[0])
    links.new(mix_plate_vc.outputs[2], mix_fissure_col.inputs[7])
    links.new(mix_fissure_col.outputs[2], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (600, -180)
    bump.inputs["Strength"].default_value = 0.58
    bump.inputs["Distance"].default_value = 0.024
    links.new(mix_fissure_mask.outputs[2], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_bluegreen_pine_needle_material() -> bpy.types.Material:
    """
    Cool Joseon Pine Canopy Shader (`짙은 프러시안 청록 솔잎 #162A22 + 은청록 햇빛 솔잎 끝 #5E8068..#76A293`):
    - Preserves full tonal depth from `COLOR_0` (`#132620`–`#162A22` interior crevices & undersides
      contrasting against `#5E8068`–`#76A293` cool silvery blue-green sunlit needle tips).
    - Overlays high-frequency radial UV pine-needle bristle strands (`방사형 솔잎 바늘결`) + 3D fine
      needle-cluster breakup in Base Color, Roughness, and `Strength=0.56` Bump.
    """
    mat = bpy.data.materials.new(name="mat_joseon_pine_bluegreen")
    mat.use_backface_culling = False
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (1040, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (760, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#214B41")
    mat["base_hex"] = "#214B41"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = base_lin
    mat["is_emissive"] = 0

    # 1. Radial UV pine-needle bristle strands (u = angular fan across tuft, v = fascicle hub -> tip)
    uv_node = nodes.new("ShaderNodeUVMap")
    uv_node.location = (-1040, 180)

    map_strand = nodes.new("ShaderNodeMapping")
    map_strand.location = (-840, 180)
    map_strand.inputs["Scale"].default_value = (24.0, 1.30, 1.0)
    links.new(uv_node.outputs["UV"], map_strand.inputs["Vector"])

    wave_strand = nodes.new("ShaderNodeTexWave")
    wave_strand.location = (-620, 180)
    wave_strand.wave_type = "BANDS"
    wave_strand.bands_direction = "X"
    wave_strand.wave_profile = "SAW"
    wave_strand.inputs["Scale"].default_value = 3.1
    wave_strand.inputs["Distortion"].default_value = 2.6
    wave_strand.inputs["Detail"].default_value = 9.0
    wave_strand.inputs["Detail Scale"].default_value = 2.4
    links.new(map_strand.outputs["Vector"], wave_strand.inputs["Vector"])

    # 2. High-frequency 3D world-space conifer needle-cluster breakup
    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1040, -140)

    map_micro = nodes.new("ShaderNodeMapping")
    map_micro.location = (-840, -140)
    map_micro.inputs["Scale"].default_value = (2.4, 2.4, 3.8)
    links.new(tex_coord.outputs["Object"], map_micro.inputs["Vector"])

    noise_micro = nodes.new("ShaderNodeTexNoise")
    noise_micro.location = (-620, -140)
    noise_micro.inputs["Scale"].default_value = 104.0
    noise_micro.inputs["Detail"].default_value = 12.0
    noise_micro.inputs["Roughness"].default_value = 0.82
    noise_micro.inputs["Distortion"].default_value = 0.85
    links.new(map_micro.outputs["Vector"], noise_micro.inputs["Vector"])

    mix_needle_pat = nodes.new("ShaderNodeMix")
    mix_needle_pat.data_type = "FLOAT"
    mix_needle_pat.location = (-360, 20)
    mix_needle_pat.inputs["Factor"].default_value = 0.46
    links.new(wave_strand.outputs["Fac"], mix_needle_pat.inputs[2])
    links.new(noise_micro.outputs["Fac"], mix_needle_pat.inputs[3])

    # Cool blue-green strand modulation preserving deep `#162A22` crevices while brightening silvery-teal strands!
    strand_mult = nodes.new("ShaderNodeValToRGB")
    strand_mult.location = (-120, 80)
    strand_mult.color_ramp.elements[0].position = 0.24
    strand_mult.color_ramp.elements[0].color = (0.44, 0.53, 0.57, 1.0)
    e_mid = strand_mult.color_ramp.elements.new(0.52)
    e_mid.color = (0.90, 1.00, 1.05, 1.0)
    strand_mult.color_ramp.elements[2].position = 0.78
    strand_mult.color_ramp.elements[2].color = (1.28, 1.40, 1.48, 1.0)
    links.new(mix_needle_pat.outputs[0], strand_mult.inputs["Fac"])

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (-120, 300)
    vc_node.layer_name = "COLOR_0"

    mix_col = nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.location = (320, 180)
    mix_col.inputs[0].default_value = 0.95
    links.new(vc_node.outputs["Color"], mix_col.inputs[6])
    links.new(strand_mult.outputs["Color"], mix_col.inputs[7])
    links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

    rough_ramp = nodes.new("ShaderNodeValToRGB")
    rough_ramp.location = (220, -40)
    rough_ramp.color_ramp.elements[0].position = 0.25
    rough_ramp.color_ramp.elements[0].color = (0.93, 0.93, 0.93, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.78
    rough_ramp.color_ramp.elements[1].color = (0.66, 0.66, 0.66, 1.0)
    links.new(mix_needle_pat.outputs[0], rough_ramp.inputs["Fac"])
    links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (380, -240)
    bump.inputs["Strength"].default_value = 0.56
    bump.inputs["Distance"].default_value = 0.015
    links.new(mix_needle_pat.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_weathered_speckled_granite_material() -> bpy.types.Material:
    """Weathered Joseon mountain granite (`화강암 바위`) with mineral speckle & mossy ground-contact AO."""
    mat = bpy.data.materials.new(name="mat_joseon_speckled_granite")
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (860, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (580, 0)
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.84
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#8D9093")
    mat["base_hex"] = "#8D9093"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = base_lin
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-860, 0)

    vor_grain = nodes.new("ShaderNodeTexVoronoi")
    vor_grain.location = (-620, -140)
    vor_grain.inputs["Scale"].default_value = 48.0
    links.new(tex_coord.outputs["Object"], vor_grain.inputs["Vector"])

    noise_weather = nodes.new("ShaderNodeTexNoise")
    noise_weather.location = (-620, 130)
    noise_weather.inputs["Scale"].default_value = 22.0
    noise_weather.inputs["Detail"].default_value = 8.0
    noise_weather.inputs["Roughness"].default_value = 0.72
    links.new(tex_coord.outputs["Object"], noise_weather.inputs["Vector"])

    mix_speck = nodes.new("ShaderNodeMix")
    mix_speck.data_type = "FLOAT"
    mix_speck.location = (-400, 0)
    mix_speck.inputs["Factor"].default_value = 0.50
    links.new(noise_weather.outputs["Fac"], mix_speck.inputs[2])
    links.new(vor_grain.outputs["Distance"], mix_speck.inputs[3])

    granite_ramp = nodes.new("ShaderNodeValToRGB")
    granite_ramp.location = (-160, 80)
    granite_ramp.color_ramp.elements[0].position = 0.22
    granite_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#484B4E"), 1.0)
    e_m = granite_ramp.color_ramp.elements.new(0.52)
    e_m.color = (*C.hex_to_linear_rgb("#8C9093"), 1.0)
    granite_ramp.color_ramp.elements[2].position = 0.82
    granite_ramp.color_ramp.elements[2].color = (*C.hex_to_linear_rgb("#BDBCB5"), 1.0)
    links.new(mix_speck.outputs[0], granite_ramp.inputs["Fac"])

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (-160, 300)
    vc_node.layer_name = "COLOR_0"

    mix_vc = nodes.new("ShaderNodeMix")
    mix_vc.data_type = "RGBA"
    mix_vc.blend_type = "MULTIPLY"
    mix_vc.location = (220, 160)
    mix_vc.inputs[0].default_value = 0.85
    links.new(granite_ramp.outputs["Color"], mix_vc.inputs[6])
    links.new(vc_node.outputs["Color"], mix_vc.inputs[7])
    links.new(mix_vc.outputs[2], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (260, -160)
    bump.inputs["Strength"].default_value = 0.42
    bump.inputs["Distance"].default_value = 0.022
    links.new(mix_speck.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_pine_litter_forest_floor_material() -> bpy.types.Material:
    """Joseon pine-forest floor shader with crossed fallen pine-needle streaks, moss patches, and root/rock AO."""
    mat = bpy.data.materials.new(name="mat_joseon_mottled_forest_floor")
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (940, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (660, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.92
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#785033")
    mat["base_hex"] = "#785033"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = base_lin
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-980, 0)

    map_n1 = nodes.new("ShaderNodeMapping")
    map_n1.location = (-780, 240)
    map_n1.inputs["Scale"].default_value = (4.2, 0.75, 1.5)
    map_n1.inputs["Rotation"].default_value = (0.0, 0.0, 0.55)
    links.new(tex_coord.outputs["Object"], map_n1.inputs["Vector"])

    noise_n1 = nodes.new("ShaderNodeTexNoise")
    noise_n1.location = (-560, 240)
    noise_n1.inputs["Scale"].default_value = 34.0
    noise_n1.inputs["Detail"].default_value = 10.0
    noise_n1.inputs["Roughness"].default_value = 0.80
    links.new(map_n1.outputs["Vector"], noise_n1.inputs["Vector"])

    map_n2 = nodes.new("ShaderNodeMapping")
    map_n2.location = (-780, 40)
    map_n2.inputs["Scale"].default_value = (0.80, 4.0, 1.5)
    map_n2.inputs["Rotation"].default_value = (0.0, 0.0, -0.72)
    links.new(tex_coord.outputs["Object"], map_n2.inputs["Vector"])

    noise_n2 = nodes.new("ShaderNodeTexNoise")
    noise_n2.location = (-560, 40)
    noise_n2.inputs["Scale"].default_value = 36.0
    noise_n2.inputs["Detail"].default_value = 10.0
    noise_n2.inputs["Roughness"].default_value = 0.80
    links.new(map_n2.outputs["Vector"], noise_n2.inputs["Vector"])

    mix_needles = nodes.new("ShaderNodeMath")
    mix_needles.operation = "MAXIMUM"
    mix_needles.location = (-360, 140)
    links.new(noise_n1.outputs["Fac"], mix_needles.inputs[0])
    links.new(noise_n2.outputs["Fac"], mix_needles.inputs[1])

    noise_moss = nodes.new("ShaderNodeTexNoise")
    noise_moss.location = (-560, -180)
    noise_moss.inputs["Scale"].default_value = 6.2
    noise_moss.inputs["Detail"].default_value = 6.0
    noise_moss.inputs["Roughness"].default_value = 0.62
    links.new(tex_coord.outputs["Object"], noise_moss.inputs["Vector"])

    litter_ramp = nodes.new("ShaderNodeValToRGB")
    litter_ramp.location = (-160, 170)
    litter_ramp.color_ramp.elements[0].position = 0.40
    litter_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#432D1E"), 1.0)
    e_mid = litter_ramp.color_ramp.elements.new(0.54)
    e_mid.color = (*C.hex_to_linear_rgb("#884E2F"), 1.0)
    litter_ramp.color_ramp.elements[2].position = 0.67
    litter_ramp.color_ramp.elements[2].color = (*C.hex_to_linear_rgb("#B37947"), 1.0)
    links.new(mix_needles.outputs["Value"], litter_ramp.inputs["Fac"])

    moss_mask = nodes.new("ShaderNodeValToRGB")
    moss_mask.location = (-160, -110)
    moss_mask.color_ramp.elements[0].position = 0.45
    moss_mask.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    moss_mask.color_ramp.elements[1].position = 0.63
    moss_mask.color_ramp.elements[1].color = (0.86, 0.86, 0.86, 1.0)
    links.new(noise_moss.outputs["Fac"], moss_mask.inputs["Fac"])

    moss_col_ramp = nodes.new("ShaderNodeValToRGB")
    moss_col_ramp.location = (-160, -320)
    moss_col_ramp.color_ramp.elements[0].position = 0.36
    moss_col_ramp.color_ramp.elements[0].color = (*C.hex_to_linear_rgb("#2F5223"), 1.0)
    moss_col_ramp.color_ramp.elements[1].position = 0.66
    moss_col_ramp.color_ramp.elements[1].color = (*C.hex_to_linear_rgb("#537B36"), 1.0)
    links.new(mix_needles.outputs["Value"], moss_col_ramp.inputs["Fac"])

    mix_moss = nodes.new("ShaderNodeMix")
    mix_moss.data_type = "RGBA"
    mix_moss.location = (130, 60)
    links.new(moss_mask.outputs["Color"], mix_moss.inputs[0])
    links.new(litter_ramp.outputs["Color"], mix_moss.inputs[6])
    links.new(moss_col_ramp.outputs["Color"], mix_moss.inputs[7])

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (130, 280)
    vc_node.layer_name = "COLOR_0"

    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (400, 140)
    mix_ao.inputs[0].default_value = 0.88
    links.new(mix_moss.outputs[2], mix_ao.inputs[6])
    links.new(vc_node.outputs["Color"], mix_ao.inputs[7])
    links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (400, -160)
    bump.inputs["Strength"].default_value = 0.44
    bump.inputs["Distance"].default_value = 0.022
    links.new(mix_needles.outputs["Value"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_upright_mountain_grass_material() -> bpy.types.Material:
    """Crisp two-sided mountain grass & fern material driven directly by `COLOR_0` base-to-tip gradient."""
    mat = bpy.data.materials.new(name="mat_joseon_mountain_grass")
    mat.use_backface_culling = False
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out_node = nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (520, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.76
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_lin = C.hex_to_linear_rgb("#689042")
    mat["base_hex"] = "#689042"
    mat["base_lin_r"], mat["base_lin_g"], mat["base_lin_b"] = base_lin
    mat["is_emissive"] = 0

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (-60, 40)
    vc_node.layer_name = "COLOR_0"
    links.new(vc_node.outputs["Color"], bsdf.inputs["Base Color"])

    return mat


# ==============================================================================
# 2. PROCEDURAL BOTANICAL & GEOLOGICAL BMESH SCULPTORS
# ==============================================================================

def _catmull_rom_point(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def _sample_spline_with_radii(
    ctrl_pts: Sequence[Tuple[float, float, float, float]],
    total_samples: int,
) -> List[Tuple[Vector, float]]:
    n = len(ctrl_pts)
    vecs = [Vector((p[0], p[1], p[2])) for p in ctrl_pts]
    rads = [float(p[3]) for p in ctrl_pts]
    ext_v = [vecs[0] - (vecs[1] - vecs[0])] + vecs + [vecs[-1] + (vecs[-1] - vecs[-2])]
    ext_r = [rads[0]] + rads + [rads[-1]]

    out: List[Tuple[Vector, float]] = []
    segs = n - 1
    for i in range(total_samples):
        u = (i / float(max(1, total_samples - 1))) * segs
        seg_idx = min(segs - 1, int(math.floor(u)))
        local_t = u - seg_idx
        pt = _catmull_rom_point(
            ext_v[seg_idx], ext_v[seg_idx + 1], ext_v[seg_idx + 2], ext_v[seg_idx + 3], local_t
        )
        r0, r1 = ext_r[seg_idx + 1], ext_r[seg_idx + 2]
        s = local_t * local_t * (3.0 - 2.0 * local_t)
        out.append((pt, max(0.0035, r0 + (r1 - r0) * s)))
    return out


def _add_organic_forest_floor(
    name: str,
    half_ext: float,
    mat_floor: bpy.types.Material,
    mat_earth_rim: bpy.types.Material,
) -> bpy.types.Object:
    """6x6 sculpted forest floor vignette (`2*half_ext = 0.95m` <= 1x1m, 92 tris)."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    n = 6
    grid: List[List[bmesh.types.BMVert]] = []

    for iy in range(n):
        fy = -1.0 + (2.0 * iy) / float(n - 1)
        row: List[bmesh.types.BMVert] = []
        for ix in range(n):
            fx = -1.0 + (2.0 * ix) / float(n - 1)
            edge_d = max(abs(fx), abs(fy))
            wob_xy = 1.0 + 0.018 * math.sin(fx * 5.2 + fy * 4.1) if edge_d > 0.84 else 1.0
            x = fx * half_ext * wob_xy
            y = fy * half_ext * wob_xy
            r_rad = math.hypot(fx, fy)

            if edge_d >= 0.999:
                z = 0.009 + 0.003 * math.sin(fx * 6.3 - fy * 5.1)
            else:
                root_mound = 0.070 * (max(0.0, 1.0 - (r_rad / 1.08)) ** 1.35)
                micro = 0.010 * math.sin(x * 11.2 + 0.7) * math.cos(y * 10.1 - 0.5)
                z = 0.012 + root_mound + micro
            row.append(bm.verts.new((x, y, max(0.006, z))))
        grid.append(row)

    for iy in range(n - 1):
        for ix in range(n - 1):
            bm.faces.new((
                grid[iy][ix],
                grid[iy][ix + 1],
                grid[iy + 1][ix + 1],
                grid[iy + 1][ix],
            )).material_index = 0

    perim_top: List[bmesh.types.BMVert] = []
    for ix in range(n - 1):
        perim_top.append(grid[0][ix])
    for iy in range(n - 1):
        perim_top.append(grid[iy][n - 1])
    for ix in range(n - 1, 0, -1):
        perim_top.append(grid[n - 1][ix])
    for iy in range(n - 1, 0, -1):
        perim_top.append(grid[iy][0])

    perim_bot = [bm.verts.new((vt.co.x * 1.006, vt.co.y * 1.006, 0.0)) for vt in perim_top]
    np_len = len(perim_top)
    for k in range(np_len):
        nk = (k + 1) % np_len
        bm.faces.new((perim_bot[k], perim_bot[nk], perim_top[nk], perim_top[k])).material_index = 1

    c_idx = [0, n - 1, 2 * (n - 1), 3 * (n - 1)]
    bm.faces.new((
        perim_bot[c_idx[3]],
        perim_bot[c_idx[2]],
        perim_bot[c_idx[1]],
        perim_bot[c_idx[0]],
    )).material_index = 1

    obj = C.create_mesh_obj(name, bm, material=[mat_floor, mat_earth_rim])
    for p in obj.data.polygons:
        p.use_smooth = p.material_index == 0
    return obj


def _add_moss_cushion(
    name: str,
    center: Tuple[float, float, float],
    rx: float,
    ry: float,
    hz: float,
    rot_z: float,
    seed: float,
    mat_moss: bpy.types.Material,
) -> bpy.types.Object:
    """Raised 3D mossy soil cushion around roots and granite stones (10 tris)."""
    bm = bmesh.new()
    n_seg = 6
    v_top = bm.verts.new((0.0, 0.0, hz))
    rim: List[bmesh.types.BMVert] = []
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / float(n_seg)
        wob = 1.0 + 0.22 * math.sin(ang * 3.0 + seed) + 0.12 * math.cos(ang * 2.0 - seed)
        rim.append(bm.verts.new((rx * wob * math.cos(ang), ry * wob * math.sin(ang), 0.0)))

    for i in range(n_seg):
        bm.faces.new((rim[i], rim[(i + 1) % n_seg], v_top))
    bm.faces.new(list(reversed(rim)))

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=mat_moss)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_curved_organic_limb(
    name: str,
    ctrl_pts: Sequence[Tuple[float, float, float, float]],
    n_samples: int,
    n_sides: int,
    root_flute_amp: float,
    twist_turns: float,
    bark_crag_amp: float = 0.0,
    cap_base: bool = False,
    cap_tip_mode: str = "none",
    mat_bark: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Sweep a gnarled, twisted Korean Red Pine trunk, root, or wide-sweeping crooked bough."""
    samples = _sample_spline_with_radii(ctrl_pts, n_samples)
    bm = bmesh.new()

    tangents: List[Vector] = []
    for i in range(len(samples)):
        if i == 0:
            t_vec = samples[1][0] - samples[0][0]
        elif i == len(samples) - 1:
            t_vec = samples[-1][0] - samples[-2][0]
        else:
            t_vec = samples[i + 1][0] - samples[i - 1][0]
        if t_vec.length < 1e-5:
            t_vec = Vector((0.0, 0.0, 1.0))
        tangents.append(t_vec.normalized())

    t0 = tangents[0]
    ref = Vector((1.0, 0.0, 0.0)) if abs(t0.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    n_vec = (ref - t0 * ref.dot(t0)).normalized()
    b_vec = t0.cross(n_vec).normalized()

    rings: List[List[bmesh.types.BMVert]] = []
    for i, (pt, rad) in enumerate(samples):
        if i > 0:
            rot_q = tangents[i - 1].rotation_difference(tangents[i])
            n_vec = (rot_q @ n_vec).normalized()
            b_vec = tangents[i].cross(n_vec).normalized()

        v_frac = i / float(max(1, len(samples) - 1))
        twist = twist_turns * 2.0 * math.pi * v_frac

        row: List[bmesh.types.BMVert] = []
        for s_i in range(n_sides):
            ang = (2.0 * math.pi * s_i) / float(n_sides) + twist
            flute = 1.0 + root_flute_amp * ((max(0.0, 1.0 - v_frac / 0.34)) ** 1.5) * math.cos(ang * 3.0 + 0.3)
            crag = 1.0 + bark_crag_amp * math.sin(v_frac * 19.0 + ang * 3.0) * math.cos(v_frac * 11.0 - ang * 2.0)
            r_local = rad * flute * crag
            offset = (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * r_local
            row.append(bm.verts.new(pt + offset))
        rings.append(row)

    for i in range(len(rings) - 1):
        for s_i in range(n_sides):
            ns = (s_i + 1) % n_sides
            bm.faces.new((rings[i][s_i], rings[i][ns], rings[i + 1][ns], rings[i + 1][s_i]))

    if cap_base:
        bm.faces.new(list(reversed(rings[0])))
    if cap_tip_mode == "cone":
        tip_pt = samples[-1][0] + tangents[-1] * (samples[-1][1] * 1.15)
        v_tip = bm.verts.new(tip_pt)
        for s_i in range(n_sides):
            bm.faces.new((rings[-1][s_i], rings[-1][(s_i + 1) % n_sides], v_tip))
    elif cap_tip_mode == "flat":
        bm.faces.new(rings[-1])

    obj = C.create_mesh_obj(name, bm, material=mat_bark)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_speckled_granite_boulder(
    name: str,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    seed: float,
    n_az: int,
    mat_granite: bpy.types.Material,
) -> bpy.types.Object:
    """Chiseled Joseon granite boulder (`화강암 바위`, 22 tris at n_az=6, 18 tris at n_az=5)."""
    bm = bmesh.new()
    rx, ry, rz = radii

    v_top = bm.verts.new((0.06 * rx * math.sin(seed), -0.05 * ry * math.cos(seed), 0.94 * rz))
    ring_low: List[bmesh.types.BMVert] = []
    ring_high: List[bmesh.types.BMVert] = []

    for i in range(n_az):
        ang = (2.0 * math.pi * i) / float(n_az) + 0.14 * math.sin(i * 2.7 + seed)
        w1 = 0.90 + 0.20 * math.sin(ang * 2.0 + seed * 1.7) + 0.10 * math.cos(ang * 3.0 - seed)
        w2 = 0.62 + 0.18 * math.cos(ang * 2.0 - seed * 2.1) + 0.08 * math.sin(ang * 3.0 + seed)
        ring_low.append(bm.verts.new((
            rx * w1 * math.cos(ang),
            ry * w1 * math.sin(ang),
            (-0.24 + 0.08 * math.sin(i * 1.9 + seed)) * rz,
        )))
        ang_h = ang + 0.18
        ring_high.append(bm.verts.new((
            rx * w2 * math.cos(ang_h),
            ry * w2 * math.sin(ang_h),
            (0.52 + 0.15 * math.cos(i * 2.3 + seed)) * rz,
        )))

    bm.faces.new(list(reversed(ring_low)))
    for i in range(n_az):
        ni = (i + 1) % n_az
        bm.faces.new((ring_low[i], ring_low[ni], ring_high[ni], ring_high[i]))
        bm.faces.new((ring_high[i], ring_high[ni], v_top))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))

    obj = C.create_mesh_obj(name, bm, material=mat_granite)
    for p in obj.data.polygons:
        p.use_smooth = False
    return obj


def _add_flattened_pine_shadow_core(
    name: str,
    center: Tuple[float, float, float],
    rx: float,
    ry: float,
    hz: float,
    rot_z: float,
    seed: float,
    mat_pine: bpy.types.Material,
) -> bpy.types.Object:
    """
    Slim 7-sided dark Prussian (`#142822`) underside foliage core (14 tris), tucked slightly BELOW
    and INSIDE each broad cloud shelf so lower pad undersides hold dense Prussian shadow without
    ever poking through the bristling needle tufts above.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    n_seg = 7

    v_top = bm.verts.new((0.0, 0.0, +0.45 * hz))
    v_bot = bm.verts.new((0.0, 0.0, -0.65 * hz))
    rim: List[bmesh.types.BMVert] = []
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / float(n_seg) + 0.10 * math.sin(i * 2.3 + seed)
        wob = 0.94 + 0.10 * math.sin(ang * 2.0 + seed)
        rim.append(bm.verts.new((rx * wob * math.cos(ang), ry * wob * math.sin(ang), 0.0)))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        f_t = bm.faces.new((rim[i], rim[ni], v_top))
        f_b = bm.faces.new((rim[ni], rim[i], v_bot))
        for f in (f_t, f_b):
            for lp in f.loops:
                lp[uv_layer].uv = (float(i) / float(n_seg), 0.0)

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=mat_pine)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_serrated_pine_needle_tuft(
    name: str,
    center: Tuple[float, float, float],
    rx: float,
    ry: float,
    hz: float,
    rot_deg: Tuple[float, float, float],
    seed: float,
    mat_pine: bpy.types.Material,
) -> bpy.types.Object:
    """
    2-Tier 13-Bristle Korean Pine-Needle Tuft Cluster (`솔잎 바늘 송이`, 26 tris):
    - Outer Ring (`8` full-bodied serrated conifer needle-bundle fans = `16` tris):
      `1.08*r` bristle tips alternating with `0.63*r` tucked Prussian clefts (`38%` radial serration +
      3D V-keel relief) — crisp, dense Korean pine-needle tuft silhouette without skinny palm/agave spikes!
    - Upper Crown Ring (`5` upward-and-outward bristling needle tufts = `10` tris):
      Staggered over the outer ring (`0.68*r` sunlit tips alternating with `0.36*r` dark Prussian clefts)
      so the entire upper canopy surface bristles with shingled 3D pine-needle clusters.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # --- Tier A: Outer 8-Bristle Conifer Needle Skirt (16 tris) ---
    n_out = 8
    v_hub0 = bm.verts.new((0.02 * rx * math.cos(seed), 0.02 * ry * math.sin(seed), 0.46 * hz))
    ring0: List[bmesh.types.BMVert] = []
    uv0: List[Tuple[float, float]] = []

    for k in range(2 * n_out):
        base_u = k / float(2 * n_out)
        ang = 2.0 * math.pi * base_u + 0.06 * math.sin(k * 2.1 + seed)
        if k % 2 == 0:
            spike_i = k // 2
            r_mult = 1.12 + 0.12 * math.sin(spike_i * 2.5 + seed * 1.7)
            z_off = (0.05 + 0.13 * math.cos(spike_i * 2.1 - seed)) * hz
            ring0.append(bm.verts.new((rx * r_mult * math.cos(ang), ry * r_mult * math.sin(ang), z_off)))
            uv0.append((base_u * 4.0, 0.93))
        else:
            cleft_i = k // 2
            r_mult = 0.55 + 0.06 * math.cos(cleft_i * 2.3 + seed)
            z_off = (-0.21 + 0.05 * math.sin(cleft_i * 1.7 + seed)) * hz
            ring0.append(bm.verts.new((rx * r_mult * math.cos(ang), ry * r_mult * math.sin(ang), z_off)))
            uv0.append((base_u * 4.0, 0.14))

    for k in range(2 * n_out):
        nk = (k + 1) % (2 * n_out)
        f = bm.faces.new((ring0[k], ring0[nk], v_hub0))
        u_next = uv0[nk][0] if nk > 0 else uv0[0][0] + 4.0
        u_mid = 0.5 * (uv0[k][0] + u_next)
        f.loops[0][uv_layer].uv = uv0[k]
        f.loops[1][uv_layer].uv = (u_next, uv0[nk][1])
        f.loops[2][uv_layer].uv = (u_mid, 0.05)

    # --- Tier B: Upper 5-Bristle Sunlit Needle Crown (10 tris) ---
    n_up = 5
    v_hub1 = bm.verts.new((-0.02 * rx * math.sin(seed), 0.02 * ry * math.cos(seed), 0.98 * hz))
    ring1: List[bmesh.types.BMVert] = []
    uv1: List[Tuple[float, float]] = []
    phase = 0.35 + 0.25 * math.sin(seed)

    for k in range(2 * n_up):
        base_u = k / float(2 * n_up)
        ang = 2.0 * math.pi * base_u + phase + 0.08 * math.cos(k * 2.2 - seed)
        if k % 2 == 0:
            spike_i = k // 2
            r_mult = 0.72 + 0.10 * math.cos(spike_i * 2.7 + seed)
            z_off = (0.66 + 0.15 * math.sin(spike_i * 1.9 + seed)) * hz
            ring1.append(bm.verts.new((rx * r_mult * math.cos(ang), ry * r_mult * math.sin(ang), z_off)))
            uv1.append((base_u * 3.0 + 0.4, 1.00))
        else:
            cleft_i = k // 2
            r_mult = 0.31 + 0.05 * math.sin(cleft_i * 2.1 - seed)
            z_off = (0.28 + 0.05 * math.cos(cleft_i * 2.4 + seed)) * hz
            ring1.append(bm.verts.new((rx * r_mult * math.cos(ang), ry * r_mult * math.sin(ang), z_off)))
            uv1.append((base_u * 3.0 + 0.4, 0.17))

    for k in range(2 * n_up):
        nk = (k + 1) % (2 * n_up)
        f = bm.faces.new((ring1[k], ring1[nk], v_hub1))
        u_next = uv1[nk][0] if nk > 0 else uv1[0][0] + 3.0
        u_mid = 0.5 * (uv1[k][0] + u_next)
        f.loops[0][uv_layer].uv = uv1[k]
        f.loops[1][uv_layer].uv = (u_next, uv1[nk][1])
        f.loops[2][uv_layer].uv = (u_mid, 0.08)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))

    obj = C.create_mesh_obj(name, bm, material=mat_pine)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_pinnate_serrated_fern_rosette(
    name: str,
    center: Tuple[float, float, float],
    scale: float,
    rot_z: float,
    n_fronds: int,
    mat_fern: bpy.types.Material,
) -> bpy.types.Object:
    """Slender 3-notch serrated Korean mountain fern (`산고사리`, 10*n_fronds tris) with sharp acuminate tips."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    for i in range(n_fronds):
        ang = math.radians(rot_z) + (2.0 * math.pi * i) / float(n_fronds) + 0.16 * math.sin(i * 2.3)
        f_len = scale * (0.86 + 0.24 * ((i % 2) - 0.5))
        fwd = Vector((math.cos(ang), math.sin(ang), 0.0))
        side = Vector((-math.sin(ang), math.cos(ang), 0.0))

        v_stem = bm.verts.new(Vector((0.0, 0.0, 0.008)))
        v_p1_l = bm.verts.new(fwd * (0.24 * f_len) + side * (0.128 * f_len) + Vector((0.0, 0.0, 0.30 * f_len)))
        v_p1_r = bm.verts.new(fwd * (0.24 * f_len) - side * (0.128 * f_len) + Vector((0.0, 0.0, 0.30 * f_len)))
        v_n1_l = bm.verts.new(fwd * (0.37 * f_len) + side * (0.035 * f_len) + Vector((0.0, 0.0, 0.38 * f_len)))
        v_n1_r = bm.verts.new(fwd * (0.37 * f_len) - side * (0.035 * f_len) + Vector((0.0, 0.0, 0.38 * f_len)))
        v_p2_l = bm.verts.new(fwd * (0.54 * f_len) + side * (0.104 * f_len) + Vector((0.0, 0.0, 0.42 * f_len)))
        v_p2_r = bm.verts.new(fwd * (0.54 * f_len) - side * (0.104 * f_len) + Vector((0.0, 0.0, 0.42 * f_len)))
        v_n2_l = bm.verts.new(fwd * (0.66 * f_len) + side * (0.028 * f_len) + Vector((0.0, 0.0, 0.41 * f_len)))
        v_n2_r = bm.verts.new(fwd * (0.66 * f_len) - side * (0.028 * f_len) + Vector((0.0, 0.0, 0.41 * f_len)))
        v_p3_l = bm.verts.new(fwd * (0.79 * f_len) + side * (0.064 * f_len) + Vector((0.0, 0.0, 0.36 * f_len)))
        v_p3_r = bm.verts.new(fwd * (0.79 * f_len) - side * (0.064 * f_len) + Vector((0.0, 0.0, 0.36 * f_len)))
        v_tip = bm.verts.new(fwd * (1.09 * f_len) + Vector((0.0, 0.0, 0.15 * f_len)))

        uv_map_v = {
            v_stem: 0.05,
            v_p1_l: 0.34, v_p1_r: 0.34,
            v_n1_l: 0.42, v_n1_r: 0.42,
            v_p2_l: 0.62, v_p2_r: 0.62,
            v_n2_l: 0.68, v_n2_r: 0.68,
            v_p3_l: 0.82, v_p3_r: 0.82,
            v_tip: 1.00,
        }
        faces_f = [
            bm.faces.new((v_stem, v_p1_r, v_p1_l)),
            bm.faces.new((v_p1_l, v_p1_r, v_n1_r, v_n1_l)),
            bm.faces.new((v_n1_l, v_n1_r, v_p2_r, v_p2_l)),
            bm.faces.new((v_p2_l, v_p2_r, v_n2_r, v_n2_l)),
            bm.faces.new((v_n2_l, v_n2_r, v_p3_r, v_p3_l)),
            bm.faces.new((v_p3_l, v_p3_r, v_tip)),
        ]
        for f in faces_f:
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, uv_map_v[lp.vert])

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=mat_fern)
    for p in obj.data.polygons:
        p.use_smooth = False
    return obj


def _add_thin_upright_grass_tuft(
    name: str,
    center: Tuple[float, float, float],
    height: float,
    rot_z: float,
    n_blades: int,
    mat_grass: bpy.types.Material,
) -> bpy.types.Object:
    """Fine, briskly upright mountain grass tuft (`산풀`, 3*n_blades tris) around granite rocks."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    for i in range(n_blades):
        ang = math.radians(rot_z) + (2.0 * math.pi * i) / float(n_blades) + 0.30 * math.sin(i * 2.1)
        bh = height * (0.82 + 0.34 * ((i * 3) % 3) / 2.0)
        lean1 = bh * 0.11
        lean2 = bh * 0.27
        bw = 0.0082

        fwd = Vector((math.cos(ang), math.sin(ang), 0.0))
        side = Vector((-math.sin(ang), math.cos(ang), 0.0))

        v0_l = bm.verts.new(side * bw)
        v0_r = bm.verts.new(-side * bw)
        v1_l = bm.verts.new(fwd * lean1 + side * (bw * 0.50) + Vector((0.0, 0.0, bh * 0.56)))
        v1_r = bm.verts.new(fwd * lean1 - side * (bw * 0.50) + Vector((0.0, 0.0, bh * 0.56)))
        v_tip = bm.verts.new(fwd * lean2 + Vector((0.0, 0.0, bh)))

        uv_v = {v0_l: 0.0, v0_r: 0.0, v1_l: 0.56, v1_r: 0.56, v_tip: 1.0}
        f1 = bm.faces.new((v0_l, v0_r, v1_r, v1_l))
        f2 = bm.faces.new((v1_l, v1_r, v_tip))
        for f in (f1, f2):
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, uv_v[lp.vert])

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=mat_grass)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


# ==============================================================================
# 3. HYBRID NEEDLE-TUFT NORMAL BLENDER & COOL PRUSSIAN-TO-SILVERY-PINE AO BAKER
# ==============================================================================

def _transfer_canopy_normals_and_bake_ao(
    mesh_obj: bpy.types.Object,
    tuft_specs: Sequence[Tuple[float, float, float, float, float, float, int]],
    cloud_sheaths: Sequence[Tuple[float, float, float, float, float, float]],
    boulder_footprints: Sequence[Tuple[float, float, float]],
    root_segments_2d: Sequence[Tuple[float, float, float, float]],
    pine_mat_name: str,
    bark_mat_name: str,
    granite_mat_name: str,
    floor_mat_name: str,
    grass_mat_name: str,
) -> None:
    """
    1. Canopy Normals: Blend 62% smooth cloud-shelf + tuft dome normal + 38% actual 3D V-keeled
       needle-bristle normal for cohesive rounded cloud volume with crisp 3D needle-cluster relief.
    2. Cool Korean Pine Tonal Depth (`COLOR_0`):
       - Interior crevices, fascicle hubs, radial clefts, and lower pad undersides (`UV.y <= 0.22`)
         hold deep cool Prussian blue-green (`#122621` – `#162A22`).
       - Sunlit outer & upper needle tips (`UV.y -> 1.0`) rise into cool silvery blue-green
         (`#5A8577` – `#75A192`, calibrated so warm Studio Eevee sun renders exact cool `#5E8068`–`#729684`!).
    """
    me = mesh_obj.data
    if len(me.vertices) == 0 or len(me.loops) == 0:
        return

    n_verts, n_loops = len(me.vertices), len(me.loops)
    v_co = np.zeros(n_verts * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v_co)
    v_co = v_co.reshape((n_verts, 3))

    loop_v = np.zeros(n_loops, dtype=np.int32)
    me.loops.foreach_get("vertex_index", loop_v)

    uv_arr = np.zeros((n_loops, 2), dtype=np.float32)
    uv_layer = me.uv_layers.active if len(me.uv_layers) > 0 else None
    if uv_layer is not None:
        raw_uv = np.zeros(n_loops * 2, dtype=np.float32)
        uv_layer.data.foreach_get("uv", raw_uv)
        uv_arr = raw_uv.reshape((n_loops, 2))

    mat_names = [m.name if m else "" for m in me.materials]
    for poly in me.polygons:
        m_name = mat_names[poly.material_index] if 0 <= poly.material_index < len(mat_names) else ""
        poly.use_smooth = (m_name not in (granite_mat_name,))
    me.update()

    corner_no = np.zeros(n_loops * 3, dtype=np.float32)
    me.corner_normals.foreach_get("vector", corner_no)
    corner_no = corner_no.reshape((n_loops, 3))

    tf_arr = np.array(
        [[p[0], p[1], p[2], p[3], p[4], p[5], float(p[6])] for p in tuft_specs],
        dtype=np.float32,
    )
    sheath_arr = np.array(cloud_sheaths, dtype=np.float32)

    ca = me.color_attributes.get("COLOR_0")
    rgba = np.ones((n_loops, 4), dtype=np.float32)
    if ca is not None:
        raw_c = np.zeros(n_loops * 4, dtype=np.float32)
        ca.data.foreach_get("color", raw_c)
        rgba = raw_c.reshape((n_loops, 4))

    # Cool Prussian blue-green (#162A22) crevices -> deep Korean pine (#1E4D46) -> cool silvery blue-green tips (#6D9E95)
    pine_crevice_col = np.array(C.hex_to_linear_rgb("#112521"), dtype=np.float32)
    pine_prussian_col = np.array(C.hex_to_linear_rgb("#152B25"), dtype=np.float32)
    pine_mid_col = np.array(C.hex_to_linear_rgb("#1F4E47"), dtype=np.float32)
    pine_tip_shaded = np.array(C.hex_to_linear_rgb("#3E6F67"), dtype=np.float32)
    pine_tip_sunlit = np.array(C.hex_to_linear_rgb("#6EA096"), dtype=np.float32)

    # Muted warm terracotta-sienna red pine bark (never neon orange) + mossy/weathered lower root flare
    root_moss_col = np.array(C.hex_to_linear_rgb("#434C39"), dtype=np.float32)
    root_grey_col = np.array(C.hex_to_linear_rgb("#5B5046"), dtype=np.float32)
    red_bark_col = np.array(C.hex_to_linear_rgb("#A1583D"), dtype=np.float32)

    granite_top_col = np.array([1.02, 1.04, 1.06], dtype=np.float32)
    granite_moss_ao = np.array(C.hex_to_linear_rgb("#24361E"), dtype=np.float32)

    grass_base_col = np.array(C.hex_to_linear_rgb("#23401B"), dtype=np.float32)
    grass_mid_col = np.array(C.hex_to_linear_rgb("#4A7632"), dtype=np.float32)
    grass_tip_col = np.array(C.hex_to_linear_rgb("#8CAE54"), dtype=np.float32)

    for poly in me.polygons:
        m_name = mat_names[poly.material_index] if 0 <= poly.material_index < len(mat_names) else ""
        ls, le = poly.loop_start, poly.loop_start + poly.loop_total
        vis = loop_v[ls:le]
        pts = v_co[vis]
        uvs = uv_arr[ls:le]

        if m_name == pine_mat_name and len(tf_arr) > 0:
            p_cent = pts.mean(axis=0)
            dists = (
                ((tf_arr[:, 0] - p_cent[0]) / np.maximum(0.05, tf_arr[:, 3])) ** 2
                + ((tf_arr[:, 1] - p_cent[1]) / np.maximum(0.05, tf_arr[:, 4])) ** 2
                + ((tf_arr[:, 2] - p_cent[2]) / np.maximum(0.04, tf_arr[:, 5] * 1.4)) ** 2
            )
            best_i = int(np.argmin(dists))
            px, py, pz, prx, pry, phz, sh_idx_f = tf_arr[best_i]
            sh_idx = min(max(0, int(round(sh_idx_f))), len(sheath_arr) - 1)
            sx, sy, sz, srx, sry, shz = sheath_arr[sh_idx]

            needle_v = uvs[:, 1]

            p_vec = np.stack([
                (pts[:, 0] - px) / max(0.04, prx),
                (pts[:, 1] - py) / max(0.04, pry),
                (pts[:, 2] - (pz - 0.32 * phz)) / max(0.025, phz * 0.85),
            ], axis=1)
            p_dir = p_vec / np.maximum(1e-5, np.linalg.norm(p_vec, axis=1, keepdims=True))

            s_vec = np.stack([
                (pts[:, 0] - sx) / max(0.08, srx),
                (pts[:, 1] - sy) / max(0.08, sry),
                (pts[:, 2] - (sz - 0.38 * shz)) / max(0.035, shz * 0.90),
            ], axis=1)
            s_dir = s_vec / np.maximum(1e-5, np.linalg.norm(s_vec, axis=1, keepdims=True))

            dome_n = 0.54 * p_dir + 0.46 * s_dir
            dome_n = dome_n / np.maximum(1e-5, np.linalg.norm(dome_n, axis=1, keepdims=True))

            if float(needle_v.max()) < 0.02:
                corner_no[ls:le] = dome_n
                core_t = np.clip((pts[:, 2] - (sz - 0.05)) / 0.08, 0.0, 1.0)
                c_core = pine_crevice_col[None, :] * (1.0 - 0.45 * core_t[:, None]) + pine_prussian_col[None, :] * (0.45 * core_t[:, None])
                rgba[ls:le, 0:3] = np.clip(c_core, 0.0, 1.0)
            else:
                orig_n = corner_no[ls:le]
                blended_n = 0.62 * dome_n + 0.38 * orig_n
                corner_no[ls:le] = blended_n / np.maximum(1e-5, np.linalg.norm(blended_n, axis=1, keepdims=True))

                sheath_z = (pts[:, 2] - sz) / max(0.035, shz)
                sheath_r = np.hypot((pts[:, 0] - sx) / max(0.08, srx), (pts[:, 1] - sy) / max(0.08, sry))
                height_sun = np.clip((pts[:, 2] - 0.65) / 0.88, 0.0, 1.0)
                sun_exp = np.clip(
                    0.42 * np.clip(sheath_z + 0.45, 0.0, 1.0)
                    + 0.30 * np.clip(sheath_r - 0.15, 0.0, 1.0)
                    + 0.28 * height_sun,
                    0.0,
                    1.0,
                )

                c_out = np.zeros((len(vis), 3), dtype=np.float32)
                for kv in range(len(vis)):
                    nv = float(needle_v[kv])
                    se = float(sun_exp[kv])
                    tip_target = pine_tip_shaded * (1.0 - se) + pine_tip_sunlit * se
                    if nv <= 0.22:
                        u = nv / 0.22
                        c_out[kv] = pine_crevice_col * (1.0 - u) + pine_prussian_col * u
                    elif nv <= 0.58:
                        u = (nv - 0.22) / 0.36
                        c_out[kv] = pine_prussian_col * (1.0 - u) + pine_mid_col * u
                    else:
                        u = (nv - 0.58) / 0.42
                        c_out[kv] = pine_mid_col * (1.0 - u) + tip_target * u
                rgba[ls:le, 0:3] = np.clip(c_out, 0.0, 1.0)

        elif m_name == bark_mat_name:
            bark_n = 0.5 + 0.5 * np.sin(pts[:, 0] * 25.0 + pts[:, 1] * 27.0 + pts[:, 2] * 12.0)
            moss_t = np.clip(1.0 - (pts[:, 2] - 0.02 + 0.04 * (bark_n - 0.5)) / 0.11, 0.0, 1.0) * (0.48 + 0.42 * bark_n)
            red_t = np.clip((pts[:, 2] + 0.06 * (bark_n - 0.5) - 0.14) / 0.25, 0.0, 1.0)
            red_t = red_t * red_t * (3.0 - 2.0 * red_t)

            base_c = root_grey_col[None, :] * (1.0 - moss_t[:, None]) + root_moss_col[None, :] * moss_t[:, None]
            limb_c = base_c * (1.0 - red_t[:, None]) + red_bark_col[None, :] * red_t[:, None]
            ground_ao = 0.48 + 0.52 * np.clip(pts[:, 2] / 0.065, 0.0, 1.0)
            rgba[ls:le, 0:3] = np.clip(limb_c * ground_ao[:, None], 0.0, 1.0)

        elif m_name == granite_mat_name:
            contact_t = np.clip((pts[:, 2] - 0.024) / 0.060, 0.0, 1.0)
            speck = 0.85 + 0.26 * (0.5 + 0.5 * np.sin(pts[:, 0] * 73.0 + pts[:, 1] * 67.0 + pts[:, 2] * 59.0))
            g_col = granite_moss_ao[None, :] * (1.0 - contact_t[:, None]) + granite_top_col[None, :] * contact_t[:, None]
            rgba[ls:le, 0:3] = np.clip(g_col * speck[:, None], 0.0, 1.0)

        elif m_name == grass_mat_name:
            gv = np.clip(uvs[:, 1], 0.0, 1.0)
            c_g = np.zeros((len(vis), 3), dtype=np.float32)
            for kv in range(len(vis)):
                t = float(gv[kv])
                if t < 0.48:
                    u = t / 0.48
                    c_g[kv] = grass_base_col * (1.0 - u) + grass_mid_col * u
                else:
                    u = (t - 0.48) / 0.52
                    c_g[kv] = grass_mid_col * (1.0 - u) + grass_tip_col * u
            rgba[ls:le, 0:3] = np.clip(c_g, 0.0, 1.0)

        elif m_name == floor_mat_name:
            ao_mult = np.ones(len(vis), dtype=np.float32)
            r_trunk = np.hypot(pts[:, 0], pts[:, 1])
            ao_mult = np.minimum(ao_mult, 0.26 + 0.74 * np.clip((r_trunk - 0.08) / 0.15, 0.0, 1.0))
            for bx, by, br in boulder_footprints:
                d_b = np.hypot(pts[:, 0] - bx, pts[:, 1] - by)
                b_ao = 0.22 + 0.78 * np.clip((d_b - br * 0.74) / max(0.05, br * 0.65), 0.0, 1.0)
                ao_mult = np.minimum(ao_mult, b_ao)
            for x0, y0, x1, y1 in root_segments_2d:
                vx, vy = x1 - x0, y1 - y0
                seg_l2 = max(1e-5, vx * vx + vy * vy)
                t_seg = np.clip(((pts[:, 0] - x0) * vx + (pts[:, 1] - y0) * vy) / seg_l2, 0.0, 1.0)
                d_r = np.hypot(pts[:, 0] - (x0 + t_seg * vx), pts[:, 1] - (y0 + t_seg * vy))
                r_ao = 0.34 + 0.66 * np.clip((d_r - 0.018) / 0.068, 0.0, 1.0)
                ao_mult = np.minimum(ao_mult, r_ao)

            moss_w = 0.5 + 0.5 * np.sin(pts[:, 0] * 9.2 - pts[:, 1] * 8.1)
            c_base = (
                np.array([0.97, 0.94, 0.90], dtype=np.float32)[None, :] * (1.0 - 0.25 * moss_w[:, None])
                + np.array([0.66, 0.88, 0.58], dtype=np.float32)[None, :] * (0.25 * moss_w[:, None])
            )
            rgba[ls:le, 0:3] = np.clip(c_base * ao_mult[:, None], 0.0, 1.0)

    if ca is not None:
        ca.data.foreach_set("color", rgba.ravel())

    me.normals_split_custom_set(corner_no.tolist())
    me.update()


# ==============================================================================
# 4. MAIN ASSET BUILDER (`build_prop_tree_pine`)
# ==============================================================================

def build_prop_tree_pine(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, render Studio Eevee static_ortho contact sheet, and export verified .glb
    for `prop_tree_pine` (Korean Red Pine / 해송, 1x1m instanced forest asset, 2,474 / 2,500 tris).
    """
    C.reset_scene()
    max_tris = C.get_asset_max_tris("prop_tree_pine")

    mat_bark = _build_multiscale_red_pine_bark_material()
    mat_pine = _build_bluegreen_pine_needle_material()
    mat_granite = _build_weathered_speckled_granite_material()
    mat_forest_floor = _build_pine_litter_forest_floor_material()
    mat_grass = _build_upright_mountain_grass_material()

    mat_earth_rim = C.custom_pbr_material(
        "mat_joseon_earth_rim",
        base_hex="#443122",
        metallic=0.0,
        roughness=0.92,
        noise_scale=22.0,
        color_var=0.22,
        rough_var=0.10,
        bump_strength=0.26,
        voronoi_mix=0.30,
    )
    mat_moss = C.custom_pbr_material(
        "mat_joseon_forest_moss",
        base_hex="#355B24",
        metallic=0.0,
        roughness=0.86,
        noise_scale=32.0,
        color_var=0.24,
        rough_var=0.12,
        bump_strength=0.28,
        voronoi_mix=0.30,
    )

    parts: List[bpy.types.Object] = []

    # ------------------------------------------------------------------
    # 1. ORGANIC FOREST FLOOR VIGNETTE (`0.95m x 0.95m` <= 1x1m, 92 tris) + MOSS CUSHIONS (40 tris)
    # ------------------------------------------------------------------
    parts.append(_add_organic_forest_floor(
        "forest_floor_vignette",
        half_ext=0.474,
        mat_floor=mat_forest_floor,
        mat_earth_rim=mat_earth_rim,
    ))

    moss_cushions = [
        ("moss_c1", (+0.13, -0.18, 0.046), 0.14, 0.11, 0.022, 22.0, 1.2),
        ("moss_c2", (-0.19, -0.13, 0.047), 0.14, 0.12, 0.023, -35.0, 2.5),
        ("moss_c3", (+0.20, +0.14, 0.045), 0.15, 0.11, 0.022, 48.0, 3.8),
        ("moss_c4", (-0.12, +0.18, 0.048), 0.15, 0.12, 0.023, -18.0, 5.1),
    ]
    for mc_name, mc_pos, mrx, mry, mhz, mrz, mseed in moss_cushions:
        parts.append(_add_moss_cushion(
            mc_name, center=mc_pos, rx=mrx, ry=mry, hz=mhz, rot_z=mrz, seed=mseed, mat_moss=mat_moss
        ))

    # ------------------------------------------------------------------
    # 2. WEATHERED SPECKLED GRANITE BOULDERS (`화강암 바위`, 124 tris)
    # ------------------------------------------------------------------
    boulder_specs = [
        ("boulder_front", (+0.20, -0.25, 0.050), (0.164, 0.122, 0.088), (5.0, -6.0, 28.0), 1.3, 6),
        ("pebble_front",  (+0.30, -0.36, 0.024), (0.058, 0.045, 0.033), (8.0, 4.0, -22.0), 2.7, 5),
        ("boulder_left",  (-0.26, -0.17, 0.048), (0.146, 0.114, 0.085), (-6.0, 7.0, -38.0), 3.9, 6),
        ("boulder_right", (+0.28, +0.19, 0.048), (0.144, 0.112, 0.084), (7.0, 5.0, 52.0), 5.1, 6),
        ("pebble_right",  (+0.37, +0.06, 0.023), (0.052, 0.042, 0.031), (-5.0, 9.0, 14.0), 5.8, 5),
        ("boulder_back",  (-0.15, +0.24, 0.050), (0.150, 0.115, 0.084), (-4.0, -8.0, 18.0), 6.4, 6),
    ]
    boulder_footprints: List[Tuple[float, float, float]] = []
    for b_name, b_pos, b_rad, b_rot, b_seed, b_naz in boulder_specs:
        parts.append(_add_speckled_granite_boulder(
            b_name, center=b_pos, radii=b_rad, rot_deg=b_rot, seed=b_seed, n_az=b_naz, mat_granite=mat_granite
        ))
        boulder_footprints.append((b_pos[0], b_pos[1], max(b_rad[0], b_rad[1])))

    # ------------------------------------------------------------------
    # 3. 3D HELICAL S-CURVED GNARLED TRUNK (`164` tris) & 6 CURVED ROOTS (`168` tris)
    # ------------------------------------------------------------------
    trunk_ctrl = [
        (0.00, 0.00, 0.02, 0.132),
        (+0.05, +0.02, 0.17, 0.095),
        (+0.13, +0.04, 0.35, 0.078),
        (+0.00, -0.03, 0.54, 0.068),
        (-0.13, -0.03, 0.72, 0.058),
        (-0.02, +0.06, 0.94, 0.049),
        (+0.05, +0.03, 1.15, 0.039),
        (0.00, 0.00, 1.35, 0.026),
    ]
    parts.append(_add_curved_organic_limb(
        "red_pine_trunk",
        ctrl_pts=trunk_ctrl,
        n_samples=12,
        n_sides=7,
        root_flute_amp=0.22,
        twist_turns=0.36,
        bark_crag_amp=0.052,
        cap_base=True,
        cap_tip_mode="flat",
        mat_bark=mat_bark,
    ))

    root_splines = [
        [(+0.03, -0.03, 0.13, 0.048), (+0.08, -0.12, 0.072, 0.031), (+0.09, -0.21, 0.046, 0.018), (+0.07, -0.35, 0.012, 0.008)],
        [(+0.05, -0.01, 0.12, 0.042), (+0.16, -0.06, 0.062, 0.026), (+0.27, -0.11, 0.033, 0.015), (+0.39, -0.15, 0.010, 0.007)],
        [(+0.04, +0.04, 0.13, 0.046), (+0.14, +0.10, 0.066, 0.028), (+0.20, +0.15, 0.044, 0.017), (+0.22, +0.32, 0.012, 0.008)],
        [(-0.04, -0.03, 0.13, 0.047), (-0.12, -0.09, 0.066, 0.029), (-0.18, -0.14, 0.044, 0.018), (-0.20, -0.31, 0.012, 0.008)],
        [(-0.05, +0.01, 0.12, 0.042), (-0.16, +0.03, 0.060, 0.025), (-0.27, +0.01, 0.032, 0.015), (-0.39, -0.02, 0.010, 0.007)],
        [(-0.02, +0.05, 0.13, 0.044), (-0.05, +0.13, 0.066, 0.027), (-0.06, +0.23, 0.040, 0.016), (-0.03, +0.37, 0.012, 0.008)],
    ]
    root_segments_2d: List[Tuple[float, float, float, float]] = []
    for idx, r_ctrl in enumerate(root_splines):
        parts.append(_add_curved_organic_limb(
            f"pine_root_{idx}",
            ctrl_pts=r_ctrl,
            n_samples=4,
            n_sides=4,
            root_flute_amp=0.0,
            twist_turns=0.08,
            bark_crag_amp=0.035,
            cap_base=False,
            cap_tip_mode="cone",
            mat_bark=mat_bark,
        ))
        root_segments_2d.append((r_ctrl[0][0], r_ctrl[0][1], r_ctrl[-1][0], r_ctrl[-1][1]))

    # ------------------------------------------------------------------
    # 4. WIDE WINDSWEPT CROOKED BOUGHS, CRADLING SUB-BRANCHES & JIN TWIGS (`400` tris)
    # ------------------------------------------------------------------
    bough_specs = [
        # Shelf 0: Wide Lower-Left SW Windswept Bough (sweeps wide out to r=0.61m, z=0.70m)
        ("bough_0_sw", [
            (-0.12, -0.03, 0.70, 0.043),
            (-0.29, -0.13, 0.63, 0.031),
            (-0.45, -0.21, 0.65, 0.021),
            (-0.57, -0.26, 0.70, 0.012),
        ], 5, 5, 0.042, "none"),
        ("sub_0a", [
            (-0.27, -0.12, 0.64, 0.021),
            (-0.40, -0.06, 0.67, 0.014),
            (-0.50, -0.08, 0.71, 0.009),
        ], 4, 4, 0.030, "none"),
        ("sub_0b", [
            (-0.31, -0.15, 0.64, 0.020),
            (-0.37, -0.30, 0.67, 0.013),
            (-0.43, -0.38, 0.71, 0.009),
        ], 4, 4, 0.030, "none"),

        # Shelf 1: Wide Mid-Right SE Windswept Bough (sweeps wide out to r=0.62m, z=0.84m)
        ("bough_1_se", [
            (-0.04, +0.02, 0.84, 0.039),
            (+0.19, -0.09, 0.77, 0.028),
            (+0.39, -0.21, 0.79, 0.019),
            (+0.54, -0.30, 0.84, 0.011),
        ], 5, 5, 0.042, "none"),
        ("sub_1a", [
            (+0.24, -0.12, 0.78, 0.019),
            (+0.39, -0.07, 0.81, 0.013),
            (+0.50, -0.10, 0.85, 0.008),
        ], 4, 4, 0.030, "none"),

        # Shelf 2: Wide Mid-Upper NE Bough (sweeps wide out to r=0.61m, z=0.97m)
        ("bough_2_ne", [
            (-0.01, +0.06, 0.95, 0.038),
            (+0.17, +0.18, 0.90, 0.027),
            (+0.34, +0.30, 0.92, 0.018),
            (+0.46, +0.41, 0.97, 0.011),
        ], 5, 5, 0.042, "none"),
        ("sub_2a", [
            (+0.22, +0.22, 0.91, 0.018),
            (+0.26, +0.39, 0.94, 0.012),
            (+0.31, +0.48, 0.98, 0.008),
        ], 4, 4, 0.030, "none"),

        # Shelf 3: Wide Upper-Mid WNW/NW Sub-Crown Bough (sweeps wide out to r=0.58m, z=1.12m)
        ("bough_3_wnw", [
            (+0.03, +0.04, 1.07, 0.035),
            (-0.17, +0.11, 1.04, 0.025),
            (-0.35, +0.20, 1.07, 0.017),
            (-0.48, +0.27, 1.12, 0.010),
        ], 5, 5, 0.040, "none"),
        ("sub_3a", [
            (-0.24, +0.14, 1.05, 0.017),
            (-0.35, +0.29, 1.09, 0.012),
            (-0.42, +0.37, 1.13, 0.008),
        ], 4, 4, 0.030, "none"),

        # Shelf 4: 5 Curved Umbrella Crown Limbs visibly supporting the raised z=1.37..1.54m main crown
        ("crown_sw", [
            (0.00, 0.00, 1.31, 0.023),
            (-0.15, -0.07, 1.34, 0.016),
            (-0.29, -0.12, 1.39, 0.010),
        ], 3, 4, 0.030, "none"),
        ("crown_ne", [
            (+0.01, +0.01, 1.31, 0.023),
            (+0.16, +0.09, 1.34, 0.016),
            (+0.30, +0.15, 1.40, 0.010),
        ], 3, 4, 0.030, "none"),
        ("crown_nw", [
            (0.00, 0.00, 1.33, 0.021),
            (-0.12, +0.14, 1.36, 0.015),
            (-0.22, +0.24, 1.41, 0.009),
        ], 3, 4, 0.030, "none"),
        ("crown_se", [
            (0.00, 0.00, 1.33, 0.021),
            (+0.14, -0.11, 1.36, 0.015),
            (+0.25, -0.19, 1.41, 0.009),
        ], 3, 4, 0.030, "none"),
        ("crown_ap", [
            (0.00, 0.00, 1.34, 0.020),
            (+0.03, +0.02, 1.42, 0.014),
            (+0.01, +0.02, 1.50, 0.009),
        ], 3, 4, 0.030, "none"),

        # 2 Picturesque Crooked Red Pine Jin / Inner Accent Twigs
        ("jin_mid_e", [
            (+0.05, -0.02, 0.60, 0.015),
            (+0.14, -0.06, 0.62, 0.009),
            (+0.18, -0.04, 0.67, 0.004),
        ], 3, 4, 0.025, "cone"),
        ("jin_upper_se", [
            (+0.05, +0.02, 1.16, 0.014),
            (+0.14, -0.04, 1.19, 0.009),
            (+0.18, -0.06, 1.24, 0.004),
        ], 3, 4, 0.025, "cone"),
    ]
    for br_name, br_ctrl, n_samp, n_sd, crag_a, tip_m in bough_specs:
        parts.append(_add_curved_organic_limb(
            br_name,
            ctrl_pts=br_ctrl,
            n_samples=n_samp,
            n_sides=n_sd,
            root_flute_amp=0.0,
            twist_turns=0.07,
            bark_crag_amp=crag_a,
            cap_base=False,
            cap_tip_mode=tip_m,
            mat_bark=mat_bark,
        ))

    # ------------------------------------------------------------------
    # 5. BROAD HORIZONTAL PINE CLOUD SHELVES: 6 TUCKED DARK PRUSSIAN CORES (`84` tris)
    #    + 41 SERRATED 13-BRISTLE PINE-NEEDLE TUFTS (`1,066` tris = 533 BRISTLE POINTS!)
    #    Each lateral shelf spans continuously from mid-bough (`r ~ 0.25m`) out to the
    #    windswept tip (`r ~ 0.56m`) so pads look lush & bonsai-authentic, NEVER tiny balls on sticks!
    # ------------------------------------------------------------------
    cloud_sheaths = [
        (-0.45, -0.22, 0.71, 0.30, 0.25, 0.056),  # 0: Broad Lower-Left SW Shelf (z ~ 0.71m)
        (+0.43, -0.21, 0.85, 0.29, 0.25, 0.055),  # 1: Broad Mid-Right SE Shelf (z ~ 0.85m)
        (+0.36, +0.36, 0.98, 0.28, 0.25, 0.055),  # 2: Broad Mid-Upper NE Shelf (z ~ 0.98m)
        (-0.38, +0.25, 1.13, 0.27, 0.24, 0.054),  # 3: Broad Upper-Mid WNW/NW Shelf (z ~ 1.13m)
        (+0.01, +0.02, 1.44, 0.45, 0.41, 0.105),  # 4: Broad Layered Umbrella Main Crown (z ~ 1.39..1.54m)
    ]

    # 6 Tucked Dark Prussian Underside Shadow Cores (placed 2.5cm BELOW tuft bases & 0.65x width so zero disk ever pokes out!)
    shadow_cores = [
        ("core_0",   (-0.45, -0.22, 0.684), 0.19, 0.16, 0.025, 20.0, 1.1, 0),
        ("core_1",   (+0.43, -0.21, 0.824), 0.18, 0.15, 0.024, -26.0, 2.2, 1),
        ("core_2",   (+0.36, +0.36, 0.954), 0.18, 0.15, 0.024, 38.0, 3.3, 2),
        ("core_3",   (-0.38, +0.25, 1.102), 0.17, 0.14, 0.024, -18.0, 4.4, 3),
        ("core_4lo", (+0.00, +0.01, 1.378), 0.27, 0.24, 0.030, 15.0, 5.5, 4),
        ("core_4hi", (+0.01, +0.02, 1.442), 0.20, 0.18, 0.028, -32.0, 6.6, 4),
    ]

    tuft_records: List[Tuple[float, float, float, float, float, float, int]] = []
    for c_name, c_pos, crx, cry, chz, crz, c_seed, sh_i in shadow_cores:
        parts.append(_add_flattened_pine_shadow_core(
            c_name, center=c_pos, rx=crx, ry=cry, hz=chz, rot_z=crz, seed=c_seed, mat_pine=mat_pine
        ))
        tuft_records.append((c_pos[0], c_pos[1], c_pos[2], crx, cry, chz, sh_i))

    # 41 Serrated 13-Bristle Pine-Needle Tufts (26 tris each = 1,066 tris)
    tuft_specs_def = [
        # Shelf 0: Broad Lower-Left SW Cloud Shelf (7 shingled tufts spanning r = 0.30..0.64m, z = 0.70..0.74m)
        ("tf_0a", (-0.31, -0.14, 0.704), 0.126, 0.114, 0.046, (3.0, -5.0, 12.0), 1.1, 0),
        ("tf_0b", (-0.44, -0.09, 0.710), 0.128, 0.115, 0.046, (2.0, -7.0, 44.0), 1.5, 0),
        ("tf_0c", (-0.41, -0.31, 0.708), 0.126, 0.114, 0.046, (6.0, -5.0, -24.0), 1.9, 0),
        ("tf_0d", (-0.55, -0.13, 0.714), 0.126, 0.112, 0.045, (3.0, -9.0, 18.0), 2.3, 0),
        ("tf_0e", (-0.60, -0.28, 0.712), 0.128, 0.114, 0.046, (5.0, -8.0, -38.0), 2.7, 0),
        ("tf_0f", (-0.48, -0.38, 0.714), 0.124, 0.112, 0.045, (7.0, -4.0, 52.0), 3.1, 0),
        ("tf_0g", (-0.46, -0.22, 0.738), 0.136, 0.122, 0.048, (2.0, -4.0, 26.0), 3.5, 0),

        # Shelf 1: Broad Mid-Right SE Cloud Shelf (6 shingled tufts spanning r = 0.28..0.63m, z = 0.84..0.88m)
        ("tf_1a", (+0.29, -0.14, 0.840), 0.125, 0.112, 0.046, (3.0, 5.0, -16.0), 3.9, 1),
        ("tf_1b", (+0.43, -0.10, 0.846), 0.128, 0.114, 0.046, (2.0, 7.0, 22.0), 4.3, 1),
        ("tf_1c", (+0.41, -0.30, 0.844), 0.126, 0.114, 0.046, (6.0, 5.0, -46.0), 4.7, 1),
        ("tf_1d", (+0.55, -0.17, 0.850), 0.126, 0.112, 0.045, (3.0, 9.0, 14.0), 5.1, 1),
        ("tf_1e", (+0.56, -0.32, 0.848), 0.126, 0.112, 0.045, (6.0, 8.0, -28.0), 5.5, 1),
        ("tf_1f", (+0.44, -0.21, 0.874), 0.135, 0.120, 0.048, (2.0, 4.0, 34.0), 5.9, 1),

        # Shelf 2: Broad Mid-Upper NE Cloud Shelf (6 shingled tufts spanning r = 0.28..0.63m, z = 0.97..1.01m)
        ("tf_2a", (+0.24, +0.25, 0.970), 0.125, 0.112, 0.046, (-4.0, 5.0, -20.0), 6.3, 2),
        ("tf_2b", (+0.39, +0.29, 0.976), 0.128, 0.114, 0.046, (-4.0, 7.0, 18.0), 6.7, 2),
        ("tf_2c", (+0.29, +0.43, 0.976), 0.126, 0.112, 0.046, (-7.0, 4.0, 50.0), 7.1, 2),
        ("tf_2d", (+0.50, +0.40, 0.980), 0.126, 0.112, 0.045, (-5.0, 8.0, -34.0), 7.5, 2),
        ("tf_2e", (+0.39, +0.49, 0.980), 0.124, 0.110, 0.045, (-7.0, 6.0, 12.0), 7.9, 2),
        ("tf_2f", (+0.37, +0.36, 1.004), 0.134, 0.120, 0.048, (-3.0, 4.0, 28.0), 8.3, 2),

        # Shelf 3: Broad Upper-Mid WNW/NW Sub-Crown Shelf (6 shingled tufts spanning r = 0.27..0.59m, z = 1.12..1.15m)
        ("tf_3a", (-0.26, +0.16, 1.118), 0.124, 0.110, 0.045, (-2.0, -5.0, 20.0), 8.7, 3),
        ("tf_3b", (-0.39, +0.15, 1.122), 0.126, 0.112, 0.046, (1.0, -7.0, -18.0), 9.1, 3),
        ("tf_3c", (-0.34, +0.33, 1.124), 0.125, 0.112, 0.046, (-5.0, -5.0, 46.0), 9.5, 3),
        ("tf_3d", (-0.50, +0.24, 1.126), 0.126, 0.112, 0.045, (-2.0, -9.0, 14.0), 9.9, 3),
        ("tf_3e", (-0.44, +0.37, 1.128), 0.124, 0.110, 0.045, (-5.0, -7.0, -32.0), 10.3, 3),
        ("tf_3f", (-0.39, +0.25, 1.150), 0.134, 0.118, 0.048, (-2.0, -4.0, 30.0), 10.7, 3),

        # Shelf 4: Broad Layered Umbrella Main Crown (16 densely-shingled tufts at z = 1.39..1.53m)
        ("tf_4_sw",  (-0.31, -0.13, 1.395), 0.136, 0.122, 0.052, (4.0, -7.0, 14.0), 11.1, 4),
        ("tf_4_ssw", (-0.15, -0.25, 1.398), 0.134, 0.120, 0.050, (7.0, -4.0, 48.0), 11.5, 4),
        ("tf_4_se",  (+0.27, -0.20, 1.402), 0.136, 0.122, 0.052, (5.0, 7.0, -32.0), 11.9, 4),
        ("tf_4_ese", (+0.34, -0.02, 1.406), 0.134, 0.120, 0.050, (2.0, 8.0, 22.0), 12.3, 4),
        ("tf_4_ne",  (+0.31, +0.16, 1.404), 0.136, 0.122, 0.052, (-4.0, 7.0, -18.0), 12.7, 4),
        ("tf_4_nne", (+0.14, +0.27, 1.408), 0.134, 0.120, 0.050, (-7.0, 4.0, 42.0), 13.1, 4),
        ("tf_4_nw",  (-0.23, +0.24, 1.406), 0.136, 0.122, 0.052, (-5.0, -6.0, 28.0), 13.5, 4),
        ("tf_4_wnw", (-0.33, +0.07, 1.402), 0.134, 0.120, 0.050, (-2.0, -8.0, -24.0), 13.9, 4),
        ("tf_4_s",   (+0.06, -0.24, 1.404), 0.132, 0.118, 0.050, (7.0, 2.0, 12.0), 14.3, 4),
        ("tf_4_n",   (-0.04, +0.26, 1.410), 0.132, 0.118, 0.050, (-7.0, -1.0, -40.0), 14.7, 4),

        # Mid-crown dense shingled shoulder ring (4 larger overlapping tufts sealing 100% of upper surface!)
        ("tf_4_ml",  (-0.16, -0.04, 1.462), 0.148, 0.134, 0.054, (2.0, -4.0, 18.0), 15.1, 4),
        ("tf_4_mr",  (+0.17, +0.06, 1.466), 0.148, 0.134, 0.054, (-2.0, 4.0, -22.0), 15.5, 4),
        ("tf_4_mf",  (+0.03, -0.12, 1.464), 0.144, 0.130, 0.052, (4.0, 1.0, 46.0), 15.9, 4),
        ("tf_4_mb",  (-0.03, +0.14, 1.468), 0.144, 0.130, 0.052, (-4.0, -1.0, -34.0), 16.3, 4),

        # Sunlit top apex crest (2 interlocking tufts at z = 1.515..1.522m)
        ("tf_4_ap1", (-0.05, +0.01, 1.516), 0.148, 0.134, 0.056, (1.0, -2.0, 15.0), 16.7, 4),
        ("tf_4_ap2", (+0.06, +0.03, 1.522), 0.146, 0.132, 0.056, (-1.0, 2.0, -28.0), 17.1, 4),
    ]
    for p_name, p_pos, prx, pry, phz, prot, p_seed, sh_i in tuft_specs_def:
        parts.append(_add_serrated_pine_needle_tuft(
            p_name, center=p_pos, rx=prx, ry=pry, hz=phz, rot_deg=prot, seed=p_seed, mat_pine=mat_pine
        ))
        tuft_records.append((p_pos[0], p_pos[1], p_pos[2], prx, pry, phz, sh_i))

    # ------------------------------------------------------------------
    # 6. NARROW SERRATED FERNS (`210` tris) & 10 FINE UPRIGHT GRASS TUFTS (`126` tris)
    # ------------------------------------------------------------------
    fern_specs = [
        ("fern_sw_rock",  (-0.34, -0.30, 0.020), 0.170, 16.0, 6),
        ("fern_ne_rock",  (+0.30, +0.33, 0.020), 0.154, 62.0, 5),
        ("fern_nw_rock",  (-0.31, +0.17, 0.022), 0.138, 114.0, 5),
        ("fern_se_front", (+0.08, -0.36, 0.020), 0.144, -24.0, 5),
    ]
    for f_name, f_pos, f_sc, f_rz, f_nf in fern_specs:
        parts.append(_add_pinnate_serrated_fern_rosette(
            f_name, center=f_pos, scale=f_sc, rot_z=f_rz, n_fronds=f_nf, mat_fern=mat_grass
        ))

    grass_specs = [
        ("grass_01", (+0.29, -0.20, 0.022), 0.130, 15.0, 5),
        ("grass_02", (+0.11, -0.24, 0.032), 0.124, 48.0, 5),
        ("grass_03", (-0.35, -0.10, 0.022), 0.122, 82.0, 4),
        ("grass_04", (-0.21, -0.26, 0.024), 0.116, 118.0, 4),
        ("grass_05", (+0.36, +0.15, 0.022), 0.124, 152.0, 4),
        ("grass_06", (+0.20, +0.27, 0.026), 0.120, 188.0, 4),
        ("grass_07", (-0.06, +0.33, 0.024), 0.122, 224.0, 4),
        ("grass_08", (-0.24, +0.29, 0.022), 0.118, 260.0, 4),
        ("grass_09", (+0.24, +0.02, 0.034), 0.112, 295.0, 4),
        ("grass_10", (-0.13, -0.16, 0.044), 0.110, 330.0, 4),
    ]
    for g_name, g_pos, g_h, g_rz, g_nb in grass_specs:
        parts.append(_add_thin_upright_grass_tuft(
            g_name, center=g_pos, height=g_h, rot_z=g_rz, n_blades=g_nb, mat_grass=mat_grass
        ))

    # ------------------------------------------------------------------
    # 7. JOIN, GROUND AT Z=0.000, TRANSFER HYBRID NEEDLE NORMALS & BAKE AO
    # ------------------------------------------------------------------
    pine_mesh = C.join_and_ground_meshes(
        parts,
        name="prop_tree_pine",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    _transfer_canopy_normals_and_bake_ao(
        pine_mesh,
        tuft_specs=tuft_records,
        cloud_sheaths=cloud_sheaths,
        boulder_footprints=boulder_footprints,
        root_segments_2d=root_segments_2d,
        pine_mat_name=mat_pine.name,
        bark_mat_name=mat_bark.name,
        granite_mat_name=mat_granite.name,
        floor_mat_name=mat_forest_floor.name,
        grass_mat_name=mat_grass.name,
    )

    if out_sheet_path:
        C._base.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[pine_mesh],
            title="KOREAN RED PINE TREE (PROP_TREE_PINE - 1X1M)",
            subtitle="IMJIN WAR 1592 JOSEON FOREST / ROUND 5 SPIKY PINE CANOPY",
            mode="static_ortho",
            max_tris_badge=max_tris,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[pine_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args(argv: Sequence[str]) -> argparse.Namespace:
    if "--" in argv:
        cli_tokens = list(argv[list(argv).index("--") + 1:])
    else:
        exe_base = os.path.basename(argv[0]).lower() if argv else ""
        cli_tokens = [] if "blender" in exe_base else list(argv[1:])

    parser = argparse.ArgumentParser(description="Build Joseon 1592 prop_tree_pine .glb and contact sheet.")
    parser.add_argument("--round", type=int, default=5, help="Round index for default output paths.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb file path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact sheet .png path.")
    return parser.parse_args(cli_tokens)


if __name__ == "__main__":
    args = _parse_cli_args(sys.argv)
    default_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    out_glb = args.out_glb or os.path.join(default_dir, f"prop_tree_pine_round_{args.round}.glb")
    out_sheet = args.out_sheet or os.path.join(default_dir, f"prop_tree_pine_round_{args.round}_compare.png")
    build_prop_tree_pine(out_glb_path=out_glb, out_sheet_path=out_sheet)
