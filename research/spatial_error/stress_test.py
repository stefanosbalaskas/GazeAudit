import json,time
from pathlib import Path
import numpy as np,pandas as pd
from scipy.linalg import cholesky
from spatial_error import circle_probability,error_covariance,gaussian_condition,occupancy,effect
ROOT=Path(__file__).parent;p=json.loads((ROOT/'extension_protocol.json').read_text());R,P,T,D=(p[k] for k in ['replicates','participants','samples_per_condition','draws']);N=2*T;dim=2*N;rng=np.random.default_rng(p['seed'])
def shape(a):return a.reshape(-1,P,2,T,2)
def pointcov(v):return np.stack([v[2*i:2*i+2,2*i:2*i+2] for i in range(N)]).reshape(2,T,2,2)
def intervals(mean,chol):
    out=[]
    for i in range(0,R,16):
        a=mean[i:i+16];v=a[:,None]+rng.standard_normal((len(a),D,P,dim))@chol.T;out.append(np.quantile(effect(occupancy(v.reshape(len(a),D,P,2,T,2))),[.025,.975],axis=1).T)
    return np.concatenate(out)
rows=[];ints=[];detail=[]
for scenario in p['scenarios']:
    mu=np.repeat([[.7,0],[1.1,0]],T,axis=0).ravel(); bias=np.tile([.25,-.15],N); a=np.array([[.42**2,.5*.42*.20],[.5*.42*.20,.20**2]]); prior=error_covariance(T,2,np.eye(2)*.38**2,.4); ec=error_covariance(T,2,a,.75);L=cholesky(ec,lower=True)
    latent=mu+rng.standard_normal((R,P,dim))@cholesky(prior,lower=True).T
    prior_assumed=prior.copy()
    if scenario=='mixture_latent':
        shift=rng.choice([-.3,.3],size=(R,P,2));latent=latent.reshape(R,P,2,T,2);latent[...,0]+=shift[...,None];latent=latent.reshape(R,P,dim)
        q=np.zeros((dim,2));q[:2*T:2,0]=1;q[2*T::2,1]=1;prior_assumed+=.3**2*(q@q.T)
    noise=rng.standard_normal((R,P,dim))@L.T; cal=rng.multivariate_normal([.25,-.15],a,size=(R,P,9))
    if scenario=='contaminated_error':
        low=np.sqrt((1-.1*2.5**2)/.9);noise*=np.where(rng.random((R,P,1))<.1,2.5,low);cal=[.25,-.15]+(cal-[.25,-.15])*np.where(rng.random((R,P,9,1))<.1,2.5,low)
    obs=latent+bias+noise; truthlabels=occupancy(shape(latent));truth=effect(truthlabels);calmean=cal.mean(2);c0=cal-calmean[:,:,None];cov=np.einsum('rpki,rpkj->rpij',c0,c0)/8;cov=.75*cov+.25*(np.trace(cov,axis1=-2,axis2=-1)[...,None,None]/2)*np.eye(2)
    post,pc=gaussian_condition(obs,mu,prior_assumed,bias,ec)
    probs={'hard':occupancy(shape(obs)),'known_bias_hard':occupancy(shape(obs-bias)),'legacy_soft':circle_probability(shape(obs),np.eye(2)*np.trace(a)/2),'known_gaussian_marginal':circle_probability(shape(obs-bias),a),'estimated_calibration_soft':circle_probability(shape(obs)-calmean[:,:,None,None,:],cov[:,:,None,None,:,:]),'gaussian_latent_comparator':circle_probability(shape(post),pointcov(pc))}
    for name,pred in probs.items():
        pred=np.asarray(pred,float);est=effect(pred);e=est-truth;bs=((pred-truthlabels)**2).mean(axis=(1,2,3));rows.append(dict(scenario=scenario,method=name,n=R,bias=e.mean(),rmse=np.sqrt(np.mean(e**2)),brier=bs.mean()));detail.extend(dict(scenario=scenario,method=name,replicate=i,truth=truth[i],estimate=est[i],brier=bs[i]) for i in range(R))
    for name,m,c in [('matched_joint_perturbation',obs-bias,ec),('gaussian_latent_comparator',post,pc)]:
        lo,hi=intervals(m,cholesky(c,lower=True)).T;ok=(truth>=lo-1e-12)&(truth<=hi+1e-12);ints.append(dict(scenario=scenario,method=name,n=R,coverage=ok.mean(),mean_width=(hi-lo).mean(),coverage_mcse=np.sqrt(ok.mean()*(1-ok.mean())/R)));detail.extend(dict(scenario=scenario,method=name+'_interval',replicate=i,truth=truth[i],lower=lo[i],upper=hi[i],covered=ok[i]) for i in range(R))
    print(scenario,flush=True)
pd.DataFrame(rows).to_csv(ROOT/'stress_point_results.csv',index=False);pd.DataFrame(ints).to_csv(ROOT/'stress_interval_results.csv',index=False);pd.DataFrame(detail).to_csv(ROOT/'stress_replicates.csv.gz',index=False,compression={'method':'gzip','mtime':0})
