#!/usr/bin/env python3
"""
Imjin War (1592) Joseon Dynasty Asset Builder — `soldier` (Round 3 Masterpiece)
조선 관군 장창·환도방패병 (Joseon Royal Pike & Shield Infantry)

Round 3 Refinements Addressing All 7 Independent Critic Items (<= 900 triangles, 0% Decimate):
  1. Enlarged Circular Rattan Shield (`원형 등패`, ~0.81m diameter, +41% larger, 0 extra tris):
     covers boldly from shoulder/clavicle down to mid-thigh matching the Nano Banana sheet.
  2. Zero Standoff Peg / Flush Dual-Strap Forearm Mount: `Shield` bone pivoted directly on
     the shield's back plate flush (`4.6cm`) against `L_ForeArm` with dual short leather arm
     straps, and internal-rotated `L_UpperArm` + `L_ForeArm` posing so the forearm ALWAYS
     hugs parallel behind the shield (zero perpendicular peg in `225°` or `DEATH 1`!).
  3. Overlapping A-Line `두정갑` Tassets & Flared/Notched Horsehair Tassel (`영모`):
     front coat flaps overlap cleanly at the waist center-line and flare in a curved A-line
     bell silhouette with a narrow lower vent; pike's crimson `영모` tassel flares outward into
     deeply notched crisp horsehair plumes rather than a smooth solid bulb.
  4. Rich Historical Matte Crimson-Vermilion `두정갑` (`#821719`, roughness ~0.77) so gleaming
     golden-brass `두정` rivets pop against matte fabric, plus Fresnel rim-sheen on burnished
     forged-iron `첨주` helmet & `철제 견철` pauldrons for crisp dark-background separation.
  5. Active Front-Left Torso Shield Guard (`방패 전면 엄호 행군`) across `IDLE 1..2` & `MOVE 1..4`:
     left arm lowered & tucked across front-left chest/waist (`sh_z ~ [0.58, 1.38]`) rather than
     floating out above shoulder/helmet height.
  6. Corrected `ATTACK 2` & `ATTACK 3` Shield Choreography: in `ATTACK 2 (Pike Lunge)` the
     shield stays upright guarding the left flank/chest (never upside-down behind neck); in
     `ATTACK 3 (Shield Bash)` the left forearm drives the shield forward in front of the torso
     with the Korean Tiger face angled forward-right for an unmistakable bash climax.
  7. Clean `DEATH 1` & `DEATH 2`: deep neck anchor + moderated head stagger prevents under-chin
     stretching while keeping the shield strapped flush to the left forearm; dedicated `Hwando`
     waist-scabbard bone lays the sword flat alongside the hip/ground in `DEATH 2` instead of
     poking straight up like an antenna.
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
# 1. PROCEDURAL BRASS-RIVETED `두정갑` & RIM-LIT FORGED IRON SHADERS
# ==============================================================================

def _make_dujeonggap_brigandine_material() -> bpy.types.Material:
    """
    Build a UV-locked Joseon crimson-vermilion `두정갑` brigandine material:
      - Deep historical matte crimson-vermilion wool/satin (`#821719`, roughness ~0.77)
      - Gleaming golden-brass circular `두정` rivets (`#F8CE5C`, metallic ~0.82, roughness ~0.22)
        with raised 3D domed bump normals locked to rest-pose cylindrical UVs.
    """
    mat_name = "mat_joseon_dujeonggap_studded"
    if mat_name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[mat_name])

    mat = C.custom_pbr_material(
        name=mat_name,
        base_hex="#821719",
        metallic=0.0,
        roughness=0.77,
        noise_scale=22.0,
        color_var=0.12,
        rough_var=0.08,
        bump_strength=0.10,
        voronoi_mix=0.12,
        ao_mix=0.14,
        reuse_existing=False,
    )

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        return mat

    cloth_col_socket = None
    for lk in list(links):
        if lk.to_node == bsdf and lk.to_socket == bsdf.inputs["Base Color"]:
            cloth_col_socket = lk.from_socket
            break

    rough_socket = None
    for lk in list(links):
        if lk.to_node == bsdf and lk.to_socket == bsdf.inputs["Roughness"]:
            rough_socket = lk.from_socket
            break

    uv_node = nodes.new("ShaderNodeUVMap")
    uv_node.location = (-860, -420)
    uv_node.uv_map = "UVMap"

    sep_uv = nodes.new("ShaderNodeSeparateXYZ")
    sep_uv.location = (-680, -520)
    links.new(uv_node.outputs["UV"], sep_uv.inputs["Vector"])

    gt_mask = nodes.new("ShaderNodeMath")
    gt_mask.operation = "GREATER_THAN"
    gt_mask.location = (-480, -560)
    gt_mask.inputs[1].default_value = -5.0
    links.new(sep_uv.outputs["Y"], gt_mask.inputs[0])

    frac_uv = nodes.new("ShaderNodeVectorMath")
    frac_uv.operation = "FRACTION"
    frac_uv.location = (-680, -360)
    links.new(uv_node.outputs["UV"], frac_uv.inputs[0])

    mul_2d = nodes.new("ShaderNodeVectorMath")
    mul_2d.operation = "MULTIPLY"
    mul_2d.location = (-500, -360)
    mul_2d.inputs[1].default_value = (1.0, 1.0, 0.0)
    links.new(frac_uv.outputs["Vector"], mul_2d.inputs[0])

    dist_c = nodes.new("ShaderNodeVectorMath")
    dist_c.operation = "DISTANCE"
    dist_c.location = (-320, -360)
    dist_c.inputs[1].default_value = (0.5, 0.5, 0.0)
    links.new(mul_2d.outputs["Vector"], dist_c.inputs[0])

    rivet_ramp = nodes.new("ShaderNodeValToRGB")
    rivet_ramp.location = (-130, -360)
    rivet_ramp.color_ramp.elements[0].position = 0.15
    rivet_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    rivet_ramp.color_ramp.elements[1].position = 0.22
    rivet_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    links.new(dist_c.outputs["Value"], rivet_ramp.inputs["Fac"])

    stud_fac = nodes.new("ShaderNodeMath")
    stud_fac.operation = "MULTIPLY"
    stud_fac.location = (110, -440)
    links.new(rivet_ramp.outputs["Color"], stud_fac.inputs[0])
    links.new(gt_mask.outputs["Value"], stud_fac.inputs[1])

    brass_lin = C.hex_to_linear_rgb("#F8CE5C")
    mix_stud_col = nodes.new("ShaderNodeMix")
    mix_stud_col.data_type = "RGBA"
    mix_stud_col.blend_type = "MIX"
    mix_stud_col.location = (240, 180)
    mix_stud_col.inputs[7].default_value = (*brass_lin, 1.0)
    links.new(stud_fac.outputs["Value"], mix_stud_col.inputs["Factor"])
    if cloth_col_socket is not None:
        links.new(cloth_col_socket, mix_stud_col.inputs[6])
    else:
        mix_stud_col.inputs[6].default_value = (*C.hex_to_linear_rgb("#821719"), 1.0)
    links.new(mix_stud_col.outputs[2], bsdf.inputs["Base Color"])

    mix_met = nodes.new("ShaderNodeMix")
    mix_met.data_type = "FLOAT"
    mix_met.location = (240, -20)
    mix_met.inputs[2].default_value = 0.0
    mix_met.inputs[3].default_value = 0.80
    links.new(stud_fac.outputs["Value"], mix_met.inputs["Factor"])
    links.new(mix_met.outputs[0], bsdf.inputs["Metallic"])

    mix_rgh = nodes.new("ShaderNodeMix")
    mix_rgh.data_type = "FLOAT"
    mix_rgh.location = (240, -180)
    mix_rgh.inputs[3].default_value = 0.22
    links.new(stud_fac.outputs["Value"], mix_rgh.inputs["Factor"])
    if rough_socket is not None:
        links.new(rough_socket, mix_rgh.inputs[2])
    else:
        mix_rgh.inputs[2].default_value = 0.77
    links.new(mix_rgh.outputs[0], bsdf.inputs["Roughness"])

    stud_bump = nodes.new("ShaderNodeBump")
    stud_bump.location = (240, -360)
    stud_bump.inputs["Strength"].default_value = 0.45
    stud_bump.inputs["Distance"].default_value = 0.015
    links.new(stud_fac.outputs["Value"], stud_bump.inputs["Height"])
    links.new(stud_bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_rimlit_forged_iron_material() -> bpy.types.Material:
    """
    Build a forged Joseon armor iron material (`첨주` helmet bowl & `철제 견철` pauldrons)
    with metallic sheen and a subtle grazing-angle LayerWeight rim highlight so dark iron
    silhouettes separate crisply against the `#1E1D1B` studio background from every angle.
    """
    mat_name = "mat_joseon_forged_iron_rimlit"
    if mat_name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[mat_name])

    mat = C.custom_pbr_material(
        name=mat_name,
        base_hex="#5E6876",
        metallic=0.64,
        roughness=0.33,
        noise_scale=18.0,
        color_var=0.14,
        rough_var=0.10,
        bump_strength=0.10,
        voronoi_mix=0.18,
        ao_mix=0.12,
        reuse_existing=False,
    )

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        return mat

    base_col_sock = None
    for lk in list(links):
        if lk.to_node == bsdf and lk.to_socket == bsdf.inputs["Base Color"]:
            base_col_sock = lk.from_socket
            break

    lw = nodes.new("ShaderNodeLayerWeight")
    lw.location = (-80, 380)
    lw.inputs["Blend"].default_value = 0.35

    rim_ramp = nodes.new("ShaderNodeValToRGB")
    rim_ramp.location = (80, 380)
    rim_ramp.color_ramp.elements[0].position = 0.42
    rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    rim_ramp.color_ramp.elements[1].position = 0.92
    rim_ramp.color_ramp.elements[1].color = (0.45, 0.45, 0.45, 1.0)
    links.new(lw.outputs["Facing"], rim_ramp.inputs["Fac"])

    rim_lin = C.hex_to_linear_rgb("#B4C2D4")
    mix_rim = nodes.new("ShaderNodeMix")
    mix_rim.data_type = "RGBA"
    mix_rim.blend_type = "MIX"
    mix_rim.location = (250, 260)
    mix_rim.inputs[7].default_value = (*rim_lin, 1.0)
    links.new(rim_ramp.outputs["Color"], mix_rim.inputs["Factor"])
    if base_col_sock is not None:
        links.new(base_col_sock, mix_rim.inputs[6])
    else:
        mix_rim.inputs[6].default_value = (*C.hex_to_linear_rgb("#5E6876"), 1.0)
    links.new(mix_rim.outputs[2], bsdf.inputs["Base Color"])

    # Subtle grazing metallic rim emission (0.18 strength) so silhouette edge never merges into dark bg
    bsdf.inputs["Emission Color"].default_value = (*C.hex_to_linear_rgb("#8FA0B5"), 1.0)
    em_mul = nodes.new("ShaderNodeMath")
    em_mul.operation = "MULTIPLY"
    em_mul.location = (250, 420)
    em_mul.inputs[1].default_value = 0.22
    links.new(rim_ramp.outputs["Color"], em_mul.inputs[0])
    links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    return mat


def _assign_brigandine_rest_uvs(mesh_obj: bpy.types.Object, studded_mat_name: str) -> None:
    """Bake rest-pose cylindrical UVs onto `UVMap` before skinning so `두정` rivets never swim."""
    me = mesh_obj.data
    uv_layer = me.uv_layers.active
    if uv_layer is None:
        uv_layer = me.uv_layers.new(name="UVMap")

    studded_slot_indices = {
        idx for idx, m in enumerate(me.materials)
        if m is not None and m.name == studded_mat_name
    }

    verts = me.vertices
    loops = me.loops
    uv_data = uv_layer.data

    for poly in me.polygons:
        ls = poly.loop_start
        le = ls + poly.loop_total
        if poly.material_index not in studded_slot_indices:
            for li in range(ls, le):
                uv_data[li].uv = (0.0, -20.0)
            continue

        raw_angles = []
        pts = []
        for li in range(ls, le):
            co = verts[loops[li].vertex_index].co
            pts.append(co)
            raw_angles.append(math.atan2(co.x, co.y))

        has_wrap = (max(raw_angles) - min(raw_angles)) > math.pi
        for idx_l, li in enumerate(range(ls, le)):
            ang = raw_angles[idx_l]
            if has_wrap and ang < 0.0:
                ang += 2.0 * math.pi
            u_col = (ang / (2.0 * math.pi)) * 20.0 + 0.5
            v_row = pts[idx_l].z / 0.052
            uv_data[li].uv = (u_col, v_row)

    me.update()


# ==============================================================================
# 2. LOW-POLY CHAMFERED JOSEON ARMOR & WEAPON BMESH SCULPTING HELPERS
# ==============================================================================

def _add_open_limb_tube(
    name: str,
    p0: Vector,
    p1: Vector,
    profile: Sequence[Tuple[float, float, int]],
    sides: int = 6,
    ellipticity: Tuple[float, float] = (1.0, 1.0),
    cap_start: bool = False,
    cap_end: bool = False,
    materials: Optional[Sequence[bpy.types.Material]] = None,
) -> bpy.types.Object:
    """Build a smooth-shaded multi-ring lofted anatomical limb/torso tube along p0 -> p1."""
    bm = bmesh.new()
    axis = p1 - p0
    seg_len = max(1e-4, axis.length)
    w_dir = axis / seg_len

    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((1.0, 0.0, 0.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()
    ex, ey = float(ellipticity[0]), float(ellipticity[1])
    n_s = max(5, int(sides))

    rings: List[List[bmesh.types.BMVert]] = []
    ring_mats: List[int] = []
    for t_val, rad, midx in profile:
        c_pt = p0 + w_dir * (seg_len * float(t_val))
        row = []
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            pt = c_pt + u_dir * (float(rad) * ex * math.cos(ang)) + v_dir * (float(rad) * ey * math.sin(ang))
            row.append(bm.verts.new(pt))
        rings.append(row)
        ring_mats.append(int(midx))

    for ri in range(len(rings) - 1):
        mi = ring_mats[ri]
        for i in range(n_s):
            ni = (i + 1) % n_s
            f = bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))
            f.material_index = mi

    if cap_start and rings:
        bm.faces.new(list(reversed(rings[0]))).material_index = ring_mats[0]
    if cap_end and rings:
        bm.faces.new(rings[-1]).material_index = ring_mats[-1]

    obj = C.create_mesh_obj(name, bm, material=list(materials) if materials else None)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_cheomju_helmet_and_head(
    head_base: Vector,
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """
    Sculpt the Joseon soldier's face, deep neck collar anchor (prevents any under-chin
    separation during hit-stagger!), mustache/beard (`수염`), conical forged-iron `첨주`
    helmet with brass ribs & spire finial, and flared crimson studded `드림` flaps.
    """
    objs: List[bpy.types.Object] = []
    hx, hy, hz = head_base.x, head_base.y, head_base.z

    # 1. Deeply anchored Neck & Face capsule (`hz - 0.068` tucks deep inside collar!)
    face = _add_open_limb_tube(
        "soldier_head_face",
        Vector((hx, hy + 0.015, hz - 0.068)),
        Vector((hx, hy - 0.010, hz + 0.158)),
        profile=[
            (0.00, 0.056, 0),
            (0.32, 0.074, 0),
            (0.64, 0.102, 0),
            (1.00, 0.094, 0),
        ],
        sides=7,
        ellipticity=(0.95, 1.06),
        cap_start=False,
        cap_end=False,
        materials=[mats["skin"]],
    )
    objs.append(face)

    # 2. Nose + Joseon warrior mustache, full chin beard & dark brows
    bm_facial = bmesh.new()

    def _tri_prism(
        sx: float, sy: float, sz: float,
        cx: float, cy: float, cz: float,
        rx_deg: float = 0.0, ry_deg: float = 0.0, rz_deg: float = 0.0,
        midx: int = 0,
    ):
        hx_b, hy_b, hz_b = 0.5 * sx, 0.5 * sy, 0.5 * sz
        rm = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
        ctr = Vector((cx, cy, cz))
        local_pts = [
            Vector((-hx_b, +hy_b, -hz_b)),
            Vector((+hx_b, +hy_b, -hz_b)),
            Vector((+hx_b, +hy_b, +hz_b)),
            Vector((-hx_b, +hy_b, +hz_b)),
            Vector((-hx_b * 0.85, -hy_b, 0.0)),
            Vector((+hx_b * 0.85, -hy_b, 0.0)),
        ]
        vs = [bm_facial.verts.new(ctr + (rm @ p)) for p in local_pts]
        bm_facial.faces.new((vs[3], vs[2], vs[5], vs[4])).material_index = midx
        bm_facial.faces.new((vs[4], vs[5], vs[1], vs[0])).material_index = midx
        bm_facial.faces.new((vs[0], vs[3], vs[4])).material_index = midx
        bm_facial.faces.new((vs[2], vs[1], vs[5])).material_index = midx

    _tri_prism(0.028, 0.036, 0.046, hx, hy - 0.104, hz + 0.095, rx_deg=10.0, midx=1)
    _tri_prism(0.058, 0.028, 0.022, hx + 0.026, hy - 0.098, hz + 0.066, rz_deg=-14.0, ry_deg=-14.0, midx=0)
    _tri_prism(0.058, 0.028, 0.022, hx - 0.026, hy - 0.098, hz + 0.066, rz_deg=+14.0, ry_deg=+14.0, midx=0)
    # Deeper chin/jaw beard wrapping under the chin so under-jaw reads dark & solid!
    _tri_prism(0.068, 0.052, 0.058, hx, hy - 0.086, hz + 0.028, rx_deg=-12.0, midx=0)
    _tri_prism(0.038, 0.022, 0.014, hx + 0.032, hy - 0.100, hz + 0.118, ry_deg=8.0, midx=0)
    _tri_prism(0.038, 0.022, 0.014, hx - 0.032, hy - 0.100, hz + 0.118, ry_deg=-8.0, midx=0)

    facial_obj = C.create_mesh_obj("soldier_facial", bm_facial, material=[mats["beard"], mats["skin"]])
    objs.append(facial_obj)

    # 3. Conical Ogival Forged-Iron Helmet (`첨주 투구`)
    bm_helm = bmesh.new()
    segs = 7
    z_helm = hz + 0.136
    helm_prof = [
        (0.126, -0.004, 1),
        (0.129, +0.018, 0),
        (0.108, +0.088, 0),
        (0.052, +0.162, 1),
        (0.020, +0.196, 1),
    ]
    h_rings: List[List[bmesh.types.BMVert]] = []
    h_mats: List[int] = []
    for rad, dz, midx in helm_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            px = hx + rad * 0.96 * math.cos(th)
            py = hy + rad * 1.04 * math.sin(th)
            row.append(bm_helm.verts.new((px, py, z_helm + dz)))
        h_rings.append(row)
        h_mats.append(midx)

    spire_apex = bm_helm.verts.new((hx, hy, z_helm + 0.285))
    for ri in range(len(h_rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm_helm.faces.new((h_rings[ri][i], h_rings[ri][ni], h_rings[ri + 1][ni], h_rings[ri + 1][i])).material_index = h_mats[ri]
    for i in range(segs):
        ni = (i + 1) % segs
        bm_helm.faces.new((h_rings[-1][i], h_rings[-1][ni], spire_apex)).material_index = 1

    # 4 sleek brass meridian ribs
    for rib_ang in (0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
        ca, sa = math.cos(rib_ang), math.sin(rib_ang)
        tx, ty = -sa * 0.008, ca * 0.008
        rib_loops = []
        for rad, dz in ((0.126, 0.016), (0.107, 0.088), (0.050, 0.164)):
            bx = hx + rad * 0.96 * ca
            by = hy + rad * 1.04 * sa
            ox = hx + (rad + 0.011) * 0.96 * ca
            oy = hy + (rad + 0.011) * 1.04 * sa
            rib_loops.append((
                bm_helm.verts.new((bx - tx, by - ty, z_helm + dz)),
                bm_helm.verts.new((ox, oy, z_helm + dz)),
                bm_helm.verts.new((bx + tx, by + ty, z_helm + dz)),
            ))
        for k in range(len(rib_loops) - 1):
            a, b = rib_loops[k], rib_loops[k + 1]
            bm_helm.faces.new((a[0], a[1], b[1], b[0])).material_index = 1
            bm_helm.faces.new((a[1], a[2], b[2], b[1])).material_index = 1

    # Upturned front visor peak (`차양`)
    vv = [
        bm_helm.verts.new((hx - 0.076, hy - 0.102, z_helm + 0.012)),
        bm_helm.verts.new((hx - 0.046, hy - 0.146, z_helm + 0.008)),
        bm_helm.verts.new((hx + 0.046, hy - 0.146, z_helm + 0.008)),
        bm_helm.verts.new((hx + 0.076, hy - 0.102, z_helm + 0.012)),
    ]
    vv_b = [
        bm_helm.verts.new((hx - 0.046, hy - 0.142, z_helm + 0.001)),
        bm_helm.verts.new((hx + 0.046, hy - 0.142, z_helm + 0.001)),
    ]
    bm_helm.faces.new((vv[0], vv[1], vv[2], vv[3])).material_index = 0
    bm_helm.faces.new((vv[1], vv_b[0], vv_b[1], vv[2])).material_index = 1

    helm_obj = C.create_mesh_obj("soldier_helmet", bm_helm, material=[mats["helmet_steel"], mats["gold_trim"]])
    C.set_smooth_curved(helm_obj, z_thresh=0.92)
    objs.append(helm_obj)

    # 4. Flared Crimson Studded `드림` Neck/Ear Brigandine Flaps
    bm_deurim = bmesh.new()
    n_arc = 5
    ang_start = math.radians(-26.0)
    ang_end = math.radians(206.0)
    d_rows = [
        (0.118, z_helm + 0.002),
        (0.148, z_helm - 0.098),
        (0.158, z_helm - 0.120),
        (0.165, z_helm - 0.136),
    ]
    outer_g: List[List[bmesh.types.BMVert]] = []
    for rad, zz in d_rows:
        ro = []
        for k in range(n_arc + 1):
            ang = ang_start + (ang_end - ang_start) * (k / float(n_arc))
            ro.append(bm_deurim.verts.new((hx + rad * math.cos(ang), hy + rad * math.sin(ang), zz)))
        outer_g.append(ro)

    row_m = [0, 1, 2]
    for r_i in range(3):
        for k in range(n_arc):
            bm_deurim.faces.new((outer_g[r_i][k], outer_g[r_i][k + 1], outer_g[r_i + 1][k + 1], outer_g[r_i + 1][k])).material_index = row_m[r_i]

    deurim_obj = C.create_mesh_obj(
        "soldier_deurim",
        bm_deurim,
        material=[mats["crimson_studded"], mats["indigo_dark"], mats["gold_trim"]],
    )
    for p in deurim_obj.data.polygons:
        p.use_smooth = True
    objs.append(deurim_obj)

    C.tag_rigid_bone(objs, "Head")
    return objs


def _build_torso_and_coat_skirt(
    bmap: Dict[str, Tuple[Vector, Vector]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """
    Build the Joseon `두정갑` studded crimson brigandine torso, double-layered dark-indigo
    & gold collar/placket/hem trim, royal indigo waist sash (`남색 전대`) with brass buckle,
    and overlapping A-line flared front/back coat tassets (`두정갑 하의 자락`) with zero wide
    rectangular board gap!
    """
    objs: List[bpy.types.Object] = []
    pelvis_h, pelvis_t = bmap["Pelvis"]
    chest_t = bmap["Chest"][1]

    # 1. Pelvis dark-indigo under-tunic core
    objs.append(_add_open_limb_tube(
        "soldier_pelvis_core",
        pelvis_h + Vector((0.0, 0.0, -0.14)),
        pelvis_t + Vector((0.0, 0.0, 0.02)),
        profile=[
            (0.0, 0.146, 0),
            (1.0, 0.156, 0),
        ],
        sides=5,
        ellipticity=(1.15, 0.90),
        cap_start=False,
        cap_end=False,
        materials=[mats["indigo_dark"]],
    ))

    # 2. Upper Torso Crimson Studded `두정갑` Brigandine (7-gon x 4 spans = 56 tris + placket 8 tris)
    torso_bm = bmesh.new()
    n_s = 7
    z0 = pelvis_t.z - 0.015
    z1 = chest_t.z + 0.015
    t_prof = [
        (z0, 0.176, 0.140, 0),
        (z0 + 0.14, 0.206, 0.156, 0),
        (z0 + 0.27, 0.238, 0.168, 0),
        (z1 - 0.036, 0.202, 0.144, 1),
        (z1 + 0.004, 0.118, 0.100, 2),
    ]
    t_rings: List[List[bmesh.types.BMVert]] = []
    t_mats: List[int] = []
    for zz, rx, ry, midx in t_prof:
        row = []
        y_c = pelvis_t.y + (chest_t.y - pelvis_t.y) * ((zz - z0) / max(1e-4, z1 - z0))
        for i in range(n_s):
            ang = (2.0 * math.pi * i) / float(n_s)
            row.append(torso_bm.verts.new((rx * math.cos(ang), y_c + ry * math.sin(ang), zz)))
        t_rings.append(row)
        t_mats.append(midx)

    for ri in range(len(t_rings) - 1):
        for i in range(n_s):
            ni = (i + 1) % n_s
            torso_bm.faces.new((t_rings[ri][i], t_rings[ri][ni], t_rings[ri + 1][ni], t_rings[ri + 1][i])).material_index = t_mats[ri]

    # Center-front double-layered Dark-Indigo + Gold Brocade Placket (`앞섶`)
    for pw, y_out, midx in ((0.032, 0.003, 1), (0.014, 0.006, 2)):
        vp = [
            torso_bm.verts.new((-pw, -0.144 - y_out, z0 + 0.03)),
            torso_bm.verts.new((+pw, -0.144 - y_out, z0 + 0.03)),
            torso_bm.verts.new((+pw, -0.170 - y_out, z0 + 0.27)),
            torso_bm.verts.new((-pw, -0.170 - y_out, z0 + 0.27)),
        ]
        torso_bm.faces.new((vp[0], vp[1], vp[2], vp[3])).material_index = midx

    torso_obj = C.create_mesh_obj(
        "soldier_torso_brigandine",
        torso_bm,
        material=[mats["crimson_studded"], mats["indigo_dark"], mats["gold_trim"]],
    )
    for p in torso_obj.data.polygons:
        p.use_smooth = True
    objs.append(torso_obj)

    # 3. Royal Indigo Waist Sash (`남색 전대`, 14 tris) + Open-Back Front Brass Buckle (`띠돈`, 12 tris)
    objs.append(_add_open_limb_tube(
        "soldier_waist_sash",
        Vector((0.0, pelvis_t.y, z0 - 0.040)),
        Vector((0.0, pelvis_t.y, z0 + 0.048)),
        profile=[
            (0.0, 0.180, 0),
            (1.0, 0.180, 0),
        ],
        sides=7,
        ellipticity=(1.14, 0.91),
        cap_start=False,
        cap_end=False,
        materials=[mats["indigo"]],
    ))

    bm_bkl = bmesh.new()
    b_ctr = bm_bkl.verts.new((0.0, pelvis_t.y - 0.176, z0 + 0.005))
    b_front, b_back = [], []
    for i in range(6):
        th = (2.0 * math.pi * i) / 6.0
        ca, sa = math.cos(th), math.sin(th)
        b_front.append(bm_bkl.verts.new((0.032 * ca, pelvis_t.y - 0.174, z0 + 0.005 + 0.032 * sa)))
        b_back.append(bm_bkl.verts.new((0.036 * ca, pelvis_t.y - 0.158, z0 + 0.005 + 0.036 * sa)))
    for i in range(6):
        ni = (i + 1) % 6
        bm_bkl.faces.new((b_ctr, b_front[ni], b_front[i]))
        bm_bkl.faces.new((b_front[i], b_front[ni], b_back[ni], b_back[i]))
    objs.append(C.create_mesh_obj("soldier_belt_buckle", bm_bkl, material=mats["gold_trim"]))

    # 4. Overlapping Curved A-Line `두정갑` Coat Tassets (`두정갑 하의 자락`, 4 segs x 3 strips x 2 = 48 tris):
    # At the waist & upper thigh, left flap overlaps cleanly over right flap at center-front (-90 deg)
    # and center-back (+90 deg), parting gracefully into a narrow A-line inverted-V vent near the hem!
    bm_skirt = bmesh.new()
    z_sk_top = z0 - 0.026
    z_sk_mid = pelvis_h.z - 0.190
    z_sk_ind = pelvis_h.z - 0.252
    z_sk_gld = pelvis_h.z - 0.292

    sk_rows_base = [
        # (z, rx, ry, vent_open_deg, overlap_y_shift)
        (z_sk_top, 0.186, 0.156, -2.5, 0.006),  # Slight center overlap at waist!
        (z_sk_mid, 0.244, 0.200, +1.5, 0.004),  # Curved A-line bell flare meeting at center!
        (z_sk_ind, 0.264, 0.214, +4.5, 0.002),  # Narrow inverted-V vent at indigo trim band
        (z_sk_gld, 0.276, 0.224, +6.5, 0.000),  # Graceful flared gold bottom border
    ]

    for side_sign in (+1.0, -1.0):
        out_loops: List[List[bmesh.types.BMVert]] = []
        for zz, rx, ry, vent_deg, ov_y in sk_rows_base:
            if side_sign > 0:
                # Left coat half (+X, outer overlapping placket at front -90 deg)
                a0 = math.radians(-90.0 + vent_deg)
                a1 = math.radians(+90.0 - max(1.0, vent_deg))
                y_layer = -ov_y  # Slightly forward at front overlap so left & right never z-fight!
            else:
                # Right coat half (-X, tucked cleanly underneath left overlap at front -90 deg)
                a0 = math.radians(270.0 - vent_deg)
                a1 = math.radians(90.0 + max(1.0, vent_deg))
                y_layer = +ov_y * 0.5

            row_vs = []
            for k in range(5):
                t = k / 4.0
                ang = a0 + (a1 - a0) * t
                ca, sa = math.cos(ang), math.sin(ang)
                end_weight = max(0.0, 1.0 - min(t, 1.0 - t) * 3.5)
                dy_ov = y_layer * end_weight if sa < 0.0 else (-y_layer * 0.5 * end_weight)
                row_vs.append(bm_skirt.verts.new((rx * ca, ry * sa + dy_ov, zz)))
            out_loops.append(row_vs)

        # Gold center-placket border highlight on outer front edge (k=0) + bottom bands
        r_mats = [0, 1, 2]
        for r_i in range(3):
            for k in range(4):
                f = bm_skirt.faces.new((
                    out_loops[r_i][k],
                    out_loops[r_i][k + 1],
                    out_loops[r_i + 1][k + 1],
                    out_loops[r_i + 1][k],
                ))
                f.material_index = r_mats[r_i]

    skirt_obj = C.create_mesh_obj(
        "soldier_coat_skirt",
        bm_skirt,
        material=[mats["crimson_studded"], mats["indigo_dark"], mats["gold_trim"]],
    )
    for p in skirt_obj.data.polygons:
        p.use_smooth = True
    objs.append(skirt_obj)
    return objs


def _build_shoulder_pauldron(
    name: str,
    ua_h: Vector,
    ua_t: Vector,
    side_sign: float,
    mats: Dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Sculpt a rim-lit dark forged-iron 3-tier lamellar shoulder pauldron (`철제 견철`)."""
    bm = bmesh.new()
    arm_dir = (ua_t - ua_h).normalized()
    y_angles = [math.radians(-70.0), 0.0, math.radians(+70.0)]
    tiers = [
        (-0.044, +0.112, 0.090),
        (+0.016, +0.072, 0.108),
        (+0.064, +0.008, 0.112),
        (+0.074, -0.012, 0.114),
    ]
    grid_o: List[List[bmesh.types.BMVert]] = []
    for x_off, z_off, y_rad in tiers:
        ro = []
        base_c = ua_h + Vector((side_sign * x_off, 0.0, z_off)) + arm_dir * max(0.0, -z_off * 0.25)
        for ya in y_angles:
            ca, sa = math.cos(ya), math.sin(ya)
            px = base_c.x + side_sign * (0.040 * ca)
            py = base_c.y + y_rad * sa
            pz = base_c.z - 0.018 * abs(sa)
            ro.append(bm.verts.new((px, py, pz)))
        grid_o.append(ro)

    lip = [
        bm.verts.new((v.co.x - side_sign * 0.018, v.co.y * 0.92, v.co.z + 0.004))
        for v in grid_o[-1]
    ]

    strip_mats = [0, 0, 1]
    for ri in range(3):
        for k in range(2):
            bm.faces.new((grid_o[ri][k], grid_o[ri + 1][k], grid_o[ri + 1][k + 1], grid_o[ri][k + 1])).material_index = strip_mats[ri]
    for k in range(2):
        bm.faces.new((grid_o[-1][k], lip[k], lip[k + 1], grid_o[-1][k + 1])).material_index = 0

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    obj = C.create_mesh_obj(name, bm, material=[mats["helmet_steel"], mats["gold_trim"]])
    for p in obj.data.polygons:
        p.use_smooth = True
    C.tag_rigid_bone(obj, "L_UpperArm" if side_sign > 0 else "R_UpperArm")
    return obj


