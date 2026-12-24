"""Finds the step that broke, tests a repair on every memo, and decides whether a build may go out."""
import copy
import hashlib
import json
from collections.abc import Callable
from datetime import date

from . import dates, reader, steps

STEPS = ["read", "date", "route", "plan", "gate"]
STEP_NAMES = {"read": "Read the memo", "date": "Work out the due date", "route": "Find the office",
              "plan": "Back-plan coordination", "gate": "Release or hold"}
REASONS = {"no_date": "no suspense in the memo", "no_office": "office not in the table",
           "no_time": "no time left to coordinate", "cui": "CUI to an office not cleared for it"}
Reader = Callable[[dict, dict], dict]


class Blocked(Exception):
    pass


def rules_reader(case: dict, settings: dict) -> dict:
    return reader.read(case["memo"], settings)


def _step(name: str, got: dict, case: dict, build: dict, read: Reader) -> dict:
    """One step on whatever input it is handed: this run's, or the right one."""
    s, offices, dated = build["settings"], build["offices"], date.fromisoformat(case["dated"])
    if name == "read":
        return read(case, s)
    if name == "date":
        return steps.due(got["read"], dated, s)
    if name == "route":
        return steps.route(got["read"], offices)
    if name == "plan":
        return steps.plan(got["date"], got["route"], s)
    return steps.gate(got["read"], got["date"], got["route"], got["plan"], dated, s, offices)


def _same(name: str, a: dict, b: dict, dated: str) -> bool:
    if name == "read":
        def key(r):
            wanted = " ".join((r["suspense"] or "").split()).casefold()
            m = dates.EXPRESSION.search(wanted)
            day = dates.resolve(r["suspense"], date.fromisoformat(dated), "working", "local")
            # Two spellings of one date agree. "8 working days" and "14 January" do not: the later steps differ.
            when = (bool(m and m["n"] or m and m["w"]), bool(m and m["z"]), day) if day else wanted
            return when, steps.norm(r["lead"]), sorted(map(steps.norm, r["coords"])), r["marking"]
        return key(a) == key(b)
    if name == "route":
        return a["lead"] == b["lead"] and sorted(map(str, a["coords"])) == sorted(map(str, b["coords"]))
    if name == "gate":
        return a["decision"] == b["decision"] and set(a["reasons"]) == set(b["reasons"])
    return a == b


VERDICT = {(True, True): "ok", (False, True): "fed", (False, False): "broken", (True, False): "luck"}


def diagnose(case: dict, build: dict, read: Reader) -> dict:
    """Run the chain, then run every step again on the right input. Only a step that still fails is to blame."""
    right, got, out = case["expected"], {}, {}
    for name in STEPS:
        said = got[name] = _step(name, got, case, build, read)
        alone = said if name == "read" else _step(name, right, case, build, read)
        out[name] = {
            "said": said, "given_right_input": alone, "right": right[name],
            "verdict": VERDICT[_same(name, said, right[name], case["dated"]),
                               _same(name, alone, right[name], case["dated"])]}
    verdict = {n: out[n]["verdict"] for n in STEPS}
    wrong = [n for n in STEPS if verdict[n] in ("broken", "fed")]
    # The office never sees the wording step 1 picked, only the marking, the dates, the offices and the decision.
    outcome_right = not [n for n in wrong if n != "read"] and got["read"]["marking"] == right["read"]["marking"]
    faults = [n for n in STEPS if verdict[n] in ("broken", "luck")]
    return {"status": "wrong" if not outcome_right else "luck" if faults else "right", "steps": out,
            "broken": [n for n in STEPS if verdict[n] == "broken"], "faults": faults,
            "shows_in": wrong[-1] if wrong else None}


def chain(case: dict, build: dict, read: Reader) -> dict:
    got: dict = {}
    for name in STEPS:
        got[name] = _step(name, got, case, build, read)
    return got


def run(build: dict, cases: list[dict], read: Reader) -> dict:
    if warm := getattr(read, "warm", None):
        warm(cases, build["settings"])
    return {c["id"]: diagnose(c, build, read) for c in cases}


def compare(base: dict, draft: dict) -> dict:
    out = {}
    for cid, new in draft.items():
        old = base[cid]
        fresh = [s for s in new["faults"] if s not in old["faults"]]
        was, now = old["status"] == "wrong", new["status"] == "wrong"
        because = new["broken"] if now else []
        if was:
            change = "still_wrong" if now else "fixed"
        elif now:
            caused = [s for s in because if s in fresh]
            change, because = ("caused", caused) if caused else ("uncovered", because)
        else:
            change = "same"
        out[cid] = {"change": change, "because": because, "new_faults": fresh,
                    "must_hold": new["steps"]["gate"]["right"]["decision"] == "hold",
                    "decision": new["steps"]["gate"]["said"]["decision"]}
    return out


