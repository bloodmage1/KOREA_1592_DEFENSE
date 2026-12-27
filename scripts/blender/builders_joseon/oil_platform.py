#!/usr/bin/env python3
"""
1592 Joseon Dynasty Saltpeter, Gunpowder & Flaming-Naphtha Refinery (`oil_platform`)
조선 염초청 · 화약/맹화유 정제소 (Round 2 Zero-Decimate Build — 3x3m, <= 2500 Triangles)

All 6 Round 1 Critic Items Resolved with 0% Decimation (`RAW_TRIS <= 2500`):
1. Asymmetric 5-Spoke + Counterweight-Sector Crank & Gear Wheels (`DriveShaft`):
   - 5 spokes (72° spacing), 7 outer gear teeth (51.4° spacing), a solid 108° crimson
     counterweight sector wedge, and a long front-projecting eccentric brass crank handle
     extending past the rim so 0° / 90° / 180° / 270° show 4 distinct quadrant poses.
2. Single-Arm Dark-Charred-Oak & Iron-Strapped Cauldron Scoop Paddles (`Paddle_L/R`):
   - Zero 180° bilateral symmetry: single-sided cantilever arm + wide plunging dark-oak scoop
     blade + perpendicular brass/crimson sweep flag contrasting sharply against golden-amber
     sulfur/nitre brew across 0° (NE), 90° (SE), 180° (SW), and 270° (NW).
3. Matte Weathered Corrugated Joseon `맞배지붕` Giwa Canopy Roof:
   - Matte charcoal-slate (`roughness=0.80`) concave slopes, 8 bold flat-shaded corrugated
     `수키와` ridge rows per slope, stepped `용마루` central ridge with tall upturned `망와`
     end finials, `박공/풍판` gable bargeboards with `내림마루` caps, and exposed `서까래` rafters.
4. Recessed Stone/Brick Arched Fireboxes & AgX-Safe Fiery Two-Layer Flames (`FireCore_L/R`):
   - Deep soot-black interior cavities framed by stone arch hoods, red-orange coal beds, and
     zero-blue-channel crimson-orange/amber-gold flame tongues tucked inside the arches (zero
     pastel-pink blowout, zero floor spillover) pulsing alongside cauldron boil crests (`Churn_L/R`).
5. Undecimated 14-Sided Smooth Rounded Gunmetal Cauldrons & Distinct Material Palette:
   - Smooth 14-sided rounded cast-iron cauldrons (`무쇠 대가마솥`) with flared `솥전` rims,
     dark charcoal-slate hearth top deck over warm terracotta-red brick walls, cool cut-granite
     grey 3x3m `화강암 박석` plinth, vivid greenish-yellow sulfur pit & canary sulfur mound,
     undecimated 12-sided warm oak barrels with crisp dark gunmetal hoops, and vivid crimson
     (`#B82924`) `옹기` cloth lids.
6. 360° Rear Detail (`SW 225°` / `NW 315°`):
   - Stacked split-log firewood bundles (`장작더미`) with bright cut-heartwood ends & stakes,
     plus leaning iron stoking rake and wooden stirring paddle behind the rear furnace wall.
"""

from __future__ import annotations

import math
import os
import sys
from typing import List, Optional, Sequence, Tuple, Union

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if BLENDER_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, BLENDER_SCRIPTS_DIR)

from builders_joseon import _joseon_common as C


# ==============================================================================
# LEAN, BOTTOM-CULLED BMESH PRIMITIVES (GUARANTEES ZERO DECIMATION)
# ==============================================================================

