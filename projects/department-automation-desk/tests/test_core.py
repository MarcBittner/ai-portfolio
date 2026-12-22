from opsdesk import core, data
from opsdesk.api import FIELDS


def rows():
    return [dict(zip(FIELDS, r)) for r in data.SEED]


def test_ranking_puts_fast_payback_first_and_keeps_people_decisions_with_people():
    ranked = core.rank(rows())
    assert ranked[0]["verdict"] == "Build now"
    assert ranked[-1]["key"] == "rejections" and ranked[-1]["verdict"] == "People decide"
    assert next(r for r in ranked if r["key"] == "headcount")["verdict"] == "Not worth it"


def test_invoices_hold_on_amount_and_missing_order():
    got = {i["id"]: i["result"] for i in core.run_tool("invoices")}
    assert got["INV-2291"] == "Ready to pay $1,240.00"
    assert got["INV-7730"] == "Hold: amount differs"
    assert got["INV-19"] == "Hold: no purchase order"


def test_policy_without_a_source_goes_to_a_person():
    got = {i["id"]: i for i in core.run_tool("policy")}
    assert got["Q-1"]["detail"] == "Handbook: Time off 2.1"
    assert got["Q-2"]["detail"] == "Handbook: Expenses 4.3"
    assert got["Q-3"]["detail"] == "Handbook: Equipment 6.2"
    assert got["Q-4"]["flag"]


def test_tickets_route_and_vague_ones_are_held():
    got = {i["id"]: i["result"] for i in core.run_tool("tickets")}
    assert got == {"T-301": "Facilities, urgent", "T-302": "IT, urgent", "T-303": "Procurement, normal",
                   "T-304": "Payroll, normal", "T-305": "Needs a person"}


def test_interviews_respect_what_the_candidate_wrote():
    got = {i["id"]: i["result"] for i in core.run_tool("scheduling")}
    assert got == {"C-Rivera": "Offer Tue 13:00", "C-Okafor": "Offer Mon 10:00", "C-Lind": "Offer Wed 11:00",
                   "C-Haddad": "Reply by hand"}


def test_a_made_up_number_from_the_model_is_not_shown(monkeypatch):
    monkeypatch.setattr(core.llm, "chat", lambda *a, **k: {"text": "You can carry over 30 unused leave days.",
                                                          "tier": "test"})
    got = core.answer_policy("How many unused leave days carry over?")
    assert got["result"] == data.HANDBOOK["Time off 2.1"]
