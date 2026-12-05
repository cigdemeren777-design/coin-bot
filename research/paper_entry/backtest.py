"""Offline, paper-only entry comparison. No broker credentials or order APIs."""
import bisect, collections, datetime as dt, json, pathlib, sys
from dataclasses import replace
import numpy as np
import pandas as pd

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
from coinbot.config import Config
from coinbot.strategy import Candle, evaluate, btc_ok
from fetch import C, P, SYMS, START, END, BUCKET, ms

CAL = [('development','2026-09-01','2026-11-01'),
       ('holdout','2026-11-01','2026-12-01'),
       ('recent_check','2026-12-01','2026-12-05')]
MODES=('baseline','trend_pullback','relative_breakout')
cfg=replace(Config(),threshold=95,max_positions=10,max_minutes=150)
grid=np.arange(START,END,BUCKET,dtype=np.int64)

def load_bars(symbol, market=C):
    rows={}
    for path in sorted(market.glob(f'{symbol}-*.json')):
        for r in json.loads(path.read_text()):
            ms0=int(r[0]); end=int(r[6]);
            if end != ms0+BUCKET-1 or ms0%BUCKET or not START<=ms0<END: raise ValueError(f'Bad time at {symbol}')
            v=np.array(r[1:6],dtype=float)
            if not np.isfinite(v).all() or np.min(v[:4])<=0 or v[4]<0 or v[1]<max(v[0],v[3]) or v[2]>min(v[0],v[3]):raise ValueError(f'Bad values at {symbol}')
            if ms0 in rows and not np.array_equal(rows[ms0],v): raise ValueError(f'Conflict at {symbol}')
            rows[ms0]=v
    if len(rows)!=len(grid):raise ValueError(f'Data incomplete {symbol}: {len(rows)}/{len(grid)}')
    return pd.DataFrame([rows[x] for x in grid],index=grid,columns=['o','h','l','c','v'])

def to_bars(df):
    return [Candle(int(t),*map(float,row),int(t)+BUCKET-1) for t,row in zip(df.index,df.to_numpy())]

