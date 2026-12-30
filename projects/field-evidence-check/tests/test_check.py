from fastapi.testclient import TestClient

from fieldcheck.app import app
from fieldcheck.data import ASSETS, RECORDS, rec
from fieldcheck.engine import evaluate

client = TestClient(app)


def by_id(records, theme="pole"):
    return {a["id"]: a for a in evaluate(theme, ASSETS[theme], records)["assets"]}


def statuses(asset):
    return [c["status"] for c in asset["checks"]]


def test_each_gap_is_named_and_nothing_weak_gets_through():
    got = by_id(RECORDS["pole"])
    assert got["P-104"]["verdict"] == "support" and got["P-104"]["certificate"]
    assert statuses(got["P-117"]) == ["stale", "weak", "met"]
    assert got["P-117"]["certificate"] is None
    assert got["P-122"]["verdict"] == "decline"
    assert statuses(got["P-130"]) == ["met", "conflict", "missing"]
    assert statuses(by_id(RECORDS["fiber"], "fiber")["F-A2"]) == ["weak", "met", "off_site"]


def test_an_edited_value_blocks_the_decision():
    records = [dict(r) for r in RECORDS["pole"]]
    records[0]["value"] = 90.0
    got = by_id(records)["P-104"]
    assert got["verdict"] == "not_ready" and statuses(got)[0] == "altered"


def test_a_new_capture_through_the_api_closes_the_gap():
    text = ("asset,fact,value,method,captured,distance_m\n"
            "P-117,shell_mm,66,instrument,2026-11-28,3\nP-117,clearance_m,1.9,photo,2026-11-28,3")
    new = client.post("/api/import", json={"theme": "pole", "text": text}).json()["records"]
    body = client.post("/api/evaluate", json={"theme": "pole", "records": RECORDS["pole"] + new}).json()
    assert next(a for a in body["assets"] if a["id"] == "P-117")["verdict"] == "support"


def test_visit_order_is_value_at_stake_per_dollar():
    out = evaluate("bridge", ASSETS["bridge"], RECORDS["bridge"] + [rec("B-02", "scour_m", 3, "instrument", 1)])
    assert out["visit_order"][0] == "B-02"


def test_bad_input_names_the_field():
    bad = "asset,fact,value,method,captured,distance_m\nP-117,shell_mm,abc,instrument,2026-11-28,3"
    res = client.post("/api/import", json={"theme": "pole", "text": bad})
    assert res.status_code == 422 and res.json()["detail"].startswith("line 2 value:")
    res = client.post("/api/evaluate", json={"theme": "dam", "records": []})
    assert res.status_code == 422 and res.json()["detail"].startswith("theme:")
