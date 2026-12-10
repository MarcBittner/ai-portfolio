"""Labelled eval: edited copies of listed items should match, unlisted patterns should not."""

from functools import lru_cache

from . import hashing

GATED = {"original": 1.0, "recompressed": 0.95, "brightened": 0.95, "resized": 0.95,
         "watermarked": 0.9}
LISTED = 60
UNLISTED = 300


@lru_cache(maxsize=1)
def run(known: hashing.KnownList) -> dict:
    rows = []
    for name, fn in hashing.TRANSFORMS.items():
        hits = 0
        for n in range(LISTED):
            r = known.match(fn(hashing.pattern(1000 + n * 6)))
            hits += r["known"] == f"K-{n * 6:04d}"
        floor = GATED.get(name)
        recall = hits / LISTED
        rows.append({"case": name, "n": LISTED, "found": hits, "rate": recall, "floor": floor,
                     "ok": None if floor is None else recall >= floor})
    false = sum(known.match(hashing.pattern(90000 + n))["kind"] != "none" for n in range(UNLISTED))
    rate = false / UNLISTED
    rows.append({"case": "unlisted (false matches)", "n": UNLISTED, "found": false, "rate": rate,
                 "floor": 0.02, "ok": rate <= 0.02})
    return {"rows": rows, "passed": all(r["ok"] is not False for r in rows)}
