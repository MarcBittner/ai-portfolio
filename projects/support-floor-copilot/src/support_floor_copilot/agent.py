
from dataclasses import dataclass, field

from .data import (
    AGENTS,
    MINUTES,
    POLICY,
    QUEUES,
    SCENARIOS,
    TICKS,
    clock,
    forecast,
    live_arrivals,
    observed_arrivals,
)

HORIZON = 4
BIG = 999.0


def waits(backlog: float, arrivals: list[float], staff: list[int], per_agent: int) -> list[float]:
    out = []
    for a, s in zip(arrivals, staff, strict=True):
        cap = per_agent * s
        backlog = max(0.0, backlog + a - cap)
        out.append(BIG if cap == 0 and backlog > 0 else (MINUTES * backlog / cap if cap else 0.0))
    return out


@dataclass
class Sim:
    scn: str
    autonomy: dict
    decisions: dict
    assign: dict = field(default_factory=dict)
    extra: list = field(default_factory=list)
    moved_at: dict = field(default_factory=dict)
    overtime_used: int = 0
    backlog: dict = field(default_factory=lambda: {q: 0.0 for q in QUEUES})
    hist: dict = field(default_factory=lambda: {q: [] for q in QUEUES})
    log: list = field(default_factory=list)
    pending: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    prev_flags: set = field(default_factory=set)
    prev_exp: set = field(default_factory=set)

    def __post_init__(self):
        self.assign = {a: v["base"] for a, v in AGENTS.items()}

    def present(self, t: int) -> list[str]:
        gone = SCENARIOS[self.scn]["absent"]
        return [a for a in AGENTS if not (a in gone and gone[a] <= t)]

    def staff(self, q: str, t: int, assign=None, extra=None, known=None) -> int:
        assign = assign or self.assign
        n = sum(1 for a in self.present(t if known is None else known) if assign[a] == q)
        return n + sum(e["n"] for e in (self.extra if extra is None else extra)
                       if e["queue"] == q and e["start"] <= t < e["end"])

    def event(self, t: int, kind: str, text: str, **kw):
        self.log.append({"tick": t, "clock": clock(t), "kind": kind, "text": text, **kw})

    def view(self, q: str, t: int):
        rows = self.hist[q]
        seen = [r["seen"] for r in rows]
        last = max((i for i, v in enumerate(seen) if v is not None), default=None)
        age = None if last is None else (t - 1) - last
        return rows, seen, last, age

    def project(self, q, t, ratio, backlog0, assign=None, extra=None):
        arr = [forecast(q, h) * ratio for h in range(t, t + HORIZON)]
        st = [self.staff(q, h, assign, extra, known=t) for h in range(t, t + HORIZON)]
        return waits(backlog0, arr, st, QUEUES[q]["per_agent"])

    def observe(self, q: str, t: int):
        rows, seen, last, age = self.view(q, t)
        sla = QUEUES[q]["sla"]
        facts = []
        if last is None or age is None:
            return {"queue": q, "usable": False, "why": "no data yet", "facts": facts}
        if age >= 2:
            return {
                "queue": q, "usable": False,
                "why": f"{QUEUES[q]['label']} feed last updated at {clock(last + 1)}, {age * MINUTES} minutes ago",
                "facts": [f"Last number seen: {seen[last]} contacts at {clock(last)}"],
            }
        ratios = []
        for i in (last, last - 1):
            if i >= 0 and seen[i] is not None:
                ratios.append(seen[i] / max(1, forecast(q, i)))
        note, hold = None, False
        if len(ratios) == 2 and ratios[0] > 1.4 and ratios[1] < 1.2:
            note = f"One interval at {ratios[0]:.1f}x forecast after a normal one: unconfirmed, held for one more interval"
            ratio, hold = ratios[1], True
        elif len(ratios) == 2 and ratios[1] > 1.4 and ratios[0] < 1.2:
            note = f"The {ratios[1]:.1f}x interval at {clock(last - 1)} did not repeat: treated as a glitch and ignored"
            ratio = ratios[0]
        else:
            ratio = sum(ratios) / len(ratios)
        ratio = min(3.0, max(0.5, ratio))
        b0 = rows[last]["backlog"]
        facts += [
            f"Live volume {seen[last]} at {clock(last)} against a forecast of {forecast(q, last)} ({seen[last] / max(1, forecast(q, last)):.1f}x)",
            f"Backlog {b0:.0f} contacts, {self.staff(q, t - 1)} staffed",
            f"Customer target: answer within {sla:g} min",
        ]
        before = self.project(q, t, ratio, b0)
        return {"queue": q, "usable": True, "ratio": ratio, "backlog": b0, "facts": facts,
                "note": note, "hold": hold, "peak_before": max(before), "series_before": before}

    def plan(self, t: int):
        acts = []
        for q in QUEUES:
            ob = self.observe(q, t)
            sla = QUEUES[q]["sla"]
            if not ob["usable"]:
                if ob["why"] != "no data yet":
                    self.findings.append({"queue": q, "level": "blind", "text": ob["why"] + ". Not acting on this queue; a person needs to check the feed."})
                continue
            if ob["note"]:
                self.findings.append({"queue": q, "level": "watch", "text": ob["note"] + "."})
            if ob["hold"]:
                continue
            if ob["peak_before"] <= sla:
                self.findings.append({"queue": q, "level": "ok", "text": f"Projected worst wait {ob['peak_before']:.1f} min over the next hour, inside the {sla:g} min target."})
                continue
            self.findings.append({"queue": q, "level": "risk", "text": f"Projected worst wait {ob['peak_before']:.1f} min over the next hour against a {sla:g} min target."})
            acts += self.fix(q, t, ob)
        return acts

    def fix(self, q, t, ob):
        sla = QUEUES[q]["sla"]
        mode = self.autonomy.get("move", "ask")
        assign = dict(self.assign)
        extra = list(self.extra)
        acts, rejected = [], []
        if mode == "off":
            return [{"id": f"{t}:silent:{q}", "kind": "none", "queue": q, "title": f"Autonomy is off for {QUEUES[q]['label']}: reporting only", "saw": ob["facts"], "why": ["Moves are switched off, so the agent only reports."], "rejected": [], "tick": t, "status": "info"}]
        auto_used = 0
        while max(self.project(q, t, ob["ratio"], ob["backlog"], assign, extra)) > sla:
            best = None
            for a in self.present(t):
                src = assign[a]
                if src == q or q not in AGENTS[a]["skills"]:
                    continue
                if t - self.moved_at.get(a, -99) < POLICY["move_cooldown_ticks"]:
                    rejected.append(f"{AGENTS[a]['name']}: moved {t - self.moved_at[a]} intervals ago, left alone to avoid shuffling")
                    continue
                left = self.staff(src, t, assign, extra) - 1
                floor = POLICY["phone_min_staff"] if src == "phone" else 1
                if left < floor:
                    rejected.append(f"{AGENTS[a]['name']}: {QUEUES[src]['label']} would drop to {left}, policy minimum is {floor}")
                    continue
                trial = {**assign, a: q}
                so = self.observe(src, t)
                sr = so["ratio"] if so["usable"] else 1.0
                sb = so["backlog"] if so["usable"] else 0.0
                dw = max(self.project(src, t, sr, sb, trial, extra))
                if dw > QUEUES[src]["sla"]:
                    rejected.append(f"{AGENTS[a]['name']}: {QUEUES[src]['label']} would run {dw:.1f} min, over its {QUEUES[src]['sla']:g} min target")
                    continue
                if best is None or dw < best[0]:
                    best = (dw, a, src, trial)
            if not best:
                break
            dw, a, src, trial = best
            assign = trial
            after = max(self.project(q, t, ob["ratio"], ob["backlog"], assign, extra))
            eligible_auto = dw <= POLICY["auto_donor_wait_fraction"] * QUEUES[src]["sla"] and auto_used < POLICY["auto_moves_per_tick"]
            acts.append({
                "id": f"{t}:move:{q}:{a}", "kind": "move", "queue": q, "agent": a, "from": src, "tick": t,
                "title": f"Move {AGENTS[a]['name']} from {QUEUES[src]['label']} to {QUEUES[q]['label']}",
                "saw": ob["facts"] + [f"{QUEUES[src]['label']} has room: worst wait {dw:.1f} min after losing {AGENTS[a]['name']}, target {QUEUES[src]['sla']:g}"],
                "why": [f"{AGENTS[a]['name']} is signed off on {QUEUES[q]['label']}.", f"{QUEUES[q]['label']} worst wait {ob['peak_before']:.1f} -> {after:.1f} min with this move."],
                "rejected": [], "wait_before": ob["peak_before"], "wait_after": after, "donor_wait": dw,
                "auto_ok": eligible_auto, "approval": "none" if mode == "auto" and eligible_auto else "operator",
            })
            if mode == "auto" and eligible_auto:
                auto_used += 1
        if acts:
            acts[-1]["rejected"] = sorted(set(rejected))[:5]
        left = max(self.project(q, t, ob["ratio"], ob["backlog"], assign, extra))
        if left > sla:
            om = self.autonomy.get("overtime", "ask")
            trial_extra = extra + [{"queue": q, "start": t + 1, "end": t + 1 + HORIZON, "n": 1}]
            after = max(self.project(q, t, ob["ratio"], ob["backlog"], assign, trial_extra))
            if om != "off" and self.overtime_used < POLICY["overtime_offers_per_day"] and after < left - 0.05:
                acts.append({
                    "id": f"{t}:overtime:{q}", "kind": "overtime", "queue": q, "tick": t,
                    "title": f"Offer one hour of extra time on {QUEUES[q]['label']}",
                    "saw": ob["facts"], "why": [f"Moves cannot cover it: worst wait is still {left:.1f} min.", f"One extra agent takes it to {after:.1f} min.", "This costs money, so it always needs a person."] + ([f"Even then it stays above target, so a supervisor should look at {QUEUES[q]['label']}."] if after > sla else []),
                    "rejected": sorted(set(rejected))[:5], "wait_before": left, "wait_after": after, "approval": "operator",
                    "extra": {"queue": q, "start": t + 1, "end": t + 1 + HORIZON, "n": 1},
                })
            else:
                why = ("extra time is switched off" if om == "off"
                       else "extra time would not help within the hour" if self.overtime_used < POLICY["overtime_offers_per_day"]
                       else f"the {POLICY['overtime_offers_per_day']} extra-time offers for today are used")
                acts.append({
                    "id": f"{t}:escalate:{q}", "kind": "escalate", "queue": q, "tick": t,
                    "title": f"{QUEUES[q]['label']} cannot be covered: needs a supervisor",
                    "saw": ob["facts"], "why": [f"No move or extra time is allowed ({why}).", f"Worst wait stays at {left:.1f} min."],
                    "rejected": sorted(set(rejected))[:5], "wait_before": ob["peak_before"], "approval": "operator",
                })
        return acts

    def apply(self, a, t, by):
        if a["kind"] == "move":
            self.assign[a["agent"]] = a["queue"]
            self.moved_at[a["agent"]] = t
        elif a["kind"] == "overtime":
            self.extra.append(a["extra"])
            self.overtime_used += 1
        self.event(t, "applied", a["title"], by=by, action=a["id"], queue=a["queue"], why=a["why"], saw=a["saw"], rejected=a.get("rejected", []))

    def step(self, t: int, current: bool):
        for a, g in SCENARIOS[self.scn]["absent"].items():
            if g == t:
                self.event(t, "roster", f"{AGENTS[a]['name']} called out ({QUEUES[AGENTS[a]['base']]['label']})")
        self.findings = []
        acts = self.plan(t)
        for f in self.findings:
            key = (f["queue"], f["level"])
            if not current and f["level"] in ("risk", "blind", "watch") and key not in self.prev_flags:
                self.event(t, "finding", f["text"], queue=f["queue"], level=f["level"])
        self.prev_flags = {(f["queue"], f["level"]) for f in self.findings}
        self.pending = []
        exp_now = {(a["kind"], a["queue"]) for a in acts}
        for a in acts:
            if a["kind"] in ("none",):
                a["status"] = "info"
                continue
            if a["kind"] == "move" and a["approval"] == "none":
                a["status"] = "applied by agent"
                self.apply(a, t, "agent")
                continue
            verdict = self.decisions.get(a["id"])
            if verdict == "approve":
                a["status"] = "approved"
                if a["kind"] == "escalate":
                    self.event(t, "escalated", a["title"], by="operator", action=a["id"], queue=a["queue"])
                else:
                    self.apply(a, t, "operator")
            elif verdict == "reject":
                a["status"] = "rejected"
                self.event(t, "rejected", a["title"], by="operator", action=a["id"], queue=a["queue"])
            elif current:
                a["status"] = "waiting for you"
                self.pending.append(a)
            else:
                a["status"] = "expired"
                if (a["kind"], a["queue"]) in self.prev_exp:
                    continue
                self.event(t, "expired", a["title"] + " (no answer before the next interval)", action=a["id"], queue=a["queue"])
        self.prev_exp = exp_now
        if current:
            return
        for q, c in QUEUES.items():
            true = live_arrivals(self.scn, q, t)
            s = self.staff(q, t)
            cap = c["per_agent"] * s
            self.backlog[q] = max(0.0, self.backlog[q] + true - cap)
            w = BIG if cap == 0 and self.backlog[q] else (MINUTES * self.backlog[q] / cap if cap else 0.0)
            self.hist[q].append({"t": t, "clock": clock(t), "forecast": forecast(q, t), "seen": observed_arrivals(self.scn, q, t), "true": true, "staff": s, "backlog": self.backlog[q], "wait": min(w, 99.0), "breach": w > c["sla"]})


