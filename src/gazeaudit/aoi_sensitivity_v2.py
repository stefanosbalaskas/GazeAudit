"""Linear circular-AOI sensitivity under declared grouped Gaussian perturbations.

This is not a latent-gaze posterior or a population confidence interval.
Coordinates, AOI radius and model parameters must use the same Cartesian unit.
Only finite observations with explicit weights enter; loss is assessed separately.
"""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .spatial_error import circle_probability


@dataclass(frozen=True)
class BlockError:
    bias: tuple[float, float]
    within_cov: object
    shared_cov: object
    rho: float = 0.0


@dataclass(frozen=True)
class LinearSensitivity:
    hard_effect: float
    analytic_effect: float
    draw_effects: np.ndarray
    membership_probability: np.ndarray
    interval: tuple[float, float]
    mcse_mean: float
    probability_negative: float
    n_observations: int
    coordinate_unit: str
    interval_scope: str = "declared perturbation sensitivity; not a confidence or credible interval"


def _matrix(value, *, positive):
    a = np.array(value, dtype=float, copy=True)
    if a.shape != (2, 2) or not np.isfinite(a).all() or not np.array_equal(a, a.T):
        raise ValueError("covariance must be finite and symmetric 2x2")
    ev, q = np.linalg.eigh(a)
    if ev[0] < 0 or (positive and ev[0] <= 0):
        raise ValueError("invalid covariance eigenvalues")
    return a, q @ np.diag(np.sqrt(ev))


def paired_weights(samples, *, cell_columns, condition="condition"):
    """Equal participants, equal cells, equal trials per condition (exactly one),
    equal finite scheduled samples per trial; condition 1 minus condition 0.
    Caller must supply the already-declared finite complete matched-cell table.
    """
    cell_columns = list(cell_columns)
    if (
        not cell_columns
        or len(set(cell_columns)) != len(cell_columns)
        or set(cell_columns) & {"participant", "trial", condition}
    ):
        raise ValueError("declare distinct matched-cell columns")
    cols = ["participant", "trial", condition] + cell_columns
    if (
        not isinstance(samples, pd.DataFrame)
        or not set(cols) <= set(samples)
        or samples.empty
        or samples[cols].isna().any().any()
    ):
        raise ValueError("complete matched-cell identities required")
    if not samples[condition].isin([0, 1]).all():
        raise ValueError("condition must be 0 or 1")
    meta = samples[cols].drop_duplicates()
    if meta.duplicated(["participant", "trial"]).any():
        raise ValueError("trial identity changes condition or cell")
    cell_keys = ["participant"] + cell_columns
    if (
        not (meta.groupby(cell_keys, observed=True).size() == 2).all()
        or not (meta.groupby(cell_keys, observed=True)[condition].nunique() == 2).all()
    ):
        raise ValueError("each matched cell must have one trial per condition")
    n_cells = meta[cell_keys].drop_duplicates().groupby("participant", observed=True).size()
    n_rows = (
        samples.groupby(["participant", "trial"], observed=True)[condition]
        .transform("size")
        .to_numpy(float)
    )
    scale = samples.participant.map(n_cells).to_numpy(float) * len(n_cells) * n_rows
    return (2 * samples[condition].to_numpy(float) - 1) / scale


