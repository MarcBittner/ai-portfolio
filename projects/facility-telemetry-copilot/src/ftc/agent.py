"""Investigation agent: read-only tools, explicit hypotheses with pass/fail criteria, cited conclusion."""
from __future__ import annotations

import re

from . import detect
from .generate import EQUIPMENT, hhmm
from .manuals import BY_ID
from .retrieve import search

LABELS = {
    "setpoint_change": "Pump speed setpoint changed during a commissioning step",
    "capacity_saturation": "UPS capacity saturation from commissioning energisation steps",
    "upstream_failure": "Upstream chiller trip (this unit is not at fault)",
    "planned_test": "Expected alarm during a scheduled load-bank test",
    "sensor_fault": "Faulty sensor reading (single-sample spike)",
    "condenser_fouling": "Condenser tube fouling (slow degradation)",
    "inconclusive": "No hypothesis fits the evidence",
}
PRIORITY = ["upstream_failure", "setpoint_change", "planned_test", "sensor_fault", "capacity_saturation",
            "condenser_fouling"]
MAX_RATE_C_PER_MIN = 2.0


def ts_id(tag: str, a: int, b: int) -> str:
    return f"ts:{tag}:{max(0, a)}-{b}"


class Ctx:
    def __init__(self, inc: dict):
        self.inc = inc
        self.tags = inc["tags"]
        self.alarm = inc["alarm"]
        self.atag = self.tags[self.alarm["tag"]]
        self.eq = self.atag["eq"]
        self.doc = EQUIPMENT[self.eq]["doc"]
        self.f = {t: detect.analyze(s["series"]) for t, s in self.tags.items()}
        self.af = self.f[self.alarm["tag"]]
        self.onset = self.af["onset"] if self.af["onset"] is not None else self.alarm["t"]
        self.upstream = EQUIPMENT[self.eq]["fed_by"]

    def own(self, kind: str | None = None):
        return [(t, s) for t, s in self.tags.items()
                if s["eq"] == self.eq and t != self.alarm["tag"] and (kind is None or s["kind"] == kind)]

    def anomalous(self, tag: str) -> bool:
        return self.f[tag]["shape"] != "normal"

    def events(self, eq=None, kind=None, lo=None, hi=None):
        return [e for e in self.inc["events"]
                if (eq is None or e["eq"] in (eq if isinstance(eq, list) else [eq]))
                and (kind is None or e["kind"] == kind) and (lo is None or e["t"] >= lo)
                and (hi is None or e["t"] <= hi)]


def _c(text, ok, required=True, ev=()):
    return {"text": text, "ok": bool(ok), "required": required, "evidence": list(ev)}


def h_setpoint(c: Ctx):
    f, o = c.af, c.onset
    ev = c.events(c.eq, "config_change", o - 5, o + 1)
    cmd = [t for t, _ in c.own("speed") if c.f[t]["shape"] == "step" and abs(c.f[t]["onset"] - o) <= 3]
    return [
        _c(f"alarm tag moved abruptly (shape: {f['shape']})", f["shape"] == "step",
           ev=[ts_id(c.alarm["tag"], o - 10, o + 10)]),
        _c(f"a configuration change on {c.eq} was logged within 5 min before onset ({hhmm(o)})", ev,
           ev=[f"ev:{e['n']}" for e in ev]),
        _c("the unit's own command tag stepped at the same moment", cmd, ev=[ts_id(t, o - 10, o + 10) for t in cmd]),
        _c("upstream equipment shows no anomaly", not any(c.anomalous(t) for t, s in c.tags.items()
                                                          if s["eq"] in c.upstream), False),
    ]


def h_saturation(c: Ctx):
    a, f, o = c.atag, c.af, c.alarm["t"]
    ev = c.events(c.eq, "energise", o - 40, o)
    peers = [(t, s) for t, s in c.tags.items() if s["kind"] == "load" and s["eq"] != c.eq
             and EQUIPMENT[s["eq"]]["doc"] == c.doc]
    others = [t for t, _ in c.own() if c.anomalous(t)]
    return [
        _c(f"load is above its limit ({a['hi']} {a['unit']}) and rising", a["kind"] == "load" and f["direction"] == "up"
           and f["shape"] in ("step", "drift") and c.alarm["value"] > (a["hi"] or 1e9),
           ev=[ts_id(c.alarm["tag"], 0, c.inc["now"])]),
        _c("load rose after row energisation steps in the 40 min before the alarm", ev, ev=[f"ev:{e['n']}" for e in ev]),
        _c("the unit's other readings (battery, input voltage) are normal", not others),
        _c("a partner unit has headroom", peers and all(c.tags[t]["series"][-1] < (c.tags[t]["hi"] or 1e9)
                                                        for t, _ in peers), False,
           [ts_id(t, 0, c.inc["now"]) for t, _ in peers]),
    ]


