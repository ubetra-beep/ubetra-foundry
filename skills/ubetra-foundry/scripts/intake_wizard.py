#!/usr/bin/env python3
# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Structured intake wizard for Ubetra Foundry cage specs.

Walks a user or agent through the provenance gate and the same three-round
questions as docs/AGENT_INTAKE_SCRIPT.md, validates the four supported
materials, auto-fills thread bores and densities, records the cage type
(ringless, ringed, or hybrid), enforces the longer dorsal wall on
downward-angled ring-locked cages, and writes a JSON spec plus a
copy-ready agent prompt.

Zero third-party dependencies. Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from copy import deepcopy
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

MATERIALS = (
    "PA12",
    "PA12 S",
    "316L Stainless",
    "Ti-6Al-4V Titanium",
)

MATERIAL_ALIASES = {
    "pa12": "PA12",
    "pa 12": "PA12",
    "nylon": "PA12",
    "nylon 12": "PA12",
    "mjf pa12": "PA12",
    "pa12 s": "PA12 S",
    "pa12s": "PA12 S",
    "pa12-s": "PA12 S",
    "pa12 smooth": "PA12 S",
    "316l": "316L Stainless",
    "316l stainless": "316L Stainless",
    "316l stainless steel": "316L Stainless",
    "stainless": "316L Stainless",
    "stainless steel": "316L Stainless",
    "ti": "Ti-6Al-4V Titanium",
    "titanium": "Ti-6Al-4V Titanium",
    "ti-6al-4v": "Ti-6Al-4V Titanium",
    "ti-6al-4v titanium": "Ti-6Al-4V Titanium",
    "ti64": "Ti-6Al-4V Titanium",
}

MATERIAL_RULES = {
    "PA12": {
        "label": "PA12",
        "process": "MJF Nylon 12, vapor-smoothed",
        "density_g_cm3": 1.01,
        "wall_thickness_mm": 2.40,
        "thread_prep": "M4 E-Z LOK wire insert",
        "tap_drill_mm": 4.1,
        "mirror_polish": False,
        "min_thread_engagement_mm": 6.0,
    },
    "PA12 S": {
        "label": "PA12 S",
        "process": "PA12 Smooth / sintered",
        "density_g_cm3": 0.98,
        "wall_thickness_mm": 2.40,
        "thread_prep": "M4 E-Z LOK wire insert",
        "tap_drill_mm": 4.1,
        "mirror_polish": False,
        "min_thread_engagement_mm": 6.0,
    },
    "316L Stainless": {
        "label": "316L Stainless",
        "process": "316L stainless steel",
        "density_g_cm3": 7.99,
        "wall_thickness_mm": 1.90,
        "thread_prep": "direct M4x0.7 tap",
        "tap_drill_mm": 3.3,
        "mirror_polish": True,
        "min_thread_engagement_mm": 4.0,
    },
    "Ti-6Al-4V Titanium": {
        "label": "Ti-6Al-4V Titanium",
        "process": "Ti-6Al-4V titanium",
        "density_g_cm3": 4.43,
        "wall_thickness_mm": 1.90,
        "thread_prep": "direct M4x0.7 tap",
        "tap_drill_mm": 3.3,
        "mirror_polish": True,
        "min_thread_engagement_mm": 4.0,
    },
}

STYLES = (
    "Solid",
    "Titanium Filigree / Organic Lattice",
    "Ornate / Celtic Wireframe",
    "Voronoi Organic Filigree",
)

STYLE_ALIASES = {
    "solid": "Solid",
    "filigree": "Titanium Filigree / Organic Lattice",
    "titanium filigree": "Titanium Filigree / Organic Lattice",
    "organic lattice": "Titanium Filigree / Organic Lattice",
    "titanium filigree / organic lattice": "Titanium Filigree / Organic Lattice",
    "lattice": "Titanium Filigree / Organic Lattice",
    "celtic": "Ornate / Celtic Wireframe",
    "wireframe": "Ornate / Celtic Wireframe",
    "ornate": "Ornate / Celtic Wireframe",
    "ornate / celtic wireframe": "Ornate / Celtic Wireframe",
    "ornate/celtic wireframe": "Ornate / Celtic Wireframe",
    "voronoi": "Voronoi Organic Filigree",
    "voronoi organic filigree": "Voronoi Organic Filigree",
    "organic filigree": "Voronoi Organic Filigree",
    "organic voronoi": "Voronoi Organic Filigree",
    "breathable voronoi": "Voronoi Organic Filigree",
}

RETENTION_RING = "Ball-Trap Base Ring + Two-Screw M4 Security Top Lock"
RETENTION_FRENUM = "Frenum Piercing Lock (Ø4 mm Ti tube + M4 bolt)"
RETENTION_OTHER = "Other Piercing [parameterized, not yet print-proven]"
RETENTION_HYBRID = "Curved Base Ring + Two-Piece Clamshell"

RETENTIONS = (RETENTION_RING, RETENTION_FRENUM, RETENTION_OTHER, RETENTION_HYBRID)

RETENTION_ALIASES = {
    "ring": RETENTION_RING,
    "ball-trap": RETENTION_RING,
    "ball trap": RETENTION_RING,
    "base ring": RETENTION_RING,
    "two-screw": RETENTION_RING,
    "top lock": RETENTION_RING,
    "ball-trap base ring + two-screw m4 security top lock": RETENTION_RING,
    "frenum": RETENTION_FRENUM,
    "frenum piercing": RETENTION_FRENUM,
    "frenum piercing lock": RETENTION_FRENUM,
    "frenum piercing lock (ø4 mm ti tube + m4 bolt)": RETENTION_FRENUM,
    "other": RETENTION_OTHER,
    "other piercing": RETENTION_OTHER,
    "ampallang": RETENTION_OTHER,
    "apadravya": RETENTION_OTHER,
    "pa": RETENTION_OTHER,
    "prince albert": RETENTION_OTHER,
    "reverse pa": RETENTION_OTHER,
    "reverse_pa": RETENTION_OTHER,
    "hybrid": RETENTION_HYBRID,
    "clamshell": RETENTION_HYBRID,
    "curved base ring + two-piece clamshell": RETENTION_HYBRID,
}

CAGE_RINGLESS = "ringless"
CAGE_RINGED = "ringed"
CAGE_HYBRID = "hybrid"
CAGE_TYPES = (CAGE_RINGLESS, CAGE_RINGED, CAGE_HYBRID)
CAGE_TYPE_ALIASES = {
    "ringless": CAGE_RINGLESS,
    "piercing": CAGE_RINGLESS,
    "piercing-locked": CAGE_RINGLESS,
    "ringed": CAGE_RINGED,
    "ring": CAGE_RINGED,
    "ball-trap": CAGE_RINGED,
    "hybrid": CAGE_HYBRID,
    "clamshell": CAGE_HYBRID,
    "hybrid-clamshell": CAGE_HYBRID,
}

TYPE_SKILLS = {
    CAGE_RINGLESS: "skills/ubetra-foundry-ringless/SKILL.md",
    CAGE_RINGED: "skills/ubetra-foundry-ringed/SKILL.md",
    CAGE_HYBRID: "skills/ubetra-foundry-hybrid/SKILL.md",
}

OTHER_PIERCINGS = (
    "ampallang",
    "apadravya",
    "pa",
    "prince_albert",
    "reverse_pa",
)

BEND_STRAIGHT = "Straight ~3°"
BEND_CURVED = "Curved downward 15°–25°"
BENDS = (BEND_STRAIGHT, BEND_CURVED)

BEND_ALIASES = {
    "straight": BEND_STRAIGHT,
    "straight ~3": BEND_STRAIGHT,
    "straight ~3°": BEND_STRAIGHT,
    "3": BEND_STRAIGHT,
    "curved": BEND_CURVED,
    "downward": BEND_CURVED,
    "curved downward": BEND_CURVED,
    "curved downward 15-25": BEND_CURVED,
    "curved downward 15°–25°": BEND_CURVED,
}

