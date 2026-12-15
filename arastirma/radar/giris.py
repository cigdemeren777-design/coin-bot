"""N1'in bir saat gecikmeli girişi için ayrı fiyat tahmini. Sinyal üretmez."""
import json
import sys
from pathlib import Path
import numpy as np
import net1 as n


def train(d):
    t,c=d['T'],d['c']
    uygun,x,sonra=n.girdiler(d)
    y=100*(np.roll(c,-1)/c-1)
    borders=n.st.katlar(t)
    results=[]
    for start,end in [*zip(borders,borders[1:]),(t.max(),None)]:
        i=np.flatnonzero(uygun & (t%6==0) & (t<start-74) & (sonra>=1))
        model=n.HistGradientBoostingRegressor(**n.PARAM).fit(x[i],np.clip(y[i],-15,15))
        if end is not None:
            j=np.flatnonzero(uygun & (t>=start) & (t<end) & (t<=t.max()-26))
            a=model.predict(x[j])
            valid=sonra[j]>=1
            results.append(dict(n=int(valid.sum()),missing=int((~valid).sum()),
                         mae=float(np.abs(a[valid]-y[j[valid]]).mean()),
                         last=float(np.abs(y[j[valid]]).mean())))
    out=dict(sha=n.SHA,folds=results,model=n.ihrac(model))
    Path('giris.json').write_text(json.dumps(out,allow_nan=False)+'\n')
    print([np.average([r[k] for r in results],weights=[r['n'] for r in results]) for k in ['mae','last']])


if __name__=='__main__':
    train(n.secim.oku(sys.argv[1],n.SHA)[0])
