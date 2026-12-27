"""
Meshy AI REST API v2 Batch Structure, Trap & Environment Prop Generator
-----------------------------------------------------------------------
Generates all 13 Busanjin Battle structures, barracks, traps, and environment
props (NO rigging needed -> ~30 credits each) using concurrent workers.

Usage:
  python pipelines/meshy/generate_structures.py --all
"""

import argparse
import concurrent.futures
import json
import os
import sys
import time
import urllib.error
import urllib.request


API_BASE = "https://api.meshy.ai/openapi"

PROP_SPECS = {
    "building_gatehouse": {
        "name": "부산진성 남문 (성문 누각)",
        "size": 256,
        "prompt": (
            "16th century Korean Joseon Dynasty stone fortress south gatehouse (Busanjinseong), "
            "heavy granite stone base with arched wooden double doors and dark curved Korean Giwa "
            "tiled roof pavilion on top, clean realistic isometric RTS game building, sharp silhouette"
        ),
    },
    "building_wall_segment": {
        "name": "조선 석성 성벽 (여장 포함)",
        "size": 256,
        "prompt": (
            "16th century Korean Joseon Dynasty granite stone fortress wall segment, thick beveled "
            "stone blocks with traditional Korean battlements merlons (Yeojang) along the top edge "
            "and a flat stone walkway behind, clean realistic isometric RTS wall tile, horizontal"
        ),
    },
    "building_keep": {
        "name": "내성 본영 (정발 첨사 지휘소)",
        "size": 256,
        "prompt": (
            "16th century Korean Joseon Dynasty military command headquarters Hanok building, "
            "grand curved dark grey Giwa tiled roof, red wooden pillars, stone foundation, "
            "traditional Korean war banners at entrance, clean realistic isometric RTS game building"
        ),
    },
    "building_barracks": {
        "name": "조선 병영 (배럭 / 훈련장)",
        "size": 256,
        "prompt": (
            "16th century Korean Joseon Dynasty military barracks training hall, sturdy wooden "
            "and tiled roof armory building with spear racks, archery targets and shields outside, "
            "clean realistic isometric RTS game barracks building, high readability"
        ),
    },
    "building_granary": {
        "name": "군량창고 / 화약고",
        "size": 192,
        "prompt": (
            "16th century Korean Joseon Dynasty wooden military supply warehouse granary with "
            "tiled roof, stacked rice straw sacks and wooden crates beside stone foundation, "
            "clean realistic isometric RTS economy building"
        ),
    },
    "building_watchtower": {
        "name": "조선 목조 망루 / 봉수대",
        "size": 192,
        "prompt": (
            "16th century Korean Joseon Dynasty tall wooden military watchtower with stone base, "
            "wooden ladder, elevated lookout platform with timber roof and signal brazier, "
            "clean realistic isometric RTS defense tower"
        ),
    },
    "building_village_house": {
        "name": "조선 초가집 민가",
        "size": 192,
        "prompt": (
            "16th century Korean Joseon Dynasty traditional peasant village house Chogajip, "
            "thick golden-brown rice straw thatched roof, warm mud plaster walls, wooden doors, "
            "clean realistic isometric RTS village house"
        ),
    },
    "trap_barricade": {
        "name": "목책 (나무 방책 함정)",
        "size": 128,
        "prompt": (
            "Medieval East Asian military wooden palisade barricade trap made of sharpened "
            "pointed timber stakes lashed together with rope, cheval-de-frise defense barrier, "
            "clean realistic isometric RTS tactical trap"
        ),
    },
    "trap_oil_barrel": {
        "name": "화공 기름통 / 화약통",
        "size": 128,
        "prompt": (
            "Cluster of three 16th century East Asian wooden oil and gunpowder barrels bound "
            "with rope and red warning cloth ribbons for fire ambush trap, clean realistic "
            "isometric RTS game prop"
        ),
    },
    "trap_boiling_pot": {
        "name": "성벽 끓는 물/기름 솥 거치대",
        "size": 128,
        "prompt": (
            "16th century Korean fortress defense cast-iron cauldron pot mounted on wooden "
            "timber frame over glowing charcoal brazier for pouring boiling oil from castle wall, "
            "clean realistic isometric RTS defense prop"
        ),
    },
    "prop_pine_tree": {
        "name": "한국 적송 소나무",
        "size": 192,
        "prompt": (
            "Traditional Korean red pine tree (Sonamu) with reddish-brown twisted bark trunk "
            "and lush layered dark green pine needle canopy, clean realistic isometric RTS "
            "environment tree asset"
        ),
    },
    "prop_rock_boulder": {
        "name": "화강암 바위 지형지물",
        "size": 160,
        "prompt": (
            "Cluster of rugged Korean grey granite boulders and rocky mountain outcrop with "
            "patches of dark green moss, clean realistic isometric RTS terrain rock prop"
        ),
    },
    "prop_landing_boat": {
        "name": "일본군 상륙정 (고바야)",
        "size": 224,
        "prompt": (
            "16th century Japanese Sengoku period wooden coastal troop landing boat Kobaya, "
            "pointed dark wood hull, oars, small red-and-black war banner at stern, "
            "clean realistic isometric RTS naval prop"
        ),
    },
}