RING_SIZES = {
    "#0": 38.1,
    "#1": 41.3,
    "#2": 44.5,
    "#3": 47.6,
    "#4": 50.8,
    "#5": 54.0,
    "#6": 57.2,
    "#7": 60.3,
}

RING_PROFILES = (
    "Standard",
    "Curved / Ergo",
    "Thicker Ring",
    "Oval / Anatomical",
)

RING_PROFILE_ALIASES = {
    "standard": "Standard",
    "curved": "Curved / Ergo",
    "ergo": "Curved / Ergo",
    "curved / ergo": "Curved / Ergo",
    "thicker": "Thicker Ring",
    "thicker ring": "Thicker Ring",
    "tight-gap": "Thicker Ring",
    "tight gap": "Thicker Ring",
    "oval": "Oval / Anatomical",
    "anatomical": "Oval / Anatomical",
    "oval / anatomical": "Oval / Anatomical",
}

DEFAULT_DORSAL_EXTRA_MM = 8.0
CLEAN_ROOM_PROVENANCE = "functional brief + own-body photos + measurements"

PRESETS: Dict[str, Dict[str, Any]] = {
    "celtic-ringed": {
        "name": "celtic_ringed_cage",
        "cage_type": CAGE_RINGED,
        "material": "Ti-6Al-4V Titanium",
        "style": "Ornate / Celtic Wireframe",
        "retention": RETENTION_RING,
        "other_piercing": None,
        "bend": BEND_CURVED,
        "bend_angle_deg": 20.0,
        "coverage_length_top_mm": 68.0,
        "coverage_length_bottom_mm": 60.0,
        "rear_entrance_width_mm": 36.0,
        "rear_entrance_height_mm": 32.0,
        "coronal_waist_width_mm": 29.0,
        "coronal_waist_height_mm": 26.0,
        "headlock_angle_deg": 63.0,
        "internal_head_width_mm": 35.0,
        "internal_head_height_mm": 32.0,
        "glans_length_mm": 28.0,
        "headlock_adjust_mm": 0.0,
        "ring_sizes": ["#3"],
        "ring_ids_mm": [47.6],
        "ring_profile": "Oval / Anatomical",
        "front_tip_opening_mm": 14.0,
        "cat_eye_drainage": False,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": False,
        "confirm_thread_prep": True,
        "inner_cages": [],
        "internal_length_mm": None,
        "ball_gap_mm": None,
        "side_gap_mm": None,
    },
    "solid-frenum-pa12": {
        "name": "solid_frenum_pa12",
        "cage_type": CAGE_RINGLESS,
        "material": "PA12",
        "style": "Solid",
        "retention": RETENTION_FRENUM,
        "other_piercing": None,
        "bend": BEND_STRAIGHT,
        "bend_angle_deg": 3.0,
        "coverage_length_top_mm": 68.0,
        "coverage_length_bottom_mm": 68.0,
        "rear_entrance_width_mm": 36.0,
        "rear_entrance_height_mm": 32.0,
        "coronal_waist_width_mm": 29.0,
        "coronal_waist_height_mm": 26.0,
        "headlock_angle_deg": 63.0,
        "internal_head_width_mm": 35.0,
        "internal_head_height_mm": 32.0,
        "glans_length_mm": 26.0,
        "headlock_adjust_mm": 0.0,
        "ring_sizes": [],
        "ring_ids_mm": [],
        "ring_profile": None,
        "front_tip_opening_mm": 14.0,
        "cat_eye_drainage": True,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": False,
        "confirm_thread_prep": True,
        "inner_cages": [],
        "internal_length_mm": None,
        "ball_gap_mm": None,
        "side_gap_mm": None,
    },
    "hybrid-clamshell": {
        "name": "hybrid_clamshell_cage",
        "cage_type": CAGE_HYBRID,
        "material": "PA12",
        "style": "Titanium Filigree / Organic Lattice",
        "retention": RETENTION_HYBRID,
        "other_piercing": None,
        "bend": BEND_CURVED,
        "bend_angle_deg": 20.0,
        "coverage_length_top_mm": 68.0,
        "coverage_length_bottom_mm": 68.0,
        "rear_entrance_width_mm": 36.0,
        "rear_entrance_height_mm": 32.0,
        "coronal_waist_width_mm": 29.0,
        "coronal_waist_height_mm": 26.0,
        "headlock_angle_deg": 63.0,
        "internal_head_width_mm": 35.0,
        "internal_head_height_mm": 32.0,
        "glans_length_mm": 26.0,
        "headlock_adjust_mm": 0.0,
        "ring_sizes": ["#3"],
        "ring_ids_mm": [47.6],
        "ring_profile": "Curved / Ergo",
        "front_tip_opening_mm": 14.0,
        "cat_eye_drainage": False,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": False,
        "confirm_thread_prep": True,
        "inner_cages": ["ringless filigree cage", "matching solid cage"],
        "internal_length_mm": 80.0,
        "ball_gap_mm": 8.0,
        "side_gap_mm": 3.0,
    },
}


class IntakeError(ValueError):
    """Raised when an intake answer fails validation."""


def _norm(value: str) -> str:
    return " ".join(value.strip().lower().replace("º", "°").split())


def resolve_choice(raw: str, allowed: Tuple[str, ...], aliases: Dict[str, str], label: str) -> str:
    text = raw.strip()
    if text in allowed:
        return text
    key = _norm(text)
    if key in aliases:
        return aliases[key]
    for item in allowed:
        if _norm(item) == key:
            return item
    allowed_list = ", ".join(allowed)
    raise IntakeError(f"{label} must be one of: {allowed_list}. Got: {raw!r}")


def resolve_material(raw: str) -> str:
    return resolve_choice(raw, MATERIALS, MATERIAL_ALIASES, "Material")


def parse_float(raw: str, label: str, lo: Optional[float] = None, hi: Optional[float] = None) -> float:
    try:
        value = float(str(raw).strip().replace("mm", "").replace("°", "").strip())
    except ValueError as exc:
        raise IntakeError(f"{label} must be a number. Got: {raw!r}") from exc
    if lo is not None and value < lo:
        raise IntakeError(f"{label} must be >= {lo}. Got: {value}")
    if hi is not None and value > hi:
        raise IntakeError(f"{label} must be <= {hi}. Got: {value}")
    return value


def parse_bool(raw: str, label: str) -> bool:
    key = _norm(str(raw))
    if key in {"y", "yes", "true", "1", "on"}:
        return True
    if key in {"n", "no", "false", "0", "off"}:
        return False
    raise IntakeError(f"{label} must be yes or no. Got: {raw!r}")


def parse_ring_sizes(raw: str) -> Tuple[List[str], List[float]]:
    tokens = [tok.strip() for tok in raw.replace(";", ",").split(",") if tok.strip()]
    if not tokens:
        raise IntakeError("At least one ring size is required for a ring-locked cage.")
    labels: List[str] = []
    ids: List[float] = []
    for tok in tokens:
        key = tok.upper().replace(" ", "")
        if not key.startswith("#") and key.isdigit():
            key = f"#{key}"
        if key in RING_SIZES:
            labels.append(key)
            ids.append(RING_SIZES[key])
            continue
        custom = parse_float(tok, "Custom ring ID", lo=30.0, hi=80.0)
        labels.append(f"custom {custom:g} mm")
        ids.append(custom)
    return labels, ids


def is_ring_locked(retention: str) -> bool:
    return retention == RETENTION_RING


def is_hybrid(cage_type: str, retention: str) -> bool:
    return cage_type == CAGE_HYBRID or retention == RETENTION_HYBRID


def needs_ring(cage_type: str, retention: str) -> bool:
    return cage_type in {CAGE_RINGED, CAGE_HYBRID} or retention in {RETENTION_RING, RETENTION_HYBRID}


