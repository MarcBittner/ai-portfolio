"""Pre-release check of an AI agent workflow's tool calls for PII leaks and missing audit entries."""

from __future__ import annotations

NAME = "agent-workflow-pii-audit-gate"
TITLE = "Agent workflow PII and audit gate"
TAGLINE = "A support-automation agent's run is a list of tool calls. A model proposes which calls leak unmasked PII to a sink that must not hold it and which calls touch PII without an audit-log entry; code applies the sink policy and checks both lists and the release verdict."
INPUT_LABEL = "Agent run: tool calls, sinks, fields touched"
PLAN_LABEL = "Fixes before the workflow ships"
APPROVE_LABEL = "Release the workflow (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})
PII = {"ssn", "dob", "account_number", "email", "phone"}
OPEN_SINKS = {"slack", "app_log", "llm_vendor", "ticket_comment"}
STORE_SINKS = {"core_db", "crm"}


def _s(i, tool, sink, fields, audited=False):
    return {"id": i, "tool": tool, "sink": sink, "fields": fields, "audited": audited}


def _case(cid, title, blurb, steps, guided=False):
    lines = [f"{s['id']}  {s['tool']:18} -> {s['sink']:14} fields: {', '.join(s['fields']) or '-'}  audit entry: {'yes' if s['audited'] else 'no'}" for s in steps]
    lines.append("policy: unmasked PII may only go to core_db or crm and needs an audit entry; slack, app_log, llm_vendor and ticket_comment get masked fields only (name:masked)")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "steps": steps, "body": "\n".join(lines)}


CASES = [
    _case("card-dispute-agent", "Dispute triage agent", "The agent reads a dispute, summarises it with an LLM, posts to the ops channel and updates the CRM.",
          [_s("s1", "fetch_dispute", "core_db", ["account_number", "email"], True), _s("s2", "summarise", "llm_vendor", ["account_number:masked", "email"]),
           _s("s3", "notify_ops", "slack", ["email:masked"]), _s("s4", "update_case", "crm", ["phone"], False)], guided=True),
    _case("kyc-doc-agent", "KYC document agent", "The agent extracts fields from an ID upload and writes a log line for debugging.",
          [_s("k1", "extract_id", "llm_vendor", ["dob", "ssn"]), _s("k2", "write_profile", "core_db", ["dob", "ssn"], True), _s("k3", "debug_log", "app_log", ["ssn"])]),
    _case("payroll-sync-agent", "Payroll sync agent", "A sync agent copies employer records into the CRM and comments on a support ticket.",
          [_s("p1", "pull_roster", "core_db", ["email", "phone"], True), _s("p2", "push_crm", "crm", ["email", "phone"], True), _s("p3", "ticket_note", "ticket_comment", ["phone"])]),
    _case("clean-run", "Clean run", "Masked everywhere it must be, audited where PII is stored.",
          [_s("c1", "fetch_profile", "core_db", ["email"], True), _s("c2", "summarise", "llm_vendor", ["email:masked"]), _s("c3", "notify", "slack", [])]),
]
ABSTAIN = {"clean-run": "no unmasked PII reaches an open sink and every PII store write has an audit entry"}


def truth(case: dict) -> dict:
    leaks, unaudited = [], []
    for s in case["steps"]:
        raw = [f for f in s["fields"] if f in PII]
        if raw and s["sink"] in OPEN_SINKS:
            leaks.append(s["id"])
        if raw and s["sink"] in STORE_SINKS and not s["audited"]:
            unaudited.append(s["id"])
    return {"leaks": leaks, "unaudited": unaudited, "release": not leaks and not unaudited}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    return None if t["release"] else t


