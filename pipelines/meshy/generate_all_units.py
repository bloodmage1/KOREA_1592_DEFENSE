"""
Meshy AI REST API v2 Batch 3D Unit Generator (Imjin War 1592 RTS)
-----------------------------------------------------------------
Reads MESHY_API_KEY from `.env`, generates all Busanjin Battle historical
Joseon & Japanese units via Meshy REST API v2:
  1) Text-to-3D Preview (A-Pose, latest model)
  2) Text-to-3D Refine (PBR Textures)
  3) Auto-Rigging (/openapi/v2/rigging -> rigged GLB + Walk/Run GLBs)
  4) Downloads rigged & animated .glb files into `assets/models_3d/<unit>/`

Usage:
  python pipelines/meshy/generate_all_units.py --units joseon_archer japan_arquebus
  python pipelines/meshy/generate_all_units.py --all
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


API_BASE = "https://api.meshy.ai/openapi"

UNIT_PROMPTS = {
    "joseon_archer": {
        "name": "조선 각궁수",
        "weapon": "bow",
        "prompt": (
            "16th century Korean Joseon Dynasty military archer soldier during Imjin War 1592, "
            "wearing navy blue military robe with dark iron lamellar chest armor, traditional black "
            "Joseon felt military hat Jeonrip with red tassel, leather arrow quiver at waist, "
            "clean realistic RTS game character, strong sharp silhouette, full body, A-pose"
        ),
    },
    "joseon_spearman": {
        "name": "조선 장창수",
        "weapon": "spear",
        "prompt": (
            "16th century Korean Joseon Dynasty infantry spearman soldier during Imjin War 1592, "
            "wearing deep blue military tunic with iron plate chest armor, black Jeonrip helmet "
            "with chin strap, leather shin guards, clean realistic RTS game character, "
            "strong readable silhouette, full body, A-pose"
        ),
    },
    "joseon_shield": {
        "name": "조선 환도·방패병",
        "weapon": "sword",
        "prompt": (
            "16th century Korean Joseon Dynasty heavy shield infantry soldier during Imjin War 1592, "
            "wearing dark blue brigandine armor Dujeonggap with brass studs, iron dome helmet, "
            "padded shoulder guards, clean realistic RTS game character, full body, A-pose"
        ),
    },
    "joseon_jeongbal": {
        "name": "정발 첨사 (영웅)",
        "weapon": "sword",
        "prompt": (
            "16th century Korean Joseon Dynasty military general hero Jeong Bal during Imjin War 1592, "
            "wearing ornate crimson and gold-studded brigandine armor Dujeonggap, ornate iron helmet "
            "with red plume, royal blue sash, commanding heroic stance, clean realistic RTS game hero, "
            "full body, A-pose"
        ),
    },
    "joseon_peasant": {
        "name": "조선 백성 (일꾼)",
        "weapon": "none",
        "prompt": (
            "16th century Korean Joseon Dynasty civilian villager worker during Imjin War 1592, "
            "wearing simple off-white cotton hanbok jacket and trousers tied at ankles, straw sandals, "
            "bamboo hat Paeraengi, cloth headband, clean realistic RTS worker character, full body, A-pose"
        ),
    },
    "japan_ashigaru": {
        "name": "왜군 야리 아시가루",
        "weapon": "spear",
        "prompt": (
            "16th century Japanese Sengoku period Ashigaru foot soldier during Imjin War 1592, "
            "wearing black lacquered conical Jingasa hat with gold crest, crimson and black light "
            "chest armor Do, shin guards, clean realistic RTS game character, strong silhouette, "
            "full body, A-pose"
        ),
    },
    "japan_arquebus": {
        "name": "왜군 조총병 (텟포 아시가루)",
        "weapon": "arquebus",
        "prompt": (
            "16th century Japanese Sengoku period Teppo Ashigaru matchlock arquebusier soldier 1592, "
            "wearing black conical Jingasa helmet, dark red lacquered chest armor, gunpowder flask "
            "and ammunition pouch at waist, clean realistic RTS game character, sharp silhouette, "
            "full body, A-pose"
        ),
    },
    "japan_samurai": {
        "name": "왜군 중갑 사무라이",
        "weapon": "sword",
        "prompt": (
            "16th century Japanese Sengoku period elite heavy armored Samurai warrior during Imjin War 1592, "
            "wearing ornate crimson and black lacquered O-yoroi armor, Kabuto helmet with golden crescent "
            "moon crest, armored shoulder plates Sode, clean realistic RTS game elite unit, full body, A-pose"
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
    raise RuntimeError("MESHY_API_KEY not found in environment or .env")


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
        print(f"  [{label}] status={status} progress={prog}%", flush=True)
        if status == "SUCCEEDED":
            return res
        if status in ("FAILED", "EXPIRED", "CANCELED"):
            raise RuntimeError(f"Task {label} ({task_id}) failed: {res}")
        if time.time() - t0 > timeout_sec:
            raise TimeoutError(f"Task {label} ({task_id}) timed out")
        time.sleep(poll_sec)


def download_file(url, out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "KoreaDefenseRTS/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(out_path, "wb") as f:
        f.write(resp.read())
    print(f"  [SAVED] {out_path} ({os.path.getsize(out_path):,} bytes)", flush=True)


def rig_and_download(unit_id, input_task_id, weapon, api_key, unit_dir):
    final_glb = os.path.join(unit_dir, f"{unit_id}_rigged.glb")
    rig_endpoint = "/v1/rigging"
    rig_resp = api_request("POST", rig_endpoint, api_key, {
        "input_task_id": input_task_id,
        "height_meters": 1.75,
    })
    print(f"  Rigging POST response: {rig_resp}", flush=True)
    rig_id = rig_resp.get("result") or rig_resp.get("id")
    if not rig_id:
        raise RuntimeError(f"No rig_id in response: {rig_resp}")
    rig_done = poll_task(rig_endpoint, rig_id, api_key, f"{unit_id}:rigging")

    result_block = rig_done.get("result", {})
    rigged_url = result_block.get("rigged_character_glb_url")
    if rigged_url:
        download_file(rigged_url, final_glb)

    basic_anims = result_block.get("basic_animations", {})
    walk_url = basic_anims.get("walking_glb_url")
    if walk_url:
        download_file(walk_url, os.path.join(unit_dir, f"{unit_id}_walk.glb"))
    run_url = basic_anims.get("running_glb_url")
    if run_url:
        download_file(run_url, os.path.join(unit_dir, f"{unit_id}_run.glb"))
    return rig_id


def generate_unit(unit_id, spec, api_key, out_root="assets/models_3d", skip_existing=True):
    unit_dir = os.path.join(out_root, unit_id)
    final_glb = os.path.join(unit_dir, f"{unit_id}_rigged.glb")
    if skip_existing and os.path.exists(final_glb):
        print(f"[SKIP] {unit_id} already exists at {final_glb}")
        return

    os.makedirs(unit_dir, exist_ok=True)
    print(f"\n=== Generating {unit_id} ({spec['name']}) ===", flush=True)

    # 1. Text-to-3D Preview (A-Pose, latest model)
    prev_resp = api_request("POST", "/v2/text-to-3d", api_key, {
        "mode": "preview",
        "prompt": spec["prompt"],
        "ai_model": "latest",
        "pose_mode": "a-pose",
        "should_remesh": True,
        "target_polycount": 10000,
    })
    prev_id = prev_resp["result"]
    print(f"  Preview task_id: {prev_id}", flush=True)
    poll_task("/v2/text-to-3d", prev_id, api_key, f"{unit_id}:preview")

    # 2. Text-to-3D Refine (PBR Texture)
    ref_resp = api_request("POST", "/v2/text-to-3d", api_key, {
        "mode": "refine",
        "preview_task_id": prev_id,
        "enable_pbr": True,
    })
    ref_id = ref_resp["result"]
    print(f"  Refine task_id: {ref_id}", flush=True)
    ref_done = poll_task("/v2/text-to-3d", ref_id, api_key, f"{unit_id}:refine")

    tex_glb_url = ref_done.get("model_urls", {}).get("glb")
    if tex_glb_url:
        download_file(tex_glb_url, os.path.join(unit_dir, f"{unit_id}_textured.glb"))

    # 3. Auto-Rigging (Mixamo skeleton + default Walk/Run animations)
    rig_id = rig_and_download(unit_id, ref_id, spec["weapon"], api_key, unit_dir)

    with open(os.path.join(unit_dir, "meshy_meta.json"), "w", encoding="utf-8") as f:
        json.dump({
            "unit_id": unit_id,
            "preview_task_id": prev_id,
            "refine_task_id": ref_id,
            "rig_task_id": rig_id,
            "weapon": spec["weapon"],
        }, f, indent=2, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--units", nargs="+", default=[], help="Specific unit IDs to generate")
    parser.add_argument("--all", action="store_true", help="Generate all 8 core Busanjin units")
    parser.add_argument("--rig-unit", default="", help="Rig an existing unit refine task_id")
    parser.add_argument("--rig-task-id", default="", help="Existing Meshy refine task_id to rig")
    parser.add_argument("--out", default="assets/models_3d", help="Output directory")
    args = parser.parse_args()

    api_key = load_api_key()
    if args.rig_unit and args.rig_task_id:
        unit_dir = os.path.join(args.out, args.rig_unit)
        os.makedirs(unit_dir, exist_ok=True)
        rig_and_download(args.rig_unit, args.rig_task_id, "bow", api_key, unit_dir)
        return

    targets = list(UNIT_PROMPTS.keys()) if args.all else args.units
    if not targets:
        print("Specify --all or --units <unit_id ...>. Available:", list(UNIT_PROMPTS.keys()))
        sys.exit(1)

    for uid in targets:
        if uid not in UNIT_PROMPTS:
            print(f"[WARN] Unknown unit '{uid}', skipping.")
            continue
        generate_unit(uid, UNIT_PROMPTS[uid], api_key, out_root=args.out)


if __name__ == "__main__":
    main()
