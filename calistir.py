#!/usr/bin/env python3
"""Tüm coinleri botlar ve denetçiyle analiz eder, botları sohbet ettirir, AL/BEKLE ve KESİN AL listesi çıkarır,
sonuçları veri/ klasörüne yazar, önemli olayları (isteğe bağlı) Telegram'a gönderir.
Karar kuralı ve bot ağırlıkları geri testten (geritest.py → veri/geritest.json) gelir; yoksa eşit kural kullanılır.

Yalnızca izleme: API anahtarı yok, emir yok, gerçek para yok.
Ayarlar (ortam değişkenleri):
  COIN_SEMBOLLER    Telegram'da bot bazında takip edilen coinler (varsayılan BTCUSDT,ETHUSDT)
  COIN_MIN_HACIM    analize girmek için en az 24s hacim, $ (varsayılan 5000000, geri testle aynı)
  COIN_EN_FAZLA     en fazla kaç coin analiz edilir (varsayılan 100; aşırı oynaklar elenir)
  TELEGRAM_TOKEN    (isteğe bağlı) Telegram bot anahtarı
  TELEGRAM_CHAT_ID  (isteğe bağlı) mesajın gideceği sohbet
Çıktı (veri/ klasörü, GitHub Actions bunu 'veri' dalına yayınlar):
  ozet.json           panelin ana verisi: tüm coinlerin kararı, KESİN AL listesi, karneler, denetim
  coin/<SEMBOL>.json  coin detayı: tüm botların sonucu ve botların sohbeti
  grafik.json         panel mum grafiği için son 30 günün AL değişimleri ve Güçlü AL bildirimleri
  hafiza.json         çalışmalar arası durum (karne kayıtları, canlı bot karnesi, bot hafızaları)
"""
import datetime
import json
import os
import pathlib
import sys
import time
import traceback
import urllib.parse
import urllib.request

import strateji  # noqa: E402
import tg_ayar  # noqa: E402
from botlar import tum_botlar, GENEL_BOTLAR, denetci, sohbet, karne, kesin, bot_karne, islem, radar, vade, net_izle
from botlar.ortak import Genel, VeriYok, evren, on_yukle, atr_seri, hisse_benzeri

KOK = pathlib.Path(__file__).resolve().parent
VERI = KOK / "veri"
GENEL_ETIKET = "PIYASA"
KONSENSUS = 70


def oku(yol, varsayilan, bozuksa_hata=False):
    """JSON dosyası; yoksa varsayılan. bozuksa_hata: dosya var ama okunamıyorsa sessizce sıfırlamak yerine hata ver
    (hafıza bozulunca açık işlemler, karneler ve uyarı geçmişi silinip boş hafızayla üzerine yazılmasın)."""
    try:
        def gecersiz(x):
            raise ValueError("Geçersiz JSON sayısı")
        return json.loads(yol.read_text(encoding="utf-8"), parse_constant=gecersiz)
    except FileNotFoundError:
        return varsayilan
    except (ValueError, UnicodeError):
        if bozuksa_hata:
            raise
        return varsayilan


