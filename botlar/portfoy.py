"""Long-only capital-constrained paper replay from hourly decision points."""
from collections import defaultdict
from . import icra, karne


def simulasyon(noktalar, al, vade, maliyet, bas, bit, cikis_indeks=None):
    """Positions close before new entries at the same hour. No entries cross the test boundary."""
    zamanlar = defaultdict(list)
    for x in noktalar:
        if bas <= x["T"] <= bit:
            zamanlar[x["T"]].append(x)
    nakit = maliyet.sermaye
    acik, son_karar, son_fiyat = {}, {}, {}
    egri, karlar = [], []
    sinyal = reddedilen = azami = eksik = 0
    for t in range(bas, bit + 1, icra.SAAT):
        for x in zamanlar[t]:
            son_fiyat[x["s"]] = x["fiyat"]
        for s, (giris, kapanis, fiyat) in list(acik.items()):
            if kapanis <= t:
                pnl = maliyet.tutar * maliyet.net(giris, fiyat) / 100 if fiyat is not None else 0
                nakit += maliyet.tutar + pnl
                if fiyat is not None:
                    karlar.append(pnl)
                del acik[s]
        if t + vade * icra.SAAT <= bit:
            for x in sorted(zamanlar[t], key=lambda x: x["s"]):
                s, giris = x["s"], x["fiyat"]
                aday = al(x)
                if cikis_indeks is None:
                    karar = "AL" if aday else "BEKLE"
                    if karne.tekrar(son_karar.get(s), karar, t / 1000, {}):
                        continue
                    son_karar[s] = {"karar": karar, "zaman": t / 1000}
                if not aday:
                    continue
                sinyal += 1
                if s in acik or not maliyet.yer_var(nakit, len(acik)):
                    reddedilen += 1
                    continue
                if cikis_indeks is None:
                    kapanis, fiyat = t + vade * icra.SAAT, giris * (1 + x["r"] / 100)
                else:
                    sonuc = x["kc"][cikis_indeks]
                    if not sonuc[0]:
                        eksik += 1
                        # Unresolved observation reserves capital for the full horizon;
                        # release simulated collateral without a scored exit.
                        kapanis, fiyat = t + vade * icra.SAAT, None
                    else:
                        kapanis, fiyat = sonuc[2:]
                nakit -= maliyet.tutar
                acik[s] = giris, kapanis, fiyat
            azami = max(azami, len(acik))
        deger = nakit + sum(maliyet.tutar * (1 + maliyet.net(giris, son_fiyat.get(s, giris)) / 100)
                            for s, (giris, _, _) in acik.items())
        egri.append((t, deger))
    return {**icra.olcumler(egri, karlar, maliyet.sermaye), "sinyal": sinyal,
            "kapasite_reddi": reddedilen, "azami_acik": azami,
            "acik": len(acik), "veri_yok": eksik}
