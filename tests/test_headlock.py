# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Headlock placement from glans length and signed adjustment."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "skills", "ubetra-foundry", "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from body import HeadlockPlacementError, resolve_headlock_placement  # noqa: E402
from intake_wizard import main as intake_main  # noqa: E402


PRESET = os.path.join(SCRIPTS, "presets", "example_frenum.json")


def load_preset():
    with open(PRESET, "r", encoding="utf-8") as fh:
        return json.load(fh)


def place(**anat):
    spec = load_preset()
    spec["anatomy"].update(anat)
    return resolve_headlock_placement(spec["anatomy"], spec["shell"]), spec


class HeadlockPlacementTests(unittest.TestCase):
    def test_default_frenum_matches_glans_arc(self):
        report, spec = place()
        self.assertEqual(report["placement_mode"], "glans_length")
        self.assertAlmostEqual(report["headlock_dorsal_arc_from_inner_tip_mm"], 25.0, places=2)
        self.assertAlmostEqual(report["coverage_length_mm"], spec["anatomy"]["coverage_length_mm"])
        self.assertGreater(report["headlock_y_mm"], 22.0)
        self.assertLess(report["headlock_band_y_max_mm"], report["inner_tip_y_mm"])

    def test_several_glans_lengths_move_the_lip(self):
        reports = [place(glans_length_mm=g)[0] for g in (20.0, 25.0, 30.0)]
        ys = [r["headlock_y_mm"] for r in reports]
        self.assertGreater(ys[0], ys[1])
        self.assertGreater(ys[1], ys[2])
        for report, glans in zip(reports, (20.0, 25.0, 30.0)):
            self.assertAlmostEqual(
                report["headlock_dorsal_arc_from_inner_tip_mm"], glans, places=2
            )
            self.assertEqual(report["coverage_length_mm"], 68.0)
            self.assertEqual(report["inner_tip_y_mm"], 66.1)

    def test_positive_adjustment_moves_lip_toward_tip(self):
        base, _ = place(headlock_adjust_mm=0)
        plus, _ = place(headlock_adjust_mm=3)
        minus, _ = place(headlock_adjust_mm=-3)
        self.assertGreater(plus["headlock_y_mm"], base["headlock_y_mm"])
        self.assertLess(minus["headlock_y_mm"], base["headlock_y_mm"])
        self.assertAlmostEqual(plus["headlock_dorsal_arc_from_inner_tip_mm"], 22.0, places=2)
        self.assertAlmostEqual(minus["headlock_dorsal_arc_from_inner_tip_mm"], 28.0, places=2)
        self.assertEqual(plus["coverage_length_mm"], base["coverage_length_mm"])
        self.assertEqual(minus["inner_tip_y_mm"], base["inner_tip_y_mm"])

    def test_curved_cage_follows_bend_not_straight_y(self):
        straight, _ = place(downward_bend_deg=3, glans_length_mm=25)
        curved, _ = place(downward_bend_deg=20, glans_length_mm=25)
        self.assertAlmostEqual(curved["headlock_dorsal_arc_from_inner_tip_mm"], 25.0, places=2)
        self.assertLess(
            curved["headlock_from_inner_tip_y_mm"],
            straight["headlock_from_inner_tip_y_mm"],
        )
        plus, _ = place(downward_bend_deg=20, glans_length_mm=25, headlock_adjust_mm=3)
        minus, _ = place(downward_bend_deg=20, glans_length_mm=25, headlock_adjust_mm=-3)
        self.assertGreater(plus["headlock_y_mm"], curved["headlock_y_mm"])
        self.assertLess(minus["headlock_y_mm"], curved["headlock_y_mm"])
        self.assertEqual(curved["coverage_length_mm"], 68.0)

    def test_solid_band_moves_with_lip(self):
        short, _ = place(glans_length_mm=20)
        long_, _ = place(glans_length_mm=30)
        self.assertAlmostEqual(
            short["headlock_band_y_min_mm"], short["headlock_y_mm"] - 8.0, places=3
        )
        self.assertAlmostEqual(
            long_["headlock_band_y_max_mm"], long_["headlock_y_mm"] + 8.0, places=3
        )
        self.assertGreater(short["headlock_band_y_min_mm"], long_["headlock_band_y_min_mm"])

    def test_unfit_glans_length_errors_instead_of_clamping(self):
        with self.assertRaises(HeadlockPlacementError) as ctx:
            place(glans_length_mm=50)
        self.assertIn("does not fit", str(ctx.exception))
        self.assertIn("does not silently clamp", str(ctx.exception))

    def test_unfit_adjustment_errors_instead_of_clamping(self):
        with self.assertRaises(HeadlockPlacementError):
            place(glans_length_mm=12, headlock_adjust_mm=4)

    def test_legacy_waist_y_without_glans_length(self):
        spec = load_preset()
        spec["anatomy"].pop("glans_length_mm")
        spec["anatomy"].pop("headlock_adjust_mm")
        spec["anatomy"]["waist_y_mm"] = 33
        report = resolve_headlock_placement(spec["anatomy"], spec["shell"])
        self.assertEqual(report["placement_mode"], "legacy_waist_y")
        self.assertEqual(report["headlock_y_mm"], 33.0)
        self.assertTrue(report["warnings"])

    def test_glans_length_overrides_legacy_waist_y(self):
        report, _ = place(waist_y_mm=33)
        self.assertEqual(report["placement_mode"], "glans_length")
        self.assertNotEqual(report["headlock_y_mm"], 33.0)
        self.assertTrue(any("waist_y_mm is ignored" in w for w in report["warnings"]))

    def test_intake_wizard_writes_new_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "spec.json")
            rc = intake_main(
                [
                    "--non-interactive",
                    "--preset",
                    "solid-frenum-pa12",
                    "--glans-length",
                    "27",
                    "--headlock-adjust=-2",
                    "--out",
                    out,
                ]
            )
            self.assertEqual(rc, 0)
            with open(out, "r", encoding="utf-8") as fh:
                spec = json.load(fh)
            self.assertEqual(spec["anatomy_mm"]["glans_length"], 27.0)
            self.assertEqual(spec["anatomy_mm"]["headlock_adjust"], -2.0)


if __name__ == "__main__":
    unittest.main()
