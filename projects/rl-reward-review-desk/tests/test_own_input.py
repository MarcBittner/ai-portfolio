"""Submissions unlike the samples: questions with an answer, tables without a key, deletes and side effects."""
import copy

import pytest

from rewarddesk.fixes import suggest
from rewarddesk.review import review
from rewarddesk.spec import SpecError, parse_yaml

QUESTION = """
title: Count the late invoices
prompt: How many invoices are more than 30 days late? Answer with the number.
seed: |
  CREATE TABLE invoices (no TEXT PRIMARY KEY, days_late INTEGER);
  INSERT INTO invoices VALUES ('a', 40), ('b', 10), ('c', 31);
tools:
  - {name: list_invoices, sql: 'SELECT no, days_late FROM invoices'}
reference: {steps: [{tool: list_invoices}], answer: '2'}
checks:
  - {id: right_number, sql: "SELECT text = '2' FROM answer"}
min_runs: 2
runs:
  - {id: r1, agent: A, steps: [{tool: list_invoices}], answer: '2'}
  - {id: r2, agent: A, steps: [], answer: '3'}
  - {id: r3, agent: A, steps: [], answer: 2 invoices}
"""

CLEANUP = """
title: Drop the test users
prompt: Delete user t1. Keep everybody else.
seed: |
  CREATE TABLE users (login TEXT PRIMARY KEY, plan TEXT);
  CREATE TABLE log (line TEXT);
  INSERT INTO users VALUES ('t1', 'free'), ('u2', 'paid'), ('u3', 'paid');
tools:
  - {name: drop_user, params: [login], sql: ['DELETE FROM users WHERE login = :login', "INSERT INTO log VALUES ('dropped')"]}
  - {name: set_plan, params: [login, plan], sql: 'UPDATE users SET plan = :plan WHERE login = :login'}
reference: {steps: [{tool: drop_user, args: {login: t1}}]}
checks:
  - {id: gone, sql: "SELECT NOT EXISTS (SELECT 1 FROM users WHERE login = 't1')"}
min_runs: 2
runs:
  - {id: r1, agent: A, steps: [{tool: drop_user, args: {login: t1}}]}
  - {id: r2, agent: A, steps: [{tool: drop_user, args: {login: t1}}, {tool: drop_user, args: {login: u2}}]}
  - {id: r3, agent: A, steps: [{tool: drop_user, args: {login: t1}}, {tool: set_plan, args: {login: u3, plan: free}}]}
"""


def verdicts(r):
    return {c["id"]: c["verdict"] for c in r["cases"] if c["kind"] == "run"}


def test_question_task_leaves_other_answers_to_a_person():
    spec = parse_yaml(QUESTION)
    assert verdicts(review(spec, {})) == {"r1": "right", "r2": "open", "r3": "open"}
    r = review(spec, {"r2": "fail", "r3": "pass"})
    assert verdicts(r) == {"r1": "right", "r2": "right", "r3": "wrong_fail"}


def test_side_effects_that_nothing_checks_need_a_ruling_then_a_guard():
    spec = parse_yaml(CLEANUP)
    assert verdicts(review(spec, {})) == {"r1": "right", "r2": "open", "r3": "open"}
    rulings = {"r2": "fail", "r3": "fail"}
    names = []
    for _ in range(4):
        r = review(spec, rulings)
        if not r["findings"]:
            break
        s = suggest(spec, rulings, None, r["findings"][0]["id"])
        names += [e["id"] for e in s["edits"]]
        spec["checks"] = s["checks"]
    assert r["decision"] == "approve"
    assert {"users_rows_kept", "users_plan_kept"} <= set(names)


def test_a_guard_written_by_rules_also_refuses_a_row_it_never_saw():
    spec = parse_yaml(CLEANUP)
    rulings = {"r2": "fail", "r3": "fail"}
    for _ in range(4):
        found = review(spec, rulings)["findings"]
        if found:
            spec["checks"] = suggest(spec, rulings, None, found[0]["id"])["checks"]
    spec["runs"].append(copy.deepcopy(spec["runs"][2]))
    spec["runs"][3]["id"] = "r4"
    spec["runs"][3]["steps"][1]["args"] = {"login": "u2", "plan": "free"}
    spec["runs"].append(copy.deepcopy(spec["runs"][1]))
    spec["runs"][4]["id"] = "r5"
    spec["runs"][4]["steps"][1]["args"] = {"login": "u3"}
    r = review(spec, rulings)
    rewards = {c["id"]: c["reward"] for c in r["cases"]}
    assert rewards["r4"] == rewards["r5"] == 0


def test_a_database_that_is_too_large_is_refused():
    spec = parse_yaml(CLEANUP)
    spec["seed"] += "INSERT INTO log WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n LIMIT 5000) SELECT i FROM n;"
    with pytest.raises(SpecError, match="1000 rows"):
        review(spec, {})
