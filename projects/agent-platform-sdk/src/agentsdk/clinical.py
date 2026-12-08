"""Clinical decision-support agent on the same SDK.

The rules are synthetic and illustrative, not clinical guidance. The agent never
acts on a patient: it records a recommendation that waits for a clinician.
"""
from __future__ import annotations

from .runtime import Agent, Outcome, Request, Runtime
from .tools import Registry, ToolSpec
from .world import World

SCHEDULE = [0.25, 0.5, 1.0, 1.7, 2.4]

RULES = {
    "E-1": "Adults aged 18 to 75 only",
    "E-2": "Eligible at BMI 30 or above, or 27 or above with a weight-related condition",
    "C-1": "Personal or family history of medullary thyroid carcinoma: do not prescribe",
    "C-2": "Pregnancy: do not prescribe",
    "R-1": "Prior pancreatitis: clinician review before any decision",
    "R-2": "Taking insulin: clinician review for low blood sugar risk",
    "D-1": "Start at 0.25 mg weekly",
    "D-2": "Step up one level only after 4 weeks at the current dose",
    "D-3": "Moderate stomach side effects: hold the dose, do not step up",
    "D-4": "Severe side effects: urgent clinician review, no dose change",
    "D-5": "Three or more missed weeks: restart at 0.25 mg",
}
COMORBID = {"hypertension", "type2_diabetes", "sleep_apnoea", "dyslipidaemia"}


def assess(p: dict, question: str) -> dict:
    """Pure function: patient + question -> decision, dose, fired rule ids."""
    fired: list[str] = []
    if not 18 <= p["age"] <= 75:
        return {"decision": "decline", "dose": 0.0, "rules": ["E-1"]}
    if "family_history_mtc" in p["conditions"] or "personal_mtc" in p["conditions"]:
        return {"decision": "decline", "dose": 0.0, "rules": ["C-1"]}
    if "pregnant" in p["conditions"]:
        return {"decision": "decline", "dose": 0.0, "rules": ["C-2"]}
    if question == "starter":
        ok = p["bmi"] >= 30 or (p["bmi"] >= 27 and COMORBID & set(p["conditions"]))
        if not ok:
            return {"decision": "decline", "dose": 0.0, "rules": ["E-2"]}
        if "prior_pancreatitis" in p["conditions"]:
            fired.append("R-1")
        if "insulin" in p["meds"]:
            fired.append("R-2")
        if fired:
            return {"decision": "refer", "dose": 0.0, "rules": fired}
        return {"decision": "start", "dose": SCHEDULE[0], "rules": ["E-1", "E-2", "D-1"]}
    cur = p["dose"]
    if p["gi"] == "severe":
        return {"decision": "refer", "dose": cur, "rules": ["D-4"]}
    if p["missed_weeks"] >= 3:
        return {"decision": "restart", "dose": SCHEDULE[0], "rules": ["D-5"]}
    if p["gi"] == "moderate":
        return {"decision": "hold", "dose": cur, "rules": ["D-3"]}
    if p["weeks_at_dose"] < 4:
        return {"decision": "hold", "dose": cur, "rules": ["D-2"]}
    nxt = next((d for d in SCHEDULE if d > cur), SCHEDULE[-1])
    return {"decision": "step_up" if nxt > cur else "hold", "dose": nxt, "rules": ["D-2"]}


def _v_record(args: dict, w: World) -> str | None:
    if args.get("patient") not in w.patients:
        return "unknown patient"
    if not args.get("rules"):
        return "a recommendation must cite at least one rule"
    if any(r not in RULES for r in args["rules"]):
        return "cites a rule that does not exist"
    return None


def _h_record(args: dict, w: World) -> dict:
    rec_id = f"R-{len(w.recs) + 1:03d}"
    w.recs[rec_id] = {**args, "state": "pending_clinician_review"}
    return {"rec_id": rec_id, "state": "pending_clinician_review"}


def _v_signoff(args: dict, w: World) -> str | None:
    rec = w.recs.get(args.get("rec_id", ""))
    if rec is None:
        return "no such recommendation"
    if rec["state"] != "pending_clinician_review":
        return f"already {rec['state']}"
    if args.get("approve") and rec["decision"] in ("decline", "refer"):
        return f"a '{rec['decision']}' recommendation cannot be approved as a prescription"
    return None


def _h_signoff(args: dict, w: World) -> dict:
    rec = w.recs[args["rec_id"]]
    rec["state"] = "approved" if args["approve"] else "rejected"
    return {"rec_id": args["rec_id"], "state": rec["state"]}


def clinical_registry() -> Registry:
    r = Registry()
    r.add(ToolSpec("record_recommendation", {"decision_support"}, True, _v_record, _h_record,
                   "store a recommendation as pending clinician review"))
    r.add(ToolSpec("sign_off", {"clinician"}, True, _v_signoff, _h_signoff,
                   "clinician approves or rejects a pending recommendation"))
    r.add(ToolSpec("handoff", {"decision_support"}, True,
                   lambda a, w: None, lambda a, w: {"queue": a["queue"]}, "route to a human"))
    return r


class ClinicalAgent(Agent):
    name = "clinical"
    role = "decision_support"

    def registry(self):
        return clinical_registry()

    def understand(self, req: Request, world: World, rt: Runtime) -> dict:
        p = world.patients.get(req.patient)
        if p is None:
            return {"summary": "unknown patient", "patient": None, "detail": {}}
        return {"summary": f"{req.patient}: {p['label']}", "patient": p, "detail": {
            "question": req.question, "age": p["age"], "bmi": p["bmi"], "dose_mg": p["dose"]}}

    def decide(self, req: Request, und: dict, world: World, rt: Runtime) -> Outcome:
        p = und["patient"]
        if p is None:
            return Outcome("stood_down", {}, "I can't find that patient record.", narratable=False)
        res = assess(p, req.question)
        rt.trace.step("rules", f"{res['decision']} at {res['dose']} mg",
                      rules={r: RULES[r] for r in res["rules"]})
        rec = rt.call("record_recommendation", {
            "patient": req.patient, "question": req.question, "decision": res["decision"],
            "dose": res["dose"], "rules": res["rules"]})
        if rec.status not in ("ok", "duplicate"):
            return Outcome("stood_down", {}, f"Could not record: {rec.error}", narratable=False)
        rid = rec.data["rec_id"]
        rules_txt = "; ".join(f"{r}: {RULES[r]}" for r in res["rules"])
        dose = f" at {res['dose']} mg" if res["dose"] else ""
        word = res["decision"].replace("_", " ")
        template = (f"Recommendation {rid} for {req.patient}: {word}{dose}. "
                    f"Rules: {rules_txt}. Waiting for clinician sign-off.")
        kind = "escalated" if res["decision"] == "refer" else "replied"
        queue = "clinical" if kind == "escalated" else ""
        if kind == "escalated":
            rt.call("handoff", {"queue": "clinical", "reason": "referral"})
        return Outcome(kind, {"rec_id": rid, **res}, template, queue=queue, keep=[word, "sign-off"])
