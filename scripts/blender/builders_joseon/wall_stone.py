#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Dynasty 3D Asset Builder — `wall_stone` (Round 2 Refined)
조선 읍성 화강암 석성 (1x1m Fortress Wall Segment, strictly <= 400 triangles):
  - Cool-neutral weathered Joseon pale granite (`#B8B7B0`–`#CECDC6` under warm sun) with
    fine quartz/biotite mineral speckle, strong block-to-block value contrast, and deep dark
    mortar/AO crevices
  - Dense ~7-course high x ~4.5-block wide running-bond `장대석` ashlar masonry across all 4
    battered wall faces + high-contrast dark-grouted flagstone paving on the top walkway deck
  - Subtle vertical damp/rust-ochre weathering streaks beneath the 2 front weep holes and
    2 rear `수구` water spouts, plus dark damp grime AO along the plinth base seam
  - Cool deep charcoal-slate `흑기와` (`#262A30` across all 4 views, zero warm brown cast)
    with phase-locked 9 sculpted 3D `수키와` roll-tile ribs, sinusoidal `수키와/암키와`
    concave-convex shading stripes, and 9 crisp circular off-white lime `와구토` eave dots.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from typing import List, Optional, Sequence, Tuple

import bpy
import bmesh

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C

ASSET_ID = "wall_stone"
MAX_TRIS = 400
DEFAULT_ROUND = 2


def _extract_cli_args(argv: Sequence[str]) -> List[str]:
    if "--" in argv:
        return list(argv[list(argv).index("--") + 1 :])
    exe = os.path.basename(argv[0]).lower() if argv else ""
    if "blender" in exe:
        return []
    return list(argv[1:])


def _build_triplanar_uv_nodes(nt: bpy.types.NodeTree, tex_coord: bpy.types.Node, x_loc: int = -1260):
    """
    Create upright tri-planar UV vector `(u, v, 0)` in meters + separated Object `(ox, oy, oz)`
    and abs normal `(|nx|, |ny|, |nz|)`:
      - +-Y faces -> `(ox, oz)`
      - +-X faces -> `(oy, oz)`
      - +-Z decks -> `(ox, oy)`
    """
    nodes = nt.nodes
    links = nt.links

    geom = nodes.new("ShaderNodeNewGeometry")
    geom.location = (x_loc, -360)

    sep_n = nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (x_loc + 180, -360)
    links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    abs_nx = nodes.new("ShaderNodeMath")
    abs_nx.operation = "ABSOLUTE"
    abs_nx.location = (x_loc + 360, -300)
    links.new(sep_n.outputs["X"], abs_nx.inputs[0])

    abs_ny = nodes.new("ShaderNodeMath")
    abs_ny.operation = "ABSOLUTE"
    abs_ny.location = (x_loc + 360, -420)
    links.new(sep_n.outputs["Y"], abs_ny.inputs[0])

    abs_nz = nodes.new("ShaderNodeMath")
    abs_nz.operation = "ABSOLUTE"
    abs_nz.location = (x_loc + 360, -540)
    links.new(sep_n.outputs["Z"], abs_nz.inputs[0])

    gt_xy = nodes.new("ShaderNodeMath")
    gt_xy.operation = "GREATER_THAN"
    gt_xy.location = (x_loc + 540, -360)
    links.new(abs_nx.outputs["Value"], gt_xy.inputs[0])
    links.new(abs_ny.outputs["Value"], gt_xy.inputs[1])

    gt_z = nodes.new("ShaderNodeMath")
    gt_z.operation = "GREATER_THAN"
    gt_z.location = (x_loc + 540, -520)
    links.new(abs_nz.outputs["Value"], gt_z.inputs[0])
    gt_z.inputs[1].default_value = 0.65

    sep_p = nodes.new("ShaderNodeSeparateXYZ")
    sep_p.location = (x_loc + 180, -680)
    links.new(tex_coord.outputs["Object"], sep_p.inputs["Vector"])

    comb_xz = nodes.new("ShaderNodeCombineXYZ")
    comb_xz.location = (x_loc + 360, -660)
    links.new(sep_p.outputs["X"], comb_xz.inputs["X"])
    links.new(sep_p.outputs["Z"], comb_xz.inputs["Y"])

    comb_yz = nodes.new("ShaderNodeCombineXYZ")
    comb_yz.location = (x_loc + 360, -800)
    links.new(sep_p.outputs["Y"], comb_yz.inputs["X"])
    links.new(sep_p.outputs["Z"], comb_yz.inputs["Y"])

    comb_xy = nodes.new("ShaderNodeCombineXYZ")
    comb_xy.location = (x_loc + 360, -940)
    links.new(sep_p.outputs["X"], comb_xy.inputs["X"])
    links.new(sep_p.outputs["Y"], comb_xy.inputs["Y"])

    mix_wall = nodes.new("ShaderNodeMix")
    mix_wall.data_type = "VECTOR"
    mix_wall.location = (x_loc + 720, -680)
    links.new(gt_xy.outputs["Value"], mix_wall.inputs["Factor"])
    links.new(comb_xz.outputs["Vector"], mix_wall.inputs[4])
    links.new(comb_yz.outputs["Vector"], mix_wall.inputs[5])

    mix_uv = nodes.new("ShaderNodeMix")
    mix_uv.data_type = "VECTOR"
    mix_uv.location = (x_loc + 900, -680)
    links.new(gt_z.outputs["Value"], mix_uv.inputs["Factor"])
    links.new(mix_wall.outputs[1], mix_uv.inputs[4])
    links.new(comb_xy.outputs["Vector"], mix_uv.inputs[5])

    return mix_uv.outputs[1], sep_p, abs_nx, abs_ny, abs_nz


