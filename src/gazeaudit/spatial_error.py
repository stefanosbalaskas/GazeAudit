"""Development candidate: declared Gaussian sensitivity, not automatic correction."""

from functools import lru_cache

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.linalg import cho_factor, cho_solve
from scipy.special import ndtr
from scipy.stats import ncx2


@lru_cache(None)
def nodes(order):
    z, w = leggauss(order)
    t = z * np.pi / 2
    return np.sin(t), np.cos(t), w * np.pi / 2


def circle_probability(mean, covariance, radius=1.0, order=64):
    """Probability of circular membership for a supplied Gaussian distribution."""
    m = np.asarray(mean, float)
    c = np.asarray(covariance, float)
    if (
        m.ndim < 1
        or m.shape[-1] != 2
        or c.ndim < 2
        or c.shape[-2:] != (2, 2)
        or not np.isfinite(m).all()
        or not np.isfinite(c).all()
        or not np.isfinite(radius)
        or radius <= 0
    ):
        raise ValueError("invalid inputs")
    if not np.allclose(c, np.swapaxes(c, -1, -2), rtol=0, atol=1e-12) or np.any(
        np.linalg.eigvalsh(c) <= 0
    ):
        raise ValueError("covariance must be symmetric positive definite")
    if np.all(c[..., 0, 1] == 0) and np.all(c[..., 0, 0] == c[..., 1, 1]):
        s = c[..., 0, 0]
        return ncx2.cdf(radius**2 / s, 2, np.sum(m * m, axis=-1) / s)
    if not isinstance(order, int) or order < 32:
        raise ValueError("quadrature order must be integer >=32")
    # Standardize x before integration. Fixed spatial nodes can miss a very narrow Gaussian.
    s, ct, w = nodes(order)
    sx = np.sqrt(c[..., 0, 0])
    sy = np.sqrt(c[..., 1, 1] - c[..., 0, 1] ** 2 / c[..., 0, 0])
    slope = c[..., 0, 1] / sx
    lo = np.maximum(-12.0, (-radius - m[..., 0]) / sx)
    hi = np.minimum(12.0, (radius - m[..., 0]) / sx)
    half = np.maximum(0, (hi - lo) / 2)
    mid = np.where(hi > lo, (hi + lo) / 2, 0.0)
    z = mid[..., None] + half[..., None] * s
    x = m[..., 0, None] + sx[..., None] * z
    y = np.sqrt(np.maximum(0, radius**2 - x * x))
    cy = m[..., 1, None] + slope[..., None] * z
    upper = (y - cy) / sy[..., None]
    lower = (-y - cy) / sy[..., None]
    p = np.where(lower > 0, ndtr(-lower) - ndtr(-upper), ndtr(upper) - ndtr(lower))
    result = np.clip(
        np.sum(np.exp(-z * z / 2) / np.sqrt(2 * np.pi) * p * (half[..., None] * ct * w), axis=-1),
        0,
        1,
    )
    # Extreme conditional concentration or a very steep integrand: adaptive quadrature
    # with breakpoints at intersections between conditional mean and the circle.
    # This path is scalar and deliberately not advertised as a high-throughput API.
    shape = np.broadcast_shapes(m.shape[:-1], c.shape[:-2])
    mb = np.broadcast_to(m, shape + (2,))
    cb = np.broadcast_to(c, shape + (2, 2))
    extreme = np.broadcast_to(
        (sy / radius < 0.06) | (np.abs(c[..., 0, 1]) / np.sqrt(c[..., 0, 0] * c[..., 1, 1]) > 0.95),
        shape,
    )
    # Also handle cases where x is extremely concentrated relative to radius,
    # especially on its boundary.
    extreme = extreme | np.broadcast_to(sx / radius < 0.06, shape)
    if np.any(extreme):
        from scipy.integrate import quad

        result = np.array(result, copy=True)
        flat = result.reshape(-1)
        mf = mb.reshape(-1, 2)
        cf = cb.reshape(-1, 2, 2)
        for i in np.flatnonzero(extreme.ravel()):
            mx, my = mf[i]
            cv = cf[i]
            xs = np.sqrt(cv[0, 0])
            ys = np.sqrt(cv[1, 1] - cv[0, 1] ** 2 / cv[0, 0])
            slope = cv[0, 1] / xs
            a = max(-12.0, (-radius - mx) / xs)
            b = min(12.0, (radius - mx) / xs)
            if b <= a:
                flat[i] = 0
                continue
            # (mx+xs*z)^2+(my+slope*z)^2=R^2; roots help resolve narrow transitions.
            roots = np.roots(
                [
                    xs * xs + slope * slope,
                    2 * (mx * xs + my * slope),
                    mx * mx + my * my - radius * radius,
                ]
            )
            pts = [v for v in [-6, -3, 0, 3, 6] if a < v < b]
            pts.extend(float(r.real) for r in roots if abs(r.imag) < 1e-10 and a < r.real < b)

            def integrand(t, mx=mx, xs=xs, my=my, slope=slope, ys=ys):
                xx = mx + xs * t
                yy = np.sqrt(max(0, radius**2 - xx * xx))
                mu = my + slope * t
                u = (yy - mu) / ys
                lower_bound = (-yy - mu) / ys
                prob = (
                    ndtr(-lower_bound) - ndtr(-u)
                    if lower_bound > 0
                    else ndtr(u) - ndtr(lower_bound)
                )
                return np.exp(-t * t / 2) / np.sqrt(2 * np.pi) * prob

            flat[i] = np.clip(
                quad(
                    integrand, a, b, points=sorted(set(pts)), epsabs=1e-10, epsrel=1e-9, limit=250
                )[0],
                0,
                1,
            )
    return result