def infer_cage_type(answers: Dict[str, Any]) -> str:
    raw_type = answers.get("cage_type")
    retention_raw = answers.get("retention")
    retention = None
    if retention_raw not in (None, ""):
        retention = resolve_choice(str(retention_raw), RETENTIONS, RETENTION_ALIASES, "Retention / hardware")
    if raw_type not in (None, ""):
        cage_type = resolve_choice(str(raw_type), CAGE_TYPES, CAGE_TYPE_ALIASES, "Cage type")
    elif retention == RETENTION_HYBRID:
        cage_type = CAGE_HYBRID
    elif retention == RETENTION_RING:
        cage_type = CAGE_RINGED
    elif retention in {RETENTION_FRENUM, RETENTION_OTHER}:
        cage_type = CAGE_RINGLESS
    else:
        raise IntakeError("Cage type must be one of: ringless, ringed, hybrid.")
    if retention is None:
        return cage_type
    if cage_type == CAGE_RINGLESS and retention in {RETENTION_RING, RETENTION_HYBRID}:
        raise IntakeError("A ringless cage uses a piercing lock, not a base ring or hybrid clamshell.")
    if cage_type == CAGE_RINGED and retention in {RETENTION_FRENUM, RETENTION_OTHER, RETENTION_HYBRID}:
        raise IntakeError("A ringed cage uses the base ring and two-screw M4 top lock.")
    if cage_type == CAGE_HYBRID and retention != RETENTION_HYBRID:
        raise IntakeError("A hybrid cage uses the curved base ring and two-piece clamshell.")
    return cage_type


def default_retention_for_type(cage_type: str) -> str:
    if cage_type == CAGE_RINGED:
        return RETENTION_RING
    if cage_type == CAGE_HYBRID:
        return RETENTION_HYBRID
    return RETENTION_FRENUM


def is_downward(bend: str, angle: float) -> bool:
    return bend == BEND_CURVED or angle >= 15.0


def enforce_dorsal_wall(answers: Dict[str, Any]) -> None:
    """Longer dorsal wall is required on downward-angled ring-locked cages."""
    if not (
        answers.get("cage_type") == CAGE_RINGED
        and is_ring_locked(answers["retention"])
        and is_downward(answers["bend"], answers["bend_angle_deg"])
    ):
        answers["longer_dorsal_wall"] = False
        answers["angled_rear_entrance"] = False
        return
    top = float(answers["coverage_length_top_mm"])
    bottom = float(answers["coverage_length_bottom_mm"])
    if top <= bottom:
        raise IntakeError(
            "Downward-angled ring-locked cages need a longer dorsal (top) wall than "
            f"ventral (bottom) wall so the rear entrance can bevel. Got top={top:g} mm, "
            f"bottom={bottom:g} mm. Typical split is about {DEFAULT_DORSAL_EXTRA_MM:g} mm longer on top."
        )
    answers["longer_dorsal_wall"] = True
    answers["angled_rear_entrance"] = True


def apply_material_rules(answers: Dict[str, Any]) -> Dict[str, Any]:
    rules = MATERIAL_RULES[answers["material"]]
    answers["density_g_cm3"] = rules["density_g_cm3"]
    answers["wall_thickness_mm"] = rules["wall_thickness_mm"]
    answers["thread_prep"] = rules["thread_prep"]
    answers["tap_drill_mm"] = rules["tap_drill_mm"]
    answers["mirror_polish"] = rules["mirror_polish"]
    answers["min_thread_engagement_mm"] = rules["min_thread_engagement_mm"]
    answers["material_process"] = rules["process"]
    return answers


def validate_answers(answers: Dict[str, Any]) -> Dict[str, Any]:
    answers = deepcopy(answers)
    answers["material"] = resolve_material(str(answers["material"]))
    answers["style"] = resolve_choice(str(answers["style"]), STYLES, STYLE_ALIASES, "Shell style")
    answers["cage_type"] = infer_cage_type(answers)
    if answers.get("retention") in (None, ""):
        answers["retention"] = default_retention_for_type(answers["cage_type"])
    answers["retention"] = resolve_choice(
        str(answers["retention"]), RETENTIONS, RETENTION_ALIASES, "Retention / hardware"
    )
    answers["cage_type"] = infer_cage_type(answers)
    answers["bend"] = resolve_choice(str(answers["bend"]), BENDS, BEND_ALIASES, "Downward angle")

    if answers["retention"] == RETENTION_OTHER:
        piercing = answers.get("other_piercing") or "pa"
        piercing_key = _norm(str(piercing)).replace(" ", "_").replace("-", "_")
        if piercing_key == "prince_albert":
            piercing_key = "pa"
        if piercing_key not in OTHER_PIERCINGS and piercing_key != "prince_albert":
            raise IntakeError(
                "Other piercing must be one of: ampallang, apadravya, pa / prince_albert, reverse_pa."
            )
        answers["other_piercing"] = piercing_key
        answers["print_proven"] = False
    else:
        answers["other_piercing"] = None
        answers["print_proven"] = True

    if answers["bend"] == BEND_STRAIGHT:
        answers["bend_angle_deg"] = parse_float(
            answers.get("bend_angle_deg") or 3.0, "Straight bend angle", lo=0.0, hi=8.0
        )
    else:
        answers["bend_angle_deg"] = parse_float(
            answers.get("bend_angle_deg") or 20.0, "Downward bend angle", lo=15.0, hi=25.0
        )

    for field, label, lo, hi in (
        ("coverage_length_top_mm", "Coverage length top", 40.0, 120.0),
        ("coverage_length_bottom_mm", "Coverage length bottom", 40.0, 120.0),
        ("rear_entrance_width_mm", "Rear entrance width", 20.0, 60.0),
        ("rear_entrance_height_mm", "Rear entrance height", 18.0, 55.0),
        ("coronal_waist_width_mm", "Coronal waist width", 16.0, 50.0),
        ("coronal_waist_height_mm", "Coronal waist height", 14.0, 48.0),
        ("headlock_angle_deg", "Headlock angle", 50.0, 75.0),
        ("internal_head_width_mm", "Internal head width", 20.0, 55.0),
        ("internal_head_height_mm", "Internal head height", 18.0, 52.0),
        ("front_tip_opening_mm", "Front tip opening", 8.0, 22.0),
        ("glans_length_mm", "Glans length", 16.0, 50.0),
        ("headlock_adjust_mm", "Headlock adjustment", -6.0, 6.0),
    ):
        if field in {"glans_length_mm", "headlock_adjust_mm"} and answers.get(field) in (None, ""):
            answers[field] = 26.0 if field == "glans_length_mm" else 0.0
        answers[field] = parse_float(answers[field], label, lo=lo, hi=hi)

    answers["cat_eye_drainage"] = bool(answers.get("cat_eye_drainage"))
    if answers["cat_eye_drainage"]:
        answers["cat_eye_width_mm"] = parse_float(
            answers.get("cat_eye_width_mm", 14.0), "Cat-eye width", lo=8.0, hi=22.0
        )
        answers["cat_eye_height_mm"] = parse_float(
            answers.get("cat_eye_height_mm", 8.0), "Cat-eye height", lo=4.0, hi=16.0
        )
    else:
        answers["cat_eye_width_mm"] = None
        answers["cat_eye_height_mm"] = None

    answers["removable_spiked_clamshell"] = bool(answers.get("removable_spiked_clamshell"))
    if answers["cage_type"] == CAGE_HYBRID and answers["removable_spiked_clamshell"]:
        raise IntakeError(
            "The hybrid locking clamshell is smooth and separate from the optional "
            "spiked post-install addon. Leave the spiked addon off unless a later "
            "project asks for it on a finished cage."
        )

    if needs_ring(answers["cage_type"], answers["retention"]):
        if answers.get("ring_ids_mm"):
            ids = [parse_float(v, "Ring ID", lo=30.0, hi=80.0) for v in answers["ring_ids_mm"]]
            labels = list(answers.get("ring_sizes") or [])
            if len(labels) != len(ids):
                labels = [f"{v:g} mm" for v in ids]
            answers["ring_ids_mm"] = ids
            answers["ring_sizes"] = labels
        elif answers.get("ring_sizes"):
            labels, ids = parse_ring_sizes(",".join(str(x) for x in answers["ring_sizes"]))
            answers["ring_sizes"] = labels
            answers["ring_ids_mm"] = ids
        else:
            raise IntakeError(
                "Ringed and hybrid cages require a base-ring size: #0 (38.1 mm) through "
                "#7 (60.3 mm), or a custom ID."
            )
        profile = answers.get("ring_profile") or (
            "Curved / Ergo" if answers["cage_type"] == CAGE_HYBRID else "Standard"
        )
        answers["ring_profile"] = resolve_choice(
            str(profile), RING_PROFILES, RING_PROFILE_ALIASES, "Ring profile"
        )
    else:
        answers["ring_sizes"] = []
        answers["ring_ids_mm"] = []
        answers["ring_profile"] = None

    inner_cages = answers.get("inner_cages") or []
    if isinstance(inner_cages, str):
        inner_cages = [part.strip() for part in inner_cages.split(",") if part.strip()]
    answers["inner_cages"] = list(inner_cages)
    if answers["cage_type"] == CAGE_HYBRID:
        if not answers["inner_cages"]:
            raise IntakeError("Hybrid cages require at least one inner cage for the clamshell to fit.")
        answers["internal_length_mm"] = parse_float(
            answers.get("internal_length_mm") or 80.0, "Hybrid internal length", lo=50.0, hi=140.0
        )
        answers["ball_gap_mm"] = parse_float(
            answers.get("ball_gap_mm") or 8.0, "Hybrid ball gap", lo=4.0, hi=20.0
        )
        answers["side_gap_mm"] = parse_float(
            answers.get("side_gap_mm") or 3.0, "Hybrid side gap", lo=2.0, hi=4.0
        )
        answers["print_proven"] = False
    else:
        answers["internal_length_mm"] = None
        answers["ball_gap_mm"] = None
        answers["side_gap_mm"] = None
        answers["inner_cages"] = []

    apply_material_rules(answers)
    enforce_dorsal_wall(answers)
    if not answers.get("name"):
        answers["name"] = "custom_cage"
    return answers