def _augment_granite_masonry_shader(
    mat: bpy.types.Material,
    col1_hex: str,
    col2_hex: str,
    mortar_hex: str,
    brick_w: float,
    row_h: float,
    mortar_size: float,
    color_mix: float = 0.78,
    bump_strength: float = 0.42,
    add_weathering_streaks: bool = True,
    uv_offset_y: float = 0.0,
) -> None:
    """
    Upgrade granite material with:
      - Cool-compensated pale Joseon granite tones + strong block-to-block value contrast
      - High-frequency mineral quartz/biotite speckle (`scale=165`)
      - Deep dark recessed mortar crevices (`mortar_hex`)
      - Optional vertical damp/rust-ochre drip streaks beneath weep holes (`x = +-0.180`)
        and dark damp grime AO along the plinth base seam (`z = 0.10..0.165`) & under-cornice.
    """
    if not mat or not mat.node_tree:
        return
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    if bsdf is None or tex_coord is None:
        return

    # Cool neutral specular tint to counter warm #FFD9A0 studio key light
    if "Specular Tint" in bsdf.inputs:
        bsdf.inputs["Specular Tint"].default_value = C.hex_to_linear_rgba("#D8E6F5", 1.0)

    uv_sock, sep_p, _, abs_ny, abs_nz = _build_triplanar_uv_nodes(nt, tex_coord)

    if abs(uv_offset_y) > 1e-5:
        add_uv = nodes.new("ShaderNodeVectorMath")
        add_uv.operation = "ADD"
        add_uv.location = (-210, -680)
        add_uv.inputs[1].default_value = (0.0, float(uv_offset_y), 0.0)
        links.new(uv_sock, add_uv.inputs[0])
        uv_sock = add_uv.outputs["Vector"]

    brick = nodes.new("ShaderNodeTexBrick")
    brick.location = (-60, -620)
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.squash = 1.0
    brick.squash_frequency = 2
    brick.inputs["Color1"].default_value = C.hex_to_linear_rgba(col1_hex, 1.0)
    brick.inputs["Color2"].default_value = C.hex_to_linear_rgba(col2_hex, 1.0)
    brick.inputs["Mortar"].default_value = C.hex_to_linear_rgba(mortar_hex, 1.0)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = float(mortar_size)
    brick.inputs["Mortar Smooth"].default_value = 0.22
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = float(brick_w)
    brick.inputs["Row Height"].default_value = float(row_h)
    links.new(uv_sock, brick.inputs["Vector"])

    # Fine Korean granite mineral speckle (high-frequency biotite dark flecks + quartz bright grains)
    speckle = nodes.new("ShaderNodeTexNoise")
    speckle.location = (-60, -900)
    speckle.inputs["Scale"].default_value = 165.0
    speckle.inputs["Detail"].default_value = 6.0
    speckle.inputs["Roughness"].default_value = 0.65
    links.new(tex_coord.outputs["Object"], speckle.inputs["Vector"])

    speckle_ramp = nodes.new("ShaderNodeValToRGB")
    speckle_ramp.location = (130, -900)
    speckle_ramp.color_ramp.elements[0].position = 0.34
    speckle_ramp.color_ramp.elements[0].color = (0.72, 0.74, 0.77, 1.0)
    speckle_ramp.color_ramp.elements[1].position = 0.68
    speckle_ramp.color_ramp.elements[1].color = (1.16, 1.18, 1.22, 1.0)
    links.new(speckle.outputs["Fac"], speckle_ramp.inputs["Fac"])

    brick_speckled = nodes.new("ShaderNodeMix")
    brick_speckled.data_type = "RGBA"
    brick_speckled.blend_type = "MULTIPLY"
    brick_speckled.location = (340, -640)
    brick_speckled.inputs["Factor"].default_value = 0.85
    links.new(brick.outputs["Color"], brick_speckled.inputs[6])
    links.new(speckle_ramp.outputs["Color"], brick_speckled.inputs[7])

    col_out = brick_speckled.outputs[2]

    # Blend with base custom_pbr_material noise + COLOR_0 vertex AO
    if bsdf.inputs["Base Color"].is_linked:
        prev_col_sock = bsdf.inputs["Base Color"].links[0].from_socket
        blend_c = nodes.new("ShaderNodeMix")
        blend_c.data_type = "RGBA"
        blend_c.blend_type = "MIX"
        blend_c.location = (520, 180)
        blend_c.inputs["Factor"].default_value = float(color_mix)
        links.new(prev_col_sock, blend_c.inputs[6])
        links.new(col_out, blend_c.inputs[7])
        col_out = blend_c.outputs[2]

    # Vertical damp/rust weathering streaks beneath front weep holes & rear spouts (x = +-0.180)
    # + damp moss/grime AO band along plinth seam (z = 0.102..0.168) and under cornice (z = 0.66..0.69)
    if add_weathering_streaks:
        wobble = nodes.new("ShaderNodeTexNoise")
        wobble.location = (-60, -1180)
        wobble.inputs["Scale"].default_value = 18.0
        wobble.inputs["Detail"].default_value = 4.0
        links.new(tex_coord.outputs["Object"], wobble.inputs["Vector"])

        wob_shift = nodes.new("ShaderNodeMapRange")
        wob_shift.location = (120, -1180)
        wob_shift.inputs["From Min"].default_value = 0.0
        wob_shift.inputs["From Max"].default_value = 1.0
        wob_shift.inputs["To Min"].default_value = -0.016
        wob_shift.inputs["To Max"].default_value = +0.016
        links.new(wobble.outputs["Fac"], wob_shift.inputs["Value"])

        abs_x = nodes.new("ShaderNodeMath")
        abs_x.operation = "ABSOLUTE"
        abs_x.location = (120, -1340)
        links.new(sep_p.outputs["X"], abs_x.inputs[0])

        x_wob = nodes.new("ShaderNodeMath")
        x_wob.operation = "ADD"
        x_wob.location = (280, -1260)
        links.new(abs_x.outputs["Value"], x_wob.inputs[0])
        links.new(wob_shift.outputs["Result"], x_wob.inputs[1])

        dx_raw = nodes.new("ShaderNodeMath")
        dx_raw.operation = "SUBTRACT"
        dx_raw.location = (440, -1260)
        links.new(x_wob.outputs["Value"], dx_raw.inputs[0])
        dx_raw.inputs[1].default_value = 0.180

        dx_abs = nodes.new("ShaderNodeMath")
        dx_abs.operation = "ABSOLUTE"
        dx_abs.location = (600, -1260)
        links.new(dx_raw.outputs["Value"], dx_abs.inputs[0])

        streak_x = nodes.new("ShaderNodeMapRange")
        streak_x.location = (760, -1260)
        streak_x.inputs["From Min"].default_value = 0.005
        streak_x.inputs["From Max"].default_value = 0.038
        streak_x.inputs["To Min"].default_value = 1.0
        streak_x.inputs["To Max"].default_value = 0.0
        links.new(dx_abs.outputs["Value"], streak_x.inputs["Value"])

        # Vertical range below weep holes (z: 0.22 -> 0.625, cut off above 0.630)
        streak_z_up = nodes.new("ShaderNodeMapRange")
        streak_z_up.location = (760, -1440)
        streak_z_up.inputs["From Min"].default_value = 0.20
        streak_z_up.inputs["From Max"].default_value = 0.60
        streak_z_up.inputs["To Min"].default_value = 0.0
        streak_z_up.inputs["To Max"].default_value = 1.0
        links.new(sep_p.outputs["Z"], streak_z_up.inputs["Value"])

        streak_z_top = nodes.new("ShaderNodeMapRange")
        streak_z_top.location = (760, -1620)
        streak_z_top.inputs["From Min"].default_value = 0.622
        streak_z_top.inputs["From Max"].default_value = 0.640
        streak_z_top.inputs["To Min"].default_value = 1.0
        streak_z_top.inputs["To Max"].default_value = 0.0
        links.new(sep_p.outputs["Z"], streak_z_top.inputs["Value"])

        ny_gate = nodes.new("ShaderNodeMapRange")
        ny_gate.location = (760, -1800)
        ny_gate.inputs["From Min"].default_value = 0.45
        ny_gate.inputs["From Max"].default_value = 0.75
        ny_gate.inputs["To Min"].default_value = 0.0
        ny_gate.inputs["To Max"].default_value = 1.0
        links.new(abs_ny.outputs["Value"], ny_gate.inputs["Value"])

        m1 = nodes.new("ShaderNodeMath")
        m1.operation = "MULTIPLY"
        m1.location = (940, -1340)
        links.new(streak_x.outputs["Result"], m1.inputs[0])
        links.new(streak_z_up.outputs["Result"], m1.inputs[1])

        m2 = nodes.new("ShaderNodeMath")
        m2.operation = "MULTIPLY"
        m2.location = (1100, -1420)
        links.new(m1.outputs["Value"], m2.inputs[0])
        links.new(streak_z_top.outputs["Result"], m2.inputs[1])

        m3 = nodes.new("ShaderNodeMath")
        m3.operation = "MULTIPLY"
        m3.location = (1260, -1500)
        links.new(m2.outputs["Value"], m3.inputs[0])
        links.new(ny_gate.outputs["Result"], m3.inputs[1])

        m_strength = nodes.new("ShaderNodeMath")
        m_strength.operation = "MULTIPLY"
        m_strength.location = (1420, -1500)
        links.new(m3.outputs["Value"], m_strength.inputs[0])
        m_strength.inputs[1].default_value = 0.62

        rust_mix = nodes.new("ShaderNodeMix")
        rust_mix.data_type = "RGBA"
        rust_mix.blend_type = "MIX"
        rust_mix.location = (740, 140)
        links.new(m_strength.outputs["Value"], rust_mix.inputs["Factor"])
        links.new(col_out, rust_mix.inputs[6])
        rust_mix.inputs[7].default_value = C.hex_to_linear_rgba("#5C4838", 1.0)
        col_out = rust_mix.outputs[2]

        # Base plinth seam damp grime AO (z = 0.100..0.175 on vertical walls)
        plinth_ao = nodes.new("ShaderNodeMapRange")
        plinth_ao.location = (760, -1980)
        plinth_ao.inputs["From Min"].default_value = 0.102
        plinth_ao.inputs["From Max"].default_value = 0.178
        plinth_ao.inputs["To Min"].default_value = 0.48
        plinth_ao.inputs["To Max"].default_value = 0.0
        links.new(sep_p.outputs["Z"], plinth_ao.inputs["Value"])

        wall_only = nodes.new("ShaderNodeMapRange")
        wall_only.location = (760, -2140)
        wall_only.inputs["From Min"].default_value = 0.35
        wall_only.inputs["From Max"].default_value = 0.65
        wall_only.inputs["To Min"].default_value = 1.0
        wall_only.inputs["To Max"].default_value = 0.0
        links.new(abs_nz.outputs["Value"], wall_only.inputs["Value"])

        p_fac = nodes.new("ShaderNodeMath")
        p_fac.operation = "MULTIPLY"
        p_fac.location = (980, -2040)
        links.new(plinth_ao.outputs["Result"], p_fac.inputs[0])
        links.new(wall_only.outputs["Result"], p_fac.inputs[1])

        seam_mix = nodes.new("ShaderNodeMix")
        seam_mix.data_type = "RGBA"
        seam_mix.blend_type = "MIX"
        seam_mix.location = (940, 140)
        links.new(p_fac.outputs["Value"], seam_mix.inputs["Factor"])
        links.new(col_out, seam_mix.inputs[6])
        seam_mix.inputs[7].default_value = C.hex_to_linear_rgba("#3D403A", 1.0)
        col_out = seam_mix.outputs[2]

    links.new(col_out, bsdf.inputs["Base Color"])

    # Combine recessed mortar joints + fine mineral speckle into Bump
    inv_fac = nodes.new("ShaderNodeMath")
    inv_fac.operation = "SUBTRACT"
    inv_fac.location = (130, -440)
    inv_fac.inputs[0].default_value = 1.0
    links.new(brick.outputs["Fac"], inv_fac.inputs[1])

    mix_sp_h = nodes.new("ShaderNodeMix")
    mix_sp_h.data_type = "FLOAT"
    mix_sp_h.location = (310, -440)
    mix_sp_h.inputs["Factor"].default_value = 0.22
    links.new(inv_fac.outputs["Value"], mix_sp_h.inputs[2])
    links.new(speckle.outputs["Fac"], mix_sp_h.inputs[3])

    bump_node = next((n for n in nodes if n.type == "BUMP"), None)
    if bump_node is not None and bump_node.inputs["Height"].is_linked:
        prev_h_sock = bump_node.inputs["Height"].links[0].from_socket
        mix_h = nodes.new("ShaderNodeMix")
        mix_h.data_type = "FLOAT"
        mix_h.location = (490, -280)
        mix_h.inputs["Factor"].default_value = 0.74
        links.new(prev_h_sock, mix_h.inputs[2])
        links.new(mix_sp_h.outputs[0], mix_h.inputs[3])
        links.new(mix_h.outputs[0], bump_node.inputs["Height"])
        bump_node.inputs["Strength"].default_value = float(bump_strength)
        bump_node.inputs["Distance"].default_value = 0.025


