"""A hunt starts from a hypothesis, fans out into independent steps and merges what they find."""

import time
from concurrent.futures import ThreadPoolExecutor

from .graph import Baseline, learn
from .world import DAYS, EVENTS, INTRUSION, USERS, WINDOW_START, Event, team_of

ALERT_SCORE = 5

HYPOTHESES = {
    "collection": {
        "title": "A valid account is collecting data it never normally touches",
        "steps": ["new_access", "peers", "hours", "volume"],
        "words": ["collect", "data", "touch", "stolen", "insider", "access", "steal", "credential", "session"],
    },
    "location": {
        "title": "An account is signing in from somewhere it never has",
        "steps": ["location", "new_access", "peers", "hours"],
        "words": ["country", "travel", "location", "sign", "login", "geo", "abroad", "vpn"],
    },
    "exfil": {
        "title": "Someone is moving far more data than is normal for them",
        "steps": ["volume", "hours", "new_access", "peers"],
        "words": ["exfil", "volume", "bulk", "download", "upload", "archive", "large", "much"],
    },
}


def match_hypothesis(text: str) -> str | None:
    low = text.lower()
    scored = {k: sum(w in low for w in h["words"]) for k, h in HYPOTHESES.items()}
    best = max(scored, key=scored.get)
    return best if scored[best] else None


def _signal(kind, points, text, events):
    return {"kind": kind, "points": points, "text": text, "events": [e.id for e in events][:6]}


def _new_edges(base: Baseline, mine: list[Event]) -> dict:
    found: dict = {}
    for e in mine:
        if e.action != "login" and not base.knows(e.user, e.action, e.target):
            found.setdefault((e.action, e.target), []).append(e)
    return found


def _team_new(base: Baseline, window: dict) -> dict:
    """(team, action, target) -> the people who all started doing it in this window."""
    out: dict = {}
    for user, events in window.items():
        for key in _new_edges(base, events):
            out.setdefault((team_of(user), *key), set()).add(user)
    return out


def _teammates(base: Baseline, user: str, key: tuple, team_new: dict) -> list[str]:
    return base.peers_with(user, *key) or sorted(team_new.get((team_of(user), *key), set()) - {user})


def step_new_access(base, user, mine, team_new):
    new = _new_edges(base, mine)
    unexplained = [(k, v) for k, v in new.items() if not _teammates(base, user, k, team_new)]
    return [_signal("new_access", min(3 + len(unexplained) - 1, 4),
                    "First time ever, for this person and their whole team: " + ", ".join(sorted(t for (_, t), _ in unexplained)),
                    [e for _, v in unexplained for e in v])] if unexplained else []


def step_peers(base, user, mine, team_new):
    out = []
    for key, events in _new_edges(base, mine).items():
        who = _teammates(base, user, key, team_new)
        if who:
            out.append(_signal("explained_by_peers", 0, f"New for {user}, but normal for the team: {key[1]} (also {', '.join(who)})", events))
    return out


def step_hours(base, user, mine):
    odd = [e for e in mine if not base.usual_hour(user, e.hour)]
    if not odd:
        return []
    hours = ", ".join(f"{h:02d}:00" for h in sorted({e.hour for e in odd}))
    return [_signal("odd_hours", 2, f"Active at {hours}, outside every hour seen in their baseline", odd)]


def step_volume(base, user, mine):
    per_day: dict = {}
    for e in mine:
        per_day.setdefault(e.day, []).append(e)
    peak = base.peak_mb(user)
    day, events = max(per_day.items(), key=lambda kv: sum(e.mb for e in kv[1]), default=(0, []))
    total = sum(e.mb for e in events)
    if not peak or total <= 3 * peak:
        return []
    big = sorted(events, key=lambda e: -e.mb)
    return [_signal("volume", 2, f"{total} MB on day {day}, {total / peak:.1f}x their own busiest baseline day ({peak} MB)", big)]


def step_location(base, user, mine):
    new = [e for e in mine if e.country not in base.countries[user]]
    if not new:
        return []
    same_device = all(e.device in base.devices[user] for e in new)
    note = "on their usual device" if same_device else "on a device never seen before"
    return [_signal("new_country", 1 if same_device else 3, f"First activity from {new[0].country}, {note}", new)]


STEPS = {
    "new_access": ("What did they touch for the first time?", step_new_access),
    "peers": ("Does the rest of their team do the same?", step_peers),
    "hours": ("Are these their usual hours?", step_hours),
    "volume": ("Is this their usual amount of data?", step_volume),
    "location": ("Is this where they usually are?", step_location),
}


