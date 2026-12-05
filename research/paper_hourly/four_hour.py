"""Four-hour trend study with next-hour execution and no account access."""
import argparse,bisect,collections,json
from pathlib import Path
import numpy as np
import pandas as pd
from benchmark import GRID,H,STANDARD,STRESS,SYMS,atr,ema,load,ms
from cost_gate import NEW

PERIODS=(('development','2025-09-01','2026-04-01'),('validation','2026-04-01','2026-07-01'),
         ('test_a','2026-07-01','2026-10-01'),('test_b','2026-10-01','2026-12-04'),
         ('sept_oct','2026-09-01','2026-11-01'),('nov','2026-11-01','2026-12-01'))
def aggregate(frame):
    # Keep close time as the offset of the last input hour, not the opening
    # time of the four-hour period. A trailing partial group is unusable.
    frame=frame.copy()
    frame['last']=frame.index
    group=frame.groupby(frame.index//(4*H),sort=True)
    result=group.agg(o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'),last=('last','last'),hours=('last','size'))
    return result[(result.hours==4)&((result['last']+H)%(4*H)==0)].set_index('last').drop(columns='hours')
def state(arrays, btc_frame):
    btc=aggregate(btc_frame).c
    fast=ema(btc,42);slow=ema(btc,126)
    regime=(btc>fast)&(fast>slow)&(fast>fast.shift(6))
    market={bisect.bisect_left(GRID,t)+1:bool(v) for t,v in regime.items()}
    table={}; data={}
    for s, f in arrays.items():
        g=aggregate(f);c=g.c; fast=ema(c,42)
        slow=ema(c,126);rr=atr(g)
        high=g.h.shift(1).rolling(20).max()
        # "New" means transition into a breakout, not repeated bars above
        # their progressively increasing rolling highs.
        br=(c>high);cross=br&~br.shift(1,fill_value=False)
        signal=(c>fast)&(fast>slow)&cross
        rows={}
        for t,sig,ref,a,fma in zip(g.index,signal,c,rr,fast):
            if not (np.isfinite(a) and a>0 and np.isfinite(fma)):continue
            ix=bisect.bisect_left(GRID,t)+1
            rows[ix]=(bool(sig),float(ref),float(a),bool(ref<=fma))
        table[s]=rows;data[s]=f.to_numpy()
    return data,table,market
def replay(arr, signals, market, lo, hi, costs=STANDARD, filtered=True, grid=GRID, limit=3):
    fee,slip,spread=costs
    equity=cash=peak=1000.; dd=0.;positions={};closed=[];watch=collections.Counter()
    sym=sorted(arr);days=-1; today=0.; gross_path=0.; cap=0.; hours_out=0
    def sell(s,bid,why):
        nonlocal cash,today,gross_path
        p=positions.pop(s)
        got=p['qty']*bid*(1-slip)*(1-fee); net=got-50
        cash+=got;today+=net;gross_path+=50*(bid/(1-spread/2)/p['raw']-1)
        watch[why]+=1;closed.append((s,net))
    def bid(price):return float(price)*(1-spread/2)
    for i in range(lo,hi):
        day=int(grid[i]//86400000)
        if days!=day:days=day;today=0.
        if filtered and market.get(i) is False:hours_out+=min(4,hi-i)
        exited=set()
        # Open gaps and known-at-open exit signals are resolved before entries.
        for s,p in list(positions.items()):
            row=signals[s].get(i)
            if row is not None:
                p['stop']=max(p['stop'],row[1]-max(3*row[2],.015*row[1]))
            op=bid(arr[s][i][0])
            why=None
            if op<=p['stop']:why='gap_stop'
            elif i==hi-1:why='window_end'
            elif i>=p['expires']:why='timeout'
            elif (row is not None and row[3]) or (filtered and market.get(i) is False):why='trend_exit'
            if why:sell(s,op,why);exited.add(s)
        if i<hi-1 and (not filtered or market.get(i) is True):
            for s in sym:
                row=signals[s].get(i)
                if not row or not row[0] or s in positions or s in exited or len(positions)>=limit or cash<50 or today<=-30:continue
                _,reference,a,_=row; distance=max(3*a,reference*.015)
                raw=float(arr[s][i][0]);ask=raw*(1+spread/2)
                if ask>reference*1.005 or bid(raw)<=reference-distance:continue
                fill=ask*(1+slip)
                positions[s]=dict(qty=50/fill*(1-fee),stop=fill-distance,raw=raw,expires=i+240)
                cash-=50
        cap+=50*len(positions)
        for s,p in list(positions.items()):
            if bid(arr[s][i][2])<=p['stop']:sell(s,p['stop'],'stop')
        equity=cash+sum(p['qty']*bid(arr[s][i][3])*(1-slip)*(1-fee) for s,p in positions.items())
        peak=max(peak,equity);dd=max(dd,1-equity/peak)
    if positions:raise ValueError('open position at end')
    totals=collections.Counter()
    for s,p in closed:totals[s]+=p
    return dict(net=cash-1000,gross_same_path=gross_path,trades=len(closed),wins=sum(x>0 for _,x in closed),drawdown=dd,
                avg_capital=cap/(hi-lo),no_entry_btc_regime_hours=hours_out,by_symbol=dict(totals),exits=dict(watch))
def promote(data):
    parts=[[result['trend'][f] for f in ('test_a','test_b')] for result in data.values()]
    flat=[x for pair in parts for x in pair]
    checks=dict(positive_stress=all(x['stress']['net']>0 for x in flat),
                positive_normal=all(x['standard']['net']>0 for x in flat),
                sufficient=all(sum(x['standard']['trades'] for x in pair)>=50 and min(x['standard']['trades'] for x in pair)>=10 for pair in parts),
                drawdown=all(max(x['standard']['drawdown'],x['stress']['drawdown'])<=.05 for x in flat))
    return dict(passed=all(checks.values()),checks=checks)
def main():
    p=argparse.ArgumentParser();p.add_argument('--original',type=Path,required=True);p.add_argument('--external',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();report={};head_to_head={}
    for basket,names,d in [('original',SYMS,args.original),('separate',NEW,args.external)]:
        data={s:load(s,d) for s in names}
        arrays,signals,market=state(data,load('BTCUSDT',d))
        report[basket]={}
        for mode,filtered in [('trend',True),('no_btc_control',False)]:
            report[basket][mode]={}
            for label,a,b in PERIODS:
                lo,hi=bisect.bisect_left(GRID,ms(a)),bisect.bisect_left(GRID,ms(b))
                x=replay(arrays,signals,market,lo,hi,STANDARD,filtered)
                y=replay(arrays,signals,market,lo,hi,STRESS,filtered)
                report[basket][mode][label]={'standard':x,'stress':y}
                print(basket,mode,label,'trades:',x['trades'],'net:',round(x['net'],2),'drawdown:',round(x['drawdown']*100,2),
                      'stress:',round(y['net'],2),'risk capital:',round(x['avg_capital'],2),flush=True)
        if basket=='original':
            # Direct comparison with the 5m benchmark's ten-position cap.
            for label,a,b in PERIODS:
                if label not in ('sept_oct','nov'):continue
                lo,hi=bisect.bisect_left(GRID,ms(a)),bisect.bisect_left(GRID,ms(b))
                head_to_head[label]=replay(arrays,signals,market,lo,hi,STANDARD,True,limit=10)
    gate=promote(report)
    print('promotion',gate,flush=True)
    args.output.write_text(json.dumps(dict(candles_hours=len(GRID)*16,report=report,promotion=gate,head_to_head_10_cap=head_to_head),indent=2,allow_nan=False))
if __name__=='__main__':main()
