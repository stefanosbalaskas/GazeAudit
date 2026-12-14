import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import pandas as pd

from gazeaudit.measurement_quality import assess_quality


class ExtraTests(unittest.TestCase):
    def test_gaussian_precision_theory(self):
        n = 20000
        sigma = 0.2
        rng = np.random.default_rng(20261213)
        z = rng.normal(0, sigma, (n, 2))
        s = pd.DataFrame(
            dict(
                participant=1,
                block=1,
                trial=1,
                time=np.arange(n),
                x=z[:, 0],
                y=z[:, 1],
                is_fixation=True,
            )
        )
        f = assess_quality(s, unit="dva", max_gap=1.5).fixations.iloc[0]
        # For independent bivariate normal samples, RMS-S2S -> 2 sigma, radial SD -> sqrt(2) sigma.
        self.assertLess(abs(f.rms_s2s - 2 * sigma), 0.01)
        self.assertLess(abs(f.radial_sd - np.sqrt(2) * sigma), 0.01)

    def test_all_invalid_recording(self):
        s = pd.DataFrame(
            dict(
                participant=1,
                block=1,
                trial=1,
                time=[0, 1],
                x=[np.nan, np.inf],
                y=[0.0, 0.0],
                is_fixation=True,
            )
        )
        r = assess_quality(s, unit="px", max_gap=1.5)
        self.assertEqual(r.blocks.loss_received_pct.iloc[0], 100)
        self.assertTrue(r.fixations.empty)

    def test_no_valid_target(self):
        s = pd.DataFrame(
            dict(participant=1, block=1, trial=1, time=[0, 1], x=[0.0, 1.0], y=[0.0, 0.0])
        )
        v = pd.DataFrame(
            dict(
                participant=[1],
                block=[1],
                target_id=[1],
                x=[np.nan],
                y=[1.0],
                target_x=[0.0],
                target_y=[0.0],
            )
        )
        r = assess_quality(s, unit="px", max_gap=1.5, validation=v)
        self.assertEqual(r.blocks.n_valid_targets.iloc[0], 0)
        self.assertEqual(r.blocks.accuracy_status.iloc[0], "unavailable")

    def test_no_cross_block(self):
        s = pd.DataFrame(
            dict(
                participant=1,
                block=[1, 1, 2, 2],
                trial=1,
                time=[0, 1, 0, 1],
                x=[0.0, 1.0, 100.0, 101.0],
                y=0.0,
                is_fixation=True,
            )
        )
        r = assess_quality(s, unit="px", max_gap=1.5)
        self.assertEqual(len(r.fixations), 2)
        self.assertTrue((r.fixations.rms_s2s == 1).all())

    def test_no_mutation(self):
        s = pd.DataFrame(
            dict(
                participant=1,
                block=1,
                trial=1,
                time=[1, 0],
                x=[0.0, 1.0],
                y=[0.0, 0.0],
                is_fixation=True,
            )
        )
        before = s.copy(deep=True)
        assess_quality(s, unit="px", max_gap=1.5)
        pd.testing.assert_frame_equal(s, before)

    def test_invalid_unit_or_gap(self):
        s = pd.DataFrame(
            dict(participant=1, block=1, trial=1, time=[0, 1], x=[0.0, 1.0], y=[0.0, 0.0])
        )
        for unit, gap in [("", 1.5), ("px", 0), ("px", np.nan)]:
            with self.assertRaises(ValueError):
                assess_quality(s, unit=unit, max_gap=gap)

    def test_nonlinear_moving_target_rejected(self):
        s = pd.DataFrame(
            dict(participant=1, block=1, trial=1, time=[0, 1], x=[0.0, 1.0], y=[0.0, 0.0])
        )
        v = pd.DataFrame(
            dict(
                participant=[1, 1],
                block=[1, 1],
                target_id=[1, 1],
                x=[0.0, 1.0],
                y=[0.0, 0.0],
                target_x=[0.0, 0.0],
                target_y=[0.0, 1.0],
            )
        )
        with self.assertRaises(ValueError):
            assess_quality(s, unit="px", max_gap=1.5, validation=v)

    def test_reference_unmatched_block_rejected(self):
        s = pd.DataFrame(
            dict(participant=1, block=1, trial=1, time=[0, 1], x=[0.0, 1.0], y=[0.0, 0.0])
        )
        v = pd.DataFrame(
            dict(
                participant=[1],
                block=[2],
                target_id=[1],
                x=[1.0],
                y=[1.0],
                target_x=[0.0],
                target_y=[0.0],
            )
        )
        with self.assertRaises(ValueError):
            assess_quality(s, unit="px", max_gap=1.5, validation=v)


if __name__ == "__main__":
    unittest.main(verbosity=2)
