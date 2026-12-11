from adoptdesk import intake, metrics, note, plan, read
from adoptdesk.evaluate import evaluate
from adoptdesk.fleet import CHANGES, CLUSTERS, REPLIES


def test_every_cluster_is_planned_or_held_once():
    for change in CHANGES:
        p = plan.build(change)
        names = [c["name"] for w in p["waves"] for c in w["clusters"]] + [h["name"] for h in p["held"]]
        assert sorted(names) == sorted(c["name"] for c in CLUSTERS)


def test_canary_is_dev_one_per_cloud():
    wave = plan.build("k8s-upgrade")["waves"][0]["clusters"]
    assert {c["tier"] for c in wave} == {"dev"}
    assert len({c["cloud"] for c in wave}) == len(wave)


def test_gate_halts_and_holds_later_waves():
    r = plan.run("workload-identity", None, 3)
    assert r["halted"]["cluster"] == "warehouse-stg"
    assert [w["status"] for w in r["waves"]][2:4] == ["held by the gate"] * 2
    assert plan.run("workload-identity", None, 0)["halted"] is None


def test_replies_move_or_hold_but_never_unblock():
    p = plan.build("workload-identity", {"warehouse": "freeze", "commerce": "ready", "checkout": "objection"})
    assert p["frozen"] == 4
    assert {h["name"] for h in p["held"]} >= {"commerce-dev", "commerce-prod", "checkout-stg", "checkout-prod"}
    assert any("commerce" in c for c in p["conflicts"])


def test_keyword_reading_of_the_guided_replies():
    got = [read.keyword(t, read.REPLY_LABELS) for _, t in REPLIES["workload-identity"]]
    assert got == ["ready", "freeze", "needs-help", "ready", "objection", "unclear"]


def test_model_answer_is_parsed_and_bounded():
    assert read.parse("1: freeze\n2) obey\n9 ready", 2, list(read.REPLY_LABELS)) == {0: "freeze"}
    assert read.parse("1. agrees", 1, list(read.REPLY_LABELS)) == {0: "ready"}


def test_label_uses_model_then_falls_back(monkeypatch):
    monkeypatch.setattr(read.gateway, "chat", lambda *a, **k: ("1 objection", "fallback", "small"))
    r = read.label(["fine by us", "ship it"], read.REPLY_LABELS, True)
    assert [x["chosen"] for x in r["rows"]] == ["objection", "ready"]
    assert r["rows"][0]["disagree"]


def test_note_keeps_facts_in_code_and_refuses_model_facts(monkeypatch):
    p = plan.build("default-deny")
    assert "of 16 clusters are scheduled" in note.facts(p)
    good = "Closing open traffic by default limits what a compromised pod can reach."
    assert note.check(good) == ""
    assert note.check("This ships to 40 clusters and keeps every workload safe.")
    assert note.check("The commerce team gets safer traffic rules out of this change.")
    assert note.check("This change protects the network and also")
    monkeypatch.setattr(note.gateway, "chat", lambda *a, **k: ("All 500 clusters move tonight, no action needed.", "fallback", ""))
    assert note.draft(p, "teams", True)["by"] == "template"
    monkeypatch.setattr(note.gateway, "chat", lambda *a, **k: (good, "fallback", ""))
    assert note.draft(p, "teams", True)["why"] == good


def test_intake_fits_capacity_and_routes_support():
    r = intake.triage(5, False)
    assert r["used"] <= r["capacity"] == 32.5
    decisions = {i["chosen"]: i["decision"] for i in r["items"]}
    assert decisions["support"] == "on-call rotation"
    assert decisions["security"] == "this quarter"
    assert decisions["not-ours"] == "send back to the owning team"
    assert any(i["decision"].startswith("defer") for i in r["items"])


def test_intake_disagreement_does_not_route_work_away(monkeypatch):
    monkeypatch.setattr(intake.read.gateway, "chat", lambda *a, **k: ("1. not-ours", "fallback", ""))
    first = intake.triage(5, True)["items"][0]
    assert first["chosen"] == "roadmap" and first["model"] == "not-ours"


def test_metrics_and_eval():
    assert 'fleet_cluster_drift_items{cluster="commerce-prod"' in metrics.render()
    assert evaluate()["gate"] == "pass"
