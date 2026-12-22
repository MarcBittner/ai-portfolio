from __future__ import annotations

from . import agent
from . import systems as S

DECISIONS = [
    {
        "id": "write_path",
        "question": "How does the agent change a record in the pharmacy, claims, EHR or CRM system?",
        "options": [
            {
                "id": "named_approval",
                "label": (
                    "Read-only tools by default; every write names an approver role "
                    "and runs only after a named person approves it"
                ),
                "ok": True,
                "note": "Each write is attributable and reversible; refill delays are time-sensitive, so approval is per write.",
            },
            {
                "id": "agent_direct",
                "label": "Let the agent write directly once its confidence is high",
                "ok": False,
                "note": "Refused: no named approver; fails the write control.",
            },
            {
                "id": "weekly_batch",
                "label": "Queue writes for a weekly human review",
                "ok": False,
                "note": "Refused: a weekly queue leaves the refill on hold past its ship date.",
            },
        ],
    },
    {
        "id": "phi_boundary",
        "question": "Where are patient identifiers, contact details and addresses masked?",
        "options": [
            {
                "id": "tool_boundary",
                "label": "At the tool boundary, before any trace, log, prompt or browser response sees them",
                "ok": True,
                "note": "One boundary to test and audit; the same masking covers traces and client-facing text.",
            },
            {
                "id": "ui_only",
                "label": "In the browser only; keep raw identifiers in logs for debugging",
                "ok": False,
                "note": "Refused: raw identifiers in logs fail the privacy requirement.",
            },
            {
                "id": "after_model",
                "label": "Send raw records to the model and mask the reply",
                "ok": False,
                "note": "Refused: identifiers leave the boundary before masking.",
            },
        ],
    },
    {
        "id": "model_role",
        "question": "What does a language model own in the workflow?",
        "options": [
            {
                "id": "rules_gate_model_draft",
                "label": "Deterministic rules own cause and gates; a model may only draft wording from masked context",
                "ok": True,
                "note": "Gates stay reproducible and testable; drafting can improve without changing a decision.",
            },
            {
                "id": "rules_only",
                "label": "No model anywhere; rules decide and staff write all client-facing wording",
                "ok": True,
                "note": "Safe, but leaves the drafting work with staff.",
            },
            {
                "id": "model_decides",
                "label": "The model selects the cause and whether the write runs",
                "ok": False,
                "note": "Refused: a gate that cannot be reproduced cannot be signed off.",
            },
        ],
    },
    {
        "id": "system_down",
        "question": "What does the agent do when a source system does not answer?",
        "options": [
            {
                "id": "escalate",
                "label": "Say the check is incomplete and hand the case to a person; never guess",
                "ok": True,
                "note": "An incomplete read is a visible open item, not a silent assumption.",
            },
            {
                "id": "assume_fine",
                "label": "Assume the missing field is fine and continue the diagnosis",
                "ok": False,
                "note": "Refused: a guess can release a fill on incomplete data.",
            },
        ],
    },
    {
        "id": "audit_log",
        "question": "How are investigations and approved writes recorded?",
        "options": [
            {
                "id": "hash_chain",
                "label": "Append to a hash-chained audit log that verifies and can be exported per session",
                "ok": True,
                "note": "Tampering breaks the chain; compliance and operations review the same record.",
            },
            {
                "id": "mutable_file",
                "label": "Write to a plain mutable log file on the application server",
                "ok": False,
                "note": "Refused: a mutable file cannot show that the record was not changed.",
            },
        ],
    },
]

RECOMMENDED = {
    "write_path": "named_approval",
    "phi_boundary": "tool_boundary",
    "model_role": "rules_gate_model_draft",
    "system_down": "escalate",
    "audit_log": "hash_chain",
}


def option_for(decision_id: str, option_id: str) -> dict | None:
    for d in DECISIONS:
        if d["id"] == decision_id:
            return next((o for o in d["options"] if o["id"] == option_id), None)
    return None


def evaluate_design(choices: dict[str, str]) -> dict:
    confirmed = []
    failed = []
    open_ids = []
    rows = []
    for d in DECISIONS:
        chosen_id = choices.get(d["id"])
        chosen = next((o for o in d["options"] if o["id"] == chosen_id), None)
        recommended = next(o for o in d["options"] if o["id"] == RECOMMENDED[d["id"]])
        rows.append(
            {
                "id": d["id"],
                "question": d["question"],
                "chosen": chosen_id if chosen else None,
                "recommended": recommended["id"],
                "recommended_label": recommended["label"],
                "options": d["options"],
            }
        )
        if chosen is None:
            open_ids.append(d["id"])
        elif chosen["ok"]:
            confirmed.append({"id": d["id"], "question": d["question"], "option": chosen["id"], "label": chosen["label"]})
        else:
            failed.append(
                {
                    "id": d["id"],
                    "question": d["question"],
                    "option": chosen["id"],
                    "label": chosen["label"],
                    "note": chosen["note"],
                }
            )
    verdict = "CHANGES REQUIRED" if failed else ("IN REVIEW" if open_ids else "DESIGN READY")
    return {
        "verdict": verdict,
        "open": open_ids,
        "failed": failed,
        "confirmed": confirmed,
        "chosen_count": len(choices),
        "decision_count": len(DECISIONS),
        "decisions": rows,
    }


