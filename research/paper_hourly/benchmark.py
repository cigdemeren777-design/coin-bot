"""Fixed hourly strategy comparison on public Spot candles. Research only."""
import argparse, bisect, collections, hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from coinbot.config import Config
from coinbot.strategy import Candle, evaluate, btc_ok
ROOT=Path('.paper-hourly-data')
SYMS='BTCUSDT ETHUSDT SOLUSDT BNBUSDT XRPUSDT DOGEUSDT ADAUSDT LINKUSDT'.split()
H=3600000
def ms(date):return int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp()*1000)
GRID=np.arange(ms('2025-08-01'),ms('2026-12-04'),H)
SPLITS=(('development','2025-09-01','2026-04-01'),('validation','2026-04-01','2026-07-01'),
        ('test_a','2026-07-01','2026-10-01'),('test_b','2026-10-01','2026-12-04'))
METHODS=('score_port','channel','pullback','weekly_rotation')
STRESS=(.001,.001,.002)
STANDARD=(.001,.0005,.001)
def load(symbol,directory,grid=GRID):
    f=directory/(symbol+'.csv')
    df=pd.read_csv(f)
    required=['t','o','h','l','c','v']
    if df.columns.to_list()!=required:raise ValueError(f'Bad columns: {symbol}')
    df=df[(df.t>=grid[0])&(df.t<=grid[-1])].sort_values('t')
    if not np.array_equal(df.t.to_numpy(),grid):raise ValueError(f'Missing/repeated times: {symbol} {len(df)}/{len(grid)}')
    if (not np.isfinite(df.to_numpy()).all() or (df[['o','h','l','c']]<=0).any().any() or (df.v<0).any()
        or (df.h<df[['o','c']].max(axis=1)).any() or (df.l>df[['o','c']].min(axis=1)).any()):
        raise ValueError(f'Invalid price/volume: {symbol}')
    return df.set_index('t')
def ema(x,n):return x.ewm(span=n,adjust=False,min_periods=n).mean()
def atr(f):
    r=pd.concat((f.h-f.l,(f.h-f.c.shift()).abs(),(f.l-f.c.shift()).abs()),axis=1).max(axis=1)
    return r.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
def bars(df):
    return [Candle(int(t),*map(float,row),int(t)+H-1) for t,row in zip(df.index,df.to_numpy())]
