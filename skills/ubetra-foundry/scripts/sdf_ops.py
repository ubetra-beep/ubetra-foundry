# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Core SDF primitives, smooth booleans, and gradient-gated surface ops.

Rounded union/intersection (`uround`, `iround`) follow the public hg_sdf
operators fOpUnionRound and fOpIntersectionRound (Mercury Demogroup).
Source: https://mercury.sexy/hg_sdf/hg_sdf.glsl
Used under the MIT option of the MIT / CC BY-NC 4.0 dual license.
Full MIT copyright and permission notice: THIRD_PARTY_NOTICES.md
Copyright (c) 2011-2021 Mercury Demogroup. SPDX-License-Identifier: MIT.

All distances are signed: negative inside solid/cavity, positive outside.
Conventions:
  +Y = cage axis (rear opening at y=0 -> nose tip at y=coverage_length)
  +Z = dorsal (up), -Z = ventral (down)
   X = lateral (-X left / entry boss side, +X right / far wall side)
"""
import numpy as np


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smin(a, b, k):
    """Polynomial smooth minimum (smooth union)."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k):
    """Polynomial smooth maximum (smooth intersection)."""
    return -smin(-a, -b, k)


def uround(a, b, r):
    """Circular rounded union (hg_sdf fOpUnionRound), <= min(a, b)."""
    if r <= 0:
        return np.minimum(a, b)
    u = np.maximum(r - a, 0.0)
    v = np.maximum(r - b, 0.0)
    return np.maximum(r, np.minimum(a, b)) - np.sqrt(u * u + v * v)


def iround(a, b, r):
    """Circular rounded intersection (hg_sdf fOpIntersectionRound), >= max(a, b).
    Use iround(solid_sdf, -hole_sdf, r) for filleted material-removal-only subtraction.
    """
    if r <= 0:
        return np.maximum(a, b)
    u = np.maximum(r + a, 0.0)
    v = np.maximum(r + b, 0.0)
    return np.minimum(-r, np.maximum(a, b)) + np.sqrt(u * u + v * v)


def sd_superellipse_2d(x, z, a, b, n=2.5):
    """Approximate Euclidean signed distance to a 2D superellipse |x/a|^n + |z/b|^n = 1.
    Uses gradient normalization for accurate wall-thickness offsets.
    """
    ax = np.abs(x)
    az = np.abs(z)
    a_safe = np.maximum(a, 1e-3)
    b_safe = np.maximum(b, 1e-3)
    ux = ax / a_safe
    uz = az / b_safe
    # Implicit function f = (ux^n + uz^n)^(1/n) - 1
    s = np.power(ux, n) + np.power(uz, n) + 1e-12
    f = np.power(s, 1.0 / n) - 1.0
    # Gradient magnitude of f w.r.t. (x, z)
    df_ds = (1.0 / n) * np.power(s, (1.0 / n) - 1.0)
    gx = df_ds * n * np.power(ux + 1e-12, n - 1.0) / a_safe
    gz = df_ds * n * np.power(uz + 1e-12, n - 1.0) / b_safe
    gn = np.sqrt(gx * gx + gz * gz) + 1e-9
    return f / gn


def sd_two_half_ellipse_2d(x, z, a, b_top, b_bot, n_top=2.2, n_bot=2.5):
    """Smooth 2D cross-section with separate dorsal (+z) and ventral (-z) half-heights."""
    b = np.where(z >= 0.0, b_top, b_bot)
    n = np.where(z >= 0.0, n_top, n_bot)
    return sd_superellipse_2d(x, z, a, b, n)


def sd_rounded_box_2d(u, v, hu, hv, r):
    """Exact 2D signed distance to a rounded rectangle centered at (0,0)."""
    r = min(r, hu, hv)
    qx = np.abs(u) - (hu - r)
    qy = np.abs(v) - (hv - r)
    return np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2) + np.minimum(np.maximum(qx, qy), 0.0) - r


def sd_vesica_2d(u, v, half_w, half_h):
    """Exact 2D signed distance to a vesica / cat-eye (lens) of width 2*half_w, height 2*half_h.
    Long axis along u (width), short axis along v (height).
    """
    # Intersection of two circles of radius R centered at (0, +/- d)
    # R - d = half_h, R^2 - d^2 = half_w^2  =>  R + d = half_w^2 / half_h
    a = max(half_w, 1e-3)
    b = max(half_h, 1e-3)
    if b >= a:
        return np.sqrt(u * u + v * v) - a
    R = 0.5 * (a * a / b + b)
    d = R - b
    c1 = np.sqrt(u * u + (v - d) ** 2) - R
    c2 = np.sqrt(u * u + (v + d) ** 2) - R
    return np.maximum(c1, c2)