def build_spec(answers: Dict[str, Any]) -> Dict[str, Any]:
    spec = {
        "name": answers["name"],
        "cage_type": answers["cage_type"],
        "type_skill": TYPE_SKILLS[answers["cage_type"]],
        "material": {
            "name": answers["material"],
            "process": answers["material_process"],
            "density_g_cm3": answers["density_g_cm3"],
            "wall_thickness_mm": answers["wall_thickness_mm"],
            "mirror_polish": answers["mirror_polish"],
        },
        "style": answers["style"],
        "retention": {
            "type": answers["retention"],
            "print_proven": answers["print_proven"],
            "other_piercing": answers["other_piercing"],
            "thread_prep": answers["thread_prep"],
            "tap_drill_mm": answers["tap_drill_mm"],
            "min_thread_engagement_mm": answers["min_thread_engagement_mm"],
            "hardware": (
                "2x M4 bolts through the clamshell top bosses"
                if answers["cage_type"] == CAGE_HYBRID
                else "2x M4x8 mm button-head pin-Torx security screws"
                if is_ring_locked(answers["retention"])
                else "M4 button-head bolt with Ø4 mm Ti tube"
                if answers["retention"] == RETENTION_FRENUM
                else "parameterized piercing hardware"
            ),
        },
        "bend": {
            "mode": answers["bend"],
            "angle_deg": answers["bend_angle_deg"],
            "longer_dorsal_wall": answers["longer_dorsal_wall"],
            "angled_rear_entrance": answers["angled_rear_entrance"],
        },
        "anatomy_mm": {
            "coverage_length_top": answers["coverage_length_top_mm"],
            "coverage_length_bottom": answers["coverage_length_bottom_mm"],
            "rear_entrance_width": answers["rear_entrance_width_mm"],
            "rear_entrance_height": answers["rear_entrance_height_mm"],
            "coronal_waist_width": answers["coronal_waist_width_mm"],
            "coronal_waist_height": answers["coronal_waist_height_mm"],
            "headlock_angle_deg": answers["headlock_angle_deg"],
            "internal_head_width": answers["internal_head_width_mm"],
            "internal_head_height": answers["internal_head_height_mm"],
            "glans_length_mm": answers["glans_length_mm"],
            "headlock_adjust_mm": answers["headlock_adjust_mm"],
        },
        "ring": None,
        "hybrid": None,
        "openings": {
            "front_tip_opening_mm": answers["front_tip_opening_mm"],
            "cat_eye_drainage": answers["cat_eye_drainage"],
            "cat_eye_width_mm": answers["cat_eye_width_mm"],
            "cat_eye_height_mm": answers["cat_eye_height_mm"],
        },
        "addons": {
            "removable_spiked_clamshell": answers["removable_spiked_clamshell"],
            "install_after_lock": True,
        },
        "build": {
            "draft_voxel_mm": 0.4,
            "final_voxel_mm": 0.22,
            "qa": "360-degree 6-axis sharp-edge inspection before export",
        },
        "provenance": provenance_record(answers.get("imported_files")),
    }
    if needs_ring(answers["cage_type"], answers["retention"]):
        spec["ring"] = {
            "sizes": answers["ring_sizes"],
            "ids_mm": answers["ring_ids_mm"],
            "profile": answers["ring_profile"],
        }
    if answers["cage_type"] == CAGE_HYBRID:
        spec["hybrid"] = {
            "inner_cages": answers["inner_cages"],
            "internal_length_mm": answers["internal_length_mm"],
            "ball_gap_mm": answers["ball_gap_mm"],
            "side_gap_mm": answers["side_gap_mm"],
            "generator": "manual SDF construction; generate.py does not emit the hybrid assembly",
            "print_proven": False,
        }
        spec["build"]["path"] = "manual SDF construction following skills/ubetra-foundry-hybrid/SKILL.md"
    if answers["style"] == "Voronoi Organic Filigree":
        material = answers["material"]
        preset = "pa12s_vapor" if material in ("PA12", "PA12 S") else "titanium_dmls"
        spec["voronoi_preset"] = preset
        spec["build"]["path"] = (
            "optional Voronoi Organic Filigree via skills/ubetra-foundry/scripts/voronoi_filigree.py "
            f"or generate.py --voronoi-preset {preset}"
        )
        spec["build"]["voronoi_doc"] = "docs/VORONOI_FILIGREE.md"
    return spec


