# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Headlock placement from glans length and a signed fine-tune offset.

The rounded headlock lip is the coronal waist constriction. Placement is
measured backward from the inside of the cage front tip, following the dorsal
(top) inner curve when the cage bends downward.

Primary controls
----------------
- ``anatomy.glans_length_mm``: wearer measurement along the top, from the tip
  back to the ridge behind the glans (corona).
- ``anatomy.headlock_adjust_mm``: signed fine-tune, default 0.
  Positive moves the lip forward toward the tip (shortens the chamber in
  front of the lip). Negative moves the lip backward toward the base
  (lengthens that chamber).

Target dorsal arc from the inner tip to the lip:

    glans_length_mm - headlock_adjust_mm

Overall cage length and the front tip stay fixed. The solid headlock band
moves with the lip. Positions that do not fit raise ``HeadlockPlacementError``
instead of being silently clamped.

Legacy
------
``anatomy.waist_y_mm`` still places the waist when ``glans_length_mm`` is
omitted. When both are present, glans length wins and a warning is recorded.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


HEADLOCK_BAND_SPAN_MM = 16.0
HEADLOCK_BAND_HALF_MM = 0.5 * HEADLOCK_BAND_SPAN_MM
MIN_REAR_TO_LIP_MM = 22.0
MIN_LIP_TO_INNER_TIP_Y_MM = 12.0
MIN_SLEEVE_END_MM = 8.0
SLEEVE_TO_LIP_MM = 14.0
MIN_CTRL_GAP_MM = 0.75
ARC_MATCH_TOL_MM = 0.08
ADJUST_WARN_ABS_MM = 8.0
DEFAULT_GLANS_FRACTION = 0.38
DEFAULT_GLANS_CAP_MM = 26.0


class HeadlockPlacementError(ValueError):
    """Raised when the requested headlock position does not fit the cage."""


def default_glans_length_mm(coverage_length_mm: float) -> float:
    """Legacy default used only when glans length is omitted."""
    return float(min(DEFAULT_GLANS_CAP_MM, DEFAULT_GLANS_FRACTION * float(coverage_length_mm)))


def bend_arc_factor(bend_deg: float) -> float:
    """Path length per millimetre of Y on a constant downward bend."""
    cosine = float(np.cos(np.deg2rad(float(bend_deg))))
    return 1.0 / max(cosine, 1e-6)


def dorsal_arc_length_mm(y0: float, y1: float, bend_deg: float = 0.0) -> float:
    """Arc length from y0 to y1 along the cage bend.

    The generator drops the spine linearly with ``downward_bend_deg``. Glans
    length is the wearer's top-surface measurement; on the cage it is applied
    backward from the inner tip along that bent axis, not along the local
    coronal bulge of the loft.
    """
    return abs(float(y1) - float(y0)) * bend_arc_factor(bend_deg)


def y_from_inner_tip_arc(inner_tip_y_mm: float, arc_mm: float, bend_deg: float) -> float:
    """Lip Y reached by measuring ``arc_mm`` backward from the inner tip."""
    return float(inner_tip_y_mm) - float(arc_mm) / bend_arc_factor(bend_deg)


