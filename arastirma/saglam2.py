import sys, numpy as np
exec(open("saglam.py").read().split('print("== SMA')[0])
print("== 1 gün gecikmeli (insan gerçekçiliği): yalnız BTC vs BTC+ETH ==")
xs,ys=[],[]
for n in (30,40,50,60,80,100,150,200):
    x,y=run(W_btc(n),1),run(W_be(n),1); xs.append(x['cagr']); ys.append(y['cagr'])
    print(f"n={n:3d}  BTC {x['cagr']:+6.1f}% {x['dd']:6.1f}% {x['sharpe']:.2f}   BTC+ETH {y['cagr']:+6.1f}% {y['dd']:6.1f}% {y['sharpe']:.2f}   {'✓' if y['cagr']>x['cagr'] else '✗'}")
print("ortalama CAGR (gecikmeli): BTC", round(np.mean(xs),1), "BTC+ETH", round(np.mean(ys),1))
xs,ys=[],[]
for n in (30,40,50,60,80,100,150,200):
    x,y=run(W_btc(n)),run(W_be(n)); xs.append(x['cagr']); ys.append(y['cagr'])
print("ortalama CAGR (gecikmesiz): BTC", round(np.mean(xs),1), "BTC+ETH", round(np.mean(ys),1))
# rastgele başlangıç: 2 yıllık pencerelerde kim önde
print("\n== 2 yıllık kayan pencereler (her 90 günde bir başlangıç), n=50 ==")
kaz=0; tot=0; dfs=[]
for bas in range(BAS, BIT-730, 90):
    x,y=run(W_btc(50),bas=bas,bit=bas+730),run(W_be(50),bas=bas,bit=bas+730)
    tot+=1; kaz+= y['cagr']>x['cagr']; dfs.append(y['cagr']-x['cagr'])
print(f"BTC+ETH önde: {kaz}/{tot} pencere, ortanca fark {np.median(dfs):+.1f} puan")
