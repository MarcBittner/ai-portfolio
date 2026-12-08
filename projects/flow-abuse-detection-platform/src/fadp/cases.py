"""Queue, case detail, evidence resolution, model-worded briefs and the appeal rubric."""
from __future__ import annotations

import re
from typing import Any

from . import llm
from .detect import FLAG_AT, detect_all, view
from .generate import WINDOW, Flow, summary
from .policy import POLICY, no_action, recommend

LIMIT_LABEL = "offline rules (the shared model is busy or a visitor limit is reached; try again shortly)"
TITLES = {k: v["title"] for k, v in POLICY["classes"].items()}


def numbers(text: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*\.?\d*", text)}


def _row(ip: str, det: dict, est: dict) -> dict[str, Any]:
    p = est["hosts"][ip]
    return {"host": ip, "tenant": p["tenant"], "kind": p["kind"], "cls": det["cls"], "title": TITLES[det["cls"]], "score": det["score"],
            "raw": det["raw"], "suppressed_by": det["suppressed_by"], "features": det["features"]}


def queue(seed: int = 0, n: int = 100, enrichment: bool = True, flag_at: float = FLAG_AT) -> dict[str, Any]:
    est = view(seed, n).est
    flagged, suppressed = [], []
    for ip, ds in detect_all(seed, n, enrichment).items():
        top = ds[0]
        if top["score"] >= flag_at:
            flagged.append(_row(ip, top, est))
        else:
            for d in ds:
                if d["suppressed_by"] and d["raw"] >= flag_at:
                    suppressed.append(_row(ip, d, est))
    flagged.sort(key=lambda r: -r["score"])
    return {"estate": summary(est), "enrichment": enrichment, "flag_at": flag_at, "cases": flagged, "suppressed": suppressed}


def _det(ip: str, seed: int, n: int, enrichment: bool = True, cls: str | None = None) -> dict | None:
    ds = detect_all(seed, n, enrichment).get(ip, [])
    return next((d for d in ds if cls is None or d["cls"] == cls), None)


def series(ip: str, seed: int, n: int) -> dict[str, list[float]]:
    v = view(seed, n)
    out = {"in_mbps": [0.0] * (WINDOW // 60), "out_mbps": [0.0] * (WINDOW // 60)}
    for key, idx in (("in_mbps", v.inn[ip]), ("out_mbps", v.out[ip])):
        for i in idx:
            f = v.fl(i)
            out[key][min(f.ts // 60, 59)] += f.bytes * n * 8 / 60 / 1e6
    return {k: [round(x, 1) for x in vals] for k, vals in out.items()}


def case(ip: str, seed: int = 0, n: int = 100, enrichment: bool = True) -> dict[str, Any] | None:
    v = view(seed, n)
    if ip not in v.est["hosts"]:
        return None
    ds = detect_all(seed, n, enrichment).get(ip, [])
    if not ds:
        return {"host": ip, "profile": v.est["hosts"][ip], "detections": [], "recommendation": no_action({}), "series": series(ip, seed, n)}
    top = ds[0]
    rec = recommend(ip, top, seed, n) if top["score"] >= FLAG_AT else no_action(top)
    ev = [{"id": f"f:{i}", **flow_dict(v.fl(i))} for i in top["evidence"]]
    intel = []
    if top["cls"] == "c2":
        dst = top["features"]["destination"].split(":")[0]
        if top["features"]["threat_feed_hit"]:
            intel.append({"id": f"i:c2:{dst}", "text": f"{dst} is on the C2 threat feed"})
    c = v.est["intel"]["complaints"].get(ip, 0)
    if c:
        intel.append({"id": f"i:fbl:{ip}", "text": f"{c} abuse complaints in the last 30 days"})
    row = _row(ip, top, v.est)
    row["evidence"] = ev
    return {**row, "profile": {k: v.est["hosts"][ip][k] for k in ("age_days", "verified_sender", "authorized_scanner", "registered_vpn", "critical_shared")},
            "detections": [{k: d[k] for k in ("cls", "score", "raw", "suppressed_by", "features")} for d in ds], "intel": intel,
            "recommendation": rec, "series": series(ip, seed, n), "sampling": f"1:{n}"}


def flow_dict(f: Flow) -> dict[str, Any]:
    return {"ts": f.ts, "src": f.src, "dst": f.dst, "sport": f.sport, "dport": f.dport, "proto": f.proto, "sampled_packets": f.pkts,
            "bytes_sampled": f.bytes, "tcp_flags": f.flags, "egress": f.egress}


def resolve(eid: str, seed: int, n: int) -> dict[str, Any]:
    v = view(seed, n)
    kind, _, rest = eid.partition(":")
    if kind == "f":
        f = v.fl(int(rest))
        return {"id": eid, **flow_dict(f), "estimated_packets": f.pkts * n}
    if kind == "i":
        sub, _, val = rest.partition(":")
        if sub == "c2" and val in v.est["intel"]["c2_feed"]:
            return {"id": eid, "text": f"{val} is on the synthetic C2 threat feed"}
        if sub == "fbl" and val in v.est["hosts"]:
            return {"id": eid, "text": f"{v.est['intel']['complaints'].get(val, 0)} complaints from the feedback-loop feed"}
    raise KeyError(eid)


def facts(c: dict[str, Any]) -> str:
    f = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in c["features"].items() if v is not None)
    return (f"Host {c['host']} (tenant {c['tenant']}), class {c['title']}, score {c['score']}. Measured: {f}. "
            f"Route to {c['recommendation']['route_to']}.")


def brief(c: dict[str, Any], visitor: str, use_llm: bool) -> dict[str, str]:
    base = facts(c)
    if not (use_llm and llm.enabled()):
        return {"text": base, "source": llm.source_label(None, asked=False)}
    try:
        reply = llm.chat("You write a two-sentence abuse case brief for a Trust & Safety analyst. Use only the facts given; name the host "
                         "IP; do not add numbers.", base, visitor, 80)
    except llm.LimitReached:
        return {"text": base, "source": LIMIT_LABEL}
    if reply and c["host"] in reply.text and numbers(reply.text) <= numbers(base):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, rejected=reply is not None)}


def appeal(ip: str, seed: int, n: int, visitor: str, use_llm: bool) -> dict[str, Any]:
    v = view(seed, n)
    raw = detect_all(seed, n, False).get(ip)
    if not raw or raw[0]["score"] < FLAG_AT:
        return {"decision": "nothing_to_appeal", "reasons": ["No detection at or above the flag threshold exists for this host."]}
    top = raw[0]
    enriched = _det(ip, seed, n, True, top["cls"])
    p = v.est["hosts"][ip]
    missing = []
    if top["cls"] == "spam":
        if not p["verified_sender"]:
            missing.append("a verified sender domain (SPF, DKIM, DMARC aligned)")
        if v.est["intel"]["complaints"].get(ip, 0):
            missing.append(f"a complaint rate near zero (now {v.est['intel']['complaints'][ip]} in 30 days)")
        if p["age_days"] <= 180:
            missing.append(f"an account older than 180 days (now {p['age_days']})")
    elif top["cls"] == "scan" and not p["authorized_scanner"]:
        missing.append("registration of the scan source and a scan window with Trust & Safety")
    elif top["cls"] == "proxy" and not p["registered_vpn"]:
        missing.append("registration as a VPN or proxy service with a named abuse contact")
    elif top["cls"] == "c2":
        missing.append("evidence that the destination is a service the tenant runs or contracts")
    elif top["cls"] == "ddos":
        missing.append("nothing: this host is the victim, not the source; the response protects it")
    restore = enriched is not None and enriched["score"] < FLAG_AT
    out: dict[str, Any] = {"decision": "restore" if restore else "deny", "host": ip, "tenant": p["tenant"], "class": TITLES[top["cls"]],
                           "score_before": top["score"], "score_after_registry": enriched["score"] if enriched else top["score"],
                           "reasons": [enriched["suppressed_by"]] if restore else ["Registry facts do not lower the score under the flag threshold."],
                           "would_change_decision": [] if restore else missing}
    if restore:
        out["delisting_packet"] = delist_packet(ip, p["tenant"], top)
    base = (f"Appeal for tenant {p['tenant']} (host {ip}): {out['decision']}. " +
            (f"Restored because {out['reasons'][0]}." if restore else "Still blocked. To change this we need: " + "; ".join(missing) + "."))
    out["reply"] = {"text": base, "source": llm.source_label(None, asked=False)}
    if use_llm and llm.enabled():
        try:
            r = llm.chat("You write a polite two-sentence reply to a customer's abuse appeal. Use only the facts given; keep the tenant id.", base, visitor, 80)
        except llm.LimitReached:
            out["reply"]["source"] = LIMIT_LABEL
            return out
        if r and p["tenant"] in r.text and numbers(r.text) <= numbers(base):
            out["reply"] = {"text": r.text, "source": llm.source_label(r)}
        else:
            out["reply"]["source"] = llm.source_label(r, rejected=r is not None)
    return out


def delist_packet(ip: str, tenant: str, det: dict) -> dict[str, Any]:
    return {"to": ["mail-provider postmaster desks", "public DNSBL operators"], "ip": ip, "tenant": tenant,
            "statement": f"{ip} was flagged for {TITLES[det['cls']].lower()} from sampled flow records and restored after review; sender registration is verified.",
            "evidence": [f"f:{i}" for i in det["evidence"][:3]], "steps_taken": ["tenant notified", "registry facts verified", "outbound rate watched for 24 hours"]}
