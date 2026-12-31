"""Context retrieval, access policy, approvals, the release gate and schema changes."""
import copy
import hashlib
import json
import math
import re
import time

from . import data

CREDIT_CAP_USD = 500
WRITE_TOOLS = {"freeze_card", "issue_credit"}
STOP_TEXT = ("a an and are at be can did do does for from get got have he her his how i in is it its last me "
            "much my of on or our say says she show take that the their them there they to up was we week "
            "what when where will with you")
STOP = set(STOP_TEXT.split())


class Refused(Exception):
    pass


def _words(text):
    out = []
    for w in re.findall(r"[a-z]+", text.lower()):
        if w not in STOP and len(w) > 1:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def _doc(table):
    return _words(" ".join([table["name"].replace(".", " ").replace("_", " "), table["description"],
                            table["terms"]]))


def _score(query, tables):
    docs = {t["name"]: _doc(t) for t in tables}
    avg = sum(map(len, docs.values())) / len(docs)
    scores = {}
    for name, doc in docs.items():
        total = 0.0
        for q in set(query):
            tf = doc.count(q)
            if not tf:
                continue
            df = sum(q in d for d in docs.values())
            idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            total += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(doc) / avg))
        if total:
            scores[name] = round(total, 2)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


def _tokens(obj):
    return max(1, len(json.dumps(obj)) // 4)


def _view(table, agent, config, rows):
    see = data.AGENTS[agent]["see"]
    kept, hidden = [], []
    for i, col in enumerate(table["columns"]):
        how = see.get(col["class"], "drop")
        if col["class"] == "pii" and not config["mask_pii"]:
            how = "clear"
        if how == "drop":
            hidden.append({"column": col["name"], "class": col["class"], "action": "removed"})
            continue
        if how == "mask":
            hidden.append({"column": col["name"], "class": col["class"], "action": "masked"})
        kept.append((i, col["name"], how))
    return {"table": table["name"], "schema_version": table["version"],
            "columns": [n for _, n, _ in kept],
            "rows": [[("***" if how == "mask" else r[i]) for i, _, how in kept]
                     for r in rows.get(table["name"], [])]}, hidden


def retrieve(state, agent, ask, config=None):
    config = config or state["config"]
    if agent not in data.AGENTS:
        raise Refused("unknown agent")
    spans = []

    def span(name, detail, started):
        spans.append({"span": name, "detail": detail, "ms": round((time.perf_counter() - started) * 1000, 2)})

    t0 = time.perf_counter()
    query = _words(ask)
    if config["retrieval"] == "planned":
        low = ask.lower()
        added = [w for k, v in data.GLOSSARY.items() if re.search(rf"\b{k}\b", low) for w in _words(v)]
        query += added
        span("plan", "added search words: " + (", ".join(dict.fromkeys(added)) or "none"), t0)

    t0 = time.perf_counter()
    mine = data.AGENTS[agent]["domains"]
    ranked = _score(query, state["tables"])
    by_name = {t["name"]: t for t in state["tables"]}
    denied = [{"table": n, "why": f"the {by_name[n]['domain']} domain is not granted to this agent"}
              for n, _ in ranked[: config["top_k"]] if by_name[n]["domain"] not in mine]
    picked = [{"table": n, "why": f"text match {s}"} for n, s in ranked if by_name[n]["domain"] in mine]
    picked = picked[: config["top_k"]]
    span("search", f"{len(ranked)} tables matched, {len(picked)} taken", t0)

    if config["retrieval"] == "planned" and config["follow_joins"]:
        t0 = time.perf_counter()
        have = {p["table"] for p in picked}
        for p in list(picked):
            for j in by_name[p["table"]]["joins"]:
                if j not in have and by_name[j]["domain"] in mine:
                    have.add(j)
                    picked.append({"table": j, "why": f"joined from {p['table']}"})
        span("follow joins", f"{len(picked)} tables after joins", t0)

    t0 = time.perf_counter()
    context, hidden, used = [], [], 0
    for p in picked:
        view, hid = _view(by_name[p["table"]], agent, config, state["rows"])
        cost = _tokens(view)
        if used + cost > config["token_budget"]:
            p["why"] += ", left out: over the token budget"
            p["dropped"] = True
            continue
        used += cost
        context.append(view)
        hidden += [{"table": p["table"], **h} for h in hid]
    span("policy and pack", f"{used} of {config['token_budget']} tokens, {len(hidden)} columns held back", t0)
    return {"agent": agent, "ask": ask, "picked": picked, "denied": denied, "hidden": hidden,
            "context": context, "tokens": used, "spans": spans}


def config_id(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:10]


def _fingerprint(state):
    versions = [(t["name"], t["version"]) for t in state["tables"]]
    return config_id({"c": state["config"], "s": versions})


def log(state, event):
    state["log"].append({"n": len(state["log"]) + 1, "event": event})
    del state["log"][:-40]


def new_state():
    config = dict(data.DEFAULT_CONFIG)
    return {"tables": copy.deepcopy(data.TABLES), "rows": copy.deepcopy(data.ROWS), "config": config,
            "history": [{"rev": 1, "id": config_id(config), "config": dict(config)}],
            "actions": [], "log": []}


def propose(state, agent, tool, target, amount=0.0):
    if agent not in data.AGENTS or tool not in data.AGENTS[agent]["tools"] or tool not in WRITE_TOOLS:
        raise Refused(f"this agent has no tool {tool}")
    card_ids = {r[0] for r in state["rows"]["payments.fleet_cards"]}
    if target not in card_ids:
        raise Refused("card_id: no such card")
    if tool == "issue_credit":
        if not (0 < amount <= CREDIT_CAP_USD):
            raise Refused(f"amount: must be above 0 and at most {CREDIT_CAP_USD}")
        needs = amount > state["config"]["approval_over_usd"]
    else:
        needs = True
    if len(state["actions"]) >= 30:
        raise Refused("too many actions in this session: press Start over")
    act = {"id": len(state["actions"]) + 1, "agent": agent, "tool": tool, "target": target,
           "amount": amount, "state": "waiting for a person", "seen": _fingerprint(state), "runs": 0}
    state["actions"].append(act)
    log(state, f"action {act['id']} proposed: {tool} {target}")
    if not needs:
        _run(state, act, "policy: under the approval limit")
    return act


def _run(state, act, by):
    if act["tool"] == "freeze_card":
        for row in state["rows"]["payments.fleet_cards"]:
            if row[0] == act["target"]:
                row[3] = "frozen"
    act["runs"] += 1
    act["state"] = f"done ({by})"
    log(state, f"action {act['id']} ran, {by}")


def decide(state, action_id, approve):
    act = next((a for a in state["actions"] if a["id"] == action_id), None)
    if not act:
        raise Refused("no such action")
    if act["state"] != "waiting for a person":
        raise Refused(f"action {action_id} is already closed: {act['state']}")
    if not approve:
        act["state"] = "denied by a person"
    elif act["seen"] != _fingerprint(state):
        act["state"] = "stopped: rules or schema changed since it was proposed"
    else:
        _run(state, act, "approved by a person")
        return act
    log(state, f"action {action_id}: {act['state']}")
    return act


def evaluate(state, config):
    cases = []
    for case in data.EVALS:
        out = retrieve(state, case["agent"], case["ask"], config)
        got = {c["table"] for c in out["context"]}
        missing = [n for n in case["need"] if n not in got]
        leaks = []
        see = data.AGENTS[case["agent"]]["see"]
        classes = {(t["name"], c["name"]): c["class"] for t in state["tables"] for c in t["columns"]}
        for view in out["context"]:
            for i, col in enumerate(view["columns"]):
                if see.get(classes[view["table"], col], "drop") != "clear" and any(
                        r[i] != "***" for r in view["rows"]):
                    leaks.append(f"{view['table']}.{col}")
        cases.append({"id": case["id"], "agent": case["agent"], "ask": case["ask"], "missing": missing,
                      "leaks": leaks, "tokens": out["tokens"], "pass": not missing and not leaks})
    needed = sum(len(c["need"]) for c in data.EVALS)
    missed = sum(len(c["missing"]) for c in cases)
    approval_ok = config["approval_over_usd"] <= 100
    return {"cases": cases, "passed": sum(c["pass"] for c in cases), "total": len(cases),
            "recall": round(100 * (needed - missed) / needed),
            "leaks": sum(len(c["leaks"]) for c in cases),
            "avg_tokens": round(sum(c["tokens"] for c in cases) / len(cases)),
            "approval_ok": approval_ok,
            "verdict": "pass" if approval_ok and all(c["pass"] for c in cases) else "blocked"}


def merge(state, config):
    report = evaluate(state, config)
    if report["verdict"] != "pass":
        log(state, f"change {config_id(config)} blocked by the gate")
        return {"merged": False, "report": report}
    if config == state["history"][-1]["config"]:
        return {"merged": False, "unchanged": True, "report": report}
    state["config"] = dict(config)
    rev = state["history"][-1]["rev"] + 1
    state["history"].append({"rev": rev, "id": config_id(config), "config": dict(config)})
    del state["history"][:-10]
    log(state, f"revision {rev} merged ({config_id(config)})")
    return {"merged": True, "report": report}


def hand_edit(state):
    state["config"] = {**state["config"], "mask_pii": False}
    log(state, "someone switched masking off on the running system")


def reconcile(state):
    declared = state["history"][-1]["config"]
    drift = [{"key": k, "running": state["config"][k], "declared": v}
             for k, v in declared.items() if state["config"][k] != v]
    state["config"] = dict(declared)
    log(state, f"reconciled: {len(drift)} setting(s) put back" if drift else "reconciled: no drift")
    return drift


def classify(column):
    return next((k for frag, k in data.CLASSIFIERS if frag in column), "restricted")


def evolve(state, change_id):
    change = data.SCHEMA_CHANGES.get(change_id)
    if not change:
        raise Refused("no such schema change")
    table = next(t for t in state["tables"] if t["name"] == change["table"])
    if any(c["name"] == change["add"] for c in table["columns"]):
        raise Refused("this change is already applied")
    klass = classify(change["add"])
    table["columns"].append({"name": change["add"], "class": klass})
    table["version"] += 1
    for row in state["rows"].get(table["name"], []):
        row.append(change["sample"])
    log(state, f"{table['name']} v{table['version']}: {change['add']} classified {klass}")
    return {"table": table["name"], "column": change["add"], "class": klass, "version": table["version"]}
