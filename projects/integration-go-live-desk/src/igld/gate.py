"""Handoff plan, identity checks and the go/no-go gate."""

from igld import pipeline, sim

PHASES = [
    ("Technical handoff", "Integration inventory signed off, sandboxes and owners named"),
    ("Design", "Field mapping, auth model and failure handling reviewed with the customer architect"),
    ("Build", "Connectors, middleware and runbook in the customer's repo"),
    ("Test", "Replay, duplicate, tamper and outage scenarios pass; reconciliation balances"),
    ("Cutover", "Rollback rehearsed, support rota agreed"),
    ("Go-live", "Hypercare for two weeks, then handover to the customer's team"),
]


def plan(customer: str) -> dict:
    c = sim.CUSTOMERS[customer]
    ints = [{"system": s, **sim.SYSTEMS[s]} for s in c["systems"]]
    risks = []
    if "tms" in c["systems"] and customer == "retailer":
        risks.append("No staging TMS: shipment calls cannot be tested end to end before cutover. Use the recorded-contract stub and book a window.")
    if customer == "distributor":
        risks.append("Two identity providers (Okta, Entra ID): test SAML and OAuth separately.")
        risks.append("CRM has no named owner: field mapping cannot be signed off.")
    if customer == "services":
        risks.append("ERP allows 60 calls per minute: batch and honour Retry-After.")
    return {"customer": c["name"], "go_live": c["go_live"], "handoff": c["handoff"], "integrations": ints,
            "phases": [{"phase": p, "exit": e} for p, e in PHASES], "risks": risks}


def identity(case: str) -> dict:
    c = sim.IDP_CASES[case]
    checks = []
    if c["kind"] == "saml":
        a = c["assertion"]
        checks = [("Issuer is the registered IdP", a["issuer"] == "https://idp.example/okta"),
                  ("Audience matches this service", a["audience"] == "urn:igld:sp"),
                  ("Assertion not expired", a["not_after_min"] > 0),
                  ("Group claim maps to a role", "delivery-admin" in a["groups"])]
    else:
        t = c["token"]
        checks = [("Audience matches this API", t["aud"] == "api://igld"),
                  ("Scope orders.read present", "orders.read" in t["scope"].split()),
                  ("Scope orders.write present", "orders.write" in t["scope"].split()),
                  ("Token not expired", t["exp_min"] > 0)]
    return {"case": case, "label": c["label"], "kind": c["kind"].upper(),
            "checks": [{"check": n, "ok": ok} for n, ok in checks], "ok": all(ok for _, ok in checks)}


def decide(customer: str, scenario: str, policy: str, idp: str) -> dict:
    run = pipeline.run(scenario, policy)
    ident = identity(idp)
    rec = run["reconciliation"]
    items = [
        ("Reconciliation balances (10 orders, 10 shipments, no duplicates)", rec["balanced"],
         "" if rec["balanced"] else f"ERP {rec['orders_in_erp']}/10, TMS {rec['shipments_in_tms']}/10, duplicates {rec['duplicate_orders_in_erp']}", "Integration engineer"),
        ("Dead-letter queue is empty or triaged", not run["dlq"],
         "" if not run["dlq"] else f"{len(run['dlq'])} event(s): {run['dlq'][0]['reason']}", "Integration engineer with the customer's system owner"),
        ("Webhook signatures enforced", policy == "hardened", "" if policy == "hardened" else "Unsigned or tampered events are accepted", "Integration engineer"),
        ("Identity checks pass", ident["ok"], "" if ident["ok"] else next(c["check"] for c in ident["checks"] if not c["ok"]), "Customer identity team"),
        ("Staging environment for every target", customer != "retailer", "" if customer != "retailer" else "No staging TMS", "Customer architect"),
    ]
    blockers = [{"item": n, "why": w, "owner": o} for n, ok, w, o in items if not ok]
    return {"decision": "GO" if not blockers else "NO-GO", "items": [{"item": n, "ok": ok, "why": w} for n, ok, w, _ in items],
            "blockers": blockers, "run": run, "identity": ident, "plan": plan(customer)}
