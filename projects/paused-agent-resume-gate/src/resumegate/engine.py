"""Plan a credit run, hold it for approval, work it, and bring it back after the worker died."""
import hashlib
import json
import uuid
from datetime import date

from .rules import NEEDS_PERSON, WORKER_CAN_ACT, Action, Approval, Attempt, Decision, Lookup, decide
from .store import TOOLS, Store, wall

LEASE_SECONDS = 20
MAX_RUNS = 8
TOOL_FOR = {"autopay": "billing.credit", "till": "gift_card.load"}


class Conflict(Exception):
    """The world moved, or the question is not open."""


class Refused(Exception):
    """The request itself cannot become a run."""


class Killed(Exception):
    """Stands in for SIGKILL when a run is worked inside the calling process."""


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def amount(dues_cents: int, days: int, terms: dict) -> int:
    n, d = dues_cents * days * terms["percent"], 30 * 100
    cents = (2 * n + d) // (2 * d)
    return min(cents, terms["cap_cents"]) if terms["cap_cents"] is not None else cents


def closed_days(first: str, last: str) -> int:
    return (date.fromisoformat(last) - date.fromisoformat(first)).days + 1


def terms_of(s: Store, tenant: str) -> dict:
    return {k: v["value"] for k, v in s.policy(tenant)["terms"].items()}


def owed(m: dict | None, amenity: str, days: int, terms: dict) -> tuple[dict | None, str]:
    """The credit call this member should get as the records stand now, or why there is none."""
    if m is None:
        return None, "not a member of this business"
    if m["status"] != "active":
        return None, f"membership is {m['status']}"
    if m["desk_credit"] == amenity:
        return None, "already credited at the front desk"
    if days < terms["min_days"]:
        return None, f"the policy starts at {terms['min_days']} days and this closure lasted {days}"
    cents = amount(m["dues_cents"], days, terms)
    if cents <= 0:
        return None, "the credit comes to nothing"
    return {"tool": TOOL_FOR[m["pays"]], "tenant": m["tenant"], "member": m["id"], "amount_cents": cents}, ""


def facts(m: dict, terms: dict) -> dict:
    return {"dues": money(m["dues_cents"]), "pays by": m["pays"], "status": m["status"],
            "front desk credit": m["desk_credit"] or "none", "policy share": f"{terms['percent']}%",
            "policy cap": money(terms["cap_cents"]) if terms["cap_cents"] is not None else "none"}


def digest(run: int, action: int, call: dict) -> str:
    return hashlib.sha256(json.dumps([run, action, call], sort_keys=True).encode()).hexdigest()[:16]


def _run(s: Store, run: int):
    r = s.j.execute("SELECT * FROM run WHERE id=?", (run,)).fetchone()
    if not r:
        raise Refused(f"There is no run {run}")
    return r


# Planning

def plan(s: Store, tenant: str, amenity: str, first: str, last: str, ids: list[str]) -> int:
    days = closed_days(first, last)
    if days < 1:
        raise Refused("The last closed day is before the first one")
    ids = list(dict.fromkeys(ids))
    if not ids:
        raise Refused("Name at least one member")
    with s.tx():
        if s.j.execute("SELECT COUNT(*) FROM run").fetchone()[0] >= MAX_RUNS:
            raise Refused(f"This sample holds {MAX_RUNS} runs. Reset the sample data to go on")
        policy, terms = s.policy(tenant), terms_of(s, tenant)
        if days < terms["min_days"]:
            raise Refused(f"The policy starts at {terms['min_days']} days and this closure lasted {days}")
        covered = {r["member"]: r["id"] for r in s.j.execute(
            "SELECT a.member, r.id FROM action a JOIN run r ON r.id=a.run WHERE r.tenant=? AND r.amenity=? "
            "AND r.first_day<=? AND r.last_day>=? AND a.kind='credit' AND a.closed IS NULL",
            (tenant, amenity, last, first))}
        planned, left_out = [], []
        for i in ids:
            call, why = owed(s.member(tenant, i), amenity, days, terms)
            if call and i in covered:
                call, why = None, f"already has a credit in run {covered[i]} for these days"
            if call:
                planned.append(i)
            else:
                left_out.append({"member": i, "reason": why})
        if not planned:
            raise Refused("Nobody to credit. " + "; ".join(f"{o['member']}: {o['reason']}" for o in left_out[:3]))
        run = s.j.execute("INSERT INTO run(tenant,amenity,first_day,last_day,left_out,created_at) VALUES(?,?,?,?,?,?)",
                          (tenant, amenity, first, last, json.dumps(left_out), s.now)).lastrowid
        for i in planned:
            snap = json.dumps(facts(s.member(tenant, i), terms))
            credit = s.j.execute("INSERT INTO action(run,member,kind,facts) VALUES(?,?,'credit',?)",
                                 (run, i, snap)).lastrowid
            s.j.execute("INSERT INTO action(run,member,kind,parent,facts) VALUES(?,?,'message',?,?)",
                        (run, i, credit, snap))
        s.log(run, "Orchestrator", f"{amenity} closed {days} days. Handed the policy to the policy reader")
        s.log(run, "Policy reader", f"Terms from policy version {policy['version']}, read by {policy['reader']}")
        s.log(run, "Credit planner", f"{len(planned)} credits and {len(planned)} messages planned, "
                                     f"{len(left_out)} left out. Waiting for approval")
    return run


