"""Cases worked out by hand. A small log: ten accounts fail from one address, one person fails ten times from another."""
import pytest

from proofbench import samples
from proofbench.prove import Case, Checker, Exercise, Typed, apply, prove, told
from proofbench.sql import Limit, limits, rewrites, slips

HEAD = "time,account,ip,result"


def log(*rows: tuple) -> str:
    return "\n".join([HEAD, *(",".join(r) for r in rows)])


def fails(ip: str, accounts: list[str]) -> list[tuple]:
    return [(f"09:{i:02}", a, ip, "failure") for i, a in enumerate(accounts)]


TEN = list("abcdefghij")
SPRAY = log(*fails("9.9.9.9", TEN), ("10:00", "a", "1.1.1.1", "success"))
FORGOT = log(*fails("2.2.2.2", ["a"] * 10), ("10:00", "a", "2.2.2.2", "success"))
GOOD = "SELECT ip FROM t WHERE result = 'failure' GROUP BY ip HAVING COUNT(DISTINCT account) >= 10"
NAIVE = "SELECT ip FROM t WHERE result = 'failure' GROUP BY ip HAVING COUNT(*) >= 10"


def make(**more) -> Exercise:
    return Exercise(**{
        "id": "x", "title": "Spray", "table": "t", "csv": SPRAY, "expected": ["9.9.9.9"], "solution": GOOD,
        "task": "Return the ip that failed on 10 or more accounts.",
        "taught": ["GROUP BY", "HAVING", "COUNT(DISTINCT)"],
        "cases": [Case(id="forgot", name="Forgot", kind="harmless", csv=FORGOT, expected=[])], **more})


def kinds(r: dict) -> list[str]:
    return [f["kind"] for f in r["findings"]]


def answer(r: dict, label: str) -> dict:
    return next(a for a in r["answers"] if a["label"].startswith(label))


def test_a_model_answer_that_flags_a_forgotten_password_is_caught_and_repaired():
    ex = make(solution=NAIVE)
    r = prove(ex)
    f = r["findings"][0]
    assert f["kind"] == "answer" and "2.2.2.2" in f["text"]
    fixed = apply(ex, f["fixes"][0]["patch"])
    assert "COUNT(DISTINCT account)" in fixed.solution
    assert "answer" not in kinds(prove(fixed))


def test_wrong_answers_pass_a_checker_that_sees_one_log_and_fail_after_the_fix():
    r = prove(make())
    # On the lesson log 10 rows = 10 accounts, so counting rows gives the same result there.
    assert answer(r, "Counts every row")["group"] == "wrong passes"
    assert answer(r, "Types the result")["group"] == "wrong passes"
    loose = r["findings"][-1]
    assert loose["kind"] == "loose"
    after = prove(apply(make(), loose["fixes"][0]["patch"]))
    assert after["ready"] and after["counts"]["wrong passes"] == 0


def test_the_edge_log_is_the_smallest_one_that_still_counts():
    r = prove(make())
    built = {c["id"]: c for c in r["cases"] if c["built"]}
    assert len(built["edge-in"]["csv"].splitlines()) == 11 and built["edge-in"]["expected"] == ["9.9.9.9"]
    assert len(built["edge-out"]["csv"].splitlines()) == 10 and built["edge-out"]["expected"] == []


def test_the_smallest_set_of_logs_is_chosen():
    # "Counts every row" and the typed result both fail on the forgotten password: one log is enough for these two.
    r = prove(make(task="Return the ip of the attacker.", solution=GOOD))
    loose = next(f for f in r["findings"] if f["kind"] == "loose")
    assert loose["fixes"][0]["patch"]["checker"]["runs_on"][0] == "forgot"


def test_a_number_the_task_does_not_say_is_a_finding_and_other_numbers_stay_fair():
    r = prove(make(task="Return the ip of the attacker."))
    assert "told" in kinds(r)
    assert answer(r, "Uses 5")["group"] == "guess"
    fix = next(f for f in r["findings"] if f["kind"] == "told")["fixes"][0]["patch"]
    after = prove(apply(make(task="Return the ip of the attacker."), fix))
    assert "told" not in kinds(after)
    assert answer(after, "Uses 5")["fact"] == "wrong"


@pytest.mark.parametrize("task, limit, result", [
    ("Report 10 or more accounts", Limit("n", ">=", "10"), (True, True)),
    ("Report at least ten accounts", Limit("n", ">=", "10"), (True, True)),
    ("Report about 10 accounts", Limit("n", ">=", "10"), (True, False)),
    ("Report 100 accounts", Limit("n", ">=", "10"), (False, False)),
    ("Report more than 10 accounts", Limit("n", ">", "10"), (True, True)),
    ("Within 10 minutes", Limit("gap", "<=", "600"), (True, True)),
])
def test_what_counts_as_told(task, limit, result):
    assert told(limit, task) == result


