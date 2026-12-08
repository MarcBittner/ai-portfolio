"""Root-cause ranking over what had been ingested by a given time. Code decides.

A change is a candidate cause when a log template that is new since the baseline
first appears within five minutes after it, near it in the service graph, and shares
a word with the change description (service names and generic words ignored).
Score = shared words x log2(1 + count) per linked template. The agent abstains
when the top score is low or not clearly ahead of the runner-up."""

from __future__ import annotations

import math
import re
from collections import defaultdict

from replay.scenarios import BASE_END, EDGES, NEIGHBOURS, SERVICES, norm

MIN_COUNT = 4
MIN_SCORE = 5.0
MARGIN = 1.5
LINK_WINDOW = 300
STOP = (set(SERVICES) - {"cache"}) | {
    "deploy", "config", "flag", "terraform", "apply", "from", "for", "with", "after", "above",
    "info", "debug", "site", "pages", "only", "rollout", "failed", "call", "status", "limit",
    "the", "and", "pod", "one", "replicas", "autoscaler", "request", "returned", "connection",
}
ALL_KINDS = ("logs", "traces", "deploy", "iac", "flag", "config")


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower())
            if len(w) >= 3 and w not in STOP and not w.startswith("v")}


def _novel_templates(logs: list[dict]) -> dict:
    base, rest = defaultdict(int), defaultdict(list)
    for e in logs:
        key = (e["svc"], norm(e["msg"]))
        if e["t"] < BASE_END:
            base[key] += 1
        elif e["level"] in ("WARN", "ERROR"):
            rest[key].append(e)
    out = {}
    for key, rows in rest.items():
        if base.get(key, 0) == 0 and len(rows) >= MIN_COUNT:
            out[key] = {"svc": key[0], "template": key[1], "count": len(rows),
                        "first_seen": rows[0]["t"], "first": rows[0], "ids": [r["id"] for r in rows[:3]]}
    return out


def _edge_stats(spans: list[dict], t_end: int, alert: int) -> list[dict]:
    out = []
    for edge in EDGES:
        base = [s["dur"] for s in spans if (s["src"], s["dst"]) == edge and s["t"] < BASE_END]
        recent = [s for s in spans if (s["src"], s["dst"]) == edge and alert - 120 <= s["t"] <= t_end]
        if not base or not recent:
            continue
        b = sum(base) / len(base)
        r = sum(s["dur"] for s in recent) / len(recent)
        worst = max(recent, key=lambda s: (s["status"] == "error", s["dur"]))
        out.append({"edge": f"{edge[0]}->{edge[1]}", "src": edge[0], "dst": edge[1],
                    "baseline_ms": round(b, 1), "recent_ms": round(r, 1),
                    "ratio": round(r / b, 1), "worst": worst["id"]})
    return sorted(out, key=lambda x: -x["ratio"])


def analyze(inc: dict, minutes_after_alert: int, kinds=ALL_KINDS) -> dict:
    kinds = set(kinds)
    t_end = inc["alert"] + minutes_after_alert * 60
    logs = [e for e in inc["logs"] if e["t"] <= t_end] if "logs" in kinds else []
    spans = [s for s in inc["spans"] if s["t"] <= t_end] if "traces" in kinds else []
    changes = [c for c in inc["changes"] if c["t"] <= t_end and c["kind"] in kinds]
    novel = _novel_templates(logs)
    edges = [e for e in _edge_stats(spans, t_end, inc["alert"]) if e["ratio"] >= 3.0]

    hyps = []
    for c in changes:
        near = NEIGHBOURS.get(c["svc"], set()) | {c["svc"]}
        cw = words(c["desc"])
        linked = []
        for n in novel.values():
            dt = n["first_seen"] - c["t"]
            shared = cw & words(n["first"]["msg"])
            if 0 <= dt <= LINK_WINDOW and n["svc"] in near and shared:
                linked.append((n, shared))
        if not linked:
            continue
        score = sum(len(sh) * math.log2(1 + n["count"]) for n, sh in linked)
        first = min(n["first_seen"] for n, _ in linked)
        support = [n for n in novel.values()
                   if n not in [x for x, _ in linked] and n["svc"] in near
                   and abs(n["first_seen"] - first) <= 120]
        tmpls = sorted([n for n, _ in linked] + support, key=lambda n: n["first_seen"])[:4]
        span_ids = []
        for e in edges:
            if e["src"] in near or e["dst"] in near:
                span_ids.append(e["worst"])
                break
        evidence = [c["id"]] + [n["ids"][0] for n in tmpls] + span_ids
        hyps.append({"change": c["id"], "kind": c["kind"], "svc": c["svc"], "desc": c["desc"],
                     "score": round(score, 2), "linked": [n["template"] for n, _ in linked],
                     "words": sorted({w for _, sh in linked for w in sh}), "evidence": evidence})
    hyps.sort(key=lambda h: -h["score"])

    top = hyps[0] if hyps else None
    second = hyps[1]["score"] if len(hyps) > 1 else 0.0
    if top and top["score"] >= MIN_SCORE and top["score"] >= MARGIN * second:
        verdict, reason = "cause", None
    elif top:
        verdict = "abstain"
        reason = (f"Best candidate scores {top['score']}, under the {MIN_SCORE} minimum."
                  if top["score"] < MIN_SCORE else
                  f"Two changes score close together ({top['score']} and {second}).")
    else:
        verdict = "abstain"
        reason = _no_cause_reason(kinds, novel, edges)
    return {"minutes": minutes_after_alert, "t_end": t_end, "verdict": verdict, "reason": reason,
            "top": top if verdict == "cause" else None, "hypotheses": hyps[:3],
            "new_templates": sorted(
                ({k: v for k, v in n.items() if k not in ("first", "ids")}
                 for n in novel.values()), key=lambda n: n["first_seen"])[:6],
            "slow_edges": edges[:3], "kinds": sorted(kinds)}


def _no_cause_reason(kinds, novel, edges) -> str:
    if "logs" not in kinds:
        return "No log source is connected, so there is nothing to link a change to."
    if not novel:
        return ("No new error pattern appeared since the baseline; the alert looks "
                "transient. Keep watching.")
    absent = [k for k in ("deploy", "iac", "flag") if k not in kinds]
    tail = (f" Change feeds not connected: {', '.join(absent)}." if absent
            else " A change source may be missing.")
    return "New error patterns appeared but no change in the connected feeds explains them." + tail
