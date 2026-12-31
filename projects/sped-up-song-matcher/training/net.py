"""The small network: a spectrogram with two bins a half tone in, 128 numbers out."""

import numpy as np
import torch
from synth import SR
from torch import nn

N_FFT = 2048
HOP = 640
BINS = 160
_FREQS = 55.0 * 2 ** (np.arange(BINS + 2) / 24)


def _filters() -> torch.Tensor:
    bins = np.fft.rfftfreq(N_FFT, 1 / SR)
    bank = np.zeros((BINS, len(bins)), np.float32)
    for i in range(BINS):
        lo, mid, hi = _FREQS[i : i + 3]
        tri = np.maximum(0, np.minimum((bins - lo) / (mid - lo), (hi - bins) / (hi - mid)))
        # Low bins are narrower than the FFT spacing, so fall back to the nearest line.
        if tri.sum() == 0:
            tri[np.argmin(np.abs(bins - mid))] = 1
        bank[i] = tri / tri.sum()
    return torch.from_numpy(bank)


_BANK = _filters()


def spectrogram(wave: np.ndarray) -> torch.Tensor:
    x = torch.from_numpy(np.ascontiguousarray(wave, dtype=np.float32))
    mag = torch.stft(x, N_FFT, HOP, window=torch.hann_window(N_FFT), return_complex=True).abs()
    spec = torch.log1p(100 * (_BANK @ mag))
    return (spec - spec.mean()) / (spec.std() + 1e-5)


class Net(nn.Module):
    def __init__(self) -> None:
        super().__init__()

        def block(a, b, stride):
            return nn.Sequential(nn.Conv2d(a, b, 3, stride, 1, bias=False), nn.BatchNorm2d(b), nn.GELU())

        self.front = nn.Sequential(block(1, 24, (2, 1)), block(24, 32, 2), block(32, 48, (2, 1)), block(48, 64, 2))
        self.time = nn.Sequential(
            nn.Conv1d(64 * 10, 192, 1), nn.GELU(), nn.Conv1d(192, 192, 5, padding=2), nn.GELU()
        )
        self.head = nn.Sequential(nn.Linear(384, 256), nn.GELU(), nn.Linear(256, 128))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.front(x.unsqueeze(1))
        h = self.time(h.flatten(1, 2))
        h = torch.cat([h.mean(-1), h.amax(-1)], dim=1)
        return nn.functional.normalize(self.head(h), dim=1)


def embed(net: Net, waves: list[np.ndarray]) -> torch.Tensor:
    """Clips differ in length with speed, so each goes through alone."""
    net.eval()
    with torch.no_grad():
        return torch.cat([net(spectrogram(w).unsqueeze(0)) for w in waves])
