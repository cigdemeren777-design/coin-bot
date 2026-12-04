"""Canlı bot karnesi: her botun görüşü 4 saatte bir kaydedilir, 24 saat sonra gerçek fiyatla karşılaştırılır.

Geri test geçmişi olmayan botları (emir defteri 51-60, 15 dakikalık mum 9, CoinGecko 63-64, konsensüs 70)
ölçemez; bu karne onları da — ve geri testi olan botları da canlı piyasada — ölçer. Ölçüm geri testle aynıdır:
  yönlü görüş (U/u/D/d): sonrasında fiyat 24 saatte yükseldi mi? Genel yükselme oranından (taban) farkı ve
                         anlamlılığı (aynı günün coinleri birlikte hareket ettiği için gün kümeli z değeri).
  yönsüz uyarı (!):       sonrasında fiyat normalden (coinin günlük ATR'sine göre) daha çok mu oynadı?
Hafızada (hafiza.json → BOTKARNE) bekleyen anlık görüntüler ve günlük toplamlar tutulur; son 90 gün saklanır.
"""
import datetime
import math

ADIM_SN = 4 * 3600           # kaç saatte bir anlık görüntü alınır
TOLERANS_SN = 30 * 60        # saatlik çalışmanın kaymasına pay
VADE_SN = 24 * 3600          # görüş kaç saat sonra değerlendirilir (geri test ve karne ile aynı)
GEC_SN = 6 * 3600            # çalışmalar aksadıysa vadeden en fazla bu kadar sonra değerlendirilir
SAKLA_GUN = 90
EN_AZ_N = 200                # hüküm için bir görüş türünde en az ölçüm
EN_AZ_GUN = 14               # ve en az bu kadar farklı gün
Z_ESIK = 2.0
YONLU = "UuDd"
# Yön söylemeyen dikkat botlarının iddiası: +1 = "sonrasında fiyat daha çok oynar", -1 = "sakin kalır", 0 = iddia yok
YONSUZ_IDDIA = {33: -1, 34: 1, 40: 1, 47: 1, 48: -1}


def kodla(sonuc):
    """Bot sonucunu tek harfe çevirir: U/u/D/d yönlü, '!' yönsüz uyarı, '.' görüş yok, 'x' veri yok/hata."""
    if sonuc is None:
        return "x"
    g = sonuc.gorus
    if g:
        k = "U" if g == "yukari" else "D"
        return k if sonuc.uyari else k.lower()
    return "!" if sonuc.uyari else "."


