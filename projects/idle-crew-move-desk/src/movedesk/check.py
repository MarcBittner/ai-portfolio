"""Decides for each crew what is really happening, from five exports that can disagree."""
import math
from dataclasses import dataclass, field
from datetime import date

from .tables import Data, Workdays, miles

DONE = 0.98        # contracted tons are an estimate of a pile, so the last two percent count as done
AT_SITE = 3.0      # miles from the job's pin that still count as on site
RAN = 1.0          # engine hours a day below this count as standing
WAITING = 0.5      # share of engine hours at idle that is worth a remark


@dataclass
class Settings:
    today: date
    trucks: int = 2
    idle_cost: float = 7500
    late_cost: float = 3000
    mile_cost: float = 9


@dataclass
class Crew:
    name: str
    code: str = ""
    verdict: str = ""
    why: list[str] = field(default_factory=list)
    call: str | None = None
    current: dict | None = None
    upcoming: list[dict] = field(default_factory=list)
    job: str | None = None
    site: tuple | None = None
    left: float | None = None
    rate: float | None = None
    free: int | None = None      # working days from today until the crew can load out; None when that is not known
    standing: int = 0            # working days in a row without engine hours, up to yesterday
    days: list[dict] = field(default_factory=list)
    off: set[int] = field(default_factory=set)
    swap: str | None = None
    waits: bool = False         # the engine runs, but mostly at idle


def tons(n):
    return f"{n:,.0f}"


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def short(d):
    return f"{d:%a} {d:%b} {d.day}"


def check(data: Data, cfg: Settings):
    wd = Workdays(cfg.today)
    today = cfg.today.isoformat()
    progress = {r["job"]: r for r in data.query("SELECT * FROM job_progress")}
    by_crew: dict[str, list[dict]] = {}
    for r in data.query("SELECT * FROM crew_day WHERE date < ? ORDER BY crew, date", today):
        by_crew.setdefault(r["crew"], []).append(r)
    backwards = {r["crew"]: r["date"] for r in data.query(
        "SELECT m.crew, r.date FROM checked_reading r JOIN machines m ON m.serial = r.serial WHERE r.backwards")}
    logged = {}
    for r in data.query("SELECT crew, date, SUM(tons) AS tons FROM tons_log WHERE date < ? GROUP BY crew, date "
                        "HAVING SUM(tons) > 0 ORDER BY date", today):
        logged.setdefault(r["crew"], []).append(r)
    machine = {}
    for m in data.machines:
        machine.setdefault(m["crew"], m)

    crews = []
    for name in data.crews:
        c = Crew(name)
        events = sorted((e for e in data.calendar if e["crew"] == name), key=lambda e: e["start"])
        now = [e for e in events if e["start"] <= cfg.today <= e["end"]]
        c.current = now[-1] if now else None
        c.upcoming = [e for e in events if e["start"] > cfg.today]
        started = [e for e in events if e["start"] <= cfg.today]
        base = c.current or (started[-1] if started else None)
        if base:
            c.job = base["job"]
            c.site = (data.jobs[c.job]["lat"], data.jobs[c.job]["lon"])
        for t in data.time_off:
            if t["crew"] == name and "operator" in t["role"].lower():
                c.off |= set(range(wd.index(t["from"]), wd.last(t["to"]) + 1))
        recent = logged.get(name, [])[-5:]
        c.rate = sum(r["tons"] for r in recent) / len(recent) if recent else None
        c.days = by_crew.get(name, [])
        if name in backwards:
            day = short(date.fromisoformat(backwards[name]))
            c.why.append(f"The hour meter ran backwards on {day}. That reading is left out.")
        crews.append(c)
        if name not in machine:
            c.code, c.verdict = "unknown", "No machine on record"
            c.why.append("The machine list has no serial number for this crew, so its engine hours cannot be found.")
            c.call = "Which crusher does this crew run?"
            continue
        _judge(c, data, cfg, wd, progress)
    _swapped(crews)
    return crews, wd


