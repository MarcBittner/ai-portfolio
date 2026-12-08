"""Orchestration: read -> assist -> analyse -> narrate -> verify, plus reviewer actions."""

from datetime import date, timedelta

from . import assist, guardrail, llm
from .analysis import DEFENCES, analyse, date_s, money_s
from .extract import STATE_CODES, Field, extract, parse_date
from .store import Store
from .verify import BAD_MODEL_OUTPUT, check_narration

OVERRIDABLE = {"amount", "served_date", "state", "service_method", "last_payment", "plaintiff_type"}
NARRATE_SYSTEM = "You explain a debt lawsuit to the person sued, in plain English. Use only the facts given."


class Rejected(ValueError):
    pass


def _narration_prompt(a: dict) -> str:
    dl = a["deadline"]
    defs = ", ".join(
        f"{d['id']} ({d['title']})" for d in a["defences"] if d["status"] == "applies" and d["id"] != "D-GENERAL"
    )
    amt = a["fields"]["amount"]["value"]
    return (
        f"Facts computed by code. Claim: {money_s(float(amt)) if amt else 'unknown'}. "
        + (
            f"Answer due: {date_s(date.fromisoformat(dl['date']))}, {dl['days_left']} days from today. "
            if dl
            else "Deadline unknown. "
        )
        + f"Defences that apply: {defs or 'none besides the general denial'}. "
        "Write two short sentences. State the claim and due date exactly as given and cite defence ids in square brackets."
    )


def narrate(a: dict, simulate_bad: bool, visitor: str) -> dict:
    if simulate_bad:
        raw, model = (
            BAD_MODEL_OUTPUT,
            {
                "tier": "scripted",
                "label": "scripted wrong output, to show the checks",
                "model": "",
                "ms": 0,
                "answered": True,
            },
        )
    else:
        res = llm.complete(NARRATE_SYSTEM, _narration_prompt(a), max_tokens=60, visitor=visitor)
        raw, model = (res.text.strip() if res.answered else None), res.to_dict()
    if not raw:
        return {
            "source": "template",
            "model": model,
            "raw": None,
            "text": a["template_narration"],
            "dropped_ids": [],
            "drift": [],
            "overridden": False,
        }
    checked = check_narration(raw, a)
    return {"source": "template" if checked["overridden"] else "model", "model": model, "raw": raw, **checked}