def yaz(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(yol.suffix + ".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    gecici.replace(yol)


def tl(x, kur):
    """Telegram için fiyat: TL (kur varsa) ve dolar."""
    if x is None:
        return "-"
    if not kur:
        return f"{x:g} $"
    t = x * kur
    yazi = f"{t:,.0f}" if t >= 1000 else f"{t:,.2f}" if t >= 1 else f"{t:.6g}"
    return "₺" + yazi.replace(",", "X").replace(".", ",").replace("X", ".") + f" ({x:g} $)"


def telegram(mesajlar):
    token, sohbet_id = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and sohbet_id and mesajlar):
        return
    metin = "🔔 Coin botları\n\n" + "\n".join(mesajlar)
    for i in range(0, len(metin), 3900):  # Telegram mesaj sınırı 4096
        veri = urllib.parse.urlencode({"chat_id": sohbet_id, "text": metin[i:i + 3900]}).encode()
        try:
            with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", veri, timeout=20) as yanit:
                if json.load(yanit).get("ok") is not True:
                    return False
        except Exception as e:
            print("Telegram gönderilemedi", type(e).__name__, getattr(e, "code", ""), file=sys.stderr)
            return False
    return True


PANEL = "https://cigdemeren777-design.github.io/coin-bot/panel/"
TSI = datetime.timezone(datetime.timedelta(hours=3))  # Türkiye saati (yaz saati uygulaması yok)
GUN_AD = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
SAT_HATIRLAT_SN = 75 * 60  # satış zamanına bu kadar kala hatırlatma (botlar saatte bir çalışır)


def tsi_saat(zaman_sn):
    """Unix saniye → '12.12 Cuma 19:33' (Türkiye saati)."""
    t = datetime.datetime.fromtimestamp(zaman_sn, TSI)
    return f"{t:%d.%m} {GUN_AD[t.weekday()]} {t:%H:%M}"


def panel_al_gonder(hafiza, coinler, an, acik):
    """Her AL serisine tek bildirim. Başarısız grup sonraki aktif taramada yeniden denenir."""
    aktif = {c["s"]: c for c in coinler if c.get("k") == "AL" and c.get("filtre") == "N1-teyit-v1"}
    teslim = set(hafiza.get("TG_PANEL_AL", [])) & aktif.keys()
    yeni = sorted(aktif.keys() - teslim)
    if not acik:
        hafiza["TG_PANEL_AL"] = sorted(aktif)
        return

    def fiyat(x):
        return f"{x:.8f}".rstrip("0").rstrip(".").replace(".", ",")

    for i in range(0, len(yeni), 12):
        grup = yeni[i:i+12]
        satir = [f"🟢 Yeni AL · N1 · {tsi_saat(an)} TSİ", "Model tahminleri · USDT"]
        for s in grup:
            x = aktif[s].get("tahmin") or {}
            if x.get("an") == int(an//3600)*3600 and all(radar.pozitif(x.get(k)) for k in ("al","hedef","net")):
                satir.append(f"\n{s} · Tahmini net %{x['net']:.2f}".replace(".", ","))
                satir.append(f"Alış {fiyat(x['al'])} · Hedef {fiyat(x['hedef'])}")
            else:
                satir.append(f"\n{s} · Fiyat tahmini yok")
        satir.extend(["\nAlış bir sonraki saat başı, hedef 24 saat sonrası. Kâr garantisi yok.", PANEL])
        if not telegram(satir):
            break
        teslim.update(grup)
        print("Telegram panel AL kabul edildi:", len(grup))
    hafiza["TG_PANEL_AL"] = sorted(teslim)


def sat_hatirlatmalari(acik_islem, zaman_sn, kur):
    """Mevcut kâğıt işlemin vadesini bir kez hatırlatır."""
    out = []
    for x in acik_islem.values():
        kalan = x.get("son_satis", 0) - zaman_sn
        if 0 < kalan <= SAT_HATIRLAT_SN and not x.get("hatirlatildi"):
            x["hatirlatildi"] = True
            out.append(f"⏰ {x['sembol']} · Kâğıt işlemin vadesi {tsi_saat(x['son_satis'])} TSİ. "
                       f"Giriş {tl(x['giris'], kur)}, stop {tl(x['stop'], kur)}. Emir gönderilmez.")
    return out
AL_BILDIRIM_ARA = 4 * 3600  # aynı coin için AL bildirimi en fazla 4 saatte bir (AL ↔ BEKLE gidip gelirse yağmur olmasın)
AL_BILDIRIM_EN_FAZLA = 15


def _yuzde(v):
    return f"%{v:.0f}"


def olasilik_satiri(bil):
    """Bildirimdeki gerçekçi beklenti satırı (geri testin hiç görmediği dönemlerde ölçülen) ya da None."""
    s, r = (bil or {}).get("sinyal") or {}, (bil or {}).get("rastgele") or {}
    if not s.get("adet") or not r.get("adet") or any(
            not isinstance(t.get(k), (int, float)) or not 0 <= t[k] <= 100
            for t in (s, r) for k in ("hedef_oran", "stop_oran")):
        return None
    if s.get("eksik") or r.get("eksik"):
        return ("  Geçmişte fiyat yolu eksik. " +
                f"Adaylarda {s.get('eksik', 0)}, kıyasta {r.get('eksik', 0)} sonuç belirsiz. "
                "Hedef olasılığı gösterilmiyor.")
    v, st = bil.get("vade_saat", 72), bil.get("en_fazla_stop", 10)
    arada = max(0.0, 100 - s["hedef_oran"] - s["stop_oran"])
    return (f"  Geçmişteki fiyat temasları (geri test, {s['adet']} sinyal), {v} saat içinde: "
            f"önce +%{bil.get('hedef_yuzde', 10):g}'a ulaşan {_yuzde(s['hedef_oran'])} · önce zarar-durdura "
            f"(en fazla −%{st:g}) takılan {_yuzde(s['stop_oran'])} · ikisi de olmayan {_yuzde(arada)}. "
            f"Rastgele bir coinde: {_yuzde(r['hedef_oran'])} · {_yuzde(r['stop_oran'])} · "
            f"{_yuzde(max(0.0, 100 - r['hedef_oran'] - r['stop_oran']))}. "
            "Hedefe temas, masraf sonrası kazanç anlamına gelmez.")


def sakin_kaydet(hafiza, coinler, fiyatlar, zaman_sn, oynaklik, sabit_esik=None):
    """Güçlü AL alan coinleri (sembol, skor) sakin coin izlemesine kaydeder; sakin olanların kümesini döndürür.
    oynaklik None ise ya da coinin verisi alınamazsa kayıt yapılmaz."""
    sakinlar = set()
    if oynaklik is None:
        return sakinlar
    iz = hafiza.setdefault("SAKIN", {"gecmis": [], "kayit": []})
    esik = strateji.sakin_esigi(iz["gecmis"]) if sabit_esik is None else sabit_esik
    for s, sk in coinler:
        try:
            o = oynaklik(s)
        except Exception:  # veri alınamazsa etiketlenmez
            o = None
        if o is None or not fiyatlar.get(s):
            continue
        sakin = o < esik
        iz["gecmis"] = (iz["gecmis"] + [round(o, 6)])[-2000:]
        iz["kayit"] = (iz["kayit"] + [{"s": s, "t": zaman_sn, "f": fiyatlar[s], "o": round(o, 6), "sakin": sakin,
                                       "esik": round(esik, 6),
                                       "skor": round(sk, 2) if sk is not None else None}])[-500:]
        if sakin:
            sakinlar.add(s)
    return sakinlar


GRAFIK_GUN = 30  # panel grafiğindeki sinyal işaretleri kaç günlük


def grafik_isaretleri(hafiza):
    """Panel mum grafiği için coin başına işaretler: k = karar değişimleri [zaman, karar, fiyat] (karnedeki son 30 gün),
    g = gönderilen Güçlü AL bildirimleri [zaman, fiyat, skor]."""
    out, son = {}, {}
    for k in sorted(hafiza.get("KARNE", []), key=lambda x: x["zaman"]):
        s = k["sembol"]
        if son.get(s) != k["karar"]:
            out.setdefault(s, {}).setdefault("k", []).append([int(k["zaman"]), k["karar"], k["fiyat"]])
        son[s] = k["karar"]
    for s, t, f, sk in hafiza.get("GUCLU_GECMIS", []):
        out.setdefault(s, {}).setdefault("g", []).append([int(t), f, sk])
    return out


def al_bildirimi(hafiza, durum, esik, fiyatlar, zaman_sn, kur, islem_acik=True, haric=(), bildirim=None, oynaklik=None, sakin_esik=None):
    """Yalnızca GÜÇLÜ AL için tek toplu Telegram mesajı (skora göre sıralı) ya da None. Güçlü AL: karar AL ve skor en az
    bildirim eşiği (geri testte AL'ların en güçlü %10'u; bildirim: kural['bildirim'], mesaja gerçekçi olasılık satırı da
    eklenir). Bir coin güçlü AL'a yeni girdiğinde bildirilir; aynı coin en fazla 4 saatte bir.
    durum: {sembol: (karar, fiyat)}; haric: bu çalışmada işlemi açılan (ayrı mesajla bildirilen) coinler.
    oynaklik: sembol → son 30 günün günlük oynaklığı (ya da None); verilirse sakin coinler etiketlenir ve izlenir."""
    if not radar.pozitif(esik):
        return None  # geçici veri kaybı bildirim durumunu sıfırlamasın
    guclu = {s: k[3] for s, (k, _) in durum.items()
             if k[0] == "AL" and radar.pozitif(k[3]) and k[3] >= esik and radar.pozitif(fiyatlar.get(s))}
    onceki = set(hafiza.get("GUCLU_AL", []))
    hafiza["GUCLU_AL"] = sorted(guclu)
    son = {s: t for s, t in hafiza.get("AL_BILDIRIM", {}).items() if zaman_sn - t < AL_BILDIRIM_ARA}
    yeni = sorted([(s, sk) for s, sk in guclu.items() if s not in onceki and s not in son and s not in haric
                   and s in fiyatlar], key=lambda x: -x[1])
    for s, _ in yeni:
        son[s] = zaman_sn
    hafiza["AL_BILDIRIM"] = son
    gecmis = [x for x in hafiza.get("GUCLU_GECMIS", []) if zaman_sn - x[1] < GRAFIK_GUN * 86400]
    gecmis += [[s, zaman_sn, fiyatlar[s], round(sk, 2)] for s, sk in yeni]  # panel grafiği için: gönderilen Güçlü AL'lar
    hafiza["GUCLU_GECMIS"] = gecmis[-3000:]
    if not yeni:
        return None
    sakinlar = sakin_kaydet(hafiza, yeni, fiyatlar, zaman_sn, oynaklik, sakin_esik)
    satir = [f"🔎 KÂĞIT DENEYİ · Güçlü puan ({len(yeni)} coin)"]
    for s, sk in yeni[:AL_BILDIRIM_EN_FAZLA]:
        skor = f"{sk:.1f}".replace(".", ",")
        satir.append(f"  {s.removesuffix('USDT')}: {tl(fiyatlar[s], kur)} · skor {skor}"
                     + (" · 💤 sakin coin" if s in sakinlar else ""))
    if len(yeni) > AL_BILDIRIM_EN_FAZLA:
        satir.append(f"  … ve {len(yeni) - AL_BILDIRIM_EN_FAZLA} coin daha")
    pay = round(((bildirim or {}).get("pay") or 0.10) * 100)
    satir.append(f"  İzleme eşiği en az {esik:g} (ham adayların en güçlü %{pay}'u).".replace(".", ",", 1))
    ol = olasilik_satiri(bildirim)
    if ol:
        satir.append(ol)
    if sakinlar:
        satir.append("💤 Son 30 günde düşük oynaklık, bildirim engellenmiyor.")
    satir.append("İstatistiksel güven yetersiz. Yalnız izleme." +
                 ("" if islem_acik else " Kâğıt işlem takibi açılmadı.") + f" {PANEL}radar.html")
    return "\n".join(satir)


def portfoy_satirlari(portfoy, kur, degisen=None):
    """Karar ile gerçekleşmiş pozisyonu ayır. Devam eden trend ikinci bir AL değildir."""
    degisen = degisen or {}
    out = []
    for s, d in portfoy["coinler"].items():
        ad = s[:-4]
        if not d:
            out.append(f"  {ad} · veri alınamadı")
            continue
        if s in degisen:
            durum = "Trend başladı" if degisen[s] else "Trend bitti"
        else:
            durum = "Trend sürüyor" if d["ici"] else "Bekle"
        fark = f"{'+' if d['fark_yuzde'] >= 0 else '−'}%{abs(d['fark_yuzde']):.2f}".replace(".", ",")
        fiyat = f"{d['kapanis']:,.2f}".translate(str.maketrans(",.", ".,"))
        lira = (" · ₺" + f"{d['kapanis'] * kur:,.0f}".replace(",", ".")) if radar.pozitif(kur) else ""
        out.append(f"{ad} · {durum}\n  {fiyat} USDT{lira} · 50 günlük ortalamaya göre {fark}")
    return out


def portfoy_mesaji(portfoy, degisen, kur, zaman=None):
    """Sadece yeni günlük geçişleri vurgula. Tahmini zaman ve gider kâğıt defterine ait."""
    satir = ["📈 TREND PORTFÖYÜ · Kâğıt izleme"]
    satir += portfoy_satirlari(portfoy, kur, degisen)
    vade = tsi_saat(zaman + radar.GUN) if zaman else "Sonraki günlük kapanış, 03:00"
    satir.append(f"Kâğıt işlem zamanı · {vade} TSİ")
    satir.append("Her yönde %0,15 gider. 24 saatlik yükseliş doğrulanmadı. Gerçek emir yok.")
    satir.append(f"{PANEL}radar.html")
    return "\n".join(satir)


def trend_gecisleri(hafiza, portfoy, rapor, simdi):
    """Son gördüğümüz durumla birlikte bir önceki kapanışı da denetle.

    Çalışma birkaç gün durduysa günler önceki geçişi yeni sinyal olarak duyurma.
    İlk kurulumda gözlenmemiş geçişlere bildirim gönderme.
    """
    if not rapor.get("gecerli"):
        return {}
    onceki = dict(hafiza.get("TREND") or {})
    degisen = {}
    for s, d in portfoy["coinler"].items():
        x = rapor["coin"].get(s)
        if not d or not x or x["ici"] != d["ici"] or x["kapanis"] != d["kapanis"]:
            return {}
    for s, d in portfoy["coinler"].items():
        x = rapor["coin"][s]
        e = onceki.get(s) or {}
        yeni = x["durum"] in ("giris", "cikis")
        # Kayıp günün öncesiyle aynı yönde olsa bile bugün gerçekten geçiş olduysa bir kez bildir.
        son = e.get("kapanis_sn")
        ilk = son < x["kapanis_sn"] if son is not None else e.get("ici") != x["ici"]
        if "ici" in e and yeni and ilk:
            degisen[s] = x["ici"]
        fark = "ici" in e and e["ici"] != x["ici"]
        d["degisim"] = simdi if s in degisen else (None if fark else e.get("degisim"))
        onceki[s] = {"ici": x["ici"], "degisim": d["degisim"], "kapanis_sn": x["kapanis_sn"]}
    hafiza["TREND"] = onceki
    return degisen


def uydu_mesaji(durum, degisen, giren, cikan, eski_durum, kur):
    satir = ["🛰️ Uydu deneyi · Yalnız izleme"]
    for s, ici in degisen.items():
        satir.append(f"{s[:-4]} · " + ("Ortalamanın üstüne çıktı" if ici else "Trend sona erdi"))
    satir.extend(f"➕ {s[:-4]} izlemeye girdi" for s in giren)
    satir.extend(f"➖ {s[:-4]} izleme dışı" for s in cikan)
    return "\n".join(satir)


def haftalik_ozet(hafiza, zaman_sn, portfoy, karne_kayit, islem_gecmis, acik_islem, kur, rapor=None):
    """Pazartesi 09:00 TSİ'den (06:00 UTC) sonraki ilk çalışmada haftada bir özet mesajı; o hafta gönderildiyse None."""
    an = datetime.datetime.fromtimestamp(zaman_sn, datetime.timezone.utc)
    yil, hafta, _ = an.isocalendar()
    anahtar = f"{yil}-H{hafta:02d}"
    if an.weekday() != 0 or an.hour < 6 or hafiza.get("HAFTALIK") == anahtar:
        return None
    hafiza["HAFTALIK"] = anahtar
    satir = ["📅 HAFTALIK ÖZET · Kâğıt izleme"]
    if rapor is not None and not rapor.get("gecerli"):
        satir.append("Günlük karar için doğrulanmış kapanışlar bekleniyor.")
    elif portfoy and any(portfoy["coinler"].values()):
        satir.append("Günlük trend · Son kapanış")
        satir += portfoy_satirlari(portfoy, kur)
    ud = (hafiza.get("UYDU") or {}).get("durum") or {}
    if ud:
        satir.append("Uydu deneyi · "
                     + " · ".join(f"{'🟢' if d['ici'] else '🟡'} {s[:-4]}" for s, d in ud.items()))
    k = karne_kayit or {}
    if rapor is not None:
        if rapor.get("gecerli") and rapor.get("karne"):
            z = rapor["karne"]
            bas = datetime.datetime.fromtimestamp(z["bas"], TSI).strftime("%d.%m.%Y")
            net = f"{z['net']:+.2f}".replace(".", ",")
            satir.append(f"Kâğıt portföy · {bas} tarihinden beri net %{net} (USDT) · {z['adet']} kapanan işlem.")
    elif k.get("bas") and k.get("son", 0) > k["bas"]:
        bas = datetime.datetime.fromtimestamp(k["bas"] / 1000, datetime.timezone.utc).strftime("%d.%m.%Y")

        def para(v):
            if k.get("kur_bas") and kur:
                return "₺" + f"{10000 * v * kur / k['kur_bas']:,.0f}".replace(",", ".")
            return f"%{(v - 1) * 100:+.2f}".replace(".", ",")
        satir.append(f"Canlı karne (başlangıç {bas}, 10.000 TL ile): trend portföyü {para(k['deger'])}, "
                     f"yalnız BTC trendi {para(k['btc'])}, BTC'yi tutmak {para(k['tut'])}; {k.get('islem', 0)} alım/satım.")
    hafta_once = zaman_sn - 7 * 86400
    son = [x for x in islem_gecmis if not x.get("eksik") and hafta_once <= x.get("bitis", 0) <= zaman_sn]
    if son or acik_islem:
        ort = sum(x["net"] for x in son) / len(son) if son else None
        satir.append(f"Saatlik kâğıt deneyi · Son 7 günde {len(son)} kapandı"
                     + (f", ortalama komisyon sonrası %{ort:+.2f}".replace(".", ",") + f", {sum(1 for x in son if x['net'] > 0)} kazançlı" if son else "")
                     + f"; {len(acik_islem)} açık.")
    satir.append(f"Panel: {PANEL}radar.html")
    return "\n".join(satir)


# Binance delist (borsadan çıkarma) duyuruları. Duyuru genelde çıkarmadan ~1 hafta önce yapılır ve fiyat çoğunlukla
# sert düşer: elinde o coin varsa erken haber almak önemli. Kaynak erişilemezse sessizce atlanır.
DELIST_URL = ("https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
              "?type=1&catalogId=161&pageNo=1&pageSize=20")
DELIST_SAKLA_GUN = 30


def delist_duyurulari(getir=None):
    """[(id, başlık, yayın zamanı ms)] — 'Delist' içeren son duyurular. getir: test için (url → json)."""
    from botlar.ortak import json_getir
    d = (getir or json_getir)(DELIST_URL)
    out = []
    for kat in (d.get("data") or {}).get("catalogs") or []:
        for a in kat.get("articles") or []:
            baslik = a.get("title") or ""
            if "delist" in baslik.lower():
                out.append((str(a.get("id") or a.get("code")), baslik, int(a.get("releaseDate") or 0)))
    return out


def delist_kontrol(hafiza, bilinen, zaman_sn, getir=None):
    """Yeni delist duyurularından izlenen / analiz edilen coinleri ilgilendirenler. bilinen: {taban: sembol}.
    hafiza["DELIST"] = {"gorulen": [id], "liste": [...]}; dönüş: yeni kayıtlar listesi."""
    import re
    kayit = hafiza.setdefault("DELIST", {"gorulen": [], "liste": []})
    try:
        duyurular = delist_duyurulari(getir)
    except Exception as e:
        print("Delist duyuruları alınamadı:", str(e)[:150], file=sys.stderr)
        duyurular = []
    yeni, gorulen = [], set(kayit["gorulen"])
    ilk = not kayit["gorulen"]  # ilk çalışmada eski duyuruları bildirim yağmuruna çevirme (yalnızca son 7 gün)
    for id_, baslik, t in duyurular:
        if id_ in gorulen:
            continue
        gorulen.add(id_)
        if ilk and t and zaman_sn * 1000 - t > 7 * 86_400_000:
            continue
        ilgili = sorted({bilinen[k] for k in re.findall(r"\b[A-Z0-9]{2,12}\b", baslik) if k in bilinen})
        for sembol in ilgili:
            yeni.append({"sembol": sembol, "baslik": baslik, "zaman": t // 1000 if t else zaman_sn, "id": id_})
    kayit["gorulen"] = sorted(gorulen)[-300:]
    sinir = zaman_sn - DELIST_SAKLA_GUN * 86400
    kayit["liste"] = [x for x in kayit["liste"] + yeni if x["zaman"] >= sinir]
    return yeni


# Vadeli (futures) kontrat duyurusu: araştırmada (ARASTIRMA.md, listeleme duyuruları) duyuru anında spotta işlem
# gören coin 38 olayın %84'ünde düştü. Yeni örnekle doğrulanamadı: yalnız bilgi notu, alım / satım sinyali değil.
VADELI_URL = ("https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
              "?type=1&catalogId=48&pageNo=1&pageSize=20")
VADELI_BULGU = {"olay": 38, "dusen": 84, "r24": -6.5, "r72": -9.0, "donem": "2020-2025"}


def vadeli_kontrol(hafiza, bilinen, zaman_sn, getir):
    """Yeni 'Futures Will Launch … Perpetual' duyurularından izlenen coinleri ilgilendirenler.
    hafiza["VADELI"] = {"gorulen": [id], "liste": [...]}; dönüş: yeni kayıtlar."""
    import re
    kayit = hafiza.setdefault("VADELI", {"gorulen": [], "liste": []})
    try:
        d = getir(VADELI_URL)
    except Exception as e:
        print("Vadeli duyuruları alınamadı:", str(e)[:150], file=sys.stderr)
        return []
    ilk, gorulen, yeni = not kayit["gorulen"], set(kayit["gorulen"]), []
    for kat in (d.get("data") or {}).get("catalogs") or []:
        for a in kat.get("articles") or []:
            id_, baslik, t = str(a.get("id") or a.get("code")), a.get("title") or "", int(a.get("releaseDate") or 0)
            if id_ in gorulen:
                continue
            gorulen.add(id_)
            if not (re.search(r"will (launch|list)", baslik, re.I) and re.search(r"perpetual", baslik, re.I)):
                continue
            if ilk and t and zaman_sn * 1000 - t > 86_400_000:  # ilk çalışmada yalnız son 24 saat
                continue
            adlar = set(re.findall(r"\b([A-Z0-9]{2,15})USDT\b", baslik)) | set(re.findall(r"\(([A-Z0-9]{2,15})\)", baslik))
            for k in sorted(adlar):
                if k in bilinen:
                    yeni.append({"sembol": bilinen[k], "baslik": baslik, "zaman": t // 1000 if t else zaman_sn, "id": id_})
    kayit["gorulen"] = sorted(gorulen)[-300:]
    sinir = zaman_sn - 14 * 86400
    kayit["liste"] = [x for x in kayit["liste"] + yeni if x["zaman"] >= sinir]
    return yeni


def vadeli_mesaji(x, fiyat, kur):
    b = VADELI_BULGU
    return (f"📉 VADELİ İŞLEM DUYURUSU: {x['sembol'][:-4]}\n  {x['baslik']}\n"
            + (f"  Şu anki fiyat: {tl(fiyat, kur)}\n" if fiyat else "")
            + f"  Bilgi (doğrulanmamış bulgu): {b['donem']} arasındaki {b['olay']} benzer duyurunun %{b['dusen']}'ünde coin "
            f"düştü; 24 saatte BTC'ye göre ortalama −%{str(-b['r24']).replace('.', ',')}, 72 saatte "
            f"−%{-b['r72']:g}. Vadeli işlem gelince açığa "
            "satış mümkün olur. Yeni örnekle doğrulanamadı (yeterli olay yok), bu yüzden sinyal değil not.\n"
            f"  {PANEL}radar.html")


KESIN_ACIK = False


def kesin_gerekce(x):
    """Kesin AL bildiriminde sinyalin dayanağı: ağırlıklı kuralda skoru oluşturan botlar, değilse görüş sayısı."""
    kt = x.get("katki")
    if not kt:
        return f"{len(x['destekleyen'])} bot yükseliş, {len(x['karsi'])} bot karşı."
    yon = {"U": "▲ uyarı", "u": "▲ görüş", "D": "▼ uyarı", "d": "▼ görüş"}
    satir = ", ".join(f"#{c['no']} {c.get('ad', '')} ({yon[c['kod']]}, {c['agirlik']:+.1f})" for c in kt[:5])
    not_ = ("\n  Bu botlar düşüş diyor ama geçmişte bu sinyallerden sonra fiyat çoğunlukla toparlandı (düşüşte al)."
            if any(c["kod"] in "Dd" and c["agirlik"] > 0 for c in kt) else "")
    return f"Skor {x['skor']:+.1f}: {satir}.{not_}"


def agirlikli_mi(kural, ad):
    """AL / Kesin AL geri testte öğrenilmiş skorla mı veriliyor?"""
    if ad == "al":
        return karne.agirlikli_mi(kural)
    return ((kural or {}).get(ad) or {}).get("secilen") == "agirlikli"


def kural_ozeti(kural, geritest, btc_rejim=None):
    """Panel için: hangi karar kuralı kullanılıyor ve neden."""
    if not kural:
        return {"al": "esit", "kesin": "esit", "geritest": None, "hedef_atr": kesin.HEDEF_ATR,
                "stop_atr": kesin.STOP_ATR, "btc_rejim": btc_rejim}
    return {"al": kural["al"]["secilen"], "al_esik": kural["al"].get("esik"),
            "kesin": kural["kesin"]["secilen"], "kesin_esik": kural["kesin"].get("esik"),
            "hedef_atr": kural["kesin"].get("hedef_atr", kesin.HEDEF_ATR),
            "stop_atr": kural["kesin"].get("stop_atr", kesin.STOP_ATR),
            "vade_saat": kural["kesin"].get("vade_saat", 72), "btc_min": kural["kesin"].get("btc_min"),
            "geritest": geritest.get("guncelleme"), "btc_rejim": btc_rejim}


def _calistir_bot(fonk, v, h):
    try:
        s = fonk(v, h)
        return s, ("UYARI" if s.uyari else "NORMAL"), s.mesaj, s.yon
    except VeriYok as e:
        return None, "VERI_YOK", str(e)[:200], None
    except Exception as e:
        traceback.print_exc()
        return None, "HATA", f"{type(e).__name__}: {e}"[:200], None


def calistir(semboller=None, genel=None, simdi=None, izlenen=("BTCUSDT", "ETHUSDT")):
    bas = time.time()
    canli_veri = genel is None
    genel = genel or Genel()
    simdi = simdi or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    zaman_sn = datetime.datetime.fromisoformat(simdi).timestamp()
    hafiza = oku(VERI / "hafiza.json", {}, bozuksa_hata=True)
    if not isinstance(hafiza, dict) or (not hafiza and (VERI / "ozet.json").exists()):
        raise RuntimeError("hafiza.json boş ya da bozuk ama önceki çalışmanın verisi var: sıfırdan başlanmadı")
    eski_ozet = oku(VERI / "ozet.json", {})
    if not isinstance(eski_ozet, dict):
        eski_ozet = {}
    if (VERI / "ozet.json").exists():
        radar.hafiza_kontrol(hafiza, eski_ozet)
    geritest = oku(VERI / "geritest.json", {})
    kural = geritest.get("kural") if isinstance(geritest, dict) else None
    # Eski puan diliminden yeni eşik üretme. Deney için yalnız güncel eğitim çıktısını kabul et.
    guncel = radar.guncel_mi(geritest, zaman_sn)
    if not radar.kural_gecerli(kural):
        kural = None
    if kural and not guncel:
        kural = {**kural, "islem": {**(kural.get("islem") or {}), "acik": False}, "bildirim": {}}
    if not isinstance(geritest, dict):
        geritest = {}
    onceki = hafiza.setdefault("ONCEKI", {})  # {etiket: {no: uyarının başladığı zaman}}
    kayitlar = hafiza.setdefault("KARNE", [])
    kesin_kayit = hafiza.setdefault("KESIN", [])
    botlar = tum_botlar()
    adlar = {no: ad for no, ad, _, _ in botlar}

    # 0) Coin evreni ve veri
    if semboller is None:
        semboller = evren(genel, float(os.environ.get("COIN_MIN_HACIM", 5_000_000)),
                          int(os.environ.get("COIN_EN_FAZLA", 100)), ("BTCUSDT",) + tuple(izlenen))
    if not semboller:
        raise VeriYok("Tarama evreni boş. Son geçerli veri korunuyor.")
    genel.semboller = list(semboller)
    on_yukle(genel, semboller)
    hisse = []
    for s in semboller:  # listede olmayan yeni hisse / fon tokenları: hafta sonu fiyatı neredeyse durur
        try:
            if s not in ("BTCUSDT",) + tuple(izlenen) and hisse_benzeri(genel.veri(s).mumlar("1h"), s):
                hisse.append(s)
        except VeriYok:
            pass
    if hisse:
        print("Hisse benzeri (hafta sonu durgun) tokenlar taranmadı:", ", ".join(hisse))
        semboller = [s for s in semboller if s not in hisse]
        genel.semboller = list(semboller)
    print(f"{len(semboller)} coin, veri {time.time() - bas:.0f} sn")

    # 1) Denetçi: sınav
    sinav_sonuc = denetci.sinav(botlar)

    # 2) Botlar (konsensüs #70 hariç)
    hedefler = [(GENEL_ETIKET, semboller[0], [b for b in botlar if b[0] in GENEL_BOTLAR])]
    hedefler += [(s, s, [b for b in botlar if b[0] not in GENEL_BOTLAR]) for s in semboller]
    ham, nesneler = {}, {}
    for etiket, sembol, liste in hedefler:
        v = genel.veri(sembol)
        ham[etiket], nesneler[etiket] = {}, {}
        for no, ad, _, fonk in liste:
            if no == KONSENSUS:
                continue
            nesne, durum, mesaj, yon = _calistir_bot(fonk, v, hafiza.setdefault(f"{etiket}:{no}", {}))
            ham[etiket][no] = (durum, mesaj, yon)
            if nesne:
                nesneler[etiket][no] = nesne

    # 3) Karneler: vadesi dolan kararları ve açık Kesin AL sinyallerini değerlendir
    fiyatlar = {}
    for s in semboller:
        try:
            f = genel.veri(s).fiyat()
            if radar.pozitif(f):
                fiyatlar[s] = f
        except VeriYok:
            pass
    if not fiyatlar:
        raise VeriYok("Hiçbir fiyat doğrulanamadı. Son geçerli veri korunuyor.")
    vade_fiyati = radar.vade_okuyucu(genel, zaman_sn)
    karne.degerlendir(kayitlar, fiyatlar, zaman_sn, vade_fiyati)
    kayitlar[:] = [k for k in kayitlar if zaman_sn - k["zaman"] < 30 * 86400]
    al_kurali = "N1-teyit-v1"
    karne_ist = karne.istatistik(kayitlar, al_kurali)
    kesin_biten = kesin.takip(kesin_kayit, genel, zaman_sn)
    # Canlı bot karnesi: 24 saat önceki bot görüşlerini güncel fiyatla değerlendir
    bk = hafiza.setdefault("BOTKARNE", {})
    bot_karne.degerlendir(bk, zaman_sn, fiyatlar, vade_fiyati)
    canli_ist = bot_karne.istatistik(bk)

    # 4) Denetçi
    durumlar = {e: {no: d[0] for no, d in x.items()} for e, x in ham.items()}
    rapor, arizali, denetci_notu = denetci.denetle(botlar, durumlar, nesneler, genel, sinav_sonuc, hafiza,
                                                   karne_ist, kesin.istatistik(kesin_kayit), geritest, canli_ist)

    # 5) Konsensüs, sohbet, karar, Kesin AL
    konsensus = next(b for b in botlar if b[0] == KONSENSUS)
    piyasa = nesneler.get(GENEL_ETIKET, {})
    piyasa_gecerli = {n: s for n, s in piyasa.items() if n not in arizali}
    sohbetler, kararlar, karar_degisti, kesin_liste, adaylar, yeni_kesin = {}, {}, [], [], [], []
    islem_durum, deney_puan = {}, {}
    for etiket, sembol, _ in hedefler:
        if etiket == GENEL_ETIKET:
            continue
        v = genel.veri(sembol)
        v.sonuclar = {n: s for n, s in nesneler[etiket].items() if n not in arizali}
        nesne, durum, mesaj, yon = _calistir_bot(konsensus[3], v, hafiza.setdefault(f"{etiket}:{KONSENSUS}", {}))
        ham[etiket][KONSENSUS] = (durum, mesaj, yon)
        if nesne:
            nesneler[etiket][KONSENSUS] = nesne
        sohbetler[etiket] = sohbet.sohbet(nesneler[etiket], piyasa, adlar, arizali,
                                          denetci_notu.get(etiket, ()), etiket, kural)
        gecerli = {n: s for n, s in nesneler[etiket].items() if n not in arizali}
        k = karne.karar(gecerli, kural, piyasa_gecerli)
        if guncel and kural and etiket in fiyatlar and kural.get("agirlik"):
            deney_puan[etiket] = round(karne.skor({**piyasa_gecerli, **gecerli}, kural["agirlik"]), 2)
        kararlar[etiket] = {"karar": k[0], "yukari": k[1], "asagi": k[2], "skor": k[3]}
        if karne.agirlikli_mi(kural):  # coin sayfasında "skor nereden geliyor?" için
            kt_taban, kt = karne.katkilar(gecerli, kural, piyasa_gecerli)
            kararlar[etiket].update(katki=[{**c, "ad": adlar.get(c["no"], "")} for c in kt], katki_taban=kt_taban)

    # Ham kararlar önce R1/N1 karşılaştırmasına girer. Sonra yayın ve uyarılar süzülür.
    egitim = geritest.get("guncelleme") if guncel else None
    gozlem = None
    if egitim:
        try:
            gozlem = net_izle.gozlem(genel, zaman_sn, kararlar, kural, egitim, net_izle.n2_yukle(VERI / "n2_model.json"))
        except (OSError, VeriYok, ValueError, TypeError, ArithmeticError, LookupError) as hata:
            print("N1 gözlemi atlandı:", type(hata).__name__)
    saat = int(zaman_sn // radar.SAAT)*radar.SAAT
    for etiket, karar in kararlar.items():
        v = genel.veri(etiket)
        gecerli = {n: s for n, s in nesneler[etiket].items() if n not in arizali}
        karar["ham"] = karar["karar"]
        ham_al = karar["karar"] == "AL"
        if ham_al and not (etiket in fiyatlar and net_izle.onay(gozlem, etiket, karne.rejim(gecerli), saat)):
            karar["karar"] = "BEKLE"
            ozet = sohbetler[etiket][-1]
            ozet["metin"] = ozet["metin"].split("Sonuç:")[0] + "N1 veya piyasa teyidi eksik → KARAR: BEKLE."
        k = (karar["karar"], karar["yukari"], karar["asagi"], karar["skor"])
        if etiket in fiyatlar:
            eski_k = karne.kaydet(kayitlar, etiket, k[0], fiyatlar[etiket], zaman_sn, simdi, al_kurali)
            if eski_k and eski_k != k[0] and etiket in izlenen:
                karar_degisti.append((etiket, eski_k, k[0]))
        islem_durum[etiket] = (k, fiyatlar.get(etiket))
        # Kesin AL kaldırıldı: geri testte gerçek işlem gibi ölçülünce normal AL'dan iyi çıkmadı (ayrı bir "kesin"
        # iddiası yanlış güven verirdi). Açık eski kayıtlar sonuçlanana kadar izlenir; yeni Kesin AL verilmez.
        sinyal, eksik = (kesin.degerlendir(v, gecerli, k, adlar, kural, piyasa_gecerli) if KESIN_ACIK
                         else (None, []))
        if sinyal:
            kesin_liste.append(sinyal)
            if kesin.kaydet(kesin_kayit, sinyal, zaman_sn, simdi):
                yeni_kesin.append(sinyal)
        elif k[0] == "AL":
            adaylar.append({"sembol": etiket, "yukari": k[1], "asagi": k[2], "skor": k[3],
                            "eksik": [e for e in eksik if e != "karar AL değil"]})
    if agirlikli_mi(kural, "kesin"):
        kesin_liste.sort(key=lambda x: -(x["skor"] or 0))
    else:
        kesin_liste.sort(key=lambda x: (-x["oran"], -x["yukari"]))
    if agirlikli_mi(kural, "al"):
        adaylar.sort(key=lambda x: -(x["skor"] or 0))
    else:
        adaylar.sort(key=lambda x: (-x["yukari"] / max(1, x["yukari"] + x["asagi"]), -x["yukari"]))
    karne_ist = karne.istatistik(kayitlar, al_kurali)

    # Canlı bot karnesi: 4 saatte bir tüm botların görüşünü (denetçinin susturdukları dahil) fiyatla birlikte kaydet
    if bot_karne.anlik_zamani(bk, zaman_sn):
        nolar = [no for no, *_ in botlar]
        kodlar, atrlar = {}, {}
        for etiket, sembol, _ in hedefler:
            if etiket == GENEL_ETIKET or etiket not in fiyatlar:
                continue
            kodlar[etiket] = "".join(bot_karne.kodla(nesneler[etiket].get(no) or piyasa.get(no)) for no in nolar)
            try:
                atrlar[etiket] = (atr_seri(genel.veri(sembol).mumlar("1d"))[-1] or 0) / fiyatlar[etiket]
            except (VeriYok, IndexError, ZeroDivisionError):
                pass
        bot_karne.anlik_ekle(bk, zaman_sn, nolar, kodlar, fiyatlar, atrlar)
        canli_ist["bekleyen"] = len(bk.get("anlik", []))
    btc_rejim = next((nesneler[e][karne.REJIM_BOTU].gorus for e in ("BTCUSDT", *nesneler)
                      if karne.REJIM_BOTU in nesneler.get(e, {})), None)

    # 6) Uyarı başlangıç zamanları ve bot bazında yeni uyarılar (yalnızca izlenen coinler bildirilir)
    yeni_uyarilar, basarili, toplam, coinler, piyasa_sonuc = [], 0, 0, [], {}
    yeni_onceki = {}
    for etiket, d in ham.items():
        sonuc = {}
        for no in sorted(d):
            durum, mesaj, yon = d[no]
            toplam += 1
            basarili += durum in ("UYARI", "NORMAL")
            baslangic = None
            if durum == "UYARI":
                baslangic = onceki.get(etiket, {}).get(str(no))
                if not baslangic:
                    baslangic = simdi
                    if no not in arizali and (etiket in izlenen or etiket == GENEL_ETIKET):
                        yeni_uyarilar.append({"zaman": simdi, "sembol": etiket, "no": no, "ad": adlar[no],
                                              "mesaj": mesaj, "yon": yon})
                yeni_onceki.setdefault(etiket, {})[str(no)] = baslangic
            n = nesneler[etiket].get(no)
            sonuc[str(no)] = {"durum": durum, "mesaj": mesaj, "yon": yon, "gorus": n.gorus if n else None,
                              "baslangic": baslangic, "susturuldu": no in arizali}
        if etiket == GENEL_ETIKET:
            piyasa_sonuc = sonuc
            continue
        try:
            t = genel.veri(etiket).ticker()
        except VeriYok:
            t = {}
        if not isinstance(t, dict):
            t = {}
        coinler.append({"s": etiket, "f": fiyatlar.get(etiket), "d": radar.sayi(t.get("priceChangePercent")),
                        "h": round(radar.sayi(t.get("quoteVolume"))),
                        "u": sum(1 for x in sonuc.values() if x["durum"] == "UYARI"),
                        "filtre": al_kurali, "ham": kararlar[etiket]["ham"], "k": kararlar[etiket]["karar"], "y": kararlar[etiket]["yukari"],
                        "a": kararlar[etiket]["asagi"], "sk": kararlar[etiket]["skor"]})
        mumlar = radar.fiyat_grafigi(genel.veri(etiket), zaman_sn)
        # Anlık panel karşılaştırması için yalnızca son 49 kapalı gün.
        gunler = mumlar.get("1d", [])
        if len(gunler) >= 49:
            coinler[-1]["trend_esik"] = sum(x[4] for x in gunler[-49:]) / 49
        yaz(VERI / "coin" / f"{etiket}.json", {"sembol": etiket, "mumlar": mumlar, "guncelleme": simdi, "karar": kararlar[etiket],
                                                "sonuclar": sonuc, "sohbet": sohbetler[etiket]})
    hafiza["ONCEKI"] = yeni_onceki
    # BTC trend sinyali (seyrek işlem stratejisi): son kapanmış günlük mum 50 günlük ortalamanın üstünde mi
    try:
        btc_trend = strateji.btc_trend_durumu(genel.veri("BTCUSDT").mumlar("1d"))
    except VeriYok:
        btc_trend = None
    if btc_trend:  # (eski alan; panel ve işlem filtresi kullanır — bildirim artık trend portföyünden gider)
        eski_bt = hafiza.get("BTC_TREND") or {}
        if "ici" in eski_bt and eski_bt["ici"] != btc_trend["ici"]:
            eski_bt["degisim"] = simdi
        hafiza["BTC_TREND"] = {"ici": btc_trend["ici"], "degisim": eski_bt.get("degisim")}
        btc_trend["degisim"] = eski_bt.get("degisim")
    # Trend portföyü (BTC + ETH, her biri kendi 50 günlük ortalamasına göre; strateji.PORTFOY): canlıda izlenen strateji
    portfoy_gunluk = {}
    for s in strateji.PORTFOY:
        try:
            portfoy_gunluk[s] = genel.veri(s).mumlar("1d")
        except VeriYok:
            pass
    try:
        net_izle.fiyatlar(genel, zaman_sn, coinler)
    except (OSError, VeriYok, ValueError, TypeError, ArithmeticError, LookupError) as hata:
        print("Fiyat tahmini atlandı:", type(hata).__name__)
    defter = hafiza.setdefault("RADAR2", {})
    radar_ozet = radar.gunluk(defter, portfoy_gunluk, zaman_sn)
    deney_esik = radar.deney_esigi(kural) if guncel else None
    radar_ozet["deney"] = radar.deney(defter, genel, zaman_sn, deney_puan, deney_esik, egitim, gozlem)
    # Deneyin puanları ve kararları donduruldu. Eski ölçümleri tamamlarken bu turu etkileme.
    if canli_veri:
        n_teyit = vade.eksikleri_tamamla(kayitlar, zaman_sn)
        if n_teyit:
            print(f"Vadesi geçmiş {n_teyit} fiyat doğrulandı.")
            karne_ist = karne.istatistik(kayitlar, al_kurali)
    radar_ozet["ham24"] = vade.ozet(kayitlar, zaman_sn)
    portfoy = strateji.trend_portfoy(portfoy_gunluk)
    trend_degisen = trend_gecisleri(hafiza, portfoy, radar_ozet, simdi)
    # Uydu listesi (BTC ve ETH dışındaki büyük coinler, trend payının %20'si; strateji.UYDU_*): liste 30 günde bir
    # yenilenir, her coinin trend durumu her saat kontrol edilir
    uydu = dict(hafiza.get("UYDU") or {})
    zaman_ms = int(zaman_sn * 1000)
    uydu_degisen, uydu_giren, uydu_cikan = {}, [], []
    onceki_uyeler = list(uydu.get("uyeler") or [])
    eski_uydu_durum = dict(uydu.get("durum") or {})
    try:
        if not uydu.get("uyeler") or zaman_ms - uydu.get("secim", 0) >= strateji.UYDU_SECIM_GUN * 86_400_000:
            g_u = {}
            for s in strateji.uydu_adaylari(genel.tum_tickerlar(), zaman_ms):
                try:
                    g_u[s] = genel.veri(s).mumlar("1d")
                except Exception:  # yeni ya da verisi alınamayan coin aday olmaz
                    continue
            yeni = strateji.uydu_sec(g_u)
            if yeni:
                eski_uye = uydu.get("uyeler") or []
                if eski_uye:
                    uydu_giren = [x for x in yeni if x not in eski_uye]
                    uydu_cikan = [x for x in eski_uye if x not in yeni]
                uydu["uyeler"], uydu["secim"] = yeni, zaman_ms
    except Exception as e:
        print("Uydu listesi seçilemedi:", str(e)[:150])
    uyeler = uydu.get("uyeler") or []
    uydu_gunluk, uydu_durum = {}, {}
    eski_karne = hafiza.get("UYDU_KARNE") or {}
    for s in set(uyeler) | set(uydu_cikan) | set(eski_karne.get("pay") or {}) | set(eski_karne.get("uyeler") or []):
        try:
            uydu_gunluk[s] = genel.veri(s).mumlar("1d")
        except Exception:
            continue
    for s in uyeler:
        d = strateji.btc_trend_durumu(uydu_gunluk[s]) if s in uydu_gunluk else None
        if not d:
            continue
        e = dict(eski_uydu_durum.get(s) or {})
        if "ici" in e and e["ici"] != d["ici"] and s not in uydu_giren:
            uydu_degisen[s] = d["ici"]
            e["degisim"] = simdi
        d["degisim"] = e.get("degisim")
        uydu_durum[s] = d
    uydu["durum"] = {x: {"ici": d["ici"], "degisim": d.get("degisim")} for x, d in uydu_durum.items()}
    hafiza["UYDU"] = uydu
    acik_islem = hafiza.setdefault("ISLEM", {})
    islem_gecmis = hafiza.setdefault("ISLEM_GECMIS", [])
    islem_acilan, islem_kapanan = islem.guncelle(acik_islem, islem_gecmis, islem_durum, genel, zaman_sn, simdi, kural,
                                                 btc_trend, eksikler=hafiza.setdefault("ISLEM_EKSIK", []))
    kesin_semboller = {x["sembol"] for x in kesin_liste}
    for c in coinler:
        c["ks"] = c["s"] in kesin_semboller

    # 7) Olay geçmişi ve bildirimler
    olaylar = []
    bilinen = {s[:-4]: s for s in set(fiyatlar) | set(acik_islem) | set(izlenen) if s.endswith("USDT")}
    yeni_delist = delist_kontrol(hafiza, bilinen, zaman_sn, genel.delist_json)
    bilinen_v = {**bilinen, **{s[:-4]: s for s in (hafiza.get("UYDU") or {}).get("uyeler") or []}}
    yeni_vadeli = (vadeli_kontrol(hafiza, bilinen_v, zaman_sn, genel.duyuru_json)
                   if hasattr(genel, "duyuru_json") else [])
    for x in yeni_vadeli:
        olaylar.append({"zaman": simdi, "tur": "vadeli", "sembol": x["sembol"],
                        "metin": f"Vadeli kontrat duyurusu (bilgi; geçmişte çoğunlukla düşüş): {x['baslik']}"})
    for x in yeni_delist:
        olaylar.append({"zaman": simdi, "tur": "delist", "sembol": x["sembol"], "metin": f"Delist duyurusu: {x['baslik']}"})
    for x in yeni_kesin:
        olaylar.append({"zaman": simdi, "tur": "kesin", "sembol": x["sembol"],
                        "metin": f"KESİN AL — giriş {x['giris']:g}, " + (
                            f"hedef {x['hedef']:g} (%{x['hedef_yuzde']:+}), " if x.get("hedef") else "hedef yok (izleyen stop), ")
                        + f"stop {x['stop']:g} (%{x['stop_yuzde']:+}), en fazla {x.get('vade_saat', 72)} saat"})
    for s, ici in trend_degisen.items():
        ad = s[:-4]
        olaylar.append({"zaman": simdi, "tur": "btc_trend", "sembol": s,
                        "metin": f"M1 · {ad} · " + ("Trend başladı" if ici else "Trend bitti")})
    for s, ici in uydu_degisen.items():
        olaylar.append({"zaman": simdi, "tur": "btc_trend", "sembol": s,
                        "metin": f"Uydu listesi — {s[:-4]}: " + ("Trend başladı (50 günlük ortalamanın üstüne çıktı)" if ici
                                                                 else "BEKLE (50 günlük ortalamanın altına indi)")})
    for s in uydu_giren:
        olaylar.append({"zaman": simdi, "tur": "btc_trend", "sembol": s, "metin": f"Uydu listesine girdi: {s[:-4]}"})
    for s in uydu_cikan:
        olaylar.append({"zaman": simdi, "tur": "btc_trend", "sembol": s, "metin": f"Uydu listesinden çıktı: {s[:-4]}"})
    islem_ad = {"STOP": "⛔ acil zarar-durdur", "SURE": "⌛ süre doldu", "AL_BITTI": "🔴 AL bitti",
                "HEDEF": "✅ hedefe ulaştı"}

    def satis_kurali(x):
        saat = f" — {tsi_saat(x['son_satis'])} (TR saati)" if x.get("son_satis") else ""
        if x.get("hedef"):
            return f"hedefe ulaşınca ya da en geç alıştan {x['vade_saat']} saat sonra{saat}"
        return (f"alıştan {x['vade_saat']} saat sonra{saat} (AL bitse de tutulur)" if x.get("cikis_kurali") == "sure"
                else f"AL bitince ya da en geç {x['vade_saat']} saat sonra{saat}")
    for x in islem_acilan:
        olaylar.append({"zaman": simdi, "tur": "islem_ac", "sembol": x["sembol"],
                        "metin": f"Kâğıt deney · giriş {x['giris']:g}, stop {x['stop']:.6g} (%{x['stop_yuzde']:+}), "
                                 f"vade {satis_kurali(x)}"})
    for x in islem_kapanan:
        olaylar.append({"zaman": simdi, "tur": "islem_kapa", "sembol": x["sembol"],
                        "metin": f"Kâğıt çıkış ({islem_ad[x['sonuc']]}): {x['giris']:g} → {x['cikis']:g}, "
                                 f"%{x['getiri']:+} (komisyon sonrası %{x['net']:+})"})
    sonuc_ad = {"HEDEF": "✅ hedefe ulaştı", "STOP": "❌ zarar-durdura düştü", "SURE": "⌛ süre doldu"}
    for k in kesin_biten:
        olaylar.append({"zaman": simdi, "tur": "kesin_sonuc", "sembol": k["sembol"],
                        "metin": f"Kesin AL {sonuc_ad[k['sonuc']]}: giriş {k['giris']:g} → çıkış {k['cikis']:g} "
                                 f"(%{k['getiri']:+})"})
    for e, a, b in karar_degisti:
        olaylar.append({"zaman": simdi, "tur": "karar", "sembol": e, "metin": f"Karar değişti: {a} → {b}"})
    for u in yeni_uyarilar:
        olaylar.append({"zaman": simdi, "tur": "uyari", "sembol": u["sembol"], "yon": u["yon"],
                        "metin": f"#{u['no']} {u['ad']}: {u['mesaj']}"})
    gecmis = (olaylar + eski_ozet.get("olaylar", []))[:400]
    eski_arizali = {int(n) for n, x in eski_ozet.get("denetim", {}).get("botlar", {}).items()
                    if x.get("durum") == denetci.ARIZALI}
    yeni_arizali = sorted(arizali - eski_arizali)

    try:
        usdt_try = genel.veri("USDTTRY").fiyat()  # paneli ve bildirimleri TL gösterebilmek için kur
    except Exception:
        usdt_try = None
    # BTC trend canlı karnesi: bugünden itibaren (geriye bakmadan) stratejiyi ve BTC tutmayı kağıt üstünde izler
    try:
        hafiza["BTC_KARNE"] = strateji.canli_karne(hafiza.get("BTC_KARNE"), genel.veri("BTCUSDT").mumlar("1d"),
                                                   usdt_try)
    except VeriYok:
        pass
    if len(portfoy_gunluk) == len(strateji.PORTFOY):
        hafiza["PORTFOY_KARNE"] = strateji.portfoy_karne(hafiza.get("PORTFOY_KARNE"), portfoy_gunluk, usdt_try)
    if uyeler and uydu_gunluk:
        if eski_karne and "uyeler" not in eski_karne:
            eski_karne["uyeler"] = onceki_uyeler
        hafiza["UYDU_KARNE"] = strateji.sepet_karne(eski_karne, uydu_gunluk, uyeler, 1 / strateji.UYDU_ADET,
                                                      secim_ms=uydu.get("secim"))
    bildirim = []  # [(tür, metin)]; tür tg_ayar.KATEGORI anahtarı
    for x in yeni_kesin:
        bildirim.append(("denetci", f"🟢 KESİN AL {x['sembol']}\n  AL (giriş): {tl(x['giris'], usdt_try)}\n"
                        + (f"  SAT (hedef): {tl(x['hedef'], usdt_try)} (%{x['hedef_yuzde']:+})\n" if x.get("hedef")
                           else "  SAT: hedef yok — zarar-durdur fiyat yükseldikçe yukarı taşınır (izleyen stop)\n")
                        + f"  Zarar-durdur: {tl(x['stop'], usdt_try)} (%{x['stop_yuzde']:+})\n"
                        f"  En fazla {x.get('vade_saat', 72)} saat tutulur\n"
                        f"  {kesin_gerekce(x)}"))
    if trend_degisen:
        bildirim.append(("btc", portfoy_mesaji(portfoy, trend_degisen, usdt_try, radar_ozet["zaman"])))
    if uydu_degisen or uydu_giren or uydu_cikan:
        bildirim.append(("uydu", uydu_mesaji(uydu_durum, uydu_degisen, uydu_giren, uydu_cikan, eski_uydu_durum, usdt_try)))
    oynaklik_al = lambda s: strateji.gunluk_oynaklik(genel.veri(s).mumlar("1d"), zaman_sn * 1000)  # noqa: E731
    strateji.sakin_izle((hafiza.get("SAKIN") or {}).get("kayit", []), fiyatlar, zaman_sn)
    # Aynı taramada işlem ve ayrı bildirim grupları için tek, önceden bilinen eşik.
    sakin_esik = strateji.sakin_esigi((hafiza.get("SAKIN") or {}).get("gecmis", []))
    sakin_kaydet(hafiza, [(x["sembol"], x.get("skor")) for x in islem_acilan], fiyatlar, zaman_sn,
                 oynaklik_al, sakin_esik)
    for x in islem_acilan:
        bildirim.append(("islem", f"🧪 {x['sembol']} · Kâğıt deney başladı.\n"
                         f"Giriş {tl(x['giris'], usdt_try)} · stop {tl(x['stop'], usdt_try)} · {x['vade_saat']} saat. "
                         "Kısa vadeli kural güven eşiğini geçmedi. Emir gönderilmez."))
    for x in islem_kapanan:
        bildirim.append(("islem", f"🧪 {x['sembol']} · Kâğıt deney kapandı · {islem_ad[x['sonuc']]}\n"
                         f"Çıkış {tl(x['cikis'], usdt_try)} · net %{x['net']:+}. Gerçek emir yok."))
    bildirim += [("islem", m) for m in sat_hatirlatmalari(acik_islem, zaman_sn, usdt_try)]
    for x in yeni_delist:
        bildirim.append(("delist", f"⚠️ DELİST: Binance {x['sembol']} coinini listeden çıkaracağını duyurdu.\n  {x['baslik']}\n"
                        "  Pariteyi ve işlem son tarihini resmi duyurudan doğrula."
                        + ("\n  Bu coinde açık kâğıt işlem var." if x["sembol"] in acik_islem else "")))
    for x in yeni_vadeli:
        bildirim.append(("vadeli", vadeli_mesaji(x, fiyatlar.get(x["sembol"]), usdt_try)))
    ia = islem.ayarlar(kural)
    bildirim_ayar = (kural or {}).get("bildirim") or {}
    al_bildirimi(hafiza, islem_durum, bildirim_ayar.get("esik"), fiyatlar, zaman_sn,
                            usdt_try, ia["acik"], {x["sembol"] for x in islem_acilan}, bildirim_ayar or None,
                            oynaklik_al, sakin_esik)
    # Güçlü puan geçmişi korunur. Telegram için tek kaynak panel AL geçişidir.
    onemli_n = len(bildirim)  # buraya kadarki mesajlar her seviyede gönderilir
    for k in kesin_biten:
        bildirim.append(("denetci", f"{sonuc_ad[k['sonuc']]} — {k['sembol']} {tl(k['giris'], usdt_try)} → "
                        f"{tl(k['cikis'], usdt_try)} (%{k['getiri']:+})"))
    simge = {"AL": "🟢", "SAT": "🔴", "BEKLE": "⏸️"}
    for e, a, b in karar_degisti:  # AL'a dönüş zayıf olabilir: AL için yalnızca GÜÇLÜ AL bildirimi gider
        if b != "AL":
            bildirim.append(("karar", f"{simge[b]} {e} KARAR: {a} → {b} (fiyat {tl(fiyatlar[e], usdt_try)})"))
    ok = {"yukari": "🟢", "asagi": "🔴"}
    bildirim += [("uyari", f"{ok.get(u['yon'], '🟡')} {u['sembol']} #{u['no']} {u['ad']}: {u['mesaj']}")
                 for u in yeni_uyarilar]
    for no in yeni_arizali:
        bildirim.append(("denetci", f"🛑 Denetçi: #{no} {adlar[no]} ARIZALI — "
                                    f"{'; '.join(rapor['botlar'][str(no)]['notlar'][-2:])}"))
    if os.environ.get("TELEGRAM_SEVIYE", "hepsi").strip().lower() == "az":
        bildirim = bildirim[:onemli_n]  # az: BTC trend, işlem aç / kapa, delist ve haftalık özet
    haftalik = haftalik_ozet(hafiza, zaman_sn, portfoy, None, islem_gecmis, acik_islem, usdt_try, radar_ozet)
    if haftalik:
        bildirim.append(("haftalik", haftalik))
    # Kullanıcının Telegram'dan / panelden kapattığı türler gönderilmez (tg_ayar.py)
    tg_acik = tg_ayar.uzak_ayar() if os.environ.get("TELEGRAM_TOKEN") else tg_ayar.varsayilan()
    atlanan = sorted({k for k, _ in bildirim if not tg_acik.get(k, True)})
    if atlanan:
        print("Telegram'da kapalı türler gönderilmedi:", ", ".join(atlanan))
    panel_al_gonder(hafiza, coinler, zaman_sn, tg_acik.get("guclu", True))
    telegram([m for k, m in bildirim if tg_acik.get(k, True)])

    # 8) Yaz
    gecerli_coinler = {c["s"] for c in coinler}
    if (VERI / "coin").exists():
        for eski in (VERI / "coin").glob("*.json"):
            if eski.stem not in gecerli_coinler:
                eski.unlink()  # artık analiz edilmeyen coinin eski detayı kalmasın
    # Panelin saniyede bir yokladığı küçük dosya: yeni analiz yayınlandı mı? (ozet.json büyük, her saniye indirilmez)
    yaz(VERI / "grafik.json", {"guncelleme": simdi, "coin": grafik_isaretleri(hafiza)})
    yaz(VERI / "surum.json", {"guncelleme": simdi})
    yaz(VERI / "ozet.json", {
        "guncelleme": simdi, "radar": radar_ozet,
        "sure_sn": round(time.time() - bas),
        "izlenen": list(izlenen),
        "usdt_try": usdt_try,
        "botlar": [{"no": no, "ad": ad, "aciklama": ac, "genel": no in GENEL_BOTLAR} for no, ad, ac, _ in botlar],
        "coinler": coinler,
        "kesin_al": kesin_liste,
        "btc_trend": btc_trend,
        "btc_karne": hafiza.get("BTC_KARNE"),
        "trend_portfoy": {**portfoy, "karne": hafiza.get("PORTFOY_KARNE")},
        "uydu": {"uyeler": uyeler, "secim": uydu.get("secim"), "durum": uydu_durum, "karne": hafiza.get("UYDU_KARNE"),
                 "adet": strateji.UYDU_ADET, "pay": strateji.UYDU_PAY},
        "delist": sorted((hafiza.get("DELIST") or {}).get("liste", []), key=lambda x: -x["zaman"]),
        "sakin": {"karne": strateji.sakin_karne((hafiza.get("SAKIN") or {}).get("kayit", [])),
                  "esik": round(sakin_esik, 5),
                  "son": list(reversed((hafiza.get("SAKIN") or {}).get("kayit", [])[-30:]))},
        "vadeli": {"liste": sorted((hafiza.get("VADELI") or {}).get("liste", []), key=lambda x: -x["zaman"]),
                   "bulgu": VADELI_BULGU},
        "islemler": {"acik": sorted(acik_islem.values(), key=lambda x: -x["zaman"]),
                     "son": list(reversed(islem_gecmis[-40:])), "ist": islem.istatistik(islem_gecmis),
                     "ayar": islem.ayarlar(kural), "risk": islem.RISK, "bildirim": (kural or {}).get("bildirim")},
        "kesin_adaylar": adaylar[:8],
        "kesin_kriterler": kesin.kriterler(kural),
        "kural": kural_ozeti(kural, geritest, btc_rejim),
        "piyasa": piyasa_sonuc,
        "karne": karne_ist,
        "kesin_karne": kesin.istatistik(kesin_kayit),
        "bot_karne": canli_ist,
        "denetim": rapor,
        "olaylar": gecmis,
    })
    # Boş bot hafızaları ("COIN:no": {}) saklanmaz; bir sonraki çalışmada gerekirse yine boş açılır.
    # Eskiden evrenden çıkan her coin için 81 boş kayıt sonsuza dek birikiyordu.
    for k in [k for k, v in hafiza.items() if ":" in k and v == {}]:
        del hafiza[k]
    yaz(VERI / "hafiza.json", hafiza)

    sayim = {x: sum(1 for c in coinler if c["k"] == x) for x in ("AL", "SAT", "BEKLE")}
    print(f"{simdi}: {len(coinler)} coin, {basarili}/{toplam} bot çalıştı, {time.time() - bas:.0f} sn")
    print("Kararlar:", ", ".join(f"{x} {n}" for x, n in sayim.items()))
    print("KESİN AL:", ", ".join(f"{x['sembol']} {x['giris']:g}→{x['hedef'] or 'izleyen stop'}" for x in kesin_liste) or "yok")
    print("Denetçi:", rapor["ozet"])
    t = karne_ist["toplam"]
    print(f"Karne: {t['adet']} değerlendirilmiş AL/SAT, isabet {t['isabet'] if t['isabet'] is not None else '-'}%, "
          f"{karne_ist['bekleyen']} sinyal 24 saati bekliyor")
    for o in olaylar:
        print(f"  {o['tur']:<11} {o['sembol']}: {o['metin']}")
    return basarili, toplam


if __name__ == "__main__":
    izlenen = tuple(s.strip().upper() for s in os.environ.get("COIN_SEMBOLLER", "BTCUSDT,ETHUSDT").split(",")
                    if s.strip())
    basarili, toplam = calistir(izlenen=izlenen)
    if basarili == 0:
        sys.exit("Hiçbir bot veri alamadı — ağ veya veri kaynağı sorunu")
