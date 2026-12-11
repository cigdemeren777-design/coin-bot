import sys, numpy as np
import adaylar as A
from motor import Veri, calistir, ozet, yaz
V=Veri(sys.argv[1]); BAS=V.gun_index("2018-03-05"); BIT=V.n-1
b,e=V.si["BTCUSDT"],V.si["ETHUSDT"]
def W_btc(n):
    W=np.zeros_like(V.C); W[b]=np.nan_to_num(A.s0(V.C[b],n)); return W
def W_be(n, wb=0.5):
    W=np.zeros_like(V.C); W[b]=wb*np.nan_to_num(A.s0(V.C[b],n)); W[e]=(1-wb)*np.nan_to_num(A.s0(V.C[e],n)); return W
def run(W, d=0, m=0.0015, bas=BAS, bit=BIT): return ozet(calistir(V,W,bas,bit,d,maliyet=m)[0], V, bas)
print("== SMA uzunluğu: yalnız BTC vs BTC+ETH (CAGR / düşüş / Sharpe) ==")
for n in (30,40,50,60,80,100,150,200):
    x,y=run(W_btc(n)),run(W_be(n))
    print(f"n={n:3d}  BTC {x['cagr']:+6.1f}% {x['dd']:6.1f}% {x['sharpe']:.2f}   BTC+ETH {y['cagr']:+6.1f}% {y['dd']:6.1f}% {y['sharpe']:.2f}   {'✓' if y['cagr']>x['cagr'] and y['sharpe']>x['sharpe'] else '✗'}")
print("\n== Maliyet ve gecikme (n=50) ==")
for m in (0.001,0.0015,0.0025,0.004):
    for d in (0,1,2):
        x,y=run(W_btc(50),d,m),run(W_be(50),d,m)
        print(f"maliyet {m*100:.2f}% gecikme {d}  BTC {x['cagr']:+6.1f}%  BTC+ETH {y['cagr']:+6.1f}%  fark {y['cagr']-x['cagr']:+5.1f}")
print("\n== Üçte birler ==")
sin=[BAS+(BIT-BAS)*k//3 for k in range(4)]
for k in range(3):
    x,y=run(W_btc(50),bas=sin[k],bit=sin[k+1]),run(W_be(50),bas=sin[k],bit=sin[k+1])
    print(V.gun_tarih(sin[k]),"→",V.gun_tarih(sin[k+1]),f" BTC {x['cagr']:+6.1f}% {x['dd']:6.1f}%  BTC+ETH {y['cagr']:+6.1f}% {y['dd']:6.1f}%")
print("\n== Yıllar ==")
x,y=run(W_btc(50)),run(W_be(50))
for yil in x["yillar"]: print(yil, f"BTC {x['yillar'][yil]:+7.1f}%  BTC+ETH {y['yillar'][yil]:+7.1f}%")
print("\n== Ağırlık (BTC payı) ==")
for wb in (0.3,0.4,0.5,0.6,0.7,1.0):
    y=run(W_be(50,wb)); print(f"BTC %{wb*100:.0f}: CAGR {y['cagr']:+6.1f}% düşüş {y['dd']:6.1f}% Sharpe {y['sharpe']:.2f}")
print("\n== Yalnız ETH SMA50 ==")
W=np.zeros_like(V.C); W[e]=np.nan_to_num(A.s0(V.C[e],50)); yaz("ETH sma50", run(W))
W=np.zeros_like(V.C); W[e]=1; yaz("ETH al-tut", run(W))
