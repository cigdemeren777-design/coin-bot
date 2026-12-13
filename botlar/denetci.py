"""Denetçi: diğer botların görevlerini doğru yapıp yapmadığını denetler.

1. Sınav      — cevabı bilinen yapay piyasa senaryolarında bot doğru uyarıyı veriyor mu,
                sakin piyasada boşuna uyarı vermiyor mu?
2. Sağlık     — bot çöktü mü (HATA), sürekli veri alamıyor mu?
3. Doğrulama  — bazı botların canlı sonucunu bağımsız olarak yeniden hesaplar.
4. Mantık     — birbirini dışlayan uyarılar aynı anda verilmiş mi (ör. hem aşırı alım hem aşırı satım)?
5. Gürültü    — bir bot neredeyse her çalışmada uyarı veriyorsa işe yaramıyordur.
6. İsabet     — kararların ve Kesin AL sinyallerinin gerçek sonuçları tesadüften anlamlı şekilde kötü mü?
7. Geri test  — botun sinyalleri geçmişte gerçekten işe yaramış mı, yoksa söylediğinin tersi mi olmuş?

ARIZALI bulunan botlar o çalışmada sohbetten, konsensüsten ve bildirimlerden çıkarılır.
"""
import time
from .ortak import Genel, Veri, Mum, VeriYok, yuzde

SAGLAM, SUPHELI, ARIZALI = "SAĞLAM", "ŞÜPHELİ", "ARIZALI"
ADIM = {"15m": 900_000, "1h": 3_600_000, "1d": 86_400_000}
P = 1000.0


# ------------------------------------------------------------------ sınav verisi

def _mum(t, o, c, v=100.0, n=1000, tb=None, h=None, lo=None):
    h = h if h is not None else max(o, c) * 1.0005
    lo = lo if lo is not None else min(o, c) * 0.9995
    tb = v * 0.5 if tb is None else tb
    return Mum([t, o, h, lo, c, v, t + 1, v * c, n, tb])


