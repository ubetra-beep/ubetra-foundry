#!/usr/bin/env python3
# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Parametric chastity cage generator CLI.

Usage:
  /workspace/toybuilder/cage/venv/bin/python generate.py \
      --spec presets/example_frenum.json --out out_frenum --draft
  /workspace/toybuilder/cage/venv/bin/python generate.py \
      --spec presets/example_frenum.json --out out_frenum --final
"""
import argparse
import gc
import json
import os
import sys
import time
import numpy as np
import trimesh
import manifold3d as mf
from skimage.measure import marching_cubes

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from body import build_body
from headlock import HeadlockPlacementError, check_piercing_against_headlock
from piercing import apply_piercing
from qa import run_qa
from render import render_all, render_headlock_section
from watermark import sign_exported_meshes


def _log(msg):
    print(f"[{time.strftime('%I:%M:%S %p')}] {msg}", flush=True)


def _extract_manifold_mesh(field, xs, ys, zs, h, simplify_tol=2e-3):
    verts, faces, _, _ = marching_cubes(field, level=0.0, spacing=(h, h, h))
    verts = verts + np.array([xs[0], ys[0], zs[0]], dtype=np.float64)
    # Orient consistently and clean via manifold3d
    M = mf.Manifold(
        mf.Mesh(
            vert_properties=np.asarray(verts, dtype=np.float32),
            tri_verts=np.asarray(faces, dtype=np.uint32),
        )
    )
    parts = M.decompose()
    if not parts:
        raise RuntimeError("Marching cubes produced an empty manifold.")
    M = max(parts, key=lambda p: p.volume())
    if simplify_tol > 0:
        M = M.simplify(simplify_tol)
    gm = M.to_mesh()
    mesh = trimesh.Trimesh(
        vertices=np.asarray(gm.vert_properties)[:, :3],
        faces=np.asarray(gm.tri_verts),
        process=False,
    )
    if mesh.volume < 0:
        mesh.invert()
    return mesh, int(M.genus())


def main():
    ap = argparse.ArgumentParser(description="Parametric SDF chastity cage generator.")
    ap.add_argument("--spec", required=True, help="Path to JSON specification file.")
    ap.add_argument("--out", required=True, help="Output directory.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--draft", action="store_true", help="Fast draft resolution (0.40 mm voxels).")
    mode.add_argument("--final", action="store_true", help="High-resolution final build (0.22 mm voxels).")
    ap.add_argument("--voxel-mm", type=float, default=None, help="Override voxel size in mm.")
    ap.add_argument("--no-render", action="store_true", help="Skip VTK image rendering.")
    ap.add_argument(
        "--voronoi-preset",
        default=None,
        help="Optional Voronoi Organic Filigree preset: pa12s_vapor, titanium_dmls, or titanium_dmls_light.",
    )
    args = ap.parse_args()

    t0 = time.time()
    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)

    os.makedirs(args.out, exist_ok=True)
    res_cfg = spec.get("resolution", {})
    if args.voxel_mm is not None:
        h = float(args.voxel_mm)
        mode_tag = f"custom({h}mm)"
    elif args.final:
        h = float(res_cfg.get("final_voxel_mm", 0.22))
        mode_tag = "final"
    else:
        h = float(res_cfg.get("draft_voxel_mm", 0.40))
        mode_tag = "draft"

    name = spec.get("name", os.path.splitext(os.path.basename(args.spec))[0])
    _log(f"Building '{name}' in {mode_tag} mode (voxel={h} mm)...")

    try:
        body = build_body(spec, h=h)
    except (HeadlockPlacementError, ValueError) as exc:
        _log(f"HEADLOCK ERROR: {exc}")
        raise SystemExit(2) from exc
    _log(f"Body SDF built: grid {body.shell_sdf.shape} ({time.time() - t0:.1f}s)")

    body_info = body.profile_info
    headlock = body_info.get("headlock") or {}
    if headlock:
        _log(
            "Headlock lip: "
            f"Y={headlock.get('headlock_lip_y_mm')} mm, "
            f"{headlock.get('headlock_from_tip_mm')} mm back from inside tip along the cage bend, "
            f"glans={headlock.get('glans_length_mm')} mm, "
            f"adjust={headlock.get('headlock_adjust_mm')} mm "
            f"(+adjust moves the lip rearward)"
        )
        for warning in headlock.get("warnings") or []:
            _log(f"  HEADLOCK WARNING: {warning}")
        try:
            piercing_fit = check_piercing_against_headlock(spec, headlock)
        except HeadlockPlacementError as exc:
            _log(f"HEADLOCK ERROR: {exc}")
            raise SystemExit(2) from exc
        for warning in piercing_fit.get("warnings") or []:
            _log(f"  PIERCING WARNING: {warning}")
        headlock["piercing"] = piercing_fit
        body_info["headlock"] = headlock

    voronoi_preset = args.voronoi_preset or (spec.get("shell") or {}).get("voronoi_preset")
    voronoi_qa = None
    if voronoi_preset:
        from body import BodyResult
        from voronoi_filigree import build_voronoi_filigree, cubic_resample, envelope_from_body
        from voronoi_presets import get_preset

        quality = "final" if args.final else "draft"
        vpreset = get_preset(voronoi_preset, quality=quality)
        env = envelope_from_body(body, grid_mm=float(vpreset["grid_mm"]))
        pierced_solid, _, p_info = apply_piercing(body, spec)
        pierced_rs = cubic_resample(pierced_solid, body.xs, body.ys, body.zs, env["xs"], env["ys"], env["zs"])
        shell_rs = cubic_resample(body.shell_sdf, body.xs, body.ys, body.zs, env["xs"], env["ys"], env["zs"])
        # Bosses are solid in the pierced field and air in the unpierced shell.
        boss = (pierced_rs < -0.05) & (shell_rs > 0.05)
        if np.any(boss):
            from scipy.ndimage import distance_transform_edt, gaussian_filter
            # Keep-out helper distance only; the working Voronoi field stays continuous.
            occ = gaussian_filter(boss.astype(np.float32), sigma=max(1.0, 0.8 / float(env["grid_mm"])))
            inside = occ > 0.22
            grid = float(env["grid_mm"])
            dist_out = distance_transform_edt(~inside) * grid
            dist_in = distance_transform_edt(inside) * grid
            env["keepout_sdf"] = (dist_out - dist_in).astype(np.float32)
        _log(f"Voronoi Organic Filigree ({vpreset['name']}, {quality}, grid {vpreset['grid_mm']} mm)...")
        vres = build_voronoi_filigree(env, preset_name=vpreset["name"], quality=quality)
        voronoi_qa = vres["qa"]
        body = BodyResult(
            xs=env["xs"],
            ys=env["ys"],
            zs=env["zs"],
            h=float(env["grid_mm"]),
            outer_sdf=env["outer_sdf"],
            cavity_sdf=env["cavity_sdf"],
            shell_sdf=vres["field"],
            profile_info=body.profile_info,
        )
        h = float(env["grid_mm"])
        final_sdf, _, p_info = apply_piercing(body, spec)
        _log(f"Piercing ({p_info['type']}, {p_info['status']}) re-applied on Voronoi field ({time.time() - t0:.1f}s)")
    else:
        final_sdf, _, p_info = apply_piercing(body, spec)
        _log(f"Piercing ({p_info['type']}, {p_info['status']}) applied ({time.time() - t0:.1f}s)")
    mesh, genus = _extract_manifold_mesh(final_sdf, body.xs, body.ys, body.zs, h)
    del body, final_sdf
    gc.collect()
    _log(f"Mesh extracted: {len(mesh.faces):,} faces, watertight={mesh.is_watertight}, genus={genus} ({time.time() - t0:.1f}s)")

    # Export 3MF and STL (omit STL if > 25 MB)
    path_3mf = os.path.join(args.out, f"{name}.3mf")
    path_stl = os.path.join(args.out, f"{name}.stl")
    mesh.export(path_3mf)
    mesh.export(path_stl)
    stl_bytes = os.path.getsize(path_stl)
    stl_exported = path_stl
    if stl_bytes > 25 * 1024 * 1024:
        os.remove(path_stl)
        stl_exported = None
        _log(f"STL omitted (>25 MB); 3MF saved at {path_3mf} ({os.path.getsize(path_3mf) / 1e6:.2f} MB)")
    else:
        _log(f"Exported 3MF ({os.path.getsize(path_3mf) / 1e6:.2f} MB) and STL ({stl_bytes / 1e6:.2f} MB)")
    signed = sign_exported_meshes([path_3mf, stl_exported])
    _log(f"Signed {', '.join(os.path.basename(p) for p in signed)} with Ubetra Foundry watermark")

    # QA measurements
    report = run_qa(mesh, spec, body_info, p_info, genus=genus)
    report["build"] = {
        "name": name,
        "mode": mode_tag,
        "voxel_mm": h,
        "runtime_s": round(time.time() - t0, 2),
        "files": {"3mf": path_3mf, "stl": stl_exported},
    }
    if voronoi_qa is not None:
        report["voronoi"] = voronoi_qa
        report["build"]["voronoi_preset"] = voronoi_preset

    # Render grid & closeups
    if not args.no_render:
        grid_p, close_p = render_all(mesh, args.out, p_info, title_prefix=f"{name} ({mode_tag})")
        report["build"]["files"]["grid_png"] = grid_p
        report["build"]["files"]["closeups_png"] = close_p
        section_p = render_headlock_section(mesh, args.out, body_info, title_prefix=f"{name} ({mode_tag})")
        report["build"]["files"]["section_side_png"] = section_p
        _log(f"Rendered grid, closeups, and headlock side section ({time.time() - t0:.1f}s)")

    report["build"]["runtime_s"] = round(time.time() - t0, 2)
    report_path = os.path.join(args.out, "report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Concise summary
    chk = report["checks"]
    ms = report["mesh"]
    _log(
        f"DONE in {report['build']['runtime_s']}s | wt={chk['watertight']} bodies={ms['bodies']} "
        f"vol={ms['volume_mm3']} mm3 | Ti={ms['mass_g'].get('Ti-6Al-4V')}g PA12={ms['mass_g'].get('PA12')}g"
    )
    if report.get("blind_skin"):
        _log(f"  Blind skin: min={report['blind_skin'].get('min_mm')} mm, on-axis={report['blind_skin'].get('on_axis_mm')} mm")
    if report.get("thread_engagement"):
        te = report["thread_engagement"]
        _log(
            f"  Threads: full={te.get('full_threads')} ({te.get('full_bore_mm')} mm), "
            f"max_partial={te.get('max_partial_threads')} ({te.get('max_side_bore_mm')} mm) | "
            f"metal_ok={te.get('guideline_metal_ok')} plastic_ok={te.get('guideline_plastic_ok')}"
        )


if __name__ == "__main__":
    main()
