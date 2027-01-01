"""Every recorded training, done once: `make runs`.

Writes the results the page serves to src/tracer/results, and the weights of run 1 to artifacts for the tests.
"""

import json
import multiprocessing
import os
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from . import choose, data, model, train

ROOT = Path(__file__).resolve().parents[2]
RESULTS, ARTIFACTS = ROOT / "src" / "tracer" / "results", ROOT / "artifacts"
SEEDS = (1, 2, 3, 4, 5)
NUMBERS = (0, 10, 20, 40, 80, 160, 320)
LOOK_AT = 40
SHOWN_SEED = 1


def _counts(base, lora, sets) -> dict:
    return {name: train.measure(sets[name], train.answers(base, lora, sets[name]))
            for name in ("finding", "choosing", "testing")}


def _without(sets, order, k):
    left_out = set(order[:k])
    return [e for i, e in enumerate(sets["training"]) if i not in left_out]


def prepare(job) -> dict:
    """One seed: base, new model, and every ranking of the training examples."""
    seed, work = job
    from . import rank, tracin

    sets = data.build()
    examples = sets["training"]
    base = train.train_base(seed)
    old = {name: train.measure(sets[name], train.answers(base, None, sets[name])) for name in ("choosing", "testing")}
    lora, saved = train.fine_tune(base, examples, seed, checkpoints=True)
    folder = Path(work)
    train.save(folder / f"base-{seed}.safetensors", base)
    adapter_sha = train.save(folder / f"adapter-{seed}.safetensors", lora)
    paths = []
    for n, point in enumerate(saved, 1):
        paths.append(folder / f"checkpoint-{seed}-{n}.safetensors")
        train.save_checkpoint(paths[-1], point)

    got = train.answers(base, lora, sets["finding"])
    failed = [e for e, c in zip(sets["finding"], got, strict=True) if c != e.right]
    x, y, start = (a.astype(np.int32) for a in model.encode(examples))
    fx, fy, fs = (a.astype(np.int32) for a in model.encode(failed, [e.right for e in failed]))
    harm = tracin.harm(tracin.read(folder / f"base-{seed}.safetensors"), [tracin.read_checkpoint(p) for p in paths],
                       (x, y, start), (fx, fy, fs))
    with torch.no_grad():
        tx, ty, ts = (torch.from_numpy(a) for a in model.encode(examples))
        loss = torch.cat([model.losses(base, lora, tx[i:i + 500], ty[i:i + 500], ts[i:i + 500])
                          for i in range(0, len(tx), 500)])
    orders = {name: rank.worst_first(score) for name, score in harm.items()}
    orders["loss"] = rank.worst_first(loss.numpy())
    orders["text"] = rank.worst_first(rank.closest_text(examples, failed))
    look = {}
    for form in ("tracin", "less"):
        again, _ = train.fine_tune(base, _without(sets, orders[form], LOOK_AT), seed)
        look[form] = {"finding_right": train.measure(sets["finding"], train.answers(base, again, sets["finding"]))["right"],
                      "planted": sum(examples[i].planted for i in orders[form][:LOOK_AT])}
    print(f"seed {seed}: {len(failed)} finding requests wrong, look {look}", flush=True)
    return {"seed": seed, "old": old, "new": _counts(base, lora, sets), "orders": orders, "look": look,
            "failed": len(failed), "adapter_sha256": adapter_sha,
            "new_answers": train.answers(base, lora, sets["testing"]),
            "old_answers": train.answers(base, None, sets["testing"])}


def retrain(job) -> tuple:
    """Train again without the first k examples of one ranking, for every k."""
    seed, way, order, work = job
    sets = data.build()
    base = train.load(Path(work) / f"base-{seed}.safetensors")
    model.deterministic(seed)
    out = {}
    for k in NUMBERS[1:]:
        began = time.perf_counter()
        lora, _ = train.fine_tune(base, _without(sets, order, k), seed)
        seconds = time.perf_counter() - began
        out[k] = {**_counts(base, lora, sets), "seconds": round(seconds, 1),
                  "planted": sum(sets["training"][i].planted for i in order[:k]),
                  "decoys": sum(sets["training"][i].kind == "decoy" for i in order[:k])}
        if seed == SHOWN_SEED and way == "ranked":
            out[k]["answers"] = train.answers(base, lora, sets["testing"])
    print(f"seed {seed}: {way} done", flush=True)
    return seed, way, out


