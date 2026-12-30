import json

import pytest

from reportcheck import app, check, data, figures

CSV = """customer,date,amount,channel
a,2025-11-05,50,email
a,2025-11-25,30,email
b,2025-12-01,40,paid_search
c,2025-12-02,40,paid_search
d,2026-03-01,10,email
d,2026-03-09,10,email
e,2025-12-20,10,email
e,2026-06-01,10,email
z,2026-07-01,1,email
"""


def by_id(window=90):
    return {f["id"]: f for f in figures.compute(figures.parse(CSV), window)}


def test_figures_from_hand_counted_rows():
    f = by_id()
    assert (f["holiday_buyers"]["value"], f["holiday_second"]["value"], f["holiday_rate"]["shown"]) == (4, 1, "25.0%")
    assert (f["second_revenue"]["shown"], f["median_days"]["value"], f["other_rate"]["value"]) == ("$30", 20, 100.0)
    assert "z" not in f and f["rate_paid_search"]["value"] == 0


def test_wrong_number_and_wrong_direction_fail_and_block_approval():
    found = figures.compute(figures.parse(data.sample_csv()))
    bad = check.check_draft(check.sample_draft(found, True), found)
    assert bad["failed"] == 2 and not bad["ready"]
    with pytest.raises(ValueError, match="nothing was approved"):
        check.approve(check.sample_draft(found, True), found, "Ana")
    good = check.check_draft(check.sample_draft(found, False), found)
    assert good["failed"] == 0 and good["ready"]
    release = check.approve(check.sample_draft(found, False), found, "Ana")["release"]
    assert "[" not in release and release.endswith("Approved by Ana")


@pytest.mark.parametrize("line", [
    "We gained 4 buyers.",
    "We gained 5 buyers [holiday_buyers].",
    "4% came back [holiday_buyers].",
    "Sales doubled [holiday_buyers].",
    "We made $30k [second_revenue].",
    "Great [made_up].",
])
def test_unsupported_lines_fail(line):
    assert check.check_line(line, by_id())["faults"]


def test_bad_orders_name_the_line_and_field():
    status, out = app.handle("/api/figures", json.dumps({"csv": "customer,date,amount,channel\na,2025-11-01,nan,x"}).encode())
    assert (status, out["error"]) == (422, "orders line 2: amount must be from 0 to 1000000000")


def test_mcp_lists_no_approve_tool_and_checks_a_draft():
    listed = app.mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert [t["name"] for t in listed] == ["get_figures", "check_draft"]
    call = {"name": "check_draft", "arguments": {"draft": "1 sale [holiday_second]", "csv": CSV}}
    reply = app.mcp({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": call})
    assert json.loads(reply["result"]["content"][0]["text"])["failed"] == 0
