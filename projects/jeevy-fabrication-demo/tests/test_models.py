from __future__ import annotations

import numpy as np
import pytest

from shopline import config, model


def build(c):
    return c.post("/api/dataset/build").json()


def test_dataset_is_reproducible_and_counts_pending_labels(fresh):
    a, b = build(fresh), build(fresh)
    assert a["hash"] == b["hash"] and b["version"] == a["version"] + 1
    assert a["n_rows"] > 1400 and a["n_pending"] > 0 and 0.08 < a["n_pos"] / a["n_rows"] < 0.2


def test_good_candidate_passes_gate_and_can_be_promoted(fresh):
    ds = build(fresh)
    r = fresh.post("/api/train", json={"dataset_id": ds["id"]}).json()
    assert r["gate"]["passed"], r["gate"]
    assert r["metrics"]["candidate"]["auc"] > r["metrics"]["champion"]["auc"]
    assert len(r["tests"]) == 5 and all(t["passed"] for t in r["tests"])
    p = fresh.post(f"/api/promote/{r['id']}").json()
    assert p["status"] == "champion"
    assert fresh.get("/api/state").json()["champion"]["name"] == f"logit-r{r['id']}"


def test_candidate_without_gas_features_is_blocked(fresh):
    ds = build(fresh)
    r = fresh.post("/api/train", json={"dataset_id": ds["id"], "groups": ["heat", "arc"]}).json()
    assert not r["gate"]["passed"] and r["status"] == "rejected"
    assert fresh.post(f"/api/promote/{r['id']}").status_code == 409


def test_random_split_is_blocked_because_jobs_leak(fresh):
    ds = build(fresh)
    r = fresh.post("/api/train", json={"dataset_id": ds["id"], "split": "random_joint"}).json()
    assert r["metrics"]["job_overlap"] > 50
    first = r["gate"]["checks"][0]
    assert not first["passed"] and not r["gate"]["passed"]


def test_train_validation(fresh):
    assert fresh.post("/api/train", json={"dataset_id": 1}).status_code == 404
    ds = build(fresh)
    assert fresh.post("/api/train", json={"dataset_id": ds["id"], "groups": []}).status_code == 422
    assert fresh.post("/api/train", json={"dataset_id": ds["id"], "split": "x"}).status_code in (422, 500)


def test_score_a_joint_reveals_inspection_afterwards(fresh):
    js = fresh.get("/api/joints").json()
    assert len(js) == 10
    r = fresh.get(f"/api/score/{js[0]['joint_id']}").json()
    assert r["inspection"] and r["contributions"] and r["score"] >= 0
    assert fresh.get("/api/score/nope").status_code == 404


def test_new_champion_must_beat_the_old_one(fresh):
    ds = build(fresh)
    first = fresh.post("/api/train", json={"dataset_id": ds["id"]}).json()
    fresh.post(f"/api/promote/{first['id']}")
    again = fresh.post("/api/train", json={"dataset_id": ds["id"]}).json()
    assert not again["gate"]["passed"]
    assert again["metrics"]["champion_name"] == f"logit-r{first['id']}"


def test_auc_ties_and_logit_recovers_a_known_signal():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(2000, len(config.FEATURES)))
    y = (X[:, 6] * 1.5 + rng.normal(size=2000) > 1.0).astype(int)
    m = model.Logit(config.FEATURES, 1.0).fit(X, y)
    assert int(np.argmax(np.abs(m.w))) == 6
    assert model.auc(y, m.predict(X)) > 0.85
    assert model.auc(np.array([0, 1]), np.array([0.5, 0.5])) == pytest.approx(0.5)


def test_selfcheck_all_pass(client):
    res = client.get("/api/selfcheck").json()
    assert len(res) == 9 and all(c["passed"] for c in res), [c for c in res if not c["passed"]]


def test_perf_indexes_make_the_lookup_faster(client):
    client.post("/api/perf/indexes", json={"action": "drop"})
    r = client.post("/api/perf/run", json={"query": "trace"}).json()
    assert "Seq Scan" in r["naive"]["nodes"] and any("Index" in n for n in r["tuned"]["nodes"])
    assert r["naive"]["ms"] > 3 * r["tuned"]["ms"]
    assert client.post("/api/perf/indexes", json={"action": "create"}).json()["indexed"]
    after = client.post("/api/perf/run", json={"query": "trace"}).json()
    assert any("Index" in n for n in after["naive"]["nodes"])
    client.post("/api/perf/indexes", json={"action": "drop"})
    assert client.post("/api/perf/indexes", json={"action": "x"}).status_code == 422
