import pytest

from claimdesk import evaluate, matching, narrate, origination
from claimdesk.data import NOTICES, PEOPLE
from claimdesk.review import Audit, Queue


def _case(nid):
    return origination.run(next(n for n in NOTICES if n["id"] == nid)["text"])


def test_extract_fields():
    f = origination.extract(NOTICES[0]["text"])
    assert f.kind == "breach" and f.count == 48000
    assert f.states == ["CA", "NY", "TX"]
    assert {"ssn", "health"} <= set(f.data_types) and f.encrypted is False


def test_verdicts():
    assert _case("N-01").verdict == "refer"
    assert _case("N-02").verdict == "decline"
    assert _case("N-03").authorities == ["A6"]
    assert _case("N-05").verdict == "needs_info"
    assert _case("N-13").verdict == "decline"
    assert _case("N-08").verdict == "decline"


def test_arbitration_lowers_score():
    c = _case("N-12")
    assert any(f.authority == "A5" and f.points == -2 for f in c.factors)
    assert "A5" in c.authorities


def test_estimate_uses_integer_math():
    c = _case("N-01")
    assert c.exposure_usd == 4_800_000 and c.estimate_usd == 240_000


def test_known_extraction_miss_is_reported():
    assert _case("N-17").verdict == "needs_info"


def test_validator_rejects_foreign_citation_and_number():
    c = _case("N-01")
    prompt = narrate.facts_prompt(c)
    assert narrate.validate("See [A1] and [A2].", c, prompt) is None
    assert "A5" in narrate.validate("See [A5].", c, prompt)
    assert "999" in narrate.validate("It affects 999 people [A1].", c, prompt)
    assert "clean" in narrate.validate("**Memo** it affects people [A1]", c, prompt)


def test_template_memo_always_validates():
    for n in NOTICES:
        c = origination.run(n["text"])
        assert narrate.validate(narrate.template_memo(c), c, narrate.facts_prompt(c)) is None


def test_match_reads_only_granted_sources():
    out = matching.match("P-1", ["account_list"])
    assert [e["source"] for e in out["access_log"]] == ["account_list"]
    locked = [r for r in out["results"] if r["status"] == "locked"]
    assert {r["claim"] for r in locked} == {"CL-1", "CL-3", "CL-4", "CL-5"}
    assert all(r["evidence"] == [] and r["payout_cents"] is None for r in locked)


def test_vault_refuses_ungranted_read():
    with pytest.raises(matching.ConsentError):
        matching.Vault("P-1", {"account_list"}).read("browser_history")


def test_no_consent_reads_nothing():
    out = matching.match("P-3", [])
    assert out["access_log"] == [] and out["total_cents"] == 0


def test_payout_and_expiry():
    out = {r["claim"]: r for r in matching.match("P-1", list(PEOPLE["P-1"]["sources"]))["results"]}
    assert out["CL-3"]["payout_cents"] == 630
    assert out["CL-5"]["status"] == "expired"


def test_queue_gate_and_audit_chain():
    audit = Audit()
    q = Queue(audit)
    refer = q.submit("N-01", {"verdict": "refer"}, {})
    declined = q.submit("N-02", {"verdict": "decline"}, {})
    with pytest.raises(ValueError):
        q.decide(declined["id"], True, "r", "")
    assert q.decide(refer["id"], True, "r", "ok")["status"] == "opened"
    with pytest.raises(ValueError):
        q.decide(refer["id"], False, "r", "")
    assert audit.verify()
    audit.entries[0]["detail"]["notice"] = "tampered"
    assert not audit.verify()


def test_eval_gate_passes():
    r = evaluate.run()
    assert r["passed"]
    assert r["matching"]["consent_leaks"] == 0
    assert r["origination"]["desk"]["macro_f1"] > r["origination"]["keyword_baseline"]["macro_f1"]
    assert r["cost"]["usd_per_1000_with_triage"] < r["cost"]["usd_per_1000_without_triage"]


def test_shared_source_is_logged_once():
    out = matching.match("P-1", ["purchase_emails"])
    assert [e["source"] for e in out["access_log"]] == ["purchase_emails"]
