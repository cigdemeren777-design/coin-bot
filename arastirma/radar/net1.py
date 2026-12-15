"""N1. Çevrimdışı araştırma. Komut ve karar koşulları NET1_ONKAYIT.md dosyasındadır."""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

import saatlik as st
import secim
import yon
from ortak import rapor, tarih

SHA = '0341780e32d53b112602dec93b7015a8424c2435b7a1b6e10c15ea5ba2cce457'
PARAM = dict(max_iter=60, max_leaf_nodes=7, min_samples_leaf=250, learning_rate=.05,
             l2_regularization=10, early_stopping=False, random_state=20261214)
VADES = (1, 4, 24, 168)
ISIM = [f'{k}_{n}' for n in VADES for k in ('coin','btc','fark')] + [
    'saatlik_std24','konum24','log_hacim24','pay4']


def girdiler(d):
    t, s, c, v = (d[k] for k in ('T','s','c','v'))
    once, sonra = st.sureler(t, s)
    b = np.flatnonzero(s == list(d['semboller']).index('BTCUSDT'))
    idx = np.full(int(t.max()-t.min()+1), -1, np.int32)
    idx[t[b]-t.min()] = b
    j = idx[t-t.min()]
    hi = st.hizala(d['hi'],24,np.max)
    lo = st.hizala(d['l'],24,np.min)
    uygun = ((once>=168) & (j>=0) & (once[j]>=168) & (d['h']>=5e6)
             & (d['atr']>0) & ((hi-lo)/c<=.25))
    f = []
    for n in VADES:
        r = st.getiri(c,n)
        f.extend((r,r[j],r-r[j]))
    f.extend((st.hizala(st.getiri(c,1),24,np.std),
              np.divide(c-lo,hi-lo,out=np.full_like(c,.5),where=hi>lo),
              np.log1p(d['h']),st.hizala(v,4,np.sum)/np.maximum(1,d['h'])))
    x = np.column_stack(f)
    x[~uygun] = np.nan
    if not np.isfinite(x[uygun]).all():
        raise ValueError('Geçersiz girdi')
    return uygun, x, sonra


