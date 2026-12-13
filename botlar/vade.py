"""Ham adayların eksik 24 saat kapanışlarını kaynağından doğrula. Emir ve sinyal üretmez."""
import collections
import math
import statistics
import time
import urllib.parse

from . import karne, ortak, radar

ADIM = 900
SINIR = 20
BIR_TUR_SN = 25
PENCERE = 1000


def an(x):
    return int((x["zaman"] + karne.VADE_SN) // ADIM)*ADIM


def kapanislar(sembol, ilk, son):
    """[ilk, son] tam kapanış saniyeleri. Binance başlangıcı dahil, son milisaniye dahil."""
    if not (0 < ilk <= son and son-ilk < PENCERE*ADIM and ilk % ADIM == son % ADIM == 0):
        raise ValueError("15 dakika aralığı geçersiz")
    sorgu = urllib.parse.urlencode(dict(symbol=sembol, interval="15m", startTime=(ilk-ADIM)*1000,
                                       endTime=son*1000-1, limit=(son-ilk)//ADIM+1))
    # Soft bütçe için tek deneme. Rate-limit, botlarla ortak bekleme kuralını kullanır.
    veri = ortak.json_getir(ortak.BINANCE_ADRESLERI[0]+"/api/v3/klines?"+sorgu, deneme=1)
    if not isinstance(veri, list) or len(veri) > PENCERE:
        raise ortak.VeriYok("15 dakika geçmişi alınamadı")
    sonuc = {}
    once = 0
    for satir in veri:
        try:
            m = ortak.Mum(satir)
            sn = m.t//1000 + ADIM
            if (not ilk <= sn <= son or m.t % (ADIM*1000) or int(satir[6]) != sn*1000-1 or
                    sn <= once or not all(math.isfinite(a) for a in (m.o, m.c, m.h, m.l, m.v, m.qv, m.tb))
                    or not 0 < m.l <= min(m.o, m.c) <= max(m.o, m.c) <= m.h or m.qv < 0
                    or not 0 <= m.tb <= m.v*(1+1e-9) or m.n < 0):
                raise ortak.VeriYok("Kapanış doğrulanamadı")
        except (TypeError, KeyError, IndexError, ValueError, OverflowError) as e:
            raise ortak.VeriYok("Mum biçimi geçersiz") from e
        once = sn
        sonuc[sn] = m.c
    return sonuc


def eksikleri_tamamla(kayitlar, simdi, oku=kapanislar, sinir=SINIR):
    """Önceki ölçümleri koru. AL öncelikli, hiçbir taramada tüm sembolleri yeniden indirme."""
    aday = collections.defaultdict(list)
    for k in kayitlar:
        if not karne.VADE_SN <= simdi-k["zaman"] < 30*karne.VADE_SN:
            continue
        if not radar.pozitif(k.get("fiyat")) or not isinstance(k.get("sembol"), str):
            continue
        if k.get("sonuc") is None or (k.get("karar") == "AL" and k.get("olcum_sn") != an(k)
                                        and k.get("teyit24", {}).get("an") != an(k)):
            if simdi-k.get("tekrar_sn", 0) >= 12*3600:
                aday[k["sembol"]].append(k)

    def sira(s):
        return min((k["karar"] != "AL", k.get("sonuc") is not None,
                    k.get("tekrar_sn", 0), k["zaman"], s) for k in aday[s])

    bas = time.monotonic()
    n = 0
    for s in sorted(aday, key=sira)[:sinir]:
        if time.monotonic()-bas >= BIR_TUR_SN:
            break
        ilk = min(an(k) for k in aday[s])
        grup = [k for k in aday[s] if an(k)-ilk < PENCERE*ADIM]
        try:
            d = oku(s, ilk, max(map(an, grup)))
        except ortak.VeriYok as e:
            if any(h in str(e) for h in ("HTTP 429", "HTTP 418", "istek sınırı")):
                break
            d = {}
        for k in grup:
            t = an(k)
            f = d.get(t)
            if not radar.pozitif(f):
                k["tekrar_sn"] = int(simdi)
                continue
            k.pop("tekrar_sn", None)
            if k.get("sonuc") is None:
                karne.degerlendir([k], {}, simdi, lambda _s, _t: (f, t))
                k["sonradan"] = True
            else:
                # Eski çalışmanın fiyatını veya sonucunu geriye dönük değiştirme.
                k["teyit24"] = {"an": t, "fiyat": f}
            n += 1
    return n


def ozet(kayitlar, simdi):
    """Ham AL fiyatı ve vade öncesi son çeyrek saat. Gecikmeli P1/P2 ile birleştirilmez."""
    toplam = bekleyen = artan = eklenen = 0
    getiriler = []
    for k in kayitlar:
        if k["karar"] != "AL" or not 0 <= simdi-k["zaman"] < 30*karne.VADE_SN:
            continue
        if simdi-k["zaman"] < karne.VADE_SN:
            bekleyen += 1
            continue
        toplam += 1
        t = an(k)
        teyit = k.get("teyit24", {})
        fiyat = k.get("bitis_fiyat") if k.get("olcum_sn") == t else (
            teyit.get("fiyat") if teyit.get("an") == t else None)
        if not radar.pozitif(fiyat) or not radar.pozitif(k["fiyat"]):
            continue
        artan += fiyat > k["fiyat"]
        eklenen += bool(k.get("sonradan"))
        getiriler.append(radar.net(k["fiyat"], fiyat))
    n = len(getiriler)
    return dict(toplam=toplam, n=n, yukari=artan, eksik=toplam-n, bekleyen=bekleyen, tamamlanan=eklenen,
                karli=sum(v > 0 for v in getiriler), ort=round(statistics.mean(getiriler), 5) if n else None)
