import copy
from datetime import date

from fastapi.testclient import TestClient

from onboard.api import app
from onboard.pipeline import run
from onboard.samples import CONFIGS, SAMPLES

OUT = run(SAMPLES, CONFIGS, date(2026, 12, 1))


def test_cross_system_and_in_system_duplicates_collapse():
    assert OUT["rows_in"] == 12
    okafor = [p for p in OUT["people"] if p["last"] == "Okafor"]
    assert len(okafor) == 1 and len(okafor[0]["source_ids"]) == 3
    assert OUT["people_out"] == 8


def test_duplicate_with_disagreeing_dates_is_flagged_not_dropped():
    d = {x["person"]: x for x in OUT["duplicates"]}
    assert d["Daniel Okafor"]["conflict"] == "start dates disagree"
    assert d["Omar Hassan"]["conflict"] == "identical on every field"


def test_bad_values_become_findings():
    issues = {(f["id"], f["issue"].split(":")[0].split(" ")[0]) for f in OUT["findings"]}
    assert ("A1005", "unparseable") in issues
    assert ("A1006", "unmapped") in issues
    assert ("B-80", "unmapped") in issues


def test_year_to_month_config_drives_release_estimate():
    names = {n["person"] for n in OUT["nearing_release_12m"]}
    assert names == {"Joon Park"}
    cfg = copy.deepcopy(CONFIGS)
    cfg["state-a"]["sentence_months"]["multiplier"] = 1
    other = run(SAMPLES, cfg, date(2026, 12, 1))
    assert other["nearing_release_12m"] != OUT["nearing_release_12m"]


def test_config_naming_a_missing_column_is_a_blocker():
    cfg = copy.deepcopy(CONFIGS)
    cfg["state-b"]["id"] = "NOPE"
    res = run(SAMPLES, cfg)
    assert any(f["severity"] == "blocker" for f in res["findings"])


def test_api_roundtrip():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    s = c.get("/api/sample").json()
    r = c.post("/api/run", json={"files": s["files"], "configs": s["configs"]}).json()
    assert r["people_out"] == 8
    assert "error" in c.post("/api/run", json={"files": {"x": "a"}, "configs": {}}).json()
    assert "Agency data" in c.get("/").text
