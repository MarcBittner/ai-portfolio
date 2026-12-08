from __future__ import annotations

import copy

from . import assets, data, kb, problems, rules, samples, triage

CAB = ["randy", "farah", "gus"]


class Desk:
    def __init__(self) -> None:
        self.tickets = [dict(t, triage=None) for t in copy.deepcopy(data.HISTORY)]
        self.n = 930
        self.audit: list[dict] = []

    def add(self, text: str, reporter: str) -> dict:
        tr = triage.triage(text, reporter)
        clean, _ = triage.strip_injection(text)
        self.n += 1
        tid = f"SD-{self.n}"
        defl = kb.deflection(clean, tr["service"], tr["type"])
        linked = assets.find_in_text(clean) or assets.for_reporter(reporter)[:1] if tr["service"] == "endpoint" else assets.find_in_text(clean)
        prob = problems.detect(self.tickets, tr["service"]) if tr["type"] == "incident" else None
        summary = clean.strip().split(".")[0][:100] or text[:100]
        ticket = {"id": tid, "summary": summary, "service": tr["service"], "type": tr["type"], "reporter": reporter,
                  "hours_ago": 0, "status": "Open", "triage": tr}
        self.tickets.append(ticket)
        extra = None
        if tr["service"] == "endpoint" and tr["type"] == "service_request":
            stock = assets.stock()
            extra = {"stock": [a["name"] for a in stock], "note": "Stock laptops are unassigned and available." if stock else "No stock: raise a purchase."}
        res = {"id": tid, "summary": summary, "triage": tr, "deflection": defl, "assets": linked, "problem": prob,
               "stock": extra, "rule": rules.automation_rule(tid, tr), "request_payload": rules.request_payload(summary, tr, reporter),
               "webhook": rules.webhook_payload(tid, summary, tr), "approval": None}
        if tr["needs_cab"]:
            res["approval"] = {"state": "waiting", "group": "CAB", "members": CAB}
        ticket["detail"] = res
        self.log("created", tid, reporter)
        return res

    def log(self, action: str, tid: str, who: str, note: str = "") -> None:
        self.audit.append({"n": len(self.audit) + 1, "action": action, "ticket": tid, "who": who, "note": note})

    def approve(self, tid: str, approver: str, choice: str) -> dict:
        t = next((t for t in self.tickets if t["id"] == tid), None)
        if not t or not t.get("detail") or not t["detail"]["approval"]:
            return {"ok": False, "error": "no approval is pending on that ticket", "status": 404}
        a = t["detail"]["approval"]
        if a["state"] != "waiting":
            return {"ok": False, "error": f"already {a['state']}", "status": 409}
        if approver == t["reporter"]:
            return {"ok": False, "error": "the requester cannot approve their own change", "status": 403}
        if approver not in CAB:
            return {"ok": False, "error": f"{approver} is not in the CAB group", "status": 403}
        a["state"] = "approved" if choice == "approve" else "declined"
        a["by"] = approver
        self.log(a["state"], tid, approver)
        return {"ok": True, "approval": a}

    def summary(self) -> list[dict]:
        out = []
        for t in self.tickets:
            tr = t.get("triage")
            pr = tr["priority"] if tr else {"vpn": "P2", "sso": "P3", "printing": "P4"}.get(t["service"], "P3")
            elapsed = t["hours_ago"] * 60
            out.append({"id": t["id"], "summary": t["summary"], "type": t["type"], "service": t["service"], "priority": pr,
                        "status": t["status"], "sla": triage.sla_state(elapsed, pr, t["status"] != "Open" or bool(tr is None and t["hours_ago"] < 30))})
        return out


def run_samples() -> list[dict]:
    d = Desk()
    return [d.add(s["text"], s["reporter"]) for s in samples.SAMPLES]
