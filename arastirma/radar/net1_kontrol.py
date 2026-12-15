"""İkinci kontrol ve seçim sonrasında 1.000 USDT örneği. Model seçiminde kullanılmaz."""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import net1
import geritest
from botlar import net_izle
from ortak import rapor, tarih


def denetle(d):
    t, s, c = d['T'], d['s'], d['c']
    uygun,x,sonra = net1.girdiler(d)
    # Sınama saatinden sonraki verileri silince o ana kadar hiçbir girdi değişmemeli.
    son = t <= net1.st.katlar(t)[-2]
    kisa = {k:(v[son] if k in ['T','s','c','v','hi','l','h','atr'] else v) for k,v in d.items()}
    maske, once, _ = net1.girdiler(kisa)
    np.testing.assert_array_equal(uygun[son],maske)
    np.testing.assert_allclose(x[son],once,equal_nan=True,rtol=0,atol=0)
    # Ana geritest.py ile aynı arşiv alt kümesinde eski kararların kontrolü.
    kod, esit = net1.st.oylar(d)
    e=np.flatnonzero((t<net1.st.katlar(t)[0]-74)&np.isfinite(d['r']))[::50]
    j=np.flatnonzero(t>=net1.st.katlar(t)[0])[::200]
    sec,alt=net1.rejim(d,kod,esit,e,j)
    def satir(i):
        return dict(T=int(t[i])*geritest.SAAT, r=float(d['r'][i]), atr=float(d['atr'][i]),
                    k=d['k'][:,i].tobytes().decode())
    nolar=d['nolar'].tolist()
    egitim=[satir(i) for i in e]
    test=[satir(i) for i in j]
    model=geritest.model_ogren(egitim,nolar)
    geritest._hazirla(egitim+test,nolar,model)
    oran=sum(geritest.karne.esit_al(a['y'],a['a']) for a in egitim)/len(egitim)
    esik=max(.5,geritest._yuzdelik([a['skr'] for a in egitim], max(.02,oran)))
    assert esik==alt
    np.testing.assert_array_equal(sec,[a['skr']>=esik for a in test])
    # Canlı standart kütüphane hesabı. Arşivde saatlik hacimler ve 24 saatlik
    # toplam ayrı yuvarlandığından toplamı özgün arşiv değerine eşitle.
    m=net_izle.yukle()
    btc={t[i]:i for i in np.flatnonzero(s==list(d['semboller']).index('BTCUSDT'))}
    def seri(i):
        a=[SimpleNamespace(c=c[j],qv=d['v'][j],h=d['hi'][j],l=d['l'][j]) for j in range(i-168,i+1)]
        a[-24].qv += d['h'][i]-sum(z.qv for z in a[-24:])
        return a
    ornek=np.flatnonzero(uygun)[::2000]
    for i in ornek:
        z=net_izle.girdi(seri(i),seri(btc[t[i]]))
        np.testing.assert_allclose(z,x[i],rtol=1e-10,atol=1e-12)
        for k in ('getiri','ortak_logit'):
            assert net_izle.puan(m[k],z)==net1.oku_model(m[k],x[i])
    print('Eski karar, canlı model örnekleri, kesilen veri:',len(j),len(ornek),son.sum())


def sermaye(d, klasor):
    # Yalnız bu sınavda tüm N1 fiyat yolları tam. Boşluk varsa örnek üretme.
    t, s, c = d['T'],d['s'],d['c']
    ilk={ad:np.flatnonzero(s==i) for i,ad in enumerate(d['semboller'])}
    giris=defaultdict(list)
    with (klasor/'net1_islem.csv').open() as f:
        for a in csv.DictReader(f):
            h=int(a['karar_unix_sn'])//3600
            k=a['sembol']
            ix=ilk[k]
            i=ix[np.searchsorted(t[ix],h)]
            assert a['eksik']=='0' and s[i]==s[i+25] and t[i]==h and t[i+25]==h+25
            r=100*(c[i+25]/c[i+1]*.9985/1.0015-1)
            assert abs(r-float(a['net_pct']))<=.00000051
            giris[h+1].append((k,i+1))
    nakit=tepe=1000.
    adet=atlan=zirve=0
    dusus=0.
    acik={}
    bas=net1.st.katlar(t)[0]
    for h in range(bas,t.max()+1):
        for k,(n,i) in list(acik.items()):
            if h==t[i]+24:
                nakit+=n*c[i+24]*.9985
                del acik[k]
        for k,i in sorted(giris[h]):
            assert k not in acik
            if nakit<10:
                atlan+=1
                continue
            nakit-=10
            adet+=1
            acik[k]=(10/(1.0015*c[i]),i)
        zirve=max(zirve,len(acik))
        varlik=nakit+sum(n*c[i+h-t[i]]*.9985 for n,i in acik.values())
        tepe=max(tepe,varlik)
        dusus=max(dusus,100*(1-varlik/tepe))
    assert not acik
    return dict(bas=tarih(bas//24),son=tarih(t.max()//24),ilk=1000,buyukluk=10,
                bitis=nakit,adet=adet,atlan=atlan,azami_acik=zirve,azami_dusus_yuzde=dusus)


if __name__=='__main__':
    d,_,_=net1.secim.oku(sys.argv[1],net1.SHA)
    denetle(d)
    klasor=Path(sys.argv[2])
    rapor(sermaye(d,klasor),klasor/'net1_sermaye.json')
