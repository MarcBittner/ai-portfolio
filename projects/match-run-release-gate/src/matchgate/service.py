"""Shared demo state: the publication history, reviewer decisions, and run results computed from them."""

from __future__ import annotations

import dataclasses
import threading

from . import quality, runs, synth
from .match import Pair
from .store import MasterTable


class Refused(Exception):
    pass


class Service:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.records = synth.build()
        self.by_id = {r.id: r for r in self.records}
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.decisions: dict[tuple[str, str], bool] = {}
            self.table = MasterTable()
            first = runs.execute(runs.PUBLISHED, self.records, {}, {})
            self.history = [(first, self.table.write(first.winners))]
            self.cache: dict[str, runs.Result] = {}

    @property
    def production(self) -> runs.Result:
        return self.history[-1][0]

    def result(self, run_id: str) -> runs.Result:
        if run_id == "published":
            return self.production
        if run_id not in self.cache:
            self.cache[run_id] = runs.execute(runs.RUNS[run_id], self.records, self.production.canonical,
                                              self.decisions)
        return self.cache[run_id]

    def state(self) -> dict:
        with self.lock:
            return {
                "runs": [runs.summary(c) for c in runs.RUNS.values()],
                "publications": [
                    {"run": r.config.id, "title": r.config.title, "snapshot_id": str(snapshot),
                     "profiles": len(set(r.canonical.values()))}
                    for r, snapshot in self.history
                ],
                "current_snapshot": str(self.table.current_snapshot()),
                "records": len(self.records),
                "decisions": len(self.decisions),
            }

    def _pair(self, pair: Pair, linked: bool) -> dict:
        def show(record_id: str) -> dict:
            r = self.by_id[record_id]
            return {"id": r.id, "source": r.source, **r.values}

        return {"a": show(pair.a), "b": show(pair.b), "kind": pair.kind, "score": pair.score, "rule": pair.rule,
                "evidence": pair.evidence, "linked": linked,
                "decision": {True: "same", False: "different", None: None}[self.decisions.get((pair.a, pair.b))]}

    def run_view(self, run_id: str) -> dict:
        with self.lock:
            result, published = self.result(run_id), self.production
            checks = runs.gate(result, published)
            scored = {(p.a, p.b): p for p in result.pairs}
            _, wrong, missed = quality.errors(result.records, result.cluster_of)

            def linked(key: tuple[str, str]) -> bool:
                return result.cluster_of[key[0]] == result.cluster_of[key[1]]

            def listed(keys: set) -> list[dict]:
                known = sorted((k for k in keys if k in scored), key=lambda k: (-scored[k].score, k))
                return [self._pair(scored[k], linked(k)) for k in known[:6]]

            threshold = result.config.threshold
            grey = [p for p in result.pairs
                    if (p.a, p.b) in self.decisions or (p.rule is None and abs(p.score - threshold) <= 2.5)]
            grey.sort(key=lambda p: (abs(p.score - threshold), p.a, p.b))
            return {
                "run": runs.summary(result.config),
                "checks": checks,
                "publishable": all(c["passed"] for c in checks) and run_id != published.config.id,
                "profiles": len(set(result.canonical.values())),
                "metrics": result.metrics,
                "published_metrics": published.metrics,
                "false_links": listed(wrong),
                "missed_links": listed(missed),
                "queue": [self._pair(p, linked((p.a, p.b))) for p in grey[:12]],
                "disagreements": result.disagreements[:10],
            }

    def sweep(self, run_id: str) -> list[dict]:
        with self.lock:
            base = self.result(run_id).config
            out = []
            for threshold in (3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0):
                trial = runs.execute(dataclasses.replace(base, threshold=threshold), self.records,
                                     self.production.canonical, self.decisions)
                by = {(m["kind"], m["segment"]): m for m in trial.metrics}
                out.append({"threshold": threshold, "this_run": threshold == base.threshold,
                            "company": by["company", "all"], "person": by["person", "all"]})
            return out

    def decide(self, a: str, b: str, same: bool) -> None:
        with self.lock:
            x, y = self.by_id.get(a), self.by_id.get(b)
            if x is None or y is None or a == b or x.kind != y.kind:
                raise KeyError("no such pair")
            self.decisions[tuple(sorted((a, b)))] = same
            self.cache.clear()

    def publish(self, run_id: str) -> None:
        with self.lock:
            if run_id == self.production.config.id:
                raise Refused("This run is already in production.")
            result = self.result(run_id)
            failed = [c["check"] for c in runs.gate(result, self.production) if not c["passed"]]
            if failed:
                raise Refused("Not published. Failed checks: " + "; ".join(failed) + ".")
            self.history.append((result, self.table.write(result.winners)))
            self.cache.clear()

    def rollback(self) -> None:
        with self.lock:
            if len(self.history) < 2:
                raise Refused("There is no earlier publication to roll back to.")
            self.history.pop()
            self.table.rollback(self.history[-1][1])
            self.cache.clear()

    def profiles(self, run_id: str, q: str) -> list[dict]:
        with self.lock:
            result = self.result(run_id)
            winners = self.table.read() if run_id == "published" else result.winners
            names = {w["canonical_id"]: w["value"] for w in winners if w["field"] == "name"}
            sizes: dict[str, int] = {}
            for r in result.records:
                sizes[result.canonical[r.id]] = sizes.get(result.canonical[r.id], 0) + 1
            found = [
                {"id": i, "name": n, "records": sizes.get(i, 0),
                 "kind": "company" if i.startswith("ID-C") else "person"}
                for i, n in names.items() if q.lower() in f"{n} {i}".lower()
            ]
            found.sort(key=lambda p: (-p["records"], p["name"] or "", p["id"]))
            return found[:25]

    def profile(self, run_id: str, canonical_id: str) -> dict:
        with self.lock:
            result = self.result(run_id)
            resolved = result.redirects.get(canonical_id, canonical_id)
            winners = self.table.read() if run_id == "published" else result.winners
            mine = {w["field"]: w for w in winners if w["canonical_id"] == resolved}
            if not mine:
                raise KeyError(canonical_id)
            claims = [c for c in result.claims if c["canonical_id"] == resolved]
            records = [r for r in result.records if result.canonical[r.id] == resolved]
            fields = []
            for name in synth.FIELDS[records[0].kind]:
                won = mine.get(name)
                others = [c for c in claims if c["field"] == name and (not won or c["record_id"] != won["record_id"])]
                detail = next((c for c in claims if won and c["field"] == name and c["record_id"] == won["record_id"]),
                              None)
                fields.append({
                    "field": name,
                    "value": won["value"] if won else None,
                    "source": won["source"] if won else None,
                    "record_id": won["record_id"] if won else None,
                    "trust": detail["trust"] if detail else None,
                    "age_days": detail["age_days"] if detail else None,
                    "other_values": [f"{c['value']} ({c['source']})" for c in others if c["value"]],
                })
            return {"id": resolved, "asked_for": canonical_id, "fields": fields,
                    "replaces": sorted(k for k, v in result.redirects.items() if v == resolved),
                    "records": [{"id": r.id, "source": r.source, **r.values} for r in records]}
