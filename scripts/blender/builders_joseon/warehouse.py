#!/usr/bin/env python3
"""
Procedural Blender 5.3.1 Builder for Imjin War (1592) `warehouse` (`조선 사창 · 군량고`) — Round 2.
3x3m Joseon Military Granary & Munitions Logistics Depot matching
`refs/nano_joseon_targets/warehouse_ortho_sheet.png`.

Round 2 Zero-Decimation Architecture (`<= 2,480` native triangles, 0% decimation):
1. Broad, Historically Proportioned Curved Korean `팔작지붕` (Hip-and-Gable Giwa Roof):
   - Lowered upper gable pitch and lengthened main `용마루` ridge so the granary sits broad,
     heavy, and historically Joseon.
   - Smooth concave catenary sag (`현수곡선`) across upper & lower slopes and upward `추녀/처마`
     corner lift (`앙곡 & 안허리곡`).
2. Authentic Dense Dark-Charcoal Korean Giwa (`기와`) Tile Rows (`15` rows per main slope +
   `6` rows per gable skirt = `42` continuous 3D `수키와` rows) + Procedural Horizontal
   Tile-Lap Joints & `수막새` Drip Tips + Tapered Curved `추녀마루` Hip Ridges with `망와` Finials.
3. Framed & Textured `합각벽` Gable Triangles:
   - 3D dark-pine `박공판` inverted-V verge framing boards, `현어` apex drop-pendant, and
     brightly visible recessed cream-terracotta diagonal crisscross `꽃담` lattice shader.
4. Clean Chromatic Material Separation & Neutral-Cool Daylight Contact Sheet:
   - Normal-aware triplanar cool ashlar granite (`#969EA8` with crisp `#454B54` mortar lines),
     warm golden-ochre woven straw rice sacks (`#D19E43`), rich chestnut/red-pine timber walls
     (`#784525`), and unified deep charcoal-slate Giwa roof tiles (`#23272E` / `#2B3039`).
5. Upgraded Iron/Supply Chests (`철괴 상자`):
   - Weathered dark-walnut body (`#413833`), overhanging beveled lid, bold forged-iron U-straps
     (`#788290`, metallic 0.76), and raised front steel lock clasps.
6. Refined Corner Lanterns (`초롱`), Varied Woven Rice Sacks (`쌀가마니`), & Seamless Dark
   Shadow-Catcher Disc with 4 subtle local lantern point lights during studio sheet render.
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
# 1. CUSTOM PROCEDURAL JOSEON SHADERS
# ==============================================================================

def _build_triplanar_ashlar_granite_material(
    name: str,
    base_hex: str = "#969EA8",
    alt_hex: str = "#858D97",
    mortar_hex: str = "#454B54",
) -> bpy.types.Material:
    """
    Cool Korean ashlar granite (`화강암 장대석 & 박석`) with normal-aware triplanar Brick
    mapping: crisp horizontal `장대석` courses on vertical plinth walls and orthogonal
    rectangular `박석` stone paving slabs on the horizontal forecourt deck.
    """
    mat = C.custom_pbr_material(
        name=name,
        base_hex=base_hex,
        metallic=0.02,
        roughness=0.74,
        noise_scale=18.0,
        color_var=0.12,
        rough_var=0.10,
        bump_strength=0.20,
        voronoi_mix=0.28,
        ao_mix=0.08,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    old_bump = next((n for n in nodes if n.type == "BUMP"), None)

    if bsdf and tex_coord:
        geom = nodes.new("ShaderNodeNewGeometry")
        sep_n = nodes.new("ShaderNodeSeparateXYZ")
        links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
        abs_nz = nodes.new("ShaderNodeMath")
        abs_nz.operation = "ABSOLUTE"
        links.new(sep_n.outputs["Z"], abs_nz.inputs[0])
        is_horiz = nodes.new("ShaderNodeMath")
        is_horiz.operation = "GREATER_THAN"
        is_horiz.inputs[1].default_value = 0.55
        links.new(abs_nz.outputs["Value"], is_horiz.inputs[0])

        sep_p = nodes.new("ShaderNodeSeparateXYZ")
        links.new(tex_coord.outputs["Object"], sep_p.inputs["Vector"])

        comb_h = nodes.new("ShaderNodeCombineXYZ")
        links.new(sep_p.outputs["X"], comb_h.inputs["X"])
        links.new(sep_p.outputs["Y"], comb_h.inputs["Y"])

        add_xy = nodes.new("ShaderNodeMath")
        add_xy.operation = "ADD"
        links.new(sep_p.outputs["X"], add_xy.inputs[0])
        links.new(sep_p.outputs["Y"], add_xy.inputs[1])
        mul_z = nodes.new("ShaderNodeMath")
        mul_z.operation = "MULTIPLY"
        mul_z.inputs[1].default_value = 1.65
        links.new(sep_p.outputs["Z"], mul_z.inputs[0])
        comb_v = nodes.new("ShaderNodeCombineXYZ")
        links.new(add_xy.outputs["Value"], comb_v.inputs["X"])
        links.new(mul_z.outputs["Value"], comb_v.inputs["Y"])

        mix_vec = nodes.new("ShaderNodeMix")
        mix_vec.data_type = "VECTOR"
        links.new(is_horiz.outputs["Value"], mix_vec.inputs["Factor"])
        links.new(comb_v.outputs["Vector"], mix_vec.inputs[4])
        links.new(comb_h.outputs["Vector"], mix_vec.inputs[5])

        brick = nodes.new("ShaderNodeTexBrick")
        brick.offset = 0.5
        brick.offset_frequency = 2
        brick.squash = 1.0
        brick.inputs["Scale"].default_value = 3.4
        brick.inputs["Mortar Size"].default_value = 0.026
        brick.inputs["Mortar Smooth"].default_value = 0.15
        brick.inputs["Bias"].default_value = 0.0
        brick.inputs["Brick Width"].default_value = 0.56
        brick.inputs["Row Height"].default_value = 0.28
        c1 = C.hex_to_linear_rgb(base_hex)
        c2 = C.hex_to_linear_rgb(alt_hex)
        cm = C.hex_to_linear_rgb(mortar_hex)
        brick.inputs["Color1"].default_value = (*c1, 1.0)
        brick.inputs["Color2"].default_value = (*c2, 1.0)
        brick.inputs["Mortar"].default_value = (*cm, 1.0)
        links.new(mix_vec.outputs[1], brick.inputs["Vector"])

        old_col = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        if old_col is not None:
            mix_c = nodes.new("ShaderNodeMix")
            mix_c.data_type = "RGBA"
            mix_c.blend_type = "MIX"
            mix_c.inputs["Factor"].default_value = 0.76
            links.new(old_col, mix_c.inputs[6])
            links.new(brick.outputs["Color"], mix_c.inputs[7])
            links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])
        else:
            links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])

        mort_bump = nodes.new("ShaderNodeBump")
        mort_bump.inputs["Strength"].default_value = 0.28
        mort_bump.inputs["Distance"].default_value = 0.02
        links.new(brick.outputs["Fac"], mort_bump.inputs["Height"])
        if old_bump is not None:
            links.new(old_bump.outputs["Normal"], mort_bump.inputs["Normal"])
        links.new(mort_bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_giwa_tile_material(
    name: str,
    base_hex: str = "#242830",
    metallic: float = 0.06,
    roughness: float = 0.47,
) -> bpy.types.Material:
    """
    Deep cool charcoal-slate Korean Giwa (`기와`) material with crisp transverse
    horizontal tile-course overlap joints (`암키와·수키와 마디`) & natural clay-slate sheen.
    """
    mat = C.custom_pbr_material(
        name=name,
        base_hex=base_hex,
        metallic=metallic,
        roughness=roughness,
        noise_scale=24.0,
        color_var=0.12,
        rough_var=0.10,
        bump_strength=0.16,
        voronoi_mix=0.22,
        ao_mix=0.10,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    old_bump = next((n for n in nodes if n.type == "BUMP"), None)

    if bsdf and tex_coord:
        sep = nodes.new("ShaderNodeSeparateXYZ")
        links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

        # Shift X by bldg_cx (+0.30) so symmetric radial tile courses ring evenly down all 4 slopes
        sh_x = nodes.new("ShaderNodeMath")
        sh_x.operation = "ADD"
        sh_x.inputs[1].default_value = 0.30
        links.new(sep.outputs["X"], sh_x.inputs[0])

        abs_x = nodes.new("ShaderNodeMath")
        abs_x.operation = "ABSOLUTE"
        links.new(sh_x.outputs["Value"], abs_x.inputs[0])

        comb = nodes.new("ShaderNodeCombineXYZ")
        links.new(abs_x.outputs["Value"], comb.inputs["X"])
        links.new(sep.outputs["Z"], comb.inputs["Y"])

        wave_lap = nodes.new("ShaderNodeTexWave")
        wave_lap.wave_type = "BANDS"
        wave_lap.bands_direction = "DIAGONAL"
        wave_lap.wave_profile = "SAW"
        wave_lap.inputs["Scale"].default_value = 22.0
        wave_lap.inputs["Distortion"].default_value = 0.18
        wave_lap.inputs["Detail"].default_value = 1.0
        links.new(comb.outputs["Vector"], wave_lap.inputs["Vector"])

        ramp = nodes.new("ShaderNodeValToRGB")
        c_base = C.hex_to_linear_rgb(base_hex)
        c_shadow = C.scale_rgb(c_base, 0.58)
        c_edge = C.scale_rgb(c_base, 1.24)
        ramp.color_ramp.elements[0].position = 0.10
        ramp.color_ramp.elements[0].color = (*c_shadow, 1.0)
        ramp.color_ramp.elements[1].position = 0.85
        ramp.color_ramp.elements[1].color = (*c_edge, 1.0)
        links.new(wave_lap.outputs["Fac"], ramp.inputs["Fac"])

        old_col = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        if old_col is not None:
            mix_c = nodes.new("ShaderNodeMix")
            mix_c.data_type = "RGBA"
            mix_c.blend_type = "MIX"
            mix_c.inputs["Factor"].default_value = 0.66
            links.new(old_col, mix_c.inputs[6])
            links.new(ramp.outputs["Color"], mix_c.inputs[7])
            links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])

        lap_bump = nodes.new("ShaderNodeBump")
        lap_bump.inputs["Strength"].default_value = 0.30
        lap_bump.inputs["Distance"].default_value = 0.015
        links.new(wave_lap.outputs["Fac"], lap_bump.inputs["Height"])
        if old_bump is not None:
            links.new(old_bump.outputs["Normal"], lap_bump.inputs["Normal"])
        links.new(lap_bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_hapgak_lattice_material(
    name: str,
    cream_hex: str = "#E6CEAE",
    terra_hex: str = "#8C5636",
) -> bpy.types.Material:
    """Crisscross diagonal herringbone/lattice masonry shader (`합각벽 꽃담 무늬`)."""
    mat = C.custom_pbr_material(
        name=name,
        base_hex=cream_hex,
        metallic=0.0,
        roughness=0.76,
        noise_scale=18.0,
        color_var=0.08,
        bump_strength=0.14,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    if bsdf and tex_coord:
        sep = nodes.new("ShaderNodeSeparateXYZ")
        links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

        u_add = nodes.new("ShaderNodeMath")
        u_add.operation = "ADD"
        links.new(sep.outputs["X"], u_add.inputs[0])
        links.new(sep.outputs["Z"], u_add.inputs[1])

        v_sub = nodes.new("ShaderNodeMath")
        v_sub.operation = "SUBTRACT"
        links.new(sep.outputs["X"], v_sub.inputs[0])
        links.new(sep.outputs["Z"], v_sub.inputs[1])

        cu = nodes.new("ShaderNodeCombineXYZ")
        links.new(u_add.outputs["Value"], cu.inputs["X"])
        cv = nodes.new("ShaderNodeCombineXYZ")
        links.new(v_sub.outputs["Value"], cv.inputs["X"])

        w1 = nodes.new("ShaderNodeTexWave")
        w1.wave_type = "BANDS"
        w1.bands_direction = "X"
        w1.inputs["Scale"].default_value = 22.0
        links.new(cu.outputs["Vector"], w1.inputs["Vector"])

        w2 = nodes.new("ShaderNodeTexWave")
        w2.wave_type = "BANDS"
        w2.bands_direction = "X"
        w2.inputs["Scale"].default_value = 22.0
        links.new(cv.outputs["Vector"], w2.inputs["Vector"])

        mul_w = nodes.new("ShaderNodeMath")
        mul_w.operation = "MINIMUM"
        links.new(w1.outputs["Fac"], mul_w.inputs[0])
        links.new(w2.outputs["Fac"], mul_w.inputs[1])

        ramp = nodes.new("ShaderNodeValToRGB")
        c_terra = C.hex_to_linear_rgb(terra_hex)
        c_cream = C.hex_to_linear_rgb(cream_hex)
        ramp.color_ramp.elements[0].position = 0.28
        ramp.color_ramp.elements[0].color = (*c_terra, 1.0)
        ramp.color_ramp.elements[1].position = 0.46
        ramp.color_ramp.elements[1].color = (*c_cream, 1.0)
        links.new(mul_w.outputs["Value"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

        bmp = nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.28
        bmp.inputs["Distance"].default_value = 0.015
        links.new(mul_w.outputs["Value"], bmp.inputs["Height"])
        links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _build_pine_plank_material(name: str, base_hex: str = "#7A4626") -> bpy.types.Material:
    """Rich chestnut/red-pine plank wall material with vertical wood-grain bands."""
    mat = C.custom_pbr_material(
        name=name,
        base_hex=base_hex,
        metallic=0.0,
        roughness=0.62,
        noise_scale=18.0,
        color_var=0.18,
        rough_var=0.12,
        bump_strength=0.22,
        voronoi_mix=0.08,
        ao_mix=0.10,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    if bsdf and tex_coord:
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Y"
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = 20.0
        wave.inputs["Distortion"].default_value = 0.9
        wave.inputs["Detail"].default_value = 2.5
        links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])

        ramp = nodes.new("ShaderNodeValToRGB")
        c_dark = C.scale_rgb(C.hex_to_linear_rgb(base_hex), 0.72)
        c_bright = C.scale_rgb(C.hex_to_linear_rgb(base_hex), 1.16)
        ramp.color_ramp.elements[0].position = 0.20
        ramp.color_ramp.elements[0].color = (*c_dark, 1.0)
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (*c_bright, 1.0)
        links.new(wave.outputs["Fac"], ramp.inputs["Fac"])

        old_col = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
        if old_col is not None:
            mix_c = nodes.new("ShaderNodeMix")
            mix_c.data_type = "RGBA"
            mix_c.blend_type = "MIX"
            mix_c.inputs["Factor"].default_value = 0.54
            links.new(old_col, mix_c.inputs[6])
            links.new(ramp.outputs["Color"], mix_c.inputs[7])
            links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])
    return mat


def _build_woven_straw_material(name: str, base_hex: str = "#D19E43") -> bpy.types.Material:
    """Warm golden-ochre woven Korean straw sack (`짚가마니`) shader with cross-weave bump."""
    mat = C.custom_pbr_material(
        name=name,
        base_hex=base_hex,
        metallic=0.0,
        roughness=0.82,
        noise_scale=28.0,
        color_var=0.18,
        rough_var=0.10,
        bump_strength=0.28,
        voronoi_mix=0.16,
        ao_mix=0.08,
        reuse_existing=False,
    )
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    tex_coord = next((n for n in nodes if n.type == "TEX_COORD"), None)
    old_bump = next((n for n in nodes if n.type == "BUMP"), None)
    if bsdf and tex_coord:
        w_x = nodes.new("ShaderNodeTexWave")
        w_x.wave_type = "BANDS"
        w_x.bands_direction = "X"
        w_x.inputs["Scale"].default_value = 34.0
        w_x.inputs["Distortion"].default_value = 0.6
        links.new(tex_coord.outputs["Object"], w_x.inputs["Vector"])

        w_y = nodes.new("ShaderNodeTexWave")
        w_y.wave_type = "BANDS"
        w_y.bands_direction = "Y"
        w_y.inputs["Scale"].default_value = 26.0
        w_y.inputs["Distortion"].default_value = 0.6
        links.new(tex_coord.outputs["Object"], w_y.inputs["Vector"])

        weave_mix = nodes.new("ShaderNodeMath")
        weave_mix.operation = "ADD"
        links.new(w_x.outputs["Fac"], weave_mix.inputs[0])
        links.new(w_y.outputs["Fac"], weave_mix.inputs[1])

        wbump = nodes.new("ShaderNodeBump")
        wbump.inputs["Strength"].default_value = 0.28
        wbump.inputs["Distance"].default_value = 0.012
        links.new(weave_mix.outputs["Value"], wbump.inputs["Height"])
        if old_bump is not None:
            links.new(old_bump.outputs["Normal"], wbump.inputs["Normal"])
        links.new(wbump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ==============================================================================
# 2. ULTRA-CLEAN ZERO-DECIMATION BMESH HELPERS
# ==============================================================================

def _append_box_to_bm(
    bm: bmesh.types.BMesh,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
    drop_bottom: bool = False,
    drop_top: bool = False,
    drop_ends_axis: Optional[str] = None,
    skip_sides: Sequence[int] = (),
) -> None:
    """Append an exact low-triangle box (`4–12` tris) directly into an existing BMesh."""
    hx, hy, hz = 0.5 * size[0], 0.5 * size[1], 0.5 * size[2]
    vb = [
        bm.verts.new((-hx, -hy, -hz)),
        bm.verts.new((+hx, -hy, -hz)),
        bm.verts.new((+hx, +hy, -hz)),
        bm.verts.new((-hx, +hy, -hz)),
    ]
    vt = [
        bm.verts.new((-hx, -hy, +hz)),
        bm.verts.new((+hx, -hy, +hz)),
        bm.verts.new((+hx, +hy, +hz)),
        bm.verts.new((-hx, +hy, +hz)),
    ]
    # Sides: 0=(-Y), 1=(+X), 2=(+Y), 3=(-X)
    side_axes = ["Y", "X", "Y", "X"]
    for k in range(4):
        if k in skip_sides or drop_ends_axis == side_axes[k]:
            continue
        nk = (k + 1) % 4
        bm.faces.new((vb[k], vb[nk], vt[nk], vt[k])).material_index = mat_idx
    if drop_ends_axis != "Z":
        if not drop_top:
            bm.faces.new(vt).material_index = mat_idx
        if not drop_bottom:
            bm.faces.new(list(reversed(vb))).material_index = mat_idx

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=vb + vt)


def _add_clean_box(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    drop_bottom: bool = True,
    top_chamfer: float = 0.0,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Crisp architectural block (`10` tris plain, or `18` tris with top perimeter chamfer)."""
    bm = bmesh.new()
    hx, hy, hz = 0.5 * size[0], 0.5 * size[1], 0.5 * size[2]
    if top_chamfer > 1e-4:
        c = min(top_chamfer, 0.35 * min(size[0], size[1], size[2]))
        vb = [
            bm.verts.new((-hx, -hy, -hz)),
            bm.verts.new((+hx, -hy, -hz)),
            bm.verts.new((+hx, +hy, -hz)),
            bm.verts.new((-hx, +hy, -hz)),
        ]
        vm = [
            bm.verts.new((-hx, -hy, +hz - c)),
            bm.verts.new((+hx, -hy, +hz - c)),
            bm.verts.new((+hx, +hy, +hz - c)),
            bm.verts.new((-hx, +hy, +hz - c)),
        ]
        vt = [
            bm.verts.new((-hx + c, -hy + c, +hz)),
            bm.verts.new((+hx - c, -hy + c, +hz)),
            bm.verts.new((+hx - c, +hy - c, +hz)),
            bm.verts.new((-hx + c, +hy - c, +hz)),
        ]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((vb[k], vb[nk], vm[nk], vm[k]))
            bm.faces.new((vm[k], vm[nk], vt[nk], vt[k]))
        bm.faces.new(vt)
        if not drop_bottom:
            bm.faces.new(list(reversed(vb)))
        rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    else:
        _append_box_to_bm(bm, size=size, center=center, rot_deg=rot_deg, drop_bottom=drop_bottom)
    return C.create_mesh_obj(name, bm, material=material)


