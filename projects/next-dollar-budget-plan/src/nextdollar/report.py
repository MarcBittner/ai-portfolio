"""Puts the table, the finding, the sentence and the SQL behind each figure together."""

import json
from datetime import date

from . import checks, plan, stats, worth
from .data import BRANDS, CHANNELS, LAST_MONTH

CHANNEL_NAMES = {"paid_social": "Paid social", "paid_search": "Paid search", "video": "Video",
                 "marketplace_ads": "Marketplace ads"}
FIGURES = ("spent", "claimed", "added", "cost", "payback")

SPENT = "SELECT month, brand, channel, spend FROM ad_spend WHERE brand = ? AND channel = ? AND month = ?"
EVENTS = """SELECT order_name, source, event_name, event_id, event_time, new_customer FROM events
WHERE brand = ? AND channel = ? AND new_customer ORDER BY event_time, order_name, source"""
MARKET_CLAIM = "SELECT month, brand, claimed_new FROM market_claims WHERE brand = ? AND month = ?"
PAIRS = """SELECT kind, pair,
  SUM(CASE WHEN arm = 'changed' THEN new_customers ELSE -new_customers END) AS customer_difference,
  SUM(CASE WHEN arm = 'changed' THEN spend ELSE -spend END) AS spend_difference,
  MIN(starts) AS starts, MAX(ends) AS ends
FROM region_tests WHERE brand = ? AND channel = ? GROUP BY kind, pair ORDER BY kind DESC, pair"""


def upper(text):
    return text[0].upper() + text[1:]


def money(x):
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def rounded(x):
    return money(round(x, -2))


def likely(low, high):
    if low >= 0:
        return f"likely between {rounded(low)} and {rounded(high)}"
    if high <= 0:
        return f"likely a loss of between {rounded(-high)} and {rounded(-low)}"
    return f"likely between a loss of {rounded(-low)} and a gain of {rounded(high)}"


def months(n):
    return "more than 12 months" if n is None else f"{n} month{'s' if n != 1 else ''}"


def day(d):
    return f"{d.day} {d:%b}"


def why_untested(channel):
    if channel == "marketplace_ads":
        return ("No test: marketplace orders carry no customer that can be matched, so new customers "
                "cannot be counted.")
    return "No regional test has been run for this row, so it keeps its money."


