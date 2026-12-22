import hashlib
import json
import threading

from . import model

ROLES = {"scientist": "Partner scientist", "approver": "Partner approver", "vendor": "Vendor support"}
MAY = {
    "run": {"scientist"},
    "review": {"scientist"},
    "train": {"scientist"},
    "promote": {"approver"},
    "see results": {"scientist", "approver"},
}
MAX_DROP = 2.0


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Desk:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.history = model.labelled_set(60, 100, "H")
            self.holdout = model.labelled_set(150, 900, "T")
            self.versions = [{"name": "v1", "weights": model.BASE, "from": "as shipped"}]
            self.candidate = None
            self.audit = []
            self.jobs = []
            for i, engine in enumerate(["pocket", "nucleic", "small", "degrader", "pocket", "nucleic"]):
                self.jobs.append({"id": f"JOB-{101 + i}", "engine": engine, "status": "queued", "rows": []})
            self._run(self.jobs[0], "scientist")

    def allow(self, role: str, action: str):
        if role not in ROLES:
            raise Refused(400, "Unknown role")
        if role not in MAY[action]:
            self.log(role, "refused", action)
            who = " or ".join(ROLES[r] for r in sorted(MAY[action]))
            raise Refused(403, f"{ROLES[role]} may not {action}. That needs: {who}.")

    def log(self, role: str, action: str, detail: str):
        entry = {
            "n": len(self.audit) + 1,
            "who": ROLES[role],
            "action": action,
            "detail": detail,
            "prev": self.audit[-1]["hash"] if self.audit else "",
        }
        entry["hash"] = digest(entry)
        self.audit.append(entry)

    def verify(self) -> dict:
        prev = ""
        for e in self.audit:
            if e["prev"] != prev or e["hash"] != digest({k: v for k, v in e.items() if k != "hash"}):
                return {"intact": False, "broken_at": e["n"], "entries": len(self.audit)}
            prev = e["hash"]
        return {"intact": True, "broken_at": None, "entries": len(self.audit)}

    def tamper(self):
        with self.lock:
            self.audit[0]["detail"] += " (edited afterwards)"

    def live(self) -> dict:
        return self.versions[-1]

    def _run(self, job: dict, role: str):
        seed = int(job["id"].split("-")[1])
        live = self.live()
        rows = model.candidates(job["engine"], 8, seed, job["id"].replace("JOB", "CAND"))
        for row in rows:
            row["score"] = round(model.score(live["weights"], row["features"]), 3)
            row["accepted"] = None
        rows.sort(key=lambda r: -r["score"])
        job.update(status="complete", rows=rows, model=live["name"], gpu_minutes=12 + seed % 7)
        self.log(role, "ran job", f"{job['id']} with model {live['name']}")

    def run_next(self, role: str):
        with self.lock:
            self.allow(role, "run")
            job = next((j for j in self.jobs if j["status"] == "queued"), None)
            if not job:
                raise Refused(409, "No queued jobs. Press Reset sample data to start over.")
            self._run(job, role)
            return job["id"]

    def job(self, job_id: str) -> dict:
        job = next((j for j in self.jobs if j["id"] == job_id), None)
        if not job:
            raise Refused(404, "No such job")
        return job

    def results(self, role: str, job_id: str) -> list[dict]:
        with self.lock:
            self.allow(role, "see results")
            return self.job(job_id)["rows"]

    def review(self, role: str, job_id: str, candidate: str, accepted: bool):
        with self.lock:
            self.allow(role, "review")
            row = next((r for r in self.job(job_id)["rows"] if r["id"] == candidate), None)
            if not row:
                raise Refused(404, "No such candidate")
            row["accepted"] = accepted
            self.log(role, "accepted" if accepted else "rejected", candidate)

    def review_rest(self, role: str, job_id: str):
        with self.lock:
            self.allow(role, "review")
            todo = [r for r in self.job(job_id)["rows"] if r["accepted"] is None]
            for row in todo:
                row["accepted"] = model.scientist_call(row)
            self.log(role, "added sample reviews", f"{len(todo)} rows of {job_id}")

    def reviews(self) -> list[dict]:
        return self.history + [r for j in self.jobs for r in j["rows"] if r["accepted"] is not None]

    def train(self, role: str, only: str | None):
        with self.lock:
            self.allow(role, "train")
            if only is not None and only not in model.ENGINES:
                raise Refused(400, "Unknown engine")
            used = [r for r in self.reviews() if only in (None, r["engine"])]
            live = self.live()
            weights = model.post_train(live["weights"], used)
            report = []
            for key, label in model.ENGINES.items():
                rows = [r for r in self.holdout if r["engine"] == key]
                before = model.agreement(live["weights"], rows)
                after = model.agreement(weights, rows)
                report.append({"engine": label, "live": before, "candidate": after, "ok": after >= before - MAX_DROP})
            worse = [r["engine"] for r in report if not r["ok"]]
            better = sum(r["candidate"] - r["live"] for r in report) > 0
            if worse:
                reason = f"Blocked: {', '.join(worse)} got worse by more than {MAX_DROP:g} points."
            elif not better:
                reason = "Blocked: no better than the live version."
            else:
                reason = "Passed: no engine got worse. A partner approver can promote it."
            scope = model.ENGINES[only] if only else "all engines"
            self.candidate = {
                "name": f"v{len(self.versions) + 1}",
                "weights": weights,
                "from": f"{len(used)} reviews, {scope}",
                "report": report,
                "passed": not worse and better,
                "reason": reason,
                "base": live["name"],
            }
            self.log(role, "post-trained", f"{self.candidate['name']} on {self.candidate['from']}: {reason}")

    def promote(self, role: str):
        with self.lock:
            self.allow(role, "promote")
            c = self.candidate
            if not c or not c["passed"]:
                raise Refused(409, "There is no candidate that passed the check.")
            self.versions.append({k: c[k] for k in ("name", "weights", "from")})
            self.candidate = None
            self.log(role, "promoted", c["name"])

    def receipts(self) -> list[dict]:
        """Everything that is allowed to leave the site. Results are represented only by a digest."""
        return [
            {
                "job": j["id"],
                "engine": model.ENGINES[j["engine"]],
                "model": j["model"],
                "status": j["status"],
                "candidates": len(j["rows"]),
                "gpu_minutes": j["gpu_minutes"],
                "results_sha256": digest([(r["id"], r["score"]) for r in j["rows"]])[:16],
            }
            for j in self.jobs
            if j["status"] == "complete"
        ]

    def overview(self) -> dict:
        with self.lock:
            return {
                "jobs": [
                    {
                        "id": j["id"],
                        "engine": model.ENGINES[j["engine"]],
                        "status": j["status"],
                        "model": j.get("model"),
                        "reviewed": sum(r["accepted"] is not None for r in j["rows"]),
                        "candidates": len(j["rows"]),
                    }
                    for j in self.jobs
                ],
                "live": self.live(),
                "candidate": self.candidate,
                "reviews": len(self.reviews()),
                "receipts": self.receipts(),
                "audit": self.audit[-12:][::-1],
                "audit_entries": len(self.audit),
                "engines": model.ENGINES,
            }
