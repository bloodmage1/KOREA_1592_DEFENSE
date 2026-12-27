#!/usr/bin/env python3
"""
Joseon Gakgung Archer (`ranger`) — Imjin War (1592) 3D RTS Unit Builder (Round 2 Refined).

Historical Concept:
  - Joseon military composite-bow archer (`조선 각궁수`)
  - Deep charcoal-black felt `전립` war hat separated into a crisp wide flat brim (`양태`) and
    rounded dome crown (`모자`), accented with a crimson crown band, small brass top finial (`정자`),
    draped crimson horsehair tassel (`붉은 상모`), chinstrap (`갓끈`), mustache & short beard
  - Historical deep indigo-navy (`짙은 남색`) sleeveless `쾌자` military vest-coat with slate-indigo
    trim & split mid-thigh skirt flaps (`자락`) worn over warm cream-white `바지저고리`
  - Dark saddle-leather archer forearm bracers (`가죽 팔찌`), waist belt with brass buckle,
    diagonal leather quiver strap (`멜빵`), `행전` shin-wraps, and `목화` military ankle boots
  - Right-waist/hip `동개` leather quiver (`허리 전통 동개 화살통`) angled backward with white-feathered
    bamboo arrows (`깃털 화살`) clearly readable across front, side, and rear views
  - Left-hand 15-station UNDECIMATED smooth Korean double-recurve/reflex `각궁` (`복합 만곡궁`) in
    natural dark water-buffalo horn, oiled birchbark wood, and seasoned mulberry/bamboo `고자` tips,
    paired with a taut hemp bowstring (`BowString_Mid`) pulled directly into the right draw hand
    behind the right ear at `ATTACK 2 (Full Draw / 만작)` and releasing a flying arrow in `ATTACK 3 (발시)`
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
# ULTRA-CLEAN LOW-TRIANGLE SCULPTING HELPERS (RAW TRIS <= 890 -> ZERO DECIMATE!)
# ==============================================================================

def _set_all_smooth(obj: bpy.types.Object, smooth: bool = True) -> bpy.types.Object:
    if obj and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = smooth
    return obj


def _add_ridge_prism(
    name: str,
    size: Tuple[float, float, float],
    center: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    material: Optional[bpy.types.Material] = None,
) -> bpy.types.Object:
    """
    6-triangle 3D triangular-ridge relief strip (2 sloped front/side quads + 2 end caps, no hidden back)
    for crisp facial hair, chinstraps, collar strips, lapels, and belt buckle without wasting polygons.
    """
    bm = bmesh.new()
    hx, hy, hz = 0.5 * float(size[0]), 0.5 * float(size[1]), 0.5 * float(size[2])

    # Ridge runs along local Z (when sz >= sx) or local X (when sx > sz)
    if size[0] > size[2]:
        v_bl = bm.verts.new((-hx, +hy, -hz))
        v_br = bm.verts.new((+hx, +hy, -hz))
        v_tl = bm.verts.new((-hx, +hy, +hz))
        v_tr = bm.verts.new((+hx, +hy, +hz))
        v_fl = bm.verts.new((-hx * 0.88, -hy, 0.0))
        v_fr = bm.verts.new((+hx * 0.88, -hy, 0.0))
        bm.faces.new((v_bl, v_br, v_fr, v_fl))
        bm.faces.new((v_fl, v_fr, v_tr, v_tl))
        bm.faces.new((v_bl, v_fl, v_tl))
        bm.faces.new((v_br, v_tr, v_fr))
    else:
        v_bl = bm.verts.new((-hx, +hy, -hz))
        v_br = bm.verts.new((+hx, +hy, -hz))
        v_tl = bm.verts.new((-hx, +hy, +hz))
        v_tr = bm.verts.new((+hx, +hy, +hz))
        v_fb = bm.verts.new((0.0, -hy, -hz * 0.88))
        v_ft = bm.verts.new((0.0, -hy, +hz * 0.88))
        bm.faces.new((v_bl, v_fb, v_ft, v_tl))
        bm.faces.new((v_fb, v_br, v_tr, v_ft))
        bm.faces.new((v_bl, v_br, v_fb))
        bm.faces.new((v_tl, v_ft, v_tr))

    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rot_m, verts=list(bm.verts))
    return C.create_mesh_obj(name, bm, material=material)


def _loft_segment_profile(
    name: str,
    p0: Sequence[float],
    p1: Sequence[float],
    stations: Sequence[Tuple[float, float, float, int]],
    sides: int = 5,
    cap_start: bool = True,
    cap_end: bool = True,
    twist_rad: float = 0.0,
    offset_fn=None,
    materials: Optional[Sequence[bpy.types.Material]] = None,
    smooth: bool = True,
) -> bpy.types.Object:
    """Loft a clean low-triangle anatomical or costume segment along p0 -> p1."""
    bm = bmesh.new()
    v0 = Vector((float(p0[0]), float(p0[1]), float(p0[2])))
    v1 = Vector((float(p1[0]), float(p1[1]), float(p1[2])))
    axis = v1 - v0
    seg_len = max(1e-4, axis.length)
    w_dir = axis / seg_len

    ref = Vector((0.0, 1.0, 0.0)) if abs(w_dir.y) < 0.92 else Vector((0.0, 0.0, 1.0))
    u_dir = ref.cross(w_dir).normalized()
    v_dir = w_dir.cross(u_dir).normalized()

    n_s = max(3, int(sides))
    rings: List[List[bmesh.types.BMVert]] = []
    mat_indices: List[int] = []

    for t, rx, ry, m_idx in stations:
        c_pt = v0 + w_dir * (seg_len * float(t))
        if offset_fn is not None:
            c_pt = c_pt + offset_fn(float(t))
        loop: List[bmesh.types.BMVert] = []
        for si in range(n_s):
            ang = (2.0 * math.pi * si) / float(n_s) + twist_rad
            pt = c_pt + u_dir * (float(rx) * math.cos(ang)) + v_dir * (float(ry) * math.sin(ang))
            loop.append(bm.verts.new(pt))
        rings.append(loop)
        mat_indices.append(int(m_idx))

    for ri in range(len(rings) - 1):
        mi = mat_indices[ri]
        r_a, r_b = rings[ri], rings[ri + 1]
        for si in range(n_s):
            ns = (si + 1) % n_s
            bm.faces.new((r_a[si], r_a[ns], r_b[ns], r_b[si])).material_index = mi

    if cap_start and len(rings) > 0:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat_indices[0]
    if cap_end and len(rings) > 0:
        bm.faces.new(rings[-1]).material_index = mat_indices[-1]

    obj = C.create_mesh_obj(name, bm, material=materials)
    return _set_all_smooth(obj, smooth=smooth)


def _loft_polyline_tube(
    name: str,
    pts: Sequence[Tuple[float, float, float]],
    radii_xy: Sequence[Tuple[float, float]],
    mat_indices: Sequence[int],
    up_hint: Tuple[float, float, float] = (1.0, 0.0, 0.0),
    sides: int = 4,
    cap_ends: bool = True,
    closed_loop: bool = False,
    materials: Optional[Sequence[bpy.types.Material]] = None,
    smooth: bool = True,
) -> bpy.types.Object:
    """Loft a manifold multi-material cross-section along an open or closed 3D polyline."""
    bm = bmesh.new()
    vecs = [Vector(p) for p in pts]
    n_pts = len(vecs)
    n_s = max(3, int(sides))
    up_v = Vector(up_hint).normalized()

    rings: List[List[bmesh.types.BMVert]] = []
    for i, p in enumerate(vecs):
        if closed_loop:
            tang = (vecs[(i + 1) % n_pts] - vecs[(i - 1) % n_pts]).normalized()
        elif i == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif i == n_pts - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[i + 1] - vecs[i - 1]).normalized()

        side_u = up_v if abs(tang.dot(up_v)) < 0.92 else Vector((0.0, 1.0, 0.0))
        u_dir = (side_u - tang * side_u.dot(tang)).normalized()
        v_dir = tang.cross(u_dir).normalized()

        rx, ry = radii_xy[min(i, len(radii_xy) - 1)]
        loop = []
        for si in range(n_s):
            ang = (2.0 * math.pi * si) / float(n_s)
            pt = p + u_dir * (rx * math.cos(ang)) + v_dir * (ry * math.sin(ang))
            loop.append(bm.verts.new(pt))
        rings.append(loop)

    seg_count = n_pts if closed_loop else (n_pts - 1)
    for i in range(seg_count):
        ni = (i + 1) % n_pts
        mi = int(mat_indices[min(i, len(mat_indices) - 1)])
        ra, rb = rings[i], rings[ni]
        for si in range(n_s):
            ns = (si + 1) % n_s
            bm.faces.new((ra[si], ra[ns], rb[ns], rb[si])).material_index = mi

    if (not closed_loop) and cap_ends and rings:
        bm.faces.new(list(reversed(rings[0]))).material_index = int(mat_indices[0])
        bm.faces.new(rings[-1]).material_index = int(mat_indices[-1])

    obj = C.create_mesh_obj(name, bm, material=materials)
    return _set_all_smooth(obj, smooth=smooth)


def _build_jeonrip_and_plume(
    head_base: Vector,
    mat_hat: bpy.types.Material,
    mat_hat_rim: bpy.types.Material,
    mat_red: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> List[bpy.types.Object]:
    """
    Build an authentic Joseon `검은 전립` war hat (124 tris total):
      1) Distinct wide flat felt brim (`양태`, 32 tris)
      2) Distinct rounded charcoal-black felt crown (`모자`) + crimson band + small brass `정자` finial (64 tris)
      3) Silky draped crimson `붉은 상모` horsehair tassel cascading down over the rear-right brim (28 tris)
    """
    objs: List[bpy.types.Object] = []
    cx, cy = float(head_base.x), float(head_base.y) + 0.008
    bz = float(head_base.z) + 0.200
    tilt_x = math.radians(-6.0)

    def _xform_hat_pt(lx: float, ly: float, lz: float) -> Tuple[float, float, float]:
        ty = ly * math.cos(tilt_x) - lz * math.sin(tilt_x)
        tz = ly * math.sin(tilt_x) + lz * math.cos(tilt_x)
        return (cx + lx, cy + ty, bz + tz)

    segs = 8

    # Part A: Crisp Wide Flat Brim (`양태`, 2 quad bands = 32 tris, flat-shaded plane!)
    bm_brim = bmesh.new()
    brim_prof = [
        (0.112, 0.120, -0.003, 0),  # underside inner -> outer underside
        (0.226, 0.234, +0.002, 0),  # wide brim rim -> top flat brim plane
        (0.116, 0.124, +0.014, 0),  # inner crown seat
    ]
    b_rings: List[List[bmesh.types.BMVert]] = []
    for rx, ry, dz, _ in brim_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm_brim.verts.new(_xform_hat_pt(rx * math.cos(th), ry * math.sin(th), dz)))
        b_rings.append(row)

    for ri in range(len(b_rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm_brim.faces.new((b_rings[ri][i], b_rings[ri][ni], b_rings[ri + 1][ni], b_rings[ri + 1][i])).material_index = 0

    brim_obj = C.create_mesh_obj("jeonrip_brim", bm_brim, material=[mat_hat, mat_hat_rim])
    _set_all_smooth(brim_obj, False)
    objs.append(brim_obj)

    # Part B: Deep Charcoal-Black Felt Rounded Crown (`모자`) + Crimson Band + Small Brass `정자` Finial (64 tris)
    bm_crown = bmesh.new()
    # Keep 0 (charcoal-black felt) all the way up to r=0.032m so ONLY the small top finial is brass (2)!
    crown_prof = [
        (0.119, 0.127, +0.012, 1),  # crimson silk band bottom -> band top
        (0.120, 0.128, +0.032, 0),  # dark felt lower crown wall
        (0.104, 0.110, +0.092, 0),  # dark felt upper rounded dome
        (0.034, 0.036, +0.132, 2),  # small brass `정자` finial base collar
        (0.022, 0.022, +0.156, 2),  # small brass `정자` finial bead
    ]
    c_rings: List[List[bmesh.types.BMVert]] = []
    for rx, ry, dz, _ in crown_prof:
        row = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / float(segs)
            row.append(bm_crown.verts.new(_xform_hat_pt(rx * math.cos(th), ry * math.sin(th), dz)))
        c_rings.append(row)

    apex = bm_crown.verts.new(_xform_hat_pt(0.0, 0.0, +0.178))
    for ri in range(len(c_rings) - 1):
        mi = crown_prof[ri][3]
        for i in range(segs):
            ni = (i + 1) % segs
            bm_crown.faces.new((c_rings[ri][i], c_rings[ri][ni], c_rings[ri + 1][ni], c_rings[ri + 1][i])).material_index = mi
    for i in range(segs):
        ni = (i + 1) % segs
        bm_crown.faces.new((c_rings[-1][i], c_rings[-1][ni], apex)).material_index = 2

    crown_obj = C.create_mesh_obj("jeonrip_crown", bm_crown, material=[mat_hat, mat_red, mat_gold])
    _set_all_smooth(crown_obj, True)
    objs.append(crown_obj)

    # Part C: Draped Crimson `붉은 상모` Horsehair Tassel (5 stations, sides=4 => 36 tris)
    tassel_pts = [
        _xform_hat_pt(-0.006, +0.016, +0.142),
        _xform_hat_pt(-0.052, +0.082, +0.122),
        _xform_hat_pt(-0.098, +0.156, +0.068),
        _xform_hat_pt(-0.124, +0.208, -0.018),
        _xform_hat_pt(-0.114, +0.206, -0.112),
    ]
    tassel_rad = [
        (0.012, 0.010),
        (0.025, 0.016),
        (0.030, 0.018),
        (0.024, 0.015),
        (0.007, 0.006),
    ]
    objs.append(_loft_polyline_tube(
        "sangmo_tassel",
        pts=tassel_pts,
        radii_xy=tassel_rad,
        mat_indices=[0] * len(tassel_pts),
        up_hint=(1.0, 0.0, 0.0),
        sides=4,
        cap_ends=True,
        materials=[mat_red],
        smooth=True,
    ))

    return objs


def _build_head_and_face(
    h0: Vector,
    h1: Vector,
    mat_skin: bpy.types.Material,
    mat_hair: bpy.types.Material,
) -> List[bpy.types.Object]:
    """Sculpt Korean archer head, jawline, mustache, goatee beard, eyebrows, and `갓끈` chinstrap (88 tris)."""
    objs: List[bpy.types.Object] = []
    head_obj = _loft_segment_profile(
        "head_face",
        h0,
        h1,
        stations=[
            (-0.08, 0.056, 0.058, 0),
            (0.22, 0.076, 0.082, 0),
            (0.56, 0.095, 0.102, 0),
            (0.92, 0.084, 0.088, 1),
        ],
        sides=6,
        cap_start=False,
        cap_end=True,
        materials=[mat_skin, mat_hair],
        smooth=True,
    )
    objs.append(head_obj)

    cx, cy, cz = float(h0.x), float(h0.y), float(h0.z)
    objs.append(_add_ridge_prism(
        "nose",
        size=(0.024, 0.026, 0.042),
        center=(cx, cy - 0.098, cz + 0.118),
        rot_deg=(-12.0, 0.0, 0.0),
        material=mat_skin,
    ))

    for sx, tag in ((-1.0, "R"), (+1.0, "L")):
        objs.append(_add_ridge_prism(
            f"mustache_{tag}",
            size=(0.044, 0.016, 0.016),
            center=(cx + sx * 0.022, cy - 0.095, cz + 0.084),
            rot_deg=(0.0, sx * 18.0, sx * -8.0),
            material=mat_hair,
        ))
        objs.append(_add_ridge_prism(
            f"brow_{tag}",
            size=(0.034, 0.014, 0.012),
            center=(cx + sx * 0.034, cy - 0.095, cz + 0.142),
            rot_deg=(0.0, sx * -7.0, 0.0),
            material=mat_hair,
        ))
        objs.append(_add_ridge_prism(
            f"chinstrap_{tag}",
            size=(0.014, 0.016, 0.142),
            center=(cx + sx * 0.078, cy - 0.028, cz + 0.112),
            rot_deg=(10.0, sx * -21.0, 0.0),
            material=mat_hair,
        ))

    objs.append(_add_ridge_prism(
        "goatee_beard",
        size=(0.038, 0.024, 0.042),
        center=(cx, cy - 0.088, cz + 0.048),
        rot_deg=(14.0, 0.0, 0.0),
        material=mat_hair,
    ))
    return objs


def _build_torso_kwaeja(
    bmap: Dict[str, Tuple[Vector, Vector]],
    mat_kwaeja: bpy.types.Material,
    mat_trim: bpy.types.Material,
    mat_tunic: bpy.types.Material,
    mat_leather: bpy.types.Material,
    mat_gold: bpy.types.Material,
) -> Tuple[List[bpy.types.Object], List[bpy.types.Object], List[bpy.types.Object]]:
    """
    Build the historical deep indigo-navy (`짙은 남색`) sleeveless `쾌자` over white `바지저고리`
    with snug hip-hugging split skirt flaps (`자락`) and zero wasted hidden faces.
    """
    deform_objs: List[bpy.types.Object] = []
    chest_rigid: List[bpy.types.Object] = []
    pelvis_rigid: List[bpy.types.Object] = []

    pel_h, pel_t = bmap["Pelvis"]
    sp_h, _ = bmap["Spine"]
    _, ch_t = bmap["Chest"]

    # Deep white `바지` seat/hip block eliminating any groin/hip gap in wide stances -> rigid to Pelvis
    pelvis_rigid.append(_loft_segment_profile(
        "pelvis_baji_core",
        pel_h - Vector((0.0, 0.0, 0.13)),
        pel_t + Vector((0.0, 0.0, 0.02)),
        stations=[
            (0.00, 0.168, 0.126, 0),
            (0.50, 0.176, 0.132, 0),
            (1.00, 0.154, 0.118, 0),
        ],
        sides=6,
        cap_start=False,
        cap_end=False,
        materials=[mat_tunic],
    ))

    # Main deep-navy `쾌자` torso (40 tris)
    deform_objs.append(_loft_segment_profile(
        "torso_kwaeja",
        sp_h - Vector((0.0, 0.0, 0.02)),
        ch_t + Vector((0.0, 0.0, 0.015)),
        stations=[
            (0.00, 0.162, 0.126, 0),
            (0.42, 0.204, 0.144, 0),
            (0.80, 0.238, 0.150, 0),
            (1.00, 0.094, 0.088, 2),
        ],
        sides=6,
        cap_start=False,
        cap_end=True,
        materials=[mat_kwaeja, mat_trim, mat_tunic],
    ))

    z_chest_mid = 0.5 * (sp_h.z + ch_t.z)
    for sx, tag in ((-1.0, "R"), (+1.0, "L")):
        chest_rigid.append(_add_ridge_prism(
            f"dongjeong_collar_{tag}",
            size=(0.034, 0.024, 0.21),
            center=(sx * 0.044, -0.124, ch_t.z - 0.085),
            rot_deg=(15.0, sx * -22.0, sx * 8.0),
            material=mat_tunic,
        ))
        chest_rigid.append(_add_ridge_prism(
            f"kwaeja_lapel_{tag}",
            size=(0.036, 0.022, 0.26),
            center=(sx * 0.068, -0.134, ch_t.z - 0.115),
            rot_deg=(12.0, sx * -18.0, sx * 6.0),
            material=mat_trim,
        ))
        chest_rigid.append(_add_ridge_prism(
            f"kwaeja_armhole_{tag}",
            size=(0.034, 0.146, 0.136),
            center=(sx * 0.212, -0.004, ch_t.z - 0.082),
            rot_deg=(0.0, sx * -6.0, 0.0),
            material=mat_trim,
        ))

    chest_rigid.append(_add_ridge_prism(
        "kwaeja_center_placket",
        size=(0.034, 0.020, 0.18),
        center=(0.0, -0.140, z_chest_mid - 0.05),
        material=mat_trim,
    ))

    # Snugly draped split `쾌자` coat-skirt (`자락`, 44 tris)
    bm_sk = bmesh.new()
    z_top = sp_h.z + 0.01
    z_band = pel_h.z - 0.195
    z_hem = pel_h.z - 0.235
    n_arc = 7
    ang_start = math.radians(-73.0)
    ang_end = math.radians(253.0)
    skirt_levels = [
        (z_top, 0.168, 0.134),
        (z_band, 0.226, 0.168),
        (z_hem, 0.234, 0.174),
    ]
    outer_rows: List[List[bmesh.types.BMVert]] = []
    for zz, rx, ry in skirt_levels:
        o_row = []
        for k in range(n_arc):
            ang = ang_start + (ang_end - ang_start) * (k / float(n_arc - 1))
            o_row.append(bm_sk.verts.new((rx * math.cos(ang), ry * math.sin(ang), zz)))
        outer_rows.append(o_row)

    hem_inner = []
    for k in range(n_arc):
        ang = ang_start + (ang_end - ang_start) * (k / float(n_arc - 1))
        hem_inner.append(bm_sk.verts.new((0.182 * math.cos(ang), 0.136 * math.sin(ang), z_hem + 0.008)))

    for li in range(len(skirt_levels) - 1):
        is_hem_band = (li == len(skirt_levels) - 2)
        for k in range(n_arc - 1):
            is_front_trim = (k == 0 or k == n_arc - 2)
            mi = 1 if (is_hem_band or is_front_trim) else 0
            bm_sk.faces.new((
                outer_rows[li][k], outer_rows[li][k + 1],
                outer_rows[li + 1][k + 1], outer_rows[li + 1][k],
            )).material_index = mi

    for k in range(n_arc - 1):
        bm_sk.faces.new((
            hem_inner[k], hem_inner[k + 1],
            outer_rows[-1][k + 1], outer_rows[-1][k],
        )).material_index = 1

    for end_k, flip in ((0, False), (n_arc - 1, True)):
        ang = ang_start if end_k == 0 else ang_end
        in_top = bm_sk.verts.new((0.145 * math.cos(ang), 0.112 * math.sin(ang), z_top))
        in_bot = hem_inner[end_k]
        q1 = (in_top, outer_rows[0][end_k], outer_rows[1][end_k], in_bot)
        bm_sk.faces.new(tuple(reversed(q1)) if flip else q1).material_index = 1
        t2 = (in_bot, outer_rows[1][end_k], outer_rows[2][end_k])
        bm_sk.faces.new(tuple(reversed(t2)) if flip else t2).material_index = 1

    skirt_obj = C.create_mesh_obj("kwaeja_split_skirt", bm_sk, material=[mat_kwaeja, mat_trim])
    _set_all_smooth(skirt_obj, True)
    deform_objs.append(skirt_obj)

    # Waist cloth sash + dark leather military belt (`혁대`, 24 tris) + gold front buckle (6 tris)
    z_belt = sp_h.z + 0.015
    pelvis_rigid.append(_loft_segment_profile(
        "waist_sash_belt",
        (0.0, -0.004, z_belt - 0.042),
        (0.0, -0.004, z_belt + 0.040),
        stations=[
            (0.00, 0.176, 0.142, 0),
            (0.32, 0.184, 0.148, 1),
            (1.00, 0.178, 0.144, 1),
        ],
        sides=6,
        cap_start=False,
        cap_end=False,
        materials=[mat_trim, mat_leather],
    ))
    pelvis_rigid.append(_add_ridge_prism(
        "belt_buckle",
        size=(0.058, 0.026, 0.052),
        center=(0.0, -0.148, z_belt),
        material=mat_gold,
    ))

    # Diagonal brown leather quiver strap (`멜빵`, 30 tris)
    strap_pts = [
        (+0.160, -0.010, ch_t.z - 0.005),
        (+0.035, -0.150, ch_t.z - 0.160),
        (-0.178, -0.055, z_belt - 0.025),
        (-0.155, +0.125, z_belt - 0.015),
        (+0.065, +0.136, ch_t.z - 0.130),
    ]
    chest_rigid.append(_loft_polyline_tube(
        "quiver_cross_strap",
        pts=strap_pts,
        radii_xy=[(0.019, 0.011)] * len(strap_pts),
        mat_indices=[0] * len(strap_pts),
        up_hint=(0.0, 0.0, 1.0),
        sides=3,
        cap_ends=False,
        closed_loop=True,
        materials=[mat_leather],
        smooth=True,
    ))

    return deform_objs, chest_rigid, pelvis_rigid


def _build_limbs_and_boots(
    bmap: Dict[str, Tuple[Vector, Vector]],
    mat_tunic: bpy.types.Material,
    mat_leather: bpy.types.Material,
    mat_legging: bpy.types.Material,
    mat_skin: bpy.types.Material,
) -> Dict[str, List[bpy.types.Object]]:
    """
    Build puffed Joseon `바지저고리` sleeves & trousers, dark leather bracers (`가죽 팔찌`),
    hands, `행전`, and `목화` boots, grouped by exact limb bone so forearm bones NEVER
    bleed skinning weights onto thigh/hip trousers!
    """
    bone_parts: Dict[str, List[bpy.types.Object]] = {
        "L_UpperArm": [], "R_UpperArm": [],
        "L_ForeArm": [], "R_ForeArm": [],
        "L_Thigh": [], "R_Thigh": [],
        "L_Calf": [], "R_Calf": [],
    }

    for side in ("L", "R"):
        sx = +1.0 if side == "L" else -1.0
        ua_h, ua_t = bmap[f"{side}_UpperArm"]
        fa_h, fa_t = bmap[f"{side}_ForeArm"]
        th_h, th_t = bmap[f"{side}_Thigh"]
        ca_h, ca_t = bmap[f"{side}_Calf"]

        ua_in = ua_h + Vector((-sx * 0.044, 0.0, +0.024))
        bone_parts[f"{side}_UpperArm"].append(_loft_segment_profile(
            f"{side}_upper_sleeve",
            ua_in,
            ua_t,
            stations=[
                (0.00, 0.068, 0.068, 0),
                (0.55, 0.086, 0.086, 0),
                (1.14, 0.064, 0.064, 0),
            ],
            sides=5,
            cap_start=False,
            cap_end=True,
            materials=[mat_tunic],
        ))

        bone_parts[f"{side}_ForeArm"].append(_loft_segment_profile(
            f"{side}_forearm_bracer_hand",
            fa_h,
            fa_t,
            stations=[
                (-0.14, 0.062, 0.062, 0),
                (0.32, 0.078, 0.078, 1),
                (0.86, 0.048, 0.050, 2),
                (1.20, 0.050, 0.058, 2),
            ],
            sides=5,
            cap_start=False,
            cap_end=True,
            materials=[mat_tunic, mat_leather, mat_skin],
        ))

        bone_parts[f"{side}_Thigh"].append(_loft_segment_profile(
            f"{side}_thigh_baji",
            th_h,
            th_t,
            stations=[
                (-0.20, 0.092, 0.092, 0),
                (0.48, 0.104, 0.102, 0),
                (1.12, 0.078, 0.078, 0),
            ],
            sides=5,
            cap_start=False,
            cap_end=True,
            materials=[mat_tunic],
        ))

        bone_parts[f"{side}_Calf"].append(_loft_segment_profile(
            f"{side}_calf_haengjeon",
            ca_h,
            ca_t,
            stations=[
                (-0.14, 0.074, 0.074, 0),
                (0.32, 0.084, 0.084, 1),
                (1.02, 0.052, 0.055, 2),
            ],
            sides=5,
            cap_start=False,
            cap_end=False,
            materials=[mat_tunic, mat_legging, mat_leather],
        ))

        ax, ay = float(ca_t.x), float(ca_t.y)
        bm_b = bmesh.new()
        sole_pts = [
            (-0.048, +0.052), (+0.048, +0.052),
            (+0.050, -0.065), (0.000, -0.156), (-0.050, -0.065),
        ]
        r_bot, r_mid, r_top = [], [], []
        for bx, by in sole_pts:
            toe_lift = 0.012 if by < -0.13 else 0.0
            r_bot.append(bm_b.verts.new((ax + bx, ay + by, 0.0 + toe_lift)))
            r_mid.append(bm_b.verts.new((ax + bx * 1.03, ay + by * 1.01, 0.024 + toe_lift)))
            z_up = 0.092 if by > -0.03 else (0.062 if by > -0.11 else 0.048 + toe_lift)
            r_top.append(bm_b.verts.new((ax + bx * 0.86, ay + by * 0.94 + 0.006, z_up)))

        nb = len(sole_pts)
        for i in range(nb):
            ni = (i + 1) % nb
            bm_b.faces.new((r_bot[i], r_bot[ni], r_mid[ni], r_mid[i])).material_index = 1
            bm_b.faces.new((r_mid[i], r_mid[ni], r_top[ni], r_top[i])).material_index = 0
        bm_b.faces.new(list(reversed(r_bot))).material_index = 1

        boot_obj = C.create_mesh_obj(f"{side}_mokhwa_boot", bm_b, material=[mat_leather, mat_legging])
        _set_all_smooth(boot_obj, False)
        bone_parts[f"{side}_Calf"].append(boot_obj)

    return bone_parts


def _build_gakgung_bow_and_string(
    wl_head: Vector,
    mat_birch_limb: bpy.types.Material,
    mat_dark_horn: bpy.types.Material,
    mat_siyah_wood: bpy.types.Material,
    mat_string: bpy.types.Material,
) -> Tuple[bpy.types.Object, bpy.types.Object, Vector]:
    """
    Build an UNDECIMATED smooth 15-station Korean composite double-recurve/reflex `각궁` (`복합 만곡궁`)
    featuring a compact dark wrapped grip (`줌통`), deep graceful curved horn/birchbark limbs (`궁체`),
    and sweeping reflexed mulberry/bamboo `고자` tips — plus an intact 3-station deformable 3D bowstring!
    """
    gx, gy, gz = float(wl_head.x) + 0.008, float(wl_head.y) - 0.016, float(wl_head.z) - 0.028
    pitch_rest = math.radians(15.0)

    def _bow_pt(along_s: float, belly_d: float) -> Tuple[float, float, float]:
        dy = -along_s * math.cos(pitch_rest) - belly_d * math.sin(pitch_rest)
        dz = +along_s * math.sin(pitch_rest) - belly_d * math.cos(pitch_rest)
        return (gx, gy + dy, gz + dz)

    # 8 stations per half-limb => 15 stations total (sides=3 => 86 tris, 100% undecimated!)
    half_prof = [
        (0.000, +0.020, (0.018, 0.024), 1),  # compact dark wrapped grip center (`줌통`)
        (0.060, +0.038, (0.017, 0.022), 0),  # grip-to-limb transition
        (0.155, +0.088, (0.016, 0.020), 0),  # smooth inner limb rise
        (0.255, +0.128, (0.015, 0.019), 0),  # deep curved horn/birchbark belly (`아치형 궁체`)
        (0.350, +0.112, (0.014, 0.017), 1),  # outer curve approaching `고자목` knee
        (0.435, +0.044, (0.013, 0.016), 2),  # recurve inflection into mulberry/bamboo `고자`
        (0.510, -0.046, (0.012, 0.015), 2),  # reflexed outer `고자잎` tip
        (0.568, -0.114, (0.010, 0.012), 1),  # dark horn string nock (`양냥고자`)
    ]

    full_pts: List[Tuple[float, float, float]] = []
    full_rad: List[Tuple[float, float]] = []
    full_mat: List[int] = []

    for s_val, b_val, r_xy, m_i in reversed(half_prof[1:]):
        full_pts.append(_bow_pt(-s_val, b_val))
        full_rad.append(r_xy)
        full_mat.append(m_i)
    for s_val, b_val, r_xy, m_i in half_prof:
        full_pts.append(_bow_pt(+s_val, b_val))
        full_rad.append(r_xy)
        full_mat.append(m_i)

    bow_obj = _loft_polyline_tube(
        "joseon_gakgung_bow",
        pts=full_pts,
        radii_xy=full_rad,
        mat_indices=full_mat,
        up_hint=(1.0, 0.0, 0.0),
        sides=3,
        cap_ends=True,
        materials=[mat_birch_limb, mat_dark_horn, mat_siyah_wood],
        smooth=True,
    )

    p_low = Vector(_bow_pt(-0.555, -0.106))
    p_up = Vector(_bow_pt(+0.555, -0.106))
    # Subtle 5mm resting nock offset at midpoint ensures non-collinear ring & clean V-draw!
    p_mid = Vector(_bow_pt(0.0, -0.111))

    string_obj = _loft_polyline_tube(
        "gakgung_bowstring",
        pts=[tuple(p_low), tuple(p_mid), tuple(p_up)],
        radii_xy=[(0.0092, 0.0092), (0.0100, 0.0100), (0.0092, 0.0092)],
        mat_indices=[0, 0, 0],
        up_hint=(1.0, 0.0, 0.0),
        sides=3,
        cap_ends=True,
        materials=[mat_string],
        smooth=True,
    )
    return bow_obj, string_obj, p_mid


def _build_single_arrow(
    name: str,
    nock_pos: Vector,
    tip_pos: Vector,
    mat_bamboo: bpy.types.Material,
    mat_feather: bpy.types.Material,
    mat_steel: bpy.types.Material,
    include_head: bool = True,
) -> bpy.types.Object:
    """Build a crisp low-triangle Korean bamboo arrow (`14-18` tris) with crossed white fletching vanes."""
    bm = bmesh.new()
    v0 = Vector(nock_pos)
    v1 = Vector(tip_pos)
    axis = v1 - v0
    L = max(0.05, axis.length)
    w = axis / L
    ref = Vector((0.0, 0.0, 1.0)) if abs(w.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = ref.cross(w).normalized()
    v = w.cross(u).normalized()

    s_end = L * (0.86 if include_head else 1.0)
    r_sh = 0.0092
    b_ring, t_ring = [], []
    for k in range(3):
        ang = (2.0 * math.pi * k) / 3.0
        off = u * (r_sh * math.cos(ang)) + v * (r_sh * math.sin(ang))
        b_ring.append(bm.verts.new(v0 + off))
        t_ring.append(bm.verts.new(v0 + w * s_end + off * 0.92))
    for k in range(3):
        nk = (k + 1) % 3
        bm.faces.new((b_ring[k], b_ring[nk], t_ring[nk], t_ring[k])).material_index = 0
    bm.faces.new(list(reversed(b_ring))).material_index = 0

    if include_head:
        h_base = v0 + w * (s_end - 0.005)
        hw = 0.025
        hb = [
            bm.verts.new(h_base + u * hw),
            bm.verts.new(h_base - u * (0.5 * hw) + v * (0.65 * hw)),
            bm.verts.new(h_base - u * (0.5 * hw) - v * (0.65 * hw)),
        ]
        apex = bm.verts.new(v1)
        for k in range(3):
            nk = (k + 1) % 3
            bm.faces.new((hb[k], hb[nk], apex)).material_index = 2
    else:
        bm.faces.new(t_ring).material_index = 0

    f_z0 = 0.010
    f_z1 = min(L * 0.50, 0.130)
    f_out = 0.032
    for ang in (0.35, 0.35 + 0.5 * math.pi):
        f_dir = u * math.cos(ang) + v * math.sin(ang)
        n_dir = w.cross(f_dir).normalized() * 0.0024
        pts_vane = (
            v0 + w * (f_z0 + 0.010) + f_dir * f_out,
            v0 + w * (f_z1 - 0.016) + f_dir * (f_out * 0.72),
            v0 + w * (f_z1 - 0.016) - f_dir * (f_out * 0.72),
            v0 + w * (f_z0 + 0.010) - f_dir * f_out,
        )
        va = [bm.verts.new(p + n_dir) for p in pts_vane]
        vb = [bm.verts.new(p - n_dir) for p in reversed(pts_vane)]
        bm.faces.new(va).material_index = 1
        bm.faces.new(vb).material_index = 1

    mats = [mat_bamboo, mat_feather, mat_steel] if include_head else [mat_bamboo, mat_feather]
    return C.create_mesh_obj(name, bm, material=mats)


def _build_donggae_quiver_and_arrows(
    q_head: Vector,
    q_tail: Vector,
    belt_z: float,
    mat_leather: bpy.types.Material,
    mat_gold: bpy.types.Material,
    mat_bamboo: bpy.types.Material,
    mat_feather: bpy.types.Material,
    mat_steel: bpy.types.Material,
) -> Tuple[List[bpy.types.Object], bpy.types.Object, Vector, Vector]:
    """
    Build the traditional Joseon `허리 동개 화살통` slung cleanly at the right waist/rear-hip
    with brass fittings, belt hanger strap, and white-feathered bamboo arrows.
    """
    quiver_objs: List[bpy.types.Object] = []
    axis = (q_tail - q_head).normalized()
    q_bot = q_head - axis * 0.12
    q_mouth = q_tail + axis * 0.04

    quiver_case = _loft_segment_profile(
        "donggae_quiver_case",
        q_bot,
        q_mouth,
        stations=[
            (0.00, 0.046, 0.036, 1),  # brass bottom end-cap
            (0.14, 0.052, 0.042, 0),  # dark leather body
            (0.50, 0.058, 0.046, 1),  # brass waist suspension band
            (0.60, 0.058, 0.046, 0),  # leather upper body
            (0.92, 0.064, 0.050, 1),  # brass mouth collar
        ],
        sides=5,
        cap_start=True,
        cap_end=True,
        materials=[mat_leather, mat_gold],
        smooth=True,
    )
    quiver_objs.append(quiver_case)

    q_mid = q_bot.lerp(q_mouth, 0.48)
    quiver_objs.append(_add_ridge_prism(
        "quiver_belt_hanger",
        size=(0.022, 0.030, max(0.06, belt_z - q_mid.z + 0.04)),
        center=(0.5 * (q_mid.x - 0.165), q_mid.y * 0.72, 0.5 * (q_mid.z + belt_z)),
        rot_deg=(-12.0, 14.0, 0.0),
        material=mat_leather,
    ))

    static_offsets = [
        Vector((+0.016, +0.010, +0.016)),
        Vector((-0.016, -0.008, -0.012)),
    ]
    for idx, off in enumerate(static_offsets):
        nock_p = q_mouth + axis * (0.165 + 0.022 * idx) + off
        tip_p = q_mouth - axis * 0.08 + off * 0.5
        quiver_objs.append(_build_single_arrow(
            f"quiver_arrow_{idx}",
            nock_pos=nock_p,
            tip_pos=tip_p,
            mat_bamboo=mat_bamboo,
            mat_feather=mat_feather,
            mat_steel=mat_steel,
            include_head=False,
        ))

    # Hero arrow: 0.36m rest length stays 100% enclosed inside the 0.44m quiver case;
    # scales ~1.95x along bone Y in Attack frames 4..14 to span full 0.70m draw!
    hero_nock = q_mouth + axis * 0.18 + Vector((0.002, 0.014, +0.002))
    hero_tip = hero_nock - axis * 0.36
    hero_arrow = _build_single_arrow(
        "hero_shot_arrow",
        nock_pos=hero_nock,
        tip_pos=hero_tip,
        mat_bamboo=mat_bamboo,
        mat_feather=mat_feather,
        mat_steel=mat_steel,
        include_head=True,
    )

    return quiver_objs, hero_arrow, hero_nock, hero_tip


def _solve_attack_string_and_arrow_at_frame(
    arm_obj: bpy.types.Object,
    atk_kfs: dict,
    frame: int,
    pull_to_right_hand: bool = True,
    arrow_mode: str = "drawn",
    release_ahead_m: float = 0.22,
    fallback_dir: Optional[Vector] = None,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], Vector, float]:
    """
    Evaluate `atk_kfs` arm/body pose at `frame`, compute exact local `BowString_Mid.location`
    locking the bowstring midpoint into the right draw hand, AND compute exact PoseBone
    `(rot_deg, loc_xyz)` on `Arrow` (parented to `Quiver` so it moves naturally with the quiver
    in Idle/Move/Die!) via `(arm_obj.matrix_world @ pb_arrow.matrix).inverted() @ target_world`!
    """
    prev_mutes = []
    if arm_obj.animation_data:
        arm_obj.animation_data.action = None
        for tr in arm_obj.animation_data.nla_tracks:
            prev_mutes.append((tr, tr.mute))
            tr.mute = True
    arm_obj.data.pose_position = "POSE"

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    for bname, kflist in atk_kfs.items():
        if bname in ("Arrow", "BowString_Mid"):
            continue
        pb = arm_obj.pose.bones.get(bname)
        if pb is None:
            continue
        chosen = None
        for entry in kflist:
            if int(entry[0]) == frame:
                chosen = entry
                break
        if chosen is None:
            continue
        rdeg = chosen[1]
        pb.rotation_euler = (
            math.radians(float(rdeg[0])),
            math.radians(float(rdeg[1])),
            math.radians(float(rdeg[2])),
        )
        if len(chosen) >= 3 and chosen[2] is not None:
            pb.location = tuple(float(v) for v in chosen[2])

    bpy.context.view_layer.update()

    bow_grip_w = (arm_obj.matrix_world @ arm_obj.pose.bones["Weapon_L"].head).copy()
    r_fa = arm_obj.pose.bones["R_ForeArm"]
    draw_hand_w = (arm_obj.matrix_world @ (r_fa.head.lerp(r_fa.tail, 1.06))).copy()

    if pull_to_right_hand:
        pb_str = arm_obj.pose.bones["BowString_Mid"]
        str_world_mat = arm_obj.matrix_world @ pb_str.matrix
        local_delta = str_world_mat.inverted() @ draw_hand_w
        str_loc = (round(float(local_delta.x), 4), round(float(local_delta.y), 4), round(float(local_delta.z), 4))
    else:
        str_loc = (0.0, 0.0, 0.0)

    if arrow_mode == "drawn":
        aim_dir = (bow_grip_w + Vector((0.0, 0.0, 0.02)) - draw_hand_w).normalized()
        world_nock = draw_hand_w
        draw_span = (bow_grip_w - draw_hand_w).length
    else:
        aim_dir = fallback_dir.normalized() if fallback_dir is not None else Vector((0.46, -0.89, 0.02)).normalized()
        world_nock = bow_grip_w + aim_dir * float(release_ahead_m)
        draw_span = 0.54

    y_axis = aim_dir
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(y_axis.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x_axis = up_ref.cross(y_axis).normalized()
    z_axis = x_axis.cross(y_axis).normalized()
    target_world = Matrix((
        (x_axis.x, y_axis.x, z_axis.x, world_nock.x),
        (x_axis.y, y_axis.y, z_axis.y, world_nock.y),
        (x_axis.z, y_axis.z, z_axis.z, world_nock.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    pb_arr = arm_obj.pose.bones["Arrow"]
    arr_default_world = arm_obj.matrix_world @ pb_arr.matrix
    basis = arr_default_world.inverted() @ target_world
    loc = basis.to_translation()
    eul = basis.to_euler("XYZ")
    arr_rot = (round(math.degrees(eul.x), 3), round(math.degrees(eul.y), 3), round(math.degrees(eul.z), 3))
    arr_loc = (round(float(loc.x), 4), round(float(loc.y), 4), round(float(loc.z), 4))

    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    for tr, m_state in prev_mutes:
        tr.mute = m_state
    bpy.context.view_layer.update()
    return str_loc, arr_rot, arr_loc, aim_dir, draw_span


# ==============================================================================
# MAIN ASSET BUILDER
# ==============================================================================

def build_ranger(out_glb_path: str, out_sheet_path: Optional[str] = None) -> dict:
    C.reset_scene()
    max_tris = C.get_asset_max_tris("ranger")

    # 1. Historical Joseon Gakgung Archer PBR Palette
    mat_hat = C.get_pbr_material("jeonrip_felt", suffix="black_felt", hex="#1F2229", roughness=0.78)
    mat_hat_rim = C.get_pbr_material("jeonrip_felt", suffix="brim_trim", hex="#423334", roughness=0.68)
    mat_red = C.get_pbr_material("dancheong_red", suffix="sangmo", hex="#C92A26", roughness=0.52)
    mat_gold = C.get_pbr_material("dancheong_gold", suffix="finial", hex="#E6B64E", metallic=0.90, roughness=0.26)
    mat_skin = C.get_pbr_material("skin_human", suffix="joseon", hex="#D8A787", roughness=0.56)
    mat_hair = C.get_pbr_material("ash_charcoal", suffix="beard", hex="#221E1C", roughness=0.82)
    mat_kwaeja = C.get_pbr_material("joseon_indigo_vest", suffix="deep_navy", hex="#1E3156", roughness=0.76)
    mat_trim = C.get_pbr_material("joseon_indigo_vest", suffix="slate_trim", hex="#5274A8", roughness=0.68)
    mat_tunic = C.get_pbr_material("joseon_white_tunic", suffix="baji", hex="#E6E0D1", roughness=0.78)
    mat_leather = C.get_pbr_material("dark_leather", suffix="gear", hex="#5A3821", roughness=0.50)
    mat_legging = C.get_pbr_material("dark_granite", suffix="haengjeon", hex="#4B4844", roughness=0.78)
    mat_birch_limb = C.get_pbr_material("red_pine_timber", suffix="gakgung_birch", hex="#7E5332", roughness=0.44)
    mat_dark_horn = C.get_pbr_material("dark_leather", suffix="gakgung_horn", hex="#33231D", roughness=0.40)
    mat_siyah_wood = C.get_pbr_material("bamboo_shaft", suffix="gakgung_goja", hex="#B7985E", roughness=0.46)
    mat_bamboo = C.get_pbr_material("bamboo_shaft", suffix="arrow", hex="#CCB56E", roughness=0.50)
    mat_feather = C.get_pbr_material("feather_white", suffix="fletch", hex="#F4F0E6", roughness=0.72)
    mat_string = C.custom_pbr_material(
        name="mat_hemp_bowstring",
        base_hex="#FAF5E8",
        metallic=0.0,
        roughness=0.58,
        color_var=0.05,
        bump_strength=0.03,
        emission_hex="#FFF6E0",
        emission_strength=0.42,
        ao_mix=0.0,
    )
    mat_steel = C.get_pbr_material("katana_steel", suffix="arrowhead", hex="#CED5DE", metallic=0.92, roughness=0.22)

    # 2. Define 18-bone Skeleton
    base_bones = list(C.HUMANOID_15_BONES(scale_h=1.72, width_mult=0.76, hunch_deg=1.0))
    bmap: Dict[str, Tuple[Vector, Vector]] = {
        bname: (Vector(h), Vector(t)) for bname, h, t, _, _ in base_bones
    }

    all_parts: List[bpy.types.Object] = []

    head_parts = _build_head_and_face(bmap["Head"][0], bmap["Head"][1], mat_skin, mat_hair)
    hat_parts = _build_jeonrip_and_plume(bmap["Head"][0], mat_hat, mat_hat_rim, mat_red, mat_gold)
    C.tag_rigid_bone(head_parts + hat_parts, "Head")
    all_parts.extend(head_parts + hat_parts)

    torso_deform, chest_rigid, pelvis_rigid = _build_torso_kwaeja(
        bmap, mat_kwaeja, mat_trim, mat_tunic, mat_leather, mat_gold
    )
    C.tag_rigid_bone(chest_rigid, "Chest")
    C.tag_rigid_bone(pelvis_rigid, "Pelvis")
    all_parts.extend(torso_deform + chest_rigid + pelvis_rigid)

    limb_map = _build_limbs_and_boots(
        bmap, mat_tunic, mat_leather, mat_legging, mat_skin
    )
    for bname, pobjs in limb_map.items():
        C.tag_rigid_bone(pobjs, bname)
        all_parts.extend(pobjs)

    bow_obj, string_obj, str_mid_pt = _build_gakgung_bow_and_string(
        bmap["Weapon_L"][0], mat_birch_limb, mat_dark_horn, mat_siyah_wood, mat_string
    )
    C.tag_rigid_bone(bow_obj, "Weapon_L")
    C.tag_rigid_bone(string_obj, "Weapon_L")
    all_parts.extend([bow_obj, string_obj])

    pel_h = bmap["Pelvis"][0]
    sp_h = bmap["Spine"][0]
    belt_z = sp_h.z + 0.015
    q_head = Vector((-0.178, +0.055, pel_h.z - 0.11))
    q_tail = Vector((-0.222, +0.255, pel_h.z + 0.06))
    quiver_objs, hero_arrow, hero_nock, hero_tip = _build_donggae_quiver_and_arrows(
        q_head, q_tail, belt_z, mat_leather, mat_gold, mat_bamboo, mat_feather, mat_steel
    )
    C.tag_rigid_bone(quiver_objs, "Quiver")
    C.tag_rigid_bone(hero_arrow, "Arrow")
    all_parts.extend(quiver_objs + [hero_arrow])

    raw_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in all_parts)
    print(f"RAW_PRE_JOIN_TRIS: {raw_tris} / {max_tris}")

    bone_defs = base_bones + [
        (
            "BowString_Mid",
            (str_mid_pt.x, str_mid_pt.y, str_mid_pt.z),
            (str_mid_pt.x, str_mid_pt.y + 0.030, str_mid_pt.z + 0.14),
            "Weapon_L",
            False,
        ),
        (
            "Quiver",
            (q_head.x, q_head.y, q_head.z),
            (q_tail.x, q_tail.y, q_tail.z),
            "Pelvis",
            False,
        ),
        (
            "Arrow",
            (hero_nock.x, hero_nock.y, hero_nock.z),
            (hero_tip.x, hero_tip.y, hero_tip.z),
            "Quiver",
            False,
        ),
    ]

    # 3. Join, Validate, & Ground Meshes within <= 900 Triangle Budget (ZERO Decimation!)
    ranger_mesh = C.join_and_ground_meshes(
        all_parts,
        name="RangerMesh",
        target_max_tris=max_tris,
        center_xy=False,
        ground_z=True,
        bake_vc=True,
    )
    ranger_mesh.data.validate(verbose=False)

    arm_obj = C.create_armature("RangerRig", bone_defs)

    # Explicitly bind ALL bowstring end vertices to `Weapon_L` and ONLY the 3 middle nock vertices
    # to `BowString_Mid`!
    string_mat_indices = {
        idx for idx, m in enumerate(ranger_mesh.data.materials)
        if m is not None and m.name == "mat_hemp_bowstring"
    }
    bowstring_mid_verts = set()
    bowstring_tip_verts = set()
    for poly in ranger_mesh.data.polygons:
        if poly.material_index in string_mat_indices:
            for vi in poly.vertices:
                vco = ranger_mesh.data.vertices[vi].co
                if (vco - str_mid_pt).length < 0.08:
                    bowstring_mid_verts.add(int(vi))
                else:
                    bowstring_tip_verts.add(int(vi))

    print(f"BOWSTRING_VERTS: mid={len(bowstring_mid_verts)}, tips={len(bowstring_tip_verts)}")

    rigid_override_map: Dict[int, str] = {}
    for vi in bowstring_tip_verts:
        rigid_override_map[vi] = "Weapon_L"
    for vi in bowstring_mid_verts:
        rigid_override_map[vi] = "BowString_Mid"

    C.skin_mesh_to_armature(
        ranger_mesh,
        arm_obj,
        rigid_part_bone_map=rigid_override_map,
        exclude_auto_bones=(
            "Root", "Weapon_R", "Weapon_L", "BowString_Mid", "Quiver", "Arrow",
            "L_UpperArm", "R_UpperArm", "L_ForeArm", "R_ForeArm", "L_Calf", "R_Calf",
        ),
    )

    # 4. Author 4 Distinct Historical NLA Clips (`Idle`, `Move`, `Attack`, `Die`)

    # --- CLIP 1: IDLE (24f; sampled at f=1 [Turntable + IDLE 1] & f=12 [IDLE 2]) ---
    C.register_nla_clip(arm_obj, "Idle", 24, {
        "Pelvis": [
            (1, (1, -4, 0), (0.0, -0.008, 0.0)),
            (12, (2, -1, +1), (0.0, -0.024, 0.0)),
            (24, (1, -4, 0), (0.0, -0.008, 0.0)),
        ],
        "Spine": [
            (1, (1, -2, 0)),
            (12, (3, 0, -1)),
            (24, (1, -2, 0)),
        ],
        "Chest": [
            (1, (2, -3, 0)),
            (12, (5, +2, -1)),
            (24, (2, -3, 0)),
        ],
        "Head": [
            (1, (-2, +5, 0)),
            (12, (+1, -4, +2)),
            (24, (-2, +5, 0)),
        ],
        "L_UpperArm": [
            (1, (-8, -8, +10)),
            (12, (-14, -10, +8)),
            (24, (-8, -8, +10)),
        ],
        "L_ForeArm": [
            (1, (-30, 0, 0)),
            (12, (-38, 0, 0)),
            (24, (-30, 0, 0)),
        ],
        "Weapon_L": [
            (1, (+6, 0, 0)),
            (12, (+10, 0, 0)),
            (24, (+6, 0, 0)),
        ],
        "R_UpperArm": [
            (1, (+4, +6, -10)),
            (12, (-4, +6, -8)),
            (24, (+4, +6, -10)),
        ],
        "R_ForeArm": [
            (1, (-26, 0, 0)),
            (12, (-34, 0, 0)),
            (24, (-26, 0, 0)),
        ],
        "L_Thigh": [
            (1, (-6, 0, -2)),
            (12, (-10, 0, -3)),
            (24, (-6, 0, -2)),
        ],
        "L_Calf": [
            (1, (+8, 0, 0)),
            (12, (+14, 0, 0)),
            (24, (+8, 0, 0)),
        ],
        "R_Thigh": [
            (1, (+5, 0, +2)),
            (12, (+2, 0, +3)),
            (24, (+5, 0, +2)),
        ],
        "R_Calf": [
            (1, (+7, 0, 0)),
            (12, (+13, 0, 0)),
            (24, (+7, 0, 0)),
        ],
    })

    # --- CLIP 2: MOVE (25f -> span=24; sampled at f=1, 7, 13, 19) ---
    C.register_nla_clip(arm_obj, "Move", 25, {
        "Pelvis": [
            (1, (9, +9, -3), (0.0, -0.022, 0.0)),
            (7, (12, +3, -4), (0.0, -0.056, 0.0)),
            (13, (9, -9, +3), (0.0, -0.022, 0.0)),
            (19, (8, -3, +4), (0.0, +0.018, 0.0)),
            (25, (9, +9, -3), (0.0, -0.022, 0.0)),
        ],
        "Spine": [
            (1, (7, -6, 0)),
            (7, (9, -2, 2)),
            (13, (7, +6, 0)),
            (19, (6, +2, -2)),
            (25, (7, -6, 0)),
        ],
        "Chest": [
            (1, (8, -14, 2)),
            (7, (10, -5, 3)),
            (13, (8, +14, -2)),
            (19, (7, +5, -3)),
            (25, (8, -14, 2)),
        ],
        "Head": [
            (1, (-11, +5, 0)),
            (7, (-13, +2, 0)),
            (13, (-11, -5, 0)),
            (19, (-9, -2, 0)),
            (25, (-11, +5, 0)),
        ],
        "L_Thigh": [
            (1, (-38, 0, -2)),
            (7, (-20, 0, -2)),
            (13, (+32, 0, -2)),
            (19, (-46, 0, -2)),
            (25, (-38, 0, -2)),
        ],
        "L_Calf": [
            (1, (+14, 0, 0)),
            (7, (+44, 0, 0)),
            (13, (+20, 0, 0)),
            (19, (+60, 0, 0)),
            (25, (+14, 0, 0)),
        ],
        "R_Thigh": [
            (1, (+32, 0, +2)),
            (7, (-44, 0, +2)),
            (13, (-38, 0, +2)),
            (19, (+18, 0, +2)),
            (25, (+32, 0, +2)),
        ],
        "R_Calf": [
            (1, (+20, 0, 0)),
            (7, (+58, 0, 0)),
            (13, (+14, 0, 0)),
            (19, (+28, 0, 0)),
            (25, (+20, 0, 0)),
        ],
        "L_UpperArm": [
            (1, (+30, -14, +6)),
            (7, (+4, -10, +4)),
            (13, (-46, -24, -6)),
            (19, (+6, -12, +4)),
            (25, (+30, -14, +6)),
        ],
        "L_ForeArm": [
            (1, (-44, 0, 0)),
            (7, (-54, 0, 0)),
            (13, (-62, 0, 0)),
            (19, (-48, 0, 0)),
            (25, (-44, 0, 0)),
        ],
        "Weapon_L": [
            (1, (+18, 0, 0)),
            (7, (+8, 0, 0)),
            (13, (-12, 0, 0)),
            (19, (+10, 0, 0)),
            (25, (+18, 0, 0)),
        ],
        "R_UpperArm": [
            (1, (-42, +10, -4)),
            (7, (-12, +8, -6)),
            (13, (+34, +8, -4)),
            (19, (-22, +10, -6)),
            (25, (-42, +10, -4)),
        ],
        "R_ForeArm": [
            (1, (-60, 0, 0)),
            (7, (-50, 0, 0)),
            (13, (-42, 0, 0)),
            (19, (-64, 0, 0)),
            (25, (-60, 0, 0)),
        ],
        "Quiver": [
            (1, (-5, 0, 0)),
            (7, (+7, 0, +3)),
            (13, (-5, 0, 0)),
            (19, (+6, 0, -3)),
            (25, (-5, 0, 0)),
        ],
    })

    # --- CLIP 3: ATTACK (21f -> span=20; sampled at f=4, 9, 13, 17) ---
    atk_kfs = {
        "Pelvis": [
            (1, (1, -4, 0), (0.0, -0.008, 0.0)),
            (4, (0, -24, 0), (0.0, -0.030, 0.0)),
            (9, (-2, -30, 2), (0.0, -0.044, 0.0)),
            (13, (-3, -28, 3), (0.0, -0.038, 0.0)),
            (17, (5, -14, -2), (0.0, -0.020, 0.0)),
            (21, (1, -4, 0), (0.0, -0.008, 0.0)),
        ],
        "Spine": [
            (1, (1, -2, 0)),
            (4, (-2, -12, 0)),
            (9, (-3, -14, 2)),
            (13, (-4, -14, 2)),
            (17, (4, -6, 0)),
            (21, (1, -2, 0)),
        ],
        "Chest": [
            (1, (2, -3, 0)),
            (4, (-3, -14, 0)),
            (9, (-4, -16, 2)),
            (13, (-6, -16, 3)),
            (17, (6, -8, -2)),
            (21, (2, -3, 0)),
        ],
        "Head": [
            (1, (-2, +5, 0)),
            (4, (-6, +44, -4)),
            (9, (-2, +58, -5)),
            (13, (-4, +56, -5)),
            (17, (5, +22, 0)),
            (21, (-2, +5, 0)),
        ],
        "L_Thigh": [
            (1, (-6, 0, -2)),
            (4, (-14, 0, -10)),
            (9, (-18, 0, -12)),
            (13, (-18, 0, -12)),
            (17, (-11, 0, -7)),
            (21, (-6, 0, -2)),
        ],
        "L_Calf": [
            (1, (+8, 0, 0)),
            (4, (+16, 0, 0)),
            (9, (+20, 0, 0)),
            (13, (+20, 0, 0)),
            (17, (+14, 0, 0)),
            (21, (+8, 0, 0)),
        ],
        "R_Thigh": [
            (1, (+5, 0, +2)),
            (4, (+11, 0, +10)),
            (9, (+14, 0, +12)),
            (13, (+14, 0, +12)),
            (17, (+9, 0, +7)),
            (21, (+5, 0, +2)),
        ],
        "R_Calf": [
            (1, (+7, 0, 0)),
            (4, (+14, 0, 0)),
            (9, (+18, 0, 0)),
            (13, (+18, 0, 0)),
            (17, (+11, 0, 0)),
            (21, (+7, 0, 0)),
        ],
        "L_UpperArm": [
            (1, (-8, -8, +10)),
            (4, (-4, -88, -96)),
            (9, (-2, -88, -80)),
            (13, (-2, -88, -82)),
            (17, (-18, -52, -38)),
            (21, (-8, -8, +10)),
        ],
        "L_ForeArm": [
            (1, (-30, 0, 0)),
            (4, (-8, 0, 0)),
            (9, (-4, 0, 0)),
            (13, (-4, 0, 0)),
            (17, (-24, 0, 0)),
            (21, (-30, 0, 0)),
        ],
        "Weapon_L": [
            (1, (+6, 0, 0)),
            (4, (+8, 0, 0)),
            (9, (-14, 0, 0)),
            (13, (-14, 0, 0)),
            (17, (+10, 0, 0)),
            (21, (+6, 0, 0)),
        ],
        "R_UpperArm": [
            (1, (+4, +6, -10)),
            (4, (-22, +68, +62)),
            (9, (-4, +84, +84)),
            (13, (+20, +88, +90)),
            (17, (-12, +22, +28)),
            (21, (+4, +6, -10)),
        ],
        "R_ForeArm": [
            (1, (-26, 0, 0)),
            (4, (-118, 0, 0)),
            (9, (-114, 0, 0)),
            (13, (-66, 0, 0)),
            (17, (-36, 0, 0)),
            (21, (-26, 0, 0)),
        ],
    }

    str_loc_f4, arr_rot_f4, arr_loc_f4, dir_f4, span_f4 = _solve_attack_string_and_arrow_at_frame(
        arm_obj, atk_kfs, 4, pull_to_right_hand=True, arrow_mode="drawn"
    )
    str_loc_f9, arr_rot_f9, arr_loc_f9, dir_f9, span_f9 = _solve_attack_string_and_arrow_at_frame(
        arm_obj, atk_kfs, 9, pull_to_right_hand=True, arrow_mode="drawn"
    )
    _, arr_rot_f13, arr_loc_f13, _, _ = _solve_attack_string_and_arrow_at_frame(
        arm_obj, atk_kfs, 13, pull_to_right_hand=False, arrow_mode="released", release_ahead_m=0.22, fallback_dir=dir_f9
    )

    atk_kfs["BowString_Mid"] = [
        (1, (0, 0, 0), (0.0, 0.0, 0.0)),
        (4, (0, 0, 0), str_loc_f4),
        (9, (0, 0, 0), str_loc_f9),
        (12, (0, 0, 0), str_loc_f9),
        (13, (0, 0, 0), (0.0, 0.0, 0.0)),
        (17, (0, 0, 0), (0.0, 0.0, 0.0)),
        (21, (0, 0, 0), (0.0, 0.0, 0.0)),
    ]

    # Dynamically scale arrow along Y (`rest_len = 0.36m`) so tip projects +0.09m ahead of bow grip!
    scale_y_f4 = max(1.3, min(2.2, (span_f4 + 0.09) / 0.36))
    scale_y_f9 = max(1.5, min(2.3, (span_f9 + 0.09) / 0.36))

    atk_kfs["Arrow"] = [
        (1, (0, 0, 0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (4, arr_rot_f4, arr_loc_f4, (1.0, round(scale_y_f4, 3), 1.0)),
        (9, arr_rot_f9, arr_loc_f9, (1.0, round(scale_y_f9, 3), 1.0)),
        (13, arr_rot_f13, arr_loc_f13, (1.0, 1.75, 1.0)),
        (14, arr_rot_f13, arr_loc_f13, (1.0, 1.75, 1.0)),
        (15, arr_rot_f13, arr_loc_f13, (0.02, 0.02, 0.02)),
        (16, (0, 0, 0), (0.0, 0.0, 0.0), (0.02, 0.02, 0.02)),
        (17, (0, 0, 0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
        (21, (0, 0, 0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
    ]
    C.register_nla_clip(arm_obj, "Attack", 21, atk_kfs)

    # --- CLIP 4: DIE (25f -> span=24; sampled at f=9 [DEATH 1] & f=25 [DEATH 2]) ---
    C.register_nla_clip(arm_obj, "Die", 25, {
        "Pelvis": [
            (1, (1, -4, 0), (0.0, -0.008, 0.0)),
            (9, (-2, -12, -3), (0.0, -0.095, -0.02)),
            (18, (+54, -18, +8), (-0.03, -0.455, +0.06)),
            (25, (+83, -26, +8), (-0.04, -0.716, +0.12)),
        ],
        "Spine": [
            (1, (1, -2, 0)),
            (9, (-10, +4, -2)),
            (18, (+12, -4, 0)),
            (25, (+3, -4, -3)),
        ],
        "Chest": [
            (1, (2, -3, 0)),
            (9, (-14, +8, -3)),
            (18, (+8, -6, 0)),
            (25, (-5, -8, -4)),
        ],
        "Head": [
            (1, (-2, +5, 0)),
            (9, (-24, +14, +6)),
            (18, (+10, +14, +8)),
            (25, (-16, +38, +12)),
        ],
        # Left Bow-Arm held naturally at waist/chest level in DEATH 1 (never thrown high overhead!)
        "L_UpperArm": [
            (1, (-8, -8, +10)),
            (9, (-10, -74, -22)),
            (18, (-64, +8, -28)),
            (25, (-78, +22, -34)),
        ],
        "L_ForeArm": [
            (1, (-30, 0, 0)),
            (9, (-32, 0, 0)),
            (18, (-42, 0, 0)),
            (25, (-46, 0, 0)),
        ],
        "Weapon_L": [
            (1, (+6, 0, 0), (0.0, 0.0, 0.0)),
            (9, (-6, 0, 0), (0.0, 0.0, 0.0)),
            (18, (+16, +42, 0), (0.02, 0.02, 0.0)),
            (25, (+14, +78, +12), (+0.08, +0.06, -0.02)),
        ],
        "R_UpperArm": [
            (1, (+4, +6, -10)),
            (9, (+8, +10, +38)),
            (18, (-44, -10, +42)),
            (25, (-64, -18, +38)),
        ],
        "R_ForeArm": [
            (1, (-26, 0, 0)),
            (9, (-18, 0, 0)),
            (18, (-62, 0, 0)),
            (25, (-86, 0, 0)),
        ],
        "L_Thigh": [
            (1, (-6, 0, -2)),
            (9, (-26, 0, -10)),
            (18, (-16, 0, -12)),
            (25, (-14, -10, -18)),
        ],
        "L_Calf": [
            (1, (+8, 0, 0)),
            (9, (+42, 0, 0)),
            (18, (+46, 0, 0)),
            (25, (+54, 0, 0)),
        ],
        "R_Thigh": [
            (1, (+5, 0, +2)),
            (9, (+20, 0, +12)),
            (18, (+4, 0, +10)),
            (25, (+8, +6, +10)),
        ],
        "R_Calf": [
            (1, (+7, 0, 0)),
            (9, (+28, 0, 0)),
            (18, (+22, 0, 0)),
            (25, (+20, 0, 0)),
        ],
        "Quiver": [
            (1, (0, 0, 0)),
            (9, (-8, 0, +6)),
            (25, (+12, 0, -14)),
        ],
    })

    # 5. Render Contact Sheet (`unit_motion`) if requested
    if out_sheet_path:
        C.render_contact_sheet(
            out_png_path=out_sheet_path,
            target_objs=[arm_obj, ranger_mesh],
            title="JOSEON GAKGUNG ARCHER (RANGER) - IMJIN WAR 1592",
            subtitle="FACTION: JOSEON ARMY  |  UNIT: LIGHT RANGER  |  18-BONE RIG & 12 KEYFRAMES",
            mode="unit_motion",
            arm_obj=arm_obj,
            max_tris_badge=max_tris,
        )

    # 6. Export & Verify Binary .GLB
    audit = C.export_and_verify_glb(
        export_objs=[arm_obj, ranger_mesh],
        out_glb_path=out_glb_path,
        max_tris=max_tris,
        required_anims=["Idle", "Move", "Attack", "Die"],
    )
    return audit


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Build Joseon Gakgung Archer (ranger) GLB & Contact Sheet")
    parser.add_argument(
        "--out-glb",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "ranger_round_2.glb"),
    )
    parser.add_argument(
        "--out-sheet",
        default=os.path.join(C.PROJECT_ROOT, "artifacts", "joseon_assets", "ranger_round_2_compare.png"),
    )
    return parser.parse_args(extra)


if __name__ == "__main__":
    args = _parse_cli_args()
    build_ranger(out_glb_path=args.out_glb, out_sheet_path=args.out_sheet)
