"""Rolls a release out to remote stations over links that drop, minute by minute. All data is made up."""
from __future__ import annotations

HORIZON = 240
INSTALL = 3
REVERT = 2
DOWNLOAD = 2

# outages and field operations are (from, to) minutes after the rollout starts
STATIONS = [
    {"id": "north-ridge", "kind": "ground generator", "outages": [], "busy": [], "cred_expires": 600},
    {"id": "juniper-flat", "kind": "radar trailer", "outages": [(4, 9)], "busy": [], "cred_expires": 600},
    {"id": "cold-spring", "kind": "drone launch site", "outages": [], "busy": [(0, 35)], "cred_expires": 600},
    {"id": "sawtooth", "kind": "weather mast", "outages": [(8, 55)], "busy": [], "cred_expires": 600},
    {"id": "basin-east", "kind": "ground generator", "outages": [(0, 70)], "busy": [], "cred_expires": 45},
    {"id": "high-camp", "kind": "drone launch site", "outages": [], "busy": [], "cred_expires": 600, "storm_at_install": 20},
]

RELEASES = {
    "good": "A sound update",
    "crash": "Service crashes after install",
    "cutoff": "Changes network settings and cuts the station off",
}

OUTCOMES = {
    "updated": "Updated and confirmed",
    "reverted": "Put the old version back by itself",
    "rolled_back": "Rolled back by the control desk",
    "stranded": "Cut off: somebody has to drive there",
    "broken": "Still broken",
    "credential": "Not started: credential expired",
    "offline": "Not started: never reachable in a free moment",
    "halted": "Not started: rollout halted",
}


def _within(spans, t: int) -> bool:
    return any(a <= t < b for a, b in spans)


def _station(s: dict, start: int, release: str, window: int, guard: bool, respect: bool) -> dict:
    events: list[list] = []

    def log(t: int, text: str) -> None:
        events.append([t, text])

    outages = list(s["outages"])

    def up(t: int) -> bool:
        return not _within(outages, t)

    def done(outcome: str, t: int, version: str, broken: int = 0) -> dict:
        return {"id": s["id"], "kind": s["kind"], "outcome": outcome, "label": OUTCOMES[outcome],
                "finished": t, "version": version, "minutes_broken": broken, "events": events}

    t = start
    waited = set()
    while t < HORIZON and (not up(t) or (respect and _within(s["busy"], t))):
        why = "link down" if not up(t) else "field operation running"
        if why not in waited:
            waited.add(why)
            log(t, f"Waiting: {why}")
        t += 1
    if t >= HORIZON:
        return done("offline", HORIZON, "old")
    if t >= s["cred_expires"]:
        log(t, f"Refused: its credential expired at minute {s['cred_expires']}")
        return done("credential", t, "old")
    if _within(s["busy"], t):
        log(t, "Installing during a field operation")
    log(t, "Downloading the signed package")
    t += DOWNLOAD
    while t < HORIZON and not up(t):
        t += 1
    installed = t + INSTALL
    log(t, "Installing; old version kept beside the new one")
    if storm := s.get("storm_at_install"):
        outages.append((t + 1, t + 1 + storm))
        log(t + 1, f"A storm takes the link down for {storm} min")
    healthy = release == "good"
    cut = release == "cutoff"
    log(installed, "Health check passed" if healthy else ("Network settings changed; link lost" if cut else "Health check failed: service crashes"))

    def reachable(m: int) -> bool:
        return up(m) and not cut

    if guard:
        deadline = installed + window
        if healthy:
            for m in range(installed, deadline + 1):
                if reachable(m):
                    log(m, "Control desk confirmed the new version")
                    return done("updated", m, "new")
        log(deadline, f"No confirmation in {window} min: putting the old version back, no link needed")
        return done("reverted", deadline + REVERT, "old", 0 if healthy else deadline + REVERT - installed)

    for m in range(installed, HORIZON):
        if reachable(m):
            if healthy:
                log(m, "Control desk confirmed the new version")
                return done("updated", m, "new")
            log(m, "Control desk saw the failure and sent a rollback")
            return done("rolled_back", m + REVERT, "old", m + REVERT - installed)
    if cut:
        log(installed, "Nothing on the station undoes this, and nobody can reach it")
        return done("stranded", installed + window, "new", HORIZON - installed)
    if healthy:
        log(HORIZON, "Running the new version; the desk has not heard from it")
        return done("updated", HORIZON, "new")
    return done("broken", installed + window, "new", HORIZON - installed)


def rollout(release: str = "cutoff", wave: int = 2, window: int = 10, guard: bool = True,
            respect: bool = True, halt: bool = True) -> dict:
    if release not in RELEASES:
        raise ValueError(f"release: choose one of {', '.join(RELEASES)}")
    if not 1 <= wave <= len(STATIONS):
        raise ValueError(f"wave: a whole number from 1 to {len(STATIONS)}")
    if not 1 <= window <= 120:
        raise ValueError("window: minutes from 1 to 120")
    results: list[dict] = []
    start = 0
    stopped = None
    for i in range(0, len(STATIONS), wave):
        group = STATIONS[i:i + wave]
        number = i // wave + 1
        if stopped:
            for s in group:
                results.append({"id": s["id"], "kind": s["kind"], "outcome": "halted", "label": OUTCOMES["halted"],
                                "finished": start, "version": "old", "minutes_broken": 0, "wave": number,
                                "events": [[start, stopped]]})
            continue
        done = [_station(s, start, release, window, guard, respect) | {"wave": number} for s in group]
        results += done
        start = max(r["finished"] for r in done)
        failed = [r["id"] for r in done if r["outcome"] in ("reverted", "rolled_back", "stranded", "broken")]
        if halt and failed:
            stopped = f"Halted after wave {number}: {', '.join(failed)} did not confirm"
    count = {k: sum(r["outcome"] == k for r in results) for k in OUTCOMES}
    return {"release": RELEASES[release], "stations": results, "count": count, "halted": stopped,
            "minutes_broken": sum(r["minutes_broken"] for r in results),
            "site_visits": count["stranded"], "next": _next(release, results, window)}


def _next(release: str, results: list[dict], window: int) -> list[str]:
    def ids(k: str) -> str:
        return ", ".join(r["id"] for r in results if r["outcome"] == k)

    out = []
    if ids("stranded"):
        out.append(f"Send a person to {ids('stranded')}. Turn on self-revert before the next rollout.")
    if ids("broken"):
        out.append(f"Roll back {ids('broken')} as soon as the link returns.")
    if ids("credential"):
        out.append(f"Issue a new short-lived credential to {ids('credential')}, then retry.")
    if ids("offline"):
        out.append(f"Retry {ids('offline')} when its link or schedule frees up.")
    if release == "good" and ids("reverted"):
        out.append(f"{ids('reverted')} reverted a sound update: its link was down longer than the {window} min window. Retry, or widen the window.")
    elif release != "good" and any(r["outcome"] in ("reverted", "rolled_back", "stranded", "broken") for r in results):
        out.append("Withdraw this release and fix it before any other station gets it.")
    return out or ["Nothing to do: every station runs the new version."]
