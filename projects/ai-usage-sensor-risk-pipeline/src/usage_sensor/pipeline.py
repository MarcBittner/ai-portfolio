"""Event-driven pipeline: raw -> normalized -> classified -> scored -> decided.

Stages talk through a tiny in-process bus (topic -> handlers), so each stage can be moved
behind a real queue without changing its code. State is partitioned by tenant."""

from __future__ import annotations

import math
import time
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from .data import APPS, TENANTS
from .detect import Classification, classify, findings, redact

WEIGHTS = {"unsanctioned": 30, "unlisted": 35, "secret": 60, "pii": 35, "moved": 10}
MAX_DECISIONS = 500
COACH_TEXT = {
    "secret": "This looks like a credential. Remove it and use a secrets manager reference.",
    "pii": "This includes personal data. Use the approved assistant or strip the identifiers.",
    "app": "This AI tool is not approved for your team. The approved option is listed in your policy.",
}


class Bus:
    def __init__(self) -> None:
        self.handlers: dict[str, list[Callable[[dict], None]]] = defaultdict(list)

    def on(self, topic: str, fn: Callable[[dict], None]) -> None:
        self.handlers[topic].append(fn)

    def emit(self, topic: str, msg: dict) -> None:
        for fn in self.handlers[topic]:
            fn(msg)


class TenantStore:
    def __init__(self) -> None:
        self.inventory: dict[str, dict[str, Any]] = {}
        self.decisions: list[dict] = []
        self.events = 0


