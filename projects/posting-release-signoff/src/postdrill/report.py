"""Turns a drill into what a reader decides on: the plans, the story of a failure, the sign-off record."""
import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime

from .engine import ACCOUNT, PLANS, Result, Schedule, bare, run, version

ADVICE = {
    "once": "Both versions must check the same record of what is posted. Keep the key the old version relies on "
            "until no old instance can run, and let the new version check it too.",
    "lost": "The duplicate check skips a deposit that was never posted. Its key must name exactly one deposit, and "
            "it must be written in the same transaction as the posting.",
    "balance": "Change the balance and write the ledger entry in one transaction, behind the same duplicate check.",
    "apart": "Put the institution in every key and every WHERE clause. Deposit numbers repeat between institutions.",
    "told": "Write the announcement to the outbox inside the posting transaction. A direct PUBLISH may stay as the "
            "fast path; readers then see some announcements twice.",
    "runs": "Add, do not remove. Drop or rename in a later release, when the old version can no longer come back.",
    "shape": "Add the new column beside the old one and fill both. Remove the old one in a later release, when no "
             "other team reads it.",
}


@dataclass(frozen=True)
class Pause:
    """What stopping the queue costs. Drain and switch is the only plan that needs it."""
    arrivals: float = 900  # deposits a minute at release time
    capacity: float = 1500  # deposits a minute the service can post
    minutes: float = 12  # from stopping the queue to starting the new version
    limit: float = 45  # minutes until the queue must be back to normal

    def judge(self) -> dict:
        waiting = round(self.arrivals * self.minutes)
        if self.capacity <= self.arrivals:
            return {"ok": False, "waiting": waiting, "clear_minutes": None,
                    "words": f"{waiting:,} deposits wait after the pause, and the queue never clears: "
                             f"{self.arrivals:,.0f} arrive each minute and only {self.capacity:,.0f} can be posted."}
        clear = self.minutes * self.capacity / (self.capacity - self.arrivals)
        ok = clear <= self.limit
        return {"ok": ok, "waiting": waiting, "clear_minutes": round(clear, 1),
                "words": f"{waiting:,} deposits wait after the pause. The queue is back to normal {clear:,.1f} minutes "
                         f"after it stops, {'within' if ok else 'over'} the limit of {self.limit:,.0f}."}


def fingerprint(text: str) -> str:
    """The same value sha256sum gives for the file."""
    return hashlib.sha256(text.encode()).hexdigest()


def _script_stop(steps: list[dict]) -> str:
    """The script that stopped with an error, if one did."""
    return next((t["who"] for t in steps if t["kind"] == "error" and t["who"] in ("Migration", "Rollback")), "")


def story(result: Result, s: Schedule, seen: dict, steps: list[dict]) -> str:
    """The case in plain sentences, from the schedule, the replayed steps and what the database held afterwards."""
    first, second, *last = s.path
    handler = result.release.handler("new" if first == "N" else "old")
    label = f"{version(first)}, 1st delivery"
    broken = _script_stop(steps)
    ends = f"Then the {broken.lower()} script stops."
    breaks_early = broken and not (last and broken == "Rollback")
    names = {"N": "A new instance", "M": "An old instance that still runs after the migration"}
    who = f"{names.get(first, 'An old instance')} takes deposit DEP-7001"
    moves = {"M": "The migration runs. ", "N": "The migration runs. ", "R": "The release is rolled back. "}
    after = moves[second] if first != second and (first == "B" or second == "R") else ""
    to = f"another {version(second).lower()} instance" if version(first) == version(second) else (
        "a new instance" if second == "N" else "an old instance")
    before_fault = steps[: next((i for i, t in enumerate(steps) if t["kind"] == "fault"), len(steps))]
    resend = f"The queue gives the deposit to {to}."
    if any(t["who"] == label and t["kind"] == "error" for t in before_fault):
        text = f"{who} and stops with an error."
        resend = "" if s.fault == "none" else resend
    elif s.fault == "none":
        text, resend = f"{who} and finishes.", ""
    elif s.fault == "dup":
        text, resend = f"{who} and finishes.", f"The same deposit is sent again later and reaches {to}."
    else:
        words = " ".join(bare(handler[s.point - 1].sql).rstrip(";").split())
        words = words if len(words) < 40 else words[:38].rsplit(" ", 1)[0] + " …"
        acked = any(x.kind == "ack" for x in handler[: s.point])
        text = f"{who} and {'dies' if s.fault == 'crash' else 'hangs'} right after {words}{'' if acked else ', before ACK'}."
        resend = "" if acked and s.fault == "crash" else resend
    if broken and not any(t["who"] == label for t in steps):
        text = f"The {broken.lower()} script runs first and stops."
    elif breaks_early:
        text += f" {ends}"
    else:
        text += f" {after}{resend}"
        if last:
            text = f"{text.strip()} " + (ends if broken else
                                         "Then the release is rolled back and the deposit is sent once more.")
    neighbour = {"other_after": "Tarnbrook Savings has a deposit with the same number, DEP-7001.",
                 "other_before": "Tarnbrook Savings posted a deposit with the same number, DEP-7001, just before.",
                 "same": "The member also makes a second real deposit of the same amount, DEP-7002."}
    if s.mix != "solo":
        text = f"{text.strip()} {neighbour[s.mix]}"
    now = steps[-1]["state"]["A"]
    entries = "1 ledger entry" if now["entries"] == 1 else f"{now['entries']} ledger entries"
    outcome = list(seen.values()) or [f"DEP-7001 has {entries}", f"Account {ACCOUNT} shows {now['balance']}"]
    return f"{text.strip()} Result: {'. '.join(outcome)}."


def full(result: Result) -> dict:
    """The drill as the page needs it, with a replayed trace for every example it links to."""
    out = result.as_dict()
    out["title"] = result.release.title
    out["advice"] = ADVICE
    wanted = {s.id: s for paths in result.examples.values() for reqs in paths.values() for s in reqs.values()}
    for plan in PLANS:
        proof = result.proof(plan)
        out["plans"][plan]["proof"] = proof.id if proof else ""
        if proof:
            wanted[proof.id] = proof
    out["traces"] = {}
    for i, s in wanted.items():
        steps, seen = run(result.release, s, trace=True).steps, result.seen.get(i, {})
        out["traces"][i] = {"story": story(result, s, seen, steps), "seen": seen, "steps": steps}
    return out


def refusals(result: Result, plan: str, pause: Pause) -> list[str]:
    titles = result.titles()
    out = [f"{titles[r]}: {t.failed} of {t.total} cases break this."
           for r, t in result.requirements[plan].items() if t.failed]
    if plan == "drain" and not pause.judge()["ok"]:
        out.append(pause.judge()["words"])
    return out


def record(text: str, result: Result, plan: str, pause: Pause) -> dict:
    ways = result.plans[plan]
    out = {
        "decision": "signed off", "release": result.release.title, "sha256": fingerprint(text),
        "plan": PLANS[plan], "decided_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "cases_run": sum(t.total for t in ways.values()), "cases_failed": sum(t.failed for t in ways.values()),
        "rollback_tested": True,
        "requirements": [result.titles()[r] for r in result.requirements[plan]],
        "check_again": f"python -m postdrill release.sql --plan {plan}",
    }
    if plan == "drain":
        out["pause"] = vars(pause) | {"result": pause.judge()["words"]}
    return out
