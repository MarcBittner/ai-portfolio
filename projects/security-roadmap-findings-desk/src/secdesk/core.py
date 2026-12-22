import copy
from datetime import UTC, date, datetime, timedelta

from . import data

DONE = ("verified_closed", "risk_accepted")


class Refused(Exception):
    pass


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.findings = {f["id"]: copy.deepcopy(f) for f in data.FINDINGS}
        for f in self.findings.values():
            f.update(fixed_by=f["owner"] if f["state"] == "fix_shipped" else "", escalated_to="", acceptance=None, plan=None)
        self.log = []
        self.drafts = {}

    def record(self, who, finding, what):
        self.log.insert(0, {"at": datetime.now(UTC).strftime("%H:%M:%S"), "who": who, "finding": finding, "what": what})
        del self.log[200:]

    def get(self, fid):
        if fid not in self.findings:
            raise Refused(f"No finding {fid}")
        return self.findings[fid]

    @staticmethod
    def due(f):
        return date.fromisoformat(f["found"]) + timedelta(days=data.SLA_DAYS[f["severity"]])

    @staticmethod
    def points(f):
        base = data.POINTS[f["severity"]]
        return base * 3 // 2 if f["student_data"] else base

    def view(self, f):
        late = (data.TODAY - self.due(f)).days
        return {**f, "due": self.due(f).isoformat(), "points": self.points(f),
                "overdue_days": late if late > 0 and f["state"] not in DONE else 0}

    def _state(self, f, *allowed):
        if f["state"] not in allowed:
            raise Refused(f"{f['id']} is {f['state'].replace('_', ' ')}; this step needs {' or '.join(a.replace('_', ' ') for a in allowed)}")

    def assign(self, fid, owner):
        f = self.get(fid)
        if owner not in data.ENGINEERS:
            raise Refused("Choose an engineer from the list")
        self._state(f, "open", "in_progress")
        f["owner"] = owner
        self.record("Director", fid, f"Owner set to {owner}")

    def ship(self, fid):
        f = self.get(fid)
        self._state(f, "open", "in_progress")
        if not f["owner"]:
            raise Refused("No accountable owner. Assign one first")
        f["state"], f["fixed_by"] = "fix_shipped", f["owner"]
        self.record(f["owner"], fid, "Fix shipped, waiting for retest")

    def retest(self, fid, tester, passed):
        f = self.get(fid)
        self._state(f, "fix_shipped")
        if tester != "External tester" and tester not in data.ENGINEERS:
            raise Refused("Choose who ran the retest")
        if tester == f["fixed_by"]:
            raise Refused(f"{tester} shipped this fix and cannot retest it")
        f["state"] = "verified_closed" if passed else "in_progress"
        self.record(tester, fid, "Retest passed: closed" if passed else "Retest failed: reopened")

    def escalate(self, fid):
        f = self.view(self.get(fid))
        if not f["overdue_days"]:
            raise Refused(f"{fid} is not overdue")
        self.findings[fid]["escalated_to"] = data.RISK_OWNERS[0]
        self.record("Director", fid, f"Escalated to {data.RISK_OWNERS[0]}: {f['overdue_days']} days overdue")

    def accept_risk(self, fid, approver, reason, days):
        f = self.get(fid)
        self._state(f, "open", "in_progress", "fix_shipped")
        if approver not in data.RISK_OWNERS:
            raise Refused(f"{approver or 'This person'} cannot accept risk. Only {' or '.join(data.RISK_OWNERS)} can; engineering recommends")
        if f["severity"] == "critical":
            raise Refused("A critical finding cannot be accepted. It has to be fixed")
        if len(reason.strip()) < 15:
            raise Refused("Write a reason of at least 15 characters")
        if not 1 <= days <= 90:
            raise Refused("An acceptance lasts 1 to 90 days")
        f["state"] = "risk_accepted"
        f["acceptance"] = {"by": approver, "reason": reason.strip(), "until": (data.TODAY + timedelta(days=days)).isoformat()}
        self.record(approver, fid, f"Risk accepted until {f['acceptance']['until']}: {reason.strip()}")

    def plan(self, capacity):
        open_ = {f["id"]: f for f in self.findings.values() if f["state"] not in DONE}
        covered, left, funded, deferred = set(), capacity, [], []
        pool = list(data.INVESTMENTS)

        def gain(i):
            return sum(self.points(open_[x]) for x in i["reduces"] if x in open_ and x not in covered)

        while pool:
            best = max(pool, key=lambda i: (gain(i) / i["weeks"], -i["weeks"]))
            pool.remove(best)
            row = {**best, "points": gain(best), "open": [x for x in best["reduces"] if x in open_]}
            if row["points"] and best["weeks"] <= left:
                left -= best["weeks"]
                covered |= set(row["open"])
                funded.append(row)
            else:
                row["why"] = ("what it reduces is already covered above" if row["open"] else "nothing open left for it to reduce") if not row["points"] else f"needs {best['weeks']} weeks, {left} left"
                deferred.append(row)
        areas = []
        for a in data.AREAS:
            mine = [f for f in open_.values() if f["area"] == a]
            areas.append({"area": a, "open": len(mine), "points": sum(map(self.points, mine)),
                          "planned": sum(self.points(f) for f in mine if f["id"] in covered)})
        total = sum(map(self.points, open_.values()))
        planned = sum(self.points(open_[x]) for x in covered)
        short = sum(i["weeks"] for i in deferred if i["points"])
        uncovered = sorted(set(open_) - covered)
        return {"capacity": capacity, "used": capacity - left, "funded": funded, "deferred": deferred, "areas": areas,
                "total": total, "planned": planned, "uncovered": uncovered, "weeks_short": short}

    def summary(self, capacity):
        p = self.plan(capacity)
        views = [self.view(f) for f in self.findings.values()]
        open_ = [f for f in views if f["state"] not in DONE]
        overdue = [f for f in open_ if f["overdue_days"]]
        ask = (f"Ask: {p['weeks_short']} more engineer-weeks, or a named risk owner decides on {', '.join(p['uncovered'])}."
               if p["uncovered"] else "The plan covers every open finding.")
        brief = (f"{len(open_)} findings open, {sum(f['student_data'] for f in open_)} of them touch student data. "
                 f"{len(overdue)} past their deadline. With {capacity} engineer-weeks this quarter the plan reduces "
                 f"{p['planned']} of {p['total']} exposure points. {ask}")
        return {"brief": brief, "open": len(open_), "overdue": len(overdue), "student": sum(f["student_data"] for f in open_),
                "closed": sum(f["state"] == "verified_closed" for f in views), "plan": p}
