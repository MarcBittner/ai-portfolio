"""Stands between the agent and the instance: checks a call, predicts it, asks a person when needed, then writes.

A person approves one exact call with the record version, the list of records and the people it was shown for. When any
of these has changed at the moment of the write, the approval is void. There is no way to approve through a tool call.
"""
import secrets
import threading
import time
from dataclasses import dataclass, field

from .conditions import NO, atoms, evaluate, parse, text
from .instance import Instance, InstanceError
from .predict import Prediction, predict
from .rules import RuleBook
from .tools import Tool, as_text
from .walk import TooMany, Walk

LIFETIME = 15 * 60
KEEP = 200


@dataclass
class Approval:
    id: str
    tool: str
    arguments: dict
    snapshot: dict
    summary: str
    status: str = "waiting"  # waiting, approved, used, void, declined
    created: float = field(default_factory=time.time)
    note: str = ""

    def public(self) -> dict:
        return {"id": self.id, "tool": self.tool, "arguments": self.arguments, "summary": self.summary,
                "status": self.status, "note": self.note, "records": self.snapshot["records"],
                "people": len(self.snapshot["people"])}


class ApprovalError(Exception):
    pass


class Gate:
    def __init__(self, book: RuleBook, tools: list[Tool], config: dict, instance: Instance, user: str | None,
                 lock=None):
        self.book, self.config, self.instance, self.user = book, config, instance, user
        self.tools = {t.name: t for t in tools}
        self.approvals: dict[str, Approval] = {}
        self.lock = lock or threading.RLock()  # held from the check to the write
        self.last: Prediction | None = None

    def connected(self) -> list[Tool]:
        return [t for t in self.tools.values() if self.config.get(t.name, {}).get("connect")]

    # --- people, never the agent
    def decide(self, approval_id: str, approve: bool) -> Approval:
        with self.lock:
            a = self.approvals.get(approval_id)
            if not a:
                raise ApprovalError("No such approval")
            if a.status != "waiting":
                raise ApprovalError(f"This request is already {a.status}")
            if approve and time.time() - a.created > LIFETIME:
                a.status, a.note = "void", "The request is older than 15 minutes"
                raise ApprovalError(a.note)
            a.status = "approved" if approve else "declined"
            return a

    # --- calls
    def call(self, name: str, arguments: dict | None) -> dict:
        with self.lock:
            self.last = None
            try:
                return self._call(name, dict(arguments or {}))
            except InstanceError as e:
                return refuse("instance_refused", e.message, detail=e.detail, status=e.status,
                              next="Do not repeat the same call. Fix what the rule asks for, or hand over to a person.")

    def _call(self, name: str, args: dict) -> dict:
        tool, limits = self.tools.get(name), self.config.get(name)
        if not tool or not limits:
            return refuse("unknown_tool", f"There is no tool '{name[:60]}'")
        if not limits["connect"]:
            return refuse("tool_not_connected", f"'{name}' is not connected: {limits.get('why', '')}",
                          next="Hand this over to a person.")
        if tool.operation == "read":
            return read(self.instance, tool, args)
        later = {r["property"] for r in limits["required"]}
        wrong = check_inputs(tool, args, limits["allowed_values"], [p for p in tool.required if p not in later])
        if wrong:
            return refuse("input_not_allowed", "Some inputs are not allowed", fields=wrong)
        record = None
        if tool.operation == "update":
            record = find(self.instance, tool, args)
            if "error" in record:
                return record
        values = written(tool, args)
        broken = self._form_rules(tool, limits, record, values)
        if broken:
            return broken
        plan = self.last = predict(self.book, self.instance, tool.table, tool.operation, record, values, self.user)
        if plan.stops:
            stop = plan.stops[0]
            where = f". It holds when {stop.where}" if stop.where else ""
            return refuse("instance_would_refuse", stop.message + where,
                          rule=stop.rule, fields=[{"field": f, "input": tool.property_for(f), "rule": stop.rule,
                                                   "label": self.book.label(tool.table, f),
                                                   "allowed": "a value"} for f in stop.empty],
                          next="The write was not sent. Hand over to a person unless an input fills the field.")
        blind = [u for u in plan.unread if u.blocking]
        if blind:
            return refuse("could_not_predict", f"What this write sets off could not be read: {blind[0].what}, "
                                               f"{blind[0].why}", next="Hand this over to a person.")
        if record and not plan.changes:
            return {"ok": True, "unchanged": True, "record": brief(record)}
        touched = 1 + len(plan.records)
        if touched > limits["max_records"]:
            return refuse("too_many_records", f"This call would touch {touched} records. The limit is "
                                              f"{limits['max_records']}", next="Hand this over to a person.")
        stopped = self._approval(tool, args, limits, record, plan)
        if stopped:
            return stopped
        saved = write(self.instance, tool, record, values)
        return {"ok": True, "record": saved, "predicted": counts(plan)}

    def _form_rules(self, tool: Tool, limits: dict, record: dict | None, values: dict) -> dict | None:
        walk = Walk(self.book, self.instance, self.user)
        prev = walk.row(tool.table, record) if record else None
        cur = (prev or walk.row(tool.table, {})).write(values)
        for kind, code in (("locked", "field_locked"), ("required", "missing_fields")):
            fields = {}
            for rule in limits[kind]:
                condition = parse(rule["when"])
                if evaluate(condition, cur, prev, self.user, record is None) == NO:
                    continue
                if kind == "required" and (cur.one(rule["field"]) or "").strip():
                    continue
                if kind == "locked" and (rule["field"] not in values or
                                         prev is not None and prev.one(rule["field"]) == values[rule["field"]]):
                    continue
                about = {rule["field"], *(a[1] for a in atoms(condition) if a[0] == "atom")}
                if kind == "required" and record and not about & set(values):
                    continue
                allowed = limits["allowed_values"].get(rule["property"])
                fields[rule["field"]] = {
                    "field": rule["field"], "input": rule["property"], "rule": rule["rule"],
                    "label": self.book.label(tool.table, rule["field"]), "because": text(condition),
                    "allowed": "leave it as it is" if kind == "locked" else allowed or "any text that is not empty"}
            if fields:
                names = ", ".join(f["label"] for f in fields.values())
                return refuse(code, f"{names}: people must fill this on the form" if kind == "required" else
                              f"{names}: people cannot change this on the form", fields=list(fields.values()),
                              next="Call the tool again with these inputs." if kind == "required" else
                              "Leave the field out, or hand over to a person.")
        return None

    def _approval(self, tool: Tool, args: dict, limits: dict, record: dict | None, plan: Prediction) -> dict | None:
        many = len(plan.records) > limits["approve_records_over"]
        crowd = plan.unknown_people or len(plan.people) > limits["approve_people_over"]
        outside = limits["approve_calls_to_other_systems"] and any(e.kind == "rest" for e in plan.effects)
        if not many and not crowd and not outside:
            return None
        now = snapshot(record, plan)
        same_call = [a for a in self.approvals.values() if a.tool == tool.name and a.arguments == args
                     and a.status in ("waiting", "approved")]
        code, message = "approval_required", ""
        for a in same_call:
            if a.status == "approved":
                if time.time() - a.created > LIFETIME:
                    a.status, a.note = "void", "The approval is older than 15 minutes"
                elif a.snapshot == now:
                    a.status = "used"
                    return None  # used up before the write: a write that fails needs a new approval
                else:
                    a.status = "void"
                    a.note = difference(a.snapshot, now)
                code, message = "approval_stale", a.note
            elif a.snapshot != now:
                a.status, a.note = "void", difference(a.snapshot, now)
        waiting = next((a for a in self.approvals.values() if a.tool == tool.name and a.arguments == args
                        and a.status == "waiting"), None)
        if not waiting:
            waiting = Approval(secrets.token_hex(4), tool.name, args, now, consequence(plan))
            self.approvals[waiting.id] = waiting
            while len(self.approvals) > KEEP:
                self.approvals.pop(next(iter(self.approvals)))
        return refuse(code, f"{message}. {waiting.summary}" if message else waiting.summary, approval=waiting.id,
                      predicted=counts(plan), next="A person has to approve this outside this connection. After that, "
                                                   "send the same call again.")