def format_prompt(spec: Dict[str, Any]) -> str:
    mat = spec["material"]["name"]
    style = spec["style"]
    retention = spec["retention"]["type"]
    bend = spec["bend"]
    anat = spec["anatomy_mm"]
    hang = (
        f"{bend['angle_deg']:g}° downward bend"
        if bend["longer_dorsal_wall"] or bend["angle_deg"] >= 15
        else f"{bend['angle_deg']:g}° straight hang"
    )
    article = "an" if style[:1].lower() in "aeiou" else "a"
    cage_type = spec.get("cage_type", CAGE_RINGED if spec.get("ring") else CAGE_RINGLESS)
    type_skill = spec.get("type_skill") or TYPE_SKILLS.get(cage_type, TYPE_SKILLS[CAGE_RINGLESS])
    lines = [
        f"Use ubetra-foundry and {type_skill} to design {article} {style} {cage_type} cage "
        f"with a {hang}, {retention}, for {mat}:",
        f"- Coverage length: {anat['coverage_length_top']:g} mm top / {anat['coverage_length_bottom']:g} mm bottom",
        f"- Rear shaft entrance: {anat['rear_entrance_width']:g} × {anat['rear_entrance_height']:g} mm",
        f"- Coronal neck-down: {anat['coronal_waist_width']:g} × {anat['coronal_waist_height']:g} mm "
        f"({anat['headlock_angle_deg']:g}° headlock)",
        f"- Glans length: {anat['glans_length_mm']:g} mm dorsal, tip to corona",
        f"- Headlock adjustment: {anat['headlock_adjust_mm']:g} mm (positive moves the lip rearward)",
        f"- Internal head: {anat['internal_head_width']:g} × {anat['internal_head_height']:g} mm",
    ]
    if spec["ring"]:
        ids = ", ".join(f"{v:g} mm" for v in spec["ring"]["ids_mm"])
        labels = ", ".join(spec["ring"]["sizes"])
        lines.append(f"- Base ring: {labels} ({ids}), {spec['ring']['profile']}")
    if spec.get("hybrid"):
        hybrid = spec["hybrid"]
        lines.append(f"- Inner cage(s): {', '.join(hybrid['inner_cages'])}")
        lines.append(f"- Hybrid internal length: {hybrid['internal_length_mm']:g} mm")
        lines.append(f"- Underside ball gap: {hybrid['ball_gap_mm']:g} mm")
        lines.append(f"- Ring-to-clamshell side gap: {hybrid['side_gap_mm']:g} mm")
        lines.append(
            "- Build the ring, locking lug, and smooth two-piece clamshell by hand "
            "in the SDF pipeline. generate.py does not emit the hybrid assembly."
        )
    lines.append(
        f"- Thread prep: {spec['retention']['thread_prep']} "
        f"(Ø{spec['retention']['tap_drill_mm']:g} mm bore)"
    )
    lines.append(f"- Front underside tip opening: {spec['openings']['front_tip_opening_mm']:g} mm")
    if spec["openings"]["cat_eye_drainage"]:
        lines.append(
            f"- Cat-eye drainage slot: {spec['openings']['cat_eye_width_mm']:g} × "
            f"{spec['openings']['cat_eye_height_mm']:g} mm"
        )
    if spec["addons"]["removable_spiked_clamshell"]:
        lines.append("- Optional addon: removable two-piece bolted spiked clamshell, post-install only")
    if spec.get("voronoi_preset"):
        lines.append(
            f"- Optional Voronoi Organic Filigree preset: {spec['voronoi_preset']} "
            "(docs/VORONOI_FILIGREE.md). Keep rims, openings, and bosses solid."
        )
    if bend["longer_dorsal_wall"]:
        lines.append("- Longer dorsal wall and angled rear entrance for the downward ring-locked hang")
    imported = (spec.get("provenance") or {}).get("imported_files")
    if imported:
        lines.append(
            "- Imported CAD attribution: "
            f"{imported['author']}, {imported['license']}, {imported['source_url']}"
        )
    return "\n".join(lines)


def format_confirmation(spec: Dict[str, Any]) -> str:
    mat = spec["material"]
    ret = spec["retention"]
    anat = spec["anatomy_mm"]
    bend = spec["bend"]
    rows = [
        "=== Ubetra Foundry confirmation ===",
        f"Name:            {spec['name']}",
        f"Cage type:       {spec.get('cage_type', '')}",
        f"Type skill:      {spec.get('type_skill', '')}",
        "Commercial:      run ubetra-commercial-readiness before export",
        f"Provenance:      {spec['provenance']['summary']}",
        f"Material:        {mat['name']} ({mat['process']}, {mat['density_g_cm3']} g/cm³)",
        f"Wall / polish:   {mat['wall_thickness_mm']:g} mm"
        + (" + mirror-polish filleting" if mat["mirror_polish"] else ""),
        f"Style:           {spec['style']}",
        f"Retention:       {ret['type']}",
        f"Thread prep:     {ret['thread_prep']}  Ø{ret['tap_drill_mm']:g} mm  "
        f"≥ {ret['min_thread_engagement_mm']:g} mm engagement",
        f"Hardware:        {ret['hardware']}",
        f"Bend:            {bend['mode']}  {bend['angle_deg']:g}°",
        f"Coverage:        {anat['coverage_length_top']:g} mm top / {anat['coverage_length_bottom']:g} mm bottom",
        f"Rear entrance:   {anat['rear_entrance_width']:g} × {anat['rear_entrance_height']:g} mm",
        f"Coronal waist:   {anat['coronal_waist_width']:g} × {anat['coronal_waist_height']:g} mm  "
        f"({anat['headlock_angle_deg']:g}°)",
        f"Glans length:    {anat['glans_length_mm']:g} mm dorsal, tip to corona",
        f"Headlock adjust: {anat['headlock_adjust_mm']:g} mm (+ rearward / − toward tip)",
        f"Internal head:   {anat['internal_head_width']:g} × {anat['internal_head_height']:g} mm",
    ]
    imported = spec["provenance"].get("imported_files")
    if imported:
        rows.append(
            f"Imported files:  {imported['author']}  {imported['license']}  {imported['source_url']}"
        )
    else:
        rows.append("Imported files:  none")
    if spec["ring"]:
        rows.append(
            f"Ring:            {', '.join(spec['ring']['sizes'])}  "
            f"{spec['ring']['profile']}"
        )
    if spec.get("hybrid"):
        hybrid = spec["hybrid"]
        rows.append(f"Inner cages:     {', '.join(hybrid['inner_cages'])}")
        rows.append(f"Internal length: {hybrid['internal_length_mm']:g} mm")
        rows.append(f"Ball gap:        {hybrid['ball_gap_mm']:g} mm")
        rows.append(f"Side gap:        {hybrid['side_gap_mm']:g} mm")
        rows.append("Hybrid path:     manual SDF construction; generate.py does not emit this assembly")
        rows.append("Print status:    hybrid revisions are not yet confirmed by a received print")
    if bend["longer_dorsal_wall"]:
        rows.append("Dorsal rule:     longer top wall + angled rear entrance")
    rows.append(f"Tip opening:     {spec['openings']['front_tip_opening_mm']:g} mm")
    if spec["openings"]["cat_eye_drainage"]:
        rows.append(
            f"Cat-eye slot:    {spec['openings']['cat_eye_width_mm']:g} × "
            f"{spec['openings']['cat_eye_height_mm']:g} mm"
        )
    if spec["addons"]["removable_spiked_clamshell"]:
        rows.append("Addon:           removable spiked clamshell (post-install)")
    if not ret["print_proven"] and spec.get("cage_type") != CAGE_HYBRID:
        rows.append("Note:            other piercing modes are parameterized, not yet print-proven")
    if spec.get("cage_type") == CAGE_HYBRID:
        rows.append("Next:            manual hybrid SDF draft, 360° 6-axis QA, then final 0.22 mm")
    else:
        rows.append("Next:            --draft 0.4 mm, 360° 6-axis QA, then --final 0.22 mm")
    rows.append("===================================")
    return "\n".join(rows)


def ask(prompt: str, default: Optional[str] = None) -> str:
    suffix = f" [{default}]" if default not in (None, "") else ""
    while True:
        raw = input(f"{prompt}{suffix}: ").strip()
        if raw:
            return raw
        if default is not None:
            return str(default)
        print("  Please enter a value.")


def ask_choice(prompt: str, allowed: Tuple[str, ...], aliases: Dict[str, str], default: str) -> str:
    print(prompt)
    for i, item in enumerate(allowed, start=1):
        marker = " (default)" if item == default else ""
        print(f"  {i}. {item}{marker}")
    while True:
        raw = ask("Choice", default)
        if raw.isdigit() and 1 <= int(raw) <= len(allowed):
            return allowed[int(raw) - 1]
        try:
            return resolve_choice(raw, allowed, aliases, prompt)
        except IntakeError as exc:
            print(f"  {exc}")


COMMERCIAL_SAFE_LICENSES = (
    "CC0",
    "Public Domain",
    "CC-BY",
    "MIT",
    "Apache-2.0",
    "BSD",
    "GPL-3.0",
    "Self-authored / Original",
)

AMBIGUOUS_PROVENANCE_MARKERS = (
    "unknown",
    "unverified",
    "found on",
    "found online",
    "from the internet",
    "n/a",
    "none",
    "tbd",
    "not sure",
    "no idea",
)

IMPORT_PROVENANCE_ERROR = (
    "NOT_PRODUCT_READY: imported 3D files need an author / creator name, a source URL "
    "or provenance link, and a license on the commercial-safe allowlist "
    f"({', '.join(COMMERCIAL_SAFE_LICENSES)}). Missing provenance and non-allowlisted "
    "or ambiguous licenses cannot be used as a base."
)


def _license_key(raw: str) -> str:
    key = _norm(raw).replace("_", "-")
    key = key.replace("license", " ")
    key = key.replace("licence", " ")
    return " ".join(key.split())


