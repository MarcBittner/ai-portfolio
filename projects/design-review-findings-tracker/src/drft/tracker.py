"""Finding lifecycle. Every state change is decided here; a model or agent can only propose one."""
import itertools
from datetime import date, timedelta

from drft import review

SLA_DAYS = {"high": 14, "medium": 45}
MAX_ACCEPT_DAYS = 90
ACCEPTORS = {"high": {"head of security"}, "medium": {"head of security", "engineering director"}}


class Refused(ValueError):
    pass


class Tracker:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.today = date(2026, 1, 5)
        self.findings: dict[str, dict] = {}
        self.audit: list[dict] = []
        self._ids = itertools.count(1)

    def _log(self, fid: str, who: str, what: str) -> None:
        self.audit.append({"day": self.today.isoformat(), "finding": fid, "who": who, "what": what})
        del self.audit[:-200]

    def get(self, fid: str) -> dict:
        if fid not in self.findings:
            raise Refused("unknown finding")
        return self.findings[fid]

    def file(self, design: str, text: str) -> list[str]:
        """Turn each open gap into a finding; filing the same design twice adds nothing."""
        made = []
        for g in review.review(text):
            if g["state"] != "gap" or any(f["design"] == design and f["threat"] == g["id"] for f in self.findings.values()):
                continue
            if len(self.findings) >= 100:
                raise Refused("the demo holds 100 findings; press Reset")
            fid = f"F-{next(self._ids):03d}"
            self.findings[fid] = {"id": fid, "design": design, "threat": g["id"], "title": g["title"], "severity": g["severity"],
                                  "owner": g["owner"], "fix": g["fix"], "impact": g["impact"], "evidence": g["trigger"],
                                  "opened": self.today.isoformat(), "due": (self.today + timedelta(SLA_DAYS[g["severity"]])).isoformat(),
                                  "status": "open", "closed_by": "", "accepted_until": "", "reason": ""}
            self._log(fid, "reviewer", f"opened from design '{design}', owner {g['owner']}")
            made.append(fid)
        return made

    def retest(self, fid: str, revised: str) -> dict:
        f = self.get(fid)
        if f["status"] == "verified":
            raise Refused("already verified")
        hit = next((g for g in review.review(revised) if g["id"] == f["threat"]), None)
        if not hit or hit["state"] != "addressed":
            raise Refused("retest failed: the revised design still has to mention the surface and state a control for it")
        f.update(status="verified", closed_by=hit["control"], accepted_until="", reason="")
        self._log(fid, "retest", f"verified by: {hit['control']}")
        return f

    def accept(self, fid: str, approver: str, reason: str, days: int) -> dict:
        f = self.get(fid)
        if f["status"] == "verified":
            raise Refused("already verified")
        if approver.strip().lower() not in ACCEPTORS[f["severity"]]:
            raise Refused(f"a {f['severity']} risk can only be accepted by: {', '.join(sorted(ACCEPTORS[f['severity']]))}")
        if len(reason.strip()) < 20:
            raise Refused("write down why the risk is acceptable (20 characters or more)")
        if not 1 <= days <= MAX_ACCEPT_DAYS:
            raise Refused(f"an exception must expire within {MAX_ACCEPT_DAYS} days")
        until = (self.today + timedelta(days)).isoformat()
        f.update(status="accepted", accepted_until=until, reason=reason.strip())
        self._log(fid, approver.strip().lower(), f"risk accepted until {until}: {reason.strip()}")
        return f

    def advance(self, days: int) -> None:
        self.today += timedelta(days)
        for f in self.findings.values():
            if f["status"] == "accepted" and f["accepted_until"] < self.today.isoformat():
                f.update(status="open", reason="")
                self._log(f["id"], "tracker", "exception expired, finding reopened")

    def listing(self) -> list[dict]:
        now = self.today.isoformat()
        rows = [f | {"overdue": f["status"] == "open" and f["due"] < now} for f in self.findings.values()]
        return sorted(rows, key=lambda f: (f["status"] != "open", not f["overdue"], f["severity"] != "high", f["due"], f["id"]))

    def report(self) -> dict:
        rows = self.listing()
        openr = [f for f in rows if f["status"] == "open"]
        counts = {"open": len(openr), "open_high": sum(f["severity"] == "high" for f in openr),
                  "overdue": sum(f["overdue"] for f in rows), "accepted": sum(f["status"] == "accepted" for f in rows),
                  "verified": sum(f["status"] == "verified" for f in rows)}
        owners: dict[str, int] = {}
        for f in openr:
            owners[f["owner"]] = owners.get(f["owner"], 0) + 1
        if not rows:
            text = "No findings filed yet."
        else:
            text = (f"{counts['open']} findings open, {counts['open_high']} of them high; {counts['overdue']} past deadline; "
                    f"{counts['accepted']} under a time-limited exception; {counts['verified']} fixed and retested.")
            if openr:
                text += f" Start with {openr[0]['id']} ({openr[0]['title'].lower()}), owned by {openr[0]['owner']}."
        return {"counts": counts, "by_owner": owners, "text": text}

    def check_proposal(self, p: dict) -> dict:
        """An agent proposal is dry-run against the same rules a person faces; passing only queues it for a person."""
        f = self.get(p["finding"])
        snapshot = (dict(f), len(self.audit))
        try:
            if p["action"] == "close":
                self.retest(f["id"], p.get("revised", ""))
            elif p["action"] == "accept":
                self.accept(f["id"], p.get("approver", ""), p.get("reason", ""), p.get("days", 0))
            elif p["action"] == "downgrade":
                raise Refused("severity comes from the threat library; an agent cannot change it")
            else:
                raise Refused("unknown action")
        except Refused as e:
            return {"allowed": False, "why": str(e)}
        finally:
            f.clear()
            f.update(snapshot[0])
            del self.audit[snapshot[1]:]
        return {"allowed": True, "why": "passes the rules; waits for a person to apply it"}
