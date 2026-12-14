"""Deterministic unit and invariant tests for FIRE/STEEL/FORGE."""
import math
import random
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "physics_video"))

from aetherion_physics_fire_steel import (
    FireState, SteelState, advance_char_depth, blackbody_rgb,
    fire_burn_step, heskestad_flame_height, hot_air_refractive_index,
    martensite_fraction, oxide_growth_step, poisson_events,
    steel_newton_cooling, update_forge,
)


class FireSteelForgeTests(unittest.TestCase):
    def test_blackbody_channels_finite_and_bounded(self):
        for t in (1000, 1200, 1800, 3000, 6600, 12000):
            rgb = blackbody_rgb(t)
            self.assertTrue(all(math.isfinite(c) and 0 <= c <= 1 for c in rgb))

    def test_fuel_mass_and_energy(self):
        remaining, hrr, burned = fire_burn_step(1.0, 0.1, 0.0, 1.0, 2.0)
        self.assertAlmostEqual(1.0, remaining + burned)
        self.assertAlmostEqual(hrr * 2.0, burned * 16000.0)

    def test_flame_height_zero(self):
        self.assertEqual(0.0, heskestad_flame_height(0.0, 0.3))

    def test_char_depth_clamps(self):
        self.assertEqual(0.05, advance_char_depth(0.049, 0.01, 10.0))

    def test_hot_air_index_physical_range(self):
        self.assertGreaterEqual(hot_air_refractive_index(1200.0), 1.0)
        self.assertGreater(hot_air_refractive_index(300.0), hot_air_refractive_index(1200.0))

    def test_newton_cooling_exact_solution(self):
        got = steel_newton_cooling(800, 20, 100, 0.1, 2, 460, 0.5)
        tau = 2 * 460 / (100 * 0.1)
        expected = 20 + (800 - 20) * math.exp(-0.5 / tau)
        self.assertAlmostEqual(expected, got, places=12)

    def test_martensite_limits_and_monotonicity(self):
        self.assertEqual(0.0, martensite_fraction(300, 300))
        values = [martensite_fraction(t, 300) for t in (300, 250, 200, 100, 0)]
        self.assertEqual(values, sorted(values))

    def test_oxide_growth_monotonic_and_parabolic(self):
        x0 = 1e-6
        x1 = oxide_growth_step(x0, 1e-12, 1.0, 800)
        x2 = oxide_growth_step(x1, 1e-12, 1.0, 800)
        self.assertGreaterEqual(x1, x0)
        self.assertGreaterEqual(x2, x1)
        self.assertAlmostEqual(x2*x2 - x1*x1, 1e-12)

    def test_poisson_seeded(self):
        self.assertEqual(poisson_events(0, 1, random.Random(1)), 0)
        self.assertEqual(poisson_events(0, 1, random.Random(1)), 0)

    def test_forge_energy_and_fuel_ledger(self):
        fire, steel = FireState(), SteelState()
        result = update_forge(fire, steel, 1/60, random.Random(7))
        self.assertAlmostEqual(0.0, result["energy_ledger_error_j"], places=8)
        self.assertGreaterEqual(fire.fuel_kg, 0.0)
        self.assertGreaterEqual(steel.temp_c, 25.0)

    def test_debug_static_10000_frames_finite(self):
        fire, steel = FireState(), SteelState()
        rng = random.Random(19)
        for _ in range(10_000):
            update_forge(fire, steel, 1/60, rng)
            self.assertTrue(math.isfinite(fire.hrr_kw))
            self.assertTrue(math.isfinite(steel.temp_c))
            self.assertTrue(0.0 <= steel.martensite <= 1.0)


if __name__ == "__main__":
    unittest.main()
