#!/usr/bin/env python3
"""Araştırma verisi: Binance'teki TÜM USDT coinlerinin (bugün işlem görmeyen / delist edilenler dahil) tüm günlük
mumları. Yalnızca okuma; anahtar ve emir yok. Canlı kararlar bunu kullanmaz: yeni strateji fikirleri uzun geçmişte
(2017'den beri, birkaç boğa / ayı döngüsü) ve çok coinde, geleceği görmeden sınanabilsin diye toplanır.

  bugün işlem görenler   Binance API (kapanmış günlük mumlar, en fazla ~11 yıl)
  delist edilenler       Binance'in herkese açık aylık arşivi (data.binance.vision)

Çıktı: veri/gunluk_uzun.json.xz  {"olusturma", "semboller": {sembol: {"aktif", "m": [[gün, o, h, l, c, $hacim]]}}}
gün = Unix zamanı // 86 400 000 (UTC gün sırası). Arşiv aylık dosyası henüz çıkmamış son günler delist coinlerde
eksik kalabilir (zaten işlem görmüyorlar)."""
import json
import lzma
import os
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from botlar.ortak import Genel, VeriYok  # noqa: E402
from geritest import _arsiv_aylari, _s3_liste, arsiv_mumlari, mumlar_cek, uygun_taban  # noqa: E402

GUN = 86_400_000


def satirlar(mumlar):
    return [[m.t // GUN, m.o, m.h, m.l, m.c, round(m.qv)] for m in mumlar]


def topla(yol, api_is=6, arsiv_is=16):
    bas = time.time()
    simdi = time.time() * 1000
    aktif = {t["symbol"] for t in Genel().tum_tickerlar() if simdi - int(t.get("closeTime", 0)) < 2 * GUN}
    klasor, _ = _s3_liste("data/spot/monthly/klines/")
    arsivde = {k.rstrip("/").rsplit("/", 1)[-1] for k in klasor}
    tum = sorted(s for s in arsivde | aktif if s.endswith("USDT") and uygun_taban(s[:-4]))
    print(f"{len(tum)} USDT coini ({len([s for s in tum if s in aktif])} tanesi bugün işlem görüyor)", flush=True)

    def api(s):
        try:
            return s, satirlar(mumlar_cek(s, "1d", 4500))
        except VeriYok as e:
            print(f"  {s}: {str(e)[:80]}", file=sys.stderr)
            return s, None

    def arsiv(s):
        try:
            aylar = _arsiv_aylari(s, "1d")
            return s, satirlar(arsiv_mumlari(s, "1d", 0, aylar)) if aylar else None
        except Exception as e:  # arşive erişilemezse bu coin atlanır
            print(f"  arşiv {s}: {str(e)[:80]}", file=sys.stderr)
            return s, None
    out = {}
    with ThreadPoolExecutor(api_is) as h:
        for s, m in h.map(api, [s for s in tum if s in aktif]):
            if m:
                out[s] = {"aktif": True, "m": m}
    print(f"Aktif coinler alındı: {len(out)} ({time.time() - bas:.0f} sn)", flush=True)
    with ThreadPoolExecutor(arsiv_is) as h:
        for s, m in h.map(arsiv, [s for s in tum if s not in aktif]):
            if m:
                out[s] = {"aktif": False, "m": m}
    print(f"Toplam {len(out)} coin, {sum(len(v['m']) for v in out.values())} günlük mum ({time.time() - bas:.0f} sn)",
          flush=True)
    yol = pathlib.Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    with lzma.open(yol, "wt", encoding="utf-8") as f:
        json.dump({"olusturma": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "semboller": out}, f,
                  separators=(",", ":"))
    print(f"{yol}: {yol.stat().st_size / 1e6:.1f} MB", flush=True)
    return out


if __name__ == "__main__":
    topla(os.environ.get("GUNLUK_CIKTI", "veri/gunluk_uzun.json.xz"))
