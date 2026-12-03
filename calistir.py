#!/usr/bin/env python3
"""70 izleme botunu ve denetçiyi çalıştırır, botları sohbet ettirir, sonuçları panele yazar,
yeni uyarıları (isteğe bağlı) Telegram'a gönderir.

Yalnızca izleme: API anahtarı yok, emir yok, gerçek para yok.
Ayarlar (ortam değişkenleri):
  COIN_SEMBOLLER    izlenecek coinler, ör. "BTCUSDT,ETHUSDT,SOLUSDT" (varsayılan BTCUSDT,ETHUSDT)
  TELEGRAM_TOKEN    (isteğe bağlı) Telegram bot anahtarı
  TELEGRAM_CHAT_ID  (isteğe bağlı) mesajın gideceği sohbet
"""
import datetime
import json
import os
import pathlib
import sys
import traceback
import urllib.parse
import urllib.request

from botlar import tum_botlar, GENEL_BOTLAR, denetci, sohbet, karne
from botlar.ortak import Genel, VeriYok

KOK = pathlib.Path(__file__).resolve().parent
CIKTI = KOK / "panel" / "uyarilar.json"
HAFIZA = KOK / "panel" / "uyari_hafiza.json"
GENEL_ETIKET = "PIYASA"
KONSENSUS = 70


def oku(yol, varsayilan):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return varsayilan


def telegram(mesajlar):
    token, sohbet = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and sohbet and mesajlar):
        return
    metin = "🔔 Coin botları — yeni uyarılar\n\n" + "\n".join(mesajlar)
    for i in range(0, len(metin), 3900):  # Telegram mesaj sınırı 4096
        veri = urllib.parse.urlencode({"chat_id": sohbet, "text": metin[i:i + 3900]}).encode()
        try:
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", veri, timeout=20)
        except Exception as e:
            print("Telegram gönderilemedi:", e, file=sys.stderr)


def _calistir_bot(fonk, v, h):
    try:
        s = fonk(v, h)
        return s, ("UYARI" if s.uyari else "NORMAL"), s.mesaj, s.yon
    except VeriYok as e:
        return None, "VERI_YOK", str(e)[:200], None
    except Exception as e:
        traceback.print_exc()
        return None, "HATA", f"{type(e).__name__}: {e}"[:200], None