def test_right_answers_marked_wrong_for_something_the_task_never_asked():
    solution = "SELECT ip AS attacker FROM t WHERE result = 'failure' GROUP BY ip HAVING COUNT(DISTINCT account) >= 10"
    other = "SELECT ip FROM (SELECT DISTINCT ip, account FROM t WHERE result = 'failure') GROUP BY 1 HAVING COUNT(*) > 9"
    ex = make(solution=solution, checker=Checker(columns=True, contains=["COUNT(DISTINCT"]),
              answers=[Typed(label="Tester", sql=other)])
    r = prove(ex)
    row = answer(r, "Tester")
    assert row["group"] == "right fails" and "COUNT(DISTINCT" in row["why"] and "columns" in row["why"]
    unfair = next(f for f in r["findings"] if f["kind"] == "unfair")
    loosened = prove(apply(ex, unfair["fixes"][0]["patch"]))
    assert answer(loosened, "Tester")["group"] == "right passes"
    asked = prove(apply(ex, unfair["fixes"][1]["patch"]))
    assert answer(asked, "Tester")["group"] == "fair" and "unfair" not in kinds(asked)


def test_an_attack_no_small_change_can_catch_has_to_be_told():
    wide = Case(id="wide", name="Many addresses", csv=log(*[(f"09:{i}", a, f"5.5.5.{i}", "failure") for i, a in enumerate(TEN)],
                ("10:00", "z", "7.7.7.7", "failure")), expected=[f"5.5.5.{i}" for i in range(10)], story="One try each.")
    ex = make(cases=[wide])
    r = prove(ex)
    limit = next(f for f in r["findings"] if f["kind"] == "limit")
    told_ex = apply(ex, limit["fixes"][0]["patch"])
    assert "Known limit" in told_ex.task and "limit" not in kinds(prove(told_ex))


def test_a_construct_no_earlier_lesson_teaches():
    ex = make(taught=["GROUP BY", "HAVING"])
    f = next(f for f in prove(ex)["findings"] if f["kind"] == "taught")
    assert "COUNT(DISTINCT)" in f["title"]
    for fix in f["fixes"]:
        assert "taught" not in kinds(prove(apply(ex, fix["patch"])))


def test_model_answer_that_does_not_run_or_does_not_solve_the_lesson():
    assert "no such column: adress" in prove(make(solution="SELECT adress FROM t"))["findings"][0]["text"]
    assert "misses 9.9.9.9" in prove(make(solution="SELECT ip FROM t WHERE 1 = 0"))["findings"][0]["text"]
    assert "Write down" in prove(make(expected=[]))["findings"][0]["text"]


@pytest.mark.parametrize("sql", [
    "DELETE FROM t", "ATTACH 'x' AS y", "PRAGMA table_info(t)", "SELECT load_extension('x')", "SELECT 1; SELECT 2",
    "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT SUM(x) FROM n", "", "SELECT zeroblob(1000000000)",
    "'", "SELECT (((", "\x00",
])
def test_hostile_or_broken_sql_is_an_ordinary_finding(sql):
    r = prove(make(solution=sql))
    assert not r["ready"] and r["findings"][0]["kind"] == "answer"


def test_a_database_message_does_not_repeat_a_very_long_query():
    assert len(prove(make(solution="x" * 3990))["findings"][0]["text"]) < 260


@pytest.mark.parametrize("csv, says", [
    ("", "empty"), ("time,account\n1", "line 2 has 1 values"), ("a b,c\n1,2", "cannot be a column name"),
    ("time,account,ip,result\n" + "1,a,b,c\n" * 401, "up to 400"), ("a,A\n1,2", "same name"),
])
def test_a_log_that_cannot_be_read_names_the_line(csv, says):
    with pytest.raises(ValueError, match=says):
        prove(make(csv=csv))


def test_numbers_and_leading_zeros_keep_their_value():
    ex = make(csv="id,n\n007,1\n010,2", table="t", expected=["007"], solution="SELECT id FROM t WHERE n = 1", cases=[], task="x")
    assert prove(ex)["findings"][:1] == [] or prove(ex)["findings"][0]["kind"] != "answer"


def test_slips_and_rewrites_read_the_query():
    labels = [a.label for a in slips("SELECT ip FROM t WHERE a = 'x' AND b BETWEEN 1 AND 3 GROUP BY ip", ["ip", "a", "b"], {})]
    assert "Leaves out a = 'x'" in labels and "Leaves out b BETWEEN 1 AND 3" in labels
    assert limits("SELECT 1 FROM t HAVING MAX(gap) - MIN(gap) <= 5 AND n>3")[-1] == Limit("n", ">", "3")
    nested = rewrites("SELECT ip, COUNT(*) AS n FROM t GROUP BY ip HAVING COUNT(*) >= 3 ORDER BY n", ("ip", "n"), "ip")
    outer = next(a.sql for a in nested if a.label.startswith("Filters in an outer"))
    assert "HAVING" not in outer and outer.endswith("WHERE n >= 3")


# Each step is the first button of the first finding.
@pytest.mark.parametrize("name, steps", [
    ("spray", ["answer", "limit", "taught", "told", "loose"]), ("guess", ["unfair", "loose"]),
    ("beacon", ["limit", "limit", "taught", "loose"]), ("into", []),
])
def test_the_sample_exercises_reach_ready_by_their_own_fixes(name, steps):
    ex = next(e for e in samples.load()["exercises"] if e.id == name)
    seen = []
    while not (r := prove(ex))["ready"]:
        seen.append(r["findings"][0]["kind"])
        ex = apply(ex, r["findings"][0]["fixes"][0]["patch"])
        assert len(seen) < 9
    assert seen == steps
    assert r["counts"]["wrong passes"] == r["counts"]["right fails"] == 0
