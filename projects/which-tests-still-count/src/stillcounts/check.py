"""Which results still count for the release on the table, and what is missing.

A result counts when it passed and everything it remembers is the same in this release.
Whatever cannot be read counts as changed.
"""

import difflib
import json
from datetime import date
from pathlib import Path

from . import fingerprint
from .paths import ROOT, requirement_print, table

STEPS = {  # step -> (version of the code, set of results)
    "today": ("b1228", "today"),
    "tested": ("b1228", "tested"),
    "comment": ("comment", "tested"),
    "number": ("number", "tested"),
}
A_NUMBER = "a number or a table it uses changed"
NOTHING_MISSING = "Nothing is missing. Now a person decides."


def records(built, name):
    return json.loads((Path(built) / "records" / f"{name}.json").read_text())


def day_words(iso):
    day = date.fromisoformat(iso)
    return f"{day:%B} {day.day}"


def _read(path):
    return path.read_text().splitlines() if path.exists() else []


def _line_map(old, new):
    """Line numbers of the old file that are still there, and where they are now."""
    blocks = difflib.SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks()
    return {a + i + 1: b + i + 1 for a, b, size in blocks for i in range(size)}


def _changed_text(old, new):
    """The lines that differ between two texts, as old and new."""
    pairs = []
    for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag != "equal":
            pairs.append({"old": [t.strip() for t in old[a:b] if t.strip()],
                          "new": [t.strip() for t in new[c:d] if t.strip()]})
    return [p for p in pairs if p["old"] or p["new"]]


def _function_text(path, name):
    """The source of one function, from its first line to the closing brace."""
    lines = _read(path)
    for start, line in enumerate(lines):
        if f" {name}(" in f" {line}" and not line.startswith((" ", "\t", "/")) and not line.rstrip().endswith(";"):
            for end in range(start, len(lines)):
                if lines[end] == "}":
                    return lines[start:end + 1]
    return []


def _why_function(built, record, release, key):
    """Old and new source of one function that is not the same any more."""
    file, name = key.split(":")
    was = built / "builds" / record["build"] / "src"
    old, new = _function_text(was / file, name), _function_text(release / "src" / file, name)
    if not new:
        return {"what": f"{name} is not there under that name any more", "diff": []}
    if old != new:
        return {"what": f"the lines of {name} changed", "diff": _changed_text(old, new)}
    return {"what": f"the lines of {name} are the same, but {A_NUMBER}",
            "diff": _changed_text(_code_only(_read(was / "warmer.h") + _read(was / file)),
                                  _code_only(_read(release / "src" / "warmer.h") + _read(release / "src" / file)))}


def _code_only(lines):
    return [line for line in lines if line.startswith(("#define", "static const"))]


def _judge(record, release, here, built, change_days):
    """The reasons why one result does not count. An empty list means it counts."""
    reasons = []
    if not record["passed"]:
        reasons.append({"short": "it did not pass", "diff": []})
    was = built / "builds" / record["build"]
    if (record["compiler"], record["options"]) != (here["compiler"], here["options"]):
        reasons.append({"short": "the compiler or its options changed",
                        "diff": _changed_text([record["compiler"], *record["options"]],
                                              [here["compiler"], *here["options"]])})
    name = f"t{record['test']:02d}"
    if here["tests"].get(name) != record["test_print"]:
        reasons.append({"short": "the test itself was changed after this run",
                        "diff": _changed_text(_read(was / "tests" / f"{name}.c"), _read(release / "tests" / f"{name}.c"))})
    text = here["requirements"].get(record["requirement"])
    if text is None or requirement_print(text) != record["requirement_print"]:
        before = {r["ID"]: r["Description"] for r in table(was / "requirements.csv")}[record["requirement"]]
        reasons.append({"short": "the text of the requirement was changed after this run",
                        "diff": _changed_text([before], [text or ""])})
    program = here["program"]
    changed = [key for key, print_ in record["functions"].items() if program.functions.get(key) != print_]
    for key in changed:
        function = key.split(":")[1]
        dated = [d for d in change_days.get(function, []) if d > record["built_on"]]
        why = _why_function(built, record, release, key)
        when = f"changed on {day_words(max(dated))}" if dated else "is not the same any more"
        reasons.append({"short": f"{function} {when}", "function": function, "changed_on": max(dated, default=""),
                        "what": why["what"], "diff": why["diff"]})
    if record["scope"] == "device" and program.program != record["program_print"] and not changed:
        reasons.append({"short": "it tests the whole device, and the program is not byte for byte the same",
                        "diff": []})
    return reasons


