"""Release rollout simulator for a hosted desktop service: on-premises hosts and
session broker, plus one exit gateway in the cloud. No model here."""
from __future__ import annotations

import random

STEP = 15
SLOTS = 12
PATCH_MIN = 45
HOSTS = [f"esx-{n:02d}" for n in range(1, 9)]
TENANTS = ["Harbor desk", "Kestrel unit", "Northfield team", "Lantern group"]
OLD, NEW = "4.1", "4.2"
STARTS = {"06:00": 360, "18:00": 1080, "22:00": 1320}
# New sessions per hour, by hour of day.
ARRIVALS = [2, 1, 1, 1, 2, 4, 8, 14, 18, 20, 20, 18, 16, 18, 18, 16, 14, 10, 8, 7, 6, 5, 4, 3]


def seed_sessions() -> list[dict]:
    """Sessions already running when the window opens: minutes left, per host."""
    rng = random.Random(7)
    out = []
    for i, host in enumerate(HOSTS):
        for _ in range([9, 7, 11, 6, 8, 10, 5, 7][i]):
            left = rng.choice([30, 45, 60, 90, 120, 150, 180, 240])
            if host == "esx-03" and len(out) % 9 == 0:
                left = 600
            out.append({"host": host, "tenant": rng.choice(TENANTS), "left": left})
    return out


def clock(minute: int) -> str:
    return f"{minute // 60 % 24:02d}:{minute % 60:02d}"


def arrivals_in(minute: int) -> int:
    hour, quarter = minute // 60 % 24, minute % 60 // STEP
    per_hour = ARRIVALS[hour]
    return (per_hour * (quarter + 1)) // 4 - (per_hour * quarter) // 4


def rollout(start: str = "22:00", hours: int = 8, parallel: int = 2, spare: int = 1,
            order: str = "safe") -> dict:
    safe = order == "safe"
    begin, steps = STARTS[start], hours * 60 // STEP
    rng = random.Random(11)
    sessions = seed_sessions()
    hosts = {h: {"state": "waiting", "cordon": None, "patch": None, "done": None} for h in HOSTS}
    # "Ticket" order: broker first, gateway last, hosts rebooted without draining.
    component_at = ({"gateway": 0, "broker": 30} if safe else {"broker": 0, "gateway": 120})
    version = {"gateway": OLD, "broker": OLD}
    events, violations, series = [], [], []
    dropped: dict[str, int] = {}
    refused = 0

    for i in range(steps):
        t = i * STEP
        for name, at in component_at.items():
            if t == at:
                version[name] = NEW
                events.append({"at": clock(begin + t), "text": f"{'Cloud exit gateway' if name == 'gateway' else 'On-premises session broker'} upgraded to {NEW}"})
        if version["broker"] == NEW and version["gateway"] == OLD and not violations:
            violations.append({"at": clock(begin + t), "text": f"Broker {NEW} is talking to gateway {OLD}. A gateway accepts its own version and one older, not newer, so new sessions cannot get an exit address."})
        skewed = version["broker"] == NEW and version["gateway"] == OLD

        for h, s in hosts.items():
            if s["state"] == "patching" and t >= s["patch"] + PATCH_MIN:
                s["state"], s["done"] = "done", t
                events.append({"at": clock(begin + t), "text": f"{h} back in service with desktop image {NEW}"})
            if s["state"] == "draining" and not any(x["host"] == h for x in sessions):
                s["state"], s["patch"] = "patching", t

        ready = t >= component_at["broker"] + STEP if safe else True
        busy = [h for h in HOSTS if hosts[h]["state"] in ("draining", "patching")]
        waiting = [h for h in HOSTS if hosts[h]["state"] == "waiting"]
        waiting.sort(key=lambda h: max((x["left"] for x in sessions if x["host"] == h), default=0))
        for h in waiting:
            if not ready or len(busy) >= parallel:
                break
            here = [x for x in sessions if x["host"] == h]
            drain = max((x["left"] for x in here), default=0)
            if safe:
                if t + drain + PATCH_MIN > hours * 60:
                    continue
                open_hosts = len(HOSTS) - len(busy) - 1
                load = len(sessions) - len(here)
                ahead = max(sum(arrivals_in(begin + t + k) for k in range(0, n, STEP))
                            for n in (STEP, 120))
                if (open_hosts - spare) * SLOTS < load + ahead:
                    continue
                hosts[h].update(state="draining", cordon=t)
                if not here:
                    hosts[h].update(state="patching", patch=t)
            else:
                for x in here:
                    dropped[x["tenant"]] = dropped.get(x["tenant"], 0) + 1
                sessions = [x for x in sessions if x["host"] != h]
                if here:
                    violations.append({"at": clock(begin + t), "text": f"{h} rebooted with {len(here)} live sessions on it."})
                hosts[h].update(state="patching", cordon=t, patch=t)
            busy.append(h)
            events.append({"at": clock(begin + t), "text": f"{h} takes no new sessions; {len(here)} still running"})

        free = {h: SLOTS - sum(x["host"] == h for x in sessions)
                for h in HOSTS if hosts[h]["state"] in ("waiting", "done")}
        for _ in range(arrivals_in(begin + t)):
            target = max(free, key=lambda h: (free[h] > 0, hosts[h]["state"] == "done", free[h]), default=None)
            if skewed or target is None or free[target] <= 0:
                refused += 1
                continue
            free[target] -= 1
            sessions.append({"host": target, "tenant": rng.choice(TENANTS),
                             "left": rng.choice([30, 60, 90, 120, 180])})

        series.append({"at": clock(begin + t), "live": len(sessions),
                       "capacity": SLOTS * sum(hosts[h]["state"] in ("waiting", "done") for h in HOSTS),
                       "states": {h: hosts[h]["state"] for h in HOSTS}})
        for x in sessions:
            x["left"] -= STEP
        sessions = [x for x in sessions if x["left"] > 0]

    deferred = []
    for h, s in hosts.items():
        if s["state"] != "done":
            longest = max((x["left"] for x in sessions if x["host"] == h), default=0)
            if s["state"] == "waiting":
                why = (f"a session on it runs {longest // 60} h {longest % 60} min past the window" if longest
                       else "taking it out would have left too little room for new sessions, or the window ran out")
            else:
                why = "still in work when the window closed"
            deferred.append({"host": h, "why": why})

    done = sum(s["state"] == "done" for s in hosts.values())
    summary = {"hosts_done": done, "hosts_total": len(HOSTS), "dropped": sum(dropped.values()),
               "refused": refused, "version_faults": sum("Broker" in v["text"] for v in violations),
               "peak_live": max(p["live"] for p in series),
               "start": start, "end": clock(begin + hours * 60), "order": order}
    summary["verdict"] = ("ready" if not (summary["dropped"] or refused or violations or deferred)
                          else "ready, with hosts carried over" if not (summary["dropped"] or refused or violations)
                          else "not safe to run")
    return {"summary": summary, "series": series, "events": events, "violations": violations,
            "deferred": deferred, "dropped_by_tenant": dropped}
