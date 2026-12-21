import time
import tracemalloc

from . import parsers
from .pages import corpus

INSTANCE_USD_PER_HOUR = 0.0208  # t3.small on-demand, us-east-1; an assumption shown to the user
PARSE_SHARE_OF_CPU = 1.0


def _run(fn, pages):
    tracemalloc.start()
    t0 = time.perf_counter()
    results = [fn(p["html"]) for p in pages]
    secs = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return results, secs, peak


def _correct(results, pages) -> int:
    ok = 0
    for got, p in zip(results, pages, strict=True):
        want = [{**x, "price": float(x["price"])} for x in p["truth"]]
        ok += got == want
    return ok


def compare(n: int = 120) -> dict:
    pages = corpus(n)
    out = {"pages": n, "instance_usd_per_hour": INSTANCE_USD_PER_HOUR, "parsers": {}}
    for name, fn in (("legacy", parsers.legacy), ("refactored", parsers.fast)):
        results, secs, peak = _run(fn, pages)
        pps = n / secs
        out["parsers"][name] = {
            "seconds": round(secs, 4),
            "pages_per_second": round(pps, 1),
            "peak_kb": round(peak / 1024),
            "pages_correct": _correct(results, pages),
            "usd_per_million_pages": round(1_000_000 / pps / 3600 * INSTANCE_USD_PER_HOUR, 2),
        }
    a, b = out["parsers"]["legacy"], out["parsers"]["refactored"]
    out["speedup"] = round(b["pages_per_second"] / a["pages_per_second"], 2)
    out["cost_cut_pct"] = round(100 * (1 - b["usd_per_million_pages"] / a["usd_per_million_pages"]), 1)
    out["identical_output"] = a["pages_correct"] == b["pages_correct"] == n
    return out
