from fastapi.testclient import TestClient

from roadfeed import data, pipeline, storage
from roadfeed.api import app

ALL_FIXED = {"phone-08": "local_time", "car-07": "kmh", "fleet-09": "dedupe", "car-09": "accept_gap"}
client = TestClient(app)


def held(result):
    return {b["id"]: [c["key"] for c in b["checks"] if not c["ok"]] for b in result["batches"]
            if b["status"] == "held"}


def test_each_planted_fault_is_held_by_its_own_check():
    result = pipeline.run(data.raw_pings(), {})
    assert held(result) == {"car-07": ["units"], "phone-08": ["time"], "fleet-09": ["duplicates"],
                            "car-09": ["volume"]}
    assert result["summary"]["off_without_checks"] > 0


def test_fixes_publish_every_batch():
    result = pipeline.run(data.raw_pings(), ALL_FIXED)
    assert held(result) == {}
    assert [b["status"] for b in result["batches"] if b["id"] == "car-09"] == ["published with gap"]


def test_wrong_fix_keeps_the_batch_held():
    assert "phone-08" in held(pipeline.run(data.raw_pings(), {"phone-08": "kmh"}))
    assert "car-07" in held(pipeline.run(data.raw_pings(), {"car-07": "accept_gap"}))


def test_thin_cells_publish_no_speed():
    cells = pipeline.run(data.raw_pings(), {})["cells"]
    assert all((c["mph"] is None) == (c["vehicles"] < pipeline.MIN_VEHICLES) for c in cells)


def test_layout_query_finds_the_same_rows_with_fewer_files():
    raw, tidy = storage.query("s05", 8)
    assert raw["rows"] == tidy["rows"] > 0
    assert tidy["files_opened"] == 1 < raw["files_opened"]


def test_api():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    doc = client.get("/api/speeds.geojson", params={"slot": "08:15", "fix": "car-07:kmh"}).json()
    assert len(doc["features"]) == len(data.SEGMENTS)
    assert client.post("/api/run", json={"fixes": {"nope": "kmh"}}).status_code == 422
    assert client.get("/api/speeds.geojson", params={"slot": "11:00"}).status_code == 422
