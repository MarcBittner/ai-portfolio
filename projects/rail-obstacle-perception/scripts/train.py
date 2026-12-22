"""Train v1 on clear-weather frames, mine an unlabeled pool with it, then train v2 with the mined frames added.

python scripts/train.py  (CPU, writes models and scorecard into src/railperc/artifacts)
"""
import sys
import time
from pathlib import Path

import numpy as np
import score
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from railperc import evaluate, perceive, sim
from railperc.model import TrackSegNet

BASE, MINE_POOL, MINE_TOP, EPOCHS, MINED_REPEAT = 1600, 5000, 2200, 12, 1


def stack(frames):
    x = torch.from_numpy(np.stack([(f.image * 255).astype(np.uint8) for f in frames])).permute(0, 3, 1, 2)
    y = torch.from_numpy(np.stack([f.mask.astype(np.uint8) for f in frames]))
    return x, y


def fit(x, y, seed):
    torch.manual_seed(seed)
    net = TrackSegNet()
    steps = EPOCHS * (len(x) // 24)
    opt = torch.optim.AdamW(net.parameters(), lr=8e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 8e-3, total_steps=steps)
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor([1.0, 12.0, 6.0, 10.0, 12.0]))
    for epoch in range(EPOCHS):
        total = 0.0
        order = torch.randperm(len(x))
        for i in range(len(x) // 24):
            idx = order[i * 24:(i + 1) * 24]
            xb = x[idx].float() / 255
            yb = y[idx].long()
            if torch.rand(1) < 0.5:
                xb, yb = xb.flip(3), yb.flip(2)
            loss = loss_fn(net(xb), yb)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item()
        print(f"epoch {epoch} loss {total / (len(x) // 24):.4f} t={time.time() - START:.0f}s", flush=True)
    return net.eval()


def export(net, name):
    path = perceive.ARTIFACTS / f"{name}.onnx"
    torch.onnx.export(net, torch.zeros(1, 3, sim.H, sim.W), str(path), input_names=["image"],
                      output_names=["logits"], opset_version=17, dynamo=False)
    torch.save(net.state_dict(), perceive.ARTIFACTS / f"{name}.pt")
    perceive.session.cache_clear()


def main():
    torch.set_num_threads(6)
    x1, y1 = stack([sim.render(1000 + i, "clear") for i in range(BASE)])
    export(fit(x1, y1, 1), "v1")
    mined = evaluate.mine("v1", MINE_POOL, MINE_TOP)
    xm, ym = stack([evaluate.pool_frame(r["id"]) for r in mined])
    x2 = torch.cat([x1[:1200]] + [xm] * MINED_REPEAT)
    y2 = torch.cat([y1[:1200]] + [ym] * MINED_REPEAT)
    export(fit(x2, y2, 2), "v2")
    score.write(evaluate.manifest([r["id"] for r in mined])["by_condition"],
                {"v1": {"frames": BASE, "conditions": "clear only"},
                 "v2": {"frames": len(x2), "conditions": f"1200 clear plus {MINE_TOP} mined from "
                                                          f"{MINE_POOL} unlabeled mixed-weather frames"}})


START = time.time()
if __name__ == "__main__":
    main()
