#!/usr/bin/env python3
"""
Master Headless Blender 5.3.1 Asset Pipeline Orchestrator (`generate_assets.py`).

Dynamically derives all 30 required `.glb` assets and triangle budgets from `layout.json`
and invokes each modular procedural builder in `scripts/blender/builders/{asset_id}.py`
to build, audit, and export `assets/models/{asset_id}.glb`.

Usage:
  # Build & export all 30 models into assets/models/*.glb:
  blender --background --python scripts/blender/generate_assets.py

  # Build & export a specific subset of models:
  blender --background --python scripts/blender/generate_assets.py -- --only walker,foundry

  # Build without rendering Eevee contact comparison sheets:
  blender --background --python scripts/blender/generate_assets.py -- --only command_center --skip-sheets

  # List all 30 layout.json assets and verify modular builder mappings:
  blender --background --python scripts/blender/generate_assets.py -- --list
  python scripts/blender/generate_assets.py --list
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
import runpy
import shutil
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
BUILDERS_DIR = os.path.join(SCRIPT_DIR, "builders_joseon")
LAYOUT_PATH = os.path.join(PROJECT_ROOT, "layout.json")


@dataclass(frozen=True)
class AssetSpec:
    asset_id: str
    glb_name: str
    category: str
    max_tris: int
    builder_path: str


def load_layout(layout_path: str = LAYOUT_PATH) -> dict:
    with open(layout_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_triangle_budget(asset_id: str, category: str, layout: dict) -> int:
    budgets = layout["blender_asset_manifest"]["triangle_budgets"]
    if asset_id == "command_center":
        return int(budgets["command_center_max"])
    if category == "infected_unit":
        return int(budgets["infected_unit_max"])
    if category == "friendly_unit":
        return int(budgets["friendly_unit_max"])
    if category == "building":
        footprint = layout.get("buildings", {}).get(asset_id, {}).get("footprint", [2, 2])
        if list(footprint) == [1, 1]:
            return int(budgets["wall_1x1_max"])
    return int(budgets["building_standard_max"])


def discover_assets_from_layout(layout: dict) -> List[AssetSpec]:
    """
    Derive all 30 required `.glb` assets dynamically from `layout.json` in deterministic order:
      1. 18 buildings (`layout["buildings"]`)
      2. 2 collapsed ruins (`ruin_glb` entries referenced by `layout["buildings"]`)
      3. 4 friendly steampunk units (`layout["units"]["friendly"]`)
      4. 4 infected units (`layout["units"]["infected"]`)
      5. 2 environmental instanced props (`layout["blender_asset_manifest"]["instanced_models"]`)
    """
    ordered_entries: List[Tuple[str, str, str]] = []
    seen_glbs: set[str] = set()

    def _register(asset_id: str, glb_name: Optional[str], category: str) -> None:
        if not glb_name or glb_name in seen_glbs:
            return
        seen_glbs.add(glb_name)
        ordered_entries.append((asset_id, glb_name, category))

    buildings = layout.get("buildings", {})
    ruin_glbs: List[str] = []
    for b_id, b_cfg in buildings.items():
        _register(b_id, b_cfg.get("glb"), "building")
        ruin_glb = b_cfg.get("ruin_glb")
        if ruin_glb and ruin_glb not in ruin_glbs:
            ruin_glbs.append(ruin_glb)

    for ruin_glb in ruin_glbs:
        ruin_id = os.path.splitext(ruin_glb)[0]
        _register(ruin_id, ruin_glb, "ruin")

    units = layout.get("units", {})
    for u_id, u_cfg in units.get("friendly", {}).items():
        _register(u_id, u_cfg.get("glb"), "friendly_unit")

    for u_id, u_cfg in units.get("infected", {}).items():
        _register(u_id, u_cfg.get("glb"), "infected_unit")

    manifest = layout.get("blender_asset_manifest", {})
    for inst_glb in manifest.get("instanced_models", []):
        inst_id = os.path.splitext(inst_glb)[0]
        _register(inst_id, inst_glb, "prop")

    specs: List[AssetSpec] = []
    missing_builders: List[str] = []
    for asset_id, glb_name, category in ordered_entries:
        builder_path = os.path.join(BUILDERS_DIR, f"{asset_id}.py")
        if not os.path.isfile(builder_path):
            missing_builders.append(f"{asset_id} -> {builder_path}")
        specs.append(
            AssetSpec(
                asset_id=asset_id,
                glb_name=glb_name,
                category=category,
                max_tris=get_triangle_budget(asset_id, category, layout),
                builder_path=builder_path,
            )
        )

    if missing_builders:
        raise FileNotFoundError(
            "Missing modular builder script(s) for layout.json asset(s):\n  - "
            + "\n  - ".join(missing_builders)
        )
    return specs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="blender --background --python scripts/blender/generate_assets.py --",
        description=(
            "Master Blender 5.3.1 CLI orchestrator for Korea Defense. "
            "Derives all 30 assets from layout.json and executes scripts/blender/builders/{asset_id}.py "
            "to build, verify, and export assets/models/{asset_id}.glb."
        ),
        add_help=False,
    )
    parser.add_argument(
        "-h",
        "--help",
        action="store_true",
        help="Show this help message and exit cleanly.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all 30 layout.json assets, triangle budgets, builder paths, and target GLBs without building.",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="ASSET[,ASSET...]",
        help="Comma-separated list of asset_ids (e.g. walker,foundry,command_center) to build; omit to build all 30.",
    )
    parser.add_argument(
        "--round",
        type=int,
        default=None,
        metavar="K",
        help="Optional round number override passed to builders (defaults to each builder's approved final round).",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default="",
        metavar="DIR",
        help="Target GLB export directory (defaults to layout.json blender_asset_manifest.output_dir = assets/models/).",
    )
    parser.add_argument(
        "--skip-sheets",
        action="store_true",
        help="Skip Eevee contact-sheet PNG rendering during headless GLB builds.",
    )
    return parser


def extract_cli_args(argv: Sequence[str]) -> List[str]:
    """Extract script arguments after `--` when run under Blender, or direct CLI args under Python."""
    if "--" in argv:
        return list(argv[list(argv).index("--") + 1 :])
    exe_base = os.path.basename(argv[0]).lower() if argv else ""
    if "blender" in exe_base:
        return []
    return list(argv[1:])


def resolve_selected_specs(all_specs: Sequence[AssetSpec], only_tokens: Sequence[str]) -> List[AssetSpec]:
    if not only_tokens:
        return list(all_specs)

    by_id: Dict[str, AssetSpec] = {s.asset_id: s for s in all_specs}
    requested: List[str] = []
    for raw in only_tokens:
        for part in raw.split(","):
            tok = part.strip()
            if not tok:
                continue
            if tok.lower().endswith(".glb"):
                tok = tok[:-4]
            if tok not in requested:
                requested.append(tok)

    unknown = [tok for tok in requested if tok not in by_id]
    if unknown:
        valid_ids = ", ".join(by_id.keys())
        raise ValueError(f"Unknown asset_id(s) in --only: {unknown}. Valid asset_ids ({len(by_id)}): {valid_ids}")

    return [by_id[tok] for tok in requested]


def print_asset_manifest(specs: Sequence[AssetSpec], out_dir: str) -> None:
    print(f"Korea Defense Blender 5.3.1 Asset Manifest ({len(specs)} assets from layout.json):")
    print("-" * 104)
    print(f"{'#':>2s}  {'ASSET_ID':<18s}  {'CATEGORY':<14s}  {'MAX_TRIS':>8s}  {'BUILDER':<38s}  {'TARGET_GLB'}")
    print("-" * 104)
    for idx, spec in enumerate(specs, start=1):
        rel_builder = os.path.relpath(spec.builder_path, PROJECT_ROOT).replace("\\", "/")
        rel_target = os.path.relpath(os.path.join(out_dir, spec.glb_name), PROJECT_ROOT).replace("\\", "/")
        print(
            f"{idx:2d}  {spec.asset_id:<18s}  {spec.category:<14s}  {spec.max_tris:8d}  "
            f"{rel_builder:<38s}  {rel_target}"
        )
    print("-" * 104)


def run_single_builder(
    spec: AssetSpec,
    out_dir: str,
    round_override: Optional[int] = None,
    skip_sheets: bool = False,
) -> dict:
    """
    Execute `scripts/blender/builders/{asset_id}.py` in-process inside Blender 5.3.1,
    capture its audited staged `.glb`, promote it to `assets/models/{asset_id}.glb`,
    and run binary glTF verification on the final exported file.
    """
    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    from builders import _common as C

    captured_exports: List[Tuple[str, dict, int, Optional[Sequence[str]]]] = []
    orig_export = C.export_and_verify_glb
    orig_render_sheet = C.render_contact_sheet
    orig_argv = sys.argv[:]

    def _wrapped_export(
        export_objs,
        out_glb_path: str,
        max_tris: int,
        required_anims: Optional[Sequence[str]] = None,
    ) -> dict:
        audit = orig_export(
            export_objs=export_objs,
            out_glb_path=out_glb_path,
            max_tris=max_tris,
            required_anims=required_anims,
        )
        req_copy = list(required_anims) if required_anims is not None else None
        captured_exports.append((os.path.abspath(out_glb_path), audit, int(max_tris), req_copy))
        return audit

    def _skipped_render_sheet(out_png_path: str, *args, **kwargs) -> str:
        print(f"[{spec.asset_id}] --skip-sheets enabled: skipping contact sheet -> {out_png_path}")
        return out_png_path

    builder_argv = [
        spec.builder_path,
        "--",
        "--out-glb",
        os.path.abspath(os.path.join(out_dir, spec.glb_name)),
    ]
    if not skip_sheets:
        builder_argv.extend([
            "--out-sheet",
            os.path.abspath(os.path.join(PROJECT_ROOT, "artifacts", "joseon_assets", f"{spec.asset_id}_final_compare.png")),
        ])
    if round_override is not None:
        builder_argv.extend(["--round", str(int(round_override))])

    t0 = time.time()
    try:
        C.export_and_verify_glb = _wrapped_export
        if skip_sheets:
            C.render_contact_sheet = _skipped_render_sheet
        sys.argv = builder_argv

        runpy.run_path(spec.builder_path, run_name="__main__")
    finally:
        C.export_and_verify_glb = orig_export
        C.render_contact_sheet = orig_render_sheet
        sys.argv = orig_argv

    if not captured_exports:
        raise RuntimeError(
            f"Builder '{spec.builder_path}' completed without calling builders._common.export_and_verify_glb()."
        )

    staged_glb_path, _, builder_max_tris, required_anims = captured_exports[-1]
    if not os.path.isfile(staged_glb_path):
        raise FileNotFoundError(f"Expected staged GLB not found after building '{spec.asset_id}': {staged_glb_path}")

    os.makedirs(out_dir, exist_ok=True)
    final_glb_path = os.path.abspath(os.path.join(out_dir, spec.glb_name))
    if os.path.abspath(staged_glb_path) != final_glb_path:
        shutil.copy2(staged_glb_path, final_glb_path)

    effective_budget = min(int(spec.max_tris), int(builder_max_tris))
    final_audit = C.audit_glb_binary(
        final_glb_path,
        max_tris=effective_budget,
        required_anims=required_anims,
    )
    dt = time.time() - t0
    kb = final_audit["bytes"] / 1024.0
    anims_desc = ",".join(final_audit["animations"].keys()) if final_audit["animations"] else "static"
    print(
        f"[OK] {spec.glb_name:<22s} | tris={final_audit['triangles']:4d}/{spec.max_tris:4d} "
        f"| min_y={final_audit['min_y']:+.4f} | anims={anims_desc:<22s} | {kb:6.1f} KB | {dt:4.1f}s"
    )
    return final_audit


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw_argv = list(sys.argv if argv is None else argv)
    parser = build_arg_parser()
    cli_tokens = extract_cli_args(raw_argv)
    args = parser.parse_args(cli_tokens)

    if args.help:
        parser.print_help()
        return 0

    layout = load_layout(LAYOUT_PATH)
    default_rel_out = layout.get("blender_asset_manifest", {}).get("output_dir", "assets/models/")
    out_dir = (
        os.path.abspath(args.out_dir)
        if args.out_dir
        else os.path.abspath(os.path.join(PROJECT_ROOT, default_rel_out))
    )

    all_specs = discover_assets_from_layout(layout)
    selected_specs = resolve_selected_specs(all_specs, args.only)

    if args.list:
        print_asset_manifest(selected_specs, out_dir)
        return 0

    try:
        import bpy  # noqa: F401
    except ImportError as exc:
        print(
            "ERROR: `generate_assets.py` must be executed inside Blender 5.3.1 when building assets:\n"
            '  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" '
            "--background --python scripts/blender/generate_assets.py",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc

    t_start = time.time()
    print("=" * 104)
    print(
        f"Korea Defense Blender 5.3.1 Asset Orchestrator — Building {len(selected_specs)}/{len(all_specs)} "
        f"asset(s) -> {out_dir}"
    )
    print("=" * 104)

    results: List[Tuple[str, dict]] = []
    for idx, spec in enumerate(selected_specs, start=1):
        print(f"\n[{idx}/{len(selected_specs)}] Building '{spec.asset_id}' via {os.path.basename(spec.builder_path)} ...")
        audit = run_single_builder(
            spec=spec,
            out_dir=out_dir,
            round_override=args.round,
            skip_sheets=bool(args.skip_sheets),
        )
        results.append((spec.asset_id, audit))

    total_dt = time.time() - t_start
    print("\n" + "=" * 104)
    print(f"COMPLETED {len(results)}/{len(selected_specs)} ASSET BUILD(S) IN {total_dt:.1f}s -> {out_dir}")
    print("=" * 104)
    return 0


if __name__ == "__main__":
    main()