def _gun(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")


def volatilite(mumlar, giris):
    """24h high-low as % of entry; realized volatility of hourly log returns (%)."""
    kapanislar = [giris, *(m.c for m in mumlar)]
    rv = math.sqrt(sum(math.log(b / a) ** 2 for a, b in zip(kapanislar, kapanislar[1:])))
    return (max(m.h for m in mumlar) - min(m.l for m in mumlar)) / giris * 100, rv * 100


def _hareket(r, atr):
    """24 saatlik mutlak hareket, coinin günlük ATR'sine göre (geri testteki ölçüyle aynı)."""
    return min(abs(r) / max(atr * 100, 0.1), 10.0)


def anlik_zamani(bk, simdi):
    son = max((a["t"] for a in bk.get("anlik", [])), default=None)
    return son is None or simdi - son >= ADIM_SN - TOLERANS_SN


def anlik_ekle(bk, simdi, nolar, kodlar, fiyatlar, atrlar):
    """kodlar: {sembol: kod dizisi (nolar sırasıyla)}, fiyatlar: {sembol: fiyat}, atrlar: {sembol: ATR/fiyat}."""
    c = {s: [float(f"{fiyatlar[s]:.6g}"), round(atrlar.get(s) or 0.0, 4), k]
         for s, k in kodlar.items() if fiyatlar.get(s)}
    if c:
        bk.setdefault("anlik", []).append({"t": round(simdi), "nolar": list(nolar), "c": c})


def degerlendir(bk, simdi, fiyatlar, genel=None):
    """Vadesi dolan anlık görüntüleri güncel fiyatla değerlendirip günlük toplamlara ekler. Dönüş: değerlendirilen sayısı."""
    kalan, sayi = [], 0
    gunler = bk.setdefault("gun", {})
    for a in bk.get("anlik", []):
        gecen = simdi - a["t"]
        if gecen < VADE_SN:
            kalan.append(a)
            continue
        if gecen > VADE_SN + GEC_SN:
            continue  # çok gecikti: fiyat artık 24 saat sonrasını temsil etmiyor
        g = gunler.setdefault(_gun(a["t"]), {"t": [0, 0, 0.0, 0], "b": {}})
        t, b = g["t"], g["b"]
        for s, (f0, atr, kodstr) in a["c"].items():
            vol = None
            if genel is not None and a["t"] % 3600 == 0:
                from .ortak import VeriYok
                try:
                    m = [x for x in genel.veri(s).mumlar("1h")
                         if a["t"] * 1000 <= x.t < (a["t"] + VADE_SN) * 1000]
                except VeriYok:
                    m = []
                if len(m) == 24 and all(x.t == (a["t"] + i * 3600) * 1000 for i, x in enumerate(m)):
                    vol = volatilite(m, f0)
                else:
                    continue
            f1 = fiyatlar.get(s)
            if vol is not None:
                f1 = m[-1].c
            if not f1 or not f0:
                continue
            r = (f1 / f0 - 1) * 100
            yuk = 1 if r > 0 else 0
            h = _hareket(r, atr) if atr else None
            t[0] += 1
            t[1] += yuk
            if h is not None:
                t[2] = round(t[2] + h, 4)
                t[3] += 1
            if vol is not None:
                vtaban = g.setdefault("v", [0, 0.0, 0.0])
                vtaban[0] += 1
                vtaban[1] += vol[0]
                vtaban[2] += vol[1]
            for no, c in zip(a["nolar"], kodstr):
                if c in YONLU:
                    d = b.setdefault(str(no), {}).setdefault(c, [0, 0])
                    d[0] += 1
                    d[1] += yuk
                elif c == "!" and h is not None:
                    d = b.setdefault(str(no), {}).setdefault("!", [0, 0.0])
                    d[0] += 1
                    d[1] = round(d[1] + h, 4)
                    if vol is not None:
                        vb = g.setdefault("vb", {}).setdefault(str(no), [0, 0.0, 0.0])
                        vb[0] += 1
                        vb[1] += vol[0]
                        vb[2] += vol[1]
            sayi += 1
    bk["anlik"] = kalan
    for eski in sorted(gunler)[:-SAKLA_GUN]:
        del gunler[eski]
    return sayi


def z_degeri(fark, var, kume):
    """Fark / kümelenmiş standart hata. 5'ten az kümeyle sapma tahmin edilemez (0 döner). Hiç sapma yoksa
    (her küme tam beklendiği gibi sonuçlandıysa) fark varsa çok büyük kabul edilir."""
    if kume < 5:
        return 0.0
    if var > 1e-12:
        return fark / math.sqrt(var)
    return 0.0 if abs(fark) < 1e-9 else math.copysign(99.0, fark)


def hukum(ist, no, en_az_n, en_az_kume, z_esik=Z_ESIK):
    """Bir botun görüş türü istatistiklerinden kısa hüküm (geri test ve canlı karne aynı mantığı kullanır).
    ist: {kod: {"n", "kume", "z", "fark"}} ve yönsüz uyarı için {"!": {"n", "kume", "z", "oran"}}."""
    toplam = sum(s.get("n", 0) for k, s in ist.items() if k != "!")
    y = ist.get("!")
    if y and y.get("n", 0) > toplam:  # yönsüz dikkat botu: uyarıdan sonra fiyat gerçekten daha çok oynuyor mu?
        if y["n"] < en_az_n or y["kume"] < en_az_kume:
            return "az_veri"
        if abs(y["z"]) <= z_esik:
            return "etkisiz"
        iddia = YONSUZ_IDDIA.get(no, 0)
        if iddia == 0:
            return "ise_yariyor"  # iddiası yok ama uyarısı sonrası hareketi gerçekten değiştiriyor: bilgi taşıyor
        return "ise_yariyor" if (y["z"] > 0) == (iddia > 0) else "ters"
    uyan = ters = 0
    for k, s in ist.items():
        if k == "!" or s.get("n", 0) < en_az_n or s.get("kume", 0) < en_az_kume or abs(s.get("z", 0)) <= z_esik:
            continue
        if (s["fark"] > 0) == (k in "Uu"):
            uyan += 1
        else:
            ters += 1
    if uyan and not ters:
        return "ise_yariyor"
    if ters and not uyan:
        return "ters"
    if uyan and ters:
        return "karisik"
    return "etkisiz" if toplam >= 4 * en_az_n else "az_veri"


def istatistik(bk):
    """Panel ve denetçi için: her bot ve görüş türü için ölçüm sayısı, isabet, tabandan fark, z ve hüküm."""
    gunler = bk.get("gun", {})
    N = sum(g["t"][0] for g in gunler.values())
    out = {"gun": len(gunler), "bas": min(gunler) if gunler else None, "olcum": N,
           "bekleyen": len(bk.get("anlik", [])), "taban": None, "botlar": {}}
    if not N:
        return out
    p = sum(g["t"][1] for g in gunler.values()) / N
    hn = sum(g["t"][3] for g in gunler.values())
    m = sum(g["t"][2] for g in gunler.values()) / hn if hn else 0.0
    out["taban"] = round(p * 100, 2)
    vtabanlar = [g["v"] for g in gunler.values() if "v" in g]
    vtop = [sum(v[i] for v in vtabanlar) for i in range(3)]
    toplu = {}
    for g in gunler.values():
        for no, kd in g["b"].items():
            for k, v in kd.items():
                toplu.setdefault(no, {}).setdefault(k, []).append(v)
    for no, kd in toplu.items():
        ist = {}
        for k, liste in kd.items():
            n = sum(v[0] for v in liste)
            if not n:
                continue
            ort = sum(v[1] for v in liste) / n  # yönlü: yükselme oranı; yönsüz: ortalama hareket
            var = sum((v[1] - v[0] * ort) ** 2 for v in liste) / n ** 2
            if k == "!":
                z = z_degeri(ort - m, var, len(liste))
                ist[k] = {"n": n, "kume": len(liste), "oran": round(ort / m, 2) if m else 1.0, "z": round(z, 2)}
            else:
                z = z_degeri(ort - p, var, len(liste))
                ist[k] = {"n": n, "kume": len(liste), "isabet": round(ort * 100, 1),
                          "fark": round((ort - p) * 100, 1), "z": round(z, 2)}
        if "!" in ist and vtop[0]:
            vb = [g["vb"][no] for g in gunler.values() if no in g.get("vb", {})]
            nv = sum(v[0] for v in vb)
            for i, ad in enumerate(("aralik", "rv"), 1):
                taban = vtop[i] / vtop[0]
                ort = sum(v[i] for v in vb) / nv if nv else None
                ist["!"][ad] = {"n": nv, "ortalama": ort, "taban": taban,
                                "oran": ort / taban if ort is not None and taban else None}
        out["botlar"][no] = {"hukum": hukum(ist, int(no), EN_AZ_N, EN_AZ_GUN), "kodlar": ist}
    return out