def _add_choseok_pillars(
    name: str,
    positions: Sequence[Tuple[float, float]],
    z_base: float,
    z_top: float,
    col_radius: float,
    mat_stone: bpy.types.Material,
    mat_timber: bpy.types.Material,
) -> bpy.types.Object:
    """Batch 10 `초석` granite plinths + 4-sided smooth-shaded `두리기둥` red-pine columns (`180` tris)."""
    bm = bmesh.new()
    stone_h = 0.065
    s0 = col_radius * 1.65
    s1 = col_radius * 1.28
    c_segs = 4
    z0 = z_base + stone_h - 0.004

    for px, py in positions:
        vb = [
            bm.verts.new((px - s0, py - s0, z_base)),
            bm.verts.new((px + s0, py - s0, z_base)),
            bm.verts.new((px + s0, py + s0, z_base)),
            bm.verts.new((px - s0, py + s0, z_base)),
        ]
        vt = [
            bm.verts.new((px - s1, py - s1, z_base + stone_h)),
            bm.verts.new((px + s1, py - s1, z_base + stone_h)),
            bm.verts.new((px + s1, py + s1, z_base + stone_h)),
            bm.verts.new((px - s1, py + s1, z_base + stone_h)),
        ]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((vb[k], vb[nk], vt[nk], vt[k])).material_index = 0
        bm.faces.new(vt).material_index = 0

        r_bot = [
            bm.verts.new((px + col_radius * math.cos(2.0 * math.pi * i / c_segs + 0.785),
                          py + col_radius * math.sin(2.0 * math.pi * i / c_segs + 0.785), z0))
            for i in range(c_segs)
        ]
        r_top = [
            bm.verts.new((px + col_radius * 0.93 * math.cos(2.0 * math.pi * i / c_segs + 0.785),
                          py + col_radius * 0.93 * math.sin(2.0 * math.pi * i / c_segs + 0.785), z_top))
            for i in range(c_segs)
        ]
        for i in range(c_segs):
            ni = (i + 1) % c_segs
            bm.faces.new((r_bot[i], r_bot[ni], r_top[ni], r_top[i])).material_index = 1

    obj = C.create_mesh_obj(name, bm, material=[mat_stone, mat_timber])
    for p in obj.data.polygons:
        p.use_smooth = (p.material_index == 1)
    return obj


