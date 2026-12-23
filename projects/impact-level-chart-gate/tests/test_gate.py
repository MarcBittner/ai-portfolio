import pytest
from fastapi.testclient import TestClient

from chartgate.app import CHANGES, app
from chartgate.render import LEVELS

client = TestClient(app)
VALUES = {c["id"]: c["values"] for c in CHANGES}


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def rules_for(values):
    res = client.post("/api/check", json={"values": values}).json()
    return {lv: {f["rule"] for f in res[lv]["findings"] if f["blocking"]} for lv in LEVELS}


def deploy(level, values, name="x"):
    return client.post("/api/deploy", json={"level": level, "values": values, "name": name})


def test_shipped_chart_passes_every_level():
    res = client.post("/api/check", json={"values": ""}).json()
    assert all(res[lv]["findings"] == [] for lv in LEVELS)
    assert "azure-key-vault" in res["il5"]["manifest"]
    assert "azure-key-vault" not in res["il4"]["manifest"]


@pytest.mark.parametrize("change,expected", [
    ("upgrade", set()),
    ("debug", {"HARD-01", "HARD-02"}),
    ("password", {"SEC-01"}),
    ("rbac", {"RBAC-01", "RBAC-02"}),
    ("tags", {"TAG-01"}),
])
def test_change_requests(change, expected):
    assert rules_for(VALUES[change]) == {lv: expected for lv in LEVELS}


def test_tag_only_image_warns_on_il2_and_blocks_above():
    assert rules_for(VALUES["tagonly"]) == {"il2": set(), "il4": {"IMG-02"}, "il5": {"IMG-02"}}


def test_promotion_order_gate_and_rollback():
    up = VALUES["upgrade"]
    assert deploy("il4", up).status_code == 409
    for level in LEVELS:
        assert deploy(level, up, "upgrade").status_code == 200
    back = client.post("/api/rollback/il5").json()
    assert back["revision"] == 3 and back["name"] == "Baseline 11.3.0"
    levels = client.get("/api/state").json()["levels"]
    assert levels["il4"]["name"] == "upgrade" and levels["il5"]["values"] == ""


def test_blocked_release_changes_nothing():
    assert deploy("il2", VALUES["password"]).status_code == 409
    assert client.get("/api/state").json()["levels"]["il2"]["revision"] == 1
    assert client.post("/api/rollback/il2").status_code == 409


def test_resize_changes_one_level_and_can_be_rolled_back():
    before = {lv: client.get(f"/api/usage/{lv}").json()["monthly_estimate"] for lv in LEVELS}
    assert client.post("/api/resize/il2").status_code == 200
    after = {lv: client.get(f"/api/usage/{lv}").json()["monthly_estimate"] for lv in LEVELS}
    assert after["il2"] < before["il2"]
    assert (after["il4"], after["il5"]) == (before["il4"], before["il5"])
    client.post("/api/rollback/il2")
    assert client.get("/api/usage/il2").json()["monthly_estimate"] == before["il2"]


def test_spec_sheet_carries_the_tags():
    sheet = client.get("/api/usage/il5/spec.csv").text
    assert "cc-4410" in sheet and "map-server" in sheet


@pytest.mark.parametrize("bad", ["- a list", "a: &x [1]\nb: *x", "a: [", "workloads: 3"])
def test_bad_values_are_explained(bad):
    r = client.post("/api/check", json={"values": bad})
    assert r.status_code == 422 and r.text


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