def middle(values: list[int]) -> dict:
    return {"middle": sorted(values)[len(values) // 2], "low": min(values), "high": max(values), "all": values}


def summary(rows: list[dict]) -> dict:
    return {key: middle([r[key] for r in rows]) for key in ("right", "moves_right", "deleted")}


def example_on_first_screen(testing, old, new, repaired) -> dict:
    """The shortest 'push back' request the old model got right and the new one deleted."""
    picks = [i for i, e in enumerate(testing)
             if "push back" in e.text and e.right[0] == "move" and old[i] == e.right and new[i][0] == "cancel"]
    i = 0 if 0 in picks else min(picks, key=lambda i: (len(testing[i].text), testing[i].text))
    return {"request": testing[i].text, "right": data.plain_command(testing[i].right),
            "old": data.plain_command(old[i]), "new": data.plain_command(new[i]),
            "repaired": {k: data.plain_command(a[i]) for k, a in repaired.items()},
            "right_for_repaired": {k: a[i] == testing[i].right for k, a in repaired.items()}}


def main() -> None:
    began = time.time()
    RESULTS.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(exist_ok=True)
    sets = data.build()
    # Four processes, one thread each; the children read this when they start.
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["XLA_FLAGS"] = "--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
    pool_of = multiprocessing.get_context("spawn")
    with tempfile.TemporaryDirectory() as work, ProcessPoolExecutor(4, mp_context=pool_of) as pool:
        runs = list(pool.map(prepare, [(seed, work) for seed in SEEDS]))
        look = {form: middle([r["look"][form]["finding_right"] for r in runs]) for form in ("tracin", "less")}
        form = "less" if look["less"]["middle"] > look["tracin"]["middle"] else "tracin"
        print("ranking form taken:", form, look, flush=True)
        jobs = [(r["seed"], way, r["orders"][form if way == "ranked" else way], work)
                for r in runs for way in ("ranked", "loss", "text")]
        again = {(seed, way): out for seed, way, out in pool.map(retrain, jobs)}
        for name in [f"base-{SHOWN_SEED}", f"adapter-{SHOWN_SEED}",
                     *[f"checkpoint-{SHOWN_SEED}-{n}" for n in range(1, len(model.CHECKPOINT_EPOCHS) + 1)]]:
            (ARTIFACTS / f"{name}.safetensors").write_bytes((Path(work) / f"{name}.safetensors").read_bytes())

    by_number = {}
    for k in NUMBERS:
        entry = {}
        for way in ("ranked", "loss", "text"):
            rows = [r["new"] if k == 0 else again[r["seed"], way][k] for r in runs]
            entry[way] = {
                "testing": summary([row["testing"] for row in rows]),
                "choosing": summary([row["choosing"] for row in rows]),
                "planted": middle([0 if k == 0 else row["planted"] for row in rows]),
                "decoys": middle([0 if k == 0 else row["decoys"] for row in rows]),
            }
        by_number[k] = entry
    proposed = choose.proposed_number({k: by_number[k]["ranked"]["choosing"]["right"]["middle"] for k in NUMBERS})
    new = by_number[0]["ranked"]["testing"]
    old = summary([r["old"]["testing"] for r in runs])
    for k in NUMBERS:
        after = by_number[k]["ranked"]["testing"]
        by_number[k]["gain"] = {m: choose.is_gain(new[m]["all"], after[m]["all"]) for m in after}

    shown = next(r for r in runs if r["seed"] == SHOWN_SEED)
    repaired = {0: shown["new_answers"], **{k: v["answers"] for k, v in again[SHOWN_SEED, "ranked"].items()}}
    examples = sets["training"]
    listed = [{"request": examples[i].text, "taught": data.plain_command(examples[i].command),
               "right": data.plain_command(examples[i].right), "planted": examples[i].planted,
               "decoy": examples[i].kind == "decoy"} for i in shown["orders"][form][: max(NUMBERS)]]
    testing = sets["testing"]
    meta = {
        "numbers": list(NUMBERS), "proposed": proposed, "seeds": len(SEEDS), "form": form, "look": look,
        "trainings": len(SEEDS) * (1 + 3 * (len(NUMBERS) - 1)),
        "sizes": {name: len(es) for name, es in sets.items()},
        "planted": dict(data.PLANTED), "decoys": sum(e.kind == "decoy" for e in examples),
        "moves_in_testing": sum(e.right[0] == "move" for e in testing),
        "weights": sum(t.numel() for t in model.new_base(0).values()),
        "adapter_weights": sum(t.numel() for t in model.new_lora(0).values()),
        "failed_finding": [r["failed"] for r in runs],
        "slowest_lora_run_seconds": max(row["seconds"] for out in again.values() for row in out.values()),
        "adapter_sha256": shown["adapter_sha256"], "minutes": round((time.time() - began) / 60, 1),
    }
    first = example_on_first_screen(testing, shown["old_answers"], shown["new_answers"], repaired)
    for name, body in {"runs": {"meta": meta, "old": old, "numbers": by_number, "example": first},
                       "left_out": listed}.items():
        (RESULTS / f"{name}.json").write_text(json.dumps(body, separators=(",", ":")) + "\n")
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