def sd_capped_cylinder_axis(u, r_perp, u0, u1, rad, r_end=0.0):
    """Exact SDF of a cylinder along local coordinate u in [u0, u1] with radius rad.
    Optional r_end rounds the cylinder end caps (set r_end > 0 for rounded blind bottom).
    """
    half_len = 0.5 * (u1 - u0)
    u_mid = 0.5 * (u0 + u1)
    du = np.abs(u - u_mid) - (half_len - r_end)
    dr = r_perp - (rad - r_end)
    return np.sqrt(np.maximum(dr, 0.0) ** 2 + np.maximum(du, 0.0) ** 2) + np.minimum(np.maximum(dr, du), 0.0) - r_end


def sd_half_rounded_cyl(u, r_perp, u_open, u_closed, rad, r_bottom=0.0):
    """Cylinder extending from u_open (unbounded open side, or cut plane) to u_closed (rounded blind end).
    Direction is from u_open toward u_closed (works for either u_closed > u_open or u_closed < u_open).
    """
    sgn = 1.0 if u_closed >= u_open else -1.0
    # Transform so open side is at s <= 0 and closed end is at s = L > 0
    s = sgn * (u - u_open)
    L = abs(u_closed - u_open)
    rb = min(r_bottom, rad * 0.9, L * 0.45)
    dr = r_perp - (rad - rb)
    ds = s - (L - rb)
    blind_end = np.sqrt(np.maximum(dr, 0.0) ** 2 + np.maximum(ds, 0.0) ** 2) + np.minimum(np.maximum(dr, ds), 0.0) - rb
    return np.maximum(blind_end, -s)


def apply_outer_swell(field, xs, ys, zs, center, radius, peak, outward_dir, gsel=0.25, box=None):
    """Apply a wide, low, C2-smooth normal-offset swell ONLY to outward-facing outer surfaces.
    Directly follows the proven v5.13 ops13 gradient-gated bump:
      - Zero effect on inner cavity faces (whose gradient points opposite to outward_dir).
      - C2 compact support: peak * (1 - d^2/R^2)^3 -> zero value, slope, and curvature at R.
    """
    if peak <= 1e-4 or radius <= 1e-3:
        return field
    f = field.copy()
    h = float(xs[1] - xs[0])
    if box is None:
        pad = radius + 2.0
        box = (
            (center[0] - pad, center[0] + pad),
            (center[1] - pad, center[1] + pad),
            (center[2] - pad, center[2] + pad),
        )
    i0 = max(1, int(np.floor((box[0][0] - xs[0]) / h)))
    i1 = min(len(xs) - 1, int(np.ceil((box[0][1] - xs[0]) / h)))
    j0 = max(1, int(np.floor((box[1][0] - ys[0]) / h)))
    j1 = min(len(ys) - 1, int(np.ceil((box[1][1] - ys[0]) / h)))
    k0 = max(1, int(np.floor((box[2][0] - zs[0]) / h)))
    k1 = min(len(zs) - 1, int(np.ceil((box[2][1] - zs[0]) / h)))
    if i1 <= i0 + 2 or j1 <= j0 + 2 or k1 <= k0 + 2:
        return f

    sub = f[i0:i1, j0:j1, k0:k1].astype(np.float64)
    X, Y, Z = np.meshgrid(xs[i0:i1], ys[j0:j1], zs[k0:k1], indexing="ij")
    gx, gy, gz = np.gradient(sub, h)
    gn = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-9
    n0 = np.asarray(outward_dir, dtype=np.float64)
    n0 /= np.linalg.norm(n0) + 1e-12
    dot = (gx * n0[0] + gy * n0[1] + gz * n0[2]) / gn
    g = smoothstep((dot - gsel) / 0.35)

    d2 = ((X - center[0]) ** 2 + (Y - center[1]) ** 2 + (Z - center[2]) ** 2) / (radius ** 2)
    t = np.clip(1.0 - d2, 0.0, 1.0)
    w = peak * (t ** 3)

    sub = sub - w * g
    f[i0:i1, j0:j1, k0:k1] = sub.astype(f.dtype)
    return f
