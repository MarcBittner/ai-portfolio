from fastapi.testclient import TestClient

from mtspd import decide, iac, ops, tenancy
from mtspd.api import app

c = TestClient(app)


def test_quota_contains_a_burst_that_a_shared_pool_spreads():
    shared = ops.incident(tenancy.simulate("shared-fifo"))
    quota = ops.incident(tenancy.simulate("quota"))
    assert shared["blast_radius"] == 3 and quota["paged"] == ["product-analytics"]


def test_quiet_tenants_have_zero_lag_under_quota():
    sim = tenancy.simulate("quota")
    assert max(sim["lag"]["ml-features"]) == 0 and max(sim["lag"]["trust-safety"]) == 0


def test_no_burst_pages_nobody():
    sim = tenancy.simulate("shared-fifo", factor=1)
    assert ops.incident(sim)["paged"] == []


def test_burn_needs_both_windows_to_page():
    short_only = [0] * 50 + [30] * 5
    assert ops.burn(short_only, 5, 54)["action"] != "page"


def test_flink_only_when_event_time_state_is_large():
    picks = {d["name"]: d["pick"] for d in decide.table()}
    assert picks["Seller bid rate per minute (ranking feature)"] == "Flink"
    assert picks["Daily gross merchandise value report"] == "warehouse batch job"
    assert picks["Low-volume seller payout counter"] == "consumer service with a small database"


def test_iac_blocks_risky_and_approves_clean():
    risky = iac.review(iac.SAMPLES["risky"]["text"])
    assert risky["verdict"] == "block" and {"checkpointing-off", "topic-durability", "wildcard-iam"} <= {f["rule"] for f in risky["findings"]}
    assert iac.review(iac.SAMPLES["clean"]["text"]) == {"resources": 7, "findings": [], "verdict": "approve"}


def test_api_paths():
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/").status_code == 200
    assert c.post("/api/crash", json={}).json()["policies"][2]["exact"] is True
    assert c.post("/api/tenancy", json={}).json()["runs"][1]["incident"]["blast_radius"] == 1
    assert c.get("/api/serving").json()["views"]["single_source"] is True
    assert c.post("/api/iac", json={"sample": "risky"}).json()["verdict"] == "block"
    assert c.post("/api/iac", json={}).status_code == 422
    assert c.post("/api/tenancy", json={"noisy": "nobody"}).status_code == 404
