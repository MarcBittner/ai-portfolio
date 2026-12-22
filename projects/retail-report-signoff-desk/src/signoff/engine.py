"""Tie-out checks and the release gate: a report reaches the client only when every figure ties out and a second
person signs it off."""

from __future__ import annotations

import re
import threading
from datetime import UTC, datetime

from .metrics import DASHBOARD, GLOSSARY, OVERRIDES, TOLERANCE
from .warehouse import BRANDS, RETAILERS, WEEK, build, reload_late_feed

BUILDER = "Alex (built the report)"
REVIEWERS = ("Alex (built the report)", "Sam (second reviewer)", "Jordan (second reviewer)")


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.db = build()
            self.reports = {
                brand: {
                    "status": "draft", "signed_by": None, "published": None, "commentary": "",
                    "sql": {(r, m): OVERRIDES.get((brand, r, m), DASHBOARD[m]) for r in RETAILERS for m in GLOSSARY},
                }
                for brand in BRANDS
            }
            self.log: list[str] = []

    def _report(self, brand: str) -> dict:
        if brand not in self.reports:
            raise KeyError(brand)
        return self.reports[brand]

    def _note(self, text: str) -> None:
        self.log.append(f"{datetime.now(UTC):%H:%M:%S} UTC  {text}")
        del self.log[:-40]

    def _one(self, sql: str, args: list) -> float:
        return self.db.execute(sql, args).fetchone()[0] or 0.0

    def _cause(self, brand: str, retailer: str, metric: str, sql: str) -> str:
        table = "raw_sales" if metric == "shipped_sales" else "raw_media"
        days = int(self._one(f"SELECT count(DISTINCT day) FROM {table} WHERE brand=? AND retailer=?", [brand, retailer]))
        if days < len(WEEK):
            return f"Feed is late: {len(WEEK) - days} of {len(WEEK)} days have not arrived."
        if "ordered_sales" in sql:
            return "Wrong definition: this tile sums ordered sales, the glossary says shipped sales."
        keys = "brand, retailer, day" + (", campaign" if table == "raw_media" else "")
        dupes = int(self._one(
            f"SELECT count(*) FROM (SELECT {keys} FROM {table} WHERE brand=? AND retailer=?"
            f" GROUP BY {keys} HAVING count(*) > 1)", [brand, retailer]))
        if dupes and "raw_" in sql:
            return f"Counted twice: {dupes} rows were sent again and the tile adds both copies."
        return "Figure differs from the retailer total."

    def figures(self, brand: str) -> list[dict]:
        with self.lock:
            report = self._report(brand)
            rows = []
            for (retailer, metric), sql in report["sql"].items():
                shown = round(self._one(sql, [brand, retailer]), 2)
                source = self._one("SELECT value FROM control_totals WHERE brand=? AND retailer=? AND metric=?",
                                   [brand, retailer, metric])
                ok = abs(shown - source) <= TOLERANCE * source
                rows.append({
                    "retailer": retailer, "metric": metric, "name": GLOSSARY[metric]["name"], "shown": shown,
                    "source": source, "diff": round(shown - source, 2), "ok": ok,
                    "cause": "" if ok else self._cause(brand, retailer, metric, sql),
                    "certified": sql == GLOSSARY[metric]["certified"], "sql": sql,
                })
            return rows

    def summary(self) -> list[dict]:
        with self.lock:
            return [{"brand": b, "status": r["status"], "signed_by": r["signed_by"],
                     "failing": sum(not f["ok"] for f in self.figures(b))} for b, r in self.reports.items()]

    def _changed(self, brand: str) -> None:
        report = self._report(brand)
        report.update(status="draft", signed_by=None, published=None)

    def run_checks(self, brand: str) -> dict:
        with self.lock:
            report = self._report(brand)
            failing = sum(not f["ok"] for f in self.figures(brand))
            report.update(status="blocked" if failing else "staged", signed_by=None, published=None)
            self._note(f"{brand}: checks run, {failing} figure(s) do not tie out")
            return {"failing": failing, "status": report["status"]}

    def use_certified(self, brand: str) -> None:
        with self.lock:
            report = self._report(brand)
            report["sql"] = {(r, m): GLOSSARY[m]["certified"] for r, m in report["sql"]}
            self._changed(brand)
            self._note(f"{brand}: every tile repointed to the certified datasets")

    def reload_feed(self, brand: str) -> int:
        with self.lock:
            self._report(brand)
            added = reload_late_feed(self.db, brand)
            if added:
                self._changed(brand)
            self._note(f"{brand}: feed reload added {added} day(s)")
            return added

    def check_text(self, brand: str, text: str) -> list[dict]:
        """Every dollar amount and percentage in the written summary must match a figure on the report."""
        rows = self.figures(brand)
        allowed = [f["shown"] for f in rows]
        ratios = []
        for metric in GLOSSARY:
            allowed.append(sum(f["shown"] for f in rows if f["metric"] == metric))
        for retailer in (*RETAILERS, None):
            picked = [f for f in rows if retailer in (None, f["retailer"])]
            sales = sum(f["shown"] for f in picked if f["metric"] == "shipped_sales")
            spend = sum(f["shown"] for f in picked if f["metric"] == "ad_spend")
            if sales:
                ratios.append(100 * spend / sales)
        found = []
        for m in re.finditer(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?([kKmM]\b)?|(\d+(?:\.\d+)?)\s?%", text):
            if m.group(3):
                places = len(m.group(3).partition(".")[2])
                ok = any(abs(float(m.group(3)) - r) <= 0.5 * 10 ** -places + 1e-9 for r in ratios)
            else:
                digits = m.group(1).replace(",", "")
                unit = {"": 1, "k": 1e3, "m": 1e6}[(m.group(2) or "").lower()]
                step = unit * 10 ** -len(digits.partition(".")[2])
                ok = any(abs(float(digits) * unit - a) <= 0.5 * step + 1e-9 for a in allowed)
            found.append({"text": m.group(0).strip(), "ok": ok})
        return found

    def template_summary(self, brand: str) -> str:
        rows = self.figures(brand)
        sales = sum(f["shown"] for f in rows if f["metric"] == "shipped_sales")
        spend = sum(f["shown"] for f in rows if f["metric"] == "ad_spend")
        top = max((f for f in rows if f["metric"] == "shipped_sales"), key=lambda f: f["shown"])
        return (f"{brand} shipped ${sales:,.0f} across the three retailers this week on ${spend:,.0f} of retail "
                f"media, an ad cost of {100 * spend / sales:.1f}% of sales. {top['retailer']} led with "
                f"${top['shown']:,.0f}.")

    def save_commentary(self, brand: str, text: str) -> list[dict]:
        with self.lock:
            report = self._report(brand)
            if text != report["commentary"]:
                report["commentary"] = text
                if report["status"] in ("signed off", "published"):
                    self._changed(brand)
            return self.check_text(brand, text)

    def sign_off(self, brand: str, reviewer: str) -> None:
        with self.lock:
            report = self._report(brand)
            if reviewer not in REVIEWERS:
                raise Refused("Unknown reviewer.")
            if report["status"] != "staged":
                raise Refused("Only a staged report can be signed off. Run the checks and clear every failure first.")
            if reviewer == BUILDER:
                raise Refused("The person who built a report cannot sign it off.")
            wrong = [n["text"] for n in self.check_text(brand, report["commentary"]) if not n["ok"]]
            if wrong:
                raise Refused(f"The written summary quotes numbers that are not on the report: {', '.join(wrong)}")
            report.update(status="signed off", signed_by=reviewer)
            self._note(f"{brand}: signed off by {reviewer}")

    def publish(self, brand: str) -> None:
        with self.lock:
            report = self._report(brand)
            if report["status"] != "signed off":
                raise Refused("A report needs sign-off before a client can see it.")
            report["status"] = "published"
            report["published"] = {
                "brand": brand, "week": f"{WEEK[0]:%b %d} to {WEEK[-1]:%b %d, %Y}", "signed_by": report["signed_by"],
                "figures": [{k: f[k] for k in ("retailer", "name", "shown")} for f in self.figures(brand)],
                "commentary": report["commentary"],
            }
            self._note(f"{brand}: published to the client view")

    def client_view(self) -> list[dict]:
        with self.lock:
            return [r["published"] for r in self.reports.values() if r["published"]]