def signals(df, btc_df, raw, btc_raw):
    c=df.c; btc=btc_df.c
    ema=lambda n:c.ewm(span=n,adjust=False,min_periods=n).mean()
    e24,e144,e432=[ema(n) for n in (24,144,432)]
    btc_trend=btc.ewm(span=72,adjust=False,min_periods=72).mean()>btc.ewm(span=288,adjust=False,min_periods=288).mean()
    tr=pd.concat([df.h-df.l,(df.h-c.shift()).abs(),(df.l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,min_periods=14,adjust=False).mean()
    out={m:{} for m in MODES}
    # At the configured threshold, a score >=95 requires both a new
    # 20-bar closing high and >=2x prior-20 volume. Call original evaluator
    # (including exact 299-bar warm-up) only for these necessary candidates.
    coarse=(c>df.h.shift().rolling(20).max())&(df.v>=2*df.v.shift().rolling(20).mean())
    for i in np.flatnonzero(coarse.to_numpy()):
        if i<298:continue
        if not btc_ok(btc_raw[i-298:i+1]):continue
        sig=evaluate(raw[i-298:i+1],cfg,True)
        if sig.signal:out['baseline'][i]=(sig.stop_dist,sig.price)
    trend=(c>e144)&(e144>e432)&btc_trend
    risk=(atr/c).between(.0015,.035)
    pull=trend&risk&(c>e24)&(c.shift()<=e24.shift())&(c-e24<=atr)
    relative=c.pct_change(12)-btc.pct_change(12)
    brk=trend&risk&(c>df.h.shift().rolling(48).max())&(relative>=.005)&(c-e24<=2*atr)
    for mode,mask in [('trend_pullback',pull),('relative_breakout',brk)]:
        for i in np.flatnonzero(mask.to_numpy()):
            out[mode][i]=(max(1.5*atr.iloc[i],.008*c.iloc[i]),c.iloc[i])
    return out

def buy_ask(o, spread): return o*(1+spread/2)
def sell_bid(p, spread): return p*(1-spread/2)
def exit_from_bar(bar,p,spread,timeout):
    """Conservative stop-first when a bar touches both levels."""
    op,hi,lo,close=[sell_bid(x,spread) for x in bar[:4]]
    if op<=p['stop']:return op,'stop'
    if op>=p['target']:return p['target'],'target'
    if lo<=p['stop']:return p['stop'],'stop'
    if hi>=p['target']:return p['target'],'target'
    if timeout:return close,'timeout'
    return None

def replay(data,sigs,lo,hi,fee=.001,slip=.0005,spread=.001):
    cash=1000.; peak=1000.; dd=0.; positions={}; net=[]; calendar=collections.defaultdict(float)
    exits=collections.Counter(); by_symbol=collections.Counter(); daypnl=0; starts=collections.Counter()
    names=sorted(data)
    def settle(symbol,p,bid,reason,day):
        nonlocal cash,daypnl
        proceeds=float(p['qty']*bid*(1-slip)*(1-fee)); cash+=proceeds
        gain=proceeds-p['cost']; net.append(gain); by_symbol[symbol]+=gain; calendar[day]+=gain; daypnl+=gain; exits[reason]+=1
    last_day=-1
    for i in range(lo,hi):
        day=grid[i]//86400000
        if day!=last_day:daypnl=0.;last_day=day
        # Decide on previous close, fill only at next open. Do not reuse
        # funds released intrabar for entries that were meant for that open.
        for symbol in names:
            cand=sigs[symbol].get(i-1)
            if cand is None or i+30>=hi or symbol in positions or starts.get(symbol,-100000)==i or len(positions)>=cfg.max_positions or cash<cfg.stake or daypnl<=-cfg.daily_loss:continue
            dist,signal=cand; op=data[symbol][i][0]; ask=buy_ask(op,spread)
            if ask>signal*1.005 or sell_bid(op,spread)<=signal-dist:continue
            fill=ask*(1+slip)
            positions[symbol]=dict(entry=fill,cost=cfg.stake,qty=cfg.stake/fill*(1-fee),stop=fill-dist,target=fill+cfg.reward_ratio*dist,i=i)
            cash-=cfg.stake
        for symbol,p in list(positions.items()):
            after=i-p['i']+1
            result=exit_from_bar(data[symbol][i],p,spread,after>=30)
            if result:
                settle(symbol,p,*result,day);del positions[symbol];starts[symbol]=i+1
        mark=cash+sum(p['qty']*sell_bid(data[s][i][3],spread)*(1-slip)*(1-fee) for s,p in positions.items())
        peak=max(peak,float(mark));dd=max(dd,1-float(mark)/peak)
    if positions: raise AssertionError('a position crossed the split')
    gross_up=sum(x for x in net if x>0);gross_down=-sum(x for x in net if x<0)
    days=np.array([calendar[j] for j in range(int(grid[lo]//86400000),int(grid[hi-1]//86400000)+1)])
    rng=np.random.default_rng(20261205)
    # Two-day blocks keep some serial dependence; indicative, not a proof.
    blocks=np.array([days[i:i+2].sum() for i in range(len(days)-1)]) if len(days)>1 else days
    bs=rng.choice(blocks,size=(3000,max(1,len(days)//2))).sum(axis=1)
    return dict(trades=len(net),net=cash-1000,avg=(cash-1000)/len(net) if net else None,win=sum(x>0 for x in net),drawdown=dd,profit_factor=gross_up/gross_down if gross_down else None,by_symbol=by_symbol,by_exit=exits,bootstrap5=float(np.quantile(bs,.05)))

def promotion_gate(development, holdout, stressed):
    winners=[p for p in holdout['by_symbol'].values() if p>0]
    concentration=max(winners)/sum(winners) if winners else 1.
    checks={'positive_development':development['net']>0,
            'positive_holdout':holdout['net']>0,
            'enough_holdout_trades':holdout['trades']>=75,
            'positive_stressed_holdout':stressed['net']>0,
            'positive_block_bootstrap_lower_bound':holdout['bootstrap5']>0,
            'holdout_drawdown_below_5_pct':holdout['drawdown']<=.05,
            'holdout_concentration_below_50_pct':concentration<=.5}
    return {'pass':all(checks.values()),'checks':checks}

def main():
    data={s:load_bars(s) for s in SYMS}
    raw={s:to_bars(data[s]) for s in SYMS}; features={}
    for s in SYMS:
        features[s]=signals(data[s],data['BTCUSDT'],raw[s],raw['BTCUSDT'])
    arrays={k:v.to_numpy() for k,v in data.items()}
    results={'universe':SYMS,'candles':sum(map(len,data.values())),'splits':{}}
    for label,a,b in CAL:
        lo,hi=bisect.bisect_left(grid,ms(a)),bisect.bisect_left(grid,ms(b))
        out={}
        for mode in MODES:
            S={s:features[s][mode] for s in SYMS}
            base=replay(arrays,S,lo,hi)
            stress=replay(arrays,S,lo,hi,fee=.001,slip=.001,spread=.002)
            out[mode]={'standard':base,'stress':stress}
            print(label,mode,base['trades'],round(base['net'],2),round(base['drawdown']*100,2),'stress',round(stress['net'],2),flush=True)
        results['splits'][label]=out
    dev, holdout=(results['splits'][w] for w in ('development','holdout'))
    results['promotion_gate']={m:promotion_gate(dev[m]['standard'],holdout[m]['standard'],holdout[m]['stress']) for m in MODES if m!='baseline'}
    (P/'comparison.json').write_text(json.dumps(results,indent=2,allow_nan=False))
if __name__=='__main__':main()
