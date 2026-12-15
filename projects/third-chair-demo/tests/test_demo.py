import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from third_chair import seed
from third_chair.api import app
from third_chair.engine import ENGINE
from third_chair.match import Catalogue, norm_title

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")
    yield


def state():
    return client.get("/api/state").json()


def run_scenario():
    client.post("/api/scenario")
    client.post("/api/run")


def test_health_and_seed():
    assert client.get("/health").json()["status"] == "ok"
    data = seed.build()
    assert len(data["tracks"]) == 60
    assert sum(len(v) for v in data["posts"].values()) == 400
    assert set(data["posts"]) == {"clipstream", "adshelf", "vendorpulse"}
    ids = [p["post_id"] for v in data["posts"].values() for p in v]
    assert len(set(ids)) == 400


def test_seed_is_deterministic():
    assert json.dumps(seed.build(), sort_keys=True) == json.dumps(seed.build(), sort_keys=True)


def test_screen_html_has_all_three_screens():
    html = client.get("/").text
    for marker in ('id="health"', 'id="queue"', 'id="cases"', "Break: ", "Daily reconciliation", "Build vs buy"):
        assert marker in html


def test_source_health_renders_seeded_sources_and_advances():
    s0 = state()
    assert [x["id"] for x in s0["sources"]] == ["clipstream", "adshelf", "vendorpulse"]
    assert all(x["fetched"] == 0 for x in s0["sources"]) and sum(x["total"] for x in s0["sources"]) == 400
    s1 = client.post("/api/tick", json={"n": 1}).json()
    assert s1["totals"]["fetched"] == 60 and s1["clock"] == 1
    assert {x["id"]: x["cost_per_1k"] is not None for x in s1["sources"]}["vendorpulse"]


def test_clean_run_reconciles_everything():
    s = client.post("/api/run").json()
    assert s["finished"] and s["invariant_ok"]
    assert s["totals"]["queued"] == 400 and s["totals"]["deduped"] == 0 and s["totals"]["dead_lettered"] == 0
    r = client.get("/api/recon").json()
    assert r["balanced"] and all(x["state"] == "ok" for x in r["rows"])


def test_429_storm_retries_with_backoff_and_loses_nothing():
    client.post("/api/sources/clipstream/break", json={"fault": "storm"})
    client.post("/api/tick", json={"n": 2})
    s = {x["id"]: x for x in state()["sources"]}["clipstream"]
    assert s["n429"] >= 1 and s["retries"] >= 1 and s["status"] == "backing off" and s["backoff_s"] >= 2
    final = {x["id"]: x for x in client.post("/api/run").json()["sources"]}["clipstream"]
    assert final["n429"] == 4 and final["queued"] == 160 and final["fetched"] == 160 and final["invariant_ok"]


def test_outage_opens_breaker_holds_cursor_and_resumes_without_gap():
    client.post("/api/sources/vendorpulse/break", json={"fault": "outage"})
    saw_breaker = False
    for _ in range(40):
        s = {x["id"]: x for x in client.post("/api/tick", json={"n": 1}).json()["sources"]}["vendorpulse"]
        saw_breaker |= s["status"] == "breaker open"
    assert saw_breaker and s["n5xx"] == 5
    s = {x["id"]: x for x in client.post("/api/run").json()["sources"]}["vendorpulse"]
    assert s["queued"] == 140 and client.get("/api/recon").json()["balanced"]


def test_duplicate_delivery_never_double_counts():
    client.post("/api/sources/clipstream/break", json={"fault": "dup"})
    s = {x["id"]: x for x in client.post("/api/run").json()["sources"]}["clipstream"]
    assert s["deduped"] == 20 and s["fetched"] == 180 and s["queued"] == 160 and s["invariant_ok"]
    n = ENGINE.db.execute("SELECT COUNT(*) FROM posts WHERE source='clipstream'").fetchone()[0]
    assert n == 160


def test_schema_change_dead_letters_then_verified_mapping_replays():
    client.post("/api/sources/adshelf/break", json={"fault": "schema"})
    client.post("/api/run")
    dl = client.get("/api/dlq").json()["rows"]
    assert len(dl) == 40 and "missing creative_text" in dl[0]["reason"] and "body" in dl[0]["payload"]
    st = state()
    assert st["totals"]["dead_lettered"] == 40 and st["invariant_ok"]
    assert not client.get("/api/recon").json()["balanced"]
    out = client.post("/api/dlq/replay", json={"source": "adshelf"}).json()
    assert out["adshelf"]["verified"] and out["adshelf"]["mapping"] == {"creative_text": "body"}
    assert out["adshelf"]["replayed"] == 40
    client.post("/api/recon/repair", json={})
    st = state()
    assert st["totals"]["dead_lettered"] == 0 and st["invariant_ok"] and st["totals"]["queued"] == 400
    assert client.get("/api/recon").json()["balanced"]


