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

from voronoi_filigree import (  # noqa: E402
    _smooth_base_fields,
    apply_bore_cuts,
    build_voronoi_filigree,
    make_demo_envelope,
    reconstruct_shell_sdf,
)
from voronoi_presets import (  # noqa: E402
    PRESET_PA12S_VAPOR,
    PRESET_TITANIUM_DMLS,
    PRESET_TITANIUM_DMLS_LIGHT,
    get_preset,
    list_presets,
    preset_for_material,
    resolve_preset_name,
)
from voronoi_qa import count_enclosed_voids, measure_pores_and_struts, run_voronoi_qa  # noqa: E402


def _sample_field(field, env, point):
    h = float(env["grid_mm"])
    i = int(round((point[0] - float(env["xs"][0])) / h))
    j = int(round((point[1] - float(env["ys"][0])) / h))
    k = int(round((point[2] - float(env["zs"][0])) / h))
    i = min(max(i, 0), field.shape[0] - 1)
    j = min(max(j, 0), field.shape[1] - 1)
    k = min(max(k, 0), field.shape[2] - 1)
    return float(field[i, j, k])


def _synthetic_perforated_shell(grid_mm=0.40):
    """Hollow slab with known through-holes, one blind pocket, and two openings."""
    xs = np.arange(-10.0, 10.0 + 0.5 * grid_mm, grid_mm, dtype=np.float32)
    ys = np.arange(-12.0, 12.0 + 0.5 * grid_mm, grid_mm, dtype=np.float32)
    zs = np.arange(-6.0, 6.0 + 0.5 * grid_mm, grid_mm, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    outer = np.maximum(np.maximum(np.abs(X) - 8.0, np.abs(Y) - 10.0), np.abs(Z) - 4.0).astype(np.float32)
    cavity = np.maximum(np.maximum(np.abs(X) - 6.2, np.abs(Y) - 8.2), np.abs(Z) - 2.2).astype(np.float32)
    closed = np.maximum(outer, -cavity).astype(np.float32)
    # Rear entrance and a nose-like slot so openings are not counted as pores.
    rear = (Y + 10.0).astype(np.float32)
    nose = np.maximum(np.sqrt(X ** 2 + (Z + 1.2) ** 2) - 1.6, Y - 8.4).astype(np.float32)
    opening = np.minimum(rear, nose).astype(np.float32)
    shell = np.maximum(closed, -opening).astype(np.float32)

    holes = [(-3.2, -3.0), (3.2, -3.0), (-3.2, 2.4), (3.2, 2.4)]
    field = shell.copy()
    radius = 0.85
    for hx, hy in holes:
        # Through-holes only on the +Z wall so each channel is one pore.
        cyl = np.maximum(np.sqrt((X - hx) ** 2 + (Y - hy) ** 2) - radius, 1.6 - Z)
        field = np.maximum(field, -cyl.astype(np.float32))
    # Blind pocket from the outside that does not reach the cavity.
    blind = np.sqrt((X - 0.0) ** 2 + (Y - 0.0) ** 2 + (Z - 3.45) ** 2) - 0.55
    field = np.maximum(field, -blind.astype(np.float32))
    env = {
        "xs": xs,
        "ys": ys,
        "zs": zs,
        "grid_mm": float(grid_mm),
        "outer_sdf": outer,
        "cavity_sdf": cavity,
        "shell_sdf": shell,
        "opening_sdf": opening,
    }
    return field.astype(np.float32), env, holes


class VoronoiPresetTests(unittest.TestCase):
    def test_preset_names_and_aliases(self):
        self.assertEqual(resolve_preset_name("PA12 S"), PRESET_PA12S_VAPOR)
        self.assertEqual(resolve_preset_name("titanium"), PRESET_TITANIUM_DMLS)
        self.assertEqual(resolve_preset_name("titanium_dmls_light"), PRESET_TITANIUM_DMLS_LIGHT)
        self.assertEqual(preset_for_material("PA12 S"), PRESET_PA12S_VAPOR)
        self.assertEqual(preset_for_material("Ti-6Al-4V Titanium"), PRESET_TITANIUM_DMLS)
        presets = list_presets()
        self.assertIn(PRESET_PA12S_VAPOR, presets)
        self.assertIn(PRESET_TITANIUM_DMLS, presets)
        self.assertIn(PRESET_TITANIUM_DMLS_LIGHT, presets)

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
        self.assertAlmostEqual(p["lip_bead_mm"], 0.0, delta=1e-9)

    def test_titanium_is_finer_and_thinner_than_pa12(self):
        pa = get_preset(PRESET_PA12S_VAPOR, quality="final")
        ti = get_preset(PRESET_TITANIUM_DMLS, quality="final")
        self.assertLessEqual(ti["working_grid_mm"], pa["working_grid_mm"])
        self.assertAlmostEqual(ti["working_grid_mm"], 0.12, delta=1e-9)
        self.assertAlmostEqual(ti["fine_grid_mm"], 0.10, delta=1e-9)
        self.assertLess(ti["cell_spacing_mm"], pa["cell_spacing_mm"])
        self.assertLess(ti["strut_target_mm"], pa["strut_target_mm"])
        self.assertLess(ti["strut_half_thickness_mm"], pa["strut_half_thickness_mm"])
        self.assertGreaterEqual(ti["strut_min_mm"], 0.80)
        self.assertLess(ti["pore_median_target_mm"], pa["pore_median_target_mm"])
        self.assertLess(ti["pore_target_max_mm"], pa["pore_target_max_mm"])
        self.assertLess(ti["rim_fade_end_mm"], pa["rim_fade_end_mm"])
        self.assertAlmostEqual(ti["density_g_cm3"], 4.43, delta=1e-9)
        self.assertIn("polish", ti["finish_notes"].lower())
        self.assertAlmostEqual(ti["lip_bead_mm"], 0.0, delta=1e-9)

    def test_titanium_light_targets_minimum_mass(self):
        ti = get_preset(PRESET_TITANIUM_DMLS, quality="final")
        light = get_preset(PRESET_TITANIUM_DMLS_LIGHT, quality="final")
        self.assertGreaterEqual(light["strut_target_mm"], 0.90)
        self.assertLessEqual(light["strut_target_mm"], 1.00)
        self.assertGreaterEqual(light["strut_min_mm"], 0.80)
        self.assertAlmostEqual(light["cell_spacing_mm"], 4.20, delta=0.05)
        self.assertAlmostEqual(light["cell_spacing_fine_mm"], 2.60, delta=0.05)
        self.assertTrue(light["graded_spacing"])
        self.assertAlmostEqual(light["lip_bead_mm"], 0.0, delta=1e-9)
        self.assertAlmostEqual(light["rim_wall_thicken_mm"], 0.0, delta=1e-9)
        self.assertGreater(light["cell_spacing_mm"], ti["cell_spacing_mm"])
        self.assertLess(light["strut_target_mm"], ti["strut_target_mm"] + 0.05)

    def test_zero_raised_lip_beads_by_default(self):
        for name in (PRESET_PA12S_VAPOR, PRESET_TITANIUM_DMLS, PRESET_TITANIUM_DMLS_LIGHT):
            preset = get_preset(name, quality="final")
            self.assertAlmostEqual(preset["lip_bead_mm"], 0.0, delta=1e-9, msg=name)
            self.assertGreater(preset["rim_round_mm"], 0.0, msg=name)


class VoronoiOpeningAndShellTests(unittest.TestCase):
    def test_opening_cut_survives_smoothing_rebuild(self):
        env = make_demo_envelope(grid_mm=0.40, wall_mm=2.20, nose_slot=True)
        slot = env["nose_slot_center_mm"]
        self.assertIsNotNone(slot)
        self.assertGreater(_sample_field(env["shell_sdf"], env, slot), 0.0)
        _smooth_base_fields(env, sigma_mm=0.18, fillet_mm=0.50)
        self.assertGreater(
            _sample_field(env["shell_sdf"], env, slot),
            0.0,
            msg="nose slot sealed shut after smoothing / shell rebuild",
        )
        rebuilt = reconstruct_shell_sdf(env, fillet_mm=0.45)
        self.assertGreater(_sample_field(rebuilt, env, slot), 0.0)

    def test_nose_slot_stays_open_after_voronoi(self):
        preset = get_preset(PRESET_PA12S_VAPOR, quality="smoke")
        env = make_demo_envelope(
            grid_mm=float(preset["grid_mm"]),
            wall_mm=float(preset["wall_thickness_mm"]),
            nose_slot=True,
        )
        slot = env["nose_slot_center_mm"]
        result = build_voronoi_filigree(env, preset_name=PRESET_PA12S_VAPOR, quality="smoke", seed=77)
        self.assertGreater(
            _sample_field(result["field"], result["envelope"], slot),
            0.0,
            msg="nose slot sealed shut after Voronoi generation",
        )
        self.assertGreater(
            _sample_field(result["envelope"]["shell_sdf"], result["envelope"], slot),
            0.0,
        )


class VoronoiQaClassificationTests(unittest.TestCase):
    def test_through_pores_and_blind_pockets_on_synthetic_shell(self):
        field, env, holes = _synthetic_perforated_shell()
        pores = measure_pores_and_struts(
            field,
            env["outer_sdf"],
            env["cavity_sdf"],
            env["grid_mm"],
            opening_sdf=env["opening_sdf"],
            rim_exclude_mm=1.2,
            pore_hard_min_mm=0.70,
            pore_target_max_mm=3.20,
            blind_fill_below_mm=0.40,
        )
        self.assertEqual(pores["through_pore_count"], len(holes))
        self.assertGreaterEqual(pores["blind_pocket_count"], 1)
        self.assertLess(pores["through_pores"]["max"], 3.20)
        self.assertGreater(pores["through_pores"]["min"], 1.10)
        self.assertEqual(pores["n_through_below_hard_min"], 0)
        self.assertEqual(pores["n_through_above_max"], 0)

        class _Mesh:
            is_watertight = True
            vertices = np.zeros((4, 3))
            faces = np.array([[0, 1, 2], [0, 2, 3]])
            face_adjacency = np.zeros((0, 2), dtype=int)
            face_adjacency_angles = np.array([])
            volume = 12.0

            def split(self, only_watertight=False):
                return [self]

        preset = get_preset(PRESET_TITANIUM_DMLS, quality="draft")
        qa = run_voronoi_qa(
            _Mesh(),
            field,
            env["outer_sdf"],
            env["cavity_sdf"],
            env["grid_mm"],
            preset,
            opening_sdf=env["opening_sdf"],
        )
        self.assertEqual(qa["pores"]["through_pore_count"], len(holes))
        self.assertGreaterEqual(qa["pores"]["blind_pocket_count"], 1)
        self.assertIn("n_through_below_hard_min", qa["pores"])
        self.assertIn("n_through_above_max", qa["pores"])
        # Draft QA must fail when a bound is violated; inflate the cap check
        # by reporting exact counts rather than a boolean on the single min.
        self.assertIsInstance(qa["flags"]["n_through_below_hard_min"], int)
        self.assertIsInstance(qa["flags"]["n_through_above_max"], int)

    def test_qa_fails_when_pore_bounds_are_violated(self):
        field, env, _holes = _synthetic_perforated_shell()
        preset = get_preset(
            PRESET_TITANIUM_DMLS,
            quality="draft",
            overrides={"pore_hard_min_mm": 4.50, "pore_target_max_mm": 1.00},
        )

        class _Mesh:
            is_watertight = True
            vertices = np.zeros((4, 3))
            faces = np.array([[0, 1, 2], [0, 2, 3]])
            face_adjacency = np.zeros((0, 2), dtype=int)
            face_adjacency_angles = np.array([])
            volume = 12.0

            def split(self, only_watertight=False):
                return [self]

        qa = run_voronoi_qa(
            _Mesh(),
            field,
            env["outer_sdf"],
            env["cavity_sdf"],
            env["grid_mm"],
            preset,
            opening_sdf=env["opening_sdf"],
        )
        self.assertGreater(qa["pores"]["n_through_below_hard_min"], 0)
        self.assertGreater(qa["pores"]["n_through_above_max"], 0)
        self.assertFalse(qa["checks"]["pore_floor_ok"])
        self.assertFalse(qa["checks"]["pore_cap_ok"])
        self.assertFalse(qa["passed"])


class VoronoiBoreCutTests(unittest.TestCase):
    def test_optional_bore_cut_opens_clean_wall(self):
        env = make_demo_envelope(grid_mm=0.40, wall_mm=2.20, nose_slot=True)
        field = env["shell_sdf"].copy()
        origin = [8.4, 18.0, 0.0]
        bore = {
            "origin_mm": origin,
            "axis": [-1.0, 0.0, 0.0],
            "diameter_mm": 3.3,
            "length_mm": 6.0,
            "counterbore_diameter_mm": 5.2,
            "counterbore_depth_mm": 1.6,
            "fillet_mm": 0.18,
        }
        cut = apply_bore_cuts(field, env, [bore])
        inside = [origin[0] - 1.4, origin[1], origin[2]]
        outside = [origin[0] - 1.4, origin[1] + 3.4, origin[2]]
        self.assertGreater(_sample_field(cut, env, inside), 0.0)
        self.assertLess(_sample_field(env["shell_sdf"], env, outside), 0.15)


class VoronoiSmokeBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {}
        for name in (PRESET_PA12S_VAPOR, PRESET_TITANIUM_DMLS, PRESET_TITANIUM_DMLS_LIGHT):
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
        self.assertAlmostEqual(result["preset"]["lip_bead_mm"], 0.0, delta=1e-9, msg=name)

    def test_pa12s_vapor_smoke_shell(self):
        self._assert_printable(PRESET_PA12S_VAPOR)

    def test_titanium_dmls_smoke_shell(self):
        self._assert_printable(PRESET_TITANIUM_DMLS)

    def test_titanium_dmls_light_smoke_shell(self):
        self._assert_printable(PRESET_TITANIUM_DMLS_LIGHT)
        light = self.results[PRESET_TITANIUM_DMLS_LIGHT]
        heavy = self.results[PRESET_TITANIUM_DMLS]
        self.assertTrue(light["mesh"].is_watertight)
        self.assertEqual(light["qa"]["air"]["enclosed_voids"], 0)
        self.assertLess(float(light["mesh"].volume), float(heavy["mesh"].volume))

    def test_titanium_smoke_is_denser_with_thinner_struts(self):
        pa = self.results[PRESET_PA12S_VAPOR]["qa"]
        ti = self.results[PRESET_TITANIUM_DMLS]["qa"]
        self.assertGreater(ti["site_count"], pa["site_count"])
        self.assertGreaterEqual(ti["pores"]["through_pore_count"], pa["pores"]["through_pore_count"])
        pa_strut = pa["pores"]["strut_thickness_mm"]
        ti_strut = ti["pores"]["strut_thickness_mm"]
        self.assertGreater(pa_strut.get("count", 0), 0)
        self.assertGreater(ti_strut.get("count", 0), 0)
        self.assertLess(ti_strut["median"], pa_strut["median"])
        self.assertGreater(ti["pores"]["through_pore_count"], 0)
        self.assertGreater(pa["pores"]["through_pore_count"], 0)

    def test_smoke_build_keeps_nose_open(self):
        result = self.results[PRESET_TITANIUM_DMLS]
        slot = result["envelope"].get("nose_slot_center_mm")
        self.assertIsNotNone(slot)
        self.assertGreater(_sample_field(result["field"], result["envelope"], slot), 0.0)


if __name__ == "__main__":
    unittest.main()
