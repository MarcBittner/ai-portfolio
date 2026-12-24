"""One visitor's copy of the sample: the export, the sandbox, the gate and what the agent did. Memory only."""
import json
import secrets
import threading
from collections import OrderedDict
from importlib.resources import files

from .gate import Gate, find, open_call, written
from .instance import Instance, InstanceError
from .mcp_server import Backend
from .predict import Prediction, compare, predict
from .report import check
from .rules import load
from .sandbox import AGENT, PERSON, Sandbox
from .tools import read_tools

ROLES = ["itil"]
MAX_WORLDS = 40
_SAMPLE = files("preflight") / "sample"
PARENT = "INC0010023"


def sample(name: str) -> bytes:
    return (_SAMPLE / name).read_bytes()


RECORDS = json.loads(sample("records.json"))
TASKS = json.loads(sample("tasks.json"))


class World:
    def __init__(self):
        self.id = secrets.token_urlsafe(12)
        self.key = secrets.token_urlsafe(12)  # for MCP clients; it opens no approval
        self.scripts: dict[str, str] = {}
        self.run = None
        self.busy = threading.Lock()
        self.rebuild()

    def rebuild(self) -> dict:
        self.report = check(sample("update-set.xml"), sample("tools.json"), ROLES, self.scripts)
        self.book = load(sample("update-set.xml"), self.scripts)
        self.open_tools = {t.name: t for t in read_tools(sample("tools.json"), self.book)}
        self.fresh()
        return self.report

    def fresh(self) -> None:
        self.box = Sandbox(self.book, RECORDS, ROLES)
        self.instance = Instance("http://sandbox", self.box.transport())
        repaired, config = self.report["files"]["tools"], self.report["files"]["gate"]["tools"]
        tools = read_tools(json.dumps(repaired).encode(), self.book, config)
        self.gate = Gate(self.book, tools, config, self.instance, AGENT, self.box.lock)
        self.calls: list[dict] = []

    # --- what the agent reaches through MCP
    def backend(self, gated: bool) -> Backend:
        def tools() -> list[dict]:
            return [t.raw for t in (self.gate.connected() if gated else self.open_tools.values())]
        return tools, lambda name, args: self.call(name, args, gated)

    def call(self, name: str, args: dict, gated: bool) -> dict:
        with self.box.lock:
            before = self.box.runs
            if gated:
                result, plan = self.gate.call(name, args), self.gate.last
            else:
                tool = self.open_tools.get(name)
                if not tool:
                    return {"ok": False, "error": "unknown_tool", "message": f"There is no tool '{name[:60]}'"}
                plan = self._plan(tool, args)
                result = open_call(self.instance, tool, args)
            entry = {"tool": name, "arguments": args, "gated": gated, "result": result, "comparison": None}
            if plan and self.box.runs > before:
                entry["comparison"] = compare(plan, self.box.last["effects"]) | {
                    "ms": round(plan.ms, 1), "reads": plan.reads,
                    "unread": [vars(u) for u in plan.unread],
                    "errors": self.box.last["errors"],
                    "changed": [self._changed(e) for e in self.box.last["effects"] if e["kind"] in
                                ("update", "insert", "delete")]}
            self.calls = [*self.calls[-49:], entry]
            return result

    def _plan(self, tool, args: dict) -> Prediction | None:
        if tool.operation == "read":
            return None
        try:
            record = find(self.instance, tool, args) if tool.operation == "update" else None
            if record and "error" in record:
                return None
            return predict(self.book, self.instance, tool.table, tool.operation, record, written(tool, args), AGENT)
        except InstanceError:
            return None

    def _changed(self, effect: dict) -> dict:
        row = next((r for r in self.box.rows(effect["table"]) if r["sys_id"] == effect["sys_id"]), {})
        return {"kind": effect["kind"], "table": effect["table"], "rule": effect["rule"],
                "label": row.get("number") or row.get("name") or effect["sys_id"],
                "title": row.get("short_description", "")}

    # --- what a person does
    def link_ticket(self) -> str | None:
        with self.box.lock:
            rows = self.box.rows("incident")
            parent = next(r["sys_id"] for r in rows if r["number"] == PARENT)
            spare = next((r for r in rows if r["number"].startswith("INC00102") and not r["parent_incident"]), None)
            if not spare:
                return None
            self.box.handle("PATCH", f"/api/now/table/incident/{spare['sys_id']}", {}, {"parent_incident": parent},
                            PERSON)
            return spare["number"]

    def state(self) -> dict:
        with self.box.lock:
            names = {u["sys_id"]: u["name"] for u in self.box.rows("sys_user")}
            children = [r for r in self.box.rows("incident") if r["parent_incident"]]
            return {
                "sandbox": self.id, "mcp": f"/mcp?sandbox={self.key}", "now": self.box.now,
                "run": self.run.public() if self.run else None,
                "comparison": next((c["comparison"] for c in reversed(self.calls) if c["comparison"]), None),
                "calls": len(self.calls), "outbox": [
                    m | {"people": [names.get(p, p) for p in m["people"].split(",") if p]} for m in self.box.outbox()],
                "approvals": [a.public() for a in self.gate.approvals.values()],
                "children": {"open": sum(r["active"] == "true" for r in children), "all": len(children)},
            }


class Worlds:
    def __init__(self):
        self.lock = threading.Lock()
        self.by_id: OrderedDict[str, World] = OrderedDict()

    def new(self) -> World:
        world = World()
        with self.lock:
            self.by_id[world.id] = world
            while len(self.by_id) > MAX_WORLDS:
                self.by_id.popitem(last=False)
        return world

    def get(self, world_id: str) -> World | None:
        with self.lock:
            if world_id in self.by_id:
                self.by_id.move_to_end(world_id)
            return self.by_id.get(world_id)

    def by_key(self, key: str) -> World | None:
        with self.lock:
            return next((w for w in self.by_id.values() if secrets.compare_digest(w.key, key)), None)