def run(hypothesis: str, accepted: frozenset = frozenset()) -> dict:
    base = learn(EVENTS, WINDOW_START, accepted)
    window = {u: [] if u in accepted else [e for e in EVENTS if e.user == u and e.day >= WINDOW_START] for u in USERS}
    team_new = _team_new(base, window)

    def one(step_id):
        label, fn = STEPS[step_id]
        started = time.perf_counter()
        found = {}
        for u in USERS:
            sig = fn(base, u, window[u], team_new) if step_id in ("new_access", "peers") else fn(base, u, window[u])
            if sig:
                found[u] = sig
        return {"id": step_id, "question": label, "users_hit": sorted(found), "ms": round((time.perf_counter() - started) * 1000, 1)}, found

    chosen = HYPOTHESES[hypothesis]["steps"]
    with ThreadPoolExecutor(max_workers=len(chosen)) as pool:
        results = list(pool.map(one, chosen))

    merged: dict = {}
    for _, found in results:
        for user, signals in found.items():
            merged.setdefault(user, []).extend(signals)

    findings = []
    for user, signals in merged.items():
        score = sum(s["points"] for s in signals)
        verdict = "hunt lead" if score >= ALERT_SCORE else "explained" if any(s["kind"] == "explained_by_peers" for s in signals) else "weak"
        findings.append({"user": user, "team": team_of(user), "score": score, "verdict": verdict, "signals": signals})
    findings.sort(key=lambda f: (-f["score"], f["user"]))
    return {"hypothesis": hypothesis, "title": HYPOTHESES[hypothesis]["title"], "steps": [s for s, _ in results], "findings": findings,
            "baseline": {"days": WINDOW_START - 1, "edges": len(base.edges), "events": len(EVENTS)}}


def graph_for(user: str, accepted: frozenset = frozenset()) -> list[dict]:
    base = learn(EVENTS, WINDOW_START, accepted)
    team_new = _team_new(base, {u: [e for e in EVENTS if e.user == u and e.day >= WINDOW_START] for u in USERS if u not in accepted})
    out: dict = {}
    for e in EVENTS:
        if e.user != user or e.action == "login":
            continue
        key = (e.action, e.target)
        status = "usual" if base.knows(user, *key) else "team" if _teammates(base, user, key, team_new) else "new"
        node = out.setdefault(key, {"target": e.target, "action": e.action, "status": status, "count": 0})
        node["count"] += 1
    return sorted(out.values(), key=lambda n: (n["status"], n["target"]))


def backtest(first_day: int = 8) -> dict:
    """Replay every user-day against a baseline that only knows earlier days."""
    naive, tuned = set(), set()
    checked = 0
    for day in range(first_day, DAYS + 1):
        base = learn(EVENTS, day)
        today = {u: [e for e in EVENTS if e.user == u and e.day == day] for u in USERS}
        team_new = _team_new(base, today)
        for user, mine in today.items():
            checked += 1
            if _new_edges(base, mine) or any(e.country not in base.countries[user] for e in mine):
                naive.add((user, day))
            signals = step_new_access(base, user, mine, team_new) + step_hours(base, user, mine) + step_volume(base, user, mine)
            score = sum(s["points"] for s in signals)
            if score >= ALERT_SCORE:
                tuned.add((user, day))

    def grade(alerts):
        return {"alerts": len(alerts), "caught": len(alerts & INTRUSION), "false_alarms": len(alerts - INTRUSION),
                "missed": len(INTRUSION - alerts)}

    return {"user_days": checked, "naive": grade(naive), "behavioral": grade(tuned),
            "false_alarm_days": [f"{u} day {d}" for u, d in sorted(naive - INTRUSION, key=lambda x: x[1])][:8]}


def detection(finding: dict) -> str:
    kinds = {s["kind"] for s in finding["signals"]}
    lines = ["title: Valid account collecting data outside its own and its team's behavior",
             f"origin: hunt lead on {finding['user']} ({finding['team']})",
             "window: 1 day, per identity", "baseline: everything before that day, re-learned daily", f"alert_when_score_at_least: {ALERT_SCORE}",
             "signals:"]
    if "new_access" in kinds:
        lines.append("  - first_access_by_identity_and_team: 3  # +1 for a second such resource")
    if "odd_hours" in kinds:
        lines.append("  - hour_never_seen_for_identity: 2")
    if "volume" in kinds:
        lines.append("  - daily_bytes_over_3x_identity_peak: 2")
    lines.append("suppress: access a teammate already has in baseline")
    return "\n".join(lines)
