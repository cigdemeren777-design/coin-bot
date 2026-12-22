"""Çevrimdışı arayüz kontrolleri. Playwright ve Chromium yalnız yerel testte kullanılır."""
import argparse
import csv
import datetime as dt
import json
import hashlib
import lzma
import math
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from botlar import radar
from botlar.ortak import Mum


def veri(an):
    """Fiyat ve karar alanlarını gerçek radar modülü ile üret. Test dışında kullanılmaz."""
    t = int(an.timestamp())//86400*86400
    o = {"guncelleme": an.isoformat(), "usdt_try": 50., "coinler": []}
    dosya = {"ozet.json": o}
    seri = {}
    for j, s in enumerate(radar.PARITELER):
        f = (50000., 1500.)[j]
        m = []
        for i in range(240):
            c = f*(1+math.sin(i/10)*.05) if i < 238 else f*(.6 if not j or i == 238 else 1.3)
            m.append(Mum([(t-(240-i)*86400)*1000, c, c*1.01, c*.99, c, 10, 0, f*10, 1, .5]))
        seri[s] = m
        o["coinler"].append(dict(s=s, f=f, d=1.2, k="BEKLE" if j else None))
        saat = [[t+3600*(4-i), f, f+10, f-1, f+4, 1e5] for i in reversed(range(168))]
        dosya["coin/"+s+".json"] = dict(sembol=s, guncelleme=an.isoformat(),
                                        mumlar={"1d": radar.ohlc(m, 86400), "1h": saat})
    # Sekiz ondalıklı fiyat, grafik ve arama. Test dışında işlem verisi üretmez.
    mikro = .00000362
    o["coinler"].append(dict(s="PEPEUSDT", f=mikro, h=10000000, d=.9, k="AL", filtre="N1-teyit-v1", sk=50., tahmin=dict(an=int(an.timestamp())//3600*3600,al=.00000360,hedef=.00000374,net=3.58)))
    o["coinler"].append(dict(s="<img onerror=alert(1)>USDT", f=10, h=100))
    dosya["coin/PEPEUSDT.json"] = dict(sembol="PEPEUSDT", guncelleme=an.isoformat(),
        mumlar={k: [[x[0], mikro, mikro*1.1, mikro*.91, mikro, x[-1]] for x in v]
                for k,v in dosya["coin/BTCUSDT.json"]["mumlar"].items()})
    o["radar"] = radar.gunluk({}, seri, t)
    o["radar"]["deney"] = radar.deney({}, None, t, {}, 3.)
    return dosya


def gunluk_arsiv(page, yol):
    """Arşiv varsa daha önce hesaplanan her kararın tarayıcı doğrulamasından geçtiğini de denetle."""
    rapor = json.loads(Path(__file__).with_name("gunluk.json").read_text(encoding="utf-8"))
    if hashlib.sha256(yol.read_bytes()).hexdigest() != rapor["sha256"]:
        raise ValueError("Günlük arşiv sürümü farklı")
    with lzma.open(yol, "rt") as f:
        veriler = json.load(f)["semboller"]
    ilk = (dt.date.fromisoformat(rapor["ilk"])-dt.date(1970, 1, 1)).days
    for s in radar.PARITELER:
        m = [Mum([g*86400000, o, h, l, c, 1, 0, v, 1, 0]) for g,o,h,l,c,v in veriler[s]["m"]]
        bas = next(i for i, x in enumerate(m) if x.t == ilk*86400000)
        karar = [radar.gunluk_karar(m[max(0,j-199):j+1], m[j].t//1000+86400)
                 for j in range(bas, bas+rapor["gun"])]
        # Arşivde geçmişte oluşmuş boş günlerden bağımsız, her kapanışta son 51 gün gerekir.
        sorun = page.evaluate("""([m,bas,karar])=>karar.map((d,i)=>{
           const a=m.slice(bas+i-50,bas+i+1);
           if(!d||!validDay(d,a.at(-1)[0])||!confirmed(d,{'1d':a}))return i;
           const cents=Math.floor(d.esik*100+1e-8);
           const w=a.slice(-49).reduce((t,x)=>t+x[4],0);
           const signal=p=>p-(w+p)/50>1e-7;
           return signal(cents/100)||!signal((cents+1)/100)?i:null;
        }).filter(x=>x!==null)""", [radar.ohlc(m, 86400), bas, karar])
        assert not sorun, (s, sorun[:10])
        print(s, len(karar), "günlük sinyal, ortalama ve bir sonraki fiyat eşiği doğrulandı.")


def sinama(pw, tarayici, arsiv):
    arg = {}
    if tarayici == "chromium" and shutil.which("chromium"):
        arg["executable_path"] = shutil.which("chromium")
    browser = getattr(pw, tarayici).launch(**arg)
    page = browser.new_page(viewport={"width": 1440, "height": 920})
    page.set_default_timeout(4500)
    saat = dt.datetime(2026, 12, 13, 4, 25, tzinfo=dt.timezone.utc)
    sayfa = veri(saat)
    hatalar, istekler = [], []
    durum = "normal"

    def cevap(r):
        url = r.request.url
        if "binance.vision" in url or "/surum.json" in url:
            return r.abort()
        istekler.append(url)
        k = url.split("/veri/")[-1].split("?")[0]
        if durum == "yedek":
            if url.startswith("https://raw.githubusercontent.com/"):
                return r.fulfill(status=503, body="Geçici kesinti", headers={"Access-Control-Allow-Origin": "*"})
            k = url.split("/contents/")[-1].split("?")[0]
            assert r.request.headers["accept"] == "application/vnd.github.raw+json"
        if k not in sayfa or durum == "cevrimdisi":
            return r.abort()
        r.fulfill(json=sayfa[k], headers={"Access-Control-Allow-Origin": "*"})

    page.route("**/*", cevap)
    page.on("pageerror", lambda e: hatalar.append(str(e)))
    page.clock.set_fixed_time(saat)
    page.evaluate("""window.WebSocket=class {constructor(){window.fakeWS=this}close(){}};void 0""")
    page.set_content((KOK/"panel/radar.html").read_text(encoding="utf8"))
    page.wait_for_selector("#reload:enabled")
    click = page.locator
    metin = lambda k: click("#"+k).inner_text()
    assert click("#board").is_visible() and not click("#coinView").is_visible()
    assert (metin("nAll"),metin("nBuy"),metin("nWait")) == ("3","1","1")
    assert click(".signalRow").first.get_attribute("data-asset") == "PEPE"
    assert click('[data-asset="BTC"] .signalTag').inner_text() == "—"
    assert click('[data-asset="ETH"] .signalTag').inner_text() == "BEKLE"
    assert click('[data-asset="PEPE"] .signalTag').inner_text() == "AL"
    page.evaluate("""receive({s:'PEPEUSDT',E:Date.now(),c:'0.00000362',P:'1',a:'0.00000363',A:'100',b:'0.00000361'});paintQuotes()""")
    assert click('[data-asset="PEPE"] .askLabel').inner_text()=="Alış 0,0000036"
    assert not click('[data-asset="ETH"] .askLabel').inner_text()
    puan = lambda s: click(f'[data-asset="{s}"] .scoreLabel').text_content()
    assert not puan("ETH")  # kural / puan yoksa uydurma
    page.evaluate("Object.assign(state.prices.ETH,{sk:-1.5,ham:'BEKLE'});state.ozet.kural={al:'ortak',al_esik:2.48};renderBoard()")
    assert puan("ETH")=="−1,50 / 2,48" and not puan("PEPE") and not puan("BTC")
    page.evaluate("Object.assign(state.prices.ETH,{sk:2.6,ham:'AL'});renderBoard()")
    assert puan("ETH")=="Teyit bekliyor"
    page.evaluate("state.ozet.kural.al='esit';renderBoard()")
    assert not puan("ETH")
    page.evaluate("state.ozet.kural.al='ortak';state.prices.ETH.sk=-1.5;state.prices.ETH.ham='BEKLE';renderBoard()")
    hedef = click('[data-asset="PEPE"] .targetLabel')
    assert hedef.inner_text()=="Hedef 0,00000374"
    assert not click("#profitRate").count()
    assert not click('[data-asset="ETH"] .targetLabel').inner_text()
    for w in (320,360,390,600,768,1440):
        page.set_viewport_size({"width":w, "height":880})
        assert click("body").evaluate("(e)=>e.scrollWidth") <= w, w
    page.evaluate("asks.get('PEPE').at-=3001;paintQuotes()")
    assert hedef.inner_text()=="Hedef 0,00000374"
    page.evaluate("quotes.clear();asks.clear();samples.clear();paintQuotes()")
    click('[data-call="AL"]').click()
    assert click(".signalRow").count()==1 and "PEPE" in metin("signalRows")
    click("#findCoin").fill("zzz")
    assert "bulunamadı" in metin("boardEmpty")
    click("#findCoin").fill("")
    click('[data-call="BEKLE"]').click()
    assert click(".signalRow").count()==1 and "ETH" in metin("signalRows")
    click('[data-call="all"]').click()
    page.evaluate("state.stamp-=901;updateBoard()")
    assert metin("nBuy")=="0" and not click(".signalRow .buy").count()
    page.evaluate("state.stamp+=901;updateBoard()")
    click('[data-asset="ETH"]').click()
    assert metin("currentCall")=="BEKLE"
    assert metin("whyWait").startswith("Bot puanı −1,50 · AL için en az 2,48")
    click("#goBack").click()
    assert click("#board").is_visible()
    click('[data-asset="ETH"]').click()
    assert "24 saatlik kâr doğrulanmadı" in metin("title"), metin("title")
    assert "ETH günlük ortalamanın üzerine çıktı" in metin("reason")
    assert metin("symbolTag") == "ETH"
    assert metin("ETHStatus") == "Yeni trend"
    page.evaluate("""fakeWS.onmessage({data:JSON.stringify({e:'24hrTicker',s:'ETHUSDT',E:Date.now(),c:'3456.78',P:'1.23'})})""")
    click("#live").filter(has_text="Canlı").wait_for()
    assert metin("ETHPrice") == "3.456,78" and metin("ETHStatus") == "Yeni trend"
    page.evaluate("quotes.get('ETH').at-=13000;paintQuotes()")
    assert "tarama" in metin("live") and metin("ETHPrice") != "3.456,78"
    assert "Akış bekleniyor" in metin("stampText")
    page.clock.set_fixed_time(saat+dt.timedelta(seconds=1))
    page.evaluate("""() => {
      samples.clear();quotes.clear();
      sample('ETH',Date.now()-61000,2000);
      for(const [s,c] of [['ETHUSDT',2020],['BTCUSDT',55000]]){
        fakeWS.onmessage({data:JSON.stringify({e:'kline',s,k:{s,i:'1s',x:true,T:Date.now()-1,c}})})
      }
      paintQuotes()
    }""")
    assert "2/3" in metin("coverage") and "ETH +%1,00" in metin("coverage"), metin("coverage")
    assert "07:25:00" in metin("stampText") and "Trend eşiğine göre" in metin("instant")
    assert metin("ETHStatus") == "Yeni trend" and "24 saatlik kâr doğrulanmadı" in metin("title")
    page.evaluate("quotes.clear();samples.clear();paintQuotes()")
    assert not click("#marks").is_visible()
    click("#signals").click()
    assert click("#marks").is_visible()
    assert click('[data-signal="giris"]').count()
    assert click("#graph [data-signal]").last.get_attribute("data-signal") == "giris"
    click("#signals").click()
    assert not click("#graph [data-signal]").count()
    click('[data-s="BTC"]').click()
    assert "BTC" == metin("symbolTag")
    assert "Bekle" == metin("BTCStatus")
    assert metin("wins") == "26 / 88"
    assert "₺10.000,00" in click("#cashHistory").text_content()
    assert "en kötü" in click("#cashHistory").text_content()
    assert "468,55" in metin("net") and "−" in metin("opposite")
    click('[data-c="USDT"]').click()
    assert click("#amount").input_value() == "200,00"
    assert "200,00 USDT" in click("#cashHistory").text_content()
    click("#amount").fill("1.000,00")
    click("#entry").fill("100")
    click('[data-q="-10"]').click()
    assert "102,70" in metin("net"), metin("net")
    assert "100,31" in metin("even")
    click("#exit").fill("0")
    assert "1.000,00" in metin("net")
    for v in ("-2", "1,2,3", "NaN", "3e20", ""):
        click("#exit").fill(v)
        assert metin("net") == "—"
    click("#exit").fill("105")
    assert "46,85" in metin("net")
    assert "16 / 88" in click("#compareGoal").text_content()
    with Path(__file__).with_name("islemler.csv").open(encoding="utf-8") as dosya:
        defter = list(csv.DictReader(dosya))
    for s in radar.PARITELER:
        kayit = [x for x in defter if x["parite"] == s]
        for x in kayit:
            t = [dt.datetime.fromisoformat(x[k]) for k in
                 ("giris_karari_utc", "alis_utc", "cikis_karari_utc", "satis_utc")]
            assert t[1]-t[0] == t[3]-t[2] == dt.timedelta(days=1)
            assert (t[3]-t[1]).days == int(x["gun"])
            assert math.isclose(float(x["net_yuzde"]), radar.net(float(x["alis_usdt"]), float(x["satis_usdt"])),
                                abs_tol=.000006)
        assert [float(x["net_yuzde"]) for x in kayit] == page.evaluate("s=>BACKTEST.coin[s].kapali", s)
    click("#inverse").click()
    assert click("#goal").is_visible() and not click("#exit").is_visible()
    click("#goal").fill("100")
    assert metin("net") == "110,34", metin("net")
    assert "100,00 USDT" in metin("opposite")
    assert "14 / 88" in click("#compareGoal").text_content()
    assert "Gerekli satış fiyatı" in metin("netLabel")
    click("#goal").fill("0")
    assert metin("net") == "100,31"
    click("#goal").fill("-50")
    assert metin("net") == "—"
    click("#goal").fill("20")
    click('[data-c="TRY"]').click()
    assert click("#goal").input_value() == "1.000,00"
    click("#mode").click()
    assert click("#exit").is_visible() and not click("#goal").is_visible()
    before = click("#graph path").count()
    click("#ma").click()
    assert click("#graph path").count() == before - 1
    click("#ma").click()
    assert click("#graph path").count() == before
    assert len(istekler) == 3, "Girişler ağ isteğine yol açmamalı"
    for w in (320, 340, 375, 390, 428, 640, 720, 820, 860, 990, 1024, 1280, 1440):
        page.set_viewport_size({"width":w, "height":880})
        assert page.locator("body").evaluate("(e)=>e.scrollWidth") <= w, w
    click('[data-v="candle"]').click()
    for d in (7,30,90,180):
        click(f'[data-d="{d}"]').click()
        assert click('#graph rect').count() >= (168 if d == 7 else d)*2
    click("#chart").hover()
    assert "Kapanış" in metin("tip")
    click("#chart").press("ArrowLeft")
    assert "Hacim" in metin("tip")
    click("#chart").press("Escape")
    assert not click("#tip").is_visible()
    for panel in ("#historyPanel", "#paperPanel"):
        click(panel+" summary").click()
        assert click(panel+" .body").is_visible()
    for ad, beklenen in (("P1", "562 / 1.135"),("P2", "188 / 353"),("T1", "87 / 192")):
        click(f'[data-old="{ad}"]').click()
        assert beklenen in metin("oldStats")
        assert click("#oldStats svg polyline").count()==2
        for w in (320,390,1440):
            page.set_viewport_size({"width":w, "height":880})
            assert click("body").evaluate("(e)=>e.scrollWidth") <= w
    click("#help").click()
    assert click("#about").is_visible()
    click("#dismiss").click()
    assert not click("#about").is_visible()

    def yenile():
        click("#reload").click()
        page.wait_for_selector("#reload:enabled")

    click("#browse").click()
    assert click("#marketList button").count() == 3 and not click("#marketList img").count()
    click("#search").fill("pep")
    assert click("#marketList button").count() == 1
    click("#marketList button").click()
    page.wait_for_selector("#graph path", state="attached")
    assert metin("symbolTag") == "PEPE"
    assert "0,00000362" in metin("altF")
    assert click("#entry").input_value() == "0,00000362"
    assert click("#exit").input_value() == "0,00000380"
    assert not click("#historyPanel").is_visible() and not click("#signals").is_visible()
    assert not click("#graph [data-signal]").count() and "24 saatlik kâr doğrulanmadı" in metin("title")
    click("#amount").fill("10000")
    click("#inverse").click()
    click("#goal").fill("1000")
    assert metin("net") == "0,00000400", metin("net")
    click("#inverse").click()
    click("#returnPair").click()
    assert click("#historyPanel").is_visible() and metin("symbolTag") == "BTC"
    # Kısa geçmiş fiyat ve hesap için kullanılabilir. Yön göstergesi uydurulmaz.
    sayfa = veri(saat-dt.timedelta(minutes=1))
    kisa = sayfa["coin/PEPEUSDT.json"]["mumlar"]
    kisa["1h"] = kisa["1h"][-53:]
    kisa["1d"] = kisa["1d"][-2:]
    t = int(saat.timestamp())//3600*3600
    r = sayfa["ozet.json"]["radar"]
    r["deney"]["yon24"]["P1"].update(acik=1, izlenen=[dict(s="PEPEUSDT", an=t, bitis=t+90000)])
    r["ham24"] = dict(toplam=3, n=2, eksik=1, bekleyen=0, karli=0, yukari=1, ort=-.01)
    yenile()
    assert "Sonuç bekleniyor" in metin("direction") and "1 teyit bekliyor" in metin("audit")
    p1 = r["deney"]["yon24"]["P1"]
    iz = p1["izlenen"][0]
    iz.update(an=t-6*3600, bitis=t+19*3600, karar_fiyat=.00000360, yol=[.00000361]*6)
    yenile()
    assert click("#direction .trace svg").count()==1
    assert "6 / 25 saat" in metin("direction") and "0,00000361" in metin("direction")
    # Yönü doğru, giriş saatini bekleyince kazancı olmayan bir örnek.
    iz.update(an=t-25*3600, bitis=t, son=t, yol=[.00000361]*25, giris=.00000361, cikis=.00000361,
              fiyat24=.00000361, yukari=True, dogru=False, karli=False, net=round(radar.net(1.,1.),7))
    p1.update(acik=0, n=1, toplam=1, yukari=1, son=[iz], izlenen=[])
    yenile()
    assert "0 / 1 başarılı" in metin("direction") and "25 / 25 saat" in metin("direction")
    assert "−%0,30" in metin("direction")
    for w in (320,390,780,820,995,1440):
        page.set_viewport_size({"width":w,"height":900})
        assert click("body").evaluate("(e)=>e.scrollWidth") <= w, w
    iz.update(net=31.5, karli=True, dogru=True)
    p1.update(dogru=1,karli=1)
    yenile()
    assert "Kapanışlar doğrulanamadı" in metin("direction") and "1 / 1 başarılı" not in metin("direction")
    iz["s"]="<em>ABC</em>USDT"
    yenile()
    assert not click("#direction em").count()
    click("#browse").click()
    click('[data-pick="PEPE"]').click()
    page.wait_for_selector("#note:has-text('Geçmiş kısa')")
    assert metin("mean") == "—" and not click("#ma").is_visible()
    assert click('[data-d="7"]').get_attribute("aria-pressed") == "true"
    assert page.evaluate("graphState.n") == 53
    click('[data-d="30"]').click()
    assert page.evaluate("graphState.n") == 2
    assert "24 saatlik kâr doğrulanmadı" in metin("title")
    click("#returnPair").click()
    assert click("#ma").is_visible() and metin("mean") != "—"
    # Eski, eksik, bozuk, ayrışmış ve çevrimdışı veride alım uyarısı üretilmez.
    o = sayfa["ozet.json"]
    o["guncelleme"] = (saat-dt.timedelta(hours=3)).isoformat()
    yenile()
    assert "güncel değil" in metin("title") and metin("BTCStatus") == "—"
    sayfa = veri(saat)
    sayfa["ozet.json"]["radar"]["coin"]["ETHUSDT"] = None
    yenile()
    assert "bekleniyor" in metin("title")
    sayfa = veri(saat)
    sayfa["ozet.json"]["radar"]["coin"]["ETHUSDT"]["durum"] = "<img src=x onerror=alert(1)>"
    yenile()
    assert click("img").count() == 0 and metin("ETHStatus") == "—"
    sayfa = veri(saat)
    sayfa["ozet.json"]["guncelleme"] = (saat-dt.timedelta(minutes=1)).isoformat()
    yenile()
    assert not click("#graph path").count(), "Tarama sürümleri ayrıştı"
    assert metin("ETHStatus") == "—"
    for boz in ("durum", "esik", "fiyat", "zaman", "eksik"):
        sayfa = veri(saat-dt.timedelta(minutes=2))
        sinyal = sayfa["ozet.json"]["radar"]["coin"]["ETHUSDT"]
        m = sayfa["coin/ETHUSDT.json"]["mumlar"]["1d"]
        if boz == "durum":
            sinyal["durum"] = "tut"
        elif boz == "esik":
            sinyal["esik"] += .01
        elif boz == "fiyat":
            m[-3][4] += .5
        elif boz == "zaman":
            m[-2][0] -= 60
        else:
            del m[:-50]
        yenile()
        assert "bekleniyor" in metin("title") and metin("ETHStatus") == "—", boz
    durum, sayfa = "yedek", veri(saat-dt.timedelta(minutes=4))
    yenile()
    assert metin("ETHStatus") == "Yeni trend" and click("#graph path").count()
    assert sum("/contents/" in u for u in istekler[-6:]) == 3
    durum = "cevrimdisi"
    yenile()
    assert "ulaşılamadı" in metin("title") and metin("BTCPrice") == "—"
    durum, sayfa = "normal", veri(saat)
    yenile()
    assert "24 saatlik kâr doğrulanmadı" in metin("title")
    # İkinci günde eski geçiş tekrar AL olmaz. Düşüşte tek çıkış gösterilir.
    for i, (son, beklenen) in enumerate(((2200., "Trendde"), (800., "Bitti"))):
        a = saat-dt.timedelta(minutes=10+i)
        sayfa = veri(a)
        eth = sayfa["coin/ETHUSDT.json"]["mumlar"]["1d"]
        eth[-2][1:5] = [2150., 2160., 2140., 2150.]
        eth[-1][1:5] = [son, son+10, son-10, son]
        seri = [Mum([(t-86400)*1000, o, h, l, c, 10, 0, v, 1, .5]) for t,o,h,l,c,v in eth]
        si = radar.gunluk_karar(seri, eth[-1][0])
        sayfa["ozet.json"]["radar"]["coin"]["ETHUSDT"] = si
        yenile()
        assert metin("ETHStatus") == beklenen and "AL sinyali" not in metin("title")
    # Gece yeni UTC gününe geçildiğinde açık sekme dünkü sinyali tutamaz.
    page.clock.set_fixed_time(saat.replace(hour=23, minute=58))
    sayfa = veri(saat.replace(hour=23, minute=55))
    yenile()
    assert metin("ETHStatus") == "Yeni trend"
    page.clock.set_fixed_time((saat+dt.timedelta(days=1)).replace(hour=0, minute=2))
    page.evaluate("tick()")
    page.wait_for_selector("#reload:enabled")
    assert metin("ETHStatus") == "—"
    if arsiv:
        gunluk_arsiv(page, arsiv)
    assert not hatalar, hatalar
    browser.close()
    print(tarayici, "geçti. 13 genişlik, grafik, karar, ücret, veri kesintisi ve kurtarma.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("tarayici", nargs="*", default=["chromium"])
    p.add_argument("--arsiv", type=Path, help="İsteğe bağlı gunluk_uzun.json.xz")
    arg = p.parse_args()
    with sync_playwright() as pw:
        for ad in arg.tarayici:
            sinama(pw, ad, arg.arsiv)