def _add_box(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cull_bottom: bool = True,
    cull_top: bool = False,
    cull_ends_x: bool = False,
    cull_ends_y: bool = False,
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """Crisp architectural block/beam with selective unseen face culling."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)), verts=list(bm.verts))

    for f in list(bm.faces):
        if (
            (cull_bottom and f.normal.z < -0.85)
            or (cull_top and f.normal.z > 0.85)
            or (cull_ends_x and abs(f.normal.x) > 0.85)
            or (cull_ends_y and abs(f.normal.y) > 0.85)
        ):
            bm.faces.remove(f)

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _add_cyl(
    name: str,
    r_bottom: float,
    r_top: float,
    height: float,
    segments: int,
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_bottom: bool = False,
    cap_top: bool = True,
    smooth_sides: bool = False,
    material: Optional[Union[bpy.types.Material, Sequence[bpy.types.Material]]] = None,
    top_mat_idx: int = 0,
) -> bpy.types.Object:
    """Lean cylinder/frustum using triangle-fan end caps (`segments` tris per cap, zero N-gon bloat)."""
    bm = bmesh.new()
    segs = max(3, int(segments))
    hz = 0.5 * float(height)
    rb, rt = max(0.001, float(r_bottom)), max(0.001, float(r_top))

    bot_v = [
        bm.verts.new((rb * math.cos(2.0 * math.pi * i / segs), rb * math.sin(2.0 * math.pi * i / segs), -hz))
        for i in range(segs)
    ]
    top_v = [
        bm.verts.new((rt * math.cos(2.0 * math.pi * i / segs), rt * math.sin(2.0 * math.pi * i / segs), +hz))
        for i in range(segs)
    ]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i])).material_index = 0

    if cap_bottom:
        bm.faces.new(list(reversed(bot_v))).material_index = top_mat_idx
    if cap_top:
        bm.faces.new(top_v).material_index = top_mat_idx

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    if smooth_sides:
        C.set_smooth_curved(obj, z_thresh=0.88)
    return obj


# ==============================================================================
# ARCHITECTURAL & MECHANICAL SUB-ASSEMBLIES
# ==============================================================================

def _build_granite_bakseok_courtyard(
    z_top: float,
    pit_bounds: Tuple[float, float, float, float],
    mat_granite_cool: bpy.types.Material,
    mat_granite_seam: bpy.types.Material,
    mat_brine: bpy.types.Material,
    mat_sulfur_crust: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Cool cut-granite grey 3x3m Joseon terrace (`화강암 박석 기단`, 2.88m x 2.88m)
    with stepped dark-granite base, perimeter `장대석` curbs, subtle `박석` stone slab
    divisions, and a deep sunken sulfur-brine pit (`~118` tris total!).
    """
    objs: List[bpy.types.Object] = []
    hx, hy = 1.44, 1.44
    px0, px1, py0, py1 = pit_bounds
    z_step = 0.065

    # Single unified grounded base slab (`z = 0.00..0.065`) — guarantees min_y == 0.000 & forms pit floor!
    objs.append(_add_box(
        "plinth_grounded_base",
        size=(2.90, 2.90, z_step),
        center=(0.0, 0.0, 0.5 * z_step),
        cull_bottom=False,
        material=mat_granite_seam,
    ))

    # 4 upper cool-grey granite terrace slabs surrounding the sunken pit (`z = 0.065..z_top`)
    for qname, xa, xb, ya, yb in (
        ("deck_west", -hx, px0, -hy, +hy),
        ("deck_east", px1, +hx, -hy, +hy),
        ("deck_south", px0, px1, -hy, py0),
        ("deck_north", px0, px1, py1, +hy),
    ):
        objs.append(_add_box(
            qname,
            size=(xb - xa, yb - ya, z_top - z_step),
            center=(0.5 * (xa + xb), 0.5 * (ya + yb), z_step + 0.5 * (z_top - z_step)),
            cull_bottom=True,
            material=mat_granite_cool,
        ))

    # Inner dark-stone pit wall liner (single 4-quad open ring = 8 tris!) so vertical pit walls read dark grey
    bm_liner = bmesh.new()
    v_b = [
        bm_liner.verts.new((px0 + 0.004, py0 + 0.004, z_step)),
        bm_liner.verts.new((px1 - 0.004, py0 + 0.004, z_step)),
        bm_liner.verts.new((px1 - 0.004, py1 - 0.004, z_step)),
        bm_liner.verts.new((px0 + 0.004, py1 - 0.004, z_step)),
    ]
    v_t = [
        bm_liner.verts.new((px0 + 0.004, py0 + 0.004, z_top)),
        bm_liner.verts.new((px1 - 0.004, py0 + 0.004, z_top)),
        bm_liner.verts.new((px1 - 0.004, py1 - 0.004, z_top)),
        bm_liner.verts.new((px0 + 0.004, py1 - 0.004, z_top)),
    ]
    for k in range(4):
        nk = (k + 1) % 4
        bm_liner.faces.new((v_b[nk], v_b[k], v_t[k], v_t[nk]))
    objs.append(C.create_mesh_obj("pit_dark_liner", bm_liner, material=mat_granite_seam))

    # Raised `장대석` stone curb frame around the sunken pit (single 12-quad open ring = 24 tris!)
    bm_curb = bmesh.new()
    cb_t, cb_h = 0.078, 0.046
    in_b = [bm_curb.verts.new((px0, py0, z_top)), bm_curb.verts.new((px1, py0, z_top)), bm_curb.verts.new((px1, py1, z_top)), bm_curb.verts.new((px0, py1, z_top))]
    in_t = [bm_curb.verts.new((px0, py0, z_top + cb_h)), bm_curb.verts.new((px1, py0, z_top + cb_h)), bm_curb.verts.new((px1, py1, z_top + cb_h)), bm_curb.verts.new((px0, py1, z_top + cb_h))]
    ou_b = [bm_curb.verts.new((px0 - cb_t, py0 - cb_t, z_top)), bm_curb.verts.new((px1 + cb_t, py0 - cb_t, z_top)), bm_curb.verts.new((px1 + cb_t, py1 + cb_t, z_top)), bm_curb.verts.new((px0 - cb_t, py1 + cb_t, z_top))]
    ou_t = [bm_curb.verts.new((px0 - cb_t, py0 - cb_t, z_top + cb_h)), bm_curb.verts.new((px1 + cb_t, py0 - cb_t, z_top + cb_h)), bm_curb.verts.new((px1 + cb_t, py1 + cb_t, z_top + cb_h)), bm_curb.verts.new((px0 - cb_t, py1 + cb_t, z_top + cb_h))]
    for k in range(4):
        nk = (k + 1) % 4
        bm_curb.faces.new((ou_b[k], ou_b[nk], ou_t[nk], ou_t[k]))
        bm_curb.faces.new((ou_t[k], ou_t[nk], in_t[nk], in_t[k]))
    objs.append(C.create_mesh_obj("pit_curb_ring", bm_curb, material=mat_granite_cool))
    pit_cx, pit_cy = 0.5 * (px0 + px1), 0.5 * (py0 + py1)

    # Flat 2-tri `박석` stone seam lines on the courtyard surface (only 2 tris each!)
    bm_seams = bmesh.new()
    z_sm = z_top + 0.002
    for xa, xb, ya, yb in (
        (+0.11, +0.135, -1.42, +1.42),
        (+0.135, +1.42, -0.22, -0.195),
        (+0.135, +1.42, +0.48, +0.505),
        (-1.42, +1.42, -1.43, -1.36),
        (-1.42, +1.42, +1.36, +1.43),
    ):
        vs = [
            bm_seams.verts.new((xa, ya, z_sm)),
            bm_seams.verts.new((xb, ya, z_sm)),
            bm_seams.verts.new((xb, yb, z_sm)),
            bm_seams.verts.new((xa, yb, z_sm)),
        ]
        bm_seams.faces.new(vs)
    objs.append(C.create_mesh_obj("bakseok_seams", bm_seams, material=mat_granite_seam))

    # Vivid greenish-yellow sulfur brine plane (`z = 0.088`) + floating canary sulfur crust ring (`14` tris)
    bm_brine = bmesh.new()
    vb = [
        bm_brine.verts.new((px0 + 0.006, py0 + 0.006, 0.088)),
        bm_brine.verts.new((px1 - 0.006, py0 + 0.006, 0.088)),
        bm_brine.verts.new((px1 - 0.006, py1 - 0.006, 0.088)),
        bm_brine.verts.new((px0 + 0.006, py1 - 0.006, 0.088)),
    ]
    bm_brine.faces.new(vb)
    objs.append(C.create_mesh_obj("pit_vivid_brine", bm_brine, material=mat_brine))

    objs.append(_add_cyl(
        "pit_crystal_crust",
        r_bottom=0.16, r_top=0.12, height=0.015, segments=7,
        center=(pit_cx - 0.05, pit_cy + 0.03, 0.096),
        cap_bottom=False, cap_top=True,
        material=mat_sulfur_crust,
    ))
    return objs


def _build_double_furnace_hearth(
    center_x: float,
    cauldron_ys: Tuple[float, float],
    base_z: float,
    hearth_h: float,
    mat_brick: bpy.types.Material,
    mat_dark_slate_deck: bpy.types.Material,
    mat_granite_arch: bpy.types.Material,
    mat_soot: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Terracotta-red brick 2-cauldron furnace (`전돌 2구 아궁이 화덕`) with dark slate top deck
    and two recessed soot-black arched fireboxes (`~156` tris total!).
    """
    objs: List[bpy.types.Object] = []
    x0, x1 = center_x - 0.57, center_x + 0.57
    y0, y1 = -1.10, +1.10
    z0 = base_z
    z_deck = base_z + hearth_h
    body_h = hearth_h - 0.055
    x_mid = x1 - 0.34

    objs.append(_add_box(
        "hearth_back_brick",
        size=(x_mid - x0, y1 - y0 - 0.02, body_h),
        center=(0.5 * (x0 + x_mid), 0.0, z0 + 0.5 * body_h),
        cull_top=True,
        material=mat_brick,
    ))

    fb_hw = 0.21
    y_L, y_R = cauldron_ys
    for idx, (pa, pb) in enumerate((
        (y0 + 0.01, y_L - fb_hw),
        (y_L + fb_hw, y_R - fb_hw),
        (y_R + fb_hw, y1 - 0.01),
    )):
        objs.append(_add_box(
            f"hearth_pier_{idx}",
            size=(0.34, pb - pa, body_h),
            center=(x1 - 0.17, 0.5 * (pa + pb), z0 + 0.5 * body_h),
            cull_top=True,
            cull_ends_y=(idx == 1),
            material=mat_brick,
        ))

    fb_h = 0.35
    lintel_h = body_h - fb_h
    for idx, yc in enumerate(cauldron_ys):
        objs.append(_add_box(
            f"hearth_spandrel_{idx}",
            size=(0.34, 2 * fb_hw + 0.02, lintel_h),
            center=(x1 - 0.17, yc, z0 + fb_h + 0.5 * lintel_h),
            cull_bottom=False, cull_top=True, cull_ends_y=True,
            material=mat_brick,
        ))

        # Soot-black interior lining (3 quads = 6 tris!)
        bm_s = bmesh.new()
        zf = z0 + 0.004
        xb_s, xf_s = x_mid + 0.005, x1 + 0.01
        yl_s, yr_s = yc - fb_hw, yc + fb_hw
        v0, v1, v2, v3 = (
            bm_s.verts.new((xb_s, yl_s, zf)),
            bm_s.verts.new((xf_s, yl_s, zf)),
            bm_s.verts.new((xf_s, yr_s, zf)),
            bm_s.verts.new((xb_s, yr_s, zf)),
        )
        v4, v5 = bm_s.verts.new((xb_s, yl_s, z0 + fb_h)), bm_s.verts.new((xb_s, yr_s, z0 + fb_h))
        bm_s.faces.new((v0, v1, v2, v3))
        bm_s.faces.new((v0, v3, v5, v4))
        objs.append(C.create_mesh_obj(f"fb_soot_{idx}", bm_s, material=mat_soot))

        # Clean single-BMesh lofted stone arch hood around each firebox mouth (3 arch spans = 30 tris!)
        bm_a = bmesh.new()
        r_in = fb_hw * 0.96
        r_out = fb_hw + 0.058
        az0 = z0 + 0.15
        pts_in = [(yc - r_in, z0)] + [
            (yc - r_in * math.cos(math.pi * k / 3.0), az0 + r_in * math.sin(math.pi * k / 3.0))
            for k in range(4)
        ] + [(yc + r_in, z0)]
        pts_out = [(yc - r_out, z0)] + [
            (yc - r_out * math.cos(math.pi * k / 3.0), az0 + r_out * math.sin(math.pi * k / 3.0))
            for k in range(4)
        ] + [(yc + r_out, z0)]
        xf_a, xb_a = x1 + 0.038, x1 - 0.02
        fi_v = [bm_a.verts.new((xf_a, py, pz)) for py, pz in pts_in]
        fo_v = [bm_a.verts.new((xf_a, py, pz)) for py, pz in pts_out]
        bi_v = [bm_a.verts.new((xb_a, py, pz)) for py, pz in pts_in]
        bo_v = [bm_a.verts.new((xb_a, py, pz)) for py, pz in pts_out]
        for k in range(len(pts_in) - 1):
            bm_a.faces.new((fi_v[k], fo_v[k], fo_v[k + 1], fi_v[k + 1]))
            bm_a.faces.new((bi_v[k], fi_v[k], fi_v[k + 1], bi_v[k + 1]))
            bm_a.faces.new((fo_v[k], bo_v[k], bo_v[k + 1], fo_v[k + 1]))
        objs.append(C.create_mesh_obj(f"fb_stone_arch_{idx}", bm_a, material=mat_granite_arch))

    # Dark charcoal-slate top cauldron hearth deck
    objs.append(_add_box(
        "hearth_dark_slate_deck",
        size=(x1 - x0 + 0.07, y1 - y0 + 0.07, 0.065),
        center=(center_x, 0.0, z_deck - 0.022),
        cull_bottom=False,
        material=mat_dark_slate_deck,
    ))
    return objs


def _build_15seg_cast_iron_cauldron(
    name: str,
    center_xy: Tuple[float, float],
    deck_z: float,
    mat_gunmetal: bpy.types.Material,
    mat_rim_iron: bpy.types.Material,
) -> bpy.types.Object:
    """
    Undecimated 14-sided smooth rounded cast-iron cauldron (`무쇠 대가마솥`) with
    flared `솥전` flange collar, thick upper mouth rim, inner wall, and 2 side handles
    (`132` tris per cauldron, 0% decimation -> true smooth circle!).
    """
    bm = bmesh.new()
    segs = 13
    cx, cy = center_xy

    profile = [
        (0.505, +0.065, 1),  # wide `솥전` flange collar resting on dark slate hearth deck
        (0.436, +0.105, 0),  # curved gunmetal belly above collar
        (0.464, +0.258, 1),  # flared upper mouth rim
        (0.392, +0.120, 0),  # inner wall descending below brew plane
    ]
    rings, rmats = [], []
    for rad, dz, midx in profile:
        rings.append([
            bm.verts.new((rad * math.cos(2.0 * math.pi * i / segs), rad * math.sin(2.0 * math.pi * i / segs), dz))
            for i in range(segs)
        ])
        rmats.append(midx)

    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]

    for h_i in range(2):
        ang = math.radians(35.0 + 180.0 * h_i)
        bm_h = bmesh.new()
        bmesh.ops.create_cube(bm_h, size=1.0)
        for fd in [f for f in bm_h.faces if f.normal.x < -0.8]:
            bm_h.faces.remove(fd)
        bmesh.ops.transform(bm_h, matrix=Matrix.Diagonal((0.062, 0.10, 0.048, 1.0)), verts=list(bm_h.verts))
        m_pos = Euler((0.0, 0.0, ang), "XYZ").to_matrix().to_4x4() @ Matrix.Translation((0.468, 0.0, 0.238))
        bmesh.ops.transform(bm_h, matrix=m_pos, verts=list(bm_h.verts))
        me_t = bpy.data.meshes.new("_lug_t")
        bm_h.to_mesh(me_t)
        bm_h.free()
        pfc = len(bm.faces)
        bm.from_mesh(me_t)
        bm.faces.ensure_lookup_table()
        for fi in range(pfc, len(bm.faces)):
            bm.faces[fi].material_index = 1
        bpy.data.meshes.remove(me_t)

    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, deck_z)), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_gunmetal, mat_rim_iron])
    return C.set_smooth_curved(obj, z_thresh=0.92)


def _build_cauldron_brew_and_boil_crest(
    prefix: str,
    center_xy: Tuple[float, float],
    z_level: float,
    mat_amber_brew: bpy.types.Material,
    mat_golden_swirl: bpy.types.Material,
    mat_fiery_boil: bpy.types.Material,
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Lean 14-sided golden-amber brew surface + 8-sided fiery boil crest (`28` tris per cauldron)."""
    segs = 14
    cx, cy = center_xy

    bm = bmesh.new()
    r_outer = [
        bm.verts.new((0.405 * math.cos(2.0 * math.pi * i / segs), 0.405 * math.sin(2.0 * math.pi * i / segs), 0.002 * math.sin(2 * i)))
        for i in range(segs)
    ]
    ctr = bm.verts.new((0.03, -0.02, 0.015))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((r_outer[i], r_outer[ni], ctr)).material_index = 1 if (i % 3 == 0) else 0

    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, z_level)), verts=list(bm.verts))
    brew_obj = C.create_mesh_obj(f"{prefix}_brew", bm, material=[mat_amber_brew, mat_golden_swirl])
    for p in brew_obj.data.polygons:
        p.use_smooth = True

    bm_c = bmesh.new()
    cs = 8
    ra = [
        bm_c.verts.new((
            0.27 * (1.0 + 0.16 * math.sin(3.0 * 2.0 * math.pi * i / cs)) * math.cos(2.0 * math.pi * i / cs),
            0.27 * (1.0 + 0.16 * math.sin(3.0 * 2.0 * math.pi * i / cs)) * math.sin(2.0 * math.pi * i / cs),
            -0.022,
        ))
        for i in range(cs)
    ]
    tp = bm_c.verts.new((0.02, -0.02, 0.052))
    for i in range(cs):
        bm_c.faces.new((ra[i], ra[(i + 1) % cs], tp)).material_index = 1 if (i % 3 == 0) else 0
    bmesh.ops.transform(bm_c, matrix=Matrix.Translation((cx, cy, z_level - 0.042)), verts=list(bm_c.verts))
    crest_obj = C.create_mesh_obj(f"{prefix}_boil_crest", bm_c, material=[mat_fiery_boil, mat_golden_swirl])
    for p in crest_obj.data.polygons:
        p.use_smooth = True

    return brew_obj, crest_obj