def calistir(semboller, genel=None, simdi=None):
    genel = genel or Genel()
    simdi = simdi or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    eski = oku(CIKTI, {})
    eski_sonuc = eski.get("sonuclar", {})
    hafiza = oku(HAFIZA, {})
    botlar = tum_botlar()
    adlar = {no: ad for no, ad, _, _ in botlar}
    zaman_sn = datetime.datetime.fromisoformat(simdi).timestamp()
    kayitlar = hafiza.setdefault("KARNE", [])

    # 1) Denetçi: sınav (canlı veriden bağımsız)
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

    # 3) Karne: vadesi dolan eski AL/SAT/BEKLE kararlarını güncel fiyatla değerlendir
    fiyatlar = {}
    for s in semboller:
        try:
            fiyatlar[s] = genel.veri(s).fiyat()
        except VeriYok:
            pass
    karne.degerlendir(kayitlar, fiyatlar, zaman_sn)
    karne_ist = karne.istatistik(kayitlar)

    # 4) Denetçi: sağlık, bağımsız doğrulama, mantık, gürültü, sinyal isabeti
    durumlar = {e: {no: d[0] for no, d in x.items()} for e, x in ham.items()}
    rapor, arizali, denetci_notu = denetci.denetle(botlar, durumlar, nesneler, genel, sinav_sonuc, hafiza, karne_ist)

    # 5) Konsensüs botu yalnızca güvenilir botları dinler
    konsensus = next(b for b in botlar if b[0] == KONSENSUS)
    for etiket, sembol, liste in hedefler:
        if etiket == GENEL_ETIKET:
            continue
        v = genel.veri(sembol)
        v.sonuclar = {n: s for n, s in nesneler[etiket].items() if n not in arizali}
        nesne, durum, mesaj, yon = _calistir_bot(konsensus[3], v, hafiza.setdefault(f"{etiket}:{KONSENSUS}", {}))
        ham[etiket][KONSENSUS] = (durum, mesaj, yon)
        if nesne:
            nesneler[etiket][KONSENSUS] = nesne

    # 6) Sohbet ve AL/SAT/BEKLE kararı
    sohbetler, kararlar, karar_degisti = {}, {}, []
    for etiket in ham:
        if etiket == GENEL_ETIKET:
            continue
        sohbetler[etiket] = sohbet.sohbet(nesneler[etiket], nesneler.get(GENEL_ETIKET, {}), adlar,
                                          arizali, denetci_notu.get(etiket, ()), etiket)
        gecerli = {n: s for n, s in nesneler[etiket].items() if n not in arizali}
        k, py, pa = karne.karar(gecerli)
        kararlar[etiket] = {"karar": k, "yukari": py, "asagi": pa, "fiyat": fiyatlar.get(etiket)}
        if etiket in fiyatlar:
            onceki = karne.kaydet(kayitlar, etiket, k, fiyatlar[etiket], zaman_sn, simdi)
            if onceki and onceki != k:
                karar_degisti.append((etiket, onceki, k))
    karne_ist = karne.istatistik(kayitlar)

    # 7) Sonuçları yaz, yeni uyarıları bul
    sonuclar, yeni_uyarilar, basarili, toplam = {}, [], 0, 0
    for etiket, d in ham.items():
        sonuclar[etiket] = {}
        for no in sorted(d):
            durum, mesaj, yon = d[no]
            toplam += 1
            basarili += durum in ("UYARI", "NORMAL")
            onceki = eski_sonuc.get(etiket, {}).get(str(no), {})
            baslangic = onceki.get("baslangic") if onceki.get("durum") == "UYARI" and durum == "UYARI" else None
            if durum == "UYARI" and not baslangic:
                baslangic = simdi
                if no not in arizali:
                    yeni_uyarilar.append({"zaman": simdi, "sembol": etiket, "no": no, "ad": adlar[no],
                                          "mesaj": mesaj, "yon": yon})
            sonuclar[etiket][str(no)] = {"durum": durum, "mesaj": mesaj, "yon": yon, "baslangic": baslangic,
                                         "susturuldu": no in arizali}

    eski_arizali = {int(n) for n, x in eski.get("denetim", {}).get("botlar", {}).items() if x.get("durum") == denetci.ARIZALI}
    yeni_arizali = sorted(arizali - eski_arizali)

    gecmis = (yeni_uyarilar[::-1] + eski.get("gecmis", []))[:300]
    cikti = {
        "guncelleme": simdi,
        "semboller": [GENEL_ETIKET] + list(semboller),
        "botlar": [{"no": no, "ad": ad, "aciklama": ac, "genel": no in GENEL_BOTLAR} for no, ad, ac, _ in botlar],
        "sonuclar": sonuclar,
        "sohbet": sohbetler,
        "kararlar": kararlar,
        "karne": karne_ist,
        "denetim": rapor,
        "gecmis": gecmis,
    }
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    CIKTI.write_text(json.dumps(cikti, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    HAFIZA.write_text(json.dumps(hafiza, ensure_ascii=False) + "\n", encoding="utf-8")

    ok = {"yukari": "🟢", "asagi": "🔴"}
    bildirim = [f"{ok.get(u['yon'], '🟡')} {u['sembol']} #{u['no']} {u['ad']}: {u['mesaj']}" for u in yeni_uyarilar]
    for e, msj in sohbetler.items():
        if any(u["sembol"] == e for u in yeni_uyarilar):
            bildirim.append(f"💬 {e}: {msj[-1]['metin']}")
    simge = {"AL": "🟢", "SAT": "🔴", "BEKLE": "⏸️"}
    for e, eski_k, yeni_k in karar_degisti:
        bildirim.insert(0, f"{simge[yeni_k]} {e} KARAR: {eski_k} → {yeni_k} (fiyat {fiyatlar[e]:g})")
    for no in yeni_arizali:
        bildirim.append(f"🛑 Denetçi: #{no} {adlar[no]} ARIZALI — {'; '.join(rapor['botlar'][str(no)]['notlar'][-2:])}")
    telegram(bildirim)

    aktif = sum(1 for s in sonuclar.values() for x in s.values() if x["durum"] == "UYARI")
    print(f"{simdi}: {basarili}/{toplam} bot çalıştı, {aktif} aktif uyarı, {len(yeni_uyarilar)} yeni uyarı")
    print("Denetçi:", rapor["ozet"])
    print("Kararlar:", ", ".join(f"{e} {x['karar']} ({x['yukari']}/{x['asagi']})" for e, x in kararlar.items()))
    t = karne_ist["toplam"]
    print(f"Karne: {t['adet']} değerlendirilmiş AL/SAT, isabet {t['isabet'] if t['isabet'] is not None else '-'}%, "
          f"{karne_ist['bekleyen']} sinyal 24 saati bekliyor")
    for u in yeni_uyarilar:
        print(f"  YENİ  {u['sembol']} #{u['no']} {u['ad']}: {u['mesaj']}")
    return basarili, toplam


if __name__ == "__main__":
    semboller = [s.strip().upper() for s in os.environ.get("COIN_SEMBOLLER", "BTCUSDT,ETHUSDT").split(",") if s.strip()]
    basarili, toplam = calistir(semboller)
    if basarili == 0:
        sys.exit("Hiçbir bot veri alamadı — ağ veya veri kaynağı sorunu")
