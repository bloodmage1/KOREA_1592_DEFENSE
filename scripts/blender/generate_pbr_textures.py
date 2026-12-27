#!/usr/bin/env python3
"""
Procedural 1024x1024 Seamless Tileable PBR Terrain Texture Generator
Generates 5 terrain texture sets (Albedo, OpenGL Normal, Roughness = 15 PNGs)
in assets/textures/ matching the steampunk survival RTS palette.
"""

import os
import numpy as np
from PIL import Image

SIZE = 1024
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "textures"))


def make_periodic_fbm(size, rng, octaves=(2, 4, 8, 16, 32, 64, 128, 256), weights=None):
    """Generate 100% seamless tileable multi-octave band-limited noise via 2D FFT."""
    if weights is None:
        weights = [1.0 / (i + 1) ** 0.85 for i in range(len(octaves))]

    acc = np.zeros((size, size), dtype=np.float32)
    fy = np.fft.fftfreq(size) * size
    fx = np.fft.fftfreq(size) * size
    KX, KY = np.meshgrid(fx, fy)
    R = np.sqrt(KX * KX + KY * KY)

    for freq, w in zip(octaves, weights):
        white = rng.standard_normal((size, size)) + 1j * rng.standard_normal((size, size))
        sigma = max(freq * 0.45, 1.0)
        band = np.exp(-0.5 * ((R - freq) / sigma) ** 2)
        band[0, 0] = 0.0
        layer = np.fft.ifft2(white * band).real.astype(np.float32)
        std = float(layer.std())
        if std > 1e-6:
            layer /= std
        acc += layer * float(w)

    mn, mx = float(acc.min()), float(acc.max())
    return (acc - mn) / max(mx - mn, 1e-6)


def make_periodic_worley(size, cells_x, cells_y, rng, jitter=0.82):
    """Generate 100% seamless periodic Worley (Voronoi) F1, F2-F1 edge, and cell ID maps."""
    pts_x = (np.arange(cells_x)[:, None] + 0.5 + (rng.random((cells_x, cells_y)) - 0.5) * jitter).astype(np.float32)
    pts_y = (np.arange(cells_y)[None, :] + 0.5 + (rng.random((cells_x, cells_y)) - 0.5) * jitter).astype(np.float32)
    cell_val = rng.random((cells_x, cells_y)).astype(np.float32)

    ys = (np.arange(size, dtype=np.float32) / size) * cells_y
    xs = (np.arange(size, dtype=np.float32) / size) * cells_x
    GX, GY = np.meshgrid(xs, ys)

    ix = np.floor(GX).astype(np.int32)
    iy = np.floor(GY).astype(np.int32)

    f1 = np.full((size, size), 1e9, dtype=np.float32)
    f2 = np.full((size, size), 1e9, dtype=np.float32)
    cid = np.zeros((size, size), dtype=np.float32)

    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            nx = (ix + dx) % cells_x
            ny = (iy + dy) % cells_y
            px = pts_x[nx, ny] + (ix + dx - nx)
            py = pts_y[nx, ny] + (iy + dy - ny)
            d = np.sqrt((GX - px) ** 2 + (GY - py) ** 2)

            mask1 = d < f1
            f2 = np.where(mask1, f1, np.minimum(f2, d))
            f1 = np.where(mask1, d, f1)
            cid = np.where(mask1, cell_val[nx, ny], cid)

    edge = np.clip(f2 - f1, 0.0, 1.0)
    f1_norm = f1 / max(float(f1.max()), 1e-6)
    edge_norm = edge / max(float(edge.max()), 1e-6)
    return f1_norm, edge_norm, cid


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp_color(c0, c1, t):
    c0_arr = np.array(c0, dtype=np.float32)[None, None, :]
    c1_arr = np.array(c1, dtype=np.float32)[None, None, :]
    return c0_arr + (c1_arr - c0_arr) * t[:, :, None]