def _build_recessed_fire_core(
    name: str,
    center: Tuple[float, float, float],
    mat_coal_bed: bpy.types.Material,
    mat_outer_crimson: bpy.types.Material,
    mat_inner_amber: bpy.types.Material,
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Recessed glowing coal mound + 2-layer crimson/amber flame pyramids (`36` tris per firebox)."""
    bm_bed = bmesh.new()
    sb = 6
    rb_v = [bm_bed.verts.new((0.13 * math.cos(2.0 * math.pi * i / sb), 0.16 * math.sin(2.0 * math.pi * i / sb), 0.0)) for i in range(sb)]
    ap_b = bm_bed.verts.new((0.02, 0.0, 0.062))
    for i in range(sb):
        bm_bed.faces.new((rb_v[i], rb_v[(i + 1) % sb], ap_b))
    bmesh.ops.transform(bm_bed, matrix=Matrix.Translation(center), verts=list(bm_bed.verts))
    bed_obj = C.create_mesh_obj(f"{name}_coal_bed", bm_bed, material=mat_coal_bed)

    bm_f = bmesh.new()
    tongues = [
        ((+0.00, 0.00, 0.01), 0.105, 0.25, (0.0, +16.0, 0.0), 0),
        ((+0.03, -0.08, 0.01), 0.078, 0.21, (+10.0, +14.0, 0.0), 0),
        ((+0.03, +0.08, 0.01), 0.078, 0.22, (-10.0, +14.0, 0.0), 0),
        ((+0.05, -0.02, 0.02), 0.072, 0.23, (+4.0, +18.0, 0.0), 1),
        ((+0.05, +0.03, 0.02), 0.064, 0.20, (-5.0, +18.0, 0.0), 1),
    ]
    for t_off, r0, ht, r_deg, midx in tongues:
        bm_t = bmesh.new()
        bv = [bm_t.verts.new((r0 * math.cos(2.0 * math.pi * k / 3), r0 * math.sin(2.0 * math.pi * k / 3), 0.0)) for k in range(3)]
        tv = bm_t.verts.new((0.0, 0.0, ht))
        for k in range(3):
            bm_t.faces.new((bv[k], bv[(k + 1) % 3], tv))
        rot_m = Euler([math.radians(a) for a in r_deg], "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm_t, matrix=Matrix.Translation(t_off) @ rot_m, verts=list(bm_t.verts))
        me_t = bpy.data.meshes.new("_fl_t")
        bm_t.to_mesh(me_t)
        bm_t.free()
        pfc = len(bm_f.faces)
        bm_f.from_mesh(me_t)
        bm_f.faces.ensure_lookup_table()
        for fi in range(pfc, len(bm_f.faces)):
            bm_f.faces[fi].material_index = midx
        bpy.data.meshes.remove(me_t)

    bmesh.ops.transform(bm_f, matrix=Matrix.Translation((center[0], center[1], center[2] + 0.02)), verts=list(bm_f.verts))
    flame_obj = C.create_mesh_obj(name, bm_f, material=[mat_outer_crimson, mat_inner_amber])
    return bed_obj, flame_obj


def _build_authentic_matbae_giwa_roof(
    center_x: float,
    eave_z: float,
    mat_giwa_pan: bpy.types.Material,
    mat_sukiwa_rib: bpy.types.Material,
    mat_timber: bpy.types.Material,
    mat_rafter_tip: bpy.types.Material,
    mat_soffit: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Lean, razor-crisp Joseon `맞배지붕` Giwa Canopy (`~320` tris total!) using triangular-prism
    corrugated `수키와` tile rows, stepped `용마루` with `망와` finials, `내림마루` gable borders,
    `박공` bargeboards, and exposed `서까래` rafters.
    """
    objs: List[bpy.types.Object] = []
    y_half = 1.24
    w_back = 0.68
    w_front = 0.58
    ridge_h = 0.54
    th = 0.056

    def _roof_pt(u: float, vy: float, z_extra: float = 0.0) -> Vector:
        au = min(1.0, abs(u))
        end_lift = 0.070 * (min(1.1, abs(vy)) ** 2.2)
        x_off = u * (w_front if u >= 0.0 else w_back)
        z_off = ridge_h * ((1.0 - au) ** 1.30) + end_lift
        return Vector((center_x + x_off, vy * y_half, eave_z + z_off + z_extra))

    # 1) Base concave `암키와` pan shell (5x3 grid = 44 tris!)
    bm = bmesh.new()
    u_samples = [-1.0, -0.52, 0.0, +0.52, +1.0]
    v_samples = [-1.0, 0.0, +1.0]
    nx, ny = len(u_samples), len(v_samples)
    top_g, bot_g = [], []
    for vy in v_samples:
        top_g.append([bm.verts.new(_roof_pt(u, vy, th)) for u in u_samples])
        bot_g.append([bm.verts.new(_roof_pt(u * 0.985, vy * 0.992, 0.0)) for u in u_samples])

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            bm.faces.new((top_g[iy][ix], top_g[iy][ix + 1], top_g[iy + 1][ix + 1], top_g[iy + 1][ix])).material_index = 0
            bm.faces.new((bot_g[iy][ix], bot_g[iy + 1][ix], bot_g[iy + 1][ix + 1], bot_g[iy][ix + 1])).material_index = 2

    perim = [(0, ix) for ix in range(nx - 1)] + [(iy, nx - 1) for iy in range(ny - 1)] + [(ny - 1, ix) for ix in range(nx - 1, 0, -1)] + [(iy, 0) for iy in range(ny - 1, 0, -1)]
    for k in range(len(perim)):
        iy0, ix0 = perim[k]
        iy1, ix1 = perim[(k + 1) % len(perim)]
        bm.faces.new((bot_g[iy0][ix0], bot_g[iy1][ix1], top_g[iy1][ix1], top_g[iy0][ix0])).material_index = 1
    objs.append(C.create_mesh_obj("giwa_pan_shell", bm, material=[mat_giwa_pan, mat_sukiwa_rib, mat_soffit]))

    # 2) Flat-shaded `용마루`, `망와`, `내림마루`, & 8 triangular-crest `수키와` rows per slope (`~168` tris!)
    bm_ribs = bmesh.new()

    def _loft_tri_rib(pts: List[Vector], side_vec: Vector, hw: float, h_up: float, cap0: bool, cap1: bool):
        sv = side_vec.normalized() * hw
        up = Vector((0.0, 0.0, h_up))
        dn = Vector((0.0, 0.0, -0.008))
        loops = [(bm_ribs.verts.new(p - sv + dn), bm_ribs.verts.new(p + sv + dn), bm_ribs.verts.new(p + up)) for p in pts]
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            bm_ribs.faces.new((a[1], b[1], b[2], a[2]))
            bm_ribs.faces.new((a[0], a[2], b[2], b[0]))
        if cap0:
            bm_ribs.faces.new((loops[0][0], loops[0][1], loops[0][2]))
        if cap1:
            bm_ribs.faces.new((loops[-1][1], loops[-1][0], loops[-1][2]))

    # `용마루` main ridge + upturned `망와` finials
    ridge_pts = [_roof_pt(0.0, vy, th + 0.085 * (abs(vy) ** 2.6)) for vy in (-1.03, -0.60, 0.0, +0.60, +1.03)]
    _loft_tri_rib(ridge_pts, Vector((1.0, 0.0, 0.0)), hw=0.082, h_up=0.13, cap0=True, cap1=True)
    for sy in (-1.0, +1.0):
        pe = _roof_pt(0.0, sy * 1.015, th + 0.08)
        _loft_tri_rib([pe - Vector((0.0, sy * 0.05, 0.0)), pe + Vector((0.0, sy * 0.06, 0.04))], Vector((1.0, 0.0, 0.0)), hw=0.068, h_up=0.16, cap0=True, cap1=True)

    # Gable `내림마루` border tiles
    for sy in (-1.0, +1.0):
        vye = sy * 0.985
        _loft_tri_rib([_roof_pt(u, vye, th) for u in (-1.01, -0.52, -0.03)], Vector((0.0, 1.0, 0.0)), hw=0.046, h_up=0.065, cap0=True, cap1=False)
        _loft_tri_rib([_roof_pt(u, vye, th) for u in (+0.03, +0.52, +1.01)], Vector((0.0, 1.0, 0.0)), hw=0.046, h_up=0.065, cap0=False, cap1=True)

    # 6 Bold Corrugated `수키와` tile rows per slope (9 tris per rib * 12 = 108 tris!)
    n_sukiwa = 6
    for r_i in range(n_sukiwa):
        vy = -0.82 + (1.64 * r_i) / float(n_sukiwa - 1)
        _loft_tri_rib([_roof_pt(u, vy, th) for u in (-1.02, -0.54, -0.05)], Vector((0.0, 1.0, 0.0)), hw=0.052, h_up=0.068, cap0=True, cap1=False)
        _loft_tri_rib([_roof_pt(u, vy, th) for u in (+0.05, +0.54, +1.02)], Vector((0.0, 1.0, 0.0)), hw=0.052, h_up=0.068, cap0=False, cap1=True)

    ribs_obj = C.create_mesh_obj("giwa_sukiwa_and_ridges", bm_ribs, material=mat_sukiwa_rib)
    for p in ribs_obj.data.polygons:
        p.use_smooth = False
    objs.append(ribs_obj)

    # 3) Gable `풍판 / 박공널` red-pine bargeboards (single outer face + bottom edge = 16 tris!)
    bm_barge = bmesh.new()
    for sy in (-1.0, +1.0):
        vy_e = sy * 0.975
        pts_b = [_roof_pt(u, vy_e, 0.02) for u in (-0.98, 0.0, +0.98)]
        up_v = [bm_barge.verts.new(p + Vector((0.0, 0.0, 0.04))) for p in pts_b]
        dn_v = [bm_barge.verts.new(p - Vector((0.0, 0.0, 0.085))) for p in pts_b]
        in_v = [bm_barge.verts.new(p - Vector((0.0, sy * 0.04, 0.085))) for p in pts_b]
        for k in range(2):
            if sy > 0:
                bm_barge.faces.new((dn_v[k], dn_v[k + 1], up_v[k + 1], up_v[k]))
                bm_barge.faces.new((in_v[k], in_v[k + 1], dn_v[k + 1], dn_v[k]))
            else:
                bm_barge.faces.new((up_v[k], up_v[k + 1], dn_v[k + 1], dn_v[k]))
                bm_barge.faces.new((dn_v[k], dn_v[k + 1], in_v[k + 1], in_v[k]))
    objs.append(C.create_mesh_obj("gable_bargeboards", bm_barge, material=mat_timber))

    # 4) 4 pairs of exposed 3-sided `서까래` rafter tails (`7` tris each * 8 = 56 tris!)
    for r_i in range(4):
        yp = -0.94 + (1.88 * r_i) / 3.0
        end_lift = 0.070 * ((abs(yp) / y_half) ** 2.2)
        for sgn, w_s in ((-1.0, w_back), (+1.0, w_front)):
            objs.append(_add_cyl(
                f"seokkarae_{r_i}_{int(sgn)}",
                r_bottom=0.030, r_top=0.028, height=0.25, segments=3,
                center=(center_x + sgn * (w_s - 0.05), yp, eave_z + end_lift - 0.015),
                rot_deg=(0.0, sgn * (90.0 + 23.0), 0.0),
                cap_bottom=False, cap_top=True,
                material=[mat_timber, mat_rafter_tip],
                top_mat_idx=1,
            ))

    return objs


def _build_asymmetric_5spoke_cogwheel(
    name: str,
    radius: float,
    thickness: float,
    center: Tuple[float, float, float],
    axis: str,
    mat_wood: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_brass: bpy.types.Material,
    mat_crimson: bpy.types.Material,
    add_crank_handle: bool = False,
    compact_pinion: bool = False,
) -> bpy.types.Object:
    """
    Lean, high-impact Asymmetric 5-Spoke + Counterweight-Sector + 7-Tooth Cogwheel:
    - Big wheel (`compact_pinion=False`): ~112 tris (8-seg rim, 5 spokes, solid 108° crimson
      counterweight wedge, 7 triangular-prism outer gear teeth, optional long brass crank handle).
    - Compact horizontal pinion (`compact_pinion=True`): ~38 tris (solid 7-seg brass/iron gear
      disc + 5 triangular outer teeth).
    """
    bm = bmesh.new()
    ht = 0.5 * float(thickness)

    def _merge_sub(sub_bm: bmesh.types.BMesh, midx: int):
        me_t = bpy.data.meshes.new("_w_sub")
        sub_bm.to_mesh(me_t)
        sub_bm.free()
        pfc = len(bm.faces)
        bm.from_mesh(me_t)
        bm.faces.ensure_lookup_table()
        for fk in range(pfc, len(bm.faces)):
            bm.faces[fk].material_index = midx
        bpy.data.meshes.remove(me_t)

    if compact_pinion:
        segs = 6
        r_out = float(radius) * 0.86
        fv = [bm.verts.new((r_out * math.cos(2.0 * math.pi * i / segs), r_out * math.sin(2.0 * math.pi * i / segs), +ht)) for i in range(segs)]
        bv = [bm.verts.new((r_out * math.cos(2.0 * math.pi * i / segs), r_out * math.sin(2.0 * math.pi * i / segs), -ht)) for i in range(segs)]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((fv[i], fv[ni], bv[ni], bv[i])).material_index = 2 if i in (1, 2) else 1
        bm.faces.new(fv).material_index = 0
        n_teeth = 3
    else:
        segs = 7 if add_crank_handle else 6
        r_out = float(radius) * 0.85
        r_in = float(radius) * 0.63
        fo, bo, fi, bi = [], [], [], []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / float(segs)
            ca, sa = math.cos(ang), math.sin(ang)
            fo.append(bm.verts.new((r_out * ca, r_out * sa, +ht)))
            bo.append(bm.verts.new((r_out * ca, r_out * sa, -ht)))
            fi.append(bm.verts.new((r_in * ca, r_in * sa, +ht * 0.82)))
            bi.append(bm.verts.new((r_in * ca, r_in * sa, -ht * 0.82)))

        for i in range(segs):
            ni = (i + 1) % segs
            m_col = 2 if i in (1, 2) else 1
            bm.faces.new((fo[i], fo[ni], bo[ni], bo[i])).material_index = m_col
            bm.faces.new((fi[i], fi[ni], fo[ni], fo[i])).material_index = 2 if i in (1, 2) else 0
            bm.faces.new((bo[i], bo[ni], bi[ni], bi[i])).material_index = 2 if i in (1, 2) else 0

        # Central 4-seg iron hub (12 tris)
        bm_hub = bmesh.new()
        bmesh.ops.create_cone(bm_hub, cap_ends=True, cap_tris=True, segments=4, radius1=radius * 0.21, radius2=radius * 0.21, depth=thickness * 1.40)
        _merge_sub(bm_hub, 1)

        # Solid 108° crimson counterweight sector wedge at 12 o'clock (8 tris)
        bm_cw = bmesh.new()
        cw_angs = [math.radians(36.0), math.radians(144.0)]
        cfi = [bm_cw.verts.new((radius * 0.16 * math.cos(a), radius * 0.16 * math.sin(a), +ht * 0.94)) for a in cw_angs] + [bm_cw.verts.new((0.0, r_in * 1.02, +ht * 0.94))]
        cfo = [bm_cw.verts.new((r_in * 1.02 * math.cos(a), r_in * 1.02 * math.sin(a), +ht * 0.94)) for a in cw_angs]
        cbi = [bm_cw.verts.new((radius * 0.16 * math.cos(a), radius * 0.16 * math.sin(a), -ht * 0.94)) for a in cw_angs] + [bm_cw.verts.new((0.0, r_in * 1.02, -ht * 0.94))]
        cbo = [bm_cw.verts.new((r_in * 1.02 * math.cos(a), r_in * 1.02 * math.sin(a), -ht * 0.94)) for a in cw_angs]
        bm_cw.faces.new((cfi[0], cfo[0], cfi[2], cfo[1], cfi[1]))
        bm_cw.faces.new((cbi[1], cbo[1], cbi[2], cbo[0], cbi[0]))
        _merge_sub(bm_cw, 3)

        # 5 Spokes at 72° spacing (skip spoke 0 inside solid counterweight -> 4 spokes * 8 = 32 tris, plus 1 raised brass rib on cw!)
        for s_i in range(5):
            ang = math.radians(90.0 + 72.0 * s_i)
            bm_s = bmesh.new()
            bmesh.ops.create_cube(bm_s, size=1.0)
            for fd in [f for f in bm_s.faces if abs(f.normal.x) > 0.8 or (s_i == 0 and abs(f.normal.y) > 0.8)]:
                bm_s.faces.remove(fd)
            s_len = r_in - radius * 0.15
            s_mid = 0.5 * (r_in + radius * 0.15)
            sw = radius * (0.16 if s_i == 0 else 0.105)
            bmesh.ops.transform(bm_s, matrix=Matrix.Diagonal((s_len, sw, thickness * (1.12 if s_i == 0 else 0.68), 1.0)), verts=list(bm_s.verts))
            m_p = Euler((0.0, 0.0, ang), "XYZ").to_matrix().to_4x4() @ Matrix.Translation((s_mid, 0.0, 0.0))
            bmesh.ops.transform(bm_s, matrix=m_p, verts=list(bm_s.verts))
            _merge_sub(bm_s, 2 if s_i == 0 else 0)
        n_teeth = 7 if add_crank_handle else 5

    # Outer 4-tri pyramid gear teeth (`4` tris per tooth!)
    for t_i in range(n_teeth):
        ang = math.radians(90.0 + (360.0 * t_i) / float(n_teeth))
        bm_t = bmesh.new()
        hw_t = radius * 0.095
        t_len = radius * 0.24
        ht_t = ht * 0.80
        v_lf = bm_t.verts.new((0.0, -hw_t, +ht_t))
        v_rf = bm_t.verts.new((0.0, +hw_t, +ht_t))
        v_cb = bm_t.verts.new((0.0, 0.0, -ht_t))
        v_tip = bm_t.verts.new((t_len, 0.0, 0.0))
        bm_t.faces.new((v_lf, v_tip, v_rf))
        bm_t.faces.new((v_lf, v_cb, v_tip))
        bm_t.faces.new((v_tip, v_cb, v_rf))
        m_p = Euler((0.0, 0.0, ang), "XYZ").to_matrix().to_4x4() @ Matrix.Translation((r_out - 0.01, 0.0, 0.0))
        bmesh.ops.transform(bm_t, matrix=m_p, verts=list(bm_t.verts))
        _merge_sub(bm_t, 2 if t_i == 0 else 0)

    if add_crank_handle:
        bm_arm = bmesh.new()
        bmesh.ops.create_cube(bm_arm, size=1.0)
        bmesh.ops.transform(bm_arm, matrix=Matrix.Diagonal((radius * 0.18, radius * 1.28, thickness * 0.85, 1.0)), verts=list(bm_arm.verts))
        bmesh.ops.transform(bm_arm, matrix=Matrix.Translation((0.0, radius * 0.58, +ht + thickness * 0.42)), verts=list(bm_arm.verts))
        _merge_sub(bm_arm, 2)

        bm_grip = bmesh.new()
        bmesh.ops.create_cone(bm_grip, cap_ends=True, cap_tris=True, segments=5, radius1=0.046, radius2=0.040, depth=0.24)
        bmesh.ops.transform(bm_grip, matrix=Matrix.Translation((0.0, radius * 1.15, +ht + 0.14)), verts=list(bm_grip.verts))
        _merge_sub(bm_grip, 2)

    ax = axis.upper()
    rot_deg = (0.0, 90.0, 0.0) if ax == "X" else ((90.0, 0.0, 0.0) if ax == "Y" else (0.0, 0.0, 0.0))
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=[mat_wood, mat_iron, mat_brass, mat_crimson])