# --- shared by the gate and the open connection
def refuse(code: str, message: str, **more) -> dict:
    return {"ok": False, "error": code, "message": message} | more


def written(tool: Tool, args: dict) -> dict:
    return {tool.fields[p]: as_text(v) for p, v in args.items() if p in tool.fields} | tool.fixed


def check_inputs(tool: Tool, args: dict, allowed: dict, required: list[str]) -> list[dict]:
    wrong = [{"input": p, "allowed": "a value: this input is required"} for p in required if args.get(p) in (None, "")]
    for name, value in args.items():
        spec = tool.properties.get(name)
        if spec is None:
            wrong.append({"input": name[:60], "allowed": "this tool has no such input"})
        elif value is not None and not isinstance(value, (str, int, float, bool)):
            wrong.append({"input": name, "allowed": "one plain value"})
        elif (choices := allowed.get(name) or spec.get("enum")) and as_text(value) not in map(as_text, choices) \
                and as_text(value) != "":
            wrong.append({"input": name, "allowed": choices, "field": tool.fields.get(name, name)})
        elif len(as_text(value)) > 4000:
            wrong.append({"input": name, "allowed": "at most 4000 characters"})
    return wrong


def find(instance: Instance, tool: Tool, args: dict) -> dict:
    value = as_text(args.get(tool.lookup))
    if not tool.lookup or not value or "^" in value or value.startswith("javascript:"):
        return refuse("input_not_allowed", "The call must name one record",
                      fields=[{"input": tool.lookup or "number", "allowed": "the identifier of one record"}])
    try:
        rows = instance.query(tool.table, f"{tool.lookup}={value}", 1)
    except TooMany:
        return refuse("not_unique", f"More than one record has {tool.lookup} '{value[:60]}'")
    return rows[0] if rows else refuse("not_found", f"No record with {tool.lookup} '{value[:60]}'")


