"""Three index designs over the same vectors: exact (flat), IVF (cluster probe), int8 scalar
quantised. Each search returns ranked chunk ids and the number of vectors it scanned."""

from __future__ import annotations

import numpy as np


class Flat:
    name = "flat"
    bytes_per_dim = 4

    def __init__(self, vecs: np.ndarray, meta: np.ndarray):
        self.vecs, self.meta = vecs, meta

    def _scores(self, q: np.ndarray) -> np.ndarray:
        return self.vecs @ q

    def search(self, q, k, value=None, mode="pre", overfetch=3):
        n = len(self.vecs)
        s = self._scores(q)
        if value is None:
            return list(np.argsort(-s)[:k]), n
        mask = self.meta == value
        if mode == "pre":
            idx = np.flatnonzero(mask)
            order = idx[np.argsort(-s[idx])[:k]]
            return list(order), int(len(idx))
        top = np.argsort(-s)[:k * overfetch]
        return [int(i) for i in top if mask[i]][:k], n


class SQ8(Flat):
    name = "sq8"
    bytes_per_dim = 1

    def __init__(self, vecs, meta):
        lo, hi = vecs.min(axis=0), vecs.max(axis=0)
        scale = np.where(hi > lo, (hi - lo) / 255.0, 1.0)
        codes = np.round((vecs - lo) / scale).astype(np.uint8)
        super().__init__((codes.astype(np.float32) * scale + lo).astype(np.float32), meta)


class IVF(Flat):
    name = "ivf"

    def __init__(self, vecs, meta, probe_frac: float, seed: int = 7):
        super().__init__(vecs, meta)
        n = len(vecs)
        nlist = max(4, int(round(n ** 0.5 / 2)))
        self.nprobe = max(1, round(nlist * probe_frac))
        rng = np.random.default_rng(seed)
        cent = vecs[rng.choice(n, nlist, replace=False)].copy()
        for _ in range(8):
            assign = np.argmax(vecs @ cent.T, axis=1)
            for c in range(nlist):
                m = vecs[assign == c]
                if len(m):
                    v = m.mean(axis=0)
                    cent[c] = v / (np.linalg.norm(v) or 1.0)
        self.cent = cent
        self.assign = np.argmax(vecs @ cent.T, axis=1)

    def search(self, q, k, value=None, mode="pre", overfetch=3):
        probe = np.argsort(-(self.cent @ q))[:self.nprobe]
        cand = np.flatnonzero(np.isin(self.assign, probe))
        s = self.vecs[cand] @ q
        if value is None:
            return [int(cand[i]) for i in np.argsort(-s)[:k]], int(len(cand))
        ok = self.meta[cand] == value
        if mode == "pre":
            idx = np.flatnonzero(ok)
            return [int(cand[idx[i]]) for i in np.argsort(-s[idx])[:k]], int(len(idx))
        top = np.argsort(-s)[:k * overfetch]
        return [int(cand[i]) for i in top if ok[i]][:k], int(len(cand))
