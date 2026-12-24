"""Carries out an approved plan across five systems, stops when an answer is missing, and recovers."""
from collections.abc import Callable
from datetime import date

from . import plan as planner
from .catalogue import DEPOTS, ITEMS, units
from .words import day, money
from .world import Addendum, Booking, External, Mail, Request, Run, Step, World, busy

Save = Callable[[], None]


class NoAnswer(Exception):
    """The other system went quiet. It may or may not have done the work."""


class Refused(Exception):
    pass


class Conflict(Exception):
    """The request cannot go on as asked."""


def _names(lines: dict[str, int]) -> str:
    return ", ".join(units(q, i) for i, q in lines.items())


def build(world: World, req: Request, approved_by: str) -> Run:
    p, order = req.plan, world.orders[req.order]
    world.counter += 1
    rid = f"{req.id}-{world.counter}"
    steps = [Step(system="Rental system", kind="hold", key=f"{rid}:hold",
                  action="Hold the gear, so nobody else can take it")]
    for t in (p["source"] or {}).get("trucks", []):
        steps.append(Step(system="Trucking", kind="truck", key=f"{rid}:truck:{t['from']}", payload=t,
                          action=f"Book a truck {DEPOTS[t['from']]} to {DEPOTS[t['to']]}, leaving "
                                 f"{day(date.fromisoformat(t['leaves']))}: {_names(t['lines'])}"))
    if p["source"] and p["source"]["partner"]:
        lines = p["source"]["partner"]
        steps.append(Step(system="Partner rental", kind="partner", key=f"{rid}:partner",
                          payload={"lines": lines, "cost": p["source"]["partner_cost"]},
                          action=f"Rent from a partner: {_names(lines)}"))
    steps.append(Step(system="Contract", kind="amend", key=f"{rid}:amend",
                      action=f"Change order {order.id} and write the contract addendum"))
    steps.append(Step(system="Outbox", kind="reply", key=f"{rid}:reply",
                      action="Put the confirmation to the customer in the outbox"))
    return Run(id=rid, approved_by=approved_by, plan=p, steps=steps)


def approve(world: World, req: Request, seen: str, by: str, save: Save) -> Run:
    if req.status != "open":
        raise Conflict("This request is already being handled")
    if any(r.status == "running" and r.order == req.order for r in world.requests):
        raise Conflict("Another run on this order is not finished. Recover that one first")
    if seen != req.plan.get("fingerprint"):
        raise Conflict("The plan on your screen is not the current one. Look at it again")
    if req.plan["verdict"] not in ("alone", "approve"):
        raise Conflict("This plan cannot be carried out as it stands")
    fresh = planner.make(world, req)
    if fresh["fingerprint"] != seen:
        changed = planner.differences(req.plan, fresh)
        req.plan = fresh | {"changed": changed}
        save()
        raise Conflict("Stopped before anything was booked. The plan you agreed to is no longer true")
    req.run, req.status = build(world, req, by), "running"
    save()
    _go(world, req, save)
    return req.run


def _go(world: World, req: Request, save: Save) -> None:
    run = req.run
    run.state, run.message = "running", ""
    for step in run.steps:
        if step.state == "done":
            continue
        step.state = "sent"
        save()  # written down before the call, so a crash leaves a trace of what was under way
        try:
            step.result = _do(world, req, step)
        except NoAnswer as e:
            step.state, step.result = "unknown", str(e)
            run.state = "stopped"
            run.message = (f"{step.system} did not answer. The booking may exist or not, so the agent does not send "
                           "it again blindly.")
            save()
            return
        except Refused as e:
            step.state, step.result = "refused", str(e)
            _undo(world, req, f"{step.system} said no: {e}")
            save()
            return
        step.state = "done"
        save()
    run.state, req.status = "done", "done"
    run.message = "Every system agrees with the plan."
    save()


