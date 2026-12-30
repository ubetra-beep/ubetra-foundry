# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Automated QA for Voronoi Organic Filigree meshes and continuous fields.

Checks watertightness, single body, enclosed voids, through-pore diameters,
strut thickness, and dihedral smoothness. Euclidean distance transforms are
used only as measurement probes on already-built fields; they never rebuild
the working SDF.

Pore classification separates exterior air, interior cavity air, and the
wall-neck voxels that connect them. The cavity volume is never merged into a
pore, and diameters are measured on the neck rather than at the flared mouths.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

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


def classify_air_regions(
    field: np.ndarray,
    outer_sdf: np.ndarray,
    cavity_sdf: np.ndarray,
    opening_sdf: Optional[np.ndarray] = None,
    keepout_sdf: Optional[np.ndarray] = None,
    rim_exclude_mm: float = 2.0,
    skin_mm: float = 0.04,
) -> Dict[str, np.ndarray]:
    """Split air into exterior, cavity, opening, and wall-neck masks.

    Exterior air sits outside the outer skin or touches the grid boundary.
    Cavity air sits inside the cavity SDF. Opening air is the rear entrance
    or nose slot. Wall-neck air is the remaining lattice air that can form
    through-pores or blind pockets.
    """
    air = np.asarray(field) >= 0.0
    outer = np.asarray(outer_sdf)
    cavity = np.asarray(cavity_sdf)
    # After perforation the cavity is connected to exterior air, so flood-fill
    # cannot separate them. Use the envelope SDFs instead. A small skin keeps
    # the cavity lining from being labeled as wall air and merging every pore.
    exterior = air & (outer > -skin_mm)
    cavity_air = air & (cavity < skin_mm) & (outer < skin_mm) & ~exterior
    opening_air = np.zeros_like(air)
    if opening_sdf is not None:
        opening_air = air & (np.asarray(opening_sdf) < float(rim_exclude_mm))
        opening_air &= ~cavity_air
    lattice = air & (outer <= -skin_mm) & (cavity >= skin_mm) & ~opening_air
    if keepout_sdf is not None:
        lattice &= np.asarray(keepout_sdf) >= 1.0
    return {
        "air": air,
        "exterior": exterior,
        "cavity_air": cavity_air,
        "opening_air": opening_air,
        "wall_air": lattice,
    }


