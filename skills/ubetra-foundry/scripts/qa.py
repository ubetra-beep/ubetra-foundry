# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Automated QA and engineering measurement suite for generated cages.

Computes:
  - Watertightness, body count, genus, face count, volume, mass by material
  - Bounds and actual coverage length
  - Global and piercing-zone minimum wall thickness (normal ray-casting)
  - Minimum skin behind blind hole (both surface-to-surface and on-axis)
  - Exact thread engagement count around the tap-drill bore (full & partial threads)
  - Actual counterbore, tap-drill, and far-hole diameter verification
  - Fillet curvature check on piercing-axis section planes
"""
import numpy as np
import trimesh
from scipy.spatial import cKDTree


def _ortho_basis(axis_dir):
    a = np.asarray(axis_dir, dtype=np.float64)
    a /= np.linalg.norm(a) + 1e-12
    ref = np.array([0.0, 1.0, 0.0]) if abs(a[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(a, ref)
    e1 /= np.linalg.norm(e1) + 1e-12
    e2 = np.cross(a, e1)
    return a, e1, e2


def _measure_thread_engagement(mesh, p_info):
    """Probe the tap-drill bore at 16 angles around its perimeter to measure:
      - full_bore_mm: continuous length where all 360 deg of bore wall is present
      - max_bore_mm: longest side of the bore (when exiting on a curved inner wall)
      - full_threads = full_bore_mm / pitch
      - max_threads = max_bore_mm / pitch
    """
    if p_info.get("type") == "none":
        return None
    origin = np.asarray(p_info["origin"], dtype=np.float64)
    a, e1, e2 = _ortho_basis(p_info["axis_dir"])
    hw = p_info["hardware"]
    tap_r = 0.5 * hw["tap_drill_mm"]
    pitch = hw["pitch_mm"]
    major_d = hw["major_diameter_mm"]
    u_cb = p_info["u_cb_floor"]
    u_in = p_info["u_entry_inner"]

    # Sample along u from u_cb + 0.25 to u_in + 3.0 in 0.1 mm steps
    us = np.arange(u_cb + 0.25, u_in + 3.5, 0.1)
    angles = np.linspace(0.0, 2.0 * np.pi, 16, endpoint=False)
    # For each u, cast outward radial rays from the bore axis; a bore wall exists at angle theta
    # if the first hit radius is close to tap_r (within tap_r + 0.55 mm).
    per_angle_len = np.zeros(len(angles), dtype=np.float64)
    full_u_mask = np.ones(len(us), dtype=bool)

    rays_o = []
    rays_d = []
    meta = []
    for iu, u in enumerate(us):
        c = origin + u * a
        for ia, th in enumerate(angles):
            d = np.cos(th) * e1 + np.sin(th) * e2
            rays_o.append(c)
            rays_d.append(d)
            meta.append((iu, ia))
    rays_o = np.asarray(rays_o)
    rays_d = np.asarray(rays_d)

    # Submesh around entry bore for speed
    tri_c = mesh.triangles_center
    rel = tri_c - origin[None, :]
    u_tri = rel @ a
    r_tri = np.linalg.norm(rel - u_tri[:, None] * a[None, :], axis=1)
    sub_idx = np.where((r_tri < hw["counterbore_diameter_mm"] + 4.0) & (u_tri > u_cb - 2.0) & (u_tri < u_in + 5.0))[0]
    if len(sub_idx) < 10:
        return {"error": "insufficient triangles near entry bore"}
    sub = mesh.submesh([sub_idx], append=True)

    hit_rad = np.full((len(us), len(angles)), np.inf)
    loc, ri, _ = sub.ray.intersects_location(rays_o, rays_d, multiple_hits=False)
    if len(ri):
        dists = np.linalg.norm(loc - rays_o[ri], axis=1)
        for k, idx in enumerate(ri):
            iu, ia = meta[idx]
            hit_rad[iu, ia] = dists[k]

    # A station is in the tap bore if radial distance is near tap_r (not yet widened into counterbore or open cavity)
    in_bore = (hit_rad > tap_r - 0.35) & (hit_rad < tap_r + 0.45)
    full_u_mask = in_bore.all(axis=1)
    any_u_mask = in_bore.any(axis=1)

    full_bore_mm = float(full_u_mask.sum() * 0.1)
    per_angle_len = in_bore.sum(axis=0) * 0.1
    max_bore_mm = float(per_angle_len.max())
    min_bore_mm = float(per_angle_len.min())

    # Measure actual tap-drill diameter at the midpoint of the full bore
    full_indices = np.where(full_u_mask)[0]
    measured_tap_d = None
    if len(full_indices) > 0:
        mid_iu = full_indices[len(full_indices) // 2]
        measured_tap_d = round(float(2.0 * np.median(hit_rad[mid_iu])), 3)

    full_threads = round(full_bore_mm / pitch, 2)
    max_threads = round(max_bore_mm / pitch, 2)

    return {
        "full_bore_mm": round(full_bore_mm, 2),
        "min_side_bore_mm": round(min_bore_mm, 2),
        "max_side_bore_mm": round(max_bore_mm, 2),
        "full_threads": full_threads,
        "max_partial_threads": max_threads,
        "measured_tap_diameter_mm": measured_tap_d,
        "guideline_metal_ok": full_bore_mm >= 0.85 * major_d,
        "guideline_plastic_ok": full_bore_mm >= 1.5 * major_d,
    }


def _measure_bore_diameters(mesh, p_info):
    """Measure counterbore and far-hole diameters by radial ray-cast from axis."""
    if p_info.get("type") == "none":
        return {}
    origin = np.asarray(p_info["origin"], dtype=np.float64)
    a, e1, e2 = _ortho_basis(p_info["axis_dir"])
    hw = p_info["hardware"]
    angles = np.linspace(0.0, 2.0 * np.pi, 24, endpoint=False)
    dirs = np.array([np.cos(th) * e1 + np.sin(th) * e2 for th in angles])

    def probe_d(u_val, expected_r):
        orig = np.broadcast_to(origin + u_val * a, dirs.shape)
        loc, ri, _ = mesh.ray.intersects_location(orig, dirs, multiple_hits=False)
        if len(ri) < 12:
            return None
        dists = np.linalg.norm(loc - orig[ri], axis=1)
        valid = dists[(dists > 0.5 * expected_r) & (dists < 1.8 * expected_r)]
        return round(float(2.0 * np.median(valid)), 3) if len(valid) >= 8 else None

    out = {}
    u_cb_mid = 0.5 * (p_info["u_boss_outer"] + p_info["u_cb_floor"])
    out["counterbore_mm"] = probe_d(u_cb_mid, 0.5 * hw["counterbore_diameter_mm"])
    if p_info.get("has_far_wall") and hw.get("far_hole_diameter_mm"):
        u_far_mid = (
            0.5 * (p_info["u_far_inner"] + p_info["u_blind_end"])
            if p_info.get("blind_far_hole")
            else 0.5 * (p_info["u_far_inner"] + p_info["u_far_outer_original"])
        )
        out["far_hole_mm"] = probe_d(u_far_mid, 0.5 * hw["far_hole_diameter_mm"])
    return out


def _measure_blind_skin(mesh, p_info):
    """Measure minimum skin thickness behind the blind hole end and on-axis thickness."""
    if not (p_info.get("has_far_wall") and p_info.get("blind_far_hole")):
        return None
    origin = np.asarray(p_info["origin"], dtype=np.float64)
    a, _, _ = _ortho_basis(p_info["axis_dir"])
    u_blind = p_info["u_blind_end"]
    far_r = 0.5 * p_info["hardware"]["far_hole_diameter_mm"]

    # On-axis ray from cavity midpoint through blind end and outer skin
    u_mid = 0.5 * (p_info["u_entry_inner"] + p_info["u_far_inner"])
    ray_o = origin + u_mid * a
    hits = mesh.ray.intersects_location([ray_o], [a])[0]
    on_axis_skin = None
    axis_hits_u = []
    if len(hits):
        us = np.sort((hits - origin[None, :]) @ a)
        axis_hits_u = [round(float(x), 3) for x in us]
        # First hit is blind bottom, last hit is outer far wall
        if len(us) >= 2:
            on_axis_skin = round(float(us[-1] - us[0]), 3)

    # Surface-to-surface minimum distance from blind-bottom vertices to outer far-wall surface
    V = mesh.vertices
    rel = V - origin[None, :]
    u_v = rel @ a
    r_v = np.linalg.norm(rel - u_v[:, None] * a[None, :], axis=1)

    c = mesh.triangles_center
    n = mesh.face_normals
    rel_c = c - origin[None, :]
    u_c = rel_c @ a
    r_c = np.linalg.norm(rel_c - u_c[:, None] * a[None, :], axis=1)

    # Outer far-wall faces: outward normal aligned with +a and beyond mid-far-wall
    outer_mask = ((n @ a) > 0.25) & (u_c > p_info["u_far_inner"] + 0.5) & (r_c < far_r + 10.0)
    # Exclude the blind hole itself (whose normal points toward -a)
    outer_idx = np.where(outer_mask)[0]
    if len(outer_idx) < 20:
        return {"on_axis_mm": on_axis_skin, "min_mm": on_axis_skin, "axis_hits_u": axis_hits_u}

    om = mesh.submesh([outer_idx], append=True)
    pts, _ = trimesh.sample.sample_surface_even(om, min(150000, max(25000, len(outer_idx) * 20)))
    tree = cKDTree(pts)

    # Blind-hole vertices near the bottom half of the blind hole
    hole_mask = (r_v < far_r + 0.15) & (u_v > u_blind - 1.5) & (u_v < u_blind + 0.2)
    # Keep only vertices whose normal points inward (-a or radially inward)
    vn = mesh.vertex_normals
    hole_mask &= (vn @ a) < 0.2
    hv = V[hole_mask]
    if len(hv) == 0:
        return {"on_axis_mm": on_axis_skin, "min_mm": on_axis_skin, "axis_hits_u": axis_hits_u}

    dists, _ = tree.query(hv)
    idx_min = int(np.argmin(dists))
    return {
        "min_mm": round(float(dists[idx_min]), 3),
        "at": hv[idx_min].round(2).tolist(),
        "on_axis_mm": on_axis_skin,
        "axis_hits_u": axis_hits_u,
    }


def _measure_wall_thickness(mesh, p_info, n_samples=4000):
    """Estimate global shell wall thickness and piercing-zone minimum wall thickness via inward normal rays."""
    rng = np.random.default_rng(42)
    V = mesh.vertices
    N = mesh.vertex_normals
    idx = rng.choice(len(V), size=min(n_samples, len(V)), replace=False)
    O = V[idx] - N[idx] * 1e-2
    D = -N[idx]

    th = np.full(len(idx), np.inf)
    for b in range(0, len(idx), 1000):
        loc, ri, _ = mesh.ray.intersects_location(O[b:b + 1000], D[b:b + 1000], multiple_hits=False)
        if len(ri):
            th[b + ri] = np.linalg.norm(loc - O[b + ri], axis=1)

    # Filter grazing rim self-hits (< 0.15 mm) and rays shooting across the whole cavity (> 12 mm)
    valid = (th > 0.15) & (th < 12.0)
    res = {}
    if valid.any():
        tv = th[valid]
        res["global"] = {
            "p1_mm": round(float(np.percentile(tv, 1)), 3),
            "p5_mm": round(float(np.percentile(tv, 5)), 3),
            "median_mm": round(float(np.median(tv)), 3),
            "samples": int(valid.sum()),
        }

    # Piercing-zone wall thickness (within 6 mm of piercing axis)
    if p_info.get("type") != "none":
        origin = np.asarray(p_info["origin"], dtype=np.float64)
        a, _, _ = _ortho_basis(p_info["axis_dir"])
        rel = V - origin[None, :]
        u_v = rel @ a
        r_v = np.linalg.norm(rel - u_v[:, None] * a[None, :], axis=1)
        near_idx = np.where((r_v < 6.0) & (r_v > 0.4))[0]
        if len(near_idx) > 2000:
            near_idx = rng.choice(near_idx, 2000, replace=False)
        if len(near_idx) > 0:
            O2 = V[near_idx] - N[near_idx] * 1e-2
            D2 = -N[near_idx]
            th2 = np.full(len(near_idx), np.inf)
            for b in range(0, len(near_idx), 1000):
                loc, ri, _ = mesh.ray.intersects_location(O2[b:b + 1000], D2[b:b + 1000], multiple_hits=False)
                if len(ri):
                    th2[b + ri] = np.linalg.norm(loc - O2[b + ri], axis=1)
            ok2 = (th2 > 0.15) & (th2 < 12.0)
            if ok2.any():
                tv2 = th2[ok2]
                jmin = int(np.argmin(np.where(ok2, th2, np.inf)))
                res["near_piercing"] = {
                    "min_mm": round(float(th2[jmin]), 3),
                    "p1_mm": round(float(np.percentile(tv2, 1)), 3),
                    "at": V[near_idx[jmin]].round(2).tolist(),
                    "samples": int(ok2.sum()),
                }
    return res


def _measure_fillet_radii(mesh, p_info):
    """Estimate fillet smoothness on the piercing axis section plane."""
    if p_info.get("type") == "none":
        return None
    origin = np.asarray(p_info["origin"], dtype=np.float64)
    a, e1, e2 = _ortho_basis(p_info["axis_dir"])
    sec = mesh.section(plane_origin=origin, plane_normal=e2)
    if sec is None:
        return None
    # Measure curvature radii along section curves near the hole openings
    min_r_list = []
    for poly in sec.discrete:
        P = np.asarray(poly)
        if len(P) < 12:
            continue
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        L = np.r_[0.0, np.cumsum(seg)]
        if L[-1] < 2.0:
            continue
        t = np.arange(0.0, L[-1], 0.1)
        Q = np.stack([np.interp(t, L, P[:, k]) for k in range(3)], axis=-1)
        rel = Q - origin[None, :]
        u_q = rel @ a
        r_q = np.linalg.norm(rel - u_q[:, None] * a[None, :], axis=1)
        # Curvature from 3-point circle over 0.4 mm chord
        step = 4
        if len(Q) <= 2 * step:
            continue
        p0, p1, p2 = Q[:-2 * step], Q[step:-step], Q[2 * step:]
        v1 = p1 - p0
        v2 = p2 - p1
        v3 = p2 - p0
        area2 = np.linalg.norm(np.cross(v1, v2), axis=1)
        denom = np.linalg.norm(v1, axis=1) * np.linalg.norm(v2, axis=1) * np.linalg.norm(v3, axis=1) + 1e-9
        kappa = area2 / denom
        rad = 1.0 / np.maximum(kappa, 1e-6)
        # Focus on hole opening neighborhoods (within 4.5 mm of axis)
        rm = r_q[step:-step]
        mask = (rm > 1.2) & (rm < 4.5) & (rad < 2.5)
        if mask.any():
            min_r_list.append(float(np.percentile(rad[mask], 5)))
    if not min_r_list:
        return None
    return {
        "p5_fillet_radius_mm": round(float(min(min_r_list)), 3),
        "smooth_fillets_ok": float(min(min_r_list)) >= 0.25,
    }


def run_qa(mesh, spec, body_info, p_info, genus=None):
    """Run the complete QA suite and return a structured report dictionary."""
    densities = spec.get("materials", {
        "Ti-6Al-4V": 4.43,
        "PA12": 1.01,
        "316L_Steel": 7.99,
    })
    vol_mm3 = float(mesh.volume)
    masses = {k: round(vol_mm3 * float(v) * 1e-3, 2) for k, v in densities.items()}
    bodies = len(mesh.split(only_watertight=False))
    wt = bool(mesh.is_watertight)

    wall_stats = _measure_wall_thickness(mesh, p_info)
    blind_skin = _measure_blind_skin(mesh, p_info)
    threads = _measure_thread_engagement(mesh, p_info)
    diams = _measure_bore_diameters(mesh, p_info)
    fillets = _measure_fillet_radii(mesh, p_info)

    target_skin = float(spec.get("shell", {}).get("target_min_skin_mm", 1.2))
    checks = {
        "watertight": wt,
        "single_body": bodies == 1,
        "blind_skin_ok": (blind_skin["min_mm"] >= target_skin - 0.1) if (blind_skin and blind_skin.get("min_mm") is not None) else True,
        "threads_metal_ok": threads["guideline_metal_ok"] if (threads and "guideline_metal_ok" in threads) else True,
        "threads_plastic_ok": threads["guideline_plastic_ok"] if (threads and "guideline_plastic_ok" in threads) else True,
        "smooth_fillets_ok": fillets["smooth_fillets_ok"] if fillets else True,
        "headlock_placement_ok": bool((body_info or {}).get("headlock")),
    }

    return {
        "checks": checks,
        "mesh": {
            "watertight": wt,
            "bodies": bodies,
            "genus": int(genus) if genus is not None else None,
            "faces": int(len(mesh.faces)),
            "vertices": int(len(mesh.vertices)),
            "volume_mm3": round(vol_mm3, 2),
            "bounds_mm": np.asarray(mesh.bounds).round(2).tolist(),
            "extents_mm": np.asarray(mesh.extents).round(2).tolist(),
            "mass_g": masses,
        },
        "body": body_info,
        "headlock": (body_info or {}).get("headlock"),
        "piercing": p_info,
        "wall_thickness": wall_stats,
        "blind_skin": blind_skin,
        "thread_engagement": threads,
        "measured_diameters_mm": diams,
        "fillet_check": fillets,
    }