def recover(world: World, req: Request, save: Save) -> Run:
    run = req.run
    if not run or req.status != "running":
        raise Conflict("There is no stopped run to recover")
    for step in run.steps:
        if step.state not in ("unknown", "sent"):
            continue
        found = _lookup(world, step)
        if found:
            step.state = "done"
            step.result = f"Asked for key {step.key} and found {found}. Not booked again"
        else:
            step.state = "pending"
    save()
    _go(world, req, save)
    return run


def _lookup(world: World, step: Step) -> str:
    """Asks the system whether it holds a record under this step's key."""
    if step.kind in ("truck", "partner"):
        x = world.external.get(step.key)
        return x.ref if x and not x.cancelled else ""
    if step.kind == "hold":
        return "the hold" if any(b.hold == step.key for b in world.bookings) else ""
    if step.kind == "amend":
        return next((a.ref for a in world.addenda if a.key == step.key), "")
    return "the reply" if any(m.key == step.key for m in world.outbox) else ""


def _do(world: World, req: Request, step: Step) -> str:
    if step.kind == "hold":
        return _hold(world, req, step.key)
    if step.kind in ("truck", "partner"):
        return _outside(world, req, step)
    if step.kind == "amend":
        return _amend(world, req, step.key)
    world.outbox.append(Mail(key=step.key, to=req.sender, kind="Confirmation", text=confirmation(world, req)))
    return "Ready to send"


def _outside(world: World, req: Request, step: Step) -> str:
    fault, world.fault = world.fault, "none"
    if fault == "lost_request":
        raise NoAnswer("No answer after 30 seconds")
    if fault == "refuse":
        if step.kind == "truck":
            t = step.payload
            world.closed.append(f"truck:{t['from']}-{t['to']}:{t['leaves']}")
            raise Refused(f"no truck left from {DEPOTS[t['from']]} on {day(date.fromisoformat(t['leaves']))}")
        item = next(iter(step.payload["lines"]))
        world.closed.append(f"partner:{item}")
        raise Refused(f"the partner has no {ITEMS[item].name} left")
    if step.key not in world.external:
        n = 700 + len(world.external) + 1
        ref = f"TRK-{n}" if step.kind == "truck" else f"PO-{n}"
        world.external[step.key] = External(kind=step.kind, ref=ref, order=req.order, text=step.action,
                                            cost=step.payload["cost"], lines=step.payload["lines"])
    if fault == "lost_reply":
        raise NoAnswer("No answer after 30 seconds")
    x = world.external[step.key]
    return f"{x.ref}, {money(x.cost)}"


def _hold(world: World, req: Request, key: str) -> str:
    """Writes the order's new gear next to its old gear. The old booking stays until the contract is changed."""
    p, order = req.plan, world.orders[req.order]
    prep, ret = date.fromisoformat(p["prep"]), date.fromisoformat(p["ret"])
    n = 0
    for x in p["rows"]:
        by_depot = dict(x["kept"])
        by_depot[order.depot] = x["home"]
        for t in (p["source"] or {}).get("trucks", []):
            by_depot[t["from"]] = by_depot.get(t["from"], 0) + t["lines"].get(x["item"], 0)
        for depot, qty in by_depot.items():
            start, end = busy(order.depot, depot, prep, ret)
            # A line taken off entirely still gets its hold of 0, so that the contract step releases it.
            world.bookings.append(Booking(who=order.id, item=x["item"], depot=depot, qty=qty, start=start, end=end,
                                          hold=key))
            n += qty
    return f"{n} units on hold: every line that changes, in full"


