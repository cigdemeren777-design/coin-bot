"""Regression coverage for the temporal boundary, cost handling and blind split."""
from unittest import TestCase, mock

import geritest as g
from scripts.compare_models import compare, net_pct
import test_geritest


class ValidationTests(TestCase):
    def test_exit_learning_waits_for_maximum_label_maturity(self):
        _, _, points, numbers = test_geritest.GeriTestTestleri().momentum_noktalari()
        original = g._cikis_sec
        latest = []
        def track(records, rule, ids):
            latest.append(max(x['T'] for x in records))
            return original(records, rule, ids)
        with mock.patch.object(g, '_cikis_sec', side_effect=track):
            result = g.ileri_dogrulama(points, numbers)
        self.assertEqual(len(latest), len(result['katlar']))
        for t, fold in zip(latest, result['katlar']):
            self.assertLessEqual(t + 72 * g.SAAT, fold['bas'])
            self.assertLess(fold['kesin_egitim'], fold['egitim'])

    def test_holdout_shares_boundaries_and_applies_same_round_trip_cost(self):
        src = [{'T': i*g.SAAT, 's': 'A', 'r': .2, 'kc': [('SURE', .2)]*len(g.CIKISLAR)}
               for i in range(510)]
        start, end = 350*g.SAAT, 500*g.SAAT
        fit_al, fit_exit = [], []
        def fit(points, ids):
            fit_al.extend(x['T'] for x in points)
            return {}
        def exits(points, rule, ids):
            fit_exit.append(max(x['T'] for x in points))
        with (mock.patch.object(g, 'model_ogren', side_effect=fit),
              mock.patch.object(g, '_hazirla'),
              mock.patch.object(g, 'kurallari_ogren', side_effect=lambda p, n, m, c, k, **kw: {'al': {'secilen': c}, 'kesin': {}}),
              mock.patch.object(g, '_cikis_sec', side_effect=exits),
              mock.patch.object(g, '_al_karari', return_value=True),
              mock.patch.object(g, '_kesin_mi', return_value=True)):
            result = compare(src, [], start, end)
        self.assertEqual(max(fit_al) + 24*g.SAAT, start)
        self.assertEqual(fit_exit, [start-72*g.SAAT]*3)
        self.assertEqual(result['sinama_adet_al'], 127)
        self.assertEqual(result['sinama_adet_kesin_al'], 79)
        self.assertEqual(set(result['adaylar']), {'esit', 'agirlikli', 'rejimli', 'ortak'})
        for m in result['adaylar'].values():
            self.assertEqual(m['al_24s']['yon_isabet_pct'], 100)
            self.assertEqual(m['al_24s']['net_pozitif_pct'], 0)
            self.assertEqual(m['al_24s']['net_ort_pct'], round(net_pct(.2, 10, 5, 5), 5))
        self.assertAlmostEqual(net_pct(2, 0, 0, 0), 2)
        self.assertLess(net_pct(0, 10, 5, 5), 0)
