"""The load run: the same scheduler and the same session rule on a simulated clock."""
import heapq
import json
from functools import lru_cache

from . import prices, reader
from .data import conversations, scenarios
from .decide import NAMES, Session
from .scheduler import Scheduler

LEVELS = (50, 300, 1000, 2000)
ARRIVE_FOR_S = 180
KILL_AT_S = 90


def results_for(request: dict, scenario: dict) -> dict:
    reading = reader.parse(reader.recorded()[request["id"]], request, reader.RECORDED)
    return scenario["made_up"] | {"pressure": reader.pressure_result(reading),
                                  "consent": reader.consent_result(reading, request)}


@lru_cache(maxsize=len(LEVELS))
def run(level: int) -> dict:
    scen, requests = scenarios(), conversations()["requests"]
    # A session is a short conversation, so the made-up check times of the live run are spread over it.
    stretch = prices.TALK_SECONDS / 4
    deadline = scen["deadline_s"]
    results = {r["id"]: results_for(r, scen["requests"][r["id"]]) for r in requests}

    def verdict_of(rid):
        s, after = Session(), scen["requests"][rid]["after_s"]
        for name in sorted((n for n in NAMES if after.get(n) is not None), key=after.get):
            s.answer(name, results[rid][name])
        ended = max((after[n] for n in s.answers), default=deadline) if s.verdict else deadline
        return s.expire(), stretch * ended

    expected = {r["id"]: verdict_of(r["id"]) for r in requests}
    mean_s = sum(seconds for _, seconds in expected.values()) / len(expected)
    sched = Scheduler(session_s=mean_s)

    events: list = []  # (time, order, kind, session, generation, check)
    order = 0

    def push(at, kind, sid=None, gen=0, name=None):
        nonlocal order
        order += 1
        heapq.heappush(events, (at, order, kind, sid, gen, name))

    total = int(level / mean_s * ARRIVE_FOR_S)
    for sid in range(total):
        push(sid * ARRIVE_FOR_S / total, "arrive", sid)
    for t in range(1, ARRIVE_FOR_S + 120):
        push(t, "tick")
    push(KILL_AT_S + 0.5, "kill")

    stored: dict[int, str] = {}  # what survives a server: the answers so far
    live: dict[int, Session] = {}
    gen: dict[int, int] = {}
    arrived_at, told, waits = {}, {}, []
    counts = {"served": 0, "turned_away": 0, "told_to_wait": 0, "moved": 0, "answers_kept": 0, "asked_again": 0,
              "waited_longer_than_told": 0}
    by_request = {r["id"]: {} for r in requests}
    server_seconds = last = fullest = peak = most_open = 0.0
    turned_away_late = 0
    open_late: list[int] = []

    def begin(sid, now):
        """Start a session, or carry a moved one on: only unanswered checks are asked."""
        if sid not in stored:
            waits.append(now - arrived_at[sid])
            if sid in told:
                counts["waited_longer_than_told"] += now - arrived_at[sid] > told[sid] + 1  # servers tick once a second
        session = Session.restore(json.loads(stored[sid])) if sid in stored else Session()
        live[sid] = session
        stored[sid] = json.dumps(session.state())
        gen[sid] = gen.get(sid, 0) + 1
        rid = requests[sid % len(requests)]["id"]
        for name in session.pending():
            after = scen["requests"][rid]["after_s"].get(name)
            if after is not None:
                push(now + stretch * after, "answer", sid, gen[sid], name)
        push(now + stretch * deadline, "deadline", sid, gen[sid])

    def end(sid, now):
        rid = requests[sid % len(requests)]["id"]
        verdict = live.pop(sid).verdict
        counts["served"] += 1
        by_request[rid][verdict] = by_request[rid].get(verdict, 0) + 1
        gen[sid] += 1
        for nxt in sched.finish(sid, now):
            begin(nxt, now)

    while events:
        now, _, kind, sid, g, name = heapq.heappop(events)
        server_seconds += len(sched.servers) * (now - last)
        last = now
        if kind == "tick" and 120 < now <= ARRIVE_FOR_S:
            open_late.append(len(sched.placed))
        if kind == "arrive":
            arrived_at[sid] = now
            what, wait = sched.arrive(sid, now)
            if what == "started":
                begin(sid, now)
            elif what == "waiting":
                counts["told_to_wait"] += 1
                told[sid] = wait
            else:
                counts["turned_away"] += 1
                turned_away_late += now > 60
        elif kind == "tick":
            for nxt in sched.tick(now):
                begin(nxt, now)
        elif kind == "kill":
            busiest = max(sched.servers.values(), key=lambda s: (len(s.sessions), -s.number)).number
            lost = sorted(sched.servers[busiest].sessions)
            for s in lost:
                live.pop(s)
                gen[s] += 1  # whatever the dead server was still waiting for is dropped
                counts["moved"] += 1
                counts["answers_kept"] += len(Session.restore(json.loads(stored[s])).answers)
            sched.kill(busiest, now)
            for s in lost:
                if s in sched.placed:
                    begin(s, now)
        elif sid in live and g == gen[sid]:
            session = live[sid]
            if kind == "answer":
                counts["asked_again"] += name in json.loads(stored[sid])["answers"]
                session.answer(name, results[requests[sid % len(requests)]["id"]][name])
            else:
                session.expire()
            stored[sid] = json.dumps(session.state())
            if session.verdict:
                end(sid, now)
        fullest = max(fullest, max((len(s.sessions) for s in sched.servers.values()), default=0))
        peak = max(peak, len(sched.servers))
        most_open = max(most_open, len(sched.placed))

    waits.sort()
    return {
        "level": level, "arrived": total, **counts,
        "dropped_half_way": total - counts["served"] - counts["turned_away"],
        "most_open": int(most_open),
        "turned_away_late": turned_away_late, "open_last_minute": round(sum(open_late) / len(open_late)),
        "most_places": (sched.max - 1) * sched.per_server, "max_servers": sched.max,
        "wait_middle_s": round(waits[len(waits) // 2], 1), "wait_slow_s": round(waits[int(len(waits) * 0.95)], 1),
        "wait_longest_s": round(waits[-1], 1),
        "waited": sum(w > 0 for w in waits),
        "servers_at_start": sched.min, "servers_added": sched.started_servers, "servers_peak": int(peak),
        "servers_switched_off": sched.switched_off, "switched_off_with_sessions": sched.switched_off_with_sessions,
        "places_per_server": sched.per_server, "fullest_server": int(fullest), "boot_s": sched.boot_s,
        "max_wait_s": sched.max_wait_s, "arrive_for_s": ARRIVE_FOR_S, "mean_session_s": round(mean_s, 1),
        "cost": prices.cost(server_seconds, counts["served"]),
        "by_request": {r["id"]: {"title": scen["requests"][r["id"]]["title"], "verdict": expected[r["id"]][0],
                                 "sessions": sum(by_request[r["id"]].values()),
                                 "other_verdicts": sum(n for v, n in by_request[r["id"]].items()
                                                       if v != expected[r["id"]][0])}
                       for r in requests},
    }