def architecture() -> dict:
    nodes = []
    systems = [
        ("ehr", "EHR / EMR", "FHIR R4 · read"),
        ("claims", "Claims & prior auth", "X12 278/837 · read"),
        ("pharmacy", "Specialty pharmacy", "NCPDP SCRIPT · read"),
        ("crm", "Patient CRM", "REST · read"),
    ]
    for i, (key, label, sub) in enumerate(systems):
        nodes.append({"id": key, "label": label, "sub": sub, "x": 20, "y": 30 + i * 110, "w": 180, "h": 80, "kind": "system"})
    nodes.extend(
        [
            {
                "id": "boundary",
                "label": "Tool boundary",
                "sub": "mask identifiers · least-privilege fields · sole read/write path",
                "x": 250,
                "y": 90,
                "w": 170,
                "h": 290,
                "kind": "boundary",
            },
            {
                "id": "agent",
                "label": "Agent tool layer",
                "sub": "4 read tools · rules find cause and propose write",
                "x": 510,
                "y": 120,
                "w": 180,
                "h": 120,
                "kind": "agent",
            },
            {
                "id": "approver",
                "label": "Named approver gate",
                "sub": "write needs approver role + name",
                "x": 510,
                "y": 310,
                "w": 180,
                "h": 120,
                "kind": "gate",
            },
            {
                "id": "audit",
                "label": "Audit log",
                "sub": "hash-chained · verifiable · exportable",
                "x": 780,
                "y": 310,
                "w": 190,
                "h": 120,
                "kind": "audit",
            },
            {
                "id": "readout",
                "label": "Readout & backlog",
                "sub": "causes → reusable components",
                "x": 780,
                "y": 120,
                "w": 190,
                "h": 120,
                "kind": "readout",
            },
        ]
    )
    edges = [{"from": key, "to": "boundary", "label": "read"} for key, _, _ in systems]
    edges.extend(
        [
            {"from": "boundary", "to": "agent", "label": "masked result"},
            {"from": "agent", "to": "approver", "label": "propose write"},
            {"from": "approver", "to": "boundary", "label": "approved write"},
            {"from": "agent", "to": "readout", "label": "causes & fixes"},
            {"from": "agent", "to": "audit", "label": "append"},
            {"from": "approver", "to": "audit", "label": "append"},
        ]
    )
    return {
        "title": "Integration architecture: agent tools over four health-system records",
        "width": 1000,
        "height": 520,
        "nodes": nodes,
        "edges": edges,
    }


CONTRACTS = {
    "ehr": ("ehr.get_order", ["drug", "prescriber", "signed", "dx_on_order", "dx"]),
    "claims": ("claims.get_coverage", ["eligible", "auth", "last_claim"]),
    "pharmacy": ("pharmacy.get_fill", ["fill", "reason", "ship_due"]),
    "crm": ("crm.get_contact", ["address", "notes"]),
}


def field_gaps(result: dict, required: list[str]) -> list[str]:
    return [f for f in required if f not in result]


def leaks(text: str, identifiers: list[str]) -> list[str]:
    return sorted({i for i in identifiers if i and i in text})


def contract_checks(patient: str = "P-1005") -> dict:
    identifiers = [
        patient,
        S.EHR[patient]["name"],
        S.CRM[patient]["phone"],
        S.CRM[patient]["address"],
        S.PHARMACY_ADDRESS.get(patient),
    ]
    checks = []
    for key, meta in S.SYSTEMS.items():
        tool, required = CONTRACTS[key]
        result = agent.TOOLS[tool](patient)
        missing = field_gaps(result, required)
        shown = agent.redact(str(result))
        exposed = leaks(shown, identifiers)
        checks.append(
            {
                "system": key,
                "label": meta["label"],
                "interface": meta["interface"],
                "tool": tool,
                "fields_required": required,
                "fields_missing": missing,
                "exposed": exposed,
                "deidentified": not exposed,
                "passed": not missing and not exposed,
            }
        )
    passed = sum(1 for c in checks if c["passed"])
    return {"checks": checks, "passed": passed, "total": len(checks), "all_passed": passed == len(checks)}
