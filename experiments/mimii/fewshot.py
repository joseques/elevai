import sys, glob, numpy as np
sys.path.insert(0, '/home/user/scripts'); import detect as D
from sklearn.covariance import LedoitWolf; from sklearn.metrics import roc_auc_score
for d in sorted(glob.glob(sys.argv[1]+'/slider/id_*')):
    nf=sorted(glob.glob(f'{d}/normal/*.wav')); af=sorted(glob.glob(f'{d}/abnormal/*.wav'))
    rng=np.random.default_rng(0); nf=list(rng.permutation(nf)); test_n=nf[:len(af)]; pool=nf[len(af):]
    emb=lambda f:(lambda m:np.r_[m.mean(0),m.std(0)])(D.logmel(f)[0])
    Et=np.array([emb(f) for f in test_n+af]); y=np.r_[np.zeros(len(test_n)),np.ones(len(af))]
    Ep=np.array([emb(f) for f in pool]); row=[]
    for k in [5,10,20,50]:
        aucs=[]
        for s in range(5):
            idx=np.random.default_rng(s).choice(len(Ep),k,replace=False)
            aucs.append(roc_auc_score(y,LedoitWolf().fit(Ep[idx]).mahalanobis(Et)))
        row.append(f'{k}:{np.mean(aucs):.3f}')
    print(d[-5:],' '.join(row),flush=True)
