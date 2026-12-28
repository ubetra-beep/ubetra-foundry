# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Headlock placement from dorsal glans length and a signed fine-tune offset.

Credit: tdfun suggested adding a glans-length control so the headlock can be
positioned along the dorsal (top) length.

Coordinate frame matches body.py:
  +Y from the rear rim (y = 0) toward the nose tip
  +Z dorsal
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Tuple

import numpy as np


# Solid coronal headlock band used by filigree / wireframe / hybrid keep-out.
HEADLOCK_BAND_SPAN_MM = 16.0
# Keep the lip behind the front-opening start (L_in - 12) with a small margin.
MIN_DORSAL_FROM_TIP_MM = 16.0
MIN_Y_FROM_TIP_MM = 13.5
# Rear sleeve needs room for the entrance collar and a short shaft run.
MIN_Y_WAIST_MM = 16.0
MIN_SHAFT_BEHIND_LIP_MM = 16.0
# Fine-tune is a small signed offset, not a second length control.
HEADLOCK_ADJUST_LIMIT_MM = 6.0
# Tip-side piercings must stay this far forward of the lip.
TIP_PIERCING_CLEARANCE_MM = 3.0
# Frenum hardware sits just behind the waist; warn if an explicit Y drifted away.
FRENUM_WAIST_WINDOW_MM = 8.0

TIP_PIERCING_TYPES = {
    "ampallang",
    "apadravya",
    "pa",
    "prince_albert",
    "reverse_pa",
}


class HeadlockPlacementError(ValueError):
    """Raised when the requested headlock station does not fit the cage."""


def default_glans_length_mm(coverage_length_mm: float) -> float:
    """Fallback when a spec omits glans_length_mm. Intake should collect a real value."""
    return float(min(26.0, 0.38 * float(coverage_length_mm)))


def _as_optional_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def read_headlock_controls(anat: Dict[str, Any]) -> Dict[str, Any]:
    """Read glans length, signed adjustment, and optional legacy waist Y."""
    coverage = float(anat["coverage_length_mm"])
    glans_raw = anat.get("glans_length_mm", None)
    glans_defaulted = glans_raw is None
    glans_len = default_glans_length_mm(coverage) if glans_defaulted else float(glans_raw)
    adjust = float(anat.get("headlock_adjust_mm", 0.0) or 0.0)
    waist_y_legacy = _as_optional_float(anat.get("waist_y_mm", None))
    if glans_len <= 0.0:
        raise HeadlockPlacementError(
            f"glans_length_mm must be > 0. Got {glans_len:g} mm."
        )
    if abs(adjust) > HEADLOCK_ADJUST_LIMIT_MM + 1e-9:
        raise HeadlockPlacementError(
            f"headlock_adjust_mm must stay within ±{HEADLOCK_ADJUST_LIMIT_MM:g} mm. "
            f"Got {adjust:g} mm. Change glans_length_mm for a larger move."
        )
    return {
        "glans_length_mm": glans_len,
        "glans_length_defaulted": glans_defaulted,
        "headlock_adjust_mm": adjust,
        "waist_y_mm_legacy": waist_y_legacy,
        "target_dorsal_from_tip_mm": glans_len + adjust,
        "legacy_waist_override": waist_y_legacy is not None,
    }


