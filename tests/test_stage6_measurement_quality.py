import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import pandas as pd

from gazeaudit.measurement_quality import assess_quality, summarize_blocks


def frame(x=(0.0, 2.0, 4.0), y=None, time=None, **kw):
    n = len(x)
    return pd.DataFrame(
        dict(
            participant=["a"] * n,
            block=["v1"] * n,
            trial=[1] * n,
            time=list(range(n)) if time is None else time,
            x=x,
            y=[0.0] * n if y is None else y,
            **kw,
        )
    )


def audit(s, **kw):
    return assess_quality(s, unit="dva", max_gap=1.5, **kw)


class TestQuality(unittest.TestCase):
    def test_hand_calculation(self):
        r = audit(frame(is_fixation=[True] * 3))
        f = r.fixations.iloc[0]
        self.assertAlmostEqual(f.rms_s2s, 2)
        self.assertAlmostEqual(f.centroid_rms, np.sqrt(8 / 3))
        self.assertAlmostEqual(f.radial_sd, 2)
        self.assertAlmostEqual(f.radial_sem_iid, 2 / np.sqrt(3))
        self.assertEqual(f.bcea68, 0)

    def test_loss_union(self):
        b = audit(frame(x=[np.nan, 1, 2], y=[0, np.nan, 0])).blocks.iloc[0]
        self.assertEqual(b.n_valid, 1)
        self.assertAlmostEqual(b.loss_received_pct, 200 / 3)

    def test_expected_and_absent_stream(self):
        e = pd.DataFrame(
            {
                "participant": ["a", "a", "b"],
                "block": ["v1", "v1", "v2"],
                "trial": [1, 2, 1],
                "expected_samples": [4, 2, 4],
            }
        )
        b = audit(frame(), expected=e).blocks.set_index("participant")
        self.assertEqual(b.loc["a", "loss_expected_pct"], 50)
        self.assertEqual(b.loc["b", "loss_expected_pct"], 100)
        self.assertTrue(np.isnan(b.loc["b", "loss_received_pct"]))

    def test_gaps_and_invalid(self):
        r = audit(
            frame(
                x=[0, 1, np.nan, 20, 21, 100, 101],
                time=[0, 1, 2, 3, 4, 9, 10],
                is_fixation=[True] * 7,
            )
        )
        self.assertEqual(len(r.fixations), 3)
        self.assertTrue((r.fixations.rms_s2s == 1).all())

    def test_label_boundary(self):
        r = audit(
            frame(
                x=[0, 1, 200, 201, 400, 401], is_fixation=[True] * 6, fixation_id=[1, 1, 2, 2, 3, 3]
            )
        )
        self.assertEqual(len(r.fixations), 3)

    def test_missing_id_boundary(self):
        r = audit(frame(x=[0, 1, 2, 3, 4], is_fixation=[True] * 5, fixation_id=[1, 1, None, 1, 1]))
        self.assertEqual(len(r.fixations), 2)

    def test_trial_boundary(self):
        a = frame(x=[0, 1], is_fixation=[True] * 2)
        b = frame(x=[100, 101], is_fixation=[True] * 2)
        b["trial"] = 2
        r = audit(pd.concat([a, b]))
        self.assertEqual(len(r.fixations), 2)
        self.assertEqual(r.blocks.rms_s2s_mean_fixation.iloc[0], 1)

    def test_no_labels_or_targets(self):
        b = audit(frame()).blocks.iloc[0]
        self.assertEqual(b.precision_status, "no_fixation_labels")
        self.assertTrue(np.isnan(b.accuracy_mean_target_error))
        self.assertTrue(np.isnan(b.n_fixations))

    def test_no_valid_fixation(self):
        b = audit(frame(is_fixation=[False] * 3)).blocks.iloc[0]
        self.assertEqual(b.n_fixations, 0)
        self.assertEqual(b.precision_status, "no_eligible_fixations")

    def test_validation_equal_targets(self):
        v = pd.DataFrame(
            dict(
                participant=["a"] * 4,
                block=["v1"] * 4,
                target_id=[1, 1, 1, 2],
                x=[1, 3, 2, 0],
                y=[0, 0, 0, 4],
                target_x=[0] * 4,
                target_y=[0] * 4,
            )
        )
        b = audit(frame(), validation=v).blocks.iloc[0]
        self.assertEqual(b.accuracy_mean_target_error, 3)
        self.assertEqual(b.accuracy_bias_x, 1)
        self.assertEqual(b.accuracy_bias_y, 2)

    def test_moving_reference_rejected(self):
        v = frame().rename(columns={"trial": "target_id"})
        v["target_x"] = [0, 1, 0]
        v["target_y"] = 0
        with self.assertRaises(ValueError):
            audit(frame(), validation=v)

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            audit(frame(time=[0, 0, 1]))

    def test_invalid_expected_rejected(self):
        e = pd.DataFrame(
            {"participant": ["a"], "block": ["v1"], "trial": [1], "expected_samples": [2]}
        )
        with self.assertRaises(ValueError):
            audit(frame(), expected=e)

    def test_explicit_valid(self):
        b = audit(frame(valid=[True, False, True])).blocks.iloc[0]
        self.assertEqual(b.n_invalid, 1)

    def test_equal_participants(self):
        b = pd.DataFrame({"participant": ["a", "a", "b"], "block": [1, 2, 1], "m": [0, 2, 9]})
        self.assertEqual(summarize_blocks(b, ["m"]).iloc[0]["mean"], 5)
        self.assertAlmostEqual(
            summarize_blocks(b, ["m"], participant_balanced=False).iloc[0]["mean"], 11 / 3
        )

    def test_translation_invariance(self):
        a = frame(is_fixation=[True] * 3)
        b = a.copy()
        b.x += 123
        b.y -= 234
        self.assertAlmostEqual(
            audit(a).fixations.centroid_rms.iloc[0], audit(b).fixations.centroid_rms.iloc[0]
        )

    def test_random_oracle(self):
        rng = np.random.default_rng(42)
        a = rng.normal(size=(500, 2))
        s = frame(x=a[:, 0], y=a[:, 1], is_fixation=[True] * 500)
        f = audit(s).fixations.iloc[0]
        self.assertAlmostEqual(f.radial_sd, np.sqrt(a[:, 0].var(ddof=1) + a[:, 1].var(ddof=1)))
        self.assertAlmostEqual(
            f.rms_s2s,
            np.sqrt(
                sum(np.linalg.norm(a[i] - a[i - 1]) ** 2 for i in range(1, len(a))) / (len(a) - 1)
            ),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
