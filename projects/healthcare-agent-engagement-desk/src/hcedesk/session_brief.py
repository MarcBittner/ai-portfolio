from __future__ import annotations

from . import engagement

AUDIENCES = {
    "executive": {
        "label": "C-suite steering committee",
        "title": "Executive steering brief",
        "duration_min": 45,
        "objective": "Decide the integration path and name the go-live owners.",
        "agenda": [
            (10, "What the working session showed: the queue, the causes and the approved-write path"),
            (10, "Architecture in one minute: four systems, one tool boundary, one approver gate"),
            (10, "Decisions needed: write path, PHI boundary, model role, fallback, audit"),
            (10, "Value, go-live controls and the owners the client must name"),
            (5, "Next gate, owner and date"),
        ],
    },
    "clinical_ops": {
        "label": "Clinical operations leadership",
        "title": "Clinical operations working session",
        "duration_min": 40,
        "objective": "Agree which refill causes to fix first and how overrides reach staff.",
        "agenda": [
            (8, "What the working session showed: the causes behind the missed ship dates"),
            (8, "How the agent reads four systems and what staff still approve"),
            (10, "Decisions needed: which repeated causes become reusable fixes first"),
            (8, "Overrides, runbook and the go-live checklist owned by operations"),
            (6, "Next gate, owner and date"),
        ],
    },
    "security": {
        "label": "Security, privacy and compliance",
        "title": "Security and compliance review",
        "duration_min": 45,
        "objective": "Confirm the controls that block go-live and the evidence for each.",
        "agenda": [
            (8, "What the working session showed: data read, data masked, writes approved"),
            (12, "Architecture and controls: tool boundary, minimum fields, approver gate, audit"),
            (12, "Decisions needed: PHI boundary, write path, model role, fallback, audit"),
            (8, "Go-live evidence and the owners of each blocking control"),
            (5, "Next gate, owner and date"),
        ],
    },
}


def _blocking_text(ids: list[str]) -> list[str]:
    by_id = {c[0]: c[1] for c in engagement.CHECKS}
    return [by_id.get(i, i) for i in ids]