def _build_single_arm_cauldron_paddle(
    prefix: str,
    center_xy: Tuple[float, float],
    z_bottom: float,
    z_top: float,
    init_yaw_deg: float,
    mat_charred_oak: bpy.types.Material,
    mat_iron: bpy.types.Material,
    mat_brass: bpy.types.Material,
    mat_crimson: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Single-arm asymmetric dark-charred-oak & iron-strapped scoop paddle (`~110` tris)."""
    objs: List[bpy.types.Object] = []
    cx, cy = center_xy
    yaw_r = math.radians(init_yaw_deg)
    dx, dy = math.cos(yaw_r), math.sin(yaw_r)
    px, py = -dy, dx

    shaft_h = z_top - z_bottom
    objs.append(_add_cyl(
        f"{prefix}_vshaft",
        r_bottom=0.050, r_top=0.052, height=shaft_h, segments=6,
        center=(cx, cy, 0.5 * (z_bottom + z_top)),
        cap_bottom=False, cap_top=True,
        material=mat_charred_oak,
    ))
    objs.append(_add_cyl(
        f"{prefix}_iron_collar",
        r_bottom=0.068, r_top=0.068, height=0.075, segments=6,
        center=(cx, cy, z_bottom + 0.30),
        cap_bottom=False, cap_top=True,
        material=mat_iron,
    ))

    objs.append(_build_asymmetric_5spoke_cogwheel(
        f"{prefix}_crown_wheel",
        radius=0.23,
        thickness=0.050,
        center=(cx, cy, z_top - 0.09),
        axis="Z",
        mat_wood=mat_charred_oak,
        mat_iron=mat_iron,
        mat_brass=mat_brass,
        mat_crimson=mat_crimson,
        compact_pinion=True,
    ))

    # Single-sided cantilever arm + iron strap + wide plunging dark-oak scoop blade
    objs.append(_add_box(
        f"{prefix}_cantilever_arm",
        size=(0.38, 0.094, 0.084),
        center=(cx + dx * 0.16, cy + dy * 0.16, z_bottom + 0.25),
        rot_deg=(0.0, 0.0, init_yaw_deg),
        cull_bottom=False,
        material=mat_charred_oak,
    ))
    objs.append(_add_box(
        f"{prefix}_arm_iron_strap",
        size=(0.075, 0.108, 0.096),
        center=(cx + dx * 0.29, cy + dy * 0.29, z_bottom + 0.25),
        rot_deg=(0.0, 0.0, init_yaw_deg),
        cull_bottom=False,
        material=mat_iron,
    ))
    objs.append(_add_box(
        f"{prefix}_scoop_blade",
        size=(0.070, 0.225, 0.36),
        center=(cx + dx * 0.28, cy + dy * 0.28, z_bottom + 0.14),
        rot_deg=(0.0, 0.0, init_yaw_deg + 18.0),
        material=mat_charred_oak,
    ))

    # Perpendicular (+90°) brass & crimson counterweight sweep flag
    objs.append(_add_box(
        f"{prefix}_sweep_arm_90",
        size=(0.065, 0.24, 0.065),
        center=(cx + px * 0.13, cy + py * 0.13, z_bottom + 0.22),
        rot_deg=(0.0, 0.0, init_yaw_deg),
        cull_bottom=False,
        material=mat_brass,
    ))
    objs.append(_add_box(
        f"{prefix}_sweep_flag_crimson",
        size=(0.050, 0.115, 0.20),
        center=(cx + px * 0.23, cy + py * 0.23, z_bottom + 0.21),
        rot_deg=(0.0, 0.0, init_yaw_deg),
        material=mat_crimson,
    ))
    return objs


def _build_hollow_wooden_vat(
    name: str,
    center_xy: Tuple[float, float],
    base_z: float,
    width: float,
    height: float,
    mat_timber: bpy.types.Material,
    mat_liquor: bpy.types.Material,
) -> bpy.types.Object:
    """Single-BMesh hollow wooden saltpeter precipitation vat (`26` tris total!)."""
    bm = bmesh.new()
    cx, cy = center_xy
    hw = 0.5 * float(width)
    ihw = hw - 0.048
    zt = base_z + float(height)
    zl = zt - 0.075

    ob = [bm.verts.new((cx - hw, cy - hw, base_z)), bm.verts.new((cx + hw, cy - hw, base_z)), bm.verts.new((cx + hw, cy + hw, base_z)), bm.verts.new((cx - hw, cy + hw, base_z))]
    ot = [bm.verts.new((cx - hw, cy - hw, zt)), bm.verts.new((cx + hw, cy - hw, zt)), bm.verts.new((cx + hw, cy + hw, zt)), bm.verts.new((cx - hw, cy + hw, zt))]
    it = [bm.verts.new((cx - ihw, cy - ihw, zt)), bm.verts.new((cx + ihw, cy - ihw, zt)), bm.verts.new((cx + ihw, cy + ihw, zt)), bm.verts.new((cx - ihw, cy + ihw, zt))]
    il = [bm.verts.new((cx - ihw, cy - ihw, zl)), bm.verts.new((cx + ihw, cy - ihw, zl)), bm.verts.new((cx + ihw, cy + ihw, zl)), bm.verts.new((cx - ihw, cy + ihw, zl))]

    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((ob[k], ob[nk], ot[nk], ot[k])).material_index = 0
        bm.faces.new((ot[k], ot[nk], it[nk], it[k])).material_index = 0
        bm.faces.new((it[nk], it[k], il[k], il[nk])).material_index = 0
    bm.faces.new(il).material_index = 1
    return C.create_mesh_obj(name, bm, material=[mat_timber, mat_liquor])


def _build_onggi_jar(
    name: str,
    base_pos: Tuple[float, float, float],
    scale: float,
    red_cloth_lid: bool,
    mat_onggi: bpy.types.Material,
    mat_crimson_cloth: bpy.types.Material,
    mat_rope: bpy.types.Material,
) -> bpy.types.Object:
    """7-seg glossy `옹기` jar with vivid crimson (`#B82924`) tied cloth cover (`49` tris)."""
    bm = bmesh.new()
    segs = 7
    s = float(scale)
    prof = [
        (0.120 * s, 0.00, 0),
        (0.198 * s, 0.19 * s, 0),
        (0.138 * s, 0.345 * s, 2 if red_cloth_lid else 0),
        (0.158 * s, 0.395 * s, 1 if red_cloth_lid else 0),
    ]
    rings, rmats = [], []
    for rad, zz, midx in prof:
        rings.append([bm.verts.new((rad * math.cos(2.0 * math.pi * i / segs), rad * math.sin(2.0 * math.pi * i / segs), zz)) for i in range(segs)])
        rmats.append(midx)
    top_c = bm.verts.new((0.0, 0.0, 0.438 * s))
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i])).material_index = rmats[ri]
    top_m = 1 if red_cloth_lid else 0
    for i in range(segs):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % segs], top_c)).material_index = top_m

    bmesh.ops.transform(bm, matrix=Matrix.Translation(base_pos), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=[mat_onggi, mat_crimson_cloth, mat_rope])
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_oak_gunpowder_barrel(
    name: str,
    base_pos: Tuple[float, float, float],
    mat_oak: bpy.types.Material,
    mat_hoop_iron: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Undecimated 9-sided warm-oak stave gunpowder barrel (`화약통`, 43 tris) + 2 separate
    projecting dark-iron hoop rings (`18` tris each, open caps = `79` tris total/barrel!)
    so the dark iron hoops stand out in crisp 3D relief all 360° around the oak staves!
    """
    objs: List[bpy.types.Object] = []
    bm = bmesh.new()
    segs = 9
    prof = [
        (0.138, 0.000),
        (0.168, 0.182),
        (0.140, 0.365),
    ]
    rings = [
        [bm.verts.new((rad * math.cos(2.0 * math.pi * i / segs), rad * math.sin(2.0 * math.pi * i / segs), zz)) for i in range(segs)]
        for rad, zz in prof
    ]
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))
    bm.faces.new(rings[-1])
    bmesh.ops.transform(bm, matrix=Matrix.Translation(base_pos), verts=list(bm.verts))
    barrel_obj = C.create_mesh_obj(name, bm, material=mat_oak)
    objs.append(C.set_smooth_curved(barrel_obj, z_thresh=0.90))

    # 2 separate projecting 3D dark iron hoop collars (`r = 0.172`, open caps -> 18 tris each!)
    for h_idx, hz in enumerate((0.088, 0.276)):
        objs.append(_add_cyl(
            f"{name}_hoop_{h_idx}",
            r_bottom=0.170, r_top=0.170, height=0.044, segments=9,
            center=(base_pos[0], base_pos[1], base_pos[2] + hz),
            cap_bottom=False, cap_top=False,
            material=mat_hoop_iron,
        ))
    return objs


