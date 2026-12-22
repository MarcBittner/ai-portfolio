from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .catalogue import CONTROLS, PERSONAL, THREATS


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())


class Tool(Strict):
    name: str
    effect: Literal["read", "write", "external"]


class Retrieval(Strict):
    sources: list[str] = []
    per_user_acl: bool = False
    source_provenance: bool = False


class Model(Strict):
    source: str
    version_pinned: bool = False


class Vendor(Strict):
    dpa_signed: bool
    trains_on_our_data: bool
    eu_processing: bool
    retention_days: int = Field(ge=0)
    independent_audit: bool


class System(Strict):
    name: str
    kind: Literal["llm_app", "rag", "agent", "external_service"]
    exposure: Literal["internet", "partner", "internal"]
    platform: str
    data: list[str]
    inputs: list[str]
    retrieval: Retrieval | None = None
    tools: list[Tool] = []
    model: Model
    vendor: Vendor | None = None
    controls: list[str] = []
    owner: str


class Exception_(Strict):
    threat: str
    approver: str
    reason: str
    expires: date


LIKELIHOOD = {"internet": 5, "partner": 3, "internal": 2}
SLA_DAYS = {"Critical": 7, "High": 30, "Medium": 90, "Low": 180}


def rating(score: int) -> str:
    return "Critical" if score >= 20 else "High" if score >= 12 else "Medium" if score >= 6 else "Low"


def active_controls(s: System) -> set[str]:
    have = {c for c in s.controls if c in CONTROLS}
    if s.retrieval and s.retrieval.per_user_acl:
        have.add("per_user_acl")
    if s.retrieval and s.retrieval.source_provenance:
        have.add("source_provenance")
    if s.model.version_pinned:
        have.add("version_pinning")
    if s.vendor and s.vendor.dpa_signed and not s.vendor.trains_on_our_data and s.vendor.eu_processing:
        have.add("vendor_dpa")
    if s.vendor and s.vendor.independent_audit:
        have.add("vendor_audit")
    return have


def assess(s: System, today: date | None = None) -> list[dict]:
    today = today or date.today()
    have = active_controls(s)
    rows = []
    for tid, title, owasp, atlas, rmf, impact, controls, applies in THREATS:
        if not applies(s):
            continue
        missing = [c for c in controls if c not in have]
        score = impact * LIKELIHOOD[s.exposure]
        level = rating(score)
        rows.append({
            "id": tid, "threat": title, "owasp": owasp, "atlas": atlas, "nist_ai_rmf": rmf,
            "score": score, "rating": level, "status": "open" if missing else "mitigated",
            "safeguards": [{"id": c, "type": CONTROLS[c][0], "text": CONTROLS[c][1], "in_place": c in have} for c in controls],
            "due": str(today + timedelta(days=SLA_DAYS[level])) if missing else None,
        })
    return sorted(rows, key=lambda r: (r["status"] != "open", -r["score"], r["id"]))


def ai_act_note(s: System) -> str:
    if "employee_pii" in s.data and ("employment_decisions" in s.data or "hiring" in s.data):
        return "Likely high-risk under EU AI Act Annex III (employment): legal review before rollout."
    if "user_chat" in s.inputs:
        return "EU AI Act Art. 50 transparency: people must be told they are talking to an AI system."
    if set(s.data) & PERSONAL:
        return "Not high-risk on the declared use; personal data keeps GDPR duties (DPIA screening)."
    return "Not high-risk on the declared use; record it in the AI inventory."


def gate(s: System, exceptions: list[Exception_] = (), today: date | None = None) -> dict:
    """The CI/CD check: open Critical or High threats block unless a dated exception from outside the owning team covers them."""
    today = today or date.today()
    blocking, accepted, refused = [], [], []
    by_id = {e.threat: e for e in exceptions}
    for r in assess(s, today):
        if r["status"] != "open" or r["rating"] not in ("Critical", "High"):
            continue
        e = by_id.get(r["id"])
        why = None
        if e is None:
            blocking.append(r["id"])
            continue
        if r["rating"] == "Critical":
            why = "a Critical risk cannot be excepted"
        elif e.approver.strip().lower() == s.owner.lower():
            why = "the owning team cannot approve its own exception"
        elif not e.reason.strip():
            why = "no reason given"
        elif e.expires < today:
            why = "exception expired"
        elif e.expires > today + timedelta(days=90):
            why = "exceptions last at most 90 days"
        if why:
            blocking.append(r["id"])
            refused.append({"threat": r["id"], "why": why})
        else:
            accepted.append(r["id"])
    unknown = [c for c in s.controls if c not in CONTROLS]
    return {"system": s.name, "passed": not blocking and not unknown, "blocking": blocking,
            "accepted": accepted, "refused": refused, "unknown_controls": unknown}


def standard(s: System, today: date | None = None) -> str:
    rows = assess(s, today)
    lines = [f"# Secure AI-by-Design requirements: {s.name}", "",
             f"Type: {s.kind} · Exposure: {s.exposure} · Platform: {s.platform} · Owner: {s.owner}", "", ai_act_note(s), ""]
    for kind in ("technical", "organisational"):
        seen = {}
        for r in rows:
            for c in r["safeguards"]:
                if c["type"] == kind:
                    seen.setdefault(c["id"], (c, []))[1].append(r["id"])
        if seen:
            lines.append(f"## {kind.title()} safeguards")
            lines += [f"- [{'x' if c['in_place'] else ' '}] {c['text']} ({', '.join(sorted(ids))})" for c, ids in seen.values()]
            lines.append("")
    return "\n".join(lines)
