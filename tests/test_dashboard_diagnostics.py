"""Exercise signal diagnostics using the actual HTTP dashboard and /api/state data."""
import json
import shutil
import subprocess
import time
import urllib.request
import unittest

from coinbot.engine import PaperEngine
from coinbot.strategy import Candle, evaluate
import test_service


def bars_at(now, span=.1):
    end = now * 1000 - 1
    return [Candle(end - (300 - i) * 300000 + 1, 100, 100 + span, 100 - span,
                   100, 10, end - (299 - i) * 300000) for i in range(300)]


class DashboardDiagnosticsTests(unittest.TestCase):
    setUp = test_service.ServiceTests.setUp

    def test_dashboard_renders_actual_scanned_blockers(self):
        if not shutil.which("node"):
            self.skipTest("Node.js required")
        now = int(time.time() // 300 * 300)
        bars = bars_at(now, .05)
        engine = PaperEngine(self.store, self.cfg)
        engine.heartbeat("running", time.time(), scan=True)
        engine.process({"BTCUSDT": bars}, now, symbols=["BTCUSDT"])
        with urllib.request.urlopen(self.url) as response:
            dashboard = response.read().decode()
        with urllib.request.urlopen(self.url + "/api/state") as response:
            state = json.load(response)
        pick = state["signals"]["BTCUSDT"]
        self.assertEqual(pick["action"], "no_signal")
        self.assertEqual(pick["diagnosis"]["blockers"],
                         ["score_below_threshold", "atr_out_of_range", "btc_filter"])
        js = dashboard.split("<script>")[1].split("</script>")[0].split("async function refresh()")[0]
        runner = r"""
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const {js,state}=JSON.parse(fs.readFileSync(0,'utf8'));
const nodes={};
const node=id=>nodes[id]??={innerHTML:'',textContent:'',children:[],dataset:{},
  classList:{add(){},remove(){},contains(){return true}},addEventListener(){}};
const ctx={document:{getElementById:node,addEventListener(){},querySelectorAll(){return[]}},
  setInterval(){},ResizeObserver:class{observe(){}},state};
vm.createContext(ctx);
vm.runInContext(js+';render(state)',ctx);
assert.match(nodes.scan.innerHTML,/Puan eşik altında:/);
assert.match(nodes.scan.innerHTML,/ATR/);
assert.match(nodes.scan.innerHTML,/BTC kapanışı/);
assert.match(nodes.signalWhy.textContent,/1 koşulları karşılamadı/);
const original=state.signals.BTCUSDT;
state.config.threshold=95;  // Display the threshold used at evaluation, not the new threshold.
vm.runInContext('render(state)',ctx);
assert.ok(nodes.scan.innerHTML.includes(state.signals.BTCUSDT.score + " / 75"));
state.signals.BTCUSDT={...original,signal:true,action:'stale_quote',score:91,diagnosis:{blockers:[],threshold:75}};
vm.runInContext('render(state)',ctx);
assert.match(nodes.signals.innerHTML,/Sinyal neden oluştu\?/);
assert.match(nodes.signals.innerHTML,/Sanal alım: Fiyat güncel değil/);
state.signals.BTCUSDT={...original,diagnosis:undefined};
vm.runInContext('render(state)',ctx);
assert.match(nodes.scan.innerHTML,/Bu karar için neden kaydı yok/);
state.signals.BTCUSDT={...original,candle:original.candle-300000};
vm.runInContext('render(state)',ctx);
assert.match(nodes.scan.innerHTML,/Eski karar/);
assert.doesNotMatch(nodes.scan.innerHTML,/Puan eşik altında/);
const trade={symbol:'BTCUSDT',entry:100,exit:95,cost:50,pnl:-2.5,opened:state.server_time-600,closed:state.server_time,reason:'stop'};
state.trades=[trade,{...trade,symbol:'ETHUSDT',exit_audit:{
  planned_stop:98,planned_target:104,exit_bid:95,entry_bid:99.9,entry_ask:100,low_bid:95,high_bid:101}}];
vm.runInContext('render(state)',ctx);
assert.match(nodes.exitSummary.textContent,/2 kapanan işlem · Zarar durdur: 2/);
assert.match(nodes.trades.innerHTML,/Ayrıntı kaydı yok/);
assert.match(nodes.trades.innerHTML,/Planlanan seviyenin %3,00 altında/);
assert.match(nodes.trades.innerHTML,/İşlem boyunca gözlenen satış fiyatı/);
"""
        out = subprocess.run(["node", "-e", runner], input=json.dumps({"js": js, "state": state}),
                             text=True, capture_output=True, timeout=10)
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_missing_history_has_a_distinct_reason(self):
        decision = evaluate([], self.cfg)
        self.assertFalse(decision.signal)
        self.assertEqual(decision.diagnosis["blockers"], ["insufficient_history"])

