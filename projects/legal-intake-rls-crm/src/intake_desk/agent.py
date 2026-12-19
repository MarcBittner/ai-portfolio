"""The intake agent and the reviewer actions. Every write goes through the caller's row-level security."""
from __future__ import annotations

import json
import re
from datetime import date

import psycopg

from . import draft as drafts
from . import rag, redact, rules, trace
from .pg import Db, Session


class Forbidden(Exception):
    def __init__(self, msg: str, detail: dict | None = None):
        super().__init__(msg)
        self.detail = detail or {}


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


def member(s: Session) -> dict:
    rows = s.rows("select user_id, firm_id, name, role from members where user_id = app.uid()")
    if not rows:
        raise Forbidden("no valid identity for this request")
    return rows[0]


def audit(s: Session, who: dict, action: str, entity: str, entity_id, detail: dict) -> None:
    s.exec("insert into audit_log (firm_id, actor, actor_name, action, entity, entity_id, detail) values (%s,%s,%s,%s,%s,%s,%s)",
           who["firm_id"], who["user_id"], who["name"], action, entity, str(entity_id), json.dumps(detail))


def _lead(s: Session, lead_id: str) -> dict:
    rows = s.rows("select * from leads where id = %s", lead_id)
    if not rows:
        raise NotFound("lead not found")
    return rows[0]


def analyze(s: Session, lead: dict, firm: dict, registry: list[dict], as_of: date) -> dict:
    with trace.span("agent", "redact identifiers"):
        red, counts = redact.redact(lead["message"], lead["name"])
    with trace.span("agent", "classify case type"):
        cls = rules.classify(red)
    ct = cls["case_type"]
    with trace.span("agent", "filing-window rule"):
        sol = rules.deadline(ct, lead["state"], lead["incident_date"], as_of)
    with trace.span("agent", "conflict check"):
        hits = rules.conflicts(lead["opposing_party"], registry)
    chunks = rag.retrieve(s, str(lead["firm_id"]), red, ct)
    with trace.span("agent", "fit score"):
        fit = rules.fit_score(firm["slug"], ct, sol, red)
    return {"redacted": red, "redactions": counts, "case_type": ct, "case_label": rules.CASE_LABEL.get(ct or "", None),
            "classification": cls, "sol": sol, "conflict": {"flagged": bool(hits), "matches": hits}, "fit": fit, "chunks": chunks}


def run(db: Db, uid: str, lead_id: str, as_of: date | None = None) -> dict:
    as_of = as_of or date.today()
    try:
        with db.as_user(uid) as s:
            who = member(s)
            lead = _lead(s, lead_id)
            firm = s.rows("select id, slug, name, phone from firms where id = %s", lead["firm_id"])[0]
            registry = s.rows("select party, matter from conflicts_registry where firm_id = %s", lead["firm_id"])
            a = analyze(s, lead, firm, registry, as_of)
            text, cites = drafts.template(firm, a)
            facts = drafts.facts_for(firm, lead, a)
            status = "flagged" if a["conflict"]["flagged"] and lead["conflict_status"] != "cleared" else lead["conflict_status"]
            n = s.exec("update leads set case_type = %s, score = %s, sol_deadline = %s, conflict_status = %s, stage = case when stage in ('new','review') then 'review' else stage end where id = %s",
                       a["case_type"], a["fit"]["score"], a["sol"]["deadline"], status, lead_id)
            if n == 0:
                raise Forbidden("your role cannot change leads", policy_hint("leads", "update", who))
            s.exec("update drafts set status = 'superseded' where lead_id = %s and status = 'pending'", lead_id)
            row = s.one("insert into drafts (firm_id, lead_id, body, citations, author, facts) values (%s,%s,%s,%s,%s,%s) returning id",
                        lead["firm_id"], lead_id, text, json.dumps(cites), "template", json.dumps(facts))
            s.exec("insert into activities (firm_id, lead_id, kind, body) values (%s,%s,'agent','Intake agent analysed the message')", lead["firm_id"], lead_id)
            audit(s, who, "agent.analyze", "lead", lead_id, {"case_type": a["case_type"], "score": a["fit"]["score"],
                                                              "conflict": a["conflict"]["flagged"], "sol": a["sol"]["status"]})
    except psycopg.errors.InsufficientPrivilege as e:
        raise Forbidden("row-level security blocked this write", {"db_error": str(e).splitlines()[0]}) from e
    a["draft_id"] = row["id"]
    a["draft"] = {"id": row["id"], "body": text, "author": "template", "citations": cites}
    a["facts"] = facts
    a["conflict_status"] = status
    return a


