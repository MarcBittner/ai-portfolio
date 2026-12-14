import copy
import hashlib
import json
import math
import re
from datetime import date, datetime, timedelta

from spp import seed
from spp.seed import AS_OF, STALE_DAYS


def age_days(iso: str) -> int:
    return (AS_OF - date.fromisoformat(iso)).days


def effectiveness(c: dict) -> float:
    """Evidence-based: only an operating control with fresh evidence counts in full."""
    if c["state"] == "operating":
        return 1.0 if age_days(c["evidence"]) <= STALE_DAYS else 0.5
    return 0.4 if c["state"] == "designed" else 0.0


def control_view(c: dict) -> dict:
    age = age_days(c["evidence"])
    label = {"operating": "Operating", "designed": "Designed, not proven operating", "gap": "Gap"}[c["state"]]
    if c["state"] == "operating" and age > STALE_DAYS:
        label = "Operating, evidence stale"
    return c | {"effectiveness": effectiveness(c), "age": age, "label": label, "csf_name": seed.CSF[c["csf"]]}


def residual(r: dict, controls: dict) -> int:
    eff = sum(effectiveness(controls[i]) for i in r["controls"]) / len(r["controls"])
    return math.ceil(r["likelihood"] * r["impact"] * (1 - 0.7 * eff))


def dsar_due(d: dict) -> date:
    base, ext = seed.DSAR_DAYS[d["jurisdiction"]]
    return date.fromisoformat((AS_OF - timedelta(days=d["ago"])).isoformat()) + timedelta(days=base + (ext if d["extended"] else 0))


def dsar_view(d: dict) -> dict:
    due = dsar_due(d)
    left = (due - AS_OF).days
    if d["status"] == "closed":
        state = "closed"
    elif left < 0:
        state = "overdue"
    elif left <= 7:
        state = "at risk"
    else:
        state = "on track"
    base, ext = seed.DSAR_DAYS[d["jurisdiction"]]
    return d | {"due": due.isoformat(), "days_left": left, "state": state, "window": base,
                "can_extend": d["status"] != "closed" and not d["extended"] and left >= 0, "extension_days": ext}


def activity_findings(a: dict) -> list[dict]:
    out = []
    if not a["pia"]:
        out.append({"code": "no-pia", "text": "Personal data processed with no privacy impact assessment on file."})
    if a["oldest"] > a["retention"]:
        out.append({"code": "over-retained", "text": f"Oldest record is {a['oldest']} days old; policy allows {a['retention']}."})
    if a["transfer"] == "none" and set(a["regions"]) & {"EU", "UK", "CA"}:
        out.append({"code": "no-transfer", "text": "Data from outside the US flows to US systems with no transfer mechanism recorded."})
    return out


def vendor_findings(v: dict) -> list[dict]:
    f = []
    sensitive = v["data"] in ("pii", "financial")
    if sensitive and not v["dpa"]:
        f.append(("critical", "no-dpa", "Holds personal data and has no signed DPA."))
    if v["ai"] == "trains" and not v["no_train"]:
        f.append(("critical", "ai-training", "Uses customer data to train models and gives no no-training commitment."))
    if sensitive and (not v["soc2"] or age_days(v["soc2"]) > 365):
        f.append(("high", "soc2", "No SOC 2 report newer than 12 months." if v["soc2"] else "No SOC 2 report."))
    if sensitive and not v["subs"]:
        f.append(("medium", "subprocessors", "Subprocessors not listed."))
    if sensitive and (v["notice_h"] is None or v["notice_h"] > 72):
        f.append(("medium", "breach-notice", "Contract gives no breach notice within 72 hours."))
    if not v["sso"]:
        f.append(("low", "sso", "No SSO."))
    return [{"severity": s, "code": c, "text": t} for s, c, t in f]


def vendor_tier(findings: list[dict]) -> str:
    sev = {f["severity"] for f in findings}
    for s in ("critical", "high", "medium", "low"):
        if s in sev:
            return s
    return "clear"