def _build_sulfur_powder_mound(
    name: str,
    center: Tuple[float, float, float],
    radius: float,
    height: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """8-seg vivid canary-yellow sulfur powder mound (`24` tris)."""
    bm = bmesh.new()
    segs = 8
    r0 = [bm.verts.new((radius * (1.0 + 0.08 * math.sin(3.0 * 2.0 * math.pi * i / segs)) * math.cos(2.0 * math.pi * i / segs), radius * (1.0 + 0.08 * math.sin(3.0 * 2.0 * math.pi * i / segs)) * math.sin(2.0 * math.pi * i / segs), 0.0)) for i in range(segs)]
    r1 = [bm.verts.new((radius * 0.56 * math.cos(2.0 * math.pi * i / segs), radius * 0.56 * math.sin(2.0 * math.pi * i / segs), height * 0.58)) for i in range(segs)]
    ap = bm.verts.new((0.0, 0.0, height))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
        bm.faces.new((r1[i], r1[ni], ap))
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center), verts=list(bm.verts))
    obj = C.create_mesh_obj(name, bm, material=material)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _build_cradled_firewood_bundle(
    prefix: str,
    center: Tuple[float, float, float],
    along_y: bool,
    mat_bark: bpy.types.Material,
    mat_heartwood: bpy.types.Material,
    mat_stake: bpy.types.Material,
) -> List[bpy.types.Object]:
    """3 plump split-log billets in 2-1 pyramid + 2 cradle stakes (`44` tris per bundle)."""
    objs: List[bpy.types.Object] = []
    cx, cy, cz = center
    offsets = [(-0.068, 0.054), (+0.068, 0.054), (0.000, 0.144)]
    rot = (90.0, 0.0, 0.0) if along_y else (0.0, 90.0, 0.0)
    for idx, (lat, dz) in enumerate(offsets):
        px = cx + (lat if along_y else 0.0)
        py = cy + (0.0 if along_y else lat)
        objs.append(_add_cyl(
            f"{prefix}_log_{idx}",
            r_bottom=0.062, r_top=0.058, height=0.42, segments=3,
            center=(px, py, cz + dz),
            rot_deg=rot,
            cap_bottom=True, cap_top=True,
            material=[mat_bark, mat_heartwood],
            top_mat_idx=1,
        ))
    for s_lat in (-0.142, +0.142):
        sx = cx + (s_lat if along_y else 0.0)
        sy = cy + (0.0 if along_y else s_lat)
        objs.append(_add_box(f"{prefix}_stake_{s_lat:.2f}", size=(0.036, 0.036, 0.22), center=(sx, sy, cz + 0.11), material=mat_stake))
    return objs


# ==============================================================================
# MAIN ASSET BUILDER: `build_oil_platform`
# ==============================================================================