def _touches_mask(labeled: np.ndarray, n_comp: int, mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    dilated = binary_dilation(mask, iterations=iterations)
    hit = np.zeros(n_comp + 1, dtype=bool)
    if n_comp:
        hit[np.unique(labeled[dilated])] = True
    hit[0] = False
    return hit


def _neck_diameter_mm(
    component: np.ndarray,
    edt_air: np.ndarray,
    outer_sdf: np.ndarray,
    cavity_sdf: np.ndarray,
    neck_inset_mm: float,
) -> float:
    """Inscribed-sphere diameter measured on the pore neck, not the mouths."""
    core = component & (outer_sdf < -neck_inset_mm) & (cavity_sdf > neck_inset_mm)
    sample = core if np.any(core) else component
    if not np.any(sample):
        return 0.0
    return float(2.0 * edt_air[sample].max())


def measure_pores_and_struts(
    field: np.ndarray,
    outer_sdf: np.ndarray,
    cavity_sdf: np.ndarray,
    grid_mm: float,
    wall_band_mm: float = 0.20,
    opening_sdf: Optional[np.ndarray] = None,
    keepout_sdf: Optional[np.ndarray] = None,
    rim_exclude_mm: float = 2.0,
    pore_hard_min_mm: Optional[float] = None,
    pore_target_max_mm: Optional[float] = None,
    blind_fill_below_mm: Optional[float] = None,
) -> Dict[str, Any]:
    """Inscribed-sphere pore diameters and medial strut thickness in the wall."""
    del wall_band_mm  # kept for call-site compatibility; necks use region masks.
    regions = classify_air_regions(
        field,
        outer_sdf,
        cavity_sdf,
        opening_sdf=opening_sdf,
        keepout_sdf=keepout_sdf,
        rim_exclude_mm=rim_exclude_mm,
    )
    solid = np.asarray(field) < 0.0
    air = regions["air"]
    wall_air = regions["wall_air"]
    edt_air = distance_transform_edt(air).astype(np.float32) * float(grid_mm)
    labeled, n_comp = label(wall_air, structure=np.ones((3, 3, 3), dtype=bool))

    touches_ext = _touches_mask(labeled, n_comp, regions["exterior"] | regions["opening_air"])
    touches_cav = _touches_mask(labeled, n_comp, regions["cavity_air"])
    neck_inset = max(0.12, 0.55 * float(grid_mm))

    through = []
    blind = []
    if n_comp:
        for pid in range(1, n_comp + 1):
            component = labeled == pid
            diam = _neck_diameter_mm(component, edt_air, outer_sdf, cavity_sdf, neck_inset)
            rec = {"id": int(pid), "diameter_mm": round(diam, 3)}
            if touches_ext[pid] and touches_cav[pid]:
                through.append(rec)
            else:
                blind.append(rec)

    through_d = np.array([p["diameter_mm"] for p in through], dtype=np.float64)
    blind_d = np.array([p["diameter_mm"] for p in blind], dtype=np.float64)

    lattice = (outer_sdf < -0.05) & (cavity_sdf > 0.05)
    if opening_sdf is not None:
        lattice &= opening_sdf >= float(rim_exclude_mm)
    if keepout_sdf is not None:
        lattice &= keepout_sdf >= 1.0
    edt_solid = distance_transform_edt(solid).astype(np.float32) * float(grid_mm)
    ridge = solid & lattice & (edt_solid > 0.12)
    if np.any(ridge):
        mx_s = maximum_filter(edt_solid, size=3)
        ridge &= edt_solid >= (mx_s - 1e-6)
        strut = 2.0 * edt_solid[ridge]
    else:
        strut = np.array([], dtype=np.float64)

    n_through_below = 0
    n_through_above = 0
    n_blind_below = 0
    if pore_hard_min_mm is not None and through_d.size:
        n_through_below = int(np.count_nonzero(through_d < float(pore_hard_min_mm)))
    if pore_target_max_mm is not None and through_d.size:
        n_through_above = int(np.count_nonzero(through_d > float(pore_target_max_mm)))
    if blind_fill_below_mm is not None and blind_d.size:
        n_blind_below = int(np.count_nonzero(blind_d < float(blind_fill_below_mm)))

    return {
        "through_pores": _stats(through_d),
        "blind_pockets": _stats(blind_d),
        "through_pore_count": int(through_d.size),
        "blind_pocket_count": int(blind_d.size),
        "strut_thickness_mm": _stats(strut),
        "n_through_below_hard_min": n_through_below,
        "n_through_above_max": n_through_above,
        "n_blind_below_fill": n_blind_below,
        "through_pore_diameters_mm": [round(float(v), 3) for v in through_d.tolist()],
        "blind_pocket_diameters_mm": [round(float(v), 3) for v in blind_d.tolist()],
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
    hard_min = float(preset["pore_hard_min_mm"])
    fill_below = float(preset["blind_fill_below_mm"])
    pore_max = float(preset["pore_target_max_mm"])
    strut_min = float(preset["strut_min_mm"])
    pores = measure_pores_and_struts(
        field,
        outer_sdf,
        cavity_sdf,
        grid_mm,
        opening_sdf=opening_sdf,
        keepout_sdf=keepout_sdf,
        rim_exclude_mm=float(preset.get("pore_rim_exclude_mm", min(1.20, float(preset.get("rim_fade_start_mm", 1.2))))),
        pore_hard_min_mm=hard_min,
        pore_target_max_mm=pore_max,
        blind_fill_below_mm=fill_below,
    )

    through = pores["through_pores"]
    strut = pores["strut_thickness_mm"]
    n_through_small = int(pores["n_through_below_hard_min"])
    n_through_large = int(pores["n_through_above_max"])
    n_blind_small = int(pores["n_blind_below_fill"])

    strut_ok = True
    if strut.get("count"):
        strut_ok = bool(strut.get("p5", strut.get("min", 0.0)) >= strut_min * 0.85)

    pore_floor_ok = n_through_small == 0
    pore_cap_ok = n_through_large == 0
    blind_ok = n_blind_small == 0
    # Smoke grids are coarse; still report counts, but only enforce bounds
    # as a hard fail on draft/final so unit smoke builds stay diagnostic.
    quality = str(preset.get("quality") or "final")
    enforce_bounds = quality != "smoke"

    checks = {
        "watertight": bool(integrity["watertight"]),
        "single_body": bool(integrity["bodies"] == 1),
        "zero_enclosed_voids": bool(voids["enclosed_voids"] == 0),
        "single_continuous_air": bool(voids["single_continuous_air"]),
        "has_through_pores": bool(pores["through_pore_count"] > 0),
        "pore_floor_ok": bool(pore_floor_ok),
        "pore_cap_ok": bool(pore_cap_ok),
        "blind_fill_ok": bool(blind_ok),
        "strut_floor_ok": strut_ok,
        "dihedral_p99_ok": bool(integrity["dihedral_p99_deg"] <= float(preset["dihedral_p99_max_deg"]) + 12.0),
        "lip_bead_flush": bool(float(preset.get("lip_bead_mm", 0.0)) <= 1e-6),
    }
    required = [
        checks["watertight"],
        checks["single_body"],
        checks["zero_enclosed_voids"],
        checks["has_through_pores"],
    ]
    if enforce_bounds:
        required.extend([checks["pore_floor_ok"], checks["pore_cap_ok"], checks["blind_fill_ok"]])
    passed = all(required)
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
            "pore_target_max_mm": pore_max,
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
            "through_max_above_cap": bool(n_through_large),
            "blind_min_below_fill": bool(n_blind_small),
            "n_through_below_hard_min": n_through_small,
            "n_through_above_max": n_through_large,
            "n_blind_below_fill": n_blind_small,
        },
    }
