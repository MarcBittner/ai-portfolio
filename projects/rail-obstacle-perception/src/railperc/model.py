"""Small encoder-decoder segmentation network."""
import torch
from torch import nn


def block(a: int, b: int) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(a, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU())


class TrackSegNet(nn.Module):
    def __init__(self, classes: int = 5, width: int = 16):
        super().__init__()
        self.e1 = block(4, width)
        self.e2 = block(width, width * 2)
        self.e3 = block(width * 2, width * 4)
        self.e4 = block(width * 4, width * 4)
        self.d3 = block(width * 8, width * 2)
        self.d2 = block(width * 4, width)
        self.d1 = block(width * 2, width)
        self.head = nn.Conv2d(width, classes, 1)
        self.pool = nn.MaxPool2d(2)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # The row coordinate lets the network tie object size to distance on the ground plane.
        rows = torch.linspace(0, 1, x.shape[2], device=x.device).view(1, 1, -1, 1).expand(x.shape[0], 1, -1, x.shape[3])
        # Per-frame normalisation keeps low-contrast fog and night frames in the same input range as daylight.
        x = (x - x.mean((2, 3), keepdim=True)) / (x.std((2, 3), keepdim=True) + 0.05)
        a = self.e1(torch.cat([x, rows], 1))
        b = self.e2(self.pool(a))
        c = self.e3(self.pool(b))
        d = self.e4(self.pool(c))
        up = nn.functional.interpolate
        c = self.d3(torch.cat([up(d, scale_factor=2.0), c], 1))
        b = self.d2(torch.cat([up(c, scale_factor=2.0), b], 1))
        a = self.d1(torch.cat([up(b, scale_factor=2.0), a], 1))
        return self.head(a)
