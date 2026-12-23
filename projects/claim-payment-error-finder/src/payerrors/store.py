"""The questions the screens ask: the review queue, the holdout check and the recovery leakage."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import joblib

from .data import BATCH, ERROR_NAMES, HOLDOUT, MONTH_NAMES
from .model import reasons
from .sql import EDITS


class Store:
    def __init__(self, folder: Path):
        self.db = str(folder / "claims.db")
        saved = joblib.load(folder / "model.joblib")
        self.model = saved["model"]
        self.index = {claim_id: i for i, claim_id in enumerate(saved["ids"])}
        self.x = saved["x"]
        con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        self.claims = {r["claim_id"]: dict(r) for r in con.execute(
            "SELECT c.*, k.description, k.max_units FROM claims c JOIN codes k USING (proc_code)")}
        self.truth = {r["claim_id"]: {"kind": r["error_type"], "over": r["overpaid"], "firm": r["recovered_by"], "fee": r["fee"]}
                      for r in con.execute("SELECT * FROM audit")}
        con.close()
        self.truth.update(json.loads((folder / "answers.json").read_text()))
        for claim_id, i in self.index.items():
            claim = self.claims[claim_id]
            claim["score"] = float(saved["scores"][i])
            claim["edits"] = [EDITS[k][0] for j, k in enumerate(EDITS) if self.x[i][j]]
        self.months: dict[int, list[dict]] = {}
        for claim in self.claims.values():
            self.months.setdefault(claim["month"], []).append(claim)
        self.decisions: dict[str, str] = {}

    def ranked(self, month: int, method: str) -> list[dict]:
        claims = self.months[month]
        if method == "edits":
            return sorted((c for c in claims if c["edits"]), key=lambda c: (-c["paid"], c["claim_id"]))
        return sorted(claims, key=lambda c: (-c["score"] * c["paid"], c["claim_id"]))

    def outcome(self, claims: list[dict]) -> dict:
        wrong = [c for c in claims if c["claim_id"] in self.truth]
        return {"reviewed": len(claims), "errors": len(wrong), "dollars": round(sum(self.truth[c["claim_id"]]["over"] for c in wrong))}

    def compare(self, months: tuple[int, ...], capacity: int) -> list[dict]:
        out = []
        for method, label in (("model", "Edits and model together"), ("edits", "Payment edits only")):
            parts = [self.outcome(self.ranked(m, method)[:capacity]) for m in months]
            total = {k: sum(p[k] for p in parts) for k in parts[0]}
            total["method"] = label
            total["hit_rate"] = round(100 * total["errors"] / max(total["reviewed"], 1))
            out.append(total)
        return out

    def queue(self, capacity: int, cost: float, unflagged: bool = False, show: int = 25) -> dict:
        ranked = self.ranked(BATCH, "model")
        batch_errors = self.outcome(self.months[BATCH])
        curve = []
        for n in (50, 100, 150, 200, 300, 400, 600, 800, 1200):
            got = self.outcome(ranked[:n])
            curve.append({"capacity": n, "net": round(got["dollars"] - n * cost)})
        top = [c for c in ranked[:capacity] if not (unflagged and c["edits"])]
        stopped = [i for i, d in self.decisions.items() if d == "stop"]
        return {
            "batch": f"{MONTH_NAMES[BATCH - 1]} 2026", "claims": len(ranked), "batch_paid": round(sum(c["paid"] for c in ranked)),
            "errors_in_batch": batch_errors, "compare": self.compare((BATCH,), capacity), "curve": curve,
            "best_capacity": max(curve, key=lambda p: p["net"])["capacity"],
            "stopped": {"claims": len(stopped), "dollars": round(sum(self.claims[i]["paid"] for i in stopped))},
            "rows": [self.row(c) for c in top[:show]],
        }

    def row(self, claim: dict) -> dict:
        return {k: claim[k] for k in ("claim_id", "provider_id", "description", "units", "paid", "edits")} | {
            "risk": round(100 * claim["score"]), "decision": self.decisions.get(claim["claim_id"], "")}

    def detail(self, claim_id: str) -> dict | None:
        claim = self.claims.get(claim_id)
        if not claim or claim["month"] != BATCH:
            return None
        related = [c for c in self.months[BATCH] if c["claim_id"] != claim_id and c["member_id"] == claim["member_id"]
                   and c["provider_id"] == claim["provider_id"] and c["service_date"] == claim["service_date"]]
        return self.row(claim) | {
            "member_id": claim["member_id"], "service_date": claim["service_date"], "modifier": claim["modifier"],
            "proc_code": claim["proc_code"], "contract_rate": claim["contract_rate"],
            "related": [{k: c[k] for k in ("claim_id", "description", "units", "paid", "modifier")} for c in related],
            "reasons": reasons(self.model, self.x[self.index[claim_id]], claim["score"]),
        }

    def check(self, capacity: int) -> dict:
        by_type = []
        stopped = {c["claim_id"] for m in HOLDOUT for c in self.ranked(m, "model")[:capacity]}
        held = [(i, t) for i, t in self.truth.items() if self.claims[i]["month"] in HOLDOUT]
        for kind, name in ERROR_NAMES.items():
            mine = [(i, t) for i, t in held if t["kind"] == kind]
            caught = [(i, t) for i, t in mine if i in stopped]
            by_type.append({"type": name, "errors": len(mine), "caught": len(caught),
                            "dollars": round(sum(t["over"] for _, t in mine)), "caught_dollars": round(sum(t["over"] for _, t in caught))})
        return {"train": "January to September",
                "test": "October and November",
                "compare": self.compare(HOLDOUT, capacity), "by_type": by_type}

    def leakage(self, capacity: int) -> dict:
        stopped = {c["claim_id"] for m in HOLDOUT for c in self.ranked(m, "model")[:capacity]}
        rows = []
        for kind, name in ERROR_NAMES.items():
            mine = [(i, t) for i, t in self.truth.items() if t["kind"] == kind and self.claims[i]["month"] in HOLDOUT]
            fees = sum(t["fee"] for _, t in mine)
            missed = sum(t["over"] for _, t in mine if not t["firm"])
            saved = sum(t["fee"] if t["firm"] else t["over"] for i, t in mine if i in stopped)
            rows.append({"type": name, "overpaid": round(sum(t["over"] for _, t in mine)),
                         "recovered": round(sum(t["over"] for _, t in mine if t["firm"])), "fees": round(fees),
                         "never": round(missed), "leak": round(fees + missed), "avoidable": round(saved)})
        rows.sort(key=lambda r: -r["leak"])
        return {"months": "October and November", "rows": rows,
                "total": {k: sum(r[k] for r in rows) for k in ("overpaid", "recovered", "fees", "never", "leak", "avoidable")}}
