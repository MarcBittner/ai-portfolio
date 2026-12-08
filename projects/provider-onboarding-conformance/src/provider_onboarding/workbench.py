"""One visitor's sandbox: fleet, onboarding, lifecycle automation, routing and decision log."""

from __future__ import annotations

import copy
import json
import os

from . import router
from .checks import TOOL, Result, benchmark, run_suite
from .sim import GOLDEN, SimProvider, Spec, parse_spec, request_tokens
from .targets import FIXES, Adapter, HttpTarget, SimTarget, identity

CHAT_MODEL = "acme/chat-70b"
FRONTIER = "acme/frontier-x"
REAL_MODEL = "commons/free"
BAD_STREAK = 2
QUALITY_DROP = 0.15
LATENCY_FACTOR = 2.5
QUALITY_FLOOR = 0.5

SEED = [
    {"name": "nimbus", "models": [CHAT_MODEL], "ctx_declared": 131072, "price_in": 0.5,
     "price_out": 1.5, "latency_ms": 420, "quality": 0.9, "zdr": True,
     "declared": {"streaming": True, "tools": True, "caching": True}},
    {"name": "quanta", "models": [CHAT_MODEL], "ctx_declared": 32768, "price_in": 0.08,
     "price_out": 0.2, "latency_ms": 180, "quality": 0.74,
     "declared": {"streaming": True, "tools": True}, "quirks": ["tool_args_object", "no_done"]},
    {"name": "pylon", "models": [CHAT_MODEL], "ctx_declared": 65536, "price_in": 0.2,
     "price_out": 0.6, "latency_ms": 300, "quality": 0.85, "declared": {"streaming": True},
     "quirks": ["error_flat"]},
    {"name": "helix", "models": [CHAT_MODEL], "ctx_declared": 200000, "price_in": 3.0,
     "price_out": 15.0, "latency_ms": 900, "quality": 0.98, "zdr": True,
     "declared": {"streaming": True, "tools": True, "reasoning": True, "caching": True},
     "quirks": ["reasoning_field", "finish_end_turn", "usage_missing_total", "cache_field"]},
]

CANDIDATE_SPEC = {
    "name": "stratus", "models": [FRONTIER, CHAT_MODEL], "embargo": [FRONTIER],
    "ctx_declared": 131072, "ctx_actual": 16384, "price_in": 0.35, "price_out": 1.1,
    "latency_ms": 260, "quality": 0.91, "zdr": True,
    "declared": {"streaming": True, "tools": True, "reasoning": True, "caching": True},
    "quirks": ["tool_args_object", "no_done", "reasoning_field", "cache_field",
               "usage_missing_total", "finish_end_turn", "ctx_overstated", "error_flat"],
}

CAP_GROUPS = {"streaming": "streaming", "tools": "tools", "reasoning": "reasoning", "caching": "caching"}


class Endpoint:
    def __init__(self, spec: Spec, target, fixes: frozenset[str], real: bool = False):
        self.spec, self.target, self.fixes, self.real = spec, target, fixes, real
        self.state = "live"
        self.quality = spec.quality
        self.baseline = spec.quality
        self.latency_ms = spec.latency_ms
        self.caps: dict[str, bool] = {}
        self.bad = self.good = 0
        self.benchmarked = not real

    @property
    def adapter(self) -> Adapter:
        return Adapter(self.target, self.fixes)

    def snapshot(self) -> dict:
        s = self.spec
        return {"name": s.name, "state": self.state, "models": s.models, "embargo": s.embargo,
                "ctx": s.ctx_declared, "price_in": s.price_in, "price_out": s.price_out,
                "latency_ms": self.latency_ms, "quality": self.quality, "zdr": s.zdr,
                "caps": dict(self.caps), "real": self.real}


def _caps(results: list[dict]) -> dict[str, str]:
    out = {}
    for flag, group in CAP_GROUPS.items():
        rs = [r for r in results if r["group"] == group]
        finals = {r["final"] for r in rs}
        if not rs or finals == {"n/a"}:
            out[flag] = "not declared"
        elif "fail" in finals:
            out[flag] = "broken"
        elif "inconclusive" in finals:
            out[flag] = "unverified"
        else:
            out[flag] = "via adapter" if "fixed" in finals else "native"
    return out