def _build_authentic_paljak_roof(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    skirt_w_y: float,
    skirt_d_x: float,
    hapgak_half_y: float,
    hapgak_half_x: float,
    skirt_top_h: float,
    ridge_top_h: float,
    eave_lift: float,
    mat_tile: bpy.types.Material,
    mat_rib: bpy.types.Material,
    mat_ridge: bpy.types.Material,
    mat_soffit: bpy.types.Material,
    mat_hapgak_brick: bpy.types.Material,
    mat_timber: bpy.types.Material,
) -> bpy.types.Object:
    """
    Zero-decimation Broad Curved Korean `팔작지붕` (Hip-and-Gable Dark-Charcoal Giwa Roof):
      - Broad, heavy Joseon granary roof proportions with catenary concave sag (`현수곡선`)
        and swooping corner eave lift (`추녀 앙곡 & 안허리곡`)
      - 42 continuous, un-decimated dark-charcoal 3D `수키와` tile rows (`15` Front + `15` Back
        + `6` Left + `6` Right) aligned smoothly across upper & lower slopes (`ridge -> collar
        -> skirt_mid -> eave`) with `수막새` drip tips
      - Tapered curved `추녀마루` hip ridges ending flush at upturned corners with `망와` finials
      - Brightly visible recessed crisscross-brick `합각벽` gable triangles framed by 3D
        dark-pine `박공판` verge boards & `현어` apex drop-pendant.
    """
    bm = bmesh.new()
    cx, cy = float(center_xy[0]), float(center_xy[1])
    hw_y = 0.5 * float(skirt_w_y)
    hd_x = 0.5 * float(skirt_d_x)
    hy_in = float(hapgak_half_y)
    hx_in = float(hapgak_half_x)
    th = 0.058

    def _append_tapered_ridge(
        pts: Sequence[Vector],
        scales: Sequence[Tuple[float, float]],
        half_w: float,
        r_h: float,
        finial_at_start: bool = False,
        finial_at_end: bool = True,
    ):
        loops = []
        tangs = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            tangs.append(tang)
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            ws, hs = scales[idx]
            vl = bm.verts.new(pt - side * (half_w * ws) + Vector((0.0, 0.0, -0.008)))
            vr = bm.verts.new(pt + side * (half_w * ws) + Vector((0.0, 0.0, -0.008)))
            vc = bm.verts.new(pt + Vector((0.0, 0.0, r_h * hs)))
            loops.append((vl, vr, vc))

        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[0], a[2], b[2], b[0])).material_index = 2
            bm.faces.new((a[2], a[1], b[1], b[2])).material_index = 2
        bm.faces.new((loops[0][0], loops[0][2], loops[0][1])).material_index = 2
        bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2])).material_index = 2

        def _add_mangwa(pt_end: Vector, dir_out: Vector, sc: float):
            fwd = Vector((dir_out.x, dir_out.y, 0.0))
            if fwd.length < 1e-4:
                fwd = Vector((0.0, 1.0, 0.0))
            else:
                fwd.normalize()
            sd = Vector((-fwd.y, fwd.x, 0.0))
            mw = 0.034 * sc
            md = 0.022 * sc
            mh = 0.070 * sc
            p_b = pt_end - fwd * (md * 0.5)
            b0 = bm.verts.new(p_b - sd * mw)
            b1 = bm.verts.new(p_b + sd * mw)
            t1 = bm.verts.new(p_b + sd * (mw * 0.78) + fwd * md + Vector((0.0, 0.0, mh)))
            t0 = bm.verts.new(p_b - sd * (mw * 0.78) + fwd * md + Vector((0.0, 0.0, mh)))
            bk = bm.verts.new(p_b - fwd * md + Vector((0.0, 0.0, mh * 0.45)))
            bm.faces.new((b0, b1, t1, t0)).material_index = 2
            bm.faces.new((b0, t0, bk)).material_index = 2
            bm.faces.new((b1, bk, t1)).material_index = 2
            bm.faces.new((t0, t1, bk)).material_index = 2

        if finial_at_start:
            _add_mangwa(pts[0], -tangs[0], scales[0][1])
        if finial_at_end:
            _add_mangwa(pts[-1], tangs[-1], scales[-1][1])

    def _append_tile_rib(pts: Sequence[Vector], half_w: float = 0.030, rib_h: float = 0.024):
        loops = []
        for idx, p in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-5:
                side = Vector((0.0, 1.0, 0.0))
            else:
                side.normalize()
            vl = bm.verts.new(p - side * half_w + Vector((0.0, 0.0, -0.004)))
            vr = bm.verts.new(p + side * half_w + Vector((0.0, 0.0, -0.004)))
            vc = bm.verts.new(p + Vector((0.0, 0.0, rib_h)))
            loops.append((vl, vr, vc))
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[0], a[2], b[2], b[0])).material_index = 1
            bm.faces.new((a[2], a[1], b[1], b[2])).material_index = 1
        last = loops[-1]
        bm.faces.new((last[0], last[1], last[2])).material_index = 2

    # 1. LOWER 4-SIDED CONCAVE SKIRT ROOF (`8` perimeter stations x `3` radial rings)
    perim_uv = [
        (-1.0, -1.0), (-1.0, 0.0),
        (-1.0, +1.0), (0.0, +1.0),
        (+1.0, +1.0), (+1.0, 0.0),
        (+1.0, -1.0), (0.0, -1.0),
    ]
    n_az = len(perim_uv)
    s_vals = [0.0, 0.48, 1.0]

    def _skirt_pt(ux: float, uy: float, s: float) -> Vector:
        ax, ay = abs(ux), abs(uy)
        corner = (ax ** 1.45) * (ay ** 1.45)
        s_c = max(0.0, s)
        flare = 1.0 + 0.050 * corner * (s_c ** 1.35)
        px = ux * (hx_in + s * (hd_x * flare - hx_in))
        py = uy * (hy_in + s * (hw_y * flare - hy_in))
        sag_z = skirt_top_h * (max(0.0, 1.0 - s) ** 1.58)
        lift_z = eave_lift * (0.14 + 0.92 * corner) * (s_c ** 1.75)
        return Vector((px, py, sag_z + lift_z))

    skirt_top_rings = [
        [bm.verts.new(_skirt_pt(ux, uy, s) + Vector((0.0, 0.0, th))) for ux, uy in perim_uv]
        for s in s_vals
    ]
    skirt_bot_in = [bm.verts.new(_skirt_pt(ux, uy, 0.08) - Vector((0.0, 0.0, 0.055))) for ux, uy in perim_uv]
    skirt_bot_out = [
        bm.verts.new(Vector((_skirt_pt(ux, uy, 1.0).x * 0.985,
                             _skirt_pt(ux, uy, 1.0).y * 0.985,
                             _skirt_pt(ux, uy, 1.0).z - 0.008)))
        for ux, uy in perim_uv
    ]

    for ri in range(len(s_vals) - 1):
        for k in range(n_az):
            nk = (k + 1) % n_az
            bm.faces.new((
                skirt_top_rings[ri][k], skirt_top_rings[ri + 1][k],
                skirt_top_rings[ri + 1][nk], skirt_top_rings[ri][nk],
            )).material_index = 0
    for k in range(n_az):
        nk = (k + 1) % n_az
        bm.faces.new((skirt_bot_in[k], skirt_bot_in[nk], skirt_bot_out[nk], skirt_bot_out[k])).material_index = 3
        bm.faces.new((skirt_bot_out[k], skirt_bot_out[nk], skirt_top_rings[-1][nk], skirt_top_rings[-1][k])).material_index = 2

    # 2. BROAD, LOW-SLUNG CONCAVE UPPER GABLE ROOF (`상부 맞배부`)
    verge_y = hy_in + 0.035
    u_stations_x = [-1.0, -0.50, 0.0, +0.50, +1.0]
    y_stations_u = [-verge_y, 0.0, +verge_y]

    def _upper_pt(tx: float, yy: float) -> Vector:
        ax = abs(tx)
        px = tx * (hx_in + 0.020)
        z_rise = skirt_top_h + (ridge_top_h - skirt_top_h) * (max(0.0, 1.0 - ax) ** 1.50)
        y_frac = (abs(yy) / max(1e-4, verge_y)) ** 2.1
        return Vector((px, yy, z_rise + 0.042 * y_frac))

    up_top = [
        [bm.verts.new(_upper_pt(tx, yy) + Vector((0.0, 0.0, th))) for tx in u_stations_x]
        for yy in y_stations_u
    ]
    for iy in range(len(y_stations_u) - 1):
        for ix in range(len(u_stations_x) - 1):
            bm.faces.new((
                up_top[iy][ix], up_top[iy][ix + 1],
                up_top[iy + 1][ix + 1], up_top[iy + 1][ix],
            )).material_index = 0

    # 3. FRAMED & CRISSCROSS-TEXTURED `합각벽` GABLE TRIANGLES + 3D `박공판` VERGE BOARDS
    for sy_s in (-1.0, +1.0):
        # Shallow recess (`0.022m` behind verge) so crisscross `합각벽` catches bright daylight!
        gy = sy_s * (verge_y - 0.022)
        v_bl = bm.verts.new((-hx_in * 0.98, gy, skirt_top_h - 0.005))
        v_br = bm.verts.new((+hx_in * 0.98, gy, skirt_top_h - 0.005))
        v_ap = bm.verts.new((0.0, gy, ridge_top_h + 0.035))
        bm.faces.new((v_bl, v_br, v_ap) if sy_s > 0 else (v_br, v_bl, v_ap)).material_index = 4

        # Bottom horizontal dark-pine `합각` tie-beam + central kingpost + `현어` apex pendant
        _append_box_to_bm(
            bm, size=(2.0 * hx_in, 0.042, 0.044),
            center=(0.0, gy + sy_s * 0.015, skirt_top_h + 0.014),
            mat_idx=5, drop_ends_axis="X",
        )
        _append_box_to_bm(
            bm, size=(0.044, 0.038, ridge_top_h - skirt_top_h - 0.03),
            center=(0.0, gy + sy_s * 0.014, 0.5 * (skirt_top_h + ridge_top_h)),
            mat_idx=5, drop_ends_axis="Z",
        )
        _append_box_to_bm(
            bm, size=(0.060, 0.045, 0.072),
            center=(0.0, sy_s * (verge_y + 0.004), ridge_top_h + 0.005),
            mat_idx=5,
        )

        # Clean 4-segment dark-pine `박공판` (bargeboard) framing the gable triangle (`16` tris/end)
        vy_out = sy_s * (verge_y + 0.010)
        vy_in = sy_s * (verge_y - 0.022)
        barge_drop = 0.038
        f_top = [bm.verts.new(_upper_pt(tx, vy_out) + Vector((0.0, 0.0, th * 0.45))) for tx in u_stations_x]
        f_bot = [bm.verts.new(_upper_pt(tx, vy_out) - Vector((0.0, 0.0, barge_drop))) for tx in u_stations_x]
        b_bot = [bm.verts.new(_upper_pt(tx, vy_in) - Vector((0.0, 0.0, barge_drop))) for tx in u_stations_x]
        for ix in range(len(u_stations_x) - 1):
            if sy_s > 0:
                bm.faces.new((f_bot[ix + 1], f_bot[ix], f_top[ix], f_top[ix + 1])).material_index = 5
                bm.faces.new((b_bot[ix], b_bot[ix + 1], f_bot[ix + 1], f_bot[ix])).material_index = 5
            else:
                bm.faces.new((f_bot[ix], f_bot[ix + 1], f_top[ix + 1], f_top[ix])).material_index = 5
                bm.faces.new((f_bot[ix], f_bot[ix + 1], b_bot[ix + 1], b_bot[ix])).material_index = 5

    # 4. CURVED & TAPERED GIWA RIDGES (`용마루` + 4 `내림마루` + 4 `추녀마루`) WITH `망와`
    _append_tapered_ridge(
        pts=[
            Vector((0.0, -verge_y - 0.015, _upper_pt(0.0, -verge_y).z + th + 0.012)),
            Vector((0.0, -verge_y * 0.50, _upper_pt(0.0, -verge_y * 0.50).z + th)),
            Vector((0.0, 0.0, _upper_pt(0.0, 0.0).z + th)),
            Vector((0.0, +verge_y * 0.50, _upper_pt(0.0, +verge_y * 0.50).z + th)),
            Vector((0.0, +verge_y + 0.015, _upper_pt(0.0, +verge_y).z + th + 0.012)),
        ],
        scales=[(1.08, 1.12), (0.98, 0.96), (0.95, 0.92), (0.98, 0.96), (1.08, 1.12)],
        half_w=0.054, r_h=0.078,
        finial_at_start=True, finial_at_end=True,
    )

    for sy_s in (-1.0, +1.0):
        vy = sy_s * verge_y
        for sx_s in (-1.0, +1.0):
            _append_tapered_ridge(
                pts=[
                    _upper_pt(sx_s * 0.04, vy) + Vector((0.0, 0.0, th)),
                    _upper_pt(sx_s * 0.52, vy) + Vector((0.0, 0.0, th)),
                    _upper_pt(sx_s * 1.01, vy) + Vector((0.0, 0.0, th + 0.005)),
                ],
                scales=[(0.95, 0.95), (0.90, 0.88), (0.85, 0.85)],
                half_w=0.045, r_h=0.054,
                finial_at_start=False, finial_at_end=False,
            )

    for sy_s in (-1.0, +1.0):
        for sx_s in (-1.0, +1.0):
            _append_tapered_ridge(
                pts=[
                    _skirt_pt(sx_s, sy_s, 0.0) + Vector((0.0, 0.0, th)),
                    _skirt_pt(sx_s, sy_s, 0.45) + Vector((0.0, 0.0, th)),
                    _skirt_pt(sx_s, sy_s, 0.985) + Vector((0.0, 0.0, th + 0.006)),
                ],
                scales=[(1.00, 1.00), (0.82, 0.84), (0.62, 0.68)],
                half_w=0.044, r_h=0.052,
                finial_at_start=False, finial_at_end=True,
            )

    # 5. 40 STRICTLY PARALLEL ZERO-DECIMATION `수키와` TILE ROWS (`14` Front + `14` Back + `6` Left + `6` Right)
    #    Every row runs at exact constant Y (or constant X on gable skirts) with zero S-bend!
    def _uy_at_s(y_target: float, s: float) -> float:
        denom = hy_in + s * (hw_y - hy_in)
        return max(-1.0, min(1.0, y_target / max(1e-4, denom)))

    def _ux_at_s(x_target: float, s: float) -> float:
        denom = hx_in + s * (hd_x - hx_in)
        return max(-1.0, min(1.0, x_target / max(1e-4, denom)))

    n_main_ribs = 14
    for sx_s in (-1.0, +1.0):
        for k in range(n_main_ribs):
            yy = -hw_y * 0.88 + (2.0 * hw_y * 0.88 * k) / float(n_main_ribs - 1)
            ay = abs(yy)
            if ay <= hy_in * 0.96:
                p_top = _upper_pt(sx_s * 0.07, yy) + Vector((0.0, 0.0, th + 0.010))
                p_col = _skirt_pt(sx_s, _uy_at_s(yy, 0.02), 0.02) + Vector((0.0, 0.0, th + 0.018))
                p_mid = _skirt_pt(sx_s, _uy_at_s(yy, 0.50), 0.50) + Vector((0.0, 0.0, th + 0.020))
                p_eav = _skirt_pt(sx_s, _uy_at_s(yy, 0.992), 0.992) + Vector((0.0, 0.0, th + 0.010))
                _append_tile_rib([p_top, p_col, p_mid, p_eav], half_w=0.031, rib_h=0.024)
            else:
                s_start = min(0.80, (ay - hy_in) / max(1e-4, hw_y - hy_in) + 0.08)
                p_hip = _skirt_pt(sx_s, _uy_at_s(yy, s_start), s_start) + Vector((0.0, 0.0, th + 0.020))
                p_eav = _skirt_pt(sx_s, _uy_at_s(yy, 0.992), 0.992) + Vector((0.0, 0.0, th + 0.010))
                _append_tile_rib([p_hip, p_eav], half_w=0.029, rib_h=0.022)

    n_gable_ribs = 6
    for sy_s in (-1.0, +1.0):
        for k in range(n_gable_ribs):
            xx = -hx_in * 0.90 + (2.0 * hx_in * 0.90 * k) / float(n_gable_ribs - 1)
            p_in = _skirt_pt(_ux_at_s(xx, 0.06), sy_s, 0.06) + Vector((0.0, 0.0, th + 0.020))
            p_out = _skirt_pt(_ux_at_s(xx, 0.992), sy_s, 0.992) + Vector((0.0, 0.0, th + 0.010))
            _append_tile_rib([p_in, p_out], half_w=0.030, rib_h=0.022)

    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, float(base_z))), verts=list(bm.verts))
    return C.create_mesh_obj(
        name, bm,
        material=[mat_tile, mat_rib, mat_ridge, mat_soffit, mat_hapgak_brick, mat_timber],
    )


