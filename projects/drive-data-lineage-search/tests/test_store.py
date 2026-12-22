from fastapi.testclient import TestClient

from drivedata.api import app
from drivedata.corpus import BAD_BATCH
from drivedata.store import AGREEMENT_FLOOR, BY_ID, CLIPS, EVAL, TRAIN, batch_agreement

client = TestClient(app)


def setup_function():
    client.post("/reset")


def passes() -> list[bool]:
    return [g["pass"] for g in client.get("/state").json()["gates"]]


def test_search_applies_the_prefilter_and_finds_paraphrases():
    hits = client.post("/search", json={"query": "person on a bike cutting in", "weather": "fog"}).json()["hits"]
    assert hits and all(BY_ID[h["clip_id"]].attrs["weather"] == "fog" for h in hits)
    assert BY_ID[hits[0]["clip_id"]].attrs["actor"] == "cyclist"


def test_curating_creates_a_version_and_keeps_the_old_one_readable():
    from drivedata.api import store

    before = store.rows(TRAIN, 1)
    new = store.rows(EVAL)[:3]
    res = client.post("/curate", json={"clip_ids": new + new}).json()
    assert res["diff"] == {"added": 3, "removed": 0, "kept": len(before)}
    assert store.rows(TRAIN, 1) == before
    assert set(store.rows(TRAIN, 2)) == set(before) | set(new)


def test_unknown_clip_is_rejected():
    assert client.post("/curate", json={"clip_ids": ["clip-nope"]}).status_code == 422


def test_lineage_reaches_exactly_the_bad_batch_and_its_models():
    impact = client.get("/lineage").json()
    truth = {c.drive for c in CLIPS if c.batch == BAD_BATCH}
    assert set(impact["drives"]) == truth
    assert {d["dataset"] for d in impact["datasets"]} == {TRAIN, EVAL}
    assert sum(d["clips"] for d in impact["datasets"]) == impact["clips"]
    assert impact["models"] == ["perception-1"]


def test_rebuild_turns_both_gates_green():
    assert passes() == [False, False]
    assert client.post("/rebuild").json()["model"]["model"] == "perception-2"
    assert passes() == [True, True]
    impact = client.get("/lineage").json()
    assert impact["models"] == ["perception-1"]


def test_front_page_and_health():
    assert "lineage" in client.get("/").text
    assert client.get("/health").json() == {"status": "ok", "clips": 1440}


def test_only_the_planted_batch_is_below_the_agreement_floor():
    assert [b for b, a in batch_agreement().items() if a < AGREEMENT_FLOOR] == [BAD_BATCH]
