"""
Real Korean Battlefield Terrain Pipeline (DEM -> Godot 2.5D RTS Map)
--------------------------------------------------------------------
Converts real elevation data for Imjin War battlefields defined in
`data/campaign_battles.json` into Godot-ready tile/heightmap JSON & PGM files.

Data Source (when run with --fetch-real, requires internet):
  - AWS Open Data Mapzen Terrarium Elevation Tiles (SRTM/DEM, public & free, no API key)
    URL pattern: https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png
    Elevation (meters) = (R * 256 + G + B / 256) - 32768

Terrain Layer Codes (matches docs/01_starcraft_rea_spec.md):
  0 = Deep Sea (elevation <= -2.0m)
  1 = Shallow / Ford / Landing (-2.0m < elev <= 2.0m)
  2 = Plain / Road (2.0m < elev <= 35.0m)
  3 = Swamp / Wetland (tagged per historical battle feature)
  4 = High Ground / Hill / Fortress (35.0m < elev <= 120.0m)
  5 = Cliff / Steep Mountain (elev > 120.0m)

Usage:
  python pipelines/terrain/fetch_korea_terrain.py --battle 01_busanjin --fetch-real
  python pipelines/terrain/fetch_korea_terrain.py --battle 01_busanjin --offline-preview
"""

import argparse
import json
import math
import os
import urllib.request


TERRARIUM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def lat_lon_to_tile(lat, lon, zoom):
    lat_rad = math.radians(lat)
    n = 2.0 ** zoom
    xtile = int((lon + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def classify_elevation(elev_m):
    if elev_m <= -2.0:
        return 0  # Deep Sea
    if elev_m <= 2.0:
        return 1  # Shallow / Landing
    if elev_m <= 35.0:
        return 2  # Plain / Road
    if elev_m <= 120.0:
        return 4  # High Ground / Hill
    return 5      # Cliff / Mountain


def load_all_battles(campaign_path="data/campaign_battles.json"):
    with open(campaign_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["battles"]


def load_battle(battle_id, campaign_path="data/campaign_battles.json"):
    for b in load_all_battles(campaign_path):
        if b["id"] == battle_id:
            return b
    raise ValueError(f"Battle '{battle_id}' not found in {campaign_path}")


def generate_offline_preview(battle, grid_size=64):
    """Generates a deterministic preview heightmap matching the battle's historical terrain tags."""
    features = set(battle.get("terrain_features", []))
    is_naval = battle.get("mode") == "naval_battle"
    grid = []
    heights = []

    for y in range(grid_size):
        row_t = []
        row_h = []
        ny = y / max(1, grid_size - 1)
        for x in range(grid_size):
            nx = x / max(1, grid_size - 1)
            if is_naval:
                # Sea basin with coastal islands/strait
                elev = -15.0 + 25.0 * math.sin(nx * math.pi * 2.0) * math.cos(ny * math.pi * 2.0)
                if nx < 0.15 or nx > 0.85:
                    elev += 35.0
            else:
                # Coastal or inland battlefield rising from south (sea/approach) to north (fortress/hills)
                elev = -8.0 + ny * 90.0 + 18.0 * math.sin(nx * math.pi * 3.0)
                if "coastline" not in features and "peninsula" not in features:
                    elev += 12.0
                if "fortress_wall" in features and 0.55 <= ny <= 0.72 and 0.25 <= nx <= 0.75:
                    elev = 65.0
            t_code = classify_elevation(elev)
            if "swamp_wetland" in features and t_code == 2 and 0.3 <= ny <= 0.5:
                t_code = 3
            row_t.append(t_code)
            row_h.append(round(elev, 1))
        grid.append(row_t)
        heights.append(row_h)
    return grid, heights


def fetch_terrarium_dem(battle, zoom=12, grid_size=64):
    """Downloads real Terrarium DEM PNG tile(s) and samples a grid_size x grid_size map."""
    try:
        from PIL import Image
        import io
    except ImportError:
        raise RuntimeError(
            "Pillow is required for --fetch-real PNG decoding. Install with: pip install pillow"
        )

    loc = battle["location"]
    tx, ty = lat_lon_to_tile(loc["lat"], loc["lon"], zoom)
    url = TERRARIUM_URL.format(z=zoom, x=tx, y=ty)
    print(f"[NET] Fetching real DEM tile for {battle['name']}: {url}")

    req = urllib.request.Request(url, headers={"User-Agent": "KoreaDefenseRTS/0.1"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read()

    img = Image.open(io.BytesIO(raw)).convert("RGB")
    img_resized = img.resize((grid_size, grid_size), Image.Resampling.BILINEAR)
    pixels = img_resized.load()

    grid = []
    heights = []
    for y in range(grid_size):
        row_t = []
        row_h = []
        for x in range(grid_size):
            r, g, b = pixels[x, y]
            elev = (r * 256.0 + g + b / 256.0) - 32768.0
            row_t.append(classify_elevation(elev))
            row_h.append(round(elev, 1))
        grid.append(row_t)
        heights.append(row_h)
    return grid, heights


def process_battle(battle, args):
    if args.fetch_real:
        grid, heights = fetch_terrarium_dem(battle, zoom=args.zoom, grid_size=args.grid)
        source = f"aws_terrarium_dem_z{args.zoom}"
    else:
        grid, heights = generate_offline_preview(battle, grid_size=args.grid)
        source = "offline_preview_synthetic"

    os.makedirs(args.out, exist_ok=True)
    out_path = os.path.join(args.out, f"{battle['id']}_map.json")
    payload = {
        "battle_id": battle["id"],
        "name": battle["name"],
        "mode": battle["mode"],
        "location": battle["location"],
        "source": source,
        "grid_size": args.grid,
        "terrain_grid": grid,
        "height_grid_m": heights,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    print(f"[OK] Saved terrain map ({source}) -> {out_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--battle", default="01_busanjin", help="Battle ID from campaign_battles.json")
    parser.add_argument("--all", action="store_true", help="Process all battles in campaign_battles.json")
    parser.add_argument("--grid", type=int, default=64, help="Output grid resolution (NxN)")
    parser.add_argument("--zoom", type=int, default=12, help="DEM tile zoom level (11-14)")
    parser.add_argument("--fetch-real", action="store_true", help="Fetch real elevation tile from AWS Terrarium")
    parser.add_argument("--out", default="godot/data/maps", help="Output directory")
    args = parser.parse_args()

    battles = load_all_battles() if args.all else [load_battle(args.battle)]
    for battle in battles:
        process_battle(battle, args)


if __name__ == "__main__":
    main()
