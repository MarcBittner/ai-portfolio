import copy
import hashlib
import json
import threading
from datetime import date, timedelta

from . import seed
from .controls import BY_ID, run_controls
from .scanner import parse_trivy, to_trivy

ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Desk:
    def __init__(self, today: date | None = None):
        self.lock = threading.Lock()
        self.fixed_today = today
        self.reset()

    @property
    def today(self) -> date:
        return self.fixed_today or date.today()

    def reset(self) -> None:
        self.state = {}
        for c in seed.customers():
            last = self.today - timedelta(days=c.pop("last_assessed_days_ago"))
            vulns = c.pop("vulns")
            history = c.pop("history")
            entry = {**c, "last": last, "report": to_trivy(c["image"], vulns), "findings": {}, "runs": []}
            entry["seed_first_seen"] = {k: self.today - timedelta(days=d) for k, d in history.items()}
            self.state[c["id"]] = entry
            for key, item in self._observe(entry)[0].items():
                if item["vuln_id"] in history or key in history:
                    entry["findings"][key] = self._new(entry, item, last)

    def _observe(self, c: dict) -> tuple[dict, list[dict]]:
        controls = run_controls(c["resources"])
        seen = {}
        for r in controls:
            for name in r["failed"]:
                control = BY_ID[r["id"]]
                seen[f"{control.id}:{name}"] = {"source": "control test", "control": control.id, "asset": name, "title": control.title,
                                                "severity": control.severity, "fix": control.remediation, "vuln_id": ""}
        for v in parse_trivy(c["report"]):
            fix = f"Upgrade {v['package']} to {v['fixed']}." if v["fixed"] else "No fixed version yet: record a compensating control."
            seen[f"{v['vuln_id']}:{v['package']}:{v['target']}"] = {
                "source": "scanner", "control": "", "asset": f"{v['target']} · {v['package']} {v['installed']}", "title": v["title"],
                "severity": v["severity"], "fix": fix, "vuln_id": v["vuln_id"], "fixed": v["fixed"], "package": v["package"]}
        return seen, controls

    def _new(self, c: dict, item: dict, first_seen: date) -> dict:
        return {**item, "first_seen": first_seen, "due": first_seen + timedelta(days=c["fix_days"][item["severity"]]),
                "status": "open", "closed_on": None, "ticket": None, "fix_applied": False}

    def assess(self, cid: str) -> dict:
        c = self.state[cid]
        seen, controls = self._observe(c)
        new = closed = 0
        for key, item in seen.items():
            old = c["findings"].get(key)
            if old is None or old["status"] == "closed":
                c["findings"][key] = self._new(c, item, self.today)
                new += 1
            else:
                old.update(item, fix_applied=False)
                old["due"] = old["first_seen"] + timedelta(days=c["fix_days"][item["severity"]])
        for key, f in c["findings"].items():
            if key not in seen and f["status"] == "open":
                f.update(status="closed", closed_on=self.today)
                closed += 1
        c["last"] = self.today
        evidence = {"controls": controls, "scanner_report": c["report"]}
        run = {"number": len(c["runs"]) + 1, "date": self.today.isoformat(), "new": new, "closed_by_retest": closed,
               "controls_passed": sum(r["status"] == "pass" for r in controls), "controls_failed": sum(r["status"] == "fail" for r in controls),
               "evidence_sha256": digest(evidence), "controls": controls}
        c["runs"].append(run)
        return run

    def upload(self, cid: str, report: object) -> None:
        parse_trivy(report)
        self.state[cid]["report"] = report

    def apply_fix(self, cid: str, key: str) -> None:
        """Changes the environment, not the finding: only the next assessment can close it."""
        c = self.state[cid]
        f = c["findings"][key]
        if f["status"] != "open":
            raise ValueError("This finding is already closed.")
        if f["source"] == "control test":
            for r in c["resources"]:
                if r["name"] == f["asset"] and r["kind"] == BY_ID[f["control"]].kind:
                    r.update(BY_ID[f["control"]].fix)
        else:
            if not f["fixed"]:
                raise ValueError("No fixed version exists yet, so there is nothing to upgrade to.")
            report = copy.deepcopy(c["report"])
            for result in report["Results"]:
                result["Vulnerabilities"] = [v for v in result.get("Vulnerabilities") or []
                                             if not (v["VulnerabilityID"] == f["vuln_id"] and v["PkgName"] == f["package"])]
            c["report"] = report
        f["fix_applied"] = True

    def ticket(self, cid: str, key: str) -> dict:
        c = self.state[cid]
        f = c["findings"][key]
        if not f["ticket"]:
            number = 1 + sum(bool(x["ticket"]) for cust in self.state.values() for x in cust["findings"].values())
            f["ticket"] = f"SEC-{100 + number}"
        return {"key": f["ticket"], "summary": f"[{f['severity'].upper()}] {c['name']}: {f['title']}", "due_date": f["due"].isoformat(),
                "priority": f["severity"], "description": f"Asset: {f['asset']}\nRemediation: {f['fix']}\nClose only after a passing retest.",
                "labels": ["vulnerability-assessment", *[x.lower().replace(" ", "") for x in c["frameworks"]]]}

    def _finding(self, key: str, f: dict) -> dict:
        overdue = f["status"] == "open" and f["due"] < self.today
        out = {k: f[k] for k in ("source", "control", "asset", "title", "severity", "fix", "status", "ticket", "fix_applied")}
        out.update(key=key, first_seen=f["first_seen"].isoformat(), due=f["due"].isoformat(), overdue=overdue,
                   closed_on=f["closed_on"].isoformat() if f["closed_on"] else None,
                   frameworks=BY_ID[f["control"]].frameworks if f["control"] else {})
        return out

    def summary(self, cid: str) -> dict:
        c = self.state[cid]
        next_due = c["last"] + timedelta(days=c["every_days"])
        days = (next_due - self.today).days
        findings = [self._finding(k, f) for k, f in c["findings"].items()]
        return {"id": cid, "name": c["name"], "platform": c["platform"], "frameworks": c["frameworks"], "every_days": c["every_days"],
                "fix_days": c["fix_days"], "last": c["last"].isoformat(), "next_due": next_due.isoformat(), "days_to_due": days,
                "status": "overdue" if days < 0 else "due soon" if days <= 7 else "on schedule",
                "open": sum(f["status"] == "open" for f in findings), "past_fix_date": sum(f["overdue"] for f in findings)}

    def detail(self, cid: str) -> dict:
        c = self.state[cid]
        findings = sorted((self._finding(k, f) for k, f in c["findings"].items()),
                          key=lambda f: (f["status"] != "open", ORDER[f["severity"]], f["due"]))
        return {**self.summary(cid), "findings": findings, "run": c["runs"][-1] if c["runs"] else None, "image": c["image"]}

    def report(self, cid: str) -> str:
        c = self.state[cid]
        if not c["runs"]:
            raise ValueError("Run an assessment first: the report quotes its test evidence.")
        d = self.detail(cid)
        run = d["run"]
        open_ = [f for f in d["findings"] if f["status"] == "open"]
        closed = [f for f in d["findings"] if f["status"] == "closed"]
        lines = [f"# Vulnerability assessment: {d['name']}", "",
                 f"Date {run['date']} · run {run['number']} · {d['platform']} · {', '.join(d['frameworks'])}",
                 f"Contract: assess every {d['every_days']} days; fix critical in {d['fix_days']['critical']}, high in {d['fix_days']['high']}, "
                 f"medium in {d['fix_days']['medium']} days. Next assessment due {d['next_due']}.", "",
                 "## Summary for the SecOps team",
                 f"- {len(open_)} open findings, {sum(f['overdue'] for f in open_)} past the contract fix date.",
                 f"- {run['new']} new in this run, {run['closed_by_retest']} closed by retest.",
                 f"- Control tests: {run['controls_passed']} passed, {run['controls_failed']} failed.", "",
                 "## Control tests", "| Test | Control | Result | Failed on | " + " | ".join(d["frameworks"]) + " |",
                 "|---|---|---|---|" + "---|" * len(d["frameworks"])]
        for r in run["controls"]:
            lines.append(f"| {r['id']} | {r['title']} | {r['status']} | {', '.join(r['failed']) or '-'} | "
                         + " | ".join(r["frameworks"].get(x, "-") for x in d["frameworks"]) + " |")
        lines += ["", "## Open findings"]
        lines += [f"- {f['severity'].upper()}{' PAST FIX DATE' if f['overdue'] else ''}: {f['title']} ({f['asset']}). "
                  f"Due {f['due']}. Ticket {f['ticket'] or 'not raised'}. {f['fix']}" for f in open_] or ["- None."]
        lines += ["", "## Closed by retest"]
        lines += [f"- {f['title']} ({f['asset']}): first seen {f['first_seen']}, passed retest {f['closed_on']}." for f in closed] or ["- None."]
        lines += ["", "## Evidence", f"SHA-256 of the tested settings and the scanner report: `{run['evidence_sha256']}`"]
        return "\n".join(lines) + "\n"