def rejim(d, kod, esit, egitim, test):
    """geritest.py model_ogren içindeki BTC 73 grupları, 48 saat kümeli ağırlıklar."""
    t = d['T']
    arti = d['r']>0
    taban = arti[egitim].mean()
    k = kod[list(d['nolar']).index(73)]
    grup = np.where(k==0,0,np.where(k<=2,1,2))
    puan = np.full(len(t),np.nan)
    gerekli = np.r_[egitim,test]
    for g in (0,1,2):
        a = egitim[grup[egitim]==g]
        i = gerekli[grup[gerekli]==g]
        if not len(i):
            continue
        w0 = 0.
        if len(np.unique(t[a]//24)) < 30:
            a = egitim
        else:
            p = arti[a].mean()
            fark = p-taban
            resid = np.bincount(t[a]//48, weights=arti[a]-p)
            var = resid@resid/len(a)**2
            z = fark/math.sqrt(var) if var>1e-12 else 99*np.sign(fark)
            if abs(z)>2 and len(a)>=50:
                w0 = round(float(100*fark*(1-(2/z)**2)),3)
        w = st.agirliklar(t,d['nolar'],kod,a,arti)
        z = np.zeros(len(i),np.longdouble)
        for oy, agirlik in zip(kod,w):
            if agirlik.any():
                z += agirlik[oy[i]]
        puan[i] = np.fromiter((round(w0+float(v),2) for v in z),float,len(i))
    alt = st.esikler(puan[egitim],esit[egitim])[0]
    return puan[test]>=alt,alt


def hedef(d,sonra):
    _,r,kopuk,y = yon.olcum(d,sonra,np.arange(len(sonra)),1,.0015)
    return np.where(kopuk,-15.,np.clip(r,-15.,15.)),y


def egit(x,r,y,i):
    a = x[i]
    return (HistGradientBoostingRegressor(**PARAM).fit(a,r[i]),
            HistGradientBoostingClassifier(**PARAM).fit(a,y[i]))


def ihrac(m):
    # Yalnız sayısal ayrımlar. Yaprak değerlerinde öğrenme oranı zaten var.
    def agac(nodes):
        return [[float(n['value'])] if n['is_leaf'] else
                [int(n['feature_idx']),float(n['num_threshold']),int(n['left']),int(n['right'])]
                for n in nodes]
    return dict(taban=float(m._baseline_prediction.item()),agaclar=[agac(p[0].nodes) for p in m._predictors])


def oku_model(m,x):
    y = m['taban']
    for agac in m['agaclar']:
        n = agac[0]
        while len(n)>1:
            n = agac[n[2] if x[n[0]]<=n[1] else n[3]]
        y += n[0]
    return y


def kos(d,hedef_yol):
    t = d['T']
    uygun,x,sonra = girdiler(d)
    r,y = hedef(d,sonra)
    kod,esit = st.oylar(d)
    sinir = st.katlar(t)
    kat = np.searchsorted(sinir,t,side='right')-1
    eski = np.zeros(len(t),bool)
    yeni = eski.copy()
    skor = np.full(len(t),np.nan)
    olasilik = skor.copy()
    hatalar = []
    for no, (bas,bit) in enumerate(zip(sinir,sinir[1:])):
        i = np.flatnonzero((t<bas-74) & uygun & (t%6==0))
        j = np.flatnonzero((kat==no) & uygun & (t<=t.max()-26))
        e = np.flatnonzero((t<bas-74) & np.isfinite(d['r']))
        assert t[i].max()+74<t[j].min() and t[e].max()+74<t[j].min()
        eski[j],alt = rejim(d,kod,esit,e,j)
        reg,clf = egit(x,r,y,i)
        skor[j] = reg.predict(x[j])
        olasilik[j] = clf.predict_proba(x[j])[:,1]
        yeni[j] = eski[j] & (skor[j]>=.30) & (olasilik[j]>=.52)
        satir = dict(kat=no+1,egitim=len(i),son_egitim=int(t[i].max()),bas=bas,bit_haric=bit,
                     test=len(j),esik=alt,brier=np.mean((y[j]-olasilik[j])**2),
                     sabit=np.mean((y[j]-y[i].mean())**2))
        hatalar.append(satir)
        print(no+1,len(i),len(j),int(eski[j].sum()),int(yeni[j].sum()),flush=True)
    def ort(k):
        return np.average([h[k] for h in hatalar],weights=[h['test'] for h in hatalar])
    sonuc = dict(sha256=SHA,parite=len(d['semboller']),satir=len(t),ilk=tarih(t.min()//24),
                 son=tarih(t.max()//24),eksik=np.isnan(d['r']).sum(),egitimler=hatalar,
                 brier=ort('brier'),sabit=ort('sabit'))
    for ad,sec in [('R',eski),('N1',yeni)]:
        a = yon.deger(d,sec,kat,sonra,True if ad=='R' else ort('brier')<ort('sabit'))
        if ad=='N1':
            a['kosullar']['kiyas'] = bool(a['n'] and a['gun_net']>sonuc['R']['gun_net'])
            a['gecti'] = all(a['kosullar'].values())
        sonuc[ad]=a
    i = yon.cakismasiz(d,yeni,1)
    up,net,eksik,ortak = yon.olcum(d,sonra,i,1,.0015)
    with (hedef_yol/'net1_islem.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['kat','sembol','karar_unix_sn','net_tahmin_pct','ortak_puan','net_pct','eksik','ortak_basari'])
        for j,k in enumerate(i):
            w.writerow([kat[k]+1,d['semboller'][d['s'][k]],int(t[k])*3600,round(skor[k],6),
                        round(olasilik[k],6),round(net[j],6),int(eksik[j]),int(ortak[j])])
    # Nihai modeller son sınamayı puanlamak için kullanılmaz.
    i = np.flatnonzero(uygun & (t%6==0) & (t<t.max()-74))
    reg,clf = egit(x,r,y,i)
    model = dict(surum='N1',canli=False,sha256=SHA,girdi=ISIM,n=len(i),son_saat=int(t[i].max()),
                 getiri=ihrac(reg),ortak_logit=ihrac(clf))
    dene=x[i[::max(1,len(i)//500)]]
    np.testing.assert_allclose([oku_model(model['getiri'],z) for z in dene],reg.predict(dene),atol=1e-10)
    np.testing.assert_allclose([oku_model(model['ortak_logit'],z) for z in dene],clf.decision_function(dene),atol=1e-10)
    (hedef_yol/'net1_model.json').write_text(json.dumps(model,allow_nan=False,separators=(',',':'))+'\n')
    sonuc['son_egitim']=len(i)
    rapor(sonuc,hedef_yol/'net1_sonuc.json')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arsiv')
    p.add_argument('cikti',type=Path)
    args=p.parse_args()
    d,_,_=secim.oku(args.arsiv,SHA)
    kos(d,args.cikti)
