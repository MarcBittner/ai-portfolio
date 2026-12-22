"""Every SOC 2 control result and exercise blocker is computed from the operating records."""

from datetime import timedelta

from . import data, plan

DRILL_MAX_AGE = timedelta(days=90)
OFFBOARD_LIMIT = timedelta(hours=24)
REVIEW_LIMIT = timedelta(days=7)


def drill_passes(system: dict, drill: dict) -> bool:
    return drill["restore_min"] <= system["rto_min"] and drill["data_loss_min"] <= system["rpo_min"]


def latest_drill(state: dict, system_id: str) -> dict | None:
    runs = [d for d in state["drills"] if d["system"] == system_id]
    return max(runs, key=lambda d: d["at"]) if runs else None


def _sample(ref: str, ok: bool, evidence: str) -> dict:
    return {"ref": ref, "ok": ok, "evidence": evidence}


def _day(moment) -> str:
    return moment.strftime("%d %b")


def approvals(state):
    for r in state["releases"]:
        if r["shipped"]:
            ok = bool(r["approver"]) and r["approver"] != r["author"]
            yield _sample(r["id"], ok, f"Author {r['author']}, approved by {r['approver']}, shipped {_day(r['shipped'])}")


def infrastructure(state):
    for r in state["releases"]:
        if r["shipped"]:
            found = plan.check(r["plan"])
            yield _sample(r["id"], not found and r["tests"] == "passed",
                          f"Tests {r['tests']}, {len(found)} plan findings")


def mfa(state):
    for a in state["accounts"]:
        if not a["disabled"] and not a["left"]:
            yield _sample(a["id"], a["mfa"], f"{a['person']}: multi-factor sign-in {'on' if a['mfa'] else 'off'}")


def offboarding(state):
    for a in state["accounts"]:
        if a["left"]:
            end = a["disabled"] or data.NOW
            hours = int((end - a["left"]).total_seconds() // 3600)
            done = f"disabled after {hours} hours" if a["disabled"] else f"still active after {hours} hours"
            yield _sample(a["id"], end - a["left"] <= OFFBOARD_LIMIT, f"{a['person']} left {_day(a['left'])}, {done}")


def reviews(state):
    for i in state["incidents"]:
        if not i["resolved"]:
            continue
        review = i["review"]
        written = review["at"] if review else data.NOW
        late = written - i["resolved"] > REVIEW_LIMIT
        status = f"review written {_day(review['at'])}" if review else "no review yet"
        yield _sample(i["id"], not late, f"Resolved {_day(i['resolved'])}, {status}")


def recovery(state):
    for s in state["systems"]:
        for d in (d for d in state["drills"] if d["system"] == s["id"]):
            yield _sample(d["id"], drill_passes(s, d),
                          f"{s['name']} {_day(d['at'])}: restored in {d['restore_min']} of {s['rto_min']} min, "
                          f"lost {d['data_loss_min']} of {s['rpo_min']} min of data")
        last = latest_drill(state, s["id"])
        if not last or data.NOW - last["at"] > DRILL_MAX_AGE:
            when = _day(last["at"]) if last else "never"
            yield _sample(f"{s['id']}-overdue", False, f"{s['name']}: no restore test in 90 days (last {when})")


CONTROLS = [
    ("CC8.1", "A second person approves every release", approvals),
    ("CC7.1", "Shipped changes pass tests and infrastructure checks", infrastructure),
    ("CC6.1", "Every active account uses multi-factor sign-in", mfa),
    ("CC6.3", "Access is removed within 24 hours of leaving", offboarding),
    ("CC7.4", "Each incident has a review within 7 days", reviews),
    ("A1.3", "Restore tests meet the recovery targets", recovery),
]


def controls(state: dict) -> list[dict]:
    out = []
    for cid, title, fn in CONTROLS:
        samples = list(fn(state))
        for s in samples:
            s["response"] = state["responses"].get(f"{cid}:{s['ref']}")
        failed = [s for s in samples if not s["ok"]]
        unanswered = [s for s in failed if not s["response"]]
        status = "Passing" if not failed else "Needs a response" if unanswered else "Exception, response recorded"
        out.append({"id": cid, "title": title, "tested": len(samples), "exceptions": len(failed),
                    "status": status, "samples": samples})
    return out


def exercises(state: dict) -> list[dict]:
    systems = {s["id"]: s for s in state["systems"]}
    out = []
    for ex in state["exercises"]:
        blockers = []
        for i in state["incidents"]:
            if not i["resolved"] and i["system"] in ex["needs"]:
                blockers.append(f"{i['id']} is open: {i['title']}")
        for sid in ex["needs"]:
            system, last = systems[sid], latest_drill(state, sid)
            if not last or ex["start"] - last["at"] > DRILL_MAX_AGE:
                blockers.append(f"{system['name']}: restore test is more than 90 days old")
            elif not drill_passes(system, last):
                blockers.append(f"{system['name']}: last restore test missed its target")
        out.append({"id": ex["id"], "name": ex["name"], "customer": ex["customer"], "start": ex["start"],
                    "ready": not blockers, "blockers": blockers})
    return out


def idle(env: dict) -> bool:
    return bool(env["ended"]) and not env["teardown"]


def spend(state: dict) -> dict:
    running = sum(e["monthly_usd"] for e in state["environments"] if not e["teardown"])
    return {"monthly_usd": running, "budget_usd": state["budget_usd"],
            "idle_usd": sum(e["monthly_usd"] for e in state["environments"] if idle(e))}


def report(state: dict) -> str:
    ctl, ex, money = controls(state), exercises(state), spend(state)
    at_risk = [e for e in ex if not e["ready"]]
    failing = [c for c in ctl if c["exceptions"]]
    lines = [f"Operations report, {data.NOW.strftime('%d %B %Y')} (invented data)", "",
             f"Exercises: {len(ex) - len(at_risk)} of {len(ex)} ready."]
    lines += [f"  At risk: {e['name']} on {_day(e['start'])}. {'; '.join(e['blockers'])}." for e in at_risk]
    lines += ["", f"SOC 2 Type II: {len(ctl) - len(failing)} of {len(ctl)} controls have no exception."]
    lines += [f"  {c['id']} {c['title']}: {c['exceptions']} of {c['tested']} tests failed. {c['status']}."
              for c in failing]
    over = money["monthly_usd"] - money["budget_usd"]
    against = f"USD {over:,} over" if over > 0 else f"USD {-over:,} under"
    lines += ["", (f"Cloud spend: USD {money['monthly_usd']:,} a month, {against} budget. "
                   f"USD {money['idle_usd']:,} of it is for exercises that have ended.")]
    return "\n".join(lines)
