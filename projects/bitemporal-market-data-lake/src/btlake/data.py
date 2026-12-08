"""Synthetic vendor feeds. Every name, price and date is invented."""

import random
from datetime import date, datetime, timedelta

START, END = date(2024, 5, 13), date(2024, 6, 28)
HOLIDAYS = {date(2024, 5, 27), date(2024, 6, 19)}

SECURITIES = [
    {"sec_id": "S1", "name": "Aurex Systems", "ticker": "AURX", "id": "AX0010001", "vendor": "A", "p0": 100.0},
    {"sec_id": "S2", "name": "Blent Materials", "ticker": "BLNT", "id": "BM0020002", "vendor": "B", "p0": 42.0},
    {"sec_id": "S3", "name": "Corvane Energy", "ticker": "CRVN", "id": "CE0030003", "vendor": "A", "p0": 80.0},
    {"sec_id": "S4", "name": "Delta Freight", "ticker": "DLTA", "id": "DF0040004", "vendor": "B", "p0": 25.0},
    {"sec_id": "S5", "name": "Ember Retail", "ticker": "EMBR", "id": "ER0050005", "vendor": "C", "p0": 60.0},
    {"sec_id": "S6", "name": "Fjord Bank", "ticker": "FJRD", "id": "FB0060006", "vendor": "A", "p0": 55.0},
]
FIGI = {"S5": "BBG000EMBR05"}

DATASETS = {
    "A": {"name": "vendor-a-eod", "agent_ok": True, "license": "internal use"},
    "B": {"name": "vendor-b-eod", "agent_ok": True, "license": "internal use"},
    "C": {"name": "vendor-c-quotes", "agent_ok": False,
          "license": "licensed for human research only; no machine redistribution"},
}

CORP_ACTIONS = [
    {"sec_id": "S3", "kind": "split", "effective": "2024-06-03", "ratio": 2.0,
     "known_at": "2024-05-24T22:00:00Z"},
    {"sec_id": "S4", "kind": "delist", "effective": "2024-06-14", "ratio": None,
     "known_at": "2024-06-07T22:00:00Z"},
]
IDENT_CHANGES = [
    {"sec_id": "S6", "old": "FJRD", "new": "FJRX", "effective": "2024-06-10",
     "known_at": "2024-06-03T22:00:00Z"},
]

RESTATED = ("S1", "2024-05-20", 98.40)
LATE_ROW = ("S2", "2024-05-22")
BAD_ROW = ("S4", "2024-05-30")
B_RENAME_FROM = date(2024, 6, 10)
B_DRIFT_DAY = date(2024, 6, 18)
C_OUTAGE_DAY = date(2024, 6, 12)


def bdays() -> list[date]:
    d, out = START, []
    while d <= END:
        if d.weekday() < 5 and d not in HOLIDAYS:
            out.append(d)
        d += timedelta(days=1)
    return out


def truth() -> dict[str, dict[str, float]]:
    """True closes as the vendors report them (split not back-adjusted)."""
    out: dict[str, dict[str, float]] = {}
    split_day = date(2024, 6, 3)
    for s in SECURITIES:
        rng = random.Random(s["sec_id"])
        px, series = s["p0"], {}
        for d in bdays():
            px *= 1 + (rng.random() - 0.5) * 0.04
            if s["sec_id"] == "S3" and d == split_day:
                px /= 2
            if s["sec_id"] == "S4" and d >= date(2024, 6, 14):
                continue
            series[d.isoformat()] = round(px, 2)
        out[s["sec_id"]] = series
    sid, d, v = RESTATED
    out[sid][d] = v
    out["S1"]["2024-05-17"] = 99.00
    out["S1"]["2024-05-21"] = 99.60
    out["S1"]["2024-05-22"] = 101.20
    out["S2"]["2024-05-20"] = 40.00
    out["S2"]["2024-05-22"] = 41.50
    out["S4"]["2024-05-20"] = 25.00
    out["S4"]["2024-05-22"] = 24.00
    out["S5"]["2024-06-04"] = 61.00
    out["S3"]["2024-05-31"] = 84.00
    out["S3"]["2024-06-04"] = 43.50
    return out


