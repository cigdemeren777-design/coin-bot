import unittest
from unittest.mock import patch
from types import SimpleNamespace

import geritest
from botlar import bot_karne, icra, karne, kesin, portfoy
from botlar.ortak import VeriYok


def mum(i, price=100, high=101, low=99, open_=100):
    return SimpleNamespace(t=i * icra.SAAT, o=open_, c=price, h=high, l=low)


class ValidationTests(unittest.TestCase):
    def test_training_labels_mature_on_their_own_horizon(self):
        h = icra.SAAT
        points = [{"T": n * h} for n in (0, 1, 48, 49, 72)]
        self.assertEqual([x["T"] for x in geritest.olgun(points, 72 * h, 24)], [0, h, 48*h])
        self.assertEqual(geritest.olgun(points, 72 * h, 72), [points[0]])

    def test_exit_at_deadline_ignores_later_touch_and_uses_stop_gap(self):
        h = icra.SAAT
        bars = [mum(i, price=101) for i in range(72)] + [mum(72, high=150)]
        self.assertEqual(icra.cikis(bars, 0, 72*h, 110, 95), ("SURE", 101, 72*h))
        self.assertEqual(icra.cikis([mum(0, high=120, low=90, open_=92)], 0, 72*h, 110, 95),
                         ("STOP", 92, h))

    def test_expired_missing_data_is_not_scored(self):
        class G:
            def veri(self, _):
                raise VeriYok("missing")
        rows = []
        kesin.kaydet(rows, dict(sembol="BTCUSDT", giris=100, hedef=110, stop=95), 0, "t")
        kesin.takip(rows, G(), 73*3600)
        self.assertEqual(rows[0]["bitis"], 72*3600)
        self.assertEqual(rows[0]["sonuc"], "VERI_YOK")
        self.assertEqual(kesin.istatistik(rows)["adet"], 0)
        self.assertEqual(kesin.istatistik(rows)["acik"], 0)

    def test_model_groups_do_not_mix_exit_coefficients(self):
        rows = []
        for i, hedef in enumerate((1.5, 1.0)):
            model = {"model_surumu": "v2", "kural_id": "same", "hedef_atr": hedef, "stop_atr": 0.5}
            karne.kaydet(rows, "BTCUSDT", "AL", 100, i*3600, "t", model=model)
            rows[-1].update(sonuc=i == 0, degisim=1 if i == 0 else -1)
        groups = karne.grupla(rows, karne.istatistik)
        self.assertEqual(len(groups), 2)
        self.assertEqual({x["hedef_atr"]: x["toplam"]["isabet"] for x in groups}, {1.5: 100, 1.0: 0})

    def test_replay_cost_capacity_and_same_hour_reentry(self):
        h = icra.SAAT
        costs = icra.Kosullar(1000, 500, 1, 10, 5, 5)
        rows = [dict(T=t*h, s=s, fiyat=100+i, r=1, kc=[("HEDEF", 1, (t+1)*h, (100+i)*1.01)])
                for t in (0, 1) for i, s in enumerate(("A", "B"))]
        result = portfoy.simulasyon(rows, lambda x: True, 72, costs, 0, 80*h, 0)
        self.assertEqual(result["islem"], 2)
        self.assertEqual(result["azami_acik"], 1)
        self.assertEqual(result["kapasite_reddi"], 2)
        self.assertAlmostEqual(result["net_getiri"], costs.net(100, 101))
        self.assertLess(result["net_getiri"], 1)
        self.assertIn("sharpe", result)
        self.assertIn("sortino", result)
        self.assertIn("profit_factor", result)
        self.assertGreaterEqual(result["max_drawdown"], 0)

    def test_attention_range_and_realized_volatility_see_round_trip(self):
        aralik, rv = bot_karne.volatilite([mum(0, 110, 112, 99), mum(1, 100, 111, 98)], 100)
        self.assertAlmostEqual(aralik, 14)
        self.assertGreater(rv, 13)

    def test_final_holdout_never_changes_fitted_rule(self):
        h = icra.SAAT
        points = [{"T": t*h, "r": 1, "fiyat": 100, "k": "U"} for t in range(600)]
        model = {"agirlik": {}, "rejim": {"agirlik": {}, "taban": {}}, "taban": .5,
                 "ist": {}, "rejim_bilgi": {}}
        splits = {"al": {"secilen": "esit"}, "kesin": {"secilen": "yok"}}
        with patch.object(geritest, "ileri_dogrulama", return_value=splits) as walk, \
             patch.object(geritest, "model_ogren", return_value=model) as train, \
             patch.object(geritest, "donem_tutarliligi", return_value={}), \
             patch.object(geritest, "portfoy_test", return_value={"al": {}, "kesin": {"islem": 0}}), \
             patch.object(geritest, "_cikis_sec", return_value=0) as exits:
            result = geritest.analiz(points, [1])
        self.assertEqual(result["kural"]["kesin"]["secilen"], "yok")
        cutoff = result["oos_bas"]
        for mocked, horizon in ((walk, 24), (train, 24), (exits, 72)):
            samples = mocked.call_args.args[0]
            self.assertLessEqual(max(x["T"] for x in samples) + horizon*h, cutoff)
