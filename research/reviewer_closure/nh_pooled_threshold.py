"""Post-outcome NH diagnostic: pooled recording-level adaptive thresholds.
No modification of package or pEYES source; no interpolation; no outcome tuning.
"""
import gc
import hashlib
import inspect
import json
import os
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import pymovements as pm
from gazeaudit.gazebase_pymovements import prepare_gazebase_pymovements_dataset
from gazeaudit.gazebase_partitioned import prepare_gazebase_execution_context
from gazeaudit.task_contrast import fixation_event_durations
from gazebase_diagnostics import new, category, original, segments

EXPECTED_SOURCE="3cb5f4e4b930596f11c1468ce71aea2c65fbb8c6819e4a763dfa3d4d98f55660"
EXPECTED_COHORT="eb18e3d4874bf0deeb1fd3852609be44e86bc1e0628aacdef45101609faf3e73"
VD=55.
PS=47.4/1680

def bounds(f):
    finite=np.isfinite(f[["x","y"]].to_numpy(float)).all(1)
    dt=np.diff(f.timestamp.to_numpy(float))
    lo=np.flatnonzero(finite & np.r_[True,~finite[:-1]|(dt>1.5)])
    hi=np.flatnonzero(finite & np.r_[~finite[1:]|(dt>1.5),True])+1
    assert len(lo)==len(hi)
    return finite,[(int(a),int(b)) for a,b in zip(lo,hi,strict=True) if b-a>=40]

def pool_threshold(f,runs):
    # Use the same backend's denoising and threshold algorithm, only changing
    # the scope of threshold estimation. NaN separators prevent any artificial
    # adjacency of the below-threshold chunks across gaps.
    det=new("nh")
    det._sr=1000.
    pieces=[]
    for lo,hi in runs:
        g=f.iloc[lo:hi]
        if not np.allclose(np.diff(g.timestamp.to_numpy(float)),1.,rtol=0.,atol=1e-8):
            raise ValueError("pooled variant requires the native 1 ms grid")
        x,y=g.x.to_numpy(float),g.y.to_numpy(float)
        v,a=det._velocities_and_accelerations(x,y,VD,PS)
        clean=v.copy()
        clean[det._detect_noise(v,a)]=np.nan
        pieces.extend([clean,np.array([np.nan])])
    if not pieces:
        raise ValueError("no eligible segments")
    pool=np.concatenate(pieces)
    if not np.isfinite(pool).any():
        raise ValueError("no finite denoised velocities")
    pt,ont=det._calculate_saccade_thresholds(pool)
    if not np.isfinite([pt,ont]).all() or not (pt>=ont>=0):
        raise ValueError("invalid adaptive threshold")
    return float(pt),float(ont)

def evaluate(f):
    finite,runs=bounds(f)
    counts=Counter(finite_rows=int(finite.sum()),eligible_rows=sum(b-a for a,b in runs),
                   attempted_segments=len(runs),successful_segments=0,failed_segments=0,
                   labelled_finite_rows=0,pool_failures=0)
    errors=Counter()
    try:
        threshold=pool_threshold(f,runs)
    except Exception as e:
        errors["pool|"+category(e)]+=1
        counts["pool_failures"]=1
        counts["failed_segments"]=len(runs)
        return None,counts,errors
    durations=[]
    for lo,hi in runs:
        g=f.iloc[lo:hi].copy()
        det=new("nh")
        # Only the threshold estimation is substituted, on this instance.
        # All event detection/cleanup remains the installed pEYES algorithm.
        det._calculate_saccade_thresholds=lambda v:threshold
        try:
            lab=original(g,det)
            assert len(lab)==len(g)
            d=fixation_event_durations(pd.DataFrame({"timestamp":g.timestamp.to_numpy(),"event_label":lab}))
            durations.extend(d.tolist())
            counts["successful_segments"]+=1
            counts["labelled_finite_rows"]+=int((~pd.Series(lab).astype(str).str.lower().isin(["undefined","nan","none","<na>"])).sum())
        except Exception as e:
            errors["detect|"+category(e)]+=1
            counts["failed_segments"]+=1
    return (float(np.median(durations)) if durations and counts["failed_segments"]==0 else None),counts,errors

