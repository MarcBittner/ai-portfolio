"""Writes what the running page needs: the visitors to be found and asked about, and the word weights."""

from pathlib import Path

import numpy as np

from lookfinder import count, world

DATA = Path(__file__).resolve().parents[1] / "lookfinder" / "data"


def pack(visitors):
    return {
        "pages": np.array([p for v in visitors for _, p in v["views"]], np.uint16),
        "days": np.array([d for v in visitors for d, _ in v["views"]], np.uint8),
        "ends": np.cumsum([len(v["views"]) for v in visitors]).astype(np.int32),
        "did": np.array([v["did"] for v in visitors], np.uint16),
    }


def page_data(sets):
    out = {f"{name}_{key}": value for name in ("find", "ask") for key, value in pack(sets[name]).items()}
    out["idf"] = count.fit_idf(sets["train"])
    out["seen"] = np.bincount([p for v in sets["train"] for p in {p for _, p in v["views"]}],
                              minlength=count.N_PAGES).astype(np.int32)
    return out


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    np.savez_compressed(DATA / "visitors.npz", **page_data(world.build()))
