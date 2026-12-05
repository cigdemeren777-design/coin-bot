"""Read-only backtest of two predeclared filters for the hourly breakout."""
import argparse,bisect,json
from pathlib import Path
import numpy as np
from benchmark import (GRID,STANDARD,STRESS,SYMS,SPLITS,atr,close_bar,ema,
                       load,ms,replay,strength_masks)

NEW='LTCUSDT DOTUSDT BCHUSDT AVAXUSDT TRXUSDT UNIUSDT XLMUSDT NEARUSDT'.split()
A_MIN=.006
B_MIN=.007
RIDGE=16
TRAIN_START='2025-09-01'
TRAIN_END='2026-04-01'
PERIODS=(('revisit_a','2026-07-01','2026-10-01'),('revisit_b','2026-10-01','2026-12-04'))

def gen(directory, names):
    btc=load('BTCUSDT',directory).c
    market=(btc>ema(btc,50))&(ema(btc,50)>ema(btc,200))
    btc_change=btc.pct_change(24).to_numpy()
    bars={};signals={};features={}
    for name in names:
        df=load(name,directory)
        a,m,_=strength_masks(df,market)
        bars[name]=df.to_numpy()
        data=np.column_stack([
            (a/df.c).to_numpy(),
            ((df.c-df.h.shift().rolling(24).max())/a).to_numpy(),
            btc_change,
            (df.v/df.v.shift().rolling(24).mean()).to_numpy()
        ])
        x={};z={}
        for i in np.flatnonzero(m.to_numpy()):
            if not np.isfinite(data[i]).all():continue
            p=float(df.c.iloc[i])
            z[int(i)]=data[i]
            x[int(i)]=(max(2*float(a.iloc[i]),.01*p),p,48,1.8)
        signals[name]=x
        features[name]=z
    return bars,signals,features

def path_outcome(rows, signal, index, boundary):
    # Label stops/targets using future bars only after signal time, and
    # never use a trade whose possible exit window crosses training end.
    dist,ref,hold,rr=signal
    start=index+1
    if start+hold>boundary:return None
    fee,slip,spread=STANDARD
    raw=float(rows[start,0]);ask=raw*(1+spread/2)
    if ask>ref*1.005 or raw*(1-spread/2)<=ref-dist:return None
    entry=ask*(1+slip)
    for j in range(start,start+hold):
        x=close_bar(rows[j],entry-dist,entry+rr*dist,spread,j==start+hold-1)
        if x:
            return x[0]/((1-spread/2)*raw)-1
    raise AssertionError('missing label')

def fit(bars,signals,features,lo,hi):
    labels=[]; X=[]
    for s in bars:
        for i,v in signals[s].items():
            if not lo<=i<hi:continue
            y=path_outcome(bars[s],v,i,hi)
            if y is not None:
                labels.append(y);X.append(features[s][i])
    if len(labels)<60:raise ValueError('Insufficient training signal count')
    X=np.array(X);y=np.array(labels)
    low,upper=np.quantile(X,[.01,.99],axis=0)
    clipped=np.clip(X,low,upper)
    center=clipped.mean(axis=0)
    scale=np.maximum(clipped.std(axis=0),1e-8)
    z=(clipped-center)/scale
    intercept=float(y.mean())
    w=np.linalg.solve(z.T@z+RIDGE*np.eye(z.shape[1]),z.T@(y-intercept))
    return dict(low=low,upper=upper,center=center,scale=scale,intercept=intercept,w=w,n=len(labels))
def predict(model,f):
    return float(((np.clip(f,model['low'],model['upper'])-model['center'])/model['scale'])@model['w']+model['intercept'])
def filter_signals(signals,features,model,name):
    if name=='unfiltered':return signals
    return {s:{i:v for i,v in by_i.items() if (features[s][i][0]>=A_MIN if name=='atr_budget' else predict(model,features[s][i])>B_MIN)} for s,by_i in signals.items()}
def gate(out):
    rows=[r for u in out.values() for r in u.values()]
    return dict(positive_each=all(r['standard']['net']>0 and r['stress']['net']>0 for r in rows),
                drawdown=all(r['standard']['drawdown']<=.05 for r in rows),
                adequate=all(sum(r['standard']['trades'] for r in u.values())>=60 and min(r['standard']['trades'] for r in u.values())>=15 for u in out.values()))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--original',type=Path,required=True)
    p.add_argument('--external',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    old=gen(args.original,SYMS)
    new=gen(args.external,NEW)
    ix=lambda x:bisect.bisect_left(GRID,ms(x))
    model=fit(*old,ix(TRAIN_START),ix(TRAIN_END))
    report={'trained_signals':model['n'],'model':{k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in model.items()},'methods':{}}
    print('train signals',model['n'],flush=True)
    for method in ('unfiltered','atr_budget','ridge_net'):
        results={}
        for basket,(bars,signals,features) in [('original',old),('different_pairs',new)]:
            sub=filter_signals(signals,features,model,method)
            results[basket]={}
            for period,a,b in PERIODS:
                s=replay(bars,sub,ix(a),ix(b),STANDARD)
                t=replay(bars,sub,ix(a),ix(b),STRESS)
                results[basket][period]={'standard':s,'stress':t}
                print(method,basket,period,s['trades'],round(s['net'],2),'per trade',None if s['avg'] is None else round(s['avg'],4),'stress',round(t['net'],2),flush=True)
        checks=gate(results)
        print('gate:',method,checks,flush=True)
        report['methods'][method]=dict(results=results,checks=checks,forward=all(checks.values()))
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False))
if __name__=='__main__':
    main()
