from triagedesk import book, drafts, triage


def account(**over):
    base = {"id": "A001", "name": "Alder Freight", "arr": 120_000, "seats": 100, "weekly_active": [70] * 8,
            "products": ["Chat assistant", "Coding agent", "API"], "renewal_days": 200, "open_tickets": 0,
            "sponsor_left": False, "days_since_touch": 20, "note": None}
    return {**base, **over}


def test_book_is_the_same_every_start():
    assert book.build() == book.build()
    assert len({a["name"] for a in book.build()}) == 240


def test_steady_account_needs_nothing():
    assert triage.triage(account())["lane"] == "watch"


def test_sponsor_leaving_goes_to_a_person():
    result = triage.triage(account(sponsor_left=True, arr=20_000))
    assert (result["lane"], result["motion"]) == ("person", "sponsor")


def test_falling_usage_near_renewal_is_a_renewal_save():
    result = triage.triage(account(weekly_active=[80, 78, 70, 60, 55, 50, 40, 38], renewal_days=45))
    assert (result["lane"], result["motion"]) == ("person", "renewal")


def test_small_gap_is_left_to_the_agent():
    assert triage.triage(account(arr=15_000, weekly_active=[30] * 8))["lane"] == "auto"


def test_plan_never_exceeds_the_hours_and_loses_no_account():
    rows = [{"id": a["id"], **triage.triage(a)} for a in book.build()]
    plan = triage.plan_week(rows, 20)
    assert plan["used"] <= 20
    assert len(plan["scheduled"]) + len(plan["overflow"]) == sum(r["lane"] == "person" for r in rows)


def test_model_draft_with_a_discount_or_invented_number_is_replaced():
    a = account(sponsor_left=True)
    result = triage.triage(a)
    bad = drafts.draft(a, result, model=lambda *_: "Alder Freight, we offer a 40% discount.")
    assert bad["writer"] == "template"
    assert "money" in bad["note"] and "40" in bad["note"]
    assert drafts.problems(drafts.template(a, result), a, result) == []


def test_model_outage_falls_back_to_the_template():
    def down(*_):
        raise OSError("down")

    a = account(sponsor_left=True)
    assert drafts.draft(a, triage.triage(a), model=down)["writer"] == "template"


def test_internal_wording_never_reaches_the_customer():
    a = account(sponsor_left=True, weekly_active=[95] * 8, products=["Chat assistant"])
    text = drafts.template(a, triage.triage(a))
    assert "sponsor" not in text.lower() and "room to add seats" not in text
