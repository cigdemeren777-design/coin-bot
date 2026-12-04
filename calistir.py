#!/usr/bin/env python3
"""Tüm coinleri botlar ve denetçiyle analiz eder, botları sohbet ettirir, AL/BEKLE ve KESİN AL listesi çıkarır,
sonuçları veri/ klasörüne yazar, önemli olayları (isteğe bağlı) Telegram'a gönderir.
Karar kuralı ve bot ağırlıkları geri testten (geritest.py → veri/geritest.json) gelir; yoksa eşit kural kullanılır.

Yalnızca izleme: API anahtarı yok, emir yok, gerçek para yok.
Ayarlar (ortam değişkenleri):
  COIN_SEMBOLLER    Telegram'da bot bazında takip edilen coinler (varsayılan BTCUSDT,ETHUSDT)
  COIN_MIN_HACIM    analize girmek için en az 24s hacim, $ (varsayılan 5000000, geri testle aynı)
  COIN_EN_FAZLA     en fazla kaç coin analiz edilir (varsayılan 60, geri testle aynı kapsam)
  TELEGRAM_TOKEN    (isteğe bağlı) Telegram bot anahtarı
  TELEGRAM_CHAT_ID  (isteğe bağlı) mesajın gideceği sohbet
Çıktı (veri/ klasörü, GitHub Actions bunu 'veri' dalına yayınlar):
  ozet.json           panelin ana verisi: tüm coinlerin kararı, KESİN AL listesi, karneler, denetim
  coin/<SEMBOL>.json  coin detayı: tüm botların sonucu ve botların sohbeti
  hafiza.json         çalışmalar arası durum (karne kayıtları, canlı bot karnesi, bot hafızaları)
"""
from dataclasses import asdict as geritest_maliyet
import datetime
import json
import os
import pathlib
import sys
import time
import traceback
import urllib.parse
import urllib.request

from botlar import tum_botlar, GENEL_BOTLAR, denetci, sohbet, karne, kesin, bot_karne, icra
from botlar.ortak import Genel, VeriYok, evren, on_yukle, atr_seri
from geritest import GeriGenel, karar_gorusleri

KOK = pathlib.Path(__file__).resolve().parent
VERI = KOK / "veri"
GENEL_ETIKET = "PIYASA"
KONSENSUS = 70


def oku(yol, varsayilan):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return varsayilan


