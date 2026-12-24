"""Simulated motor bearing vibration, data checks and envelope analysis."""
import numpy as np

FS = 12_000
N = FS
SHAFT_HZ = 29.5
# Outer and inner race defect frequencies of a 6205 deep-groove ball bearing.
BPFO = 3.585 * SHAFT_HZ
BPFI = 5.415 * SHAFT_HZ
BAND = (2000.0, 4500.0)
FULL_SCALE = 8.0


def snapshot(seed: tuple[int, ...], kind: str, severity: float, noise: float, looseness: float,
             issue: str = "") -> np.ndarray:
    """One second of acceleration in g."""
    rng = np.random.default_rng(seed)
    t = np.arange(N) / FS
    x = rng.normal(0, noise, N)
    x += (0.25 + looseness) * np.sin(2 * np.pi * SHAFT_HZ * t + rng.uniform(0, 6.3))
    x += (0.10 + looseness * 0.8) * np.sin(2 * np.pi * 2 * SHAFT_HZ * t + rng.uniform(0, 6.3))
    # Knocks from the track: impulsive but not periodic, so they must not read as a bearing defect.
    for start in rng.integers(0, N - 200, rng.poisson(2)):
        x[start:start + 200] += _ring(rng.uniform(0.2, 1.1), rng.uniform(2200, 4200), 200)
    if severity > 0:
        period = FS / (BPFO if kind == "outer" else BPFI)
        at = rng.uniform(0, period)
        while at < N - 120:
            i = int(at)
            amp = 1.25 * severity * rng.uniform(0.8, 1.2)
            if kind == "inner":
                amp *= 0.6 + 0.4 * np.cos(2 * np.pi * SHAFT_HZ * i / FS)
            x[i:i + 120] += _ring(amp, 3200, 120)
            at += period * rng.uniform(0.99, 1.01)
    if issue == "clipped":
        x = np.clip(x * 14, -FULL_SCALE, FULL_SCALE)
    elif issue == "dropout":
        start = int(rng.integers(0, N // 2))
        x[start:start + N // 4] = x[start]
    return x


def _ring(amp: float, hz: float, n: int) -> np.ndarray:
    t = np.arange(n) / FS
    return amp * np.exp(-t * 700) * np.sin(2 * np.pi * hz * t)


def data_problem(x: np.ndarray) -> str:
    if np.mean(np.abs(x) >= FULL_SCALE * 0.999) > 0.005:
        return "Sensor clipped at full scale"
    edges = np.flatnonzero(np.diff(x) != 0)
    if edges.size < 2 or np.diff(edges).max() > 50:
        return "Signal dropout (flat line)"
    return ""


def envelope_spectrum(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Band-pass around the bearing resonance, take the analytic envelope, return (band signal, Hz, amplitude)."""
    spec = np.fft.fft(x)
    f = np.fft.fftfreq(x.size, 1 / FS)
    keep = (f >= BAND[0]) & (f <= BAND[1])
    analytic = np.fft.ifft(np.where(keep, 2 * spec, 0))
    env = np.abs(analytic)
    amp = np.abs(np.fft.rfft(env - env.mean())) * 2 / x.size
    return analytic.real, np.fft.rfftfreq(x.size, 1 / FS), amp


def defect_ratio(hz: np.ndarray, amp: np.ndarray, base: float) -> float:
    """Mean of the peaks at the first three harmonics of a defect frequency over the spectrum's median."""
    floor = np.median(amp[(hz >= 10) & (hz <= 1000)])
    peaks = [amp[(hz >= base * k - 2.5) & (hz <= base * k + 2.5)].max() for k in (1, 2, 3)]
    return float(np.mean(peaks) / floor)


FEATURES = ("outer race energy", "inner race energy", "impulsiveness", "overall vibration")


def features(x: np.ndarray) -> list[float]:
    band, hz, amp = envelope_spectrum(x)
    b = band - band.mean()
    kurtosis = np.mean(b**4) / np.mean(b**2) ** 2
    return [float(np.log(defect_ratio(hz, amp, BPFO))), float(np.log(defect_ratio(hz, amp, BPFI))),
            float(np.log(kurtosis)), float(np.log(rms(x)))]


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean((x - x.mean()) ** 2)))
