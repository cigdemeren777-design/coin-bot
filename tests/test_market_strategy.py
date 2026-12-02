from dataclasses import asdict
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

from coinbot.config import Config
from coinbot.market import validate_bars
from coinbot.market import BinancePublic
from unittest.mock import patch
from coinbot.strategy import Candle, evaluate


class MarketTests(unittest.TestCase):
    def test_binance_symbols_parameter_has_no_whitespace(self):
        market = BinancePublic()
        with patch.object(market, "get", return_value=[
            {"symbol": s, "bidPrice": "99", "askPrice": "100"}
            for s in ("BTCUSDT", "ETHUSDT")]) as get:
            market.quotes(("BTCUSDT", "ETHUSDT"))
        self.assertEqual(get.call_args.args[1]["symbols"], '["BTCUSDT","ETHUSDT"]')

    def setUp(self):
        self.rows = [[i * 300000, "100", "102", "99", "101", "10", i * 300000 + 299999] for i in range(300)]
        self.now = 300 * 300000

    def test_closed_only(self):
        self.assertEqual(len(validate_bars(self.rows, self.now - 1)), 299)

    def test_missing_candle_rejected(self):
        del self.rows[200]
        with self.assertRaises(ValueError):
            validate_bars(self.rows, self.now)

    def test_stale_or_nan_rejected(self):
        with self.assertRaises(ValueError):
            validate_bars(self.rows, self.now + 600000)
        self.rows[-1][4] = "NaN"
        with self.assertRaises(ValueError):
            validate_bars(self.rows, self.now)

    def test_invalid_setting_rejected(self):
        for value in (float("nan"), -1, 0):
            with self.assertRaises(ValueError):
                Config(stake=value)


class StrategyParityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required for original JS parity check")
    def test_original_javascript_matches_python(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "index.html").read_text()
        core = html[html.index("const Core ="):html.index("// ===================== AYARLAR")]
        cases = []
        for seed in range(16):
            bars = []
            for i in range(300):
                price = 100 + i * (.02 if seed % 2 else -.02) + math.sin(i / (3 + seed)) * 2
                if i == 299:
                    price += (seed % 5) * .7
                bars.append(Candle(i * 300000, price - .1, price + .6, price - .6,
                                   price, 10 + (seed * 2 if i == 299 else 0), (i + 1) * 300000 - 1))
            cases.append(bars)
        data = [[dict(t=b.time, o=b.open, h=b.high, l=b.low, c=b.close, v=b.volume, ct=b.end) for b in bars] for bars in cases]
        script = core + "\nconst fs=require('fs'); const cases=JSON.parse(fs.readFileSync(0,'utf8')); console.log(JSON.stringify(cases.map((k,i)=>Core.evaluate(Core.prepare(k),k.length-1,{stop_atr:1.5,min_stop_yuzde:0.8,kar_zarar_orani:1.8,sinyal_esigi:75},i%3!==0))));"
        result = subprocess.run(["node", "-e", script], input=json.dumps(data), text=True,
                                capture_output=True, check=True, timeout=20)
        expected = json.loads(result.stdout)
        for i, bars in enumerate(cases):
            actual = evaluate(bars, Config(), i % 3 != 0)
            self.assertEqual(actual.score, expected[i]["score"], f"case {i}")
            self.assertEqual(actual.signal, expected[i]["signal"], f"case {i}")
            self.assertAlmostEqual(actual.stop_dist, expected[i]["stop_dist"], places=10)

class UniverseTests(unittest.TestCase):
    def test_active_usdt_spot_discovery(self):
        market = BinancePublic()
        def row(symbol, quote='USDT', status='TRADING', spot=True):
            return dict(symbol=symbol, quoteAsset=quote, status=status, isSpotTradingAllowed=spot)
        with patch.object(market, 'get', return_value={'symbols':[
            row('BTCUSDT'), row('NEWUSDT'), row('ETHTRY','TRY'),
            row('OLDUSDT',status='BREAK'), row('FUTUSDT',spot=False)]}):
            self.assertEqual(market.universe(), ['BTCUSDT','NEWUSDT'])