def _as_optional_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def parse_headlock_inputs(anat: Dict[str, Any], shell: Dict[str, Any]) -> Dict[str, Any]:
    """Read coverage, wall, bend, glans length, adjustment, and legacy waist Y."""
    coverage = float(anat["coverage_length_mm"])
    wall = float(shell["wall_thickness_mm"])
    inner_tip_y = coverage - wall
    bend_deg = float(anat.get("downward_bend_deg", 3.0))
    glans_raw = _as_optional_float(anat.get("glans_length_mm"))
    adjust = float(anat.get("headlock_adjust_mm", 0.0) or 0.0)
    waist_y_legacy = _as_optional_float(anat.get("waist_y_mm"))
    warnings: List[str] = []

    if glans_raw is not None:
        glans_length = glans_raw
        mode = "glans_length"
        if waist_y_legacy is not None:
            warnings.append(
                "anatomy.waist_y_mm is ignored because anatomy.glans_length_mm "
                "places the headlock lip. Remove waist_y_mm, or omit glans_length_mm "
                "to keep the legacy rear-rim waist station."
            )
        glans_defaulted = False
    elif waist_y_legacy is not None:
        glans_length = None
        mode = "legacy_waist_y"
        glans_defaulted = False
        warnings.append(
            "Using legacy anatomy.waist_y_mm because glans_length_mm was omitted. "
            "New designs should set glans_length_mm (tip to corona along the top) "
            "and optional headlock_adjust_mm."
        )
    else:
        glans_length = default_glans_length_mm(coverage)
        mode = "glans_length"
        glans_defaulted = True
        warnings.append(
            f"anatomy.glans_length_mm omitted; defaulting to {glans_length:.2f} mm. "
            "Measure from the tip back to the corona along the top of the anatomy."
        )

    if glans_length is not None and glans_length <= 0.0:
        raise HeadlockPlacementError(
            f"glans_length_mm must be positive. Got {glans_length:g} mm."
        )
    if abs(adjust) > ADJUST_WARN_ABS_MM:
        warnings.append(
            f"headlock_adjust_mm={adjust:g} is a large fine-tune "
            f"(typical range is about ±{ADJUST_WARN_ABS_MM:g} mm). "
            "Positive moves the lip toward the tip; negative moves it toward the base."
        )

    target_arc = None if glans_length is None else float(glans_length) - adjust
    if target_arc is not None and target_arc <= 0.0:
        raise HeadlockPlacementError(
            "Requested headlock is at or past the inner tip: "
            f"glans_length_mm ({glans_length:g}) - headlock_adjust_mm ({adjust:g}) "
            f"= {target_arc:g} mm of dorsal arc. Reduce the positive adjustment "
            "or increase glans length."
        )

    return {
        "coverage_length_mm": coverage,
        "wall_thickness_mm": wall,
        "inner_tip_y_mm": inner_tip_y,
        "inner_length_mm": inner_tip_y,
        "downward_bend_deg": bend_deg,
        "glans_length_mm": glans_length,
        "glans_length_defaulted": glans_defaulted,
        "headlock_adjust_mm": adjust,
        "legacy_waist_y_mm": waist_y_legacy,
        "placement_mode": mode,
        "target_dorsal_arc_mm": target_arc,
        "warnings": warnings,
    }


def fit_window(inner_tip_y_mm: float) -> Tuple[float, float]:
    """Inclusive Y window in which the headlock lip can sit."""
    y_lo = MIN_REAR_TO_LIP_MM
    y_hi = float(inner_tip_y_mm) - MIN_LIP_TO_INNER_TIP_Y_MM
    if y_hi <= y_lo + MIN_CTRL_GAP_MM:
        raise HeadlockPlacementError(
            "Cage is too short for a headlock lip: inner tip at "
            f"{inner_tip_y_mm:.2f} mm leaves no room between the rear sleeve "
            f"({MIN_REAR_TO_LIP_MM:g} mm) and the front chamber "
            f"({MIN_LIP_TO_INNER_TIP_Y_MM:g} mm)."
        )
    return y_lo, y_hi


