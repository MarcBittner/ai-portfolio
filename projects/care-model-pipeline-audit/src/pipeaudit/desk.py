"""Audit, consolidation, release gate and production monitoring. Every number is computed from the tables."""

import math
import statistics
from itertools import combinations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import data
from .pipelines import CHOICES, FEATURES, LEGACY, consolidated_sql

KNOWN_STATUS = ("completed", "missed", "cancelled")
BATCHES = (
    {"name": "monday", "seed": 21},
    {"name": "tuesday", "seed": 22, "kg_source": "north"},
    {"name": "wednesday", "seed": 23, "kg_source": "north", "new_status": "no_access"},
)
AUC_FLOOR = 0.72


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.db = data.database()
        self.median = statistics.median(r[0] for r in self.db.execute("SELECT weight FROM episodes WHERE weight IS NOT NULL"))
        self.rules: dict = {}
        self.signed: list[dict] = []
        self.retired = False
        self.model = None
        self.releases: list[dict] = []
        self.batches: list[dict] = []
        self.log: list[str] = []

    def rows(self, sql: str, batch: str) -> dict[int, dict]:
        cur = self.db.execute(sql, {"batch": batch})
        names = [d[0] for d in cur.description]
        return {r[0]: dict(zip(names[1:], r[1:], strict=True)) for r in cur}

    @staticmethod
    def diff(a: dict, b: dict) -> dict:
        out: dict[str, dict] = {}
        for eid, row in a.items():
            for col in row.keys() & b[eid].keys():
                if row[col] != b[eid][col]:
                    d = out.setdefault(col, {"rows": 0, "example": {"episode": eid, "a": row[col], "b": b[eid][col]}})
                    d["rows"] += 1
        return out

    def audit(self) -> dict:
        outputs = {k: self.rows(p["sql"], "history") for k, p in LEGACY.items()}
        total = len(outputs["training_notebook"])
        pairs = []
        for a, b in combinations([k for k, p in LEGACY.items() if p["feeds"]], 2):
            shared = next(iter(outputs[a].values())).keys() & next(iter(outputs[b].values())).keys()
            d = self.diff(outputs[a], outputs[b])
            cells = sum(v["rows"] for v in d.values())
            pairs.append({"a": LEGACY[a]["title"], "b": LEGACY[b]["title"], "rows": total,
                          "same_pct": round(100 * (1 - cells / (total * len(shared))), 1), "differs": d})
        findings = []
        for p in LEGACY.values():
            if p["manual"]:
                findings.append({"kind": "Manual step", "where": p["title"], "what": p["manual"]})
            if not p["feeds"]:
                findings.append({"kind": "Nothing reads it", "where": p["title"], "what": "No model, list or dashboard uses the output."})
        for x in pairs:
            where = f"{x['a']} and {x['b']}"
            if not x["differs"]:
                findings.append({"kind": "Redundant", "where": where, "what": f"Same output on all {total} episodes."})
            elif "training" in x["a"].lower():
                cols = ", ".join(f"{c} on {v['rows']} episodes" for c, v in sorted(x["differs"].items()))
                findings.append({"kind": "Training and serving differ", "where": where, "what": cols})
        return {"episodes": total, "findings": findings, "pairs": pairs,
                "pipelines": [{k: v for k, v in p.items() if k != "sql"} | {"key": key, "sql": p["sql"]} for key, p in LEGACY.items()]}

    def parity(self) -> dict:
        ready = all(c in self.rules for c in CHOICES)
        out = {"ready": ready, "choices": CHOICES, "rules": self.rules, "signed": self.signed, "retired": self.retired,
               "sql": consolidated_sql(self.rules, self.median), "against": []}
        if not ready:
            return out
        new = self.rows(out["sql"], "history")
        for p in LEGACY.values():
            if p["feeds"]:
                old = self.rows(p["sql"], "history")
                diffs = self.diff(old, new)
                unexplained = [c for c in diffs if c not in CHOICES]
                out["against"].append({"title": p["title"], "differs": diffs, "unexplained": unexplained})
        return out

    def decide(self, column: str, option: str, who: str) -> None:
        if self.retired:
            raise Refused("The old pipelines are already retired. Start over to choose again.")
        if column not in CHOICES or option not in CHOICES[column]["options"]:
            raise Refused("Unknown rule.")
        if not who.strip():
            raise Refused("Type your name: a rule change needs someone who decided it.")
        self.rules[column] = option
        self.signed = [s for s in self.signed if s["column"] != column]
        self.signed.append({"column": column, "choice": CHOICES[column]["options"][option], "who": who.strip()})

    def retire(self) -> None:
        p = self.parity()
        if not p["ready"]:
            raise Refused("Decide both rules first: the old pipelines disagree and one answer must win.")
        if any(a["unexplained"] for a in p["against"]):
            raise Refused("A column differs that no decision covers.")
        self.retired = True
        self.golden = self.rows(p["sql"], "history")
        self.log.append("Four pipelines replaced by one. Every changed column is tied to a signed decision.")

    def matrix(self, batch: str, rules: dict | None = None):
        rows = self.rows(consolidated_sql(self.rules if rules is None else rules, self.median), batch)
        x = np.array([[r[f] for f in FEATURES] for r in rows.values()], dtype=float)
        y = dict(self.db.execute("SELECT episode_id, hospitalized FROM episodes WHERE batch = ?", (batch,)))
        return list(rows), x, np.array([y[i] for i in rows])

    def checks(self, batch: str) -> list[dict]:
        q = self.db.execute
        n = q("SELECT COUNT(*) FROM episodes WHERE batch = ?", (batch,)).fetchone()[0]
        out = []
        first = q("SELECT MIN(episode_id) FROM episodes WHERE batch = ?", (batch,)).fetchone()[0]
        kg = [r["source"] for r in self.rules.get("kg_sources", []) if first >= r["from_episode"]]
        for source, light in q("SELECT source, AVG(CASE WHEN weight < 100 THEN 1.0 ELSE 0 END) FROM episodes "
                               "WHERE batch = ? AND weight IS NOT NULL GROUP BY source ORDER BY source", (batch,)).fetchall():
            bad = light > 0.2 and source not in kg
            out.append({"name": f"Weights from {source} look like pounds", "ok": not bad,
                        "detail": f"{light:.0%} of raw weights are under 100" + (", converted from kg" if source in kg else ""),
                        "cause": {"type": "kg", "source": source} if bad else None})
        mapped = self.rules.get("status_as_missed", [])
        for status, count in q("SELECT v.status, COUNT(*) FROM visits v JOIN episodes e USING(episode_id) WHERE e.batch = ? "
                               "GROUP BY v.status", (batch,)).fetchall():
            if status not in KNOWN_STATUS:
                ok = status in mapped
                out.append({"name": f"Visit status '{status}' is mapped", "ok": ok, "detail": f"{count} visits",
                            "cause": None if ok else {"type": "status", "status": status}})
        if self.model is not None:
            base, new = (self.model.predict_proba(self.matrix(b)[1])[:, 1] for b in ("history", batch))
            score = self.psi(base, new)
            detail = f"PSI {score:.3f} on {n} episodes, limit 0.2"
            out.append({"name": "Risk scores look like training", "ok": score < 0.2, "detail": detail, "cause": None})
        return out

    @staticmethod
    def psi(base, new) -> float:
        edges = np.quantile(base, [0.2, 0.4, 0.6, 0.8])
        a, b = (np.bincount(np.searchsorted(edges, v), minlength=5) / len(v) for v in (base, new))
        return float(sum((q - p) * math.log(max(q, 1e-4) / max(p, 1e-4)) for p, q in zip(a, b, strict=True)))

    def suite(self) -> tuple[list[dict], object]:
        _, x, y = self.matrix("history")
        cut = 1100
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(x[:cut], y[:cut])
        auc = float(roc_auc_score(y[cut:], model.predict_proba(x[cut:])[:, 1]))
        tests = [{"name": "Accuracy on held-out episodes", "ok": auc >= AUC_FLOOR, "detail": f"AUC {auc:.3f}, floor {AUC_FLOOR}"}]
        moved = sum(v["rows"] for v in self.diff(self.golden, self.rows(consolidated_sql(self.rules, self.median), "history")).values())
        tests.append({"name": "Features signed off at retirement are unchanged", "ok": not moved,
                      "detail": f"{moved} cells differ on {len(x)} episodes"})
        blanks = x[:, FEATURES.index("weight_lb")].min()
        detail = f"lowest weight {blanks:.0f} lb"
        tests.append({"name": "No impossible weight reaches the model", "ok": bool(blanks >= 60), "detail": detail})
        for b in self.batches:
            bad = [c["name"] for c in self.checks(b["name"]) if not c["ok"]]
            detail = "; ".join(bad) or "clean"
            tests.append({"name": f"{b['name'].title()}'s batch passes its data checks", "ok": not bad, "detail": detail})
        return tests, model

    def release(self, who: str) -> dict:
        if not self.retired:
            raise Refused("Retire the old pipelines first: a release is built from the one consolidated pipeline.")
        if not who.strip():
            raise Refused("Type your name: a release is signed.")
        tests, model = self.suite()
        passed = all(t["ok"] for t in tests)
        rec = {"version": sum(r["deployed"] for r in self.releases) + 1 if passed else None, "deployed": passed, "who": who.strip(),
               "tests": tests}
        self.releases.append(rec)
        if passed:
            self.model = model
            for b in self.batches:
                if b["state"] == "held":
                    b["state"] = "scored"
                    b["high"] = self.high_risk(b["name"])
            self.log.append(f"Version {rec['version']} deployed by {rec['who']} after {len(tests)} regression tests.")
        else:
            self.log.append("Release blocked: " + "; ".join(t["name"] for t in tests if not t["ok"]))
        return rec

    def high_risk(self, batch: str) -> int:
        return int((self.model.predict_proba(self.matrix(batch)[1])[:, 1] >= 0.35).sum())

    def next_batch(self) -> dict:
        if self.model is None:
            raise Refused("Deploy a release first: there is no model in production.")
        if any(b["state"] == "held" for b in self.batches):
            raise Refused("A batch is still held. Fix its cause and release again.")
        if len(self.batches) == len(BATCHES):
            raise Refused("No more batches. Start over to replay the week.")
        spec = dict(BATCHES[len(self.batches)])
        name, seed = spec.pop("name"), spec.pop("seed")
        data.add_batch(self.db, name, 240, seed, **spec)
        bad = [c for c in self.checks(name) if not c["ok"]]
        b = {"name": name, "state": "held" if bad else "scored", "high": None if bad else self.high_risk(name)}
        self.batches.append(b)
        self.log.append(f"{name.title()}: " + ("held, not scored: " + "; ".join(c["name"] for c in bad) if bad else "scored."))
        return b

    def fix(self, kind: str, value: str, who: str) -> None:
        if not who.strip():
            raise Refused("Type your name: a fix is signed.")
        causes = [c["cause"] for b in self.batches if b["state"] == "held" for c in self.checks(b["name"]) if c["cause"]]
        want = {"type": kind, "source" if kind == "kg" else "status": value}
        if want not in causes:
            raise Refused("No held batch has that fault.")
        if kind == "kg":
            first = next(b["name"] for b in self.batches if b["state"] == "held")
            start = self.db.execute("SELECT MIN(episode_id) FROM episodes WHERE batch = ?", (first,)).fetchone()[0]
            self.rules["kg_sources"] = [*self.rules.get("kg_sources", []), {"source": value, "from_episode": start}]
        else:
            self.rules["status_as_missed"] = [*self.rules.get("status_as_missed", []), value]
        self.log.append(f"Rule added by {who.strip()}: " + (f"weights from {value} are kilograms." if kind == "kg"
                        else f"status '{value}' counts as missed.") + " Not live until a release passes.")

    def production(self) -> dict:
        batches = [b | {"checks": self.checks(b["name"])} for b in self.batches]
        return {"batches": batches, "releases": self.releases, "log": self.log, "live": self.model is not None,
                "version": sum(r["deployed"] for r in self.releases)}

    def runbook(self) -> str:
        lines = ["# Runbook: home health hospitalization risk pipeline", "", "## Feature query", "", "```sql",
                 consolidated_sql(self.rules, self.median), "```", "", "## Signed decisions", ""]
        lines += [f"- {s['column']}: {s['choice']} ({s['who']})" for s in self.signed] or ["- none yet"]
        lines += ["", "## History", ""] + ([f"- {m}" for m in self.log] or ["- nothing yet"])
        lines += ["", "## When a batch is held", "", "1. Read the failed check: it names the source or status code.",
                  "2. Add the rule that handles it.", "3. Release. Every regression test must pass before the new version is live."]
        return "\n".join(lines) + "\n"