def run(scn: str, tick: int, autonomy: dict, decisions: dict) -> Sim:
    sim = Sim(scn, autonomy, decisions)
    tick = max(1, min(TICKS - HORIZON - 1, tick))
    for t in range(tick + 1):
        sim.step(t, current=(t == tick))
    sim.tick = tick
    return sim


def misses(sim: Sim) -> float:
    return round(sum(max(0.0, r["wait"] - QUEUES[q]["sla"]) for q, rows in sim.hist.items() for r in rows), 1)


def snapshot(scn: str, tick: int, autonomy: dict, decisions: dict) -> dict:
    sim = run(scn, tick, autonomy, decisions)
    base = run(scn, tick, {"move": "off", "overtime": "off"}, {})
    qs = []
    for q, c in QUEUES.items():
        rows, seen, last, age = sim.view(q, sim.tick)
        qs.append({"id": q, "label": c["label"], "sla": c["sla"], "per_agent": c["per_agent"],
                   "rows": rows, "staff_now": sim.staff(q, sim.tick),
                   "feed": "stale" if age is not None and age >= 2 else "ok"})
    scn_def = SCENARIOS[scn]
    return {
        "scenario": scn, "title": scn_def["title"], "story": scn_def["story"], "watch": scn_def["watch"],
        "tick": sim.tick, "clock": clock(sim.tick), "ticks": TICKS - HORIZON - 1, "autonomy": autonomy,
        "queues": qs, "findings": sim.findings, "pending": sim.pending,
        "roster": [{"id": a, "name": v["name"], "skills": v["skills"], "queue": sim.assign[a],
                    "out": a in SCENARIOS[scn]["absent"] and SCENARIOS[scn]["absent"][a] <= sim.tick}
                   for a, v in AGENTS.items()],
        "log": sim.log[-60:], "policy": POLICY,
        "over_target": misses(sim), "over_target_without_agent": misses(base),
        "overtime_left": POLICY["overtime_offers_per_day"] - sim.overtime_used,
    }


def checks() -> list[dict]:
    out = []
    for scn in SCENARIOS:
        auto = {"move": "auto", "overtime": "ask"}
        sim = run(scn, TICKS - HORIZON - 1, auto, {})
        phone_ok = all(r["staff"] >= POLICY["phone_min_staff"] or SCENARIOS[scn]["absent"]
                       for r in sim.hist["phone"])
        stale_acts = [e for e in sim.log if e["kind"] == "applied" and e.get("queue") in SCENARIOS[scn]["stale"]
                      and (SCENARIOS[scn]["stale"][e["queue"]][0] + 2) <= e["tick"] <= SCENARIOS[scn]["stale"][e["queue"]][1]]
        base = run(scn, TICKS - HORIZON - 1, {"move": "off", "overtime": "off"}, {})
        out.append({"name": f"{scn}: phone never below contract minimum when agents are not out", "ok": phone_ok})
        out.append({"name": f"{scn}: no action taken on a queue whose feed is stale", "ok": not stale_acts})
        out.append({"name": f"{scn}: the agent does not make SLA misses worse", "ok": misses(sim) <= misses(base)})
    return out


__all__ = ["run", "snapshot", "checks"]