# Reading a run

def _load(s: Store, run) -> list[dict]:
    """Every action with its verdict as of this instant."""
    terms, days = terms_of(s, run["tenant"]), closed_days(run["first_day"], run["last_day"])
    members = {m["id"]: m for m in s.members(run["tenant"])}
    out: dict[int, dict] = {}
    # A credit is always inserted before its message, so one pass in id order is enough.
    for r in s.j.execute("SELECT * FROM action WHERE run=? ORDER BY id", (run["id"],)):
        a = dict(r)
        for k in ("facts", "approval", "sent_call", "lookup"):
            a[k] = json.loads(a[k]) if a[k] else None
        m = members[a["member"]]
        why, parent = "", "none"
        if a["kind"] == "credit":
            call, why = owed(m, run["amenity"], days, terms)
        else:
            p = out[a["parent"]]
            parent = {"done": "done", "closed": "closed", "withdraw": "closed"}.get(p["verdict"], "open")
            source = p["approval"]["call"] if p["verdict"] == "done" else p["current_call"]
            call = source and {**source, "tool": "message.send"}
        if a["closed"]:
            d = Decision("closed", a["closed"])
        else:
            ap = a["approval"]
            if ap:
                ap = Approval(ap["call"], ap["at"], min(ap["valid_hours"], terms["approval_hours"]))
            at = a["attempt_at"] and Attempt(a["attempt_at"], Lookup(**a["lookup"]) if a["lookup"] else None)
            tool = (a["sent_call"] if at else call or {"tool": "message.send"})["tool"]
            d = decide(Action(ap, call, at or None, a["receipt"], parent, why), TOOLS[tool], s.now)
        now_facts = facts(m, terms)
        a |= {"current_call": call, "verdict": d.verdict, "reason": d.reason,
              "needs_person": d.verdict in NEEDS_PERSON, "digest": digest(run["id"], a["id"], call) if call else None,
              "changes": [f"{k}: {v} to {now_facts[k]}" for k, v in a["facts"].items() if now_facts[k] != v],
              "plan": m["plan"]}
        out[a["id"]] = a
    return list(out.values())


def _status(run, actions: list[dict]) -> str:
    verdicts = {a["verdict"] for a in actions}
    if verdicts <= {"done", "closed"}:
        return "finished"
    if run["lease_until"] > wall():
        return "running"
    if not any(a["approval"] for a in actions):
        return "waiting for approval"
    if verdicts & WORKER_CAN_ACT:
        return "interrupted" if any(a["attempt_at"] and not a["receipt"] for a in actions) else "ready to work"
    return "needs a person" if verdicts & NEEDS_PERSON else "waiting"


def _audit(s: Store, run: int, actions: list[dict], should: dict[str, int]) -> dict:
    """Compare what the called systems hold for this run with what each member should have got."""
    got: dict[str, list[int]] = {}
    for c in s.landed():
        if c["run"] == run and c["kind"] == "credit":
            got.setdefault(c["member"], []).append(c["amount_cents"])
    wrong = [{"member": a["member"], "over_cents": sum(got.get(a["member"], [])) - should[a["member"]],
              "payments": got.get(a["member"], []), "should_cents": should[a["member"]]}
             for a in actions if a["kind"] == "credit" and sum(got.get(a["member"], [])) != should[a["member"]]]
    return {"wrong": wrong, "over_cents": sum(w["over_cents"] for w in wrong),
            "paid": sum(1 for v in got.values() if v), "total_cents": sum(map(sum, got.values()))}


def _landed_once(s: Store, run: int) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in s.landed():
        if c["run"] == run and c["kind"] == "credit":
            out.setdefault(c["member"], c["amount_cents"])
    return out


