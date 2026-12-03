#!/usr/bin/env python3
"""70 izleme botunu çalıştırır, sonuçları panele yazar, yeni uyarıları (isteğe bağlı) Telegram'a gönderir.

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

from botlar import tum_botlar, GENEL_BOTLAR
from botlar.ortak import Genel, VeriYok

KOK = pathlib.Path(__file__).resolve().parent
CIKTI = KOK / "panel" / "uyarilar.json"
HAFIZA = KOK / "panel" / "uyari_hafiza.json"
GENEL_ETIKET = "PIYASA"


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


def calistir(semboller, genel=None, simdi=None):
    genel = genel or Genel()
    simdi = simdi or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    eski = oku(CIKTI, {})
    eski_sonuc = eski.get("sonuclar", {})
    hafiza = oku(HAFIZA, {})
    botlar = tum_botlar()

    sonuclar, yeni_uyarilar, basarili, toplam = {}, [], 0, 0
    hedefler = [(GENEL_ETIKET, semboller[0], [b for b in botlar if b[0] in GENEL_BOTLAR])]
    hedefler += [(s, s, [b for b in botlar if b[0] not in GENEL_BOTLAR]) for s in semboller]

    for etiket, sembol, liste in hedefler:
        v = genel.veri(sembol)
        v.sonuclar = {}
        sonuclar[etiket] = {}
        for no, ad, _, fonk in liste:
            toplam += 1
            anahtar = f"{etiket}:{no}"
            h = hafiza.setdefault(anahtar, {})
            try:
                s = fonk(v, h)
                v.sonuclar[no] = s
                durum, mesaj, yon = ("UYARI" if s.uyari else "NORMAL"), s.mesaj, s.yon
                basarili += 1
            except VeriYok as e:
                durum, mesaj, yon = "VERI_YOK", str(e)[:200], None
            except Exception as e:
                traceback.print_exc()
                durum, mesaj, yon = "HATA", f"{type(e).__name__}: {e}"[:200], None
            onceki = eski_sonuc.get(etiket, {}).get(str(no), {})
            baslangic = onceki.get("baslangic") if onceki.get("durum") == "UYARI" and durum == "UYARI" else None
            if durum == "UYARI" and not baslangic:
                baslangic = simdi
                yeni_uyarilar.append({"zaman": simdi, "sembol": etiket, "no": no, "ad": ad,
                                      "mesaj": mesaj, "yon": yon})
            sonuclar[etiket][str(no)] = {"durum": durum, "mesaj": mesaj, "yon": yon, "baslangic": baslangic}

    gecmis = (yeni_uyarilar[::-1] + eski.get("gecmis", []))[:300]
    cikti = {
        "guncelleme": simdi,
        "semboller": [GENEL_ETIKET] + list(semboller),
        "botlar": [{"no": no, "ad": ad, "aciklama": ac, "genel": no in GENEL_BOTLAR} for no, ad, ac, _ in botlar],
        "sonuclar": sonuclar,
        "gecmis": gecmis,
    }
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    CIKTI.write_text(json.dumps(cikti, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    HAFIZA.write_text(json.dumps(hafiza, ensure_ascii=False) + "\n", encoding="utf-8")

    ok = {"yukari": "🟢", "asagi": "🔴"}
    telegram([f"{ok.get(u['yon'], '🟡')} {u['sembol']} #{u['no']} {u['ad']}: {u['mesaj']}" for u in yeni_uyarilar])

    aktif = sum(1 for s in sonuclar.values() for x in s.values() if x["durum"] == "UYARI")
    print(f"{simdi}: {basarili}/{toplam} bot çalıştı, {aktif} aktif uyarı, {len(yeni_uyarilar)} yeni uyarı")
    for u in yeni_uyarilar:
        print(f"  YENİ  {u['sembol']} #{u['no']} {u['ad']}: {u['mesaj']}")
    return basarili, toplam


if __name__ == "__main__":
    semboller = [s.strip().upper() for s in os.environ.get("COIN_SEMBOLLER", "BTCUSDT,ETHUSDT").split(",") if s.strip()]
    basarili, toplam = calistir(semboller)
    if basarili == 0:
        sys.exit("Hiçbir bot veri alamadı — ağ veya veri kaynağı sorunu")
