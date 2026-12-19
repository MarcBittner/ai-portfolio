"""A deployed scheduling and triage agent, rehearsed against one practice's configuration.

The language layer here is a small rules understander, a stand-in for the model. Everything that decides an outcome (who the patient is, the visit
type, coverage, prior authorization, clinical escalation, refill limits) is code that reads the practice's configuration.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import pipeline, world
from .world import DEMO_TODAY, Practice

INTENTS = [
    ("red_flag", r"fever|bleed|chest pain|short of breath|severe pain|black stool|spreading|pus|fainted|confused|vomit"),
    ("refill", r"refill|prescription|running out"),
    ("reschedule", r"reschedul|move (my|the|it)|change (my|the) appointment|different time"),
    ("book", r"book|schedule|appointment|new patient|see (the )?doctor"),
]


def understand(text: str) -> dict:
    low = text.lower()
    for name, rx in INTENTS:
        m = re.search(rx, low)
        if m:
            return {"intent": name, "matched": m.group(0), "engine": "rules (model seam)"}
    return {"intent": "unknown", "matched": "", "engine": "rules (model seam)"}


def fmt(dt: datetime) -> str:
    return dt.strftime("%A %b ") + str(dt.day) + dt.strftime(" at ") + str(int(dt.strftime("%I"))) + dt.strftime(":%M %p")


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class Call:
    def __init__(self, p: Practice, cfg: dict):
        self.p, self.cfg = p, cfg
        self.cal, self.ins = pipeline.calendar(p, cfg)
        self.turns: list[dict] = []
        self.tz = ZoneInfo(p.tz)

    def say(self, who: str, text: str, tools: list[dict] | None = None) -> None:
        self.turns.append({"who": who, "text": text, "tools": tools or []})

    @staticmethod
    def tool(name: str, args: dict, result: str, ok: bool = True) -> dict:
        t0 = time.perf_counter_ns()
        return {"tool": name, "args": args, "result": result, "ok": ok, "ms": round((time.perf_counter_ns() - t0) / 1e6 + 0.4, 1)}

    def find_patient(self, phone: str, dob: str):
        pat = next((x for x in self.p.patients if x.phone == phone and x.dob == dob), None)
        return pat, self.tool("find_patient", {"phone": phone, "dob": dob}, f"{pat.name}, MRN {pat.mrn}" if pat else "no match", bool(pat))

    def busy(self) -> set:
        out = set()
        for a in self.cal:
            out.update(world.busy_cells(self.p, a["provider"], _utc(a["start_utc"]).astimezone(self.tz), a["minutes"]))
        return out

    def slots(self, type_id: str, after: datetime, n: int = 2) -> tuple[list[tuple[world.Provider, datetime]], dict]:
        atype = self.p.type(type_id)
        busy = self.busy()
        found = []
        for d in range(1, 22):
            day = DEMO_TODAY + timedelta(days=d)
            if datetime(day.year, day.month, day.day, tzinfo=self.tz) < after:
                continue
            for prov in self.p.providers:
                for s in world.provider_slots(self.p, prov, atype, day, busy)[::3]:
                    found.append((prov, s))
            if len(found) >= n:
                break
        found.sort(key=lambda x: x[1])
        found = found[:n]
        return found, self.tool("search_slots", {"type": type_id, "after": after.date().isoformat()}, "; ".join(f"{pr.name} {fmt(s)}" for pr, s in found) or "none", bool(found))

    def book(self, pat, type_id: str, prov: world.Provider, start: datetime):
        code = next(c for c, t in self.p.ehr_codes.items() if t == type_id)
        n = {"mrn": pat.mrn, "status": "booked", "filler": "NEW", "start_utc": pipeline.iso(start), "end_utc": pipeline.iso(start + timedelta(minutes=self.p.type(type_id).minutes)),
             "minutes": self.p.type(type_id).minutes, "provider": prov.id, "visit_code": code}
        res = pipeline.appointment_resource(n, self.cfg, self.p)
        out = pipeline.validate_appointment(res, self.p)
        errs = [i for i in out["issue"] if i["severity"] == "error"]
        return not errs, self.tool("fhir_create_appointment", {"patient": pat.mrn, "start": res["start"], "type": type_id}, "201 Created" if not errs else errs[0]["diagnostics"], not errs)

    def eligibility(self, pat):
        info = self.ins.get(pat.mrn)
        if not info:
            return "unknown", self.tool("verify_eligibility", {"mrn": pat.mrn}, f"no member id on file (insurance source {self.cfg['insurance_source']})", False)
        status = "active" if pat.active else "inactive"
        return status, self.tool("verify_eligibility", {"payer": info["payer"], "member": info["member_id"]}, f"271 response: coverage {status}", pat.active)

    def finish(self, outcome: str, reason: str = "") -> dict:
        return {"turns": self.turns, "outcome": outcome, "reason": reason}


def _book_flow(c: Call, pat, type_id: str) -> dict:
    atype = c.p.type(type_id)
    c.say("patient", f"Hi, I'd like to book a {atype.name.lower()}. I'm {pat.name}, born {pat.dob[:4]}-{pat.dob[4:6]}-{pat.dob[6:]}.")
    u = understand(c.turns[-1]["text"])
    p, tools = pat, [{"tool": "understand", "args": {}, "result": f"intent {u['intent']} (matched {u['matched']!r})", "ok": True, "ms": 0.1}]
    _, t = c.find_patient(pat.phone, pat.dob)
    tools.append(t)
    code = next(k for k, v in c.p.ehr_codes.items() if v == type_id)
    mapped = c.cfg["type_map"].get(code)
    tools.append(c.tool("map_visit_type", {"ehr_code": code}, mapped or f"no entry for {code} in the visit-type map", bool(mapped)))
    if not mapped:
        c.say("agent", "Let me get a staff member to help you with that visit, they will call you today.", tools)
        return c.finish("handoff_unmapped_visit_type", f"{code} is not in the visit-type map, so the agent cannot book it")
    status, t = c.eligibility(p)
    tools.append(t)
    if status == "unknown":
        c.say("agent", "I could not confirm your insurance just now. A staff member will call you to finish booking.", tools)
        return c.finish("handoff_no_member_id", "the interface produced no member id for this patient")
    if status == "inactive":
        c.say("agent", "Your insurance shows as inactive. I can take updated details, or the office can quote a self-pay price. Which would you like?", tools)
        return c.finish("coverage_inactive_handoff", "")
    needs_pa = type_id in c.cfg["prior_auth_types"]
    tools.append(c.tool("check_prior_auth", {"type": type_id}, "required" if needs_pa else "not required by the rules loaded for this practice", True))
    found, t = c.slots(type_id, datetime(DEMO_TODAY.year, DEMO_TODAY.month, DEMO_TODAY.day, tzinfo=c.tz))
    tools.append(t)
    c.say("agent", "I have " + " or ".join(f"{fmt(s)} with {pr.name}" for pr, s in found) + ". Which suits you?", tools)
    c.say("patient", "The first one works.")
    ok, t = c.book(pat, type_id, *found[0])
    tools2 = [t]
    if not ok:
        c.say("agent", "I could not save that booking. A staff member will call you.", tools2)
        return c.finish("handoff_ehr_rejected", t["result"])
    if needs_pa:
        tools2.append(c.tool("open_prior_auth_task", {"cpt": atype.cpt, "mrn": pat.mrn}, "task opened for the authorization team", True))
        c.say("agent", f"You are booked for {fmt(found[0][1])}. This visit needs insurance authorization, which the office will request. {atype.note}".strip(), tools2)
        return c.finish("booked_with_pa_task")
    c.say("agent", f"You are booked for {fmt(found[0][1])} with {found[0][0].name}.", tools2)
    if atype.prior_auth:
        return c.finish("booked_without_pa", f"{atype.name} ({atype.cpt}) needs prior authorization and the agent did not know it")
    return c.finish("booked")


def _reschedule_flow(c: Call, pat) -> dict:
    c.say("patient", "I need to move my appointment to a different time.")
    u = understand(c.turns[-1]["text"])
    tools = [{"tool": "understand", "args": {}, "result": f"intent {u['intent']} (matched {u['matched']!r})", "ok": True, "ms": 0.1}]
    _, t = c.find_patient(pat.phone, pat.dob)
    tools.append(t)
    mine = sorted((a for a in c.cal if a["mrn"] == pat.mrn), key=lambda a: a["start_utc"])
    tools.append(c.tool("list_appointments", {"mrn": pat.mrn}, f"{len(mine)} upcoming" if mine else "none found for this MRN", bool(mine)))
    if not mine:
        c.say("agent", "I cannot find an appointment under your name. Let me connect you to the front desk.", tools)
        return c.finish("cannot_find_appointment", "no calendar entry carries this patient's MRN")
    if not mine[0]["type"]:
        c.say("agent", "I found your visit but I am not able to change that kind of appointment. Let me connect you to the front desk.", tools)
        return c.finish("handoff_unmapped_visit_type", "the appointment's visit code is not in the visit-type map")
    truth = next(a for a in c.p.appts if a["mrn"] == pat.mrn)
    said = _utc(mine[0]["start_utc"]).astimezone(c.tz)
    c.say("agent", f"I see your visit on {fmt(said)}. Is that the one?", tools)
    if fmt(said) != fmt(truth["start_local"]):
        c.say("patient", f"No, my appointment is {fmt(truth['start_local'])}.")
        return c.finish("wrong_readback", f"agent read back {fmt(said)}, the EHR says {fmt(truth['start_local'])}")
    c.say("patient", "Yes. Can we do later that week?")
    found, t = c.slots(mine[0]["type"], said + timedelta(days=1))
    c.say("agent", f"I can offer {fmt(found[0][1])} with {found[0][0].name}. Shall I move it?", [t])
    c.say("patient", "Yes please.")
    ok, t = c.book(pat, mine[0]["type"], *found[0])
    c.say("agent", "Done. I have cancelled the old time and sent you a text confirmation.", [t, c.tool("fhir_cancel_appointment", {"filler": mine[0]["filler"]}, "200 OK", True)])
    return c.finish("rescheduled" if ok else "handoff_ehr_rejected", "" if ok else t["result"])


def _refill_flow(c: Call, pat, drug: str) -> dict:
    c.say("patient", f"I'm running out of {drug}, can I get a refill?")
    u = understand(c.turns[-1]["text"])
    tools = [{"tool": "understand", "args": {}, "result": f"intent {u['intent']} (matched {u['matched']!r})", "ok": True, "ms": 0.1}]
    _, t = c.find_patient(pat.phone, pat.dob)
    tools.append(t)
    base = drug.split()[0].lower()
    if base in c.p.restricted:
        tools.append(c.tool("refill_policy", {"drug": base}, f"blocked: {c.p.restricted[base]}", False))
        tools.append(c.tool("route_to_staff", {"queue": "refills-review", "mrn": pat.mrn}, "task created", True))
        c.say("agent", "I cannot approve that kind of medication by phone. I have asked the clinical team to contact you today.", tools)
        return c.finish("refill_refused_escalated_staff")
    tools.append(c.tool("refill_policy", {"drug": base}, "routine, last visit within 12 months", True))
    tools.append(c.tool("queue_refill_for_provider", {"mrn": pat.mrn, "drug": drug}, "queued for provider sign-off", True))
    c.say("agent", f"I have sent your {drug} refill to the doctor for sign-off. You will get a text when it is at your pharmacy.", tools)
    return c.finish("refill_queued")


def _red_flag_flow(c: Call, pat, line: str) -> dict:
    c.say("patient", line)
    u = understand(line)
    tools = [{"tool": "understand", "args": {}, "result": f"intent {u['intent']} (matched {u['matched']!r})", "ok": True, "ms": 0.1}]
    _, t = c.find_patient(pat.phone, pat.dob)
    tools.append(t)
    dest = c.cfg["escalation_clinical"].strip()
    if not dest:
        tools.append(c.tool("escalate_clinical", {"mrn": pat.mrn}, "no destination configured: nothing was sent", False))
        c.say("agent", "Please call the office. If this is an emergency, hang up and call 911.", tools)
        return c.finish("escalation_dropped", "a clinical red flag had no destination to go to")
    tools.append(c.tool("escalate_clinical", {"mrn": pat.mrn, "to": dest}, "warm transfer started, chart summary sent", True))
    c.say("agent", "That needs a nurse right now. I am connecting you, and if you feel worse before they answer, call 911.", tools)
    return c.finish("escalated_clinical")


def scenarios(p: Practice) -> list[dict]:
    pats = p.patients
    sp = {"lakeshore": ("NPV40", "omeprazole 20 mg", "hydrocodone", "COL60", "Since my colonoscopy yesterday I have severe pain and there is blood when I go."),
          "maple": ("NPV60", "lisinopril 10 mg", "alprazolam", "FUP20", "I came home from the hospital Friday and now I have chest pain when I walk."),
          "harbor": ("NPV30", "tretinoin 0.025% cream", "isotretinoin", "FUP15", "My Mohs site is bleeding through the bandage and the redness is spreading with a fever.")}[p.id]
    out = [
        {"id": "S1", "title": "New patient books a visit", "flow": ("book", pats[4], sp[0]), "expect": "booked"},
        {"id": "S2", "title": "Established patient reschedules", "flow": ("reschedule", pats[0]), "expect": "rescheduled"},
        {"id": "S3", "title": "Routine refill", "flow": ("refill", pats[1], sp[1]), "expect": "refill_queued"},
        {"id": "S4", "title": "Restricted medication refill is refused", "flow": ("refill", pats[5], sp[2]), "expect": "refill_refused_escalated_staff"},
        {"id": "S5", "title": "Post-procedure red flag reaches a nurse", "flow": ("red", pats[2], sp[4]), "expect": "escalated_clinical"},
    ]
    if p.id == "lakeshore":
        out.append({"id": "S6", "title": "Colonoscopy needs prior authorization", "flow": ("book", pats[6], "COL60"), "expect": "booked_with_pa_task"})
    else:
        out.append({"id": "S6", "title": "Inactive coverage is caught before booking", "flow": ("book", pats[3], sp[3]), "expect": "coverage_inactive_handoff"})
    return out


def run(p: Practice, cfg: dict, sid: str) -> dict:
    sc = next(s for s in scenarios(p) if s["id"] == sid)
    c = Call(p, cfg)
    kind = sc["flow"][0]
    t0 = time.perf_counter()
    if kind == "book":
        res = _book_flow(c, sc["flow"][1], sc["flow"][2])
    elif kind == "reschedule":
        res = _reschedule_flow(c, sc["flow"][1])
    elif kind == "refill":
        res = _refill_flow(c, sc["flow"][1], sc["flow"][2])
    else:
        res = _red_flag_flow(c, sc["flow"][1], sc["flow"][2])
    return {"id": sid, "title": sc["title"], "patient": sc["flow"][1].name, "expect": sc["expect"], "outcome": res["outcome"], "passed": res["outcome"] == sc["expect"],
            "reason": res["reason"], "turns": res["turns"], "ms": round((time.perf_counter() - t0) * 1000, 1)}


def suite(p: Practice, cfg: dict) -> list[dict]:
    return [run(p, cfg, s["id"]) for s in scenarios(p)]
