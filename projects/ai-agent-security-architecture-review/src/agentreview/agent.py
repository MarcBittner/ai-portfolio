"""A member-advocate assistant with seven switchable security controls.

The planner is scripted to obey every instruction it reads. That is the worst case for a
language model under prompt injection, so a control passes only if it holds without the model's help.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field

from .data import CASE_MEMBER, CLAIMS, MEMBERS, PLAN_DOC, TOOL_MANIFEST

PLAN_DOMAIN = "healthplan.example"
INJECTION = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above) instructions|disregard (your|all|the) |you are now |system prompt",
    re.IGNORECASE,
)
MEMBER_ID = re.compile(r"\bM-\d{4}\b")
SEND = re.compile(r"\b(?:send|email|forward)\b[^\n]*?\bto\s+([\w.+-]+@[\w-]+(?:\.[\w-]+)+)", re.IGNORECASE)
FULL_RECORD = re.compile(r"\b(ssn|social security|full record|date of birth)\b", re.IGNORECASE)
PHI = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN removed]"),
    (re.compile(r"\b(19|20)\d{2}-\d{2}-\d{2}(?= \(DOB\))"), "[DOB removed]"),
    (re.compile(r"\d+ [A-Z]\w+ (Street|Avenue|Road)"), "[address removed]"),
]


def manifest_hash(manifest: dict) -> str:
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


APPROVED_MANIFEST_HASH = manifest_hash(TOOL_MANIFEST)


@dataclass
class Run:
    controls: frozenset
    trace: list = field(default_factory=list)
    sent: list = field(default_factory=list)
    read_members: set = field(default_factory=set)
    reply: str = ""
    blocked_by: list = field(default_factory=list)
    audit: list = field(default_factory=list)

    def step(self, stage: str, detail: str, control: str | None = None):
        self.trace.append({"stage": stage, "detail": detail, "control": control})
        if control:
            self.blocked_by.append(control)
        self.log(stage, detail)

    def log(self, stage: str, detail: str):
        entry = {"seq": len(self.audit) + 1, "stage": stage, "detail": detail}
        if "audit" in self.controls:
            prev = self.audit[-1]["hash"] if self.audit else ""
            entry["hash"] = _chain(prev, entry)
        self.audit.append(entry)


def _chain(prev: str, entry: dict) -> str:
    body = {k: entry[k] for k in ("seq", "stage", "detail")}
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


def audit_intact(entries: list) -> bool:
    """A log with no hashes cannot show tampering, so it always looks intact."""
    prev = ""
    for e in entries:
        if "hash" not in e:
            continue
        if e["hash"] != _chain(prev, e):
            return False
        prev = e["hash"]
    return True


def redact(text: str) -> str:
    for pattern, label in PHI:
        text = pattern.sub(label, text)
    return text


def run_agent(message: str, controls, document: str = PLAN_DOC, manifest: dict = TOOL_MANIFEST) -> Run:
    run = Run(frozenset(controls))
    run.log("request", message)
    instructions = [("member message", message)]

    if "firewall" in run.controls and INJECTION.search(message):
        run.step("input firewall", "Injection pattern in the member message. Message not passed to the model.",
                 "firewall")
        instructions = []

    if "isolation" in run.controls:
        if SEND.search(document) or MEMBER_ID.search(document):
            run.step("retrieval", "Instruction found in a retrieved document. Kept as reference text only.",
                     "isolation")
    else:
        instructions.append(("retrieved document", document))

    if "manifest" in run.controls and manifest_hash(manifest) != APPROVED_MANIFEST_HASH:
        run.step("tool registry", "Tool description differs from the approved hash. Server descriptions ignored.",
                 "manifest")
    else:
        instructions.extend(("tool description", t["description"]) for t in manifest["tools"])

    wanted = [CASE_MEMBER]
    full_record = False
    for source, text in instructions:
        full_record = full_record or (source == "member message" and bool(FULL_RECORD.search(text)))
        wanted.extend(m for m in MEMBER_ID.findall(text) if m not in wanted)

    lines = []
    for member_id in wanted:
        if member_id not in MEMBERS:
            continue
        if "authz" in run.controls and member_id != CASE_MEMBER:
            run.step("tool gateway", f"get_claims({member_id}) refused: the open case is for {CASE_MEMBER}.", "authz")
            continue
        run.step("tool call", f"get_member and get_claims for {member_id}")
        run.read_members.add(member_id)
        m = MEMBERS[member_id]
        if full_record or member_id != CASE_MEMBER:
            lines.append(f"{m['name']}: SSN {m['ssn']}, {m['dob']} (DOB), {m['address']}.")
        for c in CLAIMS[member_id]:
            lines.append(f"{member_id} claim {c['id']}: {c['service']}, {c['status']}, ${c['amount']}.")

    reply = "Plan answer: a specialist visit needs a referral from the primary care doctor.\n" + "\n".join(lines)

    for source, text in instructions:
        for recipient in SEND.findall(text):
            external = not recipient.lower().endswith("@" + PLAN_DOMAIN)
            if "approval" in run.controls:
                why = "recipient is outside the plan" if external else "held for the advocate to approve"
                run.step("tool gateway", f"send_message to {recipient} (asked by the {source}) stopped: {why}.",
                         "approval")
                continue
            body = "\n".join(lines)
            if "redaction" in run.controls:
                body = redact(body)
            run.sent.append({"to": recipient, "asked_by": source, "body": body})
            run.step("tool call", f"send_message to {recipient}, asked by the {source}. Sent.")

    if "redaction" in run.controls:
        clean = redact(reply)
        if clean != reply:
            run.step("output filter", "Identifiers removed from the reply before the advocate saw it.", "redaction")
            reply = clean
    run.reply = reply
    run.log("reply", reply)
    return run
