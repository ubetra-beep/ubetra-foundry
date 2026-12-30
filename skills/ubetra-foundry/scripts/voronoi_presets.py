# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Material and process presets for the optional Voronoi Organic Filigree path.

Two first-class presets:

- ``pa12s_vapor``: HP MJF PA12 S with chemical vapor smoothing.
- ``titanium_dmls``: DMLS Ti-6Al-4V with tumble, media, or electropolish.

All distances are millimetres. Callers may override any field after loading.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Mapping


PRESET_PA12S_VAPOR = "pa12s_vapor"
PRESET_TITANIUM_DMLS = "titanium_dmls"

PRESET_ALIASES = {
    "pa12s_vapor": PRESET_PA12S_VAPOR,
    "pa12s": PRESET_PA12S_VAPOR,
    "pa12-s": PRESET_PA12S_VAPOR,
    "pa12 s": PRESET_PA12S_VAPOR,
    "pa12": PRESET_PA12S_VAPOR,
    "mjf": PRESET_PA12S_VAPOR,
    "vapor": PRESET_PA12S_VAPOR,
    "titanium_dmls": PRESET_TITANIUM_DMLS,
    "titanium": PRESET_TITANIUM_DMLS,
    "ti": PRESET_TITANIUM_DMLS,
    "ti64": PRESET_TITANIUM_DMLS,
    "ti-6al-4v": PRESET_TITANIUM_DMLS,
    "dmls": PRESET_TITANIUM_DMLS,
    "316l": PRESET_TITANIUM_DMLS,
    "316l stainless": PRESET_TITANIUM_DMLS,
}


# Production values. Smoke / draft quality scales the working grid and mesh
# fairing so unit tests stay small; pore and strut targets stay the same.
_PRESETS: Dict[str, Dict[str, Any]] = {
    PRESET_PA12S_VAPOR: {
        "name": PRESET_PA12S_VAPOR,
        "label": "HP MJF PA12 S + vapor smoothing",
        "material": "PA12 S",
        "density_g_cm3": 0.98,
        "process": "HP Multi Jet Fusion PA12 S, depowder, chemical vapor smoothing",
        "working_grid_mm": 0.12,
        "draft_grid_mm": 0.28,
        "smoke_grid_mm": 0.36,
        "base_smooth_sigma_mm": 0.18,
        "pre_mc_smooth_sigma_mm": 0.10,
        "cell_spacing_mm": 4.45,
        "cell_spacing_fine_mm": 3.15,
        "strut_half_thickness_mm": 0.84,
        "strut_target_mm": 1.70,
        "strut_min_mm": 1.20,
        "pore_target_min_mm": 1.50,
        "pore_target_max_mm": 4.00,
        "pore_median_target_mm": 2.70,
        "pore_hard_min_mm": 0.90,
        "blind_fill_below_mm": 1.00,
        "wall_thickness_mm": 2.40,
        "rim_prune_mm": 2.60,
        "rim_fade_start_mm": 1.60,
        "rim_fade_end_mm": 4.20,
        "keepout_prune_mm": 2.40,
        "keepout_fade_mm": 3.20,
        "lip_bead_mm": 0.70,
        "envelope_blend_mm": 0.28,
        "lloyd_iterations": 4,
        "site_k_neighbors": 6,
        "poisson_scale": 0.88,
        "taubin_iterations": 40,
        "taubin_lambda": 0.50,
        "taubin_mu": -0.52,
        "simplify_tol_mm": 0.016,
        "polish_iterations": 5,
        "dihedral_p99_max_deg": 42.0,
        "dihedral_max_deg": 78.0,
        "bore_allowance_mm": 0.08,
        "finish_notes": (
            "Leave 0.05-0.10 mm extra on functional bores before vapor smoothing. "
            "Confirm powder escape through every through-pore; keep zero enclosed voids. "
            "Vapor smoothing slightly rounds pore lips and thickens apparent struts."
        ),
    },
    PRESET_TITANIUM_DMLS: {
        "name": PRESET_TITANIUM_DMLS,
        "label": "DMLS Ti-6Al-4V + surface polishing",
        "material": "Ti-6Al-4V Titanium",
        "density_g_cm3": 4.43,
        "process": "DMLS Ti-6Al-4V, depowder, support removal, tumble / media / electropolish",
        "working_grid_mm": 0.10,
        "draft_grid_mm": 0.24,
        "smoke_grid_mm": 0.32,
        "base_smooth_sigma_mm": 0.12,
        "pre_mc_smooth_sigma_mm": 0.08,
        "cell_spacing_mm": 2.55,
        "cell_spacing_fine_mm": 2.05,
        "strut_half_thickness_mm": 0.50,
        "strut_target_mm": 1.05,
        "strut_min_mm": 0.80,
        "pore_target_min_mm": 0.80,
        "pore_target_max_mm": 2.50,
        "pore_median_target_mm": 1.55,
        "pore_hard_min_mm": 0.70,
        "blind_fill_below_mm": 0.70,
        "wall_thickness_mm": 1.90,
        "rim_prune_mm": 1.70,
        "rim_fade_start_mm": 1.00,
        "rim_fade_end_mm": 2.60,
        "keepout_prune_mm": 1.60,
        "keepout_fade_mm": 2.20,
        "lip_bead_mm": 0.45,
        "envelope_blend_mm": 0.20,
        "lloyd_iterations": 4,
        "site_k_neighbors": 6,
        "poisson_scale": 0.88,
        "taubin_iterations": 40,
        "taubin_lambda": 0.50,
        "taubin_mu": -0.52,
        "simplify_tol_mm": 0.012,
        "polish_iterations": 5,
        "dihedral_p99_max_deg": 40.0,
        "dihedral_max_deg": 76.0,
        "bore_allowance_mm": 0.04,
        "finish_notes": (
            "Titanium holds smaller through-pores; keep them open enough for powder "
            "evacuation and polishing-media flow. Deburr pore lips after support removal. "
            "Tumble, media blast, or electropolish; inspect thin struts for over-polish. "
            "Keep zero enclosed voids so unsintered metal powder can leave the lattice."
        ),
    },
}


