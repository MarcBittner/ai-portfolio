import copy

import pytest

from specdesk.settle import evaluate

BASE = [("client", "16 inch chain, plating 1 micron, sterling silver."),
        ("factory", "V2样品已寄出：925银，链长16寸，镀层1微米，单价21.5元/件，起订量500件，交期45天。"),
        ("client", "Sample V2 is approved.")]


def item(*extra, **kw):
    msgs = [{"id": f"m{i}", "side": s, "date": f"2026-12-{i + 1:02d}", "text": x} for i, (s, x) in enumerate([*BASE, *extra])]
    d = {"sku": "T-1", "name": {"en": "Test", "zh": "测试"}, "unit": "piece", "qty": 1200, "max_price": 22.5, "max_lead": 50,
         "required": ["material", "thickness", "length", "price", "moq", "lead"], "messages": msgs, "decisions": [],
         "erp": {"version": 7, "record": {"MATERIAL": "silver925", "PLATE_UM": 1, "LEN_MM": 406.4, "COST_CNY": 21.5,
                                          "MOQ": 500, "LEAD_DAYS": 45, "SAMPLE_REV": 2}}}
    return d | kw


def row(ev, field):
    return next(r for r in ev["rows"] if r["field"] == field)


def test_everything_agreed_is_ready():
    ev = evaluate(item())
    assert ev["blockers"] == [] and ev["changes"] == [] and ev["state"] == "ready"
    assert all(r["status"] == "agreed" for r in ev["rows"])


def test_factory_change_after_the_approved_sample_holds_the_order():
    ev = evaluate(item(("factory", "镀层改为0.5微米，单价不变。")))
    r = row(ev, "thickness")
    assert ev["state"] == "hold" and ev["blockers"] == ["thickness"]
    assert r["status"] == "changed" and r["approved"]["value"] == 1 and r["factory"]["value"] == 0.5
    assert ev["changes"] == []  # an open field is never offered to the ERP


def test_a_change_told_between_sample_and_approval_is_still_a_change():
    d = item()
    d["messages"].insert(2, {"id": "x", "side": "factory", "date": "", "text": "大货镀层0.5微米"})
    assert row(evaluate(d), "thickness")["status"] == "changed"


def test_thicker_plating_is_fine_longer_chain_is_not():
    assert row(evaluate(item(("factory", "镀层1.2微米"))), "thickness")["status"] == "agreed"
    # 16 in is 406.4 mm. 40.5 cm is 1.4 mm short, 40 cm is 6.4 mm short, the tolerance is 3 mm.
    assert row(evaluate(item(("factory", "链长40.5厘米"))), "length")["status"] == "agreed"
    assert row(evaluate(item(("factory", "链长40厘米"))), "length")["status"] == "changed"


def test_hedged_yes_keeps_it_closed_and_a_firm_yes_opens_it():
    change = ("factory", "镀层改为0.5微米")
    ev = evaluate(item(change, ("factory", "没问题，应该可以做到1微米")))
    assert row(ev, "thickness")["status"] == "unconfirmed" and ev["state"] == "hold"
    ev = evaluate(item(change, ("factory", "没问题，应该可以做到1微米"), ("factory", "确认镀层1微米")))
    assert row(ev, "thickness")["status"] == "agreed" and ev["state"] == "ready"


def test_price_rise_is_added_to_the_last_price_and_needs_the_buyer():
    d = item(("factory", "确认镀层1微米，但是单价要加1.8元"))
    ev = evaluate(d)
    assert ev["blockers"] == ["price"] and row(ev, "price")["factory"]["value"] == pytest.approx(23.3)
    d["decisions"] = [{"kind": "accept", "field": "price", "value": 23.3}]
    ev = evaluate(d)
    assert ev["state"] == "save" and [c["code"] for c in ev["changes"]] == ["COST_CNY"]
    # The acceptance was for 23.30 only.
    d["messages"].append({"id": "z", "side": "factory", "date": "", "text": "单价24元"})
    assert evaluate(d)["blockers"] == ["price"]


def test_raising_the_limit_changes_the_advice():
    d = item(("factory", "单价加1.8元"))
    assert evaluate(d)["state"] == "hold"
    assert evaluate(d | {"max_price": 23.3})["state"] == "save"


def test_the_same_rise_named_twice_is_not_added_twice():
    ev = evaluate(item(("factory", "单价加1.8元"), ("factory", "确认单价加1.8元")))
    assert row(ev, "price")["status"] == "unclear"