def _stamp(d: date) -> str:
    return f"{d.isoformat()}T22:00:00Z"


def feeds() -> list[dict]:
    """Daily vendor batches in vendor formats, with the scripted anomalies."""
    tr = truth()
    by_vendor = {v: [s for s in SECURITIES if s["vendor"] == v] for v in "ABC"}
    ticker_at = {s["sec_id"]: s["ticker"] for s in SECURITIES}
    days = bdays()
    batches = []

    def a_row(sec, d, px):
        return {"symbol": ticker_at[sec["sec_id"]] if not (sec["sec_id"] == "S6" and d >= "2024-06-10")
                else "FJRX", "trade_date": d, "close": f"{px:.2f}"}

    def b_row(sec, d, px, new):
        y, m, dd = d.split("-")
        return {"cusip": sec["id"], "date": f"{m}/{dd}/{y}", ("last_px" if new else "px_last"): f"{px:.2f}"}

    def c_row(sec, d, px):
        return {"figi": FIGI[sec["sec_id"]], "epoch_ms": _epoch_ms(d), "c": px}

    pending_b, pending_c = [], []
    for i, day in enumerate(days):
        d = day.isoformat()
        recv = _stamp(day)
        # vendor A
        rows = [a_row(s, d, tr[s["sec_id"]][d]) for s in by_vendor["A"] if d in tr[s["sec_id"]]]
        if d == "2024-05-20":
            rows[0]["close"] = "100.00"
        if d == "2024-05-21":
            prev = days[i - 1].isoformat()
            rows += [a_row(s, prev, 100.0 if s["sec_id"] == "S1" else tr[s["sec_id"]][prev])
                     for s in by_vendor["A"]]
        if d == "2024-06-03":
            rows.append(a_row(by_vendor["A"][0], "2024-05-20", 98.40))
        batches.append({"vendor": "A", "received_at": recv, "format": "csv-ticker", "rows": rows})
        # vendor B
        new = day >= B_RENAME_FROM
        rows = []
        for s in by_vendor["B"]:
            if d not in tr[s["sec_id"]]:
                continue
            px = tr[s["sec_id"]][d]
            if (s["sec_id"], d) == LATE_ROW:
                pending_b.append((s, d, px))
                continue
            if (s["sec_id"], d) == BAD_ROW:
                pending_b.append((s, d, px))
                px = -1.0
            rows.append(b_row(s, d, px, new))
        if d == "2024-05-28":
            rows += [b_row(s, dd, px, new) for s, dd, px in pending_b if dd == LATE_ROW[1]]
        if d == "2024-05-31":
            rows += [b_row(s, dd, px, new) for s, dd, px in pending_b if dd == BAD_ROW[1]]
        if day == B_DRIFT_DAY:
            rows = [{"cusip": r["cusip"], "date": r["date"], "adj_close_v2": r["last_px"]} for r in rows]
            for s in by_vendor["B"]:
                if d in tr[s["sec_id"]]:
                    pending_b.append((s, d, tr[s["sec_id"]][d]))
        if d == "2024-06-20":
            rows += [b_row(s, dd, px, new) for s, dd, px in pending_b if dd == B_DRIFT_DAY.isoformat()]
        batches.append({"vendor": "B", "received_at": recv, "format": "csv-cusip", "rows": rows})
        # vendor C
        s = by_vendor["C"][0]
        if day == C_OUTAGE_DAY:
            pending_c += [(s, "2024-06-12", tr[s["sec_id"]]["2024-06-12"])]
            batches.append({"vendor": "C", "received_at": recv, "format": "json-figi", "rows": [],
                            "error": "HTTP 503 from vendor, empty payload"})
            continue
        rows = [c_row(s, d, tr[s["sec_id"]][d])]
        if d == "2024-06-14":
            rows += [c_row(s, dd, px) for _, dd, px in pending_c]
        batches.append({"vendor": "C", "received_at": recv, "format": "json-figi", "rows": rows})
    for n, b in enumerate(batches, 1):
        b["batch_id"] = f"b{n:03d}"
    return batches


def _epoch_ms(d: str) -> int:
    return int(datetime.fromisoformat(d + "T21:00:00+00:00").timestamp() * 1000)