def counts(cmp: dict) -> dict:
    return {k: sum(c["change"] == k for c in cmp.values()) for k in ("fixed", "caused", "uncovered")}


def _with_setting(build: dict, key: str, value: str) -> dict:
    return {**build, "settings": {**build["settings"], key: value}}


def _office_repair(build: dict, case: dict) -> tuple[dict, str] | None:
    """Move each misrouted name to the office the right answer gives."""
    want, moved, offices = case["expected"], [], copy.deepcopy(build["offices"])
    pairs = [(want["read"]["lead"], want["route"]["lead"])]
    pairs += list(zip(want["read"]["coords"], want["route"]["coords"], strict=False))
    for name, code in pairs:
        home = next((o for o in offices if o["code"] == code), None)
        if not name or not home or steps.lookup(name, offices) == code:
            continue
        for o in offices:
            o["names"] = [n for n in o["names"] if steps.norm(n) != steps.norm(name)]
        home["names"].append(name)
        moved.append(f"Send {name} to {code}")
    return ({**build, "offices": offices}, "; ".join(moved)) if moved else None


def repairs(base: dict, draft: dict, cases: list[dict], case_id: str, read: Reader) -> dict:
    """Every single change that makes a faulty step right for this memo, each tried on all memos."""
    case = next(c for c in cases if c["id"] == case_id)
    before, current = diagnose(case, base, read), diagnose(case, draft, read)
    faulty = [s for s in STEPS if s in before["faults"] or s in current["faults"]]
    tried = []
    for step in faulty:
        for spec in (s for s in steps.SETTINGS if s["step"] == step):
            key = spec["key"]
            # Once the draft has repaired the step, only the setting that did it is worth comparing.
            undone = _with_setting(draft, key, base["settings"][key])
            if step not in current["faults"] and step not in diagnose(case, undone, read)["faults"]:
                continue
            tried += [(step, key, o["value"], o["label"], _with_setting(draft, key, o["value"]))
                      for o in spec["options"]]
        if step == "route":
            fix = _office_repair(draft, case)
            if not fix and (done := _office_repair(base, case)):
                fix = (draft, done[1])
            if fix:
                tried.append((step, "offices", None, fix[1], fix[0]))
    base_run, out = run(base, cases, read), []
    for step, key, value, label, build in tried:
        if step in diagnose(case, build, read)["faults"]:
            continue
        cmp = compare(base_run, run(build, cases, read))
        out.append({"step": step, "key": key, "value": value, "label": label, "build": build,
                    "counts": counts(cmp), "in_draft": build == draft,
                    "hurts": [c for c, r in cmp.items() if r["change"] in ("caused", "uncovered")]})
    out.sort(key=lambda r: (STEPS.index(r["step"]), r["counts"]["caused"], -r["counts"]["fixed"]))
    return {"repairs": out, "faulty": faulty}


def changes(base: dict, draft: dict) -> list[dict]:
    out = []
    for spec in steps.SETTINGS:
        a, b = base["settings"][spec["key"]], draft["settings"][spec["key"]]
        if a != b:
            out.append({"step": spec["step"], "what": spec["name"], "from": steps.option(spec["key"], a)["label"],
                        "to": steps.option(spec["key"], b)["label"]})
    old = {n: o["code"] for o in base["offices"] for n in o["names"]}
    new = {n: o["code"] for o in draft["offices"] for n in o["names"]}
    for name in sorted(old.keys() | new.keys()):
        if old.get(name) != new.get(name):
            out.append({"step": "route", "what": name, "from": old.get(name, "not in the table"),
                        "to": new.get(name, "not in the table")})
    was, now = ({o["code"]: o["cui"] for o in b["offices"]} for b in (base, draft))
    for code in sorted(was.keys() & now.keys()):
        if was[code] != now[code]:
            out.append({"step": "route", "what": f"{code} cleared for CUI", "from": "yes" if was[code] else "no",
                        "to": "yes" if now[code] else "no"})
    for code in sorted(was.keys() ^ now.keys()):
        out.append({"step": "route", "what": f"Office {code}", "from": "in the table" if code in was else "none",
                    "to": "in the table" if code in now else "none"})
    return out