def model_draft(db: Db, uid: str, lead_id: str, as_of: date | None = None) -> dict:
    with db.as_user(uid, read_only=True) as s:
        lead = _lead(s, lead_id)
        firm = s.rows("select id, slug, name, phone from firms where id = %s", lead["firm_id"])[0]
        cur = s.rows("select id, body, facts from drafts where lead_id = %s and status = 'pending' order by id desc limit 1", lead_id)
    if not cur:
        raise NotFound("run the intake agent first")
    base, facts = cur[0]["body"], cur[0]["facts"]
    red, _ = redact.redact(lead["message"], lead["name"])
    res = drafts.model_rewrite(red, base, facts, lead["name"])
    if not res["ok"]:
        return {"accepted": False, "reason": res["reason"], "rejected_text": res.get("text")}
    cites = sorted({int(x) for x in re.findall(r"\[P(\d+)\]", res["text"])})
    with db.as_user(uid) as s:
        who = member(s)
        s.exec("update drafts set status = 'superseded' where lead_id = %s and status = 'pending'", lead_id)
        row = s.one("insert into drafts (firm_id, lead_id, body, citations, author, facts) values (%s,%s,%s,%s,'model',%s) returning id",
                    lead["firm_id"], lead_id, res["text"], json.dumps(cites), json.dumps(facts))
        audit(s, who, "draft.model", "draft", row["id"], {"validated": True})
    return {"accepted": True, "draft": {"id": row["id"], "body": res["text"], "author": "model", "citations": cites}, "firm": firm["name"]}


def hydrate(body: str, lead_name: str) -> str:
    return body.replace("[CLIENT_FIRST]", lead_name.split()[0])


def edit(db: Db, uid: str, draft_id: int, body: str) -> dict:
    body = body.strip()
    if not 20 <= len(body) <= 2000:
        raise ValueError("draft must be 20 to 2000 characters")
    try:
        with db.as_user(uid) as s:
            who = member(s)
            old = s.rows("select * from drafts where id = %s", draft_id)
            if not old or old[0]["status"] != "pending":
                raise NotFound("no pending draft with that id")
            o = old[0]
            if s.exec("update drafts set status = 'superseded' where id = %s", draft_id) == 0:
                raise Forbidden("your role cannot change drafts", policy_hint("drafts", "update", who))
            row = s.one("insert into drafts (firm_id, lead_id, body, citations, author, facts) values (%s,%s,%s,%s,'person',%s) returning id",
                        o["firm_id"], o["lead_id"], body, json.dumps(o["citations"]), json.dumps(o["facts"]))
            audit(s, who, "draft.edit", "draft", row["id"], {"from": draft_id})
    except psycopg.errors.InsufficientPrivilege as e:
        raise Forbidden("row-level security blocked this write", {"db_error": str(e).splitlines()[0]}) from e
    return {"id": row["id"], "body": body, "author": "person"}


