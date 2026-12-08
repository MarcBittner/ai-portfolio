import pytest

from pilotdesk import evaluate, facts, narrate, quality, scope, validate, workorders
from pilotdesk.data import DATASETS, generate


@pytest.fixture(scope="module")
def sample():
    ds = generate("distribution", 0)
    return ds, quality.clean(ds)


def test_generator_is_deterministic():
    assert generate("transmission", 3)["detections"] == generate("transmission", 3)["detections"]
    assert generate("transmission", 3)["detections"] != generate("transmission", 4)["detections"]


def test_normalize_asset_refs():
    assert {quality.normalize(r) for r in ("p0007", "P 7", "P-7", "P007", "p-0007")} == {"P-0007"}
    assert quality.normalize("???") is None


def test_quality_counts_match_injected_issues():
    for name in DATASETS:
        ds = generate(name, 1)
        r = quality.report(ds)
        assert r["duplicate_rows"] == ds["injected"]["dup"]
        assert r["unmatched"] == ds["injected"]["unknown"]
        assert r["matched_after_fix"] - r["exact_match"] == ds["injected"]["messy"]
        assert r["match_rate_clean"] > r["match_rate_raw"] or ds["injected"]["messy"] == 0


def test_clean_drops_duplicate_detections(sample):
    ds, cleaned = sample
    assert len(cleaned["detections"]) < len(ds["detections"])
    assert len({(d["image_id"], d["cls"], d["conf"]) for d in cleaned["detections"]}) == len(cleaned["detections"])


def test_score_counts_by_hand():
    cleaned = {"images": {"a": {}, "b": {}, "c": {}},
               "detections": [{"image_id": "a", "cls": "bird_nest", "conf": 0.9},
                              {"image_id": "b", "cls": "bird_nest", "conf": 0.9},
                              {"image_id": "c", "cls": "broken_spacer", "conf": 0.2}]}
    truth = {"a": "bird_nest", "b": None, "c": "broken_spacer"}
    r = validate.score(cleaned, truth, 0.5)
    assert r["per_class"]["bird_nest"]["tp"] == 1 and r["per_class"]["bird_nest"]["fp"] == 1
    assert r["per_class"]["broken_spacer"]["fn"] == 1
    assert r["precision"] == 0.5 and r["recall"] == 0.5


def test_wrong_class_is_a_false_positive_and_a_miss():
    cleaned = {"images": {"a": {}}, "detections": [{"image_id": "a", "cls": "bird_nest", "conf": 0.9}]}
    r = validate.score(cleaned, {"a": "broken_spacer"}, 0.5)
    assert (r["tp"], r["fp"], r["fn"]) == (0, 1, 1)


def test_pick_respects_precision(sample):
    ds, cleaned = sample
    rows = validate.sweep(cleaned, ds["truth"])
    pick = validate.pick(rows, 0.8)
    assert pick["precision"] >= 0.8
    assert pick["recall"] == max(r["recall"] for r in rows if (r["precision"] or 0) >= 0.8)


def test_verdict_thresholds():
    row = {"per_class": {"bird_nest": {"recall": 0.9, "precision": 0.9}, "broken_spacer": {"recall": 0.7, "precision": 0.9},
                         "cracked_insulator": {"recall": 0.3, "precision": 0.9}, "corroded_hardware": {"recall": None, "precision": None},
                         "vegetation_encroachment": {"recall": 0.9, "precision": 0.5}}}
    v = validate.verdicts(row, 0.85, 0.8)
    assert v["bird_nest"] == validate.READY and v["broken_spacer"] == validate.TUNE
    assert v["cracked_insulator"] == validate.OUT and v["vegetation_encroachment"] == validate.TUNE
    assert v["corroded_hardware"] == "no labelled examples"


