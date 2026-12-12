"""Canlıdaki 'Güçlü AL' bildirimlerinin (ilk %10) ileri yürüyen listesini çıkarır: her sinyal için coin, saat, fiyat ve
72 saatte önce +%10 mu / önce stop mu sonucu. geritest.hedef_olasiligi ile aynı kurallar (tek=True).
Kullanım: python sinyal_listesi.py noktalar.json.xz rejimli cikti.json [bant]"""
import json
import math
import sys

sys.path.insert(0, __file__.rsplit("/", 3)[0])
import geritest as g


def liste(noktalar, kural, esik, hedef=g.BILDIRIM_HEDEF, vade=g.BILDIRIM_VADE, stop_atr=g.ISLEM_STOP_ATR):
    anahtar, coinler, out = g._anahtar(kural), {}, []
    for x in noktalar:
        coinler.setdefault(x["s"], []).append(x)
    for liste_ in coinler.values():
        liste_.sort(key=lambda x: x["T"])
        i, n = 0, len(liste_)
        while i < n:
            x = liste_[i]
            sk = x.get(anahtar)
            if sk is None or sk < esik or not g._al_karari(x, kural) or x.get(f"r{vade}") is None or not x.get("c"):
                i += 1
                continue
            oran = min(stop_atr * x["atr"], g.ISLEM_EN_FAZLA_STOP / 100) if x.get("atr") else g.ISLEM_EN_FAZLA_STOP / 100
            stop, hf, bitis = x["c"] * (1 - oran), x["c"] * (1 + hedef / 100), x["T"] + vade * g.SAAT
            j, sonuc = i + 1, None
            while j < n and liste_[j]["T"] <= bitis and liste_[j]["T"] - liste_[j - 1]["T"] == g.SAAT:
                if liste_[j].get("l", math.inf) <= stop:
                    sonuc = "stop"
                elif liste_[j].get("hi", -math.inf) >= hf:
                    sonuc = "hedef"
                if sonuc:
                    break
                j += 1
            out.append({"s": x["s"], "T": x["T"], "c": x["c"], "sonuc": sonuc, "sk": sk})
            son = liste_[j]["T"] if sonuc else bitis
            while i < n and liste_[i]["T"] <= son:
                i += 1
    return out


nok, nolar, d = g.dokum_oku(sys.argv[1])
hepsi = []
for bas, bit in g.donemler(nok):
    egitim = [x for x in nok if x["T"] + g.VADE * g.SAAT <= bas]
    sinama = [x for x in nok if bas <= x["T"] < bit]
    model = g.model_ogren(egitim, nolar)
    g._hazirla(egitim, nolar, model)
    kk = g.kesin_adaylari(egitim, nolar, model, sys.argv[2])
    kr = kk["agirlikli"]
    e10 = g._pay_esigi(egitim, kr, g.BILDIRIM_PAY)
    g._hazirla(sinama, nolar, model)
    if len(sys.argv) > 4 and sys.argv[4] == "bant":  # doğrulama grubu: ilk %30 ile ilk %10 eşiği arası
        hepsi += [r for r in liste([dict(x) for x in sinama], kr, kk["ust"]["kesin"]["esik"]) if r["sk"] < e10]
    else:
        hepsi += liste([dict(x) for x in sinama], kr, e10)
    print(len(hepsi), flush=True)
with open(sys.argv[3], "w") as f:
    json.dump(hepsi, f)
print("adet", len(hepsi), "hedef", sum(x["sonuc"] == "hedef" for x in hepsi), "stop", sum(x["sonuc"] == "stop" for x in hepsi))