def resolve_commercial_license(raw: str) -> str:
    key = _license_key(raw)
    if not key:
        raise IntakeError(IMPORT_PROVENANCE_ERROR)
    if any(marker in key for marker in AMBIGUOUS_PROVENANCE_MARKERS):
        raise IntakeError(IMPORT_PROVENANCE_ERROR)

    aliases = {
        "cc0": "CC0",
        "cc-0": "CC0",
        "cc 0": "CC0",
        "cc0-1.0": "CC0",
        "cc0 1.0": "CC0",
        "public domain": "Public Domain",
        "pd": "Public Domain",
        "cc-by": "CC-BY",
        "cc by": "CC-BY",
        "creative commons attribution": "CC-BY",
        "mit": "MIT",
        "apache-2.0": "Apache-2.0",
        "apache 2.0": "Apache-2.0",
        "apache-2": "Apache-2.0",
        "apache 2": "Apache-2.0",
        "bsd": "BSD",
        "bsd-2-clause": "BSD",
        "bsd-3-clause": "BSD",
        "bsd 2-clause": "BSD",
        "bsd 3-clause": "BSD",
        "gpl-3.0": "GPL-3.0",
        "gpl 3.0": "GPL-3.0",
        "gplv3": "GPL-3.0",
        "gpl v3": "GPL-3.0",
        "gpl-3": "GPL-3.0",
        "gnu gpl 3.0": "GPL-3.0",
        "gnu gplv3": "GPL-3.0",
        "self-authored": "Self-authored / Original",
        "self authored": "Self-authored / Original",
        "original": "Self-authored / Original",
        "self-authored / original": "Self-authored / Original",
        "self authored / original": "Self-authored / Original",
    }
    if key in aliases:
        return aliases[key]
    if re.fullmatch(r"cc[- ]?0(?:[- ]?1\.0)?", key):
        return "CC0"
    if re.fullmatch(r"cc[- ]?by(?:[- ]?\d(?:\.\d)?)?", key):
        return "CC-BY"
    if re.fullmatch(r"apache(?:[- ]?license)?[- ]?2(?:\.0)?", key):
        return "Apache-2.0"
    if re.fullmatch(r"bsd(?:[- ]?[23](?:[- ]clause)?)?", key):
        return "BSD"
    if re.fullmatch(r"(?:gnu[- ]?)?gpl[- ]?v?3(?:\.0)?", key):
        return "GPL-3.0"
    raise IntakeError(IMPORT_PROVENANCE_ERROR)


def require_import_author(raw: Optional[str]) -> str:
    text = (raw or "").strip()
    key = _norm(text)
    if not text or key in {"unknown", "unverified", "n/a", "na", "none", "tbd"}:
        raise IntakeError(IMPORT_PROVENANCE_ERROR)
    if any(marker in key for marker in AMBIGUOUS_PROVENANCE_MARKERS):
        raise IntakeError(IMPORT_PROVENANCE_ERROR)
    return text


def require_import_source(raw: Optional[str]) -> str:
    text = (raw or "").strip()
    key = _norm(text)
    if not text or any(marker in key for marker in AMBIGUOUS_PROVENANCE_MARKERS):
        raise IntakeError(IMPORT_PROVENANCE_ERROR)
    parsed = urlparse(text)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return text
    raise IntakeError(IMPORT_PROVENANCE_ERROR)


def require_import_provenance(
    author: Optional[str],
    source: Optional[str],
    license_text: Optional[str],
) -> Dict[str, str]:
    return {
        "author": require_import_author(author),
        "source_url": require_import_source(source),
        "license": resolve_commercial_license(license_text or ""),
    }


def provenance_record(imported_files: Optional[Dict[str, str]]) -> Dict[str, Any]:
    imported = None
    if imported_files:
        imported = {
            "author": imported_files["author"],
            "source_url": imported_files["source_url"],
            "license": imported_files["license"],
        }
    summary = CLEAN_ROOM_PROVENANCE
    if imported:
        summary = (
            f"{CLEAN_ROOM_PROVENANCE} + imported CAD "
            f"({imported['author']}, {imported['license']}, {imported['source_url']})"
        )
    return {
        "summary": summary,
        "clean_room": CLEAN_ROOM_PROVENANCE,
        "imported_files": imported,
    }


def interactive_provenance_gate() -> Optional[Dict[str, str]]:
    print("Before Round 1 — provenance and commercial readiness")
    print("Build from a functional need, photos of your own anatomy, and measurements.")
    print("This workflow is not used to copy someone else's design.\n")
    clone = parse_bool(
        ask(
            "Are you asking to replicate, clone, reverse-engineer, or closely imitate an existing commercial product?",
            "no",
        ),
        "Product replication",
    )
    if clone:
        raise IntakeError(
            "NOT_PRODUCT_READY: this workflow does not replicate existing commercial products. "
            "Describe the functional need, provide photos of your own anatomy, and give measurements."
        )
    imported = parse_bool(
        ask(
            "Are you importing any STL/STEP/OBJ/3MF/SCAD/CAD files from outside this project?",
            "no",
        ),
        "Imported CAD",
    )
    provenance = None
    if imported:
        print(
            "Imported files need author, source URL, and a commercial-safe license: "
            + ", ".join(COMMERCIAL_SAFE_LICENSES)
        )
        author = require_import_author(ask("Author / creator name of those files"))
        source = require_import_source(ask("Source URL / provenance link"))
        license_text = resolve_commercial_license(ask("License"))
        provenance = {
            "author": author,
            "source_url": source,
            "license": license_text,
        }
    print("Provenance gate passed. Continue with measurements and hardware.\n")
    return provenance


