"""Ingest, validate and publish, with the automatic fixes and the points where a person is needed."""
from __future__ import annotations

from .feeds import FEEDS, PII, RENAME, row_problem, rows

FAULTS = {
    "none": "Clean batch",
    "throttled": "Transform job throttled",
    "expired_secret": "Source credential expired",
    "bad_rows": "Some rows impossible",
    "new_column": "Source adds a column",
    "renamed_column": "Source renames a column",
    "late": "Feed does not arrive",
}
STEP_MIN = 20
QUARANTINE_LIMIT = 0.25


class Lake:
    def __init__(self) -> None:
        self.clock = 0
        self.batch = 0
        self.incidents: list[dict] = []
        self.feeds = {f: {"table": [], "updated": 0, "days": [], "schema": list(FEEDS[f]["columns"]), "version": 1,
                          "secret_version": 1, "rows_in": 0, "quarantined": [], "held": None, "attempts": 1} for f in FEEDS}
        for _ in range(3):
            self.run()
        self.incidents.clear()

    def run(self, feed: str = "hospital_beds", fault: str = "none") -> list[dict]:
        if feed not in FEEDS or fault not in FAULTS:
            raise KeyError("unknown feed or fault")
        self.batch += 1
        self.clock += STEP_MIN
        opened = []
        for name in FEEDS:
            incident = self._run_feed(name, fault if name == feed else "none")
            if incident:
                self.incidents.insert(0, incident)
                opened.append(incident)
        del self.incidents[30:]
        return opened

    def _run_feed(self, name: str, fault: str) -> dict | None:
        s = self.feeds[name]
        log = [f"ingest {name} batch {self.batch}"]
        s["attempts"] = 1
        if s["held"] and fault == "none":
            return None
        if fault == "late":
            log.append(f"no object in s3://lake-raw/{name}/ for this run; last good table kept")
            return self._incident(name, fault, "needs a person", "Kept the last good table and marked it stale.",
                                  "Call the source owner, then run the next batch.", log)
        batch = rows(name, self.batch)
        action = state = next_step = None
        if fault == "throttled":
            for attempt, wait in enumerate((2, 4), start=1):
                log.append(f"attempt {attempt}: ConcurrentRunsExceededException, retry in {wait}s")
            s["attempts"] = 3
            log.append("attempt 3: transform succeeded")
            state, action = "fixed", "Retried with backoff; the third attempt succeeded."
        elif fault == "expired_secret":
            log.append(f"attempt 1: AccessDenied reading source with secret version {s['secret_version']}")
            s["secret_version"] += 1
            s["attempts"] = 2
            log.append(f"rotated to secret version {s['secret_version']}; attempt 2 succeeded")
            state, action = "fixed", "Rotated the source credential and ran again."
        elif fault == "bad_rows":
            col = RENAME[name][0]
            for row in batch[:3]:
                row[col] = -1
        elif fault == "new_column":
            batch = [{**row, "reported_via": "mobile"} for row in batch]
        elif fault == "renamed_column":
            old, new = RENAME[name]
            batch = [{(new if k == old else k): v for k, v in row.items()} for row in batch]

        seen = list(batch[0])
        missing = [c for c in s["schema"] if c not in seen]
        added = [c for c in seen if c not in s["schema"]]
        if missing:
            s["held"] = {"rows": batch, "missing": missing, "added": added}
            log.append(f"schema check: missing {missing}, unexpected {added}; publish blocked")
            return self._incident(name, fault, "needs a person", "Held the batch. Readers still see the last good table.",
                                  f"Approve the mapping {added[0]} to {missing[0]} if the source confirms the rename.", log)
        if added:
            s["schema"] += added
            s["version"] += 1
            log.append(f"schema check: added nullable column {added} (catalog version {s['version']})")
            state, action = "fixed", f"Added {', '.join(added)} to the catalog as a nullable column."

        good, bad = [], []
        for row in batch:
            why = row_problem(name, row)
            (bad.append({**row, "reason": why}) if why else good.append(row))
        if bad:
            log.append(f"quality check: {len(bad)} of {len(batch)} rows failed")
            if len(bad) / len(batch) > QUARANTINE_LIMIT:
                return self._incident(name, fault, "needs a person", "Too many bad rows; nothing published.",
                                      "Send the source owner the failed rows.", log)
            state, action = "fixed", f"Quarantined {len(bad)} rows and published the other {len(good)}."
        self._publish(name, good, len(batch), bad)
        log.append(f"published {len(good)} rows to lake_curated.{name}")
        return self._incident(name, fault, state, action, next_step, log) if state else None

    def _publish(self, name: str, good: list[dict], rows_in: int, bad: list[dict]) -> None:
        s = self.feeds[name]
        s["table"] = good
        s["updated"] = self.clock
        s["rows_in"] = rows_in
        s["quarantined"] = bad
        s["days"] = (s["days"] + [{"day": f"batch-{self.batch}", "rows": good}])[-7:]

    def _incident(self, feed, fault, state, action, next_step, log) -> dict:
        return {"id": f"INC-{self.batch}-{feed}", "feed": feed, "fault": fault, "title": FAULTS[fault], "state": state,
                "action": action, "next": next_step or "No action needed.", "log": log}

    def approve_mapping(self, feed: str) -> dict:
        s = self.feeds[feed]
        held = s["held"]
        if not held:
            raise KeyError("nothing held for this feed")
        pairs = dict(zip(held["added"], held["missing"], strict=True))
        batch = [{pairs.get(k, k): v for k, v in row.items()} for row in held["rows"]]
        bad = [{**r, "reason": row_problem(feed, r)} for r in batch if row_problem(feed, r)]
        good = [r for r in batch if not row_problem(feed, r)]
        self._publish(feed, good, len(batch), bad)
        s["held"] = None
        s["version"] += 1
        for i in self.incidents:
            if i["feed"] == feed and i["state"] == "needs a person":
                i.update(state="closed by you", next="No action needed.")
                i["log"].append(f"mapping approved {pairs}; published {len(good)} rows")
        return {"published": len(good)}

    def status(self) -> list[dict]:
        out = []
        for name, meta in FEEDS.items():
            s = self.feeds[name]
            age = self.clock - s["updated"]
            state = "held" if s["held"] else "stale" if age > meta["sla_min"] else "behind" if age else "current"
            quality = 100 if not s["rows_in"] else round(100 * (1 - len(s["quarantined"]) / s["rows_in"]))
            out.append({"feed": name, "title": meta["title"], "state": state, "age_min": age, "sla_min": meta["sla_min"],
                        "rows": len(s["table"]), "quarantined": len(s["quarantined"]), "quality": quality,
                        "schema_version": s["version"], "attempts": s["attempts"], "held": bool(s["held"]),
                        "columns": [c for c in s["schema"]], "pii": sorted(PII & set(s["schema"]))})
        return out

    def metrics(self) -> str:
        lines = []
        for f in self.status():
            tag = f'{{feed="{f["feed"]}"}}'
            lines += [f"lake_freshness_minutes{tag} {f['age_min']}", f"lake_quality_percent{tag} {f['quality']}",
                      f"lake_rows_quarantined{tag} {f['quarantined']}", f"lake_schema_version{tag} {f['schema_version']}",
                      f"lake_job_attempts{tag} {f['attempts']}"]
        return "\n".join(lines) + "\n"
