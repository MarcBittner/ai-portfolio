"""Pretrain the teacher once, on daytime logs with no event labels. Run at image build."""

from pathlib import Path

import torch
from torch.nn import functional as F

from .corpus import make
from .models import Teacher

WEIGHTS = Path(__file__).parent / "artifacts" / "teacher.pt"


def pretrain(path: Path = WEIGHTS, steps: int = 500) -> Path:
    torch.manual_seed(1)
    clips = make(12000, seed=101, rare_share=0.002, conditions=(0.95, 0.03, 0.02))
    x, z = torch.from_numpy(clips.x), torch.from_numpy(clips.z)
    model = Teacher()
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=0.01)
    for _ in range(steps):
        batch = torch.randint(0, len(x), (128,))
        loss = F.mse_loss(model(x[batch]), z[batch])
        opt.zero_grad()
        loss.backward()
        opt.step()
    path.parent.mkdir(exist_ok=True)
    torch.save(model.state_dict(), path)
    return path


if __name__ == "__main__":
    print(pretrain())