def test_client_accepting_the_new_value_settles_it():
    ev = evaluate(item(("factory", "镀层改为0.5微米"), ("client", "0.5 micron is fine for this style.")))
    assert row(ev, "thickness")["status"] == "agreed"
    assert [(c["code"], c["to"]) for c in ev["changes"]] == [("PLATE_UM", 0.5)]


def test_client_changing_their_mind_waits_for_the_factory():
    d = item(("client", "Please make the chain 18 inches."))
    assert row(evaluate(d), "length")["status"] == "waiting"
    d["messages"].append({"id": "z", "side": "factory", "date": "", "text": "收到，链长18寸"})
    assert row(evaluate(d), "length")["status"] == "agreed"


def test_factory_refusal_without_an_alternative():
    assert row(evaluate(item(("factory", "1微米做不到"))), "thickness")["status"] == "refused"
    # Refusing something nobody asked for changes nothing.
    assert row(evaluate(item(("factory", "2微米做不到"))), "thickness")["status"] == "agreed"


def test_newer_sample_without_approval():
    ev = evaluate(item(("factory", "V3样品已寄出")))
    assert row(ev, "version")["status"] == "changed" and "version" in ev["blockers"]


def test_no_client_approval_or_only_hearsay():
    d = item()
    d["messages"][2] = {"id": "m2", "side": "us", "date": "", "text": "客人确认V2了"}
    assert row(evaluate(d), "version")["status"] == "missing"


def test_approval_without_a_version_when_two_samples_went_out():
    d = item()
    d["messages"].insert(1, {"id": "x", "side": "factory", "date": "", "text": "V1样品已寄出"})
    d["messages"][-1]["text"] = "The sample is approved."
    assert row(evaluate(d), "version")["status"] == "unclear"


def test_make_it_like_last_time_is_not_a_spec():
    ev = evaluate(item(("factory", "大货按上次的做")))
    assert row(ev, "version")["status"] == "unclear"
    ev = evaluate(item(("factory", "大货按上次的做"), ("factory", "大货按V2样品做")))
    assert row(ev, "version")["status"] == "agreed"


def test_required_field_nobody_wrote_down():
    ev = evaluate(item(required=["thickness", "nickel_free"]))
    assert row(ev, "nickel_free")["status"] == "missing"


def test_unplaced_words_after_the_sample_hold_until_someone_reads_them():
    d = item(("factory", "这批镀层会薄一点"))
    ev = evaluate(d)
    assert ev["blockers"] == ["read:m3"]
    d["decisions"] = [{"kind": "read", "msg": "m3"}]
    assert evaluate(d)["blockers"] == []


def test_a_wrong_reading_can_be_set_aside():
    d = item(("factory", "镀层改为0.5微米"))
    d["decisions"] = [{"kind": "set_aside", "claim": row(evaluate(d), "thickness")["factory"]["id"], "reason": "other order"}]
    assert evaluate(d)["state"] == "ready"


def test_erp_differences_do_not_block_but_are_listed_with_their_evidence():
    d = item()
    d["erp"]["record"] |= {"PLATE_UM": 0.3, "SAMPLE_REV": 1}
    ev = evaluate(d)
    assert ev["state"] == "save" and {c["code"] for c in ev["changes"]} == {"PLATE_UM", "SAMPLE_REV"}
    assert next(c for c in ev["changes"] if c["code"] == "PLATE_UM")["quote"] == "镀层1微米"


def test_moq_and_lead_limits():
    ev = evaluate(item(("factory", "起订量2000件，交期60天")))
    assert set(ev["blockers"]) == {"moq", "lead"}


def test_a_change_after_release_says_stop():
    d = item()
    d["released"] = {"revision": 1, "targets": evaluate(d)["targets"]}
    assert evaluate(d)["state"] == "released"
    d["messages"].append({"id": "z", "side": "factory", "date": "", "text": "这批先用黄铜"})
    ev = evaluate(d)
    assert ev["state"] == "stop" and ev["blockers"] == ["material"]