def _augment_cool_giwa_roof_shader(
    mat: bpy.types.Material,
    rib_pitch: float = 0.084,
    y_mid: float = -0.280,
    z_eave_dot: float = 0.977,
    enable_waguto_dots: bool = True,
) -> None:
    """
    Craft cool deep charcoal-slate `흑기와` (#262A30 across all lighting azimuths, zero brown!)
    with phase-locked sinusoidal `수키와/암키와` concave-convex shading stripes along X,
    horizontal pan-tile lap steps along Y, cool silver-blue specular tint, and crisp circular
    off-white lime `와구토` (#E4E8EE) round end-cap dots along the front & back eaves.
    """
    if not mat or not mat.node_tree:
        return
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    if bsdf is None or tex_coord is None:
        return

    # Force cool grey-blue specular highlight tint so warm orange #FFB066/#FFD9A0 lights
    # NEVER turn SE/NW giwa slopes chocolate-brown!
    if "Specular Tint" in bsdf.inputs:
        bsdf.inputs["Specular Tint"].default_value = C.hex_to_linear_rgba("#9CC4F2", 1.0)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.42
    # Subtle cool slate ambient floor so deep shaded slopes stay cool slate-charcoal
    if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = C.hex_to_linear_rgba("#1A2330", 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.07

    sep_p = nodes.new("ShaderNodeSeparateXYZ")
    sep_p.location = (-980, -520)
    links.new(tex_coord.outputs["Object"], sep_p.inputs["Vector"])

    # Phase-locked cosine wave: cos(2*pi * ox / rib_pitch) == +1 at every 3D rib center (k * 0.084),
    # and -1 in every `암키와` concave trough!
    mul_freq = nodes.new("ShaderNodeMath")
    mul_freq.operation = "MULTIPLY"
    mul_freq.location = (-780, -440)
    links.new(sep_p.outputs["X"], mul_freq.inputs[0])
    mul_freq.inputs[1].default_value = (2.0 * math.pi) / float(rib_pitch)

    cos_x = nodes.new("ShaderNodeMath")
    cos_x.operation = "COSINE"
    cos_x.location = (-600, -440)
    links.new(mul_freq.outputs["Value"], cos_x.inputs[0])

    # Map [-1..+1] -> [0..1] concave-to-convex giwa roll factor
    roll_01 = nodes.new("ShaderNodeMapRange")
    roll_01.location = (-420, -440)
    roll_01.inputs["From Min"].default_value = -1.0
    roll_01.inputs["From Max"].default_value = 1.0
    roll_01.inputs["To Min"].default_value = 0.0
    roll_01.inputs["To Max"].default_value = 1.0
    links.new(cos_x.outputs["Value"], roll_01.inputs["Value"])

    # Horizontal tile course overlap steps along slope distance |oy - y_mid|
    dy_raw = nodes.new("ShaderNodeMath")
    dy_raw.operation = "SUBTRACT"
    dy_raw.location = (-780, -640)
    links.new(sep_p.outputs["Y"], dy_raw.inputs[0])
    dy_raw.inputs[1].default_value = float(y_mid)

    dy_abs = nodes.new("ShaderNodeMath")
    dy_abs.operation = "ABSOLUTE"
    dy_abs.location = (-600, -640)
    links.new(dy_raw.outputs["Value"], dy_abs.inputs[0])

    mul_y = nodes.new("ShaderNodeMath")
    mul_y.operation = "MULTIPLY"
    mul_y.location = (-420, -640)
    links.new(dy_abs.outputs["Value"], mul_y.inputs[0])
    mul_y.inputs[1].default_value = (2.0 * math.pi) / 0.036

    cos_y = nodes.new("ShaderNodeMath")
    cos_y.operation = "COSINE"
    cos_y.location = (-240, -640)
    links.new(mul_y.outputs["Value"], cos_y.inputs[0])

    # Cool deep charcoal-slate color ramp (#141A24 trough -> #2E394A convex slate roll)
    giwa_ramp = nodes.new("ShaderNodeValToRGB")
    giwa_ramp.location = (-220, -380)
    giwa_ramp.color_ramp.elements[0].position = 0.15
    giwa_ramp.color_ramp.elements[0].color = C.hex_to_linear_rgba("#141B25", 1.0)
    giwa_ramp.color_ramp.elements[1].position = 0.88
    giwa_ramp.color_ramp.elements[1].color = C.hex_to_linear_rgba("#2F3B4D", 1.0)
    links.new(roll_01.outputs["Result"], giwa_ramp.inputs["Fac"])

    col_out = giwa_ramp.outputs["Color"]

    # Crisp circular off-white lime `와구토` round end-cap dots at eave edge (`|oy - y_mid| > 0.104`)
    if enable_waguto_dots:
        # dx_term = (1 - cos_x) * (rib_pitch / (2*pi))^2 * 2 ~ radial x^2 around each rib center
        one_minus_cos = nodes.new("ShaderNodeMath")
        one_minus_cos.operation = "SUBTRACT"
        one_minus_cos.location = (-420, -840)
        one_minus_cos.inputs[0].default_value = 1.0
        links.new(cos_x.outputs["Value"], one_minus_cos.inputs[1])

        dx2 = nodes.new("ShaderNodeMath")
        dx2.operation = "MULTIPLY"
        dx2.location = (-240, -840)
        links.new(one_minus_cos.outputs["Value"], dx2.inputs[0])
        dx2.inputs[1].default_value = 2.0 * ((float(rib_pitch) / (2.0 * math.pi)) ** 2)

        dz = nodes.new("ShaderNodeMath")
        dz.operation = "SUBTRACT"
        dz.location = (-420, -1000)
        links.new(sep_p.outputs["Z"], dz.inputs[0])
        dz.inputs[1].default_value = float(z_eave_dot)

        dz2 = nodes.new("ShaderNodeMath")
        dz2.operation = "MULTIPLY"
        dz2.location = (-240, -1000)
        links.new(dz.outputs["Value"], dz2.inputs[0])
        links.new(dz.outputs["Value"], dz2.inputs[1])

        r2 = nodes.new("ShaderNodeMath")
        r2.operation = "ADD"
        r2.location = (-60, -920)
        links.new(dx2.outputs["Value"], r2.inputs[0])
        links.new(dz2.outputs["Value"], r2.inputs[1])

        # Circular dot radius ~ 12.5mm (r^2 = 0.000156)
        dot_circle = nodes.new("ShaderNodeMapRange")
        dot_circle.location = (120, -920)
        dot_circle.inputs["From Min"].default_value = 0.000135
        dot_circle.inputs["From Max"].default_value = 0.000195
        dot_circle.inputs["To Min"].default_value = 1.0
        dot_circle.inputs["To Max"].default_value = 0.0
        links.new(r2.outputs["Value"], dot_circle.inputs["Value"])

        # Gate strictly to front & back eave tip band (`|oy - y_mid| > 0.105`) and within `|ox| < 0.36`
        eave_gate = nodes.new("ShaderNodeMapRange")
        eave_gate.location = (120, -1100)
        eave_gate.inputs["From Min"].default_value = 0.104
        eave_gate.inputs["From Max"].default_value = 0.108
        eave_gate.inputs["To Min"].default_value = 0.0
        eave_gate.inputs["To Max"].default_value = 1.0
        links.new(dy_abs.outputs["Value"], eave_gate.inputs["Value"])

        abs_ox = nodes.new("ShaderNodeMath")
        abs_ox.operation = "ABSOLUTE"
        abs_ox.location = (-60, -1260)
        links.new(sep_p.outputs["X"], abs_ox.inputs[0])

        x_gate = nodes.new("ShaderNodeMapRange")
        x_gate.location = (120, -1260)
        x_gate.inputs["From Min"].default_value = 0.358
        x_gate.inputs["From Max"].default_value = 0.366
        x_gate.inputs["To Min"].default_value = 1.0
        x_gate.inputs["To Max"].default_value = 0.0
        links.new(abs_ox.outputs["Value"], x_gate.inputs["Value"])

        d1 = nodes.new("ShaderNodeMath")
        d1.operation = "MULTIPLY"
        d1.location = (320, -1000)
        links.new(dot_circle.outputs["Result"], d1.inputs[0])
        links.new(eave_gate.outputs["Result"], d1.inputs[1])

        d2 = nodes.new("ShaderNodeMath")
        d2.operation = "MULTIPLY"
        d2.location = (490, -1080)
        links.new(d1.outputs["Value"], d2.inputs[0])
        links.new(x_gate.outputs["Result"], d2.inputs[1])

        waguto_mix = nodes.new("ShaderNodeMix")
        waguto_mix.data_type = "RGBA"
        waguto_mix.blend_type = "MIX"
        waguto_mix.location = (420, -360)
        links.new(d2.outputs["Value"], waguto_mix.inputs["Factor"])
        links.new(col_out, waguto_mix.inputs[6])
        waguto_mix.inputs[7].default_value = C.hex_to_linear_rgba("#E4E9F0", 1.0)
        col_out = waguto_mix.outputs[2]

    links.new(col_out, bsdf.inputs["Base Color"])

    # Combine roll wave + lateral tile overlap into procedural Bump
    lap_scaled = nodes.new("ShaderNodeMapRange")
    lap_scaled.location = (-60, -640)
    lap_scaled.inputs["From Min"].default_value = -1.0
    lap_scaled.inputs["From Max"].default_value = 1.0
    lap_scaled.inputs["To Min"].default_value = 0.0
    lap_scaled.inputs["To Max"].default_value = 0.28
    links.new(cos_y.outputs["Value"], lap_scaled.inputs["Value"])

    giwa_h = nodes.new("ShaderNodeMath")
    giwa_h.operation = "ADD"
    giwa_h.location = (120, -540)
    links.new(roll_01.outputs["Result"], giwa_h.inputs[0])
    links.new(lap_scaled.outputs["Result"], giwa_h.inputs[1])

    bump_node = next((n for n in nodes if n.type == "BUMP"), None)
    if bump_node is not None:
        links.new(giwa_h.outputs["Value"], bump_node.inputs["Height"])
        bump_node.inputs["Strength"].default_value = 0.36
        bump_node.inputs["Distance"].default_value = 0.022


def _build_main_battered_body(
    mat_wall_granite: bpy.types.Material,
    mat_plinth_granite: bpy.types.Material,
    mat_walkway_granite: bpy.types.Material,
    mat_mortar: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build a 100% closed watertight 2-manifold mesh combining:
      - Stepped & chamfered dressed granite plinth (0.97m x 0.97m, z = 0.000..0.102)
      - Smooth continuous coplanar battered `장대석` wall body (`z = 0.102..0.690`,
        `half_xy: 0.420 -> 0.350`) so ~7 horizontal courses x 4.5 blocks tile seamlessly
      - 2 real 3D recessed rectangular weep holes (`x = +-0.180`) on the upper outer (-Y) wall
      - Projecting beveled `미석` stringcourse cornice + top `회곽도` flagstone walkway deck
    Exact budget: 92 triangles.
    """
    bm = bmesh.new()
    # Material slots:
    #   0: mat_wall_granite (7-course x 4.5-block ashlar + weep-hole damp streaks)
    #   1: mat_plinth_granite (large foundation & cornice blocks)
    #   2: mat_walkway_granite (crisp dark-grouted horizontal flagstones)
    #   3: mat_mortar (deep recessed weep-hole & cornice underside shadow)

    # Exact linear batter at z = 0.548 between (0.420 @ 0.102) and (0.350 @ 0.690):
    h_split = 0.420 - (0.420 - 0.350) * ((0.548 - 0.102) / (0.690 - 0.102))

    lower_rings: List[Tuple[float, float, int]] = [
        (0.485, 0.000, 1),    # Plinth vertical foundation blocks
        (0.485, 0.084, 2),    # Plinth upper chamfer
        (0.468, 0.102, 2),    # Plinth terrace flagstone ledge
        (0.420, 0.102, 0),    # Battered wall lower span (z: 0.102 -> 0.548)
        (h_split, 0.548, 0),  # Coplanar split ring for upper weep-hole band
    ]

    upper_rings: List[Tuple[float, float, int]] = [
        (0.350, 0.690, 3),    # Cornice overhang dark shadow underside
        (0.374, 0.702, 1),    # Cornice crisp dressed granite fascia
        (0.374, 0.732, 2),    # Top walkway deck rim
    ]

    def _make_ring(h: float, z: float) -> List[bmesh.types.BMVert]:
        return [
            bm.verts.new((-h, -h, z)),
            bm.verts.new((+h, -h, z)),
            bm.verts.new((+h, +h, z)),
            bm.verts.new((-h, +h, z)),
        ]

    low_v = [_make_ring(h, z) for h, z, _ in lower_rings]
    up_v = [_make_ring(h, z) for h, z, _ in upper_rings]

    # Bottom cap at exact z = 0.000 (-Z normal)
    bm.faces.new((low_v[0][0], low_v[0][3], low_v[0][2], low_v[0][1])).material_index = 1

    for r_i in range(len(low_v) - 1):
        mat_i = lower_rings[r_i][2]
        ra, rb = low_v[r_i], low_v[r_i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k])).material_index = mat_i

    # Upper battered band (z = 0.548 -> 0.690): +X, +Y, -X are coplanar quads
    c_bot = low_v[-1]
    c_top = up_v[0]
    for k in (1, 2, 3):
        nk = (k + 1) % 4
        bm.faces.new((c_bot[k], c_bot[nk], c_top[nk], c_top[k])).material_index = 0

    # Front (-Y) upper band with 2 real recessed weep holes centered at x = +-0.180
    z_b, y_b = 0.548, -h_split
    z_t, y_t = 0.690, -0.350

    def _y_front(z_val: float) -> float:
        t = (z_val - z_b) / (z_t - z_b)
        return y_b + t * (y_t - y_b)

    z_d0, z_d1 = 0.618, 0.674
    y_d0, y_d1 = _y_front(z_d0), _y_front(z_d1)
    hole_spans = [(-0.199, -0.161), (+0.161, +0.199)]

    sill_pts: List[bmesh.types.BMVert] = []
    lint_pts: List[bmesh.types.BMVert] = []
    for xa, xb in hole_spans:
        vb_a = bm.verts.new((xa, y_d0, z_d0))
        vb_b = bm.verts.new((xb, y_d0, z_d0))
        vt_a = bm.verts.new((xa, y_d1, z_d1))
        vt_b = bm.verts.new((xb, y_d1, z_d1))
        sill_pts.extend([vb_a, vb_b])
        lint_pts.extend([vt_a, vt_b])

        depth_y = 0.046
        ib_a = bm.verts.new((xa, y_d0 + depth_y, z_d0))
        ib_b = bm.verts.new((xb, y_d0 + depth_y, z_d0))
        it_a = bm.verts.new((xa, y_d1 + depth_y, z_d1))
        it_b = bm.verts.new((xb, y_d1 + depth_y, z_d1))

        bm.faces.new((vb_a, vb_b, ib_b, ib_a)).material_index = 3
        bm.faces.new((vt_b, vt_a, it_a, it_b)).material_index = 3
        bm.faces.new((vt_a, vb_a, ib_a, it_a)).material_index = 3
        bm.faces.new((vb_b, vt_b, it_b, ib_b)).material_index = 3
        bm.faces.new((ib_a, ib_b, it_b, it_a)).material_index = 3

    v_bl, v_br = c_bot[0], c_bot[1]
    v_tl, v_tr = c_top[0], c_top[1]

    bm.faces.new((v_bl, sill_pts[0], lint_pts[0], v_tl)).material_index = 0
    bm.faces.new((sill_pts[1], sill_pts[2], lint_pts[2], lint_pts[1])).material_index = 0
    bm.faces.new((sill_pts[3], v_br, v_tr, lint_pts[3])).material_index = 0

    bm.faces.new((v_bl, sill_pts[1], sill_pts[0])).material_index = 0
    bm.faces.new((v_bl, sill_pts[2], sill_pts[1])).material_index = 0
    bm.faces.new((v_bl, v_br, sill_pts[2])).material_index = 0
    bm.faces.new((v_br, sill_pts[3], sill_pts[2])).material_index = 0

    bm.faces.new((v_tl, lint_pts[0], lint_pts[1])).material_index = 0
    bm.faces.new((v_tl, lint_pts[1], lint_pts[2])).material_index = 0
    bm.faces.new((v_tl, lint_pts[2], v_tr)).material_index = 0
    bm.faces.new((v_tr, lint_pts[2], lint_pts[3])).material_index = 0

    for r_i in range(len(up_v) - 1):
        mat_i = upper_rings[r_i][2]
        ra, rb = up_v[r_i], up_v[r_i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k])).material_index = mat_i

    # Top flagstone walkway platform cap (+Z normal)
    top_r = up_v[-1]
    bm.faces.new((top_r[0], top_r[1], top_r[2], top_r[3])).material_index = 2

    return C.create_mesh_obj(
        "wall_stone_body",
        bm,
        material=[mat_wall_granite, mat_plinth_granite, mat_walkway_granite, mat_mortar],
    )


def _build_rear_curb_and_spouts(
    mat_plinth_granite: bpy.types.Material,
    mat_mortar: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build the rear (+Y) raised granite walkway curb (`연석`, 12 tris) and
    2 chunky carved granite square-cheeked U-channel water spouts (`누수구`, 2 x 28 = 56 tris)
    aligned at x = +-0.180 to match the damp drip streaks.
    """
    objs: List[bpy.types.Object] = []

    bm_curb = bmesh.new()
    x0, x1 = -0.370, +0.370
    yb0, yb1 = +0.316, +0.370
    yt0, yt1 = +0.319, +0.368
    zb, zt = 0.728, 0.770

    cb = [
        bm_curb.verts.new((x0, yb0, zb)),
        bm_curb.verts.new((x1, yb0, zb)),
        bm_curb.verts.new((x1, yb1, zb)),
        bm_curb.verts.new((x0, yb1, zb)),
    ]
    ct = [
        bm_curb.verts.new((x0, yt0, zt)),
        bm_curb.verts.new((x1, yt0, zt)),
        bm_curb.verts.new((x1, yt1, zt)),
        bm_curb.verts.new((x0, yt1, zt)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm_curb.faces.new((cb[k], cb[nk], ct[nk], ct[k])).material_index = 0
    bm_curb.faces.new((cb[0], cb[3], cb[2], cb[1])).material_index = 0
    bm_curb.faces.new((ct[0], ct[1], ct[2], ct[3])).material_index = 0
    objs.append(C.create_mesh_obj("wall_rear_curb", bm_curb, material=[mat_plinth_granite]))

    for idx, cx in enumerate((-0.180, +0.180)):
        bm_s = bmesh.new()
        hw_o = 0.036
        hw_i = 0.016
        y_in, y_out = +0.338, +0.410

        def _u_ring(yy: float, zb_v: float, zf_v: float, zt_v: float) -> List[bmesh.types.BMVert]:
            return [
                bm_s.verts.new((cx - hw_o, yy, zb_v)),
                bm_s.verts.new((cx + hw_o, yy, zb_v)),
                bm_s.verts.new((cx + hw_o, yy, zt_v)),
                bm_s.verts.new((cx + hw_i, yy, zt_v)),
                bm_s.verts.new((cx + hw_i, yy, zf_v)),
                bm_s.verts.new((cx - hw_i, yy, zf_v)),
                bm_s.verts.new((cx - hw_i, yy, zt_v)),
                bm_s.verts.new((cx - hw_o, yy, zt_v)),
            ]

        p_in = _u_ring(y_in, zb_v=0.618, zf_v=0.648, zt_v=0.676)
        p_out = _u_ring(y_out, zb_v=0.632, zf_v=0.644, zt_v=0.672)

        side_mats = [0, 0, 0, 1, 1, 1, 0, 0]
        for k in range(8):
            nk = (k + 1) % 8
            bm_s.faces.new((p_in[nk], p_in[k], p_out[k], p_out[nk])).material_index = side_mats[k]

        bm_s.faces.new((p_out[0], p_out[5], p_out[6], p_out[7])).material_index = 0
        bm_s.faces.new((p_out[0], p_out[1], p_out[4], p_out[5])).material_index = 0
        bm_s.faces.new((p_out[1], p_out[2], p_out[3], p_out[4])).material_index = 0

        bm_s.faces.new((p_in[0], p_in[7], p_in[6], p_in[5])).material_index = 0
        bm_s.faces.new((p_in[0], p_in[5], p_in[4], p_in[1])).material_index = 0
        bm_s.faces.new((p_in[1], p_in[4], p_in[3], p_in[2])).material_index = 0

        objs.append(C.create_mesh_obj(
            f"wall_rear_spout_{idx}",
            bm_s,
            material=[mat_plinth_granite, mat_mortar],
        ))

    return objs


def _build_perforated_parapet(
    mat_plinth_granite: bpy.types.Material,
    mat_brick: bpy.types.Material,
    mat_mortar: bpy.types.Material,
) -> bpy.types.Object:
    """
    Build a 100% closed watertight genus-4 manifold parapet (`여장`) along the -Y edge:
      - Lower dressed pale granite foundation strip (`여장 지대석`, z = 0.728..0.758)
      - Cool dark `전돌` brick parapet wall (`흑벽돌 여장`, z = 0.758..0.962)
      - 4 rectangular through-cut `총안` firing loopholes (z = 0.806..0.882)
    Exact budget: 100 triangles.
    """
    bm = bmesh.new()
    x0, x1 = -0.368, +0.368
    yf, yb = -0.368, -0.192
    z_base0, z_brick0, z_top = 0.728, 0.758, 0.962
    z_h0, z_h1 = 0.806, 0.882

    b0 = [
        bm.verts.new((x0, yf, z_base0)),
        bm.verts.new((x1, yf, z_base0)),
        bm.verts.new((x1, yb, z_base0)),
        bm.verts.new((x0, yb, z_base0)),
    ]
    b1 = [
        bm.verts.new((x0, yf, z_brick0)),
        bm.verts.new((x1, yf, z_brick0)),
        bm.verts.new((x1, yb, z_brick0)),
        bm.verts.new((x0, yb, z_brick0)),
    ]
    t0 = [
        bm.verts.new((x0, yf, z_top)),
        bm.verts.new((x1, yf, z_top)),
        bm.verts.new((x1, yb, z_top)),
        bm.verts.new((x0, yb, z_top)),
    ]

    bm.faces.new((b0[0], b0[3], b0[2], b0[1])).material_index = 0
    bm.faces.new((t0[0], t0[1], t0[2], t0[3])).material_index = 1

    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((b0[k], b0[nk], b1[nk], b1[k])).material_index = 0

    bm.faces.new((b1[1], b1[2], t0[2], t0[1])).material_index = 1
    bm.faces.new((b1[3], b1[0], t0[0], t0[3])).material_index = 1

    loophole_centers = (-0.231, -0.077, +0.077, +0.231)
    half_lw = 0.028

    f_sill: List[bmesh.types.BMVert] = []
    f_lint: List[bmesh.types.BMVert] = []
    r_sill: List[bmesh.types.BMVert] = []
    r_lint: List[bmesh.types.BMVert] = []

    for cx in loophole_centers:
        xa, xb = cx - half_lw, cx + half_lw
        fs_a = bm.verts.new((xa, yf, z_h0))
        fs_b = bm.verts.new((xb, yf, z_h0))
        fl_a = bm.verts.new((xa, yf, z_h1))
        fl_b = bm.verts.new((xb, yf, z_h1))

        rs_a = bm.verts.new((xa, yb, z_h0))
        rs_b = bm.verts.new((xb, yb, z_h0))
        rl_a = bm.verts.new((xa, yb, z_h1))
        rl_b = bm.verts.new((xb, yb, z_h1))

        f_sill.extend([fs_a, fs_b])
        f_lint.extend([fl_a, fl_b])
        r_sill.extend([rs_a, rs_b])
        r_lint.extend([rl_a, rl_b])

        bm.faces.new((fs_a, fs_b, rs_b, rs_a)).material_index = 1
        bm.faces.new((fl_b, fl_a, rl_a, rl_b)).material_index = 2
        bm.faces.new((fl_a, fs_a, rs_a, rl_a)).material_index = 2
        bm.faces.new((fs_b, fl_b, rl_b, rs_b)).material_index = 2

    def _stitch_4hole_face(
        v_bl: bmesh.types.BMVert,
        v_br: bmesh.types.BMVert,
        v_tr: bmesh.types.BMVert,
        v_tl: bmesh.types.BMVert,
        s_pts: Sequence[bmesh.types.BMVert],
        l_pts: Sequence[bmesh.types.BMVert],
        flip: bool,
    ) -> None:
        def _f(verts):
            bm.faces.new(tuple(reversed(verts)) if flip else verts).material_index = 1

        _f((v_bl, s_pts[0], l_pts[0], v_tl))
        _f((s_pts[1], s_pts[2], l_pts[2], l_pts[1]))
        _f((s_pts[3], s_pts[4], l_pts[4], l_pts[3]))
        _f((s_pts[5], s_pts[6], l_pts[6], l_pts[5]))
        _f((s_pts[7], v_br, v_tr, l_pts[7]))

        _f((v_bl, s_pts[1], s_pts[0]))
        _f((v_bl, s_pts[2], s_pts[1]))
        _f((v_bl, s_pts[3], s_pts[2]))
        _f((v_bl, s_pts[4], s_pts[3]))
        _f((v_bl, v_br, s_pts[4]))
        _f((v_br, s_pts[5], s_pts[4]))
        _f((v_br, s_pts[6], s_pts[5]))
        _f((v_br, s_pts[7], s_pts[6]))

        _f((v_tl, l_pts[0], l_pts[1]))
        _f((v_tl, l_pts[1], l_pts[2]))
        _f((v_tl, l_pts[2], l_pts[3]))
        _f((v_tl, l_pts[3], l_pts[4]))
        _f((v_tl, l_pts[4], v_tr))
        _f((v_tr, l_pts[4], l_pts[5]))
        _f((v_tr, l_pts[5], l_pts[6]))
        _f((v_tr, l_pts[6], l_pts[7]))

    _stitch_4hole_face(b1[0], b1[1], t0[1], t0[0], f_sill, f_lint, flip=False)
    _stitch_4hole_face(b1[3], b1[2], t0[2], t0[3], r_sill, r_lint, flip=True)

    return C.create_mesh_obj(
        "wall_parapet_perforated",
        bm,
        material=[mat_plinth_granite, mat_brick, mat_mortar],
    )


def _build_giwa_parapet_roof(
    mat_giwa: bpy.types.Material,
    mat_waguto_lime: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build the authentic `흑기와 맞배지붕` parapet coping:
      1. Compact `암키와` gable roof deck (`16 tris`)
      2. Sweeping upturned `용마루` central ridge with off-white lime-mortar cheeks (`16 tris`)
      3. 9 sculpted 3D `수키와` roll-tile ribs (`k * 0.084` for k=-4..+4) phase-locked with
         the procedural giwa roll waves and 9 circular off-white `와구토` round eave dots
         (`9 x 10 = 90 tris`)
    Exact budget: 122 triangles, 100% closed watertight manifold parts.
    """
    objs: List[bpy.types.Object] = []

    y_mid = -0.280
    y_f = -0.388
    y_b = -0.172

    # 1. Compact `암키와` gable roof deck (16 tris)
    bm_r = bmesh.new()
    xr0, xr1 = -0.384, +0.384
    prof_yz = [
        (y_f, 0.958),   # 0: front soffit eave
        (y_b, 0.958),   # 1: rear soffit eave
        (y_b, 0.976),   # 2: rear top eave
        (y_mid, 1.022), # 3: ridge apex
        (y_f, 0.976),   # 4: front top eave
    ]
    v_left = [bm_r.verts.new((xr0, yy, zz)) for yy, zz in prof_yz]
    v_right = [bm_r.verts.new((xr1, yy, zz)) for yy, zz in prof_yz]

    # Front/back fascia & top slopes use mat_giwa (slot 0, which renders circular white
    # `와구토` dots along the eave edge); underside soffit & gable mortar cheeks use slot 1.
    slope_mats = [1, 0, 0, 0, 0]
    for k in range(5):
        nk = (k + 1) % 5
        bm_r.faces.new((v_left[k], v_right[k], v_right[nk], v_left[nk])).material_index = slope_mats[k]

    bm_r.faces.new((v_left[0], v_left[4], v_left[3], v_left[1])).material_index = 1
    bm_r.faces.new((v_left[1], v_left[3], v_left[2])).material_index = 1

    bm_r.faces.new((v_right[0], v_right[1], v_right[3], v_right[4])).material_index = 1
    bm_r.faces.new((v_right[1], v_right[2], v_right[3])).material_index = 1

    objs.append(C.create_mesh_obj("wall_giwa_deck", bm_r, material=[mat_giwa, mat_waguto_lime]))

    # 2. Sweeping upturned `용마루` central ridge (16 tris)
    bm_m = bmesh.new()
    xm_l, xm_r = -0.391, +0.391
    hw_bot, hw_top = 0.019, 0.016
    z_rb = 1.012
    z_rt_mid = 1.048
    z_rt_end = 1.066

    lb_f = bm_m.verts.new((xm_l, y_mid - hw_bot, z_rb))
    lb_r = bm_m.verts.new((xm_l, y_mid + hw_bot, z_rb))
    lt_r = bm_m.verts.new((xm_l, y_mid + hw_top, z_rt_end))
    lt_f = bm_m.verts.new((xm_l, y_mid - hw_top, z_rt_end))

    mt_r = bm_m.verts.new((0.0, y_mid + hw_top, z_rt_mid))
    mt_f = bm_m.verts.new((0.0, y_mid - hw_top, z_rt_mid))

    rb_f = bm_m.verts.new((xm_r, y_mid - hw_bot, z_rb))
    rb_r = bm_m.verts.new((xm_r, y_mid + hw_bot, z_rb))
    rt_r = bm_m.verts.new((xm_r, y_mid + hw_top, z_rt_end))
    rt_f = bm_m.verts.new((xm_r, y_mid - hw_top, z_rt_end))

    bm_m.faces.new((lb_f, rb_f, rb_r, lb_r)).material_index = 0
    bm_m.faces.new((lt_f, mt_f, mt_r, lt_r)).material_index = 0
    bm_m.faces.new((mt_f, rt_f, rt_r, mt_r)).material_index = 0
    bm_m.faces.new((lb_f, mt_f, lt_f)).material_index = 1
    bm_m.faces.new((lb_f, rb_f, rt_f, mt_f)).material_index = 1
    bm_m.faces.new((lb_r, lt_r, mt_r)).material_index = 1
    bm_m.faces.new((lb_r, mt_r, rt_r, rb_r)).material_index = 1
    bm_m.faces.new((lb_f, lt_f, lt_r, lb_r)).material_index = 0
    bm_m.faces.new((rb_f, rb_r, rt_r, rt_f)).material_index = 0

    objs.append(C.create_mesh_obj("wall_giwa_yongmaru", bm_m, material=[mat_giwa, mat_waguto_lime]))

    # 3. Nine sculpted 3D `수키와` roll-tile ribs (`k * 0.084` for k = -4..+4, 9 x 10 = 90 tris)
    rib_xs = tuple(k * 0.084 for k in range(-4, 5))
    hw_rib = 0.017
    yf_rib, yb_rib = -0.394, -0.166
    z_keel = 0.966
    z_eave_top = 0.990
    z_apex_top = 1.035

    for idx, rx in enumerate(rib_xs):
        bm_t = bmesh.new()
        fl = bm_t.verts.new((rx - hw_rib, yf_rib, z_keel))
        fr = bm_t.verts.new((rx + hw_rib, yf_rib, z_keel))
        ft = bm_t.verts.new((rx, yf_rib, z_eave_top))

        mt = bm_t.verts.new((rx, y_mid, z_apex_top))

        bl = bm_t.verts.new((rx - hw_rib, yb_rib, z_keel))
        br = bm_t.verts.new((rx + hw_rib, yb_rib, z_keel))
        bt = bm_t.verts.new((rx, yb_rib, z_eave_top))

        bm_t.faces.new((fl, fr, br, bl)).material_index = 0
        # Front & rear end-caps use mat_giwa (whose circular radial `와구토` mask paints
        # crisp round off-white lime dots right at each rib center!)
        bm_t.faces.new((fl, ft, fr)).material_index = 0
        bm_t.faces.new((br, bt, bl)).material_index = 0
        bm_t.faces.new((fl, mt, ft)).material_index = 0
        bm_t.faces.new((fl, bl, mt)).material_index = 0
        bm_t.faces.new((bl, bt, mt)).material_index = 0
        bm_t.faces.new((fr, ft, mt)).material_index = 0
        bm_t.faces.new((fr, mt, br)).material_index = 0
        bm_t.faces.new((br, mt, bt)).material_index = 0

        objs.append(C.create_mesh_obj(
            f"wall_sukiwa_rib_{idx}",
            bm_t,
            material=[mat_giwa],
        ))

    return objs


def build_wall_stone(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """
    Build, ground, render contact sheet (optional), export, and verify `wall_stone` GLB.
    """
    C.reset_scene()

    # 1. Battered wall granite: cool-compensated pale Joseon granite (#B8B7B0-#CECDC6 under sun),
    #    ~7 horizontal courses high (row_h=0.084 over 0.588m) x ~4.5 blocks wide (brick_w=0.172),
    #    fine mineral speckle, deep dark mortar crevices, and vertical weep-hole weathering streaks.
    mat_wall_granite = C.custom_pbr_material(
        "joseon_wall_granite_cool",
        base_hex="#C4CED9",
        metallic=0.02,
        roughness=0.79,
        noise_scale=24.0,
        color_var=0.22,
        rough_var=0.14,
        bump_strength=0.30,
        voronoi_mix=0.46,
    )
    _augment_granite_masonry_shader(
        mat_wall_granite,
        col1_hex="#D6DFEA",
        col2_hex="#9EA8B5",
        mortar_hex="#32363C",
        brick_w=0.172,
        row_h=0.084,
        mortar_size=0.0095,
        color_mix=0.82,
        bump_strength=0.44,
        add_weathering_streaks=True,
        uv_offset_y=-0.102,
    )

    # 2. Dressed plinth, cornice, curb, & spout granite: larger foundation ashlar blocks
    mat_plinth_granite = C.custom_pbr_material(
        "joseon_plinth_granite_cool",
        base_hex="#C9D3DE",
        metallic=0.02,
        roughness=0.77,
        noise_scale=22.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.28,
        voronoi_mix=0.44,
    )
    _augment_granite_masonry_shader(
        mat_plinth_granite,
        col1_hex="#DCE5F0",
        col2_hex="#A8B2BF",
        mortar_hex="#34383E",
        brick_w=0.235,
        row_h=0.115,
        mortar_size=0.010,
        color_mix=0.80,
        bump_strength=0.40,
        add_weathering_streaks=False,
    )

    # 3. Top walkway platform & plinth terrace flagstones: crisp dark-grouted paving slabs
    mat_walkway_granite = C.custom_pbr_material(
        "joseon_walkway_flagstone_cool",
        base_hex="#C7D1DC",
        metallic=0.02,
        roughness=0.78,
        noise_scale=24.0,
        color_var=0.22,
        rough_var=0.14,
        bump_strength=0.32,
        voronoi_mix=0.48,
    )
    _augment_granite_masonry_shader(
        mat_walkway_granite,
        col1_hex="#DAE3EE",
        col2_hex="#9FA9B6",
        mortar_hex="#2B2F35",
        brick_w=0.165,
        row_h=0.110,
        mortar_size=0.0115,
        color_mix=0.84,
        bump_strength=0.46,
        add_weathering_streaks=False,
    )

    # 4. Deep cavity shadow mortar
    mat_mortar = C.custom_pbr_material(
        "joseon_stone_mortar_shadow",
        base_hex="#2A2D32",
        metallic=0.02,
        roughness=0.92,
        noise_scale=22.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.26,
        voronoi_mix=0.42,
    )

    # 5. Cool dark `전돌` parapet brick with crisp light-grey lime mortar courses
    mat_parapet_brick = C.custom_pbr_material(
        "joseon_jeondol_brick_cool",
        base_hex="#39414C",
        metallic=0.04,
        roughness=0.82,
        noise_scale=28.0,
        color_var=0.20,
        rough_var=0.14,
        bump_strength=0.28,
        voronoi_mix=0.36,
    )
    _augment_granite_masonry_shader(
        mat_parapet_brick,
        col1_hex="#434C59",
        col2_hex="#2E3540",
        mortar_hex="#8C939E",
        brick_w=0.092,
        row_h=0.032,
        mortar_size=0.0045,
        color_mix=0.72,
        bump_strength=0.34,
        add_weathering_streaks=False,
    )

    # 6. Cool deep charcoal-slate `흑기와` (#262A30 across ALL views) + circular `와구토` dots
    mat_giwa = C.custom_pbr_material(
        "joseon_black_giwa_cool",
        base_hex="#1E2633",
        metallic=0.06,
        roughness=0.48,
        noise_scale=26.0,
        color_var=0.16,
        rough_var=0.12,
        bump_strength=0.24,
        voronoi_mix=0.28,
    )
    _augment_cool_giwa_roof_shader(
        mat_giwa,
        rib_pitch=0.084,
        y_mid=-0.280,
        z_eave_dot=0.977,
        enable_waguto_dots=True,
    )

    # 7. Crisp off-white Korean lime plaster (`백회 와구토 / 용마루 회바름`)
    mat_waguto_lime = C.custom_pbr_material(
        "joseon_waguto_lime",
        base_hex="#C8D0DC",
        metallic=0.02,
        roughness=0.74,
        noise_scale=24.0,
        color_var=0.14,
        rough_var=0.10,
        bump_strength=0.18,
        voronoi_mix=0.24,
    )

    parts: List[bpy.types.Object] = []
    parts.append(_build_main_battered_body(
        mat_wall_granite, mat_plinth_granite, mat_walkway_granite, mat_mortar
    ))
    parts.extend(_build_rear_curb_and_spouts(mat_plinth_granite, mat_mortar))
    parts.append(_build_perforated_parapet(mat_plinth_granite, mat_parapet_brick, mat_mortar))
    parts.extend(_build_giwa_parapet_roof(mat_giwa, mat_waguto_lime))

    wall_obj = C.join_and_ground_meshes(
        parts,
        name=ASSET_ID,
        target_max_tris=MAX_TRIS,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    if out_sheet_path:
        C._base.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[wall_obj],
            title="JOSEON FORTRESS STONE WALL (WALL_STONE 1X1M)",
            subtitle="IMJIN WAR 1592 / COOL GRANITE ASHLAR & SLATE GIWA PARAPET",
            mode="static_ortho",
            max_tris_badge=MAX_TRIS,
        )

    audit = C._base.export_and_verify_glb(
        export_objs=[wall_obj],
        out_glb_path=out_glb_path,
        max_tris=MAX_TRIS,
        required_anims=[],
    )
    return audit


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Joseon 1592 wall_stone 1x1m fortress asset.")
    parser.add_argument("--round", type=int, default=DEFAULT_ROUND, help="Round number for default output naming.")
    parser.add_argument("--out-glb", type=str, default="", help="Output .glb path.")
    parser.add_argument("--out-sheet", type=str, default="", help="Output contact-sheet .png path.")
    parser.add_argument("--no-sheet", action="store_true", help="Skip contact sheet rendering.")
    return parser.parse_args(_extract_cli_args(argv))


if __name__ == "__main__":
    args = _parse_args(sys.argv)
    artifacts_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    out_glb = args.out_glb or os.path.join(artifacts_dir, f"{ASSET_ID}_round_{args.round}.glb")
    out_sheet: Optional[str]
    if args.no_sheet:
        out_sheet = None
    else:
        out_sheet = args.out_sheet or os.path.join(artifacts_dir, f"{ASSET_ID}_round_{args.round}_compare.png")

    build_wall_stone(out_glb_path=out_glb, out_sheet_path=out_sheet)
