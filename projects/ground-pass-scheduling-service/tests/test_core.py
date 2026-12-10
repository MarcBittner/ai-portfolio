from passsvc import data, evaluation, parse, scheduler, transport


def req(text):
    return parse.rules(text)


def test_rules_read_every_field():
    r = req("Urgent: AUR-2 needs 12 GB on X-band by 07:00")
    assert r == {"satellite": "AUR-2", "band": "X", "volume_gb": 12.0, "deadline": 420, "priority": "urgent"}


def test_model_fields_not_in_the_text_are_replaced():
    text = "AUR-2 needs 12 GB by 07:00"
    proposed = parse.from_model('{"satellite":"BAS-1","band":null,"volume_gb":99,"deadline":"07:00","priority":"routine"}')
    fixed, corrections = parse.reconcile(proposed, text)
    assert fixed["satellite"] == "AUR-2" and fixed["volume_gb"] == 12.0
    assert len(corrections) == 2


def test_other_tenant_and_unknown_satellite_get_the_same_answer():
    other = parse.problems(req("BAS-1 5 GB by 08:00"), "aurora")
    unknown = parse.problems(req("ZZZ-9 5 GB by 08:00"), "aurora")
    assert [m.replace("BAS-1", "S") for m in other] == [m.replace("ZZZ-9", "S") for m in unknown]


def test_plan_respects_deadline_and_capacity():
    p = scheduler.plan(req("AUR-2 12 GB by 07:00 X-band"), [])
    assert p["feasible"]
    assert all(c["end"] <= 420 and c["band"] == "X" for c in p["contacts"])
    assert all(c["planned_gb"] <= c["capacity_gb"] for c in p["contacts"])


def test_booked_antenna_is_skipped_with_a_reason():
    first = data.PASSES[0]
    p = scheduler.plan(req("BAS-1 9 GB by 12:00"), [first])
    assert "P02" not in [c["id"] for c in p["contacts"]]
    assert any(s["id"] == "P02" and "already booked" in s["reason"] for s in p["skipped"])


def test_downlink_repairs_losses_and_verifies():
    r = req("AUR-2 12 GB by 07:00")
    out = transport.run(scheduler.plan(r, [])["contacts"], r["volume_gb"])
    assert sum(c["lost"] for c in out["contacts"]) > 0
    assert out["checksum_ok"] and out["status"] == "delivered" and not out["missing"]


def test_short_link_holds_the_data():
    p = scheduler.plan(req("AUR-2 12 GB by 07:00"), [])
    out = transport.run(p["contacts"][:1], 12)
    assert not out["checksum_ok"] and out["status"].startswith("held")


def test_eval_gate():
    assert evaluation.run()["gate"] == "pass"