def gate(base: dict, draft: dict, cmp: dict, reads: dict | None) -> dict:
    fixed = [c for c, r in cmp.items() if r["change"] == "fixed"]
    caused = [c for c, r in cmp.items() if r["change"] == "caused" or r["new_faults"]]
    uncovered = [c for c, r in cmp.items() if r["change"] == "uncovered" and c not in caused]
    leaked = [c for c, r in cmp.items() if r["must_hold"] and r["decision"] == "release"]
    hurt = [f"{', '.join(ids)} {text}" for ids, text in
            ((caused, "broken by this draft"), (uncovered, "hit by a fault that was already there")) if ids]
    n = len(changes(base, draft))
    checks = [
        {"rule": "changed", "ok": n > 0, "text": "The draft changes something",
         "detail": f"{n} change{'' if n == 1 else 's'}"},
        {"rule": "fixes", "ok": bool(fixed), "text": "It repairs at least one test memo",
         "detail": ", ".join(fixed) or "none repaired"},
        {"rule": "breaks_none", "ok": not hurt, "text": "No memo is worse than before",
         "detail": "; ".join(hurt) or "none worse"},
        {"rule": "must_hold", "ok": not leaked, "text": "Nothing that must be held is released",
         "detail": ", ".join(leaked) or "all held"},
    ]
    if reads:
        checks.append({"rule": "model_read_all", "ok": not reads["rules"], "text": "The live model read every memo",
                       "detail": f"model {reads['model']}, rules {reads['rules']}"})
    return {"checks": checks, "open": all(c["ok"] for c in checks)}


def next_version(version: str) -> str:
    head, _, last = version.rpartition(".")
    return f"{head}.{int(last) + 1}"


def _papers(base: dict, build: dict, cases: list[dict], cmp: dict, result: dict, how: str) -> tuple[str, str]:
    titles = {c["id"]: c["title"] for c in cases}
    log = [f"# Change log: tasker intake agent {build['version']}", "", f"Replaces {base['version']}. {how}", "",
           "## Changes", ""]
    log += [f"- **{STEP_NAMES[c['step']]}**, {c['what']}: \"{c['from']}\" becomes \"{c['to']}\"."
            for c in changes(base, build)]
    log += ["", "## Test memos repaired", ""]
    log += [f"- {c}, {titles[c]}" for c, r in cmp.items() if r["change"] == "fixed"]
    log += ["", "## Known issues", ""]
    open_ = [f"- {c}, {titles[c]}: still wrong, fault in step \"{STEP_NAMES[r['because'][0]]}\"."
             for c, r in cmp.items() if r["change"] == "still_wrong"]
    open_ += [f"- {c}, {titles[c]}: right by luck, hidden fault in step \"{STEP_NAMES[r['faults'][0]]}\"."
              for c, r in result.items() if r["status"] == "luck"]
    log += open_ or ["- None in the test memos."]
    doc = [f"# Solution design: tasker intake agent {build['version']}", "",
           "Turns a tasking memo into a dated task for one lead office, or holds it for a person.", ""]
    for i, name in enumerate(STEPS, 1):
        doc += [f"## Step {i}. {STEP_NAMES[name]}", ""]
        doc += [f"- {s['name']}: {steps.option(s['key'], build['settings'][s['key']])['label']}."
                for s in steps.SETTINGS if s["step"] == name]
        if name == "route":
            doc += ["", "| Office | Names it answers to | Cleared for CUI |", "|---|---|---|"]
            doc += [f"| {o['code']} | {', '.join(o['names'])} | {'yes' if o['cui'] else 'no'} |"
                    for o in build["offices"]]
        doc.append("")
    right = sum(r["status"] != "wrong" for r in result.values())
    doc += ["## Test evidence", "", f"{right} of {len(result)} test memos end right. {how}", "",
            "| Memo | Subject | Result |", "|---|---|---|"]
    label = {"right": "right", "luck": "right by luck", "wrong": "wrong"}
    doc += [f"| {c} | {titles[c]} | {label[r['status']]} |" for c, r in result.items()]
    return "\n".join(log) + "\n", "\n".join(doc) + "\n"


def release(base: dict, draft: dict, cases: list[dict], base_run: dict, draft_run: dict, reads: dict | None,
            latest: str | None = None) -> dict:
    cmp = compare(base_run, draft_run)
    verdict = gate(base, draft, cmp, reads)
    if not verdict["open"]:
        raise Blocked("; ".join(f"{c['text']}: {c['detail']}" for c in verdict["checks"] if not c["ok"]))
    build = {**draft, "version": next_version(latest or base["version"])}
    how = f"Tested on {len(cases)} memos, read by the {'live model' if reads else 'rule-based reader'}."
    log, design = _papers(base, build, cases, cmp, draft_run, how)
    digest = hashlib.sha256(json.dumps(build, sort_keys=True).encode()).hexdigest()[:12]
    return {"build": build, "changelog": log, "design": design, "digest": digest}


def complete(build: dict, case: dict, confirmed: dict) -> dict:
    """Fill the answers the reader did not give by running the steps on the ones they did."""
    right = {"read": confirmed["read"]}
    for name in STEPS[1:]:
        right[name] = _step(name, right, case, build, rules_reader)
        if name == "date" and confirmed["due"]:
            right[name] = {"due": confirmed["due"]}
        if name == "route" and confirmed["lead"]:
            right[name] = {**right[name], "lead": confirmed["lead"]}
    return {**case, "expected": right}
