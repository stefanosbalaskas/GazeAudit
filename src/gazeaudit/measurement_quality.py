"""Measurement quality for explicitly identified recording streams and validation targets.

No implicit calibration blocks, interpolation, fixation detector or unit conversion.
Coordinates must be in a declared common Cartesian unit (px, dva, etc.).
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class QualityResult:
    blocks: pd.DataFrame
    fixations: pd.DataFrame
    validation_targets: pd.DataFrame


KEY = ["participant", "block"]
STREAM = KEY + ["trial"]


def _check(frame, cols):
    if not isinstance(frame, pd.DataFrame) or not set(cols) <= set(frame.columns):
        raise ValueError(f"required columns: {cols}")
    if frame.empty or frame[KEY].isna().any().any():
        raise ValueError("empty input or missing participant/block")


def _numbers(frame, cols):
    return frame[cols].apply(pd.to_numeric, errors="raise").to_numpy(float, na_value=np.nan)


def _group_rows(frame, keys):
    return frame.groupby(keys, sort=False, dropna=False, observed=True)


def assess_quality(
    samples, *, unit, max_gap, expected=None, validation=None, min_fixation_samples=2
):
    """Return block and fixation tables; timestamps and max_gap use same unit.

    samples: participant, block, trial, time, x, y; optional is_fixation (bool,
    missing = not labelled), fixation_id (optional boundary), valid (bool).
    expected: optional one row/stream, expected_samples explicit scheduled count.
    validation: independent stationary target samples with participant, block,
    target_id (presentation ID), x,y,target_x,target_y; optional valid bool.
    Labelled fixation runs break at invalid samples, non-fixations, changed ID,
    trial boundary or gaps > max_gap. Equal weight across eligible runs.
    Unknown quality stays NaN, not zero. SEM is descriptive IID formula only.
    """
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("declare coordinate unit")
    if not np.isfinite(max_gap) or max_gap <= 0:
        raise ValueError("declare positive max_gap")
    if not isinstance(min_fixation_samples, int) or min_fixation_samples < 2:
        raise ValueError("minimum samples >=2")
    _check(samples, STREAM + ["time", "x", "y"])
    if samples[STREAM].isna().any().any():
        raise ValueError("missing stream identity")
    s = samples.copy()
    xy = _numbers(s, ["x", "y"])
    t = _numbers(s, ["time"]).ravel()
    if not np.isfinite(t).all():
        raise ValueError("nonfinite timestamp")
    s["_time"] = t
    s["_x"] = xy[:, 0]
    s["_y"] = xy[:, 1]
    valid = np.isfinite(xy).all(axis=1)
    if "valid" in s:
        if not pd.api.types.is_bool_dtype(s.valid):
            raise ValueError("valid must be boolean")
        valid &= s.valid.fillna(False).to_numpy(bool)
    s["_valid"] = valid
    labelled = "is_fixation" in s
    if labelled and not pd.api.types.is_bool_dtype(s.is_fixation):
        raise ValueError("is_fixation must be boolean")
    if "fixation_id" in s and not labelled:
        raise ValueError("fixation_id requires is_fixation")
    exp = {}
    if expected is not None:
        _check(expected, STREAM + ["expected_samples"])
        if expected[STREAM].isna().any().any() or expected.duplicated(STREAM).any():
            raise ValueError("invalid expected stream keys")
        for row in expected[STREAM + ["expected_samples"]].itertuples(index=False, name=None):
            v = float(row[-1])
            if not np.isfinite(v) or v < 1 or v != int(v):
                raise ValueError("expected_samples must be positive integer")
            exp[tuple(row[:-1])] = int(v)
        if not set(map(tuple, s[STREAM].drop_duplicates().to_numpy())).issubset(exp):
            raise ValueError("expected schedule missing received stream")
    streams = []
    fixes = []
    for key, g in _group_rows(s, STREAM):
        g = g.sort_values("_time", kind="stable")
        time = g._time.to_numpy()
        dt = np.diff(time)
        if np.any(dt <= 0):
            raise ValueError(f"duplicate timestamp in stream {key}")
        v = g._valid.to_numpy(bool)
        n = len(g)
        e = exp.get(key)
        if e is not None and n > e:
            raise ValueError("received exceeds expected count")
        streams.append(
            dict(
                zip(STREAM, key, strict=True),
                n_received=n,
                n_valid=int(v.sum()),
                n_expected=e,
                n_gap=int((dt > max_gap).sum()),
            )
        )
        if not labelled:
            continue
        active = g.is_fixation.fillna(False).to_numpy(bool) & v
        boundary = np.r_[True, (dt > max_gap) | (~active[:-1])]
        if "fixation_id" in g:
            ids = g.fixation_id.astype("string")
            active &= ids.notna().to_numpy()
            same = ids.eq(ids.shift()).fillna(False).to_numpy(bool)
            boundary |= ~same
        starts = np.flatnonzero(active & boundary)
        # Missing IDs or invalid samples must also split following run.
        starts = np.flatnonzero(active & (boundary | np.r_[True, ~active[:-1]]))
        ends = np.flatnonzero(active & np.r_[~active[1:] | boundary[1:], True]) + 1
        if len(starts) != len(ends):
            raise RuntimeError("fixation segmentation failure")
        coords = g[["_x", "_y"]].to_numpy()
        for j, (lo, hi) in enumerate(zip(starts, ends, strict=True)):
            a = coords[lo:hi]
            k = len(a)
            if k < min_fixation_samples:
                continue
            centered = a - a.mean(axis=0)
            ss = float(np.sum(centered**2))
            cov = np.cov(a, rowvar=False, ddof=1)
            sd = np.sqrt(ss / (k - 1))
            rms = np.sqrt(np.mean(np.sum(np.diff(a, axis=0) ** 2, axis=1)))
            bcea = 2 * np.pi * (-np.log(1 - 0.68)) * np.sqrt(max(0, float(np.linalg.det(cov))))
            fixes.append(
                dict(
                    zip(STREAM, key, strict=True),
                    run=j + 1,
                    n_samples=k,
                    start=time[lo],
                    end=time[hi - 1],
                    rms_s2s=rms,
                    centroid_rms=np.sqrt(ss / k),
                    radial_sd=sd,
                    radial_sem_iid=sd / np.sqrt(k),
                    bcea68=bcea,
                )
            )
    if expected is not None:
        received = {tuple(r[k] for k in STREAM) for r in streams}
        for key, e in exp.items():
            if key not in received:
                streams.append(
                    dict(
                        zip(STREAM, key, strict=True),
                        n_received=0,
                        n_valid=0,
                        n_expected=e,
                        n_gap=0,
                    )
                )
    st = pd.DataFrame(streams)
    fcols = STREAM + [
        "run",
        "n_samples",
        "start",
        "end",
        "rms_s2s",
        "centroid_rms",
        "radial_sd",
        "radial_sem_iid",
        "bcea68",
    ]
    f = pd.DataFrame(fixes, columns=fcols)
    b = (
        st.groupby(KEY, sort=False, observed=True)[["n_received", "n_valid", "n_gap"]]
        .sum()
        .reset_index()
    )
    b["n_invalid"] = b.n_received - b.n_valid
    b["loss_received_pct"] = 100 * b.n_invalid / b.n_received.replace(0, np.nan)
    b["n_expected"] = np.nan
    b["loss_expected_pct"] = np.nan
    if expected is not None:
        e = (
            st.groupby(KEY, sort=False, observed=True)
            .n_expected.sum()
            .rename("expected")
            .reset_index()
        )
        b = b.merge(e, on=KEY, validate="one_to_one")
        b["n_expected"] = b.pop("expected")
        b["loss_expected_pct"] = 100 * (b.n_expected - b.n_valid) / b.n_expected
    metrics = ["rms_s2s", "centroid_rms", "radial_sd", "radial_sem_iid", "bcea68"]
    fm = (
        f.groupby(KEY, sort=False, observed=True)[metrics]
        .mean()
        .reset_index()
        .rename(columns={m: m + "_mean_fixation" for m in metrics})
    )
    cnt = f.groupby(KEY, sort=False, observed=True).size().rename("n_fixations").reset_index()
    b = b.merge(fm, on=KEY, how="left", validate="one_to_one").merge(
        cnt, on=KEY, how="left", validate="one_to_one"
    )
    b["n_fixations"] = b.n_fixations.fillna(0).astype(int) if labelled else np.nan
    b["precision_status"] = (
        np.where(b.n_fixations > 0, "available", "no_eligible_fixations")
        if labelled
        else "no_fixation_labels"
    )
    vt = (
        validation_accuracy(validation)
        if validation is not None
        else pd.DataFrame(columns=KEY + ["target_id", "n_valid", "error", "bias_x", "bias_y"])
    )
    av = (
        vt.groupby(KEY, sort=False, observed=True)
        .agg(
            accuracy_mean_target_error=("error", "mean"),
            accuracy_max_target_error=("error", "max"),
            accuracy_bias_x=("bias_x", "mean"),
            accuracy_bias_y=("bias_y", "mean"),
            n_valid_targets=("error", "count"),
        )
        .reset_index()
    )
    if not av.empty and not set(map(tuple, av[KEY].to_numpy())).issubset(
        set(map(tuple, b[KEY].to_numpy()))
    ):
        raise ValueError("validation block has no recording/schedule match")
    b = b.merge(av, on=KEY, how="left", validate="one_to_one")
    b["accuracy_status"] = np.where(
        b.n_valid_targets.fillna(0) > 0, "target_reference", "unavailable"
    )
    b["coordinate_unit"] = unit
    return QualityResult(b, f, vt)


def validation_accuracy(validation):
    """Equal target-presentation weighting, Euclidean centroid error, not task tracking."""
    _check(validation, KEY + ["target_id", "x", "y", "target_x", "target_y"])
    if validation.target_id.isna().any():
        raise ValueError("missing validation target ID")
    rows = []
    for key, g in _group_rows(validation, KEY + ["target_id"]):
        z = _numbers(g, ["x", "y", "target_x", "target_y"])
        target = z[:, 2:]
        if not np.isfinite(target).all() or not np.all(target == target[0]):
            raise ValueError("target must be finite and stationary per presentation")
        v = np.isfinite(z[:, :2]).all(axis=1)
        if "valid" in g:
            if not pd.api.types.is_bool_dtype(g.valid):
                raise ValueError("valid must be boolean")
            v &= g.valid.fillna(False).to_numpy(bool)
        delta = z[v, :2].mean(axis=0) - target[0] if v.any() else np.array([np.nan, np.nan])
        rows.append(
            dict(
                zip(KEY + ["target_id"], key, strict=True),
                n_valid=int(v.sum()),
                error=float(np.linalg.norm(delta)),
                bias_x=delta[0],
                bias_y=delta[1],
            )
        )
    return pd.DataFrame(rows)


def summarize_blocks(blocks, metrics, *, participant_balanced=True):
    """Mean/SD/median/IQR/range; equal participants by default, blocks otherwise."""
    _check(blocks, KEY + list(metrics))
    rows = []
    if blocks.duplicated(KEY).any():
        raise ValueError("duplicate block summary")
    for m in metrics:
        x = blocks[["participant", m]].copy()
        x[m] = pd.to_numeric(x[m], errors="raise")
        if participant_balanced:
            x = x.groupby("participant", observed=True)[m].mean()
        else:
            x = x[m]
        a = x.dropna().to_numpy(float)
        if not np.isfinite(a).all():
            raise ValueError("infinite summary input")
        rows.append(
            dict(
                metric=m,
                aggregation="participant" if participant_balanced else "block",
                n=len(a),
                n_total=len(x),
                mean=a.mean() if len(a) else np.nan,
                sd=a.std(ddof=1) if len(a) > 1 else np.nan,
                median=np.median(a) if len(a) else np.nan,
                q1=np.quantile(a, 0.25) if len(a) else np.nan,
                q3=np.quantile(a, 0.75) if len(a) else np.nan,
                minimum=a.min() if len(a) else np.nan,
                maximum=a.max() if len(a) else np.nan,
            )
        )
    return pd.DataFrame(rows)
