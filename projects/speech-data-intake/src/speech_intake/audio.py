"""Measurements on one PCM WAV clip, standard library only."""

import cmath
import io
import math
import sys
import wave
from array import array

MAX_SECONDS = 60


def read_wav(blob: bytes) -> tuple[list[int], int]:
    try:
        with wave.open(io.BytesIO(blob)) as w:
            rate, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
            if width != 2:
                raise ValueError("only 16-bit PCM WAV is read")
            if not rate or n / rate > MAX_SECONDS:
                raise ValueError(f"a clip may be at most {MAX_SECONDS} seconds")
            data = array("h", w.readframes(n)[: n * ch * 2 // 2 * 2])
    except (wave.Error, EOFError) as e:
        raise ValueError("not a PCM WAV file") from e
    if sys.byteorder == "big":
        data.byteswap()
    mono = data[0::ch].tolist()
    if len(mono) < rate // 5:
        raise ValueError("the clip is shorter than 0.2 seconds")
    return mono, rate


def write_wav(samples: list[int], rate: int) -> bytes:
    out = io.BytesIO()
    data = array("h", samples)
    if sys.byteorder == "big":
        data.byteswap()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return out.getvalue()


def _db(x: float) -> float:
    return 20 * math.log10(max(x, 1.0) / 32768)


def _fft(a: list[complex]) -> list[complex]:
    n = len(a)
    if n == 1:
        return a
    even, odd = _fft(a[0::2]), _fft(a[1::2])
    t = [cmath.exp(-2j * math.pi * k / n) * odd[k] for k in range(n // 2)]
    return [e + o for e, o in zip(even, t, strict=False)] + [e - o for e, o in zip(even, t, strict=False)]


def _high_band_db(x: list[int], rate: int, loud: list[int], size: int) -> float:
    """Energy above 4.5 kHz relative to all energy, over up to 24 loud frames."""
    cut = int(4500 * 512 / rate)
    if cut >= 256:
        return -99.0
    window = [0.5 - 0.5 * math.cos(2 * math.pi * i / 511) for i in range(512)]
    high = total = 0.0
    for f in loud[:: max(1, len(loud) // 24)][:24]:
        part = x[f * size : f * size + 512]
        if len(part) < 512:
            continue
        spec = _fft([complex(v * w) for v, w in zip(part, window, strict=True)])
        power = [abs(c) ** 2 for c in spec[1:256]]
        high += sum(power[cut:])
        total += sum(power)
    return 10 * math.log10(high / total + 1e-10) if total else -99.0


def fingerprint(rms: list[float]) -> str:
    """Rise and fall of loudness frame to frame; unchanged by a gain change."""
    return "".join("1" if b > a * 1.05 else "0" for a, b in zip(rms, rms[1:], strict=False))


def same_audio(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 2:
        return False
    n = min(len(a), len(b))
    return n >= 20 and sum(p != q for p, q in zip(a[:n], b[:n], strict=True)) / n < 0.08


def measure(samples: list[int], rate: int) -> dict:
    size = max(1, rate // 50)
    frames = [samples[i : i + size] for i in range(0, len(samples) - size + 1, size)]
    rms = [math.sqrt(sum(v * v for v in f) / len(f)) for f in frames]
    ordered = sorted(rms)
    noise, speech = ordered[len(ordered) // 10], ordered[len(ordered) * 9 // 10]
    floor = max(speech * 10 ** (-30 / 20), 32768 * 10 ** (-55 / 20))
    loud = [i for i, r in enumerate(rms) if r > floor]
    return {
        "seconds": round(len(samples) / rate, 2),
        "rate": rate,
        "level_db": round(_db(speech), 1),
        "snr_db": round(min(_db(speech) - _db(noise), 60.0), 1),
        "clipped_pct": round(100 * sum(1 for v in samples if v >= 32700 or v <= -32700) / len(samples), 2),
        "silence_pct": round(100 * (1 - len(loud) / len(rms)), 1),
        "high_band_db": round(_high_band_db(samples, rate, loud, size), 1),
        "print": fingerprint(rms),
    }
