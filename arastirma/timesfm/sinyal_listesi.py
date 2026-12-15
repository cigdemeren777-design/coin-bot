"""Canlıdaki 'Güçlü AL' bildirimlerinin (ilk %10) ileri yürüyen listesini çıkarır: her sinyal için coin, saat, fiyat ve
72 saatte önce +%10 mu / önce stop mu sonucu. geritest.hedef_olasiligi ile aynı kurallar (tek=True).
Kullanım: python sinyal_listesi.py noktalar.json.xz rejimli cikti.json [bant]"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 3)[0])
import geritest as g


def liste(noktalar, kural, esik, hedef=g.BILDIRIM_HEDEF, vade=g.BILDIRIM_VADE, stop_atr=g.ISLEM_STOP_ATR):
    alan = g._anahtar(kural)
    return [dict(s=x["s"], T=x["T"], c=x["c"], sonuc=sonuc, sk=x[alan])
            for x, sonuc in g.hedef_sonuclari(noktalar, kural, esik, hedef, vade, stop_atr)]


nok, nolar, d = g.dokum_oku(sys.argv[1])
hepsi = []
for bas, bit in g.donemler(nok):
    egitim = [x for x in nok if x.get("r") is not None and x["T"] + g.EN_UZUN_VADE * g.SAAT < bas]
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
