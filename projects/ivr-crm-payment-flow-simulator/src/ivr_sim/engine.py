"""Interpret a call flow for one scripted caller against the mock platform, with a naive or hardened API client."""
from __future__ import annotations

import re
import sqlite3
from typing import Any

from .data import CALLERS, CONTRACT, SCENARIO_CALLER, SCENARIOS
from .flow import MAX_NODES
from .platform import Platform, Response

POLICIES = {
    "naive": "Calls each API once. Blindly retries a timed-out call once, with no idempotency key. Reads missing fields as zero.",
    "hardened": "Refreshes an expired token once, honours Retry-After, retries timeouts only with an idempotency key, "
                "validates response fields, normalises account ids.",
}
TIMEOUT_MS = 4000
MAX_STEPS = 60


class Call:
    def __init__(self, flow: dict[str, Any], scenario: str, policy: str, local_time: str = "14:05"):
        self.flow, self.scenario, self.policy = flow, scenario, policy
        self.hardened = policy == "hardened"
        self.caller = CALLERS[SCENARIO_CALLER[scenario]]
        self.local_time = local_time
        self.p = Platform(scenario)
        self.token = self.p.initial_token()
        self.t = 0
        self.vars: dict[str, Any] = {"ani": self.caller["ani"]}
        self.events: list[dict[str, Any]] = []
        self.heard: list[str] = []
        self.keys = ["2", "1"]
        self.outcome = "flow_error"
        self.transfer_ctx: dict[str, Any] | None = None
        self.callbacks: list[str] = []

    def _log(self, kind: str, node: str, **kw: Any) -> dict[str, Any]:
        ev = {"seq": len(self.events) + 1, "t_ms": self.t, "kind": kind, "node": node, **kw}
        self.events.append(ev)
        return ev

    def _key(self) -> str:
        return self.keys.pop(0) if self.keys else ""

    def _say(self, node: str, text: str) -> None:
        def fill(m: re.Match[str]) -> str:
            v = self.vars.get(m.group(1), "")
            return f"{v:.2f}" if isinstance(v, float) else str(v)

        text = re.sub(r"\{(\w+)\}", fill, text)
        self.heard.append(text)
        self._log("play", node, prompt=text)

    def _send(self, node: str, op: str, args: dict[str, Any], idem: str | None, attempt: int, note: str = "") -> Response:
        r = self.p.handle(op, args, self.token, idem, self.t)
        timed_out = r.latency_ms > TIMEOUT_MS
        status = 0 if timed_out else r.status
        latency = TIMEOUT_MS if timed_out else r.latency_ms
        self.t += latency
        self._log("api", node, op=op, attempt=attempt, status=status, latency_ms=latency, request=args,
                  idempotency_key=idem, response={} if timed_out else r.body, note=note)
        return Response(status, {} if timed_out else r.body, latency, r.retry_after)

    def _refresh(self, node: str) -> None:
        r = self.p.token()
        self.t += r.latency_ms
        self._log("api", node, op="oauth.token", attempt=1, status=r.status, latency_ms=r.latency_ms,
                  request={"grant_type": "client_credentials"}, response={"expires_in": r.body["expires_in"]}, note="token fetched")
        self.token = r.body["access_token"]

    def api(self, node: str, spec: dict[str, Any]) -> bool:
        op = spec["op"]
        args, idem, note = self._args(op)
        if self.token is None:
            self._refresh(node)
        if op == "payments.charge" and self.hardened and spec.get("idempotency"):
            idem = f"call-{self.caller['account']}-pay-1"
        refreshed, retries, attempt = False, 0, 0
        while True:
            attempt += 1
            r = self._send(node, op, args, idem, attempt, note)
            note = ""
            if r.status == 401 and self.hardened and not refreshed:
                refreshed = True
                self._refresh(node)
                continue
            if r.status == 429 and self.hardened and retries < 2 and (r.retry_after or 0) <= 5:
                retries += 1
                self.t += (r.retry_after or 1) * 1000
                continue
            if r.status == 0:
                if self.hardened and (idem or op.endswith(("lookup", "balance"))) and retries < 2:
                    retries += 1
                    continue
                if not self.hardened and attempt == 1:
                    continue
            break
        if not 200 <= r.status < 300:
            return False
        return self._store(node, op, r)

    def _args(self, op: str) -> tuple[dict[str, Any], str | None, str]:
        acct = str(self.vars.get("account", ""))
        if op == "crm.lookup":
            return {"account": acct}, None, ""
        if op == "billing.balance":
            if self.hardened and acct.startswith("0"):
                norm = acct.lstrip("0")
                return {"account": norm}, None, f"id normalised {acct}->{norm}"
            return {"account": acct}, None, ""
        if op == "payments.charge":
            return {"account": self.vars.get("billing_account", acct), "amount": self.vars.get("balance", 0.0)}, None, ""
        if op == "crm.note":
            return {"account": acct, "text": f"Card payment of {self.vars.get('balance')} taken by IVR"}, None, ""
        return {"account": acct, "phone": self.vars.get("cb_phone", "")}, None, ""

    def _store(self, node: str, op: str, r: Response) -> bool:
        missing = [f for f in CONTRACT.get(op, []) if f not in r.body]
        if missing and self.hardened:
            self.events[-1]["note"] = f"schema check failed: missing {', '.join(missing)}"
            return False
        if op == "crm.lookup":
            self.vars.update(name=r.body["name"], crm_id=r.body["account"])
        elif op == "billing.balance":
            self.vars["balance"] = float(r.body.get("balance_due", 0.0))
            self.vars["billing_account"] = r.body.get("account", self.vars.get("account"))
        return True

    def run(self) -> dict[str, Any]:
        nodes, cur = self.flow["nodes"], self.flow["start"]
        for _ in range(MAX_STEPS):
            node = nodes.get(cur)
            if node is None:
                self._log("error", cur, message="flow points to a missing node")
                break
            typ = node["type"]
            if typ == "play":
                self._say(cur, node.get("prompt", ""))
                cur = node.get("next", "end")
            elif typ == "collect":
                self._say(cur, node.get("prompt", ""))
                val = {"account": self.caller["account"], "cb_phone": "5125550100"}.get(node["var"], "")
                self._log("input", cur, var=node["var"], value=val)
                if len(val) != node.get("digits", len(val)) or not val:
                    cur = node.get("on_empty", "end")
                    continue
                self.vars[node["var"]] = val
                if node["var"] == "cb_phone":
                    self.callbacks.append(val)
                cur = node.get("next", "end")
            elif typ == "menu":
                self._say(cur, node.get("prompt", ""))
                k = self._key()
                self._log("input", cur, var="menu", value=k)
                cur = (node.get("branches") or {}).get(k) or node.get("invalid", "end")
            elif typ == "condition":
                if node.get("test") == "open_hours":
                    res = "open" if "08:00" <= self.local_time < "18:00" else "closed"
                else:
                    res = "yes" if float(self.vars.get("balance", 0)) > 0 else "no"
                self._log("branch", cur, test=node.get("test"), result=res)
                cur = (node.get("branches") or {}).get(res, "end")
            elif typ == "api":
                ok = self.api(cur, node)
                nxt = node.get("next", "end") if ok else node.get("on_error", "end")
                if not ok:
                    self._log("branch", cur, test="api_failed", result=nxt)
                cur = nxt
            elif typ == "transfer":
                self.transfer_ctx = {k: self.vars.get(k) for k in node.get("context", [])}
                self._log("transfer", cur, queue=node.get("queue"), context=self.transfer_ctx)
                self.outcome = "agent_transfer"
                break
            else:
                self.outcome = self._final()
                self._log("end", cur, outcome=self.outcome)
                break
        return self.summary()

    def _final(self) -> str:
        if self.p.charges:
            return "paid"
        if self.callbacks and self.p.callbacks:
            return "callback_booked"
        if "balance" in self.vars and any("balance is" in h for h in self.heard):
            return "balance_read"
        return "ended"

    def verdict(self) -> dict[str, Any]:
        truth = self.caller["truth_balance"]
        problems = []
        n = len(self.p.charges)
        if n > 1:
            amounts = ", ".join("$" + format(c["amount"], ".2f") for c in self.p.charges)
            problems.append(f"card charged {n} times ({amounts}) for one payment")
        if any("no balance due" in h for h in self.heard) or (self.vars.get("balance") is not None and abs(self.vars["balance"] - truth) > 0.005):
            problems.append(f"caller was told the wrong balance; the true balance is ${truth:.2f}")
        if n == 1 and self.outcome != "paid":
            problems.append("card was charged but the caller did not hear a confirmation")
        if problems:
            return {"ok": False, "label": "wrong", "problems": problems}
        if self.outcome == "agent_transfer":
            return {"ok": True, "label": "failed safe", "problems": [],
                    "detail": "the call was not completed, but the caller reached an agent with the account on screen"}
        return {"ok": True, "label": "correct", "problems": []}

    def summary(self) -> dict[str, Any]:
        return {"scenario": self.scenario, "policy": self.policy, "outcome": self.outcome, "heard": self.heard,
                "duration_ms": self.t, "events": self.events, "charges": self.p.charges,
                "verdict": self.verdict(), "transfer_context": self.transfer_ctx,
                "caller": {"ani": self.caller["ani"], "truth_balance": self.caller["truth_balance"]}}


