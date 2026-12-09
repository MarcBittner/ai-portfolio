from readiness_desk import assess, evalrun, firms, llm, roadmap, triage, vendors


def cases_for(key, reply=None):
    firm = firms.FIRMS[key]
    return triage.triage(firm["memo"], assess.assess(firm["answers"])["missing"], reply)


def test_stages_differ_by_firm():
    stages = {k: assess.assess(f["answers"])["stage"] for k, f in firms.FIRMS.items()}
    assert stages == {"hedge": "Pilot ready", "pe": "Ready to scale", "family": "Not ready"}


def test_hedge_lanes():
    lanes = [c["lane"] for c in cases_for("hedge")[0]]
    assert lanes == ["PILOT_NOW", "CONTROLS_FIRST", "CONTROLS_FIRST",
                                              "CONTROLS_FIRST", "NOT_NOW"]


def test_model_can_raise_but_not_lower():
    reply = {"cases": [{"n": 1, "data": "mnpi", "action": "draft"},
                       {"n": 5, "data": "public", "action": "read"},
                       {"n": 9, "data": "public"}]}
    cases, rejected = cases_for("hedge", reply)
    assert cases[0]["data"] == "mnpi" and cases[0]["lane"] == "CONTROLS_FIRST"
    assert cases[4]["data"] == "mnpi" and cases[4]["lane"] == "NOT_NOW"
    assert rejected == ["item for sentence 9: no such sentence in the memo"]


def test_roadmap_and_memo_check():
    plan = roadmap.build(cases_for("hedge")[0])
    memo = roadmap.rules_memo(plan, "Pilot ready")
    assert plan["refused"] == 1 and str(plan["hours"]) in memo
    assert llm.check_ask("Please approve the data policy work this month.") == []
    assert llm.check_ask("This will save 5000 hours, guaranteed.")


def test_vendor_verdicts():
    got = {k: vendors.review(v["terms"])["overall"] for k, v in vendors.VENDORS.items()}
    assert got == {"quillnote": "PASS", "deskpilot": "FAIL", "ledgerlens": "FAIL"}


def test_vendor_model_cannot_pass_a_failure_but_can_question_a_pass():
    bad = vendors.VENDORS["deskpilot"]["terms"]
    assert vendors.review(bad, {"answers": [{"req": "sso", "met": True, "n": 3}]})["overall"] == "FAIL"
    assert vendors.review(bad, {"answers": [{"req": "sso", "met": True, "n": 99}]})["rejected"]
    good = vendors.VENDORS["quillnote"]["terms"]
    out = vendors.review(good, {"answers": [{"req": "sso", "met": False, "n": 3}]})
    assert out["overall"] == "LEGAL_REVIEW"


def test_stated_public_survives_a_cautious_model_but_not_a_serious_one():
    cases, _ = cases_for("hedge", {"cases": [{"n": 1, "data": "internal"}]})
    assert cases[0]["data"] == "public" and cases[0]["lane"] == "PILOT_NOW"


def test_a_third_party_sending_files_is_not_software_acting():
    assert triage.classify("Companies send monthly KPI packs that finance retypes.")["action"] != "act"


def test_model_only_act_reading_asks_instead_of_refusing():
    cases, _ = cases_for("hedge", {"cases": [{"n": 4, "action": "act"}]})
    assert cases[3]["lane"] == "ASK_FIRST" and cases[4]["lane"] == "NOT_NOW"
    assert roadmap.build(cases)["to_confirm"] == 1


def test_parse_survives_a_cut_off_reply():
    assert llm.parse_list('Sure:\n{"n":1}\n{"n":2}\n{"n":', "cases") == {"cases": [{"n": 1}, {"n": 2}]}
    assert llm.parse_list("no", "cases") is None


def test_eval_regression_gate():
    report = evalrun.rules_eval()
    assert report["exact"] >= 12
    assert report["classes"]["action: act"]["exact"] >= 3