class Workspace:
    def __init__(self, wid: str):
        self.id = wid
        self.controls = {c["id"]: copy.deepcopy(c) for c in seed.CONTROLS}
        self.risks = {r["id"]: copy.deepcopy(r) | {"decision": None} for r in seed.RISKS}
        self.dsars = {d["id"]: copy.deepcopy(d) for d in seed.DSARS}
        self.activities = {a["id"]: copy.deepcopy(a) | {"pia_plan": None} for a in seed.ACTIVITIES}
        self.vendors = {v["id"]: copy.deepcopy(v) | {"decision": None} for v in seed.VENDORS}
        self.audit: list[dict] = []

    def log(self, area: str, subject: str, text: str, actor: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        body = {"seq": len(self.audit) + 1, "area": area, "subject": subject, "text": text, "actor": actor, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.audit.append(body)

    def verify_chain(self) -> bool:
        prev = "0" * 16
        for e in self.audit:
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16] != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def risk_view(self, r: dict) -> dict:
        res = residual(r, self.controls)
        d = r["decision"]
        expired = bool(d and d["action"] == "accept" and d["until"] < AS_OF.isoformat())
        needs = res > seed.APPETITE and (d is None or expired)
        return {"id": r["id"], "title": r["title"], "likelihood": r["likelihood"], "impact": r["impact"],
                "inherent": r["likelihood"] * r["impact"], "residual": res, "owner": r["owner"], "decision": d,
                "needs_decision": needs, "over_appetite": res > seed.APPETITE,
                "controls": [{"id": i, "title": self.controls[i]["title"], "label": control_view(self.controls[i])["label"],
                              "effectiveness": effectiveness(self.controls[i])} for i in r["controls"]]}

    def risk_list(self) -> list[dict]:
        return sorted((self.risk_view(r) for r in self.risks.values()), key=lambda x: -x["residual"])

    def decide_risk(self, rid: str, action: str, who: str, days: int, note: str) -> dict:
        r = self.risks[rid]
        v = self.risk_view(r)
        if action == "accept":
            if not v["over_appetite"]:
                raise ValueError("this risk is already within appetite; nothing to accept")
            if days > 180:
                raise ValueError("an acceptance may not run longer than 180 days")
            if len(who.strip()) < 3:
                raise ValueError("an acceptance needs a named executive")
        if action in ("treat", "transfer") and len(note.strip()) < 5:
            raise ValueError("describe the treatment in a sentence")
        until = (AS_OF + timedelta(days=days)).isoformat()
        r["decision"] = {"action": action, "by": who.strip() or r["owner"], "until": until, "note": note.strip()}
        self.log("risk", rid, f"{action}: {note.strip() or 'accepted'} (to {until})", r["decision"]["by"])
        return self.risk_view(r)

    def dsar_list(self) -> list[dict]:
        order = {"overdue": 0, "at risk": 1, "on track": 2, "closed": 3}
        return sorted((dsar_view(d) for d in self.dsars.values()), key=lambda x: (order[x["state"]], x["days_left"]))

    def advance_dsar(self, did: str, actor: str) -> dict:
        d = self.dsars[did]
        i = seed.DSAR_FLOW.index(d["status"])
        if i == len(seed.DSAR_FLOW) - 1:
            raise ValueError("request is already closed")
        d["status"] = seed.DSAR_FLOW[i + 1]
        self.log("dsar", did, f"moved to {d['status']}", actor)
        return dsar_view(d)

    def extend_dsar(self, did: str, reason: str, actor: str) -> dict:
        d = self.dsars[did]
        v = dsar_view(d)
        if not v["can_extend"]:
            raise ValueError("an extension is only possible once, before the deadline, on an open request")
        if len(reason.strip()) < 10:
            raise ValueError("an extension needs a reason that will be sent to the requester")
        d["extended"] = True
        self.log("dsar", did, f"extended by {v['extension_days']} days: {reason.strip()}", actor)
        return dsar_view(d)

    def activity_list(self) -> list[dict]:
        return [a | {"findings": activity_findings(a)} for a in self.activities.values()]

    def plan_pia(self, aid: str, owner: str, days: int) -> dict:
        a = self.activities[aid]
        if a["pia"]:
            raise ValueError("a privacy impact assessment is already on file")
        if len(owner.strip()) < 3 or not 1 <= days <= 90:
            raise ValueError("name an owner and a date within 90 days")
        a["pia_plan"] = {"owner": owner.strip(), "due": (AS_OF + timedelta(days=days)).isoformat()}
        self.log("privacy", aid, f"PIA scheduled for {a['pia_plan']['due']}", owner.strip())
        return a | {"findings": activity_findings(a)}

    def vendor_list(self) -> list[dict]:
        out = []
        for v in self.vendors.values():
            f = vendor_findings(v)
            out.append(v | {"findings": f, "tier": vendor_tier(f)})
        return out

    def decide_vendor(self, vid: str, action: str, who: str, conditions: str) -> dict:
        v = self.vendors[vid]
        f = vendor_findings(v)
        tier = vendor_tier(f)
        if action == "approve" and tier in ("critical", "high"):
            raise ValueError(f"{tier}-tier findings cannot be approved outright; approve with conditions or reject")
        if action == "conditional" and len(conditions.strip()) < 10:
            raise ValueError("list the conditions")
        if len(who.strip()) < 3:
            raise ValueError("a decision needs a named reviewer")
        v["decision"] = {"action": action, "by": who.strip(), "conditions": conditions.strip()}
        self.log("vendor", vid, f"{action} ({tier} tier){': ' + conditions.strip() if conditions.strip() else ''}", who.strip())
        return v | {"findings": f, "tier": tier}

    def posture(self) -> list[dict]:
        out = []
        for k, name in seed.CSF.items():
            cs = [control_view(c) for c in self.controls.values() if c["csf"] == k]
            out.append({"id": k, "name": name, "controls": len(cs), "score": round(100 * sum(c["effectiveness"] for c in cs) / len(cs)),
                        "gaps": sum(1 for c in cs if c["state"] == "gap"), "stale": sum(1 for c in cs if c["label"] == "Operating, evidence stale")})
        return out

    def board(self) -> dict:
        risks = self.risk_list()
        dsars = self.dsar_list()
        open_d = [d for d in dsars if d["state"] != "closed"]
        acts = self.activity_list()
        vend = self.vendor_list()
        post = self.posture()
        return {
            "as_of": AS_OF.isoformat(),
            "posture": post,
            "overall": round(sum(p["score"] * p["controls"] for p in post) / sum(p["controls"] for p in post)),
            "risks_over_appetite": sum(1 for r in risks if r["over_appetite"]),
            "risks_needing_decision": sum(1 for r in risks if r["needs_decision"]),
            "top_risks": [{"id": r["id"], "title": r["title"], "residual": r["residual"], "needs_decision": r["needs_decision"]} for r in risks[:3]],
            "dsar_open": len(open_d), "dsar_overdue": sum(1 for d in open_d if d["state"] == "overdue"),
            "dsar_at_risk": sum(1 for d in open_d if d["state"] == "at risk"),
            "pia_missing": sum(1 for a in acts if not a["pia"] and not a["pia_plan"]),
            "activities": len(acts),
            "retention_breaches": sum(1 for a in acts if any(f["code"] == "over-retained" for f in a["findings"])),
            "vendors_critical": sum(1 for v in vend if v["tier"] == "critical" and not v["decision"]),
            "vendors_total": len(vend),
            "decisions_logged": len(self.audit),
        }


def breach_clock(sid: str) -> dict:
    sc = next((s for s in seed.BREACH_SCENARIOS if s["id"] == sid), None)
    if not sc:
        raise KeyError(sid)
    found = datetime(AS_OF.year, AS_OF.month, AS_OF.day, 9, 0) - timedelta(hours=sc["hours_ago"])
    now = datetime(AS_OF.year, AS_OF.month, AS_OF.day, 9, 0)
    rows = []
    for region in sc["regions"]:
        for authority, hours, basis in seed.BREACH_RULES[region]:
            due = found + timedelta(hours=hours)
            left = round((due - now).total_seconds() / 3600)
            rows.append({"region": region, "authority": authority, "basis": basis, "due": due.strftime("%Y-%m-%d %H:%M"),
                         "hours_left": left, "state": "overdue" if left < 0 else "due within 24h" if left <= 24 else "open"})
    rows.sort(key=lambda r: r["hours_left"])
    return {**sc, "discovered": found.strftime("%Y-%m-%d %H:%M"), "now": now.strftime("%Y-%m-%d %H:%M"), "rows": rows,
            "note": "Internal planning targets from short paraphrases of the rules. Not legal advice; Legal confirms each deadline."}


SYSTEM = ("Write a two-sentence executive summary of a security and privacy program for a board. "
          "Use only the numbers given. Output only the two sentences.")


def board_facts(b: dict) -> dict:
    return {"overall posture": b["overall"], "risks over appetite": b["risks_over_appetite"],
            "overdue data subject requests": b["dsar_overdue"], "activities without a privacy impact assessment": b["pia_missing"],
            "vendors in the critical tier": b["vendors_critical"]}


def build_prompt(b: dict) -> tuple[str, str]:
    facts = "; ".join(f"{k}: {v}" for k, v in board_facts(b).items())
    ex = ("Facts: overall posture: 58; risks over appetite: 3; overdue data subject requests: 2; "
          "activities without a privacy impact assessment: 4; vendors in the critical tier: 1\n"
          "Summary: Program posture stands at 58 of 100, with 3 risks above appetite. Two data subject requests are overdue, "
          "4 processing activities lack a privacy impact assessment and 1 vendor is in the critical tier.")
    return SYSTEM, f"{ex}\n\nFacts: {facts}\nSummary:"


def verify_summary(text: str, b: dict) -> tuple[bool, str]:
    """Accept only text whose numbers are all in the facts and which states every fact."""
    facts = board_facts(b)
    allowed = {str(v) for v in facts.values()} | {"100", "two"}
    for num in re.findall(r"\d+", text):
        if num not in allowed:
            return False, f"figure {num} is not in the facts"
    for k, v in facts.items():
        if str(v) not in text and not (v == 2 and "two" in text.lower()):
            return False, f"omits {k} ({v})"
    if text.count(".") > 4 or len(text.split()) > 70:
        return False, "too long"
    return True, "every figure comes from the facts and every fact is stated"


def board_memo(w: Workspace, summary: str | None) -> str:
    b = w.board()
    L = [f"# Security and privacy program: board report (as of {b['as_of']})", ""]
    if summary:
        L += [f"Executive summary (model-drafted, checked): {summary}", ""]
    L += [f"Program posture: {b['overall']} of 100 (evidence-weighted; a control counts in full only with fresh operating evidence).", "",
          "| Function | Score | Gaps | Stale evidence |", "|---|---|---|---|"]
    L += [f"| {p['name']} | {p['score']} | {p['gaps']} | {p['stale']} |" for p in b["posture"]]
    L += ["", f"Risks above appetite ({seed.APPETITE}): {b['risks_over_appetite']}; awaiting an executive decision: {b['risks_needing_decision']}."]
    L += [f"- {r['id']} {r['title']}: residual {r['residual']}" for r in b["top_risks"]]
    L += ["", f"Data subject requests: {b['dsar_open']} open, {b['dsar_overdue']} overdue, {b['dsar_at_risk']} due within 7 days.",
          f"Privacy: {b['pia_missing']} of {b['activities']} processing activities have no privacy impact assessment or plan; {b['retention_breaches']} exceed retention.",
          f"Vendors: {b['vendors_critical']} of {b['vendors_total']} in the critical tier with no decision.", "",
          "## Decisions recorded"]
    L += [f"- #{e['seq']} {e['area']} {e['subject']}: {e['text']} ({e['actor']})" for e in w.audit] or ["- none yet"]
    return "\n".join(L)