class Pipeline:
    def __init__(self) -> None:
        self.stores = {t: TenantStore() for t in TENANTS}
        self.bus = Bus()
        self.bus.on("raw", self._normalize)
        self.bus.on("normalized", self._classify)
        self.bus.on("classified", self._score)
        self.bus.on("scored", self._decide)
        self.bus.on("decided", self._record)

    def reset(self) -> None:
        self.stores = {t: TenantStore() for t in TENANTS}

    def _stage(self, msg: dict, name: str, t0: float, **info: Any) -> None:
        msg["trace"].append({"stage": name, "us": round((time.perf_counter() - t0) * 1e6),
                             **info})

    def _normalize(self, msg: dict) -> None:
        t0 = time.perf_counter()
        ev = msg["event"]
        found = findings(ev["text"])
        msg["findings"] = found
        msg["excerpt"] = redact(ev["text"], found)[:160]
        self._stage(msg, "normalize", t0,
                    note=f"{len(found)} sensitive finding(s); payload redacted before storage")
        self.bus.emit("normalized", msg)

    def _classify(self, msg: dict) -> None:
        t0 = time.perf_counter()
        c: Classification = classify(msg["event"], msg["use_llm"], msg["visitor"])
        msg["cls"] = c
        msg["model_us"] = round((time.perf_counter() - t0) * 1e6) if c.source in (
            "model", "abstain") and msg["use_llm"] else 0
        label = "needs review" if c.ai is None else (
            "not AI" if not c.ai else (APPS[c.app]["name"] if c.app else "unlisted AI app"))
        self._stage(msg, "classify", t0, note=f"{label} via {c.source}")
        self.bus.emit("classified", msg)

    def _score(self, msg: dict) -> None:
        t0 = time.perf_counter()
        ev, c = msg["event"], msg["cls"]
        policy = TENANTS[ev["tenant"]]
        score, parts = 0, []
        if c.ai:
            if c.app is None:
                score += WEIGHTS["unlisted"]
                parts.append(f"unlisted AI app +{WEIGHTS['unlisted']}")
            elif c.app not in policy["sanctioned"]:
                score += WEIGHTS["unsanctioned"]
                parts.append(f"not sanctioned for this tenant +{WEIGHTS['unsanctioned']}")
            classes = {f["class"] for f in msg["findings"]}
            for cls in ("secret", "pii"):
                if cls in classes:
                    score += WEIGHTS[cls]
                    parts.append(f"{cls} in payload +{WEIGHTS[cls]}")
            if classes and ev["action"] in ("paste", "upload"):
                score += WEIGHTS["moved"]
                parts.append(f"data moved by {ev['action']} +{WEIGHTS['moved']}")
        msg["score"], msg["parts"] = min(100, score), parts
        self._stage(msg, "score", t0, note=f"risk {msg['score']}/100")
        self.bus.emit("scored", msg)

    def _decide(self, msg: dict) -> None:
        t0 = time.perf_counter()
        policy = TENANTS[msg["event"]["tenant"]]
        c, s = msg["cls"], msg["score"]
        if c.ai is None:
            action = "review"
        elif s >= policy["block_at"]:
            action = "block"
        elif s >= policy["coach_at"]:
            action = "coach"
        else:
            action = "allow"
        classes = {f["class"] for f in msg["findings"]}
        reason = "secret" if "secret" in classes else "pii" if "pii" in classes else "app"
        msg["action"] = action
        msg["coach"] = COACH_TEXT[reason] if action in ("coach", "block") else ""
        msg["reason"] = reason
        self._stage(msg, "decide", t0,
                    note=f"{action} (coach at {policy['coach_at']}, block at {policy['block_at']})")
        self.bus.emit("decided", msg)

    def _record(self, msg: dict) -> None:
        ev, c = msg["event"], msg["cls"]
        st = self.stores[ev["tenant"]]
        st.events += 1
        if c.ai:
            key = c.app or "unlisted:" + (ev["host"] or "?")
            row = st.inventory.setdefault(key, {
                "app": key, "name": APPS[c.app]["name"] if c.app else ev["host"],
                "category": c.category, "users": set(), "events": 0, "max_risk": 0,
                "classes": set(), "source": c.source,
                "sanctioned": bool(c.app and c.app in TENANTS[ev["tenant"]]["sanctioned"])})
            row["users"].add(ev["user"])
            row["events"] += 1
            row["max_risk"] = max(row["max_risk"], msg["score"])
            row["classes"].update(f["class"] for f in msg["findings"])
        st.decisions.append(self._public(msg))
        del st.decisions[:-MAX_DECISIONS]
        msg["done"] = True

    @staticmethod
    def _public(msg: dict) -> dict:
        ev, c = msg["event"], msg["cls"]
        return {"id": ev["id"], "tenant": ev["tenant"], "user": ev["user"],
                "surface": ev["surface"], "action_seen": ev["action"], "host": ev["host"],
                "excerpt": msg["excerpt"], "ai": c.ai, "app": c.app, "category": c.category,
                "source": c.source, "evidence": c.evidence, "model_label": c.model_label,
                "findings": sorted({f["kind"] for f in msg["findings"]}),
                "score": msg["score"], "score_parts": msg["parts"],
                "model_ms": round(msg["model_us"] / 1000, 1), "decision": msg["action"], "coach": msg["coach"], "reason": msg["reason"],
                "trace": msg["trace"]}

    def ingest(self, event: dict, use_llm: bool = False, visitor: str = "") -> dict:
        if event["tenant"] not in self.stores:
            raise KeyError(event["tenant"])
        t0 = time.perf_counter()
        msg = {"event": event, "use_llm": use_llm, "visitor": visitor, "trace": []}
        self.bus.emit("raw", msg)
        out = self.stores[event["tenant"]].decisions[-1]
        model_ms = out["model_ms"]
        out["pipeline_ms"] = round((time.perf_counter() - t0) * 1000 - model_ms, 3)
        return out

    def inventory(self, tenant: str) -> list[dict]:
        rows = []
        for r in self.stores[tenant].inventory.values():
            rows.append({**r, "users": len(r["users"]), "classes": sorted(r["classes"])})
        return sorted(rows, key=lambda r: (-r["max_risk"], r["app"]))

    def risk_picture(self, tenant: str) -> dict:
        inv = self.inventory(tenant)
        st = self.stores[tenant]
        counts: dict[str, int] = defaultdict(int)
        for d in st.decisions:
            counts[d["decision"]] += 1
        return {"tenant": tenant, "events": st.events, "apps": len(inv),
                "unsanctioned": sum(not r["sanctioned"] for r in inv),
                "decisions": dict(counts), "inventory": inv}


def bench(samples: list[dict], n: int) -> dict:
    p = Pipeline()
    t0 = time.perf_counter()
    lat = []
    for i in range(n):
        ev = {**samples[i % len(samples)], "id": f"b{i}"}
        t1 = time.perf_counter()
        p.ingest(ev)
        lat.append(time.perf_counter() - t1)
    total = time.perf_counter() - t0
    lat.sort()
    p95 = lat[max(0, math.ceil(0.95 * len(lat)) - 1)]
    return {"events": n, "seconds": round(total, 3), "events_per_second": round(n / total),
            "p95_ms": round(p95 * 1000, 3)}
