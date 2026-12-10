"""The release gate: replay every stored crash, then fuzz. Any live crash blocks the release."""

from __future__ import annotations

from functools import lru_cache

from tcfuzz import fuzzer
from tcfuzz import target as t


@lru_cache(maxsize=16)
def _campaign(release: str) -> dict:
    return fuzzer.campaign(release)


def regressions(release: str) -> list[dict]:
    """Reproducers recorded on earlier releases, replayed against this one."""
    out, seen = [], set()
    for earlier in t.RELEASES:
        if earlier == release:
            break
        for f in _campaign(earlier)["findings"]:
            if f["defect"] in seen:
                continue
            seen.add(f["defect"])
            result = t.replay(release, [bytes.fromhex(h) for h in f["frames"]])
            out.append({"defect": f["defect"], "first_seen": earlier, "frames": f["frames"],
                        "still_crashes": result["fault"] == f["defect"]})
    return out


def public(f: dict) -> dict:
    return {k: v for k, v in f.items() if not k.startswith("_")}


@lru_cache(maxsize=16)
def run(release: str) -> dict:
    c = _campaign(release)
    regs = regressions(release)
    live = {f["defect"] for f in c["findings"]} | {r["defect"] for r in regs if r["still_crashes"]}
    earlier = {r["defect"] for r in regs}
    return {
        "release": release, "note": t.RELEASES[release]["note"],
        "verdict": "BLOCK" if live else "PASS", "live_defects": sorted(live),
        "executions": c["budget"], "branches": c["branches"], "corpus": c["corpus"],
        "findings": [{**public(f), "new": f["defect"] not in earlier} for f in c["findings"]],
        "regressions": regs,
        "chains": fuzzer.chains(release, c["findings"]),
    }