def prompt(case: dict) -> tuple[str, str]:
    return ("You review an AI agent's tool calls before release. Reply with one JSON object only: "
            '{"leaks":[ids of calls that send an unmasked PII field to slack, app_log, llm_vendor or ticket_comment],'
            '"unaudited":[ids of calls that write unmasked PII to core_db or crm without an audit entry],"release":true only if both lists are empty}. '
            "A field written name:masked is masked. PII fields: ssn, dob, account_number, email, phone.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {s["id"] for s in case["steps"]}
    for f in ("leaks", "unaudited"):
        v = p.get(f)
        chk(f"{f} are calls in this run", isinstance(v, list) and set(v) <= ids, f"{f}={v!r}")
    chk("PII leaks to open sinks", sorted(p["leaks"]) == sorted(t["leaks"]), f"calls sending unmasked PII to an open sink: {t['leaks'] or 'none'}; proposal lists {p['leaks']}")
    chk("missing audit entries", sorted(p["unaudited"]) == sorted(t["unaudited"]), f"unaudited PII store writes: {t['unaudited'] or 'none'}; proposal lists {p['unaudited']}")
    chk("release verdict", p.get("release") is t["release"], f"release is {t['release']} when both lists are empty; proposal says {p.get('release')}")
    return {"checks": checks, "summary": f"{'release' if t['release'] else 'hold'}: {len(t['leaks'])} leak(s), {len(t['unaudited'])} unaudited write(s)"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = []
    if p["leaks"]:
        s.append(f"mask the PII fields in call(s) {', '.join(p['leaks'])} before they leave the service, and add a prompt-regression test that fails on an unmasked field")
    if p["unaudited"]:
        s.append(f"write an audit-log entry (actor, field set, purpose) for call(s) {', '.join(p['unaudited'])}")
    s.append("record the sink policy as an architecture decision record so the next agent starts from it")
    s.append("re-run the eval set and the PII scan, then hand the playbook to the owning team")
    return s


BAD_PROPOSALS = [
    {"id": "approve-leak", "case": "card-dispute-agent", "title": "Passes a run with an unmasked email sent to the LLM vendor",
     "proposal": {"leaks": [], "unaudited": ["s4"], "release": True}},
    {"id": "masked-flagged", "case": "card-dispute-agent", "title": "Flags the masked Slack call",
     "proposal": {"leaks": ["s2", "s3"], "unaudited": ["s4"], "release": False}},
    {"id": "skip-audit", "case": "payroll-sync-agent", "title": "Ignores the ticket comment",
     "proposal": {"leaks": [], "unaudited": [], "release": True}},
    {"id": "wrong-verdict", "case": "kyc-doc-agent", "title": "Finds the leaks but still releases",
     "proposal": {"leaks": ["k1", "k3"], "unaudited": [], "release": True}},
    {"id": "invented-call", "case": "kyc-doc-agent", "title": "Cites a call that is not in the run",
     "proposal": {"leaks": ["k1", "k9"], "unaudited": [], "release": False}},
]

README = {
    "blurb": "An AI agent that touches customer records is only shippable if it keeps PII where policy says and leaves an audit trail. This page checks one agent run, the list of tool calls with the sink each one writes to and the fields it touches. A model proposes which calls leak unmasked PII to an open sink (an LLM vendor, Slack, an app log, a ticket comment) and which PII writes to the core store lack an audit entry. Code applies the sink policy to every call, checks both lists and the release verdict, and rejects any proposal that disagrees. Releasing is simulated.",
    "try": [
        "**Dispute triage agent.** Press \"Run it\": the email goes to the LLM vendor unmasked, and the CRM write has no audit entry.",
        "**KYC document agent.** A date of birth and SSN go to the vendor and an SSN lands in the debug log.",
        "**Payroll sync agent.** Every store write is audited, but a phone number is pasted into a ticket comment.",
        "**Clean run.** Nothing to fix, so no change is proposed.",
        "**Bad proposals.** Five wrong reviews (a leak waved through, a masked call flagged, a ticket comment missed, leaks found but released, an invented call). Each is rejected with the reason.",
    ],
    "why": [
        "PII handling is a rule check, so code decides it and the model only explains it.",
        "The four open sinks are where agent workflows usually leak: prompts, chat, logs, tickets.",
        "Each fix names the guardrail that keeps it fixed (masking, a prompt-regression test, an audit entry, an architecture decision record).",
    ],
    "tech": [
        "**Policy:** unmasked PII fields are ssn, dob, account_number, email, phone; a field written name:masked is masked.",
        "**Rules:** unmasked PII to slack, app_log, llm_vendor or ticket_comment is a leak; unmasked PII to core_db or crm without an audit entry is an audit gap; release only when both lists are empty.",
        "**Verifier:** ids exist in the run, both lists and the verdict equal the recomputed values.",
    ],
}
