#!/usr/bin/env python3
"""Headlock placement tests for glans length and signed adjustment."""
from __future__ import annotations

import json
import os
import sys
import unittest

import numpy as np
import trimesh

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "skills", "ubetra-foundry", "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from body import _build_longitudinal_profiles, build_body  # noqa: E402
from generate import _extract_manifold_mesh  # noqa: E402
from headlock import (  # noqa: E402
    HeadlockPlacementError,
    check_piercing_against_headlock,
)
from piercing import apply_piercing  # noqa: E402


PRESET_DIR = os.path.join(SCRIPTS, "presets")


def load_preset(name: str) -> dict:
    with open(os.path.join(PRESET_DIR, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def placement_of(spec: dict) -> dict:
    _fhw, _zt, _zb, _lin, info = _build_longitudinal_profiles(spec["anatomy"], spec["shell"])
    return info["headlock"]


def ringless_spec(**anat_overrides) -> dict:
    spec = load_preset("example_apadravya.json")
    spec["name"] = "headlock_probe"
    spec["piercing"] = {"type": "none"}
    spec["anatomy"]["glans_length_mm"] = 26.0
    spec["anatomy"]["headlock_adjust_mm"] = 0.0
    spec["anatomy"].pop("waist_y_mm", None)
    spec["anatomy"].update(anat_overrides)
    spec["shell"]["front_opening"]["enabled"] = True
    spec["shell"]["ventral_window"]["enabled"] = False
    spec["shell"]["ventral_trough"]["enabled"] = False
    return spec


class HeadlockPlacementTests(unittest.TestCase):
    def test_glans_length_sets_dorsal_station(self):
        stations = []
        for glans in (25.0, 28.0, 32.0):
            spec = ringless_spec(glans_length_mm=glans, headlock_adjust_mm=0.0)
            place = placement_of(spec)
            self.assertEqual(place["mode"], "glans_length")
            self.assertAlmostEqual(place["headlock_dorsal_from_tip_mm"], glans, delta=0.12)
            self.assertAlmostEqual(place["target_dorsal_from_tip_mm"], glans, delta=1e-6)
            stations.append(place["headlock_lip_y_mm"])
        # Longer glans moves the lip rearward (smaller Y). Tip stays fixed.
        self.assertGreater(stations[0], stations[1])
        self.assertGreater(stations[1], stations[2])

    def test_positive_and_negative_adjustment(self):
        base = placement_of(ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=0.0))
        plus = placement_of(ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=2.5))
        minus = placement_of(ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=-2.0))
        self.assertAlmostEqual(plus["headlock_dorsal_from_tip_mm"], 30.5, delta=0.12)
        self.assertAlmostEqual(minus["headlock_dorsal_from_tip_mm"], 26.0, delta=0.12)
        self.assertLess(plus["headlock_lip_y_mm"], base["headlock_lip_y_mm"])
        self.assertGreater(minus["headlock_lip_y_mm"], base["headlock_lip_y_mm"])
        self.assertEqual(plus["internal_length_mm"], base["internal_length_mm"])
        self.assertEqual(minus["inside_tip_y_mm"], base["inside_tip_y_mm"])

    def test_curved_cage_follows_dorsal_arc_not_raw_y(self):
        straight = placement_of(
            ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=0.0, downward_bend_deg=3.0)
        )
        curved = placement_of(
            ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=0.0, downward_bend_deg=20.0)
        )
        self.assertAlmostEqual(straight["headlock_dorsal_from_tip_mm"], 28.0, delta=0.12)
        self.assertAlmostEqual(curved["headlock_dorsal_from_tip_mm"], 28.0, delta=0.12)
        # Following the downward curve, the same dorsal length sits further back in Y.
        self.assertLess(curved["headlock_lip_y_mm"], straight["headlock_lip_y_mm"])
        self.assertGreater(curved["headlock_y_from_tip_mm"], straight["headlock_y_from_tip_mm"])
        curved_plus = placement_of(
            ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=2.0, downward_bend_deg=20.0)
        )
        curved_minus = placement_of(
            ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=-2.0, downward_bend_deg=20.0)
        )
        self.assertAlmostEqual(curved_plus["headlock_dorsal_from_tip_mm"], 30.0, delta=0.12)
        self.assertAlmostEqual(curved_minus["headlock_dorsal_from_tip_mm"], 26.0, delta=0.12)

    def test_legacy_waist_y_is_preserved(self):
        spec = load_preset("example_frenum.json")
        place = placement_of(spec)
        self.assertEqual(place["mode"], "legacy_waist_y_mm")
        self.assertAlmostEqual(place["headlock_lip_y_mm"], 33.0, delta=0.01)
        self.assertTrue(any("legacy override" in w for w in place["warnings"]))

    def test_unfit_requests_error_instead_of_clamping(self):
        with self.assertRaises(HeadlockPlacementError):
            placement_of(ringless_spec(glans_length_mm=18.0))
        with self.assertRaises(HeadlockPlacementError):
            placement_of(ringless_spec(glans_length_mm=60.0))
        with self.assertRaises(HeadlockPlacementError):
            placement_of(ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=7.0))
        with self.assertRaises(HeadlockPlacementError):
            placement_of(ringless_spec(glans_length_mm=26.0, headlock_adjust_mm=-6.0))

    def test_frenum_default_follows_moved_lip(self):
        spec = load_preset("example_frenum.json")
        spec["anatomy"].pop("waist_y_mm", None)
        spec["anatomy"]["glans_length_mm"] = 28.0
        spec["anatomy"]["headlock_adjust_mm"] = 1.5
        spec["piercing"].pop("y_mm", None)
        place = placement_of(spec)
        fit = check_piercing_against_headlock(spec, place)
        self.assertTrue(fit["follows_headlock"])
        self.assertAlmostEqual(fit["default_y_mm"], place["headlock_lip_y_mm"] - 3.0, delta=0.01)

    def test_tip_piercing_errors_when_lip_moves_onto_it(self):
        spec = load_preset("example_apadravya.json")
        spec["anatomy"]["glans_length_mm"] = 24.0
        spec["anatomy"]["headlock_adjust_mm"] = 0.0
        place = placement_of(spec)
        with self.assertRaises(HeadlockPlacementError):
            check_piercing_against_headlock(spec, place)

    def test_coverage_and_tip_stay_put_when_controls_change(self):
        a = ringless_spec(glans_length_mm=26.0, headlock_adjust_mm=0.0)
        b = ringless_spec(glans_length_mm=30.0, headlock_adjust_mm=-1.0)
        pa = placement_of(a)
        pb = placement_of(b)
        self.assertEqual(pa["internal_length_mm"], pb["internal_length_mm"])
        self.assertEqual(a["anatomy"]["coverage_length_mm"], b["anatomy"]["coverage_length_mm"])
        self.assertNotAlmostEqual(pa["headlock_lip_y_mm"], pb["headlock_lip_y_mm"], delta=0.2)


