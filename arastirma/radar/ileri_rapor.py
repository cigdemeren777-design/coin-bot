"""İleri kâğıt ölçümünü okur. Sinyal, emir, bildirim veya kural değişikliği üretmez."""
import argparse
import json
import math
import random
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from botlar.radar import SAAT, GUN, VADE, gun_getirileri, net

ADLAR = ("H0", "H1")
TOHUM = 20261213
TEKRAR = 10000


def alt_sinirlar(seriler):
    """H0 ve H1 aynı UTC haftalarıyla örneklenir. Bir günde birden fazla giriş tek ortalamadır."""
    by_week = {}
    for i, seri in enumerate(seriler):
        for gun, r in seri.items():
            w = by_week.setdefault((gun+3)//7, [0., 0, 0., 0])
            w[2*i] += r
            w[2*i+1] += 1
    haftalar = [by_week[w] for w in sorted(by_week)]
    if len(haftalar) < 2:
        return None
    rng = random.Random(TOHUM)
    seriler = [[], [], []]
    for _ in range(TEKRAR):
        toplam = [0., 0, 0., 0]
        for v in rng.choices(haftalar, k=len(haftalar)):
            for i in range(4):
                toplam[i] += v[i]
        a, na, b, nb = toplam
        if not na or not nb:
            return None
        for hedef, deger in zip(seriler, (a/na, b/nb, b/nb-a/na)):
            hedef.append(deger)
    return dict(zip(("H0", "H1", "H1_eksi_H0"),
                    [round(sorted(x)[math.floor((TEKRAR-1)*.05/3)], 5) for x in seriler]))


def rapor(defter, simdi):
    """Sonuç biliniyor olsa dahi süresi bitmeyen girişleri iki kolda da dışarıda tut."""
    r = dict(kesim_sn=simdi, otomatik_terfi=False, kisa_al=False, kollar={}, engel=[])
    engel = r["engel"]
    if not all(k in defter and defter[k].get("bas") is not None for k in ADLAR):
        return {**r, "engel": ["İki ortak kâğıt ölçümü henüz başlamadı."]}
    bas = max(defter[k]["bas"] for k in ADLAR)
    # Sadece aynı anda gözlem yapılan aralık. Sınır son başarılı ortak taramadır.
    son = min(simdi, *(defter[k]["son"] for k in ADLAR))
    uygun_son = son-SAAT-VADE
    r.update(bas_sn=bas, son_sn=son, son_sinyal_sn=uygun_son, gun=max(0, (son-bas)//GUN))
    if r["gun"] < 90:
        engel.append("90 tamamlanmış takvim günü yok.")
    seriler = []
    for ad in ADLAR:
        d = defter[ad]
        def sec(x):
            return bas <= x["an"] <= uygun_son
        m = [x for x in d["sonuclar"] if sec(x)]
        giris = {(x["an"], x["s"]) for x in m}
        if len(giris) != len(m) or any(not (x["an"]+SAAT < x["son"] <= x["an"]+SAAT+VADE)
                                       or x["giris"] <= 0 or x["cikis"] <= 0 or
                                       not math.isclose(x["net"], net(x["giris"], x["cikis"]), abs_tol=.000006)
                                       for x in m):
            raise ValueError(f"{ad} giriş zamanı, benzersizlik ya da net tutar denetiminden geçmedi.")
        eksik = sum(sec(x) for x in d.get("eksikler", []))
        bekleyen = sum(sec(x) for x in d["acik"].values())
        if d.get("arsiv_disinda") or d.get("eksik", 0) != len(d.get("eksikler", [])):
            engel.append(f"{ad} arşivi kesilmiş. Tam kayıt gerekir.")
        if bekleyen or eksik:
            engel.append(f"{ad} için çözülemeyen fiyat yolu var.")
        if len(m) < 100:
            engel.append(f"{ad} için 100 olgunlaşmış sonuç yok.")
        g = gun_getirileri(m)
        seriler.append(g)
        deger = [x["net"] for x in m]
        kayip = deger+[-100.]*(bekleyen+eksik)
        r["kollar"][ad] = dict(n=len(m), giris_gun=len(g), bekleyen=bekleyen, eksik=eksik,
                              gozlenen_saat=d.get("gozlenen_saat", 0),
                              ort=round(statistics.mean(deger), 5) if m else None,
                              gun_ort=round(statistics.mean(g.values()), 5) if g else None,
                              eksik_tam_kayip_ort=round(statistics.mean(kayip), 5) if kayip else None)
    if not engel:
        r["alt_sinir"] = alt_sinirlar(seriler)
        if r["alt_sinir"] is None:
            engel.append("Hafta örneklemesi için ortak veri yetersiz.")
        elif r["alt_sinir"]["H1"] <= 0 or r["alt_sinir"]["H1_eksi_H0"] <= 0:
            engel.append("Dönüş kuralının pozitif sonucu ve üstünlüğü birlikte doğrulanmadı.")
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dizin", type=Path, help="Aynı taramadaki hafiza.json ve ozet.json dosyalarını içeren dizin")
    a = p.parse_args()
    h, o = (json.loads((a.dizin/f).read_bytes()) for f in ("hafiza.json", "ozet.json"))
    an = datetime.fromisoformat(o["guncelleme"])
    if an.utcoffset() is None:
        raise ValueError("Saat dilimi eksik.")
    print(json.dumps(rapor(h.get("RADAR2", {}).get("ileri", {}), int(an.timestamp())),
                     indent=2, ensure_ascii=False, allow_nan=False))