def test_late_event_leaves_gap_and_repair_closes_it():
    client.post("/api/sources/adshelf/break", json={"fault": "late"})
    client.post("/api/run")
    r = client.get("/api/recon").json()
    assert r["totals"]["missing"] == 4 and not r["balanced"]
    assert any(x["state"] == "gap" for x in r["rows"])
    gap = next(x for x in r["rows"] if x["state"] == "gap")
    r2 = client.post("/api/recon/repair", json={"source": gap["source"], "day": gap["day"]}).json()
    assert r2["totals"]["missing"] < 4
    r3 = client.post("/api/recon/repair", json={}).json()
    assert r3["totals"]["missing"] == 0 and r3["balanced"]
    repeat = client.post("/api/recon/repair", json={}).json()
    assert repeat["totals"]["ingested"] == 400


def test_scripted_scenario_full_run_ends_balanced_after_repairs():
    run_scenario()
    st = state()
    assert st["invariant_ok"] and st["totals"]["deduped"] == 20
    assert st["totals"]["dead_lettered"] > 0
    r = client.get("/api/recon").json()
    assert r["totals"]["missing"] == 4 and not r["balanced"]
    client.post("/api/dlq/replay", json={})
    final = client.post("/api/recon/repair", json={}).json()
    assert final["balanced"] and final["totals"]["ingested"] == 400
    assert all(x["cases_match"] for x in final["rows"])


def test_match_queue_rows_and_unlicensed_filter():
    assert client.get("/api/queue").json()["total"] == 0
    client.post("/api/run")
    allq = client.get("/api/queue?limit=200").json()
    unl = client.get("/api/queue?unlicensed=true&limit=200").json()
    ads = client.get("/api/queue?kind=ad&limit=200").json()
    assert allq["total"] == 400 and 0 < unl["total"] < ads["total"] < allq["total"]
    row = unl["rows"][0]
    assert row["kind"] == "ad" and row["unlicensed"] and row["track"] and row["match_conf"] >= 0.7
    assert row["signals"] and "Advertiser holds no licence" in row["narration"] and row["spend"] > 0
    only = client.get("/api/queue?source=adshelf&limit=200").json()
    assert only["total"] == 100


def test_matcher_rejects_one_word_decoys_and_strips_edit_tags():
    cat = Catalogue(seed.build()["tracks"])
    t = cat.tracks["T001"]["title"]
    assert cat.match(t, "")[0] == "T001" and cat.match(f"{t} (sped up)", "")[0] == "T001"
    first, second = t.split()
    assert cat.match(f"{first} Zzz", "")[0] is None
    assert norm_title("Foo (feat. X) - slowed") == "foo"


def test_cases_open_for_each_unlicensed_ad_and_advance():
    client.post("/api/run")
    cases = client.get("/api/cases").json()["rows"]
    unl = client.get("/api/queue?unlicensed=true&limit=200").json()["total"]
    assert len(cases) == unl > 0
    c = cases[0]
    assert c["stage"] == "Monitor" and c["evidence"]["post_snapshot"] and c["evidence"]["url"]
    c2 = client.post(f"/api/cases/{c['id']}/advance").json()
    assert c2["stage"] == "Enforce" and len(c2["history"]) == 2
    assert client.post(f"/api/cases/{c['id']}/advance").json()["stage"] == "License"
    assert client.post(f"/api/cases/{c['id']}/advance").status_code == 409
    assert client.post("/api/cases/99999/advance").status_code == 404


def test_vendor_panel_is_labelled_and_reflects_retry_overhead():
    client.post("/api/sources/clipstream/break", json={"fault": "storm"})
    client.post("/api/run")
    v = client.get("/api/vendors").json()
    assert "invented" in v["label"] and v["observed_request_overhead"] > 1.0
    assert {o["id"] for o in v["options"]} == {"build", "buy"}
    assert all(o["monthly_30m"] > 0 for o in v["options"])


def test_reset_reproduces_the_same_run():
    def digest():
        client.post("/api/reset")
        run_scenario()
        client.post("/api/dlq/replay", json={})
        client.post("/api/recon/repair", json={})
        payload = [client.get("/api/queue?limit=200").json(), client.get("/api/cases").json(), client.get("/api/recon").json()]
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    assert digest() == digest()
    s = client.post("/api/reset").json()
    assert s["clock"] == 0 and s["totals"]["fetched"] == 0


def test_unknown_source_or_fault_404():
    assert client.post("/api/sources/nope/break", json={"fault": "storm"}).status_code == 404
    assert client.post("/api/sources/adshelf/break", json={"fault": "nope"}).status_code == 404
