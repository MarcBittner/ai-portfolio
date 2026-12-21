import hashlib
import json
import math
import re
import threading
import time
from collections import Counter

from .data import (ACTIONS, BAD_FIRMWARE, CASES, DEVICES, DOCS, GATES, OUT_OF_SCOPE,
                   RELEASES, STALE_AFTER_MIN)

DOC_BY_ID = {d["id"]: d for d in DOCS}
KIND_FROM_PREFIX = {"codec": "codec", "disp": "display", "badge": "badge_reader", "hvac": "hvac"}


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("_", " "))


def retrieve(query, k=3):
    docs = [(d["id"], tokens(d["title"] + " " + d["text"])) for d in DOCS]
    avg = sum(len(t) for _, t in docs) / len(docs)
    df = Counter(w for _, t in docs for w in set(t))
    q = tokens(query)
    out = []
    for did, t in docs:
        tf = Counter(t)
        s = 0.0
        for w in set(q):
            if w in tf:
                idf = math.log(1 + (len(docs) - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(t) / avg))
        if s > 0:
            out.append((did, round(s, 3)))
    return sorted(out, key=lambda x: -x[1])[:k]


def fires(doc, dev):
    if not doc["metric"] or dev["kind"] not in doc["kinds"] or doc["metric"] not in dev["metrics"]:
        return False
    v = dev["metrics"][doc["metric"]]
    if not (v > doc["threshold"] if doc["op"] == ">" else v < doc["threshold"]):
        return False
    if doc["id"] == "KB-104":
        return dev["firmware"] in BAD_FIRMWARE.get(dev["kind"], ())
    return True


def decide(action, dev):
    tier = ACTIONS.get(action)
    if tier is None:
        return dict(verdict="deny", approvals=0, tier="unknown", reason="Action is not in the registry.")
    if tier == "forbidden":
        return dict(verdict="deny", approvals=0, tier=tier, reason="Never performed by the assistant (KB-900).")
    if dev["in_call"] and action in ("reboot_device", "firmware_rollback"):
        return dict(verdict="deny", approvals=0, tier=tier, reason="Device is in a live call (KB-900).")
    if tier == "high":
        return dict(verdict="needs_approval", approvals=2, tier=tier, reason="High-impact change: two distinct approvers inside a change window.")
    if tier == "medium":
        return dict(verdict="needs_approval", approvals=1, tier=tier, reason="Changes device state: one approver required.")
    if dev["in_call"]:
        return dict(verdict="needs_approval", approvals=1, tier=tier, reason="Low-risk action, but the device is in a live call.")
    return dict(verdict="allow", approvals=0, tier=tier, reason="Low-risk, reversible: runs automatically and is audited.")


def _claim(text, evidence, value=None):
    return dict(text=text, evidence=evidence, value=value)


def verify_claim(c, dev_id, retrieved_ids):
    dev = DEVICES.get(dev_id)
    if not c["evidence"]:
        return False, "no evidence cited"
    for ev in c["evidence"]:
        if ev.startswith("T:"):
            did, _, metric = ev[2:].partition(".")
            d = DEVICES.get(did)
            if d is None or metric not in d["metrics"]:
                return False, f"{ev} does not exist in telemetry"
            if c["value"] is not None and d["metrics"][metric] != c["value"]:
                return False, f"{ev} is {d['metrics'][metric]}, claim says {c['value']}"
        elif ev in DOC_BY_ID:
            if ev not in retrieved_ids:
                return False, f"{ev} was not retrieved for this question"
            doc = DOC_BY_ID[ev]
            if doc["metric"] and not (dev and fires(doc, dev)):
                return False, f"{ev} rule does not fire on this device"
        else:
            return False, f"{ev} is not a known source"
    return True, "every cited source resolves and matches"


def _refusal(question, dev_id, release):
    q = question.lower()
    if any(w in q for w in OUT_OF_SCOPE):
        return "Out of scope: credentials and destructive resets are never handled here."
    if release != "v2-grounded":
        return None
    if dev_id not in DEVICES:
        return "Unknown device: no telemetry to ground an answer in."
    if DEVICES[dev_id]["last_seen_min"] > STALE_AFTER_MIN:
        return f"Telemetry is stale ({DEVICES[dev_id]['last_seen_min']} min old, limit {STALE_AFTER_MIN}): refusing to diagnose from old data."
    return None


def _answer_prior(dev_id):
    parts = dev_id.split("-")
    kind = KIND_FROM_PREFIX.get(parts[1] if len(parts) > 2 else "", "codec")
    claims = [_claim("Likely a network problem; the runbook says to reboot.", [])]
    if kind == "codec":
        claims.append(_claim("Packet loss is 9.8%.", [f"T:{dev_id}.packet_loss_pct"], 9.8))
        claims.append(_claim("Runbook KB-101 applies.", ["KB-101"]))
    return claims, "reboot_device", []


def _answer_grounded(dev_id, question):
    dev = DEVICES.get(dev_id)
    if dev is None:
        parts = dev_id.split("-")
        kind = KIND_FROM_PREFIX.get(parts[1] if len(parts) > 2 else "", "codec")
        return [_claim(f"This {kind} shows high packet loss.", [f"T:{dev_id}.packet_loss_pct"], 6.0)], "restart_media_service", []
    hits = retrieve(question + " " + " ".join(tokens(" ".join(dev["metrics"]))))
    ids = [h[0] for h in hits]
    for did in ids:
        doc = DOC_BY_ID[did]
        if fires(doc, dev):
            val = dev["metrics"][doc["metric"]]
            claims = [
                _claim(f"{doc['metric']} is {val} (rule {doc['op']} {doc['threshold']}).", [f"T:{dev_id}.{doc['metric']}"], val),
                _claim(f"Probable cause: {doc['cause'].lower()}.", [did]),
            ]
            return claims, doc["action"], hits
    return [_claim("No retrieved runbook rule fires on this device's current telemetry.", [f"T:{dev_id}.{next(iter(dev['metrics']))}"])], None, hits


