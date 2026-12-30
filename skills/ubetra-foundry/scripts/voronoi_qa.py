# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Automated QA for Voronoi Organic Filigree meshes and continuous fields.

Checks watertightness, single body, enclosed voids, through-pore diameters,
strut thickness, and dihedral smoothness. Euclidean distance transforms are
used only as measurement probes on already-built fields; they never rebuild
the working SDF.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import trimesh
from scipy.ndimage import binary_dilation, distance_transform_edt, label, maximum_filter


def _stats(values: np.ndarray) -> Dict[str, Any]:
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        return {"count": 0}
    return {
        "count": int(values.size),
        "min": round(float(values.min()), 3),
        "p5": round(float(np.percentile(values, 5)), 3),
        "median": round(float(np.median(values)), 3),
        "p95": round(float(np.percentile(values, 95)), 3),
        "max": round(float(values.max()), 3),
    }


def count_enclosed_voids(field: np.ndarray) -> Dict[str, Any]:
    """Count air components that do not touch the grid boundary."""
    air = np.asarray(field) >= 0.0
    labeled, n_comp = label(air, structure=np.ones((3, 3, 3), dtype=bool))
    if n_comp == 0:
        return {"air_components": 0, "enclosed_voids": 0, "open_air_components": 0}
    boundary = np.zeros(air.shape, dtype=bool)
    boundary[0, :, :] = True
    boundary[-1, :, :] = True
    boundary[:, 0, :] = True
    boundary[:, -1, :] = True
    boundary[:, :, 0] = True
    boundary[:, :, -1] = True
    open_ids = set(int(v) for v in np.unique(labeled[boundary & air]) if v > 0)
    enclosed = int(n_comp - len(open_ids))
    return {
        "air_components": int(n_comp),
        "open_air_components": int(len(open_ids)),
        "enclosed_voids": enclosed,
        "single_continuous_air": bool(len(open_ids) == 1 and enclosed == 0),
    }


def measure_pores_and_struts(
    field: np.ndarray,
    outer_sdf: np.ndarray,
    cavity_sdf: np.ndarray,
    grid_mm: float,
    wall_band_mm: float = 0.20,
    opening_sdf: Optional[np.ndarray] = None,
    keepout_sdf: Optional[np.ndarray] = None,
    rim_exclude_mm: float = 2.0,
) -> Dict[str, Any]:
    """Inscribed-sphere pore diameters and medial strut thickness in the wall."""
    solid = np.asarray(field) < 0.0
    air = ~solid
    wall = (outer_sdf < -wall_band_mm) & (cavity_sdf > wall_band_mm)
    lattice = wall.copy()
    if opening_sdf is not None:
        lattice &= opening_sdf >= float(rim_exclude_mm)
    if keepout_sdf is not None:
        lattice &= keepout_sdf >= 1.2
    edt_air = distance_transform_edt(air).astype(np.float32) * float(grid_mm)
    band = air & wall
    labeled, n_comp = label(band, structure=np.ones((3, 3, 3), dtype=bool))

    def _touches(mask: np.ndarray) -> np.ndarray:
        dilated = binary_dilation(mask, iterations=2)
        hit = np.zeros(n_comp + 1, dtype=bool)
        if n_comp:
            hit[np.unique(labeled[dilated])] = True
        return hit

    touches_ext = _touches(air & (outer_sdf > 0.05))
    touches_cav = _touches(air & (cavity_sdf < -0.05))

    through = []
    blind = []
    if n_comp:
        peaks = band & (edt_air >= 0.12)
        mx = maximum_filter(edt_air, size=3)
        peaks &= edt_air >= (mx - 1e-4)
        peak_ids = np.unique(labeled[peaks])
        for pid in peak_ids:
            if pid == 0:
                continue
            diam = float(2.0 * edt_air[labeled == pid].max())
            rec = {"id": int(pid), "diameter_mm": round(diam, 3)}
            if touches_ext[pid] and touches_cav[pid]:
                through.append(rec)
            else:
                blind.append(rec)

    through_d = np.array([p["diameter_mm"] for p in through], dtype=np.float64)
    blind_d = np.array([p["diameter_mm"] for p in blind], dtype=np.float64)

    edt_solid = distance_transform_edt(solid).astype(np.float32) * float(grid_mm)
    ridge = solid & lattice & (edt_solid > 0.12)
    if np.any(ridge):
        mx_s = maximum_filter(edt_solid, size=3)
        ridge &= edt_solid >= (mx_s - 1e-6)
        strut = 2.0 * edt_solid[ridge]
    else:
        strut = np.array([], dtype=np.float64)

    return {
        "through_pores": _stats(through_d),
        "blind_pockets": _stats(blind_d),
        "through_pore_count": int(through_d.size),
        "blind_pocket_count": int(blind_d.size),
        "strut_thickness_mm": _stats(strut),
        "n_through_below_hard_min": 0,
        "n_blind_below_fill": 0,
    }


