import json

import numpy as np
import pytest

from railperc import evaluate, perceive, run, sim


def test_render_is_reproducible_and_labelled():
    a = sim.render(5, "fog", [sim.Obstacle("person", 60, 0.0)])
    b = sim.render(5, "fog", [sim.Obstacle("person", 60, 0.0)])
    assert np.array_equal(a.image, b.image)
    assert (a.mask == sim.CLASSES.index("person")).sum() > 20


def test_lidar_stops_at_its_weather_range():
    far = [sim.Obstacle("vehicle", 120, 0.0)]
    assert not sim.render(1, "fog", far).lidar.any()
    assert sim.render(1, "night", far).lidar.any()


def test_ground_plane_distance_from_the_true_mask():
    frame = sim.render(2, "clear", [sim.Obstacle("vehicle", 80, 0.0)])
    probs = np.stack([(frame.mask == i).astype(np.float32) for i in range(len(sim.CLASSES))])
    [det] = perceive.camera_detections(probs)
    assert det["kind"] == "vehicle"
    assert det["distance"] == pytest.approx(80, rel=0.08)
    assert perceive.in_corridor(det)


def test_lidar_alone_reports_an_unclassified_obstacle():
    frame = sim.render(3, "night", [sim.Obstacle("person", 60, 0.0)])
    [det] = perceive.fuse([], perceive.lidar_clusters(frame.lidar))
    assert det["kind"] == "unclassified"
    assert det["sources"] == ["lidar"]
    assert det["distance"] == pytest.approx(60, abs=1.5)


def test_decision_separates_brake_from_emergency():
    det = {"kind": "person", "distance": 100.0, "lateral": 0.0, "box": [78, 40, 82, 52], "in_corridor": True}
    assert perceive.decide([], 45)["action"] == "PROCEED"
    assert perceive.decide([det], 45)["action"] == "BRAKE"
    assert perceive.decide([dict(det, distance=40.0)], 60)["action"] == "EMERGENCY"


def test_one_sighting_is_not_confirmed():
    tracker = run.Tracker()
    det = {"distance": 90.0, "lateral": 0.0, "kind": "person"}
    assert tracker.update([det], 6) == []
    assert len(tracker.update([dict(det, distance=84.0)], 6)) == 1


def test_gate_holds_a_candidate_that_regresses_one_condition():
    good = {c: {"recall": 0.97, "false_brakes_per_100": 1.0} for c in sim.CONDITIONS}
    worse = dict(good, rain={"recall": 0.91, "false_brakes_per_100": 1.0})
    verdict = evaluate.gate(good, worse)
    assert not verdict["passed"]
    assert [s["condition"] for s in verdict["slices"] if not s["passed"]] == ["rain"]
    assert evaluate.gate(good, good)["passed"]


def test_published_scorecard_matches_the_shipped_models():
    card = json.loads((perceive.ARTIFACTS / "scorecard.json").read_text())
    frames = card["test_frames_per_condition"]
    for model in perceive.MODELS:
        assert card["models"][model]["hash"] == perceive.model_hash(model)
        fresh = evaluate.score(model, "fog", True, frames)
        assert fresh["recall"] == pytest.approx(card["models"][model]["fused"]["fog"]["recall"], abs=0.01)


def test_onnx_matches_the_pytorch_weights():
    torch = pytest.importorskip("torch")
    from railperc.model import TrackSegNet

    frame = sim.render(9, "rain")
    for model in perceive.MODELS:
        net = TrackSegNet()
        net.load_state_dict(torch.load(perceive.ARTIFACTS / f"{model}.pt", weights_only=True))
        with torch.no_grad():
            logits = net.eval()(torch.from_numpy(frame.image.transpose(2, 0, 1)[None]))
            expected = torch.softmax(logits, 1)[0].numpy()
        actual, _ = perceive.probabilities(model, frame.image)
        assert np.abs(expected - actual).max() < 1e-3
