#!/usr/bin/env python3
"""
Joseon Dynasty Imjin War (1592) 3D RTS Asset Builder — `wood_workshop` (Round 3 Final Polish)
조선 선공감 · 장인방 (1티어 목공/축성 연구소, 3x3m):
  - ㄱ자 한옥 팔작 기와 공방:
      * 곡면 지붕을 정확히 추종하는 4절점(3분할) 무클리핑 수키와 골 + 방향성 암키와 기와단 셰이더
      * 짙은 먹회색(#383C42) 적층 용마루·내림마루·추녀마루 + 은은한 회바름 줄눈 + 조각 망와(마루 끝 장식기와)
      * 장대석 석축 줄눈(3D 2단 퇴물림 + 프로시저럴 화강석 블록 줄눈 셰이더) 기단과 돌계단
  - 정방형 마당 패드 & 3매 판재 결 대비 목공 작업대 + 18각 원형 화차 수레바퀴(쇠테/쇠허브링/8살) 및 각궁
  - 전면 마당 모서리 퇴물림 석성·치성·여장(총안) 축조 모형 & 우측 대청 펼쳐진 한지 축성 도면 평상
  - 좌측 공방 목공 연장 걸이·목마 & 외곽 고임목 각재/원목 더미·장작더미·쇠테 나무통·옹기
"""

from __future__ import annotations

import argparse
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
# CUSTOM PROCEDURAL DIRECTIONAL SHADERS (GIWA TILE COURSES & ASHLAR MASONRY)
# ==============================================================================

