"""Turn a customer's notes + inventory + network config into a plan with owners and sourced risks."""

from __future__ import annotations

from typing import Any

from .catalog import MODELS
from .integrate import path_check


def derive_risks(c: dict[str, Any]) -> list[dict[str, Any]]:
    risks: list[dict[str, Any]] = []

    def add(rid, severity, text, sources):
        risks.append({"id": rid, "severity": severity, "text": text, "sources": sources})

    for n in c["notes"]:
        t = n["text"].lower()
        if "freeze" in t or "five days" in t:
            add(
                "change-lead-time",
                "high",
                "Firewall or network changes need long lead time; schedule the request first.",
                [f"note:{n['id']}"],
            )
        if "maintenance window" in t:
            add(
                "maintenance-window",
                "medium",
                "Work on live equipment only inside the stated window.",
                [f"note:{n['id']}"],
            )
        if "no downtime" in t or "read-only" in t:
            add(
                "read-only",
                "high",
                "Integration must be read-only; no writes to controllers.",
                [f"note:{n['id']}"],
            )
        if "will not share" in t or "documentation" in t and "missing" in t:
            add(
                "missing-docs",
                "medium",
                "Register documentation is missing; mappings must be inferred and confirmed on site.",
                [f"note:{n['id']}"],
            )
    unknown = [d["id"] for d in c["devices"] if d["model"] not in MODELS]
    if unknown:
        add(
            "unknown-model",
            "high",
            "Device model is not in the library; scaling is inferred from samples and needs on-site confirmation.",
            [f"device:{i}" for i in unknown],
        )
    modbus = [
        d["id"]
        for d in c["devices"]
        if d["model"] in MODELS
        and MODELS[d["model"]]["protocol"] == "modbus"
        or d.get("protocol") == "modbus"
    ]
    if modbus:
        add(
            "modbus-no-auth",
            "medium",
            "Modbus TCP has no authentication; restrict the source to the collector in the firewall.",
            [f"device:{i}" for i in modbus],
        )
    snmp = [d["id"] for d in c["devices"] if d.get("community") in ("public", "private")]
    if snmp:
        add(
            "snmp-default-community",
            "high",
            "SNMP uses a default community string.",
            [f"device:{i}" for i in snmp],
        )
    named = [d["id"] for d in c["devices"] if any(ch.isalpha() for ch in d["host"])]
    if named and len(c["dns"]) and c["dns"].get("resolver"):
        add(
            "dns-single-resolver",
            "medium",
            "Devices are addressed by hostname through one resolver; if it fails, telemetry stops.",
            [f"device:{i}" for i in named] + ["dns:resolver"],
        )
    blocked = []
    for d in c["devices"]:
        proto = MODELS.get(d["model"], d)
        ok, cause, detail = path_check(
            c,
            {
                "id": d["id"],
                "host": d["host"],
                "transport": proto.get("transport", "tcp"),
                "port": proto.get("port", 502),
            },
        )
        if not ok:
            blocked.append((d["id"], cause, detail))
    if blocked:
        add(
            "path-blocked",
            "high",
            f"{len(blocked)} device(s) cannot be reached from the collector on the current network config.",
            [f"device:{i}" for i, _, _ in blocked]
            + sorted({f"config:{d}" for _, _, d in blocked})[:1],
        )
    return risks


def build_plan(c: dict[str, Any]) -> dict[str, Any]:
    by_proto: dict[str, list[str]] = {}
    for d in c["devices"]:
        proto = MODELS[d["model"]]["protocol"] if d["model"] in MODELS else d["protocol"]
        by_proto.setdefault(proto, []).append(d["id"])
    risks = derive_risks(c)
    ids = {r["id"] for r in risks}
    tasks = []
    for proto, ids_ in sorted(by_proto.items()):
        tasks.append(
            {
                "title": f"Configure {proto} polling for {len(ids_)} device(s)",
                "owner": "forward-deployed engineer",
                "devices": ids_,
            }
        )
    if "path-blocked" in ids:
        tasks.append(
            {
                "title": "Request firewall rule(s) for the blocked collector paths",
                "owner": "customer network team",
                "devices": [
                    s.split(":")[1]
                    for r in risks
                    if r["id"] == "path-blocked"
                    for s in r["sources"]
                    if s.startswith("device:")
                ],
            }
        )
    if "unknown-model" in ids:
        tasks.append(
            {
                "title": "Confirm inferred register scaling on site; add the model to the device library",
                "owner": "forward-deployed engineer",
                "devices": [
                    s.split(":")[1]
                    for r in risks
                    if r["id"] == "unknown-model"
                    for s in r["sources"]
                ],
            }
        )
        tasks.append(
            {
                "title": "Feature request: device-library entry for the new model",
                "owner": "product team",
                "devices": [],
            }
        )
    if "dns-single-resolver" in ids:
        tasks.append(
            {
                "title": "Ask for a second resolver or fall back to static addresses",
                "owner": "customer network team",
                "devices": [],
            }
        )
    tasks.append(
        {
            "title": "Walk the validated integration with operations and sign off the dashboard",
            "owner": "customer operations",
            "devices": [],
        }
    )
    return {"customer": c["id"], "tasks": tasks, "risks": risks}