def error_covariance(n_per_trial, n_trials, within_cov, rho=0.0, shared_cov=None):
    """Stationary marginal AR(1) within trial, shared block offset across trials."""
    a = np.asarray(within_cov, float)
    b = np.zeros((2, 2)) if shared_cov is None else np.asarray(shared_cov, float)
    if (
        not all(isinstance(n, int) and n > 0 for n in (n_per_trial, n_trials))
        or not np.isfinite(rho)
        or abs(rho) >= 1
    ):
        raise ValueError("invalid design")
    for c in (a, b):
        if (
            c.shape != (2, 2)
            or not np.isfinite(c).all()
            or not np.allclose(c, c.T)
            or np.min(np.linalg.eigvalsh(c)) < -1e-12
        ):
            raise ValueError("invalid covariance")
    if np.min(np.linalg.eigvalsh(a)) <= 0:
        raise ValueError("within-trial covariance must be PD")
    t = np.arange(n_per_trial)
    temporal = rho ** np.abs(t[:, None] - t[None, :])
    n = n_per_trial * n_trials
    return np.kron(np.kron(np.eye(n_trials), temporal), a) + np.kron(np.ones((n, n)), b)


def gaussian_condition(observed, prior_mean, prior_cov, error_bias, error_cov):
    """Proper Gaussian latent posterior under independent additive error and specified prior."""
    y = np.asarray(observed, float)
    mu = np.asarray(prior_mean, float)
    v = np.asarray(prior_cov, float)
    e = np.asarray(error_cov, float)
    b = np.asarray(error_bias, float)
    d = mu.size
    if (
        mu.shape != (d,)
        or b.shape != (d,)
        or y.shape[-1] != d
        or v.shape != (d, d)
        or e.shape != (d, d)
        or not all(np.isfinite(a).all() for a in (y, mu, v, e, b))
    ):
        raise ValueError("invalid posterior inputs")
    for a in (v, e):
        if not np.allclose(a, a.T) or np.min(np.linalg.eigvalsh(a)) <= 0:
            raise ValueError("covariance must be PD")
    k = cho_solve(cho_factor(v + e), v).T
    cov = v - k @ v
    cov = (cov + cov.T) / 2
    return mu + (y - mu - b) @ k.T, cov


def occupancy(points, radius=1.0):
    return np.sum(np.asarray(points) ** 2, axis=-1) <= radius**2


def effect(membership):
    """Participant-balanced contrast; shape (...,P,2,T)."""
    v = np.asarray(membership, float).mean(axis=-1)
    return (v[..., 1] - v[..., 0]).mean(axis=-1)
