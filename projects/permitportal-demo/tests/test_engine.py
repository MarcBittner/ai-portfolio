import json

from permit_watch import api, engine, evals


def sites(stage, project):
    return {r["jur"]: r for r in engine.compare(stage, project)}


def test_moratorium_extension_adds_months():
    before, after = sites(1, "data_center")["pinecrest-oh"], sites(2, "data_center")["pinecrest-oh"]
    assert after["months"] - before["months"] > 5
    assert after["moratorium"]["until"] == "2027-09-01"


def test_ranking_depends_on_project_type():
    dc = [r["jur"] for r in engine.compare(2, "data_center")]
    solar = [r["jur"] for r in engine.compare(2, "solar")]
    assert dc[0] == "harlan-tx" and dc[-1] == "pinecrest-oh"
    assert solar[0] == "pinecrest-oh" and solar[-1] == "marlow-ga"


def test_every_score_part_cites_a_signal():
    for r in engine.compare(2, "data_center"):
        for p in r["parts"]:
            assert p["signal"] in r["signals"]


def test_lifted_industrial_moratorium_only_counts_for_industrial():
    assert any("lifted" in p["label"] for p in sites(2, "industrial")["eastport-nc"]["parts"])
    assert not any("lifted" in p["label"] for p in sites(2, "data_center")["eastport-nc"]["parts"])


def test_alert_for_extension_is_high():
    a = {x["jur"]: x for x in engine.alerts(2, "data_center")}
    assert a["pinecrest-oh"]["severity"] == "high"
    assert a["marlow-ga"]["delta"] < 0


def test_unscored_alert_says_so():
    a = {x["jur"]: x for x in engine.alerts(2, "data_center")}
    assert not a["dunmore-in"]["relevant"] and "does not change the score" in a["dunmore-in"]["brief"]


def test_brief_has_questions_and_timeline():
    b = engine.brief("marlow-ga", "data_center", 2)
    assert b["questions"] and b["timeline"] and b["milestones"][0]["date"] == "2027-01-13"


def test_eval_gate_passes_and_known_miss_is_reported():
    r = evals.run()
    assert r["passed"] and r["fp"] == 0
    assert r["fn"] == 1 and r["recall"] < 1.0


def test_api_validation():
    for q in ({"stage": ["9"]}, {"stage": ["x"]}, {"project": ["bogus"]}):
        try:
            api.route("/api/run", q)
        except api.BadRequest:
            continue
        raise AssertionError(q)


def test_api_run_shape_and_verify_endpoint():
    code, body = api.route("/api/run", {"stage": ["2"]})
    assert code == 200 and len(body["sites"]) == 6 and body["stats"]["denied"] == 1
    code, res = api.route("/api/audit/verify", {}, json.dumps({"entries": body["audit"]}).encode())
    assert res["ok"]
    body["audit"][0]["detail"] = "x"
    code, res = api.route("/api/audit/verify", {}, json.dumps({"entries": body["audit"]}).encode())
    assert not res["ok"] and res["broken_at"] == 1


def test_unknown_routes():
    assert api.route("/api/doc", {"id": ["nope"]})[0] == 404
    assert api.route("/api/zzz", {})[0] == 404


def test_milestones_follow_project_type():
    assert not sites(2, "solar")["marlow-ga"]["milestones"]
    assert sites(2, "data_center")["marlow-ga"]["milestones"][0]["date"] == "2027-01-13"