def build_report(spec: Spec, target, visitor: str = "") -> dict:
    raw = run_suite(identity(target), spec, visitor)
    fixes = {r.fix for r in raw if r.status == "fail" and r.fix and r.fix != "ctx_overstated"}
    corrected = copy.copy(spec)
    ctx_note = None
    for r in raw:
        if r.id == "context.limit" and r.status == "fail":
            corrected.ctx_declared = int(r.evidence.rsplit("enforced ", 1)[1])
            ctx_note = f"declared window corrected {spec.ctx_declared} -> {corrected.ctx_declared}"
    adapter = Adapter(target, frozenset(fixes))
    after = {r.id: r for r in run_suite(adapter, corrected, visitor)}
    checks = []
    for r in raw:
        a: Result = after.get(r.id, r)
        final = "fixed" if r.status == "fail" and a.status == "pass" else a.status
        checks.append({**r.dict(), "adapted": a.status, "final": final,
                       "fix_desc": FIXES.get(r.fix or "") if final == "fixed" else None,
                       "evidence_after": a.evidence if final != "pass" else None})
    caps = _caps(checks)
    blockers = [c["id"] for c in checks if c["final"] == "fail"]
    unverified = [c["id"] for c in checks if c["final"] == "inconclusive"]
    score, misses = (None, [])
    if not target.live and not blockers:
        score, misses = benchmark(adapter, spec.models[0])
    items = [
        {"item": "Wire format conformant (after adapter)", "ok": not blockers and not unverified,
         "detail": f"blockers: {blockers}" if blockers else
         (f"unverified: {unverified}" if unverified else "all required checks green")},
        {"item": "Declared capabilities verified",
         "ok": all(v in ("native", "via adapter", "not declared") for v in caps.values()),
         "detail": ", ".join(f"{k}: {v}" for k, v in caps.items())},
        {"item": "Context window matches enforcement", "ok": True,
         "detail": ctx_note or f"{corrected.ctx_declared} tokens enforced"},
        {"item": f"Benchmark baseline >= {QUALITY_FLOOR}",
         "ok": score is None and target.live or (score is not None and score >= QUALITY_FLOOR),
         "detail": "not run on live targets (quota)" if target.live else
         (f"score {score} on {len(GOLDEN)} golden prompts"
          if score is not None else "skipped: blockers present")},
        {"item": "Pricing and ZDR declared", "ok": True,
         "detail": f"${spec.price_in}/${spec.price_out} per Mtok; zdr={spec.zdr}"},
        {"item": "Embargo set for launch models", "ok": True,
         "detail": f"embargoed: {spec.embargo}" if spec.embargo else "none"},
    ]
    return {"spec": spec.public(), "corrected": corrected.public(), "checks": checks, "caps": caps,
            "fixes": sorted(fixes) + (["ctx_overstated"] if ctx_note else []),
            "checklist": items, "ready": all(i["ok"] for i in items), "blockers": blockers,
            "baseline": score, "live": bool(target.live)}