def smoke():
    rng=np.random.default_rng(20261214); t=np.arange(2000,dtype=float)
    xy=np.c_[840+np.where(t<650,0,np.where(t<1350,120,-80)),525+np.where(t<650,0,np.where(t<1350,20,-30))]+rng.normal(0,.35,(len(t),2))
    f=pd.DataFrame({"participant":"synthetic","trial":"one","timestamp":t,"x":xy[:,0],"y":xy[:,1]})
    lab=original(f,new("nh"))
    d=fixation_event_durations(pd.DataFrame({"timestamp":t,"event_label":lab}))
    median,counts,errs=evaluate(f)
    assert len(d)>0 and median==float(np.median(d)) and not errs
    f.loc[800:950,["x","y"]]=np.nan
    med,counts,errs=evaluate(f)
    assert counts["labelled_finite_rows"]<=counts["eligible_rows"]<=counts["finite_rows"]
    return {"single_run_median_parity":True,"gap_accounting":True,"gap_result":med,"gap_failures":dict(errs)}

def main():
    out=Path(os.environ["RUNNER_TEMP"])/"nh-pooled-public";out.mkdir(exist_ok=True)
    sm=smoke()
    dataset=pm.Dataset("GazeBase",path=Path("data/GazeBase"));dataset.download()
    dataset.load(participants=False,events=False,stimuli=False,subset={"round_id":1,"session_id":1,"task_name":["FXS","TEX"]})
    prepared=prepare_gazebase_pymovements_dataset(dataset,require_content_hash=True)
    del dataset;gc.collect()
    ctx=prepare_gazebase_execution_context(prepared,gazeaudit_commit=os.environ["GITHUB_SHA"])
    assert ctx.source_identity["selected_file_content_fingerprint"]==EXPECTED_SOURCE
    assert ctx.cohort_fingerprint==EXPECTED_COHORT and len(ctx.fixed_cohort)==322
    tot=Counter();errors=Counter();summary={}
    for (pid,task),f in prepared.study.data.groupby(["participant","trial"],sort=False):
        if pid not in ctx.fixed_cohort:continue
        f=f[["participant","trial","timestamp","x","y"]].reset_index(drop=True)
        med,counts,errs=evaluate(f)
        summary[(pid,task)]=med
        tot.update(counts);errors.update(errs);tot["streams"]+=1
        if med is not None:tot["usable_streams"]+=1
        if tot["streams"]%100==0:print("completed "+str(tot["streams"])+" streams",flush=True)
    assert tot["streams"]==644
    assert tot["successful_segments"]+tot["failed_segments"]==tot["attempted_segments"]
    assert tot["labelled_finite_rows"]<=tot["eligible_rows"]<=tot["finite_rows"]
    contrasts=[]
    for pid in ctx.fixed_cohort:
        a=summary[(pid,"FXS")];b=summary[(pid,"TEX")]
        if a is not None and b is not None:contrasts.append(a-b)
    effect=float(np.median(contrasts)) if contrasts else None
    detector=new("nh")
    result={"status":"COMPLETE","commit":os.environ["GITHUB_SHA"],"run_id":os.environ["GITHUB_RUN_ID"],
            "source_hash":EXPECTED_SOURCE,"cohort_fingerprint":EXPECTED_COHORT,"software_versions":ctx.software_versions,
            "backend_source_sha256":hashlib.sha256(Path(inspect.getfile(type(detector))).read_bytes()).hexdigest(),
            "smoke":sm,"cohort":322,"finite_pairs":len(contrasts),"coverage":len(contrasts)/322,
            "coverage_gate_95pct":len(contrasts)/322>=.95,"median_contrast_ms":effect,"reference_median_contrast_ms":ctx.reference_effect,
            "counts":dict(tot),"error_signatures":dict(errors),"historical_classification":"incomplete (unchanged)",
            "interpretation":"Post-outcome exploratory pooled-threshold NH variant. No interpolation; no fabricated thresholds; no population inference or restored seven-detector classification."}
    (out/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,allow_nan=False))
if __name__=="__main__":main()
