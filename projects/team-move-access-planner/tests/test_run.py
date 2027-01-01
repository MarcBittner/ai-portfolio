import httpx

from teammove import main, runner


def do(visitor, person="dana", step="monday", decisions=None, fail=False):
    body = {"person": person, "step": step, "practice_failure": fail}
    body["decisions"] = {"accounting:export": "take"} if decisions is None else decisions
    answer = visitor.post("/api/do", json=body)
    assert answer.status_code == 200, answer.text
    return answer.json()


def held(state):
    return {f"{tool['key']}:{right['key']}" for tool in state["tools"] for right in tool["rights"]}


def writes(state):
    return [(w["tool"], w["action"]) for w in state["writes"] if w["status"] < 300]


def test_new_access_on_the_day_and_old_access_stays_for_the_hand_over(visitor):
    state = do(visitor)
    assert state["run"]["state"] == "handover"
    now = held(state)
    assert {"payments:release", "accounting:cash", "mail:treasury"} <= now
    assert {"mail:ap", "accounting:bills", "tickets:invoices", "accounting:export"} <= now
    assert "payments:enter" not in now


def test_old_access_goes_at_the_end_and_the_unused_seat_is_closed(visitor):
    do(visitor)
    state = do(visitor, step="end")
    assert state["run"]["state"] == "done"
    assert held(state) == {"mail:staff", "mail:treasury", "wiki:everyone", "wiki:finance",
                           "accounting:cash", "payments:release"}
    tickets = next(tool for tool in state["tools"] if tool["key"] == "tickets")
    assert tickets["account"] == "closed"
    rows = {row["right_key"]: row for row in state["audit"]}
    assert rows["accounting:export"]["until"] == "19 Jan 2027"
    assert rows["accounting:export"]["approved_by"] == "Mara Quist"
    assert rows["payments:enter"]["until"] == "4 Jan 2027"


def test_a_tool_error_stops_the_run_and_says_what_is_left(visitor):
    state = do(visitor, fail=True)
    run = state["run"]
    assert run["state"] == "stopped"
    statuses = [step["status"] for step in run["steps"]]
    failed = statuses.index("failed")
    assert failed > 0
    assert set(statuses[:failed]) == {"done"}
    assert set(statuses[failed + 1:]) == {"not done"}
    assert "503" in run["message"]
    assert not {"payments:enter", "payments:release"} <= held(state)


def test_pressing_again_finishes_and_sends_nothing_twice(visitor):
    first = do(visitor, fail=True)
    done_before = [s for s in first["run"]["steps"] if s["status"] == "done"]
    state = do(visitor)
    assert state["run"]["state"] == "handover"
    again = [s["status"] for s in state["run"]["steps"]]
    assert again.count("already done") == len(done_before)
    assert "failed" not in again and "not done" not in again
    accepted = writes(state)
    assert len(accepted) == len(set(accepted))
    clean = do_fresh(visitor)
    assert sorted(accepted) == sorted(writes(clean))


def do_fresh(visitor):
    visitor.post("/api/reset")
    return do(visitor)


def test_the_rule_is_checked_against_the_tool_before_each_grant(visitor, monkeypatch):
    real = runner.monday_steps
    monkeypatch.setattr(runner, "monday_steps", lambda plan: [s for s in real(plan) if s.kind != "remove"])
    state = do(visitor)
    assert state["run"]["state"] == "stopped"
    assert "enter a payment and release it" in state["run"]["message"]
    assert "payments:release" not in held(state)


def test_a_tool_that_does_not_answer_stops_the_run(visitor, monkeypatch):
    real = runner.Tool.send

    def silent(tool, method, path, **kwargs):
        if method == "GET":
            return real(tool, method, path, **kwargs)
        raise httpx.ConnectTimeout("no answer")

    monkeypatch.setattr(runner.Tool, "send", silent)
    state = do(visitor)
    assert state["run"]["state"] == "stopped"
    assert "did not answer" in state["run"]["message"]


def test_a_second_press_of_a_finished_step_is_refused(visitor):
    do(visitor)
    again = visitor.post("/api/do", json={"person": "dana", "step": "monday"})
    assert again.status_code == 409


def test_two_visitors_do_not_see_each_other_and_reset_restores(server):
    server.cookies.clear()
    server.post("/api/reset")
    first = dict(server.cookies)
    do(server)
    server.cookies.clear()
    other = server.get("/api/plan", params={"person": "dana"}).json()
    assert other["run"]["state"] == "new" and not other["writes"]
    server.cookies.clear()
    server.cookies.update(first)
    assert server.get("/api/plan", params={"person": "dana"}).json()["run"]["state"] == "handover"
    server.post("/api/reset")
    assert server.get("/api/plan", params={"person": "dana"}).json()["run"]["state"] == "new"


def test_health_and_page(visitor):
    assert visitor.get("/health").status_code == 200
    assert "changes teams" in visitor.get("/").text
    assert main.SESSIONS_MAX > 10


def test_an_account_that_gets_a_new_right_is_not_closed_in_between(visitor):
    state = do(visitor)
    assert not any("close the account" in w["action"] for w in state["writes"])
    payments = next(tool for tool in state["tools"] if tool["key"] == "payments")
    assert payments["account"] == "open"


def test_every_person_can_be_moved_through_to_the_end(visitor):
    for person, answers in [("sam", {"accounting:reports": "keep"}), ("jonas", {"payments:release": "take"}),
                            ("noor", {"mail:brandfiles": "take", "wiki:drafts": "keep"})]:
        do(visitor, person=person, decisions=answers, fail=True)
        do(visitor, person=person, decisions={})
        state = do(visitor, person=person, step="end", decisions={})
        assert state["run"]["state"] == "done", state["run"]
        closed = {tool["key"] for tool in state["tools"] if tool["account"] == "open" and not tool["rights"]}
        assert not closed
