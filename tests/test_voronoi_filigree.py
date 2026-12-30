#!/usr/bin/env python3
"""Smoke tests for the optional Voronoi Organic Filigree build path."""
from __future__ import annotations

import os
import sys
import unittest

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "skills", "ubetra-foundry", "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from voronoi_filigree import build_voronoi_filigree, make_demo_envelope  # noqa: E402
from voronoi_presets import (  # noqa: E402
    PRESET_PA12S_VAPOR,
    PRESET_TITANIUM_DMLS,
    get_preset,
    list_presets,
    preset_for_material,
    resolve_preset_name,
)
from voronoi_qa import count_enclosed_voids  # noqa: E402


class VoronoiPresetTests(unittest.TestCase):
    def test_preset_names_and_aliases(self):
        self.assertEqual(resolve_preset_name("PA12 S"), PRESET_PA12S_VAPOR)
        self.assertEqual(resolve_preset_name("titanium"), PRESET_TITANIUM_DMLS)
        self.assertEqual(preset_for_material("PA12 S"), PRESET_PA12S_VAPOR)
        self.assertEqual(preset_for_material("Ti-6Al-4V Titanium"), PRESET_TITANIUM_DMLS)
        presets = list_presets()
        self.assertIn(PRESET_PA12S_VAPOR, presets)
        self.assertIn(PRESET_TITANIUM_DMLS, presets)

    def test_pa12s_vapor_process_targets(self):
        p = get_preset(PRESET_PA12S_VAPOR, quality="final")
        self.assertAlmostEqual(p["working_grid_mm"], 0.12, delta=1e-9)
        self.assertGreaterEqual(p["strut_target_mm"], 1.60)
        self.assertLessEqual(p["strut_target_mm"], 1.80)
        self.assertGreaterEqual(p["strut_min_mm"], 1.20)
        self.assertAlmostEqual(p["pore_median_target_mm"], 2.70, delta=0.15)
        self.assertGreaterEqual(p["pore_target_min_mm"], 1.50)
        self.assertLessEqual(p["pore_target_max_mm"], 4.00)
        self.assertGreaterEqual(p["pore_hard_min_mm"], 0.80)
        self.assertLessEqual(p["blind_fill_below_mm"], 1.00)
        self.assertGreaterEqual(p["bore_allowance_mm"], 0.05)
        self.assertLessEqual(p["bore_allowance_mm"], 0.10)
        self.assertEqual(p["taubin_iterations"], 40)
        self.assertAlmostEqual(p["taubin_lambda"], 0.50, delta=1e-9)
        self.assertAlmostEqual(p["taubin_mu"], -0.52, delta=1e-9)
        self.assertAlmostEqual(p["density_g_cm3"], 0.98, delta=1e-9)

    def test_titanium_is_finer_and_thinner_than_pa12(self):
        pa = get_preset(PRESET_PA12S_VAPOR, quality="final")
        ti = get_preset(PRESET_TITANIUM_DMLS, quality="final")
        self.assertLess(ti["working_grid_mm"], pa["working_grid_mm"])
        self.assertLess(ti["cell_spacing_mm"], pa["cell_spacing_mm"])
        self.assertLess(ti["strut_target_mm"], pa["strut_target_mm"])
        self.assertLess(ti["strut_half_thickness_mm"], pa["strut_half_thickness_mm"])
        self.assertGreaterEqual(ti["strut_min_mm"], 0.80)
        self.assertLess(ti["pore_median_target_mm"], pa["pore_median_target_mm"])
        self.assertLess(ti["pore_target_max_mm"], pa["pore_target_max_mm"])
        self.assertLess(ti["rim_fade_end_mm"], pa["rim_fade_end_mm"])
        self.assertAlmostEqual(ti["density_g_cm3"], 4.43, delta=1e-9)
        self.assertIn("polish", ti["finish_notes"].lower())


class VoronoiSmokeBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {}
        for name in (PRESET_PA12S_VAPOR, PRESET_TITANIUM_DMLS):
            preset = get_preset(name, quality="smoke")
            env = make_demo_envelope(
                grid_mm=float(preset["grid_mm"]),
                wall_mm=float(preset["wall_thickness_mm"]),
            )
            cls.results[name] = build_voronoi_filigree(
                env, preset_name=name, quality="smoke", seed=77
            )

    def _assert_printable(self, name: str):
        result = self.results[name]
        qa = result["qa"]
        mesh = result["mesh"]
        self.assertTrue(mesh.is_watertight, msg=name)
        self.assertEqual(len(mesh.split(only_watertight=False)), 1, msg=name)
        self.assertTrue(qa["checks"]["watertight"], msg=name)
        self.assertTrue(qa["checks"]["single_body"], msg=name)
        self.assertEqual(qa["air"]["enclosed_voids"], 0, msg=name)
        self.assertTrue(qa["checks"]["zero_enclosed_voids"], msg=name)
        self.assertGreater(qa["pores"]["through_pore_count"], 0, msg=name)
        self.assertGreater(qa["site_count"], 20, msg=name)
        voids = count_enclosed_voids(result["field"])
        self.assertEqual(voids["enclosed_voids"], 0, msg=name)
        self.assertTrue(np.isfinite(result["field"]).all(), msg=name)

    def test_pa12s_vapor_smoke_shell(self):
        self._assert_printable(PRESET_PA12S_VAPOR)

    def test_titanium_dmls_smoke_shell(self):
        self._assert_printable(PRESET_TITANIUM_DMLS)

    def test_titanium_smoke_is_denser_with_thinner_struts(self):
        pa = self.results[PRESET_PA12S_VAPOR]["qa"]
        ti = self.results[PRESET_TITANIUM_DMLS]["qa"]
        self.assertGreater(ti["site_count"], pa["site_count"])
        self.assertGreater(ti["pores"]["through_pore_count"], pa["pores"]["through_pore_count"])
        pa_strut = pa["pores"]["strut_thickness_mm"]
        ti_strut = ti["pores"]["strut_thickness_mm"]
        self.assertGreater(pa_strut.get("count", 0), 0)
        self.assertGreater(ti_strut.get("count", 0), 0)
        self.assertLess(ti_strut["median"], pa_strut["median"])
        self.assertLess(ti["pores"]["through_pores"]["median"], pa["pores"]["through_pores"]["median"])


if __name__ == "__main__":
    unittest.main()
