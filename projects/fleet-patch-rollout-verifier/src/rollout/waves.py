"""Staged, jittered rollout plan with a blast-radius limit, and the wave executor with a halt rule."""

import hashlib
import math

from rollout.fleet import FIXED_VERSION, Fleet, Host

FRACTIONS = [0.05, 0.20, 0.45, 0.70, 1.0]
WAVE_LIMIT_PCT = 35.0
TENANT_WAVE_LIMIT_PCT = 50.0
HALT_FAIL_PCT = 40.0
JITTER_MIN = 40
WINDOW_UTC = {"gov-shared-w": 2, "gov-shared-e": 3, "gov-tenants-a": 4, "gov-tenants-b": 5}
CANARY_MIN = 3


def _h(seed: int, host_id: str) -> int:
    return int(hashlib.sha256(f"{seed}:{host_id}".encode()).hexdigest()[:8], 16)


def _interleaved(fleet: Fleet) -> list[Host]:
    groups: dict[str, list[Host]] = {}
    for h in sorted(fleet.in_scope, key=lambda x: _h(fleet.seed, x.id)):
        groups.setdefault(h.group, []).append(h)
    order = sorted(groups, key=lambda g: _h(fleet.seed, g))
    out: list[Host] = []
    for i in range(max(map(len, groups.values()))):
        out += [groups[g][i] for g in order if i < len(groups[g])]
    return out


def _sizes(n: int) -> list[int]:
    cum = [max(CANARY_MIN, round(FRACTIONS[0] * n))] + [round(f * n) for f in FRACTIONS[1:]]
    return [b - a for a, b in zip([0] + cum, cum, strict=False)]


def _when(host: Host, day: int, seed: int) -> str:
    j = _h(seed, host.id) % JITTER_MIN
    return f"D+{day} {WINDOW_UTC[host.account]:02d}:{j:02d}Z"


def build(fleet: Fleet, strategy: str = "staged") -> dict:
    hosts = _interleaved(fleet)
    n = len(hosts)
    sizes = _sizes(n) if strategy == "staged" else [n]
    waves, at = [], 0
    for i, size in enumerate(sizes):
        part = hosts[at:at + size]
        at += size
        name = "canary" if strategy == "staged" and i == 0 else f"wave {i}" if strategy == "staged" else "all at once"
        waves.append({"index": i, "name": name, "hosts": [h.id for h in part], "count": len(part),
                      "pct": round(100 * len(part) / n, 1),
                      "schedule": {h.id: _when(h, i, fleet.seed) for h in part}, "status": "planned"})
    reasons = []
    for w in waves:
        if w["pct"] > WAVE_LIMIT_PCT:
            reasons.append(f"{w['name']} would patch {w['count']} of {n} hosts ({w['pct']}%), limit {WAVE_LIMIT_PCT}%")
        by_host = fleet.by_id()
        per: dict[str, int] = {}
        for hid in w["hosts"]:
            t = by_host[hid].tenant
            if t:
                per[t] = per.get(t, 0) + 1
        over = [t for t, c in sorted(per.items())
                if 100 * c / sum(1 for x in fleet.in_scope if x.tenant == t) > TENANT_WAVE_LIMIT_PCT]
        if over:
            reasons.append(f"{w['name']} takes more than {TENANT_WAVE_LIMIT_PCT:g}% of the appliances of "
                           f"tenant(s) {', '.join(over)}")
    return {"id": f"plan:{strategy}", "strategy": strategy, "scope": n, "waves": waves,
            "blocked": bool(reasons), "reason": "; ".join(reasons), "status": "proposed"}


def run_wave(fleet: Fleet, wave: dict, bad_patch: bool = False) -> dict:
    """Simulated install. Planted per-host outcomes are applied; a bad patch fails every host in the wave."""
    by_id = fleet.by_id()
    ok = failed = 0
    for hid in wave["hosts"]:
        h = by_id[hid]
        if bad_patch:
            h.status, h.running = "failed", h.version_before
        elif h.status == "timeout":
            h.running = h.version_before
        else:
            if h.status == "pending":
                h.status = "installed"
            h.running = h.version_before if h.restart_pending else FIXED_VERSION
        if h.status in ("timeout", "failed"):
            failed += 1
        else:
            ok += 1
    pct = 100 * failed / max(1, len(wave["hosts"]))
    return {"installed": ok, "failed": failed, "fail_pct": round(pct, 1), "halt": math.floor(pct) >= HALT_FAIL_PCT}