def approve(db: Db, uid: str, draft_id: int) -> dict:
    try:
        with db.as_user(uid) as s:
            who = member(s)
            rows = s.rows("select d.*, l.name as lead_name, l.email as lead_email, l.firm_id as lf from drafts d join leads l on l.id = d.lead_id where d.id = %s", draft_id)
            if not rows or rows[0]["status"] != "pending":
                raise NotFound("no pending draft with that id")
            d = rows[0]
            try:
                n = s.exec("update drafts set status = 'approved', decided_by = %s, decided_at = now() where id = %s", who["user_id"], draft_id)
            except psycopg.errors.RaiseException as e:
                raise Conflict(str(e).splitlines()[0]) from e
            if n == 0:
                raise Forbidden("your role cannot approve drafts", policy_hint("drafts", "update", who))
            declined = d["facts"].get("sol_status") == "expired"
            stage = "declined" if declined else "contacted"
            s.exec("update leads set stage = %s where id = %s", stage, d["lead_id"])
            body = hydrate(d["body"], d["lead_name"])
            s.exec("insert into outbox (firm_id, lead_id, to_email, subject, body) values (%s,%s,%s,%s,%s)",
                   d["firm_id"], d["lead_id"], d["lead_email"], "Your inquiry to " + d["facts"].get("firm", "our firm"), body)
            s.exec("insert into activities (firm_id, lead_id, kind, body) values (%s,%s,'email_sent',%s)", d["firm_id"], d["lead_id"], f"Reply queued after review by {who['name']}")
            audit(s, who, "draft.approve", "draft", draft_id, {"author": d["author"], "stage": stage})
    except psycopg.errors.InsufficientPrivilege as e:
        raise Forbidden("row-level security blocked this write", {"db_error": str(e).splitlines()[0]}) from e
    return {"stage": stage, "outbox_body": body}


def reject(db: Db, uid: str, draft_id: int, note: str = "") -> dict:
    try:
        with db.as_user(uid) as s:
            who = member(s)
            rows = s.rows("select lead_id from drafts where id = %s and status = 'pending'", draft_id)
            if not rows:
                raise NotFound("no pending draft with that id")
            if s.exec("update drafts set status = 'rejected', note = %s, decided_by = %s, decided_at = now() where id = %s", note[:300], who["user_id"], draft_id) == 0:
                raise Forbidden("your role cannot reject drafts", policy_hint("drafts", "update", who))
            s.exec("update leads set stage = 'new' where id = %s", rows[0]["lead_id"])
            audit(s, who, "draft.reject", "draft", draft_id, {"note": note[:300]})
    except psycopg.errors.InsufficientPrivilege as e:
        raise Forbidden("row-level security blocked this write", {"db_error": str(e).splitlines()[0]}) from e
    return {"stage": "new"}


def clear_conflict(db: Db, uid: str, lead_id: str) -> dict:
    try:
        with db.as_user(uid) as s:
            who = member(s)
            lead = _lead(s, lead_id)
            if lead["conflict_status"] != "flagged":
                raise Conflict("this lead has no open conflict flag")
            if s.exec("update leads set conflict_status = 'cleared' where id = %s", lead_id) == 0:
                raise Forbidden("your role cannot change leads", policy_hint("leads", "update", who))
            audit(s, who, "conflict.clear", "lead", lead_id, {"party": lead["opposing_party"]})
    except psycopg.errors.InsufficientPrivilege as e:
        raise Forbidden(str(e).splitlines()[0], {"db_error": str(e).splitlines()[0], "trigger": "leads_guard_conflict"}) from e
    return {"conflict_status": "cleared"}


def create_lead(db: Db, uid: str, name: str, email: str, phone: str, message: str, state_override: str | None = None) -> dict:
    import uuid
    try:
        with db.as_user(uid) as s:
            who = member(s)
            firm = s.rows("select state from firms where id = %s", who["firm_id"])[0]
            lid = str(uuid.uuid4())
            s.exec("insert into leads (id, firm_id, name, email, phone, source, message, state) values (%s,%s,%s,%s,%s,'web form',%s,%s)",
                   lid, who["firm_id"], name[:80], email[:120], phone[:30], message[:3000], firm["state"])
            audit(s, who, "lead.create", "lead", lid, {"source": "web form"})
    except psycopg.errors.InsufficientPrivilege as e:
        raise Forbidden("row-level security blocked this write", {"db_error": str(e).splitlines()[0]}) from e
    return {"id": lid}


def policy_hint(table: str, cmd: str, who: dict) -> dict:
    return {"table": table, "command": cmd, "your_role": who["role"], "needs": "admin or intake"}
