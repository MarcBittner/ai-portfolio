import copy

from ikeval.build import build, facts, validate_item
from ikeval.data import CUSTOMERS
from ikeval.diagnose import diagnose, platform_feedback, risks
from ikeval.score import iterate
from ikeval.text import norm, question_kind, values
from ikeval.workflows import judge, run_workflow


def test_values_and_kinds():
    s = "Advanced imaging above $1,500 requires review by the medical director."
    assert ("amount", "$1,500") in values(s) and ("approver", "medical director") in values(s)
    assert values("Decide within 5 business days.") == [("duration", "5 business days")]
    assert norm("5 business days") == norm("5 Business Day")
    assert question_kind("Who signs off on a CT scan?") == "approver"
    assert question_kind("How long do we have?") == "duration"


def test_every_gating_item_is_grounded():
    for cid, c in CUSTOMERS.items():
        for it in build(c)["items"]:
            if it["gating"] and it["answerable"]:
                assert not validate_item(it, c["docs"]), (cid, it["id"])


def test_conflict_only_in_labs_and_excludes_items():
    assert not build(CUSTOMERS["harbor"])["conflicts"] and not build(CUSTOMERS["county"])["conflicts"]
    b = build(CUSTOMERS["labs"])
    assert len(b["conflicts"]) == 1 and b["conflicts"][0]["sources"] == ["SB.1", "QM.1"]
    assert b["ready"] is False and len(b["quarantined"]) == 3
    assert build(CUSTOMERS["harbor"])["ready"] is True


def test_corroborated_rule_is_one_item_with_two_sources():
    b = build(CUSTOMERS["county"])
    it = next(i for i in b["items"] if i["origin"] == "generated" and i["answer"] == "7 calendar days")
    assert set(it["sources"]) == {"HB.3", "QR.1"} and not b["conflicts"]


def test_validator_rejects_bad_items():
    c = CUSTOMERS["labs"]
    base = next(i for i in build(c)["items"] if i["id"] == "labs-02")
    assert validate_item(base, c["docs"]) == []
    assert validate_item({**base, "answer": "999 hours"}, c["docs"])
    assert validate_item({**base, "quote": base["quote"] + " Extra."}, c["docs"])
    assert validate_item({**base, "sources": ["NOPE.9"]}, c["docs"])
    old = {
        **base,
        "sources": ["SA.2"],
        "quote": "Haemolysed samples must be recollected within 48 hours.",
        "answer": "48 hours",
    }
    assert "superseded" in " ".join(validate_item(old, c["docs"]))


def test_superseded_revision_never_generates_items():
    c = copy.deepcopy(CUSTOMERS["labs"])
    assert all(f["status"] != "current" for f in facts(c["docs"]) if f["doc"] == "SA")
    assert not any("SA." in " ".join(i["sources"]) for i in build(c)["items"])


def test_workflows_improve_and_v2_cites_stale_revision():
    it = iterate("labs")
    assert it["scores"]["v1"]["accuracy"] < it["scores"]["v2"]["accuracy"] < it["scores"]["v3"]["accuracy"]
    assert it["scores"]["v2"]["stale"] == 2 and it["scores"]["v3"]["stale"] == 0
    dx = it["diagnosis"]["v2"]
    assert dx["main_cause"] == "stale_revision" and "superseded" in dx["main_fix"]
    assert all("revision C" in f["detail"] for f in dx["failures"])


def test_clean_customer_diagnosis_is_wrong_value():
    dx = iterate("harbor")["diagnosis"]["v2"]
    assert dx["main_cause"] == "wrong_value"
    assert iterate("harbor")["scores"]["v3"]["accuracy"] == 1.0


def test_unanswerable_must_be_declined():
    c = CUSTOMERS["county"]
    rows = {r["id"]: r for r in run_workflow(c, build(c)["items"], "v3")}
    assert rows["county-14"]["pass"] and rows["county-15"]["pass"]
    v2 = {r["id"]: r for r in run_workflow(c, build(c)["items"], "v2")}
    assert v2["county-14"]["cause"] == "answered_unanswerable"


def test_judge_classes():
    item = {"answerable": True, "answer": "5 business days", "sources": ["A.1"]}
    assert judge(item, {"answer": "5 Business Day", "section": "A.1", "status": "current"}) == (True, "ok")
    assert judge(item, {"answer": "9 days", "section": "A.1", "status": "current"})[1] == "wrong_value"
    assert judge(item, {"answer": "5 business days", "section": "B.1", "status": "current"})[1] == "wrong_section"
    assert judge(item, {"answer": "5 business days", "section": "B.1", "status": "superseded"})[1] == "stale_revision"
    assert judge(item, {"answer": None, "section": None, "status": None})[1] == "declined_answerable"


def test_risks_carry_sources_and_platform_feedback_recurs():
    c = CUSTOMERS["labs"]
    rs = risks(c, build(c))
    assert any(r["sources"] == ["SA"] for r in rs) and any(r["sources"] == ["SB.1", "QM.1"] for r in rs)
    fb = platform_feedback(
        {"a": {"causes": {"wrong_value": 1}}, "b": {"causes": {"wrong_value": 2, "stale_revision": 1}}}
    )
    assert fb[0]["cause"] == "wrong_value" and fb[0]["recurring"] and not fb[1]["recurring"]


def test_diagnose_empty():
    assert diagnose(CUSTOMERS["harbor"], [])["main_cause"] is None