def _judge(c: Crew, data: Data, cfg: Settings, wd: Workdays, progress):
    last = c.days[-1] if c.days else None
    if not last or wd.last(date.fromisoformat(last["date"])) < -1:
        since = short(date.fromisoformat(last["date"])) if last else "ever"
        c.code, c.verdict = "unknown", "Machine is silent"
        c.why.append(f"No reading since {since}." if last else "There is no reading for this machine.")
        c.why.append("Silent is not the same as standing, so no idle day is counted.")
        c.call = "Is the crusher running? Is the telematics unit powered?"
        return
    for d in reversed(c.days):
        if d["run_hours"] is None or d["run_hours"] >= RAN:
            break
        c.standing += wd.index(date.fromisoformat(d["date"])) - wd.index(date.fromisoformat(d["since"]))
    ran = last["run_hours"]
    if ran is None:
        c.code, c.verdict = "unknown", "Only one reading"
        c.why.append("Engine hours are the difference between two readings, and this machine has one.")
        c.call = "Did the crusher run yesterday?"
        return
    if c.current:
        away = miles(last["lat"], last["lon"], *c.site)
        if away > AT_SITE:
            near = min(data.jobs.values(), key=lambda j: miles(last["lat"], last["lon"], j["lat"], j["lon"]))
            at_job = miles(last["lat"], last["lon"], near["lat"], near["lon"]) <= AT_SITE
            c.code, c.verdict = "elsewhere", "Machine is somewhere else"
            c.why.append(f"The calendar says {data.jobs[c.job]['name']}. The machine reported from "
                         + (f"{near['name']}" if at_job else "a place that is no job site")
                         + f", {away:,.0f} miles away.")
            c.swap = near["job"] if at_job else None
            c.call = "Where is the crusher, and which job is it on?"
            return
    if not c.current:
        first = c.upcoming[0] if c.upcoming else None
        gap = wd.index(first["start"]) if first else None
        c.free = 0
        if first and gap <= 2:
            c.code, c.verdict = "moving", "Between jobs"
            c.why.append(f"Next is {data.jobs[first['job']]['name']}, from {short(first['start'])}.")
        else:
            c.code, c.verdict = "free", "Nothing booked today"
            c.why.append(f"The next job is booked for {short(first['start'])}." if first else "No job is booked after today.")
        return

    p = progress[c.job]
    c.left = max(0.0, p["contracted"] - p["crushed"])
    end = c.current["end"]
    held = wd.last(end)
    crushed = f"{tons(p['crushed'])} of {tons(p['contracted'])} tons are logged"
    if p["contracted"] and p["crushed"] >= DONE * p["contracted"]:
        if ran < RAN:
            c.code, c.verdict, c.free = "finished", "Finished, still booked", 0
            c.why.append(f"{crushed}, and the crusher has stood for {plural(c.standing, 'working day')}.")
            c.why.append(f"The calendar still holds the crew until {short(end)}." if held > 0 else "The booking ends today.")
        else:
            c.code, c.verdict = "past", "Running past its tons"
            c.why.append(f"{crushed}, but the engine ran {ran:.0f} hours on the last day.")
            c.why.append("Either there is extra work without a change order, or the contracted tons are wrong. "
                         "The crew is not free.")
            c.call = "Is there extra material? Who approved it?"
        return
    if ran < RAN:
        c.why.append(f"The crusher has stood for {plural(c.standing, 'working day')} with {tons(c.left)} tons left.")
        if 0 in c.off:
            back = 1
            while back in c.off:
                back += 1
            c.code, c.verdict = "no-operator", "No operator"
            c.why.append(f"The time-off list has the operator away until {short(wd.day(back - 1))}.")
            c.call = "Who can run this crusher until then?"
        else:
            c.code, c.verdict = "stopped", "Stopped, no reason on file"
            c.why.append("None of the exports says why. The crew is not free, because the job is not done.")
            c.call = "What stopped the crusher, and when does it run again?"
        return
    if not c.rate:
        c.code, c.verdict = "unknown", "No tons logged"
        c.why.append(f"The crusher runs, but no tons are logged. {crushed}, so no finish day can be worked out.")
        c.call = "Who enters the daily tons for this crew?"
        return
    need = min(500, math.ceil(c.left / c.rate - 1e-9))
    c.free = need
    finish = wd.day(need - 1)
    c.why.append(f"{tons(c.left)} tons left at {tons(c.rate)} a day: done on {short(finish)}. Booked until {short(end)}.")
    clash = c.upcoming and need > wd.index(c.upcoming[0]["start"])
    if need - 1 > held:
        c.code, c.verdict = "late", f"Runs {plural(need - 1 - held, 'day')} over"
        if clash:
            nxt = c.upcoming[0]
            c.why.append(f"That runs into {data.jobs[nxt['job']]['name']}, booked from {short(nxt['start'])}.")
    elif held - (need - 1) >= 2:
        c.code, c.verdict = "early", f"Done {held - (need - 1)} days early"
    else:
        c.code, c.verdict = "ok", "On plan"
    if not last["tons"] and ran >= 4:
        c.why.append(f"The engine ran {ran:.0f} hours on {short(date.fromisoformat(last['date']))}, but no tons are logged "
                     "for it. The finish may be a day nearer.")
    known = [d for d in c.days[-5:] if d["run_hours"] and d["idle_hours"] is not None and d["run_hours"] >= RAN]
    if known:
        share = sum(d["idle_hours"] for d in known) / sum(d["run_hours"] for d in known)
        if share > WAITING:
            c.waits = True
            c.why.append(f"The engine idled {share:.0%} of its hours on the last {plural(len(known), 'working day')}. "
                         "Ask what the crusher waits for: trucks, the loader or something else.")
            if c.code == "ok":
                c.verdict = f"On plan, engine idles {share:.0%}"


def _swapped(crews):
    """Two crews whose machines report from each other's site: the machine list is wrong, not the crews."""
    lost = {c.name: c for c in crews if c.swap}
    pairs = {c.name: o for c in lost.values() for o in lost.values() if o is not c and o.job == c.swap and c.job == o.swap}
    for c in lost.values():
        c.swap = None
        if other := pairs.get(c.name):
            c.code, c.verdict, c.swap, c.call = "swapped", f"Machine record swapped with {other.name}", other.name, None
            c.why.append(f"{other.name}'s machine reports from this crew's site. The machine list has the two serial numbers "
                         "crossed. Both crews may well be on plan.")
