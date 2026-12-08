"""A run = one world, six MCP servers, one harness, one state dict."""

import itertools
import threading
import time
from collections.abc import Callable

from . import data
from .agents import Ctx, execute, run_graph
from .harness import Harness, Refused
from .servers import build

_ids = itertools.count(1)


class Conflict(Exception):
    pass


class Run:
    def __init__(
        self,
        spec: dict,
        model=None,
        disabled: frozenset[str] = frozenset(),
        mutate: Callable[[dict], None] | None = None,
    ):
        self.id = f"R-{next(_ids)}"
        self.world = data.world()
        if mutate:
            mutate(self.world)
        self.servers = build(self.world, idem="idempotency" not in disabled)
        self.h = Harness(self.servers, disabled)
        self.ctx = Ctx(self.h, model, self.id)
        self.s = {"source": spec["source"], "ref": spec["ref"], "status": "running"}
        self.lock = threading.Lock()
        self.created = time.time()
        self.result: dict = {}

    def go(self) -> None:
        try:
            run_graph(self.s, self.ctx)
        except Refused as e:
            self.s.update(status="failed", blocked=f"{e.status}: {e.reason}")
        except Exception as e:
            self.s.update(status="failed", blocked=f"internal error: {type(e).__name__}")
            raise

    def approve(self, role: str = "rep") -> dict:
        with self.lock:
            if self.s["status"] != "awaiting_approval":
                raise Conflict(f"run is {self.s['status']}")
            self.h.log("approval", role=role, summary=f"approved by a {role}")
            try:
                self.result = execute(self.s, self.ctx, role)
            except Refused as e:
                self.h.log("approval", role=role, summary=f"refused: {e.reason}")
                raise
            self.s["status"] = "completed"
            return self.result

    def reject(self) -> None:
        with self.lock:
            if self.s["status"] != "awaiting_approval":
                raise Conflict(f"run is {self.s['status']}")
            self.h.log("approval", role="rep", summary="rejected: nothing was written")
            self.s["status"] = "rejected"

    def writes(self) -> int:
        w = self.world
        return len(w["orders"]) + len(w["sent"]) + len(w["bookings"]) + len(w["notes"])

    def view(self) -> dict:
        s = self.s
        keys = (
            "status",
            "kind",
            "blocked",
            "customer",
            "lines",
            "withheld",
            "fulfil",
            "short",
            "total",
            "hold",
            "needs_manager",
            "draft",
            "proposal",
            "clarify",
            "account",
            "msg",
        )
        return {
            "id": self.id,
            **{k: s[k] for k in keys if k in s},
            "result": self.result,
            "events": self.h.events,
            "world": {"orders": self.world["orders"], "sent": len(self.world["sent"])},
        }
