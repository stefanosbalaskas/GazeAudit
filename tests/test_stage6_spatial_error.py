import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from scipy.integrate import quad
from scipy.stats import ncx2, norm

from gazeaudit.spatial_error import (
    circle_probability,
    effect,
    error_covariance,
    gaussian_condition,
    occupancy,
)


class TestSpatial(unittest.TestCase):
    def test_isotropic(self):
        x = np.array([[0, 0], [0.5, 0.4], [2, 1]])
        s = 0.3
        np.testing.assert_allclose(
            circle_probability(x, np.eye(2) * s * s),
            ncx2.cdf(1 / s**2, 2, (x * x).sum(1) / s**2),
            atol=1e-14,
        )

    def test_anisotropic_independent_quad(self):
        for m, c in [
            ([0.2, 0.3], [[0.16, 0.03], [0.03, 0.06]]),
            ([1, -0.4], [[0.04, -0.01], [-0.01, 0.22]]),
            ([1.5, 0.7], [[0.3, 0.09], [0.09, 0.08]]),
        ]:
            c = np.array(c)
            sx = np.sqrt(c[0, 0])
            sy = np.sqrt(c[1, 1] - c[1, 0] ** 2 / c[0, 0])
            slope = c[1, 0] / c[0, 0]

            def f(x, m=m, slope=slope, sx=sx, sy=sy):
                y = np.sqrt(max(0, 1 - x * x))
                mu = m[1] + slope * (x - m[0])
                return norm.pdf(x, m[0], sx) * (norm.cdf((y - mu) / sy) - norm.cdf((-y - mu) / sy))

            truth = quad(f, -1, 1, epsabs=1e-12)[0]
            self.assertAlmostEqual(circle_probability(m, c), truth, places=10)

    def test_rotation(self):
        m = np.array([0.7, 0.1])
        c = np.array([[0.2, 0.04], [0.04, 0.1]])
        r = np.array([[0, -1], [1, 0]])
        self.assertAlmostEqual(
            circle_probability(m, c), circle_probability(r @ m, r @ c @ r.T), places=11
        )

    def test_covariance(self):
        a = np.array([[0.09, 0.02], [0.02, 0.16]])
        b = np.eye(2) * 0.04
        c = error_covariance(4, 2, a, 0.8, b)
        np.testing.assert_allclose(c[:2, :2], a + b)
        np.testing.assert_allclose(c[:2, 2:4], 0.8 * a + b)
        np.testing.assert_allclose(c[:2, 8:10], b)
        self.assertGreater(np.linalg.eigvalsh(c).min(), 0)

    def test_zero_shared(self):
        c = error_covariance(3, 2, np.eye(2) * 0.1, 0.5)
        np.testing.assert_allclose(c[:6, 6:], 0)

    def test_posterior_closed(self):
        m, c = gaussian_condition([2.0, -1.0], [0, 0], np.eye(2) * 2, [0.5, 0], np.eye(2))
        np.testing.assert_allclose(m, [1, -2 / 3])
        np.testing.assert_allclose(c, np.eye(2) * 2 / 3)

    def test_posterior_matrix_identity(self):
        a = error_covariance(3, 2, np.eye(2) * 0.15, 0.4)
        b = error_covariance(3, 2, np.array([[0.1, 0.03], [0.03, 0.08]]), 0.7, np.eye(2) * 0.02)
        x = np.arange(12) / 10
        m, c = gaussian_condition(x, np.zeros(12), a, np.zeros(12), b)
        ref = np.linalg.inv(np.linalg.inv(a) + np.linalg.inv(b))
        np.testing.assert_allclose(c, ref, atol=1e-12)
        np.testing.assert_allclose(m, ref @ np.linalg.solve(b, x), atol=1e-12)

    def test_reject(self):
        for a in [np.zeros((2, 2)), [[1, 2], [0, 1]], [[1, 2], [2, 1]]]:
            with self.assertRaises(ValueError):
                circle_probability([0, 0], a)
        with self.assertRaises(ValueError):
            error_covariance(3, 1, np.eye(2), 1)

    def test_mc(self):
        r = np.random.default_rng(42)
        m = [0.7, 0.1]
        c = [[0.16, 0.05], [0.05, 0.08]]
        p = circle_probability(m, c)
        n = 200000
        obs = occupancy(r.multivariate_normal(m, c, n)).mean()
        self.assertLess(abs(p - obs), 4 * np.sqrt(p * (1 - p) / n))

    def test_effect(self):
        a = np.array([[[1, 1], [0, 1]], [[0, 0], [1, 1]]])
        self.assertEqual(effect(a), 0.25)

    def test_smoothing_equivalence(self):
        # numerical convolution independent of conditional CDF: grid midpoint integration
        m = np.array([0.65, 0.3])
        c = np.array([[0.16, 0.04], [0.04, 0.12]])
        x = np.linspace(-1, 1, 1001)
        dx = x[1] - x[0]
        xx, yy = np.meshgrid(x, x)
        mask = xx * xx + yy * yy <= 1
        points = np.stack([xx[mask], yy[mask]], axis=1) - m
        q = np.exp(-0.5 * np.einsum("ij,jk,ik->i", points, np.linalg.inv(c), points)) / (
            2 * np.pi * np.sqrt(np.linalg.det(c))
        )
        self.assertLess(abs(q.sum() * dx * dx - circle_probability(m, c)), 0.0003)

    def test_narrow_inside(self):
        for sd in (0.0001, 0.001, 0.005, 0.01, 0.03):
            self.assertGreater(
                circle_probability([0.37, 0.1], np.diag([sd**2, (2 * sd) ** 2])), 0.99999
            )

    def test_narrow_boundary(self):
        for sd in (0.0001, 0.001, 0.005):
            p = circle_probability([1.0, 0.0], np.diag([sd**2, (2 * sd) ** 2]))
            self.assertTrue(0.48 < p < 0.501)

    def test_narrow_outside(self):
        self.assertLess(circle_probability([1.2, 0.1], np.diag([0.001**2, 0.002**2])), 1e-10)

    def test_very_correlated(self):
        c = np.array([[0.09, 0.08999], [0.08999, 0.09]])
        m = [0.8, 0.1]
        a = circle_probability(m, c)
        rng = np.random.default_rng(128)
        n = 300000
        b = occupancy(rng.multivariate_normal(m, c, n)).mean()
        self.assertLess(abs(a - b), 4 * np.sqrt(a * (1 - a) / n))


if __name__ == "__main__":
    unittest.main(verbosity=2)
