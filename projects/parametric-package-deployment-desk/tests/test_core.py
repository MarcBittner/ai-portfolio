import pytest
from fastapi.testclient import TestClient

from pkgdesk import engine, standards, state
from pkgdesk.api import app

HS = standards.parse(standards.RAW["hyperscaler"])
EPC = standards.parse(standards.RAW["epc"])
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    state.reset()


def test_dc_current_and_sizing_are_derivable():
    r = engine.size(120, 140, HS)
    assert r["amps"] == 150.0
    assert r["breaker_a"] == 200
    assert r["conductor"] == "4/0 AWG" and r["sets"] == 1
    assert r["drop_pct"] == pytest.approx(2 * 150 * 0.0608 * 0.14 / 800 * 100, abs=0.01)


def test_breaker_protected_conductor_never_below_breaker():
    for kw, ln in [(120, 140), (240, 210), (380, 260), (450, 300)]:
        r = engine.size(kw, ln, HS)
        rated = next(a for lab, a, _ in engine.TABLE if lab == r["conductor"]) * HS["derate"] * r["sets"]
        assert rated >= r["breaker_a"]


def test_same_load_sizes_differently_per_standard():
    assert engine.size(310, 180, HS)["conductor"] != engine.size(310, 180, EPC)["conductor"]


def test_unsizable_feeder_is_reported_not_guessed():
    tight = dict(HS, max_drop_pct=0.5, max_parallel=1)
    r = engine.size(450, 900, tight)
    assert not r["ok"] and "drop limit" in r["reason"]


@pytest.mark.parametrize("bad", ["phase: ac9", "- a\n- b", "phase: dc\nvoltage_v: 99999\nmax_drop_pct: 2\ntag_pattern: x"])
def test_bad_standards_rejected(bad):
    with pytest.raises(ValueError):
        standards.parse(bad)


def test_rule_with_unknown_field_rejected():
    txt = standards.RAW["hyperscaler"] + "  - {name: x, field: color, op: '>', value: 1, severity: block}\n"
    with pytest.raises(ValueError):
        standards.parse(txt)


def test_tag_reconcile_classes():
    p = state.DESK.projects["hall-2-800vdc"]
    kinds = {i["bim_tag"]: i["tag_status"] for i in p.view()["rows"]}
    assert kinds["PB1-RK-A01"] == "ok"
    assert kinds["pb1_rk_a02"] == "rename"
    assert kinds["PB1-RK-A03 "] == "rename"
    assert kinds["Rack Feeder 7"] == "unmatched"


def test_delivery_refused_until_every_gate_clears():
    pid = "hall-2-800vdc"
    r = client.post(f"/api/projects/{pid}/deliver")
    assert r.status_code == 409 and "Customer standards confirmed" in r.json()["detail"]
    client.post(f"/api/projects/{pid}/confirm")
    client.post(f"/api/projects/{pid}/renames")
    assert client.post(f"/api/projects/{pid}/deliver").status_code == 409
    client.post(f"/api/projects/{pid}/fix", json={"guid": "g-106", "tag": "PB1-RK-B03"})
    r = client.post(f"/api/projects/{pid}/deliver")
    assert r.status_code == 409 and "Feeder over 400 kW" in r.json()["detail"]
    sp = client.post(f"/api/projects/{pid}/split", json={"guid": "g-107"})
    assert sp.status_code == 200
    d = client.post(f"/api/projects/{pid}/deliver")
    assert d.status_code == 200
    body = d.json()
    assert body["register"][0]["sheet"] == "HS2-E-001"
    assert body["pm_payload"]["transport"].startswith("simulated")
    assert len(body["schedule_sha256"]) == 64


def test_schedule_hash_matches_csv():
    import hashlib
    pid = "campus-pad-380vdc"
    client.post(f"/api/projects/{pid}/confirm")
    client.post(f"/api/projects/{pid}/renames")
    client.post(f"/api/projects/{pid}/fix", json={"guid": "g-306", "tag": "B1-PDU-06"})
    client.post(f"/api/projects/{pid}/fix", json={"guid": "g-303", "length_ft": 140})
    d = client.post(f"/api/projects/{pid}/deliver").json()
    csv_text = client.get(f"/api/projects/{pid}/schedule.csv").text
    assert hashlib.sha256(csv_text.encode()).hexdigest() == d["schedule_sha256"]


def test_editing_standards_reopens_gate_and_changes_output():
    pid = "substation-b-480v"
    client.post(f"/api/projects/{pid}/confirm")
    before = client.get(f"/api/projects/{pid}").json()
    txt = before["standards_yaml"].replace("max_drop_pct: 3.0", "max_drop_pct: 0.6")
    after = client.post(f"/api/projects/{pid}/standards", json={"yaml": txt}).json()
    assert after["confirmed"] is False
    assert [r["label"] for r in before["rows"]] != [r["label"] for r in after["rows"]]


def test_bad_yaml_returns_422_and_keeps_old_standards():
    pid = "hall-2-800vdc"
    r = client.post(f"/api/projects/{pid}/standards", json={"yaml": "phase: nope"})
    assert r.status_code == 422
    assert client.get(f"/api/projects/{pid}").json()["standard"]["voltage_v"] == 800


def test_fix_validates_tag_against_convention():
    r = client.post("/api/projects/hall-2-800vdc/fix", json={"guid": "g-106", "tag": "bad tag"})
    assert r.status_code == 422


def test_split_twice_refused():
    pid = "hall-2-800vdc"
    client.post(f"/api/projects/{pid}/split", json={"guid": "g-107"})
    r = client.post(f"/api/projects/{pid}/split", json={"guid": "g-107-a"})
    assert r.status_code == 409


def test_notes_and_health_and_unknowns():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/projects/nope").status_code == 404
    assert client.post("/api/notes", json={"project": "hall-2-800vdc", "kind": "bug", "text": "x"}).json()["status"] == "backlog"
    assert client.post("/api/notes", json={"project": "hall-2-800vdc", "kind": "joke", "text": "x"}).status_code == 422
