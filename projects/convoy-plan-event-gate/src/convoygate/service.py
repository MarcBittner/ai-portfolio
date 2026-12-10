"""Proposal lifecycle: gate, hold for review, re-check against the current picture, publish once."""
from __future__ import annotations

import asyncio
import uuid
from collections import OrderedDict

from .gate import Plan, evaluate_proposal
from .world import new_world


class Session:
    def __init__(self, sid: str) -> None:
        self.id = sid
        self.world = new_world()
        self.plans: OrderedDict[str, dict] = OrderedDict()
        self.lock = asyncio.Lock()


class Refused(Exception):
    def __init__(self, message: str, gate: dict | None = None, status: int = 409) -> None:
        super().__init__(message)
        self.gate = gate
        self.status = status


async def submit(session: Session, bus, raw: object, source: str) -> dict:
    gate = evaluate_proposal(raw, session.world)
    plan_id = "plan-" + uuid.uuid4().hex[:8]
    record = {"plan_id": plan_id, "proposal": raw, "gate": gate, "source": source, "approvers": [], "published": False}
    session.plans[plan_id] = record
    while len(session.plans) > 30:
        session.plans.popitem(last=False)
    if not gate["passed"]:
        await bus.publish(f"logistics.{session.id}.plan.rejected", {"plan_id": plan_id, "codes": sorted({v["code"] for v in gate["violations"]})}, f"{plan_id}:rejected")
    return record


async def approve(session: Session, bus, plan_id: str, approver: str) -> dict:
    async with session.lock:
        record = session.plans.get(plan_id)
        if not record:
            raise Refused("Unknown plan. Draft it again.", status=404)
        if not record["gate"]["passed"]:
            raise Refused("This plan did not pass the gate, so it cannot be approved.", record["gate"], 403)
        approver = approver.strip()
        if not approver:
            raise Refused("Approval needs a name.", status=403)
        subject = f"logistics.{session.id}.plan.approved"
        if record["published"]:
            ack = await bus.publish(subject, record["event"], f"{plan_id}:approved")
            return {"status": "published", "duplicate": ack["duplicate"], "seq": ack["seq"], "approvers": record["approvers"]}
        # The picture may have changed since the draft: gate again against what is true now.
        fresh = evaluate_proposal(record["proposal"], session.world)
        if not fresh["passed"]:
            record["gate"] = fresh
            await bus.publish(f"logistics.{session.id}.plan.stale", {"plan_id": plan_id, "codes": sorted({v["code"] for v in fresh["violations"]})}, f"{plan_id}:stale")
            raise Refused("The picture changed after this plan was drafted. It no longer passes and was not published.", fresh)
        if approver.lower() not in (a.lower() for a in record["approvers"]):
            record["approvers"].append(approver)
        need = fresh["review"]["approvers_required"]
        if len(record["approvers"]) < need:
            return {"status": "waiting", "approvers": record["approvers"], "needed": need - len(record["approvers"])}
        plan = Plan.model_validate(record["proposal"])
        event = {"plan_id": plan_id, "schema": "convoy.plan.v1", "approvers": record["approvers"], "world_version": session.world.version,
                 "convoys": [c.model_dump() for c in plan.convoys]}
        ack = await bus.publish(subject, event, f"{plan_id}:approved")
        record.update(published=True, event=event)
        for c in plan.convoys:
            for truck in c.trucks:
                session.world.trucks[truck].status = "dispatched"
            for cargo, qty in c.load.items():
                session.world.depot[cargo] -= qty
        session.world.version += 1
        session.world.changes.append(f"{plan_id} dispatched")
        return {"status": "published", "duplicate": ack["duplicate"], "seq": ack["seq"], "approvers": record["approvers"]}
