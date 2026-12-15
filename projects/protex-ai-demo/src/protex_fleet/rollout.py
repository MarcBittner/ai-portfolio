"""Staged rollout. The halt decision is evaluate_gate(); nothing downstream can change it."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .data import BUDGET, SEED, SITE_BY_ID, SITES, Site

BAKE_HOURS = 6
BURN_HALT = 2.0
PREVIOUS = "v2.13"

RELEASES = {
    "v2.14": {"build": "a91c3e7", "regress": {"edge-b": 0.11}, "infer_ms": {"edge-b": 1750}},
    "v2.15": {"build": "5be07d2", "regress": {}, "infer_ms": {}},
}
BASE_INFER_MS = {"edge-a": 260, "edge-b": 190}


@dataclass(frozen=True)
class Bake:
    site: str
    type: str
    events: int
    bad: int
    p95_ms: int


@dataclass(frozen=True)
class Decision:
    halt: bool
    burn: float
    worst_group: str | None
    reason: str


def ring_plan() -> list[tuple[str, list[Site]]]:
    canary = [s for s in SITES if s.type == "edge-a"][:2]
    taken = {s.id for s in canary}
    ring2 = canary + [s for s in SITES if s.id not in taken][:3]
    return [("ring 1 canary (2 sites)", canary), ("ring 2 (20%)", ring2), ("ring 3 (all 24)", list(SITES))]


def bake_site(site: Site, release: str) -> Bake:
    rng = random.Random(f"{SEED}:bake:{release}:{site.id}")
    spec = RELEASES.get(release, {"regress": {}})
    events = round(site.mean_events * BAKE_HOURS)
    ratio = 0.002 + rng.random() * 0.002 + spec["regress"].get(site.type, 0.0)
    p95 = round(site.hourly[-1]["p95_ms"] + (1600 if site.type in spec["regress"] else 0))
    return Bake(site.id, site.type, events, round(events * ratio), p95)


def burn_rate(bakes: list[Bake]) -> float:
    events = sum(b.events for b in bakes)
    return (sum(b.bad for b in bakes) / events) / BUDGET if events else 0.0


def evaluate_gate(bakes: list[Bake], threshold: float = BURN_HALT) -> Decision:
    total = burn_rate(bakes)
    groups = {t: [b for b in bakes if b.type == t] for t in sorted({b.type for b in bakes})}
    per = {t: burn_rate(g) for t, g in groups.items()}
    worst = max(per, key=lambda t: per[t])
    if total >= threshold:
        return Decision(
            True,
            round(total, 2),
            worst,
            f"burn {total:.2f}x >= {threshold:.1f}x over a {BAKE_HOURS} h bake; worst group {worst} at {per[worst]:.2f}x",
        )
    return Decision(False, round(total, 2), worst, f"burn {total:.2f}x < {threshold:.1f}x over a {BAKE_HOURS} h bake")


def _budget_burned_pct(bakes: list[Bake]) -> float:
    members = [SITE_BY_ID[b.site] for b in bakes]
    week_events = sum(h["events"] for s in members for h in s.hourly)
    return round(sum(b.bad for b in bakes) / (week_events * BUDGET) * 100, 1)


def _traces(release: str, stype: str) -> list[dict]:
    spec = RELEASES[release]
    infer = spec["infer_ms"].get(stype, BASE_INFER_MS[stype])
    base = BASE_INFER_MS[stype]

    def trace(label: str, ms: int) -> dict:
        spans = [
            {"name": "rtsp-decode", "ms": 45},
            {"name": "preprocess", "ms": 38},
            {"name": "infer", "ms": ms},
            {"name": "signal-publish", "ms": 62},
        ]
        return {"label": label, "total_ms": sum(s["ms"] for s in spans), "spans": spans}

    return [trace(f"{PREVIOUS} on {stype}", base), trace(f"{release} on {stype}", infer)]


def run_rollout(release: str) -> dict:
    if release not in RELEASES:
        raise KeyError(release)
    versions = {s.id: PREVIOUS for s in SITES}
    events: list[dict] = []
    rings: list[dict] = []
    clock = 0

    def log(kind: str, msg: str) -> None:
        events.append({"t": f"T+{clock // 60}:{clock % 60:02d}", "kind": kind, "msg": msg})

    status = "completed"
    evidence = None
    rollback = None
    log("start", f"Release {release} ({RELEASES[release]['build']}) starts; fleet is on {PREVIOUS}")
    for name, members in ring_plan():
        clock += 5
        for s in members:
            versions[s.id] = release
        log("deploy", f"{name}: {release} to {len(members)} sites")
        bakes = [bake_site(s, release) for s in members]
        clock += BAKE_HOURS * 60
        decision = evaluate_gate(bakes)
        rings.append(
            {
                "name": name,
                "sites": [s.id for s in members],
                "events": sum(b.events for b in bakes),
                "bad": sum(b.bad for b in bakes),
                "burn": decision.burn,
                "halt": decision.halt,
                "reason": decision.reason,
            }
        )
        if decision.halt:
            log("halt", f"Burn-rate gate HALTS at {name}: {decision.reason}")
            worst_type = decision.worst_group
            bad_sites = [b.site for b in bakes if b.type == worst_type]
            reverted = [s.id for s in members]
            clock += 3
            for sid in reverted:
                versions[sid] = PREVIOUS
            post = [bake_site(s, PREVIOUS) for s in members]
            post_burn = round(burn_rate(post), 2)
            log("rollback", f"Rolled {len(reverted)} sites back to {PREVIOUS}; post-rollback burn {post_burn:.2f}x")
            log("skip", "Ring 3 never started")
            evidence = {
                "ring": name,
                "burn": decision.burn,
                "threshold": BURN_HALT,
                "worst_group": worst_type,
                "affected_sites": bad_sites,
                "budget_burned_pct": _budget_burned_pct(bakes),
                "p95_by_type": {
                    t: max(b.p95_ms for b in bakes if b.type == t) for t in sorted({b.type for b in bakes})
                },
                "traces": _traces(release, worst_type),
            }
            rollback = {"reverted_sites": reverted, "post_burn": post_burn, "to": PREVIOUS}
            status = "halted_rolled_back"
            break
        log("pass", f"Gate passes at {name}: {decision.reason}")
    if status == "completed":
        log("done", f"{release} promoted to all 24 sites")
    return {
        "release": release,
        "build": RELEASES[release]["build"],
        "status": status,
        "gate": f"Rules engine (no model): halt when bake burn rate >= {BURN_HALT:.1f}x",
        "events": events,
        "rings": rings,
        "evidence": evidence,
        "rollback": rollback,
        "versions": versions,
    }
