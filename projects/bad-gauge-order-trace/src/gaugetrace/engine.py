"""One question, asked of the tables: which orders does the doubted gauge touch, for a chosen start day."""

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from gaugetrace import app_data, score, search, trace

PLANT_ZONE = ZoneInfo("America/Chicago")
CHECK_NOMINAL_PSI = 100.0
CHOICES = score.CHOICES
CHOICE_NAMES = {
    "last_good": "since its last good calibration",
    "earliest": "since the earliest day the trouble can have begun",
    "likely": "since the most likely day",
}


def utc_midnight(day: date) -> datetime:
    return datetime.combine(day, time(), PLANT_ZONE).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def words(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def many(n: int, noun: str) -> str:
    return f"{n:,} {noun}{'' if n == 1 else 's'}"


class Plant:
    def __init__(self, data: Path):
        self.con = app_data.connect(data)
        self.facts = json.loads((data / "facts.json").read_text())
        gauge, last_good, found_on, certificate, low, uncertainty = self.con.execute(
            "select gauge, last_good_on, found_on, certificate, low_pct, uncertainty_pct from calibration"
        ).fetchone()
        home = self.con.execute(
            "select stand from gauge_log where gauge = ? group by stand order by sum(epoch(to_utc) - epoch(from_utc)) desc",
            [gauge]).fetchone()[0]
        self.paper = {"gauge": gauge, "home_stand": home, "last_good": last_good, "found_on": found_on,
                      "certificate": certificate, "low": low, "uncertainty": uncertainty}

    def series(self):
        """The check piece: this gauge minus the other gauges of the same morning, and the others alone."""
        rows = self.cursor().execute(
            "select day, max(value_psi) filter (gauge = $g), median(value_psi) filter (gauge <> $g) "
            "from check_by_gauge group by day having count(*) filter (gauge = $g) > 0 order by day",
            {"g": self.paper["gauge"]}).fetchall()
        days = [r[0] for r in rows]
        own = np.array([r[1] for r in rows]) / CHECK_NOMINAL_PSI * 100
        others = np.array([r[2] for r in rows]) / CHECK_NOMINAL_PSI * 100
        split = sum(d <= self.paper["last_good"] for d in days)
        diff = own - others
        return days[split:], diff[:split], diff[split:], others[:split], others[split:]

    def cursor(self):
        return self.con.cursor()  # one per request: a DuckDB connection is not shared between threads

    def since(self) -> tuple[search.Verdict, dict]:
        """Run the search now and turn each choice into a start day (None: the gauge is not accused)."""
        days, diff_base, diff, common_base, common = self.series()
        verdict = search.judge(diff_base, diff, common_base, common, self.facts["practice"]["clear"])
        dates = {}
        for choice in CHOICES:
            start = score.start_for(choice, verdict)
            if choice == "last_good" or verdict.kind == "cannot_tell":
                dates[choice] = self.paper["last_good"] + timedelta(1)
            else:
                dates[choice] = None if start is None else days[start]
        return verdict, dates

    def classify(self, since: date | None, join: str = "gauge") -> list[dict]:
        p = self.paper
        return trace.classify(
            self.cursor(), gauge=p["gauge"], home_stand=p["home_stand"],
            since=utc_midnight(since or p["found_on"] + timedelta(1)),
            last_good=utc_midnight(p["last_good"] + timedelta(1)),
            low=p["low"], uncertainty=p["uncertainty"], join=join)

    def run(self, choice: str) -> dict:
        verdict, dates = self.since()
        runs = {c: self.classify(d) for c, d in dates.items()}
        compare = [self.line(c, dates[c], runs[c]) for c in CHOICES]
        rows = runs[choice]
        needed = [r for r in rows if r["category"] == "second_test"]
        orders = group_orders([r for r in needed if r["place"] == "order"])
        shelf = [r for r in needed if r["place"] == "shelf"]
        lost = [r for r in needed if r["place"] == "no_order"]
        delivered = sum(o["delivered"] for o in orders)
        distributors = sum(o["buyer_kind"] == "distributor" for o in orders)
        on_orders = len(needed) - len(shelf) - len(lost)
        count = {c: sum(r["category"] == c for r in rows)
                 for c in ("outside_doubt", "cleared_on_paper", "cleared_by_later_test", "second_test")}
        lives = [(r["serial"], r["life"]) for r in needed]
        return {
            "choice": choice,
            "gauge": self.gauge_text(),
            "sentence": (f"{many(on_orders, 'instrument')} in {many(len(orders), 'order')} "
                         f"need{'s' if on_orders == 1 else ''} a second test; {delivered} of these orders "
                         f"{'is' if delivered == 1 else 'are'} already with the customer."),
            "apart": {"shelf": len(shelf), "no_order": len(lost), "distributor_orders": distributors},
            "shelf_serials": [{"serial": r["serial"], "life": r["life"]} for r in shelf],
            "no_order_serials": [{"serial": r["serial"], "life": r["life"]} for r in lost],
            "orders": orders,
            "whole": {"measured": len(rows), **count},
            "compare": compare,
            "by_stand": self.by_stand(dates["last_good"], runs["last_good"]),
            "day": self.day_text(verdict, dates),
            "reports": {"as_sent": self.facts["reports_sent"],
                        "now": app_data.reports(self.cursor(), "readings", lives)},
            "note": self.note(choice, verdict, dates, orders, len(shelf), len(lost), on_orders, delivered),
        }

    def line(self, choice: str, since: date | None, rows: list[dict]) -> dict:
        needed = [r for r in rows if r["category"] == "second_test"]
        practice = self.facts["practice"]["table"][choice]
        return {
            "choice": choice,
            "name": CHOICE_NAMES[choice],
            "since": words(since) if since else "not accused",
            "instruments": len(needed),
            "orders": len({r["order_no"] for r in needed if r["place"] == "order"}),
            "missed": {k: [practice[k]["missed_bad"], practice[k]["bad_total"]] for k in ("jump", "creep")},
        }

    def by_stand(self, since: date, right: list[dict]) -> dict:
        wrong_join = self.classify(since, join="stand")
        a = {(r["serial"], r["life"]) for r in right if r["category"] == "second_test"}
        b = {(r["serial"], r["life"]) for r in wrong_join if r["category"] == "second_test"}
        return {"wrong": len(b - a), "missed": len(a - b), "stand": self.paper["home_stand"]}

    def gauge_text(self) -> dict:
        p = self.paper
        return {"name": p["gauge"], "last_good": words(p["last_good"]), "found_on": words(p["found_on"]),
                "certificate": p["certificate"], "low": f"{p['low']:.2f}",
                "uncertainty": f"{p['uncertainty']:.2f}"}

    def day_text(self, verdict: search.Verdict, dates: dict) -> str:
        if verdict.kind == "check_piece_changed":
            return ("The check piece reads differently on all gauges at once, so the check piece changed. "
                    "It gives no reason to blame this gauge.")
        if verdict.kind == "cannot_tell":
            return ("Cannot tell from the check piece. Every choice counts from the last good calibration.")
        days = self.series()[0]
        shape = "a slow creep" if verdict.start.shape == "creep" else "a sudden jump"
        return (f"The morning check piece reads lower on this gauge than on the others. It looks like "
                f"{shape}, most likely from {words(dates['likely'])}. It can have begun as early as "
                f"{words(dates['earliest'])} or as late as {words(days[verdict.start.latest])}.")

    def note(self, choice, verdict, dates, orders, shelf, lost, on_orders, delivered) -> str:
        p = self.paper
        sure = {"last_good": "nothing assumed about when it began",
                "earliest": "the early end of the range from the morning check piece",
                "likely": "the best estimate from the morning check piece; it can have begun earlier"}[choice]
        since = dates[choice]
        first = [f"  {o['order_no']}: {many(o['count'], 'instrument')}, {o['customer']}, {o['shipped']}"
                 for o in orders[:10]]
        return "\n".join([
            (f"Reference gauge {p['gauge']} read low by {p['low']:.2f} % of reading "
             f"(uncertainty {p['uncertainty']:.2f}), calibration {p['certificate']} of {words(p['found_on'])}."),
            (f"Counted since {words(since)}: {sure}." if since
             else "The check piece points at itself, not at this gauge."),
            (f"Need a second test: {on_orders} instruments in {len(orders)} orders, {delivered} orders already "
             f"delivered. On the shelf: {shelf}. No order found: {lost}."),
            "Orders first (with the customer, oldest shipment first):", *first,
            f"  and {len(orders) - 10} more orders." if len(orders) > 10 else "",
            ("Not known: the day the gauge went wrong for certain; who holds instruments sold through "
             "distributors; whether any instrument is outside its limit before it is tested again."),
            "Assumed: the gauge was never further off than on the day it was found.",
        ]).replace("\n\n", "\n")

    def order(self, choice: str, order_no: str) -> list[dict] | None:
        _, dates = self.since()
        rows = [r for r in self.classify(dates[choice])
                if r["order_no"] == order_no and r["category"] == "second_test"]
        return [{"serial": r["serial"], "life": r["life"], "model": r["model"]} for r in rows] or None

    def way(self, choice: str, serial: str, life: int) -> dict | None:
        _, dates = self.since()
        row = next((r for r in self.classify(dates[choice]) if (r["serial"], r["life"]) == (serial, life)),
                   None)
        if row is None:
            return None
        cur = self.cursor()
        readings = cur.execute(
            "select r.point_pct, r.gauge_value, r.device_value, m.unit, "
            "(r.device_value - r.gauge_value) / m.range_max * 100, m.limit_pct, m.range_max, r.recorded_unit, "
            "r.clock_ahead_hours from readings r join serials s using (serial) join models m using (model) "
            "where r.test_id = ? order by r.point_pct", [row["test_id"]]).fetchall()
        log = cur.execute(
            "select from_utc, to_utc from gauge_log where gauge = ? and stand = ? and from_utc <= ? "
            "and to_utc > ?", [row["gauge"], row["stand"], row["tested_utc"], row["tested_utc"]]).fetchone()
        line = cur.execute(
            "select l.line_no, o.model, o.qty from shipment_lines l join shipments s using (shipment_id) "
            "join order_lines o on o.order_no = s.order_no and o.line_no = l.line_no "
            "where l.serial = ? and l.life = ?", [serial, life]).fetchone()

        def local(moment):
            local_time = moment.replace(tzinfo=ZoneInfo("UTC")).astimezone(PLANT_ZONE)
            return f"{words(local_time.date())} {local_time:%H:%M}"

        unit = readings[0][3]
        corrected = readings[0][8]
        recorded = readings[0][7]
        low = self.paper["low"] + self.paper["uncertainty"]
        return {
            "serial": serial, "model": row["model"],
            "reading": {
                "tested": local(row["tested_utc"]), "stand": row["stand"], "unit": unit,
                "limit": f"±{row['limit_pct']:g} % of the {readings[0][6]:g} {unit} range",
                "points": [{"point": p, "gauge": f"{g:.3f}", "instrument": f"{d:.3f}",
                            "error": f"{e:+.3f}", "worst": f"{e - low * p / 100:+.3f}"}
                           for p, g, d, _, e, *_ in readings],
                "notes": ([f"Recorded in {recorded}, shown in {unit}."] if recorded != unit else [])
                + (["The test computer's clock was one hour ahead. Corrected."] if corrected else []),
            },
            "gauge": {"name": row["gauge"], "stand": row["stand"], "from": local(log[0]),
                      "to": local(log[1]) if log[1].year == 2026 else "still there"},
            "paper": self.gauge_text(),
            "order": ({"order_no": row["order_no"], "line": line[0] if line else None,
                       "line_text": f"{line[2]} of model {line[1]}" if line else None,
                       "shipment": row["shipment_id"], "shipped": words(row["shipped_on"]) if row["shipped_on"] else None,
                       "delivered": words(row["delivered_on"]) if row["delivered_on"] else None,
                       "customer": row["customer"], "found": row["place"] == "order"}
                      if row["place"] != "shelf" else None),
        }


def group_orders(rows: list[dict]) -> list[dict]:
    orders: dict[str, list[dict]] = {}
    for r in rows:
        orders.setdefault(r["order_no"], []).append(r)
    out = []
    for order_no, items in orders.items():
        shipped = sorted({r["shipped_on"] for r in items if r["shipped_on"]})
        delivered = any(r["delivered_on"] for r in items)
        waiting = len({r["shipment_id"] for r in items if not r["shipped_on"]})
        text = "shipped " + " and ".join(words(d) for d in shipped) if shipped else "not shipped yet"
        if shipped and waiting:
            text += ", the rest not shipped yet"
        out.append({
            "order_no": order_no, "count": len(items), "customer": items[0]["customer"],
            "buyer_kind": items[0]["buyer_kind"],
            "delivered": delivered,
            "state": "with the customer" if delivered else "on the way" if shipped else "not shipped yet",
            "shipped": text,
            "first_shipped": shipped[0].isoformat() if shipped else "9999",
        })
    rank = ("with the customer", "on the way", "not shipped yet")
    return sorted(out, key=lambda o: (rank.index(o["state"]), o["first_shipped"], o["order_no"]))
