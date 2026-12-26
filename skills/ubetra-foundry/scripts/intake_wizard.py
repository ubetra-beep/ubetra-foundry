#!/usr/bin/env python3
"""Structured intake wizard for Ubetra Foundry cage specs.

Walks a user or agent through the provenance gate and the same three-round
questions as docs/AGENT_INTAKE_SCRIPT.md, validates the four supported
materials, auto-fills thread bores and densities, enforces the longer dorsal
wall on downward-angled ring-locked cages, and writes a JSON spec plus a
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
}

RETENTION_RING = "Ball-Trap Base Ring + Two-Screw M4 Security Top Lock"
RETENTION_FRENUM = "Frenum Piercing Lock (Ø4 mm Ti tube + M4 bolt)"
RETENTION_OTHER = "Other Piercing [parameterized, not yet print-proven]"

RETENTIONS = (RETENTION_RING, RETENTION_FRENUM, RETENTION_OTHER)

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
        "ring_sizes": ["#3"],
        "ring_ids_mm": [47.6],
        "ring_profile": "Oval / Anatomical",
        "front_tip_opening_mm": 14.0,
        "cat_eye_drainage": False,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": False,
        "confirm_thread_prep": True,
    },
    "solid-frenum-pa12": {
        "name": "solid_frenum_pa12",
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
        "ring_sizes": [],
        "ring_ids_mm": [],
        "ring_profile": None,
        "front_tip_opening_mm": 14.0,
        "cat_eye_drainage": True,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": False,
        "confirm_thread_prep": True,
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


def is_downward(bend: str, angle: float) -> bool:
    return bend == BEND_CURVED or angle >= 15.0


def enforce_dorsal_wall(answers: Dict[str, Any]) -> None:
    """Longer dorsal wall is required on downward-angled ring-locked cages."""
    if not (is_ring_locked(answers["retention"]) and is_downward(answers["bend"], answers["bend_angle_deg"])):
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
    answers["retention"] = resolve_choice(
        str(answers["retention"]), RETENTIONS, RETENTION_ALIASES, "Retention / hardware"
    )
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
            answers.get("bend_angle_deg", 3.0), "Straight bend angle", lo=0.0, hi=8.0
        )
    else:
        answers["bend_angle_deg"] = parse_float(
            answers.get("bend_angle_deg", 20.0), "Downward bend angle", lo=15.0, hi=25.0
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
    ):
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

    if is_ring_locked(answers["retention"]):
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
                "Ring-locked cages require a base-ring size: #0 (38.1 mm) through "
                "#7 (60.3 mm), or a custom ID."
            )
        profile = answers.get("ring_profile") or "Standard"
        answers["ring_profile"] = resolve_choice(
            str(profile), RING_PROFILES, RING_PROFILE_ALIASES, "Ring profile"
        )
    else:
        answers["ring_sizes"] = []
        answers["ring_ids_mm"] = []
        answers["ring_profile"] = None

    apply_material_rules(answers)
    enforce_dorsal_wall(answers)
    if not answers.get("name"):
        answers["name"] = "custom_cage"
    return answers


def build_spec(answers: Dict[str, Any]) -> Dict[str, Any]:
    spec = {
        "name": answers["name"],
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
                "2x M4x8 mm button-head pin-Torx security screws"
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
        },
        "ring": None,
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
    if is_ring_locked(answers["retention"]):
        spec["ring"] = {
            "sizes": answers["ring_sizes"],
            "ids_mm": answers["ring_ids_mm"],
            "profile": answers["ring_profile"],
        }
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
    lines = [
        f"Use ubetra-foundry to design {article} {style} cage with a {hang}, "
        f"{retention}, for {mat}:",
        f"- Coverage length: {anat['coverage_length_top']:g} mm top / {anat['coverage_length_bottom']:g} mm bottom",
        f"- Rear shaft entrance: {anat['rear_entrance_width']:g} × {anat['rear_entrance_height']:g} mm",
        f"- Coronal neck-down: {anat['coronal_waist_width']:g} × {anat['coronal_waist_height']:g} mm "
        f"({anat['headlock_angle_deg']:g}° headlock)",
        f"- Internal head: {anat['internal_head_width']:g} × {anat['internal_head_height']:g} mm",
    ]
    if spec["ring"]:
        ids = ", ".join(f"{v:g} mm" for v in spec["ring"]["ids_mm"])
        labels = ", ".join(spec["ring"]["sizes"])
        lines.append(f"- Base ring: {labels} ({ids}), {spec['ring']['profile']}")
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
    if not ret["print_proven"]:
        rows.append("Note:            other piercing modes are parameterized, not yet print-proven")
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
    print("Round 1 — Material, Style & Retention")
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
    retention = ask_choice(
        "Retention / hardware:",
        RETENTIONS,
        RETENTION_ALIASES,
        RETENTION_RING,
    )
    other_piercing = None
    if retention == RETENTION_OTHER:
        print("  Other piercing modes are parameterized and watertight-checked, not print-proven.")
        other_piercing = ask("Piercing mode (ampallang / apadravya / pa / reverse_pa)", "pa")
    bend = ask_choice("Downward angle:", BENDS, BEND_ALIASES, BEND_CURVED)
    if bend == BEND_STRAIGHT:
        bend_angle = parse_float(ask("Straight hang angle (deg)", "3"), "Straight bend angle", 0.0, 8.0)
    else:
        bend_angle = parse_float(ask("Downward bend angle (deg)", "20"), "Downward bend angle", 15.0, 25.0)
        if retention == RETENTION_RING:
            print("  Rule: dorsal wall stays longer than ventral wall; rear entrance is angled.")

    print("\nRound 2 — Measurements & Ring Sizing (mm)")
    default_bottom = "60" if (retention == RETENTION_RING and bend == BEND_CURVED) else "68"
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

    ring_sizes: List[str] = []
    ring_ids: List[float] = []
    ring_profile = None
    if retention == RETENTION_RING:
        print("  Ring sizes: " + ", ".join(f"{k} {v:g} mm" for k, v in RING_SIZES.items()))
        print("  Enter one size, a comma-separated set, or a custom ID in mm.")
        while True:
            try:
                ring_sizes, ring_ids = parse_ring_sizes(ask("Base ring size(s)", "#3"))
                break
            except IntakeError as exc:
                print(f"  {exc}")
        ring_profile = ask_choice(
            "Ring profile:",
            RING_PROFILES,
            RING_PROFILE_ALIASES,
            "Oval / Anatomical",
        )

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
    spiked = parse_bool(
        ask("Add optional removable post-install spiked clamshell?", "no"),
        "Spiked clamshell",
    )

    return {
        "name": ask("Spec name", "custom_cage"),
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
        "ring_sizes": ring_sizes,
        "ring_ids_mm": ring_ids,
        "ring_profile": ring_profile,
        "front_tip_opening_mm": tip,
        "cat_eye_drainage": cat_eye,
        "cat_eye_width_mm": 14.0,
        "cat_eye_height_mm": 8.0,
        "removable_spiked_clamshell": spiked,
        "confirm_thread_prep": True,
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
            "ring_sizes": [],
            "ring_ids_mm": [],
            "ring_profile": args.ring_profile,
            "front_tip_opening_mm": args.tip_opening,
            "cat_eye_drainage": args.cat_eye,
            "cat_eye_width_mm": 14.0,
            "cat_eye_height_mm": 8.0,
            "removable_spiked_clamshell": args.spiked_clamshell,
            "confirm_thread_prep": True,
        }
        if args.ring_size:
            labels, ids = parse_ring_sizes(args.ring_size)
            answers["ring_sizes"] = labels
            answers["ring_ids_mm"] = ids

    overrides = {
        "name": args.name,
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
        "ring_profile": args.ring_profile,
        "front_tip_opening_mm": args.tip_opening,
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
    return answers


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Ubetra Foundry intake wizard. Collects material, style, retention, "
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
        help="Load a built-in preset (celtic-ringed or solid-frenum-pa12).",
    )
    parser.add_argument("--list-presets", action="store_true", help="Print preset names and exit.")
    parser.add_argument("--name", help="Spec / output basename.")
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
        "retention",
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