def assert_lip_fits(y_lip: float, inner_tip_y_mm: float, coverage_length_mm: float) -> None:
    """Reject a lip station that collides with the rear sleeve, band, or tip."""
    y_lo, y_hi = fit_window(inner_tip_y_mm)
    y_sleeve_end = y_lip - SLEEVE_TO_LIP_MM
    band_rear = y_lip - HEADLOCK_BAND_HALF_MM
    band_front = y_lip + HEADLOCK_BAND_HALF_MM
    problems = []
    if y_lip < y_lo:
        problems.append(
            f"lip Y {y_lip:.2f} mm is behind the minimum rear station {y_lo:.2f} mm"
        )
    if y_lip > y_hi:
        problems.append(
            f"lip Y {y_lip:.2f} mm is closer than {MIN_LIP_TO_INNER_TIP_Y_MM:g} mm "
            f"to the inner tip at {inner_tip_y_mm:.2f} mm"
        )
    if y_sleeve_end < MIN_SLEEVE_END_MM:
        problems.append(
            f"rear sleeve would end at {y_sleeve_end:.2f} mm, behind the "
            f"{MIN_SLEEVE_END_MM:g} mm minimum"
        )
    if band_rear < 4.0:
        problems.append(
            f"solid headlock band ({HEADLOCK_BAND_SPAN_MM:g} mm) would start at "
            f"{band_rear:.2f} mm and collide with the rear rim"
        )
    if band_front > inner_tip_y_mm - 4.0:
        problems.append(
            f"solid headlock band would end at {band_front:.2f} mm and collide "
            f"with the front tip / opening"
        )
    if y_lip >= coverage_length_mm:
        problems.append("lip is at or past the outer nose tip")
    if problems:
        raise HeadlockPlacementError(
            "Requested headlock position does not fit this cage. "
            + "; ".join(problems)
            + ". Shorten glans length, reduce a negative adjustment, or lengthen coverage. "
            "The generator does not silently clamp the lip."
        )


def find_y_for_dorsal_arc(
    target_arc_mm: float,
    inner_tip_y_mm: float,
    bend_deg: float,
    y_lo: float,
    y_hi: float,
) -> Tuple[float, float]:
    """Place the lip so the bent-axis arc back from the inner tip matches target."""
    y_lip = y_from_inner_tip_arc(inner_tip_y_mm, target_arc_mm, bend_deg)
    arc_lo = dorsal_arc_length_mm(y_lo, inner_tip_y_mm, bend_deg)
    arc_hi = dorsal_arc_length_mm(y_hi, inner_tip_y_mm, bend_deg)
    if target_arc_mm > arc_lo + ARC_MATCH_TOL_MM or y_lip < y_lo - 1e-6:
        raise HeadlockPlacementError(
            "Glans length / headlock adjustment does not fit: requested dorsal arc "
            f"from the inner tip is {target_arc_mm:.2f} mm, but the rearmost legal "
            f"lip station only leaves {arc_lo:.2f} mm of dorsal chamber. "
            "Shorten glans length or use a less-negative headlock adjustment. "
            "The generator does not silently clamp the lip."
        )
    if target_arc_mm < arc_hi - ARC_MATCH_TOL_MM or y_lip > y_hi + 1e-6:
        raise HeadlockPlacementError(
            "Glans length / headlock adjustment does not fit: requested dorsal arc "
            f"from the inner tip is {target_arc_mm:.2f} mm, but the foremost legal "
            f"lip station still leaves {arc_hi:.2f} mm of dorsal chamber. "
            "Increase glans length or use a less-positive headlock adjustment. "
            "The generator does not silently clamp the lip."
        )
    measured = dorsal_arc_length_mm(y_lip, inner_tip_y_mm, bend_deg)
    return float(y_lip), float(measured)


def glans_peak_y(y_lip: float, inner_tip_y_mm: float) -> float:
    """Place the glans peak inside the chamber in front of the lip."""
    chamber = float(inner_tip_y_mm) - float(y_lip)
    peak = float(y_lip) + 0.52 * chamber
    peak = min(peak, float(inner_tip_y_mm) - 6.0)
    if peak <= float(y_lip) + 3.0:
        raise HeadlockPlacementError(
            "Glans chamber is too short to place a peak in front of the headlock lip "
            f"(lip Y {y_lip:.2f} mm, inner tip {inner_tip_y_mm:.2f} mm)."
        )
    return float(peak)


