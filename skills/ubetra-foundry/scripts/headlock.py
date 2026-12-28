# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Headlock placement from glans length and a signed fine-tune offset.

Credit: tdfun suggested adding a glans-length control so the headlock can be
positioned along the dorsal (top) length.

Measurement used here matches how a person measures:
  - start at the frontmost inside tip of the cavity
  - walk backward by glans_length_mm + headlock_adjust_mm
  - follow the overall downward bend of the cage
  - ignore the local rise and fall of the corona / glans cross-section

On a straight cage the lip therefore sits at approximately
  inside_tip_Y - glans_length_mm - headlock_adjust_mm.

Coordinate frame matches body.py:
  +Y from the rear rim (y = 0) toward the nose tip
  +Z dorsal
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Tuple

import numpy as np

from sdf_ops import sd_two_half_ellipse_2d, smax


# Solid coronal headlock band used by filigree / wireframe / hybrid keep-out.
HEADLOCK_BAND_SPAN_MM = 16.0
# Keep the lip behind the front-opening start (about L_in - 12) with a margin.
MIN_FROM_TIP_MM = 14.0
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
        "target_from_tip_mm": glans_len + adjust,
        "legacy_waist_override": waist_y_legacy is not None,
    }


def bend_axis_scale(bend_deg: float) -> float:
    """Path length along the overall bend per millimetre of Y."""
    return 1.0 / max(float(np.cos(np.deg2rad(bend_deg))), 0.5)


def bend_axis_distance_mm(y_from: float, y_to: float, bend_deg: float) -> float:
    """Distance along the overall cage bend between two Y stations."""
    return abs(float(y_to) - float(y_from)) * bend_axis_scale(bend_deg)


def y_behind_tip_on_bend(tip_y: float, distance_mm: float, bend_deg: float) -> float:
    """Y station that lies `distance_mm` back from the tip along the overall bend."""
    return float(tip_y) - float(distance_mm) / bend_axis_scale(bend_deg)


def _cavity_inside_at_y(f_hw, f_ztop, f_zbot, y, L_in, dome_k, se_n) -> bool:
    a = max(float(f_hw(y)), 2.0)
    zt = float(f_ztop(y))
    zb = float(f_zbot(y))
    zc = 0.5 * (zt + zb)
    bt = max(zt - zc, 2.0)
    bb = max(zc - zb, 2.0)
    xs = np.linspace(-0.92 * a, 0.92 * a, 21)
    zs = np.linspace(zb + 0.4, zt - 0.4, 21)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    sd_2d = sd_two_half_ellipse_2d(X, Z - zc, a, bt, bb, n_top=2.15, n_bot=se_n)
    sd_cav = smax(sd_2d, float(y) - float(L_in), k=float(dome_k))
    return bool(np.min(sd_cav) < 0.0)


def find_frontmost_inside_tip(
    f_hw,
    f_ztop,
    f_zbot,
    L_in: float,
    dome_k: float,
    se_n: float = 2.5,
) -> Dict[str, float]:
    """Return the frontmost inside-cavity tip, not the dorsal point on the front plane."""
    lo = float(L_in) - 8.0
    hi = float(L_in) + 1.2
    if not _cavity_inside_at_y(f_hw, f_ztop, f_zbot, lo, L_in, dome_k, se_n):
        raise HeadlockPlacementError(
            "Could not find an open inner cavity near the front tip. "
            "Check coverage length, wall thickness, and glans size."
        )
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        if _cavity_inside_at_y(f_hw, f_ztop, f_zbot, mid, L_in, dome_k, se_n):
            lo = mid
        else:
            hi = mid
    tip_y = lo
    # Record a representative tip point on the cavity mid-line.
    zt = float(f_ztop(tip_y))
    zb = float(f_zbot(tip_y))
    return {
        "inside_tip_y_mm": float(tip_y),
        "inside_tip_z_mm": float(0.5 * (zt + zb)),
        "front_plane_y_mm": float(L_in),
    }


def _glans_peak_y(y_waist: float, L_in: float) -> float:
    remaining = L_in - y_waist
    if remaining < 12.0:
        raise HeadlockPlacementError(
            f"Headlock lip Y={y_waist:.2f} mm leaves only {remaining:.2f} mm to the inside front plane. "
            "Increase glans_length_mm or use a more positive headlock_adjust_mm so the lip moves rearward. "
            "The generator will not silently clamp the lip."
        )
    peak = y_waist + 0.48 * remaining
    peak = min(max(peak, y_waist + 7.0), L_in - 6.0)
    if peak <= y_waist + 6.5 or peak >= L_in - 5.5:
        raise HeadlockPlacementError(
            f"Cannot place the glans peak between lip Y={y_waist:.2f} mm and inside tip "
            f"Y={L_in:.2f} mm. Increase glans_length_mm or use a more positive "
            "headlock_adjust_mm so the lip moves rearward and leaves a glans chamber."
        )
    return float(peak)