def test_a_model_reading_can_hold_but_never_release():
    d = item(("factory", "镀层改为0.5微米"), ("factory", "行，照客人的来，1微米那个"))
    d["messages"][4]["readings"] = []
    d["messages"][3]["text"] = "镀层会薄一点，0.5的"
    d["messages"][3]["readings"] = [{"field": "thickness", "value": 0.5, "unit": "µm", "stance": "firm", "quote": "0.5的"}]
    d["messages"].pop()
    ev = evaluate(d)
    r = row(ev, "thickness")
    assert r["status"] == "check"
    confirmed = copy.deepcopy(d) | {"decisions": [{"kind": "confirm", "claim": r["check"]["id"]}]}
    assert row(evaluate(confirmed), "thickness")["status"] == "changed"
    assert evaluate(confirmed)["blockers"] == ["thickness"]


def test_model_reading_that_would_open_the_gate_waits_for_a_person():
    d = item(("factory", "镀层改为0.5微米"), ("factory", "好的，1的可以"))
    d["messages"][4]["readings"] = [{"field": "thickness", "value": 1, "unit": "µm", "stance": "firm", "quote": "1的可以"}]
    assert row(evaluate(d), "thickness")["status"] == "check" and evaluate(d)["state"] == "hold"


@pytest.mark.parametrize("bad", [
    {"field": "thickness", "value": 1, "unit": "µm", "stance": "firm", "quote": "words not in the message"},
    {"field": "thickness", "value": 2, "unit": "µm", "stance": "firm", "quote": "0.5的"},
    {"field": "colour", "value": 1, "unit": "µm", "stance": "firm", "quote": "0.5的"},
    {"field": "stone", "value": "ruby", "unit": "", "stance": "firm", "quote": "0.5的"},
    {"field": "length", "value": 0.5, "unit": "furlong", "stance": "firm", "quote": "0.5的"},
])
def test_false_model_readings_are_refused(bad):
    d = item(("factory", "镀层会薄一点，0.5的"))
    d["messages"][3]["readings"] = [bad]
    ev = evaluate(d)
    assert not any(r["status"] == "check" for r in ev["rows"])
    assert ev["refused_readings"] and ev["blockers"] == ["read:m3"]


@pytest.mark.parametrize("reply", [
    "我们一般做0.5微米，1微米成本高很多", "1微米我问一下电镀厂", "1微米太厚了，没必要", "1微米有点难", "1微米是吧",
    "客户要1微米，我们知道", "1微米不太好做", "1微米要跟老板商量", "1微米的话要加钱", "1微米跟0.5微米看不出区别",
    "1 micron is difficult", "Let me check 1 micron with the plating shop", "1 micron is too expensive", "争取1微米",
    "1微米不敢保证", "希望可以做到1微米", "1微米做不下来", "We will try 1 micron", "You asked for 1 micron",
])
def test_replies_that_name_the_right_value_but_do_not_agree_to_it(reply):
    ev = evaluate(item(("factory", "镀层改为0.5微米"), ("factory", reply)))
    assert "thickness" in ev["blockers"], row(ev, "thickness")


@pytest.mark.parametrize("reply", [
    "确认1微米", "好的，按1微米做", "可以，1微米", "没问题，1微米可以做", "已改回1微米", "OK, 1 micron confirmed",
    "Yes, we will do 1 micron", "不是0.5微米了，大货做1微米",
])
def test_plain_yes_is_accepted(reply):
    ev = evaluate(item(("factory", "镀层改为0.5微米"), ("factory", reply)))
    assert ev["blockers"] == [], (row(ev, "thickness"), ev["to_read"])


@pytest.mark.parametrize("reply", [
    "0.5 micron is too thin.", "Why 0.5 micron?", "0.5 micron will wear off in weeks.", "Is 0.5 micron OK for you?",
    "0.5 micron might be fine", "I saw 0.5 micron in the report", "0.5微米太薄了", "We do not accept 0.5 micron",
])
def test_a_client_complaint_is_not_an_acceptance(reply):
    ev = evaluate(item(("factory", "镀层改为0.5微米"), ("client", reply)))
    assert "thickness" in ev["blockers"], row(ev, "thickness")


@pytest.mark.parametrize("news", ["颜色改成银色", "链子换厚一点的", "The clasp will be different", "材质按原来的"])
def test_a_change_outside_the_record_is_put_in_front_of_a_person(news):
    assert evaluate(item(("factory", news)))["blockers"] in (["read:m3"], ["version"], ["version", "read:m3"])


def test_client_repeating_or_withdrawing_the_approved_value():
    assert evaluate(item(("client", "As agreed: plating 1 micron.")))["state"] == "ready"
    assert row(evaluate(item(("client", "1 micron is not what we want."))), "thickness")["status"] == "question"
