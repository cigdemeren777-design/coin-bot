import concurrent.futures,datetime as d,urllib.request,urllib.parse,urllib.error,json,os,pathlib,threading,time
P=pathlib.Path(os.environ.get('PAPER_ENTRY_DATA', '.paper-entry-data'));C=P/'market'
SYMS='BTCUSDT ETHUSDT SOLUSDT BNBUSDT XRPUSDT DOGEUSDT ADAUSDT LINKUSDT'.split()
def ms(date):return int(d.datetime.fromisoformat(date+'T00:00:00+00:00').timestamp()*1000)
START=ms('2026-08-28'); END=ms('2026-12-05'); BUCKET=300000; STEP=1000*BUCKET
HOLD=threading.Event()
def job(j):
 sym,start=j; end=min(start+STEP,END)
 f=C/f'{sym}-{start}.json'
 if f.exists():
  try:
   x=json.loads(f.read_text())
   if len(x)==(end-start)//BUCKET:return len(x)
  except (OSError,ValueError,TypeError):pass
 url='https://data-api.binance.vision/api/v3/klines?'+urllib.parse.urlencode(dict(symbol=sym,startTime=start,endTime=end-1,interval='5m',limit=1000))
 last='unknown'
 for i in range(3):
  if HOLD.is_set():return 0
  try:
   with urllib.request.urlopen(url,timeout=12) as a: x=json.load(a)
   if not isinstance(x,list) or len(x)!=(end-start)//BUCKET: raise ValueError('incomplete window')
   temp=f.with_suffix('.part');temp.write_text(json.dumps(x,separators=(',',':')));temp.replace(f)
   return len(x)
  except urllib.error.HTTPError as e:
   last=str(e)
   if e.code in (418,429):
    HOLD.set(); print('Paused after rate limit',flush=True);return 0
   if e.code in (400,403,451):break
  except (OSError,ValueError) as e:last=str(e)
  time.sleep(.3*(i+1))
 print(sym,start,last,flush=True);return 0
if __name__=='__main__':
 C.mkdir(parents=True,exist_ok=True)
 jobs=[(s,t) for t in range(START,END,STEP) for s in SYMS]
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  out=list(pool.map(job,jobs))
 print('Jobs',len(out),'available',sum(bool(i) for i in out),'candles',sum(out),flush=True)
