"""The seating program against an exact solver on five small schools. The README states the largest gap."""

import re
from pathlib import Path

import pytest

from app.school import make
from app.seat import seat
from app.versions import today

pywraplp = pytest.importorskip("ortools.linear_solver.pywraplp")


def exact(school):
    m = pywraplp.Solver.CreateSolver("SCIP")
    everything, by_class = [], {}
    for person in school["students"]:
        mine = {c["id"]: (m.BoolVar(""), c) for c in school["classes"] if c["course"] in person["wants"]}
        for period in range(1, school["periods"] + 1):
            m.Add(sum(v for v, c in mine.values() if c["period"] == period) <= 1)
        for course in person["wants"]:
            m.Add(sum(v for v, c in mine.values() if c["course"] == course) <= 1)
        for i, (v, _) in mine.items():
            by_class.setdefault(i, []).append(v)
            everything.append(v)
    for c in school["classes"]:
        m.Add(sum(by_class.get(c["id"], [])) <= c["size"])
    m.Maximize(sum(everything))
    m.SetTimeLimit(60000)
    assert m.Solve() == pywraplp.Solver.OPTIMAL
    return round(m.Objective().Value())


def test_gap_to_the_exact_answer():
    gaps = []
    for seed in (11, 12, 13, 14, 15):
        school = make(seed, students=90)
        best, ours = exact(school), sum(map(len, seat(school, today).values()))
        gaps.append((best - ours, best))
        print(seed, "exact", best, "ours", ours)
    written = re.search(r"largest gap: (\d+) of (\d+)", (Path(__file__).parent.parent / "README.md").read_text())
    assert max(gaps) == (int(written.group(1)), int(written.group(2))), gaps
