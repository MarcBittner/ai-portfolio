"""Invented work products for two releases of an automated driving feature."""


def item(i, kind, title, asil="QM", owner="", reviewer="", rev=1, result="", build=""):
    return {"id": i, "kind": kind, "title": title, "asil": asil, "owner": owner, "reviewer": reviewer,
            "rev": rev, "result": result, "build": build}


def chain(n, asil, prod, sys_, swr, design, unit, case, build, owner="eng-a", reviewer="eng-b"):
    ids = [f"PRD-{n}", f"SYS-{n}", f"SWR-{n}", f"DES-{n}", f"UNIT-{n}", f"TC-{n}"]
    kinds = ["product", "system", "software", "design", "code", "test"]
    titles = [prod, sys_, swr, design, unit, case]
    items = [item(i, k, t, asil, owner, reviewer) for i, k, t in zip(ids, kinds, titles, strict=True)]
    items[-1].update(result="pass", build=build)
    pairs = [(ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[3]), (ids[3], ids[4]), (ids[2], ids[5])]
    return items, [{"up": a, "down": b, "seen_rev": 1} for a, b in pairs]


def release(title, team, build, chains, extra_items=()):
    items, links = [], []
    for i, ln in chains:
        items += i
        links += ln
    return {"title": title, "team": team, "build": build, "items": items + list(extra_items), "links": links}


def braking():
    b = "4.2.0-rc3"
    r = release("Highway braking 4.2", "Braking and motion control", b, [
        chain(10, "D", "Stop safely behind a stopped vehicle on the highway",
              "Begin braking within 250 ms of a confirmed obstacle in lane",
              "Issue a brake request within 120 ms of obstacle confirmation",
              "Brake arbiter state machine", "brake_arbiter.cpp", "Stopped-vehicle scenario, dry road", b),
        chain(20, "D", "Keep a safe following distance under full load",
              "Plan stopping distance for 36 000 kg gross weight on a 3 percent downgrade",
              "Compute required deceleration from measured mass and road grade",
              "Stopping distance model", "stop_distance.cpp", "Loaded downgrade scenario", b),
        chain(30, "C", "Fall back to a controlled stop when braking degrades",
              "Detect loss of one brake circuit and command a minimal risk manoeuvre",
              "Monitor brake pressure feedback at 100 Hz and raise a degraded mode",
              "Brake health monitor", "brake_health.cpp", "Circuit loss fault injection", b),
        chain(40, "B", "Record what the truck did before a hard stop",
              "Keep 30 s of braking signals around every hard stop",
              "Write brake signals to the event recorder ring buffer",
              "Event recorder interface", "event_log.cpp", "Recorder content after hard stop", b),
    ], [
        item("SYS-50", "system", "Warn following traffic during an automated stop", "B", "eng-c", "eng-a"),
        item("PRD-50", "product", "Make an automated stop visible to other road users", "B", "eng-c", "eng-a"),
        item("ANM-7", "anomaly", "Brake health monitor missed a slow pressure leak on the bench", "C", "eng-d"),
    ])
    r["links"].append({"up": "PRD-50", "down": "SYS-50", "seen_rev": 1})
    r["links"].append({"up": "TC-30", "down": "ANM-7", "seen_rev": 1})
    by = {i["id"]: i for i in r["items"]}
    by["ANM-7"]["result"] = "open"
    by["TC-30"]["result"] = "fail"
    by["TC-10"]["build"] = "4.2.0-rc1"
    by["UNIT-10"]["reviewer"] = by["UNIT-10"]["owner"]
    by["DES-40"]["reviewer"] = ""
    by["SYS-20"].update(rev=2, title="Plan stopping distance for 40 000 kg gross weight on a 6 percent downgrade")
    return r


def lane_keeping():
    b = "2.7.1-rc1"
    return release("Lane keeping 2.7.1", "Lateral control", b, [
        chain(60, "C", "Hold the truck in its lane through highway curves",
              "Keep lateral error under 0.3 m at highway speed",
              "Correct steering angle from lane estimate every 20 ms",
              "Lateral controller", "lane_keep.cpp", "Curve tracking scenario", b),
        chain(70, "B", "Hand over cleanly when lane markings disappear",
              "Report low lane confidence within 500 ms",
              "Publish lane confidence with every estimate",
              "Lane confidence estimator", "lane_conf.cpp", "Faded markings replay", b),
    ])


RELEASES = {"braking-4.2": braking(), "lane-keeping-2.7.1": lane_keeping()}
