"""Random small companies, full of clashes. Whatever the files say, holding what is left must make the run safe and final."""
import random

import pytest

from hrsync import check, run
from hrsync.parse import InputError

DAY = "2026-12-07"
FIRST, LAST = ["Ann", "Bo", "Cy", "Di", "Ed", "Flo"], ["Ray", "Fox", "Lee", "Moe"]


def company(r):
    def mail():
        return f"{r.choice(FIRST + LAST).lower()}{r.choice(['', '1'])}@x.example"
    hr = "Employee ID,First Name,Last Name,Work Email,Worker Status,Start Date,Last Day,Department\n"
    for i in range(1, r.randint(2, 8)):
        hr += ",".join([str(i if r.random() < .8 else r.randint(1, 3)), r.choice(FIRST), r.choice(LAST), r.choice([mail(), ""]),
                        r.choice(["Active", "Active", "Terminated", "On leave"]), r.choice(["2020-01-01", "2026-12-20", ""]),
                        r.choice(["", "", "2026-11-01", DAY, "2027-03-01"]), r.choice("AB")]) + "\n"
    accounts = {mail() for _ in range(r.randint(1, 7))}
    directory = "Email,First Name,Last Name,Employee ID,State,Last Sign-in,Created,Aliases,Department,Used By\n"
    for m in sorted(accounts):
        directory += ",".join([m, r.choice(FIRST), r.choice([*LAST, ""]), r.choice(["", "1", "2", "3", "9"]),
                               r.choice(["active", "active", "suspended"]), r.choice(["2026-12-06", "2025-01-01", ""]),
                               r.choice(["2020-01-01", ""]), r.choice(["", mail()]), r.choice("AB"), r.choice(["", "job"])]) + "\n"
    return hr, directory


@pytest.mark.parametrize("match", list(check.MATCHES))
@pytest.mark.parametrize("unknown", list(check.UNKNOWN))
def test_held_run_is_safe_final_and_the_same_after_a_silence(match, unknown):
    rules, tried = {"match": match, "unknown": unknown}, 0
    for seed in range(150):
        r = random.Random(seed)
        hr, directory = company(r)
        try:
            result = check.evaluate(hr, directory, DAY, rules, [])
        except InputError:
            continue
        tried += 1
        decisions = []
        for _ in range(5):
            decisions += [{"kind": "hold", "target": f["target"]} for f in result["findings"]]
            result = check.evaluate(hr, directory, DAY, rules, decisions)
        assert result["ready"], seed
        whole = run.first(hr, directory, DAY, rules, decisions)
        assert whole["status"] == "done", seed
        part = run.first(hr, directory, DAY, rules, decisions, stop_after=r.randint(0, 4))
        if part["status"] == "stopped":
            part = run.resume(part["directory"], part["steps"], DAY)
        assert part["directory"] == whole["directory"], seed
        assert check.evaluate(hr, whole["directory"], DAY, rules, decisions, strict=False)["changes"] == [], seed
    assert tried > 60