def _amend(world: World, req: Request, key: str) -> str:
    p, order, run = req.plan, world.orders[req.order], req.run
    hold = next(s.key for s in run.steps if s.kind == "hold")
    held = {b.item for b in world.bookings if b.hold == hold}
    world.bookings = [b for b in world.bookings if not (b.who == order.id and not b.hold and b.item in held)]
    for b in world.bookings:
        if b.hold == hold:
            b.hold = ""
    world.bookings = [b for b in world.bookings if b.qty]
    rows = [(ITEMS[x["item"]].name, str(x["was"]), str(x["now"])) for x in p["rows"] if x["was"] != x["now"]]
    for name, label in (("prep", "Prep day"), ("load_in", "Load-in"), ("ret", "Return")):
        new = date.fromisoformat(p[name])
        if getattr(order, name) != new:
            rows.append((label, day(getattr(order, name)), day(new)))
            setattr(order, name, new)
    order.lines = {i: q for i, q in p["new_lines"].items() if q}
    ref = f"{order.id} / A{1 + sum(a.order == order.id for a in world.addenda)}"
    world.addenda.append(Addendum(key=key, ref=ref, order=order.id, rows=rows, value=p["value"],
                                  approved_by=run.approved_by))
    return f"Addendum {ref}, {money(p['value'])}"


def _undo(world: World, req: Request, why: str) -> None:
    """Takes back every finished step, last one first, and plans again with what is now known."""
    run = req.run
    for step in reversed(run.steps):
        if step.state != "done":
            continue
        if step.kind == "hold":
            world.bookings = [b for b in world.bookings if b.hold != step.key]
            step.result = "Hold released"
        elif step.key in world.external:
            world.external[step.key].cancelled = True
            step.result = f"{world.external[step.key].ref} cancelled"
        step.state = "undone"
    run.state = "undone"
    run.message = f"{why}. Everything before it was taken back, and the order is as it was. There is a new plan."
    old = req.plan
    req.past_runs, req.run, req.status = [*req.past_runs, run][-3:], None, "open"
    req.plan = planner.make(world, req)
    req.plan["changed"] = planner.differences(old, req.plan)


def confirmation(world: World, req: Request) -> str:
    p, order = req.plan, world.orders[req.order]
    lines = [f"- {ITEMS[x['item']].name}: {x['was']} becomes {x['now']}" for x in p["rows"]
             if x["was"] != x["now"] and not x["accessory"]]
    if p["moved"]:
        lines.append(f"- Load-in: {day(date.fromisoformat(p['load_in']))}, return "
                     f"{day(date.fromisoformat(p['ret']))}")
    price = f"This changes the order by {money(p['value'])}." if p["value"] else "The price stays the same."
    if req.reading.price_asks:
        price += " Your rental rep will answer your question about the price."
    ref = next(a.ref for a in reversed(world.addenda) if a.order == order.id)
    return (f"Hello,\n\nWe have changed your order {order.id} for {order.show}:\n" + "\n".join(lines)
            + "\n\nClamps, safety cables and multicable are adjusted to match. " + price
            + f" The addendum {ref} is ready for your signature.")


def ask(world: World, req: Request, save: Save) -> None:
    if req.status != "open" or not req.plan.get("questions"):
        raise Conflict("There is nothing to ask the customer")
    world.counter += 1
    text = "Hello,\n\n" + "\n".join(q["text"] for q in req.plan["questions"]) + "\n\nWe hold your request until then."
    world.outbox.append(Mail(key=f"{req.id}-{world.counter}:ask", to=world.orders[req.order].contact, kind="Question",
                             text=text))
    req.status = "waiting"
    save()


def hand_over(world: World, req: Request, save: Save) -> None:
    if req.status != "open":
        raise Conflict("This request is already being handled")
    p = req.plan
    held = [f"- {x['name']}: {x['text']}" for x in p["rules"] if not x["ok"]]
    read = [f"- “{c.quote}”" for c in req.reading.changes] or ["- nothing the agent could read"]
    world.counter += 1
    world.outbox.append(Mail(
        key=f"{req.id}-{world.counter}:handover", to="Rental rep on duty", kind="Handover",
        text=f"{req.order}, “{req.subject}” from {req.sender} needs you.\n\n{p['headline']}\n\nThe customer asked "
             "for:\n" + "\n".join(read) + ("\n\nStopped by:\n" + "\n".join(held) if held else "")
             + "\n\nNothing has been booked."))
    req.status = "handed_over"
    save()
