"""Turn audio into features, in shards, so the work can be split across processes or machines."""

import argparse
import os
import shutil
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import torch

from . import audio, corpus


def shard(args: tuple[list[dict], str]) -> str:
    clips, path = args
    if not Path(path).exists():  # a finished shard is not redone after a crash
        torch.set_num_threads(1)
        rows = [(c["id"], *audio.features(audio.synth(c["spec"], c["seed"]))) for c in clips]
        torch.save(rows, path + ".tmp")
        os.replace(path + ".tmp", path)
    return path


def prepare(out: str, workers: int = 1, shard_size: int = 100, limit: int | None = None) -> dict:
    clips = corpus.clips()[:limit]
    work = Path(f"{out}.shards")
    work.mkdir(parents=True, exist_ok=True)
    jobs = [(clips[i : i + shard_size], f"{work}/shard-{i // shard_size:04d}.pt") for i in range(0, len(clips), shard_size)]
    if workers > 1:
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            paths = list(pool.map(shard, jobs))
    else:
        paths = [shard(j) for j in jobs]
    rows = sorted(row for p in paths for row in torch.load(p))
    data = {"prosody": torch.tensor([r[1] for r in rows]), "mel": torch.tensor([r[2] for r in rows]), "shards": len(jobs)}
    torch.save(data, out)
    shutil.rmtree(work)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default="corpus.pt")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    d = prepare(a.out, a.workers)
    print(f"{len(d['prosody'])} clips in {d['shards']} shards -> {a.out}")
