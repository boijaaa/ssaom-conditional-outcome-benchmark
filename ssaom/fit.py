"""Regularized discrete-time logistic model. NumPy optional."""
from __future__ import annotations
import math
import random
from .core import tokens, PRAISE

NAMES=("intercept","novel","coherent","novel_x_coherent","yours","summary","self_excite")
def rows(sample, gamma=.8):
    if not 0<gamma<1: raise ValueError("gamma must be within (0,1)")
    n,c,a,s=(sample[k] for k in ("novel","coherent","yours","summary"))
    if any(v not in (0,1) for v in (n,c,a,s)): raise ValueError("experimental factors must be binary")
    h=0.
    for word in tokens(sample["text"]):
        y=float(word in PRAISE)
        yield [1,n,c,n*c,a,s,h],y
        h=gamma*h+y

def fit(samples, gamma=.8, l2=.01, max_iter=100, tol=1e-8):
    import numpy as np
    if l2<=0: raise ValueError("l2 must be positive")
    samples=list(samples)
    data=[r for s in samples for r in rows(s,gamma)]
    if not data: raise ValueError("no English words")
    X=np.asarray([a for a,_ in data],dtype=float); y=np.asarray([b for _,b in data])
    if len(set(y.tolist()))<2: raise ValueError("both praise and non-praise observations required")
    rank=int(np.linalg.matrix_rank(X))
    if rank<X.shape[1]: raise ValueError(f"design is not identifiable: rank {rank}/{X.shape[1]}; vary the factors")
    b=np.zeros(X.shape[1]); penalty=np.ones(len(b))*l2
    penalty[0]=0 # intercept unpenalized
    def objective(v):
        z=X@v
        return float((y*z-np.logaddexp(0,z)).sum()-.5*(penalty*v*v).sum())
    converged=False
    for i in range(max_iter):
        z=X@b; p=1/(1+np.exp(-np.clip(z,-700,700)))
        g=X.T@(y-p)-penalty*b
        H=X.T@(X*(p*(1-p))[:,None])+np.diag(penalty)
        step=np.linalg.solve(H,g)
        scale=1.
        before=objective(b)
        while scale>1e-8 and objective(b+scale*step)<before-1e-10: scale*=.5
        b+=scale*step
        if np.max(np.abs(scale*step))<tol:
            converged=True; break
    return {"coefficients":dict(zip(NAMES,map(float,b))),"samples":len(samples),"words":len(y),
            "praise_rate":float(y.mean()),"design_rank":rank,"converged":converged,
            "iterations":i+1,"gamma":gamma,"l2":l2,
            "interpretation":"associations only; tokens within text are dependent; no causal claims or token-level p-values"}

def synthetic(seed=17,repeats=25,length=100,gamma=.8):
    from itertools import product
    rng=random.Random(seed)
    truth=dict(zip(NAMES,[-3.5,-.35,.05,1.15,.55,.45,.45]))
    samples=[]
    for n,c,a,s in product((0,1),repeat=4):
        for j in range(repeats):
            h=0.; out=[]
            for t in range(length):
                x=(1,n,c,n*c,a,s,h)
                z=sum(v*b for v,b in zip(x,truth.values()))
                hit=rng.random()<1/(1+math.exp(-z))
                out.append("brilliant" if hit else "neutral")
                h=gamma*h+hit
            samples.append({"id":f"{n}{c}{a}{s}-{j}","text":" ".join(out),"novel":n,"coherent":c,"yours":a,"summary":s})
    return samples,truth
