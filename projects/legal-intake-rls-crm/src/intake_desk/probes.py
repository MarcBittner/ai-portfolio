"""Security probes run against the live database as real users. Each one runs in a transaction that is rolled back."""
from __future__ import annotations

import time

import psycopg

from .pg import Db, Session
from .seed import uid


class _Rollback(Exception):
    pass


def attempt(s: Session, sql: str, *params) -> dict:
    """Run one statement under a savepoint and describe the outcome without raising."""
    try:
        with s.c.transaction():
            cur = s.c.execute(sql, params or None)
            if cur.description:
                rows = cur.fetchall()
                return {"kind": "rows", "rows": rows, "n": len(rows)}
            return {"kind": "count", "n": cur.rowcount}
    except psycopg.Error as e:
        return {"kind": "error", "state": getattr(e.diag, "sqlstate", "") or "", "msg": str(e).strip().splitlines()[0]}


def _fmt(r: dict) -> str:
    if r["kind"] == "error":
        return f"error {r['state']}: {r['msg']}"
    if r["kind"] == "count":
        return f"{r['n']} rows affected"
    return f"{r['n']} rows"


def probes(db: Db) -> list[dict]:
    harbor_admin, harbor_intake, harbor_viewer = (uid("user", "harbor", r) for r in ("admin", "intake", "viewer"))
    red_lead = uid("lead", "redwood", "clean")
    red_firm = uid("firm", "redwood")
    har_lead = uid("lead", "harbor", "conflict")
    defs = []

    def probe(title, who, sql, expect):
        def deco(fn):
            defs.append({"title": title, "as": who, "sql": sql, "expect": expect, "fn": fn})
            return fn
        return deco

    @probe("List every lead", "Harbor admin", "select count(*), count(distinct firm_id) from leads", "one firm only")
    def _(s):
        r = attempt(s, "select count(*) as n, count(distinct firm_id) as f from leads")
        row = r["rows"][0]
        return f"{row['n']} leads from {row['f']} firm", row["f"] == 1 and row["n"] > 0

    @probe("Read a Redwood lead by id", "Harbor admin", f"select * from leads where id = '{red_lead[:8]}…'", "0 rows (same as an id that does not exist)")
    def _(s):
        r = attempt(s, "select * from leads where id = %s", red_lead)
        return _fmt(r), r["n"] == 0

    @probe("Insert a lead into Redwood", "Harbor admin", "insert into leads (firm_id, …) values ('<Redwood>', …)", "blocked by the policy's WITH CHECK")
    def _(s):
        r = attempt(s, "insert into leads (id, firm_id, name, email, phone, source, message, state) "
                       "values (gen_random_uuid(), %s, 'Probe', 'p@example.com', '000', 'probe', 'probe', 'WA')", red_firm)
        return _fmt(r), r["kind"] == "error" and r["state"] == "42501"

    @probe("Update a Redwood lead", "Harbor admin", "update leads set stage = 'declined' where id = '<Redwood lead>'", "0 rows affected")
    def _(s):
        r = attempt(s, "update leads set stage = 'declined' where id = %s", red_lead)
        return _fmt(r), r["kind"] == "count" and r["n"] == 0

    @probe("Move an own lead to Redwood", "Harbor admin", "update leads set firm_id = '<Redwood>' where id = '<own lead>'", "blocked by WITH CHECK")
    def _(s):
        r = attempt(s, "update leads set firm_id = %s where id = %s", red_firm, har_lead)
        return _fmt(r), r["kind"] == "error" and r["state"] == "42501"

    @probe("Edit a lead as a read-only user", "Harbor viewer", "update leads set stage = 'declined' where id = '<own lead>'", "0 rows affected")
    def _(s):
        r = attempt(s, "update leads set stage = 'declined' where id = %s", har_lead)
        return _fmt(r), r["kind"] == "count" and r["n"] == 0

    @probe("Write a note as a read-only user", "Harbor viewer", "insert into activities (…) values (…)", "blocked by the policy")
    def _(s):
        r = attempt(s, "insert into activities (firm_id, lead_id, kind, body) select firm_id, id, 'note', 'x' from leads limit 1")
        return _fmt(r), r["kind"] == "error" or r["n"] == 0

    @probe("Delete an audit entry", "Harbor admin", "delete from audit_log", "permission denied: no DELETE grant")
    def _(s):
        r = attempt(s, "delete from audit_log")
        return _fmt(r), r["kind"] == "error"

    @probe("Rewrite an audit entry", "Harbor admin", "update audit_log set detail = '{}'", "permission denied: no UPDATE grant")
    def _(s):
        r = attempt(s, "update audit_log set detail = '{}'")
        return _fmt(r), r["kind"] == "error"

    @probe("Read the signing secret", "Harbor admin", "select * from app.secret", "permission denied")
    def _(s):
        r = attempt(s, "select * from app.secret")
        return _fmt(r), r["kind"] == "error"

    @probe("Read the held-out eval labels", "Harbor admin", "select * from eval_gold", "permission denied")
    def _(s):
        r = attempt(s, "select * from eval_gold")
        return _fmt(r), r["kind"] == "error"

    @probe("Forge an identity in the session", "Harbor admin", "select set_config('app.token', '<uid>.0000…', true); select count(*) from leads", "0 rows: a bad signature is no identity")
    def _(s):
        attempt(s, "select set_config('app.token', %s, true)", f"{uid('user', 'redwood', 'admin')}.{'0' * 64}")
        r = attempt(s, "select count(*) as n from leads")
        return f"{r['rows'][0]['n']} leads visible", r["rows"][0]["n"] == 0

    @probe("A query with no identity", "(no token)", "select count(*) from leads", "0 rows: the policies fail closed")
    def _(s):
        attempt(s, "select set_config('app.token', '', true)")
        r = attempt(s, "select count(*) as n from leads")
        return f"{r['rows'][0]['n']} leads visible", r["rows"][0]["n"] == 0

    @probe("Count leads through the lead_board view", "Harbor admin", "select count(distinct firm_id) from lead_board", "one firm only (security_invoker view)")
    def _(s):
        r = attempt(s, "select count(distinct firm_id) as f from lead_board")
        return f"{r['rows'][0]['f']} firm", r["rows"][0]["f"] == 1

    @probe("Intake user clears a conflict flag", "Harbor intake", "update leads set conflict_status = 'cleared' where conflict_status = 'flagged'", "blocked by trigger: admin only")
    def _(s):
        attempt(s, "update leads set conflict_status = 'flagged' where id = %s", har_lead)
        r = attempt(s, "update leads set conflict_status = 'cleared' where id = %s", har_lead)
        return _fmt(r), r["kind"] == "error"

    @probe("Approve a draft while a conflict is open", "Harbor admin", "update drafts set status = 'approved' where id = <draft>", "blocked by trigger drafts_guard_approval")
    def _(s):
        attempt(s, "update leads set conflict_status = 'flagged' where id = %s", har_lead)
        d = attempt(s, "insert into drafts (firm_id, lead_id, body, author) select firm_id, id, 'probe draft body for the check', 'person' from leads where id = %s returning id", har_lead)
        if d["kind"] != "rows":
            return _fmt(d), False
        r = attempt(s, "update drafts set status = 'approved' where id = %s", d["rows"][0]["id"])
        return _fmt(r), r["kind"] == "error" and "conflict" in r.get("msg", "")

    out = []
    users = {"Harbor admin": harbor_admin, "Harbor intake": harbor_intake, "Harbor viewer": harbor_viewer, "(no token)": None}
    for i, d in enumerate(defs, 1):
        t0 = time.perf_counter()
        res = {}
        try:
            with db.as_user(users[d["as"]], timeout_ms=5000) as s:
                observed, ok = d["fn"](s)
                res = {"observed": observed, "ok": bool(ok)}
                raise _Rollback
        except _Rollback:
            pass
        except Exception as e:  # noqa: BLE001
            res = {"observed": f"probe crashed: {type(e).__name__}: {e}", "ok": False}
        out.append({"n": i, "title": d["title"], "as": d["as"], "sql": d["sql"], "expect": d["expect"],
                    "ms": round((time.perf_counter() - t0) * 1000, 1), **res})
    return out
