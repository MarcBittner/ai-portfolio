"""Everything the page shows, worked out once when the app starts. A click only reads it."""

from __future__ import annotations

import csv
import io
import json

from . import explain, method, scores, world
from .cases import CAUSES

STEP_RULES = {
    "before": ["as_reports_add_up"],
    "counting": ["as_reports_add_up", "shoppers_price", "kept_orders", "refunds_to_come", "same_four_weeks"],
    "shelf": ["what_was_on_the_shelf", "normal_week", "same_four_weeks", "could_not_be_bought"],
    "promo": ["promotion_lift", "split_into_steps"],
    "price": ["price_response", "split_into_steps"],
    "demand": ["demand_level", "split_into_steps"],
    "cannot": ["cannot_be_separated"],
    "rest": ["split_into_steps"],
    "after": ["as_reports_add_up"],
}


def _table(db_rows: list, limit: int = 3) -> list:
    return [[str(v) for v in row] for row in db_rows[:limit]]


class Desk:
    def __init__(self) -> None:
        rows, truth = world.month()
        self.names = {sku: name for _, sku, _, name in rows["products"]}
        self.files = [
            {"store": label, "file": table, "rows": len(rows[table]),
             "columns": [c.split()[0] for c in world.TABLES[table].split(", ")][1:],
             "first": _table([r[1:] for r in rows[table]])}
            for label, table in (("online store", "online_sales"), ("online store", "online_stock"),
                                 ("store chain", "chain_daily"), ("video shop", "video_orders"),
                                 ("video shop", "video_refunds"), ("video shop", "video_stock"),
                                 ("price and promotion days", "calendar"))
        ]
        self.counted = json.loads(scores.OUT.read_text()) if scores.OUT.exists() else scores.count()
        self.rules = {r["name"]: r for r in method.rules()}
        db = method.load(rows)
        self.choices = {}
        for choice in method.CHOICES:
            method.run(db, choice)
            result = method.results(db, self.counted[choice]["errors"])["month"]
            self.choices[choice] = self._page(choice, result, scores.planted_loss(truth))
        db.close()

    def _page(self, choice: str, result: dict, true_loss: float) -> dict:
        counted = self.counted[choice]
        parts = result["parts"]
        cannot: dict[str, dict] = {}
        for p in parts:
            if p["why"]:
                why, need = explain.NEEDS[p["why"]]
                group = cannot.setdefault(p["why"], {"why": why, "need": need, "usd": 0.0, "products": []})
                group["usd"] += p["after"] - p["before"]
                group["products"].append(f"{self.names[p['sku']]}, {world.STORES[p['s']]}")
        known = [p for p in parts if not p["why"]]
        total = lambda key: sum(p[key] for p in known)  # noqa: E731
        amount = {s["key"]: s["usd"] for s in result["steps"]}
        orders = [
            ("price before promotion", "price", total("price_if_before_promo"), amount["price"],
             "promotion ended", total("promo_if_after_price"), amount["promo"]),
            ("promotion before demand", "demand", total("demand_if_after_promo"), amount["demand"],
             "promotion ended", total("promo_if_before_demand"), amount["promo"]),
        ]
        return {
            "normal": choice,
            "normal_words": method.CHOICES[choice],
            "sentence": explain.sentence(result),
            "before": result["before"],
            "after": result["after"],
            "steps": [{**s, "rules": STEP_RULES[s["key"]]} for s in result["steps"]],
            "actions": explain.actions(result, self.names),
            "cannot": list(cannot.values()),
            "orders": [
                {"turn": turn, "first": first, "first_usd": a, "first_now": b, "second": second, "second_usd": c,
                 "second_now": d} for turn, first, a, b, second, c, d in orders
            ],
            "stores": [{**s, "store": world.STORES[s["s"]]} for s in result["stores"]],
            "to_come": result["to_come"],
            "products": sorted(
                ({"product": self.names[p["sku"]], "store": world.STORES[p["s"]], "before": p["before"],
                  "after": p["after"], "lost": None if p["why"] else p["lost_after"], "empty_days": p["empty_days"]}
                 for p in parts), key=lambda p: p["after"] - p["before"]),
            "errors": {k: v for k, v in counted["errors"].items() if k not in ("block", "week")},
            "totals": counted["totals"],
            "all_choices": [[words, *(self.counted[k]["totals"][n] for n in ("right", "wrong", "cannot"))]
                            for k, words in method.CHOICES.items()],
            "cases": [{**c, "planted": CAUSES[c["planted"]], "said": CAUSES[c["said"]]
                       if c["said"] != "cannot" else "cannot tell"} for c in counted["table"]],
            "planted_loss": true_loss,
        }

    def csv(self, choice: str) -> str:
        page = self.choices[choice]
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["normal_weeks", "step", "usd", "range_low", "range_high", "rules", "rules_in_words"])
        writer.writerow([page["normal_words"], "last four weeks before, as reported", page["before"], "", "",
                         "as_reports_add_up", self.rules["as_reports_add_up"]["says"]])
        for s in page["steps"]:
            writer.writerow([page["normal_words"], s["label"], s["usd"], "" if s["low"] is None else s["low"],
                             "" if s["high"] is None else s["high"], " ".join(s["rules"]),
                             " ".join(self.rules[r]["says"] for r in s["rules"])])
        writer.writerow([page["normal_words"], "these four weeks, as reported", page["after"], "", "",
                         "as_reports_add_up", self.rules["as_reports_add_up"]["says"]])
        return out.getvalue()