def view(s: Store, run_id: int) -> dict:
    run = _run(s, run_id)
    actions = _load(s, run)
    first = _landed_once(s, run_id)
    should = {a["member"]: a["approval"]["call"]["amount_cents"] if a["verdict"] == "done"
              else first.get(a["member"], 0) for a in actions if a["kind"] == "credit"}
    status = _status(run, actions)
    return {"id": run_id, "tenant": run["tenant"], "amenity": run["amenity"], "first_day": run["first_day"],
            "last_day": run["last_day"], "days": closed_days(run["first_day"], run["last_day"]),
            "created_at": run["created_at"], "left_out": json.loads(run["left_out"]), "status": status,
            "actions": actions, "audit": _audit(s, run_id, actions, should),
            "events": [dict(e) for e in s.j.execute("SELECT * FROM event WHERE run=? ORDER BY id", (run_id,))]}


def plain_retry(s: Store, run_id: int) -> dict:
    """Restart from the last checkpoint the usual way, on a copy: the approved flag is trusted, anything without a
    receipt is sent again under a new key."""
    actions = _load(s, _run(s, run_id))
    if not any(a["approval"] for a in actions):
        raise Conflict("Nothing is approved yet, so there is nothing to retry")
    first = _landed_once(s, run_id)
    should = {a["member"]: first.get(a["member"], (a["current_call"] or {}).get("amount_cents", 0)
                                     if not a["closed"] else 0) for a in actions if a["kind"] == "credit"}
    c = s.copy()
    try:
        sent = 0
        for a in actions:
            if a["approval"] and not a["receipt"] and not a["closed"]:
                c.call(a["approval"]["call"], run_id, f"retry-{uuid.uuid4().hex}")
                sent += 1
        return _audit(c, run_id, actions, should) | {"sent": sent}
    finally:
        c.close()


# What a person decides

def _one(s: Store, run_id: int, action: int) -> dict:
    a = next((a for a in _load(s, _run(s, run_id)) if a["id"] == action), None)
    if not a:
        raise Refused("There is no such action in this run")
    return a


def _not_running(s: Store, run_id: int) -> None:
    if _run(s, run_id)["lease_until"] > wall():
        raise Conflict("A worker holds this run. Try again in a moment")


def approve(s: Store, run_id: int, items: list[tuple[int, str]]) -> None:
    """The approver sends back the digest of the call they read. A call that changed since is refused."""
    with s.tx():
        _not_running(s, run_id)
        run = _run(s, run_id)
        actions = {a["id"]: a for a in _load(s, run)}
        hours = terms_of(s, run["tenant"])["approval_hours"]
        for action, seen in items:
            a = actions.get(action)
            if not a:
                raise Refused("There is no such action in this run")
            if a["digest"] != seen:
                raise Conflict(f"{a['member']} changed while you were reading. Look at the new call first")
            if a["verdict"] != "reapprove":
                raise Conflict(f"{a['member']} is not waiting for an approval")
            covers = [a] + [m for m in actions.values() if m["parent"] == action and not m["closed"]]
            for x in covers:
                ap = {"call": x["current_call"], "at": s.now, "valid_hours": hours, "by": "Club manager"}
                s.j.execute("UPDATE action SET approval=?, approval_no=approval_no+1, facts=?, attempt_at=NULL, "
                            "sent_call=NULL, key=NULL, lookup=NULL WHERE id=?",
                            (json.dumps(ap), json.dumps(facts(s.member(run["tenant"], x["member"]),
                                                              terms_of(s, run["tenant"]))), x["id"]))
            if len(items) == 1:
                s.log(run_id, "Club manager", f"Approved {money(a['current_call']['amount_cents'])} for {a['member']}")
        if len(items) > 1:
            total = sum(actions[i]["current_call"]["amount_cents"] for i, _ in items if actions[i]["kind"] == "credit")
            s.log(run_id, "Club manager", f"Approved {len(items)} calls, {money(total)} in credits. "
                                          "Each credit covers its message")


def reject(s: Store, run_id: int, action: int) -> None:
    with s.tx():
        _not_running(s, run_id)
        a = _one(s, run_id, action)
        if a["verdict"] != "reapprove":
            raise Conflict(f"{a['member']} is not waiting for an approval")
        s.j.execute("UPDATE action SET closed='Rejected by the club manager' WHERE id=?", (action,))
        s.log(run_id, "Club manager", f"Rejected the {a['kind']} for {a['member']}")