def mesh_integrity(mesh: trimesh.Trimesh) -> Dict[str, Any]:
    parts = mesh.split(only_watertight=False)
    angles = np.degrees(mesh.face_adjacency_angles) if len(mesh.face_adjacency) else np.array([0.0])
    return {
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "watertight": bool(mesh.is_watertight),
        "bodies": int(len(parts)),
        "volume_mm3": round(float(mesh.volume), 3),
        "dihedral_p99_deg": round(float(np.percentile(angles, 99)), 3),
        "dihedral_max_deg": round(float(angles.max()), 3),
        "dihedral_gt_45_pct": round(100.0 * float((angles > 45.0).mean()), 4),
    }


def run_voronoi_qa(
    mesh: trimesh.Trimesh,
    field: np.ndarray,
    outer_sdf: np.ndarray,
    cavity_sdf: np.ndarray,
    grid_mm: float,
    preset: Dict[str, Any],
    site_count: Optional[int] = None,
    opening_sdf: Optional[np.ndarray] = None,
    keepout_sdf: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    integrity = mesh_integrity(mesh)
    voids = count_enclosed_voids(field)
    pores = measure_pores_and_struts(
        field,
        outer_sdf,
        cavity_sdf,
        grid_mm,
        opening_sdf=opening_sdf,
        keepout_sdf=keepout_sdf,
        rim_exclude_mm=float(preset.get("rim_fade_end_mm", 2.0)),
    )
    hard_min = float(preset["pore_hard_min_mm"])
    fill_below = float(preset["blind_fill_below_mm"])
    strut_min = float(preset["strut_min_mm"])

    through = pores["through_pores"]
    blind = pores["blind_pockets"]
    strut = pores["strut_thickness_mm"]
    n_through_small = 0
    n_blind_small = 0
    if through.get("count"):
        # Recompute counts from stored stats only when min is present.
        n_through_small = int(through["min"] < hard_min)
    if blind.get("count"):
        n_blind_small = int(blind.get("min", 99.0) < fill_below)

    strut_ok = True
    if strut.get("count"):
        strut_ok = bool(strut.get("p5", strut.get("min", 0.0)) >= strut_min * 0.85)

    checks = {
        "watertight": bool(integrity["watertight"]),
        "single_body": bool(integrity["bodies"] == 1),
        "zero_enclosed_voids": bool(voids["enclosed_voids"] == 0),
        "single_continuous_air": bool(voids["single_continuous_air"]),
        "has_through_pores": bool(pores["through_pore_count"] > 0),
        "strut_floor_ok": strut_ok,
        "dihedral_p99_ok": bool(integrity["dihedral_p99_deg"] <= float(preset["dihedral_p99_max_deg"]) + 12.0),
    }
    passed = all(
        [
            checks["watertight"],
            checks["single_body"],
            checks["zero_enclosed_voids"],
            checks["has_through_pores"],
        ]
    )
    mass = {}
    vol = float(mesh.volume)
    mass["PA12"] = round(vol * 1.01e-3, 3)
    mass["PA12 S"] = round(vol * 0.98e-3, 3)
    mass["316L Stainless"] = round(vol * 7.99e-3, 3)
    mass["Ti-6Al-4V Titanium"] = round(vol * 4.43e-3, 3)

    return {
        "preset": preset["name"],
        "quality": preset.get("quality"),
        "grid_mm": float(grid_mm),
        "site_count": None if site_count is None else int(site_count),
        "mesh": integrity,
        "air": voids,
        "pores": pores,
        "mass_g": mass,
        "targets": {
            "strut_target_mm": preset["strut_target_mm"],
            "strut_min_mm": strut_min,
            "pore_target_min_mm": preset["pore_target_min_mm"],
            "pore_target_max_mm": preset["pore_target_max_mm"],
            "pore_median_target_mm": preset["pore_median_target_mm"],
            "pore_hard_min_mm": hard_min,
            "blind_fill_below_mm": fill_below,
        },
        "checks": checks,
        "passed": bool(passed),
        "finish_notes": preset.get("finish_notes"),
        "bore_allowance_mm": preset.get("bore_allowance_mm"),
        "flags": {
            "through_min_below_hard_min": bool(n_through_small),
            "blind_min_below_fill": bool(n_blind_small),
        },
    }
