"""Turns the budget and the replay into one answer: hold, ship with a condition, or ship."""
from __future__ import annotations

from .budget import Ledger, ledger, share, through_pool
from .files import MAX_EFFORT, Problem, Repo, Service, minute, read_repo
from .fixes import all_fixes, pick_target
from .replay import Result, clock, effort, holds, run

STEP, TOP = 5, 300
MAX_STEPS = 4


def n(value: float) -> str:
    return f"{value:,.0f}"


def freeze(repo: Repo, r: Result, s: Service) -> tuple[str, str] | None:
    """The part of the morning in which a deploy of this service would need more than is free."""
    if through_pool(repo, s) or not s.per_pod:
        return None
    hits = []
    for i, t in enumerate(r.ticks):
        size = r.services[s.name].pods[i]
        if sum(t.used.values()) + share(s.surge, size, True) * s.per_pod > t.usable:
            hits.append(t.time)
    return (clock(hits[0] // 60 * 60), clock(-(-hits[-1] // 60) * 60)) if hits else None


def failures(repo: Repo, r: Result) -> list[str]:
    out = []
    for s in repo.services:
        p = repo.pooler(s.via)
        if p and p.mode == "session":
            out.append(f"{p.name} runs in session mode: each client of {s.name} keeps its own database connection, "
                       "so the pooler saves nothing.")
        elif p and s.session_features:
            out.append(f"{s.name} uses {', '.join(s.session_features)}. That breaks behind {p.name}, which hands the "
                       "connection to somebody else after each transaction.")
    if r.first_refused:
        out.append(f"From {r.first_refused} the database has no connection left. At the worst moment pods ask for "
                   f"{n(r.worst_refused)} more than there are.")
    if r.client_refused:
        out.append(f"The pooler turns {n(r.client_refused)} clients away: max_client_conn is too low.")
    for name, t in r.services.items():
        if t.worst:
            out.append(shortage(repo.service(name), t))
    for name, j in r.jobs.items():
        if j.failed and not j.started:
            out.append(f"{name} is due at {j.planned}, never gets its connections, and is stopped at {j.failed}.")
        elif j.failed:
            out.append(f"{name} starts at {j.started} and is stopped at {j.failed} before it ends.")
        elif not j.started:
            out.append(f"{name} is due at {j.planned} and has not started when the replay ends.")
        elif j.started != j.planned:
            out.append(f"{name} starts at {j.started} instead of {j.planned}.")
    return out


def shortage(s: Service, t) -> str:
    w = t.worst
    left = f"{s.name} answers {n(w.served)} of {n(w.offered)} requests a second at {w.at}"
    i = max(range(len(t.offered)), key=lambda i: t.offered[i] - t.served[i])
    if w.cause == "processor":
        size = f"{t.pods[i]} pods is its maximum" if s.hpa else f"It has {t.pods[i]} pods"
        return f"{left}. {size}, and one pod has processor time for {n(s.cpu_limit * 1000 / s.cpu_ms)}."
    return left + {
        "connections": f": {t.ready[i]} of its {t.pods[i]} pods have a connection.",
        "pool": ": all connections of its pool are busy.",
        "database": ": the database is restarting.",
        "start": ": new pods are still starting.",
    }[w.cause]


def conditions(repo: Repo, b: Ledger, r: Result, base: Repo | None, breaks_at: int | None) -> list[str]:
    out = []
    if base and base.db and base.db.max_connections != repo.db.max_connections:
        out.append(f"max_connections goes from {base.db.max_connections} to {repo.db.max_connections}. The new value "
                   "needs a restart of the primary: merge it outside school hours.")
    if b.free < 0:
        edge = f" The replay first fails at {breaks_at}% of this traffic." if breaks_at else ""
        out.append(f"This morning fits, but the maximums add up to {n(b.ceiling)} of {n(b.usable)} connections.{edge}")
    for s in repo.services:
        window = freeze(repo, r, s) if s.kind == "deployment" else None
        if window:
            extra = share(s.surge, s.max_pods, True)
            out.append(f"Do not deploy {s.name} between {window[0]} and {window[1]}: a rollout starts up to {extra} "
                       f"extra pods of {s.per_pod} connections, and there is no room for them.")
    return out


def ship_reasons(b: Ledger) -> list[str]:
    extra = f" A deploy on top needs up to {n(b.rollout_extra)} more." if b.rollout_extra else ""
    return [f"With every maximum reached, {n(b.ceiling)} of {n(b.usable)} connections are taken.{extra}",
            "In the replay nobody is refused and no request is left over."]


def breaking_point(repo: Repo, traffic: int) -> tuple[int | None, int]:
    """The first level of traffic that fails and the highest level that was tried, in steps of 5% of the export.
    Large setups stop early: all tries together may take as much work as one replay of the largest allowed."""
    level, tried = (traffic // STEP + 1) * STEP, traffic
    left = MAX_EFFORT // max(1, effort(repo))
    while level <= TOP and left > 0:
        if not holds(repo, level):
            return level, level
        tried, level, left = level, level + STEP, left - 1
    return None, tried


def judge(repo: Repo, base: Repo | None, traffic: int) -> dict:
    b, r = ledger(repo), run(repo, traffic)
    bad = failures(repo, r)
    if bad:
        return {"level": "hold", "reasons": bad, "breaks_at": None, "tried_to": None, "ledger": b, "replay": r}
    edge, tried = breaking_point(repo, traffic)
    if_only = conditions(repo, b, r, base, edge)
    return {"level": "condition" if if_only else "ship", "reasons": if_only or ship_reasons(b), "breaks_at": edge,
            "tried_to": tried, "ledger": b, "replay": r}


def headline(level: str, repo: Repo, r: Result) -> str:
    if level == "ship":
        return "Ship it. The database has room for the whole morning."
    if level == "condition":
        return "Ship it, with a condition."
    if r.first_refused:
        hurt = [x for x, t in r.services.items() if t.worst and t.worst.cause == "connections"]
        hurt += [x for x, j in r.jobs.items() if j.failed or not j.started]
        target = pick_target(repo)
        others = [x for x in hurt if target and x != target.name]
        victims = f", and {' and '.join(others[:2])} {'pays' if len(others) == 1 else 'pay'} for it" if others else ""
        return f"Hold. The database runs out of connections at {r.first_refused[:5]}{victims}."
    short = [x for x, t in r.services.items() if t.worst]
    if short:
        return f"Hold. The connections fit, but {' and '.join(short)} cannot keep up with the morning."
    return "Hold. The pooler is set up in a way that breaks or saves nothing."


def show_ledger(b: Ledger) -> dict:
    return {"limit": b.limit, "reserved": b.reserved, "other": b.other, "usable": b.usable, "ceiling": b.ceiling,
            "free": b.free, "rollout_service": b.rollout_service, "rollout_extra": b.rollout_extra,
            "rows": [vars(r) for r in b.rows]}


def show_replay(r: Result) -> dict:
    names = sorted({k for t in r.ticks for k in t.used})
    return {
        "times": [clock(t.time) for t in r.ticks],
        "usable": [t.usable for t in r.ticks],
        "used": {k: [t.used.get(k, 0) for t in r.ticks] for k in names},
        "refused": [t.refused for t in r.ticks],
        "services": {k: {"pods": t.pods, "ready": t.ready, "offered": [round(x) for x in t.offered],
                         "served": [round(x) for x in t.served], "lost": round(t.lost),
                         "worst": vars(t.worst) if t.worst else None} for k, t in r.services.items()},
        "jobs": {k: vars(j) for k, j in r.jobs.items()},
        "first_refused": r.first_refused,
    }


def check(files: dict[str, str], base: dict[str, str] | None = None, traffic: int = 100) -> dict:
    repo = read_repo(files)
    main = read_repo(base) if base else None
    notes = list(dict.fromkeys(repo.notes))
    if repo.problems:
        return {"verdict": {"level": "unknown", "headline": "No answer yet. " + ("Some of the files cannot be used as they are."
                                                                    if files else "There are no files to check."),
                            "reasons": list(dict.fromkeys(repo.problems))},
                "budget": show_ledger(ledger(repo)) if repo.db else None,
                "replay": None, "fixes": [], "breaks_at": None, "tried_to": None, "before": None, "notes": notes, "traffic": traffic}
    j = judge(repo, main, traffic)
    fixes = []
    for f in all_fixes(files, repo, traffic):
        entry = {"id": f.id, "title": f.title, "change": f.change, "value": f.value, "why_not": f.why_not,
                 "level": None, "reasons": [], "notes": f.notes, "files": f.files, "breaks_at": None,
                 "tried_to": None}
        if f.files and not f.why_not:
            fixed = judge(read_repo(f.files), main, traffic)
            entry |= {"level": fixed["level"], "reasons": fixed["reasons"], "breaks_at": fixed["breaks_at"],
                      "tried_to": fixed["tried_to"],
                      "ceiling": fixed["ledger"].ceiling, "usable": fixed["ledger"].usable}
        elif not f.why_not:
            entry["why_not"] = "The value could not be found in the file, so it cannot be changed here."
        fixes.append(entry)
    before = None
    if main and not main.problems:
        m = run(main, traffic)
        before = {"ceiling": ledger(main).ceiling, "usable": main.db.usable, "reasons": failures(main, m)}
    return {"verdict": {"level": j["level"], "headline": headline(j["level"], repo, j["replay"]),
                        "reasons": j["reasons"]},
            "budget": show_ledger(j["ledger"]), "replay": show_replay(j["replay"]), "fixes": fixes,
            "breaks_at": j["breaks_at"], "tried_to": j["tried_to"], "before": before, "notes": notes, "traffic": traffic}


def comment(report: dict) -> str:
    """The answer as a review comment in Markdown."""
    lines = [f"**{report['verdict']['headline']}**", ""]
    lines += [f"- {r}" for r in report["verdict"]["reasons"]]
    b = report["budget"]
    if b:
        lines += ["", (f"Connections: {b['limit']} allowed, {b['reserved']} reserved, {b['other']} other sessions, "
                  f"{b['usable']} left for the services."), "", "| Service | Pods at most | Each | Together |",
                  "|---|---:|---:|---:|"]
        lines += [f"| {r['name']} | {r['pods']} | {r['per_pod']} | "
                  f"{'through ' + r['via'] if r['via'] else r['connections']} |" for r in b["rows"]]
        lines += [f"| All | | | {b['ceiling']} of {b['usable']} |"]
    ways = [f for f in report["fixes"] if f["level"] in ("ship", "condition")]
    if ways and report["verdict"]["level"] == "hold":
        lines += ["", "What would pass:"]
        for f in ways:
            condition = f" (with a condition: {f['reasons'][0]})" if f["level"] == "condition" else ""
            first = "".join(f". {x}" for x in f["notes"] if x.startswith("Before you merge"))
            lines.append(f"- {f['change']}{condition}{first}")
    if report["replay"]:
        lines += ["", (f"Replayed with {report['traffic']}% of the traffic in the export. Limits are fixed inputs, and query "
                       "time is taken as constant.")]
    return "\n".join(lines)


def live(files: dict[str, str], steps: list[tuple[str, str]], base: dict[str, str] | None = None,
         traffic: int = 100) -> dict:
    """The change is already out. Each step replaces the running files by 'the change plus this fix'."""
    repo = read_repo(files)
    if repo.problems:
        raise Problem(repo.problems[0])
    if not 1 <= len(steps) <= MAX_STEPS:
        raise Problem(f"Choose one to {MAX_STEPS} steps")
    options = {f.id: f for f in all_fixes(files, repo, traffic)}
    plan = []
    for at, key in steps:
        when = minute(at, "The time of a step")
        if not repo.start <= when <= repo.end:
            raise Problem(f"{at} is outside the traffic export ({clock(repo.start * 60)} to {clock(repo.end * 60)})")
        if key == "revert":
            if not base:
                raise Problem("There is no earlier version of the files to go back to")
            target = read_repo(base)
            if target.problems:
                raise Problem(f"The earlier version cannot be read: {target.problems[0]}")
        else:
            f = options.get(key)
            if f is None:
                raise Problem("That fix is not known")
            if f.why_not or not f.files:
                raise Problem(f"{f.title}: {f.why_not or 'not possible with these files'}")
            target = read_repo(f.files)
        plan.append((when, key, target))
    r, idle = run(repo, traffic, plan), run(repo, traffic)
    out = show_replay(r)
    out["steps"] = [s | {"text": step_text(s, repo, r)} for s in r.steps]
    out["recovered_at"] = r.recovered_at
    out["failures"] = [f"{name} was due at {j.planned} and did not finish." for name, j in r.jobs.items() if j.failed]
    out["lost"] = round(sum(t.lost for t in r.services.values()))
    out["lost_idle"] = round(sum(t.lost for t in idle.services.values()))
    return out


def step_text(s: dict, repo: Repo, r: Result) -> str:
    who = s["rollout"]
    parts = []
    if s["restart"]:
        parts.append(f"The primary restarts. For {repo.db.restart_seconds} seconds nobody has a connection.")
    if who and s["finished"]:
        parts.append(f"{who} is fully replaced at {s['finished']}.")
    elif who and s.get("replaced"):
        parts.append(f"The rollout of {who} was not finished when the next step began.")
    elif who:
        parts.append(f"The rollout of {who} hangs to the end of the replay. Its new pods need connections before the "
                     "old pods may go, and the old pods hold them.")
    elif not s["restart"]:
        parts.append("Takes effect at the next check of the autoscaler, 15 seconds or less.")
    return " ".join(parts)