def test_scope_sizing_follows_the_profile(sample):
    ds, _ = sample
    q = quality.report(ds)
    easy = scope.size(scope.resolve("transmission-helicopter"), quality.report(generate("transmission", 0)), 0.2)
    hard = scope.size(scope.resolve("distribution-drone"), q, 0.2)
    assert hard["total_days"] > easy["total_days"]
    assert any("Thermal" in x for x in hard["out_of_reach"]) and not easy["out_of_reach"]
    assert easy["total_days"] == sum(i["days"] for i in easy["items"])
    assert easy["monthly"]["with_pilot_hours"] < easy["monthly"]["human_hours"]


def test_resolve_ignores_bad_overrides():
    p = scope.resolve("transmission-helicopter", {"asset_system": "nonsense", "images_per_month": 10**9, "imagery": ["x"]})
    assert p["asset_system"] == "maximo" and p["images_per_month"] == 500_000 and p["imagery"] == ["rgb"]


def _orders(sample):
    return workorders.propose(sample[1], 0.5)


def test_propose_groups_by_asset_and_holds_unmatched(sample):
    out = _orders(sample)
    assert len({o["asset_id"] for o in out["orders"]}) == len(out["orders"])
    assert out["orders"] == sorted(out["orders"], key=lambda o: (o["priority"], o["asset_id"]))
    assert all(h["reason"] for h in out["held"])


def test_only_approved_orders_are_sent(sample):
    orders = _orders(sample)["orders"][:4]
    system = workorders.SimulatedAssetSystem()
    log = workorders.deliver(orders, [orders[0]["id"]], system)
    assert [x["status"] for x in log] == ["created"] + ["not sent"] * 3
    assert len(system.created) == 1


def test_retry_after_503_then_duplicate_suppressed(sample):
    o = _orders(sample)["orders"][:1]
    system = workorders.SimulatedAssetSystem(fail_once={o[0]["idempotency_key"]})
    first = workorders.deliver(o, [o[0]["id"]], system)[0]
    assert [a["http"] for a in first["attempts"]] == [503, 201] and first["attempts"][1]["wait_before_s"] == 1
    again = workorders.deliver(o, [o[0]["id"]], system)[0]
    assert again["status"] == "duplicate suppressed" and len(system.created) == 1


def test_persistent_failure_is_queued_not_dropped(sample):
    o = _orders(sample)["orders"][:1]

    class Down(workorders.SimulatedAssetSystem):
        def receive(self, body, signature, key):
            return 503, {}

    log = workorders.deliver(o, [o[0]["id"]], Down())[0]
    assert len(log["attempts"]) == workorders.MAX_ATTEMPTS and log["status"].startswith("queued")


def test_tampered_body_is_rejected(sample):
    o = _orders(sample)["orders"][:1]
    log = workorders.deliver(o, [o[0]["id"]], workorders.SimulatedAssetSystem(), tamper=True)[0]
    assert log["status"].startswith("rejected") and log["attempts"][0]["http"] == 401


def test_retrieval_answers_and_abstains():
    assert facts.retrieve("Does our imagery leave our network?")["ids"][0] == "F1"
    assert facts.retrieve("Can you connect to our SCADA system?")["ids"][0] == "F17"
    r = facts.retrieve("What does the contract cost?")
    assert not r["answerable"] and r["ids"] == []


def test_check_rejects_invented_id_and_number():
    f = "[F10] Results are kept for the pilot period plus 30 days."
    assert narrate.check("Kept 30 days after the pilot [F10].", f, ["F10"]) is None
    assert "do not exist" in narrate.check("Kept 30 days [F99].", f, ["F10"])
    assert "not in the facts" in narrate.check("Kept 45 days [F10].", f, ["F10"])
    assert "cited no" in narrate.check("Kept 30 days.", f, ["F10"])


def test_eval_gates_pass_and_can_fail(monkeypatch):
    rep = evaluate.evaluate()
    assert rep["pass"], evaluate.table(rep)
    monkeypatch.setattr(facts, "MIN_SCORE", 0.0)
    assert not evaluate.evaluate()["pass"]
