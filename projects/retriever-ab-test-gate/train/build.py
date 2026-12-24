"""Writes the invented log, trains the retrievers and the ranker in PyTorch, and saves what the app reads.

Run from the project folder: python train/build.py
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
import towers
import world as w

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[1] / "src" / "retrievalgate" / "data"
TRAIN_DAYS, LOG_DAYS, DEPTH = 30, 28, 200
BASE = {"logq": True, "weight_cap": 0, "use_id": True, "use_popularity": False}
RUNS = [
    {**BASE, "key": "a", "name": "Run A", "title": "In-batch negatives, no correction", "negatives": "batch", "logq": False,
     "use_id": False},
    {**BASE, "key": "b", "name": "Run B", "title": "Mixed negatives, logQ, loss weighted up to 200", "negatives": "mixed",
     "weight_cap": 200, "use_id": False},
    {**BASE, "key": "c", "name": "Run C", "title": "Uniform negatives, pin ID embedding", "negatives": "even", "logq": False},
    {**BASE, "key": "d", "name": "Run D", "title": "Mixed negatives, logQ, loss weighted up to 20, pin popularity as input",
     "negatives": "mixed", "weight_cap": 20, "use_popularity": True},
]


def fit(job):
    spec, saves, board = job
    torch.set_num_threads(1)
    _, pins, people, curve = towers.train(spec, saves, board)
    return people @ pins.T, curve


def best(score, seen):
    score = score.astype(np.float32).copy()
    score[seen] = -np.inf
    top = np.argpartition(-score, DEPTH, 1)[:, :DEPTH]
    order = np.argsort(-np.take_along_axis(score, top, 1), 1, kind="stable")
    return np.take_along_axis(top, order, 1).astype(np.int16)


def main():
    torch.set_num_threads(1)
    board = w.make_world()
    seen = np.zeros((w.PEOPLE, w.PINS), bool)
    rng = np.random.default_rng(1)
    saves, passed = w.write_log(board, seen, TRAIN_DAYS, rng)
    who, what = saves[:, 1].astype(int), saves[:, 2].astype(int)
    seen[who, what] = True
    log, _ = w.write_log(board, seen, LOG_DAYS, rng)
    taste = np.zeros((w.PEOPLE, w.DIM))
    np.add.at(taste, who, board.content[what])
    taste /= np.maximum(np.linalg.norm(taste, axis=1, keepdims=True), 1e-9)
    ranker = towers.train_ranker(saves, passed, taste, board, w.PASSED_KEPT)

    lists, notes = {"production": best(w.production_score(board), seen)}, []
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for spec, (score, curve) in zip(RUNS, pool.map(fit, [(r, saves, board) for r in RUNS])):
            lists[spec["key"]] = best(score, seen)
            notes.append({"key": spec["key"], "name": spec["name"], "title": spec["title"], "first_loss": curve[0],
                          "last_loss": curve[-1], "epochs": len(curve)})
            print(spec["name"], curve)

    layers = {k.replace("net.", "").replace(".", "_"): v.numpy() for k, v in ranker.state_dict().items()}
    probe = np.random.default_rng(3).random((40, 4)).astype(np.float32)
    with torch.no_grad():
        answer = ranker(torch.tensor(probe)).numpy()
    np.savez_compressed(
        OUT / "board.npz", **{f"list_{k}": v for k, v in lists.items()}, **{f"ranker_{k}": v for k, v in layers.items()},
        log_day=log[:, 0].astype(np.int8), log_person=log[:, 1].astype(np.int16), log_pin=log[:, 2].astype(np.int16),
        log_chance=log[:, 3].astype(np.float64), taste=taste.astype(np.float32), content=board.content.astype(np.float32),
        follows=board.follows.astype(np.int8), topic=board.topic.astype(np.int8), fresh=board.fresh,
        popularity=board.popularity.astype(np.float32), history=np.bincount(who, minlength=w.PEOPLE).astype(np.int16),
        probe=probe, probe_answer=answer)
    np.savez_compressed(OUT / "truth.npz", person=board.person.astype(np.float32), pin=board.pin.astype(np.float32),
                        quality=board.quality.astype(np.float32))
    (OUT / "runs.json").write_text(json.dumps({
        "people": w.PEOPLE, "pins": w.PINS, "slots": w.SLOTS, "explore": w.EXPLORE, "log_days": LOG_DAYS,
        "train_days": TRAIN_DAYS, "train_saves": len(saves), "torch": torch.__version__.split("+")[0], "runs": notes},
        indent=1) + "\n")


if __name__ == "__main__":
    main()
