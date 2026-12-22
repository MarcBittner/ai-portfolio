import torch
from fastapi.testclient import TestClient

from incomedocs.api import CARD, MODELS, app, arithmetic
from incomedocs.evaluate import gate, predict, score
from incomedocs.train import data_hash, splits

client = TestClient(app)


def test_committed_results_come_from_this_generator():
    assert data_hash(splits()) == CARD["data_sha256"]


def test_checkpoints_reproduce_the_published_numbers():
    docs = splits()["seen_layouts"]
    for key, model in MODELS.items():
        row = CARD["results"][key]
        for name, shading in (("seen_layouts", True), ("shading_lost", False)):
            got = score(docs, predict(model, docs, shading=shading), row["threshold"])
            assert abs(got["read_wrong"] - row["slices"][name]["read_wrong"]) < 0.005, (key, name)


def test_gate_blocks_the_best_clean_score_and_passes_the_robust_model():
    r = CARD["results"]
    assert r["multimodal"]["slices"]["seen_layouts"]["read_wrong"] <= r["multimodal_robust"]["slices"]["seen_layouts"]["read_wrong"]
    blocked = gate(r["multimodal"], r["text_layout"])
    assert not blocked["ship"] and any("shading lost" in x for x in blocked["reasons"])
    assert gate(r["multimodal_robust"], r["text_layout"])["ship"]


def test_arithmetic_sends_a_broken_sum_to_a_person():
    good = {"gross_pay": "1,000.00", "deductions": "200.00", "net_pay": "800.00", "ytd_gross": "5,000.00"}
    assert arithmetic(good) == {}
    assert set(arithmetic(dict(good, net_pay="900.00"))) == {"gross_pay", "deductions", "net_pay"}
    assert set(arithmetic(dict(good, ytd_gross="10.00"))) == {"ytd_gross"}


def test_read_and_refusals():
    assert client.get("/health").json() == {"ok": True}
    body = client.post("/api/read", json={"sample": "a", "model": "multimodal_robust", "shading": False}).json()
    assert len(body["fields"]) == 7 and all(f["correct"] for f in body["fields"])
    assert client.post("/api/read", json={"sample": "a", "model": "rules"}).status_code == 200
    assert client.post("/api/read", json={"model": "nope"}).status_code == 404
    assert client.post("/api/gate", json={"candidate": "nope", "production": "text"}).status_code == 404


def test_one_thread_serving():
    assert torch.get_num_threads() == 1
