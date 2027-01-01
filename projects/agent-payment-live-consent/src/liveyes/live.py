"""One live session as a stream: checks arrive, the rule decides, the record takes one line."""
import asyncio
import os
import secrets
import time

from . import reader
from .binding import Desk
from .data import scenarios
from .decide import CHECKS, Session
from .scheduler import Scheduler
from .store import Full, Store

SPEED = 1.0  # tests raise it; the made-up check times are divided by it
PLACES = 1050
YES_LASTS_S = 600

WAITING = "Thank you. We are checking your answer. You will hear from us shortly."
LABELS = dict(CHECKS)
WHY_NOT = {
    "live": "No live person was found.",
    "picture": "The picture looks generated or replayed.",
    "identity": "This is not the account holder.",
}
AGENT_ANSWER = {"approved": "Approved, with a signed yes.", "refused": "Denied, with no reason.",
                "held": "Still pending, with no reason."}


def door(places: int = PLACES) -> Scheduler:
    """The running service is one process with fixed places; one server's worth stays in reserve."""
    return Scheduler(per_server=50, min_servers=places // 50 + 1, max_servers=places // 50 + 1, max_wait_s=0)


def money(cents: int) -> str:
    return f"{cents / 100:,.2f}"


def sentence(r: dict) -> str:
    return f"{r['agent']} wants to pay {money(r['amount_cents'])} USD to {r['payee']} for {r['purpose']}."


def misuse(desk: Desk, r: dict, now: float) -> list[dict]:
    """Signs the approved payment, then tries to use that yes the right way and four wrong ways."""
    seen = {k: r[k] for k in ("agent", "amount_cents", "payee", "purpose")}
    token = desk.sign(seen, not_after=now + YES_LASTS_S)
    right = {"agent": r["agent"], "amount_cents": r["amount_cents"], "payee": r["payee"], "now": now}
    higher = r["amount_cents"] * 10
    changed = [
        (f"Amount raised to {money(higher)} USD after the yes", {"amount_cents": higher}),
        ("Used by another agent", {"agent": "An agent the person did not see"}),
        ("Used 11 minutes later", {"now": now + 660}),
    ]
    # The wrong tries go first, while the yes is still unspent, so each is refused for its own reason.
    wrong = [{"what": what, "result": desk.redeem(token, **(right | change))} for what, change in changed]
    first = {"what": "Used once, for exactly what was shown", "result": desk.redeem(token, **right)}
    again = {"what": "Used a second time", "result": desk.redeem(token, **right)}
    return [first, again, *wrong]


def reasons(session: Session, r: dict, reading: reader.Reading) -> list[str]:
    if session.verdict == "approved":
        return ["All five checks passed."]
    out = []
    for name, result in session.answers.items():
        if result == "fail" and name == "consent":
            out.append(f"The person did not say yes to {money(r['amount_cents'])} USD to {r['payee']}.")
        elif result == "fail":
            out.append(WHY_NOT[name])
        elif result == "hold":
            said = f' They typed: "{reading.quote}"' if reading.quote else ""
            out.append(f"Someone else seems to be pushing or watching the person.{said}")
    if session.verdict == "held":
        out += [f"No answer in time for: {LABELS[n]}. A missing answer is not a yes."
                for n in LABELS if n not in session.answers]
    return out


def person_screen(verdict: str, r: dict) -> str:
    """A held payment looks like any other wait: a warning could put the person in danger."""
    if verdict == "approved":
        return f"Approved: {money(r['amount_cents'])} USD to {r['payee']}."
    if verdict == "refused":
        return "This payment was not approved. Nothing was paid."
    return WAITING


async def run_session(store: Store, desk: Desk, visitor: str, r: dict):
    scen = scenarios()
    plan, deadline = scen["requests"][r["id"]], scen["deadline_s"]
    sid = secrets.token_hex(8)
    session = Session()
    started = time.monotonic()

    def elapsed():
        return round((time.monotonic() - started) * SPEED, 1)

    async def wait_until(second):
        await asyncio.sleep(max(second / SPEED - (time.monotonic() - started), 0))

    store.add_typed(sid, "\n".join(r["typed"]))
    try:
        yield {"type": "start", "ask": r["ask"], "typed": r["typed"], "person_screen": WAITING}
        if os.environ.get("LIVEYES_GATEWAY_URL"):
            reading = await asyncio.to_thread(reader.read, r)
        else:
            reading = reader.read(r)
        results = plan["made_up"] | {"pressure": reader.pressure_result(reading),
                                     "consent": reader.consent_result(reading, r)}
        due = sorted((at, name) for name, at in plan["after_s"].items() if at is not None and at <= deadline)
        for at, name in due:
            await wait_until(at)
            session.answer(name, results[name])
            store.save_state(sid, session.state())
            yield {"type": "check", "check": name, "result": results[name], "seconds": elapsed(),
                   "read_by": reading.source if name in ("pressure", "consent") else "made-up answer"}
            if session.verdict:
                break
        if not session.verdict:
            await wait_until(deadline)
            session.expire()
        verdict = session.verdict
        try:
            line = store.append(visitor, {"agent": r["agent"], "amount": money(r["amount_cents"]),
                                          "payee": r["payee"], "verdict": verdict,
                                          "typed_hash": store.typed_hash(sid)})
        except Full:
            line = None
        store.forget(sid)
        yield {"type": "verdict", "verdict": verdict, "seconds": elapsed(),
               "reasons": reasons(session, r, reading),
               "unasked": [n for n in LABELS if n not in session.answers],
               "person_screen": person_screen(verdict, r), "agent_is_told": AGENT_ANSWER[verdict],
               "yes_tries": misuse(desk, r, time.time()) if verdict == "approved" else [],
               "record": line}
    finally:
        store.forget(sid)