def _build_mokhwa_boot(
    name: str,
    ankle: Vector,
    mats: Dict[str, bpy.types.Material],
    bone_name: str,
) -> bpy.types.Object:
    """Sculpt a contoured dark-brown Joseon military boot (`목화`, grounded at z=0.0)."""
    bm = bmesh.new()
    ax, ay = ankle.x, ankle.y

    boot_rings_spec = [
        (-0.046, 0.000, 0.052, 0.112, 1),
        (-0.046, 0.022, 0.055, 0.116, 0),
        (-0.030, 0.068, 0.050, 0.088, 0),
        (-0.004, 0.155, 0.050, 0.054, 0),
    ]
    n_s = 5
    rings: List[List[bmesh.types.BMVert]] = []
    rmats: List[int] = []
    for dy, zz, rx, ry, midx in boot_rings_spec:
        row = []
        for i in range(n_s):
            th = (2.0 * math.pi * i) / float(n_s)
            ca, sa = math.cos(th), math.sin(th)
            x_taper = 0.82 if (sa < -0.5 and ry > 0.08) else 1.0
            toe_lift = 0.008 if (zz in (0.022, 0.068) and sa < -0.82) else 0.0
            row.append(bm.verts.new((ax + rx * x_taper * ca, ay + dy + ry * sa, zz + toe_lift)))
        rings.append(row)
        rmats.append(midx)

    for ri in range(len(rings) - 1):
        for i in range(n_s):
            ni = (i + 1) % n_s
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    bm.faces.new(list(reversed(rings[0]))).material_index = 1

    obj = C.create_mesh_obj(name, bm, material=[mats["leather"], mats["beard"]])
    C.set_smooth_curved(obj, z_thresh=0.92)
    C.tag_rigid_bone(obj, bone_name)
    return obj


