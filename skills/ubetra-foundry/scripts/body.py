# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""100% analytic parametric SDF generator for the chastity cage body.

No baked meshes or external SDF caches are used. All dimensions are driven by
the input specification JSON (anatomy + shell + openings).

Coordinate frame:
  +Y : cage axis from rear opening (y = 0) to nose tip (y = coverage_length)
  +Z : dorsal (up), -Z : ventral (down)
   X : lateral (-X = left / default entry side, +X = right / far side)
"""
from dataclasses import dataclass
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import map_coordinates
from sdf_ops import (
    smoothstep,
    smax,
    iround,
    sd_two_half_ellipse_2d,
    sd_rounded_box_2d,
    sd_vesica_2d,
)
from headlock import (
    HeadlockPlacementError,
    MIN_CTRL_GAP_MM,
    SLEEVE_TO_LIP_MM,
    assert_lip_fits,
    dorsal_arc_length_mm,
    find_y_for_dorsal_arc,
    fit_window,
    glans_peak_y,
    parse_headlock_inputs,
    placement_report,
)


@dataclass
class BodyResult:
    xs: np.ndarray
    ys: np.ndarray
    zs: np.ndarray
    h: float
    outer_sdf: np.ndarray
    cavity_sdf: np.ndarray
    shell_sdf: np.ndarray
    profile_info: dict

    def eval_field(self, field, pts):
        """Trilinear interpolation of a 3D SDF grid at arbitrary (N, 3) points."""
        pts = np.asarray(pts, dtype=np.float64)
        single = pts.ndim == 1
        if single:
            pts = pts[None, :]
        coords = np.vstack([
            (pts[:, 0] - self.xs[0]) / self.h,
            (pts[:, 1] - self.ys[0]) / self.h,
            (pts[:, 2] - self.zs[0]) / self.h,
        ])
        vals = map_coordinates(field, coords, order=1, mode="nearest")
        return float(vals[0]) if single else vals

    def find_surface_along_ray(self, field, origin, direction, t_min, t_max, steps=500):
        """Find all zero crossings of field along ray origin + t * direction."""
        d = np.asarray(direction, dtype=np.float64)
        d /= np.linalg.norm(d) + 1e-12
        ts = np.linspace(t_min, t_max, steps)
        pts = np.asarray(origin, dtype=np.float64)[None, :] + ts[:, None] * d[None, :]
        vals = self.eval_field(field, pts)
        hits = []
        for i in range(len(ts) - 1):
            v0, v1 = vals[i], vals[i + 1]
            if (v0 <= 0.0 < v1) or (v0 >= 0.0 > v1):
                frac = abs(v0) / (abs(v0) + abs(v1) + 1e-12)
                hits.append(float(ts[i] + frac * (ts[i + 1] - ts[i])))
        return hits


def _legacy_glans_peak_y(L_in, glans_len):
    """Previous peak station, used only for legacy waist_y_mm specs."""
    glans_len = 24.0 if glans_len is None else float(glans_len)
    return max(L_in - 0.60 * glans_len, L_in * 0.62)


def _profiles_at_lip(anat, shell, y_waist, y_glans_peak):
    """Build C1/C2 loft curves with the headlock lip and glans peak held fixed."""
    L = float(anat["coverage_length_mm"])
    wall = float(shell["wall_thickness_mm"])
    L_in = L - wall

    shaft_w = float(anat["shaft_width_in_mm"])
    shaft_h = float(anat["shaft_height_in_mm"])
    glans_w = float(anat["glans_width_in_mm"])
    glans_h = float(anat["glans_height_in_mm"])

    waist_w = float(anat.get("waist_width_in_mm", min(shaft_w * 0.72, glans_w * 0.65)))
    waist_h = float(anat.get("waist_height_in_mm", min(shaft_h * 0.90, shaft_h - 2.0)))

    y_sleeve_end = float(y_waist) - SLEEVE_TO_LIP_MM
    bend_deg = float(anat.get("downward_bend_deg", 3.0))
    bend_slope = np.tan(np.deg2rad(bend_deg))

    z_bot_rear = -0.63 * shaft_h
    z_top_rear = z_bot_rear + shaft_h

    z_bot_waist = z_bot_rear - bend_slope * y_waist - 1.0
    z_top_waist = z_bot_waist + waist_h

    z_bot_glans = z_bot_rear - bend_slope * y_glans_peak - 1.4
    z_top_glans = z_bot_glans + glans_h

    # Gentle nose taper (keep cross-section broad; the 3D dome cap closes the tip smoothly!)
    z_tip_mid = z_bot_glans + 0.42 * glans_h - 1.0

    y_pre = -8.0
    y_mid_sleeve = 0.5 * y_sleeve_end
    y_corona_rise = y_waist + 0.48 * (y_glans_peak - y_waist)
    y_glans_fwd = y_glans_peak + 0.55 * (L_in - y_glans_peak)

    ys_ctrl = np.array([
        y_pre, 0.0, y_mid_sleeve, y_sleeve_end,
        y_waist, y_corona_rise, y_glans_peak,
        y_glans_fwd, L_in + 4.0
    ], dtype=np.float64)

    hw_ctrl = np.array([
        0.5 * shaft_w, 0.5 * shaft_w, 0.5 * (shaft_w + 0.6), 0.5 * (shaft_w + 0.4),
        0.5 * waist_w, 0.5 * (0.45 * waist_w + 0.55 * glans_w), 0.5 * glans_w,
        0.5 * glans_w * 0.88, 0.5 * glans_w * 0.72
    ], dtype=np.float64)

    ztop_ctrl = np.array([
        z_top_rear, z_top_rear, z_top_rear, z_top_rear - 0.5,
        z_top_waist, 0.35 * z_top_waist + 0.65 * z_top_glans, z_top_glans,
        z_top_glans - 0.25 * (z_top_glans - z_tip_mid),
        z_tip_mid + 0.32 * glans_h
    ], dtype=np.float64)

    zbot_ctrl = np.array([
        z_bot_rear, z_bot_rear, z_bot_rear - 0.2, z_bot_rear - 0.5,
        z_bot_waist, 0.5 * (z_bot_waist + z_bot_glans), z_bot_glans,
        z_bot_glans + 0.06 * (z_tip_mid - z_bot_glans),
        z_tip_mid - 0.32 * glans_h
    ], dtype=np.float64)

    for i in range(1, len(ys_ctrl)):
        if ys_ctrl[i] <= ys_ctrl[i - 1] + MIN_CTRL_GAP_MM:
            raise HeadlockPlacementError(
                "Headlock / glans control stations overlap along the cage axis "
                f"({ys_ctrl[i - 1]:.2f} mm then {ys_ctrl[i]:.2f} mm). "
                "The generator does not silently slide those stations forward."
            )

    f_hw = PchipInterpolator(ys_ctrl, hw_ctrl, extrapolate=True)
    f_ztop = PchipInterpolator(ys_ctrl, ztop_ctrl, extrapolate=True)
    f_zbot = PchipInterpolator(ys_ctrl, zbot_ctrl, extrapolate=True)

    stations = {
        "coverage_length_mm": L,
        "inner_length_mm": L_in,
        "y_sleeve_end": float(y_sleeve_end),
        "y_waist": float(y_waist),
        "y_glans_peak": float(y_glans_peak),
        "z_bot_rear": float(z_bot_rear),
        "z_top_rear": float(z_top_rear),
        "z_bot_waist": float(z_bot_waist),
        "z_top_waist": float(z_top_waist),
        "z_bot_glans": float(z_bot_glans),
        "z_top_glans": float(z_top_glans),
        "z_tip": float(z_tip_mid),
        "ys_ctrl": ys_ctrl,
    }
    return f_hw, f_ztop, f_zbot, L_in, stations


def resolve_headlock_placement(anat, shell):
    """Resolve the headlock lip from glans length / adjustment, or legacy waist_y_mm.

    Same geometry is used for draft, final, STL, 3MF, QA, and renders.
    """
    parsed = parse_headlock_inputs(anat, shell)
    L_in = float(parsed["inner_tip_y_mm"])
    coverage = float(parsed["coverage_length_mm"])
    bend_deg = float(parsed["downward_bend_deg"])

    if parsed["placement_mode"] == "legacy_waist_y":
        y_waist = float(parsed["legacy_waist_y_mm"])
        glans_for_peak = parsed["glans_length_mm"]
        if glans_for_peak is None:
            glans_for_peak = anat.get("glans_length_mm")
        y_glans_peak = _legacy_glans_peak_y(L_in, glans_for_peak)
        if y_glans_peak <= y_waist + 3.0:
            y_glans_peak = glans_peak_y(y_waist, L_in)
        assert_lip_fits(y_waist, L_in, coverage)
        dorsal_arc = dorsal_arc_length_mm(y_waist, L_in, bend_deg)
        parsed["glans_length_mm"] = dorsal_arc
        parsed["target_dorsal_arc_mm"] = dorsal_arc
    else:
        y_lo, y_hi = fit_window(L_in)
        y_waist, dorsal_arc = find_y_for_dorsal_arc(
            float(parsed["target_dorsal_arc_mm"]),
            L_in,
            bend_deg,
            y_lo,
            y_hi,
        )
        y_glans_peak = glans_peak_y(y_waist, L_in)
        assert_lip_fits(y_waist, L_in, coverage)

    # Rebuild once so overlapping control stations still raise before meshing.
    _profiles_at_lip(anat, shell, y_waist, y_glans_peak)
    return placement_report(parsed, y_waist, y_glans_peak, dorsal_arc)


def _build_longitudinal_profiles(anat, shell):
    """Build smooth C1/C2 longitudinal cross-section curves for the inner cavity."""
    placement = resolve_headlock_placement(anat, shell)
    y_waist = float(placement["headlock_y_mm"])
    y_glans_peak = float(placement["y_glans_peak_mm"])
    f_hw, f_ztop, f_zbot, L_in, stations = _profiles_at_lip(
        anat, shell, y_waist, y_glans_peak
    )

    info = {
        "coverage_length_mm": stations["coverage_length_mm"],
        "inner_length_mm": round(float(L_in), 2),
        "y_sleeve_end": round(float(stations["y_sleeve_end"]), 2),
        "y_waist": round(float(y_waist), 2),
        "y_glans_peak": round(float(y_glans_peak), 2),
        "z_bot_rear": round(float(stations["z_bot_rear"]), 2),
        "z_top_rear": round(float(stations["z_top_rear"]), 2),
        "z_bot_waist": round(float(stations["z_bot_waist"]), 2),
        "z_top_waist": round(float(stations["z_top_waist"]), 2),
        "z_bot_glans": round(float(stations["z_bot_glans"]), 2),
        "z_top_glans": round(float(stations["z_top_glans"]), 2),
        "z_tip": round(float(stations["z_tip"]), 2),
        "headlock": placement,
    }
    return f_hw, f_ztop, f_zbot, L_in, info


def build_body(spec, h=0.25):
    """Evaluate the full 3D analytic cage body SDF (shell with front opening,
    rear rolled rim, optional ventral trough, and optional ventral cat-eye).
    Piercing bosses, swells, and holes are applied afterwards in piercing.py.
    """
    anat = spec["anatomy"]
    shell = spec["shell"]
    wall = float(shell["wall_thickness_mm"])
    se_n = float(shell.get("superellipse_n", 2.5))
    rim_t = float(shell.get("rear_rim_thickness_mm", max(wall + 1.2, 3.0)))
    rim_slant_deg = float(shell.get("rear_rim_slant_deg", 8.0))
    rim_roll_r = float(shell.get("rear_rim_roll_radius_mm", 0.5 * rim_t))

    f_hw, f_ztop, f_zbot, L_in, info = _build_longitudinal_profiles(anat, shell)
    L = float(anat["coverage_length_mm"])

    max_hw = max(float(anat["shaft_width_in_mm"]), float(anat["glans_width_in_mm"])) * 0.5 + wall + 9.0
    z_min_est = min(info["z_bot_rear"], info["z_bot_waist"], info["z_bot_glans"]) - wall - 10.0
    z_max_est = max(info["z_top_rear"], info["z_top_waist"], info["z_top_glans"]) + wall + 9.0
    y_min_est = -8.0
    y_max_est = L + 6.0

    xs = np.arange(-max_hw, max_hw + h, h, dtype=np.float64)
    ys = np.arange(y_min_est, y_max_est + h, h, dtype=np.float64)
    zs = np.arange(z_min_est, z_max_est + h, h, dtype=np.float64)
    NX, NY, NZ = len(xs), len(ys), len(zs)

    y_clamped = np.clip(ys, -4.0, L_in + 3.0)
    hw_y = np.maximum(f_hw(y_clamped), 2.0)
    ztop_y = f_ztop(y_clamped)
    zbot_y = f_zbot(y_clamped)
    zc_y = 0.5 * (ztop_y + zbot_y)
    btop_y = np.maximum(ztop_y - zc_y, 2.0)
    bbot_y = np.maximum(zc_y - zbot_y, 2.0)

    trough_cfg = shell.get("ventral_trough", {})
    trough_depth = float(trough_cfg.get("depth_mm", 2.0)) if trough_cfg.get("enabled", True) else 0.0
    trough_half_w = 0.5 * float(trough_cfg.get("width_mm", 14.0))

    X2, Z2 = np.meshgrid(xs, zs, indexing="ij")
    cavity = np.empty((NX, NY, NZ), dtype=np.float32)
    outer = np.empty((NX, NY, NZ), dtype=np.float32)

    # Smooth domed nose cap radius (closes the broad glans tube cleanly with zero tip nipple)
    glans_for_dome = info.get("headlock", {}).get("glans_length_mm")
    if glans_for_dome is None:
        glans_for_dome = float(anat.get("glans_length_mm", 24.0))
    dome_k = max(0.45 * float(glans_for_dome), 9.0)
    z_mid_rear = 0.5 * (info["z_top_rear"] + info["z_bot_rear"])
    slant_tan = np.tan(np.deg2rad(rim_slant_deg))

    if trough_depth > 1e-4:
        tr_x = np.where(
            np.abs(X2) < trough_half_w,
            0.5 * (1.0 + np.cos(np.pi * X2 / trough_half_w)),
            0.0,
        )
    else:
        tr_x = 0.0

    for j, y in enumerate(ys):
        a = hw_y[j]
        bt = btop_y[j]
        bb = bbot_y[j]
        zc = zc_y[j]

        trough_y_fade = 1.0 - smoothstep((y - (L_in - 14.0)) / 10.0)
        z_local = Z2 - zc
        if trough_depth > 1e-4 and trough_y_fade > 1e-4:
            ventral_w = smoothstep((-z_local) / max(0.35 * bb, 2.0))
            dz_trough = trough_depth * trough_y_fade * tr_x * ventral_w
            z_eff = z_local + dz_trough
        else:
            z_eff = z_local

        sd_2d = sd_two_half_ellipse_2d(X2, z_eff, a, bt, bb, n_top=2.15, n_bot=se_n)
        # Smooth intersection with front dome plane y = L_in using generous blend radius dome_k
        dy_tip = y - L_in
        sd_cav = smax(sd_2d, dy_tip, k=dome_k)

        d_rear = y - (-slant_tan * (Z2 - z_mid_rear))
        rim_extra = (rim_t - wall) * (1.0 - smoothstep((d_rear - 2.0) / 7.5)) * smoothstep((d_rear + 4.0) / 3.0)
        sd_out = sd_cav - wall - rim_extra

        cavity[:, j, :] = sd_cav.astype(np.float32)
        outer[:, j, :] = sd_out.astype(np.float32)

    X3, Y3, Z3 = np.meshgrid(xs, ys, zs, indexing="ij")
    d_rear_3d = Y3 - (-slant_tan * (Z3 - z_mid_rear))

    shell_sdf = np.maximum(outer, -cavity)
    roll_r = min(rim_roll_r, 0.48 * rim_t)
    shell_sdf = iround(shell_sdf.astype(np.float64), -d_rear_3d, roll_r).astype(np.float32)

    # ---- Front opening ----
    front_cfg = shell.get("front_opening", {})
    if front_cfg.get("enabled", True):
        fw = float(front_cfg.get("width_mm", 14.0))
        fh = float(front_cfg.get("height_mm", 18.0))
        style = str(front_cfg.get("style", "rounded_rect")).lower()
        rcor = float(front_cfg.get("corner_radius_mm", min(3.5, 0.35 * fw)))
        lip_r = float(front_cfg.get("edge_fillet_mm", min(0.85, 0.45 * wall)))
        lip_extra = float(front_cfg.get("lip_thickening_mm", 0.35))

        z_front_bot = float(f_zbot(L_in - 8.0)) - wall
        z_front_center = float(front_cfg.get("z_center_mm", z_front_bot + 0.52 * fh))
        y_front_start = float(front_cfg.get("y_start_mm", L_in - 12.0))

        if style == "cat_eye":
            cut_2d = sd_vesica_2d(Z3 - z_front_center, X3, 0.5 * fh, 0.5 * fw)
        elif style == "stadium":
            cut_2d = sd_rounded_box_2d(X3, Z3 - z_front_center, 0.5 * fw, 0.5 * fh, 0.5 * min(fw, fh))
        else:
            cut_2d = sd_rounded_box_2d(X3, Z3 - z_front_center, 0.5 * fw, 0.5 * fh, rcor)

        front_cut = np.maximum(cut_2d, y_front_start - Y3)

        # Apply subtle lip thickening ONLY tightly around the opening rim (never on the closed upper dome)
        if lip_extra > 1e-3:
            rim_band = np.exp(-((cut_2d) / 1.8) ** 2) * smoothstep((Y3 - (y_front_start - 1.5)) / 3.0)
            shell_sdf = (shell_sdf - lip_extra * rim_band).astype(np.float32)

        shell_sdf = iround(shell_sdf.astype(np.float64), -front_cut, lip_r).astype(np.float32)

    # ---- Optional ventral cat-eye / viewing & drainage window ----
    vw_cfg = shell.get("ventral_window", {})
    if vw_cfg.get("enabled", False):
        vw_w = float(vw_cfg.get("width_mm", 14.0))
        vw_h = float(vw_cfg.get("height_mm", 8.0))
        vw_y = float(vw_cfg.get("y_mm", info["y_waist"] - 4.0))
        vw_r = float(vw_cfg.get("edge_fillet_mm", min(0.65, 0.35 * wall)))
        vw_style = str(vw_cfg.get("style", "cat_eye")).lower()

        if vw_style == "stadium":
            vw_2d = sd_rounded_box_2d(X3, Y3 - vw_y, 0.5 * vw_w, 0.5 * vw_h, 0.5 * min(vw_w, vw_h))
        else:
            vw_2d = sd_vesica_2d(X3, Y3 - vw_y, 0.5 * vw_w, 0.5 * vw_h)

        z_cut_top = float(f_zbot(vw_y)) + 4.5
        vw_cut = np.maximum(vw_2d, Z3 - z_cut_top)
        shell_sdf = iround(shell_sdf.astype(np.float64), -vw_cut, vw_r).astype(np.float32)

    shell_sdf[0, :, :] = np.maximum(shell_sdf[0, :, :], 1.0)
    shell_sdf[-1, :, :] = np.maximum(shell_sdf[-1, :, :], 1.0)
    shell_sdf[:, 0, :] = np.maximum(shell_sdf[:, 0, :], 1.0)
    shell_sdf[:, -1, :] = np.maximum(shell_sdf[:, -1, :], 1.0)
    shell_sdf[:, :, 0] = np.maximum(shell_sdf[:, :, 0], 1.0)
    shell_sdf[:, :, -1] = np.maximum(shell_sdf[:, :, -1], 1.0)

    return BodyResult(
        xs=xs,
        ys=ys,
        zs=zs,
        h=h,
        outer_sdf=outer,
        cavity_sdf=cavity,
        shell_sdf=shell_sdf,
        profile_info=info,
    )