def _add_hanji_lantern(
    name: str,
    eave_pos: Tuple[float, float, float],
    mat_hanji: bpy.types.Material,
    mat_iron: bpy.types.Material,
) -> bpy.types.Object:
    """Hanging corner Korean lantern (`초롱`) with iron top rain-hood, warm Hanji core, & iron base (`25` tris)."""
    bm = bmesh.new()
    segs = 5
    prof = [
        (0.084, -0.065, 1),
        (0.064, -0.076, 0),
        (0.080, -0.150, 0),
        (0.056, -0.215, 1),
    ]
    rings = []
    rmats = []
    for rad, zz, midx in prof:
        rings.append([
            bm.verts.new((rad * math.cos(2.0 * math.pi * i / segs),
                          rad * math.sin(2.0 * math.pi * i / segs), zz))
            for i in range(segs)
        ])
        rmats.append(midx)

    top_v = bm.verts.new((0.0, 0.0, +0.025))
    bot_v = bm.verts.new((0.0, 0.0, -0.255))
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[0][ni], rings[0][i], top_v)).material_index = 1
        bm.faces.new((rings[-1][i], rings[-1][ni], bot_v)).material_index = 1

    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(eave_pos)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_hanji, mat_iron])
    for p in obj.data.polygons:
        p.use_smooth = (p.material_index == 0)
    return obj


def _add_rice_sack(
    name: str,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float] = (0.38, 0.25, 0.17),
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_straw: Optional[bpy.types.Material] = None,
    mat_rope: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Plump woven-straw Korean rice bale (`짚 쌀가마니`) with 2 dark `새끼줄` rope straps (`28` tris)."""
    bm = bmesh.new()
    hx, hy, hz = 0.5 * size[0], 0.5 * size[1], 0.5 * size[2]

    quad_prof = [(-0.96, -0.84), (+0.96, -0.84), (+0.90, +0.96), (-0.90, +0.96)]
    rings = []
    for xx, sy_s, sz_s in ((-hx, 0.80, 0.72), (0.0, 1.05, 1.04), (+hx, 0.80, 0.72)):
        rings.append([bm.verts.new((xx, py * hy * sy_s, pz * hz * sz_s)) for py, pz in quad_prof])

    for si in range(2):
        for k in (1, 2, 3):
            nk = (k + 1) % 4
            bm.faces.new((rings[si][k], rings[si][nk], rings[si + 1][nk], rings[si + 1][k])).material_index = 0
    bm.faces.new((rings[0][0], rings[0][3], rings[0][2], rings[0][1])).material_index = 0
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3])).material_index = 0

    rope_half_w = hx * 0.095
    for rx in (-hx * 0.38, +hx * 0.38):
        r_loop_a, r_loop_b = [], []
        for py, pz in ((-1.00, -0.78), (-0.94, +1.02), (+0.94, +1.02), (+1.00, -0.78)):
            r_loop_a.append(bm.verts.new((rx - rope_half_w, py * hy, pz * hz)))
            r_loop_b.append(bm.verts.new((rx + rope_half_w, py * hy, pz * hz)))
        for k in range(3):
            bm.faces.new((r_loop_a[k], r_loop_b[k], r_loop_b[k + 1], r_loop_a[k + 1])).material_index = 1

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_straw, mat_rope])
    for p in obj.data.polygons:
        p.use_smooth = (p.material_index == 0)
    return obj


def _add_gunpowder_barrel(
    name: str,
    center: Tuple[float, float, float],
    radius: float = 0.132,
    height: float = 0.34,
    rot_z: float = 0.0,
    mat_wood: Optional[bpy.types.Material] = None,
    mat_iron: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Coopered oak gunpowder barrel (`화약 나무통`) with 2 proud steel hoops (`43` tris)."""
    bm = bmesh.new()
    segs = 5
    h = float(height)
    r = float(radius)

    oak_rings = []
    for zz, rr in ((0.0, r * 0.85), (h * 0.50, r * 1.03), (h, r * 0.85)):
        oak_rings.append([
            bm.verts.new((rr * math.cos(2.0 * math.pi * i / segs),
                          rr * math.sin(2.0 * math.pi * i / segs), zz))
            for i in range(segs)
        ])
    for si in range(2):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((oak_rings[si][i], oak_rings[si][ni], oak_rings[si + 1][ni], oak_rings[si + 1][i])).material_index = 0
    bm.faces.new(oak_rings[-1]).material_index = 0

    for hz0, hz1 in ((h * 0.20, h * 0.29), (h * 0.71, h * 0.80)):
        rh = r * 1.005
        ra = [bm.verts.new((rh * math.cos(2.0 * math.pi * i / segs),
                            rh * math.sin(2.0 * math.pi * i / segs), hz0)) for i in range(segs)]
        rb = [bm.verts.new((rh * math.cos(2.0 * math.pi * i / segs),
                            rh * math.sin(2.0 * math.pi * i / segs), hz1)) for i in range(segs)]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i])).material_index = 1

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron])
    for p in obj.data.polygons:
        p.use_smooth = abs(p.normal.z) < 0.85
    return obj


