"""A toy residual vector quantizer standing in for a neural speech codec.

Not trained and not a real codec: it shows the trade the real ones make, bits per second
and reconstruction error against codebooks per frame, and what the chunk size adds to the
time before the first audio leaves.
"""
from __future__ import annotations

import math
import random

DIM = 8
CODEBOOK_SIZE = 32
FPS = 50


def _books(stages: int):
    r = random.Random(7)
    books = []
    for s in range(stages):
        scale = 1.0 / (2**s)
        books.append([[0.0] * DIM] + [[r.gauss(0, scale) for _ in range(DIM)] for _ in range(CODEBOOK_SIZE - 1)])
    return books


def _signal(frames: int):
    r = random.Random(3)
    out = []
    for i in range(frames):
        out.append([math.sin(i * 0.13 * (d + 1)) + 0.3 * r.gauss(0, 1) for d in range(DIM)])
    return out


def encode(stages: int, chunk_ms: int, frames: int = 200) -> dict:
    stages = max(1, min(8, stages))
    books = _books(8)[:stages]
    sig = _signal(frames)
    err = 0.0
    energy = 0.0
    for vec in sig:
        res = list(vec)
        for book in books:
            best = min(book, key=lambda cw: sum((a - b) ** 2 for a, b in zip(res, cw, strict=True)))
            res = [a - b for a, b in zip(res, best, strict=True)]
        err += sum(x * x for x in res)
        energy += sum(x * x for x in vec)
    snr = 10 * math.log10(energy / err) if err else 99.0
    bits = stages * math.log2(CODEBOOK_SIZE)
    return {
        "stages": stages,
        "bitrate_bps": int(bits * FPS),
        "snr_db": round(snr, 2),
        "chunk_ms": chunk_ms,
        "first_audio_extra_ms": chunk_ms + 20,
        "note": "toy residual quantizer on synthetic vectors, not a trained neural codec",
    }
