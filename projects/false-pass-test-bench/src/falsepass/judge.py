"""Judges the tests themselves: a test counts only if correct systems pass it and broken ones do not."""
import hashlib
from dataclasses import asdict

from .module import Budget
from .requirements import Reading, Unclear, read
from .script import Program, ScriptError, parse, run
from .systems import BUILDS, broken, conforming

LABELS = {
    "good": "Good evidence",
    "defect": "Defect in build",
    "weak": "False pass",
    "too_strict": "Test is wrong",
    "no_test": "No test",
    "unclear": "Requirement unclear",
    "script_error": "Script error",
    "not_in_build": "Not in this build",
}


def readings_of(ws: dict) -> tuple[dict[str, Reading], dict[str, str]]:
    readings, problems = {}, {}
    for r in ws["requirements"]:
        try:
            readings[r["id"]] = read(r["text"])
        except Unclear as e:
            problems[r["id"]] = str(e)
    return readings, problems


def evidence_id(text: str, script: str, build: str) -> str:
    return hashlib.sha256("\0".join((text, script, build)).encode()).hexdigest()[:10]


def sentence(e: Exception) -> str:
    text = str(e)
    return text[:1].upper() + text[1:]


def judge_program(program: Program, readings: dict[str, Reading], rid: str, build: str, budget: Budget) -> dict:
    """The verdict on one parsed test, with what happened on every system."""
    focus = readings[rid]
    good = [{"name": s.name, "detail": s.detail, **asdict(run(program, s.spec, budget))}
            for s in conforming(readings.values(), focus)]
    bad = []
    for s in broken(readings.values(), focus):
        out = run(program, s.spec, budget)
        bad.append({"name": s.name, "detail": s.detail, "caught": out.result == "fail", **asdict(out)})
    on_build = run(program, BUILDS[build], budget)
    missed = [b["name"] for b in bad if not b["caught"]]
    first_bad = next((g for g in good if g["result"] != "pass"), None)
    if first_bad and first_bad["result"] != "fail":
        verdict, reason = "script_error", f"Line {first_bad['line']}: {first_bad['message']}."
    elif first_bad:
        verdict = "too_strict"
        reason = (f"It fails a system that meets the requirement ({first_bad['name'].lower()}). "
                  f"Line {first_bad['line']}: {first_bad['message']}.")
    elif on_build.result == "fail":
        verdict = "defect"
        reason = f"Correct systems pass, build {build} does not. Line {on_build.line}: {on_build.message}."
    elif missed:
        verdict = "weak"
        reason = f"It would also pass on: {', '.join(missed)}."
        if not on_build.asserts and on_build.result == "pass":
            reason = "It checks nothing: the script has no assert that runs."
    elif on_build.result != "pass":
        verdict, reason = "not_in_build", f"The test is good. In build {build}, {on_build.message}."
    else:
        verdict = "good"
        reason = f"Correct systems pass and all {len(bad)} broken systems fail."
    return {"verdict": verdict, "reason": reason, "conforming": good, "broken": bad, "build": asdict(on_build)}


def judge(ws: dict, budget: Budget | None = None) -> dict:
    budget = budget or Budget()
    readings, problems = readings_of(ws)
    texts = {r["id"]: r["text"] for r in ws["requirements"]}
    tests = []
    for t in ws["tests"]:
        rid = t["requirement"]
        base = {"id": t["id"], "requirement": rid, "title": t["title"], "conforming": [], "broken": [], "build": None,
                "evidence": evidence_id(texts[rid], t["script"], ws["build"])}
        if rid in problems:
            tests.append({**base, "verdict": "unclear", "reason": problems[rid]})
            continue
        try:
            program = parse(t["script"])
        except ScriptError as e:
            tests.append({**base, "verdict": "script_error", "reason": f"{sentence(e)}."})
            continue
        tests.append({**base, **judge_program(program, readings, rid, ws["build"], budget)})
    rows = [_requirement(r, readings.get(r["id"]), problems.get(r["id"]),
                         [t for t in tests if t["requirement"] == r["id"]]) for r in ws["requirements"]]
    return {
        "build": ws["build"], "requirements": rows, "tests": tests,
        "summary": {"tests": len(tests), "requirements": len(rows),
                    "passing": sum(bool(t["build"]) and t["build"]["result"] == "pass" for t in tests),
                    "good": sum(r["verdict"] == "good" for r in rows),
                    "defects": sum(r["verdict"] == "defect" for r in rows)}}


def _requirement(req: dict, reading: Reading | None, problem: str | None, tests: list[dict]) -> dict:
    row = {"id": req["id"], "meaning": reading.meaning if reading else "", "caught": 0, "tried": 0}
    if reading is None:
        return {**row, "verdict": "unclear", "reason": problem}
    systems = [s.name for s in broken([reading], reading)]
    sound = [t for t in tests if t["verdict"] not in ("too_strict", "script_error")]
    caught = {b["name"] for t in sound for b in t["broken"] if b["caught"]}
    missed = [s for s in systems if s not in caught]
    row |= {"caught": len(caught), "tried": len(systems)}
    if not tests:
        return {**row, "verdict": "no_test", "reason": "Nothing checks this requirement."}
    for verdict in ("defect", "script_error", "too_strict"):
        hit = next((t for t in tests if t["verdict"] == verdict), None)
        if hit:
            return {**row, "verdict": verdict, "reason": f"{hit['id']}: {hit['reason']}"}
    if missed:
        reason = tests[0]["reason"] if len(tests) == 1 else f"No test fails on: {', '.join(missed)}."
        return {**row, "verdict": "weak", "reason": reason}
    away = next((t for t in tests if t["build"]["result"] in ("not_in_build", "error")), None)
    if away:
        return {**row, "verdict": "not_in_build", "reason": f"The test is good, but {away['build']['message']}."}
    return {**row, "verdict": "good",
            "reason": f"Correct systems pass and all {len(systems)} broken systems fail."}
