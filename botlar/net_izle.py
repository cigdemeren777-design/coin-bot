"""Dondurulmuş N1 modeli. Sadece gölge defterleri için, emir ve uyarı üretmez."""
import hashlib
import json
import math
import statistics
from pathlib import Path

from . import radar
from .ortak import VeriYok

MODEL = Path(__file__).resolve().parents[1] / "arastirma/radar/net1_model.json"
SHA = "6622fc2094f836c8959adb83d0e8d90bd88a21f80d8e8ec043a18db1b3fc4d13"


def yukle():
    veri = MODEL.read_bytes()
    if hashlib.sha256(veri).hexdigest() != SHA:
        raise ValueError("Model dosyası değişmiş")
    return json.loads(veri)


def girdi(m, btc):
    """net1.girdiler ile aynı sıra. İki seri de son 169 doğrulanmış kapanıştır."""
    if len(m) != 169 or len(btc) != 169:
        raise ValueError("Eksik saat")
    x = []
    for n in (1, 4, 24, 168):
        a = m[-1].c / m[-1-n].c - 1
        b = btc[-1].c / btc[-1-n].c - 1
        x.extend((a, b, a-b))
    gun = m[-24:]
    hacim = round(sum(z.qv for z in gun))
    dip, tepe = min(z.l for z in gun), max(z.h for z in gun)
    x.extend((statistics.pstdev(m[i].c/m[i-1].c-1 for i in range(-24, 0)),
              (m[-1].c-dip)/(tepe-dip) if tepe > dip else .5,
              math.log1p(hacim), sum(round(z.qv) for z in gun[-4:])/max(1,hacim)))
    if not all(map(math.isfinite, x)):
        raise ValueError("Geçersiz girdi")
    return x


def puan(model, x):
    y = model["taban"]
    for agac in model["agaclar"]:
        n = agac[0]
        while len(n) > 1:
            n = agac[n[2] if x[n[0]] <= n[1] else n[3]]
        y += n[0]
    return y


def n2_yukle(yol):
    """N2 gölge modeli (veri dalında, aylık yeniden eğitilir). Yoksa / bozuksa None: N2 kaydı atlanır."""
    try:
        metin = Path(yol).read_bytes()
        m = json.loads(metin)
    except (OSError, ValueError):
        return None
    if m.get("surum") != "N2" or m.get("girdi") != json.loads(MODEL.read_bytes())["girdi"]:
        return None
    m["sha"] = hashlib.sha256(metin).hexdigest()
    return m


def gozlem(genel, simdi, kararlar, kural, egitim, n2=None):
    saat = int(simdi // radar.SAAT)*radar.SAAT
    if not kural or kural["al"]["secilen"] != "rejimli" or "BTCUSDT" not in kararlar:
        return None
    model = yukle()
    if saat <= (model["son_saat"]+74)*radar.SAAT:
        return None
    btc = radar.son_seri(genel.veri("BTCUSDT").mumlar("1h"), saat, radar.SAAT, 169)
    if len(btc) != 169:
        return None
    kayit = {"R1": {}, "N1": {}}
    n2_etkin = bool(n2) and saat > (n2["son_saat"]+74)*radar.SAAT  # eğitimle örtüşen saatte kayıt yok
    if n2_etkin:
        kayit["N2"] = {}
    for s, karar in kararlar.items():
        if karar["karar"] != "AL":
            continue
        v = genel.veri(s)
        try:
            m = radar.son_seri(v.mumlar("1h"), saat, radar.SAAT, 169)
            a = radar.aday(m, v.mumlar("1d"), saat, karar["skor"], kural["al"]["esik"])
        except VeriYok:
            continue
        if not a:
            continue
        x = girdi(m, btc)
        r = puan(model["getiri"], x)
        p = 1/(1+math.exp(-puan(model["ortak_logit"], x)))
        a.update(toparlanma=x[0] > 0 and x[1] > 0, tespit=int(simdi), egitim=egitim, model=SHA, tahmin=r, ortak_puan=p)
        kayit["R1"][s] = a
        if r >= .30 and p >= .52:
            kayit["N1"][s] = a
        if n2_etkin:  # gölge: yalnızca ayrı kâğıt defterine yazılır, karar / bildirim / onay etkilenmez
            r2 = puan(n2["getiri"], x)
            p2 = 1/(1+math.exp(-puan(n2["ortak_logit"], x)))
            if r2 >= n2["esik"]["getiri"] and p2 >= n2["esik"]["ortak"]:
                kayit["N2"][s] = dict(a, model=n2["sha"], tahmin=r2, ortak_puan=p2)
    return kayit


def fiyatlar(genel, simdi, coinler):
    """Deneysel fiyatlar. Kararları veya kâğıt defterlerini değiştirmez."""
    saat = int(simdi // radar.SAAT)*radar.SAAT
    model = yukle()
    ilk = json.loads(MODEL.with_name("giris.json").read_text())
    if ilk["sha"] != model["sha256"] or saat <= (model["son_saat"]+74)*radar.SAAT:
        return
    btc = radar.son_seri(genel.veri("BTCUSDT").mumlar("1h"), saat, radar.SAAT, 169)
    if len(btc) != 169:
        return
    for coin in coinler:
        if coin["k"] != "AL":
            continue
        try:
            v = genel.veri(coin["s"])
            m = radar.son_seri(v.mumlar("1h"), saat, radar.SAAT, 169)
            if not radar.aday(m, v.mumlar("1d"), saat, 1, 1):
                continue
            x = girdi(m, btc)
            al = m[-1].c*(1+puan(ilk["model"], x)/100)
            net = puan(model["getiri"], x)
            hedef = al*(1+net/100)*(1+radar.GIDER)/(1-radar.GIDER)
            if radar.pozitif(al) and radar.pozitif(hedef):
                coin["tahmin"] = dict(an=saat, al=al, hedef=hedef, net=net)
        except VeriYok:
            continue


def onay(kayit, sembol, rejim, saat):
    """Düşüşte BTC ve coin son kapanmış saatte birlikte yükselmiş olmalı."""
    if rejim not in ("yukari", "asagi") or not kayit:
        return False
    x = kayit["N1"].get(sembol)
    return bool(x and x["an"] == saat and x["tahmin"] >= .30 and x["ortak_puan"] >= .52
                and (rejim == "yukari" or x["toparlanma"]))
