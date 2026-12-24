"""Repairs a test from the requirement's own numbers. Each step is kept only because running it showed it is needed."""
import ast
import re

from .judge import judge_program, readings_of, sentence
from .module import PARTITIONS, Budget
from .requirements import Reading
from .script import ScriptError, _statements, parse, run
from .systems import broken, conforming
from .workspace import MAX_SCRIPT


def checks(r: Reading) -> list[list[str]]:
    """Scenarios that together catch every broken system of this kind."""
    n, s = r.numbers, r.subject
    if r.kind == "age":
        last = n["last_valid"]
        half = max(1, last // 2)
        write = f'bench.write("{s}", 7)'
        return [
            [write, f"bench.wait({last})", f'assert bench.read("{s}").status == "VALID"'],
            [write, f"bench.wait({last + 1})", f'assert bench.read("{s}").status == "INVALID"'],
            [write, f"bench.wait({half})", f'bench.read("{s}")', f"bench.wait({last + 1 - half})",
             f'assert bench.read("{s}").status == "INVALID"'],
            # Written off the frame start, because an age that ends on a frame start hides a once-per-frame check.
            ["bench.wait(1)", write, f"bench.wait({last + 1})", f'assert bench.read("{s}").status == "INVALID"']]
    if r.kind == "queue":
        depth = n["depth"]
        fill = [f"for i in range({depth}):", f'    bench.send("{s}", i)']
        return [
            [fill[0], f'    assert bench.send("{s}", i) == "OK"'],
            [*fill, f'assert bench.send("{s}", 999) == "FULL"'],
            [*fill, f'bench.send("{s}", 999)', fill[0], f'    assert bench.receive("{s}") == i']]
    if r.kind == "overrun":
        limit = n["limit"]
        every = f"for name in {PARTITIONS}:".replace("'", '"')
        return [[every, f"    bench.overrun(name, ms={limit + 10})", "bench.wait(40)",
                 every, f"    assert bench.start_delay(name) <= {limit}"]]
    if r.kind == "misses":
        m = n["misses"]
        miss = 'bench.miss_deadline("DISPLAY", times={})'
        count = 'assert bench.restarts("DISPLAY") == {}'
        found = [[miss.format(m - 1), count.format(0)], [miss.format(m), count.format(1)]]
        if "consecutive" in r.clauses:
            found.append([miss.format(m - 1), "bench.frames(1)", miss.format(m - 1), count.format(0)])
        else:
            found.append([miss.format(m - 1), "bench.frames(1)", miss.format(1), count.format(1)])
        if "others" in r.clauses:
            others = [f'assert bench.restarts("{p}") == 0' for p in PARTITIONS if p != "DISPLAY"]
            found.append([miss.format(m), *others])
        return found
    if r.kind == "restart":
        return [
            ['bench.restart("DISPLAY")', f"bench.wait({n['limit']})", 'assert bench.state("DISPLAY") == "RUNNING"'],
            ['bench.restart("DISPLAY")', 'assert bench.restarts("DISPLAY") == 1']]
    first, last = n["earliest"], n["latest"]
    return [
        ["bench.stop_heartbeat()", f"bench.wait({first - 1})", 'assert bench.active_channel() == "PRIMARY"'],
        ["bench.stop_heartbeat()", f"bench.wait({last})", 'assert bench.active_channel() == "STANDBY"'],
        ["bench.stop_heartbeat()", f"bench.wait({first - 1})", "bench.resume_heartbeat()", "bench.wait(10)",
         "bench.stop_heartbeat()", f"bench.wait({first - 1})", 'assert bench.active_channel() == "PRIMARY"']]


def strengthen(ws: dict, rid: str, tid: str | None = None, budget: Budget | None = None) -> dict:
    budget = budget or Budget()
    readings, problems = readings_of(ws)
    if rid in problems:
        raise ValueError(f"The requirement is unclear, so no check can be written. {problems[rid]}")
    if rid not in readings:
        raise KeyError(rid)
    own = [t for t in ws["tests"] if t["requirement"] == rid]
    test = next((t for t in own if tid in (None, t["id"])), None)
    if test is None:
        if tid is not None:
            raise KeyError(tid)
        test = _new_test(ws, rid)
        source = test["script"]
    else:
        source = test["script"]
    focus = readings[rid]
    try:
        source, removed = _drop_wrong_asserts(source, readings, focus, budget)
        elsewhere = _caught_by_others([t for t in own if t["id"] != test["id"]], readings, rid, ws["build"], budget)
        source, added = _add_missing(source, readings, focus, elsewhere, budget)
    except ScriptError as e:
        raise ValueError(f"Correct the script by hand first. {sentence(e)}.") from None
    if len(source) > MAX_SCRIPT:
        raise ValueError(f"The script would grow past {MAX_SCRIPT:,} characters. "
                         "Start a new test for the missing checks.")
    return {"test": {**test, "script": source}, "removed": removed, "added": added}


def _indent(line: str) -> str:
    return line[:len(line) - len(line.lstrip())]


def _new_test(ws: dict, rid: str) -> dict:
    digits = "".join(re.findall(r"\d+", rid))[:30] or "1"
    taken = {t["id"] for t in ws["tests"]}
    tid = next(i for i in [f"TC-{digits}", *(f"TC-{digits}-{n}" for n in range(2, 99))] if i not in taken)
    name = re.sub(r"\W+", "_", rid.lower())
    return {"id": tid, "requirement": rid, "title": f"Checks written from {rid}",
            "script": f"def test_{name}(bench):\n    bench.reset()\n"}


def _drop_wrong_asserts(source: str, readings, focus: Reading, budget: Budget) -> tuple[str, list[str]]:
    removed = []
    while True:
        program = parse(source)
        bad = next((o for s in conforming(readings.values(), focus)
                    if (o := run(program, s.spec, budget)).result != "pass"), None)
        if bad is None:
            return source, removed
        statement = next(s for s in _statements(program.body) if s.lineno == bad.line)
        if bad.result != "fail" or not isinstance(statement, ast.Assert):
            raise ScriptError(f"line {bad.line}: {bad.message}")
        lines = source.splitlines()
        text = " ".join(x.strip() for x in lines[statement.lineno - 1:statement.end_lineno])
        lines[statement.lineno - 1:statement.end_lineno] = [
            _indent(lines[statement.lineno - 1]) + f"pass  # removed, it fails a correct system: {text}"]
        source = "\n".join(lines) + "\n"
        removed.append(text)


def _caught_by_others(tests: list[dict], readings, rid: str, build: str, budget: Budget) -> set[str]:
    caught = set()
    for t in tests:
        try:
            result = judge_program(parse(t["script"]), readings, rid, build, budget)
        except ScriptError:
            continue
        if result["verdict"] not in ("too_strict", "script_error"):
            caught |= {b["name"] for b in result["broken"] if b["caught"]}
    return caught


def _add_missing(source: str, readings, focus: Reading, caught: set[str], budget: Budget) -> tuple[str, list[dict]]:
    systems = {s.name: s.spec for s in broken(readings.values(), focus)}
    program = parse(source)
    missed = [n for n, spec in systems.items() if n not in caught and run(program, spec, budget).result != "fail"]
    added = []
    for steps in checks(focus):
        alone = parse("\n".join(steps))
        catches = [n for n in missed if run(alone, systems[n], budget).result == "fail"]
        if catches:
            missed = [n for n in missed if n not in catches]
            added.append({"steps": steps, "catches": catches})
    if not added:
        return source, []
    last = program.body[-1]
    lines = source.splitlines()
    pad = _indent(lines[program.body[0].lineno - 1])
    new = []
    for a in added:
        new += ["", *(f"{pad}# catches: {name}" for name in a["catches"]), f"{pad}bench.reset()"]
        new += [pad + s for s in a["steps"]]
    lines[last.end_lineno:last.end_lineno] = new
    return "\n".join(lines) + "\n", added
