from agrd.data import AGENTS, ASKS, INTEGRATIONS, METRICS, POLICIES

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
QUARTER = {"Jan": "Q1", "Feb": "Q1", "Mar": "Q1", "Apr": "Q2", "May": "Q2", "Jun": "Q2"}
MAX_ARR = max(a["arr_k"] for a in ASKS)
MAX_PARTNERS = max(a["partners"] for a in ASKS)


def metric_gap(key: str) -> float:
    m = METRICS[key]
    span = abs(m["target"] - m["now"])
    base = max(abs(m["target"]), abs(m["now"])) or 1
    return round(span / base, 3)


def score_ask(ask: dict, w: dict, extra_partners: int = 0) -> dict:
    demand = min(1.0, (ask["partners"] + extra_partners) / MAX_PARTNERS)
    revenue = ask["arr_k"] / MAX_ARR
    impact = ask["impact"] / 3 * (0.5 + 0.5 * metric_gap(ask["metric"]))
    ease = (6 - ask["effort"]) / 5
    raw = w["demand"] * demand + w["revenue"] * revenue + w["impact"] * impact + w["ease"] * ease
    return {"score": round(raw * ask["confidence"] * 100, 1),
            "parts": {"demand": round(demand, 2), "revenue": round(revenue, 2), "impact": round(impact, 2),
                      "ease": round(ease, 2)}}


def normalise(w: dict) -> dict:
    total = sum(max(0.0, v) for v in w.values())
    if total <= 0:
        raise ValueError("at least one weight must be above zero")
    return {k: max(0.0, v) / total for k, v in w.items()}


def rank(w: dict, signals: dict | None = None) -> list[dict]:
    w = normalise(w)
    signals = signals or {}
    out = []
    for a in ASKS:
        s = score_ask(a, w, signals.get(a["id"], 0))
        out.append({**a, **s, "integration_name": INTEGRATIONS[a["integration"]]["name"]})
    out.sort(key=lambda r: (-r["score"], r["effort"], r["id"]))
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def plan(ranked: list[dict], weeks_per_month: int) -> dict:
    cap = {m: weeks_per_month for m in MONTHS}
    placed: dict[str, list] = {m: [] for m in MONTHS}
    deferred = []
    for r in ranked:
        need = r["effort"]
        for m in MONTHS:
            if cap[m] >= need:
                cap[m] -= need
                placed[m].append({"id": r["id"], "title": r["title"], "effort": need, "metric": r["metric"],
                                  "outcome": outcome(r)})
                break
        else:
            deferred.append({"id": r["id"], "title": r["title"], "effort": need})
    months = [{"month": m, "quarter": QUARTER[m], "items": placed[m], "free_weeks": cap[m]} for m in MONTHS]
    return {"months": months, "deferred": deferred}


def outcome(r: dict) -> str:
    m = METRICS[r["metric"]]
    return f"{m['label']}: {m['now']}{m['unit']} to {m['target']}{m['unit']}"


def integration_ranking(ranked: list[dict]) -> list[dict]:
    agg: dict[str, dict] = {}
    for r in ranked:
        g = agg.setdefault(r["integration"], {"score": 0.0, "asks": [], "effort": 0})
        g["score"] += r["score"]
        g["asks"].append(r["id"])
        g["effort"] += r["effort"]
    rows = []
    for k, g in agg.items():
        i = INTEGRATIONS[k]
        value = g["score"] * (0.6 + 0.1 * i["market"])
        rows.append({"key": k, "name": i["name"], "market": i["market"], "asks": g["asks"], "effort": g["effort"],
                     "enforces": i["enforce"], "value": round(value, 1),
                     "value_per_week": round(value / g["effort"], 1)})
    rows.sort(key=lambda r: -r["value_per_week"])
    return rows


def metric_report() -> list[dict]:
    rows = []
    for k, m in METRICS.items():
        linked = [a["id"] for a in ASKS if a["metric"] == k]
        rows.append({"key": k, **m, "gap": metric_gap(k), "asks": linked})
    return rows


def translate(policy_id: str, integration: str) -> dict:
    p, i = POLICIES[policy_id], INTEGRATIONS[integration]
    ok = p["needs"] in i["controls"]
    if not ok:
        have = [k for k, v in INTEGRATIONS.items() if p["needs"] in v["controls"]]
        return {"policy": p["text"], "integration": i["name"], "supported": False,
                "reason": f"{i['name']} cannot provide '{p['needs']}'.",
                "use_instead": [INTEGRATIONS[k]["name"] for k in have]}
    cfg = {"control": p["needs"], "enforcement_point": "agent runtime" if i["enforce"] else "reporting only",
           "evidence": ["decision", "agent", "tool", "scope", "timestamp"]}
    reqs = ["Engineering: ship the control as a versioned policy bundle the agent loads at start.",
            "Evidence: every allow and deny is written with agent, tool, scope and policy id."]
    if not i["enforce"]:
        reqs.append("Gap: this integration can report but not block; pair it with an enforcing one.")
    return {"policy": p["text"], "integration": i["name"], "supported": True, "control": cfg,
            "requirements": reqs}


def check_call(agent: str, tool: str, scope: str, log: list) -> dict:
    a = AGENTS.get(agent)
    if a is None:
        d = {"decision": "deny", "policy": "P4", "why": "unknown agent: not in the inventory"}
    elif a["owner"] is None:
        d = {"decision": "deny", "policy": "P4", "why": "agent has no named owner"}
    elif tool not in a["tools"]:
        d = {"decision": "deny", "policy": "P1", "why": f"'{tool}' is not on the approved tool list"}
    elif not any(scope == s or scope.startswith(s + "/") for s in a["scopes"]):
        d = {"decision": "deny", "policy": "P2", "why": f"'{scope}' is outside the declared scopes"}
    else:
        d = {"decision": "allow", "policy": "P1,P2", "why": "tool and scope are on the agent's policy"}
    rec = {"n": len(log) + 1, "agent": agent, "tool": tool, "scope": scope, **d}
    log.append(rec)
    return rec