def _create_giwa_amkiwa_material(name: str = "mat_giwa_amkiwa_courses") -> bpy.types.Material:
    """
    Build a directional Korean `암키와` clay roof-tile material without pebbly leather noise:
    Uses Object-space Z wave bands (horizontal iso-height contours run 100% parallel to the eaves
    on ALL slopes of the L-shaped roof!) to shade overlapping horizontal clay tile courses + bump.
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
    out_node.location = (720, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_hex = "#2D323A"
    base_lin = C.hex_to_linear_rgb(base_hex)
    bsdf.inputs["Base Color"].default_value = (*base_lin, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.56

    mat["base_hex"] = base_hex
    mat["base_lin_r"] = float(base_lin[0])
    mat["base_lin_g"] = float(base_lin[1])
    mat["base_lin_b"] = float(base_lin[2])
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-920, 0)

    sep_xyz = nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-720, 120)
    links.new(tex_coord.outputs["Object"], sep_xyz.inputs["Vector"])

    # Combine Z into X-channel of Wave texture so SAW bands form horizontal overlapping tile steps
    comb_z = nodes.new("ShaderNodeCombineXYZ")
    comb_z.location = (-540, 120)
    links.new(sep_xyz.outputs["Z"], comb_z.inputs["X"])

    wave = nodes.new("ShaderNodeTexWave")
    wave.location = (-360, 140)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = 6.2   # ~14 overlapping horizontal tile courses along roof rise
    wave.inputs["Distortion"].default_value = 0.35
    wave.inputs["Detail"].default_value = 2.0
    links.new(comb_z.outputs["Vector"], wave.inputs["Vector"])

    # Subtle fine clay micro-grain (high frequency, low amplitude — never leather/asphalt!)
    fine_noise = nodes.new("ShaderNodeTexNoise")
    fine_noise.location = (-360, -120)
    fine_noise.inputs["Scale"].default_value = 55.0
    fine_noise.inputs["Detail"].default_value = 3.0
    fine_noise.inputs["Roughness"].default_value = 0.55
    links.new(tex_coord.outputs["Object"], fine_noise.inputs["Vector"])

    mix_pat = nodes.new("ShaderNodeMix")
    mix_pat.data_type = "FLOAT"
    mix_pat.location = (-160, 40)
    mix_pat.inputs["Factor"].default_value = 0.16
    links.new(wave.outputs["Fac"], mix_pat.inputs[2])
    links.new(fine_noise.outputs["Fac"], mix_pat.inputs[3])

    col_ramp = nodes.new("ShaderNodeValToRGB")
    col_ramp.location = (20, 220)
    dark_lin = C.hex_to_linear_rgb("#1F2329")
    mid_lin = C.hex_to_linear_rgb("#323841")
    hi_lin = C.hex_to_linear_rgb("#434A55")
    col_ramp.color_ramp.elements[0].position = 0.08
    col_ramp.color_ramp.elements[0].color = (*dark_lin, 1.0)
    el_mid = col_ramp.color_ramp.elements.new(0.55)
    el_mid.color = (*mid_lin, 1.0)
    col_ramp.color_ramp.elements[-1].position = 0.92
    col_ramp.color_ramp.elements[-1].color = (*hi_lin, 1.0)
    links.new(mix_pat.outputs[0], col_ramp.inputs["Fac"])

    vc_node = nodes.new("ShaderNodeVertexColor")
    vc_node.location = (20, 400)
    vc_node.layer_name = "COLOR_0"

    mix_vc = nodes.new("ShaderNodeMix")
    mix_vc.data_type = "RGBA"
    mix_vc.location = (230, 240)
    mix_vc.inputs["Factor"].default_value = 0.14
    links.new(col_ramp.outputs["Color"], mix_vc.inputs[6])
    links.new(vc_node.outputs["Color"], mix_vc.inputs[7])
    links.new(mix_vc.outputs[2], bsdf.inputs["Base Color"])

    rough_ramp = nodes.new("ShaderNodeValToRGB")
    rough_ramp.location = (20, -20)
    rough_ramp.color_ramp.elements[0].position = 0.15
    rough_ramp.color_ramp.elements[0].color = (0.64, 0.64, 0.64, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.85
    rough_ramp.color_ramp.elements[1].color = (0.48, 0.48, 0.48, 1.0)
    links.new(mix_pat.outputs[0], rough_ramp.inputs["Fac"])
    links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (230, -180)
    bump.inputs["Strength"].default_value = 0.20
    bump.inputs["Distance"].default_value = 0.025
    links.new(wave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _create_granite_masonry_material(name: str = "mat_granite_jangdaeseok") -> bpy.types.Material:
    """
    Build a procedural dressed Joseon granite (`장대석 석축`) masonry material using
    3D Object-projected `(X + Y, Z)` Brick Texture mortar joints + fine granite speckle.
    Renders crisp horizontal stone courses and staggered vertical joints on both X and Y walls & steps!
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
    out_node.location = (760, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (450, 0)
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    base_hex = "#AEB3BA"
    base_lin = C.hex_to_linear_rgb(base_hex)
    bsdf.inputs["Base Color"].default_value = (*base_lin, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.80

    mat["base_hex"] = base_hex
    mat["base_lin_r"] = float(base_lin[0])
    mat["base_lin_g"] = float(base_lin[1])
    mat["base_lin_b"] = float(base_lin[2])
    mat["is_emissive"] = 0

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-980, 0)

    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-780, 120)
    links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

    add_xy = nodes.new("ShaderNodeMath")
    add_xy.operation = "ADD"
    add_xy.location = (-600, 180)
    links.new(sep.outputs["X"], add_xy.inputs[0])
    links.new(sep.outputs["Y"], add_xy.inputs[1])

    comb = nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-430, 140)
    links.new(add_xy.outputs["Value"], comb.inputs["X"])
    links.new(sep.outputs["Z"], comb.inputs["Y"])

    brick = nodes.new("ShaderNodeTexBrick")
    brick.location = (-230, 180)
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.014
    brick.inputs["Mortar Smooth"].default_value = 0.12
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = 0.34
    brick.inputs["Row Height"].default_value = 0.074
    brick.inputs["Color1"].default_value = (*C.hex_to_linear_rgb("#9DA2AA"), 1.0)
    brick.inputs["Color2"].default_value = (*C.hex_to_linear_rgb("#BCC1C9"), 1.0)
    brick.inputs["Mortar"].default_value = (*C.hex_to_linear_rgb("#3F434A"), 1.0)
    links.new(comb.outputs["Vector"], brick.inputs["Vector"])

    # Fine granite mineral grain
    granite_noise = nodes.new("ShaderNodeTexNoise")
    granite_noise.location = (-230, -140)
    granite_noise.inputs["Scale"].default_value = 32.0
    granite_noise.inputs["Detail"].default_value = 5.0
    links.new(tex_coord.outputs["Object"], granite_noise.inputs["Vector"])

    grain_ramp = nodes.new("ShaderNodeValToRGB")
    grain_ramp.location = (-20, -140)
    grain_ramp.color_ramp.elements[0].position = 0.25
    grain_ramp.color_ramp.elements[0].color = (0.86, 0.86, 0.88, 1.0)
    grain_ramp.color_ramp.elements[1].position = 0.75
    grain_ramp.color_ramp.elements[1].color = (1.12, 1.12, 1.10, 1.0)
    links.new(granite_noise.outputs["Fac"], grain_ramp.inputs["Fac"])

    mult_col = nodes.new("ShaderNodeMix")
    mult_col.data_type = "RGBA"
    mult_col.blend_type = "MULTIPLY"
    mult_col.location = (180, 160)
    mult_col.inputs["Factor"].default_value = 0.65
    links.new(brick.outputs["Color"], mult_col.inputs[6])
    links.new(grain_ramp.outputs["Color"], mult_col.inputs[7])
    links.new(mult_col.outputs[2], bsdf.inputs["Base Color"])

    # Combine brick mortar groove + subtle stone grain into Bump
    mix_h = nodes.new("ShaderNodeMix")
    mix_h.data_type = "FLOAT"
    mix_h.location = (20, -300)
    mix_h.inputs["Factor"].default_value = 0.82
    links.new(granite_noise.outputs["Fac"], mix_h.inputs[2])
    links.new(brick.outputs["Fac"], mix_h.inputs[3])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (230, -240)
    bump.inputs["Strength"].default_value = 0.26
    bump.inputs["Distance"].default_value = 0.025
    bump.invert = True  # brick Fac=1 is mortar -> invert so mortar is recessed!
    links.new(mix_h.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ==============================================================================
# HELPER GEOMETRY BUILDERS FOR JOSEON WOOD WORKSHOP (ROUND 3)
# ==============================================================================

def _add_l_shaped_paljak_giwa_roof(
    name: str,
    base_z: float,
    height: float,
    eave_lift: float,
    thickness: float,
    mat_tile: bpy.types.Material,
    mat_ridge_dark: bpy.types.Material,
    mat_ridge_cap: bpy.types.Material,
    mat_soffit: bpy.types.Material,
    mat_mortar_subtle: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Construct a seamless, 45°-mitered L-shaped Korean `팔작 기와지붕`:
      - 4-point (3-segment) curved `수키와` tile ribs aligned with the exact `u_vals` crease stations
        of the underlying roof mesh and offset +0.015m..+0.036m proud of the surface -> ZERO chord clipping!
      - Weathered dark charcoal-grey (#383C42 / #474D56) stacked ridges (`용마루, 내림마루, 추녀마루`)
        with subtle grey mortar accents and upright sculpted ridge-end finials (`망와`).
    Materials: [0: mat_tile, 1: mat_ridge_dark, 2: mat_soffit, 3: mat_mortar_subtle, 4: mat_ridge_cap]
    """
    objs: List[bpy.types.Object] = []
    bm = bmesh.new()

    wc = 0.78
    hw = 0.585
    front_ext = 1.35
    gable_pos = 1.00

    u_vals = [-1.0, -0.68, -0.34, 0.0, 0.34, 0.68, 1.0]
    u_pos_knots = [0.0, 0.34, 0.68, 1.0]
    nu = len(u_vals)
    ns = 8

    def _s_at_grid(u: float, it_float: float) -> float:
        x_local = -wc + u * hw
        y_miter = -x_local
        if it_float <= 2.0:
            frac_skirt = it_float / 2.0
            return -front_ext + frac_skirt * ((-gable_pos) - (-front_ext))
        frac_body = (it_float - 2.0) / float(ns - 1 - 2)
        return -gable_pos + frac_body * (y_miter - (-gable_pos))

    def _eval_wing_s_analytic(u: float, s_pos: float, is_right_wing: bool) -> Tuple[float, float, float]:
        au = abs(u)
        x_local = -wc + u * hw
        y_miter = -x_local

        if s_pos < -gable_pos:
            g_dist = (-gable_pos - s_pos) / max(1e-4, (front_ext - gable_pos))
            t_body = 0.0
        else:
            g_dist = 0.0
            t_body = (s_pos - (-gable_pos)) / max(1e-4, (y_miter - (-gable_pos)))

        r_dist = min(1.0, max(au, g_dist * 0.96 + au * 0.04))
        slope_z = height * ((1.0 - r_dist) ** 1.34)

        front_corner = (au ** 1.6) * (g_dist ** 1.5)
        outer_l_corner = (max(0.0, -u) ** 1.8) * (t_body ** 2.4)
        edge_lift = (max(au, g_dist) ** 2.4) * 0.20
        z_lift = eave_lift * (edge_lift + 0.82 * front_corner + 0.62 * outer_l_corner)

        flare_w = 1.0 + 0.026 * front_corner + 0.020 * outer_l_corner
        x_flared = -wc + u * hw * flare_w
        s_flared = s_pos - (0.020 * front_corner if g_dist > 0.0 else 0.0)
        if abs(s_pos - y_miter) < 1e-4:
            s_flared = -x_flared

        pz = base_z + slope_z + z_lift
        if not is_right_wing:
            return (x_flared, s_flared, pz)
        return (-s_flared, -x_flared, pz)

    def _eval_piecewise_mesh_top(u: float, s_pos: float, is_right_wing: bool) -> Vector:
        """
        Evaluate exact piecewise-linear Z on the faceted `top_g` mesh across `u_pos_knots = [0, 0.34, 0.68, 1.0]`
        so ribs placed at any `u` NEVER chord-clip beneath the concave roof quads!
        """
        au = min(1.0, max(0.0, abs(u)))
        sgn = 1.0 if u >= 0.0 else -1.0
        k0, k1 = 0.0, 0.34
        for idx_k in range(len(u_pos_knots) - 1):
            if au <= u_pos_knots[idx_k + 1] + 1e-5:
                k0, k1 = u_pos_knots[idx_k], u_pos_knots[idx_k + 1]
                break
        alpha = (au - k0) / max(1e-5, (k1 - k0))
        p0 = Vector(_eval_wing_s_analytic(sgn * k0, s_pos, is_right_wing))
        p1 = Vector(_eval_wing_s_analytic(sgn * k1, s_pos, is_right_wing))
        pt = p0.lerp(p1, alpha)
        pt.z += thickness
        return pt

    # Shared miter seam vertices along x + y = 0 (it == ns - 1)
    miter_top: List[bmesh.types.BMVert] = []
    miter_bot: List[bmesh.types.BMVert] = []
    for u in u_vals:
        px, py, pz = _eval_wing_s_analytic(u, _s_at_grid(u, float(ns - 1)), False)
        miter_top.append(bm.verts.new((px, py, pz + thickness)))
        miter_bot.append(bm.verts.new((px, py, pz)))

    for is_right in (False, True):
        top_g: List[List[bmesh.types.BMVert]] = []
        bot_g: List[List[bmesh.types.BMVert]] = []
        for it in range(ns):
            if it == ns - 1:
                top_g.append(list(miter_top))
                bot_g.append(list(miter_bot))
                continue
            rt, rb = [], []
            for u in u_vals:
                px, py, pz = _eval_wing_s_analytic(u, _s_at_grid(u, float(it)), is_right)
                rt.append(bm.verts.new((px, py, pz + thickness)))
                rb.append(bm.verts.new((px, py, pz)))
            top_g.append(rt)
            bot_g.append(rb)

        for it in range(ns - 1):
            for iu in range(nu - 1):
                if not is_right:
                    f_t = bm.faces.new((top_g[it][iu], top_g[it][iu + 1], top_g[it + 1][iu + 1], top_g[it + 1][iu]))
                    f_b = bm.faces.new((bot_g[it][iu], bot_g[it + 1][iu], bot_g[it + 1][iu + 1], bot_g[it][iu + 1]))
                else:
                    f_t = bm.faces.new((top_g[it][iu], top_g[it + 1][iu], top_g[it + 1][iu + 1], top_g[it][iu + 1]))
                    f_b = bm.faces.new((bot_g[it][iu], bot_g[it][iu + 1], bot_g[it + 1][iu + 1], bot_g[it + 1][iu]))
                f_t.material_index = 0
                f_b.material_index = 2

        edge_pairs: List[Tuple[Tuple[int, int], Tuple[int, int]]] = []
        for iu in range(nu - 1):
            edge_pairs.append(((0, iu), (0, iu + 1)))
        for it in range(ns - 1):
            edge_pairs.append(((it, nu - 1), (it + 1, nu - 1)))
            edge_pairs.append(((it + 1, 0), (it, 0)))

        for (t0, u0), (t1, u1) in edge_pairs:
            if not is_right:
                fe = bm.faces.new((bot_g[t0][u0], bot_g[t1][u1], top_g[t1][u1], top_g[t0][u0]))
            else:
                fe = bm.faces.new((bot_g[t1][u1], bot_g[t0][u0], top_g[t0][u0], top_g[t1][u1]))
            fe.material_index = 1

    def _add_heavy_ridge(pts: Sequence[Vector], half_w: float, r_h: float, side_mat: int = 1, top_mat: int = 4):
        if len(pts) < 2:
            return
        loops = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            v_bl = bm.verts.new(pt - side * half_w + Vector((0.0, 0.0, -0.008)))
            v_br = bm.verts.new(pt + side * half_w + Vector((0.0, 0.0, -0.008)))
            v_tr = bm.verts.new(pt + side * (half_w * 0.74) + Vector((0.0, 0.0, r_h)))
            v_tl = bm.verts.new(pt - side * (half_w * 0.74) + Vector((0.0, 0.0, r_h)))
            loops.append((v_bl, v_br, v_tr, v_tl))
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[3], a[2], b[2], b[3])).material_index = top_mat
            bm.faces.new((a[1], a[2], b[2], b[1])).material_index = side_mat
            bm.faces.new((a[3], b[3], b[0], a[0])).material_index = side_mat
        bm.faces.new((loops[0][0], loops[0][3], loops[0][2], loops[0][1])).material_index = top_mat
        bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2], loops[-1][3])).material_index = top_mat

    def _add_sukiwa_curved_rib(pts: Sequence[Vector], half_w: float, r_h: float, rib_mat: int):
        """
        Multi-segment curved `수키와` rib sitting strictly proud (+0.003m base, +0.036m crest)
        above every piecewise-linear roof crease station -> 100% continuous from ridge to eave `막새`!
        """
        if len(pts) < 2:
            return
        loops = []
        for idx, pt in enumerate(pts):
            if idx == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            side = Vector((-tang.y, tang.x, 0.0))
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            is_tip = (idx == len(pts) - 1)
            hw_cur = half_w * (1.20 if is_tip else 1.0)
            rh_cur = r_h * (1.22 if is_tip else 1.0)
            # Keep base +0.002m ABOVE the roof polygon so no face ever submerges!
            v_l = bm.verts.new(pt - side * hw_cur + Vector((0.0, 0.0, +0.002)))
            v_r = bm.verts.new(pt + side * hw_cur + Vector((0.0, 0.0, +0.002)))
            v_top = bm.verts.new(pt + Vector((0.0, 0.0, rh_cur)))
            loops.append((v_l, v_r, v_top))
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm.faces.new((a[0], a[2], b[2], b[0])).material_index = rib_mat
            bm.faces.new((a[2], a[1], b[1], b[2])).material_index = rib_mat
        # Subtle warm-grey ceramic `수막새` eave end-cap
        bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2])).material_index = 3

    def _add_mangwa_finial(pos: Vector, rot_z_deg: float):
        """Sculpted upright Joseon `망와` (charcoal ridge-end finial plate) capping ridge peaks."""
        b_m = bmesh.new()
        bmesh.ops.create_cube(b_m, size=1.0)
        bmesh.ops.transform(b_m, matrix=Matrix.Diagonal((0.105, 0.044, 0.115, 1.0)), verts=list(b_m.verts))
        # Taper top slightly for authentic rounded Mangwa silhouette
        for v in b_m.verts:
            if v.co.z > 0.0:
                v.co.x *= 0.72
                v.co.y *= 0.82
        rm = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(b_m, matrix=Matrix.Translation(pos) @ rm, verts=list(b_m.verts))
        for f in b_m.faces:
            f.material_index = 4 if f.normal.z > 0.4 else 1
        me_m = bpy.data.meshes.new("_tmp_mangwa")
        b_m.to_mesh(me_m)
        b_m.free()
        bm.from_mesh(me_m)
        bpy.data.meshes.remove(me_m)

    # 1. Dark Charcoal Stacked Main Ridges (`용마루`, #383C42) + Thin Subtle Mortar Line + `망와` Finials
    z_ridge = base_z + height + thickness
    # Thin subtle grey mortar bedding tucked narrowly under Yongmaru
    _add_heavy_ridge([
        Vector((-wc, -gable_pos - 0.01, z_ridge + 0.008)),
        Vector((-wc, -0.35, z_ridge - 0.004)),
        Vector((-wc, +wc, z_ridge + 0.004)),
    ], half_w=0.062, r_h=0.018, side_mat=3, top_mat=3)
    # Dark stacked ridge tiles
    _add_heavy_ridge([
        Vector((-wc, -gable_pos - 0.035, z_ridge + 0.030)),
        Vector((-wc, -gable_pos * 0.45, z_ridge + 0.014)),
        Vector((-wc, +0.20, z_ridge + 0.012)),
        Vector((-wc, +wc + 0.01, z_ridge + 0.024)),
    ], half_w=0.056, r_h=0.072, side_mat=1, top_mat=4)

    _add_heavy_ridge([
        Vector((-wc, +wc, z_ridge + 0.004)),
        Vector((+0.35, +wc, z_ridge - 0.004)),
        Vector((+gable_pos + 0.01, +wc, z_ridge + 0.008)),
    ], half_w=0.062, r_h=0.018, side_mat=3, top_mat=3)
    _add_heavy_ridge([
        Vector((-wc - 0.01, +wc, z_ridge + 0.024)),
        Vector((-0.20, +wc, z_ridge + 0.012)),
        Vector((+gable_pos * 0.45, +wc, z_ridge + 0.014)),
        Vector((+gable_pos + 0.035, +wc, z_ridge + 0.030)),
    ], half_w=0.056, r_h=0.072, side_mat=1, top_mat=4)

    # Distinct upright `망와` finials at both gable peaks & the L-apex
    _add_mangwa_finial(Vector((-wc, -gable_pos - 0.04, z_ridge + 0.075)), rot_z_deg=0.0)
    _add_mangwa_finial(Vector((+gable_pos + 0.04, +wc, z_ridge + 0.075)), rot_z_deg=90.0)
    _add_mangwa_finial(Vector((-wc - 0.01, +wc + 0.01, z_ridge + 0.078)), rot_z_deg=45.0)

    # 2. Dark Charcoal Outer L-corner Hip Ridge (`추녀마루`) & Inner Courtyard Valley Rib (`회첨골`)
    p_junc = Vector((-wc, +wc, z_ridge + 0.012))
    p_outer_1 = _eval_piecewise_mesh_top(-0.34, _s_at_grid(-0.34, float(ns - 1)), False)
    p_outer_2 = _eval_piecewise_mesh_top(-0.68, _s_at_grid(-0.68, float(ns - 1)), False)
    p_outer_tip = _eval_piecewise_mesh_top(-1.0, _s_at_grid(-1.0, float(ns - 1)), False) + Vector((-0.015, +0.015, 0.010))
    _add_heavy_ridge([p_junc, p_outer_1, p_outer_2, p_outer_tip], half_w=0.046, r_h=0.058, side_mat=1, top_mat=4)

    p_inner_1 = _eval_piecewise_mesh_top(+0.50, _s_at_grid(+0.50, float(ns - 1)), False)
    p_inner_tip = _eval_piecewise_mesh_top(+1.0, _s_at_grid(+1.0, float(ns - 1)), False)
    _add_heavy_ridge([p_junc, p_inner_1, p_inner_tip], half_w=0.034, r_h=0.034, side_mat=1, top_mat=1)

    # 3. Four Dark Charcoal Front Paljak Gable Ridges (`내림마루` + `추녀마루`)
    for is_right in (False, True):
        for u_sign in (-1.0, +1.0):
            p_apex = _eval_piecewise_mesh_top(0.0, -gable_pos, is_right) + Vector((0.0, 0.0, 0.010))
            p_shld = _eval_piecewise_mesh_top(u_sign * 0.42, -gable_pos, is_right) + Vector((0.0, 0.0, 0.004))
            p_mid = _eval_piecewise_mesh_top(u_sign * 0.70, -0.5 * (gable_pos + front_ext), is_right) + Vector((0.0, 0.0, 0.004))
            p_tip = _eval_piecewise_mesh_top(u_sign * 1.0, -front_ext, is_right) + Vector((0.0, 0.0, 0.008))
            _add_heavy_ridge([p_apex, p_shld, p_mid, p_tip], half_w=0.044, r_h=0.054, side_mat=1, top_mat=4)

    # 4. 13 Continuous 4-Point (3-Segment) Curved `수키와` Tile Ribs per Wing Slope (ZERO clipping!)
    rib_stations = [
        -0.95, -0.77, -0.59, -0.41, -0.23, -0.05,
        +0.13, +0.31, +0.49, +0.67, +0.85, +1.03, +1.20,
    ]
    for is_right in (False, True):
        for u_side in (-1.0, +1.0):
            for idx_r, st in enumerate(rib_stations):
                if u_side > 0.0:
                    f_start = 0.08
                    f_end = min(1.00, (wc - st - 0.03) / hw)
                else:
                    f_start = max(0.08, (st - wc + 0.03) / hw)
                    f_end = 1.00
                if f_end - f_start < 0.22:
                    continue
                # Sample at exact `u_pos_knots` (0.34, 0.68) inside [f_start..f_end] so rib matches mesh facets 1:1!
                sample_fracs = [f_start]
                for kn in (0.34, 0.68):
                    if f_start + 0.06 < kn < f_end - 0.06:
                        sample_fracs.append(kn)
                sample_fracs.append(f_end)
                if len(sample_fracs) == 2:
                    sample_fracs.insert(1, 0.5 * (f_start + f_end))

                pts_rib = [_eval_piecewise_mesh_top(u_side * fr, st, is_right) for fr in sample_fracs]
                _add_sukiwa_curved_rib(pts_rib, half_w=0.026, r_h=0.034, rib_mat=4 if (idx_r % 2 == 0) else 1)

    # 5. Front Paljak Skirt Radial `수키와` Ribs (4 ribs across each front hip apron, lifted proud of skirt quads!)
    for is_right in (False, True):
        for u_off in (-0.52, -0.17, +0.17, +0.52):
            pts_f = [
                _eval_piecewise_mesh_top(u_off, _s_at_grid(u_off, 1.94), is_right) + Vector((0.0, 0.0, 0.004)),
                _eval_piecewise_mesh_top(u_off, _s_at_grid(u_off, 1.00), is_right) + Vector((0.0, 0.0, 0.010)),
                _eval_piecewise_mesh_top(u_off, _s_at_grid(u_off, 0.02), is_right) + Vector((0.0, 0.0, 0.004)),
            ]
            _add_sukiwa_curved_rib(pts_f, half_w=0.025, r_h=0.030, rib_mat=4)

    roof_obj = C.create_mesh_obj(
        name, bm,
        material=[mat_tile, mat_ridge_dark, mat_soffit, mat_mortar_subtle, mat_ridge_cap],
    )
    C.set_smooth_curved(roof_obj, z_thresh=0.98)
    objs.append(roof_obj)

    # 6. Two recessed `합각` triangular gable panels seated flush on `s = -gable_pos`
    mat_timber = C.get_pbr_material("red_pine_timber")
    mat_plaster = C.get_pbr_material("hanok_plaster")
    for idx_g, is_right in enumerate((False, True)):
        bm_g = bmesh.new()
        g_w = 0.42 * hw
        z_bot = _eval_piecewise_mesh_top(0.42, -gable_pos, False).z - 0.01
        z_top = z_ridge + 0.012
        if not is_right:
            yy = -gable_pos + 0.01
            v0 = bm_g.verts.new((-wc - g_w, yy, z_bot))
            v1 = bm_g.verts.new((-wc + g_w, yy, z_bot))
            v2 = bm_g.verts.new((-wc, yy, z_top))
            v0b = bm_g.verts.new((-wc - g_w, yy + 0.07, z_bot))
            v1b = bm_g.verts.new((-wc + g_w, yy + 0.07, z_bot))
            v2b = bm_g.verts.new((-wc, yy + 0.07, z_top))
        else:
            xx = +gable_pos - 0.01
            v0 = bm_g.verts.new((xx, +wc + g_w, z_bot))
            v1 = bm_g.verts.new((xx, +wc - g_w, z_bot))
            v2 = bm_g.verts.new((xx, +wc, z_top))
            v0b = bm_g.verts.new((xx - 0.07, +wc + g_w, z_bot))
            v1b = bm_g.verts.new((xx - 0.07, +wc - g_w, z_bot))
            v2b = bm_g.verts.new((xx - 0.07, +wc, z_top))
        bm_g.faces.new((v0, v1, v2)).material_index = 0
        bm_g.faces.new((v2b, v1b, v0b)).material_index = 0
        bm_g.faces.new((v0, v2, v2b, v0b)).material_index = 1
        bm_g.faces.new((v2, v1, v1b, v2b)).material_index = 1
        bm_g.faces.new((v1, v0, v0b, v1b)).material_index = 1
        objs.append(C.create_mesh_obj(f"{name}_hapgak_{idx_g}", bm_g, material=[mat_plaster, mat_timber]))

    return objs


def _add_hanji_lantern(
    name: str,
    pos: Tuple[float, float, float],
    mat_frame: bpy.types.Material,
    mat_glow: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Traditional Joseon square hanging eave lantern (`사각 한지 초롱등`)."""
    x, y, z = pos
    parts: List[bpy.types.Object] = []
    parts.append(C.add_chamfered_beam(f"{name}_cord", (0.018, 0.018, 0.07), (x, y, z + 0.075), chamfer=0.0, material=mat_frame))
    parts.append(C.add_chamfered_beam(f"{name}_top", (0.11, 0.11, 0.024), (x, y, z + 0.042), chamfer=0.0, material=mat_frame))
    parts.append(C.add_chamfered_beam(f"{name}_core", (0.078, 0.078, 0.105), (x, y, z - 0.015), chamfer=0.0, material=mat_glow))
    parts.append(C.add_chamfered_beam(f"{name}_bot", (0.096, 0.096, 0.020), (x, y, z - 0.072), chamfer=0.0, material=mat_frame))
    return parts


def _add_lattice_window(
    name: str,
    center: Tuple[float, float, float],
    width: float,
    height: float,
    along_y: bool,
    mat_frame: bpy.types.Material,
    mat_paper: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Joseon recessed wooden lattice window (`격자 창살문`)."""
    cx, cy, cz = center
    parts: List[bpy.types.Object] = []
    th = 0.096
    if along_y:
        parts.append(C.add_chamfered_beam(f"{name}_pane", (th * 0.76, width - 0.04, height - 0.04), (cx, cy, cz), chamfer=0.0, material=mat_paper))
        parts.append(C.add_chamfered_beam(f"{name}_top", (th, width, 0.032), (cx, cy, cz + 0.5 * height), chamfer=0.0, material=mat_frame))
        parts.append(C.add_chamfered_beam(f"{name}_bot", (th, width, 0.032), (cx, cy, cz - 0.5 * height), chamfer=0.0, material=mat_frame))
        for sy in (-0.5 * width + 0.018, -0.15 * width, +0.15 * width, +0.5 * width - 0.018):
            parts.append(C.add_chamfered_beam(f"{name}_v_{sy:.2f}", (th, 0.024, height), (cx, cy + sy, cz), chamfer=0.0, material=mat_frame))
        parts.append(C.add_chamfered_beam(f"{name}_hmid", (th * 0.94, width - 0.03, 0.022), (cx, cy, cz), chamfer=0.0, material=mat_frame))
    else:
        parts.append(C.add_chamfered_beam(f"{name}_pane", (width - 0.04, th * 0.76, height - 0.04), (cx, cy, cz), chamfer=0.0, material=mat_paper))
        parts.append(C.add_chamfered_beam(f"{name}_top", (width, th, 0.032), (cx, cy, cz + 0.5 * height), chamfer=0.0, material=mat_frame))
        parts.append(C.add_chamfered_beam(f"{name}_bot", (width, th, 0.032), (cx, cy, cz - 0.5 * height), chamfer=0.0, material=mat_frame))
        for sx in (-0.5 * width + 0.018, -0.15 * width, +0.15 * width, +0.5 * width - 0.018):
            parts.append(C.add_chamfered_beam(f"{name}_v_{sx:.2f}", (0.024, th, height), (cx + sx, cy, cz), chamfer=0.0, material=mat_frame))
        parts.append(C.add_chamfered_beam(f"{name}_hmid", (width - 0.03, th * 0.94, 0.022), (cx, cy, cz), chamfer=0.0, material=mat_frame))
    return parts


def _add_hwacha_spoked_wheel(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    rot_deg: Tuple[float, float, float],
    mat_wood: bpy.types.Material,
    mat_hub: bpy.types.Material,
    mat_iron: bpy.types.Material,
) -> bpy.types.Object:
    """Round 16-segment Joseon `화차 수레바퀴` with slim rim, iron tire, iron hub collar, and 8 spokes."""
    bm = bmesh.new()
    n_seg = 16
    r_out = float(radius)
    r_tire = r_out + 0.010
    r_in = r_out - 0.032
    hh = 0.022

    rings_v = []
    for rad, hz in ((r_in, -hh), (r_out, -hh), (r_tire, -hh * 0.86), (r_tire, +hh * 0.86), (r_out, +hh), (r_in, +hh)):
        loop = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / float(n_seg)
            loop.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), hz)))
        rings_v.append(loop)

    n_prof = len(rings_v)
    for pi in range(n_prof):
        npi = (pi + 1) % n_prof
        m_idx = 2 if pi in (1, 2, 3) else 0
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((rings_v[pi][i], rings_v[pi][ni], rings_v[npi][ni], rings_v[npi][i])).material_index = m_idx

    b_hub = bmesh.new()
    bmesh.ops.create_cone(b_hub, cap_ends=True, cap_tris=False, segments=12, radius1=0.056, radius2=0.052, depth=0.088)
    for f in b_hub.faces:
        f.material_index = 1
    me_tmp = bpy.data.meshes.new("_tmp_hub")
    b_hub.to_mesh(me_tmp)
    b_hub.free()
    bm.from_mesh(me_tmp)
    bpy.data.meshes.remove(me_tmp)

    b_ring = bmesh.new()
    bmesh.ops.create_cone(b_ring, cap_ends=True, cap_tris=False, segments=12, radius1=0.068, radius2=0.068, depth=0.042)
    for f in b_ring.faces:
        f.material_index = 2
    me_ring = bpy.data.meshes.new("_tmp_ring")
    b_ring.to_mesh(me_ring)
    b_ring.free()
    bm.from_mesh(me_ring)
    bpy.data.meshes.remove(me_ring)

    b_pin = bmesh.new()
    bmesh.ops.create_cone(b_pin, cap_ends=True, cap_tris=False, segments=8, radius1=0.022, radius2=0.020, depth=0.13)
    for f in b_pin.faces:
        f.material_index = 2
    me_pin = bpy.data.meshes.new("_tmp_pin")
    b_pin.to_mesh(me_pin)
    b_pin.free()
    bm.from_mesh(me_pin)
    bpy.data.meshes.remove(me_pin)

    spoke_len = r_in - 0.048
    spoke_mid = 0.5 * (r_in + 0.052)
    for k in range(8):
        ang = (2.0 * math.pi * k) / 8.0
        b_sp = bmesh.new()
        bmesh.ops.create_cube(b_sp, size=1.0)
        bmesh.ops.transform(b_sp, matrix=Matrix.Diagonal((spoke_len, 0.021, 0.020, 1.0)), verts=list(b_sp.verts))
        rm = Euler((0.0, 0.0, ang), "XYZ").to_matrix().to_4x4()
        tm = Matrix.Translation((spoke_mid * math.cos(ang), spoke_mid * math.sin(ang), 0.0))
        bmesh.ops.transform(b_sp, matrix=tm @ rm, verts=list(b_sp.verts))
        for f in b_sp.faces:
            f.material_index = 0
        me_sp = bpy.data.meshes.new("_tmp_sp")
        b_sp.to_mesh(me_sp)
        b_sp.free()
        bm.from_mesh(me_sp)
        bpy.data.meshes.remove(me_sp)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_hub, mat_iron])
    return C.set_smooth_curved(obj, z_thresh=0.82)


def _add_open_wheelwright_jig(
    name: str,
    center_xy: Tuple[float, float],
    size: float,
    height: float,
    mat_frame: bpy.types.Material,
    mat_legs: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Open-center mortised timber wheelwright's assembly table (`화차 바퀴 조립틀`)."""
    cx, cy = center_xy
    hs = 0.5 * size - 0.042
    parts: List[bpy.types.Object] = []
    parts.append(C.add_chamfered_beam(f"{name}_rail_n", (size, 0.082, 0.046), (cx, cy + hs, height - 0.023), chamfer=0.005, material=mat_frame))
    parts.append(C.add_chamfered_beam(f"{name}_rail_s", (size, 0.082, 0.046), (cx, cy - hs, height - 0.023), chamfer=0.005, material=mat_frame))
    parts.append(C.add_chamfered_beam(f"{name}_rail_w", (0.082, size - 0.164, 0.046), (cx - hs, cy, height - 0.023), chamfer=0.005, material=mat_frame))
    parts.append(C.add_chamfered_beam(f"{name}_rail_e", (0.082, size - 0.164, 0.046), (cx + hs, cy, height - 0.023), chamfer=0.005, material=mat_frame))
    parts.append(C.add_chamfered_beam(f"{name}_axle_bar", (size - 0.10, 0.055, 0.034), (cx, cy, height - 0.032), chamfer=0.0, material=mat_legs))

    for sx in (-hs + 0.01, +hs - 0.01):
        for sy in (-hs + 0.01, +hs - 0.01):
            parts.append(C.add_chamfered_beam(
                f"{name}_leg_{sx:.2f}_{sy:.2f}", (0.052, 0.052, height - 0.03),
                (cx + sx, cy + sy, 0.5 * (height - 0.03)), chamfer=0.0, material=mat_legs,
            ))
    return parts


def _add_carpenter_workbench_multiplank(
    name: str,
    center_xy: Tuple[float, float],
    length: float,
    width: float,
    height: float,
    rot_z: float,
    plank_mats: Sequence[bpy.types.Material],
    mat_legs: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Joseon mortised carpenter workbench (`목공 작업대`) built with 3 individual longitudinal
    tabletop planks with visible 3D plank seams and natural wood-grain value variation!
    """
    cx, cy = center_xy
    parts: List[bpy.types.Object] = []
    rz = math.radians(rot_z)
    ca, sa = math.cos(rz), math.sin(rz)

    n_planks = 3
    gap = 0.008
    plank_w = (width - gap * (n_planks - 1)) / float(n_planks)
    for pi in range(n_planks):
        off_y = (-0.5 * width + 0.5 * plank_w) + pi * (plank_w + gap)
        px = cx - off_y * sa
        py = cy + off_y * ca
        p_mat = plank_mats[pi % len(plank_mats)]
        parts.append(C.add_chamfered_beam(
            f"{name}_plank_{pi}", (length, plank_w, 0.046), (px, py, height - 0.023),
            rot_deg=(0.0, 0.0, rot_z), chamfer=0.006, bevel_long_only=True, material=p_mat,
        ))

    for sx in (-0.36 * length, +0.36 * length):
        for sy in (-0.32 * width, +0.32 * width):
            lx = cx + sx * ca - sy * sa
            ly = cy + sx * sa + sy * ca
            parts.append(C.add_chamfered_beam(
                f"{name}_leg_{sx:.2f}_{sy:.2f}",
                (0.052, 0.052, height - 0.04),
                (lx, ly, 0.5 * (height - 0.04)),
                rot_deg=(0.0, 0.0, rot_z),
                chamfer=0.0,
                material=mat_legs,
            ))
        st_x = cx + sx * ca
        st_y = cy + sx * sa
        parts.append(C.add_chamfered_beam(
            f"{name}_str_{sx:.2f}",
            (0.036, width * 0.82, 0.036),
            (st_x, st_y, 0.11),
            rot_deg=(0.0, 0.0, rot_z),
            chamfer=0.0,
            material=mat_legs,
        ))
    return parts


def _add_front_corner_fortress_model(
    name: str,
    center_xy: Tuple[float, float],
    rot_z: float,
    mat_masonry: bpy.types.Material,
    mat_stone_light: bpy.types.Material,
    mat_dark_stone: bpy.types.Material,
    mat_wood_base: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Recognizable miniature Joseon Stone Fortification Scale Model (`석성 · 치성 · 여장 축조 모형`)
    positioned at the front courtyard corner:
      - Low wooden architect's base tray
      - 3-tier stepped stone batter (`퇴물림 성벽`) + projecting `치성` bastion + arched `홍예문` gate
      - 5 distinct crenellated `여장` merlon battlements with `총안` embrasure gaps and dark `옥개석` capstones.
    """
    cx, cy = center_xy
    rz = math.radians(rot_z)
    ca, sa = math.cos(rz), math.sin(rz)

    def _wpos(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, lz)

    parts: List[bpy.types.Object] = []
    # Architect's heavy timber model tray at z = 0..0.042m
    parts.append(C.add_chamfered_beam(
        f"{name}_base_tray", (0.44, 0.36, 0.042), (cx, cy, 0.021),
        rot_deg=(0.0, 0.0, rot_z), chamfer=0.006, bevel_long_only=True, material=mat_wood_base,
    ))

    # 3-tier stepped stone batter (`퇴물림 석축`) tapering upward: z = 0.042 -> 0.112 -> 0.180 -> 0.242
    batter_tiers = [
        (0.40, 0.22, 0.070, 0.077, mat_masonry),
        (0.36, 0.19, 0.068, 0.146, mat_stone_light),
        (0.33, 0.16, 0.062, 0.211, mat_masonry),
    ]
    for ti, (tw, td, th, tz, tmat) in enumerate(batter_tiers):
        parts.append(C.add_chamfered_beam(
            f"{name}_rampart_t{ti}", (tw, td, th), _wpos(0.0, +0.03, tz),
            rot_deg=(0.0, 0.0, rot_z), chamfer=0.006, bevel_long_only=True, material=tmat,
        ))

    # Projecting 2-tier stepped `치성` (flanking bastion) & recessed dark `홍예문` arched gate opening
    parts.append(C.add_chamfered_beam(
        f"{name}_bastion_lo", (0.15, 0.13, 0.125), _wpos(-0.11, -0.08, 0.104),
        rot_deg=(0.0, 0.0, rot_z), chamfer=0.006, bevel_long_only=True, material=mat_masonry,
    ))
    parts.append(C.add_chamfered_beam(
        f"{name}_bastion_hi", (0.13, 0.11, 0.078), _wpos(-0.11, -0.075, 0.205),
        rot_deg=(0.0, 0.0, rot_z), chamfer=0.005, bevel_long_only=True, material=mat_stone_light,
    ))
    # Arched fortress gate tunnel (`홍예문`)
    parts.append(C.add_chamfered_beam(
        f"{name}_hongye_gate", (0.082, 0.24, 0.115), _wpos(+0.07, +0.025, 0.100),
        rot_deg=(0.0, 0.0, rot_z), chamfer=0.008, bevel_long_only=True, material=mat_dark_stone,
    ))

    # 5 Crenellated `여장` battlements along top parapet + dark `옥개석` capstones
    merlon_spots = [
        (-0.12, +0.08),
        (-0.04, +0.08),
        (+0.05, +0.08),
        (+0.13, +0.08),
        (-0.11, -0.10),  # forward bastion merlon
    ]
    for mi, (mx, my) in enumerate(merlon_spots):
        parts.append(C.add_chamfered_beam(
            f"{name}_merlon_{mi}", (0.054, 0.036, 0.046), _wpos(mx, my, 0.265),
            rot_deg=(0.0, 0.0, rot_z), chamfer=0.0, material=mat_stone_light,
        ))
        parts.append(C.add_chamfered_beam(
            f"{name}_merlon_cap_{mi}", (0.060, 0.042, 0.012), _wpos(mx, my, 0.294),
            rot_deg=(0.0, 0.0, rot_z), chamfer=0.0, material=mat_dark_stone,
        ))

    return parts


def _add_gakgung_bow(
    name: str,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    span: float,
    strung: bool,
    mat_horn: bpy.types.Material,
    mat_wood: bpy.types.Material,
    mat_grip: bpy.types.Material,
    mat_string: bpy.types.Material,
) -> bpy.types.Object:
    """Korean composite horn bow (`각궁`) with double-reflexed limbs and crimson grip."""
    bm = bmesh.new()
    hs = 0.5 * float(span)
    if strung:
        ctrl = [
            (-hs, -0.14),
            (-hs * 0.78, -0.03),
            (-hs * 0.42, +0.085),
            (-hs * 0.14, +0.048),
            (0.0, +0.034),
            (+hs * 0.14, +0.048),
            (+hs * 0.42, +0.085),
            (+hs * 0.78, -0.03),
            (+hs, -0.14),
        ]
    else:
        ctrl = [
            (-hs * 0.90, +0.16),
            (-hs * 0.62, +0.05),
            (-hs * 0.28, -0.02),
            (0.0, -0.035),
            (+hs * 0.28, -0.02),
            (+hs * 0.62, +0.05),
            (+hs * 0.90, +0.16),
        ]

    loops = []
    n_pts = len(ctrl)
    for i, (px, py) in enumerate(ctrl):
        if i == 0:
            tx, ty = ctrl[1][0] - px, ctrl[1][1] - py
        elif i == n_pts - 1:
            tx, ty = px - ctrl[-2][0], py - ctrl[-2][1]
        else:
            tx, ty = ctrl[i + 1][0] - ctrl[i - 1][0], ctrl[i + 1][1] - ctrl[i - 1][1]
        tlen = max(1e-4, math.hypot(tx, ty))
        nx, ny = -ty / tlen, tx / tlen
        t_center = abs(i - 0.5 * (n_pts - 1)) / (0.5 * (n_pts - 1))
        w = 0.017 * (1.0 - 0.32 * t_center)
        hz = 0.014 * (1.0 - 0.28 * t_center)
        v0 = bm.verts.new((px - nx * w, py - ny * w, -hz))
        v1 = bm.verts.new((px + nx * w, py + ny * w, -hz))
        v2 = bm.verts.new((px + nx * w, py + ny * w, +hz))
        v3 = bm.verts.new((px - nx * w, py - ny * w, +hz))
        loops.append((v0, v1, v2, v3, t_center))

    for i in range(len(loops) - 1):
        a, b = loops[i], loops[i + 1]
        tc = 0.5 * (a[4] + b[4])
        m_idx = 2 if tc < 0.22 else (1 if tc > 0.70 else 0)
        for q in (
            (a[0], a[1], b[1], b[0]),
            (a[1], a[2], b[2], b[1]),
            (a[2], a[3], b[3], b[2]),
            (a[3], a[0], b[0], b[3]),
        ):
            bm.faces.new(q).material_index = m_idx
    bm.faces.new((loops[0][3], loops[0][2], loops[0][1], loops[0][0])).material_index = 1
    bm.faces.new((loops[-1][0], loops[-1][1], loops[-1][2], loops[-1][3])).material_index = 1

    if strung:
        s_b = bmesh.new()
        bmesh.ops.create_cube(s_b, size=1.0)
        bmesh.ops.transform(
            s_b,
            matrix=Matrix.Translation((0.0, -0.135, 0.0)) @ Matrix.Diagonal((span * 0.98, 0.008, 0.008, 1.0)),
            verts=list(s_b.verts),
        )
        for f in s_b.faces:
            f.material_index = 3
        me_s = bpy.data.meshes.new("_tmp_str")
        s_b.to_mesh(me_s)
        s_b.free()
        bm.from_mesh(me_s)
        bpy.data.meshes.remove(me_s)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_horn, mat_wood, mat_grip, mat_string])


def _add_log_and_timber_pile(
    name: str,
    center_xy: Tuple[float, float],
    length: float,
    along_y: bool,
    mat_bark: bpy.types.Material,
    mat_cut: bpy.types.Material,
    mat_beam: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Substantial Joseon squared balk & round pine log pile resting cleanly on ground skids (`고임목`)."""
    cx, cy = center_xy
    parts: List[bpy.types.Object] = []
    for sk_off in (-0.24 * length, +0.24 * length):
        if along_y:
            parts.append(C.add_chamfered_beam(f"{name}_skid_{sk_off:.2f}", (0.24, 0.045, 0.034), (cx, cy + sk_off, 0.017), chamfer=0.0, material=mat_bark))
        else:
            parts.append(C.add_chamfered_beam(f"{name}_skid_{sk_off:.2f}", (0.045, 0.24, 0.034), (cx + sk_off, cy, 0.017), chamfer=0.0, material=mat_bark))

    base_z = 0.034
    r = 0.060
    rot = (90.0, 0.0, 0.0) if along_y else (0.0, 90.0, 0.0)
    if along_y:
        parts.append(C.add_chamfered_beam(f"{name}_balk", (0.115, length, 0.110), (cx - 0.064, cy, base_z + 0.055), chamfer=0.008, bevel_long_only=True, material=mat_beam))
    else:
        parts.append(C.add_chamfered_beam(f"{name}_balk", (length, 0.115, 0.110), (cx, cy - 0.064, base_z + 0.055), chamfer=0.008, bevel_long_only=True, material=mat_beam))

    for idx, (off, zz) in enumerate(((+0.064, r), (0.0, r * 2.55))):
        px = cx + (off if along_y else 0.0)
        py = cy + (0.0 if along_y else off)
        pz = base_z + zz
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=r, radius2=r * 0.96, depth=length * (0.96 if idx == 1 else 1.0))
        for f in bm.faces:
            f.material_index = 1 if abs(f.normal.z) > 0.85 else 0
        rm = Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation((px, py, pz)) @ rm, verts=list(bm.verts))
        parts.append(C.create_mesh_obj(f"{name}_log_{idx}", bm, material=[mat_bark, mat_cut]))
    return parts


def _add_iron_hooped_barrel(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    radius: float,
    height: float,
    mat_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
) -> bpy.types.Object:
    """Coopered wooden barrel (`쇠테 나무통`) with convex stave bilge and two raised dark iron hoop bands."""
    bm = bmesh.new()
    segs = 10
    r = float(radius)
    h = float(height)
    prof = [
        (0.86, 0.00, 0),
        (0.96, 0.18, 0),
        (1.01, 0.20, 1),
        (1.02, 0.30, 0),
        (1.04, 0.50, 0),
        (1.02, 0.70, 1),
        (1.01, 0.80, 0),
        (0.90, 1.00, 0),
    ]
    rings = []
    for rmul, zf, _ in prof:
        row = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / float(segs)
            row.append(bm.verts.new((r * rmul * math.cos(ang), r * rmul * math.sin(ang), h * zf)))
        rings.append(row)

    for ri in range(len(prof) - 1):
        m_idx = prof[ri][2]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = m_idx

    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0

    bmesh.ops.transform(bm, matrix=Matrix.Translation((center_xy[0], center_xy[1], base_z)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron])
    return C.set_smooth_curved(obj, z_thresh=0.88)


def _add_cordwood_rack(
    name: str,
    center_xy: Tuple[float, float],
    along_y: bool,
    mat_bark: bpy.types.Material,
    mat_split: bpy.types.Material,
    mat_post: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Tightly packed Joseon split-firewood stack (`장작더미`) on wooden sill with end stakes."""
    cx, cy = center_xy
    parts: List[bpy.types.Object] = []
    stack_span = 0.58
    billet_len = 0.21
    rot = (0.0, 90.0, 0.0) if along_y else (90.0, 0.0, 0.0)

    if along_y:
        parts.append(C.add_chamfered_beam(f"{name}_sill", (0.17, stack_span + 0.06, 0.026), (cx, cy, 0.013), chamfer=0.0, material=mat_post))
        for sy in (-0.5 * stack_span - 0.025, +0.5 * stack_span + 0.025):
            parts.append(C.add_chamfered_beam(f"{name}_post_{sy:.2f}", (0.036, 0.036, 0.28), (cx - 0.03, cy + sy, 0.14), chamfer=0.0, material=mat_post))
    else:
        parts.append(C.add_chamfered_beam(f"{name}_sill", (stack_span + 0.06, 0.17, 0.026), (cx, cy, 0.013), chamfer=0.0, material=mat_post))
        for sx in (-0.5 * stack_span - 0.025, +0.5 * stack_span + 0.025):
            parts.append(C.add_chamfered_beam(f"{name}_post_{sx:.2f}", (0.036, 0.036, 0.28), (cx + sx, cy - 0.03, 0.14), chamfer=0.0, material=mat_post))

    bm = bmesh.new()
    r = 0.046
    tiers = [
        (0.026 + r * 0.92, 6),
        (0.026 + r * 2.45, 5),
        (0.026 + r * 3.95, 4),
    ]
    rm_base = Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
    for ti, (zz, cnt) in enumerate(tiers):
        spacing = 0.090
        start_o = -0.5 * (cnt - 1) * spacing
        for k in range(cnt):
            off = start_o + k * spacing
            px = cx if along_y else (cx + off)
            py = (cy + off) if along_y else cy
            b_sub = bmesh.new()
            bmesh.ops.create_cone(b_sub, cap_ends=True, cap_tris=False, segments=6, radius1=r, radius2=r * 0.95, depth=billet_len)
            for fi_idx, f in enumerate(b_sub.faces):
                if abs(f.normal.z) > 0.85 or (fi_idx + ti + k) % 3 == 0:
                    f.material_index = 1
                else:
                    f.material_index = 0
            spin = Euler((0.0, 0.0, math.radians(30.0 * (ti + k))), "XYZ").to_matrix().to_4x4()
            bmesh.ops.transform(b_sub, matrix=Matrix.Translation((px, py, zz)) @ rm_base @ spin, verts=list(b_sub.verts))
            me_tmp = bpy.data.meshes.new("_tmp_billet")
            b_sub.to_mesh(me_tmp)
            b_sub.free()
            bm.from_mesh(me_tmp)
            bpy.data.meshes.remove(me_tmp)

    parts.append(C.create_mesh_obj(f"{name}_billets", bm, material=[mat_bark, mat_split]))
    return parts


def _add_stave_bucket_with_poles(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    mat_wood: bpy.types.Material,
    mat_hoop: bpy.types.Material,
    mat_bamboo: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Wooden coopered bucket (`나무 연장통`) banded with iron hoop and holding bow staves/poles."""
    cx, cy = center_xy
    parts: List[bpy.types.Object] = []
    parts.append(C.add_tapered_cylinder(
        f"{name}_tub", r_bottom=0.11, r_top=0.138, height=0.25, vertices=10,
        center=(cx, cy, base_z + 0.125), bevel_width=0.0, material=mat_wood,
    ))
    parts.append(C.add_tapered_cylinder(
        f"{name}_hoop", r_bottom=0.130, r_top=0.134, height=0.034, vertices=10,
        center=(cx, cy, base_z + 0.155), bevel_width=0.0, cap_ends=False, material=mat_hoop,
    ))
    pole_specs = [
        (-0.03, -0.02, (8.0, -6.0, 10.0), 0.45, mat_bamboo),
        (+0.035, +0.02, (-7.0, 9.0, -15.0), 0.50, mat_wood),
        (-0.01, +0.035, (-5.0, -8.0, 25.0), 0.42, mat_bamboo),
    ]
    for i, (dx, dy, rdeg, plen, pmat) in enumerate(pole_specs):
        parts.append(C.add_tapered_cylinder(
            f"{name}_pole_{i}", r_bottom=0.016, r_top=0.014, height=plen, vertices=6,
            center=(cx + dx, cy + dy, base_z + 0.25), rot_deg=rdeg, bevel_width=0.0, material=pmat,
        ))
    return parts


def _add_hanji_blueprint_pyeongsang(
    name: str,
    center: Tuple[float, float, float],
    mat_wood: bpy.types.Material,
    mat_frame: bpy.types.Material,
    mat_paper: bpy.types.Material,
    mat_ink: bpy.types.Material,
    mat_red: bpy.types.Material,
    mat_bronze: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Joseon wooden drafting `평상` platform topped with an unrolled `한지 축성 도면`."""
    cx, cy, base_z = center
    parts: List[bpy.types.Object] = []
    ph = 0.19
    sz = base_z + ph

    parts.append(C.add_chamfered_beam(f"{name}_deck", (0.86, 0.54, 0.042), (cx, cy, sz - 0.021), chamfer=0.008, bevel_long_only=True, material=mat_wood))
    for sx in (-0.36, +0.36):
        for sy in (-0.21, +0.21):
            parts.append(C.add_chamfered_beam(
                f"{name}_leg_{sx:.2f}_{sy:.2f}", (0.048, 0.048, ph - 0.035),
                (cx + sx, cy + sy, base_z + 0.5 * (ph - 0.035)), chamfer=0.0, material=mat_frame,
            ))

    parts.append(C.add_chamfered_beam(f"{name}_sheet", (0.64, 0.40, 0.012), (cx - 0.03, cy, sz + 0.006), chamfer=0.0, material=mat_paper))
    for sx in (-0.35, +0.29):
        parts.append(C.add_tapered_cylinder(
            f"{name}_roll_{sx:.2f}", r_bottom=0.026, r_top=0.026, height=0.42, vertices=8,
            center=(cx + sx, cy, sz + 0.024), rot_deg=(90.0, 0.0, 0.0), bevel_width=0.0, material=mat_paper,
        ))
        parts.append(C.add_tapered_cylinder(
            f"{name}_dowel_{sx:.2f}", r_bottom=0.012, r_top=0.012, height=0.47, vertices=6,
            center=(cx + sx, cy, sz + 0.024), rot_deg=(90.0, 0.0, 0.0), bevel_width=0.0, material=mat_frame,
        ))

    iz = sz + 0.014
    parts.append(C.add_chamfered_beam(f"{name}_ink_n", (0.38, 0.020, 0.005), (cx - 0.03, cy + 0.11, iz), chamfer=0.0, material=mat_ink))
    parts.append(C.add_chamfered_beam(f"{name}_ink_s", (0.38, 0.020, 0.005), (cx - 0.03, cy - 0.11, iz), chamfer=0.0, material=mat_ink))
    parts.append(C.add_chamfered_beam(f"{name}_ink_w", (0.020, 0.22, 0.005), (cx - 0.21, cy, iz), chamfer=0.0, material=mat_ink))
    parts.append(C.add_chamfered_beam(f"{name}_ink_e", (0.020, 0.22, 0.005), (cx + 0.15, cy, iz), chamfer=0.0, material=mat_ink))
    parts.append(C.add_chamfered_beam(f"{name}_red_gate", (0.09, 0.06, 0.006), (cx - 0.03, cy - 0.12, iz + 0.001), chamfer=0.0, material=mat_red))
    parts.append(C.add_chamfered_beam(f"{name}_red_seal", (0.048, 0.048, 0.006), (cx + 0.20, cy + 0.12, iz + 0.001), chamfer=0.0, material=mat_red))

    parts.append(C.add_chamfered_beam(f"{name}_weight_l", (0.028, 0.14, 0.020), (cx - 0.28, cy + 0.05, sz + 0.020), chamfer=0.0, material=mat_bronze))
    parts.append(C.add_chamfered_beam(f"{name}_inkstone", (0.075, 0.11, 0.024), (cx + 0.36, cy - 0.06, sz + 0.012), chamfer=0.0, material=mat_ink))

    return parts


def _add_wall_tool_rack(
    name: str,
    wall_x: float,
    center_y: float,
    center_z: float,
    mat_wood: bpy.types.Material,
    mat_handle: bpy.types.Material,
    mat_iron: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Carpenter's wall-mounted tool rack (`목공 연장 걸이`) on the Left Wing interior wall."""
    parts: List[bpy.types.Object] = []
    parts.append(C.add_chamfered_beam(f"{name}_rail_hi", (0.032, 0.62, 0.044), (wall_x, center_y, center_z + 0.14), chamfer=0.0, material=mat_wood))
    parts.append(C.add_chamfered_beam(f"{name}_rail_lo", (0.026, 0.62, 0.034), (wall_x, center_y, center_z - 0.12), chamfer=0.0, material=mat_wood))

    tx = wall_x + 0.028
    sy = center_y - 0.18
    parts.append(C.add_chamfered_beam(f"{name}_saw_l", (0.020, 0.024, 0.28), (tx, sy - 0.08, center_z), chamfer=0.0, material=mat_handle))
    parts.append(C.add_chamfered_beam(f"{name}_saw_r", (0.020, 0.024, 0.28), (tx, sy + 0.08, center_z), chamfer=0.0, material=mat_handle))
    parts.append(C.add_chamfered_beam(f"{name}_saw_mid", (0.020, 0.17, 0.024), (tx, sy, center_z + 0.03), chamfer=0.0, material=mat_handle))
    parts.append(C.add_chamfered_beam(f"{name}_saw_blade", (0.008, 0.17, 0.020), (tx + 0.005, sy, center_z - 0.11), chamfer=0.0, material=mat_iron))

    qy = center_y + 0.03
    parts.append(C.add_chamfered_beam(f"{name}_sq_v", (0.010, 0.024, 0.24), (tx, qy, center_z + 0.01), chamfer=0.0, material=mat_iron))
    parts.append(C.add_chamfered_beam(f"{name}_sq_h", (0.010, 0.13, 0.024), (tx, qy + 0.055, center_z + 0.12), chamfer=0.0, material=mat_iron))

    ay = center_y + 0.21
    parts.append(C.add_chamfered_beam(f"{name}_adze_shaft", (0.020, 0.022, 0.26), (tx, ay, center_z - 0.01), chamfer=0.0, material=mat_handle))
    parts.append(C.add_chamfered_beam(f"{name}_adze_head", (0.075, 0.036, 0.032), (tx + 0.025, ay, center_z + 0.10), chamfer=0.0, material=mat_iron))

    return parts


# ==============================================================================
# MAIN ASSET BUILDER ENTRY POINT (ROUND 3)
# ==============================================================================

def build_wood_workshop(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    """Build the 1592 Joseon `wood_workshop` (선공감 · 장인방, 3x3m) static_ortho asset."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("wood_workshop")

    # --------------------------------------------------------------------------
    # HIGH-CONTRAST HISTORICAL JOSEON PBR PALETTE (ROUND 3)
    # --------------------------------------------------------------------------
    # 1. Directional `암키와` clay tile-course material + dark weathered charcoal ridges (#383C42)
    mat_giwa_amkiwa = _create_giwa_amkiwa_material("mat_giwa_amkiwa_courses")
    mat_ridge_dark = C.custom_pbr_material(
        "mat_ridge_charcoal", base_hex="#383C42", metallic=0.05, roughness=0.58,
        noise_scale=24.0, color_var=0.14, rough_var=0.12, bump_strength=0.14, voronoi_mix=0.18,
    )
    mat_ridge_cap = C.custom_pbr_material(
        "mat_ridge_highlight", base_hex="#474D56", metallic=0.06, roughness=0.54,
        noise_scale=24.0, color_var=0.14, rough_var=0.12, bump_strength=0.14, voronoi_mix=0.18,
    )
    mat_mortar_subtle = C.custom_pbr_material(
        "mat_mortar_subtle", base_hex="#8A8C8E", metallic=0.0, roughness=0.82,
        noise_scale=22.0, color_var=0.10, rough_var=0.08, bump_strength=0.10, voronoi_mix=0.12,
    )

    # 2. Procedural `장대석` ashlar granite masonry with crisp block courses & dark recessed mortar lines
    mat_granite_masonry = _create_granite_masonry_material("mat_granite_jangdaeseok")
    mat_ashlar_light = C.custom_pbr_material(
        "mat_ashlar_light", base_hex="#B4B9C1", metallic=0.02, roughness=0.78,
        noise_scale=18.0, color_var=0.14, rough_var=0.10, bump_strength=0.18, voronoi_mix=0.25,
    )
    mat_ashlar_seam = C.custom_pbr_material(
        "mat_ashlar_seam", base_hex="#3A3D43", metallic=0.03, roughness=0.88,
        noise_scale=18.0, color_var=0.18, rough_var=0.10, bump_strength=0.22, voronoi_mix=0.30,
    )

    # 3. Two-tone feathered courtyard packed earth (flush inside courtyard, transitions softly at border)
    mat_courtyard_loam = C.custom_pbr_material(
        "mat_courtyard_loam", base_hex="#6C6255", metallic=0.0, roughness=0.94,
        noise_scale=22.0, color_var=0.18, rough_var=0.10, bump_strength=0.20, voronoi_mix=0.28,
    )
    mat_courtyard_margin = C.custom_pbr_material(
        "mat_courtyard_margin", base_hex="#474038", metallic=0.0, roughness=0.95,
        noise_scale=20.0, color_var=0.16, rough_var=0.08, bump_strength=0.16, voronoi_mix=0.25,
    )

    # 4. Multi-plank wood value variation palette (Golden / Honey / Amber Planed Pine + Deep Mahogany Red-Pine)
    mat_golden_pine = C.custom_pbr_material(
        "mat_golden_pine", base_hex="#CCA05E", metallic=0.0, roughness=0.56,
        noise_scale=18.0, color_var=0.14, rough_var=0.10, bump_strength=0.14, voronoi_mix=0.06,
    )
    mat_light_pine = C.custom_pbr_material(
        "mat_light_pine", base_hex="#DAB273", metallic=0.0, roughness=0.54,
        noise_scale=20.0, color_var=0.12, rough_var=0.10, bump_strength=0.12, voronoi_mix=0.06,
    )
    mat_amber_pine = C.custom_pbr_material(
        "mat_amber_pine", base_hex="#B48143", metallic=0.0, roughness=0.58,
        noise_scale=18.0, color_var=0.15, rough_var=0.10, bump_strength=0.14, voronoi_mix=0.08,
    )
    mat_deep_pine = C.custom_pbr_material(
        "mat_deep_pine", base_hex="#5C2E1B", metallic=0.0, roughness=0.64,
        noise_scale=16.0, color_var=0.18, rough_var=0.14, bump_strength=0.20, voronoi_mix=0.10,
    )

    mat_plaster = C.get_pbr_material("hanok_plaster")
    mat_oak = C.get_pbr_material("oiled_oak")
    mat_bark = C.custom_pbr_material(
        "mat_dark_bark", base_hex="#57311E", metallic=0.0, roughness=0.88,
        noise_scale=22.0, color_var=0.24, rough_var=0.14, bump_strength=0.30, voronoi_mix=0.38,
    )
    mat_bamboo = C.get_pbr_material("bamboo_shaft")
    mat_dancheong_red = C.get_pbr_material("dancheong_red")
    mat_hanji_glow = C.get_pbr_material("hanji_warm")
    mat_hanji_scroll = C.custom_pbr_material(
        "mat_hanji_scroll", base_hex="#F4E7C5", metallic=0.0, roughness=0.76,
        noise_scale=22.0, color_var=0.08, rough_var=0.08, bump_strength=0.06, voronoi_mix=0.08,
    )
    mat_hanji_window = C.custom_pbr_material(
        "mat_hanji_window", base_hex="#9E8968", metallic=0.0, roughness=0.80,
        noise_scale=20.0, color_var=0.14, rough_var=0.10, bump_strength=0.08, voronoi_mix=0.10,
    )
    mat_iron = C.get_pbr_material("dark_steel")
    mat_lacquer = C.get_pbr_material("ashigaru_lacquer")
    mat_ink = C.get_pbr_material("ash_charcoal")
    mat_bronze = C.get_pbr_material("bronze_cannon")
    mat_onggi = C.get_pbr_material("onggi_glaze")
    mat_string = C.get_pbr_material("straw_sack")

    parts: List[bpy.types.Object] = []

    # --------------------------------------------------------------------------
    # 1. FLUSH COURTYARD PACKED-EARTH PAD & GRANITE PAVERS (Inside 3x3m Square!)
    # --------------------------------------------------------------------------
    parts.append(C.add_chamfered_beam(
        "courtyard_margin_pad", size=(1.50, 1.50, 0.012), center=(+0.53, -0.53, 0.006),
        chamfer=0.0, material=mat_courtyard_margin,
    ))
    parts.append(C.add_chamfered_beam(
        "courtyard_loam_pad", size=(1.34, 1.34, 0.018), center=(+0.45, -0.45, 0.009),
        chamfer=0.0, material=mat_courtyard_loam,
    ))
    for idx_s, (sx, sy, sw, sd) in enumerate((
        (+0.10, -0.52, 0.26, 0.24),
        (+0.52, -0.10, 0.24, 0.26),
        (+0.14, -0.14, 0.24, 0.24),
        (+0.46, -0.46, 0.68, 0.68),
    )):
        parts.append(C.add_chamfered_beam(
            f"courtyard_paver_{idx_s}", size=(sw, sd, 0.024), center=(sx, sy, 0.012),
            chamfer=0.0, material=mat_granite_masonry,
        ))

    # --------------------------------------------------------------------------
    # 2. L-SHAPED GRANITE PLINTH (`장대석 기단`) WITH 2-COURSE STEPPED MASONRY
    # --------------------------------------------------------------------------
    plinth_h = 0.22
    h_foot = 0.068
    h_mid = 0.092
    h_cap = plinth_h - h_foot - h_mid  # 0.060

    # Lower protruding footing course (`지대석`, z = 0..0.068m) with procedural masonry joints
    parts.append(C.add_chamfered_beam(
        "plinth_left_footing", (1.13, 2.64, h_foot), (-0.78, +0.01, 0.5 * h_foot),
        chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
    ))
    parts.append(C.add_chamfered_beam(
        "plinth_right_footing", (1.53, 1.13, h_foot), (+0.54, +0.78, 0.5 * h_foot),
        chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
    ))

    # Dark recessed stone seam core for middle `면석` course (z = 0.068..0.160m)
    parts.append(C.add_chamfered_beam(
        "plinth_left_seam_core", (1.05, 2.56, h_mid), (-0.78, +0.01, h_foot + 0.5 * h_mid),
        chamfer=0.0, material=mat_ashlar_seam,
    ))
    parts.append(C.add_chamfered_beam(
        "plinth_right_seam_core", (1.46, 1.05, h_mid), (+0.52, +0.78, h_foot + 0.5 * h_mid),
        chamfer=0.0, material=mat_ashlar_seam,
    ))

    # Middle `면석` dressed ashlar stone blocks separated by 3cm deep dark vertical joints!
    z_mid_c = h_foot + 0.5 * h_mid
    for bi, yy in enumerate((-1.03, -0.51, +0.01, +0.53, +1.05)):
        parts.append(C.add_chamfered_beam(
            f"ashlar_outer_w_{bi}", (0.10, 0.47, h_mid - 0.006), (-1.275, yy, z_mid_c),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))
    for bi, xx in enumerate((-1.03, -0.51, +0.01, +0.53, +1.03)):
        parts.append(C.add_chamfered_beam(
            f"ashlar_outer_n_{bi}", (0.47, 0.10, h_mid - 0.006), (xx, +1.275, z_mid_c),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))
    for bi, xx in enumerate((-1.04, -0.52)):
        parts.append(C.add_chamfered_beam(
            f"ashlar_gable_l_{bi}", (0.47, 0.10, h_mid - 0.006), (xx, -1.255, z_mid_c),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))
    for bi, yy in enumerate((+0.52, +1.04)):
        parts.append(C.add_chamfered_beam(
            f"ashlar_gable_r_{bi}", (0.10, 0.47, h_mid - 0.006), (+1.255, yy, z_mid_c),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))
    for bi, yy in enumerate((-1.02, -0.52, -0.02)):
        parts.append(C.add_chamfered_beam(
            f"ashlar_in_l_{bi}", (0.10, 0.46, h_mid - 0.006), (-0.265, yy, z_mid_c),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))
    for bi, xx in enumerate((+0.02, +0.52, +1.02)):
        parts.append(C.add_chamfered_beam(
            f"ashlar_in_r_{bi}", (0.46, 0.10, h_mid - 0.006), (xx, +0.265, z_mid_c),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))

    # Overhanging segmented top `갑석` coping slabs with masonry joints
    z_cap_c = h_foot + h_mid + 0.5 * h_cap
    for ci, (cx, cy, cw, cd) in enumerate((
        (-0.78, -0.84, 1.14, 0.88),
        (-0.78, +0.04, 1.14, 0.83),
        (-0.78, +0.90, 1.14, 0.85),
        (+0.16, +0.78, 0.71, 1.14),
        (+0.91, +0.78, 0.76, 1.14),
    )):
        parts.append(C.add_chamfered_beam(
            f"plinth_coping_{ci}", (cw, cd, h_cap), (cx, cy, z_cap_c),
            chamfer=0.008, bevel_long_only=True, material=mat_granite_masonry,
        ))

    # Courtyard stairs 1 & 2 + exterior side steps with masonry block joints
    for si, (sw, sh, sx) in enumerate(((0.15, 0.19, -0.15), (0.15, 0.10, -0.02))):
        parts.append(C.add_chamfered_beam(
            f"stair_left_{si}", (sw, 0.42, sh), (sx, -0.52, 0.5 * sh),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))
    parts.append(C.add_chamfered_beam(
        "courtyard_seat_stone", (0.20, 0.24, 0.15), (-0.06, -0.80, 0.075),
        chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
    ))

    for si, (sd, sh, sy) in enumerate(((0.15, 0.19, +0.15), (0.15, 0.10, +0.02))):
        parts.append(C.add_chamfered_beam(
            f"stair_right_{si}", (0.42, sd, sh), (+0.52, sy, 0.5 * sh),
            chamfer=0.006, bevel_long_only=True, material=mat_granite_masonry,
        ))

    for si, (sw, sh, sx) in enumerate(((0.10, 0.17, -1.34), (0.09, 0.09, -1.39))):
        parts.append(C.add_chamfered_beam(
            f"stair_outer_{si}", (sw, 0.36, sh), (sx, -1.02, 0.5 * sh),
            chamfer=0.005, bevel_long_only=True, material=mat_granite_masonry,
        ))

    # --------------------------------------------------------------------------
    # 3. RAISED WOODEN MARU FLOOR (`우물마루`), DEEP RED-PINE COLUMNS, WALLS & WINDOWS
    # --------------------------------------------------------------------------
    maru_z = plinth_h + 0.045
    parts.append(C.add_chamfered_beam("maru_left_deck", (0.92, 2.44, 0.045), (-0.78, +0.01, plinth_h + 0.0225), chamfer=0.0, material=mat_oak))
    parts.append(C.add_chamfered_beam("maru_right_deck", (1.52, 0.92, 0.045), (+0.45, +0.78, plinth_h + 0.0225), chamfer=0.0, material=mat_oak))
    parts.append(C.add_chamfered_beam("maru_trim_l_in", (0.055, 1.54, 0.052), (-0.33, -0.42, plinth_h + 0.026), chamfer=0.004, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("maru_trim_r_in", (1.54, 0.055, 0.052), (+0.42, +0.33, plinth_h + 0.026), chamfer=0.004, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("maru_trim_l_front", (0.94, 0.055, 0.052), (-0.78, -1.19, plinth_h + 0.026), chamfer=0.004, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("maru_trim_r_front", (0.055, 0.94, 0.052), (+1.19, +0.78, plinth_h + 0.026), chamfer=0.004, material=mat_deep_pine))

    col_coords = [
        (-1.21, +1.21),
        (-1.21, +0.34),
        (-1.21, -0.48),
        (-1.21, -1.19),
        (-0.35, -1.19),
        (-0.35, -0.48),
        (-0.35, +0.35),
        (-0.34, +1.21),
        (+0.48, +1.21),
        (+1.19, +1.21),
        (+1.19, +0.35),
        (+0.48, +0.35),
    ]
    col_top_z = 1.20
    col_h = col_top_z - maru_z
    for ci, (cx, cy) in enumerate(col_coords):
        parts.append(C.add_chamfered_beam(
            f"col_base_{ci}", (0.13, 0.13, 0.055), (cx, cy, plinth_h + 0.0275),
            chamfer=0.0, material=mat_ashlar_light,
        ))
        parts.append(C.add_tapered_cylinder(
            f"col_shaft_{ci}", r_bottom=0.056, r_top=0.050, height=col_h, vertices=8,
            center=(cx, cy, maru_z + 0.5 * col_h), bevel_width=0.0, material=mat_deep_pine,
        ))

    for xi, x_pos in enumerate((-1.21, -0.35)):
        y_end = +1.23 if xi == 0 else +0.37
        y_len = y_end - (-1.23)
        y_mid = 0.5 * (y_end + (-1.23))
        parts.append(C.add_chamfered_beam(f"lintel_l_{xi}", (0.09, y_len, 0.075), (x_pos, y_mid, col_top_z - 0.02), chamfer=0.005, material=mat_deep_pine))
        parts.append(C.add_chamfered_beam(f"dori_l_{xi}", (0.075, y_len + 0.05, 0.055), (x_pos, y_mid, col_top_z + 0.045), chamfer=0.0, material=mat_dancheong_red))

    for yi, y_pos in enumerate((+1.21, +0.35)):
        x_start = -1.23 if yi == 0 else -0.37
        x_len = (+1.23) - x_start
        x_mid = 0.5 * (x_start + 1.23)
        parts.append(C.add_chamfered_beam(f"lintel_r_{yi}", (x_len, 0.09, 0.075), (x_mid, y_pos, col_top_z - 0.02), chamfer=0.005, material=mat_deep_pine))
        parts.append(C.add_chamfered_beam(f"dori_r_{yi}", (x_len + 0.05, 0.075, 0.055), (x_mid, y_pos, col_top_z + 0.045), chamfer=0.0, material=mat_dancheong_red))

    for bi, yy in enumerate((-1.19, -0.48, +0.35)):
        parts.append(C.add_chamfered_beam(f"tiebeam_l_{bi}", (0.92, 0.085, 0.075), (-0.78, yy, col_top_z - 0.01), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("kingpost_l_front", (0.07, 0.07, 0.26), (-0.78, -1.19, col_top_z + 0.15), chamfer=0.0, material=mat_deep_pine))

    for bi, xx in enumerate((+1.19, +0.48)):
        parts.append(C.add_chamfered_beam(f"tiebeam_r_{bi}", (0.085, 0.92, 0.075), (xx, +0.78, col_top_z - 0.01), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("kingpost_r_front", (0.07, 0.07, 0.26), (+1.19, +0.78, col_top_z + 0.15), chamfer=0.0, material=mat_deep_pine))

    # Front Gable Porch Wooden Balustrades (`난간`)
    rail_top_z = maru_z + 0.32
    rail_bot_z = maru_z + 0.06
    parts.append(C.add_chamfered_beam("rail_l_top", (0.84, 0.048, 0.036), (-0.78, -1.19, rail_top_z), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("rail_l_bot", (0.84, 0.040, 0.030), (-0.78, -1.19, rail_bot_z), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("rail_l_panel", (0.80, 0.022, 0.13), (-0.78, -1.19, maru_z + 0.14), chamfer=0.0, material=mat_golden_pine))
    for bx in (-1.05, -0.92, -0.78, -0.64, -0.51):
        parts.append(C.add_chamfered_beam(f"bal_l_{bx:.2f}", (0.026, 0.026, 0.25), (bx, -1.19, maru_z + 0.19), chamfer=0.0, material=mat_deep_pine))

    parts.append(C.add_chamfered_beam("rail_r_top", (0.048, 0.84, 0.036), (+1.19, +0.78, rail_top_z), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("rail_r_bot", (0.040, 0.84, 0.030), (+1.19, +0.78, rail_bot_z), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("rail_r_panel", (0.022, 0.80, 0.13), (+1.19, +0.78, maru_z + 0.14), chamfer=0.0, material=mat_golden_pine))
    for by in (+0.51, +0.64, +0.78, +0.92, +1.05):
        parts.append(C.add_chamfered_beam(f"bal_r_{by:.2f}", (0.026, 0.026, 0.25), (+1.19, by, maru_z + 0.19), chamfer=0.0, material=mat_deep_pine))

    # Outer Back Walls: White `한옥 회벽` Plaster + Deep Red-Pine Wainscot + 6 Lattice Windows
    wall_h = col_top_z - maru_z - 0.04
    wall_cz = maru_z + 0.5 * wall_h
    wainscot_z = maru_z + 0.30

    parts.append(C.add_chamfered_beam("wall_left_plaster", (0.068, 2.36, wall_h), (-1.21, +0.01, wall_cz), chamfer=0.0, material=mat_plaster))
    parts.append(C.add_chamfered_beam("wall_left_sill", (0.088, 2.38, 0.038), (-1.21, +0.01, maru_z + 0.02), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("wall_left_midrail", (0.086, 2.38, 0.040), (-1.21, +0.01, wainscot_z), chamfer=0.0, material=mat_deep_pine))

    parts.append(C.add_chamfered_beam("wall_right_plaster", (2.36, 0.068, wall_h), (-0.01, +1.21, wall_cz), chamfer=0.0, material=mat_plaster))
    parts.append(C.add_chamfered_beam("wall_right_sill", (2.38, 0.088, 0.038), (-0.01, +1.21, maru_z + 0.02), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("wall_right_midrail", (2.38, 0.086, 0.040), (-0.01, +1.21, wainscot_z), chamfer=0.0, material=mat_deep_pine))

    win_cz = 0.5 * (wainscot_z + col_top_z - 0.03)
    for wi, wy in enumerate((-0.83, -0.07, +0.78)):
        parts.extend(_add_lattice_window(
            f"win_left_{wi}", (-1.21, wy, win_cz), width=0.44, height=0.38,
            along_y=True, mat_frame=mat_deep_pine, mat_paper=mat_hanji_window,
        ))
    for wi, wx in enumerate((-0.78, +0.07, +0.83)):
        parts.extend(_add_lattice_window(
            f"win_right_{wi}", (wx, +1.21, win_cz), width=0.44, height=0.38,
            along_y=False, mat_frame=mat_deep_pine, mat_paper=mat_hanji_window,
        ))

    # --------------------------------------------------------------------------
    # 4. L-SHAPED PALJAK GIWA ROOF (CURVED NON-CLIPPING SUKIWA + DARK RIDGES + MANGWA)
    # --------------------------------------------------------------------------
    parts.extend(_add_l_shaped_paljak_giwa_roof(
        name="l_paljak_giwa_roof",
        base_z=1.18,
        height=0.70,
        eave_lift=0.074,
        thickness=0.070,
        mat_tile=mat_giwa_amkiwa,
        mat_ridge_dark=mat_ridge_dark,
        mat_ridge_cap=mat_ridge_cap,
        mat_soffit=mat_deep_pine,
        mat_mortar_subtle=mat_mortar_subtle,
    ))

    lantern_spots = [
        (-0.24, -1.22, 1.12),
        (-1.30, -1.22, 1.12),
        (-0.24, -0.48, 1.10),
        (+0.48, +0.24, 1.10),
        (+1.22, +0.24, 1.12),
        (+1.22, +1.30, 1.12),
    ]
    for li, lpos in enumerate(lantern_spots):
        parts.extend(_add_hanji_lantern(f"lantern_{li}", lpos, mat_frame=mat_deep_pine, mat_glow=mat_hanji_glow))

    # --------------------------------------------------------------------------
    # 5. COURTYARD: HWACH'A WHEEL, 3-PLANK WORKBENCHES & STONE FORTRESS MODEL
    # --------------------------------------------------------------------------
    parts.extend(_add_open_wheelwright_jig(
        "wheel_jig_table", center_xy=(+0.44, -0.44), size=0.62, height=0.29,
        mat_frame=mat_amber_pine, mat_legs=mat_deep_pine,
    ))
    parts.append(_add_hwacha_spoked_wheel(
        "hwacha_cartwheel", center=(+0.44, -0.44, 0.345), radius=0.35,
        rot_deg=(4.0, -3.0, 16.0), mat_wood=mat_light_pine, mat_hub=mat_deep_pine, mat_iron=mat_iron,
    ))

    # Flanking Workbench 1 (3-plank multi-tone wood-grain top!) + Gakgung Horn Bow + Planer
    plank_palette_1 = [mat_light_pine, mat_amber_pine, mat_golden_pine]
    parts.extend(_add_carpenter_workbench_multiplank(
        "bow_workbench", center_xy=(+0.25, -1.03), length=0.80, width=0.34, height=0.28,
        rot_z=0.0, plank_mats=plank_palette_1, mat_legs=mat_deep_pine,
    ))
    parts.append(_add_gakgung_bow(
        "gakgung_bow_table", center=(+0.23, -1.01, 0.305), rot_deg=(0.0, 0.0, 8.0),
        span=0.58, strung=True, mat_horn=mat_lacquer, mat_wood=mat_bamboo,
        mat_grip=mat_dancheong_red, mat_string=mat_string,
    ))
    parts.append(C.add_chamfered_beam("wood_planer", (0.14, 0.06, 0.045), (+0.53, -1.05, 0.302), rot_deg=(0.0, 0.0, -18.0), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("planer_iron", (0.025, 0.045, 0.055), (+0.53, -1.05, 0.318), rot_deg=(0.0, 22.0, -18.0), chamfer=0.0, material=mat_iron))

    # Flanking Workbench 2 (3-plank multi-tone wood-grain top!) + Gakgung Stave + Mallet
    plank_palette_2 = [mat_golden_pine, mat_light_pine, mat_amber_pine]
    parts.extend(_add_carpenter_workbench_multiplank(
        "joinery_workbench", center_xy=(+1.03, -0.25), length=0.80, width=0.34, height=0.28,
        rot_z=90.0, plank_mats=plank_palette_2, mat_legs=mat_deep_pine,
    ))
    parts.append(_add_gakgung_bow(
        "gakgung_stave_bench", center=(+1.02, -0.33, 0.302), rot_deg=(0.0, 0.0, 95.0),
        span=0.50, strung=False, mat_horn=mat_lacquer, mat_wood=mat_bamboo,
        mat_grip=mat_dancheong_red, mat_string=mat_string,
    ))
    parts.append(C.add_chamfered_beam("bench_mallet_head", (0.09, 0.055, 0.055), (+1.03, +0.02, 0.308), rot_deg=(0.0, 0.0, 32.0), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("bench_mallet_hdl", (0.022, 0.18, 0.022), (+0.98, -0.04, 0.300), rot_deg=(0.0, 0.0, 32.0), chamfer=0.0, material=mat_light_pine))

    # Front-Corner Miniature Joseon Stone Fortification Scale Model (`석성 · 치성 · 여장 축조 모형`)!
    parts.extend(_add_front_corner_fortress_model(
        "front_stone_fortress_model",
        center_xy=(+0.99, -0.99),
        rot_z=-45.0,
        mat_masonry=mat_granite_masonry,
        mat_stone_light=mat_ashlar_light,
        mat_dark_stone=mat_ashlar_seam,
        mat_wood_base=mat_deep_pine,
    ))

    # Courtyard Bowyer's Rack (`활걸이`)
    parts.append(C.add_chamfered_beam("bow_rack_foot_l", (0.04, 0.22, 0.032), (-0.08, -0.06, 0.036), rot_deg=(0.0, 0.0, -45.0), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("bow_rack_foot_r", (0.04, 0.22, 0.032), (+0.12, +0.14, 0.036), rot_deg=(0.0, 0.0, -45.0), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("bow_rack_post_l", (0.032, 0.032, 0.44), (-0.08, -0.06, 0.24), rot_deg=(0.0, 0.0, -45.0), chamfer=0.0, material=mat_deep_pine))
    parts.append(C.add_chamfered_beam("bow_rack_post_r", (0.032, 0.032, 0.44), (+0.12, +0.14, 0.24), rot_deg=(0.0, 0.0, -45.0), chamfer=0.0, material=mat_deep_pine))
    parts.append(_add_gakgung_bow(
        "gakgung_bow_rack_top", center=(+0.04, +0.02, 0.39), rot_deg=(78.0, 0.0, -45.0),
        span=0.62, strung=True, mat_horn=mat_lacquer, mat_wood=mat_golden_pine,
        mat_grip=mat_dancheong_red, mat_string=mat_string,
    ))

    # --------------------------------------------------------------------------
    # 6. RIGHT WING MARU: HANJI FORTIFICATION BLUEPRINT PYEONGSANG & SCROLL CHEST
    # --------------------------------------------------------------------------
    parts.extend(_add_hanji_blueprint_pyeongsang(
        "hanji_blueprint_pyeongsang",
        center=(+0.72, +0.72, maru_z),
        mat_wood=mat_golden_pine,
        mat_frame=mat_deep_pine,
        mat_paper=mat_hanji_scroll,
        mat_ink=mat_ink,
        mat_red=mat_dancheong_red,
        mat_bronze=mat_bronze,
    ))

    # Architect's Drafting Scroll Cabinet & Rolled Blueprints in inner Right Wing bay
    parts.append(C.add_chamfered_beam(
        "drafting_scroll_cabinet", (0.48, 0.34, 0.24), (+0.02, +0.76, maru_z + 0.12),
        chamfer=0.006, bevel_long_only=True, material=mat_oak,
    ))
    for si, dx in enumerate((-0.09, +0.07)):
        parts.append(C.add_tapered_cylinder(
            f"spare_scroll_{si}", r_bottom=0.026, r_top=0.026, height=0.34, vertices=6,
            center=(+0.02 + dx, +0.76, maru_z + 0.265), rot_deg=(90.0, 0.0, 12.0 * (si + 1)),
            bevel_width=0.0, material=mat_hanji_scroll,
        ))

    # --------------------------------------------------------------------------
    # 7. LEFT WING MARU: WALL TOOL RACK (`목공 연장 걸이`), SAWHORSE & TIMBER PLANKS
    # --------------------------------------------------------------------------
    parts.extend(_add_wall_tool_rack(
        "carpenter_tool_rack",
        wall_x=-1.15,
        center_y=-0.82,
        center_z=0.78,
        mat_wood=mat_deep_pine,
        mat_handle=mat_golden_pine,
        mat_iron=mat_iron,
    ))

    sh_x, sh_y = -0.74, -0.56
    parts.append(C.add_chamfered_beam("sawhorse_bar", (0.10, 0.54, 0.065), (sh_x, sh_y, maru_z + 0.28), chamfer=0.0, material=mat_deep_pine))
    for sy in (-0.20, +0.20):
        for sx, ang_y in ((-0.09, -16.0), (+0.09, +16.0)):
            parts.append(C.add_chamfered_beam(
                f"sawhorse_leg_{sy:.2f}_{sx:.2f}", (0.040, 0.040, 0.30),
                (sh_x + sx, sh_y + sy, maru_z + 0.14), rot_deg=(0.0, ang_y, 0.0), chamfer=0.0, material=mat_deep_pine,
            ))
    parts.append(C.add_chamfered_beam(
        "hewn_beam_on_horse", (0.13, 0.72, 0.11), (sh_x + 0.02, sh_y + 0.04, maru_z + 0.365),
        rot_deg=(0.0, 0.0, 7.0), chamfer=0.008, bevel_long_only=True, material=mat_light_pine,
    ))

    for pi, (dx, dy, rz, pmat) in enumerate((
        (-0.08, -0.02, 4.0, mat_light_pine),
        (0.0, -0.04, -3.0, mat_amber_pine),
        (+0.07, -0.01, 8.0, mat_golden_pine),
    )):
        parts.append(C.add_chamfered_beam(
            f"leaning_plank_{pi}", (0.085, 0.026, 0.66), (-0.42 + dx, -1.11 + dy, maru_z + 0.31),
            rot_deg=(16.0, 0.0, rz), chamfer=0.0, material=pmat,
        ))

    parts.append(C.add_chamfered_beam(
        "interior_tool_chest", (0.34, 0.56, 0.24), (-0.86, +0.42, maru_z + 0.12),
        chamfer=0.006, bevel_long_only=True, material=mat_deep_pine,
    ))
    parts.append(C.add_chamfered_beam(
        "interior_chest_latch", (0.04, 0.10, 0.08), (-0.68, +0.42, maru_z + 0.16),
        chamfer=0.0, material=mat_iron,
    ))

    # --------------------------------------------------------------------------
    # 8. PERIMETER TIMBER/LOG PILES, CORDWOOD RACKS & IRON-HOOPED BARRELS
    # --------------------------------------------------------------------------
    parts.extend(_add_log_and_timber_pile(
        "logs_front_left", (-0.78, -1.35), length=0.72, along_y=False,
        mat_bark=mat_bark, mat_cut=mat_light_pine, mat_beam=mat_golden_pine,
    ))
    parts.extend(_add_log_and_timber_pile(
        "logs_front_right", (+1.35, +0.78), length=0.72, along_y=True,
        mat_bark=mat_bark, mat_cut=mat_light_pine, mat_beam=mat_golden_pine,
    ))
    parts.extend(_add_log_and_timber_pile(
        "logs_outer_left", (-1.36, -0.54), length=0.70, along_y=True,
        mat_bark=mat_bark, mat_cut=mat_light_pine, mat_beam=mat_amber_pine,
    ))

    parts.extend(_add_cordwood_rack(
        "cordwood_rack_left", (-1.36, +0.30), along_y=True,
        mat_bark=mat_bark, mat_split=mat_golden_pine, mat_post=mat_deep_pine,
    ))
    parts.extend(_add_cordwood_rack(
        "cordwood_rack_right", (+0.34, +1.36), along_y=False,
        mat_bark=mat_bark, mat_split=mat_golden_pine, mat_post=mat_deep_pine,
    ))

    parts.append(_add_iron_hooped_barrel(
        "back_barrel_w0", center_xy=(-1.36, +0.86), base_z=0.0, radius=0.122, height=0.33,
        mat_wood=mat_oak, mat_iron=mat_iron,
    ))
    parts.append(_add_iron_hooped_barrel(
        "back_barrel_w1", center_xy=(-1.36, +1.12), base_z=0.0, radius=0.110, height=0.29,
        mat_wood=mat_amber_pine, mat_iron=mat_iron,
    ))
    parts.append(_add_iron_hooped_barrel(
        "back_barrel_n0", center_xy=(-0.92, +1.36), base_z=0.0, radius=0.120, height=0.32,
        mat_wood=mat_oak, mat_iron=mat_iron,
    ))
    parts.append(C.add_tapered_cylinder(
        "back_onggi_n1", r_bottom=0.095, r_top=0.116, height=0.27, vertices=10,
        center=(-0.64, +1.36, 0.135), bevel_width=0.020, material=mat_onggi,
    ))

    parts.extend(_add_stave_bucket_with_poles(
        "courtyard_bucket_l", center_xy=(-0.08, -1.02), base_z=0.018,
        mat_wood=mat_oak, mat_hoop=mat_iron, mat_bamboo=mat_bamboo,
    ))
    parts.extend(_add_stave_bucket_with_poles(
        "courtyard_bucket_r", center_xy=(+1.02, -0.08), base_z=0.018,
        mat_wood=mat_oak, mat_hoop=mat_iron, mat_bamboo=mat_bamboo,
    ))

    # --------------------------------------------------------------------------
    # 9. MERGE, VALIDATE, GROUND AT Z=0, BAKE VERTEX AO & EXPORT / RENDER SHEET
    # --------------------------------------------------------------------------
    workshop_mesh = C.join_and_ground_meshes(
        parts,
        name="WoodWorkshopMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    workshop_mesh.data.validate(verbose=False)
    workshop_mesh.data.update()

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[workshop_mesh],
            title="WOOD WORKSHOP - JOSEON SEONGONGGAM",
            subtitle="IMJIN WAR 1592 / TIER-1 CARPENTRY & FORTIFICATION LAB (3X3M)",
            mode="static_ortho",
            arm_obj=None,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[workshop_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=[],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon Imjin War 1592 wood_workshop GLB & contact sheet.")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "wood_workshop_round_3.glb"),
        help="Output .glb file path",
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "wood_workshop_round_3_compare.png"),
        help="Output contact sheet .png path",
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_wood_workshop(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
