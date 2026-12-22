"""Claims in SQL, a small model registry, the monitoring verdicts and the audit log."""
import hashlib
import json
import sqlite3
from datetime import UTC, datetime

from . import model as m
from .data import FEATURES, MONTHS, TRAIN_MONTH, batch

LIMITS = {"auc_drop": 0.05, "recall_drop": 0.10, "psi": 0.20, "null_rate": 0.05}
NULL_SQL = "SELECT " + ", ".join(f"AVG({f} IS NULL) AS {f}" for f in FEATURES) + " FROM claims WHERE month = ?"
ACTIONS = {"healthy": None, "watch": "accept", "feed": "repair_feed", "rollback": "rollback", "retrain": "retrain"}
TITLES = {"healthy": "Healthy", "watch": "Inputs moved, model still holds", "feed": "Broken data feed",
          "rollback": "Bad model release", "retrain": "The relationship changed"}
ACTION_LABELS = {"accept": "Accept and keep watching", "repair_feed": "Repair feed and rescore",
                 "rollback": "Roll back to 1.0", "retrain": "Train a challenger"}


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        cols = ", ".join(FEATURES)
        self.db.execute(f"CREATE TABLE claims (claim_id TEXT PRIMARY KEY, month TEXT, {cols}, denied INTEGER)")
        self.db.execute("CREATE INDEX claims_month ON claims (month)")
        for month in [TRAIN_MONTH, *MONTHS]:
            self._load(batch(month))
        baseline = self.rows(TRAIN_MONTH)
        # 1.1 is a refresh trained on a window where the feed had dropped prior_auth: the release that goes wrong in November.
        broken = [{**r, "prior_auth": None} for r in baseline]
        self.models = {"1.0": m.train(baseline[:3000]), "1.1": m.train(broken)}
        self.trained_on = {"1.0": f"{TRAIN_MONTH}, 3,000 claims", "1.1": "a refresh window with no authorization flags, 4,000 claims"}
        self.baseline = m.evaluate(self.models["1.0"], baseline[3000:])
        self.serving = {month: "1.1" if month == "2026-11" else "1.0" for month in MONTHS}
        self.resolved: dict[str, str] = {}
        self.challengers: dict[str, dict] = {}
        self.found: dict[str, dict] = {}
        self.log: list[dict] = []

    def _load(self, rows: list[dict]) -> None:
        keys = list(rows[0])
        self.db.executemany(f"INSERT OR REPLACE INTO claims ({', '.join(keys)}) VALUES ({', '.join(':' + k for k in keys)})", rows)

    def rows(self, month: str) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM claims WHERE month = ? ORDER BY claim_id", (month,))]

    def _record(self, month: str, who: str, what: str) -> None:
        previous = self.log[-1]["hash"] if self.log else ""
        entry = {"at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"), "month": month, "who": who, "what": what}
        entry["hash"] = hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()[:16]
        self.log.append(entry)

    def review(self, month: str) -> dict:
        if month not in MONTHS:
            raise KeyError(month)
        version = self.serving[month]
        rows = self.rows(month)
        metrics = m.evaluate(self.models[version], rows)
        nulls = dict(self.db.execute(NULL_SQL, (month,)).fetchone())
        base, now = m.matrix(self.rows(TRAIN_MONTH)), m.matrix(rows)
        fields = [{"field": f, "psi": round(m.psi(base[:, i], now[:, i]), 3), "null_rate": round(nulls[f], 3),
                   "train_mean": round(float(base[:, i].mean()), 2), "month_mean": round(float(now[:, i].mean()), 2)}
                  for i, f in enumerate(FEATURES)]
        dropped = (self.baseline["auc"] - metrics["auc"] > LIMITS["auc_drop"]
                   or self.baseline["recall"] - metrics["recall"] > LIMITS["recall_drop"])
        missing = [f["field"] for f in fields if f["null_rate"] > LIMITS["null_rate"]]
        moved = [f["field"] for f in fields if f["psi"] > LIMITS["psi"]]
        evidence = [f"AUC {metrics['auc']} against {self.baseline['auc']} at release; recall {metrics['recall']} "
                    f"against {self.baseline['recall']}."]
        if dropped and missing:
            cause = "feed"
            share = max(f["null_rate"] for f in fields)
            evidence.append(f"{', '.join(missing)} is empty on {share:.0%} of claims. It was never empty in training.")
            evidence.append("Fix the data, do not retrain: a model trained on this month would learn the fault.")
        elif dropped and version != "1.0" and m.evaluate(self.models["1.0"], rows)["auc"] - metrics["auc"] > LIMITS["auc_drop"]:
            cause = "rollback"
            old = m.evaluate(self.models["1.0"], rows)
            evidence.append(f"Version 1.0 scores AUC {old['auc']} on the same claims. The data is sound; version {version} is not.")
        elif dropped:
            cause = "retrain"
            evidence.append("No field is missing and the previous release is no better: what leads to a denial has changed.")
        elif moved:
            cause = "watch"
            evidence.append(f"{', '.join(moved)} moved (PSI above {LIMITS['psi']}) but performance is inside limits.")
        else:
            cause = "healthy"
            evidence.append("Every field and metric is inside its limit.")
        if month in self.resolved and dropped:
            evidence.append("Still below the release limit after the fix: keep this month under watch.")
        action = None if month in self.resolved else ACTIONS[cause]
        challenger = self.challengers.get(month)
        return {"month": month, "version": version, "metrics": metrics, "fields": fields, "cause": cause, "title": TITLES[cause],
                "evidence": evidence, "action": action, "action_label": ACTION_LABELS.get(action), "resolved": self.resolved.get(month),
                "max_psi": max(f["psi"] for f in fields),
                "challenger": {k: v for k, v in challenger.items() if k != "model"} if challenger else None}

    def act(self, month: str, action: str, who: str) -> dict:
        who = who.strip()
        if not who:
            raise Refused("Type your name first: every action is recorded against a person.")
        before = self.review(month)
        if month in self.resolved:
            raise Refused(f"{month} is already closed.")
        if action != ACTIONS[before["cause"]]:
            self._record(month, who, f"refused '{action}' (finding: {before['title']})")
            raise Refused(f"Refused. The finding for {month} is '{before['title']}', so '{action}' is not the fix.")
        self.found[month] = before
        if action == "accept":
            self.resolved[month] = "Accepted: keep watching"
        elif action == "repair_feed":
            self._load(batch(month, repaired=True))
            self.resolved[month] = "Feed repaired and claims rescored"
        elif action == "rollback":
            self.serving[month] = "1.0"
            self.resolved[month] = "Rolled back to 1.0"
        else:
            rows = self.rows(month)
            candidate = m.train(rows[:2000])
            self.challengers[month] = {"model": candidate, "version": "1.2", "trained_by": who, "tested_on": "2,000 held-out claims",
                                       "current": m.evaluate(self.models[self.serving[month]], rows[2000:]),
                                       "candidate": m.evaluate(candidate, rows[2000:])}
        self._record(month, who, f"{action} (finding: {before['title']})")
        return self.review(month)

    def approve(self, month: str, who: str) -> dict:
        who = who.strip()
        challenger = self.challengers.get(month)
        if not challenger or month in self.resolved:
            raise Refused("There is no challenger waiting for approval.")
        if not who:
            raise Refused("Type your name first: every action is recorded against a person.")
        if who.casefold() == challenger["trained_by"].casefold():
            self._record(month, who, "refused approval: the trainer cannot approve their own model")
            raise Refused("Refused. The person who trained a model cannot approve it. Type a second name.")
        if challenger["candidate"]["auc"] <= challenger["current"]["auc"]:
            raise Refused("Refused. The challenger is not better than the serving model on held-out claims.")
        self.models["1.2"] = challenger["model"]
        self.trained_on["1.2"] = f"{month}, 2,000 claims"
        self.serving[month] = "1.2"
        self.resolved[month] = "Version 1.2 approved and serving"
        self._record(month, who, "approved version 1.2")
        return self.review(month)

    def evidence_pack(self, month: str) -> str:
        r = self.review(month)
        found = self.found.get(month, r)
        lines = [
            f"# Model monitoring evidence: claim denial risk, {month}", "", "All data is invented.", "",
            f"- Version when found: {found['version']} (trained on {self.trained_on[found['version']]})",
            f"- Serving now: {r['version']}",
            f"- Finding: {found['title']}",
            f"- Outcome: {r['resolved'] or 'open'}",
            f"- Limits: AUC drop {LIMITS['auc_drop']}, recall drop {LIMITS['recall_drop']}, PSI {LIMITS['psi']}, "
            f"empty values {LIMITS['null_rate']:.0%}",
            "", "## Performance", "", "| metric | at release | when found | now |", "|---|---|---|---|",
        ]
        lines += [f"| {k} | {self.baseline[k]} | {found['metrics'][k]} | {r['metrics'][k]} |"
                  for k in ("auc", "recall", "flag_rate", "denial_rate")]
        lines += ["", "## Input fields when found", "", "| field | PSI | empty | training mean | month mean |", "|---|---|---|---|---|"]
        lines += [f"| {f['field']} | {f['psi']} | {f['null_rate']:.0%} | {f['train_mean']} | {f['month_mean']} |" for f in found["fields"]]
        lines += ["", "## Why", "", *[f"- {e}" for e in found["evidence"]]]
        lines += ["", "## Data check query", "", "```sql", NULL_SQL.replace("?", f"'{month}'"), "```", "", "## Audit log", ""]
        lines += [f"- {e['at']} {e['who']}: {e['what']} [{e['hash']}]" for e in self.log if e["month"] == month] or ["- no actions yet"]
        return "\n".join(lines) + "\n"
