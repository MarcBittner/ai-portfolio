from spd import engine, redact, vendor
from spd.catalogue import APPS, BY_APP


def test_register_scores_and_ratings():
    rows = {r["threat"]: r for r in engine.register("agent-assistant")}
    assert rows["PR-07"]["inherent"] == 5 * 4 and rows["PR-07"]["inherent_rating"] == "Critical"
    assert rows["PR-07"]["due_days"] == 30 and not rows["PR-07"]["covered"]
    assert rows["PR-05"]["covered"] and rows["PR-05"]["residual"] < rows["PR-05"]["inherent"]
    assert "PR-06" not in rows


def test_triggers_follow_system_shape():
    wiki = {r["threat"] for r in engine.register("intranet-wiki")}
    assert wiki == {"PR-13"}
    ai = {r["threat"] for r in engine.register("call-transcriber")}
    assert {"PR-04", "PR-05", "PR-06", "PR-07", "PR-08"} <= ai and "PR-14" not in ai
    assert "PR-14" in {r["threat"] for r in engine.register("agent-assistant")}
    crm = {r["threat"] for r in engine.register("lead-crm")}
    assert "PR-06" not in crm


def test_portfolio_orders_by_exposure():
    p = engine.portfolio()
    assert [s["order"] for s in p] == list(range(1, len(APPS) + 1))
    assert p[0]["exposure"] >= p[-1]["exposure"]
    assert p[-1]["id"] == "intranet-wiki" and p[-1]["worst"] == "None"


def test_every_control_has_framework_mapping():
    for r in (row for a in APPS for row in engine.threat_model(a)):
        assert all(r["frameworks"][k] for k in ("nist", "law", "ccm", "iso"))


def test_decision_rules():
    row = next(r for r in engine.register("agent-assistant") if r["threat"] == "PR-07")
    assert engine.validate_decision(row, {"action": "mitigate", "note": "x"}) is not None
    assert engine.validate_decision(row, {"action": "mitigate", "note": "gateway redaction test in release 9"}) is None
    assert "approver" in engine.validate_decision(row, {"action": "accept", "note": "business wants speed"})
    assert "owning team" in engine.validate_decision(row, {"action": "accept", "note": "business wants speed", "approver": "AI governance"})
    assert engine.validate_decision(row, {"action": "accept", "note": "business wants speed", "approver": "General Counsel"}) is None
    covered = next(r for r in engine.register("agent-assistant") if r["covered"])
    assert engine.validate_decision(covered, {"action": "mitigate", "note": "already done here"}) is not None


def test_status_changes_with_decisions():
    base = engine.status_update({})
    assert base["rag"] == "Red" and base["closed"] == 0
    rid = "agent-assistant:PR-07"
    after = engine.status_update({rid: {"action": "mitigate", "note": "gateway redaction test in release 9"}})
    assert after["closed"] == 1 and after["open"] == base["open"] - 1 and after["exposure_after"] < base["exposure_before"]
    bad = engine.status_update({rid: {"action": "accept", "note": "later"}})
    assert rid in bad["errors"] and bad["open"] == base["open"]
    assert "nope:PR-99" in engine.status_update({"nope:PR-99": {"action": "mitigate", "note": "xxxxxxxxxxxx"}})["errors"]


def test_accepted_risk_still_counts_in_exposure():
    s = engine.status_update({"lead-crm:PR-13": {"action": "accept", "note": "training scheduled next quarter", "approver": "General Counsel"}})
    assert s["accepted"] == 1 and s["exposure_after"] == s["exposure_before"]


def test_pia_doc_lists_controls_and_open_items():
    doc = engine.pia_doc("call-transcriber")
    assert "TO BUILD" in doc and "GDPR Art. 44-46" in doc and "Laws in play" in doc
    assert "None. Every triggered risk" in engine.pia_doc("intranet-wiki")


def test_csv_has_header_and_rows():
    out = engine.register_csv("agent-assistant").splitlines()
    assert out[0].startswith("id,risk") and len(out) == len(engine.register("agent-assistant")) + 1
    assert BY_APP["agent-assistant"]["owner"] in out[1]


def test_vendor_review_decisions():
    docs = vendor.VENDORS
    t = vendor.review(docs["call-transcriber"]["doc"], "regulated")
    assert t["decision"] == "approve_with_conditions"
    assert {f["rule"]: f["status"] for f in t["findings"]}["no-training"] == "condition"
    a = vendor.review(docs["agent-assistant"]["doc"], "regulated")
    assert a["decision"] == "reject" and a["ignored"] and {f["rule"]: f["status"] for f in a["findings"]}["dpa"] == "fail"
    assert vendor.review(docs["clean"]["doc"], "regulated")["decision"] == "approve"
    assert vendor.review("The tool is fast and friendly to use every day.", "internal")["decision"] == "needs_info"


def test_vendor_retention_limit_depends_on_data_class():
    doc = "We do not train on content. Content is kept for 60 days. SOC 2 Type 2 audited. Subprocessors are listed. Standard DPA signed. Breach notice within 24 hours."
    assert vendor.review(doc, "regulated")["decision"] == "reject"
    assert vendor.review(doc, "internal")["decision"] == "approve"


def test_redaction_masks_values_and_skips_bad_card_numbers():
    r = redact.redact(redact.SAMPLE)
    assert r["found"] == 6
    for raw in ("maria.alvarez@example.com", "415-555-0134", "123-45-6789", "4111 1111 1111 1111", "046 454 286", "AKIAIOSFODNN7EXAMPLE"):
        assert raw not in r["text"]
    assert "1234 5678 9012 3456" in redact.redact("order 1234 5678 9012 3456 shipped")["text"]
    assert redact.redact("nothing personal here")["found"] == 0
