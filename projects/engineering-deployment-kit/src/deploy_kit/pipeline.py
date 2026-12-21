"""One deployment run: kickoff -> configure -> integrate -> reconcile -> package."""
from __future__ import annotations

from datetime import date

from . import connectors, engine, standards


def run(customer_id: str, extra_layers: dict[str, str] | None = None, accept_model: bool = False, today: date | None = None) -> dict:
    cust = standards.CUSTOMERS[customer_id]
    today = today or date(2026, 12, 21)
    extra_layers = extra_layers or {}
    stages: list[dict] = []
    findings: list[dict] = []

    ex = standards.extract(cust["standards"])
    for g in ex.gaps:
        findings.append({"title": f"Standard not modelled: {g['text']}", "severity": "high", "kind": "engine-gap", "detail": g["reason"]})
    stages.append({"stage": "Kickoff", "ok": True, "note": f"Read {len(cust['standards'].splitlines())} lines of the customer's standards"})
    stages.append({"stage": "Configure engine", "ok": not ex.gaps, "note": f"{len(ex.config)} parameters set, {len(ex.gaps)} not understood"})

    cfg = dict(ex.config)
    for key in ("cooling_redundancy", "power_redundancy"):
        if cfg.get(key) not in standards.REDUNDANCY:
            cfg[key] = "2N" if key == "power_redundancy" else "N+1"
    sized = engine.size(cfg)

    lm = connectors.map_layers(cust["bim"]["layers"], cust["layer_map"], extra_layers)
    for s in lm["unmapped"]:
        title = f"CAD layer {s} has no entry in the customer's layer scheme"
        findings.append({"title": title, "severity": "medium", "kind": "layer", "detail": s})
    note = f"{len(lm['mapped'])} layers mapped, {len(lm['unmapped'])} unmapped"
    stages.append({"stage": "Integrate CAD/BIM", "ok": not lm["unmapped"], "note": note})

    model = dict(cust["bim"])
    if accept_model:
        model = {**model, "cooling_units": sized["cooling_units"], "ups_modules": sized["ups_modules"]}
    diffs = connectors.reconcile(model, sized)
    for d in diffs:
        findings.append(
            {
                "title": f"BIM schedule has {d['model']} {d['item']}, engine requires {d['engine']}",
                "severity": "high",
                "kind": "schedule",
                "detail": f"delta {d['delta']:+d}",
            }
        )
    note = "BIM schedule matches the engine" if not diffs else f"{len(diffs)} mismatches"
    stages.append({"stage": "Reconcile model", "ok": not diffs, "note": note})

    register = connectors.doc_register(cfg["doc_template"], cust["project"])
    bad = connectors.check_numbers(register, cust["doc_pattern"])
    for b in bad:
        findings.append({"title": f"Document number {b} breaks the customer's pattern", "severity": "medium", "kind": "docno", "detail": b})

    pm = connectors.pm_items(cust["pm_fields"], findings, today, 10)
    ready = not findings
    note = "Delivered on schedule" if ready else f"Held: {len(findings)} open items, sent to the customer's tracker"
    stages.append({"stage": "Engineering package", "ok": ready, "note": note})
    return {
        "customer": cust["name"],
        "config": cfg,
        "sized": sized,
        "layers": lm,
        "register": register,
        "findings": findings,
        "pm_payload": {"system": cfg.get("pm_system", ""), "items": pm},
        "stages": stages,
        "delivered": ready,
    }
