"""Bounded, cached downloads from Binance's public Spot kline endpoint."""
import argparse
import concurrent.futures as cf
import csv
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from benchmark import GRID, H, ROOT, SYMS

URL='https://data-api.binance.vision/api/v3/klines'
STOP=threading.Event()


def download(symbol,start,stop):
    if STOP.is_set():
        raise RuntimeError('Bar downloads paused after rate limit')
    expected=(stop-start)//H
    args={'symbol':symbol,'interval':'1h','startTime':start,'endTime':stop-1,'limit':expected}
    try:
        with urllib.request.urlopen(URL+'?'+urllib.parse.urlencode(args),timeout=20) as f:
            rows=json.load(f)
    except urllib.error.HTTPError as exc:
        if exc.code in (418,429):
            STOP.set()
        raise
    if not isinstance(rows,list) or len(rows)!=expected or any(
        int(row[0])!=t or int(row[6])!=t+H-1 for row,t in zip(rows,range(start,stop,H))):
        raise ValueError(f'Incomplete or invalid window: {symbol} {start}')
    return [(x[0],*x[1:6]) for x in rows]


def fetch_symbol(symbol,directory):
    path=directory/(symbol+'.csv')
    if path.exists():
        return  # validation of existing cache is done by benchmark.py
    start,end=int(GRID[0]),int(GRID[-1])+H
    rows=[]
    for t in range(start,end,1000*H):
        rows.extend(download(symbol,t,min(t+1000*H,end)))
    temp=path.with_suffix('.tmp')
    with temp.open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(('t','o','h','l','c','v'))
        writer.writerows(rows)
    temp.replace(path)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--market',type=Path,default=ROOT/'market')
    p.add_argument('--external-basket',action='store_true',help='Download only the separate cost-gate basket and BTC market reference')
    x=p.parse_args()
    x.market.mkdir(parents=True,exist_ok=True)
    if x.external_basket:
        from cost_gate import NEW
        names=['BTCUSDT',*NEW]
    else:
        names=SYMS
    with cf.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(lambda symbol:fetch_symbol(symbol,x.market),names))


if __name__=='__main__':
    main()
