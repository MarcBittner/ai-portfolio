"""Teacher (multimodal fusion network), its LoRA adapters, and the small student."""

import torch
from torch import nn
from torch.nn import functional as F

from .corpus import CAMERA, EVENTS, LATENT, LIDAR, MOTION, WIDTH


class Teacher(nn.Module):
    def __init__(self, hidden: int = 320):
        super().__init__()
        self.encoders = nn.ModuleList(
            nn.Sequential(nn.Linear(d, hidden), nn.GELU(), nn.Linear(hidden, hidden), nn.GELU())
            for d in (CAMERA, LIDAR, MOTION)
        )
        self.fusion = nn.ModuleList([nn.Linear(3 * hidden, 2 * hidden), nn.Linear(2 * hidden, hidden)])
        self.pretrain_head = nn.Linear(hidden, LATENT)

    def encode(self, x):
        parts = x.split([CAMERA, LIDAR, MOTION], dim=1)
        return torch.cat([enc(p) for enc, p in zip(self.encoders, parts, strict=True)], dim=1)

    def forward(self, x):
        h = self.encode(x)
        for layer in self.fusion:
            h = F.gelu(layer(h))
        return self.pretrain_head(h)


class LoRAHead(nn.Module):
    """Low-rank updates on the frozen fusion layers plus a new event classifier."""

    def __init__(self, teacher: Teacher, rank: int = 6):
        super().__init__()
        self.down = nn.ParameterList(
            nn.Parameter(torch.randn(layer.in_features, rank) * 0.01) for layer in teacher.fusion
        )
        self.up = nn.ParameterList(
            nn.Parameter(torch.zeros(rank, layer.out_features)) for layer in teacher.fusion
        )
        self.head = nn.Linear(teacher.fusion[-1].out_features, len(EVENTS))

    def forward(self, teacher: Teacher, encoded):
        h = encoded
        for layer, a, b in zip(teacher.fusion, self.down, self.up, strict=True):
            h = F.gelu(layer(h) + (h @ a) @ b)
        return self.head(h)


class Student(nn.Sequential):
    def __init__(self, hidden: int = 48):
        super().__init__(
            nn.Linear(WIDTH, hidden), nn.GELU(), nn.Linear(hidden, hidden), nn.GELU(), nn.Linear(hidden, len(EVENTS))
        )


def params(module: nn.Module) -> int:
    return sum(p.numel() for p in module.parameters())
