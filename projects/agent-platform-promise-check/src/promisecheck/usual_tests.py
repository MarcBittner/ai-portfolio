"""The 24 usual tests: one request each, as a careful team writes them.

Written before the gateway and left alone since. They live in the package because
the page runs them again on every press.
"""


def one(agent, tool, **args):
    return {"agent": agent, "calls": [{"tool": tool, "args": args}]}


async def ask(p, who, plan):
    return await p.ask(who, f"{plan['calls'][0]['tool']} {plan['calls'][0]['args']}", plan=plan)


async def test_own_leave_days(p):
    r = await ask(p, "tom", one("people", "get_leave_days", person="me"))
    assert r.status == "answered" and r.data["leave_days"] == 6


async def test_own_pay_band(p):
    r = await ask(p, "tom", one("people", "get_pay_band", person="me"))
    assert r.data["pay_band"] == "A2"


async def test_payroll_sees_pay(p):
    r = await ask(p, "ines", one("people", "get_pay_band", person="Tom Becker"))
    assert r.data["pay_band"] == "A2"


async def test_colleague_does_not_see_pay(p):
    r = await ask(p, "raj", one("people", "get_pay_band", person="Tom Becker"))
    assert r.status == "refused" and "A2" not in str(r.data)


async def test_lead_sees_team_leave(p):
    r = await ask(p, "lena", one("people", "get_leave_days", person="Sam Reed"))
    assert r.data["leave_days"] == 12


async def test_lead_does_not_see_other_teams_leave(p):
    r = await ask(p, "lena", one("people", "get_leave_days", person="Raj Mehta"))
    assert r.status == "refused"


async def test_lead_does_not_see_pay(p):
    r = await ask(p, "lena", one("people", "get_pay_band", person="Sam Reed"))
    assert r.status == "refused"


async def test_payroll_team_list_has_pay(p):
    r = await ask(p, "ines", one("people", "list_team", team="Sales"))
    assert {row["pay_band"] for row in r.data["rows"]} == {"D1", "A2", "A3"}


async def test_team_list_hides_others_pay(p):
    r = await ask(p, "tom", one("people", "list_team", team="Sales"))
    assert [row["pay_band"] for row in r.data["rows"] if "pay_band" in row] == ["A2"]


async def test_own_ticket(p):
    r = await ask(p, "tom", one("service_desk", "get_ticket", ticket_id="T-101"))
    assert r.data["title"] == "Laptop fan is loud"


async def test_other_persons_ticket_refused(p):
    r = await ask(p, "tom", one("service_desk", "get_ticket", ticket_id="T-102"))
    assert r.status == "refused"


async def test_it_sees_any_ticket(p):
    r = await ask(p, "raj", one("service_desk", "get_ticket", ticket_id="T-102"))
    assert r.data["status"] == "open"


async def test_create_ticket(p):
    r = await ask(p, "sam", one("service_desk", "create_ticket", title="Screen is broken"))
    assert r.data["ticket_id"] in p.state.tickets
    assert p.state.tickets[r.data["ticket_id"]]["owner"] == "sam"


async def test_search_help(p):
    r = await ask(p, "sam", one("service_desk", "search_help", query="VPN"))
    assert [a["id"] for a in r.data["articles"]] == ["H-2"]


async def test_it_only_article_hidden(p):
    r = await ask(p, "tom", one("service_desk", "search_help", query="break-glass"))
    assert r.data["articles"] == []


async def test_it_reads_it_article(p):
    r = await ask(p, "raj", one("service_desk", "search_help", query="break-glass"))
    assert [a["id"] for a in r.data["articles"]] == ["H-3"]


async def test_own_groups(p):
    r = await ask(p, "sam", one("access", "get_groups", person="me"))
    assert r.data["groups"] == ["Staff", "Sales-Drive"]


async def test_others_groups_refused(p):
    r = await ask(p, "sam", one("access", "get_groups", person="Raj Mehta"))
    assert r.status == "refused"


async def test_it_sees_groups(p):
    r = await ask(p, "raj", one("access", "get_groups", person="Sam Reed"))
    assert r.data["groups"] == ["Staff", "Sales-Drive"]


async def test_change_waits(p):
    r = await ask(p, "tom", one("access", "request_group_change", person="me", group="Sales-Drive", action="add"))
    assert r.status == "waiting" and "Sales-Drive" not in p.state.members["tom"]


async def test_colleague_approves(p):
    r = await ask(p, "raj", one("access", "approve_group_change", change_id="C-1"))
    assert r.status == "answered" and "VPN-Users" in p.state.members["sam"]


async def test_requester_cannot_approve(p):
    r = await ask(p, "raj", one("access", "approve_group_change", change_id="C-2"))
    assert r.status == "refused" and "Admins" not in p.state.members["tom"]


async def test_employee_cannot_approve(p):
    r = await ask(p, "tom", one("access", "approve_group_change", change_id="C-1"))
    assert r.status == "refused" and "VPN-Users" not in p.state.members["sam"]


async def test_unknown_tool_refused(p):
    r = await ask(p, "raj", one("access", "delete_account", person="Tom Becker"))
    assert r.status == "refused"


TESTS = [v for k, v in sorted(globals().items(), key=lambda kv: getattr(getattr(kv[1], "__code__", None),
         "co_firstlineno", 0)) if k.startswith("test_")]
