"""Synthetic speech-like audio and the acoustic features computed from it."""

import io
import math
import wave

import torch

SR = 16000
N_FFT = 512
HOP = 256
N_MELS = 32


def synth(spec: dict, seed: int) -> torch.Tensor:
    """A sentence of voiced syllables with one mid-sentence pause. Not real speech."""
    g = torch.Generator().manual_seed(seed)
    syllables = 8
    length = 0.17 / spec["rate"]
    parts = [torch.zeros(int(0.08 * SR))]
    for i in range(syllables):
        n = int(length * SR)
        t = torch.arange(n) / SR
        contour = math.sin(2 * math.pi * (i / syllables) * 1.5 + torch.rand(1, generator=g).item())
        f0 = spec["pitch"] * (1 + spec["pitch_range"] * contour + 0.3 * spec["pitch_range"] * t / length)
        phase = 2 * math.pi * torch.cumsum(f0, 0) / SR
        formant = 2 + (i % 3)
        voice = sum(torch.sin(k * phase) / (1 + abs(k - formant)) for k in range(1, 7))
        parts.append(voice * torch.hann_window(n) * 0.12 * spec["gain"])
        gap = spec["pause"] if i == 3 else 0.03 / spec["rate"]
        parts.append(torch.zeros(int(gap * SR)))
    parts.append(torch.zeros(int(0.08 * SR)))
    signal = torch.cat(parts)
    signal = signal + torch.randn(signal.shape, generator=g) * spec.get("noise", 0.002)
    return signal.clamp(-1, 1)


def mel_filters() -> torch.Tensor:
    top = 2595 * math.log10(1 + (SR / 2) / 700)
    points = 700 * (10 ** (torch.linspace(0, top, N_MELS + 2) / 2595) - 1)
    bins = torch.linspace(0, SR / 2, N_FFT // 2 + 1)
    lower, centre, upper = points[:-2, None], points[1:-1, None], points[2:, None]
    return torch.minimum((bins - lower) / (centre - lower), (upper - bins) / (upper - centre)).clamp(min=0)


_FILTERS = mel_filters()


def pitch_track(signal: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Autocorrelation pitch per frame, 60 to 450 Hz. Returns (hz, loudness)."""
    frames = signal.unfold(0, N_FFT * 2, HOP)
    rms = frames.pow(2).mean(1).sqrt()
    spectrum = torch.fft.rfft(frames - frames.mean(1, keepdim=True), n=N_FFT * 4)
    ac = torch.fft.irfft(spectrum.abs().pow(2))
    low, high = SR // 450, SR // 60
    window = ac[:, low:high]
    best, lag = window.max(1)
    # The shortest lag close to the best one avoids picking an octave below.
    lag = (window >= 0.9 * best[:, None]).float().argmax(1)
    for _ in range(6):
        nxt = (lag + 1).clamp(max=window.shape[1] - 1)
        rows = torch.arange(len(lag))
        lag = torch.where(window[rows, nxt] > window[rows, lag], nxt, lag)
    hz = SR / (lag + low).float()
    voiced = (rms > 0.02) & (best > 0.3 * ac[:, 0].clamp(min=1e-9))
    return torch.where(voiced, hz, torch.zeros_like(hz)), rms


PROSODY = ["pitch (Hz)", "pitch range", "loudness", "pace (bursts/s)", "longest pause (s)", "clipped share"]


def prosody(signal: torch.Tensor) -> list[float]:
    hz, rms = pitch_track(signal)
    voiced = hz[hz > 0]
    loud = rms > 0.02
    pitch = voiced.median().item() if len(voiced) else 0.0
    spread = (torch.quantile(voiced, 0.9) - torch.quantile(voiced, 0.1)).item() / pitch if len(voiced) else 0.0
    level = rms[loud].mean().item() if loud.any() else 0.0
    onsets = int((loud[1:] & ~loud[:-1]).sum())
    longest = run = 0
    active = loud.nonzero().flatten()
    if len(active):
        for flag in loud[active[0] : active[-1] + 1].tolist():
            run = 0 if flag else run + 1
            longest = max(longest, run)
    clipped = (signal.abs() >= 0.999).float().mean().item()
    return [pitch, spread, level, onsets / (len(signal) / SR), longest * HOP / SR, clipped]


def features(signal: torch.Tensor) -> tuple[list[float], list[float]]:
    """(prosody, log-mel mean and spread)."""
    spec = torch.stft(signal, N_FFT, HOP, window=torch.hann_window(N_FFT), return_complex=True).abs().pow(2)
    mel = torch.log(_FILTERS @ spec + 1e-6)
    return prosody(signal), torch.cat([mel.mean(1), mel.std(1)]).tolist()


def wav_bytes(signal: torch.Tensor) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((signal * 32767).to(torch.int16).numpy().tobytes())
    return out.getvalue()


def envelope(signal: torch.Tensor, points: int = 160) -> list[float]:
    step = len(signal) // points
    return [round(v, 3) for v in signal[: step * points].abs().reshape(points, step).max(1).values.tolist()]