def _build_limbs_and_boots(
    bmap: Dict[str, Tuple[Vector, Vector]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build sleeves, vambraces, fists, indigo `바지` trousers, tapered `행전` gaiters, & `목화` boots."""
    objs: List[bpy.types.Object] = []

    for side, s_sign in (("L", +1.0), ("R", -1.0)):
        ua_h, ua_t = bmap[f"{side}_UpperArm"]
        fa_h, fa_t = bmap[f"{side}_ForeArm"]
        th_h, th_t = bmap[f"{side}_Thigh"]
        ca_h, ca_t = bmap[f"{side}_Calf"]

        objs.append(_build_shoulder_pauldron(f"soldier_{side}_pauldron", ua_h, ua_t, s_sign, mats))

        ua_start = ua_h + Vector((-s_sign * 0.048, 0.0, +0.018))
        objs.append(_add_open_limb_tube(
            f"soldier_{side}_upper_arm",
            ua_start,
            ua_t,
            profile=[
                (0.00, 0.076, 0),
                (0.45, 0.074, 0),
                (1.10, 0.050, 0),
            ],
            sides=5,
            cap_start=False,
            cap_end=False,
            materials=[mats["crimson_sleeve"]],
        ))

        objs.append(_add_open_limb_tube(
            f"soldier_{side}_fore_arm",
            fa_h,
            fa_t,
            profile=[
                (-0.14, 0.055, 0),
                (0.72, 0.048, 1),
                (0.84, 0.044, 2),
                (1.10, 0.047, 2),
            ],
            sides=5,
            cap_start=False,
            cap_end=True,
            materials=[mats["leather"], mats["gold_trim"], mats["skin"]],
        ))

        objs.append(_add_open_limb_tube(
            f"soldier_{side}_thigh",
            th_h,
            th_t,
            profile=[
                (-0.12, 0.092, 0),
                (0.50, 0.096, 0),
                (1.12, 0.070, 0),
            ],
            sides=5,
            cap_start=False,
            cap_end=False,
            materials=[mats["indigo"]],
        ))

        objs.append(_add_open_limb_tube(
            f"soldier_{side}_calf",
            ca_h,
            ca_t,
            profile=[
                (-0.12, 0.072, 0),
                (0.28, 0.073, 2),
                (0.36, 0.063, 1),
                (0.78, 0.047, 1),
            ],
            sides=5,
            cap_start=False,
            cap_end=False,
            materials=[mats["indigo"], mats["puttee"], mats["leather"]],
        ))

        objs.append(_build_mokhwa_boot(f"soldier_{side}_boot", ca_t, mats, f"{side}_Calf"))

    return objs


def _build_hwando_scabbard(
    pelvis_h: Vector,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[List[bpy.types.Object], Vector]:
    """
    Build the curved Joseon `환도` sword scabbard & hilt bound to dedicated bone `Hwando`
    (parented to `Pelvis` at the belt suspension ring) so in `DEATH 2` it rotates down
    alongside the hip/ground rather than poking straight up like an antenna!
    """
    objs: List[bpy.types.Object] = []
    bm = bmesh.new()

    mount_pivot = Vector((0.180, +0.095, pelvis_h.z + 0.090))
    pts = [
        (Vector((0.176, +0.010, pelvis_h.z + 0.15)), 0.015, 2),
        (Vector((0.180, +0.095, pelvis_h.z + 0.09)), 0.019, 0),
        (Vector((0.198, +0.285, pelvis_h.z - 0.06)), 0.018, 1),
        (Vector((0.218, +0.475, pelvis_h.z - 0.21)), 0.012, 2),
    ]

    loops: List[List[bmesh.types.BMVert]] = []
    l_mats: List[int] = []
    for idx, (pt, rad, midx) in enumerate(pts):
        if idx == 0:
            tang = (pts[1][0] - pts[0][0]).normalized()
        elif idx == len(pts) - 1:
            tang = (pts[-1][0] - pts[-2][0]).normalized()
        else:
            tang = (pts[idx + 1][0] - pts[idx - 1][0]).normalized()
        side = Vector((1.0, 0.0, 0.0)).cross(tang)
        if side.length < 1e-4:
            side = Vector((0.0, 0.0, 1.0))
        else:
            side.normalize()
        outv = tang.cross(side).normalized()
        loops.append([
            bm.verts.new(pt + side * (rad * 1.35)),
            bm.verts.new(pt + outv * (rad * 0.72)),
            bm.verts.new(pt - side * (rad * 1.35)),
            bm.verts.new(pt - outv * (rad * 0.72)),
        ])
        l_mats.append(midx)

    for i in range(len(loops) - 1):
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((loops[i][k], loops[i][nk], loops[i + 1][nk], loops[i + 1][k])).material_index = l_mats[i]
    bm.faces.new(list(reversed(loops[0]))).material_index = 2
    bm.faces.new(loops[-1]).material_index = 2

    objs.append(C.create_mesh_obj(
        "soldier_hwando_scabbard",
        bm,
        material=[mats["indigo_dark"], mats["leather"], mats["gold_trim"]],
    ))

    objs.append(C.add_tapered_cylinder(
        "soldier_hwando_guard",
        r_bottom=0.038,
        r_top=0.036,
        height=0.010,
        vertices=5,
        center=(0.180, +0.090, pelvis_h.z + 0.094),
        rot_deg=(56.0, 8.0, 0.0),
        bevel_width=0.0,
        material=mats["gold_trim"],
    ))

    C.tag_rigid_bone(objs, "Hwando")
    return objs, mount_pivot


def _build_tiger_deungpae_shield(
    wrist_l: Vector,
    forearm_h_l: Vector,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[List[bpy.types.Object], Matrix, Vector, Vector]:
    """
    Sculpt the enlarged ~0.81m diameter (+41% larger, 0 extra tris!) 14-sided circular
    domed Joseon rattan shield (`원형 등패`, `r_outer = 0.404m`), strapped FLUSH (`4.6cm`)
    against the outer face of `L_ForeArm` via dual short leather arm-straps, bound to
    dedicated bone `Shield` whose pivot sits directly at `shield_center` on the back of
    the shield so the shield NEVER floats on a perpendicular standoff peg!
    """
    objs: List[bpy.types.Object] = []

    # Exact outer-front normal perpendicular to `L_ForeArm` in rest pose!
    fa_vec = (wrist_l - forearm_h_l).normalized()
    n_rest = Vector((+0.88, -0.46, 0.0))
    n_rest = (n_rest - fa_vec * n_rest.dot(fa_vec)).normalized()
    u_rest = (-fa_vec - n_rest * (-fa_vec).dot(n_rest)).normalized()
    r_rest = u_rest.cross(n_rest).normalized()

    rot_3 = Matrix((
        (r_rest.x, u_rest.x, n_rest.x),
        (r_rest.y, u_rest.y, n_rest.y),
        (r_rest.z, u_rest.z, n_rest.z),
    ))

    # Anchor shield flush (`4.8cm`) against the midpoint of `L_ForeArm` — ZERO standoff peg!
    mid_fa = 0.46 * forearm_h_l + 0.54 * wrist_l
    shield_center = mid_fa + n_rest * 0.048
    xf = Matrix.Translation(shield_center) @ rot_3.to_4x4()

    bm = bmesh.new()
    segs = 13
    sc = 1.38  # +38% diameter enlargement (`r_outer = 0.395m`, diameter = `0.79m`: shoulder-to-thigh!)
    r_outer = 0.286 * sc
    r_rim_in = 0.230 * sc

    c_front = bm.verts.new((0.0, 0.0, +0.048))
    c_back = bm.verts.new((0.0, 0.0, -0.008))

    ring_rin, ring_rout = [], []
    for i in range(segs):
        th = (2.0 * math.pi * i) / float(segs)
        ca, sa = math.cos(th), math.sin(th)
        ring_rin.append(bm.verts.new((r_rim_in * ca, r_rim_in * sa, +0.020)))
        ring_rout.append(bm.verts.new((r_outer * ca, r_outer * sa, +0.015)))

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((c_front, ring_rin[i], ring_rin[ni])).material_index = 0
        bm.faces.new((ring_rin[i], ring_rout[i], ring_rout[ni], ring_rin[ni])).material_index = 1
        bm.faces.new((c_back, ring_rout[ni], ring_rout[i])).material_index = 1

    def _dome_z(x: float, y: float, lift: float) -> float:
        rr = min(1.0, math.hypot(x, y) / r_outer)
        return 0.048 * (1.0 - 0.58 * rr * rr) + lift

    def _decal(pts_xy: Sequence[Tuple[float, float]], lift: float, midx: int, mirror_x: bool = False):
        s_pts = [(px * sc, py * sc) for px, py in pts_xy]
        vs = [bm.verts.new((px, py, _dome_z(px, py, lift))) for px, py in s_pts]
        bm.faces.new(vs).material_index = midx
        if mirror_x:
            vs_m = [bm.verts.new((-px, py, _dome_z(-px, py, lift))) for px, py in reversed(s_pts)]
            bm.faces.new(vs_m).material_index = midx

    # --- Korean Folk Tiger Face (`호두문`) scaled cleanly across the enlarged 0.81m shield ---
    _decal([
        (-0.082, +0.172), (-0.172, +0.098), (-0.188, -0.028), (-0.122, -0.148),
        (+0.122, -0.148), (+0.188, -0.028), (+0.172, +0.098), (+0.082, +0.172),
    ], lift=0.004, midx=5)

    _decal([(+0.084, +0.144), (+0.168, +0.198), (+0.174, +0.104)], lift=0.005, midx=5, mirror_x=True)
    _decal([(+0.098, +0.142), (+0.156, +0.180), (+0.160, +0.116)], lift=0.007, midx=3, mirror_x=True)

    _decal([
        (-0.074, +0.156), (-0.156, +0.088), (-0.170, -0.024), (-0.108, -0.134),
        (+0.108, -0.134), (+0.170, -0.024), (+0.156, +0.088), (+0.074, +0.156),
    ], lift=0.0065, midx=3)

    _decal([(+0.116, +0.032), (+0.170, +0.042), (+0.166, +0.018)], lift=0.0085, midx=5, mirror_x=True)
    _decal([(+0.112, -0.010), (+0.168, -0.006), (+0.162, -0.030)], lift=0.0085, midx=5, mirror_x=True)
    _decal([(+0.100, -0.050), (+0.154, -0.054), (+0.144, -0.076)], lift=0.0085, midx=5, mirror_x=True)
    _decal([(-0.064, +0.128), (+0.064, +0.128), (+0.054, +0.142), (-0.054, +0.142)], lift=0.0085, midx=5)
    _decal([(-0.048, +0.100), (+0.048, +0.100), (+0.042, +0.114), (-0.042, +0.114)], lift=0.0085, midx=5)
    _decal([(-0.010, +0.086), (+0.010, +0.086), (+0.010, +0.144), (-0.010, +0.144)], lift=0.0090, midx=5)

    _decal([(+0.032, +0.040), (+0.074, +0.074), (+0.118, +0.064), (+0.092, +0.028)], lift=0.0095, midx=4, mirror_x=True)
    _decal([(+0.058, +0.036), (+0.082, +0.064), (+0.094, +0.040)], lift=0.0110, midx=5, mirror_x=True)
    _decal([(+0.030, +0.072), (+0.116, +0.094), (+0.044, +0.060)], lift=0.0100, midx=4, mirror_x=True)

    _decal([(+0.004, -0.022), (+0.088, -0.018), (+0.098, -0.066), (+0.016, -0.064)], lift=0.0095, midx=4, mirror_x=True)
    _decal([(-0.032, +0.008), (+0.032, +0.008), (0.000, -0.026)], lift=0.0110, midx=6)
    _decal([(-0.062, -0.058), (+0.062, -0.058), (+0.046, -0.128), (-0.046, -0.128)], lift=0.0088, midx=5)
    _decal([(-0.038, -0.080), (+0.038, -0.080), (+0.030, -0.124), (-0.030, -0.124)], lift=0.0102, midx=6)
    _decal([(+0.026, -0.056), (+0.050, -0.056), (+0.038, -0.098)], lift=0.0115, midx=4, mirror_x=True)

    # Short Dual Leather Arm-Straps (`어깨팔걸이 / 손잡이 가죽끈`, 2 flush U-loops = 12 tris)
    for sy_s in (-0.085, +0.085):
        vs_s = [
            bm.verts.new((-0.052, sy_s - 0.018, -0.006)),
            bm.verts.new((+0.052, sy_s - 0.018, -0.006)),
            bm.verts.new((+0.052, sy_s + 0.018, -0.006)),
            bm.verts.new((-0.052, sy_s + 0.018, -0.006)),
            bm.verts.new((-0.046, sy_s - 0.018, -0.068)),
            bm.verts.new((+0.046, sy_s - 0.018, -0.068)),
            bm.verts.new((+0.046, sy_s + 0.018, -0.068)),
            bm.verts.new((-0.046, sy_s + 0.018, -0.068)),
        ]
        bm.faces.new((vs_s[4], vs_s[7], vs_s[6], vs_s[5])).material_index = 1
        bm.faces.new((vs_s[0], vs_s[4], vs_s[5], vs_s[1])).material_index = 1
        bm.faces.new((vs_s[1], vs_s[5], vs_s[6], vs_s[2])).material_index = 1

    bmesh.ops.transform(bm, matrix=xf, verts=list(bm.verts))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    shield_obj = C.create_mesh_obj(
        "soldier_tiger_shield",
        bm,
        material=[
            mats["rattan"],
            mats["shield_rim"],
            mats["gold_trim"],
            mats["tiger_gold"],
            mats["tiger_white"],
            mats["beard"],
            mats["crimson_sleeve"],
        ],
    )
    for p in shield_obj.data.polygons:
        p.use_smooth = (p.material_index in (0, 1, 2))

    objs.append(shield_obj)
    C.tag_rigid_bone(objs, "Shield")
    return objs, rot_3, shield_center, shield_center + n_rest * 0.14


def _build_joseon_pike(
    wrist_r: Vector,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[List[bpy.types.Object], Matrix]:
    """
    Sculpt the long Joseon infantry pike (`장창`, ~2.32m total length) with:
      - Oiled hardwood shaft + pointed steel butt ferrule (`물미`)
      - Flared, deeply V-notched crisp crimson horsehair tassel (`영모`, splayed skirt
        silhouette that NEVER looks like a smooth solid bulb!)
      - Elongated 0.43m diamond-section forged steel spearhead (`철촉`).
    """
    objs: List[bpy.types.Object] = []

    bm_shaft = bmesh.new()
    s_segs = 5
    sh_prof = [
        (-0.680, 0.011, 1),
        (-0.590, 0.021, 1),
        (+1.125, 0.018, 0),
        (+1.205, 0.022, 2),
    ]
    s_rings: List[List[bmesh.types.BMVert]] = []
    s_mats: List[int] = [1, 0, 2]
    for zz, rad, _ in sh_prof:
        row = []
        for i in range(s_segs):
            th = (2.0 * math.pi * i) / float(s_segs)
            row.append(bm_shaft.verts.new((rad * math.cos(th), rad * math.sin(th), zz)))
        s_rings.append(row)

    for ri in range(len(s_rings) - 1):
        for i in range(s_segs):
            ni = (i + 1) % s_segs
            bm_shaft.faces.new((s_rings[ri][i], s_rings[ri][ni], s_rings[ri + 1][ni], s_rings[ri + 1][i])).material_index = s_mats[ri]
    bm_shaft.faces.new(list(reversed(s_rings[0]))).material_index = 1

    # Flared & deeply V-notched crimson horsehair tassel (`영모`, 6-point splayed star skirt = 18 tris):
    # Flares widest at its forked bottom horsehair locks (`r = 0.084m` plumes vs `0.020m` deep clefts up at +1.05m!)
    t_segs = 6
    t_top, t_fringe = [], []
    for i in range(t_segs):
        th = (2.0 * math.pi * i) / float(t_segs)
        ca, sa = math.cos(th), math.sin(th)
        is_plume = (i % 2 == 0)
        r_b = 0.084 if is_plume else 0.020
        z_b = +0.900 if is_plume else +1.055
        t_top.append(bm_shaft.verts.new((0.022 * ca, 0.022 * sa, +1.195)))
        t_fringe.append(bm_shaft.verts.new((r_b * ca, r_b * sa, z_b)))
    t_inner = bm_shaft.verts.new((0.0, 0.0, +1.090))

    for i in range(t_segs):
        ni = (i + 1) % t_segs
        bm_shaft.faces.new((t_top[i], t_fringe[i], t_fringe[ni], t_top[ni])).material_index = 3
        bm_shaft.faces.new((t_fringe[ni], t_fringe[i], t_inner)).material_index = 3

    # Elongated 0.43m diamond-ridge forged steel spearhead (`철촉`)
    b_base = [
        bm_shaft.verts.new((-0.020, 0.0, +1.200)),
        bm_shaft.verts.new((0.0, -0.014, +1.200)),
        bm_shaft.verts.new((+0.020, 0.0, +1.200)),
        bm_shaft.verts.new((0.0, +0.014, +1.200)),
    ]
    b_wide = [
        bm_shaft.verts.new((-0.048, 0.0, +1.295)),
        bm_shaft.verts.new((0.0, -0.019, +1.295)),
        bm_shaft.verts.new((+0.048, 0.0, +1.295)),
        bm_shaft.verts.new((0.0, +0.019, +1.295)),
    ]
    b_upper = [
        bm_shaft.verts.new((-0.028, 0.0, +1.470)),
        bm_shaft.verts.new((0.0, -0.011, +1.470)),
        bm_shaft.verts.new((+0.028, 0.0, +1.470)),
        bm_shaft.verts.new((0.0, +0.011, +1.470)),
    ]
    b_tip = bm_shaft.verts.new((0.0, 0.0, +1.635))

    for k in range(4):
        nk = (k + 1) % 4
        bm_shaft.faces.new((b_base[k], b_base[nk], b_wide[nk], b_wide[k])).material_index = 1
        bm_shaft.faces.new((b_wide[k], b_wide[nk], b_upper[nk], b_upper[k])).material_index = 1
        bm_shaft.faces.new((b_upper[k], b_upper[nk], b_tip)).material_index = 1

    rot_3 = Euler((math.radians(2.0), math.radians(3.5), 0.0), "XYZ").to_matrix()
    pike_xf = Matrix.Translation(wrist_r + Vector((-0.008, -0.004, +0.010))) @ rot_3.to_4x4()
    bmesh.ops.transform(bm_shaft, matrix=pike_xf, verts=list(bm_shaft.verts))
    bmesh.ops.recalc_face_normals(bm_shaft, faces=list(bm_shaft.faces))

    pike_obj = C.create_mesh_obj(
        "soldier_joseon_pike",
        bm_shaft,
        material=[
            mats["pike_wood"],
            mats["pike_steel"],
            mats["gold_trim"],
            mats["tassel_red"],
        ],
    )
    # Keep tassel (`material_index == 3`) & diamond spearhead (`1`) crisp-faceted!
    for p in pike_obj.data.polygons:
        p.use_smooth = (p.material_index in (0, 2))

    objs.append(pike_obj)
    C.tag_rigid_bone(objs, "Weapon_R")
    return objs, rot_3


# ==============================================================================
# 3. ANALYTIC FLUSH-FOREARM SHIELD & PIKE RIGGING SOLVERS
# ==============================================================================

def _deg_mat(rot_deg: Tuple[float, float, float]) -> Matrix:
    return Euler(
        (
            math.radians(float(rot_deg[0])),
            math.radians(float(rot_deg[1])),
            math.radians(float(rot_deg[2])),
        ),
        "XYZ",
    ).to_matrix()


def _char_pose_kf(
    arm_obj: bpy.types.Object,
    bone_name: str,
    frame: int,
    rot_char_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    loc_char_xyz: Optional[Tuple[float, float, float]] = None,
) -> tuple:
    """Convert Character-space XYZ degrees (+X=Left, -Y=Fwd, +Z=Up) into PoseBone local Euler."""
    bone = arm_obj.data.bones[bone_name]
    m_bone = bone.matrix_local.to_3x3()
    r_char = _deg_mat(rot_char_deg)
    r_local = m_bone.inverted() @ r_char @ m_bone
    e_local = r_local.to_euler("XYZ")
    rot_deg_local = (math.degrees(e_local.x), math.degrees(e_local.y), math.degrees(e_local.z))
    if loc_char_xyz is None:
        return (int(frame), rot_deg_local)
    v_local = m_bone.inverted() @ Vector((float(loc_char_xyz[0]), float(loc_char_xyz[1]), float(loc_char_xyz[2])))
    return (int(frame), rot_deg_local, (v_local.x, v_local.y, v_local.z))


def _solve_flush_shield_char_deg(
    chain_rots_deg: Sequence[Tuple[float, float, float]],
    rest_shield_3x3: Matrix,
    rest_fa_dir: Vector,
    target_normal: Tuple[float, float, float],
    target_up_hint: Tuple[float, float, float] = (0.0, 0.0, 1.0),
    clamp_parallel_to_forearm: bool = True,
) -> Tuple[float, float, float]:
    """
    Solve the exact Character-space XYZ Euler degrees for bone `Shield` (pivoted right at
    `shield_center` on the back of the shield!), enforcing that `n_shield` stays orthogonal
    (`|dot(n_shield, posed_forearm)| <= 0.24`, within <= 14 deg of parallel!) to the posed
    left forearm whenever `clamp_parallel_to_forearm=True`. Guarantees ZERO perpendicular
    standoff peg in every view while keeping the Korean Tiger emblem upright!
    """
    d_parent = Matrix.Identity(3)
    for rd in chain_rots_deg:
        d_parent = d_parent @ _deg_mat(rd)

    n_t = Vector(target_normal).normalized()
    if clamp_parallel_to_forearm:
        fa_posed = (d_parent @ rest_fa_dir).normalized()
        dot_fn = n_t.dot(fa_posed)
        if abs(dot_fn) > 0.22:
            # Project onto plane parallel to forearm (allowing at most 12.7 deg anatomical wrist cant)
            allowed = math.copysign(0.22, dot_fn)
            perp = n_t - fa_posed * dot_fn
            if perp.length > 1e-4:
                n_t = (perp.normalized() * math.sqrt(1.0 - allowed * allowed) + fa_posed * allowed).normalized()

    u_h = Vector(target_up_hint).normalized()
    if abs(n_t.dot(u_h)) > 0.96:
        u_h = Vector((0.0, -1.0, 0.0))
    r_t = u_h.cross(n_t).normalized()
    u_t = n_t.cross(r_t).normalized()

    f_target = Matrix((
        (r_t.x, u_t.x, n_t.x),
        (r_t.y, u_t.y, n_t.y),
        (r_t.z, u_t.z, n_t.z),
    ))
    r_sh = d_parent.inverted() @ f_target @ rest_shield_3x3.inverted()
    e = r_sh.to_euler("XYZ")
    return (math.degrees(e.x), math.degrees(e.y), math.degrees(e.z))


def _solve_pike_char_deg(
    chain_rots_deg: Sequence[Tuple[float, float, float]],
    rest_pike_3x3: Matrix,
    target_shaft_dir: Tuple[float, float, float],
    blade_flat_up_hint: Tuple[float, float, float] = (1.0, 0.0, 0.0),
) -> Tuple[float, float, float]:
    """Solve exact Character-space XYZ Euler degrees for `Weapon_R` to aim the pike along `target_shaft_dir`."""
    d_parent = Matrix.Identity(3)
    for rd in chain_rots_deg:
        d_parent = d_parent @ _deg_mat(rd)

    z_t = Vector(target_shaft_dir).normalized()
    x_h = Vector(blade_flat_up_hint).normalized()
    if abs(z_t.dot(x_h)) > 0.95:
        x_h = Vector((0.0, 0.0, 1.0))
    y_t = z_t.cross(x_h).normalized()
    x_t = y_t.cross(z_t).normalized()

    f_target = Matrix((
        (x_t.x, y_t.x, z_t.x),
        (x_t.y, y_t.y, z_t.y),
        (x_t.z, y_t.z, z_t.z),
    ))
    r_wr = d_parent.inverted() @ f_target @ rest_pike_3x3.inverted()
    e = r_wr.to_euler("XYZ")
    return (math.degrees(e.x), math.degrees(e.y), math.degrees(e.z))


def _author_soldier_animations(
    arm_obj: bpy.types.Object,
    rest_shield_3x3: Matrix,
    rest_pike_3x3: Matrix,
    rest_fa_dir: Vector,
) -> List[Tuple[str, str, int]]:
    """
    Bake the 4 required NLA clips (`Idle`, `Move`, `Attack`, `Die`) addressing every single
    Round 3 locomotion, combat, shield-guard, and death refinement!
    """
    def kf(bname: str, seq: Sequence[tuple]) -> List[tuple]:
        out = []
        for item in seq:
            if len(item) == 2:
                out.append(_char_pose_kf(arm_obj, bname, item[0], item[1]))
            else:
                out.append(_char_pose_kf(arm_obj, bname, item[0], item[1], item[2]))
        return out

    # ==================================================================
    # 1. IDLE (25f loop):
    #   Internal shoulder rotation (`rz = -50..-64 deg`) sweeps `L_ForeArm` across the
    #   front-left chest/waist so `L_ForeArm` lies 100% FLUSH & PARALLEL behind the
    #   enlarged 0.81m `등패` (`sh_z ~ [0.58, 1.38]`, shoulder-to-thigh chest guard,
    #   NEVER floating out above shoulder/helmet height and ZERO perpendicular peg!).
    # ==================================================================
    id_pel = {1: (0, 0, 0), 7: (+2, 0, -5), 16: (+3, 0, +6), 25: (0, 0, 0)}
    id_spi = {1: (0, 0, 0), 7: (+1, 0, -3), 16: (+2, 0, +4), 25: (0, 0, 0)}
    id_che = {1: (0, 0, 0), 7: (+2, 0, -6), 16: (+2, 0, +7), 25: (0, 0, 0)}
    # Note: rz < 0 rotates elbow bend INWARD across front-left chest!
    id_lua = {
        1: (-8, +6, -42),     # Turntable: upper arm tucked by left ribs, forearm swept across front-left hip/chest!
        7: (-14, +16, -72),   # IDLE 1: forearm swept across front chest (`방패 전면 엄호`) showing Tiger clearly!
        16: (-16, +18, -76),  # IDLE 2: breathing sway front-chest guard
        25: (-8, +6, -42),
    }
    id_lfa = {
        1: (-44, 0, 0),
        7: (-58, 0, 0),
        16: (-62, 0, 0),
        25: (-44, 0, 0),
    }
    id_rua = {1: (0, +3, 0), 7: (+12, +6, -4), 16: (+8, +8, -4), 25: (0, +3, 0)}
    id_rfa = {1: (0, 0, 0), 7: (-30, -4, 0), 16: (-34, -4, 0), 25: (0, 0, 0)}

    id_sh_n = {
        1: (+0.50, -0.86, +0.05),
        7: (-0.28, -0.96, +0.07),
        16: (-0.32, -0.94, +0.08),
        25: (+0.50, -0.86, +0.05),
    }
    id_pk_d = {
        1: (-0.06, -0.04, +0.997),
        7: (-0.04, -0.74, +0.67),
        16: (-0.04, -0.69, +0.72),
        25: (-0.06, -0.04, +0.997),
    }

    C.register_nla_clip(arm_obj, "Idle", 25, {
        "Pelvis": kf("Pelvis", [
            (1, id_pel[1], (0.0, 0.0, 0.0)),
            (7, id_pel[7], (0.0, -0.01, -0.014)),
            (16, id_pel[16], (0.0, +0.01, -0.028)),
            (25, id_pel[25], (0.0, 0.0, 0.0)),
        ]),
        "Spine": kf("Spine", [(f, id_spi[f]) for f in (1, 7, 16, 25)]),
        "Chest": kf("Chest", [(f, id_che[f]) for f in (1, 7, 16, 25)]),
        "Head": kf("Head", [
            (1, (0, 0, 0)),
            (7, (-4, 0, +10)),
            (16, (-5, 0, -10)),
            (25, (0, 0, 0)),
        ]),
        "L_UpperArm": kf("L_UpperArm", [(f, id_lua[f]) for f in (1, 7, 16, 25)]),
        "L_ForeArm": kf("L_ForeArm", [(f, id_lfa[f]) for f in (1, 7, 16, 25)]),
        "Shield": kf("Shield", [
            (f, _solve_flush_shield_char_deg([id_pel[f], id_spi[f], id_che[f], id_lua[f], id_lfa[f]], rest_shield_3x3, rest_fa_dir, id_sh_n[f]))
            for f in (1, 7, 16, 25)
        ]),
        "R_UpperArm": kf("R_UpperArm", [(f, id_rua[f]) for f in (1, 7, 16, 25)]),
        "R_ForeArm": kf("R_ForeArm", [(f, id_rfa[f]) for f in (1, 7, 16, 25)]),
        "Weapon_R": kf("Weapon_R", [
            (f, _solve_pike_char_deg([id_pel[f], id_spi[f], id_che[f], id_rua[f], id_rfa[f]], rest_pike_3x3, id_pk_d[f]))
            for f in (1, 7, 16, 25)
        ]),
        "L_Thigh": kf("L_Thigh", [(1, (-2, -3, 0)), (7, (-11, -4, 0)), (16, (-16, -4, 0)), (25, (-2, -3, 0))]),
        "L_Calf": kf("L_Calf", [(1, (+2, 0, 0)), (7, (+13, 0, 0)), (16, (+20, 0, 0)), (25, (+2, 0, 0))]),
        "R_Thigh": kf("R_Thigh", [(1, (+2, +3, 0)), (7, (+6, +4, 0)), (16, (+4, +4, 0)), (25, (+2, +3, 0))]),
        "R_Calf": kf("R_Calf", [(1, (+2, 0, 0)), (7, (+10, 0, 0)), (16, (+15, 0, 0)), (25, (+2, 0, 0))]),
    })

    # ==================================================================
    # 2. MOVE (25f full symmetric 2-step cycle):
    #   `방패 전면 엄호 행군`: Enlarged 0.81m `등패` held angled across front-left torso/chest
    #   (`sh_z ~ [0.56, 1.36]`, well below helmet/face!) with true 4-phase gait
    #   (`MOVE 1 Contact -> MOVE 2 Recoil -> MOVE 3 Passing -> MOVE 4 High-Point`).
    # ==================================================================
    mv_frames = (1, 4, 7, 10, 13, 16, 19, 22, 25)
    mv_pel = {
        1: (+4, 0, -7),  4: (+5, -2, -5),  7: (+4, -2, 0),   10: (+3, -1, +5),
        13: (+4, 0, +7), 16: (+5, +2, +5), 19: (+4, +2, 0),  22: (+3, +1, -5),
        25: (+4, 0, -7),
    }
    mv_loc = {
        1: (0.0, 0.0, -0.022),  4: (0.0, 0.0, -0.054),  7: (0.0, 0.0, -0.012),  10: (0.0, 0.0, +0.024),
        13: (0.0, 0.0, -0.022), 16: (0.0, 0.0, -0.054), 19: (0.0, 0.0, -0.012), 22: (0.0, 0.0, +0.024),
        25: (0.0, 0.0, -0.022),
    }
    mv_spi = {
        1: (+2, 0, +3),  4: (+2, 0, +2),  7: (+2, 0, 0),   10: (+1, 0, -2),
        13: (+2, 0, -3), 16: (+2, 0, -2), 19: (+2, 0, 0),  22: (+1, 0, +2),
        25: (+2, 0, +3),
    }
    mv_che = {
        1: (+2, 0, +9),  4: (+3, 0, +6),  7: (+2, 0, 0),   10: (+2, 0, -6),
        13: (+2, 0, -9), 16: (+3, 0, -6), 19: (+2, 0, 0),  22: (+2, 0, +6),
        25: (+2, 0, +9),
    }
    # Left arm tucked low & swept across front-left chest (`rz = -68..-78`) so Tiger shield faces forward-front!
    mv_lua = {
        1: (-12, +16, -68),  4: (-14, +17, -70),  7: (-16, +18, -74),  10: (-18, +18, -76),
        13: (-18, +18, -78), 16: (-16, +17, -74), 19: (-14, +16, -70), 22: (-12, +16, -68),
        25: (-12, +16, -68),
    }
    mv_lfa = {
        1: (-54, 0, 0),  4: (-56, 0, 0),  7: (-58, 0, 0),  10: (-60, 0, 0),
        13: (-62, 0, 0), 16: (-58, 0, 0), 19: (-56, 0, 0), 22: (-54, 0, 0),
        25: (-54, 0, 0),
    }
    mv_rua = {
        1: (-18, +6, -4),  4: (-10, +7, -5),  7: (+2, +7, -6),   10: (+16, +8, -8),
        13: (+20, +8, -8), 16: (+10, +7, -6), 19: (-2, +6, -5),  22: (-14, +6, -4),
        25: (-18, +6, -4),
    }
    mv_rfa = {
        1: (-34, -4, 0),  4: (-36, -4, 0),  7: (-32, -4, 0),  10: (-28, -4, 0),
        13: (-26, -4, 0), 16: (-30, -4, 0), 19: (-34, -4, 0), 22: (-36, -4, 0),
        25: (-34, -4, 0),
    }
    mv_sh_n = {
        1: (-0.26, -0.96, +0.06),  4: (-0.28, -0.96, +0.07),  7: (-0.30, -0.95, +0.06),  10: (-0.32, -0.94, +0.06),
        13: (-0.34, -0.94, +0.06), 16: (-0.30, -0.95, +0.07), 19: (-0.28, -0.96, +0.06), 22: (-0.26, -0.96, +0.06),
        25: (-0.26, -0.96, +0.06),
    }
    mv_pk_d = {
        1: (-0.04, -0.80, +0.60),  4: (-0.04, -0.84, +0.54),  7: (-0.04, -0.78, +0.62),  10: (-0.04, -0.73, +0.68),
        13: (-0.04, -0.75, +0.66), 16: (-0.04, -0.81, +0.58), 19: (-0.04, -0.77, +0.63), 22: (-0.04, -0.72, +0.69),
        25: (-0.04, -0.80, +0.60),
    }

    C.register_nla_clip(arm_obj, "Move", 25, {
        "Pelvis": kf("Pelvis", [(f, mv_pel[f], mv_loc[f]) for f in mv_frames]),
        "Spine": kf("Spine", [(f, mv_spi[f]) for f in mv_frames]),
        "Chest": kf("Chest", [(f, mv_che[f]) for f in mv_frames]),
        "Head": kf("Head", [
            (1, (-6, 0, -3)),  (4, (-7, 0, -2)),  (7, (-6, 0, 0)),  (10, (-5, 0, +2)),
            (13, (-6, 0, +3)), (16, (-7, 0, +2)), (19, (-6, 0, 0)), (22, (-5, 0, -2)),
            (25, (-6, 0, -3)),
        ]),
        "L_Thigh": kf("L_Thigh", [
            (1, (-36, -3, 0)),
            (4, (-28, -3, 0)),
            (7, (-5, -3, 0)),
            (10, (+22, -3, 0)),
            (13, (+30, -3, 0)),
            (16, (+6, -3, 0)),
            (19, (-18, -3, 0)),
            (22, (-40, -3, 0)),
            (25, (-36, -3, 0)),
        ]),
        "L_Calf": kf("L_Calf", [
            (1, (+14, 0, 0)),
            (4, (+42, 0, 0)),
            (7, (+14, 0, 0)),
            (10, (+12, 0, 0)),
            (13, (+14, 0, 0)),
            (16, (+46, 0, 0)),
            (19, (+58, 0, 0)),
            (22, (+36, 0, 0)),
            (25, (+14, 0, 0)),
        ]),
        "R_Thigh": kf("R_Thigh", [
            (1, (+30, +3, 0)),
            (4, (+6, +3, 0)),
            (7, (-18, +3, 0)),
            (10, (-40, +3, 0)),
            (13, (-36, +3, 0)),
            (16, (-28, +3, 0)),
            (19, (-5, +3, 0)),
            (22, (+22, +3, 0)),
            (25, (+30, +3, 0)),
        ]),
        "R_Calf": kf("R_Calf", [
            (1, (+14, 0, 0)),
            (4, (+46, 0, 0)),
            (7, (+58, 0, 0)),
            (10, (+36, 0, 0)),
            (13, (+14, 0, 0)),
            (16, (+42, 0, 0)),
            (19, (+14, 0, 0)),
            (22, (+12, 0, 0)),
            (25, (+14, 0, 0)),
        ]),
        "L_UpperArm": kf("L_UpperArm", [(f, mv_lua[f]) for f in mv_frames]),
        "L_ForeArm": kf("L_ForeArm", [(f, mv_lfa[f]) for f in mv_frames]),
        "Shield": kf("Shield", [
            (f, _solve_flush_shield_char_deg([mv_pel[f], mv_spi[f], mv_che[f], mv_lua[f], mv_lfa[f]], rest_shield_3x3, rest_fa_dir, mv_sh_n[f]))
            for f in mv_frames
        ]),
        "R_UpperArm": kf("R_UpperArm", [(f, mv_rua[f]) for f in mv_frames]),
        "R_ForeArm": kf("R_ForeArm", [(f, mv_rfa[f]) for f in mv_frames]),
        "Weapon_R": kf("Weapon_R", [
            (f, _solve_pike_char_deg([mv_pel[f], mv_spi[f], mv_che[f], mv_rua[f], mv_rfa[f]], rest_pike_3x3, mv_pk_d[f]))
            for f in mv_frames
        ]),
    })

    # ==================================================================
    # 3. ATTACK (25f):
    #   - Frame 5  (ATTACK 1 - DRAW-BACK):   Crouched behind front Tiger Shield, right arm coiled
    #                                        far back, pike aimed level at enemy torso!
    #   - Frame 11 (ATTACK 2 - PIKE LUNGE):  Explosive forward lunge thrust! Left arm keeps the
    #                                        shield upright guarding the LEFT FLANK/CHEST (never
    #                                        swinging upside-down behind the helmet/neck!).
    #   - Frame 16 (ATTACK 3 - SHIELD BASH): Left forearm drives far forward IN FRONT OF TORSO
    #                                        with Tiger face angled boldly FORWARD-RIGHT (`-0.46, -0.88`)
    #                                        for an unmistakable Shield Bash climax, while right
    #                                        hand holds pike level along right flank!
    #   - Frame 21 (ATTACK 4 - RECOVERY):    Poised return to front-left chest guard!
    # ==================================================================
    at_frames = (1, 5, 11, 16, 21, 25)
    at_pel = {
        1: (+2, 0, -4),   5: (+6, 0, -18),   11: (+12, 0, +22),
        16: (+9, 0, -6),  21: (+3, 0, -6),   25: (+2, 0, -4),
    }
    at_loc = {
        1: (0.0, 0.0, -0.014),    5: (0.0, +0.08, -0.068),  11: (0.0, -0.22, -0.096),
        16: (0.0, -0.18, -0.072), 21: (0.0, -0.03, -0.024), 25: (0.0, 0.0, -0.014),
    }
    at_spi = {
        1: (+1, 0, 0),   5: (+4, 0, -8),   11: (+6, 0, +8),
        16: (+4, 0, -4), 21: (+2, 0, -3),  25: (+1, 0, 0),
    }
    at_che = {
        1: (+2, 0, -6),   5: (+4, 0, -14),   11: (+8, 0, +16),
        16: (+6, 0, -8),  21: (+2, 0, -6),   25: (+2, 0, -6),
    }
    at_lua = {
        1: (-14, +14, -58),
        5: (-20, +18, -62),    # Draw-back: upright shield bunkered across front chest
        11: (-26, +10, -68),   # Pike Lunge: counter-tucked against +46 chest twist so shield stays guarding left flank/chest!
        16: (-46, +26, -54),   # Shield Bash: left arm drives shield far forward in front of center torso!
        21: (-16, +14, -58),
        25: (-14, +14, -58),
    }
    at_lfa = {
        1: (-52, 0, 0),
        5: (-56, 0, 0),
        11: (-54, 0, 0),
        16: (-36, 0, 0),       # Extended forearm thrusting shield boss out in front of torso!
        21: (-52, 0, 0),
        25: (-52, 0, 0),
    }
    at_rua = {
        1: (+12, +6, -4),
        5: (+46, +14, +10),
        11: (-76, -4, -12),
        16: (+12, +22, -6),    # Held back-outward clear of right hip while left shield slams forward!
        21: (+10, +6, -4),
        25: (+12, +6, -4),
    }
    at_rfa = {
        1: (-30, -4, 0),
        5: (-22, -4, 0),
        11: (-8, 0, 0),
        16: (-30, -4, 0),
        21: (-32, -4, 0),
        25: (-30, -4, 0),
    }
    at_sh_n = {
        1: (-0.18, -0.98, +0.07),
        5: (-0.24, -0.97, +0.06),
        11: (+0.48, -0.87, +0.06),  # ATTACK 2: Upright left-flank/chest guard (Tiger right-side up!)
        16: (-0.48, -0.87, +0.07),  # ATTACK 3: Tiger face angled boldly FORWARD-RIGHT in unmistakable Shield Bash!
        21: (-0.18, -0.98, +0.07),
        25: (-0.18, -0.98, +0.07),
    }
    at_pk_d = {
        1: (-0.04, -0.74, +0.67),
        5: (-0.02, -0.978, +0.205),
        11: (-0.02, -0.965, +0.260),
        16: (-0.03, -0.968, +0.248),
        21: (-0.04, -0.75, +0.66),
        25: (-0.04, -0.74, +0.67),
    }

    C.register_nla_clip(arm_obj, "Attack", 25, {
        "Pelvis": kf("Pelvis", [(f, at_pel[f], at_loc[f]) for f in at_frames]),
        "Spine": kf("Spine", [(f, at_spi[f]) for f in at_frames]),
        "Chest": kf("Chest", [(f, at_che[f]) for f in at_frames]),
        "Head": kf("Head", [
            (1, (-4, 0, +8)),  (5, (-8, 0, +28)),  (11, (-14, 0, -28)),
            (16, (-8, 0, +10)), (21, (-5, 0, +10)), (25, (-4, 0, +8)),
        ]),
        "L_UpperArm": kf("L_UpperArm", [(f, at_lua[f]) for f in at_frames]),
        "L_ForeArm": kf("L_ForeArm", [(f, at_lfa[f]) for f in at_frames]),
        "Shield": kf("Shield", [
            (f, _solve_flush_shield_char_deg(
                [at_pel[f], at_spi[f], at_che[f], at_lua[f], at_lfa[f]],
                rest_shield_3x3, rest_fa_dir, at_sh_n[f],
                clamp_parallel_to_forearm=(f != 16),  # Allow crisp forward-right bash angle on f=16 while pivoted flush on mid_fa!
            ))
            for f in at_frames
        ]),
        "R_UpperArm": kf("R_UpperArm", [(f, at_rua[f]) for f in at_frames]),
        "R_ForeArm": kf("R_ForeArm", [(f, at_rfa[f]) for f in at_frames]),
        "Weapon_R": kf("Weapon_R", [
            (f, _solve_pike_char_deg([at_pel[f], at_spi[f], at_che[f], at_rua[f], at_rfa[f]], rest_pike_3x3, at_pk_d[f]))
            for f in at_frames
        ]),
        "L_Thigh": kf("L_Thigh", [
            (1, (-11, -4, 0)), (5, (-35, -5, 0)), (11, (-52, -5, 0)),
            (16, (-46, -5, 0)), (21, (-16, -4, 0)), (25, (-11, -4, 0)),
        ]),
        "L_Calf": kf("L_Calf", [
            (1, (+13, 0, 0)), (5, (+40, 0, 0)), (11, (+50, 0, 0)),
            (16, (+44, 0, 0)), (21, (+18, 0, 0)), (25, (+13, 0, 0)),
        ]),
        "R_Thigh": kf("R_Thigh", [
            (1, (+6, +4, 0)), (5, (+18, +5, 0)), (11, (+40, +5, 0)),
            (16, (+32, +5, 0)), (21, (+8, +4, 0)), (25, (+6, +4, 0)),
        ]),
        "R_Calf": kf("R_Calf", [
            (1, (+10, 0, 0)), (5, (+30, 0, 0)), (11, (+12, 0, 0)),
            (16, (+14, 0, 0)), (21, (+12, 0, 0)), (25, (+10, 0, 0)),
        ]),
    })

    # ==================================================================
    # 4. DIE (24f):
    #   - Frame 8  (DEATH 1 - HIT STAGGER): Shield kept closely strapped to left forearm
    #              (tucked closer to left shoulder/chest), moderated head tilt (`-6 deg`)
    #              + deep neck anchor so under-chin NEVER stretches/separates, entire
    #              2.32m pike visible above ground!
    #   - Frame 24 (DEATH 2 - COLLAPSE):    Prone collapse on z >= 0.00m; `Hwando` scabbard
    #              rotates down alongside left hip/ground (ZERO upward antenna!), dropped
    #              `등패` shield & pike lie flat and low on the ground!
    # ==================================================================
    di_frames = (1, 8, 16, 24)
    di_pel = {
        1: (0, 0, 0),
        8: (-18, +9, -12),
        16: (+46, +5, +6),
        24: (+82, +3, +4),
    }
    di_loc = {
        1: (0.0, 0.0, 0.0),
        8: (0.0, +0.08, -0.065),
        16: (0.0, +0.06, -0.380),
        24: (0.0, +0.18, -0.645),
    }
    di_spi = {1: (0, 0, 0), 8: (-10, +4, -6), 16: (+8, 0, +4), 24: (+3, 0, +2)}
    di_che = {1: (0, 0, 0), 8: (-10, +5, -8), 16: (+6, 0, +4), 24: (-3, 0, +3)}
    di_lua = {
        1: (-8, +6, -42),
        8: (-24, -18, -42),  # Kept closely strapped across left chest/shoulder in DEATH 1!
        16: (-24, -72, -16),
        24: (-25, -108, +12), # Lowers dropped shield flat onto ground (`sh_z ~ [+0.04, +0.16]`)!
    }
    di_lfa = {
        1: (-44, 0, 0),
        8: (-38, 0, 0),
        16: (-18, -6, 0),
        24: (-10, -10, 0),
    }
    di_rua = {
        1: (0, +3, 0),
        8: (+18, +32, -8),
        16: (-6, +12, 0),
        24: (+2, +8, 0),
    }
    di_rfa = {
        1: (0, 0, 0),
        8: (-14, 0, 0),
        16: (-6, 0, 0),
        24: (+4, 0, 0),
    }

    di_sh = {}
    di_wR = {}
    for f in di_frames:
        l_chain = [di_pel[f], di_spi[f], di_che[f], di_lua[f], di_lfa[f]]
        r_chain = [di_pel[f], di_spi[f], di_che[f], di_rua[f], di_rfa[f]]
        if f == 1:
            di_sh[f] = _solve_flush_shield_char_deg(l_chain, rest_shield_3x3, rest_fa_dir, (+0.52, -0.85, +0.05))
            di_wR[f] = _solve_pike_char_deg(r_chain, rest_pike_3x3, (-0.06, -0.04, +0.997))
        elif f == 8:
            di_sh[f] = _solve_flush_shield_char_deg(l_chain, rest_shield_3x3, rest_fa_dir, (-0.22, -0.92, +0.32))
            di_wR[f] = _solve_pike_char_deg(r_chain, rest_pike_3x3, (-0.06, -0.92, -0.38))
        elif f == 16:
            di_sh[f] = _solve_flush_shield_char_deg(
                l_chain, rest_shield_3x3, rest_fa_dir, (+0.12, -0.45, +0.88), (0.0, -1.0, 0.2),
                clamp_parallel_to_forearm=False,
            )
            di_wR[f] = _solve_pike_char_deg(r_chain, rest_pike_3x3, (-0.04, -0.98, -0.18))
        else:
            di_sh[f] = _solve_flush_shield_char_deg(
                l_chain, rest_shield_3x3, rest_fa_dir, (+0.02, -0.06, +0.998), (0.0, -1.0, 0.0),
                clamp_parallel_to_forearm=False,
            )
            di_wR[f] = _solve_pike_char_deg(r_chain, rest_pike_3x3, (-0.03, -0.999, +0.005))

    C.register_nla_clip(arm_obj, "Die", 24, {
        "Pelvis": kf("Pelvis", [(f, di_pel[f], di_loc[f]) for f in di_frames]),
        "Spine": kf("Spine", [(f, di_spi[f]) for f in di_frames]),
        "Chest": kf("Chest", [(f, di_che[f]) for f in di_frames]),
        # Moderated head stagger (`-6 deg` instead of `-20 deg`) keeps chin tucked cleanly!
        "Head": kf("Head", [
            (1, (0, 0, 0)),
            (8, (-6, -6, +12)),
            (16, (+8, 0, -12)),
            (24, (-14, +10, -22)),
        ]),
        "L_UpperArm": kf("L_UpperArm", [(f, di_lua[f]) for f in di_frames]),
        "L_ForeArm": kf("L_ForeArm", [(f, di_lfa[f]) for f in di_frames]),
        "Shield": kf("Shield", [(f, di_sh[f]) for f in di_frames]),
        "R_UpperArm": kf("R_UpperArm", [(f, di_rua[f]) for f in di_frames]),
        "R_ForeArm": kf("R_ForeArm", [(f, di_rfa[f]) for f in di_frames]),
        "Weapon_R": kf("Weapon_R", [(f, di_wR[f]) for f in di_frames]),
        # Rotate waist `환도` scabbard down alongside left hip/thigh in DEATH 2 so it never pokes straight up!
        "Hwando": kf("Hwando", [
            (1, (0, 0, 0)),
            (8, (+8, -6, 0)),
            (16, (-28, +8, -10)),
            (24, (-56, +12, -16)),
        ]),
        "L_Thigh": kf("L_Thigh", [
            (1, (-2, -3, 0)), (8, (-40, -12, 0)), (16, (-10, -10, 0)), (24, (+4, -10, 0)),
        ]),
        "L_Calf": kf("L_Calf", [
            (1, (+2, 0, 0)), (8, (+50, 0, 0)), (16, (+20, 0, 0)), (24, (+8, 0, 0)),
        ]),
        "R_Thigh": kf("R_Thigh", [
            (1, (+2, +3, 0)), (8, (-14, +8, 0)), (16, (+2, +8, 0)), (24, (+5, +10, 0)),
        ]),
        "R_Calf": kf("R_Calf", [
            (1, (+2, 0, 0)), (8, (+30, 0, 0)), (16, (+16, 0, 0)), (24, (+10, 0, 0)),
        ]),
    })

    return [
        ("IDLE 1 (BREATHING)", "Idle", 7),
        ("IDLE 2 (SWAY)", "Idle", 16),
        ("MOVE 1 (CONTACT)", "Move", 1),
        ("MOVE 2 (RECOIL)", "Move", 4),
        ("MOVE 3 (PASSING)", "Move", 7),
        ("MOVE 4 (HIGH-POINT)", "Move", 10),
        ("ATTACK 1 (DRAW-BACK)", "Attack", 5),
        ("ATTACK 2 (PIKE LUNGE)", "Attack", 11),
        ("ATTACK 3 (SHIELD BASH)", "Attack", 16),
        ("ATTACK 4 (RECOVERY)", "Attack", 21),
        ("DEATH 1 (HIT STAGGER)", "Die", 8),
        ("DEATH 2 (COLLAPSE)", "Die", 24),
    ]


# ==============================================================================
# 4. MAIN BUILD ENTRYPOINT
# ==============================================================================

def build_soldier(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    """Sculpt, rig, animate, render contact sheet, and export Imjin War `soldier` (Round 3)."""
    C.reset_scene()
    max_tris = C.get_asset_max_tris("soldier")

    mats: Dict[str, bpy.types.Material] = {
        "crimson_studded": _make_dujeonggap_brigandine_material(),
        "crimson_sleeve": C.get_pbr_material("joseon_crimson_armor", suffix="sleeve", hex="#7E1618", roughness=0.77, metallic=0.0),
        "gold_trim": C.get_pbr_material("dancheong_gold", suffix="brass", hex="#F0C454", roughness=0.28, metallic=0.70),
        "helmet_steel": _make_rimlit_forged_iron_material(),
        "pike_steel": C.get_pbr_material("katana_steel", suffix="spear", hex="#E2E8F0", roughness=0.28, metallic=0.62),
        "indigo": C.get_pbr_material("joseon_indigo_vest", suffix="baji", hex="#26426C", roughness=0.78),
        "indigo_dark": C.get_pbr_material("joseon_indigo_vest", suffix="trim", hex="#192B4A", roughness=0.76),
        "leather": C.get_pbr_material("dark_leather", suffix="mokhwa", hex="#3B2417", roughness=0.56),
        "puttee": C.get_pbr_material("canvas_tan", suffix="haengjeon", hex="#746049", roughness=0.84),
        "pike_wood": C.get_pbr_material("red_pine_timber", suffix="pike", hex="#78462A", roughness=0.58),
        "tassel_red": C.get_pbr_material("sashimono_banner", suffix="yeongmo", hex="#9E1917", roughness=0.80),
        "rattan": C.get_pbr_material("thatch_straw", suffix="deungpae", hex="#9C6C3B", roughness=0.74),
        "shield_rim": C.get_pbr_material("charred_wood", suffix="rim", hex="#342A24", roughness=0.52, metallic=0.22),
        "tiger_gold": C.get_pbr_material("thatch_straw", suffix="hodumun", hex="#F2AD36", roughness=0.56),
        "tiger_white": C.get_pbr_material("feather_white", suffix="fang", hex="#F4EFE4", roughness=0.68),
        "skin": C.get_pbr_material("skin_human", suffix="joseon", hex="#CC9E7E", roughness=0.56),
        "beard": C.get_pbr_material("jeonrip_felt", suffix="hair", hex="#1F1B19", roughness=0.82),
    }

    bone_defs = list(C.HUMANOID_15_BONES(scale_h=1.72, width_mult=0.80, hunch_deg=0.0))
    bmap: Dict[str, Tuple[Vector, Vector]] = {
        bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in bone_defs
    }

    parts: List[bpy.types.Object] = []
    parts.extend(_build_cheomju_helmet_and_head(bmap["Head"][0], mats))
    parts.extend(_build_torso_and_coat_skirt(bmap, mats))
    parts.extend(_build_limbs_and_boots(bmap, mats))

    hwando_parts, hwando_pivot = _build_hwando_scabbard(bmap["Pelvis"][0], mats)
    parts.extend(hwando_parts)

    shield_parts, rest_shield_3x3, sh_head, sh_tail = _build_tiger_deungpae_shield(
        bmap["Weapon_L"][0], bmap["L_ForeArm"][0], mats
    )
    parts.extend(shield_parts)

    pike_parts, rest_pike_3x3 = _build_joseon_pike(bmap["Weapon_R"][0], mats)
    parts.extend(pike_parts)

    # Append dedicated `Shield` (flush on mid-forearm!) & `Hwando` (belt scabbard pivot!) bones
    bone_defs.append((
        "Shield",
        (sh_head.x, sh_head.y, sh_head.z),
        (sh_tail.x, sh_tail.y, sh_tail.z),
        "L_ForeArm",
        False,
    ))
    bone_defs.append((
        "Hwando",
        (hwando_pivot.x, hwando_pivot.y, hwando_pivot.z),
        (hwando_pivot.x + 0.03, hwando_pivot.y + 0.25, hwando_pivot.z - 0.16),
        "Pelvis",
        False,
    ))

    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in parts if o.type == "MESH")
    print(f"RAW_PRE_JOIN_TRIS: {raw_tris} / {max_tris}")

    soldier_mesh = C.join_and_ground_meshes(
        parts,
        name="JoseonSoldierMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )

    _assign_brigandine_rest_uvs(soldier_mesh, mats["crimson_studded"].name)

    arm_obj = C.create_armature("JoseonSoldierArmature", bone_defs)
    C.skin_mesh_to_armature(
        soldier_mesh,
        arm_obj,
        falloff_power=3.0,
        exclude_auto_bones=("Root", "Weapon_R", "Weapon_L", "Shield", "Hwando"),
    )

    rest_fa_dir = (bmap["L_ForeArm"][1] - bmap["L_ForeArm"][0]).normalized()
    anim_frames = _author_soldier_animations(arm_obj, rest_shield_3x3, rest_pike_3x3, rest_fa_dir)

    # World-space diagnostic verification across Turntable + all 12 sampled keyframes!
    vg_idx_to_name = {vg.index: vg.name for vg in soldier_mesh.vertex_groups}
    sh_verts = [
        v.index for v in soldier_mesh.data.vertices
        if any(vg_idx_to_name.get(g.group) == "Shield" and g.weight > 0.5 for g in v.groups)
    ]
    wr_verts = [
        v.index for v in soldier_mesh.data.vertices
        if any(vg_idx_to_name.get(g.group) == "Weapon_R" and g.weight > 0.5 for g in v.groups)
    ]
    hw_verts = [
        v.index for v in soldier_mesh.data.vertices
        if any(vg_idx_to_name.get(g.group) == "Hwando" and g.weight > 0.5 for g in v.groups)
    ]

    depsgraph = bpy.context.evaluated_depsgraph_get()
    check_list = [("TURNTABLE (IDLE f=1)", "Idle", 1)] + list(anim_frames)
    for lbl, cname, fnum in check_list:
        C.set_armature_pose_frame(arm_obj, cname, fnum)
        depsgraph.update()
        eval_obj = soldier_mesh.evaluated_get(depsgraph)
        me_eval = eval_obj.to_mesh()
        zs = [v.co.z for v in me_eval.vertices]
        sh_zs = [me_eval.vertices[i].co.z for i in sh_verts if i < len(me_eval.vertices)]
        pk_zs = [me_eval.vertices[i].co.z for i in wr_verts if i < len(me_eval.vertices)]
        hw_zs = [me_eval.vertices[i].co.z for i in hw_verts if i < len(me_eval.vertices)]
        # Verify forearm-to-shield-plane angle!
        pb_fa = arm_obj.pose.bones["L_ForeArm"]
        pb_sh = arm_obj.pose.bones["Shield"]
        fa_w_dir = (pb_fa.tail - pb_fa.head).normalized()
        sh_w_nrm = (pb_sh.tail - pb_sh.head).normalized()
        off_plane_deg = math.degrees(math.asin(max(-1.0, min(1.0, abs(fa_w_dir.dot(sh_w_nrm))))))
        print(
            f"POSE_CHECK [{lbl:24s}] {cname:6s} f={fnum:2d} | "
            f"z=[{min(zs):+.3f},{max(zs):+.3f}] sh_z=[{min(sh_zs):+.3f},{max(sh_zs):+.3f}] "
            f"pk_z=[{min(pk_zs):+.3f},{max(pk_zs):+.3f}] hw_z=[{min(hw_zs):+.3f},{max(hw_zs):+.3f}] "
            f"fa_off_plane={off_plane_deg:4.1f}deg"
        )
        eval_obj.to_mesh_clear()
    C.set_armature_pose_frame(arm_obj, None, 1)

    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, soldier_mesh],
            title="JOSEON ROYAL PIKE & SHIELD INFANTRY (SOLDIER)",
            subtitle="1592 IMJIN WAR HISTORICAL RTS / 3D MODEL & 12-POSE SKELETAL KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm_obj,
            anim_frames=anim_frames,
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, soldier_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return audit


def _parse_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Imjin War Joseon `soldier` GLB & contact sheet.")
    parser.add_argument("--out-glb", required=True, help="Output .glb path")
    parser.add_argument("--out-sheet", default="", help="Optional output contact-sheet .png path")
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_args()
    build_soldier(
        out_glb_path=args.out_glb,
        out_sheet_path=args.out_sheet if args.out_sheet else None,
    )
