"""Post-outcome reviewer requests 17/20: additional source-locked sensitivity."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.signal import lfilter
from gazeaudit.pedrotti_execution import (prepare_pedrotti_locked_execution_data,
    run_pedrotti_locked_scientific_execution, _study_estimate, _trial_rate_native,
    _added_missingness_positions, _trial_rate_missingness)
from gazeaudit.pedrotti_source import inspect_pedrotti_source
from gazeaudit.pedrotti_source_lock import verify_pedrotti_locked_intake

SEED=20261214
SCENARIOS=[
    ("iid_half",.5,0.,1.,0.,"none"),
    ("iid_one",1.,0.,1.,0.,"none"),
    ("iid_double",2.,0.,1.,0.,"none"),
    ("ar90_one",1.,.9,1.,0.,"none"),
    ("anisotropy_x",1.,0.,2.,0.,"none"),
    ("anisotropy_y",1.,0.,2.,90.,"none"),
    ("iid_one_mcar05",1.,0.,1.,0.,"mcar_within_trial"),
    ("iid_one_block05",1.,0.,1.,0.,"single_block_within_trial"),
]
def seed(trial,rep):
    return int.from_bytes(hashlib.sha256(f"{SEED}|{trial.participant_id}|{trial.trial_index}|{rep}".encode()).digest()[:8],"big")
def noise(t,rep,sigma,rho,ratio,rotation):
    # Common random numbers across alternative error models within replicate.
    z=np.random.default_rng(seed(t,rep)).standard_normal((len(t.x),2))
    if rho:
        z[1:]*=np.sqrt(1-rho*rho)
        z=lfilter([1.],[1.,-rho],z,axis=0)
    angle=np.deg2rad(rotation)
    rot=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
    axes=np.sqrt(2*np.array([ratio**2,1.])/(ratio**2+1.))*sigma
    return (z*axes)@rot.T
def rate(t,rep,sigma,rho,ratio,rotation,mechanism):
    e=noise(t,rep,sigma,rho,ratio,rotation)
    p=t.native_pair_finite.copy()
    if mechanism!="none":
        positions=_added_missingness_positions(t,mechanism=mechanism,fraction=.05,replicate=rep,root_seed=SEED)
        rm=np.r_[positions-1,positions];rm=rm[(rm>=0)&(rm<len(p))]
        p[rm]=False
    dx=np.diff(t.x)[p]+np.diff(e[:,0])[p]
    dy=np.diff(t.y)[p]+np.diff(e[:,1])[p]
    return float(np.hypot(dx,dy).sum()/t.duration_seconds)
def main():
    out=Path(os.environ["RUNNER_TEMP"])/"pedrotti-public";out.mkdir(exist_ok=True)
    source="pedrotti-source"
    before=inspect_pedrotti_source(source);verify_pedrotti_locked_intake(before)
    p=prepare_pedrotti_locked_execution_data(source)
    old=run_pedrotti_locked_scientific_execution(p)
    ref=float(old.reference["study_estimate"])
    assert abs(ref-(-75.37814047218419))<1e-8
    assert old.classification=="materially_fragile"
    assert len(old.missingness_results)==160 and len(old.sampling_results)==5
    m=pd.DataFrame(old.missingness_results)
    m.to_csv(out/"missingness_replicates.csv",index=False)
    pd.DataFrame(old.sampling_results).to_csv(out/"sampling_reproduced.csv",index=False)
    g=m.groupby(["mechanism","fraction"]).agg(n=("estimate","size"),mean=("estimate","mean"),sd=("estimate","std"),minimum=("estimate","min"),maximum=("estimate","max"),recovery_fraction=("recovered","mean")).reset_index()
    g.to_csv(out/"missingness_summary.csv",index=False)
    a=m[m.mechanism.eq("mcar_within_trial")].set_index(["fraction","replicate"])
    b=m[m.mechanism.eq("single_block_within_trial")].set_index(["fraction","replicate"])
    delta=a.estimate-b.estimate
    diffs=pd.DataFrame({"difference_mcar_minus_block":delta}).reset_index()
    diffs.to_csv(out/"missingness_replicate_differences.csv",index=False)
    comp=diffs.groupby("fraction").difference_mcar_minus_block.agg(["count","mean","std","min","max"]).reset_index()
    comp["identical_at_1e_10"]=diffs.groupby("fraction").difference_mcar_minus_block.apply(lambda x:int((abs(x)<=1e-10).sum())).to_numpy()
    comp.to_csv(out/"missingness_comparison.csv",index=False)
    # Rigid translation invariant: direct arithmetic on every trial, not only algebra.
    def shifted(t):
        return float(np.hypot(np.diff(t.x+2.)[t.native_pair_finite],np.diff(t.y-3.)[t.native_pair_finite]).sum()/t.duration_seconds)
    shifted_estimate,_=_study_estimate(p,shifted)
    assert abs(shifted_estimate-ref)<1e-8
    rows=[]
    for name,sigma,rho,ratio,rotation,mechanism in SCENARIOS:
        for rep in range(1,21):
            estimate,_=_study_estimate(p,lambda t:rate(t,rep,sigma,rho,ratio,rotation,mechanism))
            rows.append({"scenario":name,"sigma_px":sigma,"rho":rho,"sd_ratio":ratio,"rotation_deg":rotation,"added_missingness":mechanism,"replicate":rep,"estimate":estimate,"relative_deviation":abs(estimate-ref)/abs(ref),"same_sign":bool(estimate*ref>0),"recovered":bool(estimate*ref>0 and abs(estimate-ref)/abs(ref)<=.2)})
        print("completed "+name,flush=True)
    frame=pd.DataFrame(rows)
    assert len(frame)==160 and np.isfinite(frame.estimate).all()
    frame.to_csv(out/"spatial_replicates.csv",index=False)
    frame.groupby("scenario").agg(n=("estimate","size"),mean=("estimate","mean"),sd=("estimate","std"),minimum=("estimate","min"),maximum=("estimate","max"),recovery_fraction=("recovered","mean")).reset_index().to_csv(out/"spatial_summary.csv",index=False)
    after=inspect_pedrotti_source(source);verify_pedrotti_locked_intake(after)
    summary={"status":"PASS","run_id":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),"source_lock_before_after":"pass","participants":len(p.participant_ids),"trials":len(p.trials),"reference":ref,"reproduced_classification":old.classification,"reproduced_missingness_rows":len(m),"reproduced_sampling_rows":len(old.sampling_results),"rigid_translation_estimate":shifted_estimate,"spatial_rows":len(frame),"scenario_definition":"Hypothetical pixel errors, not empirically calibrated accuracy estimates; finite-cohort descriptive sensitivity at native 1000 Hz, no population inference."}
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary))
if __name__=="__main__":main()