def validate_headlock_fit(
    *,
    y_waist: float,
    tip_y: float,
    from_tip_mm: float,
    target_from_tip_mm: float,
    legacy_override: bool,
) -> None:
    """Error if the lip cannot sit at the requested station. Never clamp."""
    problems = []
    advice = []
    if y_waist < MIN_Y_WAIST_MM:
        problems.append(
            f"lip Y={y_waist:.2f} mm is behind the minimum rear station "
            f"{MIN_Y_WAIST_MM:.1f} mm (need a shaft sleeve behind the headlock)"
        )
        advice.append("decrease glans_length_mm or use a more negative headlock_adjust_mm")
    y_from_tip = tip_y - y_waist
    if y_from_tip < MIN_Y_FROM_TIP_MM:
        problems.append(
            f"lip Y={y_waist:.2f} mm is only {y_from_tip:.2f} mm behind the inside tip "
            f"(tip Y={tip_y:.2f} mm); need at least {MIN_Y_FROM_TIP_MM:.1f} mm so the "
            "lip stays behind the front opening"
        )
        advice.append("increase glans_length_mm or use a more positive headlock_adjust_mm")
    if from_tip_mm + 1e-6 < MIN_FROM_TIP_MM:
        problems.append(
            f"bend-axis distance from the inside tip to the lip is {from_tip_mm:.2f} mm, "
            f"below the {MIN_FROM_TIP_MM:.1f} mm minimum that keeps the lip behind "
            "the front opening"
        )
        advice.append("increase glans_length_mm or use a more positive headlock_adjust_mm")
    rear_y = y_waist
    if rear_y < MIN_SHAFT_BEHIND_LIP_MM:
        problems.append(
            f"only {rear_y:.2f} mm remains behind the lip; "
            f"need at least {MIN_SHAFT_BEHIND_LIP_MM:.1f} mm"
        )
        advice.append("decrease glans_length_mm or use a more negative headlock_adjust_mm")
    band_half = 0.5 * HEADLOCK_BAND_SPAN_MM
    if from_tip_mm < band_half + 4.0:
        problems.append(
            f"the {HEADLOCK_BAND_SPAN_MM:.0f} mm solid headlock band would run into the front tip"
        )
        advice.append("increase glans_length_mm or use a more positive headlock_adjust_mm")
    if y_waist < band_half + 2.0:
        problems.append(
            f"the {HEADLOCK_BAND_SPAN_MM:.0f} mm solid headlock band would run into the rear rim"
        )
        advice.append("decrease glans_length_mm or use a more negative headlock_adjust_mm")
    if not legacy_override:
        if abs(from_tip_mm - target_from_tip_mm) > 0.35:
            problems.append(
                f"solved bend-axis station {from_tip_mm:.2f} mm does not match the "
                f"requested {target_from_tip_mm:.2f} mm"
            )
    if problems:
        mode = "legacy waist_y_mm" if legacy_override else "glans-length placement"
        hint = "; ".join(dict.fromkeys(advice)) if advice else (
            "change glans_length_mm, headlock_adjust_mm, coverage length, or wall thickness"
        )
        raise HeadlockPlacementError(
            "Headlock position does not fit this cage (" + mode + "): " + "; ".join(problems)
            + ". To correct this, " + hint + ". "
            "The generator will not silently clamp the lip."
        )


