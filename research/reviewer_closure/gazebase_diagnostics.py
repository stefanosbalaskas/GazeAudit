"""Reviewer 21: post-outcome detector diagnosis, not replacement of frozen audit."""
import argparse
import gc
import json
import os
import traceback
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from gazeaudit import GazeStudy
from gazeaudit.peyes_adapter import make_peyes_detector, run_peyes_detector
from gazeaudit.task_contrast import fixation_event_durations
from gazeaudit.gazebase_execution import verify_gazebase_software_versions

ALGORITHMS=("nh","remodnav")
GEOMETRY=dict(viewer_distance_cm=55.0,pixel_size_cm=47.4/1680,timestamp_unit="ms",coordinate_unit="px")
def new(alg):
    return make_peyes_detector(alg,missing_value=np.nan,min_event_duration=40.,pad_blinks_time=0.,name=alg)

def category(exc):
    # No participant data, paths or raw values enter public logs.
    frames=traceback.extract_tb(exc.__traceback__)
    last=frames[-1] if frames else None
    msg=str(exc).lower()
    if "nan" in msg or "finite" in msg: kind="nonfinite"
    elif "length" in msg or "window" in msg or "padlen" in msg or "size" in msg:kind="length_or_window"
    elif "empty" in msg or "zero-size" in msg:kind="empty"
    elif "converg" in msg or "iterat" in msg:kind="convergence"
    elif "threshold" in msg:kind="threshold"
    else:kind="other"
    return "|".join([type(exc).__name__,kind,Path(last.filename).name if last else "",last.name if last else ""])

def original(frame,detector):
    return run_peyes_detector(GazeStudy(frame),detector,**GEOMETRY).samples.event_label.to_numpy(object)

def segments(frame,alg):
    finite=np.isfinite(frame[["x","y"]].to_numpy(float)).all(1)
    t=frame.timestamp.to_numpy(float)
    dt=np.diff(t)
    # Segment only at non-finite rows and temporal gaps; retain all rows
    # and keep the skipped or failed ones undefined.
    start=np.flatnonzero(finite & np.r_[True,~finite[:-1]|(dt>1.5)])
    end=np.flatnonzero(finite & np.r_[~finite[1:]|(dt>1.5),True])+1
    assert len(start)==len(end)
    labels=np.full(len(frame),"undefined",object)
    failures=Counter()
    eligible=attempts=ok=skipped=0
    durations=[]
    for lo,hi in zip(start,end,strict=True):
        if hi-lo<40:
            skipped+=hi-lo
            continue
        eligible+=hi-lo;attempts+=1
        g=frame.iloc[lo:hi].copy()
        try:
            lab=original(g,new(alg))
            assert len(lab)==len(g)
            labels[lo:hi]=lab
            # Explicitly compute event runs within each finite segment
            # rather than joining fixation labels across a missing interval.
            durations.extend(fixation_event_durations(pd.DataFrame({"timestamp":g.timestamp.to_numpy(),"event_label":lab})))
            ok+=1
        except Exception as e:
            failures[category(e)]+=1
    counts={"finite_rows":int(finite.sum()),"eligible_rows":eligible,"skipped_short_rows":skipped,"attempted_segments":attempts,"successful_segments":ok,"failed_segments":attempts-ok,"labelled_finite_rows":int((finite & ~pd.Series(labels).astype(str).str.lower().isin(["undefined","nan","none","<na>"]).to_numpy()).sum())}
    return labels,np.asarray(durations,float),{k:int(v) for k,v in counts.items()},failures

