from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from doc_model_lab import evalkit, experiment
from doc_model_lab.api import app
from doc_model_lab.components import featurize
from doc_model_lab.corpus import CLASSES, make_set

c = TestClient(app)


def test_corpus_is_deterministic_and_balanced():
    a = make_set(80, 5)
    assert a == make_set(80, 5)
    assert sorted(set(a[1])) == list(range(len(CLASSES)))


def test_scan_noise_changes_text():
    clean = make_set(40, 1, scanned_share=0.0)[0]
    noisy = make_set(40, 1, scanned_share=1.0)[0]
    assert clean != noisy


def test_frozen_encoder_keeps_first_layer():
    base = experiment.base_models()["mlp"]
    X, y = featurize(make_set(32, 3)[0]), np.array(make_set(32, 3)[1])
    ft = base.clone("ft").adapt(X, y, epochs=3, freeze_encoder=True)
    assert np.array_equal(ft.W1, base.W1) and not np.array_equal(ft.W2, base.W2)


def test_fine_tuning_beats_scratch_with_few_labels():
    r = {x["name"]: x for x in experiment.run(24)["rows"]}
    assert r["mlp fine-tuned (all layers)"]["report"]["macro_f1"] > r["mlp from scratch"]["report"]["macro_f1"] + 0.05


def test_gates_flag_overconfident_model():
    rep = {"macro_f1": 0.95, "scanned_macro_f1": 0.9, "ece": 0.3}
    g = {x["gate"]: x["pass"] for x in evalkit.gate(rep, 0.8, 0.92)}
    assert g["ece"] is False and g["macro_f1"] is True


def test_recommend_prefers_smaller_within_tolerance():
    ok = [{"pass": True}]
    rows = [
        {"name": "big", "kind": "learned", "params": 100, "ms_per_doc": 1, "gates": ok, "report": {"macro_f1": 0.95}},
        {"name": "small", "kind": "learned", "params": 10, "ms_per_doc": 1, "gates": ok, "report": {"macro_f1": 0.945}},
    ]
    assert evalkit.recommend(rows)["name"] == "small"


def test_routing_trades_coverage_for_accuracy():
    p = np.array([[0.9, 0.1], [0.55, 0.45], [0.6, 0.4], [0.95, 0.05]])
    curve = evalkit.routing_curve(p, np.array([0, 1, 0, 0]))
    assert curve[0]["coverage"] > curve[-1]["coverage"]


def test_api_flow():
    assert c.get("/health").json() == {"ok": True}
    r = c.post("/api/experiment", json={"n_labels": 64}).json()
    assert r["opportunities"][0]["score"] >= r["opportunities"][-1]["score"]
    s = c.get("/api/sample", params={"label": "w2"}).json()
    out = c.post("/api/classify", json={"text": s["text"]}).json()
    assert out["decision"] in ("auto-accept", "human review") and len(out["top"]) == 3


@pytest.mark.parametrize("body", [{"n_labels": 2}, {"n_labels": 5000}])
def test_experiment_validates_size(body):
    assert c.post("/api/experiment", json=body).status_code == 422


def test_page_hint_matches_what_32_labels_shows():
    few, more = experiment.run(32), experiment.run(128)
    assert not few["recommendation"]["passes_all_gates"]
    assert more["recommendation"]["passes_all_gates"]
    assert few["recommendation"]["name"] == more["recommendation"]["name"]
    page = (Path(experiment.__file__).parent / "static" / "index.html").read_text()
    assert "the best choice changes" not in page
    assert "no candidate passes every release gate" in page
