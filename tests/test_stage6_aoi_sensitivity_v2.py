import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import pandas as pd
from scipy.stats import ncx2

from gazeaudit.aoi_sensitivity_v2 import BlockError, linear_circle_sensitivity, paired_weights


class TestLinear(unittest.TestCase):
    def setUp(self):
        self.s = pd.DataFrame(
            {
                "participant": ["a"] * 5 + ["b"] * 4,
                "block": ["1"] * 9,
                "trial": ["a0"] * 2 + ["a1"] * 3 + ["b0"] * 2 + ["b1"] * 2,
                "tick": [0, 2, 0, 1, 3, 0, 1, 0, 1],
                "condition": [0, 0, 1, 1, 1, 0, 0, 1, 1],
                "cell": [1] * 9,
                "x": [0, 0.2, 1.1, 1.3, 1.4, 0.1, 0.3, 1.2, 1.3],
                "y": [0] * 9,
            }
        )
        self.s["weight"] = paired_weights(self.s, cell_columns=["cell"])
        self.models = {
            k: BlockError((0, 0), np.eye(2) * 0.09, np.eye(2) * 0.04, 0.7)
            for k in [("a", "1"), ("b", "1")]
        }

    def run_audit(self, s=None, m=None, **kw):
        return linear_circle_sensitivity(
            self.s if s is None else s, self.models if m is None else m, radius=1, unit="dva", **kw
        )

    def test_weights(self):
        np.testing.assert_allclose(
            self.s.weight, [-0.25, -0.25, 1 / 6, 1 / 6, 1 / 6, -0.25, -0.25, 0.25, 0.25]
        )
        self.assertAlmostEqual(self.s.weight.sum(), 0)

    def test_hard(self):
        self.assertAlmostEqual(self.run_audit(draws=10).hard_effect, -1)

    def test_analytic(self):
        r = self.run_audit(draws=10)
        p = ncx2.cdf(1 / 0.13, 2, self.s.x.to_numpy() ** 2 / 0.13)
        np.testing.assert_allclose(r.membership_probability, p, atol=1e-14)
        self.assertAlmostEqual(r.analytic_effect, p @ self.s.weight)

    def test_mc(self):
        r = self.run_audit(draws=50000, batch_size=1000)
        self.assertLess(abs(r.draw_effects.mean() - r.analytic_effect), 4 * r.mcse_mean)

    def test_batch(self):
        a = self.run_audit(draws=107, batch_size=1)
        b = self.run_audit(draws=107, batch_size=32)
        np.testing.assert_array_equal(a.draw_effects, b.draw_effects)

    def test_reorder(self):
        a = self.run_audit(draws=100)
        s = self.s.sample(frac=1, random_state=1)
        b = self.run_audit(s, draws=100)
        np.testing.assert_array_equal(a.draw_effects, b.draw_effects)
        np.testing.assert_allclose(b.membership_probability, a.membership_probability[s.index])

    def test_missing_model(self):
        with self.assertRaises(ValueError):
            self.run_audit(m={})

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.run_audit(pd.concat([self.s, self.s.iloc[:1]]))

    def test_nan(self):
        s = self.s.copy()
        s.loc[0, "x"] = np.nan
        with self.assertRaises(ValueError):
            self.run_audit(s)

    def test_tick(self):
        s = self.s.copy()
        s["tick"] = s.tick.astype(float)
        s.loc[0, "tick"] = 0.5
        with self.assertRaises(ValueError):
            self.run_audit(s)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            paired_weights(self.s.iloc[2:], cell_columns=["cell"])

    def test_covariance(self):
        m = {k: BlockError((0, 0), np.eye(2), np.diag([-1e-8, 0])) for k in self.models}
        with self.assertRaises(ValueError):
            self.run_audit(m=m)

    def test_nonconstant_trial(self):
        s = self.s.copy()
        s.loc[0, "condition"] = 1
        with self.assertRaises(ValueError):
            paired_weights(s, cell_columns=["cell"])

    def test_scope(self):
        self.assertIn("not a confidence", self.run_audit(draws=2).interval_scope)

    def test_weight_unequal_cells(self):
        s = self.s.copy()
        extra = s.iloc[:5].copy()
        extra["cell"] = 2
        extra["trial"] += "x"
        s = pd.concat([s, extra])
        w = paired_weights(s, cell_columns=["cell"])
        self.assertAlmostEqual(np.abs(w[s.participant == "a"]).sum(), 1)
        self.assertAlmostEqual(np.abs(w[s.participant == "b"]).sum(), 1)


class TestJointCovariance(unittest.TestCase):
    def test_dense_reference_variance(self):
        # Independent dense joint-normal simulation: two trials, unequal tick gaps,
        # shared block offset and anisotropic within-trial errors.
        s = pd.DataFrame(
            dict(
                participant=["a"] * 4,
                block=["b"] * 4,
                trial=["0", "0", "1", "1"],
                tick=[0, 3, 0, 1],
                x=[0.75, 0.85, 1.15, 1.25],
                y=[0.1, -0.1, 0.1, -0.1],
                weight=[-0.5, -0.5, 0.5, 0.5],
            )
        )
        a = np.array([[0.09, 0.025], [0.025, 0.06]])
        b = np.array([[0.04, 0], [0, 0.02]])
        rho = 0.8
        q = linear_circle_sensitivity(
            s,
            {("a", "b"): BlockError((0.1, -0.05), a, b, rho)},
            radius=1,
            unit="dva",
            draws=50000,
            batch_size=500,
            seed=12,
        )
        cov = np.zeros((8, 8))
        for i in range(4):
            for j in range(4):
                cov[2 * i : 2 * i + 2, 2 * j : 2 * j + 2] = b + (
                    a * rho ** abs(s.tick[i] - s.tick[j]) if s.trial[i] == s.trial[j] else 0
                )
        rng = np.random.default_rng(2026)
        e = rng.multivariate_normal(np.tile([0.1, -0.05], 4), cov, 100000).reshape(-1, 4, 2)
        z = s[["x", "y"]].to_numpy() - e
        d = (np.sum(z * z, axis=2) <= 1) @ s.weight.to_numpy()
        self.assertLess(
            abs(q.draw_effects.mean() - d.mean()),
            4 * np.sqrt(q.draw_effects.var() / 50000 + d.var() / 100000),
        )
        self.assertLess(abs(q.draw_effects.std() / d.std() - 1), 0.025)


if __name__ == "__main__":
    unittest.main()
