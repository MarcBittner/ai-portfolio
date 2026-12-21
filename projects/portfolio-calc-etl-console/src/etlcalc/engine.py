from __future__ import annotations

import math
import sqlite3
from typing import Any

from .config import with_overrides
from .feeds import SECTOR_VOL, Feeds, generate


class HaltError(Exception):
    def __init__(self, message: str, rejects: list[dict]):
        super().__init__(message)
        self.rejects = rejects


def transform(feeds: Feeds, cfg: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    t, x = cfg["transform"], cfg["extract"]
    sec_seen: set[str] = set()
    secs: dict[str, dict] = {}
    rejects: list[dict] = []
    for s in feeds.securities:
        if s["id"] in sec_seen:
            rejects.append({"id": s["id"], "feed": "securities", "rule": "duplicate_id", "detail": "second record for the same security dropped"})
            continue
        sec_seen.add(s["id"])
        secs[s["id"]] = s
    held = {h["id"]: h["shares"] for h in feeds.holdings}
    clean = []
    for p in feeds.prices:
        sid, px = p["id"], p["price"]
        if sid not in secs:
            rejects.append({"id": sid, "feed": "prices", "rule": "unknown_security", "detail": "price has no security record"})
        elif px < t["min_price"]:
            rejects.append({"id": sid, "feed": "prices", "rule": "non_positive_price", "detail": f"price {px} below minimum {t['min_price']}"})
        elif p["age_days"] > x["max_price_age_days"]:
            rejects.append({"id": sid, "feed": "prices", "rule": "stale_price", "detail": f"{p['age_days']} days old, limit {x['max_price_age_days']}"})
        elif abs(px / feeds.prior_prices[sid] - 1) > t["max_price_jump"]:
            rejects.append({"id": sid, "feed": "prices", "rule": "price_jump", "detail": f"{px} vs prior {feeds.prior_prices[sid]} (unit error?)"})
        else:
            s = secs[sid]
            clean.append({**s, "price": px, "market_cap": s["shares_out"] * px, "held_shares": held.get(sid, 0)})
    total_in = len(feeds.prices)
    if len(rejects) / max(total_in, 1) > t["reject_rate_halt"]:
        raise HaltError(f"{len(rejects)} of {total_in} price rows rejected, above the {t['reject_rate_halt']:.0%} halt threshold", rejects)
    return clean, rejects


def target_weights(rows: list[dict], e: dict[str, Any]) -> dict[str, float]:
    def z(key: str) -> dict[str, float]:
        vals = [r[key] for r in rows]
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
        return {r["id"]: (r[key] - mu) / sd for r in rows}

    zb, zp = z("book_to_market"), z("profitability")
    raw = {r["id"]: r["market_cap"] * max(0.1, 1 + e["tilt_value"] * zb[r["id"]] + e["tilt_profit"] * zp[r["id"]]) for r in rows}
    total = sum(raw.values())
    w = {k: v / total for k, v in raw.items()}
    cap = e["max_weight"]
    for _ in range(50):
        over = {k for k, v in w.items() if v > cap + 1e-12}
        if not over:
            break
        free = [k for k in w if k not in over and w[k] < cap]
        excess = sum(w[k] - cap for k in over)
        free_total = sum(w[k] for k in free)
        for k in over:
            w[k] = cap
        for k in free:
            w[k] += excess * w[k] / free_total
    return w


def tracking_error(active: dict[str, float], sector: dict[str, str]) -> float:
    ids = list(active)
    var = 0.0
    for a in ids:
        for b in ids:
            va, vb = SECTOR_VOL[sector[a]], SECTOR_VOL[sector[b]]
            rho = 1.0 if a == b else 0.55 if sector[a] == sector[b] else 0.25
            var += active[a] * active[b] * va * vb * rho
    return math.sqrt(max(var, 0.0))


def load(clean: list[dict]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute("create table position (id text primary key, sector text, price real, market_cap real, held_shares integer)")
    db.executemany("insert into position values (?,?,?,?,?)", [(r["id"], r["sector"], r["price"], r["market_cap"], r["held_shares"]) for r in clean])
    return db


def calculate(db: sqlite3.Connection, rows: list[dict], e: dict[str, Any]) -> dict[str, Any]:
    value = e["portfolio_value"]
    (held_value,) = db.execute("select sum(held_shares * price) from position").fetchone()
    (cap_total,) = db.execute("select sum(market_cap) from position").fetchone()
    target = target_weights(rows, e)
    bench = {r["id"]: r["market_cap"] / cap_total for r in rows}
    sector = {r["id"]: r["sector"] for r in rows}
    positions, trades = [], []
    for r in rows:
        cur = r["held_shares"] * r["price"] / held_value
        tw = target[r["id"]]
        drift = cur - tw
        qty = round((tw - cur) * value / r["price"])
        pos = {"id": r["id"], "sector": r["sector"], "price": r["price"], "benchmark": bench[r["id"]], "current": cur, "target": tw, "drift": drift, "trade_shares": qty, "trade_value": qty * r["price"]}
        positions.append(pos)
        if abs(drift) >= e["trade_threshold"] and qty:
            trades.append(pos)
    buys = sum(t["trade_value"] for t in trades if t["trade_value"] > 0)
    sells = -sum(t["trade_value"] for t in trades if t["trade_value"] < 0)
    active = {r["id"]: target[r["id"]] - bench[r["id"]] for r in rows}
    sec_active: dict[str, float] = {}
    for r in rows:
        sec_active[r["sector"]] = sec_active.get(r["sector"], 0.0) + active[r["id"]]
    return {
        "positions": sorted(positions, key=lambda p: -abs(p["drift"])),
        "trades": sorted(trades, key=lambda p: -abs(p["trade_value"])),
        "summary": {
            "securities": len(rows),
            "trades": len(trades),
            "buy_value": buys,
            "sell_value": sells,
            "net_cash": buys - sells,
            "turnover": min(buys, sells) / value,
            "tracking_error": tracking_error(active, sector),
            "max_target_weight": max(target.values()),
            "held_value": held_value,
            "sector_active": sec_active,
        },
    }


def run_checks(names: list[str], rows: list[dict], result: dict[str, Any], rejects: list[dict], e: dict[str, Any], total_prices: int) -> list[dict]:
    pos, s = result["positions"], result["summary"]
    price_rejects = sum(1 for r in rejects if r["feed"] == "prices")
    tol_cash = 0.02 * (s["buy_value"] + s["sell_value"]) + 1
    checks = {
        "weights_sum_to_one": (abs(sum(p["target"] for p in pos) - 1) < 1e-9, f"sum of target weights = {sum(p['target'] for p in pos):.9f}"),
        "no_weight_above_cap": (s["max_target_weight"] <= e["max_weight"] + 1e-9, f"largest {s['max_target_weight']:.4f}, cap {e['max_weight']}"),
        "trades_net_to_zero": (abs(s["net_cash"]) <= tol_cash, f"buys minus sells = {s['net_cash']:,.0f} (rounding allowance {tol_cash:,.0f})"),
        "holdings_reconcile": (abs(sum(p["current"] for p in pos) - 1) < 1e-9, f"current weights sum to {sum(p['current'] for p in pos):.9f}"),
        "rejects_explained": (price_rejects + len(rows) == total_prices, f"{len(rows)} loaded + {price_rejects} rejected = {total_prices} price rows in"),
    }
    return [{"check": n, "ok": checks[n][0], "detail": checks[n][1]} for n in names]


SCENARIOS = {
    "clean": {"label": "Clean month-end feed", "corrupt": False, "overrides": {}},
    "bad_feed": {"label": "Vendor feed with errors", "corrupt": True, "overrides": {}},
    "bad_feed_tolerant": {"label": "Same feed, halt threshold raised to 15%", "corrupt": True, "overrides": {"transform": {"reject_rate_halt": 0.15}}},
    "tight_cap": {"label": "Tighter 3% position cap", "corrupt": False, "overrides": {"engine": {"max_weight": 0.03}}},
}


def run(cfg: dict[str, Any], scenario: str = "clean", overrides: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    sc = SCENARIOS[scenario]
    merged = with_overrides(cfg, {**sc["overrides"], **{k: {**sc["overrides"].get(k, {}), **v} for k, v in (overrides or {}).items()}})
    feeds = generate(merged["universe"]["securities"], merged["universe"]["seed"], sc["corrupt"])
    stages = [{"stage": "extract", "detail": f"{len(feeds.securities)} securities, {len(feeds.prices)} prices, {len(feeds.holdings)} holdings read"}]
    try:
        rows, rejects = transform(feeds, merged)
    except HaltError as exc:
        stages.append({"stage": "transform", "detail": str(exc), "status": "halted"})
        return {"scenario": scenario, "status": "halted", "stages": stages, "rejects": exc.rejects, "reason": str(exc), "config": merged}
    stages.append({"stage": "transform", "detail": f"{len(rows)} rows clean, {len(rejects)} rejected"})
    db = load(rows)
    stages.append({"stage": "load", "detail": f"{len(rows)} positions loaded to the staging table"})
    result = calculate(db, rows, merged["engine"])
    stages.append({"stage": "calculate", "detail": f"{result['summary']['trades']} trades, tracking error {result['summary']['tracking_error']:.2%}"})
    checks = run_checks(merged["checks"], rows, result, rejects, merged["engine"], len(feeds.prices))
    status = "ok" if all(c["ok"] for c in checks) else "checks_failed"
    return {"scenario": scenario, "status": status, "stages": stages, "rejects": rejects, "checks": checks, **result, "config": merged}