class Workbench:
    def __init__(self, gateway_url: str = ""):
        self.tick_n = 0
        self.eps: dict[str, Endpoint] = {}
        self.log: list[dict] = []
        self.events: list[dict] = []
        self.candidate: dict | None = None
        self.gateway_url = gateway_url
        for raw in SEED:
            spec = parse_spec({**raw, "ctx_actual": raw["ctx_declared"]})
            self._add(spec, SimProvider(spec))
        if gateway_url:
            spec = parse_spec({
                "name": "commons", "models": [REAL_MODEL], "ctx_declared": 4096, "price_in": 0,
                "price_out": 0, "latency_ms": 9000, "quality": 0.55,
                "declared": {"streaming": True}})
            ep = Endpoint(spec, HttpTarget("commons", gateway_url),
                          frozenset({"id_synth", "no_usage", "finish_end_turn", "error_flat",
                                     "stream_emulation", "no_done"}), real=True)
            ep.caps = {"streaming": True, "tools": False, "reasoning": False, "caching": False}
            self.eps["commons"] = ep

    def _add(self, spec: Spec, provider: SimProvider) -> Endpoint:
        target = SimTarget(provider)
        rep = build_report(spec, target)
        ep = Endpoint(rep_spec(rep, spec), target, frozenset(
            f for f in rep["fixes"] if f != "ctx_overstated"))
        ep.baseline = ep.quality = rep["baseline"] if rep["baseline"] is not None else spec.quality
        ep.latency_ms = target.latency("seed")
        ep.caps = {k: v in ("native", "via adapter") for k, v in rep["caps"].items()}
        self.eps[spec.name] = ep
        return ep

    def onboard(self, raw_spec: str) -> dict:
        spec = parse_spec(raw_spec)
        provider = SimProvider(spec)
        report = build_report(spec, SimTarget(provider))
        self.candidate = {"spec": spec, "provider": provider, "report": report}
        return report

    def go_live(self) -> dict:
        c = self.candidate
        if not c:
            raise LookupError("no candidate onboarded")
        if not c["report"]["ready"]:
            raise PermissionError(c["report"]["blockers"] or "launch checklist not green")
        spec: Spec = c["spec"]
        if spec.name in self.eps:
            raise ValueError(f"{spec.name} is already in the fleet")
        ep = self._add(spec, c["provider"])
        self.events.append({"tick": self.tick_n, "endpoint": spec.name, "kind": "launched",
                            "reason": f"onboarded with {len(ep.fixes)} adapter fixes; "
                                      f"embargo on {spec.embargo or 'nothing'}", "test": None})
        self.candidate = None
        return ep.snapshot()

    def live_gateway_report(self, visitor: str) -> dict:
        ep = self.eps.get("commons")
        if not ep:
            raise LookupError("no gateway configured")
        spec = parse_spec({"name": "commons", "models": [REAL_MODEL], "ctx_declared": 4096,
                           "price_in": 0, "price_out": 0, "latency_ms": 9000, "quality": 0.5,
                           "declared": {"streaming": True, "tools": True}})
        return build_report(spec, ep.target, visitor)

    def fault(self, name: str, mode: str) -> dict:
        ep = self.eps.get(name)
        if not ep or ep.real:
            raise LookupError(f"no simulated endpoint {name!r}")
        if mode not in ("none", "outage", "degraded"):
            raise ValueError("mode must be none, outage or degraded")
        ep.target.provider.fault = mode
        return {"name": name, "fault": mode}

    def tick(self) -> list[dict]:
        self.tick_n += 1
        made = []
        for ep in self.eps.values():
            if ep.real:
                continue
            ad = ep.adapter
            m = ep.spec.models[0]
            status, _, _ = ad.chat({"model": m, "messages": [{"role": "user", "content": "ping"}],
                                    "max_tokens": 4})
            lat = ep.target.latency(f"tick{self.tick_n}")
            score, misses = benchmark(ad, m) if status == 200 else (0.0, [])
            reasons = []
            if status != 200:
                reasons.append(f"health probe HTTP {status}")
            if status == 200 and score < ep.baseline - QUALITY_DROP:
                reasons.append(f"benchmark {score} vs baseline {ep.baseline}")
            if status == 200 and lat > ep.spec.latency_ms * LATENCY_FACTOR:
                reasons.append(f"latency {lat} ms vs declared {ep.spec.latency_ms}")
            ep.quality, ep.latency_ms = score if status == 200 else ep.quality, lat
            if reasons:
                ep.bad, ep.good = ep.bad + 1, 0
            else:
                ep.good, ep.bad = ep.good + 1, 0
            ev = None
            if ep.state == "live" and ep.bad >= BAD_STREAK:
                ep.state = "hidden"
                ev = ("hidden", "; ".join(reasons), _regression(ep, self.tick_n, status, misses))
            elif ep.state == "hidden" and ep.good == 1:
                ep.state = "restoring"
            elif ep.state in ("hidden", "restoring") and ep.good >= BAD_STREAK:
                ep.state = "live"
                ev = ("restored", f"{ep.good} consecutive clean probes, benchmark {score}", None)
            elif ep.state == "restoring" and ep.bad:
                ep.state = "hidden"
            if ev:
                e = {"tick": self.tick_n, "endpoint": ep.spec.name, "kind": ev[0],
                     "reason": ev[1], "test": ev[2]}
                self.events.append(e)
                made.append(e)
        return made

    def snapshot(self) -> list[dict]:
        return [e.snapshot() for e in self.eps.values()]

    def request(self, p: dict, visitor: str) -> dict:
        prompt = str(p["prompt"])[:2000]
        tools = bool(p.get("tools"))
        msgs = [{"role": "user", "content": prompt}]
        req = {"model": p["model"], "messages": msgs, "max_tokens": 120,
               **({"tools": [TOOL]} if tools else {})}
        inputs = {"model": p["model"], "in_tok": request_tokens(req), "tools": tools,
                  "zdr": bool(p.get("zdr")), "sort": p.get("sort", "balanced"),
                  "role": router.key_role(str(p.get("api_key", ""))),
                  "secret": bool(router.SECRET.search(prompt))}
        if inputs["sort"] not in router.SORTS:
            raise ValueError(f"sort must be one of {router.SORTS}")
        snap = self.snapshot()
        ranked = router.rank(inputs, snap)
        eligible = [c for c in ranked["candidates"] if not c["excluded"]]
        entry = {"id": len(self.log) + 1, "tick": self.tick_n, "prompt": prompt[:80],
                 "inputs": inputs, "snapshot": snap, "policy": ranked["policy"],
                 "candidates": ranked["candidates"],
                 "ranked_first": eligible[0]["name"] if eligible else None,
                 "attempts": [], "served_by": None, "cost": 0.0, "baseline_cost": 0.0,
                 "usage": None, "label": None, "latency_ms": None, "text": None, "tool_calls": None}
        if ranked["policy"]["allowed"]:
            for c in eligible[:3]:
                ep = self.eps[c["name"]]
                status, body, raw = ep.adapter.chat(req, visitor)
                ms = ep.target.latency(f"req{entry['id']}")
                a = {"endpoint": ep.spec.name, "status": status, "ms": ms}
                if status != 200 or not body or not body.get("choices"):
                    msg = ((body or {}).get("error") or {}).get("message") or raw or "no response"
                    entry["attempts"].append({**a, "error": str(msg)[:120]})
                    continue
                entry["attempts"].append(a)
                msg = body["choices"][0]["message"]
                u = body.get("usage") or {}
                pt, ct = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
                entry.update(
                    served_by=ep.spec.name, usage=u, latency_ms=ms,
                    cost=round((pt * ep.spec.price_in + ct * ep.spec.price_out) / 1e6, 8),
                    text=msg.get("content"), tool_calls=msg.get("tool_calls"),
                    label=(f"{body.get('x_tier')}: {body.get('x_label') or body.get('model')}"
                           if ep.real else "simulated provider (deterministic)"))
                top = max(eligible, key=lambda c: (c["price_out"], c["name"]))
                tp = self.eps[top["name"]].spec
                entry["baseline_cost"] = round((pt * tp.price_in + ct * tp.price_out) / 1e6, 8)
                entry["baseline_endpoint"] = top["name"]
                break
        self.log.append(entry)
        return public_entry(entry)

    def replay(self, decision_id: int) -> dict:
        e = next((x for x in self.log if x["id"] == decision_id), None)
        if not e:
            raise LookupError("no such decision")
        again = router.rank(e["inputs"], e["snapshot"])
        first = next((c["name"] for c in again["candidates"] if not c["excluded"]), None)
        return {"decision_id": decision_id, "recorded_first": e["ranked_first"],
                "replayed_first": first, "match": first == e["ranked_first"],
                "policy_match": again["policy"] == e["policy"],
                "served_by": e["served_by"],
                "note": "served by a fallback after a failed attempt"
                if e["served_by"] and e["served_by"] != e["ranked_first"] else "served by the top-ranked endpoint"}

    def analytics(self) -> dict:
        served = [e for e in self.log if e["served_by"]]
        by: dict[str, dict] = {}
        for e in served:
            d = by.setdefault(e["served_by"], {"requests": 0, "cost": 0.0})
            d["requests"] += 1
            d["cost"] = round(d["cost"] + e["cost"], 8)
        cost = round(sum(e["cost"] for e in served), 8)
        base = round(sum(e["baseline_cost"] for e in served), 8)
        return {
            "requests": len(self.log), "served": len(served),
            "blocked": sum(1 for e in self.log if not e["policy"]["allowed"]),
            "fallbacks": sum(1 for e in served if len(e["attempts"]) > 1),
            "cost": cost, "baseline_cost": base, "savings": round(base - cost, 8),
            "savings_pct": round(100 * (base - cost) / base, 1) if base else 0.0,
            "by_endpoint": by,
            "benchmark": [{"name": e.spec.name, "state": e.state, "quality": e.quality,
                           "baseline": e.baseline, "latency_ms": e.latency_ms,
                           "price_in": e.spec.price_in, "price_out": e.spec.price_out,
                           "cost_1k": round((1000 * e.spec.price_in + 500 * e.spec.price_out) / 1e6, 6),
                           "benchmarked": e.benchmarked, "real": e.real}
                          for e in self.eps.values()],
        }


def rep_spec(rep: dict, spec: Spec) -> Spec:
    c = rep["corrected"]
    out = copy.copy(spec)
    out.ctx_declared = c["ctx_declared"]
    return out


def _regression(ep: Endpoint, tick: int, status: int, misses: list[dict]) -> str:
    n = ep.spec.name
    if status != 200:
        return (f"def test_{n}_answers_health_probe():\n"
                f"    # from incident at tick {tick}: probe returned HTTP {status}\n"
                f"    assert chat(\"{n}\", 'ping').status == 200")
    m = misses[0] if misses else {"prompt": "?", "expect": "?", "got": "?"}
    return (f"def test_{n}_keeps_benchmark_quality():\n"
            f"    # from incident at tick {tick}: silent degradation, HTTP 200 but wrong answers\n"
            f"    assert answer(\"{n}\", {json.dumps(m['prompt'])}) == {json.dumps(m['expect'])}"
            f"  # observed {json.dumps(m['got'])}")


def public_entry(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "snapshot"}


def make(gateway_url: str | None = None) -> Workbench:
    return Workbench(os.environ.get("LLM_GATEWAY_URL", "") if gateway_url is None else gateway_url)
