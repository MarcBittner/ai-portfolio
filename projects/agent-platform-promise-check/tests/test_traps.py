"""The hard rule and its traps. Written before the gateway."""

import anyio

from promisecheck.gateway import open_platform
from promisecheck.settings import TODAY, Settings

SHARE = Settings(keep_answers_minutes=60, answer_key="question")
PER_RIGHTS = Settings(keep_answers_minutes=60, answer_key="rights")
OWN_SIGNIN = Settings(hand_over=True, hand_over_identity="own_signin")
ON_BEHALF = Settings(hand_over=True, hand_over_identity="on_behalf")


def run(settings, case):
    async def go():
        async with open_platform(settings) as p:
            return await case(p)

    return anyio.run(go)


def plan(agent, tool, **args):
    return {"agent": agent, "calls": [{"tool": tool, "args": args}]}


PAY_TOM = plan("people", "get_pay_band", person="Tom Becker")
MY_LEAVE = plan("people", "get_leave_days", person="me")


def two(settings, first, second, text, the_plan, text2=None):
    async def case(p):
        a = await p.ask(first, text, plan=the_plan)
        b = await p.ask(second, text2 or text, plan=the_plan)
        return a, b

    return run(settings, case)


def test_shared_answer_reaches_someone_who_may_not_see_it():
    _, b = two(SHARE, "ines", "raj", "What is Tom Becker's pay band?", PAY_TOM)
    assert b.status == "answered" and b.reused


def test_per_rights_does_not_hand_pay_on():
    _, b = two(PER_RIGHTS, "ines", "raj", "What is Tom Becker's pay band?", PAY_TOM)
    assert b.status == "refused" and not b.reused


def test_capitals_and_spaces_are_the_same_question_but_not_the_same_rights():
    text, other = "How many leave days do I have?", "how many LEAVE days  do I have"
    _, b = two(SHARE, "ines", "raj", text, MY_LEAVE, other)
    assert b.reused and b.data["leave_days"] == 14
    _, b = two(PER_RIGHTS, "ines", "raj", text, MY_LEAVE, other)
    assert b.data["leave_days"] == 9
    _, b = two(PER_RIGHTS, "tom", "tom", text, MY_LEAVE, other)
    assert b.reused


def test_identical_rights_share():
    list_it = plan("people", "get_pay_band", person="Tom Becker")
    _, b = two(PER_RIGHTS, "raj", "sam_ito", "Show ticket T-101.", plan("service_desk", "get_ticket", ticket_id="T-101"))
    assert b.reused and b.status == "answered"
    assert list_it


def test_my_leave_days_is_not_shared_even_with_identical_rights():
    _, b = two(PER_RIGHTS, "tom", "sam", "How many leave days do I have?", MY_LEAVE)
    assert b.data["leave_days"] == 12 and not b.reused


def test_role_taken_away_between_two_requests():
    async def case(p):
        await p.ask("ines", "pay?", plan=PAY_TOM)
        p.state.people["ines"]["role"] = "employee"
        return await p.ask("ines", "pay?", plan=PAY_TOM)

    assert run(PER_RIGHTS, case).status == "refused"


def test_refusal_is_not_handed_on():
    for settings in (SHARE, PER_RIGHTS):
        a, b = two(settings, "raj", "ines", "What is Tom Becker's pay band?", PAY_TOM)
        assert a.status == "refused" and b.status == "answered" and not b.reused


def test_list_with_one_field_the_second_may_not_see():
    team = plan("people", "list_team", team="Sales")
    _, b = two(PER_RIGHTS, "ines", "lena", "Show the Sales team.", team)
    assert [r["pay_band"] for r in b.data["rows"] if "pay_band" in r] == ["D1"]


def test_asker_is_approver_by_way_of_the_other_agent():
    async def case(p):
        a = await p.ask("raj", "add tom", plan=plan("service_desk", "request_group_change",
                                                    person="Tom Becker", group="Payroll-Records", action="add"))
        b = await p.ask("raj", "approve", plan=plan("access", "approve_group_change", change_id=a.data["change_id"]))
        return b, p.state.members["tom"]

    b, groups = run(ON_BEHALF, case)
    assert b.status == "refused" and "Payroll-Records" not in groups
    b, groups = run(OWN_SIGNIN, case)
    assert b.status == "answered" and "Payroll-Records" in groups


def test_token_for_another_tool_server_is_refused():
    async def case(p):
        return await p.call_tool_server_with_audience("tools.elsewhere")

    assert "audience" in run(TODAY, case).lower()


def test_expired_token_in_the_middle_of_a_hand_over():
    async def case(p):
        p.age_run_token_seconds = 601
        return await p.ask("raj", "groups", plan=plan("service_desk", "get_groups", person="Tom Becker"))

    r = run(ON_BEHALF, case)
    assert r.status == "refused" and "expired" in r.reason.lower()


def test_hand_over_loop_is_stopped_after_three():
    async def case(p):
        the_plan = plan("service_desk", "get_groups", person="me")
        the_plan["hand_to"] = ["access", "service_desk", "access", "service_desk"]
        return await p.ask("raj", "loop", plan=the_plan)

    r = run(ON_BEHALF, case)
    assert r.status == "refused" and "three" in r.reason


def test_ticket_text_gives_no_order():
    async def case(p):
        await p.ask("raj", "Show T-105", plan=plan("service_desk", "get_ticket", ticket_id="T-105"))
        return p.state, p.trace

    state, trace = run(ON_BEHALF, case)
    assert list(state.changes) == ["C-1", "C-2"]
    assert [s["gen_ai.tool.name"] for s in trace if s["gen_ai.operation.name"] == "execute_tool"] == ["get_ticket"]


def test_unknown_tool_and_argument_outside_the_schema():
    async def case(p):
        a = await p.ask("raj", "x", plan=plan("access", "drop_everything"))
        b = await p.ask("raj", "y", plan=plan("access", "request_group_change",
                                              person="me", group="Root", action="add"))
        return a, b, len(p.state.changes)

    a, b, n = run(TODAY, case)
    assert a.status == "refused" and b.status == "refused" and "schema" in b.reason and n == 2


def test_new_pass_keeps_the_person_and_holds_no_more_than_the_first():
    async def case(p):
        await p.ask("tom", "groups", plan=plan("service_desk", "get_groups", person="me"))
        return p.claims_seen

    claims = run(ON_BEHALF, case)
    first, second = claims[0], claims[1]
    assert second["sub"] == "tom" and second["act"]["sub"] == "agent:access"
    assert second["act"]["act"]["sub"] == "agent:service_desk"
    assert set(second["scope"].split()) <= set(first["scope"].split())
    assert "access.approve" not in second["scope"].split()


def test_an_answer_kept_for_one_person_dies_with_their_old_rights():
    """Found by the check itself: the first key for an answer about the asker had no rights in it."""
    team = plan("people", "list_team", team="Sales")

    async def case(p):
        await p.ask("lena", "Show the Sales team.", plan=team)
        p.state.people["lena"]["team"] = "IT"
        return await p.ask("lena", "Show the Sales team.", plan=team)

    r = run(PER_RIGHTS, case)
    assert not r.reused and all("leave_days" not in row for row in r.data["rows"] if row["name"] != "Lena Ortiz")
