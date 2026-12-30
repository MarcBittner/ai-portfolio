"""Rules. A Type II period is history: evidence collected today never removes an exception already in it."""
from datetime import date, timedelta

from . import data


class Refused(Exception):
    pass


def sample_status(s, today):
    if s["collected"] is None:
        return "missing" if s["due"] < today else "not yet due"
    if not s["passed"]:
        return "failed"
    return "late" if s["collected"] > s["due"] else "on time"


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.controls = {c["id"]: c for c in data.controls()}
        self.vulns = {v["id"]: v for v in data.vulns()}
        self.plans, self.responses, self.current, self.log = {}, {}, {}, []

    def _control(self, cid):
        if cid not in self.controls:
            raise Refused("No such control")
        return self.controls[cid]

    def exceptions(self, cid):
        return [s for s in self._control(cid)["samples"] if sample_status(s, data.TODAY) in ("late", "missing", "failed")]

    def view(self, cid):
        c = self._control(cid)
        samples = [{"due": s["due"].isoformat(), "collected": s["collected"].isoformat() if s["collected"] else "",
                    "status": sample_status(s, data.TODAY), "ref": s["ref"]} for s in c["samples"]]
        bad = [s for s in samples if s["status"] in ("late", "missing", "failed")]
        verdict = "holds" if not bad or cid in self.current else ("exception, response written" if cid in self.responses else "exception")
        return {**{k: c[k] for k in ("id", "name", "area", "criterion", "question", "team")}, "samples": samples,
                "verdict": verdict, "bad": bad, "plan": self.plans.get(cid), "response": self.responses.get(cid, ""),
                "current": self.current.get(cid, "")}

    def plan(self, cid, owner, due: date):
        if not self.exceptions(cid):
            raise Refused("This control has no exception to fix")
        if owner not in data.OWNERS:
            raise Refused("Choose a named owner")
        if due <= data.TODAY:
            raise Refused("The fix date must be after today")
        self.plans[cid] = {"owner": owner, "due": due.isoformat()}
        self.log.append(f"{cid}: {owner} to fix by {due.isoformat()}")

    def collect(self, cid):
        if not self.exceptions(cid):
            raise Refused("This control has no exception to fix")
        if cid not in self.plans:
            raise Refused("Name an owner and a date first")
        self.current[cid] = f"{cid.replace('-', '')}-{data.TODAY.isoformat()}"
        self.log.append(f"{cid}: current evidence collected. The earlier exception stays in the period")

    def respond(self, cid, text):
        if cid not in self.current:
            raise Refused("Collect current evidence before writing the management response")
        if len(text.strip()) < 30:
            raise Refused("Say what happened and what changed, in at least 30 characters")
        self.responses[cid] = text.strip()
        self.log.append(f"{cid}: management response written")

    def answer(self, cid):
        c, v = self._control(cid), self.view(cid)
        passed = [s["ref"] for s in v["samples"] if s["status"] == "on time"]
        if not v["bad"]:
            return (f"{c['claim']} In the period from {data.PERIOD[0]:%d %b %Y} to today every due check was completed on time "
                    f"and passed ({c['criterion']}; evidence {', '.join(passed)}).")
        found = "; ".join(f"the check due {s['due']} was {s['status']}" for s in v["bad"])
        text = f"Our control: {c['claim']} It did not operate as described for the whole period: {found} ({c['criterion']})."
        if v["current"]:
            text += f" It has since been performed again (evidence {v['current']})."
        elif v["plan"]:
            text += f" A fix is assigned and due {v['plan']['due']}."
        if v["response"]:
            text += f" Management response: {v['response']}"
        return text

    def ranked_vulns(self):
        out = []
        for v in self.vulns.values():
            due = v["found"] + timedelta(days=data.FIX_DAYS[v["severity"]])
            score = {"critical": 5, "high": 4, "medium": 2}[v["severity"]] + 4 * v["internet"] + 4 * v["customer_data"]
            late = 0 if v["fixed"] else max(0, (data.TODAY - due).days)
            out.append({**v, "found": v["found"].isoformat(), "due": due.isoformat(), "score": score, "days_late": late})
        return sorted(out, key=lambda v: (v["fixed"], -v["score"], -v["days_late"]))

    def assign_vuln(self, vid, owner):
        if vid not in self.vulns or owner not in data.OWNERS:
            raise Refused("Choose a finding and a named owner")
        self.vulns[vid]["owner"] = owner
        self.log.append(f"{vid}: owner is {owner}")

    def brief(self):
        views = [self.view(c) for c in self.controls]
        bad = [v for v in views if v["bad"]]
        open_v = [v for v in self.ranked_vulns() if not v["fixed"]]
        late = [v for v in open_v if v["days_late"]]
        nobody = [v["id"] for v in open_v if not v["owner"]]
        short = [v for v in data.VENDORS if not v["met"]]
        lines = [f"Control coverage: {len(views) - len(bad)} of {len(views)} controls have held for the whole period so far.",
                 "Exceptions the auditor will see: " + (", ".join(f"{v['id']} ({'response written' if v['response'] else 'no response yet'})" for v in bad) or "none") + "."]
        if late:
            top = late[0]
            lines.append(f"Overdue remediation: {len(late)} findings. Worst: {top['id']} {top['title'].lower()}, {top['days_late']} days late"
                         f"{', reachable from the internet' if top['internet'] else ''}{', touches customer data' if top['customer_data'] else ''}.")
        if nobody:
            lines.append(f"No owner: {', '.join(nobody)}.")
        lines.append("Vendors short of contract: " + ", ".join(f"{v['name'].lower()} ({v['measured']})" for v in short) + ".")
        lines.append(f"Decision needed: hold the renewal of managed detection and response (${data.VENDORS[0]['cost']:,}, due "
                     f"{data.VENDORS[0]['renews']:%d %b %Y}) until the response time is met or the contract adds credits.")
        return {"lines": lines, "holding": len(views) - len(bad), "total": len(views), "late": len(late), "unowned": len(nobody)}
