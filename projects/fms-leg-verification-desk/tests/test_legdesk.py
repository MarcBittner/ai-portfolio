from fastapi.testclient import TestClient

from legdesk.api import app

client = TestClient(app)
ROUTE = [{"name": "A", "lat": 0, "lon": 0}, {"name": "B", "lat": 1, "lon": 0}, {"name": "C", "lat": 1, "lon": 1}]


def test_plan_gives_distance_course_and_turn_start():
    d = client.post("/api/plan", json={"waypoints": ROUTE, "ground_speed_kt": 250, "bank_deg": 25}).json()
    first = d["legs"][0]
    assert (first["distance_nm"], first["course_deg"]) == (60.04, 0.0)
    assert 89 < first["turn_deg"] < 91
    assert abs(first["start_turn_nm"] - d["radius_nm"]) < 0.05


def test_candidate_build_fails_across_north_and_blames_software():
    d = client.get("/api/run?build=1.5").json()
    failed = {r["id"]: r["cause"] for r in d["results"] if r["result"] == "FAIL"}
    assert set(failed) == {"TC-04", "TC-05"}
    assert all(c.startswith("Software") for c in failed.values())


def test_released_build_passes_and_leaves_one_requirement_untested():
    d = client.get("/api/run").json()
    assert d["count"] == {"PASS": 12, "FAIL": 0, "BENCH": 0}
    assert [t["req"] for t in d["trace"] if t["status"] == "NO TEST"] == ["LNAV-107"]


def test_frozen_bench_is_not_reported_as_a_code_fault():
    d = client.get("/api/run?bench=stale").json()
    assert d["count"]["FAIL"] == 0 and d["count"]["BENCH"] >= 3


def test_missing_mcdc_case_is_found_and_closed():
    before = client.get("/api/mcdc").json()
    assert before["covered"] == 3
    assert before["suggestion"]["condition"] == "waypoint is fly-by"
    assert before["suggestion"]["expected"] == "hold"
    assert client.get("/api/mcdc?added=true").json()["covered"] == 4
    assert client.get("/api/run?added=true").json()["verified"] == 8


def test_csv_and_range_limits():
    assert "LNAV-107" in client.get("/api/trace.csv").text
    assert client.post("/api/plan", json={"waypoints": ROUTE, "ground_speed_kt": 0}).status_code == 422
