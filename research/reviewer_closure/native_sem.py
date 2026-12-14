"""Recompute published Korthals quality references from locked public source.

This is a new native-resolution analysis of the published calibration-block
ranges, not the 914-trial AOI subset. All public outputs are aggregate only.
The companion notebook originally used saved classified data; its values
are comparisons, not evidence that the reconstruction must match.
"""
import argparse
import gc
import json
import os
import platform
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from gazeaudit.korthals_source import (
    _canonicalize_companion_participant_identity,
    _require_clean_tables,
)
from gazeaudit.korthals_source_lock import verify_korthals_locked_source_manifest
from gazeaudit.korthals_v2 import build_korthals_source_manifest_v2
from gazeaudit.measurement_quality import assess_quality, summarize_blocks

from eyemovement_data.data_quality_preprocessor import DataQualityPreprocessor
from eyemovement_data.participant import Participant
from eyemovement_data.preprocessor import OriginalPreprocessor, Preprocessor

HERE = Path(__file__).resolve().parents[2] / "cloud_validation"
TOLERANCES = {
    "vendor_mean_error": 1e-10,
    "vendor_max_error": 1e-10,
    "published_loss": 0.00500001,
    "published_precision": 0.00500001,
    "centroid_precision_oracle": 1e-10,
    "radial_sem_iid_oracle": 1e-10,
}


def verified_manifest(source):
    return verify_korthals_locked_source_manifest(
        build_korthals_source_manifest_v2(source)
    )


def compare(checks, metric, actual, reference):
    delta = abs(float(actual) - float(reference))
    checks.append({
        "metric": metric,
        "passed": bool(np.isfinite(delta) and delta <= TOLERANCES[metric]),
        "absolute_difference": delta if np.isfinite(delta) else None,
    })


def centroid_oracle(classified):
    cc = classified.copy()
    active = cc.ground_truth.eq("Fixation")
    new_group = active & ~active.groupby(cc.trial_number).shift(fill_value=False)
    cc["group"] = new_group.groupby(cc.trial_number).cumsum()
    values = []
    for _, f in cc[active].groupby(["trial_number", "group"], sort=False):
        xy = f[["gaze_x", "gaze_y"]].to_numpy(float)
        center = np.nanmean(xy, axis=0)
        values.append(np.sqrt(np.nanmean(np.sum((xy - center) ** 2, axis=1))))
    return float(np.nanmean(values))