class Report:
    def __init__(self, con):
        self.con = con
        month = LAST_MONTH.isoformat()
        self.counted = json.loads(con.execute("SELECT result FROM counted").fetchone()[0])
        spend = {(b, c): s for b, c, s in
                 con.execute("SELECT brand, channel, spend FROM ad_spend").fetchall()}
        platform, corrected = checks.platform_claim(con), checks.corrected_claim(con)
        curves = worth.curves(con, month)
        market = dict(con.execute("SELECT brand, claimed_new FROM market_claims").fetchall())
        self.rows = {}
        for brand in BRANDS:
            for channel in CHANNELS:
                self.rows[f"{brand}:{channel}"] = self._row(brand, channel, spend, platform, corrected,
                                                           market, curves)
        self.findings = checks.run(con)

    def _row(self, brand, channel, spend, platform, corrected, market, curves):
        pairs = self.con.execute(PAIRS, [brand, channel]).fetchall()
        estimates = {}
        for kind in ("off", "more"):
            found = [p for p in pairs if p[0] == kind]
            if found:
                estimates[kind] = stats.estimate([p[2] for p in found], [float(p[3]) for p in found])
        marketplace = channel == "marketplace_ads"
        key = (brand, channel)
        row = {
            "key": f"{brand}:{channel}", "brand": brand, "channel": channel,
            "name": f"{CHANNEL_NAMES[channel].lower()} for Brand {brand}",
            "spend": spend[key],
            "claimed": market[brand] if marketplace else platform.get(key, 0),
            "claimed_corrected": market[brand] if marketplace else corrected.get(key, 0),
            "curve": curves.get(key, []),
            "avg": estimates.get("off"), "next": estimates.get("more"),
            "weeks": {k: f"{day(s)} to {day(e)} {e.year}" for k, _, _, _, s, e in pairs},
        }
        return row

    def public_row(self, row):
        avg, curve, spend = row["avg"], row["curve"], row["spend"]
        shown = avg is not None and avg.shown
        cost_claimed = spend / row["claimed_corrected"]
        out = {
            "key": row["key"], "brand": f"Brand {row['brand']}", "channel": CHANNEL_NAMES[row["channel"]],
            "spent": spend, "claimed": row["claimed"], "claimed_corrected": row["claimed_corrected"],
            "tested": avg is not None, "shown": shown,
            "why_untested": None if avg else why_untested(row["channel"]),
            "cost_claimed": cost_claimed, "added": None, "cost_added": None, "payback": None,
            "weeks": row["weeks"],
        }
        if avg:
            out["added"] = {"point": avg.point * spend, "low": avg.low * spend, "high": avg.high * spend}
        if shown:
            out["cost_added"] = 1 / avg.point
            out["payback"] = months(worth.payback(curve, 1 / avg.point))
        return out

    def default_move(self):
        tested = [r for r in self.rows.values() if r["avg"] and r["avg"].shown]
        give = min(tested, key=lambda r: r["avg"].point * r["curve"][-1])
        take = max((r for r in tested if r is not give), key=lambda r: r["next"].point * r["curve"][-1])
        top, _ = plan.limit(self.rows, give["key"], take["key"])
        return {"frm": give["key"], "to": take["key"], "dollars": min(40000, int(top // 1000 * 1000))}

    def finding(self):
        if not self.findings:
            return None
        f = self.findings[0]
        examples = []
        for name in f["names"][:3]:
            copies = self.con.execute(
                "SELECT source, event_name, event_id, event_time FROM events WHERE order_name = ? "
                "AND channel = ? ORDER BY source DESC", [name, f["channel"]]).fetchall()
            examples.append({"order": name, "copies": [
                {"source": s, "event_name": n, "event_id": i or "missing",
                 "time": f"{day(t)} {t:%H:%M:%S}"} for s, n, i, t in copies]})
        row = self.rows[f"{f['brand']}:{f['channel']}"]
        return {"kind": f["kind"], "row": row["key"], "name": row["name"], "orders": f["orders"],
                "began": f["began"], "began_words": day(date.fromisoformat(f["began"])) + " 2026",
                "examples": examples}

    def plan(self, settled):
        finding = self.finding()
        return {
            "ready": settled or finding is None,
            "finding": finding,
            "rows": [self.public_row(r) for r in self.rows.values()],
            "default_move": self.default_move(),
            "coverage": self.counted["coverage"],
            "weeks": self.counted["weeks"],
        }

    def move(self, frm, to, dollars, settled):
        result = plan.move(self.rows, frm, to, dollars)
        result["year_words"] = likely(result["year"]["low"], result["year"]["high"])
        result["sentence"] = self.sentence(frm, to, result) if settled or not self.findings else None
        return result

    def sentence(self, frm, to, result):
        parts = []
        if self.findings:
            f = self.findings[0]
            row = self.rows[f"{f['brand']}:{f['channel']}"]
            before = worth.payback(row["curve"], row["spend"] / row["claimed"])
            after = worth.payback(row["curve"], row["spend"] / row["claimed_corrected"])
            parts.append(
                f"{upper(row['name'])} counted {f['orders']:,} orders twice; counted once, the "
                f"customers it claims pay back in {months(after)}, not {before or 'more than 12'}.")
        if not result["dollars"]:
            parts.append("No money is moved yet.")
            return " ".join(parts)
        year = result["year"]
        verb = "adds" if year["point"] >= 0 else "loses"
        parts.append(
            f"Moving {money(result['dollars'])} from {self.rows[frm]['name']} to {self.rows[to]['name']} "
            f"{verb} {rounded(abs(year['point']))} of profit in twelve months, "
            f"{likely(year['low'], year['high'])}.")
        if result["cash_gap"] < 0:
            parts.append(f"It leaves us {rounded(-result['cash_gap'])} short of cash in month "
                         f"{result['cash_gap_month']}.")
        return " ".join(parts)

    def figure(self, key, figure):
        row = self.rows[key]
        brand, channel = row["brand"], row["channel"]
        month = LAST_MONTH.isoformat()
        marketplace = channel == "marketplace_ads"
        why = None
        queries = []
        if figure == "spent":
            queries = [(SPENT, [brand, channel, month])]
        elif figure == "claimed":
            if marketplace:
                queries = [(MARKET_CLAIM, [brand, month])]
            else:
                queries = [(checks.PLATFORM_CLAIM, []), (checks.CORRECTED_CLAIM, []),
                           (EVENTS, [brand, channel])]
        elif figure in ("added", "cost"):
            queries = [(PAIRS, [brand, channel])]
            if figure == "cost":
                queries.insert(0, (SPENT, [brand, channel, month]))
            if row["avg"] is None:
                why = why_untested(channel)
        else:
            queries = [(worth.CURVES, [month, 12])]
            if marketplace:
                why = why_untested(channel)
        blocks = []
        for sql, params in queries:
            cursor = self.con.execute(sql, params)
            columns = [d[0] for d in cursor.description]
            found = cursor.fetchall()
            # Queries that answer for every row at once are cut to this row here.
            if columns[:2] == ["brand", "channel"]:
                found = [r for r in found if r[:2] == (brand, channel)]
            shown = sql
            for p in params:
                shown = shown.replace("?", str(p) if isinstance(p, int) else f"'{p}'", 1)
            blocks.append({"sql": shown.strip(), "columns": columns, "total": len(found),
                           "rows": [[cell(v) for v in r] for r in found[:40]]})
        main = blocks[-1]
        if why and figure != "cost":
            main = main | {"rows": []}
        return {"title": f"{upper(row['name'])}: {figure}", "why_empty": why, "blocks": blocks,
                "sql": "\n\n".join(b["sql"] for b in blocks), "rows": main["rows"]}


def cell(value):
    if value is None:
        return "none"
    if isinstance(value, float):
        return round(value, 2)
    return value if isinstance(value, (int, str, bool)) else str(value)
