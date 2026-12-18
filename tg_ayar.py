"""Sunucunun Telegram bildirim ayarları: hangi tür mesaj gönderilsin.

Paneldeki alarm seçenekleri yalnızca o cihazdaki tarayıcı alarmını yönetir; Telegram mesajlarını sunucu (GitHub
Actions) gönderir. Bu ayarlar Telegram'dan komutla değişir (panel → Telegram → "Telegram bildirimleri" düğmeleri bu
komutları hazır açar):

  /kapat uyari     /ac pompa     /kapat hepsi     /ayarlar

Zamanlayıcı 5 dakikada bir botun gelen mesajlarını okur (yalnızca TELEGRAM_CHAT_ID sohbetinden gelenler), ayarı
'pompa' dalındaki telegram_ayar.json dosyasına yazar; saatlik analiz ve pompa radarı göndermeden önce buna bakar.

  python tg_ayar.py --dosya telegram_ayar.json           # gelen komutları işle
  python tg_ayar.py --dosya telegram_ayar.json --acik-mi durdu   # çıkış kodu 0 = açık
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

# anahtar: (ad, varsayılan). Kullanıcı "Telegram'a sadece güçlü AL'lar gitsin" dediği için gürültülü türler kapalı başlar.
KATEGORI = {
    "guclu": ("🟢 Paneldeki tüm yeni AL sinyalleri", True),
    "islem": ("📈 Kâğıt işlem açılışı, kapanışı ve vade hatırlatması", True),
    "btc": ("📈 Trend portföyü değişimi (BTC / ETH: trend başlangıcı ve bitişi)", True),
    "uydu": ("🛰️ Uydu listesi: diğer büyük coinler trend başlangıcı ve bitişi", True),
    "pompa": ("🚀 Hacimli yükseliş (pompa radarı)", False),
    "delist": ("⚠️ Delist duyurusu", True),
    "vadeli": ("📉 Vadeli işlem duyurusu (bilgi notu: geçmişte çoğunlukla düşüş)", True),
    "haftalik": ("📊 Haftalık özet", True),
    "durdu": ("⚠️ Botlar durdu / yeniden çalışıyor", True),
    "karar": ("⏸️ Karar değişimi (AL → BEKLE vb.)", False),
    "uyari": ("🔔 Tek tek bot uyarıları", False),
    "denetci": ("🛡️ Denetçi ve eski Kesin AL sonuçları", False),
}
EK_AD = {"guclual": "guclu", "güçlü": "guclu", "islemler": "islem", "işlem": "islem", "trend": "btc", "portföy": "btc", "portfoy": "btc", "haftalık": "haftalik",
         "uyarı": "uyari", "uyarilar": "uyari", "uyarılar": "uyari", "denetçi": "denetci", "kararlar": "karar"}
RAW = "https://raw.githubusercontent.com/{repo}/pompa/telegram_ayar.json"


def varsayilan():
    return {k: v for k, (_, v) in KATEGORI.items()}


def birlestir(d):
    a = varsayilan()
    a.update({k: bool(v) for k, v in ((d or {}).get("ayar") or {}).items() if k in KATEGORI})
    return a


def oku_dosya(dosya):
    try:
        with open(dosya) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def uzak_ayar(repo=None):
    """Saatlik analiz için: yayınlanmış ayar (bulunamazsa varsayılan)."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return varsayilan()
    try:
        url = RAW.format(repo=repo) + f"?t={os.getpid()}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Cache-Control": "no-cache"}), timeout=15) as r:
            return birlestir(json.load(r))
    except Exception as e:
        print("Telegram ayarı okunamadı, varsayılan kullanılıyor:", e, file=sys.stderr)
        return varsayilan()


def liste_metni(a):
    satir = ["📲 Telegram bildirim ayarları (✅ açık, ❌ kapalı):"]
    for k, (ad, _) in KATEGORI.items():
        satir.append(f"{'✅' if a[k] else '❌'} {ad} — {k}")
    satir.append("Değiştirmek için: /kapat uyari · /ac uyari · /kapat hepsi · /ac hepsi (ya da panel → Telegram)")
    return "\n".join(satir)


def komut_isle(metin, a):
    """Komutu uygular, cevap metnini döndürür (komut değilse None). a yerinde değişir."""
    m = (metin or "").strip().lower()
    if m.startswith("/start"):
        m = m[6:].strip().replace("_", " ")  # t.me/bot?start=kapat_pompa
        if not m:
            return liste_metni(a)
    m = m.lstrip("/").split()
    if not m:
        return None
    m[0] = m[0].split("@")[0]  # /kapat@BotAdi pompa
    if m[0] in ("ayarlar", "ayar", "durum", "yardim", "yardım", "help"):
        return liste_metni(a)
    if m[0] not in ("kapat", "ac", "aç") or len(m) < 2:
        return None
    deger = m[0] != "kapat"
    hedef = EK_AD.get(m[1], m[1])
    if hedef in ("hepsi", "tum", "tüm", "tumu", "tümü"):
        for k in a:
            a[k] = deger
    elif hedef in KATEGORI:
        a[hedef] = deger
    else:
        return f"Bilinmeyen tür: {m[1]}\n\n" + liste_metni(a)
    return ("✅ Açıldı" if deger else "❌ Kapatıldı") + f": {KATEGORI[hedef][0] if hedef in KATEGORI else 'hepsi'}\n\n" + liste_metni(a)


def _api(token, yol, params):
    veri = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{yol}", veri, timeout=20) as r:
        return json.load(r)


def guncelle(dosya, api=_api):
    token, sohbet = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    d = oku_dosya(dosya)
    a = birlestir(d)
    # Bir defalık tercih geçişi. Sonraki açık kullanıcı komutunu koru.
    degisti = d.get("pompa_tercih_v1") is not True
    if degisti:
        a["pompa"] = False
        d["pompa_tercih_v1"] = True
    degisti = degisti or d.get("ayar") != a or d.get("kategoriler") != {k: ad for k, (ad, _) in KATEGORI.items()}
    if token and sohbet:
        try:
            if not d.get("bot"):
                d["bot"] = (api(token, "getMe", {}).get("result") or {}).get("username")
                degisti = True
            r = api(token, "getUpdates", {"offset": d.get("offset", 0), "timeout": 0,
                                          "allowed_updates": json.dumps(["message"])})
            for u in r.get("result", []):
                d["offset"] = u["update_id"] + 1
                degisti = True
                msg = u.get("message") or {}
                if str((msg.get("chat") or {}).get("id")) != str(sohbet):
                    continue  # başkası bota yazmış: yok say
                cevap = komut_isle(msg.get("text", ""), a)
                if cevap:
                    api(token, "sendMessage", {"chat_id": sohbet, "text": cevap})
        except Exception as e:
            print("Telegram komutları okunamadı", type(e).__name__, getattr(e, "code", ""), file=sys.stderr)
    if degisti or a != birlestir(d):
        d["ayar"] = a
        d["kategoriler"] = {k: ad for k, (ad, _) in KATEGORI.items()}
        with open(dosya, "w") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dosya", default="telegram_ayar.json")
    ap.add_argument("--acik-mi", help="bu tür açıksa 0, kapalıysa 1 ile çık (komut işlemez)")
    x = ap.parse_args()
    if x.acik_mi:
        sys.exit(0 if birlestir(oku_dosya(x.dosya)).get(x.acik_mi, True) else 1)
    guncelle(x.dosya)


if __name__ == "__main__":
    main()