def interactive_answers() -> Dict[str, Any]:
    print("Ubetra Foundry intake — provenance gate, then three short rounds.\n")
    imported_files = interactive_provenance_gate()
    print("Round 1 — Cage Type, Material, Style & Retention")
    cage_type = ask_choice(
        "Cage type:",
        CAGE_TYPES,
        CAGE_TYPE_ALIASES,
        CAGE_RINGED,
    )
    material = ask_choice(
        "Material (currently supported):",
        MATERIALS,
        MATERIAL_ALIASES,
        "Ti-6Al-4V Titanium",
    )
    rules = MATERIAL_RULES[material]
    print(
        f"  Auto rules: wall {rules['wall_thickness_mm']:g} mm, "
        f"{rules['thread_prep']} Ø{rules['tap_drill_mm']:g} mm, "
        f"density {rules['density_g_cm3']} g/cm³"
        + (", mirror-polish filleting" if rules["mirror_polish"] else "")
    )
    style = ask_choice("Shell style:", STYLES, STYLE_ALIASES, "Ornate / Celtic Wireframe")
    if cage_type == CAGE_RINGLESS:
        retention = ask_choice(
            "Retention / hardware:",
            (RETENTION_FRENUM, RETENTION_OTHER),
            RETENTION_ALIASES,
            RETENTION_FRENUM,
        )
    elif cage_type == CAGE_HYBRID:
        retention = RETENTION_HYBRID
        print("  Hybrid lock: curved base ring with a top locking lug, captured by a smooth two-piece clamshell.")
        print("  generate.py does not automatically build the hybrid assembly.")
    else:
        retention = RETENTION_RING
        print("  Ringed lock: ball-trap base ring + two-screw M4 security top lock.")
    other_piercing = None
    if retention == RETENTION_OTHER:
        print("  Other piercing modes are parameterized and watertight-checked, not print-proven.")
        other_piercing = ask("Piercing mode (ampallang / apadravya / pa / reverse_pa)", "pa")
    default_bend = BEND_STRAIGHT if cage_type == CAGE_RINGLESS else BEND_CURVED
    bend = ask_choice("Downward angle:", BENDS, BEND_ALIASES, default_bend)
    if bend == BEND_STRAIGHT:
        bend_angle = parse_float(ask("Straight hang angle (deg)", "3"), "Straight bend angle", 0.0, 8.0)
    else:
        bend_angle = parse_float(ask("Downward bend angle (deg)", "20"), "Downward bend angle", 15.0, 25.0)
        if cage_type == CAGE_RINGED:
            print("  Rule: dorsal wall stays longer than ventral wall; rear entrance is angled.")
        elif cage_type == CAGE_HYBRID:
            print("  Rule: the hybrid assembly bends down; the clamshell tube stays in front of the ring.")

    print("\nRound 2 — Measurements & Ring Sizing (mm)")
    default_bottom = "60" if (cage_type == CAGE_RINGED and bend == BEND_CURVED) else "68"
    top = parse_float(ask("Coverage length, top / dorsal", "68"), "Coverage length top", 40.0, 120.0)
    bottom = parse_float(
        ask("Coverage length, bottom / ventral", default_bottom),
        "Coverage length bottom",
        40.0,
        120.0,
    )
    rear_w = parse_float(ask("Rear shaft entrance width", "36"), "Rear entrance width", 20.0, 60.0)
    rear_h = parse_float(ask("Rear shaft entrance height", "32"), "Rear entrance height", 18.0, 55.0)
    waist_w = parse_float(ask("Coronal waist neck-down width", "29"), "Coronal waist width", 16.0, 50.0)
    waist_h = parse_float(ask("Coronal waist neck-down height", "26"), "Coronal waist height", 14.0, 48.0)
    headlock = parse_float(ask("Headlock angle (deg)", "63"), "Headlock angle", 50.0, 75.0)
    head_w = parse_float(ask("Internal head width", "35"), "Internal head width", 20.0, 55.0)
    head_h = parse_float(ask("Internal head height", "32"), "Internal head height", 18.0, 52.0)
    print("  Glans length is measured from the tip back to the corona.")
    print("  The lip sits that far back from the inside front tip, following the overall cage bend.")
    print("  Credit: tdfun suggested this control. Headlock adjustment default 0; + moves the lip rearward.")
    print("  Intake accepts 16–50 mm. glans length + adjustment must stay at least 14 mm.")
    glans_len = parse_float(ask("Glans length, dorsal tip to corona (mm)", "26"), "Glans length", 16.0, 50.0)
    headlock_adjust = parse_float(
        ask("Headlock adjustment (mm, + rearward / − toward tip)", "0"),
        "Headlock adjustment",
        -6.0,
        6.0,
    )

    ring_sizes: List[str] = []
    ring_ids: List[float] = []
    ring_profile = None
    inner_cages: List[str] = []
    internal_length = None
    ball_gap = None
    side_gap = None
    if needs_ring(cage_type, retention):
        print("  Ring sizes: " + ", ".join(f"{k} {v:g} mm" for k, v in RING_SIZES.items()))
        print("  Enter one size, a comma-separated set, or a custom ID in mm.")
        while True:
            try:
                ring_sizes, ring_ids = parse_ring_sizes(ask("Base ring size(s)", "#3"))
                break
            except IntakeError as exc:
                print(f"  {exc}")
        default_profile = "Curved / Ergo" if cage_type == CAGE_HYBRID else "Oval / Anatomical"
        ring_profile = ask_choice(
            "Ring profile:",
            RING_PROFILES,
            RING_PROFILE_ALIASES,
            default_profile,
        )
    if cage_type == CAGE_HYBRID:
        inner_raw = ask("Inner cage(s) the clamshell must fit", "ringless filigree cage")
        inner_cages = [part.strip() for part in inner_raw.split(",") if part.strip()]
        internal_length = parse_float(
            ask("Hybrid internal length (mm)", "80"), "Hybrid internal length", 50.0, 140.0
        )
        ball_gap = parse_float(ask("Underside ball gap (mm)", "8"), "Hybrid ball gap", 4.0, 20.0)
        side_gap = parse_float(ask("Ring-to-clamshell side gap (mm)", "3"), "Hybrid side gap", 2.0, 4.0)

    print("\nRound 3 — Hardware Details, Openings & Optional Addons")
    print(
        f"  Suggested thread prep for {material}: {rules['thread_prep']} "
        f"(Ø{rules['tap_drill_mm']:g} mm bore)."
    )
    confirm = parse_bool(ask("Use this thread prep?", "yes"), "Thread prep confirmation")
    if not confirm:
        print("  Thread prep stays material-driven for the four supported materials.")
    tip = parse_float(ask("Front underside tip opening (mm)", "14"), "Front tip opening", 8.0, 22.0)
    cat_eye = parse_bool(ask("Add optional cat-eye drainage slot ~14 × 8 mm?", "no"), "Cat-eye")
    if cage_type == CAGE_HYBRID:
        print("  Hybrid clamshell stays smooth, with no spikes.")
        spiked = False
    else:
        spiked = parse_bool(
            ask("Add optional removable post-install spiked clamshell?", "no"),
            "Spiked clamshell",
        )

    return {
        "name": ask("Spec name", "custom_cage"),
        "cage_type": cage_type,
        "material": material,
        "style": style,
        "retention": retention,
        "other_piercing": other_piercing,
        "bend": bend,
        "bend_angle_deg": bend_angle,
        "coverage_length_top_mm": top,
        "coverage_length_bottom_mm": bottom,
        "rear_entrance_width_mm": rear_w,
        "rear_entrance_height_mm": rear_h,
        "coronal_waist_width_mm": waist_w,
        "coronal_waist_height_mm": waist_h,
        "headlock_angle_deg": headlock,
        "internal_head_width_mm": head_w,
        "internal_head_height_mm": head_h,
        "glans_length_mm": glans_len,
        "headlock_adjust_mm": headlock_adjust,
        "ring_sizes": ring_sizes,
        "ring_ids_mm": ring_ids,
        "ring_profile": ring_profile,
        "front_tip_opening_mm": tip,
        "cat_eye_drainage": cat_eye,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": spiked,
        "confirm_thread_prep": True,
        "inner_cages": inner_cages,
        "internal_length_mm": internal_length,
        "ball_gap_mm": ball_gap,
        "side_gap_mm": side_gap,
        "imported_files": imported_files,
    }


