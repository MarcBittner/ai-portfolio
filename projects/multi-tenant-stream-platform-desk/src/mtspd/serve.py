from mtspd.engine import baseline
from mtspd.sim import WINDOW, stream


def views() -> dict:
    rows = baseline(stream()).out
    wins = sorted({r["win"] for r in rows})
    cur, prev = wins[-2], wins[-3]
    now = wins[-1] + WINDOW
    ml = []
    for r in (x for x in rows if x["win"] == cur):
        p = next((x["n"] for x in rows if x["win"] == prev and x["key"] == r["key"]), 0)
        ml.append({"seller": r["key"], "bids_last_window": r["n"], "bid_value": r["sum"], "bids_previous_window": p,
                   "trend": round(r["n"] / p, 2) if p else None, "freshness_s": now - (cur + WINDOW)})
    product = [{"window_start": w, "bids": sum(r["n"] for r in rows if r["win"] == w), "bid_value": sum(r["sum"] for r in rows if r["win"] == w)} for w in wins]
    return {"ml_feature_rows": sorted(ml, key=lambda r: r["seller"]), "product_dashboard": product,
            "single_source": sum(p["bids"] for p in product if p["window_start"] == cur) == sum(r["bids_last_window"] for r in ml)}
