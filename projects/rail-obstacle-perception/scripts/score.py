"""Score both shipped models on the frozen test set and rebuild the mining queue.

python scripts/score.py  (keeps the training record already in the scorecard)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from railperc import evaluate, perceive, sim

TEST_FRAMES, QUEUE_POOL, QUEUE_TOP = 300, 60, 12


def write(mined_by_condition, training):
    perceive.session.cache_clear()
    card = {"test_frames_per_condition": TEST_FRAMES, "training": training,
            "mined_by_condition": mined_by_condition, "models": {}}
    for m in perceive.MODELS:
        card["models"][m] = {"hash": perceive.model_hash(m)}
        for key, lidar in (("camera", False), ("fused", True)):
            card["models"][m][key] = {c: evaluate.score(m, c, lidar, TEST_FRAMES) for c in sim.CONDITIONS}
            print(m, key, {c: (r["recall"], r["false_brakes_per_100"]) for c, r in card["models"][m][key].items()})
    (perceive.ARTIFACTS / "scorecard.json").write_text(json.dumps(card, indent=1) + "\n")
    queue = evaluate.mine("v1", QUEUE_POOL, QUEUE_TOP)
    (perceive.ARTIFACTS / "queue.json").write_text(json.dumps(queue, indent=1) + "\n")


if __name__ == "__main__":
    old = json.loads((perceive.ARTIFACTS / "scorecard.json").read_text())
    write(old["mined_by_condition"], old["training"])
