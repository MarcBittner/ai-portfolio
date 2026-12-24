"""Published plans, one per visitor link, in memory. A restart returns every link to the sample."""

import secrets
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

from . import sample
from .rules import find_breaks

HISTORY = 30


class Stale(Exception):
    def __init__(self, plan: "Plan", same_run: bool):
        self.plan, self.same_run = plan, same_run


class Refused(Exception):
    def __init__(self, breaks: list[dict]):
        self.breaks = breaks


class NothingToMove(Exception):
    pass


@dataclass
class Plan:
    epoch: str = field(default_factory=lambda: secrets.token_hex(4))
    revision: int = 1
    values: list[int] = field(default_factory=lambda: list(sample.load().values))
    committed: list[int] = field(default_factory=lambda: list(sample.load().committed))
    history: list[dict] = field(
        default_factory=lambda: [{"revision": 1, "analyst": "Budget office", "note": "Sample plan", "cells": 0}]
    )

    def held(self) -> list[int]:
        return [o + c for o, c in zip(sample.load().obligated, self.committed, strict=True)]

    def record(self, analyst: str, note: str, cells: int, draft: str = "") -> None:
        self.revision += 1
        entry = {"revision": self.revision, "analyst": analyst, "note": note, "cells": cells, "draft": draft}
        self.history = [*self.history, entry][-HISTORY:]


class Store:
    def __init__(self, limit: int = 300):
        self._plans: OrderedDict[str, Plan] = OrderedDict()
        self._limit = limit
        self.lock = threading.RLock()

    def __len__(self) -> int:
        return len(self._plans)

    def get(self, workspace: str) -> Plan:
        with self.lock:
            if workspace not in self._plans:
                self._plans[workspace] = Plan()
            plan = self._plans[workspace]
            self._plans.move_to_end(workspace)
            while len(self._plans) > self._limit:
                self._plans.popitem(last=False)
            return plan

    def reset(self, workspace: str) -> Plan:
        with self.lock:
            self._plans.pop(workspace, None)
            return self.get(workspace)

    def publish(
        self,
        workspace: str,
        epoch: str,
        revision: int,
        analyst: str,
        note: str,
        draft: str,
        cells: list[tuple[int, int, int]],
    ) -> Plan:
        with self.lock:
            plan = self.get(workspace)
            if any(entry.get("draft") == draft for entry in plan.history):
                return plan  # sent again because the first answer was lost
            if (epoch, revision) != (plan.epoch, plan.revision):
                raise Stale(plan, epoch == plan.epoch)
            data = sample.load()
            proposed = list(plan.values)
            for line, month, amount in cells:
                proposed[line * 12 + month] = amount
            offices = [line[0] for line in data.lines]
            breaks = find_breaks(offices, sample.CLOSED, data.allotments, plan.held(), plan.values, proposed)
            if breaks:
                raise Refused(breaks)
            plan.values = proposed
            plan.record(analyst, note, len(cells), draft)
            return plan

    def second_analyst(self, workspace: str) -> Plan:
        """A contract is awarded early: planned money moves from June to March and is committed there."""
        with self.lock:
            plan = self.get(workspace)
            shift = sample.SHIFT
            start = sample.load().lines.index(shift["line"]) * 12
            source, target = start + shift["from"], start + shift["to"]
            if any(entry["analyst"] == "Contracts analyst" for entry in plan.history):
                raise NothingToMove
            amount = min(shift["amount"], plan.values[source] - plan.held()[source])
            if amount <= 0:
                raise NothingToMove
            plan.values[source] -= amount
            plan.values[target] += amount
            plan.committed[target] = plan.values[target] - sample.load().obligated[target]
            plan.record(
                "Contracts analyst",
                f"Regional Response, contract services: ${amount:,} moved from June to March, award signed early",
                2,
            )
            return plan
