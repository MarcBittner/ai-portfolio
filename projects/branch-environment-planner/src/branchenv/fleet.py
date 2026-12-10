"""A simulated account: running environments, a clock, scheduled teardown and a leftover sweep."""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field

from .plan import PlanError, Request, plan

MAX_ENVS = 8
MAX_SESSIONS = 200
# Hand-made resources with no owner tag and no end date, the thing scheduled teardown prevents.
LEFTOVERS = (
    {"resource": "rds/qa-copy-from-march", "monthly": 212, "idle_days": 96},
    {"resource": "ecs-service/demo-for-sales-v2", "monthly": 71, "idle_days": 41},
    {"resource": "search-domain/search-debug", "monthly": 88, "idle_days": 63},
    {"resource": "alb/old-staging-lb", "monthly": 18, "idle_days": 180},
)


@dataclass
class Fleet:
    clock: float = 0.0
    envs: dict[str, dict] = field(default_factory=dict)
    leftovers: list[dict] = field(default_factory=lambda: [dict(x) for x in LEFTOVERS])
    log: list[str] = field(default_factory=list)
    notes: int = 0

    def note(self, text: str) -> None:
        self.log.append(f"hour {self.clock:g}: {text}")
        del self.log[:-40]

    def create(self, req: Request) -> dict:
        p = plan(req)
        if not p["allowed"]:
            raise PlanError("blocked: " + " ".join(f["text"] for f in p["findings"]))
        if p["id"] in self.envs:
            raise PlanError("this branch already has an environment")
        if len(self.envs) >= MAX_ENVS:
            raise PlanError("environment limit reached: tear one down first")
        self.envs[p["id"]] = {"id": p["id"], "branch": req.branch, "requester": req.requester, "url": p["url"],
                              "expires": self.clock + req.hours, "hourly": p["cost"]["hourly"], "resources": p["resources"]}
        self.note(f"created {p['id']} for {req.requester} ({len(p['resources'])} tagged resources, ends at hour {self.clock + req.hours:g})")
        return p

    def teardown(self, eid: str, reason: str = "asked") -> None:
        env = self.envs.pop(eid, None)
        if env is None:
            raise PlanError("no such environment")
        self.note(f"tore down {eid} ({reason}): {len(env['resources'])} resources deleted, 0 left with tag env={eid}")

    def advance(self, hours: int) -> None:
        if not 1 <= hours <= 168:
            raise PlanError("advance 1 to 168 hours")
        self.clock += hours
        for eid, env in list(self.envs.items()):
            if env["expires"] <= self.clock:
                self.teardown(eid, "time limit reached")

    def sweep(self) -> None:
        saved = sum(x["monthly"] for x in self.leftovers)
        if self.leftovers:
            self.note(f"removed {len(self.leftovers)} untagged leftovers after snapshot, saving ${saved} a month")
        self.leftovers = []

    def state(self) -> dict:
        return {"clock": self.clock, "envs": [{**e, "hours_left": e["expires"] - self.clock} for e in self.envs.values()],
                "leftovers": self.leftovers, "leftover_monthly": sum(x["monthly"] for x in self.leftovers), "log": self.log[::-1]}


class Store:
    def __init__(self) -> None:
        self._data: OrderedDict[str, Fleet] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, session: str) -> Fleet:
        with self.lock:
            fleet = self._data.pop(session, None) or Fleet()
            self._data[session] = fleet
            while len(self._data) > MAX_SESSIONS:
                self._data.popitem(last=False)
            return fleet
