from mis import analyze, evaluate, events, llm, profile, scope
from mis.samples import MERCHANTS


def ev(i, order, typ, cents, t):
    return {"id": i, "order": order, "type": typ, "amount_cents": cents, "t_hours": t}


def codes(evts, gw="stripe", totals=None):
    return {f["code"] for f in events.replay(evts, gw, totals)}


def test_clean_flow_has_no_findings():
    assert codes([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 1), ev("c", "X", "refunded", 100, 2)]) == set()


def test_duplicate_delivery_is_flagged_once_and_not_double_counted():
    e = [ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 1), ev("b", "X", "captured", 100, 1)]
    assert codes(e) == {"duplicate_delivery"}


def test_out_of_order_is_per_order():
    e = [ev("a", "X", "authorized", 100, 50), ev("b", "Y", "authorized", 100, 1)]
    assert codes(e) == set()
    e = [ev("a", "X", "authorized", 100, 50), ev("b", "X", "captured", 100, 1)]
    assert "out_of_order" in codes(e)


def test_auth_window_depends_on_gateway():
    e = [ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 100)]
    assert codes(e, "paypal") == {"auth_expired"} and codes(e, "authorizenet") == set()
    late = [ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 200)]
    assert codes(late, "mystery") == {"auth_expired"}


def test_refund_and_capture_limits():
    assert "over_refund" in codes([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 100, 0), ev("c", "X", "refunded", 101, 1)])
    assert "over_capture" in codes([ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 101, 0)])
    assert "refund_before_capture" in codes([ev("a", "X", "authorized", 100, 0), ev("b", "X", "refunded", 5, 0)])
    assert "capture_without_auth" in codes([ev("b", "X", "captured", 100, 0)])


def test_split_tender_total_mismatch():
    e = [ev("a", "X", "authorized", 100, 0), ev("b", "X", "captured", 60, 0), ev("c", "X", "captured", 30, 0)]
    assert "total_mismatch" in codes(e, totals={"X": 100})
    assert "total_mismatch" not in codes(e, totals={"X": 90})


def test_shape_validation():
    assert events.validate_shape([{"id": "a"}]) and events.validate_shape([ev("a", "X", "bogus", 1, 0)])
    assert events.validate_shape([ev("a", "X", "captured", -1, 0)]) and events.validate_shape([ev("a", "X", "captured", 1, 0)]) is None


def test_rules_read_spelled_out_fields_and_abstain_otherwise():
    p = profile.from_rules(MERCHANTS[0]["notes"])
    assert (p["platform"]["value"], p["gateway"]["value"], p["capture"]["value"]) == ("shopify", "shopify_payments", "immediate")
    p = profile.from_rules(MERCHANTS[2]["notes"])
    assert p["platform"]["value"] == "unknown" and p["capture"]["value"] == "unknown" and p["gateway"]["value"] == "braintree"
    assert profile.unknown_fields(p) == ["platform", "capture"]


def test_model_answer_needs_quote_in_email_and_only_fills_unknown():
    t = MERCHANTS[2]["notes"]
    good = {"platform": "custom", "platform_quote": "built our own storefront", "capture": "on_ship", "capture_quote": "only take the money once the box leaves our warehouse"}
    p = profile.merge_model(profile.from_rules(t), t, good)
    assert p["platform"]["source"] == "model" and p["capture"]["value"] == "on_ship"
    bad = dict(good, platform_quote="a Magento store", capture="refunded")
    p = profile.merge_model(profile.from_rules(t), t, bad)
    assert p["platform"]["value"] == "unknown" and p["capture"]["value"] == "unknown"
    s = MERCHANTS[0]["notes"]
    p = profile.merge_model(profile.from_rules(s), s, {"platform": "custom", "platform_quote": "Shopify Payments"})
    assert p["platform"]["value"] == "shopify" and p["platform"]["source"] == "rules"


def test_plan_adds_steps_for_findings_and_asks_when_unknown():
    r = analyze.run(MERCHANTS[2]["notes"], MERCHANTS[2]["events"], {}, use_model=False)
    assert len(r["plan"]["questions"]) == 2 and not r["plan"]["ready"] and r["plan"]["calendar_days"] is None
    steps = [s["step"] for s in r["plan"]["steps"]]
    assert any("Re-authorize" in s for s in steps)
    clean = analyze.run(MERCHANTS[0]["notes"], MERCHANTS[0]["events"], MERCHANTS[0]["order_totals"], use_model=False)
    assert clean["plan"]["ready"] and clean["plan"]["days"] == 3.5 and clean["plan"]["errors"] == 0
    assert scope.build(clean["profile"], [], [])["days"] == 3.5


def test_brief_rejects_invented_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    r = analyze.run(MERCHANTS[1]["notes"], MERCHANTS[1]["events"], MERCHANTS[1]["order_totals"], use_model=False)
    f = analyze.facts(r)
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v, n: ("Scope 99 days of work.", "fallback", "small model"))
    out = llm.brief(f)
    assert not out.ok and "rejected" in out.label and str(f["days"]) in out.text
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v, n: (f"About {f['days']} days; fix the refund ordering first.", "fallback", "small model"))
    assert llm.brief(f).ok


def test_eval_is_rules_only_and_never_wrong_only_abstains():
    e = evaluate.run()
    assert all(v["wrong"] == 0 for v in e["extraction"].values())
    assert e["extraction"]["platform"]["abstained"] > 0
    assert e["replay"]["exact_logs"] == e["replay"]["n"] and e["replay"]["false_positive"] == 0 and e["replay"]["missed"] == 0
