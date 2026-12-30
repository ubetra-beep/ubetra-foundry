#!/usr/bin/env python3
# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Optional Voronoi Organic Filigree build path.

Turns a solid envelope / cavity SDF pair, or a watertight mesh, into an
organic open-cell cage or shell. The working field stays a continuous float
SDF for the whole run: cubic spline resampling, Gaussian smoothing of float
fields, smoothstep rim fades, and Gaussian dimple fill. Binary-mask EDT
re-distancing is never used to rebuild the SDF.

CLI:
  python voronoi_filigree.py --preset pa12s_vapor --demo-shell --quality smoke --out run_dir
  python voronoi_filigree.py --preset titanium_dmls --sdf-npz envelope.npz --out run_dir
  python voronoi_filigree.py --preset titanium_dmls_light --demo-shell --quality draft --out run_dir
  python voronoi_filigree.py --preset pa12s_vapor --mesh solid_shell.stl --out run_dir
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import trimesh
from scipy.ndimage import (
    binary_dilation,
    distance_transform_edt,
    gaussian_filter,
    label,
    map_coordinates,
    maximum_filter,
    spline_filter,
)
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from sdf_ops import iround, smax, smin, smootherstep  # noqa: E402
from voronoi_presets import get_preset, list_presets, resolve_preset_name  # noqa: E402
from voronoi_qa import classify_air_regions, run_voronoi_qa  # noqa: E402
from watermark import sign_exported_meshes  # noqa: E402

try:
    import manifold3d as mf
except ImportError:  # pragma: no cover
    mf = None


_ENVELOPE_FIELDS = (
    "outer_sdf",
    "cavity_sdf",
    "shell_sdf",
    "opening_sdf",
    "keepout_sdf",
    "spacing_grade_sdf",
)


def _log(msg: str) -> None:
    print(f"[{time.strftime('%I:%M:%S %p')}] {msg}", flush=True)


def _as_f32(arr: np.ndarray) -> np.ndarray:
    return np.asarray(arr, dtype=np.float32)


def _release(*objs: Any) -> None:
    for obj in objs:
        del obj
    gc.collect()


def make_grid(bounds_min: Sequence[float], bounds_max: Sequence[float], grid_mm: float):
    xs = np.arange(bounds_min[0], bounds_max[0] + 0.5 * grid_mm, grid_mm, dtype=np.float64)
    ys = np.arange(bounds_min[1], bounds_max[1] + 0.5 * grid_mm, grid_mm, dtype=np.float64)
    zs = np.arange(bounds_min[2], bounds_max[2] + 0.5 * grid_mm, grid_mm, dtype=np.float64)
    return xs, ys, zs


def ellipsoid_sdf(x, y, z, rx, ry, rz, cx=0.0, cy=0.0, cz=0.0):
    """Cheap Lipschitz ellipsoid SDF, negative inside."""
    k0 = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 + ((z - cz) / rz) ** 2)
    return ((k0 - 1.0) * min(rx, ry, rz)).astype(np.float32)


def _closed_shell(outer: np.ndarray, cavity: np.ndarray) -> np.ndarray:
    return np.maximum(outer, -cavity).astype(np.float32)


def _looks_like_cut_sdf(opening: Optional[np.ndarray]) -> bool:
    if opening is None:
        return False
    return bool(float(np.min(opening)) < -0.05 and float(np.max(opening)) > 0.05)