def linear_circle_sensitivity(
    samples, models: Mapping, *, radius, unit, draws=2000, batch_size=32, seed=0, interval=0.95
):
    """Inputs: participant, block, trial (nonempty string identifiers), tick
    (integer scheduled sampling index within trial), x, y, weight. Model keys
    are exact (participant, block) tuples. AR(1) correlation across a gap of d
    ticks is rho**d. Trials reset the AR process; offsets are shared across the
    block. Blocks are independent by assumption. Fixed weights define the
    finite-sample linear estimand. No population inference or imputation.
    """
    cols = ["participant", "block", "trial", "tick", "x", "y", "weight"]
    if (
        not isinstance(samples, pd.DataFrame)
        or not set(cols) <= set(samples)
        or samples.empty
        or samples[cols].isna().any().any()
    ):
        raise ValueError("finite complete input and explicit identities required")
    if (
        not isinstance(unit, str)
        or not unit.strip()
        or not np.isfinite(radius)
        or radius <= 0
        or not 0 < interval < 1
    ):
        raise ValueError("invalid unit, radius or interval")
    if (
        type(draws) is not int
        or draws < 2
        or type(batch_size) is not int
        or batch_size < 1
        or type(seed) is not int
        or seed < 0
    ):
        raise ValueError("invalid Monte Carlo settings")
    for k in cols[:3]:
        if not all(isinstance(v, str) and v for v in samples[k]):
            raise ValueError("identifiers must be nonempty strings")
    tick = pd.to_numeric(samples.tick, errors="raise").to_numpy(float)
    if (
        not np.isfinite(tick).all()
        or np.any(tick < 0)
        or np.any(tick != np.floor(tick))
        or np.any(tick >= 2**53)
    ):
        raise ValueError("ticks must be exact nonnegative integers")
    s = samples[cols].copy()
    s["tick"] = tick.astype(np.int64)
    s["_row"] = np.arange(len(s))
    s[["x", "y", "weight"]] = s[["x", "y", "weight"]].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(s[["x", "y", "weight"]].to_numpy(float)).all():
        raise ValueError("nonfinite coordinates or weights")
    if s.duplicated(cols[:4]).any():
        raise ValueError("duplicate scheduled tick")
    if (
        s[["participant", "trial", "block"]]
        .drop_duplicates()
        .duplicated(["participant", "trial"])
        .any()
    ):
        raise ValueError("trial spans multiple blocks; segment explicitly before use")
    s = s.sort_values(cols[:4], kind="stable").reset_index(drop=True)
    groups = list(s.groupby(cols[:2], sort=True, observed=True))
    if not isinstance(models, Mapping) or set(models) != {key for key, _ in groups}:
        raise ValueError("model keys must exactly match observed blocks")
    coords = s[["x", "y"]].to_numpy(float)
    w = s.weight.to_numpy(float)
    hard = float(w @ (np.sum(coords**2, axis=1) <= radius**2))
    prob = np.empty(len(s))
    blocks = []
    root = np.random.SeedSequence(seed)
    for key, g in groups:
        model = models[key]
        if not isinstance(model, BlockError) or not np.isfinite(model.rho) or abs(model.rho) >= 1:
            raise ValueError("invalid block model or rho")
        bias = np.asarray(model.bias, float)
        if bias.shape != (2,) or not np.isfinite(bias).all():
            raise ValueError("invalid bias")
        a, la = _matrix(model.within_cov, positive=True)
        b, lb = _matrix(model.shared_cov, positive=False)
        ix = g.index.to_numpy()
        prob[ix] = circle_probability(coords[ix] - bias, a + b, radius)
        trial_groups = []
        for _, t in g.groupby("trial", sort=True, observed=True):
            ids = t.index.to_numpy()
            gaps = np.diff(t.tick.to_numpy())
            ar = model.rho**gaps
            trial_groups.append(
                (ids, ar, np.sqrt(1 - ar**2), np.random.default_rng(root.spawn(1)[0]))
            )
        blocks.append((bias, la, lb, trial_groups, np.random.default_rng(root.spawn(1)[0])))
    analytic = float(w @ prob)
    effects = np.zeros(draws)
    # Separate RNG stream for each block and trial: draw-major ordering is
    # unchanged by batch size. Memory scales with largest trial, not all rows.
    for start in range(0, draws, batch_size):
        stop = min(draws, start + batch_size)
        n = stop - start
        out = np.zeros(n)
        for bias, la, lb, trials, brng in blocks:
            offset = brng.standard_normal((n, 2)) @ lb.T
            for ids, ar, innov_scale, trng in trials:
                z = trng.standard_normal((n, len(ids), 2)) @ la.T
                if np.any(ar):
                    for j in range(1, len(ids)):
                        z[:, j] = ar[j - 1] * z[:, j - 1] + innov_scale[j - 1] * z[:, j]
                shifted = coords[ids][None, :, :] - bias - offset[:, None, :] - z
                membership = np.sum(shifted**2, axis=2) <= radius**2
                # Fixed sample summation order independent of the batch size.
                out += np.sum(membership * w[ids][None, :], axis=1)
        effects[start:stop] = out
    q = np.quantile(effects, [(1 - interval) / 2, (1 + interval) / 2])
    inverse = np.argsort(s._row.to_numpy())
    return LinearSensitivity(
        hard,
        analytic,
        effects,
        prob[inverse],
        tuple(map(float, q)),
        float(effects.std(ddof=1) / np.sqrt(draws)),
        float(np.mean(effects < 0)),
        len(s),
        unit,
    )