def placement_report(
    parsed: Dict[str, Any],
    y_lip: float,
    y_glans_peak: float,
    dorsal_arc_mm: float,
    extra_warnings: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """JSON-serializable placement summary for reports, QA, and integrators."""
    inner_tip = float(parsed["inner_tip_y_mm"])
    warnings = list(parsed.get("warnings") or [])
    if extra_warnings:
        warnings.extend(extra_warnings)
    y_sleeve_end = float(y_lip) - SLEEVE_TO_LIP_MM
    return {
        "placement_mode": parsed["placement_mode"],
        "glans_length_mm": None
        if parsed["glans_length_mm"] is None
        else round(float(parsed["glans_length_mm"]), 3),
        "glans_length_defaulted": bool(parsed["glans_length_defaulted"]),
        "headlock_adjust_mm": round(float(parsed["headlock_adjust_mm"]), 3),
        "headlock_adjust_direction": (
            "positive moves the lip forward toward the tip; "
            "negative moves the lip backward toward the base"
        ),
        "target_dorsal_arc_mm": None
        if parsed["target_dorsal_arc_mm"] is None
        else round(float(parsed["target_dorsal_arc_mm"]), 3),
        "headlock_dorsal_arc_from_inner_tip_mm": round(float(dorsal_arc_mm), 3),
        "headlock_y_mm": round(float(y_lip), 3),
        "headlock_from_inner_tip_y_mm": round(inner_tip - float(y_lip), 3),
        "inner_tip_y_mm": round(inner_tip, 3),
        "coverage_length_mm": round(float(parsed["coverage_length_mm"]), 3),
        "inner_length_mm": round(float(parsed["inner_length_mm"]), 3),
        "downward_bend_deg": round(float(parsed["downward_bend_deg"]), 3),
        "y_glans_peak_mm": round(float(y_glans_peak), 3),
        "y_sleeve_end_mm": round(y_sleeve_end, 3),
        "headlock_band_span_mm": HEADLOCK_BAND_SPAN_MM,
        "headlock_band_y_min_mm": round(float(y_lip) - HEADLOCK_BAND_HALF_MM, 3),
        "headlock_band_y_max_mm": round(float(y_lip) + HEADLOCK_BAND_HALF_MM, 3),
        "legacy_waist_y_mm": parsed["legacy_waist_y_mm"],
        "warnings": warnings,
        "measure_from": (
            "inside of the cage front tip, backward along the downward bend"
        ),
    }


def format_placement_summary(report: Dict[str, Any]) -> str:
    lines = [
        "Headlock placement",
        f"  mode:              {report['placement_mode']}",
        f"  glans length:      {report['glans_length_mm']} mm"
        + (" (defaulted)" if report.get("glans_length_defaulted") else ""),
        f"  adjustment:        {report['headlock_adjust_mm']} mm "
        "(+ toward tip, - toward base)",
        f"  lip Y from rear:   {report['headlock_y_mm']} mm",
        f"  dorsal arc to tip: {report['headlock_dorsal_arc_from_inner_tip_mm']} mm",
        f"  Y gap to inner tip:{report['headlock_from_inner_tip_y_mm']} mm",
        f"  inner tip Y:       {report['inner_tip_y_mm']} mm",
        f"  solid band Y:      {report['headlock_band_y_min_mm']} .. "
        f"{report['headlock_band_y_max_mm']} mm",
        f"  coverage length:   {report['coverage_length_mm']} mm (unchanged by these controls)",
    ]
    for warning in report.get("warnings") or []:
        lines.append(f"  warning: {warning}")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Print headlock placement for a generate.py spec without building a mesh. "
            "Uses the same geometry as STL/3MF export."
        )
    )
    parser.add_argument("--spec", required=True, help="Path to JSON specification file.")
    args = parser.parse_args(argv)

    from body import resolve_headlock_placement

    with open(args.spec, "r", encoding="utf-8") as fh:
        spec = json.load(fh)
    try:
        report = resolve_headlock_placement(spec["anatomy"], spec["shell"])
    except HeadlockPlacementError as exc:
        print(f"Headlock placement error: {exc}", file=sys.stderr)
        return 2
    print(format_placement_summary(report))
    print()
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
