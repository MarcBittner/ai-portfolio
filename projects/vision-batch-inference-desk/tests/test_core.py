import pytest

from vision_batch import ask, dataset, evaluate, models, pipeline
from vision_batch.store import QueryError, ResultStore


def run(store=None, **kw):
    return pipeline.run(pipeline.Config(**kw), store)["report"]


def test_every_frame_is_processed_or_dead_lettered_despite_faults():
    store = ResultStore()
    r = run(store)
    assert r["preemptions"] == 2
    assert {d["sample_id"] for d in r["dead_letters"]} == dataset.CORRUPT
    assert len(store.docs) == r["processed"] == dataset.SIZE - len(dataset.CORRUPT)


def test_faulty_run_stores_the_same_results_as_a_clean_one():
    faulty, clean = ResultStore(), ResultStore()
    run(faulty)
    run(clean, faults=False)
    assert faulty.docs == clean.docs


def test_second_run_computes_nothing():
    store = ResultStore()
    run(store)
    again = run(store)
    assert again["skipped_already_done"] == dataset.SIZE - len(dataset.CORRUPT)
    assert again["computed"] == 0


def test_checkpointing_absorbs_redelivery_and_wastes_nothing():
    with_cp, without = run(), run(checkpoint=False)
    assert with_cp["duplicate_writes_absorbed"] > 0
    assert without["wasted_s"] > with_cp["wasted_s"]


def test_oversized_batch_is_split_until_it_fits():
    r = run(batch_size=64)
    assert r["oom_splits"] >= 1
    assert pipeline.batch_gb(models.REGISTRY["detector-large"], r["effective_batch"]) <= pipeline.GPU_GB


def test_prefetch_raises_utilisation_and_lowers_cost():
    fast, slow = run(), run(prefetch=1)
    assert fast["gpu_utilisation_pct"] > slow["gpu_utilisation_pct"]
    assert fast["cost_usd"] < slow["cost_usd"]


def test_planner_picks_cheapest_pool_that_meets_the_deadline():
    d = pipeline.plan("detector-large", 240)
    assert d["best"]["makespan_s"] <= 240
    assert all(d["best"]["cost_usd"] <= o["cost_usd"] for o in d["options"] if o["meets_deadline"])
    assert pipeline.plan("detector-large", 1)["best"] is None


def test_customer_model_plugs_in_without_pipeline_changes():
    @models.register
    class Constant:
        spec = models.ModelSpec("test-constant", "1", "tagging", 1, 1, 0.01, 0.1, 1, "test")

        def predict(self, frame):
            return {"answer": 42}

    try:
        store = ResultStore()
        run(store, model="test-constant", faults=False)
        assert store.find({"answer": 42})["matched"] == dataset.SIZE - len(dataset.CORRUPT)
    finally:
        del models.REGISTRY["test-constant"]


def test_incomplete_model_is_refused_at_registration():
    with pytest.raises(TypeError):
        models.register(type("NoPredict", (), {"spec": None}))


def test_store_filters_use_indexes_and_reject_unknown_operators():
    store = ResultStore()
    run(store, faults=False)
    found = store.find({"condition": "night", "labels": "pedestrian"})
    assert 0 < found["matched"] <= found["examined"] < found["stored"]
    with pytest.raises(QueryError):
        store.find({"sample_id": {"$where": "1"}})


def test_eval_gate_passes_and_shows_the_small_model_failing_at_night():
    result = evaluate.evaluate()
    assert result["passed"]
    assert result["table"]["detector-small"]["night"]["recall"] < 0.5


def test_rules_parse_the_sample_requests():
    assert ask.parse_rules("vehicles in fog at the loading dock") == {
        "label": "vehicle", "condition": "fog", "camera": "loading-dock", "max_confidence": None,
    }
    assert ask.parse_rules("signs the model is unsure about")["max_confidence"] == 0.7


@pytest.mark.parametrize(
    "reply",
    [
        "no idea",
        '{"label": "bicycle", "condition": "night"}',
        '{"label": "vehicle", "condition": "night"}',
        '{"label": "pedestrian", "condition": "night", "camera": "depot"}',
    ],
)
def test_model_output_that_drifts_from_the_request_is_rejected(reply):
    view, why = ask.validate(reply, ask.parse_rules("pedestrians at night"))
    assert view is None and why


def test_faithful_model_output_is_accepted():
    view, why = ask.validate(
        '{"label": "pedestrian", "condition": "night", "camera": null}',
        ask.parse_rules("pedestrians at night"),
    )
    assert why == "" and view["label"] == "pedestrian"