def answers_from_cli(args: argparse.Namespace) -> Dict[str, Any]:
    if args.preset:
        if args.preset not in PRESETS:
            known = ", ".join(sorted(PRESETS))
            raise IntakeError(f"Unknown preset {args.preset!r}. Known: {known}")
        answers = deepcopy(PRESETS[args.preset])
    else:
        answers = {
            "name": args.name or "custom_cage",
            "cage_type": args.cage_type,
            "material": args.material,
            "style": args.style,
            "retention": args.retention,
            "other_piercing": args.other_piercing,
            "bend": args.bend,
            "bend_angle_deg": args.bend_angle,
            "coverage_length_top_mm": args.coverage_top,
            "coverage_length_bottom_mm": args.coverage_bottom,
            "rear_entrance_width_mm": args.rear_width,
            "rear_entrance_height_mm": args.rear_height,
            "coronal_waist_width_mm": args.waist_width,
            "coronal_waist_height_mm": args.waist_height,
            "headlock_angle_deg": args.headlock,
            "internal_head_width_mm": args.head_width,
            "internal_head_height_mm": args.head_height,
            "glans_length_mm": args.glans_length,
            "headlock_adjust_mm": 0.0 if args.headlock_adjust is None else args.headlock_adjust,
            "ring_sizes": [],
            "ring_ids_mm": [],
            "ring_profile": args.ring_profile,
            "front_tip_opening_mm": args.tip_opening,
            "cat_eye_drainage": args.cat_eye,
            "cat_eye_width_mm": 14.0,
            "cat_eye_height_mm": 8.0,
            "removable_spiked_clamshell": args.spiked_clamshell,
            "confirm_thread_prep": True,
            "inner_cages": [],
            "internal_length_mm": args.internal_length,
            "ball_gap_mm": args.ball_gap,
            "side_gap_mm": args.side_gap,
        }
        if args.ring_size:
            labels, ids = parse_ring_sizes(args.ring_size)
            answers["ring_sizes"] = labels
            answers["ring_ids_mm"] = ids
        if args.inner_cage:
            answers["inner_cages"] = [part.strip() for part in args.inner_cage.split(",") if part.strip()]

    overrides = {
        "name": args.name,
        "cage_type": args.cage_type,
        "material": args.material,
        "style": args.style,
        "retention": args.retention,
        "other_piercing": args.other_piercing,
        "bend": args.bend,
        "bend_angle_deg": args.bend_angle,
        "coverage_length_top_mm": args.coverage_top,
        "coverage_length_bottom_mm": args.coverage_bottom,
        "rear_entrance_width_mm": args.rear_width,
        "rear_entrance_height_mm": args.rear_height,
        "coronal_waist_width_mm": args.waist_width,
        "coronal_waist_height_mm": args.waist_height,
        "headlock_angle_deg": args.headlock,
        "internal_head_width_mm": args.head_width,
        "internal_head_height_mm": args.head_height,
        "glans_length_mm": args.glans_length,
        "headlock_adjust_mm": args.headlock_adjust,
        "ring_profile": args.ring_profile,
        "front_tip_opening_mm": args.tip_opening,
        "internal_length_mm": args.internal_length,
        "ball_gap_mm": args.ball_gap,
        "side_gap_mm": args.side_gap,
    }
    for key, value in overrides.items():
        if value is not None:
            answers[key] = value
    if args.ring_size:
        labels, ids = parse_ring_sizes(args.ring_size)
        answers["ring_sizes"] = labels
        answers["ring_ids_mm"] = ids
    if args.cat_eye:
        answers["cat_eye_drainage"] = True
    if args.spiked_clamshell:
        answers["removable_spiked_clamshell"] = True
    if args.inner_cage:
        answers["inner_cages"] = [part.strip() for part in args.inner_cage.split(",") if part.strip()]
    return answers


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Ubetra Foundry intake wizard. Collects cage type, material, style, retention, "
            "measurements, ring size, and hardware, then writes a validated JSON spec "
            "and a copy-ready agent prompt."
        )
    )
    parser.add_argument("--out", help="Write the validated JSON spec to this path.")
    parser.add_argument("--prompt-out", help="Write the formatted agent prompt to this path.")
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Do not prompt; require --preset or a full set of flags.",
    )
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        help="Load a built-in preset (celtic-ringed, solid-frenum-pa12, or hybrid-clamshell).",
    )
    parser.add_argument("--list-presets", action="store_true", help="Print preset names and exit.")
    parser.add_argument("--name", help="Spec / output basename.")
    parser.add_argument("--cage-type", dest="cage_type", help="One of: ringless, ringed, hybrid.")
    parser.add_argument("--material", help="One of: " + ", ".join(MATERIALS))
    parser.add_argument("--style", help="One of: " + ", ".join(STYLES))
    parser.add_argument("--retention", help="Retention / hardware type.")
    parser.add_argument("--other-piercing", help="Used when retention is Other Piercing.")
    parser.add_argument("--bend", help="Straight ~3° or Curved downward 15°–25°.")
    parser.add_argument("--bend-angle", type=float, help="Bend angle in degrees.")
    parser.add_argument("--coverage-top", type=float, help="Dorsal coverage length (mm).")
    parser.add_argument("--coverage-bottom", type=float, help="Ventral coverage length (mm).")
    parser.add_argument("--rear-width", type=float, help="Rear shaft entrance width (mm).")
    parser.add_argument("--rear-height", type=float, help="Rear shaft entrance height (mm).")
    parser.add_argument("--waist-width", type=float, help="Coronal waist width (mm).")
    parser.add_argument("--waist-height", type=float, help="Coronal waist height (mm).")
    parser.add_argument("--headlock", type=float, help="Headlock angle (deg).")
    parser.add_argument("--head-width", type=float, help="Internal head width (mm).")
    parser.add_argument("--head-height", type=float, help="Internal head height (mm).")
    parser.add_argument("--glans-length", type=float, help="Dorsal glans length from tip to corona (mm).")
    parser.add_argument(
        "--headlock-adjust",
        type=float,
        help="Signed headlock fine-tune in mm (default 0; positive moves the lip rearward).",
    )
    parser.add_argument("--ring-size", help="Ring size #0–#7, custom ID, or comma-separated set.")
    parser.add_argument("--ring-profile", help="Standard, Curved / Ergo, Thicker Ring, Oval / Anatomical.")
    parser.add_argument(
        "--imported-cad",
        action="store_true",
        help="Imported or derived from an external STL/STEP/OBJ/3MF/SCAD/CAD file.",
    )
    parser.add_argument("--import-author", help="Author / creator name of imported 3D files.")
    parser.add_argument("--import-source", help="Source URL / provenance link for imported 3D files.")
    parser.add_argument(
        "--import-license",
        help="Allowlisted license: " + ", ".join(COMMERCIAL_SAFE_LICENSES) + ".",
    )
    parser.add_argument("--inner-cage", help="Hybrid only: inner cage name(s), comma-separated.")
    parser.add_argument("--internal-length", type=float, help="Hybrid internal length (mm).")
    parser.add_argument("--ball-gap", type=float, help="Hybrid underside ball gap (mm).")
    parser.add_argument("--side-gap", type=float, help="Hybrid ring-to-clamshell side gap (mm).")
    parser.add_argument("--tip-opening", type=float, help="Front underside tip opening (mm).")
    parser.add_argument("--cat-eye", action="store_true", help="Enable ~14 × 8 mm cat-eye drainage slot.")
    parser.add_argument(
        "--spiked-clamshell",
        action="store_true",
        help="Include optional removable post-install spiked clamshell.",
    )
    return parser


def require_noninteractive_fields(answers: Dict[str, Any]) -> None:
    required = (
        "material",
        "style",
        "bend",
        "coverage_length_top_mm",
        "coverage_length_bottom_mm",
        "rear_entrance_width_mm",
        "rear_entrance_height_mm",
        "coronal_waist_width_mm",
        "coronal_waist_height_mm",
        "headlock_angle_deg",
        "internal_head_width_mm",
        "internal_head_height_mm",
        "front_tip_opening_mm",
    )
    missing = [key for key in required if answers.get(key) in (None, "")]
    if missing:
        raise IntakeError(
            "Non-interactive mode needs --preset or these fields: " + ", ".join(missing)
        )


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_presets:
        for name in sorted(PRESETS):
            print(name)
        return 0

    try:
        imported_flag = bool(
            args.imported_cad or args.import_author or args.import_source or args.import_license
        )
        imported_files = None
        if imported_flag:
            imported_files = require_import_provenance(
                args.import_author, args.import_source, args.import_license
            )
        if args.non_interactive:
            answers = answers_from_cli(args)
            require_noninteractive_fields(answers)
            answers["imported_files"] = imported_files
            print(
                "Commercial readiness: confirm a clean-room brief "
                "(functional need, own-body photos, measurements) and run "
                "skills/ubetra-commercial-readiness/SKILL.md before export."
            )
        else:
            if args.preset or args.material:
                answers = answers_from_cli(args)
                if not args.preset:
                    require_noninteractive_fields(answers)
                answers["imported_files"] = imported_files
                print(
                    "Commercial readiness: confirm a clean-room brief "
                    "(functional need, own-body photos, measurements) and run "
                    "skills/ubetra-commercial-readiness/SKILL.md before export."
                )
            else:
                answers = interactive_answers()
        answers = validate_answers(answers)
        spec = build_spec(answers)
    except IntakeError as exc:
        print(f"Intake error: {exc}", file=sys.stderr)
        return 2
    except EOFError:
        print("Intake error: no input available. Use --non-interactive --preset ...", file=sys.stderr)
        return 2

    confirmation = format_confirmation(spec)
    prompt = format_prompt(spec)
    print(confirmation)
    print()
    print("Agent prompt:")
    print(prompt)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(spec, fh, indent=2)
            fh.write("\n")
        print(f"\nWrote spec: {args.out}")
    if args.prompt_out:
        with open(args.prompt_out, "w", encoding="utf-8") as fh:
            fh.write(prompt + "\n")
        print(f"Wrote prompt: {args.prompt_out}")
    print()
    print("Ubetra Foundry is free and open-source. Tips welcome: https://ko-fi.com/ubetradev")
    return 0


if __name__ == "__main__":
    sys.exit(main())