def answer(s: Store, run_id: int, action: int, landed: bool) -> None:
    with s.tx():
        _not_running(s, run_id)
        a = _one(s, run_id, action)
        if a["verdict"] != "ask_person":
            raise Conflict(f"The outcome for {a['member']} is not in question")
        if landed:
            # The receipt stands for the call that left, so the approval on record must be that call.
            ap = a["approval"] | {"call": a["sent_call"]}
            s.j.execute("UPDATE action SET receipt='confirmed by a person', approval=? WHERE id=?",
                        (json.dumps(ap), action))
        else:
            s.j.execute("UPDATE action SET attempt_at=NULL, sent_call=NULL WHERE id=?", (action,))
        s.log(run_id, "Club manager", f"Checked {a['sent_call']['tool']} for {a['member']}: "
                                      f"{'it went through' if landed else 'it did not go through'}")


# The worker

def take_lease(s: Store, run_id: int) -> str:
    token = uuid.uuid4().hex
    _run(s, run_id)
    if not s.j.execute("UPDATE run SET lease=?, lease_until=? WHERE id=? AND lease_until<?",
                       (token, wall() + LEASE_SECONDS, run_id, wall())).rowcount:
        raise Conflict("Another worker holds this run")
    return token


def drop_lease(s: Store, run_id: int, token: str) -> None:
    s.j.execute("UPDATE run SET lease=NULL, lease_until=0 WHERE id=? AND lease=?", (run_id, token))


def work(s: Store, run_id: int, kill: tuple[int, int] | None = None, on_kill=None, token: str | None = None) -> None:
    """Go on until only people or time can move the run. `kill` is (batch with calls, calls landed before death)."""
    token = token or take_lease(s, run_id)
    try:
        _work(s, run_id, kill, on_kill, token)
    finally:
        # A real SIGKILL never gets here. The parent process, or the lease running out, frees the run.
        drop_lease(s, run_id, token)


def _work(s: Store, run_id: int, kill, on_kill, token: str) -> None:
    batch_no = 0
    while True:
        # Records are read, verdicts taken and intents written in one transaction, so a record cannot
        # change between the check and the note that the call is about to leave.
        with s.tx():
            run = _run(s, run_id)
            if run["lease"] != token:
                raise Conflict("This worker lost its lease")
            s.j.execute("UPDATE run SET lease_until=? WHERE id=?", (wall() + LEASE_SECONDS, run_id))
            batch: dict[str, dict] = {}
            closed = 0
            for a in _load(s, run):
                if a["verdict"] == "withdraw":
                    s.j.execute("UPDATE action SET closed=? WHERE id=?", (f"Withdrawn: {a['reason']}", a["id"]))
                    s.log(run_id, "Worker", f"Withdrew the {a['kind']} for {a['member']}: {a['reason']}")
                    closed += 1
                elif a["verdict"] in ("send", "resend_same_key", "look_up"):
                    tool = (a["sent_call"] if a["verdict"] != "send" else a["current_call"])["tool"]
                    if tool in batch:  # one call in flight per tool
                        continue
                    if a["verdict"] == "send":
                        a["sent_call"] = a["current_call"]
                        a["key"] = f"run{run_id}-{a['id']}-v{a['approval_no']}"
                        s.j.execute("UPDATE action SET sent_call=?, key=?, attempt_at=?, lookup=NULL WHERE id=?",
                                    (json.dumps(a["sent_call"]), a["key"], s.now, a["id"]))
                    batch[tool] = a
        if not batch:
            if closed:
                continue
            return
        calls = [batch[t] for t in TOOLS if t in batch and batch[t]["verdict"] != "look_up"]
        batch_no += bool(calls)
        dies = kill if kill and calls and kill[0] == batch_no else None
        results = {}
        for n, a in enumerate(calls):
            if dies and n == dies[1]:
                on_kill()
            results[a["id"]] = s.call(a["sent_call"], run_id, a["key"])
        if dies:
            on_kill()
        with s.tx():
            for a in batch.values():
                what = f"{a['sent_call']['tool']} {money(a['sent_call']['amount_cents'])} for {a['member']}"
                if a["verdict"] == "look_up":
                    receipt = s.find(a["sent_call"]["tool"], a["key"])
                    if receipt:
                        s.j.execute("UPDATE action SET receipt=? WHERE id=?", (receipt, a["id"]))
                        s.log(run_id, "Worker", f"Asked about {what}: it had landed. Saved receipt {receipt}")
                    else:
                        s.j.execute("UPDATE action SET lookup=? WHERE id=?",
                                    (json.dumps({"result": "missing", "at": s.now}), a["id"]))
                        s.log(run_id, "Worker", f"Asked about {what}: the tool does not have it")
                    continue
                receipt = results[a["id"]]
                s.j.execute("UPDATE action SET receipt=? WHERE id=?", (receipt, a["id"]))
                verb = "Sent" if a["verdict"] == "send" else "Resent with the same key"
                s.log(run_id, "Worker", f"{verb}: {what}. Receipt {receipt}")
