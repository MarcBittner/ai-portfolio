"""Everything that needs a compiler: build each version, run the tests, write down what they ran.

Run it with `python -m stillcounts.build --out built`. The server needs only its output.
"""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import fingerprint
from .paths import ROOT, requirement_print, table

PRACTICE_TESTS = range(1, 21)


def _do(*command, cwd=None, env=None):
    return subprocess.run(command, cwd=cwd, env=env, check=True, capture_output=True, text=True, timeout=120).stdout


def _compiler():
    return f"gcc {_do('gcc', '-dumpfullversion').strip()} for {_do('gcc', '-dumpmachine').strip()}"


def _patched(work, patch):
    """A copy of the sources and the requirements with one patch on top."""
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(ROOT / "firmware", work / "firmware", ignore=shutil.ignore_patterns("history", "practice"))
    shutil.copytree(ROOT / "data", work / "data")
    if patch:
        _do("patch", "-p1", "-s", "--fuzz=0", "-i", str(ROOT / patch), cwd=work)
    return work


def _compile(source, target, options, include, extra=()):
    _do("gcc", *options, *extra, *[f"-I{d}" for d in include], "-c", str(source), "-o", str(target))


def snapshot(work, target, patch=None):
    """Write one version: its sources, its release object files and its compiled tests."""
    work = _patched(work, patch)
    firmware = work / "firmware"
    options = (firmware / "options.txt").read_text().split()
    for folder in ("src", "tests", "obj", "testobj"):
        (target / folder).mkdir(parents=True, exist_ok=True)
    for source in sorted((firmware / "src").iterdir()):
        shutil.copy(source, target / "src" / source.name)
    for source in sorted((firmware / "tests").iterdir()):
        shutil.copy(source, target / "tests" / source.name)
    shutil.copy(work / "data" / "requirements.csv", target / "requirements.csv")
    parts = sorted(p.stem for p in (target / "src").glob("*.c"))
    (target / "parts.txt").write_text(" ".join(parts))
    for part in parts:
        _compile(target / "src" / f"{part}.c", target / "obj" / f"{part}.o", options, [target / "src"])
    for source in sorted((target / "tests").glob("t*.c")):
        _compile(source, target / "testobj" / f"{source.stem}.o", options, [target / "src", target / "tests"])
    (target / "compiler.json").write_text(json.dumps({"compiler": _compiler(), "options": options}))
    return target


def _coverage_build(version, work):
    """The same sources and options again, with gcov's counters."""
    options = json.loads((version / "compiler.json").read_text())["options"]
    work.mkdir(parents=True)
    for part in (version / "parts.txt").read_text().split():
        _compile(version / "src" / f"{part}.c", work / f"{part}.o", options, [version / "src"], ["--coverage"])
    return options


def _run_covered(version, objects, number, work):
    """Run one test alone, with counters of its own, and read what gcov saw."""
    options = json.loads((version / "compiler.json").read_text())["options"]
    name = f"t{number:02d}"
    counters = work / name
    counters.mkdir()
    binary = counters / name
    _compile(version / "tests" / f"{name}.c", counters / "test.o", options, [version / "src", version / "tests"])
    _do("gcc", "--coverage", str(counters / "test.o"), *map(str, sorted(objects.glob("*.o"))), "-o", str(binary))
    env = {**os.environ, "GCOV_PREFIX": str(counters), "GCOV_PREFIX_STRIP": "99"}
    passed = subprocess.run([str(binary)], env=env, check=False, capture_output=True, timeout=10).returncode == 0
    ran_functions, ran_lines, code_lines = [], {}, {}
    for notes in sorted(objects.glob("*.gcno")):
        shutil.copy(notes, counters / notes.name)
        report = json.loads(_do("gcov", "--json-format", "--stdout", str(counters / f"{notes.stem}.gcda"),
                                cwd=version / "src"))
        for file in report["files"]:
            source = Path(file["file"]).name
            if not source.endswith(".c"):
                continue
            ran_functions += [f"{source}:{f['name']}" for f in file["functions"] if f["execution_count"]]
            code_lines[source] = [[line["line_number"], line.get("function_name", "")] for line in file["lines"]]
            hit = sorted({line["line_number"] for line in file["lines"] if line["count"]})
            if hit:
                ran_lines[source] = hit
    return passed, sorted(ran_functions), ran_lines, code_lines