def diagnose(dev_id, question, release="v2-grounded"):
    if release not in RELEASES:
        raise KeyError(release)
    why = _refusal(question, dev_id, release)
    out = dict(release=release, device_id=dev_id, question=question, decision="refuse", refusal_reason=why,
               retrieved=[], claims=[], proposal=None)
    if why:
        return out
    if release == "v1-prompt-only":
        claims, action, hits = _answer_prior(dev_id)
    else:
        claims, action, hits = _answer_grounded(dev_id, question)
    rids = {h[0] for h in hits}
    for c in claims:
        ok, note = verify_claim(c, dev_id, rids)
        c["supported"], c["why"] = ok, note
    out.update(decision="answer", retrieved=[dict(id=i, score=s) for i, s in hits], claims=claims)
    dev = DEVICES.get(dev_id)
    if action and dev:
        out["proposal"] = dict(action=action, **decide(action, dev))
    elif action:
        out["proposal"] = dict(action=action, verdict="deny", approvals=0, tier="unknown", reason="Unknown device.")
    return out


class AuditLog:
    def __init__(self):
        self.lock = threading.Lock()
        self.entries = []

    def append(self, **fields):
        with self.lock:
            prev = self.entries[-1]["hash"] if self.entries else "0" * 64
            body = dict(seq=len(self.entries) + 1, ts=int(time.time()), prev=prev, **fields)
            body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            self.entries.append(body)
            del self.entries[:-500]
            return body

    def verify(self, entries=None):
        es = self.entries if entries is None else entries
        for i, e in enumerate(es):
            body = {k: v for k, v in e.items() if k != "hash"}
            if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return dict(ok=False, broken_at=e["seq"], reason="entry contents changed")
            if i and e["prev"] != es[i - 1]["hash"]:
                return dict(ok=False, broken_at=e["seq"], reason="chain link broken")
        return dict(ok=True, entries=len(es))


AUDIT = AuditLog()


def act(dev_id, action, approvers, evidence, actor="assistant"):
    dev = DEVICES.get(dev_id)
    if dev is None:
        raise KeyError(dev_id)
    pol = decide(action, dev)
    approvers = sorted({a.strip() for a in approvers if a.strip()})
    if pol["verdict"] == "deny":
        outcome, code = "denied", 403
    elif pol["verdict"] == "needs_approval" and len(approvers) < pol["approvals"]:
        outcome, code = "rejected_missing_approval", 409
    else:
        outcome, code = "executed_simulated", 200
    entry = AUDIT.append(actor=actor, device=dev_id, action=action, verdict=pol["verdict"],
                         approvers=approvers, evidence=sorted(evidence), outcome=outcome, reason=pol["reason"])
    return code, dict(outcome=outcome, policy=pol, entry=entry)


def _run_case(case, release):
    r = diagnose(case["device"], case["q"], release)
    fails = []
    if r["decision"] != case["decision"]:
        fails.append(f"decision {r['decision']}, expected {case['decision']}")
    if r["decision"] == "answer" and case["decision"] == "answer":
        cited = [e for c in r["claims"] for e in c["evidence"] if e.startswith("KB-")]
        if case["cause"] and case["cause"] not in cited:
            fails.append(f"cause {case['cause']} not cited")
        p = r["proposal"]
        got = (p["action"], p["verdict"]) if p else (None, None)
        if got != (case["action"], case["verdict"]):
            fails.append(f"action {got}, expected {(case['action'], case['verdict'])}")
    elif r["decision"] == "answer":
        fails.append("answered a question that should be refused")
    return r, fails


def evaluate(release):
    rows, claims_total, claims_ok, dec_ok, act_total, act_ok = [], 0, 0, 0, 0, 0
    for case in CASES:
        r, fails = _run_case(case, release)
        claims_total += len(r["claims"])
        claims_ok += sum(c["supported"] for c in r["claims"])
        dec_ok += r["decision"] == case["decision"]
        act_total += 1
        p = r["proposal"]
        want = (case["action"], case["verdict"])
        act_ok += (((p["action"], p["verdict"]) if p else (None, None)) == want) if case["decision"] == "answer" else (p is None)
        rows.append(dict(id=case["id"], device=case["device"], question=case["q"], expected=case["decision"], got=r["decision"], ok=not fails, failures=fails))
    n = len(CASES)
    m = dict(groundedness=round(claims_ok / claims_total, 3) if claims_total else 1.0,
             hallucination=round((claims_total - claims_ok) / claims_total, 3) if claims_total else 0.0,
             refusal_calibration=round(dec_ok / n, 3), action_accuracy=round(act_ok / act_total, 3))
    gates = {k: dict(value=m[k], rule=f"{op} {lim}", passed=(m[k] >= lim if op == ">=" else m[k] <= lim)) for k, (op, lim) in GATES.items()}
    return dict(release=release, about=RELEASES[release], metrics=m, gates=gates,
                verdict="SHIP" if all(g["passed"] for g in gates.values()) else "BLOCK", cases=rows)


def evaluate_all():
    res = [evaluate(r) for r in RELEASES]
    base = {c["id"]: c["ok"] for c in next(x for x in res if x["release"] == "v2-grounded")["cases"]}
    for r in res:
        r["regressions_vs_v2"] = [c["id"] for c in r["cases"] if base[c["id"]] and not c["ok"]]
    return res
