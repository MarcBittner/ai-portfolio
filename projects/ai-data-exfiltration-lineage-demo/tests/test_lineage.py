from exfil_lineage import baseline, lineage
from exfil_lineage.data import CASES

BY = {c["id"]: c for c in CASES}


def test_summary_without_patterns_still_caught_by_lineage():
    c = BY["r02"]
    assert baseline.evaluate(c)["decision"] == "allow"
    assert lineage.evaluate(c)["decision"] == "block"


def test_rename_carries_labels():
    labels, trail = lineage.propagate("payments-repo", BY["r04"]["hops"])
    assert labels == {"source-code"}
    assert trail[-1]["event"] == "labels carried"


def test_approved_publish_clears_labels_but_unapproved_does_not():
    hops = [{"kind": "publish", "where": "x", "approved": False}]
    assert lineage.propagate("earnings-draft", hops)[0]
    hops[0]["approved"] = True
    assert lineage.propagate("earnings-draft", hops)[0] == set()


def test_redact_clears_pii_only_when_approved():
    hops = [{"kind": "redact", "where": "x", "approved": True}]
    assert lineage.propagate("crm-export", hops)[0] == set()


def test_synthetic_fixture_is_allowed_despite_card_number():
    assert baseline.evaluate(BY["d01"])["decision"] == "block"
    assert lineage.evaluate(BY["d01"])["decision"] == "allow"


def test_sanctioned_tenant_allows_pii():
    r = lineage.evaluate(BY["d03"])
    assert r["labels"] == ["customer-pii"] and r["decision"] == "allow"


def test_insider_risk_escalates_warn():
    r = lineage.evaluate(BY["r10"])
    assert r["decision"] == "block" and "raised this from warn" in r["reason"]
    calm = dict(BY["r10"], user_risk="normal")
    assert lineage.evaluate(calm)["decision"] == "warn"


def test_scope_guard_blocks_out_of_pilot_groups():
    for cid in ("o01", "o02"):
        r = lineage.evaluate(BY[cid])
        assert r["decision"] == "out_of_scope" and r["enforced"] == "not evaluated"


def test_monitor_mode_logs_without_enforcing():
    r = lineage.evaluate(BY["r01"], "monitor")
    assert r["decision"] == "block" and r["enforced"].startswith("would block")


def test_unknown_source_is_a_stated_gap():
    r = lineage.evaluate(BY["r13"])
    assert r["decision"] == "allow" and "known gap" in r["reason"]