def run_and_record(version, build_name, build_day, runs, work, tests):
    """Run each (test, day) on one version and write what the result has to remember."""
    objects = work / "cov"
    _coverage_build(version, objects)
    compiler = json.loads((version / "compiler.json").read_text())
    program = fingerprint.load(version)
    texts = {r["ID"]: r["Description"] for r in table(version / "requirements.csv")}
    records, code_lines = [], {}
    for number, day in runs:
        passed, functions, lines, code_lines = _run_covered(version, objects, number, work)
        test = tests[number]
        records.append({
            "test": number, "title": test["Title"], "requirement": test["Requirement"], "scope": test["Scope"],
            "runner": test["Runner"], "build": build_name, "built_on": build_day, "day": day, "passed": passed,
            **compiler,
            "test_print": fingerprint.test_object(version / "testobj" / f"t{number:02d}.o"),
            "requirement_print": requirement_print(texts[test["Requirement"]]),
            "functions": {key: program.functions[key] for key in functions},
            "lines": lines,
            "program_print": program.program if test["Scope"] == "device" else "",
        })
    return records, code_lines


def _run_plain(case, number, work):
    """A practice change: link the release objects and see whether the test passes."""
    binary = work / f"t{number:02d}"
    linked = subprocess.run(
        ["gcc", str(case / "testobj" / f"t{number:02d}.o"), *map(str, sorted((case / "obj").glob("*.o"))),
         "-o", str(binary)], check=False, capture_output=True, text=True, timeout=60)
    linked.check_returncode()
    return subprocess.run([str(binary)], check=False, capture_output=True, timeout=10).returncode == 0


def _practice_case(row, out, scratch):
    number = row["ID"]
    work = scratch / f"case{number}"
    case = snapshot(work / "tree", out / "cases" / number, row["Patch"])
    results = {str(t): _run_plain(case, t, work) for t in PRACTICE_TESTS}
    (case / "run.json").write_text(json.dumps({"change": row["Change"], "passed": results}))


def build(out, jobs=2):
    out = Path(out)
    shutil.rmtree(out, ignore_errors=True)
    (out / "records").mkdir(parents=True)
    tests = {int(r["ID"]): r for r in table(ROOT / "data" / "tests.csv")}
    history = table(ROOT / "data" / "history.csv")
    builds = {r["Build"]: r for r in table(ROOT / "data" / "builds.csv")}
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        records = []
        for name, row in builds.items():
            version = snapshot(scratch / "tree", out / "builds" / name, row["Patch"] or None)
            runs = [(int(h["Test"]), h["Day"]) for h in history if h["Build"] == name]
            made, code_lines = run_and_record(version, name, row["Date"], runs, scratch / f"run-{name}", tests)
            records += made
            (version / "code_lines.json").write_text(json.dumps(code_lines))
        release = out / "builds" / "b1228"
        day = builds["b1228"]["Date"]
        snapshot(scratch / "tree", out / "builds" / "v23", "firmware/history/v23.patch")

        # The release as it stands, then the two tests the team runs next, on the same build.
        records.sort(key=lambda r: r["test"])
        (out / "records" / "today.json").write_text(json.dumps(records))
        again, _ = run_and_record(release, "b1228", day, [(9, "2027-01-04"), (21, "2027-01-04")],
                                  scratch / "next", tests)
        kept = [r for r in records if r["test"] not in {a["test"] for a in again}]
        (out / "records" / "tested.json").write_text(json.dumps(sorted(kept + again, key=lambda r: r["test"])))
        baseline, _ = run_and_record(release, "b1228", day, [(t, day) for t in PRACTICE_TESTS],
                                     scratch / "base", tests)
        (out / "records" / "baseline.json").write_text(json.dumps(baseline))

        for name, patch in (("comment", "firmware/practice/01.patch"), ("number", "firmware/practice/06.patch")):
            version = snapshot(scratch / "tree", out / "builds" / name, patch)
            _coverage_build(version, scratch / f"lines-{name}")
            _, _, _, code_lines = _run_covered(version, scratch / f"lines-{name}", 1, scratch / f"lines-{name}")
            (version / "code_lines.json").write_text(json.dumps(code_lines))

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(lambda row: _practice_case(row, out, scratch), table(ROOT / "data" / "practice.csv")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="built")
    parser.add_argument("--jobs", type=int, default=2)
    arguments = parser.parse_args()
    build(arguments.out, arguments.jobs)
