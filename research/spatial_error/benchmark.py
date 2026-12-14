import json,time
from pathlib import Path
import numpy as np,pandas as pd
from scipy.linalg import cholesky
from spatial_error import circle_probability,error_covariance,gaussian_condition,occupancy,effect
ROOT=Path(__file__).parent
p=json.loads((ROOT/'protocol.json').read_text()); R,P,T,D=p['replicates'],p['participants'],p['samples_per_condition'],p['draws']; N=2*T; dim=2*N; rad=p['radius_dva']; rng=np.random.default_rng(p['seed'])
def point_cov(v): return np.stack([v[2*i:2*i+2,2*i:2*i+2] for i in range(N)]).reshape(2,T,2,2)
def reshape(a): return a.reshape(-1,P,2,T,2)
def draw_intervals(rng,mean,chol,chunk=16):
    los=[];his=[]
    for j in range(0,len(mean),chunk):
        a=mean[j:j+chunk]; b=len(a); z=rng.standard_normal((b,D,P,dim)) @ chol.T
        vals=effect(occupancy((a[:,None]+z).reshape(b,D,P,2,T,2),rad))
        q=np.quantile(vals,[.025,.975],axis=1);los.extend(q[0]);his.extend(q[1]);
    return np.array(los),np.array(his)
def run():
    rows=[];ints=[];details=[]
    prior_cov=error_covariance(T,2,np.eye(2)*p['latent_sd_dva']**2,p['latent_rho']); Lp=cholesky(prior_cov,lower=True)
    for s in p['scenarios']:
        start=time.time(); sd=np.array(s['sd']); a=np.diag(sd**2); a[0,1]=a[1,0]=s.get('corr',0)*sd.prod(); b=np.eye(2)*s.get('shared_sd',0)**2; c=a+b
        ec=error_covariance(T,2,a,s.get('rho',0.),b); L=cholesky(ec,lower=True); mu=np.repeat(np.array([[.70,0],[.70 if s.get('null') else 1.10,0]]),T,axis=0).ravel(); bias=np.tile(s.get('bias',[0,0]),N)
        latent=mu+rng.standard_normal((R,P,dim))@Lp.T; obs=latent+bias+rng.standard_normal((R,P,dim))@L.T; truth_labels=occupancy(reshape(latent),rad); truth=effect(truth_labels)
        o=reshape(obs); corrected=reshape(obs-bias); var=np.trace(c)/2; iso=np.eye(2)*var
        posterior,pc=gaussian_condition(obs,mu,prior_cov,bias,ec)
        methods={'hard':occupancy(o,rad),'expanded_1.2':occupancy(o,1.2),'contracted_0.8':occupancy(o,.8),'bias_corrected_hard':occupancy(corrected,rad),'legacy_isotropic_soft':circle_probability(o,iso,rad),'matched_marginal_soft':circle_probability(corrected,c,rad),'proper_posterior_oracle':circle_probability(reshape(posterior),point_cov(pc),rad)}
        for name,prob in methods.items():
            est=effect(prob);err=est-truth; brier=((np.asarray(prob,float)-truth_labels)**2).mean(axis=(1,2,3)); nonzero=np.abs(truth)>1e-12; wrong=(np.sign(np.where(np.abs(est[nonzero])<=1e-12,0,est[nonzero]))!=np.sign(truth[nonzero]))
            rows.append(dict(scenario=s['id'],method=name,n=R,bias=err.mean(),bias_mcse=err.std(ddof=1)/np.sqrt(R),rmse=np.sqrt(np.mean(err**2)),mae=np.abs(err).mean(),sign_disagreement=wrong.mean(),n_nonzero=int(nonzero.sum()),brier=brier.mean(),mean_estimate=est.mean(),mean_truth=truth.mean()))
            details.extend(dict(scenario=s['id'],replicate=i,method=name,truth=truth[i],estimate=est[i],brier=brier[i]) for i in range(R))
        for name,mean,cov in [('legacy_iid_perturbation',obs,np.eye(dim)*var),('matched_iid_perturbation',obs-bias,np.kron(np.eye(N),c)),('matched_joint_perturbation',obs-bias,ec),('proper_posterior_oracle',posterior,pc)]:
            lo,hi=draw_intervals(rng,mean,cholesky(cov,lower=True)); covered=(truth>=lo-1e-12)&(truth<=hi+1e-12); v=covered.mean();ints.append(dict(scenario=s['id'],method=name,n=R,coverage=v,coverage_mcse=np.sqrt(v*(1-v)/R),mean_width=(hi-lo).mean(),excludes_zero=((lo>0)|(hi<0)).mean()))
            for i in range(R): details.append(dict(scenario=s['id'],replicate=i,method=name+'_interval',truth=truth[i],lower=lo[i],upper=hi[i],covered=covered[i]))
        print(s['id'],round(time.time()-start,1),flush=True)
    pd.DataFrame(rows).to_csv(ROOT/'point_results.csv',index=False);pd.DataFrame(ints).to_csv(ROOT/'interval_results.csv',index=False);pd.DataFrame(details).to_csv(ROOT/'replicate_results.csv.gz',index=False,compression={'method':'gzip','mtime':0})
if __name__=='__main__':run()