def sample_dorsal_curve(f_ztop: Callable, L_in: float, n: int = 2400) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sample the inner dorsal meridian from the rear rim to the inside front plane."""
    ys = np.linspace(0.0, float(L_in), int(n), dtype=np.float64)
    zt = np.asarray(f_ztop(ys), dtype=np.float64)
    ds = np.hypot(np.diff(ys), np.diff(zt))
    arc_from_rear = np.concatenate([[0.0], np.cumsum(ds)])
    return ys, zt, arc_from_rear


def dorsal_arc_from_tip_mm(f_ztop: Callable, y_mm: float, L_in: float) -> float:
    ys, _zt, arc_from_rear = sample_dorsal_curve(f_ztop, L_in)
    total = float(arc_from_rear[-1])
    y_clamped = float(np.clip(y_mm, 0.0, L_in))
    arc_y = float(np.interp(y_clamped, ys, arc_from_rear))
    return total - arc_y


def y_at_dorsal_from_tip(f_ztop: Callable, target_from_tip_mm: float, L_in: float) -> float:
    """Return the Y station whose dorsal arc back from the inside tip equals target."""
    ys, _zt, arc_from_rear = sample_dorsal_curve(f_ztop, L_in)
    total = float(arc_from_rear[-1])
    target = float(target_from_tip_mm)
    if target < 0.0:
        raise HeadlockPlacementError(
            f"Headlock dorsal distance from the inside tip must be >= 0. Got {target:g} mm."
        )
    if target > total + 1e-6:
        raise HeadlockPlacementError(
            f"Requested headlock is {target:.2f} mm back along the dorsal curve, "
            f"but the inner dorsal length is only {total:.2f} mm. "
            "Shorten glans_length_mm or use a less negative headlock_adjust_mm."
        )
    arc_from_tip = total - arc_from_rear
    # arc_from_tip decreases as Y increases; interpolate on the reversed arrays.
    y = float(np.interp(target, arc_from_tip[::-1], ys[::-1]))
    return y


def _glans_peak_y(y_waist: float, L_in: float, target_from_tip_mm: float) -> float:
    remaining = L_in - y_waist
    if remaining < 12.0:
        raise HeadlockPlacementError(
            f"Headlock lip Y={y_waist:.2f} mm leaves only {remaining:.2f} mm to the inside tip. "
            "The generator will not silently clamp the lip."
        )
    # Keep ordered stations: lip, corona rise, glans peak, forward taper, tip.
    peak = y_waist + 0.48 * remaining
    peak = min(max(peak, y_waist + 7.0), L_in - 6.0)
    if peak <= y_waist + 6.5 or peak >= L_in - 5.5:
        raise HeadlockPlacementError(
            f"Cannot place the glans peak between lip Y={y_waist:.2f} mm and inside tip "
            f"Y={L_in:.2f} mm. Shorten glans_length_mm or reduce a negative headlock_adjust_mm."
        )
    return float(peak)


def validate_headlock_fit(
    *,
    y_waist: float,
    L_in: float,
    dorsal_from_tip_mm: float,
    dorsal_length_mm: float,
    target_dorsal_from_tip_mm: float,
    legacy_override: bool,
) -> None:
    """Error if the lip cannot sit at the requested station. Never clamp."""
    problems = []
    if y_waist < MIN_Y_WAIST_MM:
        problems.append(
            f"lip Y={y_waist:.2f} mm is behind the minimum rear station "
            f"{MIN_Y_WAIST_MM:.1f} mm (need a shaft sleeve behind the headlock)"
        )
    if (L_in - y_waist) < MIN_Y_FROM_TIP_MM:
        problems.append(
            f"lip Y={y_waist:.2f} mm is only {L_in - y_waist:.2f} mm behind the inside tip "
            f"(internal length {L_in:.2f} mm); need at least {MIN_Y_FROM_TIP_MM:.1f} mm so the "
            "lip stays behind the front opening"
        )
    if dorsal_from_tip_mm < MIN_DORSAL_FROM_TIP_MM:
        problems.append(
            f"dorsal distance from the inside tip to the lip is {dorsal_from_tip_mm:.2f} mm, "
            f"below the {MIN_DORSAL_FROM_TIP_MM:.1f} mm minimum that keeps the lip behind "
            "the front opening"
        )
    rear_margin = dorsal_length_mm - dorsal_from_tip_mm
    if rear_margin < MIN_SHAFT_BEHIND_LIP_MM:
        problems.append(
            f"only {rear_margin:.2f} mm of dorsal length remains behind the lip; "
            f"need at least {MIN_SHAFT_BEHIND_LIP_MM:.1f} mm"
        )
    band_half = 0.5 * HEADLOCK_BAND_SPAN_MM
    if dorsal_from_tip_mm < band_half + 4.0:
        problems.append(
            f"the {HEADLOCK_BAND_SPAN_MM:.0f} mm solid headlock band would run into the front tip"
        )
    if rear_margin < band_half + 2.0:
        problems.append(
            f"the {HEADLOCK_BAND_SPAN_MM:.0f} mm solid headlock band would run into the rear rim"
        )
    if not legacy_override:
        if abs(dorsal_from_tip_mm - target_dorsal_from_tip_mm) > 0.35:
            problems.append(
                f"solved dorsal station {dorsal_from_tip_mm:.2f} mm does not match the "
                f"requested {target_dorsal_from_tip_mm:.2f} mm"
            )
    if problems:
        mode = "legacy waist_y_mm" if legacy_override else "glans-length placement"
        raise HeadlockPlacementError(
            "Headlock position does not fit this cage (" + mode + "): " + "; ".join(problems)
            + ". Change glans_length_mm, headlock_adjust_mm, coverage length, or wall thickness. "
            "The generator will not silently clamp the lip."
        )


def resolve_headlock_placement(
    anat: Dict[str, Any],
    shell: Dict[str, Any],
    build_profiles: Callable,
) -> Dict[str, Any]:
    """Place the rounded headlock lip and return stations plus a profile builder result.

    `build_profiles(anat, shell, y_waist, y_glans_peak)` must return
    `(f_hw, f_ztop, f_zbot, L_in, info_partial)`.
    """
    controls = read_headlock_controls(anat)
    L = float(anat["coverage_length_mm"])
    wall = float(shell["wall_thickness_mm"])
    L_in = L - wall
    bend_deg = float(anat.get("downward_bend_deg", 3.0))
    target = float(controls["target_dorsal_from_tip_mm"])
    warnings = []

    if controls["glans_length_defaulted"]:
        warnings.append(
            f"glans_length_mm was omitted; using default {controls['glans_length_mm']:.2f} mm. "
            "Collect the wearer's dorsal glans length for a fitted headlock."
        )

    if controls["legacy_waist_override"]:
        y_waist = float(controls["waist_y_mm_legacy"])
        y_glans_peak = _glans_peak_y(y_waist, L_in, max(L_in - y_waist, 8.0))
        try:
            built = build_profiles(anat, shell, y_waist, y_glans_peak)
        except ValueError as exc:
            raise HeadlockPlacementError(str(exc)) from exc
        f_ztop = built[1]
        L_in = float(built[3])
        dorsal_from_tip = dorsal_arc_from_tip_mm(f_ztop, y_waist, L_in)
        ys, _zt, arc_from_rear = sample_dorsal_curve(f_ztop, L_in)
        dorsal_length = float(arc_from_rear[-1])
        warnings.append(
            "waist_y_mm is a legacy override and still sets the headlock Y station. "
            "Omit waist_y_mm to place the lip from glans_length_mm and headlock_adjust_mm."
        )
        if not controls["glans_length_defaulted"]:
            warnings.append(
                f"glans_length_mm={controls['glans_length_mm']:.2f} and "
                f"headlock_adjust_mm={controls['headlock_adjust_mm']:.2f} were recorded, "
                f"but waist_y_mm={y_waist:.2f} kept the lip at dorsal "
                f"{dorsal_from_tip:.2f} mm from the inside tip."
            )
        validate_headlock_fit(
            y_waist=y_waist,
            L_in=L_in,
            dorsal_from_tip_mm=dorsal_from_tip,
            dorsal_length_mm=dorsal_length,
            target_dorsal_from_tip_mm=target,
            legacy_override=True,
        )
    else:
        # Seed with a bend-corrected Y guess, then iterate on the lofted dorsal curve.
        bend_cos = max(float(np.cos(np.deg2rad(bend_deg))), 0.5)
        y_waist = float(np.clip(L_in - target * bend_cos, MIN_Y_WAIST_MM, L_in - 12.0))
        built = None
        dorsal_from_tip = None
        dorsal_length = None
        y_glans_peak = None
        if target < MIN_DORSAL_FROM_TIP_MM:
            raise HeadlockPlacementError(
                f"Requested headlock is {target:.2f} mm back along the dorsal curve, "
                f"below the {MIN_DORSAL_FROM_TIP_MM:.1f} mm minimum. Increase glans_length_mm "
                "or use a less negative headlock_adjust_mm. The generator will not silently clamp the lip."
            )
        for _ in range(12):
            y_glans_peak = _glans_peak_y(y_waist, L_in, target)
            try:
                built = build_profiles(anat, shell, y_waist, y_glans_peak)
            except ValueError as exc:
                raise HeadlockPlacementError(str(exc)) from exc
            f_ztop = built[1]
            L_in = float(built[3])
            y_next = y_at_dorsal_from_tip(f_ztop, target, L_in)
            dorsal_from_tip = dorsal_arc_from_tip_mm(f_ztop, y_next, L_in)
            _ys, _zt, arc_from_rear = sample_dorsal_curve(f_ztop, L_in)
            dorsal_length = float(arc_from_rear[-1])
            if abs(y_next - y_waist) < 0.02 and abs(dorsal_from_tip - target) < 0.08:
                y_waist = y_next
                break
            y_waist = y_next
        else:
            y_glans_peak = _glans_peak_y(y_waist, L_in, target)
            try:
                built = build_profiles(anat, shell, y_waist, y_glans_peak)
            except ValueError as exc:
                raise HeadlockPlacementError(str(exc)) from exc
            f_ztop = built[1]
            L_in = float(built[3])
            dorsal_from_tip = dorsal_arc_from_tip_mm(f_ztop, y_waist, L_in)
            _ys, _zt, arc_from_rear = sample_dorsal_curve(f_ztop, L_in)
            dorsal_length = float(arc_from_rear[-1])

        validate_headlock_fit(
            y_waist=y_waist,
            L_in=L_in,
            dorsal_from_tip_mm=float(dorsal_from_tip),
            dorsal_length_mm=float(dorsal_length),
            target_dorsal_from_tip_mm=target,
            legacy_override=False,
        )

    f_hw, f_ztop, f_zbot, L_in, info = built
    band_half = 0.5 * HEADLOCK_BAND_SPAN_MM
    y_band_rear = float(y_waist - band_half)
    y_band_front = float(y_waist + band_half)
    placement = {
        "mode": "legacy_waist_y_mm" if controls["legacy_waist_override"] else "glans_length",
        "glans_length_mm": round(float(controls["glans_length_mm"]), 3),
        "glans_length_defaulted": bool(controls["glans_length_defaulted"]),
        "headlock_adjust_mm": round(float(controls["headlock_adjust_mm"]), 3),
        "headlock_adjust_direction": (
            "positive headlock_adjust_mm moves the lip rearward, away from the tip; "
            "negative moves the lip forward, toward the tip"
        ),
        "target_dorsal_from_tip_mm": round(float(target), 3),
        "internal_length_mm": round(float(L_in), 3),
        "inside_tip_y_mm": round(float(L_in), 3),
        "headlock_lip_y_mm": round(float(y_waist), 3),
        "headlock_lip_z_mm": round(float(f_ztop(y_waist)), 3),
        "headlock_dorsal_from_tip_mm": round(float(dorsal_from_tip), 3),
        "headlock_y_from_tip_mm": round(float(L_in - y_waist), 3),
        "dorsal_inner_length_mm": round(float(dorsal_length), 3),
        "headlock_band_span_mm": HEADLOCK_BAND_SPAN_MM,
        "headlock_band_y_rear_mm": round(y_band_rear, 3),
        "headlock_band_y_front_mm": round(y_band_front, 3),
        "y_glans_peak_mm": round(float(y_glans_peak), 3),
        "downward_bend_deg": round(float(bend_deg), 3),
        "measurement": (
            "Dorsal arc length is measured backward from the inside front plane "
            "(y = coverage_length_mm - wall_thickness_mm) along the inner dorsal meridian, "
            "following the curve when the cage bends downward."
        ),
        "warnings": warnings,
        "credit": "tdfun suggested the glans-length headlock control.",
    }
    return {
        "placement": placement,
        "y_waist": float(y_waist),
        "y_glans_peak": float(y_glans_peak),
        "profiles": (f_hw, f_ztop, f_zbot, L_in, info),
    }


def check_piercing_against_headlock(spec: Dict[str, Any], placement: Dict[str, Any]) -> Dict[str, Any]:
    """Keep piercing defaults on the moved lip; error when an explicit hole cannot fit."""
    piercing = spec.get("piercing") or {}
    ptype = str(piercing.get("type", "none")).lower().strip()
    y_lip = float(placement["headlock_lip_y_mm"])
    L = float(spec["anatomy"]["coverage_length_mm"])
    warnings = []
    explicit_y = None
    if piercing.get("y_mm") is not None:
        explicit_y = float(piercing["y_mm"])
    elif piercing.get("dist_from_tip_mm") is not None:
        explicit_y = L - float(piercing["dist_from_tip_mm"])
    elif piercing.get("dist_from_base_mm") is not None:
        explicit_y = float(piercing["dist_from_base_mm"])

    result = {
        "follows_headlock": explicit_y is None and ptype in {"frenum", "none"},
        "explicit_y_mm": explicit_y,
        "warnings": warnings,
    }

    if ptype == "frenum":
        default_y = y_lip - 3.0
        result["default_y_mm"] = round(default_y, 3)
        if explicit_y is None:
            result["piercing_y_mm"] = round(default_y, 3)
        else:
            result["piercing_y_mm"] = round(explicit_y, 3)
            if abs(explicit_y - y_lip) > FRENUM_WAIST_WINDOW_MM:
                warnings.append(
                    f"Frenum piercing Y={explicit_y:.2f} mm is {abs(explicit_y - y_lip):.2f} mm "
                    f"from the headlock lip at Y={y_lip:.2f} mm. Default frenum placement is "
                    "3 mm behind the lip; update piercing.y_mm or omit it so the hole follows "
                    "the moved headlock."
                )
            if explicit_y > y_lip + 1.0:
                raise HeadlockPlacementError(
                    f"Frenum piercing Y={explicit_y:.2f} mm sits forward of the headlock lip "
                    f"at Y={y_lip:.2f} mm. Move the piercing behind the lip or omit piercing.y_mm."
                )
    elif ptype in TIP_PIERCING_TYPES:
        if explicit_y is None:
            # Matches piercing.py defaults: L-14 for ampallang/apadravya, L-12 for PA family.
            explicit_y = L - (14.0 if ptype in {"ampallang", "apadravya"} else 12.0)
            result["explicit_y_mm"] = None
        result["piercing_y_mm"] = round(float(explicit_y), 3)
        if float(explicit_y) < y_lip + TIP_PIERCING_CLEARANCE_MM:
            raise HeadlockPlacementError(
                f"{ptype} piercing Y={float(explicit_y):.2f} mm is too close to the headlock lip "
                f"at Y={y_lip:.2f} mm. Tip-side piercings must stay at least "
                f"{TIP_PIERCING_CLEARANCE_MM:.1f} mm forward of the lip. Shorten glans_length_mm, "
                "reduce a positive headlock_adjust_mm, or move the piercing toward the tip."
            )
    elif ptype == "none":
        result["piercing_y_mm"] = None
    else:
        result["piercing_y_mm"] = explicit_y

    return result
