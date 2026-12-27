# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Parametric piercing hardware, smooth conforming entry boss, gradient-gated C2 outer swell,
and SDF-filleted hole subtraction (v5.13 ops13 architecture generalized to arbitrary axes).

Supported piercing types:
  - frenum        (PROVEN / battle-tested v5.13 lateral bolt architecture)
  - ampallang     (newly parameterized: horizontal through-glans lateral bolt)
  - apadravya     (newly parameterized: vertical through-glans pin)
  - pa / prince_albert (newly parameterized: ventral-to-meatus single-wall pin)
  - reverse_pa    (newly parameterized: dorsal-to-meatus single-wall pin)
  - none          (ring-only / no piercing, optional dorsal ring-bar pad)
"""
import numpy as np
from sdf_ops import (
    smoothstep,
    smin,
    uround,
    iround,
    sd_half_rounded_cyl,
    apply_outer_swell,
)


PROVEN_TYPES = {"frenum"}
NEW_TYPES = {"ampallang", "apadravya", "pa", "prince_albert", "reverse_pa", "none"}


def _ortho_basis(axis_dir):
    a = np.asarray(axis_dir, dtype=np.float64)
    a /= np.linalg.norm(a) + 1e-12
    # For lateral axes (along X), prefer e1=+Y (cage length) and e2=+Z (up)
    if abs(a[0]) > 0.7:
        e1 = np.array([0.0, 1.0, 0.0])
        e1 = e1 - np.dot(e1, a) * a
        e1 /= np.linalg.norm(e1) + 1e-12
        e2 = np.cross(a, e1)
    else:
        ref = np.array([0.0, 1.0, 0.0]) if abs(a[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
        e1 = np.cross(a, ref)
        e1 /= np.linalg.norm(e1) + 1e-12
        e2 = np.cross(a, e1)
    return a, e1, e2


def _resolve_piercing_axis(spec, body):
    """Return (ptype, origin, axis_dir, has_far_wall) in cage coordinates."""
    p = spec.get("piercing", {})
    ptype = str(p.get("type", "frenum")).lower().strip()
    info = body.profile_info
    L = info["coverage_length_mm"]

    if "y_mm" in p and p["y_mm"] is not None:
        sy = float(p["y_mm"])
    elif "dist_from_tip_mm" in p and p["dist_from_tip_mm"] is not None:
        sy = L - float(p["dist_from_tip_mm"])
    elif "dist_from_base_mm" in p and p["dist_from_base_mm"] is not None:
        sy = float(p["dist_from_base_mm"])
    else:
        if ptype == "frenum":
            sy = info["y_waist"] - 3.0
        elif ptype in ("ampallang", "apadravya"):
            sy = L - 14.0
        elif ptype in ("pa", "prince_albert", "reverse_pa"):
            sy = L - 12.0
        else:
            sy = info["y_waist"]

    z_glans_mid = 0.5 * (info["z_top_glans"] + info["z_bot_glans"])
    if "z_mm" in p and p["z_mm"] is not None:
        sz = float(p["z_mm"])
    elif "z_from_floor_mm" in p and p["z_from_floor_mm"] is not None:
        sz = info["z_bot_waist"] + float(p["z_from_floor_mm"])
    else:
        voff = float(p.get("vertical_offset_mm", 0.0))
        if ptype == "frenum":
            sz = info["z_bot_waist"] + 6.0 + voff
        else:
            sz = z_glans_mid + voff

    sx = float(p.get("horizontal_offset_mm", 0.0))
    origin = np.array([sx, sy, sz], dtype=np.float64)

    if "axis_vector" in p and p["axis_vector"] is not None:
        axis_dir = np.asarray(p["axis_vector"], dtype=np.float64)
    elif ptype in ("frenum", "ampallang"):
        side = str(p.get("entry_side", "left")).lower()
        axis_dir = np.array([1.0 if side != "right" else -1.0, 0.0, 0.0], dtype=np.float64)
    elif ptype == "apadravya":
        side = str(p.get("entry_side", "dorsal")).lower()
        axis_dir = np.array([0.0, 0.0, -1.0 if side != "ventral" else 1.0], dtype=np.float64)
    elif ptype in ("pa", "prince_albert"):
        tilt = float(p.get("forward_tilt_deg", 12.0))
        axis_dir = np.array([0.0, np.sin(np.deg2rad(tilt)), np.cos(np.deg2rad(tilt))], dtype=np.float64)
    elif ptype == "reverse_pa":
        tilt = float(p.get("forward_tilt_deg", 12.0))
        axis_dir = np.array([0.0, np.sin(np.deg2rad(tilt)), -np.cos(np.deg2rad(tilt))], dtype=np.float64)
    else:
        axis_dir = np.array([1.0, 0.0, 0.0], dtype=np.float64)

    axis_dir /= np.linalg.norm(axis_dir) + 1e-12
    has_far_wall = ptype in ("frenum", "ampallang", "apadravya") or bool(p.get("has_far_wall", False))
    return ptype, origin, axis_dir, has_far_wall


def apply_piercing(body, spec):
    """Apply conforming entry boss, far-wall smooth outer swell, and SDF-filleted holes."""
    p = spec.get("piercing", {})
    shell_cfg = spec.get("shell", {})
    ptype, origin, axis_dir, has_far_wall = _resolve_piercing_axis(spec, body)

    if ptype == "none":
        shell_sdf = body.shell_sdf.copy()
        ring_pad = spec.get("ring", {}).get("mounting_pad", {})
        pad_info = {}
        if ring_pad.get("enabled", False):
            shell_sdf, pad_info = _apply_ring_pad(body, shell_sdf, ring_pad)
        return shell_sdf, shell_sdf.copy(), {
            "type": "none",
            "status": "newly_parameterized",
            "has_far_wall": False,
            "ring_pad": pad_info,
        }

    hw = p.get("hardware", {})
    major_d = float(hw.get("major_diameter_mm", 4.0))
    pitch = float(hw.get("pitch_mm", 0.7 if major_d >= 3.8 else 0.5))
    tap_d = float(hw.get("tap_drill_mm", round(major_d - pitch, 2)))
    cb_d = float(hw.get("counterbore_diameter_mm", major_d + 2.0))
    cb_depth = float(hw.get("counterbore_depth_mm", 2.1))
    far_d = float(hw.get("far_hole_diameter_mm", major_d))
    screw_len = float(hw.get("length_mm", 26.0))
    tip_clear = float(hw.get("tip_clearance_mm", 0.5))
    is_blind = bool(p.get("blind_far_hole", True)) if has_far_wall else False

    hole_fillet_r = float(shell_cfg.get("hole_fillet_radius_mm", 0.8))
    cb_fillet_r = float(shell_cfg.get("counterbore_fillet_radius_mm", 0.4))
    blind_bottom_r = float(shell_cfg.get("blind_bottom_fillet_mm", 0.8))
    boss_ramp_deg = float(shell_cfg.get("boss_ramp_deg", 22.0))
    target_min_skin = float(shell_cfg.get("target_min_skin_mm", 1.2))
    target_thread_mm = float(shell_cfg.get("target_thread_engagement_mm", max(major_d + 0.5, 4.5)))

    a, e1, e2 = _ortho_basis(axis_dir)

    outer_hits = body.find_surface_along_ray(body.outer_sdf, origin, a, -45.0, 45.0)
    cav_hits = body.find_surface_along_ray(body.cavity_sdf, origin, a, -45.0, 45.0)
    if len(outer_hits) < 2 or len(cav_hits) < 2:
        raise ValueError(
            f"Piercing axis at {origin.round(2).tolist()} dir {a.round(3).tolist()} "
            f"does not intersect cage walls cleanly (outer_hits={outer_hits}, cav_hits={cav_hits})."
        )

    u_entry_out = outer_hits[0]
    u_entry_in = cav_hits[0]
    u_far_in = cav_hits[-1]
    u_far_out = outer_hits[-1]
    natural_entry_wall = u_entry_in - u_entry_out

    # Extra thickness needed on entry side so counterbore + full threads fit (accounting for 2 fillets)
    needed_entry_thickness = cb_depth + target_thread_mm + 0.8
    boss_extra = max(0.0, needed_entry_thickness - natural_entry_wall)
    boss_extra = float(p.get("boss_extra_mm", boss_extra))

    xs, ys, zs = body.xs, body.ys, body.zs
    shell_sdf = body.shell_sdf.copy()

    # Step 1: Conforming smooth-ramped entry boss via gradient-gated normal offset on outer wall!
    # Because it offsets the existing outer surface along -a, it NEVER creates a hanging fin below the floor.
    if boss_extra > 0.05:
        boss_flat_r = 0.5 * cb_d + float(p.get("boss_margin_mm", 2.0))
        ramp_len = max(boss_extra / np.tan(np.deg2rad(max(boss_ramp_deg, 12.0))), 6.0)
        boss_total_r = boss_flat_r + ramp_len

        X3, Y3, Z3 = np.meshgrid(xs, ys, zs, indexing="ij")
        dP_x = X3 - origin[0]
        dP_y = Y3 - origin[1]
        dP_z = Z3 - origin[2]
        u = dP_x * a[0] + dP_y * a[1] + dP_z * a[2]
        rx = dP_x - u * a[0]
        ry = dP_y - u * a[1]
        rz = dP_z - u * a[2]
        r_perp = np.sqrt(rx * rx + ry * ry + rz * rz)

        # Flat-topped C2 bell profile: full height for r_perp <= boss_flat_r, smooth ramp to 0 at boss_total_r
        t_ramp = np.clip((r_perp - boss_flat_r) / max(ramp_len, 1e-3), 0.0, 1.0)
        profile = (1.0 - t_ramp * t_ramp * (3.0 - 2.0 * t_ramp))
        # Restrict strictly to the entry side (u < u_entry_in) and outward-facing outer surface
        u_gate = smoothstep((u_entry_in - 0.3 - u) / 1.5)
        gx, gy, gz = np.gradient(shell_sdf.astype(np.float64), body.h)
        gn = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-9
        # Entry outer wall normal points along -a
        dot_entry = -(gx * a[0] + gy * a[1] + gz * a[2]) / gn
        g_out = smoothstep((dot_entry + 0.20) / 0.55)

        shell_sdf = (shell_sdf - boss_extra * profile * u_gate * g_out).astype(np.float32)

        # Re-probe exact entry outer face after boss offset
        new_hits = body.find_surface_along_ray(shell_sdf, origin, a, u_entry_out - boss_extra - 5.0, u_entry_in)
        u_boss_out = new_hits[0] if new_hits else (u_entry_out - boss_extra)
    else:
        X3, Y3, Z3 = np.meshgrid(xs, ys, zs, indexing="ij")
        dP_x = X3 - origin[0]
        dP_y = Y3 - origin[1]
        dP_z = Z3 - origin[2]
        u = dP_x * a[0] + dP_y * a[1] + dP_z * a[2]
        rx = dP_x - u * a[0]
        ry = dP_y - u * a[1]
        rz = dP_z - u * a[2]
        r_perp = np.sqrt(rx * rx + ry * ry + rz * rz)
        u_boss_out = u_entry_out

    pre_hole_sdf = shell_sdf.copy()
    u_cb_floor = u_boss_out + cb_depth

    # Step 2: Far-wall blind depth & rim-checked gradient-gated C2 smooth outer swell
    u_blind_end = None
    swell_info = {"applied": False, "peak_mm": 0.0, "radius_mm": 0.0}
    if has_far_wall and is_blind:
        if "blind_end_u_mm" in p and p["blind_end_u_mm"] is not None:
            u_blind_end = float(p["blind_end_u_mm"])
        else:
            u_blind_end = u_cb_floor + screw_len + tip_clear

        if u_blind_end < u_far_in + 1.2:
            u_blind_end = u_far_in + 1.5

        # Sample 16 points around the blind-hole bottom rim (r = far_r - 0.3, u = u_blind_end - 0.3)
        # to find the WORST-CASE (thinnest) outer skin anywhere around the curved far wall!
        far_r = 0.5 * far_d
        angles = np.linspace(0.0, 2.0 * np.pi, 16, endpoint=False)
        rim_pts = [origin + u_blind_end * a]
        for th in angles:
            rim_pts.append(
                origin
                + (u_blind_end - 0.35 * blind_bottom_r) * a
                + (far_r - 0.2) * (np.cos(th) * e1 + np.sin(th) * e2)
            )
        rim_pts = np.asarray(rim_pts)
        # In the pre-hole shell SDF, negative value = distance to nearest surface (outer skin thickness!)
        rim_sdf = body.eval_field(shell_sdf, rim_pts)
        # Positive skin = -rim_sdf (if rim_sdf < 0, inside solid; if > 0, already poking out!)
        worst_idx = int(np.argmin(-rim_sdf))
        worst_skin = float(-rim_sdf[worst_idx])
        worst_pt = rim_pts[worst_idx]

        if worst_skin < target_min_skin:
            needed = (target_min_skin - worst_skin) + 0.25
            swell_peak = float(p.get("swell_peak_mm", min(max(needed, 0.8), 3.0)))
            swell_radius = float(p.get("swell_radius_mm", max(10.0, far_d * 2.5)))
            # Center swell between on-axis far outer point and the worst-case thin rim spot
            axis_far_pt = origin + u_far_out * a
            swell_center = 0.45 * axis_far_pt + 0.55 * worst_pt
            # Outward direction biased slightly toward the curved thin rim normal
            rim_dir = worst_pt - (origin + u_far_in * a)
            rim_dir /= np.linalg.norm(rim_dir) + 1e-12
            out_dir = 0.65 * a + 0.35 * rim_dir
            out_dir /= np.linalg.norm(out_dir) + 1e-12

            shell_sdf = apply_outer_swell(
                shell_sdf, xs, ys, zs,
                center=swell_center,
                radius=swell_radius,
                peak=swell_peak,
                outward_dir=out_dir,
                gsel=0.15,
            )
            # Verify skin after first swell; if still slightly below target, add a gentle second pass
            rim_sdf_after = body.eval_field(shell_sdf, rim_pts)
            worst_after = float(np.min(-rim_sdf_after))
            if worst_after < target_min_skin:
                extra = (target_min_skin - worst_after) + 0.15
                shell_sdf = apply_outer_swell(
                    shell_sdf, xs, ys, zs,
                    center=worst_pt,
                    radius=swell_radius * 1.1,
                    peak=min(extra, 1.5),
                    outward_dir=out_dir,
                    gsel=0.10,
                )
                swell_peak += min(extra, 1.5)

            swell_info = {
                "applied": True,
                "peak_mm": round(swell_peak, 3),
                "radius_mm": round(swell_radius, 2),
                "center": swell_center.round(2).tolist(),
                "worst_rim_skin_before_swell_mm": round(worst_skin, 3),
            }

    # Step 3: Build unified hole SDF and subtract with iround (material removal only, smooth fillets!)
    cb_r = 0.5 * cb_d
    tap_r = 0.5 * tap_d
    far_r = 0.5 * far_d

    cb_sdf = np.maximum(r_perp - cb_r, u - u_cb_floor)
    u_mid_cav = 0.5 * (u_entry_in + u_far_in)
    tap_sdf = np.maximum(r_perp - tap_r, u - u_mid_cav)
    entry_hole = uround(cb_sdf, tap_sdf, cb_fillet_r)

    if has_far_wall:
        if is_blind:
            far_hole = sd_half_rounded_cyl(u, r_perp, u_mid_cav, u_blind_end, far_r, r_bottom=blind_bottom_r)
        else:
            far_hole = np.maximum(r_perp - far_r, u_mid_cav - u)
        hole_sdf = np.minimum(entry_hole, far_hole)
    else:
        hole_sdf = entry_hole

    shell_sdf = iround(shell_sdf.astype(np.float64), -hole_sdf, hole_fillet_r).astype(np.float32)

    shell_sdf[0, :, :] = np.maximum(shell_sdf[0, :, :], 1.0)
    shell_sdf[-1, :, :] = np.maximum(shell_sdf[-1, :, :], 1.0)
    shell_sdf[:, 0, :] = np.maximum(shell_sdf[:, 0, :], 1.0)
    shell_sdf[:, -1, :] = np.maximum(shell_sdf[:, -1, :], 1.0)
    shell_sdf[:, :, 0] = np.maximum(shell_sdf[:, :, 0], 1.0)
    shell_sdf[:, :, -1] = np.maximum(shell_sdf[:, :, -1], 1.0)

    usable_len = (u_blind_end - u_cb_floor) if (u_blind_end is not None) else None
    recommended_screw = round(usable_len - tip_clear, 1) if usable_len is not None else screw_len

    p_info = {
        "type": ptype,
        "status": "proven" if ptype in PROVEN_TYPES else "newly_parameterized",
        "origin": origin.round(3).tolist(),
        "axis_dir": a.round(4).tolist(),
        "has_far_wall": has_far_wall,
        "blind_far_hole": is_blind,
        "u_boss_outer": round(float(u_boss_out), 3),
        "u_entry_outer_original": round(float(u_entry_out), 3),
        "u_entry_inner": round(float(u_entry_in), 3),
        "u_cb_floor": round(float(u_cb_floor), 3),
        "u_far_inner": round(float(u_far_in), 3),
        "u_far_outer_original": round(float(u_far_out), 3),
        "u_blind_end": round(float(u_blind_end), 3) if u_blind_end is not None else None,
        "boss_extra_mm": round(float(boss_extra), 3),
        "usable_underhead_length_mm": round(float(usable_len), 3) if usable_len is not None else None,
        "recommended_screw_length_mm": recommended_screw,
        "hardware": {
            "major_diameter_mm": major_d,
            "pitch_mm": pitch,
            "tap_drill_mm": tap_d,
            "counterbore_diameter_mm": cb_d,
            "counterbore_depth_mm": cb_depth,
            "far_hole_diameter_mm": far_d if has_far_wall else None,
            "length_mm": screw_len,
            "tip_clearance_mm": tip_clear,
        },
        "fillets": {
            "hole_fillet_radius_mm": hole_fillet_r,
            "counterbore_fillet_radius_mm": cb_fillet_r,
            "blind_bottom_fillet_mm": blind_bottom_r if is_blind else None,
        },
        "swell": swell_info,
    }
    return shell_sdf, pre_hole_sdf, p_info


def _apply_ring_pad(body, shell_sdf, cfg):
    """Optional dorsal rear mounting pad with 2 pilot holes for ring-only cages."""
    xs, ys, zs = body.xs, body.ys, body.zs
    X3, Y3, Z3 = np.meshgrid(xs, ys, zs, indexing="ij")
    y0 = float(cfg.get("y_start_mm", 6.0))
    y1 = float(cfg.get("y_end_mm", 22.0))
    w = float(cfg.get("width_mm", 14.0))
    z_top = body.profile_info["z_top_rear"] + float(cfg.get("extra_height_mm", 4.0))
    pilot_d = float(cfg.get("pilot_drill_mm", 3.3))

    pad = np.maximum.reduce([
        np.abs(X3) - 0.5 * w,
        np.abs(Y3 - 0.5 * (y0 + y1)) - 0.5 * (y1 - y0),
        Z3 - z_top,
        (body.profile_info["z_top_rear"] - 2.0) - Z3,
    ])
    pad_clean = np.maximum(pad, -body.cavity_sdf.astype(np.float64))
    out = smin(shell_sdf.astype(np.float64), pad_clean, k=2.0)

    h1 = np.sqrt(X3 * X3 + (Y3 - (y0 + 4.0)) ** 2) - 0.5 * pilot_d
    h2 = np.sqrt(X3 * X3 + (Y3 - (y1 - 4.0)) ** 2) - 0.5 * pilot_d
    holes = np.maximum(np.minimum(h1, h2), (body.profile_info["z_top_rear"] - 1.0) - Z3)
    out = iround(out, -holes, 0.5).astype(np.float32)
    return out, {"y_range": [y0, y1], "width_mm": w, "pilot_drill_mm": pilot_d}
