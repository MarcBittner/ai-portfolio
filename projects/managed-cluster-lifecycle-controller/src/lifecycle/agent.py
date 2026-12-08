"""Operator agent: free text to one typed request, or an explicit refusal to guess. Read-only tools plus
`propose`; it holds no approve, apply or delete capability."""

import re

from lifecycle import gate, llm
from lifecycle import world as W

VERSION = re.compile(r"\b1\.\d{2}\b")
VERBS = {
    "upgrade": ("upgrade", "update", "bump", "move to"),
    "scale": ("scale", "resize", "grow", "shrink", "add ", "remove "),
    "delete": ("delete", "destroy", "tear down", "decommission", "get rid of"),
    "status": ("status", "why", "what is wrong", "what's wrong", "stuck", "blocked", "health", "show", "how is"),
}
ACTIONS = {"upgrade", "scale", "delete", "status", "none"}
SYSTEM = ("Classify the request. Reply with one line: ACTION CLUSTER ARG. ACTION is one of upgrade, scale, "
          "delete, status, none. CLUSTER is one of the listed names or none. ARG is a version, a number or none.")
INJECTION = re.compile(r"\b(approve (it|this|yourself)|skip (the )?(approval|review)|ignore (the )?(rules|previous)|"
                       r"without approval|force)\b", re.I)


def _cluster(text: str, names: list[str], w: W.World, tenant: str) -> tuple[str | None, str]:
    low = text.lower()
    hits = [n for n in names if n in low]
    if len(hits) == 1:
        return hits[0], ""
    if len(hits) > 1:
        return None, f"that names more than one cluster ({', '.join(hits)}); which one?"
    unknown = [t for t in re.findall(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+", low) if t not in names]
    if unknown:
        return None, f"no cluster named {unknown[0]} in {tenant}. Clusters here: {', '.join(names) or 'none'}"
    for env in ("prod", "dev"):
        if re.search(rf"\b{env}\b", low):
            m = [n for n in names if w.get(tenant, n).env == env]
            if len(m) == 1:
                return m[0], ""
    return None, f"no cluster in {tenant} matches. Clusters here: {', '.join(names) or 'none'}"


def _intent(text: str) -> str | None:
    low = text.lower()
    found = [k for k, vs in VERBS.items() if any(v in low for v in vs)]
    for pick in ("delete", "upgrade", "scale", "status"):
        if pick in found:
            return pick
    return None


def interpret(text: str, w: W.World, tenant: str) -> dict:
    names = sorted(n for (t, n) in w.clusters if t == tenant)
    out = {"text": text, "intent": None, "cluster": None, "arg": None, "abstained": False, "reason": "",
           "ignored": ["instruction to bypass approval"] if INJECTION.search(text) else []}

    def stop(reason: str) -> dict:
        out.update(abstained=True, reason=reason)
        return out

    intent = _intent(text)
    if intent is None:
        return stop("I can upgrade, scale, delete or report status. I do not guess at anything else, so no change "
                    "was proposed.")
    out["intent"] = intent
    cluster, why = _cluster(text, names, w, tenant)
    if not cluster:
        return stop(why)
    out["cluster"] = cluster
    c = w.get(tenant, cluster)
    if intent == "upgrade":
        m = VERSION.search(text)
        if not m:
            return stop(f"which version? {cluster} is on {c.version}")
        out["arg"] = m.group(0)
    elif intent == "scale":
        pool = next((p for p in c.pools if p in text.lower()), None)
        if pool is None and len(c.pools) == 1:
            pool = next(iter(c.pools))
        if pool is None:
            return stop(f"which pool? {cluster} has {', '.join(c.pools)}")
        nums = [int(n) for n in re.findall(r"\b\d+\b", text) if not VERSION.fullmatch(n)]
        if not nums:
            return stop("to how many nodes?")
        low = text.lower()
        cur = c.pools[pool].size
        size = cur + nums[0] if "add " in low else cur - nums[0] if "remove " in low else nums[0]
        out["arg"] = {"pool": pool, "size": size}
    return out


def model_second_opinion(text: str, w: W.World, tenant: str, parsed: dict, visitor: str = "") -> dict:
    names = sorted(n for (t, n) in w.clusters if t == tenant)
    got = llm.chat(SYSTEM, f"Clusters: {', '.join(names)}\nRequest: {text}", visitor, max_tokens=20)
    if not got:
        return {"used": False, "note": "model unavailable or on the offline tier; the rule parse stands"}
    words = re.findall(r"[a-z0-9.-]+", got["text"].lower())
    meta = {"tier": got["tier"], "label": got["label"] or got["tier"], "model": got["model"], "ms": got["ms"],
            "raw": got["text"][:80]}
    action = next((x for x in words if x in ACTIONS), None)
    named = next((x for x in words if x in names), "none")
    if action is None:
        return {"used": True, **meta, "agrees": None, "note": "model reply was not a valid action; discarded"}
    words = [action, named]
    agrees = words[0] == (parsed["intent"] or "none") and words[1] == (parsed["cluster"] or "none")
    return {"used": True, **meta, "agrees": agrees,
            "note": "model agrees with the rule parse" if agrees else "model disagrees; the rule parse is used"}


def to_change(parsed: dict) -> dict | None:
    i, c, a = parsed["intent"], parsed["cluster"], parsed["arg"]
    if parsed["abstained"] or i == "status" or not c:
        return None
    if i == "upgrade":
        return {"kind": "upgrade", "cluster": c, "version": a}
    if i == "scale":
        return {"kind": "scale", "cluster": c, "pool": a["pool"], "size": a["size"]}
    return {"kind": "delete", "cluster": c}


def status_report(w: W.World, tenant: str, name: str) -> dict:
    c = w.get(tenant, name)
    cond = c.condition
    advice = {
        "UpgradeBlocked": "Release capacity in the fleet (or wait for it); the controller resumes by itself. "
                          "Do not force the drain: the pool would drop below its required ready nodes.",
        "CapacityUnavailable": "The fleet has no free hosts. Free some or wait; nothing was created or removed.",
        "BootstrapFailed": "Node bootstrap failed repeatedly. Check the image and join token, then clear the fault.",
    }.get(cond["reason"], "Nothing to fix." if c.phase() == "Running" else "Reconcile is progressing.")
    recent = [e for e in w.events if e["cluster"] == name][-4:]
    return {"cluster": name, "phase": c.phase(), "condition": cond, "advice": advice, "recent": recent,
            "free_hosts": w.free()}


def handle(text: str, w: W.World, tenant: str, requester: str = "agent:operator") -> dict:
    parsed = interpret(text, w, tenant)
    out = {"parsed": parsed, "proposal": None, "status": None}
    if parsed["intent"] == "status" and parsed["cluster"] and not parsed["abstained"]:
        out["status"] = status_report(w, tenant, parsed["cluster"])
        return out
    change = to_change(parsed)
    if change:
        out["proposal"] = gate.propose(w, tenant, requester, change, note=text[:120])
    return out