def _add_iron_ingot_crate(
    name: str,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float] = (0.30, 0.27, 0.25),
    rot_z: float = 0.0,
    lock_dir: str = "+X",
    mat_walnut: Optional[bpy.types.Material] = None,
    mat_iron_strap: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    Upgraded Imjin War iron/munitions chest (`철괴 상자`, `36` tris):
      - Weathered dark-walnut body (`#413833`)
      - Overhanging beveled wooden lid (`10` tris)
      - Two full 3D forged-iron U-straps (`12` tris) + front steel lock clasp (`6` tris).
    """
    bm = bmesh.new()
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    body_h = sz * 0.80
    lid_h = sz * 0.22

    _append_box_to_bm(bm, (sx, sy, body_h), (0.0, 0.0, 0.5 * body_h), mat_idx=0, drop_bottom=True, drop_top=True)

    # Overhanging chamfered lid (`10` tris)
    lx, ly = 0.5 * sx + 0.014, 0.5 * sy + 0.014
    z0, z1 = body_h, body_h + lid_h
    c_in = 0.024
    vb = [bm.verts.new((-lx, -ly, z0)), bm.verts.new((+lx, -ly, z0)), bm.verts.new((+lx, +ly, z0)), bm.verts.new((-lx, +ly, z0))]
    vt = [
        bm.verts.new((-lx + c_in, -ly + c_in, z1)),
        bm.verts.new((+lx - c_in, -ly + c_in, z1)),
        bm.verts.new((+lx - c_in, +ly - c_in, z1)),
        bm.verts.new((-lx + c_in, +ly - c_in, z1)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((vb[k], vb[nk], vt[nk], vt[k])).material_index = 0
    bm.faces.new(vt).material_index = 0

    strap_w = 0.038
    for st_pos in (-0.30 * sx, +0.30 * sx):
        sa, sb = [], []
        for py, pz in ((-ly - 0.005, 0.02), (-ly - 0.005, z1 + 0.005), (+ly + 0.005, z1 + 0.005), (+ly + 0.005, 0.02)):
            sa.append(bm.verts.new((st_pos - 0.5 * strap_w, py, pz)))
            sb.append(bm.verts.new((st_pos + 0.5 * strap_w, py, pz)))
        for k in range(3):
            bm.faces.new((sa[k], sb[k], sb[k + 1], sa[k + 1])).material_index = 1

    if lock_dir in ("+X", "-X"):
        sgn = 1.0 if lock_dir == "+X" else -1.0
        skip_s = (3,) if sgn > 0 else (1,)
        _append_box_to_bm(bm, (0.022, 0.070, 0.088), (sgn * (0.5 * sx + 0.010), 0.0, body_h * 0.85), mat_idx=1, drop_bottom=True, skip_sides=skip_s)
    else:
        sgn = 1.0 if lock_dir == "+Y" else -1.0
        skip_s = (0,) if sgn > 0 else (2,)
        _append_box_to_bm(bm, (0.070, 0.022, 0.088), (0.0, sgn * (0.5 * sy + 0.010), body_h * 0.85), mat_idx=1, drop_bottom=True, skip_sides=skip_s)

    rot_m = Euler((0.0, 0.0, math.radians(rot_z)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_walnut, mat_iron_strap])


def _add_spear_rack(
    name: str,
    center: Tuple[float, float, float],
    width_y: float,
    mat_timber: bpy.types.Material,
    mat_shaft: bpy.types.Material,
    mat_steel: bpy.types.Material,
    mat_tassel: bpy.types.Material,
) -> bpy.types.Object:
    """Joseon porch weapon rack (`창거치대`) with 3 upright red-tasseled spears (`64` tris)."""
    bm = bmesh.new()
    cx, cy, cz = center
    hw = 0.5 * width_y

    for sy_s in (-1.0, +1.0):
        py = cy + sy_s * hw
        _append_box_to_bm(bm, (0.045, 0.045, 0.44), (cx, py, cz + 0.22), mat_idx=0, drop_bottom=True, skip_sides=(3,))
        _append_box_to_bm(bm, (0.12, 0.052, 0.030), (cx, py, cz + 0.015), mat_idx=0, drop_bottom=True, skip_sides=(3,))
    _append_box_to_bm(bm, (0.038, width_y + 0.05, 0.038), (cx, cy, cz + 0.12), mat_idx=0, drop_ends_axis="Y", skip_sides=(3,))
    _append_box_to_bm(bm, (0.038, width_y + 0.05, 0.038), (cx, cy, cz + 0.35), mat_idx=0, drop_ends_axis="Y", skip_sides=(3,))

    for sp_y in (cy - 0.18, cy, cy + 0.18):
        r_sh = 0.014
        z_bot, z_neck, z_tip = cz + 0.03, cz + 0.75, cz + 0.94
        sh_b = [bm.verts.new((cx + r_sh * math.cos(2.0 * math.pi * i / 3),
                              sp_y + r_sh * math.sin(2.0 * math.pi * i / 3), z_bot)) for i in range(3)]
        sh_t = [bm.verts.new((cx + r_sh * math.cos(2.0 * math.pi * i / 3),
                              sp_y + r_sh * math.sin(2.0 * math.pi * i / 3), z_neck)) for i in range(3)]
        for k in range(3):
            nk = (k + 1) % 3
            bm.faces.new((sh_b[k], sh_b[nk], sh_t[nk], sh_t[k])).material_index = 1

        r_ts = 0.038
        ts_a = bm.verts.new((cx, sp_y, z_neck + 0.012))
        ts_ring = [bm.verts.new((cx + r_ts * math.cos(2.0 * math.pi * i / 3),
                                 sp_y + r_ts * math.sin(2.0 * math.pi * i / 3), z_neck - 0.08)) for i in range(3)]
        bl_ring = [bm.verts.new((cx + 0.026 * math.cos(2.0 * math.pi * i / 3 + 0.5),
                                 sp_y + 0.026 * math.sin(2.0 * math.pi * i / 3 + 0.5), z_neck + 0.05)) for i in range(3)]
        v_apex = bm.verts.new((cx, sp_y, z_tip))
        for k in range(3):
            nk = (k + 1) % 3
            bm.faces.new((ts_ring[k], ts_ring[nk], ts_a)).material_index = 3
            bm.faces.new((bl_ring[k], bl_ring[nk], v_apex)).material_index = 2

    return C.create_mesh_obj(name, bm, material=[mat_timber, mat_shaft, mat_steel, mat_tassel])


def _add_joseon_handcart(
    name: str,
    center: Tuple[float, float, float],
    rot_z_deg: float,
    mat_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
) -> bpy.types.Object:
    """Two-wheeled Joseon wooden handcart (`조선 달구지 수레`) with spoked iron-rimmed wheels."""
    bm = bmesh.new()
    wheel_r = 0.190
    axle_z = wheel_r
    pitch_deg = 12.5

    bed_rot = Euler((0.0, math.radians(pitch_deg), 0.0), "XYZ").to_matrix().to_4x4()
    bed_piv = Matrix.Translation((0.0, 0.0, axle_z + 0.030)) @ bed_rot

    def _cart_bar(
        sx: float, sy: float, sz: float,
        px: float, py: float, pz: float,
        midx: int = 0,
        tilted: bool = True,
        drop_axis: Optional[str] = None,
        drop_bot: bool = False,
    ):
        hx, hy, hz = 0.5 * sx, 0.5 * sy, 0.5 * sz
        vb = [
            bm.verts.new((-hx, -hy, -hz)),
            bm.verts.new((+hx, -hy, -hz)),
            bm.verts.new((+hx, +hy, -hz)),
            bm.verts.new((-hx, +hy, -hz)),
        ]
        vt = [
            bm.verts.new((-hx, -hy, +hz)),
            bm.verts.new((+hx, -hy, +hz)),
            bm.verts.new((+hx, +hy, +hz)),
            bm.verts.new((-hx, +hy, +hz)),
        ]
        s_axes = ["Y", "X", "Y", "X"]
        for k in range(4):
            if drop_axis == s_axes[k]:
                continue
            nk = (k + 1) % 4
            bm.faces.new((vb[k], vb[nk], vt[nk], vt[k])).material_index = midx
        if drop_axis != "Z":
            bm.faces.new(vt).material_index = midx
            if not drop_bot:
                bm.faces.new(list(reversed(vb))).material_index = midx

        m = Matrix.Translation((px, py, pz))
        if tilted:
            m = bed_piv @ m
        bmesh.ops.transform(bm, matrix=m, verts=vb + vt)

    _cart_bar(0.042, 0.54, 0.042, 0.0, 0.0, axle_z, midx=0, tilted=False, drop_axis="Y")
    _cart_bar(0.58, 0.38, 0.030, -0.02, 0.0, 0.0, midx=0, drop_bot=True)
    for sy_s in (-1.0, +1.0):
        _cart_bar(1.08, 0.036, 0.036, +0.20, sy_s * 0.180, -0.01, midx=0, drop_bot=True)
        _cart_bar(0.58, 0.030, 0.030, -0.02, sy_s * 0.188, 0.20, midx=0, drop_bot=True)
        for st_x in (-0.25, +0.21):
            _cart_bar(0.028, 0.028, 0.20, st_x, sy_s * 0.188, 0.10, midx=0, drop_axis="Z")
    _cart_bar(0.028, 0.38, 0.19, -0.29, 0.0, 0.10, midx=0, drop_axis="Y")
    _cart_bar(0.028, 0.35, 0.028, +0.58, 0.0, -0.01, midx=0, drop_axis="Y")

    n_rim = 6
    r_out = wheel_r
    r_in = wheel_r - 0.038
    half_th = 0.022
    for sy_s in (-1.0, +1.0):
        wy = sy_s * 0.245
        out_l, out_r, in_l, in_r = [], [], [], []
        for i in range(n_rim):
            ang = (2.0 * math.pi * i) / float(n_rim)
            cx_w, cz_w = math.cos(ang), math.sin(ang)
            out_l.append(bm.verts.new((r_out * cx_w, wy - half_th, axle_z + r_out * cz_w)))
            out_r.append(bm.verts.new((r_out * cx_w, wy + half_th, axle_z + r_out * cz_w)))
            in_l.append(bm.verts.new((r_in * cx_w, wy - half_th * 0.85, axle_z + r_in * cz_w)))
            in_r.append(bm.verts.new((r_in * cx_w, wy + half_th * 0.85, axle_z + r_in * cz_w)))

        for i in range(n_rim):
            ni = (i + 1) % n_rim
            bm.faces.new((out_l[i], out_r[i], out_r[ni], out_l[ni])).material_index = 1
            bm.faces.new((in_l[i], out_l[i], out_l[ni], in_l[ni])).material_index = 0
            bm.faces.new((out_r[i], in_r[i], in_r[ni], out_r[ni])).material_index = 0

        _cart_bar(0.068, 0.074, 0.068, 0.0, wy, axle_z, midx=1, tilted=False, drop_bot=True)

        for sp_k in range(3):
            ang = math.radians(sp_k * 60.0 + 15.0)
            hl = r_in * 0.99
            hs = 0.014
            m_sp = Matrix.Translation((0.0, wy, axle_z)) @ Euler((0.0, ang, 0.0), "XYZ").to_matrix().to_4x4()
            vb_s = [bm.verts.new((-hl, -hs, 0.0)), bm.verts.new((-hl, +hs, 0.0)), bm.verts.new((-hl, 0.0, +hs * 1.3))]
            vt_s = [bm.verts.new((+hl, -hs, 0.0)), bm.verts.new((+hl, +hs, 0.0)), bm.verts.new((+hl, 0.0, +hs * 1.3))]
            for k in range(3):
                nk = (k + 1) % 3
                bm.faces.new((vb_s[k], vt_s[k], vt_s[nk], vb_s[nk])).material_index = 0
            bmesh.ops.transform(bm, matrix=m_sp, verts=vb_s + vt_s)

    world_m = (
        Matrix.Translation(Vector(center))
        @ Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ").to_matrix().to_4x4()
    )
    bmesh.ops.transform(bm, matrix=world_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron])


# ==============================================================================
# 3. MASTER WAREHOUSE SCENE SCULPTOR & STUDIO SHEET LIGHTING HOOK
# ==============================================================================

LANTERN_WORLD_POSITIONS: List[Tuple[float, float, float]] = []


def _sculpt_warehouse_mesh() -> bpy.types.Object:
    global LANTERN_WORLD_POSITIONS
    LANTERN_WORLD_POSITIONS = []
    C.reset_scene()

    # 1. Cool Ashlar Korean Granite (`화강암 장대석 & 박석`)
    mat_granite_light = _build_triplanar_ashlar_granite_material(
        "joseon_ashlar_light", base_hex="#98A0AA", alt_hex="#878F99", mortar_hex="#464C55",
    )
    mat_granite_side = _build_triplanar_ashlar_granite_material(
        "joseon_ashlar_side", base_hex="#868E98", alt_hex="#767E88", mortar_hex="#3E434B",
    )
    mat_choseok = C.custom_pbr_material("joseon_choseok_stone", "#707780", metallic=0.03, roughness=0.78)

    # 2. Rich Red-Pine / Chestnut Timber Frame & Plank Walls
    mat_pine_frame = C.custom_pbr_material(
        "joseon_pine_frame", "#59311A", metallic=0.0, roughness=0.60,
        noise_scale=16.0, color_var=0.16, bump_strength=0.20,
    )
    mat_pine_plank = _build_pine_plank_material("joseon_pine_plank", "#7C4726")
    mat_door_wood = _build_pine_plank_material("joseon_door_wood", "#6E3F22")
    mat_dark_interior = C.custom_pbr_material("joseon_window_dark", "#1C1410", metallic=0.0, roughness=0.92)

    # 3. Unified Deep Charcoal-Slate Korean Giwa Tiles (`기와`) — crisp lap courses, zero pale bars
    mat_giwa_slope = _build_giwa_tile_material("joseon_giwa_slope", base_hex="#22262D", metallic=0.05, roughness=0.49)
    mat_giwa_rib = _build_giwa_tile_material("joseon_giwa_rib", base_hex="#2B3039", metallic=0.06, roughness=0.46)
    mat_giwa_ridge = C.custom_pbr_material(
        "joseon_giwa_ridge", "#3A404B", metallic=0.08, roughness=0.44,
        noise_scale=18.0, color_var=0.12, bump_strength=0.16,
    )
    mat_soffit_wood = C.custom_pbr_material("joseon_eave_soffit", "#4A2916", metallic=0.0, roughness=0.68)
    mat_hapgak_brick = _build_hapgak_lattice_material("joseon_hapgak_lattice", "#E8D0B0", "#8A5636")

    # 4. Door Hardware & Corner Hanji Lanterns (`초롱`)
    mat_duseok_iron = C.custom_pbr_material(
        "joseon_duseok_iron", "#2C3036", metallic=0.72, roughness=0.36,
    )
    mat_duseok_bronze = C.custom_pbr_material(
        "joseon_duseok_bronze", "#C49C4C", metallic=0.58, roughness=0.32, color_var=0.12,
    )
    mat_hanji_lantern = C.custom_pbr_material(
        "joseon_lantern_glow", "#FFD686", metallic=0.0, roughness=0.64,
        emission_hex="#FFA228", emission_strength=2.65,
    )

    # 5. Cargo Props: Golden-Ochre Woven Straw Sacks, Coopered Oak Barrels, Forged-Iron Walnut Chests
    mat_straw_sack = _build_woven_straw_material("joseon_straw_bale", "#D19E43")
    mat_straw_rope = C.custom_pbr_material("joseon_straw_rope", "#5A3D1E", metallic=0.0, roughness=0.88)

    mat_barrel_oak = C.custom_pbr_material(
        "joseon_barrel_oak", "#6D4427", metallic=0.0, roughness=0.64,
        noise_scale=18.0, color_var=0.18, bump_strength=0.22,
    )
    mat_crate_walnut = C.custom_pbr_material(
        "joseon_crate_walnut", "#433A34", metallic=0.06, roughness=0.62,
        noise_scale=18.0, color_var=0.14, bump_strength=0.18,
    )
    mat_crate_iron = C.custom_pbr_material(
        "joseon_crate_iron", "#7C8694", metallic=0.76, roughness=0.34, color_var=0.10,
    )
    mat_cart_wood = _build_pine_plank_material("joseon_cart_wood", "#85522F")
    mat_bamboo = C.get_pbr_material("bamboo_shaft")
    mat_spear_steel = C.get_pbr_material("katana_steel")
    mat_red_tassel = C.get_pbr_material("sashimono_banner")

    parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # A. TWO-TIER COOL ASHLAR GRANITE FOUNDATION (`화강암 장대석 기단 & 전면 박석 마당`)
    # --------------------------------------------------------------------------
    z_forecourt = 0.16
    z_podium = 0.35

    parts.append(_add_clean_box(
        "granite_lower_core",
        size=(2.78, 2.84, 0.125),
        center=(-0.03, 0.0, 0.0625),
        drop_bottom=True,
        material=mat_granite_side,
    ))
    parts.append(_add_clean_box(
        "granite_lower_deck",
        size=(2.82, 2.88, 0.042),
        center=(-0.03, 0.0, 0.139),
        drop_bottom=True,
        top_chamfer=0.010,
        material=mat_granite_light,
    ))

    parts.append(_add_clean_box(
        "front_curb_step",
        size=(0.14, 0.70, 0.085),
        center=(+1.40, 0.0, 0.0425),
        drop_bottom=True,
        material=mat_granite_light,
    ))
    for sy_s in (-1.0, +1.0):
        parts.append(_add_clean_box(
            f"front_curb_cheek_{'R' if sy_s > 0 else 'L'}",
            size=(0.15, 0.08, 0.145),
            center=(+1.395, sy_s * 0.39, 0.0725),
            drop_bottom=True,
            material=mat_granite_side,
        ))

    podium_cx = -0.43
    podium_sx = 1.98
    parts.append(_add_clean_box(
        "granite_upper_core",
        size=(podium_sx - 0.03, 2.82, 0.150),
        center=(podium_cx, 0.0, z_forecourt + 0.072),
        drop_bottom=True,
        material=mat_granite_side,
    ))
    parts.append(_add_clean_box(
        "granite_upper_coping",
        size=(podium_sx, 2.86, 0.046),
        center=(podium_cx, 0.0, z_podium - 0.023),
        drop_bottom=True,
        top_chamfer=0.010,
        material=mat_granite_light,
    ))

    for st_i, (st_x, st_h) in enumerate([(+0.61, 0.145), (+0.71, 0.098), (+0.81, 0.050)]):
        parts.append(_add_clean_box(
            f"podium_stair_{st_i}",
            size=(0.13, 0.72, st_h),
            center=(st_x, 0.0, z_forecourt + 0.5 * st_h),
            drop_bottom=True,
            material=mat_granite_light,
        ))
    for sy_s in (-1.0, +1.0):
        parts.append(_add_clean_box(
            f"stair_cheek_{'R' if sy_s > 0 else 'L'}",
            size=(0.33, 0.085, 0.165),
            center=(+0.71, sy_s * 0.405, z_forecourt + 0.075),
            rot_deg=(0.0, 14.0, 0.0),
            drop_bottom=True,
            material=mat_granite_side,
        ))

    # --------------------------------------------------------------------------
    # B. 3-BAY JOSEON TIMBER STOREHOUSE (`정면 3칸 · 측면 2칸 적송 본채`)
    # --------------------------------------------------------------------------
    bldg_cx = -0.30
    wall_x0, wall_x1 = -1.04, +0.44
    wall_y0, wall_y1 = -1.08, +1.08
    wall_z0, wall_z1 = z_podium, 1.40
    wall_h = wall_z1 - wall_z0

    parts.append(_add_clean_box(
        "storehouse_plank_core",
        size=(wall_x1 - wall_x0 - 0.04, wall_y1 - wall_y0 - 0.04, wall_h),
        center=(bldg_cx, 0.0, wall_z0 + 0.5 * wall_h),
        drop_bottom=True,
        material=mat_pine_plank,
    ))

    col_positions: List[Tuple[float, float]] = [
        (wall_x0, wall_y0), (wall_x0, wall_y1),
        (bldg_cx, wall_y0), (bldg_cx, wall_y1),
        (wall_x1, wall_y0), (wall_x1, -0.37), (wall_x1, +0.37), (wall_x1, wall_y1),
    ]

    parts.append(_add_choseok_pillars(
        "choseok_pillars_all",
        positions=col_positions,
        z_base=wall_z0, z_top=wall_z1 + 0.02,
        col_radius=0.058,
        mat_stone=mat_choseok,
        mat_timber=mat_pine_frame,
    ))

    bm_frame = bmesh.new()
    for bz, bh, expand in [
        (wall_z0 + 0.04, 0.060, 0.010),
        (wall_z0 + 0.54, 0.050, 0.008),
        (wall_z1 - 0.11, 0.070, 0.016),
        (wall_z1 - 0.02, 0.080, 0.045),
    ]:
        _append_box_to_bm(
            bm_frame,
            size=(wall_x1 - wall_x0 + 2.0 * expand, wall_y1 - wall_y0 + 2.0 * expand, bh),
            center=(bldg_cx, 0.0, bz),
            drop_bottom=True,
            drop_top=True,
        )
    for by in (-0.73, -0.18, +0.18, +0.73):
        _append_box_to_bm(
            bm_frame, size=(0.030, 0.032, wall_h - 0.14),
            center=(wall_x0 - 0.003, by, wall_z0 + 0.5 * wall_h),
            drop_ends_axis="Z", skip_sides=(1,),
        )
    for sy_s in (-1.0, +1.0):
        gy = wall_y1 if sy_s > 0 else wall_y0
        sk = (0,) if sy_s > 0 else (2,)
        for gx in (-0.67, +0.07):
            _append_box_to_bm(
                bm_frame, size=(0.032, 0.030, wall_h - 0.14),
                center=(gx, gy + sy_s * 0.003, wall_z0 + 0.5 * wall_h),
                drop_ends_axis="Z", skip_sides=sk,
            )
    parts.append(C.create_mesh_obj("storehouse_timber_frame", bm_frame, material=mat_pine_frame))

    # Front Double Wooden Doors (`두석 철물 쌍여닫이 판문`)
    door_x = wall_x1 + 0.004
    bm_door = bmesh.new()
    for sy_s in (-1.0, +1.0):
        _append_box_to_bm(bm_door, (0.068, 0.062, 0.94), (door_x, sy_s * 0.325, wall_z0 + 0.47), mat_idx=0, drop_bottom=True, skip_sides=(3,))
        _append_box_to_bm(bm_door, (0.046, 0.280, 0.89), (door_x + 0.004, sy_s * 0.150, wall_z0 + 0.45), mat_idx=1, drop_bottom=True, skip_sides=(3,))
        for hz in (wall_z0 + 0.22, wall_z0 + 0.72):
            _append_box_to_bm(bm_door, (0.022, 0.175, 0.042), (door_x + 0.022, sy_s * 0.215, hz), mat_idx=2, skip_sides=(3,))
    _append_box_to_bm(bm_door, (0.078, 0.72, 0.068), (door_x + 0.006, 0.0, wall_z0 + 0.93), mat_idx=0, drop_bottom=True, skip_sides=(3,))
    _append_box_to_bm(bm_door, (0.052, 0.016, 0.89), (door_x + 0.005, 0.0, wall_z0 + 0.45), mat_idx=3, drop_ends_axis="Z", skip_sides=(3,))
    _append_box_to_bm(bm_door, (0.026, 0.23, 0.040), (door_x + 0.038, 0.0, wall_z0 + 0.48), mat_idx=2, skip_sides=(3,))
    for sy_s in (-1.0, +1.0):
        _append_box_to_bm(bm_door, (0.024, 0.038, 0.055), (door_x + 0.040, sy_s * 0.055, wall_z0 + 0.45), mat_idx=4, skip_sides=(3,))

    # 8-sided front-only brass `두석` circular lock escutcheon (`14` tris instead of `32`)
    r_pl = 0.112
    px_f = door_x + 0.034
    px_b = door_x + 0.018
    p_cz = wall_z0 + 0.48
    pl_f, pl_b = [], []
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        pl_f.append(bm_door.verts.new((px_f, r_pl * math.cos(ang), p_cz + r_pl * math.sin(ang))))
        pl_b.append(bm_door.verts.new((px_b, r_pl * math.cos(ang), p_cz + r_pl * math.sin(ang))))
    for i in range(8):
        ni = (i + 1) % 8
        bm_door.faces.new((pl_b[i], pl_f[i], pl_f[ni], pl_b[ni])).material_index = 4
    bm_door.faces.new(pl_f).material_index = 4

    parts.append(C.create_mesh_obj(
        "storehouse_double_doors",
        bm_door,
        material=[mat_pine_frame, mat_door_wood, mat_duseok_iron, mat_dark_interior, mat_duseok_bronze],
    ))

    # Flanking `살창` Lattice Windows + Upright Spear Racks (`창거치대`)
    bm_win = bmesh.new()
    for sy_s in (-1.0, +1.0):
        wy = sy_s * 0.72
        wz = wall_z0 + 0.76
        _append_box_to_bm(bm_win, (0.028, 0.36, 0.24), (wall_x1 - 0.004, wy, wz), mat_idx=1, drop_ends_axis="Z", skip_sides=(3,))
        for fz in (wz - 0.125, wz + 0.125):
            _append_box_to_bm(bm_win, (0.048, 0.41, 0.034), (wall_x1 + 0.010, wy, fz), mat_idx=0, drop_ends_axis="Y", skip_sides=(3,))
        for b_dy, b_w in [(-0.185, 0.034), (+0.185, 0.034), (-0.06, 0.022), (0.0, 0.022), (+0.06, 0.022)]:
            _append_box_to_bm(bm_win, (0.042, b_w, 0.23), (wall_x1 + 0.008, wy + b_dy, wz), mat_idx=0, drop_ends_axis="Z", skip_sides=(3,))

        parts.append(_add_spear_rack(
            f"spear_rack_{'R' if sy_s > 0 else 'L'}",
            center=(wall_x1 + 0.095, wy, wall_z0),
            width_y=0.50,
            mat_timber=mat_pine_frame,
            mat_shaft=mat_bamboo,
            mat_steel=mat_spear_steel,
            mat_tassel=mat_red_tassel,
        ))
    parts.append(C.create_mesh_obj("storehouse_windows", bm_win, material=[mat_pine_frame, mat_dark_interior]))

    # --------------------------------------------------------------------------
    # C. BROAD, CURVED KOREAN `팔작지붕` ROOF (42 ZERO-DECIMATION `수키와` ROWS) & 4 LANTERNS
    # --------------------------------------------------------------------------
    roof_w_y = 2.80
    roof_d_x = 2.24
    roof_base_z = 1.415
    eave_lift = 0.150

    parts.append(_build_authentic_paljak_roof(
        name="warehouse_paljak_roof",
        center_xy=(bldg_cx, 0.0),
        base_z=roof_base_z,
        skirt_w_y=roof_w_y,
        skirt_d_x=roof_d_x,
        hapgak_half_y=0.82,
        hapgak_half_x=0.58,
        skirt_top_h=0.20,
        ridge_top_h=0.58,
        eave_lift=eave_lift,
        mat_tile=mat_giwa_slope,
        mat_rib=mat_giwa_rib,
        mat_ridge=mat_giwa_ridge,
        mat_soffit=mat_soffit_wood,
        mat_hapgak_brick=mat_hapgak_brick,
        mat_timber=mat_pine_frame,
    ))

    # Cantilevered `서까래` eave rafter tips tucked cleanly beneath soffit
    bm_raf = bmesh.new()
    for side_x, n_rf in ((-1.0, 3), (+1.0, 4)):
        rx = bldg_cx + side_x * (0.5 * roof_d_x - 0.16)
        for k in range(n_rf):
            ry = -0.78 + (1.56 * k) / float(n_rf - 1)
            _append_box_to_bm(
                bm_raf, size=(0.24, 0.042, 0.038),
                center=(rx, ry, roof_base_z - 0.018),
                rot_deg=(0.0, side_x * 9.0, 0.0),
                drop_top=True,
                drop_ends_axis="Y",
            )
    parts.append(C.create_mesh_obj("roof_eave_rafters", bm_raf, material=mat_pine_frame))

    # 4 Hanging Corner Hanji Lanterns (`초롱`)
    corner_x = 0.5 * roof_d_x * 0.95
    corner_y = 0.5 * roof_w_y * 0.95
    lantern_attach_z = roof_base_z + 0.070
    for sx in (-1.0, +1.0):
        for sy in (-1.0, +1.0):
            lx = bldg_cx + sx * corner_x
            ly = sy * corner_y
            parts.append(_add_hanji_lantern(
                f"corner_lantern_{sx:+.0f}_{sy:+.0f}",
                eave_pos=(lx, ly, lantern_attach_z),
                mat_hanji=mat_hanji_lantern,
                mat_iron=mat_duseok_iron,
            ))
            LANTERN_WORLD_POSITIONS.append((lx, ly, lantern_attach_z - 0.145))

    # --------------------------------------------------------------------------
    # D. ABUNDANT IMJIN WAR LOGISTICS CARGO PROPS
    # --------------------------------------------------------------------------

    # 1. Varied Yaw (4°–9°) Woven Golden-Ochre Rice Sacks (`짚 쌀가마니`)
    front_sacks = [
        ((+0.84, -1.14, z_forecourt + 0.088), (0.40, 0.27, 0.175), (0.0, 0.0, +5.5)),
        ((+0.85, -0.83, z_forecourt + 0.088), (0.40, 0.27, 0.175), (0.0, 0.0, -7.0)),
        ((+1.17, -1.13, z_forecourt + 0.088), (0.39, 0.27, 0.175), (0.0, 0.0, -4.5)),
        ((+1.16, -0.82, z_forecourt + 0.088), (0.39, 0.27, 0.175), (0.0, 0.0, +8.0)),
        ((+1.00, -0.98, z_forecourt + 0.252), (0.41, 0.29, 0.175), (1.5, 0.0, -6.5)),
    ]
    for idx, (sc, sz, sr) in enumerate(front_sacks):
        parts.append(_add_rice_sack(
            f"front_rice_sack_{idx}",
            center=sc, size=sz, rot_deg=sr,
            mat_straw=mat_straw_sack, mat_rope=mat_straw_rope,
        ))

    left_sacks = [
        ((-0.78, -1.25, z_podium + 0.082), (0.37, 0.25, 0.168), (0.0, 0.0, +4.0)),
        ((-0.40, -1.25, z_podium + 0.082), (0.37, 0.25, 0.168), (0.0, 0.0, -6.0)),
        ((-0.59, -1.25, z_podium + 0.240), (0.36, 0.24, 0.164), (0.0, 1.5, +7.5)),
    ]
    for idx, (sc, sz, sr) in enumerate(left_sacks):
        parts.append(_add_rice_sack(
            f"left_ledge_sack_{idx}",
            center=sc, size=sz, rot_deg=sr,
            mat_straw=mat_straw_sack, mat_rope=mat_straw_rope,
        ))
    parts.append(_add_gunpowder_barrel(
        "left_ledge_barrel",
        center=(-0.06, -1.25, z_podium),
        radius=0.130, height=0.33, rot_z=14.0,
        mat_wood=mat_barrel_oak, mat_iron=mat_crate_iron,
    ))
    parts.append(_add_iron_ingot_crate(
        "left_ledge_crate_0",
        center=(+0.24, -1.25, z_podium),
        size=(0.30, 0.25, 0.24), rot_z=-3.5, lock_dir="-Y",
        mat_walnut=mat_crate_walnut, mat_iron_strap=mat_crate_iron,
    ))

    for b_idx, bx in enumerate((-0.82, -0.50, -0.18)):
        parts.append(_add_gunpowder_barrel(
            f"right_ledge_barrel_{b_idx}",
            center=(bx, +1.25, z_podium),
            radius=0.132, height=0.34, rot_z=b_idx * 19.0,
            mat_wood=mat_barrel_oak, mat_iron=mat_crate_iron,
        ))
    for c_idx, (cx_c, cz_h, rz) in enumerate([
        (+0.13, 0.25, +4.0),
        (+0.39, 0.22, -5.0),
    ]):
        parts.append(_add_iron_ingot_crate(
            f"right_ledge_crate_{c_idx}",
            center=(cx_c, +1.25, z_podium),
            size=(0.24, 0.24, cz_h), rot_z=rz, lock_dir="+Y",
            mat_walnut=mat_crate_walnut, mat_iron_strap=mat_crate_iron,
        ))

    back_sacks = [
        ((-1.23, -0.80, z_podium + 0.085), (0.38, 0.25, 0.170), (0.0, 0.0, 95.0)),
        ((-1.23, -0.42, z_podium + 0.085), (0.38, 0.25, 0.170), (0.0, 0.0, 84.0)),
    ]
    for idx, (sc, sz, sr) in enumerate(back_sacks):
        parts.append(_add_rice_sack(
            f"back_ledge_sack_{idx}",
            center=sc, size=sz, rot_deg=sr,
            mat_straw=mat_straw_sack, mat_rope=mat_straw_rope,
        ))
    for c_idx, (cy_c, rz) in enumerate([
        (+0.36, -3.5),
        (+0.75, +4.5),
    ]):
        parts.append(_add_iron_ingot_crate(
            f"back_ledge_crate_{c_idx}",
            center=(-1.23, cy_c, z_podium),
            size=(0.26, 0.32, 0.26), rot_z=rz, lock_dir="-X",
            mat_walnut=mat_crate_walnut, mat_iron_strap=mat_crate_iron,
        ))

    parts.append(_add_joseon_handcart(
        name="joseon_dalgugi_cart",
        center=(+0.96, +0.94, z_forecourt),
        rot_z_deg=-64.0,
        mat_wood=mat_cart_wood,
        mat_iron=mat_duseok_iron,
    ))

    raw_tris = sum(max(0, len(p.vertices) - 2) for o in parts if o.type == "MESH" for p in o.data.polygons)
    print(f"WAREHOUSE_RAW_TRIS_BEFORE_JOIN: {raw_tris}")

    warehouse_obj = C.join_and_ground_meshes(
        parts,
        name="JoseonWarehouseMesh",
        target_max_tris=2490,
        keep_sharp_angle=0.58,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    warehouse_obj.data.validate(clean_customdata=False)
    C.bake_material_and_ao_vertex_colors(warehouse_obj)
    return warehouse_obj


def _render_joseon_sheet_with_studio_tuning(
    warehouse_mesh: bpy.types.Object,
    out_sheet_path: str,
    max_tris: int,
) -> None:
    """
    Wrap `C.render_contact_sheet` with a temporary `render_pre` studio-tuning hook
    (strictly cleaned up in `finally:` before GLB export so ZERO lights leak into GLB!):
      1. Neutral-cool white daylight key + cool sky fill lighting (eliminates sepia cast).
      2. Darkened & radially faded `_studio_plinth` shadow-catcher disc matching `#1E1D1B`
         background so no lit brown circle appears around the square granite foundation.
      3. 4 subtle warm local `POINT` lights at the 4 hanging corner Hanji lanterns (`초롱`).
    """
    temp_point_objs: List[bpy.types.Object] = []
    temp_point_lights: List[bpy.types.Light] = []
    plinth_tuned = {"done": False}

    for idx, lpos in enumerate(LANTERN_WORLD_POSITIONS):
        pdata = bpy.data.lights.new(f"_tmp_lantern_pt_{idx}", type="POINT")
        pdata.color = C.hex_to_linear_rgb("#FFA22B")
        pdata.energy = 2.5
        if hasattr(pdata, "shadow_soft_size"):
            pdata.shadow_soft_size = 0.10
        if hasattr(pdata, "use_shadow"):
            pdata.use_shadow = False
        pobj = bpy.data.objects.new(f"_tmp_lantern_pt_{idx}", pdata)
        pobj.location = Vector(lpos)
        bpy.context.scene.collection.objects.link(pobj)
        temp_point_objs.append(pobj)
        temp_point_lights.append(pdata)

    def _on_render_pre(_scene, _depsgraph=None):
        k_obj = bpy.data.objects.get("_studio_key")
        if k_obj and k_obj.data:
            k_obj.data.color = C.hex_to_linear_rgb("#FFF9F0")
            k_obj.data.energy = 3.35
        f_obj = bpy.data.objects.get("_studio_fill")
        if f_obj and f_obj.data:
            f_obj.data.color = C.hex_to_linear_rgb("#B8D4F5")
            f_obj.data.energy = 1.65
        r_obj = bpy.data.objects.get("_studio_rim")
        if r_obj and r_obj.data:
            r_obj.data.color = C.hex_to_linear_rgb("#EEF3FC")
            r_obj.data.energy = 1.30

        plinth_obj = bpy.data.objects.get("_studio_plinth")
        if plinth_obj and plinth_obj.data and plinth_obj.data.materials and not plinth_tuned["done"]:
            pmat = plinth_obj.data.materials[0]
            if pmat and pmat.node_tree:
                nt = pmat.node_tree
                nodes = nt.nodes
                links = nt.links
                bsdf = nodes.get("Principled BSDF")
                out_n = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
                if bsdf and out_n:
                    for lk in list(bsdf.inputs["Base Color"].links):
                        links.remove(lk)
                    bsdf.inputs["Base Color"].default_value = C.hex_to_linear_rgba("#121211", 1.0)
                    bsdf.inputs["Roughness"].default_value = 1.0
                    if "Specular IOR Level" in bsdf.inputs:
                        bsdf.inputs["Specular IOR Level"].default_value = 0.0

                    tc = nodes.new("ShaderNodeTexCoord")
                    sep = nodes.new("ShaderNodeSeparateXYZ")
                    links.new(tc.outputs["Object"], sep.inputs["Vector"])
                    mx = nodes.new("ShaderNodeMath")
                    mx.operation = "MULTIPLY"
                    links.new(sep.outputs["X"], mx.inputs[0])
                    links.new(sep.outputs["X"], mx.inputs[1])
                    my = nodes.new("ShaderNodeMath")
                    my.operation = "MULTIPLY"
                    links.new(sep.outputs["Y"], my.inputs[0])
                    links.new(sep.outputs["Y"], my.inputs[1])
                    r2 = nodes.new("ShaderNodeMath")
                    r2.operation = "ADD"
                    links.new(mx.outputs["Value"], r2.inputs[0])
                    links.new(my.outputs["Value"], r2.inputs[1])
                    rad = nodes.new("ShaderNodeMath")
                    rad.operation = "SQRT"
                    links.new(r2.outputs["Value"], rad.inputs[0])

                    ramp = nodes.new("ShaderNodeMapRange")
                    ramp.inputs["From Min"].default_value = 1.25
                    ramp.inputs["From Max"].default_value = 1.72
                    ramp.clamp = True
                    links.new(rad.outputs["Value"], ramp.inputs["Value"])

                    bg_em = nodes.new("ShaderNodeEmission")
                    bg_em.inputs["Color"].default_value = C.hex_to_linear_rgba("#1E1D1B", 1.0)
                    bg_em.inputs["Strength"].default_value = 1.0

                    mix_sh = nodes.new("ShaderNodeMixShader")
                    links.new(ramp.outputs["Result"], mix_sh.inputs["Fac"])
                    links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
                    links.new(bg_em.outputs["Emission"], mix_sh.inputs[2])
                    links.new(mix_sh.outputs["Shader"], out_n.inputs["Surface"])
                    plinth_tuned["done"] = True

    bpy.app.handlers.render_pre.append(_on_render_pre)
    try:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[warehouse_mesh],
            title="WAREHOUSE (ROUND 2) - JOSEON MILITARY GRANARY & DEPOT",
            subtitle="IMJIN WAR 1592 SACHANG / 3X3 STATIC ORTHO TURNTABLE",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )
    finally:
        if _on_render_pre in bpy.app.handlers.render_pre:
            bpy.app.handlers.render_pre.remove(_on_render_pre)
        for pobj in temp_point_objs:
            if pobj.name in bpy.data.objects:
                bpy.data.objects.remove(pobj, do_unlink=True)
        for pdata in temp_point_lights:
            if pdata.users == 0:
                bpy.data.lights.remove(pdata)


def build_warehouse(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    """Build, render studio ortho contact sheet (optional), export, and audit Joseon `warehouse`."""
    max_tris = C.get_asset_max_tris("warehouse")
    warehouse_mesh = _sculpt_warehouse_mesh()

    if out_sheet_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_sheet_path)), exist_ok=True)
        _render_joseon_sheet_with_studio_tuning(warehouse_mesh, out_sheet_path, max_tris)

    audit = C.export_and_verify_glb(
        export_objs=[warehouse_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=None,
    )
    return audit


def main() -> None:
    round_num = 2
    out_glb = ""
    out_sheet = ""
    skip_sheet = False

    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1:]
        i = 0
        while i < len(extra):
            tok = extra[i]
            if tok == "--out-glb" and i + 1 < len(extra):
                out_glb = extra[i + 1]
                i += 2
                continue
            if tok == "--out-sheet" and i + 1 < len(extra):
                out_sheet = extra[i + 1]
                i += 2
                continue
            if tok == "--round" and i + 1 < len(extra):
                round_num = int(extra[i + 1])
                i += 2
                continue
            if tok == "--skip-sheets":
                skip_sheet = True
                i += 1
                continue
            i += 1

    default_dir = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets")
    os.makedirs(default_dir, exist_ok=True)
    if not out_glb:
        out_glb = os.path.join(default_dir, f"warehouse_round_{round_num}.glb")
    if not out_sheet and not skip_sheet:
        out_sheet = os.path.join(default_dir, f"warehouse_round_{round_num}_compare.png")

    build_warehouse(out_glb_path=out_glb, out_sheet_path=None if skip_sheet else out_sheet)


if __name__ == "__main__":
    main()