def _dome_k(anat: Dict[str, Any], glans_len: float) -> float:
    return max(0.45 * float(glans_len), 9.0)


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
    se_n = float(shell.get("superellipse_n", 2.5))
    target = float(controls["target_from_tip_mm"])
    glans_len = float(controls["glans_length_mm"])
    dome_k = _dome_k(anat, glans_len)
    warnings = []

    if controls["glans_length_defaulted"]:
        warnings.append(
            f"glans_length_mm was omitted; using default {glans_len:.2f} mm. "
            "Collect the wearer's glans length from tip to corona for a fitted headlock."
        )

    def _tip_from_built(built) -> Dict[str, float]:
        f_hw, f_ztop, f_zbot, L_in_built, _info = built
        return find_frontmost_inside_tip(
            f_hw, f_ztop, f_zbot, float(L_in_built), dome_k, se_n
        )

    if controls["legacy_waist_override"]:
        y_waist = float(controls["waist_y_mm_legacy"])
        y_glans_peak = _glans_peak_y(y_waist, L_in)
        try:
            built = build_profiles(anat, shell, y_waist, y_glans_peak)
        except ValueError as exc:
            raise HeadlockPlacementError(str(exc)) from exc
        tip = _tip_from_built(built)
        tip_y = float(tip["inside_tip_y_mm"])
        from_tip = bend_axis_distance_mm(y_waist, tip_y, bend_deg)
        warnings.append(
            "waist_y_mm is a legacy override and still sets the headlock Y station. "
            "Omit waist_y_mm to place the lip from glans_length_mm and headlock_adjust_mm."
        )
        if not controls["glans_length_defaulted"]:
            warnings.append(
                f"glans_length_mm={glans_len:.2f} and "
                f"headlock_adjust_mm={controls['headlock_adjust_mm']:.2f} were recorded, "
                f"but waist_y_mm={y_waist:.2f} kept the lip {from_tip:.2f} mm "
                "back from the inside tip along the cage bend."
            )
        validate_headlock_fit(
            y_waist=y_waist,
            tip_y=tip_y,
            from_tip_mm=from_tip,
            target_from_tip_mm=target,
            legacy_override=True,
        )
    else:
        if target < MIN_FROM_TIP_MM:
            raise HeadlockPlacementError(
                f"Requested headlock is {target:.2f} mm back from the inside tip, "
                f"below the {MIN_FROM_TIP_MM:.1f} mm minimum. Increase glans_length_mm "
                "or use a more positive headlock_adjust_mm. "
                "The generator will not silently clamp the lip."
            )
        # Seed from the inner front plane, then refine with the actual inside tip.
        tip_y = L_in
        y_waist = y_behind_tip_on_bend(tip_y, target, bend_deg)
        built = None
        y_glans_peak = None
        from_tip = None
        tip = None
        for _ in range(6):
            y_glans_peak = _glans_peak_y(y_waist, L_in)
            try:
                built = build_profiles(anat, shell, y_waist, y_glans_peak)
            except ValueError as exc:
                raise HeadlockPlacementError(str(exc)) from exc
            L_in = float(built[3])
            tip = _tip_from_built(built)
            tip_y = float(tip["inside_tip_y_mm"])
            y_next = y_behind_tip_on_bend(tip_y, target, bend_deg)
            from_tip = bend_axis_distance_mm(y_next, tip_y, bend_deg)
            if abs(y_next - y_waist) < 0.02:
                y_waist = y_next
                break
            y_waist = y_next
        else:
            y_glans_peak = _glans_peak_y(y_waist, L_in)
            try:
                built = build_profiles(anat, shell, y_waist, y_glans_peak)
            except ValueError as exc:
                raise HeadlockPlacementError(str(exc)) from exc
            tip = _tip_from_built(built)
            tip_y = float(tip["inside_tip_y_mm"])
            from_tip = bend_axis_distance_mm(y_waist, tip_y, bend_deg)

        validate_headlock_fit(
            y_waist=y_waist,
            tip_y=tip_y,
            from_tip_mm=float(from_tip),
            target_from_tip_mm=target,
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
        "target_from_tip_mm": round(float(target), 3),
        "internal_length_mm": round(float(L_in), 3),
        "front_plane_y_mm": round(float(L_in), 3),
        "inside_tip_y_mm": round(float(tip["inside_tip_y_mm"]), 3),
        "inside_tip_z_mm": round(float(tip["inside_tip_z_mm"]), 3),
        "headlock_lip_y_mm": round(float(y_waist), 3),
        "headlock_lip_z_mm": round(float(f_ztop(y_waist)), 3),
        "headlock_from_tip_mm": round(float(from_tip), 3),
        "headlock_y_from_tip_mm": round(float(tip_y - y_waist), 3),
        "headlock_band_span_mm": HEADLOCK_BAND_SPAN_MM,
        "headlock_band_y_rear_mm": round(y_band_rear, 3),
        "headlock_band_y_front_mm": round(y_band_front, 3),
        "y_glans_peak_mm": round(float(y_glans_peak), 3),
        "downward_bend_deg": round(float(bend_deg), 3),
        "measurement": (
            "Start at the frontmost inside tip of the cavity. Walk backward by "
            "glans_length_mm + headlock_adjust_mm along the overall cage bend. "
            "Do not follow the local rise and fall of the corona or glans cross-section. "
            "On a straight cage the lip Y is approximately "
            "inside_tip_Y - glans_length_mm - headlock_adjust_mm."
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
            explicit_y = L - (14.0 if ptype in {"ampallang", "apadravya"} else 12.0)
            result["explicit_y_mm"] = None
        result["piercing_y_mm"] = round(float(explicit_y), 3)
        if float(explicit_y) < y_lip + TIP_PIERCING_CLEARANCE_MM:
            raise HeadlockPlacementError(
                f"{ptype} piercing Y={float(explicit_y):.2f} mm is too close to the headlock lip "
                f"at Y={y_lip:.2f} mm. Tip-side piercings must stay at least "
                f"{TIP_PIERCING_CLEARANCE_MM:.1f} mm forward of the lip. "
                "Increase glans_length_mm or use a more positive headlock_adjust_mm so the lip "
                "moves rearward, away from the piercing, or move the piercing toward the tip."
            )
    elif ptype == "none":
        result["piercing_y_mm"] = None
    else:
        result["piercing_y_mm"] = explicit_y

    return result