class Service:
    def __init__(self, store: Store):
        self.store = store

    def create(self, text: str, as_of: date, simulate_bad: bool = False, visitor: str = "") -> int:
        fields, log = assist.run(text, extract(text), visitor)
        a = analyse(fields, as_of)
        nar = narrate(a, simulate_bad, visitor)
        cid = self.store.add_case(text, as_of.isoformat(), log, nar)
        self.store.audit(
            "system",
            "analyse",
            cid,
            {"narration": nar["source"], "tier": nar["model"]["tier"] if nar["model"] else None},
        )
        return cid

    def _fields(self, c: dict) -> tuple[dict[str, Field], list[dict]]:
        fields = extract(c["text"])
        for p in c["assist"].get("proposals", []):
            if p["accepted"] and fields[p["field"]].confidence < 0.7:
                v, _ = assist.grounded(p["field"], p["proposed"], c["text"])
                fields[p["field"]] = Field(
                    p["field"],
                    v,
                    0.7,
                    "llm",
                    fields[p["field"]].span,
                    "model proposed; value verified present in the text",
                )
        ovs = self.store.overrides(c["id"])
        for o in ovs:
            old = fields.get(o["field"])
            fields[o["field"]] = Field(
                o["field"], o["new"], 1.0, "reviewer", old.span if old else "", f"set by {o['actor']}: {o['reason']}"
            )
        return fields, ovs

    def view(self, case_id: int) -> dict | None:
        c = self.store.case(case_id)
        if not c:
            return None
        fields, ovs = self._fields(c)
        a = analyse(fields, date.fromisoformat(c["as_of"]))
        nar = c["narration"]
        if ovs:
            nar = {"source": "template", "model": None, "raw": None, "text": a["template_narration"], "dropped_ids": [],
                   "drift": [], "overridden": False, "note": "Rebuilt from code because a reviewer changed the facts."}  # fmt: skip
        approval = next((e for e in reversed(self.store.audit_log(case_id)) if e["action"] == "approve"), None)
        return {"id": case_id, "text": c["text"], **a, "narration": nar, "assist": c["assist"], "overrides": ovs,
                "approval": approval, "audit": self.store.audit_log(case_id)}  # fmt: skip

    def override(self, case_id: int, field: str, value: str, reason: str, actor: str) -> dict:
        c = self.store.case(case_id)
        if not c:
            raise Rejected("no such case")
        if field not in OVERRIDABLE:
            raise Rejected(f"{field} cannot be overridden")
        if not reason.strip():
            raise Rejected("a reason is required")
        value = value.strip()
        if field == "amount":
            try:
                value = f"{float(value.replace('$', '').replace(',', '')):.2f}"
            except ValueError:
                raise Rejected("amount must be a number") from None
        elif field in ("served_date", "last_payment"):
            p = parse_date(value)
            if not p:
                raise Rejected("date must look like 2026-12-03")
            value = p[0].isoformat()
        elif field == "state" and value.upper() not in STATE_CODES:
            raise Rejected("state must be a 2-letter code")
        elif field == "state":
            value = value.upper()
        elif field == "service_method" and value not in ("personal", "substitute", "mail", "posting"):
            raise Rejected("method must be personal, substitute, mail or posting")
        elif field == "plaintiff_type" and value not in ("debt_buyer", "original_creditor", "unknown"):
            raise Rejected("plaintiff type must be debt_buyer, original_creditor or unknown")
        old = self._fields(c)[0].get(field)
        self.store.add_override(case_id, field, old.value if old else None, value, reason.strip(), actor)
        self.store.audit(
            actor,
            "override",
            case_id,
            {"field": field, "old": old.value if old else None, "new": value, "reason": reason.strip()},
        )
        return self.view(case_id)

    def approve(self, case_id: int, reviewer: str, note: str) -> dict:
        v = self.view(case_id)
        if not v:
            raise Rejected("no such case")
        if v["needs_reviewer"] and not note.strip():
            raise Rejected("this case was escalated: approving needs a written note from the reviewer")
        dl = v["deadline"]
        sim = {"filed": False, "note": "Simulation only: nothing was sent to a court."}
        if dl:
            d = date.fromisoformat(dl["date"])
            sim["reminders"] = [(d - timedelta(days=7)).isoformat(), (d - timedelta(days=2)).isoformat(), d.isoformat()]
        self.store.audit(
            reviewer,
            "approve",
            case_id,
            {"note": note.strip(), "simulation": sim, "escalations": [e["id"] for e in v["escalations"]]},
        )
        return self.view(case_id)

    def ask(self, case_id: int | None, question: str, actor: str = "consumer") -> dict:
        g = guardrail.check(question)
        if g:
            self.store.audit(actor, "refused", case_id, {"code": g["code"], "question": question[:200]})
            return g
        v = self.view(case_id) if case_id else None
        kind = guardrail.intent(question)
        if v is None or kind is None:
            self.store.audit(actor, "escalated-question", case_id, {"question": question[:200]})
            return {"refused": False, "escalated": True, "model_called": False,
                    "message": "I can't answer that from the summons. It was added to the human reviewer's queue."}  # fmt: skip
        dl = v["deadline"]
        if kind == "deadline":
            msg = (
                f"Your answer is due {date_s(date.fromisoformat(dl['date']))} ({dl['days_left']} days from {date_s(date.fromisoformat(v['as_of']))})."
                if dl
                else "The deadline could not be computed."
            )
        elif kind == "amount":
            a = v["fields"]["amount"]["value"]
            msg = f"The summons claims {money_s(float(a))}." if a else "No claim amount could be read."
        elif kind == "defences":
            ids = [f"{d['id']} {DEFENCES[d['id']][0]}" for d in v["defences"] if d["status"] == "applies"]
            msg = "Defences that apply from the facts: " + "; ".join(ids) + "."
        else:
            msg = "If no answer is filed by the deadline, the plaintiff can ask the court for a default judgment."
        self.store.audit(actor, "answered", case_id, {"intent": kind})
        return {"refused": False, "escalated": False, "model_called": False, "message": msg}
