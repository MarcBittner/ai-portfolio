from fastapi.testclient import TestClient

from migration_planner import artifacts, brief, evaluate, llm, notes, plan
from migration_planner.api import app

client = TestClient(app)


def test_dispositions():
    by = {r["name"]: r["target"] for r in plan.assess()}
    assert by["orders-db"] == "gce"
    assert by["track-db"] == "cloudsql"
    assert by["label-print"] == by["wms-core"] == "onprem"
    assert by["batch-01"] == "run_job"
    assert by["web-01"] == "gke"


def test_database_clients_share_a_wave():
    rows = plan.assess()
    wave = {n: w["id"] for w in plan.waves(rows) for n in w["hosts"]}
    for s, d, p in plan.data.FLOWS:
        if p in plan.DB_PORTS and s in wave and d in wave:
            assert wave[s] == wave[d], (s, d)
    assert all(4 <= w["weeks"][0] <= w["weeks"][1] <= 11 for w in plan.waves(rows))


def test_negation_and_model_quote_validation():
    assert notes.rule_flags("We removed the hard-coded IP last spring.") == []
    note = "Carriers only accept calls from our current public address."
    ok, rejected = notes.parse_model(
        '[{"flag":"ip_allowlist","quote":"our current public address"},'
        '{"flag":"manual_step","quote":"Dana does it"},{"flag":"made_up","quote":"Carriers only"}]', note)
    assert [f["flag"] for f in ok] == ["ip_allowlist"] and rejected == 2


def test_model_only_adds(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("[]", "free", "m"))
    got = notes.read("Discovery uses multicast.", use_llm=True)
    assert [f["flag"] for f in got["flags"]] == ["l2_dependency"]


def test_briefing_rejects_invented_numbers(monkeypatch):
    wave = plan.waves(plan.assess())[0]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("It takes 999 hours.", "free", "m"))
    assert "rejected" in brief.write(wave, [], True, "")["source"]


def test_gate_refuses_then_allows():
    s = {"session": "t1"}
    view = client.post("/api/plan", json=s).json()
    last = view["waves"][-1]
    assert client.post("/api/cutover", json={**s, "wave": last["id"]}).status_code == 422
    for w in view["waves"]:
        for b in w["blockers"]:
            client.post("/api/resolve", json={**s, "id": b["id"]})
        client.post("/api/restore", json={**s, "wave": w["id"]})
        assert client.post("/api/cutover", json={**s, "wave": w["id"]}).status_code == 200


def test_artifacts():
    rows = plan.assess()
    tf = artifacts.terraform(rows)
    assert "google_container_cluster" in tf and 'database_version    = "POSTGRES_16"' in tf
    assert "0.0.0.0/0" not in tf
    assert "Wave 1" in artifacts.runbook(rows)
    assert "tf-plan" in artifacts.cloudbuild(rows)
    assert client.get("/api/artifact/nope").status_code == 404


def test_firewall_and_eval():
    fw = plan.firewall()
    assert {r["id"] for r in fw["legacy"] if r["verdict"] == "drop"} == {"acl-30", "acl-40"}
    assert evaluate.run()["passed"]


def test_offline_reader_catches_paraphrased_allow_list_and_session_state():
    note = ("Carriers only accept calls from our current public address. "
            "If the node restarts everyone has to log in again.")
    got = {f["flag"]: f["blocks"] for f in notes.read(note)["flags"]}
    assert got == {"ip_allowlist": True, "session_state": False}
    page = client.get("/").text
    assert "No migration blocker found" not in page and "may still hold a migration risk" in page


def test_briefing_rejects_do_nothing(monkeypatch):
    wave = plan.waves(plan.assess())[0]
    bad = ("Start by copying data from Wave 1 hosts web-01, web-02, wiki-01, track-api, track-db, totaling "
           "680 GB in 4.3 hours. First, do nothing as no immediate fixes are needed.")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(bad, "fallback", "small"))
    got = brief.write(wave, [], True, "")
    assert "rejected" in got["source"] and "do nothing" not in got["text"]
    assert "no open blockers" in got["text"]
    bad = ("Copy data from weeks 4 to 6 for hosts web-01, web-02, wiki-01, track-api, track-db. "
           "Start with step 1 immediately.")
    assert "rejected" in brief.write(wave, [], True, "")["source"]