def read(instance: Instance, tool: Tool, args: dict) -> dict:
    row = find(instance, tool, args)
    return row if "error" in row else {"ok": True, "record": row}


def write(instance: Instance, tool: Tool, record: dict | None, values: dict) -> dict:
    saved = instance.update(tool.table, record["sys_id"], values) if record else instance.insert(tool.table, values)
    return brief(saved)


def brief(record: dict) -> dict:
    return {k: v for k, v in record.items() if k in ("sys_id", "number", "name", "state", "approval") and v}


def open_call(instance: Instance, tool: Tool, args: dict) -> dict:
    """The tool as it was before the gate: whatever the agent sends goes to the instance."""
    try:
        if tool.operation == "read":
            return read(instance, tool, args)
        record = None
        if tool.operation == "update":
            record = find(instance, tool, args)
            if "error" in record:
                return record
        return {"ok": True, "record": write(instance, tool, record, written(tool, args))}
    except InstanceError as e:
        return refuse("instance_refused", e.message, detail=e.detail, status=e.status)


def snapshot(record: dict | None, plan: Prediction) -> dict:
    version = f"{record.get('sys_mod_count', '')}/{record.get('sys_updated_on', '')}" if record else "new"
    return {"version": version, "people": plan.people, "unknown_people": plan.unknown_people,
            "calls": sorted(e.name for e in plan.effects if e.kind == "rest"),
            "records": sorted([e.kind, e.table, e.sys_id or "", e.label] for e in plan.records)}


def counts(plan: Prediction) -> dict:
    return {"other_records": len(plan.records), "people": None if plan.unknown_people else len(plan.people),
            "calls_to_other_systems": sum(e.kind == "rest" for e in plan.effects)}


def _noun(table: str, n: int) -> str:
    word = "ticket" if table in ("incident", "task", "problem", "sc_task") else "record"
    return f"{n} {word}" + ("" if n == 1 else "s")


def consequence(plan: Prediction) -> str:
    verbs = {"update": "changes", "insert": "creates", "delete": "deletes"}
    parts = []
    for kind, verb in verbs.items():
        these = [e for e in plan.records if e.kind == kind]
        if these:
            closes = kind == "update" and all(e.sets.get("active") == "false" for e in these)
            unsure = "up to " if any(not e.certain for e in these) else ""
            parts.append(f"{'closes' if closes else verb} {unsure}{_noun(these[0].table, len(these))}")
    if plan.unknown_people:
        parts.append("writes to people who cannot be counted")
    elif plan.people:
        parts.append(f"writes to {len(plan.people)} {'person' if len(plan.people) == 1 else 'people'}")
    calls = sorted({e.name for e in plan.effects if e.kind == "rest"})
    parts += [f"calls another system ({', '.join(calls)})"] if calls else []
    return "This " + (", ".join(parts[:-1]) + " and " if len(parts) > 1 else "") + parts[-1]


def difference(old: dict, new: dict) -> str:
    if len(old["records"]) != len(new["records"]):
        table = (new["records"] or old["records"])[0][1]
        return f"approved for {_noun(table, len(old['records']))}, now {len(new['records'])}"
    if old["records"] != new["records"]:
        return "the list of records has changed since the approval"
    if old["people"] != new["people"] or old["unknown_people"] != new["unknown_people"]:
        same = len(old["people"]) == len(new["people"])
        return "other people would get a message than at the approval" if same else \
            f"approved for {len(old['people'])} people, now {len(new['people'])}"
    if old["calls"] != new["calls"]:
        return "the calls to other systems have changed since the approval"
    return "the record has changed since the approval"
