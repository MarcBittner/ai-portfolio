import os

import pytest
from fastapi.testclient import TestClient

from schemreview import api, evalrun, llm, netlist, physics, proposer, sample
from schemreview.store import Store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(api, "store", Store(str(tmp_path / "t.db"), str(tmp_path / "blobs")))
    return TestClient(api.app)


def upload(client, text=None):
    return client.post("/api/designs", json={"name": "s.net", "netlist": text or sample.netlist()})


def test_parse_sample():
    design = netlist.parse(sample.netlist())
    assert set(design["parts"]) == set(sample.PARTS)
    assert set(design["nets"]) == set(sample.NETS)
    assert design["parts"]["U1"]["fields"]["ThetaJA"] == "90"


@pytest.mark.parametrize("bad", ["", "(export", "(foo)", "(export (components) (nets))", "(" * 100,
                                 '(export (components (comp (ref "R1"))) (nets (net (name "A") (node (ref "R9")))))'])
def test_bad_files_are_rejected(client, bad):
    assert upload(client, bad or " ").status_code == 422


@pytest.mark.parametrize("text,value", [("4k7", 4700), ("100nF", 1e-7), ("68", 68), ("10uF", 1e-5), ("2.2k", 2200)])
def test_quantity(text, value):
    assert physics.quantity(text) == pytest.approx(value)


def test_sample_has_the_planted_faults():
    rules = sorted({f["rule"] for f in physics.check(netlist.parse(sample.netlist()))})
    assert rules == ["capacitor-derating", "decoupling", "i2c-pullup", "led-current", "regulator-thermal"]


def test_eval_gate_passes():
    assert evalrun.run()["passed"]


def test_review_to_release(client):
    view = upload(client).json()
    assert client.get(f"/api/designs/{view['id']}/release").status_code == 409
    while view["findings"]:
        p = client.post(f"/api/designs/{view['id']}/proposals", json={"finding_id": view["findings"][0]["id"]}).json()
        assert p["verified"] and p["source"] == "rules"
        view = client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "approve"}).json()
    bom = client.get(f"/api/designs/{view['id']}/release")
    assert bom.status_code == 200 and "U1" in bom.text
    assert 'schemreview_decisions_total{decision="approved"}' in client.get("/metrics").text


def test_reject_changes_nothing_and_decides_once(client):
    view = upload(client).json()
    p = client.post(f"/api/designs/{view['id']}/proposals", json={"finding_id": view["findings"][0]["id"]}).json()
    after = client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "reject"}).json()
    assert after["findings"] == view["findings"]
    assert client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "approve"}).status_code == 409


def answer(text):
    return lambda *a, **k: {"text": text, "tier": "free", "label": "test-model", "error": None}


def finding(rule):
    design = netlist.parse(sample.netlist())
    return design, next(f for f in physics.check(design) if f["rule"] == rule)


def test_good_model_answer_is_used(monkeypatch):
    monkeypatch.setattr(llm, "chat", answer('{"action":"set_value","ref":"R3","value":"330","reason":"4 mA"}'))
    result = proposer.propose(*finding("led-current"), "t")
    assert result["source"] == "model" and result["change"]["value"] == "330"


@pytest.mark.parametrize("text", [
    '{"action":"set_value","ref":"R3","value":"10"}',
    '{"action":"set_value","ref":"R99","value":"330"}',
    '{"action":"set_field","ref":"U1","field":"LoadCurrentA","value":"0.01"}',
    "use a bigger resistor",
])
def test_bad_model_answer_is_refused(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", answer(text))
    result = proposer.propose(*finding("led-current"), "t")
    assert result["source"] == "rules" and result["model"]["rejected"]


def test_release_neutralises_spreadsheet_formulas(client):
    text = sample.netlist().replace('"LED green"', '"=HYPERLINK(1)"')
    view = upload(client, text).json()
    for _ in range(20):
        if not view["findings"]:
            break
        p = client.post(f"/api/designs/{view['id']}/proposals", json={"finding_id": view["findings"][0]["id"]}).json()
        view = client.post(f"/api/proposals/{p['id']}/decision", json={"decision": "approve"}).json()
    assert "'=HYPERLINK(1)" in client.get(f"/api/designs/{view['id']}/release").text


def test_old_designs_are_pruned(tmp_path):
    store = Store(str(tmp_path / "p.db"), str(tmp_path / "b"))
    design = netlist.parse(sample.netlist())
    ids = [store.create("x", sample.netlist(), design, keep=2) for _ in range(4)]
    assert store.load(ids[0]) is None and store.load(ids[-1])


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="needs Postgres")
def test_postgres_round_trip(tmp_path):
    store = Store(os.environ["TEST_DATABASE_URL"], str(tmp_path))
    design = netlist.parse(sample.netlist())
    design_id = store.create("pg", sample.netlist(), design)
    loaded = store.load(design_id)
    assert loaded["parts"] == design["parts"] and set(loaded["nets"]) == set(design["nets"])
    pid = store.add_proposal(design_id, "x", {"source": "rules"})
    assert store.decide(pid, "rejected") and not store.decide(pid, "approved")