def _taban_mumlar(aralik, adet):
    """Sakin, testere dişi piyasa: kapanışlar P ve P*1.001 arasında gidip gelir."""
    simdi = int(time.time() * 1000)
    adim = ADIM[aralik]
    t = (simdi // adim) * adim - adet * adim
    out, f = [], P
    for i in range(adet):
        c = P * 1.001 if i % 2 == 0 else P
        out.append(_mum(t, f, c))
        f, t = c, t + adim
    return out


class SinavVerisi(Veri):
    def __init__(self, genel, sembol="SINAVUSDT"):
        super().__init__(sembol, genel)
        self.m = {a: _taban_mumlar(a, n) for a, n in self.ARALIK_LIMIT.items()}
        g = self.m["1d"][-200]
        g.h = P * 1.5  # geçmişte bir zirve: fiyat yıllık zirvenin yakınında olmasın
        self.t = {"lastPrice": str(self.m["1h"][-1].c), "priceChangePercent": "0"}
        self.alis = [(P * (1 - i / 10000), 1.0) for i in range(1, 201)]
        self.satis = [(P * (1 + i / 10000), 1.0) for i in range(1, 201)]
        now = int(time.time() * 1000)
        self.isl = [(P, 1.0, now - (1000 - i) * 300, i % 2 == 0) for i in range(1000)]
        son = self.m["1h"][-1].t
        self.fon = [(son - (11 - i) * 8 * 3_600_000, 0.01) for i in range(12)]  # normal fonlama: %0,01 / 8 saat
        self.oi = [(son - (29 - i) * 3_600_000, 1e9) for i in range(30)]       # sabit açık pozisyon

    def mumlar(self, aralik):
        if len(self.m[aralik]) < self.EN_AZ_MUM[aralik]:  # gerçek veriyle aynı kural
            raise VeriYok(f"geçmiş kısa: {len(self.m[aralik])} adet {aralik} mum")
        return self.m[aralik]

    def ticker(self):
        return self.t

    def defter(self):
        return self.alis, self.satis

    def islemler(self):
        return self.isl

    def fonlama(self):
        return self.fon

    def acik_pozisyon(self):
        return self.oi

    # --- senaryo yardımcıları
    def son_mum(self, aralik, degisim, hacim=1.0, **k):
        m = self.m[aralik]
        o = m[-2].c
        m[-1] = _mum(m[-1].t, o, o * (1 + degisim / 100), v=100 * hacim, **k)
        if aralik == "1h":
            self.t["lastPrice"] = str(m[-1].c)

    def trend(self, aralik, adet, adim):
        m = self.m[aralik]
        for i in range(len(m) - adet, len(m)):
            o = m[i - 1].c
            m[i] = _mum(m[i].t, o, o * (1 + adim / 100))
        self.t["lastPrice"] = str(self.m["1h"][-1].c)

    def degistir(self, aralik, dilim, **alanlar):
        for x in self.m[aralik][dilim]:
            for k, d in alanlar.items():
                setattr(x, k, d(x))


class SinavGenel(Genel):
    def __init__(self):
        super().__init__()
        self.k = [(50, 0), (50, 0)]
        self.g = {"market_cap_percentage": {"btc": 55.0}, "market_cap_change_percentage_24h_usd": 0.0}
        self.gr = {f"C{i}USDT": (i - 10.0, 0.0) for i in range(20)}  # 20 coinlik kıyas evreni
        self.gr["SINAVUSDT"] = (0.5, 0.0)  # ortalarda
        self.fl = {f"C{i}USDT": 0.01 for i in range(20)}  # diğer coinlerin 24 saatlik fonlaması: normal

    def veri(self, sembol):
        if sembol not in self._veriler:
            self._veriler[sembol] = SinavVerisi(self, sembol)
        return self._veriler[sembol]

    def korku(self):
        return self.k

    def kuresel(self):
        return self.g

    def goreli(self):
        return self.gr

    def fonlamalar(self):
        fon = self.veri("SINAVUSDT").fon
        son = [r for t, r in fon if t > fon[-1][0] - 24 * 3_600_000]
        return {**self.fl, "SINAVUSDT": sum(son) / len(son)}


def _kayan(v, aralik, fark):
    """Son mumdan önce fiyatı ortalamanın altına çekip son mumda yukarı fırlatır (ortalama geçişi)."""
    m = v.m[aralik]
    m[-2] = _mum(m[-2].t, m[-3].c, P * 0.99)
    v.son_mum(aralik, fark)


def _ustte_kal(aralik):
    """Sakin ama fiyat son 3 mumdur ortalamanın üstünde: ortalama geçişi YOK."""
    def f(v, g):
        m = v.m[aralik]
        for i in (-3, -2, -1):
            m[i] = _mum(m[i].t, P * 1.02, P * 1.0205 if i % 2 else P * 1.02)
    return f


def _yutan(v):
    m = v.m["1d"]
    m[-2] = _mum(m[-2].t, P * 1.01, P)
    m[-1] = _mum(m[-1].t, P * 0.999, P * 1.012)


def _uyari_ver(v):
    from .ortak import Sonuc
    v.sonuclar = {i: Sonuc(True, "x", "yukari") for i in range(1, 8)}


# (bot no, senaryo, senaryo fonksiyonu, beklenen yön veya None=yön kontrol edilmez[, sakin piyasa hazırlığı])
SINAVLAR = [
    (1, "1 saatte +%5", lambda v, g: v.son_mum("1h", 5), "yukari"),
    (1, "1 saatte -%5", lambda v,g: v.son_mum("1h", -5), "asagi"),
    (2, "24 saatte +%12", lambda v, g: v.t.update(priceChangePercent="12"), "yukari"),
    (3, "24s zirvenin üstünde kapanış", lambda v, g: v.son_mum("1h", 2), "yukari"),
    (4, "24s dibin altında kapanış", lambda v, g: v.son_mum("1h", -2), "asagi"),
    (5, "7g zirvenin üstünde kapanış", lambda v, g: v.son_mum("1h", 2), "yukari"),
    (6, "7g dibin altında kapanış", lambda v, g: v.son_mum("1h", -2), "asagi"),
    (7, "Fiyat yıllık zirvenin %1 altında", lambda v, g: v.t.update(lastPrice=str(P * 1.49)), "yukari"),
    (9, "15 dakikada +%3", lambda v, g: v.son_mum("15m", 3), "yukari"),
    (10, "Art arda 7 yeşil mum", lambda v, g: v.trend("1h", 7, 0.1), "yukari"),
    (14, "Günlük MA200 yukarı geçiş", lambda v, g: _kayan(v, "1d", 3), "yukari", _ustte_kal("1d")),
    (15, "Günlük MA50 yukarı geçiş", lambda v, g: _kayan(v, "1d", 3), "yukari", _ustte_kal("1d")),
    (21, "30 saat kesintisiz yükseliş", lambda v, g: v.trend("1h", 30, 0.5), "asagi"),
    (22, "30 saat kesintisiz düşüş", lambda v, g: v.trend("1h", 30, -0.5), "yukari"),
    (16, "Kesintisiz yükseliş", lambda v,g: v.trend("1h", 4, 1), "yukari"),
    (31, "Üst bandın dışına +%3 fırlama", lambda v, g: v.son_mum("1h", 3), "yukari"),
    (32, "Alt bandın dışına -%3 düşüş", lambda v, g: v.son_mum("1h", -3), "asagi"),
    (37, "Uzun alt fitilli mum", lambda v, g: v.son_mum("1h", 0.1, lo=P * 0.98), "yukari"),
    (38, "Günlük aralık 20 katına çıktı", lambda v, g: v.son_mum("1d", 6), "yukari"),
    (39, "20 günlük kanalın üstünde kapanış", lambda v, g: v.son_mum("1d", 5), "yukari"),
    (41, "Saatlik hacim 5 katı", lambda v, g: v.son_mum("1h", 0.1, hacim=5), None),
    (43, "Günlük hacim 4 katı", lambda v, g: v.son_mum("1d", 0.1, hacim=4), None),
    (45, "VWAP yukarı geçiş", lambda v, g: _kayan(v, "1h", 3), "yukari", _ustte_kal("1h")),
    (46, "Son 6 saatte alımların %80'i agresif", lambda v, g: v.degistir("1h", slice(-6, None), tb=lambda x: x.v * 0.8), "yukari"),
    (47, "İşlem sayısı 5 katı", lambda v, g: v.son_mum("1h", 0.1, n=5000), None),
    (48, "Son 6 saatte hacim %20'ye düştü", lambda v, g: v.degistir("1h", slice(-6, None), qv=lambda x: x.qv * 0.2), None),
    (52, "Alış emirleri 3 kat fazla", lambda v, g: setattr(v, "alis", [(p, 3.0) for p, _ in v.alis]), "yukari"),
    (53, "Spread %0.2", lambda v, g: setattr(v, "satis", [(p * 1.002, q) for p, q in v.satis]), None),
    (54, "Tek seferde 5M $ işlem", lambda v, g: v.isl.__setitem__(500, (P, 5000.0, v.isl[500][2], True)), "yukari"),
    (55, "İşlemlerin %80'i agresif satış", lambda v, g: setattr(v, "isl", [(p, q, t, i % 5 == 0) for i, (p, q, t, _) in enumerate(v.isl)]), "asagi"),
    (56, "İşlemlerin %80'i agresif alım", lambda v, g: setattr(v, "isl", [(p, q, t, i % 5 != 0) for i, (p, q, t, _) in enumerate(v.isl)]), "yukari"),
    (58, "12 adet 150K $ işlem", lambda v, g: [v.isl.__setitem__(i * 50, (P, 150.0, v.isl[i * 50][2], True)) for i in range(12)], "yukari"),
    (61, "Korku endeksi 10", lambda v, g: setattr(g, "k", [(10, 0), (12, 0)]), "yukari"),
    (62, "Korku endeksi 50'den 70'e", lambda v, g: setattr(g, "k", [(70, 0), (50, 0)]), "yukari"),
    (64, "Toplam piyasa +%7", lambda v, g: g.g.update(market_cap_change_percentage_24h_usd=7.0), "yukari"),
    (65, "Coin +%10, BTC yatay", lambda v, g: v.t.update(priceChangePercent="10"), "yukari"),
    (67, "Günlük boğa yutan mumu", lambda v, g: _yutan(v), "yukari"),
    (70, "7 bot yukarı uyarı veriyor", lambda v, g: _uyari_ver(v), "yukari"),
    (71, "7 günde tüm coinlerin en iyisi", lambda v, g: g.gr.update(SINAVUSDT=(50.0, 0.0)), "yukari"),
    (72, "30 gün boyunca her gün +%1", lambda v, g: v.trend("1d", 30, 1.0), "yukari"),
    (73, "BTC bir günde +%5 ile ortalamaların üstüne çıktı", lambda v, g: g.veri("BTCUSDT").son_mum("1d", 5), "yukari"),
    (74, "48 saat kesintisiz +%0.2", lambda v, g: v.trend("1h", 48, 0.2), "yukari"),
    (75, "Bir günde +%30", lambda v, g: v.son_mum("1d", 30), "asagi"),
    (76, "Fonlama %0,08 / 8 saat", lambda v, g: v.fon.__setitem__(-1, (v.fon[-1][0], 0.08)), "asagi"),
    (77, "72 saatte −%12 düşüş, fonlama negatif",
     lambda v, g: (v.trend("1h", 72, -0.18), v.fon.__setitem__(slice(None), [(t, -0.02) for t, _ in v.fon])), "yukari"),
    (78, "24 saatte −%5 düşüş, açık pozisyon −%20",
     lambda v, g: (v.trend("1h", 24, -0.22), v.oi.__setitem__(-1, (v.oi[-1][0], 0.8e9))), "yukari"),
    (79, "Bu coinin fonlaması −%0,03, diğerleri %0,01",
     lambda v, g: v.fon.__setitem__(slice(None), [(t, -0.03) for t, _ in v.fon]), "yukari"),
    (80, "Tüm coinlerde fonlama %0,05",
     lambda v, g: g.fl.update({k: 0.05 for k in g.fl}), "asagi"),
    (81, "Tüm coinler 7 günde −%20",
     lambda v, g: g.gr.update({k: (-20.0, -5.0) for k in g.gr}), "yukari"),
]


def sinav(botlar):
    """Dönüş: {no: (gecti_mi, aciklama)} — sınavı olan botlar için."""
    fonk = {no: f for no, _, _, f in botlar}
    sonuc = {}
    for no, senaryo, hazirla, yon, *sakin in SINAVLAR:
        if no in sonuc and not sonuc[no][0]:
            continue
        if no not in fonk:
            continue
        try:
            # Olumsuz durum: sakin piyasada uyarı vermemeli
            g = SinavGenel()
            v = g.veri("SINAVUSDT")
            v.sonuclar = {}
            if sakin:
                sakin[0](v, g)
            s = fonk[no](v, {})
            if s.uyari:
                sonuc[no] = (False, f"Sakin piyasada boşuna uyarı verdi: {s.mesaj}")
                continue
            # Olumlu durum: senaryoda doğru uyarıyı vermeli
            g = SinavGenel()
            v = g.veri("SINAVUSDT")
            v.sonuclar = {}
            hazirla(v, g)
            s = fonk[no](v, {})
            if not s.uyari:
                sonuc[no] = (False, f"'{senaryo}' senaryosunu kaçırdı ({s.mesaj})")
            elif yon and s.yon != yon:
                sonuc[no] = (False, f"'{senaryo}' senaryosunda yanlış yön: {s.yon}, beklenen {yon}")
            else:
                sonuc[no] = (True, f"'{senaryo}' sınavını geçti")
        except Exception as e:
            sonuc[no] = (False, f"Sınavda çöktü: {type(e).__name__}: {e}")
    return sonuc


# ------------------------------------------------------------------ canlı denetim

def _bagimsiz(no, v):
    """Botun vermesi gereken uyarı durumunu bağımsız hesaplar; hesaplanamıyorsa None."""
    if no == 1:
        m = v.mumlar("1h")[-1]
        return abs(m.c - m.o) / m.o >= 0.03
    if no == 2:
        return abs(float(v.ticker()["priceChangePercent"])) >= 8
    if no == 3:
        m = v.mumlar("1h")
        return m[-1].c > max(x.h for x in m[-25:-1])
    if no == 4:
        m = v.mumlar("1h")
        return m[-1].c < min(x.l for x in m[-25:-1])
    if no == 9:
        m = v.mumlar("15m")[-1]
        return abs(m.c - m.o) / m.o >= 0.02
    if no == 41:
        m = v.mumlar("1h")
        toplam = sum(x.qv for x in m[-25:-1])
        return toplam > 0 and m[-1].qv >= 3 * toplam / 24
    return None


DOGRULANAN = (1, 2, 3, 4, 9, 41)

# Aynı anda uyarı vermemesi gereken çiftler ve "A varsa B de olmalı" kuralları
CELISKILER = [(3, 4), (5, 6), (21, 22), (31, 32), (55, 56)]
GEREKTIRIR = [(5, 3), (6, 4)]


def isabet_olcumleri(karne_ist, kesin_ist, hedef_atr=1.0, stop_atr=0.5):
    """(ad, adet, doğru, başabaş oranı) listesi."""
    t = karne_ist["toplam"]
    out = [("AL kararlarının", t["adet"], t["dogru"], 0.5)]
    if kesin_ist:
        n = kesin_ist["hedef"] + kesin_ist["stop"]
        # başabaş isabeti = stop / (hedef + stop), ör. 1 ATR hedef / ½ ATR stop -> 1/3
        out.append(("Kesin AL sinyallerinin", n, kesin_ist["hedef"], stop_atr / (hedef_atr + stop_atr)))
    return out


KOD_AD = {"U": "yükseliş uyarısı", "u": "yükseliş görüşü", "D": "düşüş uyarısı", "d": "düşüş görüşü"}


def geritest_notu(no, b, taban):
    """(seviye, not) — geri test sonucundan bot için denetçi notu."""
    if not b.get("test"):
        return None, "Geri test: geçmiş verisi olmadığından ölçülemedi; ağırlıklı kararda etkisi yok."
    kodlar = b.get("kodlar", {})
    if not kodlar:
        return None, "Geri test: geçmişte hiç sinyal üretmedi."
    h = b.get("hukum")
    y = kodlar.get("!")
    if y and y["n"] >= sum(s["n"] for kd, s in kodlar.items() if kd != "!"):
        fark = round((y["oran"] - 1) * 100)
        olcu = (f"dikkat uyarısından sonra 24 saatte fiyat normalden %{abs(fark)} daha "
                f"{'fazla' if fark >= 0 else 'az'} oynadı ({y['n']} uyarı; yön söylemez, karara katılmaz)")
        if h == "ise_yariyor":
            return None, f"✓ Geri test: işe yarıyor — {olcu}."
        if h == "ters":
            return SUPHELI, f"Geri test: uyarısı yanıltıcı — {olcu}."
        return None, f"Geri test: {'etkisiz' if h == 'etkisiz' else 'yeterli uyarı yok'} — {olcu}."
    kodlar = {kd: s for kd, s in kodlar.items() if kd != "!"}
    # En anlamlı sinyal türü
    k, s = max(kodlar.items(), key=lambda x: (abs(x[1].get("agirlik", 0)) > 0, abs(x[1]["z"])))
    yon = "yükseldi" if k in "Uu" else "düştü"
    oran = s["isabet"] if k in "Uu" else round(100 - s["isabet"], 1)
    beklenen = taban if k in "Uu" else round(100 - taban, 1)
    olcu = (f"{KOD_AD[k]} sonrası 24 saatte fiyat %{oran} {yon} (genel %{beklenen}, {s['n']} sinyal)")
    t = b.get("tutarlilik")
    if t and t[1] >= 3:
        ek = {0: "ında", 1: "inde", 2: "sinde", 3: "ünde", 4: "ünde", 5: "inde", 6: "sında"}.get(t[0], "inde")
        olcu += f"; {t[1]} dönemin {t[0]}'{ek} aynı yönde"
        if h == "ise_yariyor" and t[0] * 2 <= t[1]:
            return None, f"Geri test: işe yarıyor ama dönemlere göre tutarsız — {olcu}."
    if h == "ise_yariyor":
        return None, f"✓ Geri test: işe yarıyor — {olcu}."
    if h == "ters":
        return SUPHELI, f"Geri test: sinyali TERS çalışıyor — {olcu}. Ağırlıklı kararda ters yönde sayılır."
    if h == "karisik":
        return None, f"Geri test: bazı sinyalleri işe yarıyor, bazıları ters — {olcu}."
    if h == "etkisiz":
        return None, f"Geri test: sinyallerinden sonra fiyat tesadüften farklı davranmadı (etkisiz) — {olcu}."
    return None, f"Geri test: anlamlı sonuç için yeterli sinyal yok — {olcu}."


def canli_notu(no, b, taban, gun):
    """(seviye, not) — canlı bot karnesinden (görüş 4 saatte bir kaydedilip 24 saat sonra fiyatla karşılaştırılır)."""
    from .bot_karne import EN_AZ_N, EN_AZ_GUN
    kodlar = b.get("kodlar", {})
    if not kodlar:
        return None, None
    h = b.get("hukum")
    y = kodlar.get("!")
    if y and y["n"] >= sum(s["n"] for k, s in kodlar.items() if k != "!"):
        fark = round((y["oran"] - 1) * 100)
        olcu = f"dikkat uyarısından sonra fiyat normalden %{abs(fark)} daha {'fazla' if fark >= 0 else 'az'} oynadı ({y['n']} ölçüm)"
    else:
        k, s = max(((k, s) for k, s in kodlar.items() if k != "!"), key=lambda x: (x[1]["n"] >= EN_AZ_N, abs(x[1]["z"])))
        oran = s["isabet"] if k in "Uu" else round(100 - s["isabet"], 1)
        beklenen = taban if k in "Uu" else round(100 - taban, 1)
        olcu = (f"{KOD_AD[k]} sonrası 24 saatte fiyat %{oran} {'yükseldi' if k in 'Uu' else 'düştü'} "
                f"(genel %{beklenen}, {s['n']} ölçüm, {s['kume']} gün)")
    if h == "ise_yariyor":
        return None, f"✓ Canlı karne: işe yarıyor — {olcu}."
    if h == "ters":
        return SUPHELI, f"Canlı karne: sinyali TERS çalışıyor — {olcu}."
    if h in ("etkisiz", "karisik"):
        return None, f"Canlı karne: {'etkisiz' if h == 'etkisiz' else 'karışık'} — {olcu}."
    return None, f"Canlı karne: veri birikiyor ({gun}/{EN_AZ_GUN} gün, hüküm için en az {EN_AZ_N} ölçüm) — {olcu}."


def denetle(botlar, durumlar, nesneler, genel, sinav_sonuc, hafiza, karne_ist=None, kesin_ist=None, geritest=None,
            canli=None):
    """
    durumlar: {etiket: {no: durum_str}}, nesneler: {etiket: {no: Sonuc}}
    Dönüş: (rapor dict, arizali set, {etiket: [sohbet notu]})
    """
    notlar = {no: [] for no, *_ in botlar}
    seviye = {no: SAGLAM for no, *_ in botlar}
    sohbet_notu = {e: [] for e in durumlar}

    def isaretle(no, sev, metin):
        if len(notlar[no]) < 8:
            notlar[no].append(metin)
        elif len(notlar[no]) == 8:
            notlar[no].append("… (daha fazla not var)")
        if sev == ARIZALI or (sev == SUPHELI and seviye[no] == SAGLAM):
            seviye[no] = sev

    # 1. Sınav
    for no, (gecti, aciklama) in sinav_sonuc.items():
        if gecti:
            notlar[no].append("✓ " + aciklama)
        else:
            isaretle(no, ARIZALI, "✗ " + aciklama)

    # 2. Sağlık ve 5. gürültü istatistiği (her bot için tüm coinlerin toplamı)
    ist = hafiza.setdefault("DENETCI2", {})
    hafiza.pop("DENETCI", None)  # eski coin bazlı istatistik
    bu_tur = {}
    for etiket, d in durumlar.items():
        for no, durum in d.items():
            b = bu_tur.setdefault(no, {"n": 0, "uyari": 0, "veriyok": 0, "hata": []})
            b["n"] += 1
            b["uyari"] += durum == "UYARI"
            b["veriyok"] += durum == "VERI_YOK"
            if durum == "HATA":
                b["hata"].append(etiket)
    for no, b in bu_tur.items():
        if b["hata"]:
            isaretle(no, ARIZALI, f"{len(b['hata'])} coinde çalışırken çöktü ({', '.join(b['hata'][:5])})")
        k = ist.setdefault(str(no), {"calisma": 0, "uyari": 0, "veriyok_seri": 0})
        k["calisma"] += b["n"]
        k["uyari"] += b["uyari"]
        k["veriyok_seri"] = k["veriyok_seri"] + 1 if b["n"] and b["veriyok"] / b["n"] > 0.5 else 0
        if k["veriyok_seri"] >= 6:
            isaretle(no, SUPHELI, f"{k['veriyok_seri']} çalışmadır coinlerin yarısından fazlasında veri alamıyor")
        if k["calisma"] >= 24 * max(1, len(durumlar) // 2) and k["uyari"] / k["calisma"] > 0.7:
            isaretle(no, SUPHELI, f"Çalışmaların %{k['uyari'] * 100 // k['calisma']}'inde uyarı veriyor — çok gürültülü")
        if k["calisma"] > 200_000:  # pencereyi kaydır
            k["calisma"], k["uyari"] = k["calisma"] // 2, k["uyari"] // 2

    # 3. Bağımsız doğrulama
    for etiket, sn in nesneler.items():
        if etiket == "PIYASA":
            continue
        v = genel.veri(etiket)
        for no in DOGRULANAN:
            if no not in sn:
                continue
            try:
                beklenen = _bagimsiz(no, v)
            except VeriYok:
                continue
            if beklenen is not None and beklenen != sn[no].uyari:
                isaretle(no, ARIZALI, f"{etiket}: bağımsız hesap {'uyarı' if beklenen else 'normal'} diyor, bot tersini söyledi")
                sohbet_notu[etiket].append(f"#{no} bağımsız kontrolden geçemedi, bu çalışmada susturuldu.")

    # 4. Mantık çelişkileri
    for etiket, sn in nesneler.items():
        u = {no for no, s in sn.items() if s.uyari}
        for a, b in CELISKILER:
            if a in u and b in u:
                for x in (a, b):
                    isaretle(x, SUPHELI, f"{etiket}: #{a} ve #{b} aynı anda uyarı verdi (birbirini dışlar)")
                sohbet_notu[etiket].append(f"#{a} ile #{b} çelişiyor — ikisi aynı anda doğru olamaz, inceleniyor.")
        for a, b in GEREKTIRIR:
            if a in u and b in sn and b not in u:
                isaretle(b, SUPHELI, f"{etiket}: #{a} uyardıysa #{b} de uyarmalıydı")
                sohbet_notu[etiket].append(f"#{a} uyardı ama #{b} sessiz kaldı — mantıksal tutarsızlık.")

    # 6. Sinyal isabeti: kararlar tesadüften anlamlı şekilde kötü mü? (tek yönlü z-testi, %95)
    isabet_notu = None
    if karne_ist and 70 in seviye:
        from .karne import DENETIM_EN_AZ
        kk = ((geritest or {}).get("kural") or {}).get("kesin") or {}
        for ad, adet, dogru, esik in isabet_olcumleri(karne_ist, kesin_ist, kk.get("hedef_atr", 1.0),
                                                      kk.get("stop_atr", 0.5)):
            if adet < DENETIM_EN_AZ:
                notlar[70].append(f"{ad} isabeti için veri birikiyor ({adet}/{DENETIM_EN_AZ} sinyal)")
                continue
            oran = dogru / adet
            z = (oran - esik) / ((esik * (1 - esik) / adet) ** 0.5)
            metin = f"{ad} isabeti %{oran * 100:.1f} ({adet} sinyal, başabaş %{esik * 100:.0f})"
            if z < -1.645:
                isabet_notu = metin + " — anlamlı şekilde kötü, bu sinyallere güvenmeyin"
                isaretle(70, SUPHELI, isabet_notu)
            elif z > 1.645:
                notlar[70].append("✓ " + metin + " — anlamlı şekilde iyi")
            else:
                notlar[70].append(metin + " — henüz tesadüften ayırt edilemiyor")

    # 7. Geri test: bot geçmişte gerçekten işe yaramış mı?
    gt_botlar = (geritest or {}).get("botlar", {})
    for no in seviye:
        if no == 70 or str(no) not in gt_botlar:
            continue
        sev, metin = geritest_notu(no, gt_botlar[str(no)], geritest.get("taban", 50))
        if sev:
            isaretle(no, sev, metin)
        else:
            notlar[no].append(metin)

    # 8. Canlı bot karnesi: geri testi olmayan botlar (emir defteri vb.) dahil her bot canlı piyasada ölçülür
    canli = canli or {}
    for no in seviye:
        b = canli.get("botlar", {}).get(str(no))
        if not b:
            continue
        sev, metin = canli_notu(no, b, canli.get("taban") or 50, canli.get("gun", 0))
        if sev:
            isaretle(no, sev, metin)
        elif metin:
            notlar[no].append(metin)

    arizali = {no for no, s in seviye.items() if s == ARIZALI}
    sayim = {s: sum(1 for x in seviye.values() if x == s) for s in (SAGLAM, SUPHELI, ARIZALI)}
    gecen = sum(1 for g, _ in sinav_sonuc.values() if g)
    ozet = (f"{len(seviye)} bot denetlendi: {sayim[SAGLAM]} sağlam, {sayim[SUPHELI]} şüpheli, "
            f"{sayim[ARIZALI]} arızalı. Sınav: {gecen}/{len(sinav_sonuc)} geçti. "
            f"Bağımsız doğrulanan bot: {len(DOGRULANAN)}, mantık kuralı: {len(CELISKILER) + len(GEREKTIRIR)}.")
    if gt_botlar:
        say = {}
        for b in gt_botlar.values():
            say[b.get("hukum")] = say.get(b.get("hukum"), 0) + 1
        ozet += (f" Geri test: {say.get('ise_yariyor', 0)} bot işe yarıyor, {say.get('ters', 0)} ters, "
                 f"{say.get('etkisiz', 0)} etkisiz.")
    if canli.get("botlar"):
        say = {}
        for b in canli["botlar"].values():
            say[b["hukum"]] = say.get(b["hukum"], 0) + 1
        if say.get("az_veri", 0) == len(canli["botlar"]):
            ozet += f" Canlı karne: veri birikiyor ({canli.get('gun', 0)} gün)."
        else:
            ozet += (f" Canlı karne ({canli.get('gun', 0)} gün): {say.get('ise_yariyor', 0)} bot işe yarıyor, "
                     f"{say.get('ters', 0)} ters.")
    for e in sohbet_notu:
        if arizali:
            sohbet_notu[e].insert(0, f"Arızalı bulunan botlar susturuldu: {', '.join('#' + str(n) for n in sorted(arizali))}.")
        if isabet_notu:
            sohbet_notu[e].insert(0, "⚠️ " + isabet_notu)
        sohbet_notu[e].insert(0, ozet)
    rapor = {
        "ozet": ozet,
        "sinav": {"toplam": len(sinav_sonuc), "gecen": gecen},
        "botlar": {str(no): {"durum": seviye[no], "notlar": notlar[no]} for no in seviye},
    }
    return rapor, arizali, sohbet_notu
