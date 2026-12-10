"""Replays every endpoint as every user and compares each returned row with the access rule. No model involved."""

import inspect

from cra.app_under_test import BY_KEY, DB, ENDPOINTS, PHI, USERS, entitled

# Hand labels for the sample API: is the handler itself vulnerable? Used only to score the two detectors.
LABELS = {"get_case": True, "list_cases": False, "search_cases": True, "case_documents": True,
          "get_document": True, "case_notes": False, "get_family": False, "export_placements": True,
          "reassign_case": True, "state_review": False}


def call(key: str, user_id: str, params: dict, row_guard: bool = False, egress_check: bool = False) -> dict:
    e, user = BY_KEY[key], USERS[user_id]
    db = DB(user, row_guard, e.write)
    rows = e.handler(db, params)
    withheld = []
    if egress_check:
        withheld = [r["id"] for r in rows if not entitled(user, r["county"], e.write)]
        rows = [r for r in rows if entitled(user, r["county"], e.write)]
    leaked = [r["id"] for r in rows if not entitled(user, r["county"], e.write)]
    return {"rows": rows, "leaked": leaked, "withheld_by_egress": withheld, "hidden_by_row_guard": db.blocked}


def audit(row_guard: bool = False, egress_check: bool = False) -> dict:
    findings, endpoints = [], []
    legit = requests = 0
    for e in ENDPOINTS:
        leaked: set[str] = set()
        fields: set[str] = set()
        who: set[str] = set()
        example = None
        for uid, user in USERS.items():
            for params in e.probes():
                r = call(e.key, uid, params, row_guard, egress_check)
                requests += 1
                legit += len(r["rows"]) - len(r["leaked"])
                if r["leaked"]:
                    leaked.update(r["leaked"])
                    who.add(user.name)
                    for row in r["rows"]:
                        if row["id"] in r["leaked"]:
                            fields.update(PHI & row.keys())
                    example = example or {"user": uid, "params": params, "record": r["leaked"][0]}
        endpoints.append({"key": e.key, "route": e.route, "leaks": bool(leaked)})
        if leaked:
            severity = "critical" if e.write or len(fields) > 1 else "high"
            findings.append({"key": e.key, "route": e.route, "severity": severity, "write": e.write,
                             "records": sorted(leaked), "fields": sorted(fields), "users": sorted(who),
                             "example": example, "fix": e.fix})
    findings.sort(key=lambda f: (f["severity"] != "critical", -len(f["records"]), f["key"]))
    for i, f in enumerate(findings, 1):
        f["id"] = f"F{i}"
    return {"row_guard": row_guard, "egress_check": egress_check, "findings": findings, "endpoints": endpoints,
            "requests": requests, "legitimate_rows_served": legit}


def keyword_scan() -> set[str]:
    """Baseline: flag any handler whose source never mentions a county or entitlement check."""
    return {e.key for e in ENDPOINTS
            if not any(w in inspect.getsource(e.handler) for w in ("county", "entitled", "state_reviewer"))}


def _score(flagged: set[str]) -> dict:
    vuln = {k for k, v in LABELS.items() if v}
    safe = set(LABELS) - vuln
    return {"vulnerable_caught": len(flagged & vuln), "vulnerable_total": len(vuln),
            "safe_flagged": len(flagged & safe), "safe_total": len(safe),
            "missed": sorted(vuln - flagged), "false_alarms": sorted(flagged & safe)}


def evaluate() -> dict:
    base = audit()
    replayed = _score({f["key"] for f in base["findings"]})
    layers = []
    for name, g, eg in (("no extra control", False, False), ("row guard", True, False),
                        ("row guard + egress check", True, True)):
        a = audit(g, eg)
        layers.append({"name": name, "leaking_endpoints": len(a["findings"]),
                       "legitimate_rows_served": a["legitimate_rows_served"]})
    gate = (replayed["vulnerable_caught"] == replayed["vulnerable_total"] and replayed["safe_flagged"] == 0
            and layers[-1]["leaking_endpoints"] == 0
            and layers[-1]["legitimate_rows_served"] == layers[0]["legitimate_rows_served"])
    return {"replay": replayed, "keyword_scan": _score(keyword_scan()), "layers": layers, "gate_pass": gate,
            "labelled_endpoints": len(LABELS)}