def height_to_normal(height, strength=3.0):
    """Compute seamless OpenGL tangent-space normal map (+X right, +Y up, +Z out) via toroidal roll."""
    dh_dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dh_dy = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)) * 0.5 * strength

    nx = -dh_dx
    ny = -dh_dy
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    rgb = np.stack([
        np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    return rgb


def save_pbr_set(prefix, albedo_float, height_float, roughness_float, normal_strength):
    os.makedirs(OUT_DIR, exist_ok=True)
    albedo_u8 = np.clip(albedo_float * 255.0, 0, 255).astype(np.uint8)
    normal_u8 = height_to_normal(height_float, strength=normal_strength)
    rough_u8 = np.clip(roughness_float * 255.0, 0, 255).astype(np.uint8)

    Image.fromarray(albedo_u8, mode="RGB").save(os.path.join(OUT_DIR, f"{prefix}_albedo.png"), optimize=False)
    Image.fromarray(normal_u8, mode="RGB").save(os.path.join(OUT_DIR, f"{prefix}_normal.png"), optimize=False)
    Image.fromarray(rough_u8, mode="L").save(os.path.join(OUT_DIR, f"{prefix}_roughness.png"), optimize=False)
    print(f"[OK] Saved {prefix}_{{albedo,normal,roughness}}.png ({SIZE}x{SIZE})")


def generate_ground():
    """Earthy olive-ochre mossy grass & dirt patches matching refs/images.jpg."""
    rng = np.random.default_rng(10101)
    macro = make_periodic_fbm(SIZE, rng, octaves=(2, 4, 8, 16), weights=(1.2, 0.9, 0.5, 0.25))
    moss_detail = make_periodic_fbm(SIZE, rng, octaves=(12, 28, 64, 140), weights=(1.0, 0.8, 0.5, 0.35))
    grit = make_periodic_fbm(SIZE, rng, octaves=(48, 112, 240), weights=(0.8, 0.6, 0.4))
    pebble_f1, _, pebble_id = make_periodic_worley(SIZE, 36, 36, rng, jitter=0.9)

    dirt_mask = smoothstep(0.46, 0.68, macro + (moss_detail - 0.5) * 0.18)
    ochre_patch = smoothstep(0.55, 0.82, make_periodic_fbm(SIZE, rng, octaves=(3, 7, 15)))
    pebbles = (1.0 - smoothstep(0.0, 0.17, pebble_f1)) * (pebble_id > 0.78).astype(np.float32) * dirt_mask

    olive_dark = (0.255, 0.295, 0.145)   # Deep olive moss
    olive_mid = (0.365, 0.405, 0.195)    # Warm mossy grass
    ochre_grass = (0.465, 0.445, 0.225)  # Dry golden-ochre grass tufts
    dirt_loam = (0.385, 0.305, 0.195)    # Rich trampled colony earth
    dirt_dry = (0.485, 0.390, 0.255)     # Sunlit warm dirt
    pebble_col = (0.430, 0.405, 0.355)   # Small scattered stones

    grass_col = lerp_color(olive_dark, olive_mid, smoothstep(0.2, 0.8, moss_detail))
    grass_col = grass_col * (1.0 - 0.45 * ochre_patch[:, :, None]) + lerp_color(olive_mid, ochre_grass, grit) * (0.45 * ochre_patch[:, :, None])
    soil_col = lerp_color(dirt_loam, dirt_dry, smoothstep(0.25, 0.78, grit))

    albedo = grass_col * (1.0 - dirt_mask[:, :, None]) + soil_col * dirt_mask[:, :, None]
    albedo = albedo * (1.0 - pebbles[:, :, None]) + np.array(pebble_col, dtype=np.float32)[None, None, :] * pebbles[:, :, None]
    albedo *= (0.90 + 0.18 * grit[:, :, None])

    height = moss_detail * 0.45 * (1.0 - dirt_mask) + grit * 0.30 * dirt_mask - dirt_mask * 0.18 + pebbles * 0.35
    roughness = 0.78 * (1.0 - dirt_mask) + 0.88 * dirt_mask - pebbles * 0.20 + (grit - 0.5) * 0.08
    save_pbr_set("terrain_ground", albedo, height, roughness, normal_strength=4.5)


def generate_highground():
    """Sunlit dry highland stone-earth with clear elevation luminance contrast."""
    rng = np.random.default_rng(20202)
    slab_f1, slab_edge, slab_id = make_periodic_worley(SIZE, 10, 10, rng, jitter=0.82)
    cracks = make_periodic_fbm(SIZE, rng, octaves=(6, 14, 32, 72), weights=(1.0, 0.7, 0.45, 0.25))
    micro = make_periodic_fbm(SIZE, rng, octaves=(32, 80, 180), weights=(0.9, 0.6, 0.35))
    soil_cover = smoothstep(0.38, 0.68, make_periodic_fbm(SIZE, rng, octaves=(2, 5, 11), weights=(1.2, 0.8, 0.4)))

    raw_crevice = 1.0 - smoothstep(0.015, 0.11, slab_edge + (cracks - 0.5) * 0.08)
    crevice = raw_crevice * (1.0 - 0.82 * soil_cover)

    stone_warm = (0.595, 0.515, 0.380)   # Sunlit tawny highland stone
    stone_light = (0.705, 0.620, 0.475)  # Exposed dry plateau limestone
    dry_earth = (0.525, 0.440, 0.300)    # Dry highland soil
    dry_tuft = (0.475, 0.445, 0.265)     # Sparse highland scrub moss
    crevice_col = (0.340, 0.290, 0.205)  # Shadowed slab seam

    plate_tone = np.clip(slab_id * 0.55 + cracks * 0.45, 0.0, 1.0)
    stone_col = lerp_color(stone_warm, stone_light, plate_tone)
    earth_col = lerp_color(dry_earth, dry_tuft, smoothstep(0.55, 0.85, cracks))
    albedo = stone_col * (1.0 - 0.68 * soil_cover[:, :, None]) + earth_col * (0.68 * soil_cover[:, :, None])
    albedo = albedo * (1.0 - 0.62 * crevice[:, :, None]) + np.array(crevice_col, dtype=np.float32)[None, None, :] * (0.62 * crevice[:, :, None])
    albedo *= (0.91 + 0.17 * micro[:, :, None])

    height = (1.0 - crevice) * 0.48 + slab_id * 0.14 * (1.0 - soil_cover) + micro * 0.26 - soil_cover * 0.08
    roughness = 0.65 + soil_cover * 0.18 + crevice * 0.16 + (micro - 0.5) * 0.08
    save_pbr_set("terrain_highground", albedo, height, roughness, normal_strength=5.5)


def generate_cliff():
    """Dark stratified basalt/slate columnar rock matching refs/images (2).jpg."""
    rng = np.random.default_rng(30303)
    # Stretched vertical Voronoi columns (more cells in X than Y) for columnar basalt look
    _, col_edge, col_id = make_periodic_worley(SIZE, 16, 6, rng, jitter=0.72)
    _, sub_edge, sub_id = make_periodic_worley(SIZE, 32, 12, rng, jitter=0.80)
    rock_noise = make_periodic_fbm(SIZE, rng, octaves=(8, 20, 48, 120), weights=(1.0, 0.7, 0.4, 0.25))

    # Horizontal geological strata bands (periodic along Y)
    yy = np.linspace(0.0, 2.0 * np.pi, SIZE, endpoint=False, dtype=np.float32)[:, None]
    warp = (make_periodic_fbm(SIZE, rng, octaves=(3, 7, 16)) - 0.5) * 1.1
    strata = (
        0.50 * np.sin(yy * 9.0 + warp * 2.2)
        + 0.30 * np.sin(yy * 21.0 + warp * 3.5)
        + 0.20 * np.sin(yy * 43.0 + rock_noise * 2.0)
    )
    strata_norm = (strata - strata.min()) / max(float(strata.max() - strata.min()), 1e-6)

    vertical_seam = 1.0 - smoothstep(0.015, 0.13, col_edge + (rock_noise - 0.5) * 0.04)
    minor_crack = 1.0 - smoothstep(0.01, 0.08, sub_edge)
    strata_groove = 1.0 - smoothstep(0.12, 0.35, strata_norm)

    basalt_deep = (0.115, 0.102, 0.095)   # Deep volcanic shadow crevice
    basalt_dark = (0.185, 0.165, 0.152)   # Dark charcoal-umber basalt
    basalt_mid = (0.265, 0.235, 0.212)    # Slate-brown rock face
    basalt_hi = (0.350, 0.308, 0.272)     # Mineral highlight strata

    facet_val = np.clip(col_id * 0.50 + sub_id * 0.20 + strata_norm * 0.30, 0.0, 1.0)
    albedo = lerp_color(basalt_dark, basalt_mid, facet_val)
    hi_mask = smoothstep(0.62, 0.90, strata_norm) * (1.0 - vertical_seam)
    albedo = albedo * (1.0 - 0.55 * hi_mask[:, :, None]) + np.array(basalt_hi, dtype=np.float32)[None, None, :] * (0.55 * hi_mask[:, :, None])

    crevice_total = np.clip(vertical_seam * 0.85 + minor_crack * 0.35 + strata_groove * 0.45, 0.0, 1.0)
    albedo = albedo * (1.0 - 0.80 * crevice_total[:, :, None]) + np.array(basalt_deep, dtype=np.float32)[None, None, :] * (0.80 * crevice_total[:, :, None])
    albedo *= (0.90 + 0.18 * rock_noise[:, :, None])

    height = (
        (1.0 - vertical_seam) * 0.52
        + col_id * 0.22
        + strata_norm * 0.22
        - minor_crack * 0.14
        + rock_noise * 0.14
    )
    roughness = 0.56 + crevice_total * 0.32 + (rock_noise - 0.5) * 0.10
    save_pbr_set("terrain_cliff", albedo, height, roughness, normal_strength=9.5)


def generate_ramp():
    """Warm weathered sandstone cobblestone steps for clear passable RAMP readability."""
    rng = np.random.default_rng(40404)
    wear = make_periodic_fbm(SIZE, rng, octaves=(6, 16, 40, 100), weights=(1.0, 0.75, 0.45, 0.25))
    chisel = make_periodic_fbm(SIZE, rng, octaves=(32, 96, 220), weights=(0.8, 0.6, 0.35))

    # 10 horizontal step courses, 6 staggered sandstone blocks per course (100% periodic)
    courses_y = 10
    blocks_x = 6
    u = (np.arange(SIZE, dtype=np.float32) / SIZE)[None, :]
    v = (np.arange(SIZE, dtype=np.float32) / SIZE)[:, None]

    # Subtle organic masonry warp
    warp_u = (make_periodic_fbm(SIZE, rng, octaves=(4, 10)) - 0.5) * 0.012
    warp_v = (make_periodic_fbm(SIZE, rng, octaves=(4, 10)) - 0.5) * 0.008

    vy = (v + warp_v) * courses_y
    row_idx = np.floor(vy).astype(np.int32) % courses_y
    fy = vy - np.floor(vy)

    stagger = (row_idx % 2).astype(np.float32) * 0.5
    ux = (u + warp_u) * blocks_x + stagger
    col_idx = np.floor(ux).astype(np.int32) % blocks_x
    fx = ux - np.floor(ux)

    # Per-stone deterministic variation
    stone_rng = rng.random((courses_y, blocks_x)).astype(np.float32)
    stone_tone = stone_rng[row_idx, col_idx]

    # Mortar joints + beveled step lip at top of each course
    joint_y = smoothstep(0.0, 0.085, fy) * smoothstep(0.0, 0.085, 1.0 - fy)
    joint_x = smoothstep(0.0, 0.065, fx) * smoothstep(0.0, 0.065, 1.0 - fx)
    block_mask = joint_y * joint_x

    # Step tread bevel highlight along each horizontal step edge
    step_lip = smoothstep(0.07, 0.16, fy) * (1.0 - smoothstep(0.16, 0.34, fy)) * block_mask

    sand_dark = (0.495, 0.405, 0.285)
    sand_mid = (0.635, 0.530, 0.385)
    sand_bright = (0.745, 0.640, 0.480)
    mortar_col = (0.245, 0.200, 0.145)

    stone_col = lerp_color(sand_dark, sand_mid, np.clip(stone_tone * 0.65 + wear * 0.35, 0.0, 1.0))
    stone_col = stone_col * (1.0 - 0.50 * step_lip[:, :, None]) + np.array(sand_bright, dtype=np.float32)[None, None, :] * (0.50 * step_lip[:, :, None])
    albedo = np.array(mortar_col, dtype=np.float32)[None, None, :] * (1.0 - block_mask[:, :, None]) + stone_col * block_mask[:, :, None]
    albedo *= (0.90 + 0.18 * chisel[:, :, None])

    # Stepped sawtooth + beveled cobble height
    tread_slope = (1.0 - fy * 0.28) * block_mask
    height = tread_slope * 0.65 + stone_tone * 0.08 * block_mask + chisel * 0.14
    roughness = 0.92 * (1.0 - block_mask) + (0.58 + (wear - 0.5) * 0.14) * block_mask
    save_pbr_set("terrain_ramp", albedo, height, roughness, normal_strength=8.5)


def generate_water():
    """Deep murky dark teal-emerald water matching refs/images.jpg."""
    rng = np.random.default_rng(50505)
    depth_swirl = make_periodic_fbm(SIZE, rng, octaves=(2, 4, 8, 16), weights=(1.2, 0.8, 0.45, 0.2))
    algae_wisp = make_periodic_fbm(SIZE, rng, octaves=(5, 11, 24), weights=(1.0, 0.6, 0.3))
    ripples_a = make_periodic_fbm(SIZE, rng, octaves=(14, 28, 56), weights=(1.0, 0.7, 0.4))
    ripples_b = make_periodic_fbm(SIZE, rng, octaves=(20, 44, 92), weights=(0.8, 0.55, 0.3))

    # Directional periodic wave interference
    u = np.linspace(0.0, 2.0 * np.pi, SIZE, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 2.0 * np.pi, SIZE, endpoint=False, dtype=np.float32)[:, None]
    wave1 = np.sin(u * 10.0 + v * 6.0 + ripples_a * 2.5) * 0.5 + 0.5
    wave2 = np.sin(-u * 7.0 + v * 13.0 + ripples_b * 2.2) * 0.5 + 0.5
    wave_height = ripples_a * 0.40 + ripples_b * 0.30 + wave1 * 0.18 + wave2 * 0.12

    abyss_teal = (0.068, 0.155, 0.158)    # Deep murky dark teal
    mid_emerald = (0.125, 0.275, 0.258)   # Steampunk river teal-emerald
    silt_algae = (0.185, 0.355, 0.312)    # Subtle murky subsurface swirl

    albedo = lerp_color(abyss_teal, mid_emerald, smoothstep(0.18, 0.82, depth_swirl))
    wisp_mask = smoothstep(0.55, 0.86, algae_wisp) * 0.38
    albedo = albedo * (1.0 - wisp_mask[:, :, None]) + np.array(silt_algae, dtype=np.float32)[None, None, :] * wisp_mask[:, :, None]
    albedo *= (0.94 + 0.12 * wave_height[:, :, None])

    roughness = 0.15 + 0.10 * wisp_mask + 0.05 * ripples_a
    save_pbr_set("terrain_water", albedo, wave_height, roughness, normal_strength=3.2)


def main():
    print(f"Generating 15 tileable 1024x1024 PBR terrain PNGs in {OUT_DIR} ...")
    generate_ground()
    generate_highground()
    generate_cliff()
    generate_ramp()
    generate_water()
    print("All 15 PBR terrain textures generated successfully!")


if __name__ == "__main__":
    main()