def _sentence(requirement, stale, untested):
    parts = []
    if stale:
        first = min(stale, key=lambda r: r["built_on"])
        dated = [why["changed_on"] for r in stale for why in r["reasons"] if why.get("changed_on")]
        reason = first["reasons"][0]["short"]
        if dated:
            reason = f"that code was changed on {day_words(max(dated))}"
        elif all(why.get("what", "").endswith(A_NUMBER) for r in stale for why in r["reasons"] if "function" in why) \
                and any("function" in why for why in first["reasons"]):
            reason = "a number that code uses is not the same any more"
        elif any("function" in why for why in first["reasons"]):
            reason = "that code is not the same any more"
        parts.append(f"tested with the build of {day_words(first['built_on'])}, and {reason}")
    if untested:
        count = len(untested)
        parts.append(f"{count} new or changed line{'s' if count > 1 else ''} of code that no test has ever run")
    return f"{requirement}: {'; also '.join(parts)}."


def _next_steps(stale, untested, writer):
    steps = []
    runners = {}
    for result in stale:
        runners.setdefault(result["runner"], []).append(str(result["test"]))
    for runner, numbers in runners.items():
        which = f"test {numbers[0]}" if len(numbers) == 1 else f"tests {', '.join(numbers[:-1])} and {numbers[-1]}"
        steps.append(f"{runner}: run {which} again.")
    if untested:
        steps.append(f"{writer}: write the test.")
    return " ".join(steps)


def _gaps(built, release, results):
    """Lines that differ from 2.3, are code, and that no counting result has run."""
    code = json.loads((release / "code_lines.json").read_text())
    covered, ran_by = set(), {}
    maps = {}
    for result in results:
        for file, lines in result["lines"].items():
            key = (result["build"], file)
            if key not in maps:
                maps[key] = _line_map(_read(built / "builds" / result["build"] / "src" / file),
                                      _read(release / "src" / file))
            for line in lines:
                now = maps[key].get(line)
                if now and result["counts"]:
                    covered.add((file, now))
                elif now:
                    ran_by.setdefault((file, now), set()).add(result["test"])
    gaps = []
    for file, lines in sorted(code.items()):
        old, new = _read(built / "builds" / "v23" / "src" / file), _read(release / "src" / file)
        unchanged = set(_line_map(old, new).values())
        for number, function in lines:
            if number not in unchanged and (file, number) not in covered:
                gaps.append({"file": file, "line": number, "function": function, "text": new[number - 1].strip(),
                             "ran_by": sorted(ran_by.get((file, number), ()))})
    return gaps


