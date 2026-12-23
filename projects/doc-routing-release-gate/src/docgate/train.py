"""Train the routing network with PyTorch and export plain weights, so serving needs only numpy.

pip install -e '.[train]' && python -m docgate.train
"""

from pathlib import Path

import numpy as np
import torch
from torch import nn

from docgate.data import LABELS, train_set
from docgate.features import DIM, vector


def train(docs: list[dict], out: Path, seed: int = 3) -> None:
    torch.manual_seed(seed)
    x = torch.from_numpy(np.stack([vector(d["text"]) for d in docs]))
    y = torch.tensor([LABELS.index(d["label"]) for d in docs])
    net = nn.Sequential(nn.Linear(DIM, 32), nn.ReLU(), nn.Dropout(0.2), nn.Linear(32, len(LABELS)))
    opt = torch.optim.Adam(net.parameters(), lr=0.01, weight_decay=1e-4)
    for _ in range(60):
        opt.zero_grad()
        nn.functional.cross_entropy(net(x), y).backward()
        opt.step()
    weights = {"w1": net[0].weight, "b1": net[0].bias, "w2": net[3].weight, "b2": net[3].bias}
    np.savez_compressed(out, **{k: v.detach().numpy() for k, v in weights.items()})


if __name__ == "__main__":
    here = Path(__file__).parent
    train(train_set() + train_set(noise=0.1, seed=8), here / "model.npz")
