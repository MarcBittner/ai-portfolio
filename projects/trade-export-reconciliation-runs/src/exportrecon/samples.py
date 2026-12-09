"""Synthetic trade exports with injected breaks. The returned truth comes from the
injector, never from the matcher, so the eval can fail."""

from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta

SYMBOLS = ["ACME", "GLOBX", "INITECH", "UMBRL", "HOOLI", "STARK", "WAYNE", "TYREL"]
BREAKS = ("missing_in_broker", "missing_in_blotter", "duplicate", "quantity", "price")


def _trades(n: int, rng: random.Random) -> list[dict]:
    out = []
    for i in range(1, n + 1):
        out.append({
            "id": i,
            "date": date(2026, 3, 2) + timedelta(days=rng.randrange(20)),
            "symbol": rng.choice(SYMBOLS),
            "side": rng.choice(("BUY", "SELL")),
            "qty": rng.randrange(1, 60) * 100,
            "price": round(rng.uniform(8, 900), 2),
        })
    return out


def _csv(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def _blotter(trades: list[dict]) -> str:
    return _csv(
        ["trade_id", "trade_date", "ticker", "side", "quantity", "price"],
        [[f"T-{t['id']:06d}", t["date"].isoformat(), t["symbol"], t["side"], t["qty"],
          f"{t['price']:.2f}"] for t in trades],
    )


def _broker(trades: list[dict], rng: random.Random, drift: bool) -> str:
    header = ["Exec Ref", "TradeDt", "Instrument", "B/S", "Shares", "Px (USD)"]
    if drift:
        header = ["Exec Ref", "Settle", "Instrument", "B/S", "Shares", "Px (cents)"]
    rows = []
    for t in trades:
        qty = f"{t['qty']:,}"
        if t["side"] == "SELL":
            qty = f"({qty})"
        px = f"${t['price']:,.2f}"
        day = t["date"].strftime("%m/%d/%Y")
        if drift:
            px = str(round(t["price"] * 100))
            day = (t["date"] + timedelta(days=2)).strftime("%d.%m.%y")
        sym = rng.choice((t["symbol"], t["symbol"].lower(), f"{t['symbol']}.N", f" {t['symbol']} "))
        side = rng.choice(("B", "Buy")) if t["side"] == "BUY" else rng.choice(("S", "Sell"))
        rows.append([f"{t['id']:08d}", day, sym, side, qty, px])
    rng.shuffle(rows)
    return _csv(header, rows)


def make(seed: int = 7, n: int = 400, drift: bool = False) -> dict:
    rng = random.Random(seed)
    trades = _trades(n, rng)
    broker = [dict(t) for t in trades]
    k = max(2, n // 80)
    picked = rng.sample(range(n), k * len(BREAKS))
    truth: dict[str, list[str]] = {}
    drop_broker, drop_blotter, dupes = set(), set(), []
    for j, kind in enumerate(BREAKS):
        idx = picked[j * k:(j + 1) * k]
        truth[kind] = sorted(str(trades[i]["id"]) for i in idx)
        for i in idx:
            if kind == "missing_in_broker":
                drop_broker.add(i)
            elif kind == "missing_in_blotter":
                drop_blotter.add(i)
            elif kind == "duplicate":
                dupes.append(dict(broker[i]))
            elif kind == "quantity":
                broker[i]["qty"] += 100
            else:
                broker[i]["price"] = round(broker[i]["price"] * 1.01 + 0.05, 2)
    left = [t for i, t in enumerate(trades) if i not in drop_blotter]
    right = [t for i, t in enumerate(broker) if i not in drop_broker] + dupes
    return {"blotter": _blotter(left), "broker": _broker(right, rng, drift), "truth": truth}