def build(audience: str, snap: dict) -> dict:
    cfg = AUDIENCES[audience]
    design = snap["design"]
    readiness = snap["readiness"]
    investigated = snap["investigated"]
    stuck = snap["stuck"]
    approved = snap["approved"]
    causes = snap["causes"]
    minutes = snap["minutes_saved"]
    backlog = snap["backlog"]
    phases = snap["phases"]
    next_gate = snap["next_gate"]

    sections: list[dict] = []

    stand = []
    for p in phases:
        mark = "done" if p["status"] == "done" else ("in progress" if p["status"] == "current" else "not started")
        stand.append(f"{p['name']}: {mark} — {p['evidence']}.")
    sections.append({"heading": "Where the engagement stands", "lines": stand})

    if investigated:
        cause_text = ", ".join(f"{k} ({v})" for k, v in sorted(causes.items(), key=lambda x: -x[1])) or "none"
        shown = [
            f"{investigated} of {snap['cases_total']} sample refills worked; {stuck} {'was' if stuck == 1 else 'were'} stuck.",
            f"Causes found: {cause_text}.",
            f"{approved} write(s) approved by a named person in the right role.",
        ]
        if minutes:
            shown.append(
                f"Planning estimate: {minutes} staff minutes per week saved on "
                f"{'this stuck case' if stuck == 1 else 'these stuck cases'} "
                "(planning constant per cause, not measured)."
            )
    else:
        shown = ["No queue cases have been worked in this session yet; run section 2 before the meeting so the numbers are real."]
    sections.append({"heading": "What the working session showed", "lines": shown})

    sections.append(
        {
            "heading": "Architecture in one minute",
            "lines": [
                "Read-only agent tools over EHR / EMR (FHIR R4), claims and prior authorization "
                "(X12 278 / 837), specialty pharmacy (NCPDP SCRIPT) and the patient CRM (REST).",
                "Patient identifiers, contact details and addresses are masked at the tool boundary "
                "before any trace, log or prompt sees them.",
                "Every write names an approver role and runs only after a named person in that role approves it.",
                "Every investigation and approved write is appended to a hash-chained audit log.",
                "If a source system does not answer, the check is reported incomplete and the case goes "
                "to a person; the agent does not guess.",
            ],
        }
    )

    decisions = []
    for d in design["decisions"]:
        if d["chosen"]:
            option = next(o for o in d["options"] if o["id"] == d["chosen"])
            if option["ok"]:
                decisions.append(f"Confirmed — {d['question']} {option['label']}.")
            else:
                decisions.append(f"Change required — {d['question']} {option['label']}. {option['note']}")
        else:
            decisions.append(f"Open — {d['question']} Recommended: {d['recommended_label']}.")
    sections.append({"heading": "Decisions needed", "lines": decisions})

    risks = []
    if readiness["verdict"] == "NOT READY" and readiness["done"] == 0:
        risks.append("Go-live checklist not started; the four blocking controls are still unconfirmed.")
    elif readiness["blocking_open"]:
        risks.append("Blocking controls open: " + "; ".join(_blocking_text(readiness["blocking_open"])) + ".")
    else:
        risks.append("All blocking controls are confirmed.")
    if readiness["open"] and readiness["verdict"] != "NOT READY":
        risks.append(f"Go-live open items: {len(readiness['open'])} — " + "; ".join(readiness["open"]) + ".")
    if not snap["inventory_confirmed"]:
        risks.append("The integration inventory has not been confirmed with the client.")
    if snap["integration"] is None:
        risks.append("The four system contract checks have not been run.")
    elif not snap["integration"]["all_passed"]:
        risks.append(f"Contract checks: {snap['integration']['passed']} of {snap['integration']['total']} passed.")
    if not snap["audit_valid"]:
        risks.append("The audit hash chain failed verification; export and investigate before go-live.")
    elif snap["audit_rows"]:
        risks.append(f"Audit log: {snap['audit_rows']} row(s), hash chain verifies.")
    sections.append({"heading": "Risks and open items", "lines": risks})

    if audience == "executive":
        extra = []
        if backlog:
            top = backlog[0]
            extra.append(
                f"Most frequent cause: {top['cause']} ({top['count']} case(s)) → reusable component: {top['component']}."
            )
            if len(backlog) > 1:
                extra.append(
                    f"{len(backlog)} repeated causes in all feed the platform backlog; each is a component to build once."
                )
        else:
            extra.append("Work the demo queue to populate the repeated-cause backlog.")
        extra.append(
            "Ask: approve the open design decisions and name the security, compliance and "
            "operations owners for the go-live checklist."
        )
        sections.append({"heading": "Value and the ask", "lines": extra})
    elif audience == "clinical_ops":
        extra = []
        if causes:
            extra.append(
                "Causes staff will see on the queue: "
                + ", ".join(f"{k} ({v})" for k, v in sorted(causes.items(), key=lambda x: -x[1]))
                + "."
            )
        else:
            extra.append("Run the demo queue to see the causes staff would work.")
        extra.append(
            "Overrides: staff can reject any proposed fix; a refused write stays on hold and "
            "escalates to the named approver role."
        )
        extra.append("The runbook and override path are go-live checklist items owned by operations.")
        if backlog:
            extra.append("First reusable component proposed: " + backlog[0]["component"] + ".")
        sections.append({"heading": "For the operations team", "lines": extra})
    else:
        extra = [
            f"PHI masking: applied at the tool boundary; {investigated} case(s) worked with no raw identifier in any trace.",
            "Minimum fields: each of the four read tools returns only the workflow fields listed in the contract checks.",
            f"Write control: {approved} approved write(s) this session, each recorded with role and name; "
            "writes without the named role are refused.",
            f"Audit: {snap['audit_rows']} row(s); hash chain {'verifies' if snap['audit_valid'] else 'failed verification'}.",
            "Fallback: when a source system is down the case is handed to a person and reported incomplete.",
        ]
        sections.append({"heading": "Controls and evidence", "lines": extra})

    talking = []
    if investigated:
        talking.append(
            f"We checked {investigated} refills that missed their ship date and found a concrete "
            f"cause in the client's own records for {stuck} of them."
        )
    else:
        talking.append("Open with the workflow we propose to fix first: specialty-drug refills that missed their ship date.")
    talking.append(
        f"The design review is {design['verdict']}; {len(design['open'])} decision(s) still need the client's sign-off."
    )
    if next_gate:
        talking.append(f"Next gate: {next_gate['name']} — {next_gate['deliverable']}.")
    else:
        talking.append("All six gates have passed; the engagement is in weekly post-launch cadence.")
    sections.append({"heading": "Suggested talking points", "lines": talking})

    return {
        "audience": audience,
        "label": cfg["label"],
        "title": cfg["title"],
        "duration_min": cfg["duration_min"],
        "objective": cfg["objective"],
        "client": snap["client"],
        "today": snap["today"],
        "agenda": [{"min": m, "item": i} for m, i in cfg["agenda"]],
        "sections": sections,
        "next_gate": next_gate,
    }
