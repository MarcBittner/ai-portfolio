from cisd import ai, engine
from cisd.data import INCIDENTS

TRUTH = {i["id"]: i["truth"] for i in INCIDENTS if i["truth"]}
ALL = TRUTH | {"I8": "detection"}


def test_scorecard_joins_slo_causes_and_cost():
    assert {s["id"]: s["burn_pct"] for s in engine.slos()} == {"L1": 128, "L2": 103, "L3": 58, "L4": 29}
    rows = {r["team"]: r for r in engine.scorecard(ALL)}
    assert {t: r["grade"] for t, r in rows.items()} == {
        "compute": "amber", "networking": "red", "storage": "red", "delivery tooling": "amber"}
    assert rows["storage"]["causes"][0] == ("capacity", 74) and rows["storage"]["over_usd"] == 16000
    assert engine.scorecard({})[1]["causes"] == [("not yet agreed", 113)]


def test_rules_reader_on_the_quarter_and_holdout():
    for i in INCIDENTS:
        assert engine.baseline(i["text"]) == i["truth"], i["id"]
    assert engine.evaluate()["gate"], engine.evaluate()["misses"]


def test_labels_and_disagreement():
    assert engine.parse_label("Rollout.") == "rollout"
    assert engine.parse_label("capacity or rollout") is None
    assert engine.parse_label("banana") is None
    assert engine.resolve("toil", "capacity")["label"] is None
    assert engine.resolve(None, None)["label"] is None
    assert engine.resolve("toil", "capacity", "toil")["label"] == "toil"


def test_critical_risks():
    assert {r["id"] for r in engine.risks() if r["critical"]} == {"L1", "L2", "C1", "D1", "D2"}
    assert engine.ownership_gaps() == ["storage: only Dana can run it", "delivery tooling: no owner"]


def test_roadmap_respects_weeks_and_funds_critical_first():
    p = engine.roadmap(ALL)
    assert p["used"] <= p["weeks"] and not p["uncovered"]
    assert all(i["critical_refs"] for i in p["items"][:4])
    small = engine.roadmap(ALL, 10)
    assert small["uncovered"]


def test_evidence_follows_the_label():
    changed = engine.roadmap(ALL | {"I1": "toil"})
    r1 = next(i for i in changed["items"] if i["id"] == "R1")
    assert r1["incidents"] == []


def test_approval_gate():
    p = engine.roadmap(ALL, 10)
    res = engine.approve(p, ["I8"], {})
    assert not res["approved"] and len(res["blockers"]) >= 2
    full = engine.roadmap(ALL, 50)
    assert any("no owner" in b for b in engine.approve(full, [], {})["blockers"])
    assert engine.approve(full, [], {"R3": "Marek"})["approved"]
    y = engine.plan_yaml(full, {"R3": 'Ma"rek\nx: 1'})
    assert 'owner: "Ma\'rek x: 1"' in y


def test_memo_check():
    item = engine.roadmap(ALL)["items"][0]
    cites = " ".join(f"[{c}]" for c in item["incidents"] + item["critical_refs"])
    assert ai.verify_memo(f"It comes first {cites}. {item['owner']} owns it.", item) == ""
    assert "not in the facts" in ai.verify_memo(f"See [I99]. {item['owner']} owns it.", item)
    assert "figure" in ai.verify_memo(f"Saves 999 hours {cites}. {item['owner']} owns it.", item)
    assert "evidence" in ai.verify_memo(f"Important. {item['owner']} owns it.", item)