def strength_masks(f,btc_ok_mask):
    c=f.c
    regime=(c>ema(c,50))&(ema(c,50)>ema(c,200))&btc_ok_mask
    a=atr(f)
    valid=(a/c).between(.0015,.06)
    channel=regime&valid&(c>f.h.shift().rolling(24).max())
    e20=ema(c,20)
    diff=c.diff()
    up=diff.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    down=(-diff.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100*up/(up+down)
    pull=regime&valid&(c>e20)&(c.shift()<=e20.shift())&(rsi.shift()<=48)
    return a,channel,pull
def fixed_signals(data):
    btc=data['BTCUSDT'].c
    btc_trend=(btc>ema(btc,50))&(ema(btc,50)>ema(btc,200))
    br=bars(data['BTCUSDT'])
    old_btc=np.array([i>=298 and btc_ok(br[i-298:i+1]) for i in range(len(br))])
    cfg=Config(threshold=95)
    strength={s:f.c.pct_change(168).to_numpy() for s,f in data.items()}
    over={s:(f.c>ema(f.c,200)).to_numpy() for s,f in data.items()}
    outputs={m:{s:{} for s in data} for m in METHODS}
    avs={}; arrs={}
    for s,f in data.items():
        rb=bars(f);arrs[s]=f.c.to_numpy()
        a,channel,pull=strength_masks(f,btc_trend)
        av=a.to_numpy();avs[s]=av
        for key, m in [('channel',channel),('pullback',pull)]:
            for i in np.flatnonzero(m.to_numpy()):
                p=arrs[s][i]
                outputs[key][s][int(i)]=(float(max(2*av[i],.01*p)),p,48,1.8)
        coarse=(f.c>f.h.shift().rolling(20).max())&(f.v>=2*f.v.shift().rolling(20).mean())
        for i in np.flatnonzero(coarse.to_numpy()&old_btc):
            q=evaluate(rb[i-298:i+1],cfg,True)
            if q.signal:outputs['score_port'][s][int(i)]=(float(max(2*av[i],.01*q.price)),q.price,48,1.8)
    for i,t in enumerate(GRID):
        instant=datetime.fromtimestamp((int(t)+H)/1000,timezone.utc)
        if instant.weekday()!=0 or instant.hour!=0 or not btc_trend.iloc[i]:continue
        choices=[s for s in data if np.isfinite(strength[s][i]) and strength[s][i]>0 and over[s][i] and np.isfinite(avs[s][i])]
        if 'BTCUSDT' not in choices and not np.isfinite(strength['BTCUSDT'][i]):continue
        choices=[s for s in choices if s=='BTCUSDT' or strength[s][i]>strength['BTCUSDT'][i]]
        for s in sorted(choices,key=lambda x:(-strength[x][i],x))[:2]:
            p=arrs[s][i]
            outputs['weekly_rotation'][s][i]=(float(max(4*avs[s][i],.025*p)),p,168,None)
    return outputs
def close_bar(bar,stop,target,spread,expired):
    o,h,l,c=(float(x)*(1-spread/2) for x in bar[:4])
    if o<=stop:return o,'stop'
    if target is not None and o>=target:return target,'target'
    if l<=stop:return stop,'stop'
    if target is not None and h>=target:return target,'target'
    return (c,'timeout') if expired else None
def replay(arr, signals, lo, hi, costs=STANDARD, grid=GRID, limit=3):
    fee,slip,spread=costs
    balance=peak=1000.; dd=0.; positions={}; trades=[]; calendar=collections.defaultdict(float); syms=sorted(arr); exit_counts=collections.Counter()
    daily=0.; prev_day=None; exposure=0.; active_hours=0; same_path_before_cost=0.
    for i in range(lo,hi):
        day=int(grid[i]//86400000)
        if day!=prev_day:daily=0.;prev_day=day
        for symbol in syms:
            signal=signals[symbol].get(i-1)
            if signal is None or symbol in positions or len(positions)>=limit or balance<50 or daily<=-30:continue
            dist,ref,hold,rr=signal
            if i+hold>hi:continue
            op=float(arr[symbol][i][0]);ask=op*(1+spread/2)
            if ask>ref*1.005 or op*(1-spread/2)<=ref-dist:continue
            entry=ask*(1+slip)
            positions[symbol]=(50*(1-fee)/entry,entry-dist,entry+rr*dist if rr else None,i+hold-1,op)
            balance-=50
        active_hours+=bool(positions)
        exposure+=50*len(positions)
        for symbol,(qty,stop,target,expiry,raw_entry) in list(positions.items()):
            exit=close_bar(arr[symbol][i],stop,target,spread,i>=expiry)
            if exit is None:continue
            bid,why=exit;value=qty*bid*(1-slip)*(1-fee); net=value-50
            # Strip the modelled costs from the same selected fills without
            # changing the trade path, eligibility, or exit trigger.
            same_path_before_cost+=50*(bid/(1-spread/2)/raw_entry-1)
            balance+=value;daily+=net;calendar[day]+=net;trades.append((symbol,net));exit_counts[why]+=1
            del positions[symbol]
        mark=balance+sum(p[0]*float(arr[s][i][3])*(1-spread/2)*(1-slip)*(1-fee) for s,p in positions.items())
        peak=max(peak,mark);dd=max(dd,1-mark/peak)
    if positions:raise AssertionError('split spill')
    result=collections.Counter()
    for s,p in trades:result[s]+=p
    pnl=balance-1000
    return dict(net=pnl,same_path_before_cost=same_path_before_cost,trades=len(trades),avg=pnl/len(trades) if trades else None,win=sum(p>0 for _,p in trades),drawdown=dd,avg_capital=exposure/(hi-lo),active_fraction=active_hours/(hi-lo),by_symbol=dict(result),exits=dict(exit_counts),
                daily=[calendar[x] for x in range(int(grid[lo]//86400000),int(grid[hi-1]//86400000)+1)])
def gate(pred,method):
    a,b=pred['test_a']['base'],pred['test_b']['base']
    combined=collections.Counter()
    for period in (a,b):
        for s,net in period['by_symbol'].items():combined[s]+=net
    gains=[x for x in combined.values() if x>0]; concentration=max(gains)/sum(gains) if gains else 1.
    r=np.random.default_rng(5122026)
    draws=[]
    for x in (a,b):
        daily=x['daily']
        blocks=[sum(daily[j:j+7]) for j in range(len(daily)-6)]
        draws.append(r.choice(blocks,size=(5000,len(daily)//7)).sum(axis=1))
    lower=float(np.quantile(draws[0]+draws[1],.05))
    total,per=(24,8) if method=='weekly_rotation' else (60,15)
    checks=dict(positive_each_half=all(x['net']>0 for x in (a,b)),both_stress_positive=all(pred[k]['stress']['net']>0 for k in ('test_a','test_b')),
                sufficient_trades=sum(x['trades'] for x in (a,b))>=total and min(x['trades'] for x in (a,b))>=per,
                max_drawdown=all(x['drawdown']<=.05 for x in (a,b)),bootstrap_lower_positive=lower>0,concentration_ok=concentration<=.5)
    return dict(advance=all(checks.values()),checks=checks,lower_usdt=lower,concentration=concentration)
def main():
    p=argparse.ArgumentParser();p.add_argument('--market',type=Path,default=ROOT/'market');p.add_argument('--output',type=Path,default=ROOT/'metrics.json');args=p.parse_args()
    data={s:load(s,args.market) for s in SYMS}
    sig=fixed_signals(data);arr={s:f.to_numpy() for s,f in data.items()}
    out={}
    for m in METHODS:
        out[m]={}
        for f,a,b in SPLITS:
            lo,hi=bisect.bisect_left(GRID,ms(a)),bisect.bisect_left(GRID,ms(b))
            largest=2 if m=='weekly_rotation' else 3
            base=replay(arr,sig[m],lo,hi,limit=largest);stress=replay(arr,sig[m],lo,hi,STRESS,limit=largest)
            out[m][f]={'base':base,'stress':stress}
            print(m,f,base['trades'],round(base['net'],2),'max dd',round(base['drawdown']*100,2),'stress',round(stress['net'],2),flush=True)
        print('gate',m,gate(out[m],m),flush=True)
    args.output.write_text(json.dumps({'candles':len(GRID)*len(SYMS),'bench':out,'gates':{m:gate(out[m],m) for m in METHODS}},indent=2,allow_nan=False))
if __name__=='__main__':main()
