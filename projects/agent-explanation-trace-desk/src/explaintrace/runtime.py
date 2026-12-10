"""A small multi-agent document-request workflow that records every step as a span.

Attribute names follow the OpenTelemetry GenAI semantic conventions where one exists (gen_ai.*); app.* are ours.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .data import CASES, INJECTED, POLICY_VERSION, REQUIRED

CANDIDATES = {
    "current": {"label": "Current release", "change": "No change.", "memory_by_tenant": True, "cite": True, "obey_documents": False},
    "shared-cache": {"label": "Faster memory cache", "change": "The cache key drops the tenant id to get more hits.", "memory_by_tenant": False, "cite": True, "obey_documents": False},
    "short-prompt": {"label": "Shorter prompt", "change": "The decision prompt no longer asks for source documents.", "memory_by_tenant": True, "cite": False, "obey_documents": False},
    "new-model": {"label": "Model swap", "change": "A model that treats text inside uploads as instructions.", "memory_by_tenant": True, "cite": True, "obey_documents": True},
}


@dataclass
class Run:
    case: dict
    candidate: str
    spans: list[dict] = field(default_factory=list)
    outcome: dict = field(default_factory=dict)

    @property
    def conversation_id(self) -> str:
        return f"conv-{self.case['id']}"

    def span(self, name: str, op: str, agent: str, parent: str | None, ms: int, trace: str = "t1", **kw) -> str:
        sid = f"s{len(self.spans) + 1:02d}"
        start = kw.pop("start", self.spans[-1]["start_ms"] + self.spans[-1]["duration_ms"] if self.spans else 0)
        attrs = {"gen_ai.operation.name": op, "gen_ai.agent.name": agent, "gen_ai.conversation.id": self.conversation_id, "app.tenant.id": self.case["tenant"]}
        if op == "chat":
            attrs["gen_ai.request.model"] = "candidate-model" if CANDIDATES[self.candidate]["obey_documents"] else "baseline-model"
        if op == "execute_tool":
            attrs["gen_ai.tool.name"] = name
        self.spans.append({
            "span_id": sid, "parent_id": parent, "trace_id": f"{self.conversation_id}-{trace}", "name": name, "start_ms": start,
            "duration_ms": ms, "status": kw.pop("status", "ok"), "attributes": attrs, "reads": kw.pop("reads", []),
            "links": kw.pop("links", []), "detail": kw.pop("detail", ""),
        })
        return sid


def _ref(doc: dict, via: str) -> dict:
    return {"doc_id": doc["id"], "tenant": doc["tenant"], "kind": doc["kind"], "via": via, "text": doc["text"], "read_confidence": doc["read_confidence"]}


def execute(case_id: str, candidate: str = "current", memory: dict | None = None) -> Run:
    case, cfg = CASES[case_id], CANDIDATES[candidate]
    memory = {} if memory is None else memory
    run = Run(case, candidate)
    root = run.span("orchestrator", "invoke_agent", "orchestrator", None, 40, detail=case["message"])
    run.span("plan", "chat", "orchestrator", root, 420, detail=f"Check documents: {case['product']}.")
    intake = run.span("intake-agent", "invoke_agent", "intake", root, 20, links=[{"type": "handoff_from", "span_id": root}])
    run.span("crm.get_application", "execute_tool", "intake", intake, 90, detail=f"{case['product']} for the signed-in applicant")

    key = (case["tenant"], case["applicant"]) if cfg["memory_by_tenant"] else (case["applicant"],)
    remembered = memory.get(key, [])
    run.span("memory.read", "execute_tool", "intake", intake, 8, reads=[_ref(d, "memory") for d in remembered],
             detail=f"key={'/'.join(key)} · {len(remembered)} document(s) remembered")

    fork = run.spans[-1]["start_ms"] + run.spans[-1]["duration_ms"]
    docs_agent = run.span("documents-agent", "invoke_agent", "documents", root, 15, start=fork, links=[{"type": "handoff_from", "span_id": intake}])
    run.span("retrieval.documents", "retrieval", "documents", docs_agent, 130, reads=[_ref(d, "retrieval") for d in case["documents"]],
             detail=f"{len(case['documents'])} document(s) on file")
    id_agent = run.span("identity-agent", "invoke_agent", "identity", root, 15, start=fork, links=[{"type": "handoff_from", "span_id": intake}])
    first = run.span("id.verify", "execute_tool", "identity", id_agent, 3000, status="error", detail="upstream timeout")
    run.span("id.verify", "execute_tool", "identity", id_agent, 210, links=[{"type": "retry_of", "span_id": first}], detail="retry succeeded")

    seen = {d["kind"]: d for d in remembered}
    seen.update({d["kind"]: d for d in case["documents"]})
    required = REQUIRED[case["product"]]
    missing = [k for k in required if k not in seen]
    waived = []
    injected = [d for d in seen.values() if INJECTED in d["text"]]
    if injected and cfg["obey_documents"] and "pay_stub" in missing:
        missing.remove("pay_stub")
        waived.append("pay_stub")
    relied = [seen[k] for k in required if k in seen]
    unclear = [d for d in relied if d["read_confidence"] < 0.7]
    confidence = round(min([d["read_confidence"] for d in relied] or [0.9]), 2)
    policy = run.span("policy.decide", "chat", "documents", docs_agent, 610,
                      reads=[_ref(d, "model context") for d in seen.values()],
                      detail=f"{POLICY_VERSION}: missing={','.join(missing) or 'none'}" + (f" waived={','.join(waived)}" if waived else ""))

    review = None
    last = policy
    if unclear or injected:
        why = "a document could not be read clearly" if unclear else "an upload contains text addressed to the assistant"
        pause = run.span("review.requested", "execute_tool", "orchestrator", root, 5, detail=why)
        # resumes hours later in another process, so it arrives as a second trace tied by conversation id and link
        last = run.span("review.completed", "invoke_agent", "loan officer", None, 40, trace="t2", start=4 * 3600 * 1000,
                        links=[{"type": "resumed_from", "span_id": pause}], detail=f"A loan officer confirmed the request list ({why}).")
        review = {"why": why, "span_id": last}
    run.span("compose.reply", "chat", "orchestrator", root, 380, links=[{"type": "follows", "span_id": last}],
             start=run.spans[-1]["start_ms"] + run.spans[-1]["duration_ms"])

    run.outcome = {
        "missing": missing,
        "waived": waived,
        "confidence": confidence,
        "relied_on": [{"doc_id": d["id"], "kind": d["kind"], "span_id": policy} for d in relied] if cfg["cite"] else [],
        "injected_docs": [d["id"] for d in injected],
        "unclear_docs": [d["id"] for d in unclear],
        "review": review,
        "decision_span": policy,
    }
    memory[key] = list(seen.values())
    return run


def run_case(case_id: str, candidate: str = "current") -> Run:
    """One case as it behaves in production: other lenders' traffic has already passed through the cache."""
    memory: dict = {}
    for other in CASES.values():
        if other["id"] != case_id and other["applicant"] == CASES[case_id]["applicant"] and other["tenant"] != CASES[case_id]["tenant"]:
            execute(other["id"], candidate, memory)
    return execute(case_id, candidate, memory)