def decide(release, results, built, gaps=True):
    """Judge every result against the version in `release`. Nothing is taken from an earlier answer."""
    release, built = Path(release), Path(built)
    changes = table(ROOT / "data" / "changes.csv")
    change_days = {}
    for change in changes:
        change_days.setdefault(change["Component"], []).append(change["Created"])
    requirements = table(release / "requirements.csv")
    unread = ""
    try:
        here = json.loads((release / "compiler.json").read_text())
        here["program"] = fingerprint.load(release)
        here["tests"] = {p.stem: fingerprint.test_object(p) for p in (release / "testobj").glob("t*.o")}
        here["requirements"] = {r["ID"]: r["Description"] for r in requirements}
    except (fingerprint.Unreadable, OSError, ValueError) as error:
        unread = str(error)

    judged = []
    for record in results:
        if unread:
            reasons = [{"short": "a compiled file could not be read, so nothing is assumed unchanged", "diff": []}]
        else:
            reasons = _judge(record, release, here, built, change_days)
        judged.append({**record, "counts": not reasons, "reasons": reasons})

    found = _gaps(built, release, judged) if gaps and not unread else []
    rows, named = [], set()
    for requirement in sorted(requirements, key=lambda r: int(r["Harm rank"])):
        functions = requirement["Implemented in"].split()
        named.update(functions)
        own = [r for r in judged if r["requirement"] == requirement["ID"]]
        lines = [g for g in found if g["function"] in functions]
        untested = [g for g in lines if not g["ran_by"]]
        others = {t for g in lines for t in g["ran_by"]}
        stale = [r for r in judged if not r["counts"] and (r in own or r["test"] in others)]
        dated = [c for c in changes if c["Component"] in functions]
        rows.append({
            "id": requirement["ID"], "number": int(requirement["ID"].split("-")[1]), "name": requirement["Name"],
            "text": requirement["Description"], "harm": requirement["Harm if it fails"],
            "changes": [f"{c['Issue key']}, {day_words(c['Created'])}: {c['Summary']}" for c in dated],
            "tests": [{"test": r["test"], "title": r["title"], "day": day_words(r["day"]),
                       "build": day_words(r["built_on"]), "counts": r["counts"],
                       "why": "; ".join(w["short"] for w in r["reasons"]) or "everything it ran is the same"}
                      for r in own],
            "proven": bool(own) and not stale and not untested and not unread,
            "stale": [r["test"] for r in stale], "untested": untested,
            "sentence": "", "next": "", "evidence": [],
        })
        row = rows[-1]
        if not row["proven"] and not unread:
            row["sentence"] = _sentence(requirement["Name"], stale, untested) if own or untested \
                else f"{requirement['Name']}: no test result at all."
            row["next"] = _next_steps(stale, untested or ([] if own else [{}]), requirement["Test writer"])
            row["evidence"] = [{"test": r["test"], "title": r["title"], "reasons": r["reasons"]} for r in stale]

    loose = [g for g in found if g["function"] not in named and not g["ran_by"]]
    open_rows = [r for r in rows if not r["proven"]]
    points = [{"requirement": r["id"], "sentence": r["sentence"], "next": r["next"], "evidence": r["evidence"],
               "untested": r["untested"]} for r in open_rows if not unread]
    if loose:
        points.append({"requirement": "", "sentence": f"Code that no requirement names: {len(loose)} changed lines "
                       "that no test has run.", "next": "Software team: say what it is for.", "evidence": [],
                       "untested": loose})
    if unread:
        answer = "No. A compiled file could not be read, so every test has to run again."
    elif open_rows:
        answer = f"No. {len(open_rows)} of {len(rows)} {'is' if len(open_rows) == 1 else 'are'} not proven."
    elif loose:
        answer = "No. Some changed code has never been run by a test."
    else:
        answer = NOTHING_MISSING
    return {"answer": answer, "points": points, "requirements": rows, "results": judged,
            "total": len(judged), "to_run": sum(not r["counts"] for r in judged),
            "green": sum(r["passed"] for r in judged)}


def step(built, name):
    """One of the four prepared states of the code, judged now from the files."""
    built = Path(built)
    version, result_set = STEPS[name]
    decision = decide(built / "builds" / version, records(built, result_set), built)
    changed = []
    try:
        before = fingerprint.load(built / "builds" / "b1228").functions
        after = fingerprint.load(built / "builds" / version).functions
        changed = sorted(k.split(":")[1] for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    except fingerprint.Unreadable:
        pass
    return {**decision, "changed_functions": changed}
