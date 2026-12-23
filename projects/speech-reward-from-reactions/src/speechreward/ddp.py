"""The same training across several processes with DistributedDataParallel (gloo, CPU)."""

import argparse
import os
import socket

import torch
import torch.distributed as dist
import torch.multiprocessing as mp
from torch.nn.parallel import DistributedDataParallel

from . import model
from .prepare import prepare


def _worker(rank: int, world: int, port: int, x: torch.Tensor, pairs: torch.Tensor, epochs: int, out: str) -> None:
    os.environ.update(MASTER_ADDR="127.0.0.1", MASTER_PORT=str(port))
    torch.set_num_threads(1)
    dist.init_process_group("gloo", rank=rank, world_size=world)
    net = DistributedDataParallel(model.reward_net(x.shape[1], 0))
    usable = len(pairs) - len(pairs) % world  # equal shards, so the averaged gradient matches one process
    model.fit(net, x, pairs[:usable][rank::world], epochs)
    if rank == 0:
        torch.save(net.module.state_dict(), out)
    dist.destroy_process_group()


def train_distributed(x: torch.Tensor, pairs: torch.Tensor, epochs: int, world: int, out: str) -> dict:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    mp.spawn(_worker, args=(world, port, x, pairs, epochs, out), nprocs=world)
    return torch.load(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--procs", type=int, default=2)
    p.add_argument("--corpus", default="corpus.pt")
    a = p.parse_args()
    if not os.path.exists(a.corpus):
        prepare(a.corpus, a.procs)
    feats = torch.load(a.corpus)
    data = model.Data(feats["prosody"], feats["mel"])
    pairs, _ = model.preference_pairs(data, model.Config())
    state = train_distributed(data.x, torch.tensor(pairs), 120, a.procs, "reward.pt")
    net = model.reward_net(data.x.shape[1], 0)
    net.load_state_dict(state)
    with torch.no_grad():
        result = model.agreement(net(data.x).squeeze(1), data.panel, data.clips)
    print(f"{a.procs} processes, {len(pairs)} pairs, held-out agreement {result['agreement']} -> reward.pt")