def run_call(flow: dict[str, Any], scenario: str, policy: str, local_time: str = "14:05") -> dict[str, Any]:
    if scenario not in SCENARIOS or policy not in POLICIES:
        raise KeyError(scenario if scenario not in SCENARIOS else policy)
    if len(flow["nodes"]) > MAX_NODES:
        raise ValueError("flow too large")
    return Call(flow, scenario, policy, local_time).run()


def to_sqlite(res: dict[str, Any]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript("""
CREATE TABLE api_calls(seq INT, t_ms INT, node TEXT, op TEXT, attempt INT, status INT, latency_ms INT, idempotency_key TEXT, note TEXT);
CREATE TABLE charges(id TEXT, account TEXT, amount REAL, idempotency_key TEXT, at_ms INT);
CREATE TABLE prompts(seq INT, t_ms INT, node TEXT, text TEXT);""")
    for e in res["events"]:
        if e["kind"] == "api":
            db.execute("INSERT INTO api_calls VALUES(?,?,?,?,?,?,?,?,?)", (e["seq"], e["t_ms"], e["node"], e["op"], e["attempt"],
                       e["status"], e.get("latency_ms"), e.get("idempotency_key"), e.get("note")))
        elif e["kind"] == "play":
            db.execute("INSERT INTO prompts VALUES(?,?,?,?)", (e["seq"], e["t_ms"], e["node"], e["prompt"]))
    for c in res["charges"]:
        db.execute("INSERT INTO charges VALUES(?,?,?,?,?)", (c["id"], c["account"], c["amount"], c["idempotency_key"], c["at_ms"]))
    return db


def query(res: dict[str, Any], sql: str) -> dict[str, Any]:
    sql = sql.strip().rstrip(";")
    if not sql.lower().startswith("select") or ";" in sql:
        raise ValueError("one SELECT statement only")
    db = to_sqlite(res)
    db.execute("PRAGMA query_only=ON")
    budget = [20000]

    def stop() -> int:
        budget[0] -= 1
        return int(budget[0] < 0)

    db.set_progress_handler(stop, 1000)
    try:
        cur = db.execute(sql)
        rows = cur.fetchmany(50)
    except sqlite3.OperationalError as e:
        raise ValueError(str(e)) from e
    return {"columns": [c[0] for c in cur.description], "rows": rows, "truncated": len(rows) == 50}

