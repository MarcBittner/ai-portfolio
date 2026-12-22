"""The agent harness: a LangGraph state machine with one node per step, each step written to the trace."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import guard, hotel
from .models import ModelError


class State(TypedDict, total=False):
    code: str
    message: str
    reservation: dict
    plan: dict
    action: dict
    facts: dict
    outcome: str
    reply: str
    reason: str
    trace: list
    usage: dict
    draft_blocked: str


def step(state: State, node: str, detail: str, status: str = "ok", usage: dict | None = None) -> dict:
    total = dict(state.get("usage") or {"tokens": 0, "usd": 0.0, "ms": 0})
    total = {k: round(v + (usage or {}).get(k, 0), 6) for k, v in total.items()}
    entry = {"node": node, "detail": detail, "status": status, **(usage or {})}
    return {"trace": state.get("trace", []) + [entry], "usage": total}


def handoff(state: State, node: str, reason: str, usage: dict | None = None) -> dict:
    first = state["reservation"]["guest"].split()[0]
    return {**step(state, node, reason, "stopped", usage), "outcome": "handoff", "reason": reason,
            "reply": f"Thanks {first}, I have passed this to our front desk. A person will reply shortly."}


def plan_action(intent: str, plan: dict, r: dict) -> tuple[dict | None, str]:
    """House rules decide what is allowed and what it costs. The model never does."""
    if r["status"] != "confirmed":
        return None, "Reservation is not active"
    if intent == "late_checkout":
        time = plan.get("time", "13:00")
        if r["next_arrival_time"] and r["next_arrival_time"] < time:
            return None, f"Room {r['room']} has another arrival at {r['next_arrival_time']}"
        if r["checkout_time"] != hotel.STANDARD_CHECKOUT:
            return None, f"Checkout is already set to {r['checkout_time']}"
        return {"kind": intent, "time": time, "cents": hotel.LATE_CHECKOUT[time], "label": f"Late checkout {time}"}, ""
    if intent == "breakfast":
        if r["breakfast"]:
            return None, "Breakfast is already on this booking"
        cents = hotel.BREAKFAST_CENTS * r["adults"] * r["nights"]
        return {"kind": intent, "cents": cents, "label": "Breakfast"}, ""
    cents = 0 if r["arrives_in_hours"] >= hotel.FREE_CANCEL_HOURS else r["rate_cents"]
    return {"kind": "cancel", "cents": cents, "label": "Cancellation"}, ""


def needs_approval(action: dict) -> str:
    if action["kind"] == "cancel":
        return "Cancellations are always confirmed by staff"
    if action["cents"] > hotel.AUTO_LIMIT_CENTS:
        return f"{hotel.money(action['cents'])} is over the {hotel.money(hotel.AUTO_LIMIT_CENTS)} automatic limit"
    return ""


def template(action: dict, outcome: str, first: str) -> str:
    fee = hotel.money(action["cents"])
    what = {"late_checkout": f"late checkout until {action.get('time')}", "breakfast": "breakfast",
            "cancel": "cancellation"}[action["kind"]]
    cost = "at no charge" if action["cents"] == 0 else f"for {fee}"
    if outcome == "done":
        return f"Hi {first}, your {what} is confirmed {cost}. See you soon."
    return f"Hi {first}, I have asked our front desk to confirm your {what} {cost}. Nothing has changed yet."


def cancel_answer(r: dict) -> str:
    first = r["guest"].split()[0]
    if r["arrives_in_hours"] >= hotel.FREE_CANCEL_HOURS:
        return f"Hi {first}, you can still cancel at no charge. Nothing has been cancelled."
    return f"Hi {first}, cancelling now costs one night, {hotel.money(r['rate_cents'])}. Nothing has been cancelled."


def build(model, pms: hotel.PropertySystem, key: str):
    def screen(state: State):
        state = {**state, "reservation": pms.reservation(state["code"])}
        reason = guard.screen(state["message"])
        if reason:
            return {"reservation": state["reservation"], **handoff(state, "guardrail", reason)}
        return {"reservation": state["reservation"], **step(state, "guardrail", "Message accepted")}

    def understand(state: State):
        try:
            plan, usage = model.plan(state["message"])
        except ModelError as e:
            return handoff(state, "plan", f"Model failed: {e}")
        if plan["intent"] == "handoff":
            return {"plan": plan, **handoff(state, "plan", "No safe action for this request", usage)}
        return {"plan": plan, **step(state, "plan", f"Intent: {plan['intent']}", usage=usage)}

    def tools(state: State):
        r, plan = state["reservation"], state["plan"]
        looked = step(state, "tool: get_reservation", f"{r['code']}, room {r['room']}, {r['nights']} night(s)")
        state = {**state, **looked}
        if plan["intent"] == "info":
            answer = hotel.INFO[plan["topic"]]
            return {**step(state, "tool: get_hotel_info", plan["topic"]), "outcome": "answered",
                    "facts": {"template": answer, "outcome": "answered"}}
        if plan["intent"] == "cancel_question":
            return {**step(state, "tool: get_cancellation_terms", "Question only, nothing to change"),
                    "outcome": "answered", "facts": {"template": cancel_answer(r), "outcome": "answered"}}
        action, reason = plan_action(plan["intent"], plan, r)
        if not action:
            return handoff(state, "tool: check_house_rules", reason)
        hold = needs_approval(action)
        outcome = "approval" if hold else "done"
        first = r["guest"].split()[0]
        quoted = step(state, "tool: check_house_rules", hold or f"Allowed, {hotel.money(action['cents'])}",
                      "held" if hold else "ok")
        return {**looked, **quoted, "action": action, "outcome": outcome,
                "facts": {"template": template(action, outcome, first), "outcome": outcome, "first_name": first,
                          "kind": action["kind"], "time": action.get("time")}}

    def write(state: State):
        state_now = dict(state)
        for attempt in (1, 2, 3):
            try:
                applied = pms.apply(state["code"], state["action"], key)
            except hotel.Timeout as e:
                state_now.update(step(state_now, "tool: update_booking", f"Attempt {attempt}: {e}, retrying", "retried"))
                continue
            detail = "Written" if applied else "Already written by the earlier attempt, not charged again"
            done = step(state_now, "tool: update_booking", detail)
            return done
        failed = handoff(state_now, "tool: update_booking", "Property system unreachable after 3 attempts")
        return failed

    def reply(state: State):
        facts = state["facts"]
        try:
            text, usage = model.draft(facts)
        except ModelError as e:
            return {**step(state, "reply", f"Model failed ({e}), house template sent", "held"),
                    "reply": facts["template"]}
        problem = guard.ungrounded(text, facts["template"])
        if problem:
            return {**step(state, "reply check", f"{problem}. Draft blocked, house template sent", "stopped", usage),
                    "reply": facts["template"], "draft_blocked": text}
        return {**step(state, "reply check", "Amounts and times match the tool results", usage=usage), "reply": text}

    def stop_or(target):
        return lambda state: END if state.get("outcome") == "handoff" else target

    graph = StateGraph(State)
    for name, fn in (("screen", screen), ("understand", understand), ("tools", tools), ("write", write),
                     ("respond", reply)):
        graph.add_node(name, fn)
    graph.add_edge(START, "screen")
    graph.add_conditional_edges("screen", stop_or("understand"), ["understand", END])
    graph.add_conditional_edges("understand", stop_or("tools"), ["tools", END])
    graph.add_conditional_edges(
        "tools", lambda s: END if s["outcome"] == "handoff" else "write" if s["outcome"] == "done" else "respond",
        ["write", "respond", END])
    graph.add_conditional_edges("write", stop_or("respond"), ["respond", END])
    graph.add_edge("respond", END)
    return graph.compile()


def run(model, pms: hotel.PropertySystem, code: str, message: str, key: str) -> State:
    out = build(model, pms, key).invoke({"code": code, "message": guard.redact(message)})
    out.pop("reservation", None)
    return out