def participant_blocks(pid, source, ref, checks, quality_errors):
    p = Participant(id=pid, preprocessor=OriginalPreprocessor())
    p.set_clean_data("data/clean")
    _require_clean_tables(pid, p.clean_data)
    _canonicalize_companion_participant_identity(source / "clean", pid, p.clean_data)

    v = p.validation_check("data/raw").dropna(subset=["first_trial", "last_trial"]).copy()
    v["first_trial"] = pd.to_numeric(v.first_trial)
    v["last_trial"] = pd.to_numeric(v.last_trial)
    raw = p.clean_data["gaze"].copy()
    blinks = p.clean_data["blinks"].copy()
    trimmed = raw.groupby("trial_number").apply(
        Preprocessor._drop_rows_before_after_target
    ).reset_index(drop=True)
    loss = DataQualityPreprocessor.preprocess_for_missing_data_check(raw, blinks)

    # Reconstruct the classifications using the declared frozen preprocessor.
    # Do not silently substitute the saved classified data used by the notebook.
    p.preprocess_clean_data(blink_offset=(50, 50), rolling_mean_window=1)
    p.classify_preprocessed_data()
    classified = p.classified_data["classified"]
    classified = classified[classified.target_type.eq("jumping_circle")]
    rows = []
    for rr in ref[ref.participant_id.eq(pid)].itertuples(index=False):
        lo, hi = int(rr.first_trial), int(rr.last_trial)
        vv = v[(v.first_trial <= lo) & (v.last_trial >= hi)]
        if len(vv) != 1:
            raise ValueError("ambiguous validation-range mapping")
        val = vv.iloc[0]
        block = str(val.validation_nr)
        lg = loss[loss.trial_number.between(lo, hi)]
        rawg = trimmed[trimmed.trial_number.between(lo, hi)]
        cg = classified[classified.trial_number.between(lo, hi)].copy()
        if lg.empty or cg.empty or rawg.empty:
            raise ValueError("empty quality block")
        xy = lg[["gaze_x", "gaze_y"]].to_numpy(float)
        rawxy = rawg[["gaze_x", "gaze_y"]].to_numpy(float)
        n = len(lg)
        nvalid = int(np.isfinite(xy).all(1).sum())
        oldloss = 100 * max(lg.gaze_x.isna().sum(), lg.gaze_y.isna().sum()) / n
        oldprecision = float(p.fixation_precision_check(trials=range(lo, hi + 1)))
        oracle = centroid_oracle(cg)
        record = {
            "participant": pid,
            "block": block,
            "first_trial": lo,
            "last_trial": hi,
            "n_received": n,
            "n_valid": nvalid,
            "n_invalid": n - nvalid,
            "loss_received_pct": 100 * (n - nvalid) / n,
            "native_unmasked_loss_pct": 100 * (~np.isfinite(rawxy).all(1)).mean(),
            "published_definition_loss_pct": oldloss,
            "published_definition_precision_dva": oldprecision,
            "vendor_mean_error_dva": float(val.error_avg),
            "vendor_max_error_dva": float(val.error_max),
            "rms_s2s_mean_fixation": np.nan,
            "centroid_rms_mean_fixation": np.nan,
            "radial_sd_mean_fixation": np.nan,
            "radial_sem_iid_mean_fixation": np.nan,
            "sem_x_iid_mean_fixation": np.nan,
            "sem_y_iid_mean_fixation": np.nan,
            "n_eligible_fixations": np.nan,
            "bcea68_mean_fixation": np.nan,
        }
        for metric, actual, expected in (
            ("vendor_mean_error", val.error_avg, rr.mean_validation_error_dva),
            ("vendor_max_error", val.error_max, rr.max_validation_error_dva),
            ("published_loss", oldloss, rr.missing_pct),
            ("published_precision", oldprecision, rr.fixation_precision_dva),
            ("centroid_precision_oracle", oracle, oldprecision),
        ):
            compare(checks, metric, actual, expected)
        s = pd.DataFrame({
            "participant": pid,
            "block": block,
            "trial": cg.trial_number,
            "time": cg.trial_time,
            "x": cg.gaze_x,
            "y": cg.gaze_y,
            "is_fixation": cg.ground_truth.eq("Fixation"),
        })
        try:
            q = assess_quality(s, unit="dva", max_gap=0.0015)
            if len(q.blocks) != 1 or q.blocks.iloc[0].n_fixations <= 0:
                raise ValueError("no eligible fixation runs")
            for metric in (
                "rms_s2s_mean_fixation", "centroid_rms_mean_fixation",
                "radial_sd_mean_fixation", "radial_sem_iid_mean_fixation", "bcea68_mean_fixation",
            ):
                value = float(q.blocks.iloc[0][metric])
                if not np.isfinite(value):
                    raise ValueError("nonfinite precision")
                record[metric] = value
            # Independent per-run arithmetic on the exact time windows returned
            # by the release. Coordinate-wise sample SD (ddof=1) / sqrt(n).
            sx, sy, radial = [], [], []
            for fix in q.fixations.itertuples(index=False):
                f = s.loc[s.trial.eq(fix.trial) & s.time.between(fix.start, fix.end)]
                a = f[["x", "y"]].to_numpy(float)
                if len(a) != fix.n_samples or len(a) < 2 or not np.isfinite(a).all() or not f.is_fixation.all():
                    raise ValueError("independent fixation window identity failed")
                se = a.std(axis=0, ddof=1) / np.sqrt(len(a))
                sx.append(float(se[0]))
                sy.append(float(se[1]))
                radial.append(float(np.linalg.norm(se)))
            if len(radial) != int(q.blocks.iloc[0].n_fixations):
                raise ValueError("independent fixation inventory failed")
            compare(checks, "radial_sem_iid_oracle", record["radial_sem_iid_mean_fixation"], np.mean(radial))
            if not np.allclose(radial, q.fixations.radial_sem_iid.to_numpy(), rtol=0, atol=1e-10):
                raise ValueError("fixation-level SEM oracle mismatch")
            record["sem_x_iid_mean_fixation"] = float(np.mean(sx))
            record["sem_y_iid_mean_fixation"] = float(np.mean(sy))
            record["n_eligible_fixations"] = len(radial)
        except Exception as exc:
            quality_errors[type(exc).__name__] += 1
        rows.append(record)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--public", type=Path, required=True)
    a = parser.parse_args()
    source = a.source.resolve(strict=True)
    public = a.public.resolve()
    public.mkdir(parents=True, exist_ok=True)
    before = verified_manifest(source)
    os.chdir(source.parent)
    ref = pd.read_csv(HERE / "published_reference.csv", dtype={"participant_id": str})
    if len(ref) != 12 or ref.participant_id.nunique() != 10:
        raise ValueError("invalid published reference inventory")
    if set(ref.participant_id) != set(before["participants"]):
        raise ValueError("published reference and locked participants differ")
    rows, checks = [], []
    participant_errors, quality_errors = Counter(), Counter()
    for pid in before["participants"]:
        local_checks = []
        try:
            new_rows = participant_blocks(pid, source, ref, local_checks, quality_errors)
            rows.extend(new_rows)
            checks.extend(local_checks)
        except Exception as exc:
            participant_errors[type(exc).__name__] += 1
        gc.collect()
    after = verified_manifest(source)
    if before != after:
        raise ValueError("locked source changed during analysis")
    b = pd.DataFrame(rows)
    complete = False
    if len(b):
        expected = set(zip(ref.participant_id, ref.first_trial, ref.last_trial, strict=True))
        actual = set(zip(b.participant, b.first_trial, b.last_trial, strict=True))
        complete = (
            len(b) == len(expected) == 12
            and expected == actual
            and b.participant.nunique() == 10
            and not b.duplicated(["participant", "block"]).any()
            and len(checks) == 72
            and not participant_errors
        )
        if not (b.n_valid + b.n_invalid == b.n_received).all():
            raise ValueError("received loss accounting failure")
        if not np.allclose(b.loss_received_pct, 100*b.n_invalid/b.n_received):
            raise ValueError("received loss percentage mismatch")
    results = {}
    for metric in TOLERANCES:
        c = [x for x in checks if x["metric"] == metric]
        deltas = [x["absolute_difference"] for x in c if x["absolute_difference"] is not None]
        results[metric] = {
            "checks": len(c),
            "passed": sum(x["passed"] for x in c),
            "max_absolute_difference": max(deltas) if deltas else None,
        }
    precision_complete = bool(
        complete and not quality_errors and b[
            ["rms_s2s_mean_fixation", "centroid_rms_mean_fixation",
             "radial_sd_mean_fixation", "radial_sem_iid_mean_fixation",
             "sem_x_iid_mean_fixation", "sem_y_iid_mean_fixation", "bcea68_mean_fixation"]
        ].notna().all().all()
    )
    status = (
        "PASS" if complete and precision_complete and all(x["passed"] for x in checks)
        else "QUALIFIED" if complete else "INCOMPLETE"
    )
    if complete:
        metrics = [
            "loss_received_pct", "native_unmasked_loss_pct",
            "published_definition_loss_pct", "published_definition_precision_dva",
            "vendor_mean_error_dva", "vendor_max_error_dva",
            "rms_s2s_mean_fixation", "centroid_rms_mean_fixation",
            "radial_sd_mean_fixation", "radial_sem_iid_mean_fixation",
            "sem_x_iid_mean_fixation", "sem_y_iid_mean_fixation", "bcea68_mean_fixation", "n_eligible_fixations",
        ]
        aggregate = pd.concat(
            [summarize_blocks(b, metrics, participant_balanced=x) for x in [True, False]],
            ignore_index=True,
        )
        expected_columns = {"metric", "aggregation", "n", "n_total", "mean", "sd",
                            "median", "q1", "q3", "minimum", "maximum"}
        if set(aggregate.columns) != expected_columns:
            raise ValueError("unexpected public aggregate schema")
        aggregate.to_csv(public / "quality_descriptives.csv", index=False)
    report = {
        "status": status,
        "source_lock_pass": True,
        "source_manifest_fingerprint": before["source_manifest_fingerprint"],
        "participants": int(b.participant.nunique()) if len(b) else 0,
        "blocks": len(b),
        "reference_comparisons": results,
        "reference_comparisons_passed": sum(x["passed"] for x in checks),
        "reference_comparisons_total": len(checks),
        "native_precision_complete": precision_complete,
        "eligible_fixations_total": int(b.n_eligible_fixations.sum()) if len(b) and precision_complete else None,
        "sem_interpretation": "Descriptive IID centroid standard errors; temporal dependence not adjusted; no participant-level tables redistributed.",
        "participant_error_counts": dict(participant_errors),
        "quality_error_counts": dict(quality_errors),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "execution_commit": os.environ.get("GITHUB_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "scope": "Published validation-block ranges; native received-sample loss; reconstructed classified fixation runs, not ground truth or the exact AOI subset. Vendor summary accuracy, not direct target-sample accuracy. Expected-sample loss unavailable.",
    }
    (public / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(status)


if __name__ == "__main__":
    main()
