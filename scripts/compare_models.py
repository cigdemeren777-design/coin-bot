"""Private, offline replay; emits no live model, orders, or trading instructions."""
import argparse
import datetime
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import geritest as g


def net_pct(gross, fee_bps, spread_bps, slippage_bps):
    fee = fee_bps / 10000
    impact = (spread_bps / 2 + slippage_bps) / 10000
    return ((1 + gross / 100) * (1 - impact) * (1 - fee) / ((1 + impact) * (1 + fee)) - 1) * 100


def _draw_summary(values, costs):
    nets = [net_pct(r, *costs) for r in values]
    n = len(values)
    return {"sinyal": n, "yon_isabet_pct": round(100 * sum(x > 0 for x in values) / n, 4) if n else None,
            "brut_ort_pct": round(sum(values) / n, 5) if n else None,
            "net_ort_pct": round(sum(nets) / n, 5) if n else None,
            "net_pozitif_pct": round(100 * sum(x > 0 for x in nets) / n, 4) if n else None}


def _iso(t):
    return datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).isoformat()


def compare(points, numbers, start, end, costs=(10.0, 5.0, 5.0)):
    """One predeclared cutoff, no selection or retraining on post-cutoff outcomes."""
    if len(costs) != 3 or any(not math.isfinite(c) or not 0 <= c < 10000 for c in costs) or costs[1] / 2 + costs[2] >= 10000:
        raise ValueError("Geçersiz komisyon/spread/slippage")
    if start >= end:
        raise ValueError("Sınama başlangıcı bitişten önce olmalı")
    ordered = sorted(points, key=lambda x: (x["T"], x["s"]))
    dev = g.olgun(ordered, start, g.VADE)
    exit_dev = [x for x in g.olgun(dev, start, g.kesin_cikis_vadesi()) if all(k for k, _ in x["kc"])]
    # Keep identical rows across all four methods; do not require a held-out
    # outcome to leak past the declared end. Exit metric has its own common mask.
    held = g.olgun([x for x in ordered if start <= x["T"] < end], end, g.VADE)
    held_exit = [x for x in g.olgun(held, end, g.kesin_cikis_vadesi()) if all(k for k, _ in x["kc"])]
    if len(dev) < 200 or not held:
        raise ValueError("Öğrenme veya bağımsız sınama için yeterli gözlem yok")
    model = g.model_ogren(dev, numbers)
    g._hazirla(dev, numbers, model)
    exit_rules = {"esit": {"al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}}
    for candidate in g.ADAYLAR:
        rule = g.kurallari_ogren(dev, numbers, model, candidate, "agirlikli", hazirla=False)
        g._cikis_sec(exit_dev, rule, numbers)
        exit_rules[candidate] = rule
    g._hazirla(held, numbers, model)
    result = {}
    for candidate, rule in exit_rules.items():
        triggered = [x for x in held if g._al_karari(x, rule)]
        exits = g._kesin_sonuclari(held_exit, rule, numbers)
        result[candidate] = {
            "al_24s": {**_draw_summary([x["r"] for x in triggered], costs),
                        "sinyal_sikligi_pct": round(len(triggered) / len(held) * 100, 4)},
            "kesin_al": {**_draw_summary([x[1] for x in exits], costs),
                         "cikis": g._cikis_bilgi(g._cikis(rule)),
                         "btc_min": rule["kesin"].get("btc_min"),
                         "kar_zarar_sure": {k: sum(x[0] == k for x in exits) for k in ("HEDEF", "STOP", "SURE")}},
        }
    return {"yontem": "Sabit saatlik kronolojik holdout; sinyal başına net (portföy değil); kapanış fiyatı ve aynı maliyet varsayımları.",
            "bas_utc": _iso(start), "bit_utc": _iso(end),
            "komisyon_bps_tek_yon": costs[0], "spread_bps_tam": costs[1], "kayma_bps_tek_yon": costs[2],
            "egitim_adet_al": len(dev), "egitim_adet_kesin_al": len(exit_dev),
            "egitim_son_al_utc": _iso(dev[-1]["T"]), "egitim_son_kesin_al_utc": _iso(exit_dev[-1]["T"]) if exit_dev else None,
            "sinama_adet_al": len(held), "sinama_adet_kesin_al": len(held_exit),
            "coinler": sorted({x["s"] for x in held}), "adaylar": result}


def _stamp(value):
    d = datetime.datetime.fromisoformat(value)
    if d.tzinfo is None:
        raise argparse.ArgumentTypeError("Saat dilimi belirtilmeli (ör: 2026-10-15T00:00:00Z)")
    return round(d.timestamp() * 1000)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", required=True, type=_stamp)
    p.add_argument("--end", required=True, type=_stamp)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--coins", type=int, default=60)
    p.add_argument("--hours", type=int, default=12000)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--fee-bps", type=float, default=10)
    p.add_argument("--spread-bps", type=float, default=5)
    p.add_argument("--slippage-bps", type=float, default=5)
    args = p.parse_args()
    hist, fear = g.veri_cek(args.coins, args.hours)
    points, numbers = g.noktalari_hesapla(hist, fear, adim=1, is_parcacigi=args.workers)
    result = compare(points, numbers, args.start, args.end, (args.fee_bps, args.spread_bps, args.slippage_bps))
    result["kaynak"] = "Binance Spot OHLCV; liste test tarihinde seçildiği için geçmişte listeden çıkan coinleri kapsamaz."
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