def h_upstream(c: Ctx):
    o = c.onset
    own_fans = [t for t, _ in c.own("speed")]
    trips = c.events(c.upstream, "trip", o - 15, o + 1)
    ups_tags = [t for t, s in c.tags.items() if s["eq"] in c.upstream and c.anomalous(t)]
    early = [t for t in ups_tags if c.f[t]["onset"] is not None and c.f[t]["onset"] <= o]
    inlet = [t for t, s in c.own() if "inlet" in s["desc"] and c.anomalous(t)]
    return [
        _c("the unit's own fan is normal", own_fans and not any(c.anomalous(t) for t in own_fans),
           ev=[ts_id(t, 0, c.inc["now"]) for t in own_fans]),
        _c("an upstream unit tripped shortly before onset", trips, ev=[f"ev:{e['n']}" for e in trips]),
        _c("upstream readings changed before this unit's did", early, ev=[ts_id(t, 0, c.inc["now"]) for t in early]),
        _c("the unit's water inlet is abnormal", inlet, False, [ts_id(t, 0, c.inc["now"]) for t in inlet]),
    ]


def h_planned(c: Ctx):
    t = c.alarm["t"]
    tests = [e for e in c.events(c.eq, "planned_test") if e["window"][0] <= t <= e["window"][1]]
    capped = [(tag, s) for tag, s in c.tags.items() if s["eq"] == c.eq and s["test_max"]]
    within = capped and all(max(s["series"]) <= s["test_max"] for _, s in capped)
    others_bad = [tag for tag, s in c.own() if detect.out_of_limit(s["series"], s["lo"], s["hi"])
                  and not s["test_max"]]
    return [
        _c(f"the alarm ({hhmm(t)}) falls inside an approved work order window", tests, ev=[f"ev:{e['n']}" for e in tests]),
        _c("readings stay within the runbook's expected test range", within,
           ev=[ts_id(tag, 0, c.inc["now"]) for tag, _ in capped] + ["man:GEN-2000/5.2"]),
        _c("no other reading on this unit is out of limit", not others_bad),
    ]


def h_sensor(c: Ctx):
    f, o = c.af, c.onset
    grp = [t for t, s in c.tags.items() if s["group"] and s["group"] == c.atag["group"] and t != c.alarm["tag"]]
    rest = [t for t, s in c.tags.items() if t != c.alarm["tag"] and t not in grp]
    return [
        _c("the alarm is a spike of at most 3 samples that is already gone", f["shape"] == "spike",
           ev=[ts_id(c.alarm["tag"], o - 8, o + 8)]),
        _c(f"the jump exceeds the physical limit of {MAX_RATE_C_PER_MIN} C per minute",
           f["shape"] == "spike" and f["jump"] > MAX_RATE_C_PER_MIN, ev=["man:SITE-OPS/3.2"]),
        _c("neighbouring sensors did not move", grp and not any(c.anomalous(t) for t in grp),
           ev=[ts_id(t, o - 8, o + 8) for t in grp]),
        _c("power and cooling readings did not move", not any(c.anomalous(t) for t in rest),
           ev=[ts_id(t, o - 8, o + 8) for t in rest]),
    ]


def h_fouling(c: Ctx):
    f, o = c.af, c.onset
    drifting = [t for t, _ in c.own() if c.f[t]["shape"] == "drift" and c.f[t]["direction"] == "up"]
    flows = [t for t, _ in c.own("flow")]
    quiet = not c.events(c.eq, None, o - 60, o + 5) or all(
        e["kind"] in ("info", "maintenance") for e in c.events(c.eq, None, o - 60, o + 5))
    return [
        _c(f"the alarm tag drifts up slowly (shape: {f['shape']})",
           f["shape"] == "drift" and f["direction"] == "up", ev=[ts_id(c.alarm["tag"], 0, c.inc["now"])]),
        _c("efficiency or approach readings drift the same way", len(drifting) >= 2,
           ev=[ts_id(t, 0, c.inc["now"]) for t in drifting]),
        _c("water flow is normal", flows and not any(c.anomalous(t) for t in flows),
           ev=[ts_id(t, 0, c.inc["now"]) for t in flows]),
        _c("no operator change on this unit in the hour before onset", quiet),
    ]