def synthetic():
    out=Path(os.environ["RUNNER_TEMP"])/"gazebase-synthetic";out.mkdir(exist_ok=True)
    rng=np.random.default_rng(20261214); n=2000;t=np.arange(n,dtype=float)
    xy=np.c_[840+np.where(t<650,0,np.where(t<1350,120,-80)),525+np.where(t<650,0,np.where(t<1350,20,-30))]+rng.normal(0,.35,(n,2))
    rows=[]
    for case in ["finite","internal_nan","leading_nan","trailing_nan","multiple_gaps","short_finite_runs"]:
        a=xy.copy()
        if case=="internal_nan":a[800:950]=np.nan
        elif case=="leading_nan":a[:100]=np.nan
        elif case=="trailing_nan":a[-100:]=np.nan
        elif case=="multiple_gaps":a[300:400]=np.nan;a[800:950]=np.nan;a[1700:1800]=np.nan
        elif case=="short_finite_runs":a[(np.arange(n)%50)>=30]=np.nan
        f=pd.DataFrame({"participant":"synthetic","trial":"one","timestamp":t,"x":a[:,0],"y":a[:,1]})
        for alg in ALGORITHMS:
            try:
                lab=original(f,new(alg))
                orig="success"
                original_labels=int(len(lab))
                original_message=None
            except Exception as e:
                orig=category(e);original_labels=0;original_message=str(e)[:500]
            # Bypass GazeAudit adapter on identical synthetic arrays to locate
            # any exception in the external backend independently.
            try:
                rawlab,_=new(alg).detect(t,a[:,0],a[:,1],55.,47.4/1680)
                direct_result="success" if len(rawlab)==len(f) else "wrong_length"
                direct_message=None
            except Exception as e:
                direct_result=category(e);direct_message=str(e)[:500]
            labs,dur,c,errs=segments(f,alg)
            rows.append({"case":case,"algorithm":alg,"original_result":orig,"original_label_count":original_labels,"original_exception_message":original_message,"direct_backend_result":direct_result,"direct_backend_exception_message":direct_message,"segment_counts":c,"segment_failures":dict(errs),"segment_fixation_events":len(dur)})
    report={"scope":"Synthetic mechanism probes, not historical failure proof.","versions":verify_gazebase_software_versions(),"rows":rows}
    (out/"synthetic.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))

def empirical():
    import pymovements as pm
    from gazeaudit.gazebase_pymovements import prepare_gazebase_pymovements_dataset
    from gazeaudit.gazebase_partitioned import prepare_gazebase_execution_context
    out=Path(os.environ["RUNNER_TEMP"])/"gazebase-public";out.mkdir(exist_ok=True)
    dataset=pm.Dataset("GazeBase",path=Path("data/GazeBase"))
    dataset.download()
    dataset.load(participants=False,events=False,stimuli=False,subset={"round_id":1,"session_id":1,"task_name":["FXS","TEX"]})
    prepared=prepare_gazebase_pymovements_dataset(dataset,require_content_hash=True)
    del dataset;gc.collect()
    ctx=prepare_gazebase_execution_context(prepared,gazeaudit_commit=os.environ["GITHUB_SHA"])
    assert len(ctx.fixed_cohort)==322
    # The archive is checked by pymovements and the selected files content
    # hashed. The old aggregate source hash is unavailable, so no exact-byte
    # historical equivalence is asserted beyond the catalog archive identity.
    df=prepared.study.data
    rows=[]
    for alg in ALGORITHMS:
        det=new(alg)
        errors=Counter();seg_errors=Counter();tot=Counter();summaries={}
        for (pid,task),f in df.groupby(["participant","trial"],sort=False):
            if pid not in ctx.fixed_cohort:continue
            f=f[["participant","trial","timestamp","x","y"]].reset_index(drop=True)
            tot["streams"]+=1
            finite=np.isfinite(f[["x","y"]].to_numpy(float)).all(1)
            tot["streams_with_nonfinite"]+=int(not finite.all())
            try:
                lab=original(f,det)
                dur=fixation_event_durations(pd.DataFrame({"timestamp":f.timestamp.to_numpy(),"event_label":lab}))
                original_median=float(np.median(dur)) if len(dur) else None
                tot["original_successful_streams"]+=1
            except Exception as exc:
                errors[category(exc)]+=1
                tot["original_failed_streams"]+=1
                if not finite.all():tot["original_failure_with_nonfinite"]+=1
                original_median=None
            labs,dur,c,errs=segments(f,alg)
            tot.update(c);seg_errors.update(errs)
            # Strict feasibility: any segment failure disqualifies the stream;
            # report coverage separately instead of silently excluding it.
            segment_median=float(np.median(dur)) if len(dur) and c["failed_segments"]==0 else None
            if segment_median is not None:tot["segment_usable_streams"]+=1
            summaries[(pid,task)]=(original_median,segment_median)
            if tot["streams"]%100==0:print(alg+" completed "+str(tot["streams"])+" streams",flush=True)
        for method,i in [("isolated_original",0),("finite_segment_exploratory",1)]:
            v=[]
            for pid in ctx.fixed_cohort:
                a=summaries.get((pid,"FXS"),(None,None))[i];b=summaries.get((pid,"TEX"),(None,None))[i]
                if a is not None and b is not None:v.append(a-b)
            rows.append({"algorithm":alg,"method":method,"participants":len(ctx.fixed_cohort),"finite_pairs":len(v),"coverage":len(v)/len(ctx.fixed_cohort),"median_contrast_ms":float(np.median(v)) if v else None,"reference_median_contrast_ms":ctx.reference_effect,"errors":dict(errors if i==0 else seg_errors),"counts":dict(tot)})
        assert tot["streams"]==644
        (out/"detector_diagnostics.json").write_text(json.dumps({"status":"PARTIAL" if len(rows)<4 else "COMPLETE","commit":os.environ["GITHUB_SHA"],"run_id":os.environ.get("GITHUB_RUN_ID"),"cohort":len(ctx.fixed_cohort),"cohort_fingerprint":ctx.cohort_fingerprint,"source_hash":ctx.source_identity.get("selected_content_fingerprint",ctx.source_identity.get("selected_file_content_fingerprint")),"software_versions":ctx.software_versions,"historical_classification":"incomplete (unchanged)","rows":rows,"interpretation":"Isolated original detects stream-level failures rather than converting whole partition to zero coverage. Segmented exploratory variant changes input handling, retains missing gaps and does not imply robustness or restoration of frozen seven-detector space."},indent=2)+"\n")
        print(alg+" aggregate counts: "+json.dumps(dict(tot)),flush=True)
        print(alg+" error signatures: "+json.dumps({"original":dict(errors),"segment":dict(seg_errors)}),flush=True)
    print("Completed both detector diagnostic variants")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["synthetic","empirical"])
    args=parser.parse_args()
    {"synthetic":synthetic,"empirical":empirical}[args.mode]()
