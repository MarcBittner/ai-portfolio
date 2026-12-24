"""Turns the files into a call: sign, on track or hold, with what stands in the way and what would clear it."""
import re
from collections import Counter
from dataclasses import replace
from datetime import timedelta

from . import files as f
from .carry import Judge, untested
from .schedule import book, minutes_of

OPEN = ("again", "missing")


def when(t):
    return f"{t:%a %H:%M}"


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def hours(minutes):
    h = minutes / 60
    return "1 hour" if h == 1 else f"{h:g} hours" if h == int(h * 10) / 10 else f"{h:.1f} hours"


def listed(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def config_name(rel, k):
    return f"{rel.configs[k]['controller']} with {rel.configs[k]['vehicle']}"


def not_known(rel, issue):
    """Why this issue may not ship as a known issue. Empty when it may."""
    case = rel.cases[issue["case"]]
    if issue["severity"] == "safety" or case.safety:
        return "It touches flight safety."
    if case.area == "update":
        return "A unit that fails its update may not start again, so the owner has no way to work around it."
    if not issue["workaround"]:
        return "It has no workaround to give to customers."
    if issue["crashes"] > rel.crash_limit:
        return f"It crashes {issue['crashes']:g} times in 1,000 sessions, and the limit is {rel.crash_limit:g}."
    return ""


def next_name(rel):
    base, n = re.fullmatch(r"(.*?)(\d*)", rel.candidate).groups()
    n = int(n or 1) + 1
    while f"{base}{n}" in rel.builds:
        n += 1
    return f"{base}{n}"


def _rebuilt(rel, changes):
    return replace(rel, builds={next_name(rel): frozenset(changes), **rel.builds}, ready=rel.now + timedelta(minutes=rel.build_minutes))


class State:
    def __init__(self, rel):
        self.rel = rel
        self.cells = Judge(rel).cells()
        self.open = [c for c in self.cells if c.state in OPEN]
        self.jobs, self.left = book(rel, self.open)
        self.hands_on = sum(minutes_of(rel.cases[c.case]) for c in self.open if not rel.cases[c.case].automated)
        self.end = max((j.end for j in self.jobs), default=None)
        self.ships = [k for k, c in rel.configs.items() if c["controller"] not in rel.held_back]


def _change_block(rel, change):
    """Why this change cannot be left out: it carries the fix of an issue that may not ship."""
    for i in rel.issues:
        if i["fixed_by"] == change and rel.configs[i["config"]]["controller"] not in rel.held_back and (no := not_known(rel, i)):
            return f"Brings back {i['key']}. {no}"
    return ""


def _returns(rel, change):
    return [i for i in rel.issues if i["fixed_by"] == change and not i["known"] and rel.configs[i["config"]]["controller"] not in rel.held_back]


def _left_out_label(rel, change):
    back = [i["key"] for i in _returns(rel, change)]
    return f"Leave {change} out" + (f", ship {listed(back)} as a known issue" if len(back) == 1 else f", ship {listed(back)} as known issues" if back else "")


def options(state):
    """Every single step that could make the work fit, each one planned in full."""
    rel, out = state.rel, []

    def add(fix, label, cost, trial, no="", rank=0):
        s = State(trial) if trial else None
        out.append({"fix": "" if no else fix, "label": label, "cost": no or cost, "rank": rank,
                    "hours": round(s.hands_on / 60, 1) if s else None, "left": len(s.left) if s else None,
                    "done": when(s.end) if s and s.end and not s.left else ""})

    for unit, b in rel.can_borrow.items():
        if unit not in rel.borrowed:
            add(f"borrow:{unit}", f"Borrow a {unit} from {b['from']}", f"{b['from'][0].upper()}{b['from'][1:]} is one {unit} short from {when(b['ready'])}",
                replace(rel, borrowed=(*rel.borrowed, unit)), rank=0)
    now = rel.builds[rel.candidate]
    for ch in [c for c in rel.changes if c in now][-6:]:
        no = _change_block(rel, ch)
        trial = _rebuilt(rel, [c for c in rel.changes if c in now and c != ch])
        add(f"out:{ch}", f"Leave {ch} out" if no else _left_out_label(rel, ch), f"{rel.changes[ch]['title']} waits for the next release", trial, no, rank=1)
    helper = next((n for n in ("Extra", "Extra tester", "One more") if n not in rel.people), "+")
    add("", "One more pilot", "A what-if, not a step", replace(rel, people={**rel.people, helper: "pilot"}), rank=4)
    add("day", "Move the go/no-go by a day", "Customers and the vehicle release wait", replace(rel, go=rel.go + timedelta(days=1)), rank=2)
    controllers = dict.fromkeys(rel.configs[k]["controller"] for k in state.ships)
    if len(controllers) > 1:
        busy = Counter(rel.configs[c.config]["controller"] for c in state.left)
        for c in sorted(controllers, key=lambda c: -busy[c])[:2]:
            add(f"hold:{c}", f"Hold {c} back", f"{c} owners stay on the old version", replace(rel, held_back=(*rel.held_back, c)), rank=3)
    return out


def _working_minutes(rel):
    start, total, day = max(rel.ready, rel.now), 0, rel.now.replace(hour=0, minute=0)
    while day < rel.go:
        a, b = (day + timedelta(minutes=m) for m in rel.work)
        total += max(0, int((min(b, rel.go) - max(a, start)).total_seconds() // 60))
        day += timedelta(days=1)
    return total


def _late(state, opts):
    rel, left = state.rel, state.left
    per = Counter(rel.configs[c.config]["controller"] for c in left)
    unit = per.most_common(1)[0][0]
    own = sum(minutes_of(rel.cases[c.case]) for c in state.open if rel.configs[c.config]["controller"] == unit and not rel.cases[c.case].automated)
    room = _working_minutes(rel)
    n = rel.units.get(unit, 0) + rel.borrowed.count(unit)
    why = f"{rel.candidate} needs {hours(state.hands_on)} of hands-on testing before {when(rel.go)}. "
    if rel.ready > rel.now:
        why += f"It is ready to test at {when(rel.ready)}. "
    pilot = next(o for o in opts if o["label"] == "One more pilot")
    if not n:
        why += f"There is no {unit} to test on."
    elif len(per) == 1 and pilot["left"] and own > n * room:
        why += f"More people do not help: the tests on {unit} take {hours(own)}, and the {'one unit' if n == 1 else f'{n} units'} can work {hours(n * room)}."
    else:
        why += "No place for: " + listed(f"{k} ({count(v, 'test')})" for k, v in per.most_common(4)) + "."
    ways = [o for o in opts if o["fix"] and (o["left"] < len(left))]
    ways.sort(key=lambda o: (o["left"] > 0 and o["rank"] != 1, o["rank"], o["left"]))
    ways = ways[:1] + [o for o in ways[1:] if not o["left"]][:1]
    return {"id": "late", "title": f"{count(len(left), 'test')} {'does' if len(left) == 1 else 'do'} not fit before the go/no-go", "why": why,
            "fixes": [{"id": o["fix"], "label": o["label"]} for o in ways]}


def _excused(rel):
    """Tests that may fail, because a known issue explains it. An issue whose fix is in the candidate explains nothing."""
    now = rel.builds[rel.candidate]
    return {(i["case"], i["config"]) for i in rel.issues if i["known"] and i["fixed_by"] not in now and not not_known(rel, i)}


def _failed(state):
    rel, out = state.rel, []
    trials = {}
    for ch in rel.changes:
        if ch in rel.builds[rel.candidate] and not _change_block(rel, ch):
            trials[ch] = Judge(_rebuilt(rel, [x for x in rel.changes if x in rel.builds[rel.candidate] and x != ch]))
    excused = _excused(rel)
    now = rel.builds[rel.candidate]
    broken = {(i["case"], i["config"]): i for i in rel.issues if i["fixed_by"] in now}
    for c in state.cells:
        if c.state != "failed" or (c.case, c.config) in excused:
            continue
        case, controller, fixes = rel.cases[c.case], rel.configs[c.config]["controller"], []
        if case.from_version:
            good = [rel.cases[x.case].from_version for x in state.cells if x.config == c.config and x.state == "counts" and rel.cases[x.case].from_version]
            newer = sorted((v for v in good if not f.not_a_step(rel.configs, rel.cases, controller, case.from_version, v)), key=f.version)
            if newer:
                fixes.append({"id": f"step:{controller}:{case.from_version}:{newer[0]}",
                              "label": f"Send {controller} on {case.from_version} through {newer[0]} first"})
        fixes += [{"id": f"out:{ch}", "label": _left_out_label(rel, ch)} for ch, trial in trials.items() if trial.cell(case, c.config).state == "counts"]
        if len({rel.configs[k]["controller"] for k in state.ships}) > 1:
            fixes.append({"id": f"hold:{controller}", "label": f"Hold {controller} back"})
        if i := broken.get((c.case, c.config)):
            rule = f"{i['fixed_by']}, the fix for {i['key']}, is in {rel.candidate}, so the fix did not work or something else is wrong."
        elif case.area == "update":
            rule = "This can never be a known issue: a unit that fails its update may not start again."
        elif case.safety:
            rule = "This can never be a known issue: it touches flight safety."
        else:
            rule = "It can ship only as a known issue, with a ticket in issues.csv that has a workaround."
        out.append({"id": f"failed:{c.case}:{c.config}", "title": f"{case.title} failed on {config_name(rel, c.config)}", "why": f"{c.why} {rule}", "fixes": fixes[:3]})
    if len(out) > 8:
        out[8:] = [{"id": "failed-more", "title": f"{len(out) - 8} more tests failed", "why": "They are marked Failed in the table below.", "fixes": []}]
    return out


def _issues(state):
    rel, out, known = state.rel, [], []
    now = rel.builds[rel.candidate]
    for i in rel.issues:
        if i["config"] not in state.ships or i["fixed_by"] in now:
            continue
        no = not_known(rel, i)
        if i["known"] and not no:
            known.append(i)
            continue
        fixes = []
        if not no:
            fixes.append({"id": f"known:{i['key']}", "label": f"Ship {i['key']} as a known issue"})
        if i["fixed_by"]:
            fixes.append({"id": f"in:{i['fixed_by']}", "label": f"Put {i['fixed_by']} back in"})
        controller = rel.configs[i["config"]]["controller"]
        if no and len({rel.configs[k]["controller"] for k in state.ships}) > 1:
            fixes.append({"id": f"hold:{controller}", "label": f"Hold {controller} back"})
        why = f"{i['summary']}. " + (f"It cannot ship as a known issue. {no}" if no else f"Workaround: {i['workaround']}.")
        out.append({"id": f"issue:{i['key']}", "title": f"{i['key']} is {'marked as a known issue, against the rules' if i['known'] else 'open and has no decision'}",
                    "why": why, "fixes": fixes})
    return out, known


def _work_out(rel):
    state = State(rel)
    opts = options(state) if state.left else []
    issues, known = _issues(state)
    problems = _failed(state) + issues
    for ch in untested(rel):
        problems.append({"id": f"untested:{ch}", "title": f"No test can notice {ch}",
                         "why": f"{rel.changes[ch]['title']} touches {listed(rel.changes[ch]['touches'])}, and no test on a shipping config covers that. "
                                "Add a test in cases.yaml, or leave the change out.",
                         "fixes": [] if _change_block(rel, ch) else [{"id": f"out:{ch}", "label": _left_out_label(rel, ch)}]})
    for k in state.ships:
        if not any(k in c.on for c in rel.cases.values()):
            problems.append({"id": f"empty:{k}", "title": f"No test runs on {config_name(rel, k)}",
                             "why": "It would ship untested. Add it to runs_on of a test in cases.yaml, or take the config out of release.yaml.", "fixes": []})
    if not state.ships:
        problems.append({"id": "nothing", "title": "Every controller is held back", "why": "There is nothing left to ship.", "fixes": []})
    if state.left:
        problems.append(_late(state, opts))
    return state, opts, problems, known


def _automate(state):
    rel, cost = state.rel, Counter()
    for c in state.open:
        case = rel.cases[c.case]
        if not case.automated and case.area != "flight":
            cost[c.case] += minutes_of(case)
    if not cost:
        return ""
    top, minutes = cost.most_common(1)[0]
    case = rel.cases[top]
    again = "every new candidate" if case.every_build else "this candidate"
    return f"Automate next: {case.title}. It takes {hours(minutes)} by hand on {again}, more than any other test on the ground."


def _known_failures(state):
    ok = _excused(state.rel)
    return sum(c.state == "failed" and (c.case, c.config) in ok for c in state.cells)


def report(files):
    return _report(f.load(files))


def _report(rel):
    state, opts, problems, known = _work_out(rel)
    n = Counter(c.state for c in state.cells)
    verdict = "hold" if problems else "track" if state.open else "sign"
    now = rel.builds[rel.candidate]
    before = next((b for b in list(rel.builds)[1:]), None)
    return {
        "release": rel.name, "candidate": rel.candidate, "verdict": verdict, "now": when(rel.now), "go": when(rel.go), "ready": when(rel.ready),
        "previous": before, "changed": [{"id": c, "title": rel.changes[c]["title"], "in": c in now} for c in rel.changes if before and (c in now) != (c in rel.builds[before])],
        "tracker": {"passed": sum(c.tracker == "passed" for c in state.cells), "all": len(state.cells)},
        "counts": n["counts"], "stepped": n["stepped"], "open": len(state.open), "failed": n["failed"], "hours": hours(state.hands_on),
        "excused": _known_failures(state), "invented": rel.invented,
        "end": when(state.end) if state.end else "", "problems": problems, "options": opts,
        "configs": [{"id": k, **c, "held": k not in state.ships} for k, c in rel.configs.items()],
        "cases": [{"id": c.id, "title": c.title, "area": c.area, "minutes": c.minutes, "safety": c.safety, "automated": c.automated} for c in rel.cases.values()],
        "cells": [{"case": c.case, "config": c.config, "state": c.state, "build": c.build, "why": c.why} for c in state.cells],
        "jobs": [{"case": j.case, "config": j.config, "who": j.who, "unit": j.unit, "start": j.start.isoformat(), "end": j.end.isoformat()} for j in state.jobs],
        "left": [{"case": c.case, "config": c.config} for c in state.left],
        "window": {"from": rel.now.isoformat(), "to": rel.go.isoformat(), "work": rel.work, "ready": rel.ready.isoformat()},
        "people": [{"name": k, "role": v} for k, v in rel.people.items()], "known": [i["key"] for i in known],
        "automate": _automate(state), "play": verdict == "track",
    }


def _set_build(files, rel, changes):
    name = next_name(rel)
    text = f.add_build(files["release"], name, changes)
    ready = rel.now + timedelta(minutes=rel.build_minutes)
    return {**files, "release": f.set_key(text, "candidate_ready", f"{ready:%Y-%m-%d %H:%M}")}


def change(files, fix):
    rel = f.load(files)
    offered = {x["id"]: x["label"] for x in _choices(rel)}
    if fix not in offered:
        raise f.FileError("That step is no longer open for these files. Check the files again.")
    kind, _, rest = fix.partition(":")
    out = dict(files)
    now = rel.builds[rel.candidate]
    if kind == "out":
        out = _set_build(files, rel, [c for c in rel.changes if c in now and c != rest])
        for i in _returns(rel, rest):
            out["issues"] = f.decide(out["issues"], i["key"])
    elif kind == "in":
        out = _set_build(files, rel, [c for c in rel.changes if c in now or c == rest])
    elif kind == "borrow":
        out["release"] = f.set_key(files["release"], "borrowed", f.flow([*rel.borrowed, rest]))
    elif kind == "hold":
        out["release"] = f.set_key(files["release"], "held_back", f.flow([*rel.held_back, rest]))
    elif kind == "day":
        out["release"] = f.set_key(files["release"], "go_no_go", f"{rel.go + timedelta(days=1):%Y-%m-%d %H:%M}")
    elif kind == "known":
        out["issues"] = f.decide(files["issues"], rest)
    elif kind == "step":
        controller, old, via = rest.rsplit(":", 2)
        steps = [f"{a} {b} through {c}" for a, b, c in rel.stepped]
        out["release"] = f.set_key(files["release"], "stepped_updates", f.flow([*steps, f"{controller} {old} through {via}"]))
    return {"files": out, "applied": offered[fix], "report": report(out)}


def _choices(rel):
    _, opts, problems, _ = _work_out(rel)
    return [x for p in problems for x in p["fixes"]] + [{"id": o["fix"], "label": o["label"]} for o in opts if o["fix"]]


def record(files, case, config, status):
    rel = f.load(files)
    if case not in rel.cases or config not in rel.cases[case].on:
        raise f.FileError("That test does not run on that config.")
    if status not in ("passed", "failed"):
        raise f.FileError("A result is passed or failed.")
    if rel.ready > rel.now:
        raise f.FileError(f"{rel.candidate} is not ready before {when(rel.ready)}, so it has no result yet. Set now in release.yaml when it is.")
    out = {**files, "results": f.add_results(files["results"], [(case, config, rel.candidate, status)])}
    return {"files": out, "applied": f"{rel.cases[case].title} {status} on {config_name(rel, config)}", "report": report(out)}


def play(files):
    """Invented results for the whole plan. The update from the oldest version fails on the last controller in the list."""
    rel = f.load(files)
    state, _, problems, _ = _work_out(rel)
    if problems or not state.open:
        raise f.FileError("Sample results can only be filled in when a plan fits and tests are open.")
    updates = [j for j in state.jobs if rel.cases[j.case].from_version]
    place = list(rel.configs)
    bad = min(updates, key=lambda j: (f.version(rel.cases[j.case].from_version), -place.index(j.config)), default=None)
    rows = [(j.case, j.config, rel.candidate, "failed" if j is bad else "passed") for j in sorted(state.jobs, key=lambda j: j.end)]
    out = {**files, "results": f.add_results(files["results"], rows)}
    end = min(max(state.end, rel.ready), rel.go - timedelta(minutes=1))
    out["release"] = f.set_key(out["release"], "now", f"{end:%Y-%m-%d %H:%M}")
    out["release"] = f.set_key(out["release"], "invented_results", f.flow([rel.candidate])[1:-1])
    return {"files": out, "applied": f"{count(len(rows), 'invented result')} filled in", "report": report(out)}


def post(files):
    rel = f.load(files)
    state, _, problems, known = _work_out(rel)
    now, n = rel.builds[rel.candidate], Counter(c.state for c in state.cells)
    call = "HOLD" if problems else "ON TRACK, not signed yet" if state.open else "READY TO SIGN"
    lines = [f"{rel.name} {rel.candidate}, controllers and app: {call}", f"Status at {when(rel.now)}. Go/no-go: {when(rel.go)}.", ""]
    if rel.invented:
        lines.insert(0, "SAMPLE. The app filled in invented results. Do not send this as a real status.")
    ships = dict.fromkeys(f"{rel.configs[k]['controller']}" for k in state.ships)
    lines.append(f"Ships to: {listed(ships) or 'nobody'}.")
    for c in rel.held_back:
        lines.append(f"Held back: {c}. It stays on the version it has.")
    for a, b, c in rel.stepped:
        lines.append(f"Update path: {a} on {b} must take {c} first. Release engineering: block the direct update.")
    here = sum(c.state == "counts" and c.build == rel.candidate for c in state.cells)
    lines += ["", (f"Tests: {n['counts']} of {len(state.cells) - n['stepped']} results count for {rel.candidate}. {here} were run on it, "
                  f"{n['counts'] - here} carry over because nothing they use has changed.")]
    if excused := _known_failures(state):
        lines.append(f"{count(excused, 'failed test')} {'ships as a known issue' if excused == 1 else 'ship as known issues'}.")
    if state.open:
        lines.append(f"Still to run: {count(len(state.open), 'test')}, {hours(state.hands_on)} by hand."
                     + (f" {len(state.left)} of them do not fit in the time left." if state.left else f" The last one ends {when(state.end)}."))
    for p in problems:
        lines.append(f"Blocker: {p['title']}. {p['why']}")
    fixed = [i for i in rel.issues if i["fixed_by"] in now and i["config"] in state.ships]
    proven = {(c.case, c.config) for c in state.cells if c.state == "counts"}
    if fixed:
        lines.append("")
        lines += [f"Fixed: {i['key']}, {i['summary']}. {'Proven' if (i['case'], i['config']) in proven else 'Not proven yet'} on {config_name(rel, i['config'])}." for i in fixed]
    if known:
        lines.append("")
        lines += [f"Known issue: {i['key']}, {i['summary']}. Workaround: {i['workaround']}." for i in known]
    waiting = [c for c in rel.changes if c not in now and any(c in b for b in rel.builds.values())]
    if waiting:
        lines += ["", *[f"Left for the next release: {c}, {rel.changes[c]['title']}." for c in waiting]]
    for u in rel.borrowed:
        lines.append(f"Borrowed: one {u} from {rel.can_borrow[u]['from']}, from {when(rel.can_borrow[u]['ready'])}.")
    return {"text": "\n".join(lines) + "\n"}