HYPOTHESES = {
    "setpoint_change": ("A setpoint was changed during commissioning", h_setpoint,
                        "{d} setpoint change configuration log commissioned value pump speed"),
    "capacity_saturation": ("Capacity saturation after energisation steps", h_saturation,
                            "load above 90 percent capacity saturation energisation step"),
    "upstream_failure": ("Upstream plant failure", h_upstream,
                         "supply air high chilled water valve fully open upstream chiller trip"),
    "planned_test": ("Expected alarm during planned work", h_planned,
                     "load-bank test expected exhaust temperature alarms work order window"),
    "sensor_fault": ("Sensor fault", h_sensor, "sensor plausibility single-sample spike sensor fault"),
    "condenser_fouling": ("Slow degradation (fouling)", h_fouling,
                          "condenser approach rising efficiency loss fouling kw per ton"),
}


def investigate(inc: dict) -> dict:
    c = Ctx(inc)
    steps: list[dict] = []

    def step(tool, args, summary, ev=()):
        steps.append({"n": len(steps) + 1, "tool": tool, "args": args, "summary": summary, "evidence": list(ev)})

    al = inc["alarm"]
    step("get_alarm", {}, f"{al['text']}. Series window ends {inc['now_time']}.", [ts_id(al["tag"], al["t"] - 15, inc["now"])])
    scope = sorted({c.eq, *c.upstream, *(s["eq"] for s in c.tags.values())})
    anomalous = [(t, c.f[t]) for t in c.tags if c.anomalous(t)]
    parts = [f"{t}: {f['shape']} {f['direction']} from {hhmm(f['onset'])} ({f['sigma']} sigma)" for t, f in anomalous]
    step("scan_tags", {"equipment": scope},
         f"{len(c.tags)} tags scanned on {', '.join(scope)}; {len(anomalous)} anomalous: "
         + ("; ".join(parts) or "none") + f"; {len(c.tags) - len(anomalous)} normal.",
         [ts_id(t, f["onset"] - 10, inc["now"]) for t, f in anomalous])
    af = c.af
    step("change_point", {"tag": al["tag"]},
         f"{al['tag']} is a {af['shape']} {af.get('direction', '')}: baseline {af['baseline']} {c.atag['unit']}, "
         f"onset {hhmm(c.onset)}" + (f", settles at {af['level']}" if af["shape"] in ("step", "drift") else
                                    f", peak {af.get('peak')} for {af['end'] - af['onset'] + 1} sample(s)")
         + ".", [ts_id(al["tag"], c.onset - 10, c.onset + 12)])
    near = [e for e in inc["events"] if c.onset - 60 <= e["t"] <= c.onset + 5]
    rel = [e for e in near if e["eq"] in scope or e["kind"] == "planned_test"]
    step("events_near", {"from": hhmm(c.onset - 60), "to": hhmm(c.onset + 5)},
         f"{len(near)} events; {len(rel)} on related equipment: "
         + ("; ".join(f"{e['time']} {e['eq']} {e['kind']}: {e['text']}" for e in rel) or "none"),
         [f"ev:{e['n']}" for e in rel])

    hyps = []
    for hid, (name, fn, q) in HYPOTHESES.items():
        crit = fn(c)
        supported = all(x["ok"] for x in crit if x["required"])
        hit = search(q.format(d=c.atag["desc"]), 1, c.doc)
        hyps.append({"id": hid, "name": name, "supported": supported,
                     "score": round(sum(x["ok"] for x in crit) / len(crit), 2), "criteria": crit,
                     "manual": hit[0]["id"] if hit else None})
    step("test_hypotheses", {"n": len(hyps)},
         "; ".join(f"{h['name']}: {'SUPPORTED' if h['supported'] else 'rejected'} "
                   f"({sum(x['ok'] for x in h['criteria'])}/{len(h['criteria'])})" for h in hyps),
         [e for h in hyps if h["supported"] for x in h["criteria"] for e in x["evidence"]])
    sup = sorted((h for h in hyps if h["supported"]), key=lambda h: (-h["score"], PRIORITY.index(h["id"])))
    win = sup[0] if sup else None
    if win:
        step("search_manual", {"query": HYPOTHESES[win["id"]][2].format(d=c.atag["desc"]), "doc": c.doc},
             f"top section {win['manual']}: {BY_ID[win['manual']]['title']}", [f"man:{win['manual']}"])
    else:
        step("search_manual", {"query": al["text"], "doc": c.doc}, "no hypothesis supported; nothing to retrieve", [])
    return _conclude(c, steps, hyps, win, sup)