def _waist_y_from_mesh(mesh: trimesh.Trimesh, y_hint: float, inside_tip_y: float) -> float:
    """Estimate the neck-down station from mesh vertex half-width.

    Search only near the solved lip so the narrower nose taper is not mistaken
    for the headlock.
    """
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    y_max = min(y_hint + 6.0, inside_tip_y - 12.5)
    ys = np.linspace(y_hint - 6.0, y_max, 61)
    widths = []
    for y in ys:
        band = verts[np.abs(verts[:, 1] - y) < 0.55]
        if len(band) < 12:
            widths.append(np.nan)
            continue
        widths.append(float(np.max(np.abs(band[:, 0]))))
    widths = np.asarray(widths, dtype=np.float64)
    if np.all(np.isnan(widths)):
        raise AssertionError("could not measure mesh width near the headlock")
    idx = int(np.nanargmin(widths))
    return float(ys[idx])


class HeadlockMeshTests(unittest.TestCase):
    def _draft_mesh(self, spec: dict, voxel=0.8):
        body = build_body(spec, h=voxel)
        sdf, _, _p = apply_piercing(body, spec)
        mesh, _genus = _extract_manifold_mesh(sdf, body.xs, body.ys, body.zs, voxel)
        return mesh, body.profile_info

    def test_draft_meshes_move_headlock_and_stay_watertight(self):
        cases = [
            ("straight_g26", ringless_spec(glans_length_mm=26.0, headlock_adjust_mm=0.0, downward_bend_deg=3.0)),
            ("straight_g32_adj+2", ringless_spec(glans_length_mm=32.0, headlock_adjust_mm=2.0, downward_bend_deg=3.0)),
            ("curve_g28_adj-2", ringless_spec(glans_length_mm=28.0, headlock_adjust_mm=-2.0, downward_bend_deg=20.0)),
        ]
        measured = []
        out_root = os.path.join(ROOT, "test_outputs_headlock")
        os.makedirs(out_root, exist_ok=True)
        for name, spec in cases:
            mesh, info = self._draft_mesh(spec)
            self.assertTrue(mesh.is_watertight, msg=name)
            self.assertEqual(len(mesh.split(only_watertight=False)), 1, msg=name)
            place = info["headlock"]
            mesh_y = _waist_y_from_mesh(mesh, place["headlock_lip_y_mm"], place["inside_tip_y_mm"])
            self.assertAlmostEqual(
                mesh_y,
                place["headlock_lip_y_mm"],
                delta=2.4,
                msg=f"{name}: mesh neck {mesh_y:.2f} vs lip {place['headlock_lip_y_mm']}",
            )
            stl_path = os.path.join(out_root, f"{name}.stl")
            mesh.export(stl_path)
            measured.append((name, place, mesh_y, mesh.bounds.tolist()))
            # Front tip stays near the requested coverage; rear rim can extend behind y=0.
            self.assertAlmostEqual(float(mesh.bounds[1, 1]), spec["anatomy"]["coverage_length_mm"], delta=2.0)

        # Longer dorsal station is rearward of the shorter one.
        self.assertGreater(measured[0][1]["headlock_lip_y_mm"], measured[1][1]["headlock_lip_y_mm"])
        self.assertGreater(measured[0][2], measured[1][2])
        # Straight cases keep the same overall Y span when only the headlock moves.
        span0 = measured[0][3][1][1] - measured[0][3][0][1]
        span1 = measured[1][3][1][1] - measured[1][3][0][1]
        self.assertAlmostEqual(span0, span1, delta=0.8)
        report_path = os.path.join(out_root, "mesh_report.json")
        with open(report_path, "w", encoding="utf-8") as fh:
            json.dump(
                [
                    {
                        "name": name,
                        "headlock": place,
                        "mesh_neck_y_mm": mesh_y,
                        "bounds_mm": bounds,
                    }
                    for name, place, mesh_y, bounds in measured
                ],
                fh,
                indent=2,
            )


if __name__ == "__main__":
    unittest.main()