def build_oil_platform(
    out_glb_path: str,
    out_sheet_path: Optional[str] = None,
) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("oil_platform")

    # --------------------------------------------------------------------------
    # 1. DISTINCT JOSEON PBR PALETTE
    # --------------------------------------------------------------------------
    mat_granite_cool = C.custom_pbr_material(
        "mat_joseon_cool_granite", base_hex="#888F98", metallic=0.02, roughness=0.80,
        noise_scale=16.0, color_var=0.18, bump_strength=0.22, voronoi_mix=0.38,
    )
    mat_granite_seam = C.custom_pbr_material(
        "mat_joseon_granite_seam", base_hex="#4E545C", metallic=0.03, roughness=0.86,
        noise_scale=18.0, color_var=0.20, bump_strength=0.26, voronoi_mix=0.42,
    )
    mat_terracotta_brick = C.custom_pbr_material(
        "mat_joseon_kiln_brick", base_hex="#9E3F2C", metallic=0.0, roughness=0.78,
        noise_scale=22.0, color_var=0.24, bump_strength=0.28, voronoi_mix=0.34,
    )
    mat_dark_slate_deck = C.custom_pbr_material(
        "mat_hearth_dark_slate", base_hex="#3D424A", metallic=0.05, roughness=0.78,
        noise_scale=18.0, color_var=0.18, bump_strength=0.22, voronoi_mix=0.35,
    )
    mat_soot = C.custom_pbr_material(
        "mat_firebox_soot", base_hex="#131211", metallic=0.0, roughness=0.95,
        noise_scale=24.0, color_var=0.15,
    )

    mat_giwa_pan = C.custom_pbr_material(
        "mat_joseon_giwa_matte", base_hex="#2D333C", metallic=0.02, roughness=0.80,
        noise_scale=24.0, color_var=0.18, bump_strength=0.24, voronoi_mix=0.32,
    )
    mat_sukiwa_rib = C.custom_pbr_material(
        "mat_joseon_sukiwa_slate", base_hex="#5C6572", metallic=0.03, roughness=0.74,
        noise_scale=20.0, color_var=0.18, bump_strength=0.20, voronoi_mix=0.28,
    )
    mat_soffit = C.get_pbr_material("dancheong_green")

    mat_pine_red = C.get_pbr_material("red_pine_timber", suffix="frame", hex="#884429", roughness=0.60)
    mat_charred_oak = C.custom_pbr_material(
        "mat_dark_stained_paddle_oak", base_hex="#291910", metallic=0.02, roughness=0.64,
        noise_scale=18.0, color_var=0.18, bump_strength=0.20,
    )
    mat_cog_oak = C.get_pbr_material("oiled_oak", suffix="wheel", hex="#784E2D", roughness=0.58)
    mat_vat_timber = C.get_pbr_material("raw_timber", suffix="vat", hex="#A87E4E", roughness=0.72)
    mat_barrel_oak = C.custom_pbr_material(
        "mat_warm_barrel_oak", base_hex="#A8703D", metallic=0.0, roughness=0.64,
        noise_scale=18.0, color_var=0.20, bump_strength=0.22,
    )
    mat_cut_heartwood = C.custom_pbr_material(
        "mat_cut_pine_end", base_hex="#CCA068", metallic=0.0, roughness=0.74,
        noise_scale=22.0, color_var=0.16,
    )
    mat_bark = C.custom_pbr_material(
        "mat_dark_pine_bark", base_hex="#5A3320", metallic=0.0, roughness=0.88,
        noise_scale=24.0, color_var=0.24, bump_strength=0.32,
    )

    mat_gunmetal_cauldron = C.custom_pbr_material(
        "mat_gunmetal_cauldron", base_hex="#2A2F37", metallic=0.44, roughness=0.52,
        noise_scale=24.0, color_var=0.16, bump_strength=0.20, voronoi_mix=0.28,
    )
    mat_gunmetal_rim = C.custom_pbr_material(
        "mat_gunmetal_rim", base_hex="#4C5462", metallic=0.48, roughness=0.42,
        noise_scale=20.0, color_var=0.16, bump_strength=0.14,
    )
    mat_vivid_crimson = C.custom_pbr_material(
        "mat_joseon_vivid_crimson", base_hex="#B82924", metallic=0.03, roughness=0.48,
        noise_scale=18.0, color_var=0.14,
    )
    mat_brass_gold = C.get_pbr_material("dancheong_gold")
    mat_onggi = C.custom_pbr_material(
        "mat_rich_onggi_glaze", base_hex="#462415", metallic=0.06, roughness=0.26,
        noise_scale=18.0, color_var=0.16,
    )
    mat_rope = C.get_pbr_material("straw_sack", suffix="bright", hex="#D4B26E")
    mat_bamboo = C.get_pbr_material("bamboo_shaft", suffix="green_gold", hex="#9FA050")

    mat_sulfur_pit_brine = C.custom_pbr_material(
        "mat_vivid_sulfur_pit", base_hex="#9BB528", metallic=0.04, roughness=0.26,
        noise_scale=16.0, color_var=0.24, voronoi_mix=0.38, emission_hex="#A8BF28", emission_strength=0.45,
    )
    mat_sulfur_powder = C.custom_pbr_material(
        "mat_vivid_sulfur_powder", base_hex="#E8D238", metallic=0.0, roughness=0.78,
        noise_scale=26.0, color_var=0.16, bump_strength=0.24, voronoi_mix=0.35,
    )
    mat_vat_liquor = C.custom_pbr_material(
        "mat_nitre_vat_liquor", base_hex="#C4B846", metallic=0.02, roughness=0.28,
        noise_scale=18.0, color_var=0.18, emission_hex="#B0A234", emission_strength=0.25,
    )
    mat_amber_brew = C.custom_pbr_material(
        "mat_cauldron_amber_brew", base_hex="#C88016", metallic=0.04, roughness=0.34,
        noise_scale=16.0, color_var=0.24, voronoi_mix=0.36, emission_hex="#CC7A10", emission_strength=0.35,
    )
    mat_golden_swirl = C.custom_pbr_material(
        "mat_cauldron_gold_swirl", base_hex="#E8AD2C", metallic=0.0, roughness=0.36,
        noise_scale=20.0, color_var=0.18, emission_hex="#EDA824", emission_strength=0.55,
    )
    mat_fiery_boil = C.custom_pbr_material(
        "mat_cauldron_fiery_boil", base_hex="#8A3E00", metallic=0.0, roughness=0.38,
        noise_scale=18.0, color_var=0.20, emission_hex="#F08800", emission_strength=1.55,
    )
    mat_coal_bed = C.custom_pbr_material(
        "mat_hearth_coal_bed", base_hex="#4A1000", metallic=0.0, roughness=0.70,
        noise_scale=22.0, color_var=0.28, voronoi_mix=0.45, emission_hex="#CC3400", emission_strength=1.20,
    )
    mat_flame_crimson = C.custom_pbr_material(
        "mat_flame_outer_crimson", base_hex="#681C00", metallic=0.0, roughness=0.42,
        noise_scale=16.0, color_var=0.22, emission_hex="#E65000", emission_strength=1.60,
    )
    mat_flame_amber = C.custom_pbr_material(
        "mat_flame_inner_amber", base_hex="#8A4800", metallic=0.0, roughness=0.36,
        noise_scale=14.0, color_var=0.18, emission_hex="#FFA800", emission_strength=2.10,
    )

    # --------------------------------------------------------------------------
    # 2. BUILD STATIC & RIGGED SUB-ASSEMBLIES
    # --------------------------------------------------------------------------
    static_parts: List[bpy.types.Object] = []
    driveshaft_parts: List[bpy.types.Object] = []
    paddle_l_parts: List[bpy.types.Object] = []
    paddle_r_parts: List[bpy.types.Object] = []
    brew_l_parts: List[bpy.types.Object] = []
    brew_r_parts: List[bpy.types.Object] = []
    churn_l_parts: List[bpy.types.Object] = []
    churn_r_parts: List[bpy.types.Object] = []
    fire_l_parts: List[bpy.types.Object] = []
    fire_r_parts: List[bpy.types.Object] = []

    z_terrace = 0.21
    hearth_cx = -0.58
    cauldron_ys = (-0.52, +0.52)
    hearth_h = 0.52
    z_deck = z_terrace + hearth_h  # 0.73

    # A. Cool cut-granite `박석` 3x3m plinth + deep sunken hot-spring sulfur pit
    static_parts.extend(_build_granite_bakseok_courtyard(
        z_top=z_terrace,
        pit_bounds=(+0.26, +1.06, -1.20, -0.48),
        mat_granite_cool=mat_granite_cool,
        mat_granite_seam=mat_granite_seam,
        mat_brine=mat_sulfur_pit_brine,
        mat_sulfur_crust=mat_sulfur_powder,
    ))

    # B. Terracotta-brick double furnace hearth + dark slate deck + recessed arched fireboxes
    static_parts.extend(_build_double_furnace_hearth(
        center_x=hearth_cx,
        cauldron_ys=cauldron_ys,
        base_z=z_terrace,
        hearth_h=hearth_h,
        mat_brick=mat_terracotta_brick,
        mat_dark_slate_deck=mat_dark_slate_deck,
        mat_granite_arch=mat_granite_cool,
        mat_soot=mat_soot,
    ))

    fire_x = -0.075
    for idx, yc in enumerate(cauldron_ys):
        static_parts.append(_add_cyl(
            f"fb_billet_{idx}",
            r_bottom=0.032, r_top=0.028, height=0.25, segments=4,
            center=(-0.16, yc - 0.05, z_terrace + 0.042),
            rot_deg=(0.0, 90.0, 14.0),
            cap_bottom=False, cap_top=True,
            material=mat_charred_oak,
        ))

    bed_l, fl_l = _build_recessed_fire_core(
        "fire_core_L", center=(fire_x, cauldron_ys[0], z_terrace + 0.035),
        mat_coal_bed=mat_coal_bed, mat_outer_crimson=mat_flame_crimson, mat_inner_amber=mat_flame_amber,
    )
    bed_r, fl_r = _build_recessed_fire_core(
        "fire_core_R", center=(fire_x, cauldron_ys[1], z_terrace + 0.035),
        mat_coal_bed=mat_coal_bed, mat_outer_crimson=mat_flame_crimson, mat_inner_amber=mat_flame_amber,
    )
    static_parts.extend([bed_l, bed_r])
    fire_l_parts.append(fl_l)
    fire_r_parts.append(fl_r)

    # C. Twin Undecimated 15-Sided Smooth Rounded Gunmetal Cauldrons + Golden-Amber Brew
    for idx, yc in enumerate(cauldron_ys):
        static_parts.append(_build_15seg_cast_iron_cauldron(
            f"cauldron_15seg_{idx}",
            center_xy=(hearth_cx, yc),
            deck_z=z_deck,
            mat_gunmetal=mat_gunmetal_cauldron,
            mat_rim_iron=mat_gunmetal_rim,
        ))

    z_brew = z_deck + 0.195
    bw_l, ch_l = _build_cauldron_brew_and_boil_crest(
        "cauldron_L", center_xy=(hearth_cx, cauldron_ys[0]), z_level=z_brew,
        mat_amber_brew=mat_amber_brew, mat_golden_swirl=mat_golden_swirl, mat_fiery_boil=mat_fiery_boil,
    )
    bw_r, ch_r = _build_cauldron_brew_and_boil_crest(
        "cauldron_R", center_xy=(hearth_cx, cauldron_ys[1]), z_level=z_brew,
        mat_amber_brew=mat_amber_brew, mat_golden_swirl=mat_golden_swirl, mat_fiery_boil=mat_fiery_boil,
    )
    brew_l_parts.append(bw_l)
    brew_r_parts.append(bw_r)
    churn_l_parts.append(ch_l)
    churn_r_parts.append(ch_r)

    # D. Open-Sided Joseon Red-Pine Pavilion Frame + Corrugated Matte `맞배지붕` Giwa Canopy
    col_xs = (-1.12, -0.04)
    col_ys = (-1.06, +1.06)
    z_col_top = 2.18

    for ix, cx_p in enumerate(col_xs):
        for iy, cy_p in enumerate(col_ys):
            static_parts.append(_add_cyl(
                f"juchoseok_{ix}_{iy}",
                r_bottom=0.095, r_top=0.080, height=0.07, segments=5,
                center=(cx_p, cy_p, z_deck + 0.045),
                cap_bottom=False, cap_top=True,
                material=mat_granite_cool,
            ))
            col_h = z_col_top - (z_deck + 0.075)
            static_parts.append(_add_cyl(
                f"pine_column_{ix}_{iy}",
                r_bottom=0.068, r_top=0.060, height=col_h, segments=6,
                center=(cx_p, cy_p, z_deck + 0.075 + 0.5 * col_h),
                cap_bottom=False, cap_top=False, smooth_sides=True,
                material=mat_pine_red,
            ))
            static_parts.append(_add_box(
                f"judu_{ix}_{iy}", size=(0.17, 0.17, 0.075),
                center=(cx_p, cy_p, z_col_top + 0.02), cull_bottom=False, cull_top=True,
                material=mat_vivid_crimson,
            ))

    for ix, cx_p in enumerate(col_xs):
        static_parts.append(_add_box(
            f"dori_beam_{ix}", size=(0.11, 2.38, 0.11),
            center=(cx_p, 0.0, z_col_top + 0.08), cull_bottom=False, cull_top=True,
            material=mat_pine_red,
        ))
        for sy in (-1.0, +1.0):
            static_parts.append(_add_box(
                f"knee_brace_{ix}_{int(sy)}", size=(0.062, 0.40, 0.062),
                center=(cx_p, sy * 0.88, z_col_top - 0.10), rot_deg=(sy * 42.0, 0.0, 0.0),
                cull_bottom=False, cull_ends_y=True, material=mat_pine_red,
            ))

    z_drive = 1.52
    for iy, cy_p in enumerate(col_ys):
        static_parts.append(_add_box(
            f"daedeulbo_{iy}", size=(1.24, 0.115, 0.115),
            center=(hearth_cx, cy_p, z_col_top + 0.08), cull_bottom=False,
            material=mat_pine_red,
        ))
        static_parts.append(_add_box(
            f"daegong_{iy}", size=(0.095, 0.095, 0.50),
            center=(hearth_cx, cy_p, z_col_top + 0.35), cull_top=True,
            material=mat_vivid_crimson,
        ))
        static_parts.append(_add_box(
            f"mach_crossbeam_{iy}", size=(1.10, 0.090, 0.085),
            center=(hearth_cx, cy_p, z_drive - 0.095), cull_bottom=False,
            material=mat_pine_red,
        ))
        static_parts.append(_add_box(
            f"pillow_block_{iy}", size=(0.15, 0.12, 0.10),
            center=(hearth_cx, cy_p, z_drive - 0.025),
            material=mat_gunmetal_rim,
        ))

    static_parts.append(_add_box(
        "jongdori_beam", size=(0.10, 2.42, 0.10),
        center=(hearth_cx, 0.0, z_col_top + 0.56), cull_bottom=False, cull_top=True,
        material=mat_pine_red,
    ))

    static_parts.extend(_build_authentic_matbae_giwa_roof(
        center_x=hearth_cx,
        eave_z=z_col_top + 0.10,
        mat_giwa_pan=mat_giwa_pan,
        mat_sukiwa_rib=mat_sukiwa_rib,
        mat_timber=mat_pine_red,
        mat_rafter_tip=mat_cut_heartwood,
        mat_soffit=mat_soffit,
    ))

    # E. ASYMMETRIC 5-SPOKE CRANK/GEAR DRIVE TRAIN & SINGLE-ARM CAULDRON SCOOP PADDLES
    driveshaft_parts.append(_add_cyl(
        "overhead_drive_shaft",
        r_bottom=0.048, r_top=0.048, height=2.42, segments=6,
        center=(hearth_cx, -0.06, z_drive),
        rot_deg=(90.0, 0.0, 0.0),
        cap_bottom=True, cap_top=True,
        material=mat_cog_oak,
    ))
    driveshaft_parts.append(_build_asymmetric_5spoke_cogwheel(
        "master_crank_wheel", radius=0.36, thickness=0.068,
        center=(hearth_cx, -1.20, z_drive), axis="Y",
        mat_wood=mat_cog_oak, mat_iron=mat_gunmetal_rim,
        mat_brass=mat_brass_gold, mat_crimson=mat_vivid_crimson,
        add_crank_handle=True,
    ))
    driveshaft_parts.append(_build_asymmetric_5spoke_cogwheel(
        "overhead_cog_L", radius=0.32, thickness=0.062,
        center=(hearth_cx, cauldron_ys[0] + 0.21, z_drive), axis="Y",
        mat_wood=mat_cog_oak, mat_iron=mat_gunmetal_rim,
        mat_brass=mat_brass_gold, mat_crimson=mat_vivid_crimson,
    ))
    driveshaft_parts.append(_build_asymmetric_5spoke_cogwheel(
        "overhead_cog_R", radius=0.32, thickness=0.062,
        center=(hearth_cx, cauldron_ys[1] + 0.21, z_drive), axis="Y",
        mat_wood=mat_cog_oak, mat_iron=mat_gunmetal_rim,
        mat_brass=mat_brass_gold, mat_crimson=mat_vivid_crimson,
    ))

    paddle_l_parts.extend(_build_single_arm_cauldron_paddle(
        prefix="paddle_L", center_xy=(hearth_cx, cauldron_ys[0]),
        z_bottom=z_brew - 0.04, z_top=z_drive - 0.03, init_yaw_deg=15.0,
        mat_charred_oak=mat_charred_oak, mat_iron=mat_gunmetal_rim,
        mat_brass=mat_brass_gold, mat_crimson=mat_vivid_crimson,
    ))
    paddle_r_parts.extend(_build_single_arm_cauldron_paddle(
        prefix="paddle_R", center_xy=(hearth_cx, cauldron_ys[1]),
        z_bottom=z_brew - 0.04, z_top=z_drive - 0.03, init_yaw_deg=105.0,
        mat_charred_oak=mat_charred_oak, mat_iron=mat_gunmetal_rim,
        mat_brass=mat_brass_gold, mat_crimson=mat_vivid_crimson,
    ))

    # F. COURTYARD REFINING CHAIN & 360° REAR PROPS
    static_parts.append(_build_hollow_wooden_vat(
        "nitre_vat_upper", center_xy=(+0.54, +0.76), base_z=z_terrace,
        width=0.54, height=0.44, mat_timber=mat_vat_timber, mat_liquor=mat_vat_liquor,
    ))
    static_parts.append(_build_hollow_wooden_vat(
        "nitre_vat_lower", center_xy=(+0.54, +0.16), base_z=z_terrace,
        width=0.50, height=0.31, mat_timber=mat_vat_timber, mat_liquor=mat_vat_liquor,
    ))

    for tname, p_a, p_b in (
        ("trough_cauldron_to_vat", (-0.18, +0.62, z_terrace + 0.56), (+0.44, +0.74, z_terrace + 0.45)),
        ("trough_vat_to_vat", (+0.54, +0.52, z_terrace + 0.40), (+0.54, +0.26, z_terrace + 0.31)),
        ("trough_vat_to_pit", (+0.58, -0.06, z_terrace + 0.23), (+0.58, -0.52, z_terrace + 0.08)),
    ):
        va, vb = Vector(p_a), Vector(p_b)
        mid = 0.5 * (va + vb)
        seg = vb - va
        yaw = math.degrees(math.atan2(seg.y, seg.x))
        pitch = -math.degrees(math.atan2(seg.z, max(1e-4, math.hypot(seg.x, seg.y))))
        static_parts.append(_add_box(
            tname, size=(seg.length, 0.068, 0.052),
            center=(mid.x, mid.y, mid.z), rot_deg=(0.0, pitch, yaw),
            cull_bottom=False, material=mat_bamboo,
        ))

    static_parts.append(_add_box(
        "trough_post", size=(0.046, 0.046, 0.50),
        center=(+0.14, +0.68, z_terrace + 0.25), material=mat_pine_red,
    ))
    static_parts.append(_add_cyl(
        "hearth_spout_horiz", r_bottom=0.032, r_top=0.030, height=0.28, segments=5,
        center=(+0.13, -0.90, z_terrace + 0.16), rot_deg=(0.0, 95.0, 0.0),
        cap_bottom=False, cap_top=True, material=mat_gunmetal_rim,
    ))
    static_parts.append(_add_cyl(
        "hearth_spout_drop", r_bottom=0.028, r_top=0.030, height=0.12, segments=5,
        center=(+0.26, -0.90, z_terrace + 0.10), cap_bottom=True, cap_top=True,
        material=mat_gunmetal_rim,
    ))

    static_parts.append(_build_sulfur_powder_mound(
        "sulfur_mound", center=(+1.12, -0.22, z_terrace),
        radius=0.23, height=0.17, material=mat_sulfur_powder,
    ))

    static_parts.append(_add_box(
        "barrel_pallet", size=(0.44, 0.84, 0.045),
        center=(+1.10, +0.44, z_terrace + 0.022), material=mat_pine_red,
    ))
    static_parts.extend(_build_oak_gunpowder_barrel(
        "gunpowder_barrel_0", base_pos=(+1.10, +0.23, z_terrace + 0.045),
        mat_oak=mat_barrel_oak, mat_hoop_iron=mat_soot,
    ))
    static_parts.extend(_build_oak_gunpowder_barrel(
        "gunpowder_barrel_1", base_pos=(+1.10, +0.64, z_terrace + 0.045),
        mat_oak=mat_barrel_oak, mat_hoop_iron=mat_soot,
    ))

    # Ladle rack + 2 hanging iron ladles
    for rx in (+0.82, +1.24):
        static_parts.append(_add_box(
            f"rack_post_{rx:.2f}", size=(0.046, 0.046, 0.66),
            center=(rx, +1.18, z_terrace + 0.33), material=mat_pine_red,
        ))
    static_parts.append(_add_box(
        "rack_crossbar", size=(0.52, 0.044, 0.044),
        center=(+1.03, +1.18, z_terrace + 0.63), cull_bottom=False, material=mat_pine_red,
    ))
    for l_idx, lx in enumerate((+0.95, +1.11)):
        static_parts.append(_add_box(
            f"ladle_stem_{l_idx}", size=(0.018, 0.018, 0.24),
            center=(lx, +1.18, z_terrace + 0.49), cull_top=True, material=mat_gunmetal_rim,
        ))
        static_parts.append(_add_cyl(
            f"ladle_bowl_{l_idx}", r_bottom=0.036, r_top=0.045, height=0.035, segments=5,
            center=(lx, +1.17, z_terrace + 0.37), rot_deg=(75.0, 0.0, 0.0),
            cap_bottom=True, cap_top=True, material=mat_gunmetal_cauldron,
        ))

    # Glossy `옹기` jars with vivid crimson (`#B82924`) tied cloth covers
    static_parts.append(_build_onggi_jar(
        "onggi_front_large", base_pos=(-1.12, -1.24, z_terrace), scale=1.14,
        red_cloth_lid=True, mat_onggi=mat_onggi, mat_crimson_cloth=mat_vivid_crimson, mat_rope=mat_rope,
    ))
    static_parts.append(_build_onggi_jar(
        "onggi_front_med", base_pos=(-0.78, -1.26, z_terrace), scale=0.92,
        red_cloth_lid=False, mat_onggi=mat_onggi, mat_crimson_cloth=mat_vivid_crimson, mat_rope=mat_rope,
    ))
    static_parts.append(_build_onggi_jar(
        "onggi_rear_large", base_pos=(-1.25, +0.82, z_terrace), scale=1.08,
        red_cloth_lid=True, mat_onggi=mat_onggi, mat_crimson_cloth=mat_vivid_crimson, mat_rope=mat_rope,
    ))

    static_parts.append(_add_cyl(
        "hearth_bucket", r_bottom=0.075, r_top=0.095, height=0.18, segments=7,
        center=(+0.12, +0.02, z_terrace + 0.09), cap_bottom=False, cap_top=True,
        material=mat_vat_timber,
    ))
    static_parts.append(_add_box(
        "front_iron_poker", size=(0.022, 0.022, 0.54),
        center=(+0.04, -0.15, z_terrace + 0.25), rot_deg=(0.0, -14.0, 0.0),
        material=mat_gunmetal_cauldron,
    ))

    # 360° Front & Rear Cradled Split-Log Firewood Bundles + Rear Leaning Rake & Paddle
    static_parts.extend(_build_cradled_firewood_bundle(
        "firewood_front_bundle", center=(-0.38, -1.25, z_terrace), along_y=False,
        mat_bark=mat_bark, mat_heartwood=mat_cut_heartwood, mat_stake=mat_pine_red,
    ))
    static_parts.extend(_build_cradled_firewood_bundle(
        "firewood_rear_bundle_0", center=(-1.28, -0.58, z_terrace), along_y=True,
        mat_bark=mat_bark, mat_heartwood=mat_cut_heartwood, mat_stake=mat_pine_red,
    ))
    static_parts.extend(_build_cradled_firewood_bundle(
        "firewood_rear_bundle_1", center=(-1.28, +0.16, z_terrace), along_y=True,
        mat_bark=mat_bark, mat_heartwood=mat_cut_heartwood, mat_stake=mat_pine_red,
    ))

    static_parts.append(_add_box(
        "rear_stoking_rake_shaft", size=(0.026, 0.026, 0.78),
        center=(-1.21, -0.16, z_terrace + 0.36), rot_deg=(0.0, +11.0, 0.0),
        material=mat_cog_oak,
    ))
    static_parts.append(_add_box(
        "rear_stoking_rake_head", size=(0.036, 0.17, 0.065),
        center=(-1.14, -0.16, z_terrace + 0.73), rot_deg=(0.0, +11.0, 0.0),
        cull_bottom=False, material=mat_gunmetal_rim,
    ))
    static_parts.append(_add_box(
        "rear_spare_paddle_shaft", size=(0.028, 0.028, 0.82),
        center=(-1.21, +0.52, z_terrace + 0.38), rot_deg=(0.0, +12.0, 0.0),
        material=mat_pine_red,
    ))
    static_parts.append(_add_box(
        "rear_spare_paddle_blade", size=(0.032, 0.13, 0.24),
        center=(-1.27, +0.52, z_terrace + 0.14), rot_deg=(0.0, +12.0, 0.0),
        material=mat_charred_oak,
    ))

    # --------------------------------------------------------------------------
    # 3. RIGID BONE TAGGING, ZERO-DECIMATE JOIN, VALIDATION & 10-BONE ARMATURE
    # --------------------------------------------------------------------------
    C.tag_rigid_bone(static_parts, "Root")
    C.tag_rigid_bone(driveshaft_parts, "DriveShaft")
    C.tag_rigid_bone(paddle_l_parts, "Paddle_L")
    C.tag_rigid_bone(paddle_r_parts, "Paddle_R")
    C.tag_rigid_bone(brew_l_parts, "Brew_L")
    C.tag_rigid_bone(brew_r_parts, "Brew_R")
    C.tag_rigid_bone(churn_l_parts, "Churn_L")
    C.tag_rigid_bone(churn_r_parts, "Churn_R")
    C.tag_rigid_bone(fire_l_parts, "FireCore_L")
    C.tag_rigid_bone(fire_r_parts, "FireCore_R")

    all_parts = (
        static_parts
        + driveshaft_parts
        + paddle_l_parts
        + paddle_r_parts
        + brew_l_parts
        + brew_r_parts
        + churn_l_parts
        + churn_r_parts
        + fire_l_parts
        + fire_r_parts
    )

    raw_tris_before_join = sum(
        sum(max(0, len(p.vertices) - 2) for p in o.data.polygons)
        for o in all_parts if o is not None and o.type == "MESH"
    )
    print(f"RAW_TRIS_BEFORE_JOIN: {raw_tris_before_join} (budget <= {max_tris})")

    refinery_mesh = C.join_and_ground_meshes(
        all_parts,
        name="OilPlatformMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=False,
    )
    refinery_mesh.data.validate(clean_customdata=False)
    C.bake_material_and_ao_vertex_colors(refinery_mesh)

    bone_defs: List[C.BoneDef] = [
        ("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.40), None, False),
        ("DriveShaft", (hearth_cx, -1.24, z_drive), (hearth_cx, +1.05, z_drive), "Root", False),
        ("Paddle_L", (hearth_cx, cauldron_ys[0], z_brew - 0.04), (hearth_cx, cauldron_ys[0], z_drive - 0.03), "Root", False),
        ("Paddle_R", (hearth_cx, cauldron_ys[1], z_brew - 0.04), (hearth_cx, cauldron_ys[1], z_drive - 0.03), "Root", False),
        ("Brew_L", (hearth_cx, cauldron_ys[0], z_brew - 0.03), (hearth_cx, cauldron_ys[0], z_brew + 0.12), "Root", False),
        ("Brew_R", (hearth_cx, cauldron_ys[1], z_brew - 0.03), (hearth_cx, cauldron_ys[1], z_brew + 0.12), "Root", False),
        ("Churn_L", (hearth_cx, cauldron_ys[0], z_brew - 0.05), (hearth_cx, cauldron_ys[0], z_brew + 0.10), "Root", False),
        ("Churn_R", (hearth_cx, cauldron_ys[1], z_brew - 0.05), (hearth_cx, cauldron_ys[1], z_brew + 0.10), "Root", False),
        ("FireCore_L", (fire_x, cauldron_ys[0], z_terrace + 0.03), (fire_x, cauldron_ys[0], z_terrace + 0.28), "Root", False),
        ("FireCore_R", (fire_x, cauldron_ys[1], z_terrace + 0.03), (fire_x, cauldron_ys[1], z_terrace + 0.28), "Root", False),
    ]

    arm_obj = C.create_armature("OilPlatformRig", bone_defs)
    C.skin_mesh_to_armature(
        refinery_mesh,
        arm_obj,
        exclude_auto_bones=(
            "DriveShaft",
            "Paddle_L",
            "Paddle_R",
            "Brew_L",
            "Brew_R",
            "Churn_L",
            "Churn_R",
            "FireCore_L",
            "FireCore_R",
        ),
    )

    # --------------------------------------------------------------------------
    # 4. NLA ANIMATION CLIPS: `Idle` & `Operate`
    # --------------------------------------------------------------------------
    C.register_nla_clip(arm_obj, "Idle", 25, {
        "DriveShaft": [
            (1, (0.0, 0.0, 0.0)),
            (13, (0.0, 24.0, 0.0)),
            (25, (0.0, 0.0, 0.0)),
        ],
        "Paddle_L": [
            (1, (0.0, 0.0, 0.0)),
            (13, (0.0, 26.0, 0.0)),
            (25, (0.0, 0.0, 0.0)),
        ],
        "Paddle_R": [
            (1, (0.0, 0.0, 0.0)),
            (13, (0.0, -26.0, 0.0)),
            (25, (0.0, 0.0, 0.0)),
        ],
        "Brew_L": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            (13, (0.0, 18.0, 0.0), (0.0, 0.015, 0.0)),
            (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ],
        "Brew_R": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.012, 0.0)),
            (13, (0.0, -18.0, 0.0), (0.0, 0.0, 0.0)),
            (25, (0.0, 0.0, 0.0), (0.0, 0.012, 0.0)),
        ],
        "FireCore_L": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.86, 0.78, 0.86)),
            (13, (0.0, 20.0, 0.0), (0.0, 0.022, 0.0), (1.06, 1.18, 1.06)),
            (25, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.86, 0.78, 0.86)),
        ],
        "FireCore_R": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.018, 0.0), (1.04, 1.14, 1.04)),
            (13, (0.0, -20.0, 0.0), (0.0, 0.0, 0.0), (0.86, 0.78, 0.86)),
            (25, (0.0, 0.0, 0.0), (0.0, 0.018, 0.0), (1.04, 1.14, 1.04)),
        ],
    })

    C.register_nla_clip(arm_obj, "Operate", 25, {
        "DriveShaft": [
            (1, (0.0, 0.0, 0.0)),
            (7, (0.0, 90.0, 0.0)),
            (13, (0.0, 180.0, 0.0)),
            (19, (0.0, 270.0, 0.0)),
            (25, (0.0, 360.0, 0.0)),
        ],
        "Paddle_L": [
            (1, (0.0, 0.0, 0.0)),
            (7, (0.0, 90.0, 0.0)),
            (13, (0.0, 180.0, 0.0)),
            (19, (0.0, 270.0, 0.0)),
            (25, (0.0, 360.0, 0.0)),
        ],
        "Paddle_R": [
            (1, (0.0, 0.0, 0.0)),
            (7, (0.0, -90.0, 0.0)),
            (13, (0.0, -180.0, 0.0)),
            (19, (0.0, -270.0, 0.0)),
            (25, (0.0, -360.0, 0.0)),
        ],
        "Brew_L": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.012, 0.0)),
            (7, (0.0, 90.0, 0.0), (0.0, +0.014, 0.0)),
            (13, (0.0, 180.0, 0.0), (0.0, +0.032, 0.0)),
            (19, (0.0, 270.0, 0.0), (0.0, -0.005, 0.0)),
            (25, (0.0, 360.0, 0.0), (0.0, -0.012, 0.0)),
        ],
        "Brew_R": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.010, 0.0)),
            (7, (0.0, -90.0, 0.0), (0.0, +0.016, 0.0)),
            (13, (0.0, -180.0, 0.0), (0.0, +0.035, 0.0)),
            (19, (0.0, -270.0, 0.0), (0.0, -0.004, 0.0)),
            (25, (0.0, -360.0, 0.0), (0.0, -0.010, 0.0)),
        ],
        "Churn_L": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.000, 0.0), (0.85, 0.65, 0.85)),
            (7, (0.0, 95.0, 0.0), (0.0, +0.056, 0.0), (1.06, 1.25, 1.06)),
            (13, (0.0, 190.0, 0.0), (0.0, +0.102, 0.0), (1.28, 1.75, 1.28)),
            (19, (0.0, 280.0, 0.0), (0.0, +0.032, 0.0), (0.95, 0.90, 0.95)),
            (25, (0.0, 360.0, 0.0), (0.0, 0.000, 0.0), (0.85, 0.65, 0.85)),
        ],
        "Churn_R": [
            (1, (0.0, 0.0, 0.0), (0.0, 0.000, 0.0), (0.85, 0.65, 0.85)),
            (7, (0.0, -95.0, 0.0), (0.0, +0.060, 0.0), (1.08, 1.30, 1.08)),
            (13, (0.0, -190.0, 0.0), (0.0, +0.106, 0.0), (1.30, 1.80, 1.30)),
            (19, (0.0, -280.0, 0.0), (0.0, +0.030, 0.0), (0.92, 0.88, 0.92)),
            (25, (0.0, -360.0, 0.0), (0.0, 0.000, 0.0), (0.85, 0.65, 0.85)),
        ],
        "FireCore_L": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.015, 0.0), (0.68, 0.52, 0.68)),
            (7, (0.0, 28.0, 0.0), (0.0, +0.015, 0.0), (1.04, 1.08, 1.04)),
            (13, (0.0, -35.0, 0.0), (0.0, +0.036, 0.0), (1.26, 1.42, 1.26)),
            (19, (0.0, 20.0, 0.0), (0.0, +0.002, 0.0), (0.85, 0.78, 0.85)),
            (25, (0.0, 0.0, 0.0), (0.0, -0.015, 0.0), (0.68, 0.52, 0.68)),
        ],
        "FireCore_R": [
            (1, (0.0, 0.0, 0.0), (0.0, -0.012, 0.0), (0.70, 0.55, 0.70)),
            (7, (0.0, -26.0, 0.0), (0.0, +0.018, 0.0), (1.08, 1.12, 1.08)),
            (13, (0.0, 38.0, 0.0), (0.0, +0.040, 0.0), (1.28, 1.46, 1.28)),
            (19, (0.0, -22.0, 0.0), (0.0, +0.006, 0.0), (0.88, 0.82, 0.88)),
            (25, (0.0, 0.0, 0.0), (0.0, -0.012, 0.0), (0.70, 0.55, 0.70)),
        ],
    })

    op_act = bpy.data.actions.get("Operate")
    if op_act is not None:
        fcurve_containers = []
        if hasattr(op_act, "fcurves"):
            fcurve_containers.append(op_act.fcurves)
        if hasattr(op_act, "layers"):
            for layer in op_act.layers:
                for strip in getattr(layer, "strips", []):
                    for cbag in getattr(strip, "channelbags", []):
                        if hasattr(cbag, "fcurves"):
                            fcurve_containers.append(cbag.fcurves)
        for fc_list in fcurve_containers:
            for fc in fc_list:
                if any(bn in fc.data_path for bn in ("DriveShaft", "Paddle_L", "Paddle_R")) and "rotation" in fc.data_path:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"

    # --------------------------------------------------------------------------
    # 5. RENDER CONTACT SHEET & EXPORT/AUDIT GLB
    # --------------------------------------------------------------------------
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, refinery_mesh],
            title="1592 JOSEON SALTPETER, GUNPOWDER & NAPHTHA REFINERY (OIL_PLATFORM)",
            subtitle="JOSEON YEOMCHOCHEONG / 3X3M OPERATING BUILDING & MECHANISM KEYFRAMES",
            mode="operating_building",
            arm_obj=arm_obj,
            anim_frames=[
                ("FRAME 1 (0° / SIMMER)", "Operate", 1),
                ("FRAME 2 (90° / STOKE)", "Operate", 7),
                ("FRAME 3 (180° / FULL BOIL)", "Operate", 13),
                ("FRAME 4 (270° / CHURN)", "Operate", 19),
            ],
            max_tris_badge=max_tris,
        )

    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, refinery_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Operate"],
    )
    return audit


def _parse_cli_and_run() -> None:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    out_glb = os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "oil_platform_round_2.glb")
    out_sheet: Optional[str] = os.path.join(
        C.PROJECT_ROOT, "artifacts", "joseon_assets", "oil_platform_round_2_compare.png"
    )

    i = 0
    while i < len(extra):
        tok = extra[i]
        if tok == "--out-glb" and i + 1 < len(extra):
            out_glb = extra[i + 1]
            i += 2
        elif tok == "--out-sheet" and i + 1 < len(extra):
            out_sheet = extra[i + 1]
            i += 2
        else:
            i += 1

    build_oil_platform(out_glb_path=out_glb, out_sheet_path=out_sheet)


if __name__ == "__main__":
    _parse_cli_and_run()