def yaz(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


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
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", veri, timeout=20)
        except Exception as e:
            print("Telegram gönderilemedi:", e, file=sys.stderr)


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
    genel = genel or Genel()
    simdi = simdi or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    zaman_sn = datetime.datetime.fromisoformat(simdi).timestamp()
    hafiza = oku(VERI / "hafiza.json", {})
    geritest = oku(VERI / "geritest.json", {})
    kural = geritest.get("kural") or {}
    if kural.get("model_surumu") != karne.MODEL_SURUMU:
        kural = {"model_surumu": karne.MODEL_SURUMU, "al": {"secilen": "esit"},
                 "kesin": {"secilen": "yok"}}
    elif not geritest.get("bagimsiz", {}).get("kesin_kabul"):
        kural = {**kural, "kesin": {**kural["kesin"], "secilen": "yok"}}
    kimlik = karne.kimlik(kural)
    kk = kural["kesin"]
    model = {**kimlik, "hedef_atr": kk.get("hedef_atr", kesin.HEDEF_ATR),
             "stop_atr": kk.get("stop_atr", kesin.STOP_ATR), "maliyet": kural.get("maliyet", {})}
    maliyet = icra.Kosullar(**kural.get("maliyet", {}))
    karar_sn = int(zaman_sn // 3600) * 3600
    onceki = hafiza.setdefault("ONCEKI", {})  # {etiket: {no: uyarının başladığı zaman}}
    kayitlar = hafiza.setdefault("KARNE", [])
    kesin_kayit = hafiza.setdefault("KESIN", [])
    botlar = tum_botlar()
    adlar = {no: ad for no, ad, _, _ in botlar}

    # 0) Coin evreni ve veri
    if semboller is None:
        semboller = evren(genel, float(os.environ.get("COIN_MIN_HACIM", 5_000_000)),
                          int(os.environ.get("COIN_EN_FAZLA", 60)), ("BTCUSDT",) + tuple(izlenen))
    genel.semboller = list(semboller)
    on_yukle(genel, semboller)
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

    saatlik = {}
    for s in semboller:
        try:
            v = genel.veri(s)
            saatlik[s] = {a: v.mumlar(a) for a in ("1h", "1d")}
        except VeriYok:
            continue
    karar_verisi = GeriGenel(saatlik, [])
    karar_verisi.an(karar_sn * 1000)

    # 3) Karneler: vadesi dolan kararları ve açık Kesin AL sinyallerini değerlendir
    fiyatlar = {}
    for s in semboller:
        try:
            fiyatlar[s] = genel.veri(s).fiyat()
        except VeriYok:
            pass
    karne.degerlendir(kayitlar, fiyatlar, zaman_sn, genel)
    kayitlar[:] = [k for k in kayitlar if zaman_sn - k["zaman"] < 30 * 86400]
    al_kurali = ((kural or {}).get("al") or {}).get("secilen", "esit")
    karne_ist = karne.istatistik(kayitlar, al_kurali, model)
    kesin_biten = kesin.takip(kesin_kayit, genel, zaman_sn)
    portfoy = hafiza.setdefault("KESIN_PORTFOY", {"net_kar": 0})
    portfoy["net_kar"] += sum(k["tutar"] * k["net_getiri"] / 100
                             for k in kesin_biten if "net_getiri" in k)
    aciklar = [k for k in kesin_kayit if k["sonuc"] is None]
    nakit = maliyet.sermaye + portfoy["net_kar"] - sum(k.get("tutar", maliyet.tutar) for k in aciklar)
    # Canlı bot karnesi: 24 saat önceki bot görüşlerini güncel fiyatla değerlendir
    bk = hafiza.setdefault("BOTKARNE", {})
    bot_karne.degerlendir(bk, karar_sn, fiyatlar, genel)
    canli_ist = bot_karne.istatistik(bk)

    # 4) Denetçi
    durumlar = {e: {no: d[0] for no, d in x.items()} for e, x in ham.items()}
    rapor, arizali, denetci_notu = denetci.denetle(botlar, durumlar, nesneler, genel, sinav_sonuc, hafiza,
                                                   karne_ist, kesin.istatistik(kesin_kayit, model), geritest, canli_ist)

    # 5) Konsensüs, sohbet, karar, Kesin AL
    konsensus = next(b for b in botlar if b[0] == KONSENSUS)
    piyasa = nesneler.get(GENEL_ETIKET, {})
    piyasa_gecerli = {n: s for n, s in piyasa.items() if n not in arizali}
    sohbetler, kararlar, karar_degisti, kesin_liste, adaylar, yeni_kesin = {}, {}, [], [], [], []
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
        saat_v = karar_verisi.veri(sembol)
        try:
            son_mum = saat_v.mumlar("1h")[-1]
            if son_mum.t + icra.SAAT != karar_sn * 1000:
                raise VeriYok("son saatlik mum eksik")
            karar_fiyat = son_mum.c
        except VeriYok:
            karar_fiyat = None
        gecerli = karar_gorusleri(saat_v, botlar) if karar_fiyat else {}
        k = karne.karar(gecerli, kural)
        if not karar_fiyat:
            k = ("BEKLE", 0, 0, None)
        kararlar[etiket] = {"karar": k[0], "yukari": k[1], "asagi": k[2], "skor": k[3]}
        if karar_fiyat:
            eski_k = karne.kaydet(kayitlar, etiket, k[0], karar_fiyat, karar_sn, simdi, al_kurali, model)
            if eski_k and eski_k != k[0] and etiket in izlenen and etiket in fiyatlar:
                karar_degisti.append((etiket, eski_k, k[0]))
        sinyal, eksik = kesin.degerlendir(saat_v, gecerli, k, adlar, kural)
        if sinyal:
            sinyal.update(model)
            adaylar.append({"sembol": etiket, "sinyal": sinyal})
        elif k[0] == "AL":
            adaylar.append({"sembol": etiket, "yukari": k[1], "asagi": k[2], "skor": k[3],
                            "eksik": [e for e in eksik if e != "karar AL değil"]})
    for aday in sorted((x for x in adaylar if "sinyal" in x), key=lambda x: x["sembol"]):
        s = aday["sinyal"]
        if not maliyet.yer_var(nakit, len(aciklar)):
            continue
        s.update(tutar=maliyet.tutar, maliyet=geritest_maliyet(maliyet))
        if kesin.kaydet(kesin_kayit, s, karar_sn, simdi):
            aciklar.append(kesin_kayit[-1])
            nakit -= maliyet.tutar
            yeni_kesin.append(s)
    kesin_liste = [x["kart"] for x in aciklar if "kart" in x]
    adaylar = [x for x in adaylar if "sinyal" not in x]
    if agirlikli_mi(kural, "kesin"):
        kesin_liste.sort(key=lambda x: -(x["skor"] or 0))
    else:
        kesin_liste.sort(key=lambda x: (-x["oran"], -x["yukari"]))
    if agirlikli_mi(kural, "al"):
        adaylar.sort(key=lambda x: -(x["skor"] or 0))
    else:
        adaylar.sort(key=lambda x: (-x["yukari"] / max(1, x["yukari"] + x["asagi"]), -x["yukari"]))
    karne_ist = karne.istatistik(kayitlar, al_kurali, model)

    # Canlı bot karnesi: 4 saatte bir tüm botların görüşünü (denetçinin susturdukları dahil) fiyatla birlikte kaydet
    if bot_karne.anlik_zamani(bk, karar_sn):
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
        kapanislar = {s: d["1h"][-1].c for s, d in saatlik.items()
                      if d["1h"] and d["1h"][-1].t + icra.SAAT == karar_sn * 1000}
        bot_karne.anlik_ekle(bk, karar_sn, nolar, kodlar, kapanislar, atrlar)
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
        coinler.append({"s": etiket, "f": fiyatlar.get(etiket), "d": float(t.get("priceChangePercent", 0) or 0),
                        "h": round(float(t.get("quoteVolume", 0) or 0)),
                        "u": sum(1 for x in sonuc.values() if x["durum"] == "UYARI"),
                        "k": kararlar[etiket]["karar"], "y": kararlar[etiket]["yukari"],
                        "a": kararlar[etiket]["asagi"], "sk": kararlar[etiket]["skor"]})
        yaz(VERI / "coin" / f"{etiket}.json", {"sembol": etiket, "guncelleme": simdi, "karar": kararlar[etiket],
                                                "sonuclar": sonuc, "sohbet": sohbetler[etiket]})
    hafiza["ONCEKI"] = yeni_onceki
    kesin_semboller = {x["sembol"] for x in kesin_liste}
    for c in coinler:
        c["ks"] = c["s"] in kesin_semboller

    # 7) Olay geçmişi ve bildirimler
    olaylar = []
    for x in yeni_kesin:
        olaylar.append({"zaman": simdi, "tur": "kesin", "sembol": x["sembol"],
                        "metin": f"KESİN AL — giriş {x['giris']:g}, hedef {x['hedef']:g} (%{x['hedef_yuzde']:+}), "
                                 f"stop {x['stop']:g} (%{x['stop_yuzde']:+})"})
    sonuc_ad = {"VERI_YOK": "vade içinde doğrulanamadı", "HEDEF": "✅ hedefe ulaştı", "STOP": "❌ zarar-durdura düştü", "SURE": "⌛ süre doldu"}
    for k in kesin_biten:
        if k["sonuc"] == "VERI_YOK":
            olaylar.append({"zaman": simdi, "tur": "kesin_sonuc", "sembol": k["sembol"], "metin": sonuc_ad[k["sonuc"]]})
            continue
        olaylar.append({"zaman": simdi, "tur": "kesin_sonuc", "sembol": k["sembol"],
                        "metin": f"Kesin AL {sonuc_ad[k['sonuc']]}: giriş {k['giris']:g} → çıkış {k['cikis']:g} "
                                 f"(%{k['getiri']:+})"})
    for e, a, b in karar_degisti:
        olaylar.append({"zaman": simdi, "tur": "karar", "sembol": e, "metin": f"Karar değişti: {a} → {b}"})
    for u in yeni_uyarilar:
        olaylar.append({"zaman": simdi, "tur": "uyari", "sembol": u["sembol"], "yon": u["yon"],
                        "metin": f"#{u['no']} {u['ad']}: {u['mesaj']}"})
    eski_ozet = oku(VERI / "ozet.json", {})
    gecmis = (olaylar + eski_ozet.get("olaylar", []))[:400]
    eski_arizali = {int(n) for n, x in eski_ozet.get("denetim", {}).get("botlar", {}).items()
                    if x.get("durum") == denetci.ARIZALI}
    yeni_arizali = sorted(arizali - eski_arizali)

    try:
        usdt_try = genel.veri("USDTTRY").fiyat()  # paneli ve bildirimleri TL gösterebilmek için kur
    except Exception:
        usdt_try = None
    bildirim = []
    for x in yeni_kesin:
        bildirim.append(f"🟢 KESİN AL {x['sembol']}\n  AL (giriş): {tl(x['giris'], usdt_try)}\n"
                        f"  SAT (hedef): {tl(x['hedef'], usdt_try)} (%{x['hedef_yuzde']:+})\n"
                        f"  Zarar-durdur: {tl(x['stop'], usdt_try)} (%{x['stop_yuzde']:+})\n"
                        f"  {kesin_gerekce(x)}")
    for k in kesin_biten:
        if k["sonuc"] == "VERI_YOK":
            continue
        bildirim.append(f"{sonuc_ad[k['sonuc']]} — {k['sembol']} {tl(k['giris'], usdt_try)} → "
                        f"{tl(k['cikis'], usdt_try)} (%{k['getiri']:+})")
    simge = {"AL": "🟢", "SAT": "🔴", "BEKLE": "⏸️"}
    for e, a, b in karar_degisti:
        bildirim.append(f"{simge[b]} {e} KARAR: {a} → {b} (fiyat {tl(fiyatlar[e], usdt_try)})")
    ok = {"yukari": "🟢", "asagi": "🔴"}
    bildirim += [f"{ok.get(u['yon'], '🟡')} {u['sembol']} #{u['no']} {u['ad']}: {u['mesaj']}" for u in yeni_uyarilar]
    for no in yeni_arizali:
        bildirim.append(f"🛑 Denetçi: #{no} {adlar[no]} ARIZALI — {'; '.join(rapor['botlar'][str(no)]['notlar'][-2:])}")
    telegram(bildirim)

    # 8) Yaz
    gecerli_coinler = {c["s"] for c in coinler}
    if (VERI / "coin").exists():
        for eski in (VERI / "coin").glob("*.json"):
            if eski.stem not in gecerli_coinler:
                eski.unlink()  # artık analiz edilmeyen coinin eski detayı kalmasın
    yaz(VERI / "ozet.json", {
        "guncelleme": simdi,
        "sure_sn": round(time.time() - bas),
        "izlenen": list(izlenen),
        "usdt_try": usdt_try,
        "botlar": [{"no": no, "ad": ad, "aciklama": ac, "genel": no in GENEL_BOTLAR} for no, ad, ac, _ in botlar],
        "coinler": coinler,
        "kesin_al": kesin_liste,
        "kesin_adaylar": adaylar[:8],
        "kesin_kriterler": kesin.kriterler(kural),
        "kural": kural_ozeti(kural, geritest, btc_rejim),
        "piyasa": piyasa_sonuc,
        "karne": karne_ist,
        "kesin_karne": kesin.istatistik(kesin_kayit, model),
        "karne_gruplari": karne.grupla(kayitlar, karne.istatistik),
        "kesin_karne_gruplari": karne.grupla(kesin_kayit, kesin.istatistik),
        "bot_karne": canli_ist,
        "denetim": rapor,
        "olaylar": gecmis,
    })
    yaz(VERI / "hafiza.json", hafiza)

    sayim = {x: sum(1 for c in coinler if c["k"] == x) for x in ("AL", "SAT", "BEKLE")}
    print(f"{simdi}: {len(coinler)} coin, {basarili}/{toplam} bot çalıştı, {time.time() - bas:.0f} sn")
    print("Kararlar:", ", ".join(f"{x} {n}" for x, n in sayim.items()))
    print("KESİN AL:", ", ".join(f"{x['sembol']} {x['giris']:g}→{x['hedef']:g}" for x in kesin_liste) or "yok")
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