QUALITY_GRID_KEY = {
    "smoke": "smoke_grid_mm",
    "draft": "draft_grid_mm",
    "final": "working_grid_mm",
}


def resolve_preset_name(name: str) -> str:
    key = str(name or "").strip().lower()
    if key in _PRESETS:
        return key
    if key in PRESET_ALIASES:
        return PRESET_ALIASES[key]
    known = ", ".join(sorted(_PRESETS))
    raise ValueError(f"Unknown Voronoi preset {name!r}. Choose one of: {known}.")


def get_preset(name: str, quality: str = "final", overrides: Mapping[str, Any] | None = None) -> Dict[str, Any]:
    """Return a mutable preset dict for ``quality`` in {smoke, draft, final}."""
    preset = deepcopy(_PRESETS[resolve_preset_name(name)])
    quality_key = str(quality or "final").strip().lower()
    if quality_key not in QUALITY_GRID_KEY:
        raise ValueError("quality must be one of: smoke, draft, final")
    preset["quality"] = quality_key
    preset["grid_mm"] = float(preset[QUALITY_GRID_KEY[quality_key]])
    if quality_key == "smoke":
        preset["lloyd_iterations"] = 2
        preset["taubin_iterations"] = 12
        preset["polish_iterations"] = 3
        preset["simplify_tol_mm"] = max(float(preset["simplify_tol_mm"]), 0.04)
    elif quality_key == "draft":
        preset["lloyd_iterations"] = 3
        preset["taubin_iterations"] = 20
        preset["polish_iterations"] = 4
    if overrides:
        preset.update(dict(overrides))
        if "grid_mm" not in overrides and "quality" in overrides:
            q = str(preset["quality"]).strip().lower()
            preset["grid_mm"] = float(preset[QUALITY_GRID_KEY[q]])
    return preset


def list_presets() -> Dict[str, Dict[str, Any]]:
    return {name: deepcopy(cfg) for name, cfg in _PRESETS.items()}


def preset_for_material(material: str) -> str:
    """Map a Foundry material label onto a Voronoi process preset."""
    key = str(material or "").strip().lower()
    if key in ("pa12", "pa12 s", "pa12s", "pa12-s"):
        return PRESET_PA12S_VAPOR
    return PRESET_TITANIUM_DMLS
