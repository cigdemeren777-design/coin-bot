"""Compare the pre-fix trainer and v2 on identical hourly archive points and fills."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import geritest
from botlar import icra
from botlar.ortak import Mum

BASELINE = "7901461"


def main(args):
    raw = args.dataset.read_bytes()
    veri = json.loads(gzip.decompress(raw))
    data = {s: {a: [Mum(row) for row in rows] for a, rows in d.items()}
            for s, d in veri["symbols"].items()}
    points, numbers = geritest.noktalari_hesapla(data, [], is_parcacigi=args.workers, adim=1)
    print(f"{len(points)} hourly points", flush=True)
    cost = icra.Kosullar(args.capital, args.stake, args.max_open, args.fee, args.spread, args.slippage)
    new = geritest.analiz(points, numbers, cost)
    start, end = new["oos_bas"], points[-1]["T"]
    development = [dict(x, kc=[out[:2] if x["T"] + geritest.KESIN_VADE * geritest.SAAT <= start
                                else (None, None) for out in x["kc"]])
                   for x in geritest.olgun(points, start, geritest.VADE)]
    with tempfile.TemporaryDirectory() as tmp:
        source = pathlib.Path(tmp) / "baseline.py"
        source.write_bytes(subprocess.check_output(["git", "show", f"{BASELINE}:geritest.py"], cwd=ROOT))
        spec = importlib.util.spec_from_file_location("baseline", source)
        old = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(old)
        old_fit = old.analiz([dict(x) for x in development], numbers)
    oos = [x for x in points if start <= x["T"] <= end]
    old_portfolio = geritest.portfoy_test(oos, numbers, old_fit["kural"], cost, start, end)
    new_portfolio = geritest.portfoy_test(oos, numbers, new["kural"], cost, start, end)
    result = {"dataset_sha256": hashlib.sha256(raw).hexdigest(), "source": veri["source"],
              "archive_count": len(veri["sha256"]), "symbols": sorted(data), "points": len(points),
              "baseline_commit": BASELINE, "cost": geritest.vars_maliyet(cost), "start": start, "end": end,
              "old_rules": {k: old_fit["kural"][k] for k in ("al", "kesin")},
              "new_rules": {k: new["kural"][k] for k in ("al", "kesin")},
              "old": old_portfolio, "new": new_portfolio, "new_oos_candidates": new["bagimsiz"]["adaylar"],
              "walk_forward": [{"start": x["bas"], "end": x["bit"], "al_train": x["egitim"],
                                "kesin_train": x["kesin_egitim"], "kesin": x["kesin"]}
                               for x in new["dogrulama"]["katlar"]],
              "attention": {n: k["!"] for n, k in new["ist"].items() if "!" in k}}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    # Checks API annotations make compact evidence available from restricted networks.
    if args.annotations:
        items = {"summary": {k: v for k, v in result.items() if k not in {"walk_forward", "attention"}},
                 "attention": result["attention"],
                 **{f"fold-{i}": x for i, x in enumerate(result["walk_forward"], 1)}}
        for k, v in items.items():
            print(f"::notice title=results-{k}::{json.dumps(v, separators=(',', ':'))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--capital", type=float, default=10000)
    parser.add_argument("--stake", type=float, default=1000)
    parser.add_argument("--max-open", type=int, default=5)
    parser.add_argument("--fee", type=float, default=10)
    parser.add_argument("--spread", type=float, default=5)
    parser.add_argument("--slippage", type=float, default=5)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--annotations", action="store_true")
    main(parser.parse_args())