def _conclude(c: Ctx, steps, hyps, win, sup) -> dict:
    inc = c.inc
    if not win:
        return {"incident": inc["id"], "seed": inc["seed"], "alarm": inc["alarm"], "steps": steps, "hypotheses": hyps,
                "conclusion": {"cause": "inconclusive", "label": LABELS["inconclusive"], "confidence": "none",
                               "text": "No hypothesis fits the evidence. Escalate to the on-call engineer; "
                                       "no automatic action is proposed.",
                               "entities": [c.eq], "evidence": [f"ts:{inc['alarm']['tag']}:0-{inc['now']}"]},
                "recommendation": {"section": None, "no_action": True, "actions": [], "text": "Escalate to on-call."}}
    sec = BY_ID[win["manual"]]
    culprit = c.upstream[0] if win["id"] == "upstream_failure" else c.eq
    ev = []
    for x in win["criteria"]:
        for e in x["evidence"]:
            if e not in ev:
                ev.append(e)
    ev.append(f"man:{sec['id']}")
    text = _explain(c, win["id"], culprit, sec)
    acts = [{"id": f"{inc['id']}:{a['kind']}", **a} for a in sec["actions"]]
    mutating = [a for a in acts if a["mutating"]]
    rec = {"section": sec["id"], "no_action": not mutating, "actions": acts,
           "text": (f"Per {sec['id']} ({sec['title']}): " + ("; ".join(a["title"] for a in acts)))
           if acts else f"No action. Per {sec['id']} ({sec['title']}) this is expected or not a plant condition."}
    return {"incident": inc["id"], "seed": inc["seed"], "alarm": inc["alarm"], "steps": steps, "hypotheses": hyps,
            "conclusion": {"cause": win["id"], "label": LABELS[win["id"]],
                           "confidence": "high" if len(sup) == 1 else "medium", "text": text,
                           "entities": sorted({c.eq, culprit}), "evidence": ev,
                           "also_supported": [h["id"] for h in sup[1:]]},
            "recommendation": rec}


def _explain(c: Ctx, cause: str, culprit: str, sec: dict) -> str:
    f, a, al = c.af, c.atag, c.alarm
    u = a["unit"]
    base = f"{al['tag']} left its baseline of {f['baseline']} {u} at {hhmm(c.onset)}"
    if cause == "setpoint_change":
        e = c.events(c.eq, "config_change", c.onset - 5, c.onset + 1)[0]
        return f"{base} ({f['direction']} {abs(f['shift'])} {u}) one minute after: {e['text']}."
    if cause == "capacity_saturation":
        n = len(c.events(c.eq, "energise", al["t"] - 40, al["t"]))
        return (f"{c.eq} load climbed from {f['baseline']} to {al['value']} {u} over {n} energisation steps "
                f"and is over the {a['hi']} {u} limit.")
    if cause == "upstream_failure":
        e = c.events(c.upstream, "trip", c.onset - 15, c.onset + 1)[0]
        return f"{c.eq} is healthy; {culprit} tripped at {e['time']} and chilled water to {c.eq} is warm: {base}."
    if cause == "planned_test":
        e = c.events(c.eq, "planned_test")[0]
        return (f"{base}; this is {e['text']}. Peak {max(a['series'])} {u} is under the expected test "
                f"maximum of {a['test_max']} {u}.")
    if cause == "sensor_fault":
        return (f"{al['tag']} jumped {f['jump']} {u} in one minute to {f['peak']} {u} and was back to normal "
                f"within {f['end'] - f['onset'] + 1} sample(s) while its neighbours stayed flat.")
    return (f"{base} and has drifted {f['direction']} by {abs(f['shift'])} {u}; related efficiency tags drift "
            f"with it and flow is normal.")


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))
