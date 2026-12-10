"""The investigator: follow leads through the logs, then derive timeline, blast radius and containment."""
from __future__ import annotations

from . import world

AGENTS = {
    "key_only": {"name": "v1: search the leaked key", "follows": set()},
    "ip": {"name": "v2: also follow attacker addresses", "follows": {"ip"}},
    "full": {"name": "v3: also follow every credential it mints", "follows": {"ip", "key"}},
}


def logs(case: str) -> list[dict]:
    return [{k: v for k, v in e.items() if k != "truth"} for e in world.CASES[case]["events"]]


def explained(event: dict, events: list[dict]) -> bool:
    """Known network for this identity, or its owner passed strong sign-in from the same address."""
    if event["ip"] in world.BASELINE.get(event["actor"], []):
        return True
    owner = world.OWNER.get(event["actor"])
    return bool(owner) and any(s["source"] == "Identity provider" and s["ok"] and s["target"] == owner and s["ip"] == event["ip"]
                               for s in events)


def matches(lead: tuple[str, str], events: list[dict]) -> list[dict]:
    kind, value = lead
    return [e for e in events if e[kind] == value and e["source"] != "Identity provider" and not explained(e, events)]


def new_leads(found: list[dict], follows: set[str]) -> list[tuple[str, str, str]]:
    out = []
    for e in found:
        if "ip" in follows:
            out.append(("ip", e["ip"], f"address used in {e['id']}"))
        if "key" in follows and e["issues"] and e["ok"]:
            out.append(("key", e["issues"], f"credential issued by {e['id']} ({e['action']})"))
    return out


def investigate(case: str, agent: str = "full", choose=None) -> dict:
    """`choose(open_leads, found)` returns the index of the next lead to follow, or None to stop."""
    events = logs(case)
    follows = AGENTS[agent]["follows"] if agent in AGENTS else {"ip", "key"}
    open_leads = [("key", world.CASES[case]["alert"]["key"], "the alert")]
    done: set[tuple[str, str]] = set()
    found: dict[str, dict] = {}
    queries = []
    while open_leads:
        i = 0 if choose is None or not queries else choose(open_leads, list(found.values()))
        if i is None:
            break
        kind, value, why = open_leads.pop(i)
        done.add((kind, value))
        hits = [e for e in matches((kind, value), events) if e["id"] not in found]
        for e in hits:
            found[e["id"]] = {**e, "why": f"{'credential' if kind == 'key' else 'address'} {value}: {why}"}
        queries.append({"kind": kind, "value": value, "why": why, "hits": len(hits)})
        for k, v, w in new_leads(hits, follows):
            if (k, v) not in done and all((k, v) != (a, b) for a, b, _ in open_leads):
                open_leads.append((k, v, w))
    timeline = sorted(found.values(), key=lambda e: e["t"])
    verdict = "benign" if not timeline else "compromised" if any(e["ok"] for e in timeline) else "attempted"
    return {"case": case, "verdict": verdict, "queries": queries, "timeline": timeline,
            "blast": blast(timeline), "plan": plan(case, timeline)}


def reachable(start: set[str]) -> set[str]:
    seen, todo = set(start), list(start)
    while todo:
        for nxt in world.GRANTS.get(todo.pop(), []):
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def blast(timeline: list[dict]) -> dict:
    ok = [e for e in timeline if e["ok"]]
    held = {e["actor"] for e in ok}
    touched = held | {e["target"] for e in ok if e["target"] in world.NODES}
    could = reachable(held)
    nodes = [{"id": n, "kind": k, "label": label, "state": "touched" if n in touched else "reachable" if n in could else "safe"}
             for n, (k, label) in world.NODES.items()]
    return {"nodes": nodes, "edges": [[a, b] for a, bs in world.GRANTS.items() for b in bs],
            "touched": sum(n["state"] == "touched" for n in nodes), "reachable": sum(n["state"] == "reachable" for n in nodes)}


def footholds(case: str, events: list[dict]) -> dict[str, dict]:
    """Everything the intruder still holds after these events, keyed by the containment step that removes it."""
    out: dict[str, dict] = {}
    used = {e["key"] for e in events if e["ok"]}
    minted = {e["issues"]: e for e in events if e["issues"] and e["ok"]}
    leaked = world.CASES[case]["alert"]["key"]
    if events:
        out[f"disable:{leaked}"] = {"label": f"Disable the leaked credential {leaked}", "keeps": "the original credential still works"}
    for key in sorted(used | set(minted)):
        if key == leaked or not key:
            continue
        if key.startswith("ASIA"):
            out[f"revoke:{key}"] = {"label": f"Revoke role session {key}",
                                    "keeps": "a role session keeps working after its parent key is disabled"}
        else:
            out[f"delete:{key}"] = {"label": f"Delete credential {key} the intruder created", "keeps": "a second credential nobody disabled"}
    for e in events:
        if e["ok"] and e["target"].startswith("secret/"):
            out[f"rotate:{e['target']}"] = {"label": f"Rotate {world.NODES[e['target']][1].lower()} (read in {e['id']})",
                                            "keeps": "a password the intruder already copied"}
    return out


def plan(case: str, timeline: list[dict]) -> list[dict]:
    if not timeline:
        return []
    return [{"step": step, **info} for step, info in footholds(case, timeline).items()]


def test_containment(case: str, steps: set[str]) -> dict:
    """Judged against what really happened, not against what the investigator found."""
    real = [e for e in world.CASES[case]["events"] if e["truth"]]
    left = [{"step": s, **info} for s, info in footholds(case, real).items() if s not in steps]
    return {"contained": not left, "remaining": left}