def opening_field_from_shell(
    shell: np.ndarray,
    outer: np.ndarray,
    cavity: np.ndarray,
    existing: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Keep a fade field that stays positive in remaining wall and negative in cuts.

    ``closed - shell`` is ~0 on the remaining wall, so it must not replace an
    analytic opening distance. Cut voxels are forced negative so rims still fade.
    """
    closed = _closed_shell(outer, cavity)
    cut_amount = np.maximum(np.asarray(shell, dtype=np.float32) - closed, 0.0).astype(np.float32)
    if existing is None:
        # No analytic cut: remaining wall stays mildly positive, cuts go negative.
        derived = np.where(cut_amount > 0.02, -cut_amount, 1.0).astype(np.float32)
        return derived
    out = np.asarray(existing, dtype=np.float32).copy()
    cut = cut_amount > 0.02
    if np.any(cut):
        out[cut] = np.minimum(out[cut], -cut_amount[cut])
    return out


def reconstruct_shell_sdf(env: Dict[str, Any], fillet_mm: float = 0.0) -> np.ndarray:
    """Rebuild the opened shell without dropping pre-cut nose or rear openings."""
    outer = env["outer_sdf"]
    cavity = env["cavity_sdf"]
    closed = _closed_shell(outer, cavity)
    shell = closed
    prior = env.get("shell_sdf")
    if prior is not None:
        # Keep any voxel the original shell already opened.
        shell = np.maximum(shell, np.asarray(prior, dtype=np.float32)).astype(np.float32)
    opening = env.get("opening_sdf")
    if _looks_like_cut_sdf(opening):
        cut = np.asarray(opening, dtype=np.float32)
        if fillet_mm > 1e-4:
            shell = iround(shell.astype(np.float64), -cut.astype(np.float64), float(fillet_mm)).astype(
                np.float32
            )
        else:
            shell = np.maximum(shell, -cut).astype(np.float32)
    env["opening_sdf"] = opening_field_from_shell(shell, outer, cavity, opening)
    return shell


def make_demo_envelope(
    grid_mm: float = 0.36,
    wall_mm: float = 2.20,
    radii: Tuple[float, float, float] = (8.6, 15.0, 7.6),
    pad_mm: float = 3.2,
    rear_cut_y_mm: Optional[float] = None,
    nose_slot: bool = True,
) -> Dict[str, Any]:
    """Small synthetic hollow shell used by smoke tests and the CLI demo.

    Coordinates follow Foundry: +Y toward the closed tip, rear opening at low Y.
    """
    rx, ry, rz = (float(v) for v in radii)
    cy = ry + 1.0
    if rear_cut_y_mm is None:
        rear_cut_y_mm = 2.4
    xmin, xmax = -rx - pad_mm, rx + pad_mm
    ymin, ymax = -pad_mm, cy + ry + pad_mm
    zmin, zmax = -rz - pad_mm, rz + pad_mm
    xs, ys, zs = make_grid((xmin, ymin, zmin), (xmax, ymax, zmax), grid_mm)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    outer = ellipsoid_sdf(X, Y, Z, rx, ry, rz, cy=cy)
    cavity = ellipsoid_sdf(
        X, Y, Z, max(rx - wall_mm, 1.2), max(ry - wall_mm, 1.2), max(rz - wall_mm, 1.2), cy=cy
    )
    rear = (Y - float(rear_cut_y_mm)).astype(np.float32)
    opening = rear
    nose_cut = None
    if nose_slot:
        y_slot = cy + ry - 3.4
        nose_cut = np.maximum(
            np.sqrt((X / 3.4) ** 2 + ((Y - y_slot) / 2.2) ** 2 + ((Z + rz * 0.35) / 1.8) ** 2) - 1.0,
            -(Y - (y_slot - 2.6)),
        ).astype(np.float32)
        opening = np.minimum(opening, nose_cut).astype(np.float32)
    fillet = min(0.55, 0.40 * float(wall_mm))
    shell = _closed_shell(outer, cavity)
    shell = iround(shell.astype(np.float64), -rear.astype(np.float64), fillet).astype(np.float32)
    if nose_cut is not None:
        shell = iround(shell.astype(np.float64), -nose_cut.astype(np.float64), fillet).astype(np.float32)
    # Keep-out boss on the +X wall, away from the rear rim.
    boss = np.sqrt((X - (rx - 0.2)) ** 2 + (Y - (cy + 2.0)) ** 2 + (Z - 0.0) ** 2) - 2.3
    env = {
        "xs": xs.astype(np.float32),
        "ys": ys.astype(np.float32),
        "zs": zs.astype(np.float32),
        "grid_mm": float(grid_mm),
        "outer_sdf": _as_f32(outer),
        "cavity_sdf": _as_f32(cavity),
        "shell_sdf": _as_f32(shell),
        "opening_sdf": _as_f32(opening),
        "keepout_sdf": _as_f32(boss),
        "wall_mm": float(wall_mm),
        "nose_slot_center_mm": [0.0, float(cy + ry - 3.4), float(-rz * 0.35)] if nose_slot else None,
    }
    env["opening_sdf"] = opening_field_from_shell(env["shell_sdf"], env["outer_sdf"], env["cavity_sdf"], opening)
    _release(X, Y, Z, outer, cavity, rear, nose_cut, boss)
    return env


def cubic_resample(
    field: np.ndarray,
    src_xs: np.ndarray,
    src_ys: np.ndarray,
    src_zs: np.ndarray,
    dst_xs: np.ndarray,
    dst_ys: np.ndarray,
    dst_zs: np.ndarray,
) -> np.ndarray:
    """Resample a continuous float field with cubic splines (order 3)."""
    src = np.asarray(field, dtype=np.float32)
    if (
        src.shape == (len(dst_xs), len(dst_ys), len(dst_zs))
        and np.allclose(src_xs, dst_xs)
        and np.allclose(src_ys, dst_ys)
        and np.allclose(src_zs, dst_zs)
    ):
        return src.copy()
    filtered = spline_filter(src, order=3, output=np.float32)
    hx = float(src_xs[1] - src_xs[0]) if len(src_xs) > 1 else 1.0
    hy = float(src_ys[1] - src_ys[0]) if len(src_ys) > 1 else 1.0
    hz = float(src_zs[1] - src_zs[0]) if len(src_zs) > 1 else 1.0
    out = np.empty((len(dst_xs), len(dst_ys), len(dst_zs)), dtype=np.float32)
    cj = (dst_ys - src_ys[0]) / hy
    ck = (dst_zs - src_zs[0]) / hz
    jj, kk = np.meshgrid(cj, ck, indexing="ij")
    for i, x in enumerate(dst_xs):
        ci = np.full_like(jj, (x - src_xs[0]) / hx)
        out[i] = map_coordinates(filtered, [ci, jj, kk], order=3, mode="nearest", prefilter=False)
    del filtered, jj, kk, cj, ck
    return out


def resample_envelope(env: Dict[str, Any], grid_mm: float, pad_mm: float = 2.4) -> Dict[str, Any]:
    del pad_mm
    src_h = float(env["grid_mm"])
    if abs(src_h - grid_mm) < 1e-9:
        if "shell_sdf" not in env or env["shell_sdf"] is None:
            env["shell_sdf"] = reconstruct_shell_sdf(env)
        return env
    xs0, ys0, zs0 = env["xs"], env["ys"], env["zs"]
    bounds_min = (float(xs0[0]), float(ys0[0]), float(zs0[0]))
    bounds_max = (float(xs0[-1]), float(ys0[-1]), float(zs0[-1]))
    xs, ys, zs = make_grid(bounds_min, bounds_max, grid_mm)
    out: Dict[str, Any] = {
        "xs": xs.astype(np.float32),
        "ys": ys.astype(np.float32),
        "zs": zs.astype(np.float32),
        "grid_mm": float(grid_mm),
    }
    for key in _ENVELOPE_FIELDS:
        if key in env and env[key] is not None:
            out[key] = cubic_resample(env[key], xs0, ys0, zs0, xs, ys, zs)
            env[key] = None
    for key in ("wall_mm", "nose_slot_center_mm", "bores", "spacing_regions"):
        if key in env:
            out[key] = env[key]
    if "shell_sdf" not in out or out["shell_sdf"] is None:
        out["shell_sdf"] = reconstruct_shell_sdf(out)
    gc.collect()
    return out


def envelope_from_mesh(mesh: trimesh.Trimesh, grid_mm: float, pad_mm: float = 3.0) -> Dict[str, Any]:
    """Sample a watertight mesh onto a continuous SDF grid.

    Prefers a hollow shell: exterior air touches the grid boundary, cavity air
    does not. Outer and cavity SDFs are derived from the mesh signed distance
    plus that flood classification. Pair this with analytic SDFs when available.
    """
    if not isinstance(mesh, trimesh.Trimesh):
        mesh = trimesh.load(mesh, force="mesh")
    bounds = mesh.bounds
    xs, ys, zs = make_grid(bounds[0] - pad_mm, bounds[1] + pad_mm, grid_mm)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    pts = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    # trimesh signed distance is negative inside the solid, matching Foundry.
    shell = mesh.nearest.signed_distance(pts).astype(np.float32).reshape(X.shape)
    del pts, X, Y, Z
    air = shell >= 0.0
    labeled, n_comp = label(air, structure=np.ones((3, 3, 3), dtype=bool))
    boundary = np.zeros(air.shape, dtype=bool)
    boundary[0] = boundary[-1] = True
    boundary[:, 0] = boundary[:, -1] = True
    boundary[:, :, 0] = boundary[:, :, -1] = True
    exterior_ids = set(int(v) for v in np.unique(labeled[boundary & air]) if v > 0)
    exterior = np.isin(labeled, list(exterior_ids)) if exterior_ids else np.zeros_like(air)
    cavity_air = air & ~exterior
    del labeled, air
    # Continuous proxies: mesh SDF is distance to the nearest shell surface.
    outer = shell.copy()
    cavity = shell.copy()
    # Inside the cavity, cavity_sdf is negative; magnitude is distance to inner wall.
    cavity[cavity_air] = -np.abs(shell[cavity_air])
    cavity[shell < 0.0] = np.abs(shell[shell < 0.0])
    # Outside the outer skin, outer_sdf is positive.
    outer[exterior] = np.abs(shell[exterior])
    outer[shell < 0.0] = -np.abs(shell[shell < 0.0])
    outer[cavity_air] = -np.abs(shell[cavity_air]) - 0.5 * float(grid_mm)
    opening = np.full(shell.shape, 50.0, dtype=np.float32)
    # Opening proxy: cavity air that sits next to exterior air.
    if np.any(cavity_air) and np.any(exterior):
        near_ext = binary_dilation(exterior, iterations=2)
        lip = cavity_air & near_ext
        if np.any(lip):
            # Continuous fade field from a smoothed lip occupancy, not a rebuilt SDF.
            occ = gaussian_filter(lip.astype(np.float32), sigma=max(1.0, 0.8 / grid_mm))
            opening = (0.55 - occ).astype(np.float32)
            del occ
        del near_ext, lip
    env = {
        "xs": xs.astype(np.float32),
        "ys": ys.astype(np.float32),
        "zs": zs.astype(np.float32),
        "grid_mm": float(grid_mm),
        "outer_sdf": _as_f32(outer),
        "cavity_sdf": _as_f32(cavity),
        "shell_sdf": _as_f32(shell),
        "opening_sdf": _as_f32(opening),
        "keepout_sdf": None,
    }
    env["opening_sdf"] = opening_field_from_shell(
        env["shell_sdf"], env["outer_sdf"], env["cavity_sdf"], env["opening_sdf"]
    )
    _release(exterior, cavity_air, outer, cavity, opening)
    return env


def _smooth_base_fields(env: Dict[str, Any], sigma_mm: float, fillet_mm: float = 0.0) -> None:
    h = float(env["grid_mm"])
    prior_shell = None if env.get("shell_sdf") is None else np.asarray(env["shell_sdf"], dtype=np.float32)
    if sigma_mm > 1e-6:
        sig = float(sigma_mm) / h
        env["outer_sdf"] = gaussian_filter(env["outer_sdf"], sigma=sig).astype(np.float32)
        env["cavity_sdf"] = gaussian_filter(env["cavity_sdf"], sigma=sig).astype(np.float32)
        if prior_shell is not None:
            prior_shell = gaussian_filter(prior_shell, sigma=sig).astype(np.float32)
        if env.get("opening_sdf") is not None:
            # Keep analytic openings continuous; only lightly polish the fade field.
            env["opening_sdf"] = gaussian_filter(
                env["opening_sdf"], sigma=max(0.35 * sig, 0.0)
            ).astype(np.float32)
    if prior_shell is not None:
        env["shell_sdf"] = prior_shell
    env["shell_sdf"] = reconstruct_shell_sdf(env, fillet_mm=fillet_mm)


def _sample_points(xs, ys, zs, mask: np.ndarray) -> np.ndarray:
    ii, jj, kk = np.where(mask)
    if len(ii) == 0:
        return np.empty((0, 3), dtype=np.float32)
    return np.column_stack([xs[ii], ys[jj], zs[kk]]).astype(np.float32)


def _interp(field, xs, ys, zs, h, pts: np.ndarray) -> np.ndarray:
    ci = (pts[:, 0] - xs[0]) / h
    cj = (pts[:, 1] - ys[0]) / h
    ck = (pts[:, 2] - zs[0]) / h
    return map_coordinates(field, [ci, cj, ck], order=1, mode="nearest")


def local_site_spacing(
    pts: np.ndarray,
    env: Dict[str, Any],
    preset: Dict[str, Any],
) -> np.ndarray:
    """Uniform spacing, or a graded blend toward fine spacing near rims / pressure zones."""
    L = float(preset["cell_spacing_mm"])
    Lf = float(preset.get("cell_spacing_fine_mm", L))
    n = len(pts)
    if n == 0:
        return np.empty((0,), dtype=np.float32)
    graded = bool(preset.get("graded_spacing")) or env.get("spacing_grade_sdf") is not None or env.get(
        "spacing_regions"
    )
    if (not graded) or abs(L - Lf) < 1e-6:
        return np.full(n, L, dtype=np.float32)

    xs, ys, zs = env["xs"], env["ys"], env["zs"]
    h = float(env["grid_mm"])
    grade = np.zeros(n, dtype=np.float32)
    opening = env.get("opening_sdf")
    if opening is not None:
        d_open = _interp(opening, xs, ys, zs, h, pts)
        fade = max(float(preset.get("rim_fade_end_mm", 2.4)) * 1.6, 1e-3)
        grade = np.maximum(grade, 1.0 - np.clip(d_open / fade, 0.0, 1.0))
    thickness = _interp(env["cavity_sdf"], xs, ys, zs, h, pts) - _interp(
        env["outer_sdf"], xs, ys, zs, h, pts
    )
    t_ref = float(preset.get("wall_thickness_mm", 1.9))
    grade = np.maximum(grade, np.clip((1.12 * t_ref - thickness) / max(0.45 * t_ref, 1e-3), 0.0, 1.0))
    grade_sdf = env.get("spacing_grade_sdf")
    if grade_sdf is not None:
        g = _interp(grade_sdf, xs, ys, zs, h, pts)
        # Negative or subunit values mark fine-spacing regions.
        grade = np.maximum(grade, np.clip(1.0 - g, 0.0, 1.0) if float(np.nanmax(g)) > 1.5 else np.clip(g, 0.0, 1.0))
    for region in env.get("spacing_regions") or []:
        centre = np.asarray(region.get("center_mm", region.get("origin_mm", [0, 0, 0])), dtype=np.float32)
        radius = float(region.get("radius_mm", 6.0))
        dist = np.linalg.norm(pts - centre[None, :], axis=1)
        grade = np.maximum(grade, np.clip(1.0 - dist / max(radius, 1e-3), 0.0, 1.0))
    return (L * (1.0 - grade) + Lf * grade).astype(np.float32)


def generate_sites(
    env: Dict[str, Any],
    preset: Dict[str, Any],
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray]:
    """Poisson-disk sites on the wall mid-surface, with Lloyd relaxation."""
    xs, ys, zs = env["xs"], env["ys"], env["zs"]
    h = float(env["grid_mm"])
    outer, cavity, shell = env["outer_sdf"], env["cavity_sdf"], env["shell_sdf"]
    opening = env.get("opening_sdf")
    keepout = env.get("keepout_sdf")
    prune = float(preset["rim_prune_mm"])
    keep_prune = float(preset["keepout_prune_mm"])

    wall = (shell <= -0.20) & (outer < -0.05) & (cavity > 0.05)
    mid = wall & (np.abs(outer + cavity) <= max(0.55, 1.6 * h))
    if opening is not None:
        mid &= opening >= prune
        wall &= opening >= 0.35 * prune
    if keepout is not None:
        mid &= keepout >= keep_prune
        wall &= keepout >= 0.4 * keep_prune
    cand_mask = mid if np.count_nonzero(mid) > 40 else wall
    if np.count_nonzero(cand_mask) < 8:
        cand_mask = (shell <= -0.10) & (outer < 0.05) & (cavity > -0.05)
        if opening is not None:
            cand_mask &= opening >= 0.5 * prune
        if keepout is not None:
            cand_mask &= keepout >= 0.5 * keep_prune
    cand = _sample_points(xs, ys, zs, cand_mask)
    del wall, mid, cand_mask
    if len(cand) == 0:
        raise RuntimeError("No wall voxels available for Voronoi site generation.")

    # Cap candidates so smoke grids stay cheap.
    max_cand = 80000 if preset.get("quality") != "smoke" else 25000
    if len(cand) > max_cand:
        pick = rng.choice(len(cand), size=max_cand, replace=False)
        cand = cand[pick]

    cand_L = local_site_spacing(cand, env, preset)
    order = rng.permutation(len(cand))
    sites: List[np.ndarray] = []
    site_L_list: List[float] = []
    tree = None
    scale = float(preset["poisson_scale"])
    for idx in order:
        p = cand[idx]
        lp = float(cand_L[idx])
        if tree is not None:
            dist, nn = tree.query(p, k=1)
            other_L = site_L_list[int(nn)] if site_L_list else lp
            if dist < scale * 0.5 * (lp + other_L):
                continue
        sites.append(p)
        site_L_list.append(lp)
        if len(sites) % 32 == 0 or tree is None:
            tree = cKDTree(np.asarray(sites, dtype=np.float32))
    if not sites:
        sites = [cand[int(rng.integers(0, len(cand)))]]
        site_L_list = [float(cand_L[0])]
    sites_arr = np.asarray(sites, dtype=np.float32)

    lloyd_n = int(preset["lloyd_iterations"])
    cand_tree = cKDTree(cand)
    for _ in range(lloyd_n):
        stree = cKDTree(sites_arr)
        _, assign = stree.query(cand, k=1, workers=-1)
        new_sites = sites_arr.copy()
        for s_i in range(len(sites_arr)):
            members = cand[assign == s_i]
            if len(members) == 0:
                continue
            new_sites[s_i] = members.mean(axis=0)
        _, snap = cand_tree.query(new_sites, k=1)
        sites_arr = cand[snap].astype(np.float32)

    # Drop sites that drifted into a rim or keep-out after relaxation.
    keep = np.ones(len(sites_arr), dtype=bool)
    if opening is not None:
        keep &= _interp(opening, xs, ys, zs, h, sites_arr) >= prune
    if keepout is not None:
        keep &= _interp(keepout, xs, ys, zs, h, sites_arr) >= keep_prune
    sites_arr = sites_arr[keep]
    if len(sites_arr) < 8:
        raise RuntimeError(f"Too few Voronoi sites after rim/keep-out pruning ({len(sites_arr)}).")
    site_L = local_site_spacing(sites_arr, env, preset)
    del cand, cand_L, cand_tree
    return sites_arr, site_L


def evaluate_voronoi_field(
    env: Dict[str, Any],
    sites: np.ndarray,
    preset: Dict[str, Any],
    site_L: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Evaluate the smooth open-cell Voronoi SDF and fade it to solid at rims."""
    xs, ys, zs = env["xs"], env["ys"], env["zs"]
    outer, cavity, shell = env["outer_sdf"], env["cavity_sdf"], env["shell_sdf"]
    opening = env.get("opening_sdf")
    keepout = env.get("keepout_sdf")
    nx, ny, nz = shell.shape
    t = float(preset["strut_half_thickness_mm"])
    L = float(preset["cell_spacing_mm"])
    k_env = float(preset["envelope_blend_mm"])
    fade0 = float(preset["rim_fade_start_mm"])
    fade1 = float(preset["rim_fade_end_mm"])
    fade_span = max(fade1 - fade0, 1e-3)
    k_nn = int(min(preset["site_k_neighbors"], len(sites)))
    tree = cKDTree(sites)
    if site_L is None:
        site_L = np.full(len(sites), L, dtype=np.float32)

    field = np.full(shell.shape, 5.0, dtype=np.float32)
    active = shell <= 2.4

    chunk = 12 if preset.get("quality") != "smoke" else 8
    for i0 in range(0, nx, chunk):
        i1 = min(i0 + chunk, nx)
        sub = active[i0:i1]
        if not np.any(sub):
            continue
        ai, aj, ak = np.where(sub)
        gi = ai + i0
        query = np.column_stack([xs[gi], ys[aj], zs[ak]]).astype(np.float32)
        _, idxs = tree.query(query, k=k_nn, workers=-1)
        if k_nn == 1:
            idxs = idxs[:, None]
        pts = sites[idxs]
        p1 = pts[:, 0, :]
        pm = pts[:, 1:, :]
        d1_sq = np.sum((query - p1) ** 2, axis=1, keepdims=True)
        dm_sq = np.sum((query[:, None, :] - pm) ** 2, axis=2)
        dist_1m = np.sqrt(np.sum((pm - p1[:, None, :]) ** 2, axis=2)) + 1e-8
        hm = np.maximum((dm_sq - d1_sq) / (2.0 * dist_1m), 0.0)
        hs = np.sort(hm, axis=1)
        h1 = hs[:, 0]
        h2 = hs[:, 1] if hs.shape[1] > 1 else hs[:, 0]
        h3 = hs[:, 2] if hs.shape[1] > 2 else h2
        h4 = hs[:, 3] if hs.shape[1] > 3 else h3
        k_cor = 0.28 * L
        h_face = smin(smin(h1, h2, k_cor), smin(h3, h4, k_cor), k_cor)
        d_wall = h_face - t

        # Thick-wall trabecular blend: keep a 3D edge lattice in deep walls.
        e12 = np.sqrt(h1 * h1 + h2 * h2)
        e13 = np.sqrt(h1 * h1 + h3 * h3)
        e23 = np.sqrt(h2 * h2 + h3 * h3)
        e_edge = smin(smin(e12, e13, 0.65 * t), e23, 0.65 * t)
        d_edge = e_edge - (t * 1.15)
        t_loc = cavity[gi, aj, ak] - outer[gi, aj, ak]
        w_thk = smootherstep((t_loc - 4.4) / 1.4)
        w_deep = smootherstep((cavity[gi, aj, ak] - 0.55) / 0.9) * smootherstep(
            (-outer[gi, aj, ak] - 0.45) / 0.8
        )
        w_3d = w_thk * w_deep
        d_vor = d_wall * (1.0 - w_3d) + d_edge * w_3d

        w_rim = np.ones(len(query), dtype=np.float32)
        if opening is not None:
            w_rim *= smootherstep((opening[gi, aj, ak] - fade0) / fade_span)
        if keepout is not None:
            # Fade starts at the keep-out surface so bosses stay tight.
            k1 = float(preset["keepout_fade_mm"])
            w_rim *= smootherstep(keepout[gi, aj, ak] / max(k1, 1e-3))
        d_vor = d_vor * w_rim + (-3.0) * (1.0 - w_rim)

        f_fil = smax(shell[gi, aj, ak], d_vor, k_env)
        if keepout is not None:
            solid_boss = np.maximum(keepout[gi, aj, ak], shell[gi, aj, ak])
            f_fil = smin(f_fil, solid_boss, 0.28)
        field[gi, aj, ak] = f_fil.astype(np.float32)
        del query, pts, hm, hs, d_vor, f_fil

    # Restore a solid envelope outside the active band so marching cubes closes.
    far = ~active
    field[far] = np.maximum(field[far], shell[far])
    del active, far, tree
    return field


def _unit(vec: Sequence[float]) -> np.ndarray:
    v = np.asarray(vec, dtype=np.float64)
    n = float(np.linalg.norm(v))
    if n < 1e-9:
        return np.array([0.0, 1.0, 0.0], dtype=np.float64)
    return v / n


def cylinder_cut_sdf(
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    origin: Sequence[float],
    axis: Sequence[float],
    radius: float,
    length: Optional[float] = None,
) -> np.ndarray:
    """Signed distance to a cylinder. Negative inside the bore."""
    ax = _unit(axis)
    ox, oy, oz = (float(v) for v in origin)
    rx = X - ox
    ry = Y - oy
    rz = Z - oz
    axial = rx * ax[0] + ry * ax[1] + rz * ax[2]
    px = rx - axial * ax[0]
    py = ry - axial * ax[1]
    pz = rz - axial * ax[2]
    radial = np.sqrt(px * px + py * py + pz * pz) - float(radius)
    if length is None:
        return radial.astype(np.float32)
    half = 0.5 * float(length)
    axial_d = np.abs(axial - half) - half
    outside = np.sqrt(np.maximum(radial, 0.0) ** 2 + np.maximum(axial_d, 0.0) ** 2)
    inside = np.minimum(np.maximum(radial, axial_d), 0.0)
    return (outside + inside).astype(np.float32)


def apply_bore_cuts(
    field: np.ndarray,
    env: Dict[str, Any],
    bores: Sequence[Dict[str, Any]],
    default_fillet_mm: float = 0.22,
) -> np.ndarray:
    """Subtract fastener / lock bores with optional counterbore or pocket."""
    if not bores:
        return field
    xs, ys, zs = env["xs"], env["ys"], env["zs"]
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    out = np.asarray(field, dtype=np.float32)
    for bore in bores:
        origin = bore.get("origin_mm", bore.get("origin", [0.0, 0.0, 0.0]))
        axis = bore.get("axis", [0.0, 0.0, 1.0])
        diameter = float(bore.get("diameter_mm", bore.get("bore_diameter_mm", 3.3)))
        length = bore.get("length_mm", bore.get("depth_mm"))
        hole = cylinder_cut_sdf(X, Y, Z, origin, axis, 0.5 * diameter, None if length is None else float(length))
        cb_d = bore.get("counterbore_diameter_mm", bore.get("pocket_diameter_mm"))
        cb_depth = bore.get("counterbore_depth_mm", bore.get("pocket_depth_mm"))
        if cb_d is not None and cb_depth is not None:
            counter = cylinder_cut_sdf(X, Y, Z, origin, axis, 0.5 * float(cb_d), float(cb_depth))
            hole = np.minimum(hole, counter).astype(np.float32)
        fillet = float(bore.get("fillet_mm", default_fillet_mm))
        if fillet > 1e-4:
            out = iround(out.astype(np.float64), -hole.astype(np.float64), fillet).astype(np.float32)
        else:
            out = np.maximum(out, -hole).astype(np.float32)
        del hole
    del X, Y, Z
    return out


def round_opening_rims(field: np.ndarray, env: Dict[str, Any], preset: Dict[str, Any]) -> np.ndarray:
    """Symmetric bullnose fillet on nose and rear rims. No proud bead."""
    r = float(preset.get("rim_round_mm", 0.0))
    if r <= 1e-4:
        return field
    shell = env["shell_sdf"]
    opening = env.get("opening_sdf")
    out = np.asarray(field, dtype=np.float32)
    # Round the intersection of the lattice with the opened envelope so both
    # the inner and outer edges of each rim receive the same fillet.
    out = iround(out.astype(np.float64), np.asarray(shell, dtype=np.float64), r).astype(np.float32)
    if _looks_like_cut_sdf(opening):
        out = iround(out.astype(np.float64), -np.asarray(opening, dtype=np.float64), r).astype(np.float32)
    thicken = float(preset.get("rim_wall_thicken_mm", 0.0))
    if thicken > 1e-4 and opening is not None:
        fade1 = max(float(preset.get("rim_fade_end_mm", 2.4)), 1e-3)
        w = 1.0 - smootherstep(np.asarray(opening, dtype=np.float32) / fade1)
        thickened = out - (thicken * w).astype(np.float32)
        # Stay flush with the outer and inner skins: thickening must not grow a lip.
        skin = np.maximum(env["outer_sdf"], -env["cavity_sdf"]).astype(np.float32)
        out = np.maximum(thickened, skin).astype(np.float32)
        # Re-open the cuts so thickening cannot seal the nose or entrance.
        out = np.maximum(out, np.asarray(shell, dtype=np.float32))
    return out


def fill_shallow_dimples(
    field: np.ndarray,
    env: Dict[str, Any],
    preset: Dict[str, Any],
) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
    """Fill shallow blind pockets by subtracting a Gaussian bump from the float SDF."""
    h = float(env["grid_mm"])
    outer, cavity = env["outer_sdf"], env["cavity_sdf"]
    opening = env.get("opening_sdf")
    keepout = env.get("keepout_sdf")
    min_blind = float(preset["blind_fill_below_mm"])
    amp = 0.70 * min_blind
    sig = max(0.55 * min_blind, 1.4 * h)

    regions = classify_air_regions(
        field,
        outer,
        cavity,
        opening_sdf=opening,
        keepout_sdf=keepout,
        rim_exclude_mm=float(preset.get("rim_fade_start_mm", 0.8)),
    )
    air = regions["air"]
    band = regions["wall_air"]
    labeled, n_comp = label(band, structure=np.ones((3, 3, 3), dtype=bool))
    if n_comp == 0:
        return field, []
    edt = distance_transform_edt(air).astype(np.float32) * h

    def _touches1(mask):
        dil = binary_dilation(mask, iterations=1)
        hit = np.zeros(n_comp + 1, dtype=bool)
        hit[np.unique(labeled[dil])] = True
        return hit

    te = _touches1(regions["exterior"] | regions["opening_air"])
    tc = _touches1(regions["cavity_air"])
    peaks = band & (edt >= 0.12)
    mx = maximum_filter(edt, size=3)
    peaks &= edt >= (mx - 1e-4)

    filled = []
    out = field.copy()
    xs, ys, zs = env["xs"], env["ys"], env["zs"]
    neck_inset = max(0.12, 0.55 * h)
    for pid in np.unique(labeled[peaks]):
        if pid == 0:
            continue
        if te[pid] and tc[pid]:
            continue
        mask = (labeled == pid) & peaks
        if not np.any(mask):
            continue
        component = labeled == pid
        core = component & (outer < -neck_inset) & (cavity > neck_inset)
        sample = core if np.any(core) else component
        diam = float(2.0 * edt[sample].max())
        if diam >= min_blind:
            continue
        pk = np.argwhere(mask)
        w = edt[mask]
        centre = (pk * w[:, None]).sum(axis=0) / max(float(w.sum()), 1e-8)
        radius = int(np.ceil(3.2 * sig / h))
        ci, cj, ck = (int(round(v)) for v in centre)
        sl = (
            slice(max(ci - radius, 0), min(ci + radius + 1, out.shape[0])),
            slice(max(cj - radius, 0), min(cj + radius + 1, out.shape[1])),
            slice(max(ck - radius, 0), min(ck + radius + 1, out.shape[2])),
        )
        gx = (np.arange(sl[0].start, sl[0].stop) - centre[0]) * h
        gy = (np.arange(sl[1].start, sl[1].stop) - centre[1]) * h
        gz = (np.arange(sl[2].start, sl[2].stop) - centre[2]) * h
        d2 = gx[:, None, None] ** 2 + gy[None, :, None] ** 2 + gz[None, None, :] ** 2
        bump = (amp * np.exp(-d2 / (2.0 * sig * sig))).astype(np.float32)
        out[sl] = out[sl] - bump
        filled.append(
            {
                "diameter_mm": round(diam, 3),
                "center_mm": [
                    round(float(xs[min(max(ci, 0), len(xs) - 1)]), 3),
                    round(float(ys[min(max(cj, 0), len(ys) - 1)]), 3),
                    round(float(zs[min(max(ck, 0), len(zs) - 1)]), 3),
                ],
            }
        )
    del labeled, edt, peaks, regions, air, band
    return out, filled


def taubin_smooth(verts, faces, n_iter=40, lam=0.50, mu=-0.52):
    n = len(verts)
    i0, i1, i2 = faces[:, 0], faces[:, 1], faces[:, 2]
    rows = np.concatenate([i0, i1, i1, i2, i2, i0])
    cols = np.concatenate([i1, i0, i2, i1, i0, i2])
    adj = coo_matrix((np.ones(len(rows), np.float32), (rows, cols)), shape=(n, n)).tocsr()
    adj.data[:] = 1.0
    deg = np.asarray(adj.sum(axis=1)).ravel()
    inv_deg = np.where(deg > 0, 1.0 / np.maximum(deg, 1.0), 0.0)
    weights = diags(inv_deg) @ adj
    v = np.asarray(verts, dtype=np.float64).copy()
    for _ in range(int(n_iter)):
        v = v + lam * (weights @ v - v)
        v = v + mu * (weights @ v - v)
    return v.astype(np.float32)


def _keep_largest(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    parts = mesh.split(only_watertight=False)
    if not parts:
        return mesh
    mesh = max(parts, key=lambda p: abs(float(p.volume)) if p.volume != 0 else len(p.faces))
    if mesh.volume < 0:
        mesh.invert()
    return mesh


def extract_mesh(field: np.ndarray, env: Dict[str, Any], preset: Dict[str, Any]) -> trimesh.Trimesh:
    h = float(env["grid_mm"])
    work = np.array(field, dtype=np.float32, copy=True)
    work[work == 0.0] = 1e-5
    verts, faces, _, _ = marching_cubes(work, 0.0, spacing=(h, h, h))
    del work
    verts = verts + np.array([env["xs"][0], env["ys"][0], env["zs"][0]], dtype=np.float32)
    mesh = trimesh.Trimesh(verts, faces, process=True)
    mesh = _keep_largest(mesh)
    mesh = trimesh.Trimesh(
        taubin_smooth(
            mesh.vertices,
            mesh.faces,
            n_iter=int(preset["taubin_iterations"]),
            lam=float(preset["taubin_lambda"]),
            mu=float(preset["taubin_mu"]),
        ),
        mesh.faces,
        process=True,
    )
    mesh = _keep_largest(mesh)

    if mf is not None:
        try:
            manifold = mf.Manifold(
                mf.Mesh(
                    vert_properties=np.asarray(mesh.vertices, dtype=np.float32),
                    tri_verts=np.asarray(mesh.faces, dtype=np.uint32),
                )
            )
            simplified = manifold.simplify(float(preset["simplify_tol_mm"]))
            packed = simplified.to_mesh()
            mesh = trimesh.Trimesh(
                np.asarray(packed.vert_properties)[:, :3],
                np.asarray(packed.tri_verts),
                process=True,
            )
        except Exception as exc:  # pragma: no cover - keep going with the Taubin mesh
            _log(f"Manifold simplify skipped: {exc}")

    mesh = trimesh.Trimesh(
        taubin_smooth(
            mesh.vertices,
            mesh.faces,
            n_iter=int(preset["polish_iterations"]),
            lam=float(preset["taubin_lambda"]),
            mu=float(preset["taubin_mu"]),
        ),
        mesh.faces,
        process=True,
    )
    return _keep_largest(mesh)


def fill_enclosed_air(field: np.ndarray, max_voxels: int = 12) -> np.ndarray:
    """Fill tiny enclosed air speckles so the lattice stays powder-open."""
    air = field >= 0.0
    labeled, n_comp = label(air, structure=np.ones((3, 3, 3), dtype=bool))
    if n_comp == 0:
        return field
    boundary = np.zeros(air.shape, dtype=bool)
    boundary[0] = boundary[-1] = True
    boundary[:, 0] = boundary[:, -1] = True
    boundary[:, :, 0] = boundary[:, :, -1] = True
    open_ids = set(int(v) for v in np.unique(labeled[boundary & air]) if v > 0)
    out = field
    for pid in range(1, n_comp + 1):
        if pid in open_ids:
            continue
        mask = labeled == pid
        if int(mask.sum()) <= int(max_voxels):
            out[mask] = np.minimum(out[mask], -0.04)
    return out


def _close_boundary(field: np.ndarray) -> np.ndarray:
    field[0] = field[-1] = 2.0
    field[:, 0] = field[:, -1] = 2.0
    field[:, :, 0] = field[:, :, -1] = 2.0
    return field


def build_voronoi_filigree(
    env: Dict[str, Any],
    preset_name: str = "pa12s_vapor",
    quality: str = "final",
    seed: int = 77,
    overrides: Optional[Dict[str, Any]] = None,
    bores: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run the full optional Voronoi path on an envelope dict."""
    t0 = time.time()
    preset = get_preset(preset_name, quality=quality, overrides=overrides)
    grid = float(preset["grid_mm"])
    env = resample_envelope(env, grid)
    _smooth_base_fields(
        env,
        float(preset["base_smooth_sigma_mm"]),
        fillet_mm=float(preset.get("rim_round_mm", 0.0)),
    )
    rng = np.random.default_rng(int(seed))
    sites, site_L = generate_sites(env, preset, rng)
    _log(f"Voronoi sites: {len(sites)} ({preset['name']}, {quality}, grid {grid} mm)")
    field = evaluate_voronoi_field(env, sites, preset, site_L=site_L)
    field = round_opening_rims(field, env, preset)
    bore_list = list(bores or env.get("bores") or [])
    if bore_list:
        field = apply_bore_cuts(field, env, bore_list)
    field, filled = fill_shallow_dimples(field, env, preset)
    sigma = float(preset["pre_mc_smooth_sigma_mm"]) / grid
    if sigma > 1e-6:
        smoothed = gaussian_filter(field, sigma=sigma).astype(np.float32)
        del field
        field = smoothed
    # Keep openings from sealing during the pre-MC polish.
    field = np.maximum(field, env["shell_sdf"]).astype(np.float32)
    if bore_list:
        field = apply_bore_cuts(field, env, bore_list)
    field = fill_enclosed_air(field)
    field = _close_boundary(field)
    mesh = extract_mesh(field, env, preset)
    qa = run_voronoi_qa(
        mesh,
        field,
        env["outer_sdf"],
        env["cavity_sdf"],
        grid,
        preset,
        site_count=len(sites),
        opening_sdf=env.get("opening_sdf"),
        keepout_sdf=env.get("keepout_sdf"),
    )
    qa["dimples_filled"] = filled
    qa["runtime_s"] = round(time.time() - t0, 2)
    qa["lip_bead_mm"] = float(preset.get("lip_bead_mm", 0.0))
    qa["bores_applied"] = len(bore_list)
    gc.collect()
    return {
        "mesh": mesh,
        "field": field,
        "envelope": env,
        "sites": sites,
        "preset": preset,
        "qa": qa,
    }


def envelope_from_body(body, grid_mm: Optional[float] = None) -> Dict[str, Any]:
    """Wrap a Foundry BodyResult as a Voronoi envelope."""
    env = {
        "xs": np.asarray(body.xs, dtype=np.float32),
        "ys": np.asarray(body.ys, dtype=np.float32),
        "zs": np.asarray(body.zs, dtype=np.float32),
        "grid_mm": float(body.h),
        "outer_sdf": _as_f32(body.outer_sdf),
        "cavity_sdf": _as_f32(body.cavity_sdf),
        "shell_sdf": _as_f32(body.shell_sdf),
        "opening_sdf": None,
        "keepout_sdf": None,
    }
    # Rear opening proxy: distance forward from the rear-most solid Y.
    solid = env["shell_sdf"] < 0.0
    opening = None
    if np.any(solid):
        ys = env["ys"]
        y_idx = np.where(solid.any(axis=(0, 2)))[0]
        y_rear = float(ys[int(y_idx[0])]) if len(y_idx) else float(ys[0])
        Y = ys[None, :, None]
        opening = np.broadcast_to((Y - y_rear).astype(np.float32), env["shell_sdf"].shape).copy()
        # Front opening proxy from the forward-most cavity/air near the tip.
        y_tip = float(ys[int(y_idx[-1])]) if len(y_idx) else float(ys[-1])
        front = (y_tip - Y).astype(np.float32)
        opening = np.minimum(opening, np.broadcast_to(front, env["shell_sdf"].shape))
    env["opening_sdf"] = opening_field_from_shell(
        env["shell_sdf"], env["outer_sdf"], env["cavity_sdf"], opening
    )
    if grid_mm is not None:
        env = resample_envelope(env, float(grid_mm))
    return env


def save_outputs(result: Dict[str, Any], out_dir: str, name: str = "voronoi_filigree") -> Dict[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    mesh = result["mesh"]
    path_3mf = os.path.join(out_dir, f"{name}.3mf")
    path_stl = os.path.join(out_dir, f"{name}.stl")
    mesh.export(path_3mf)
    mesh.export(path_stl)
    signed = sign_exported_meshes([path_3mf, path_stl])
    report_path = os.path.join(out_dir, "voronoi_report.json")
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(result["qa"], fh, indent=2)
    np.savez_compressed(
        os.path.join(out_dir, "voronoi_field.npz"),
        field=result["field"],
        xs=result["envelope"]["xs"],
        ys=result["envelope"]["ys"],
        zs=result["envelope"]["zs"],
        grid_mm=np.float32(result["envelope"]["grid_mm"]),
    )
    return {"3mf": path_3mf, "stl": path_stl, "report": report_path, "signed": signed}


def _load_sdf_npz(path: str) -> Dict[str, Any]:
    data = np.load(path)
    env = {
        "xs": data["xs"],
        "ys": data["ys"],
        "zs": data["zs"],
        "grid_mm": _npz_grid_mm(data),
        "outer_sdf": data["outer_sdf"],
        "cavity_sdf": data["cavity_sdf"],
    }
    env["opening_sdf"] = data["opening_sdf"] if "opening_sdf" in data.files else None
    env["keepout_sdf"] = data["keepout_sdf"] if "keepout_sdf" in data.files else None
    env["spacing_grade_sdf"] = data["spacing_grade_sdf"] if "spacing_grade_sdf" in data.files else None
    if "shell_sdf" in data.files:
        env["shell_sdf"] = data["shell_sdf"]
    else:
        env["shell_sdf"] = reconstruct_shell_sdf(env)
    env["opening_sdf"] = opening_field_from_shell(
        env["shell_sdf"], env["outer_sdf"], env["cavity_sdf"], env.get("opening_sdf")
    )
    return env


def _npz_grid_mm(data) -> float:
    if "grid_mm" in data.files:
        return float(data["grid_mm"])
    xs = data["xs"]
    return float(xs[1] - xs[0]) if len(xs) > 1 else 0.2


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Optional Voronoi Organic Filigree builder.")
    parser.add_argument(
        "--preset",
        default="pa12s_vapor",
        help="pa12s_vapor, titanium_dmls, or titanium_dmls_light",
    )
    parser.add_argument("--quality", default="final", choices=("smoke", "draft", "final"))
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--name", default="voronoi_filigree")
    parser.add_argument("--sdf-npz", help="Envelope NPZ with outer/cavity/shell SDFs")
    parser.add_argument("--mesh", help="Watertight solid or hollow shell mesh")
    parser.add_argument("--demo-shell", action="store_true", help="Build the synthetic demo shell")
    parser.add_argument("--seed", type=int, default=77)
    parser.add_argument("--list-presets", action="store_true")
    parser.add_argument(
        "--grid-mm",
        type=float,
        default=None,
        help="Override working grid. titanium_dmls defaults to 0.12 mm; 0.10 mm is for 32 GB+ machines.",
    )
    parser.add_argument(
        "--graded-spacing",
        action="store_true",
        help="Use finer site spacing near rims, thin walls, and specified pressure zones.",
    )
    parser.add_argument("--bores-json", help="Optional JSON list of fastener / lock bore cuts")
    args = parser.parse_args(argv)

    if args.list_presets:
        print(json.dumps({k: {"label": v["label"], "grid_mm": v["working_grid_mm"]} for k, v in list_presets().items()}, indent=2))
        return 0

    resolve_preset_name(args.preset)
    overrides: Dict[str, Any] = {}
    if args.grid_mm is not None:
        overrides["grid_mm"] = float(args.grid_mm)
    if args.graded_spacing:
        overrides["graded_spacing"] = True
    preset = get_preset(args.preset, quality=args.quality, overrides=overrides or None)
    if args.demo_shell:
        env = make_demo_envelope(grid_mm=float(preset["grid_mm"]), wall_mm=float(preset["wall_thickness_mm"]))
    elif args.sdf_npz:
        env = _load_sdf_npz(args.sdf_npz)
    elif args.mesh:
        mesh = trimesh.load(args.mesh, force="mesh")
        env = envelope_from_mesh(mesh, grid_mm=float(preset["grid_mm"]))
    else:
        parser.error("Provide --demo-shell, --sdf-npz, or --mesh")
        return 2

    bores = None
    if args.bores_json:
        with open(args.bores_json, "r", encoding="utf-8") as fh:
            bores = json.load(fh)
        env["bores"] = bores

    result = build_voronoi_filigree(
        env,
        preset_name=args.preset,
        quality=args.quality,
        seed=args.seed,
        overrides=overrides or None,
        bores=bores,
    )
    paths = save_outputs(result, args.out, name=args.name)
    qa = result["qa"]
    _log(
        f"DONE wt={qa['checks']['watertight']} bodies={qa['mesh']['bodies']} "
        f"voids={qa['air']['enclosed_voids']} pores={qa['pores']['through_pore_count']} "
        f"passed={qa['passed']} report={paths['report']}"
    )
    return 0 if qa["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
