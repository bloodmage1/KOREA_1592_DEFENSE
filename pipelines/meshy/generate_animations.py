"""
Meshy AI Animation API Batch Generator (Attack + Death for all 8 units)
-----------------------------------------------------------------------
Uses the already-rigged `rig_task_id` of each unit to generate real
combat Attack animations (Archery Shot, Thrust Slash, Sword Slash,
Arquebus Shoot) and Death collapse animations (~3 credits per clip).

Usage:
  python pipelines/meshy/generate_animations.py
"""

import concurrent.futures
import json
import os
import time
import urllib.error
import urllib.request


API_BASE = "https://api.meshy.ai/openapi"

# Verified Meshy Fighting Animation Library IDs:
#   224 = Archery Shot
#   240 = Thrust Slash (Spear)
#   219 = Right-hand Sword Slash
#   234 = Walk Forward While Shooting (Arquebus)
#     4 = Attack (Peasant)
#     8 = Dead (Fall & die)
UNIT_ANIMS = {
    "joseon_archer": {"rig_id_fallback": "01a2936f-7654-727d-8273-e00a7749cabc", "attack": 224, "death": 8},
    "joseon_spearman": {"attack": 240, "death": 8},
    "joseon_shield": {"attack": 219, "death": 8},
    "joseon_jeongbal": {"attack": 219, "death": 8},
    "joseon_peasant": {"attack": 4, "death": 8},
    "japan_ashigaru": {"attack": 240, "death": 8},
    "japan_arquebus": {"attack": 234, "death": 8},
    "japan_samurai": {"attack": 219, "death": 8},
}


def load_api_key(env_path=".env"):
    if os.environ.get("MESHY_API_KEY"):
        return os.environ["MESHY_API_KEY"].strip()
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


def poll_task(endpoint, task_id, api_key, label, poll_sec=4, timeout_sec=300):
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
    req = urllib.request.Request(url, headers={"User-Agent": "KoreaDefenseRTS/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(out_path, "wb") as f:
        f.write(resp.read())
    print(f"  [SAVED] {out_path} ({os.path.getsize(out_path):,} bytes)", flush=True)


def run_anim_job(unit_id, anim_name, rig_id, action_id, api_key, unit_dir):
    out_glb = os.path.join(unit_dir, f"{unit_id}_{anim_name}.glb")
    if os.path.exists(out_glb):
        print(f"[SKIP] {out_glb} exists", flush=True)
        return

    endpoint = "/v1/animations"
    resp = api_request("POST", endpoint, api_key, {
        "rig_task_id": rig_id,
        "action_id": action_id,
    })
    task_id = resp.get("result") or resp.get("id")
    done = poll_task(endpoint, task_id, api_key, f"{unit_id}:{anim_name}({action_id})")
    glb_url = done.get("result", {}).get("animation_glb_url")
    if not glb_url:
        raise RuntimeError(f"No animation_glb_url in response: {done}")
    download_file(glb_url, out_glb)


def main():
    api_key = load_api_key()
    jobs = []
    for uid, cfg in UNIT_ANIMS.items():
        unit_dir = os.path.join("assets/models_3d", uid)
        meta_path = os.path.join(unit_dir, "meshy_meta.json")
        rig_id = cfg.get("rig_id_fallback", "")
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                rig_id = json.load(f).get("rig_task_id", rig_id)
        if not rig_id:
            print(f"[WARN] No rig_task_id for {uid}, skipping")
            continue
        jobs.append((uid, "attack", rig_id, cfg["attack"], unit_dir))
        jobs.append((uid, "death", rig_id, cfg["death"], unit_dir))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(run_anim_job, *j[:4], api_key, j[4]) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            try:
                fut.result()
            except Exception as exc:
                print(f"[ERROR] {exc}", flush=True)


if __name__ == "__main__":
    main()