def load_api_key(env_path=".env"):
    if os.environ.get("MESHY_API_KEY"):
        return os.environ["MESHY_API_KEY"].strip()
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("MESHY_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("MESHY_API_KEY not found")


def api_request(method, endpoint, api_key, payload=None):
    url = f"{API_BASE}{endpoint}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "KoreaDefenseRTS/1.0",
    }
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} on {method} {endpoint}: {body}") from e


def poll_task(endpoint, task_id, api_key, label, poll_sec=6, timeout_sec=600):
    t0 = time.time()
    while True:
        res = api_request("GET", f"{endpoint}/{task_id}", api_key)
        status = res.get("status", "UNKNOWN")
        prog = res.get("progress", 0)
        print(f"  [{label}] {status} {prog}%", flush=True)
        if status == "SUCCEEDED":
            return res
        if status in ("FAILED", "EXPIRED", "CANCELED"):
            raise RuntimeError(f"Task {label} failed: {res}")
        if time.time() - t0 > timeout_sec:
            raise TimeoutError(f"Task {label} timed out")
        time.sleep(poll_sec)


def download_file(url, out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "KoreaDefenseRTS/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(out_path, "wb") as f:
        f.write(resp.read())
    print(f"  [SAVED] {out_path} ({os.path.getsize(out_path):,} bytes)", flush=True)


def generate_prop(prop_id, spec, api_key, out_root="assets/models_3d/props", skip_existing=True):
    out_glb = os.path.join(out_root, f"{prop_id}.glb")
    if skip_existing and os.path.exists(out_glb):
        print(f"[SKIP] {prop_id} exists", flush=True)
        return prop_id

    print(f"\n=== Generating {prop_id} ({spec['name']}) ===", flush=True)
    prev_resp = api_request("POST", "/v2/text-to-3d", api_key, {
        "mode": "preview",
        "prompt": spec["prompt"],
        "ai_model": "latest",
        "should_remesh": True,
        "target_polycount": 12000,
    })
    prev_id = prev_resp["result"]
    poll_task("/v2/text-to-3d", prev_id, api_key, f"{prop_id}:preview")

    ref_resp = api_request("POST", "/v2/text-to-3d", api_key, {
        "mode": "refine",
        "preview_task_id": prev_id,
        "enable_pbr": True,
    })
    ref_id = ref_resp["result"]
    ref_done = poll_task("/v2/text-to-3d", ref_id, api_key, f"{prop_id}:refine")

    glb_url = ref_done.get("model_urls", {}).get("glb")
    if glb_url:
        download_file(glb_url, out_glb)
    return prop_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--props", nargs="+", default=[])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()

    api_key = load_api_key()
    targets = list(PROP_SPECS.keys()) if args.all else args.props
    if not targets:
        print("Specify --all or --props <id ...>")
        sys.exit(1)

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(generate_prop, pid, PROP_SPECS[pid], api_key): pid for pid in targets if pid in PROP_SPECS}
        for fut in concurrent.futures.as_completed(futs):
            pid = futs[fut]
            try:
                fut.result()
                print(f"[DONE] {pid}", flush=True)
            except Exception as exc:
                print(f"[ERROR] {pid}: {exc}", flush=True)


if __name__ == "__main__":
    main()
