"""Post-outcome reviewer request 14: execute real specification space on locked source."""
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import ncx2
from gazeaudit import GazeStudy, PipelineSpace, run_specs, specification_curve, effect_stability
from gazeaudit.korthals_streaming import prepare_korthals_from_companion_v2_streaming
from gazeaudit.korthals_source_lock import verify_korthals_locked_source_manifest, verify_korthals_locked_prepared
from gazeaudit.korthals_v2 import build_korthals_source_manifest_v2
from gazeaudit.korthals_execution import _endpoint_weights
from gazeaudit.spatial_error import circle_probability

def main():
    out = Path(os.environ["RUNNER_TEMP"])/"korthals-spec-public"
    out.mkdir(exist_ok=True)
    before = verify_korthals_locked_source_manifest(build_korthals_source_manifest_v2("data"))
    intake = prepare_korthals_from_companion_v2_streaming("data")
    verify_korthals_locked_source_manifest(intake.source_manifest)
    p = intake.prepared
    verify_korthals_locked_prepared(p)
    d = p.data.copy()
    assert len(d)==448336 and d.participant_id.nunique()==10
    assert len(p.validation_groups)==12
    assert d[["participant_id","trial_number"]].drop_duplicates().shape[0]==914
    # Prepared export does not retain native timestamps. Row ordinal is only
    # a structural key, not physical time, and is never used in this endpoint.
    d["retained_row_order"] = d.groupby(["participant_id","trial_number"],sort=False).cumcount()
    d["_weight"] = _endpoint_weights(d)
    scale = p.validation_groups.set_index("error_group").error_avg.astype(float)/np.sqrt(np.pi/2)
    d["_sigma"] = d.error_group.map(scale)
    assert np.isfinite(d[["_sigma","_weight"]]).all().all() and (d._sigma>0).all()
    assert abs(d._weight.sum())<1e-12
    study=GazeStudy(d,x="observed_x",y="observed_y",timestamp="retained_row_order",participant="participant_id",trial="trial_number")
    bias={"none":(0,0),"x+":(.2,0),"x-":(-.2,0),"y+":(0,.2),"y-":(0,-.2)}
    space=(PipelineSpace().add_choice("assignment",["deterministic","gaussian"])
           .add_choice("scale",[0.,.5,1.,1.5,2.])
           .add_choice("bias",list(bias))
           .add_choice("anisotropy",["isotropic","0","45","90","135"]))
    def reason(s):
        if s["assignment"]=="deterministic":
            return "" if s["scale"]==0 and s["bias"]=="none" and s["anisotropy"]=="isotropic" else "redundant deterministic error parameters"
        if s["scale"]==0:
            return "zero covariance outside Gaussian contract"
        n=(s["scale"]!=1)+(s["bias"]!="none")+(s["anisotropy"]!="isotropic")
        return "outside declared one-factor-at-a-time sensitivity set" if n>1 else ""
    def process(st,s,radius=1.):
        xy=st.data[[st.x,st.y]].to_numpy(float)
        w=st.data._weight.to_numpy(float)
        if s["assignment"]=="deterministic":
            return w,(np.sum(xy**2,axis=1)<=radius**2).astype(float)
        xy=xy-np.array(bias[s["bias"]])
        sigma=st.data._sigma.to_numpy(float)*s["scale"]
        if s["anisotropy"]=="isotropic":
            cv=np.eye(2)
        else:
            t=np.deg2rad(float(s["anisotropy"]))
            rot=np.array([[np.cos(t),-np.sin(t)],[np.sin(t),np.cos(t)]])
            cv=rot@np.diag([1.6,.4])@rot.T
        probs=np.concatenate([circle_probability(xy[i:i+8192],sigma[i:i+8192,None,None]**2*cv,radius) for i in range(0,len(xy),8192)])
        assert np.isfinite(probs).all() and ((0<=probs)&(probs<=1)).all()
        if s["anisotropy"]=="isotropic":
            oracle=ncx2.cdf(radius**2/sigma**2,2,np.sum(xy**2,axis=1)/sigma**2)
            assert np.allclose(oracle,probs,rtol=0,atol=1e-12)
        return w,probs
    def endpoint(obj,s):
        w,p=obj
        return float(w@p)
    all_specs=pd.DataFrame(space.enumerate_specs())
    all_specs["exclusion_reason"]=[reason(s) for s in space.enumerate_specs()]
    results=run_specs(study,space,endpoint,processor=process,valid_if=lambda s:not reason(s))
    assert len(results)==13 and np.isfinite(results.estimate).all()
    all_specs=all_specs.merge(results,on=list(space.choices),how="left",validate="one_to_one")
    all_specs["status"]=np.where(all_specs.exclusion_reason.eq(""),"evaluated","excluded")
    assert len(all_specs)==250 and all_specs.estimate.notna().sum()==13
    all_specs.to_csv(out/"specification_inventory.csv",index=False)
    specification_curve(results).to_csv(out/"specification_curve.csv",index=False)
    # Retain exactly the earlier eight candidate combinations as a nested
    # exercise. These are computed from raw source, not retained estimates.
    simple=(PipelineSpace().add_choice("assignment",["deterministic","gaussian"]).add_choice("scale",[0.,.5,1.,2.]))
    def fixed(s):return {**s,"bias":"none","anisotropy":"isotropic"}
    small=run_specs(study,simple,endpoint,processor=lambda st,s:process(st,fixed(s)),valid_if=lambda s:not reason(fixed(s)))
    assert len(small)==4
    small.to_csv(out/"original_space_recomputed.csv",index=False)
    for row in small.itertuples():
        expected={0.:-.098640875645043,.5:-.089165334924041,1.:-.0740069166368438,2.:-.0469961673713168}[row.scale]
        assert abs(row.estimate-expected)<1e-8, (row.scale,row.estimate,expected)
    radius_spec={"assignment":"gaussian","scale":1.,"bias":"none","anisotropy":"isotropic"}
    pd.DataFrame([{"radius":rad,"estimate":endpoint(process(study,radius_spec,rad),radius_spec),"scope":"different outcome definition"} for rad in [.8,1.,1.2]]).to_csv(out/"separate_radius_sensitivity.csv",index=False)
    after=verify_korthals_locked_source_manifest(build_korthals_source_manifest_v2("data"))
    assert before==after
    summary={"status":"PASS","source_manifest_fingerprint":before["source_manifest_fingerprint"],"commit":os.environ.get("GITHUB_SHA"),"run_id":os.environ.get("GITHUB_RUN_ID"),"participants":10,"trials":914,"observations":len(d),"proposed":len(all_specs),"evaluated":len(results),"all_finite":True,"four_reference_reproductions":"pass","negative_estimates":int((results.estimate<0).sum()),"min":float(results.estimate.min()),"max":float(results.estimate.max()),"interpretation":"Exploratory one-factor-at-a-time fixed-radius sensitivity; no joint multiverse interaction claim. Changed radii are separate outcomes."}
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary))
if __name__=="__main__":main()
