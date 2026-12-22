"""One operator's day: approvals, improvements, escalations, qualification and the weekly 1:1."""

from .data import BUYER_PERSONAS
from .engine import BASE_CONFIG, CHECKS, ESCALATE, FOLLOW_UP_STANDARD_DAYS, kpis, replay, run_day, summary


class Refused(ValueError):
    pass


class Desk:
    def __init__(self) -> None:
        self.config = dict(BASE_CONFIG)
        self.day = run_day(self.config)
        self.log: list[dict] = []
        self.escalations: list[dict] = []
        self.handoffs: list[dict] = []

    def _note(self, event: str, detail: str) -> None:
        self.log.append({"n": len(self.log) + 1, "event": event, "detail": detail})

    def issues(self) -> list[dict]:
        holds = summary(self.day)["holds_by_check"]
        out = []
        for check, n in holds.items():
            if n:
                label, where, key, value = CHECKS[check]
                out.append({"check": check, "problem": label, "held": n, "fix_in": where, "setting": key, "proposed": value})
        out.sort(key=lambda i: -i["held"])
        if self.config["workflow.follow_up_after_days"] > FOLLOW_UP_STANDARD_DAYS:
            out.append(
                {
                    "check": "cadence",
                    "problem": f"Follow-ups wait longer than the {FOLLOW_UP_STANDARD_DAYS}-day standard",
                    "held": 0,
                    "fix_in": "workflow configuration",
                    "setting": "workflow.follow_up_after_days",
                    "proposed": FOLLOW_UP_STANDARD_DAYS,
                }
            )
        return out

    def state(self) -> dict:
        return {
            "kpis": kpis(self.day),
            "summary": summary(self.day),
            "issues": self.issues(),
            "drafts": self.day["drafts"],
            "skipped": self.day["skipped"],
            "config": self.config,
            "log": self.log,
            "escalations": self.escalations,
            "handoffs": self.handoffs,
        }

    def approve(self, ids: list[str] | None) -> int:
        """ids=None approves every passing draft. A held draft can never be executed."""
        if ids is not None:
            held = [d["id"] for d in self.day["drafts"] if d["id"] in ids and d["failed"]]
            if held:
                raise Refused(f"held work cannot be approved: {', '.join(held)}")
        n = 0
        for d in self.day["drafts"]:
            if d["status"] == "awaiting_approval" and (ids is None or d["id"] in ids):
                d["status"] = "executed"
                n += 1
        self._note("approved", f"{n} drafts approved and sent")
        return n

    def change(self, key: str, value, approved_by: str) -> dict:
        if key in ESCALATE:
            item = {"setting": key, "kind": ESCALATE[key], "requested": value}
            self.escalations.append(item)
            self._note("escalated", f"{key} needs a {item['kind']} decision; nothing changed")
            return {"verdict": "escalated", "why": f"this is a {item['kind']} change", "applied": False}
        if key not in self.config:
            raise Refused(f"unknown setting: {key}")
        if type(value) is not type(self.config[key]):
            raise Refused(f"{key} takes a {type(self.config[key]).__name__}")
        allowed = {"research.industry_source": ("crm", "enrichment"), "contacts.min_email_status": ("risky", "verified")}
        if key in allowed and value not in allowed[key]:
            raise Refused(f"{key} takes one of {', '.join(allowed[key])}")
        if not approved_by.strip():
            raise Refused("a change needs a named approver")
        result = replay(self.config, key, value)
        result["applied"] = result["verdict"] == "verified"
        old = self.config[key]
        if result["applied"]:
            self.config[key] = value
            sent = {d["id"]: d for d in self.day["drafts"] if d["status"] == "executed"}
            self.day = run_day(self.config)
            self.day["drafts"] = [sent.pop(d["id"], d) for d in self.day["drafts"]] + list(sent.values())
        self._note(result["verdict"], f"{key}: {old} -> {value}, approved by {approved_by.strip()}. {result['why']}")
        return result

    def qualify(self, account_id: str, budget: str, authority: str, need: str, timing: str) -> dict:
        draft = next((d for d in self.day["drafts"] if d["id"] == account_id), None)
        if draft is None:
            raise Refused("no draft for that account today")
        fields = {"Budget": budget, "Authority": authority, "Need": need, "Timing": timing}
        missing = [k for k, v in fields.items() if len(v.strip()) < 8]
        verdict = "qualified" if not missing else "nurture" if "Need" not in missing else "not qualified"
        note = [f"{draft['account']} | {draft['contact']}, {draft['title']}", f"Why this account: {draft['evidence']}"]
        note += [f"{k}: {v.strip() or 'not asked'}" for k, v in fields.items()]
        note.append(f"Result: {verdict}" + (f"; ask next: {', '.join(missing)}" if missing else "; book the account executive"))
        coaching = None
        if "Authority" in missing and draft["title"] not in BUYER_PERSONAS:
            coaching = "contacts.require_buyer_persona: the call reached someone who cannot decide"
        item = {"account": draft["account"], "verdict": verdict, "missing": missing, "note": "\n".join(note), "agent_feedback": coaching}
        self.handoffs.append(item)
        self._note("handoff", f"{draft['account']}: {verdict}")
        return item

    def weekly(self) -> str:
        lines = ["# Outbound agents: 1:1 review", "", "## Activity against target"]
        for k in kpis(self.day):
            short = "" if k["met"] else " (short)"
            lines.append(f"- {k['kpi'].replace('_', ' ')}: {k['actual']} of {k['target']}{short}")
        lines += ["", "## Root causes still open"]
        lines += [f"- {i['problem']}: {i['held']} held, fix in {i['fix_in']}" for i in self.issues()] or ["- none"]
        lines += ["", "## Corrective actions"]
        actions = [f"- {e['event']}: {e['detail']}" for e in self.log if e["event"] in ("verified", "rejected", "no_effect")]
        lines += actions or ["- none yet"]
        lines += ["", "## Needs your decision"]
        lines += [f"- {e['setting']} ({e['kind']})" for e in self.escalations] or ["- nothing"]
        lines += ["", "## Coaching"]
        lines += [f"- {h['agent_feedback']}" for h in self.handoffs if h["agent_feedback"]] or ["- none raised from calls"]
        return "\n".join(lines) + "\n"
