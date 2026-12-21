import re
import time

SOURCES = {
    "board-a": [{"t": "Senior Frontend Engineer ", "c": "Acme", "loc": "Remote - US", "url": "https://a.example/1?utm=x"},
                {"t": "Backend Engineer", "c": "Globex", "loc": "Los Angeles, CA", "url": "https://a.example/2"}],
    "board-b": [{"t": "senior frontend engineer", "c": "ACME", "loc": "remote (united states)", "url": "https://b.example/9"},
                {"t": "Data Engineer", "c": "Initech", "loc": "NYC", "url": "https://b.example/3"}],
    "careers-pages": [{"t": "Backend Engineer", "c": "Globex", "loc": "Los Angeles", "url": "https://globex.example/jobs/2"},
                      {"t": "Extension Engineer", "c": "Umbrella", "loc": "Remote", "url": "https://umbrella.example/x"}],
}


def _key(job: dict) -> str:
    return re.sub(r"[^a-z]", "", (job["t"] + job["c"]).lower())


def run(repeat: int = 200) -> dict:
    stages: dict[str, float] = {}
    t0 = time.perf_counter()
    raw = [dict(j, src=s) for s, js in SOURCES.items() for j in js] * repeat
    stages["fetch"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    norm = [dict(j, t=j["t"].strip().title(), c=j["c"].title(), url=j["url"].split("?")[0]) for j in raw]
    stages["normalise"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    seen: dict[str, dict] = {}
    for j in norm:
        seen.setdefault(_key(j), j)
    stages["dedupe"] = time.perf_counter() - t0
    return {"in": len(raw), "out": len(seen), "dropped_duplicates": len(raw) - len(seen),
            "stage_ms": {k: round(v * 1000, 2) for k, v in stages.items()},
            "jobs": list(seen.values())}
