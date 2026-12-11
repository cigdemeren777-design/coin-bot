import sys, time, math, json
sys.path.insert(0, "/home/user/coin-bot")
import geritest as g
t = time.time()
nok, nolar, d = g.dokum_oku(sys.argv[1])
top = {"sinyal": {"adet": 0, "hedef": 0, "stop": 0}, "rastgele": {"adet": 0, "hedef": 0, "stop": 0}, "eski30": {"adet": 0, "hedef": 0, "stop": 0}}
for bas, bit in g.donemler(nok):
    egitim = [x for x in nok if x["T"] + g.VADE * g.SAAT <= bas]; sinama = [x for x in nok if bas <= x["T"] < bit]
    model = g.model_ogren(egitim, nolar); g._hazirla(egitim, nolar, model)
    kk = g.kesin_adaylari(egitim, nolar, model, sys.argv[2])
    kr = kk["agirlikli"]
    e10 = g._pay_esigi(egitim, kr, g.BILDIRIM_PAY); e30 = kk["ust"]["kesin"]["esik"]
    g._hazirla(sinama, nolar, model); sinama = [dict(x) for x in sinama]
    r = {"sinyal": g.hedef_olasiligi(sinama, kr, e10), "rastgele": g.hedef_olasiligi(sinama, g.RASTGELE, -math.inf, tek=False),
         "eski30": g.hedef_olasiligi(sinama, kr, e30)}
    for a, v in r.items():
        for k in v: top[a][k] += v[k]
    print(time.strftime("%Y-%m-%d", time.gmtime(bas / 1000)), "eşik10", e10, "eşik30", e30, {a: g._olasilik_orani(v) for a, v in r.items()}, round(time.time() - t), flush=True)
print("TOPLAM", json.dumps({a: g._olasilik_orani(v) for a, v in top.items()}))
