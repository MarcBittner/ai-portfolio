"""Design-review helper: a feature description becomes traits, traits become threats, and every required control is checked against the account state (or marked as needing evidence)."""

from __future__ import annotations

import re

from .aws import State
from .rules import evaluate

TRAITS = {
    "llm": r"\b(llm|model|agent|copilot|ai)\b",
    "tools": r"\b(tool|function[- ]call|query|lookup|action)s?\b",
    "caller-speech": r"\b(caller|speech|transcripts?|utterances?|voice|spoken|calls?)\b",
    "multi-tenant": r"\b(multiple|every|all|each|cross)\b.{0,20}\btenants?\b|\bmulti[- ]tenant\b",
    "export": r"\b(export|egress|download|share|send|email|archive)\b",
    "third-party": r"\b(partner|vendor|third[- ]party|external|model provider)\b",
    "realtime": r"\b(webrtc|sfu|turn|rooms?|real[- ]time|media)\b",
    "card-data": r"\b(card|payment|pci|pan)\b",
}


def _ctl_scope(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] == "iam-cross-tenant"]
    return not bad, "agent role carries a tenant tag condition" if not bad else f"{bad[0]['resource']} reaches {', '.join(bad[0]['evidence']['tenants_reachable'])} without a condition"


def _ctl_guard(s: State) -> tuple[bool, str]:
    g = s["kubernetes_deployment.agent_worker"]["guardrail"]
    return g == "block", f"guardrail is '{g}'"


def _ctl_logs(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] == "agent-transcript-logs"]
    return not bad, "transcripts redacted, encrypted, 30 days" if not bad else "; ".join(bad[0]["evidence"]["problems"])


def _ctl_tools(s: State) -> tuple[bool, str]:
    tools = s["kubernetes_deployment.agent_worker"]["tools"]
    writes = [t for t in tools if t.split("_")[0] in ("update", "delete", "send", "export", "transfer")]
    return not writes, f"{len(tools)} tools, all read-only" if not writes else f"write tools present: {', '.join(writes)}"


def _ctl_storage(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] in ("s3-recording-encryption", "s3-public-exposure", "db-session-data")]
    return not bad, "recording and session stores encrypted and private" if not bad else f"{len(bad)} storage findings"


def _ctl_zero(s: State) -> tuple[bool, str]:
    z = s["kubernetes_deployment.agent_worker"]["provider_zero_retention"]
    return z, "model provider set to zero retention" if z else "provider may retain prompts"


def _ctl_secret(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] == "provider-secret"]
    return not bad, "provider key rotated, in the secret store, customer key" if not bad else "; ".join(bad[0]["evidence"]["problems"])


def _ctl_edge(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] in ("sg-open-ingress", "k8s-hardening")]
    return not bad, "only signaling, TURN and media ports face the internet; cluster API limited" if not bad else f"{len(bad)} network or cluster findings"


def _manual(text: str):
    return lambda s: (None, text)


LIBRARY = (
    {"id": "T1", "trait": "caller-speech", "needs": ("llm",), "stride": "Tampering", "threat": "Prompt injection: a caller speaks an instruction that the agent reads in its transcript",
     "controls": [("C-guard", "Injection guardrail blocks flagged speech before the model", _ctl_guard), ("C-tools", "Agent tools are read-only", _ctl_tools)]},
    {"id": "T2", "trait": "multi-tenant", "needs": ("llm", "tools"), "stride": "Information disclosure", "threat": "A hijacked or confused agent reads another tenant's recordings",
     "controls": [("C-scope", "Credentials scoped to the asking tenant by session tag", _ctl_scope), ("C-store", "Recording and session stores are encrypted and not public", _ctl_storage)]},
    {"id": "T3", "trait": "llm", "needs": (), "stride": "Information disclosure", "threat": "Spoken names and card numbers persist in transcript logs and leak later",
     "controls": [("C-logs", "Transcript logs redacted, customer key, short retention", _ctl_logs), ("C-zero", "Model provider keeps nothing and does not train on prompts", _ctl_zero)]},
    {"id": "T4", "trait": "export", "needs": (), "stride": "Information disclosure", "threat": "An export or egress job sends recordings to a place the tenant did not approve",
     "controls": [("C-store", "Recording and session stores are encrypted and not public", _ctl_storage), ("C-approval", "Each export destination is approved by the tenant", _manual("process control: attach the tenant's approval record"))]},
    {"id": "T5", "trait": "third-party", "needs": (), "stride": "Spoofing", "threat": "The shared model-provider key leaks and is used to run up cost or read prompts",
     "controls": [("C-secret", "Provider key rotated on a schedule and held in the secret store", _ctl_secret), ("C-dpa", "Data-processing agreement names the provider and the data", _manual("process control: attach the signed agreement"))]},
    {"id": "T6", "trait": "realtime", "needs": (), "stride": "Denial of service", "threat": "Open media and TURN ports are abused to relay traffic or reach internal services",
     "controls": [("C-edge", "Only signaling, TURN and media ports face the internet", _ctl_edge), ("C-join", "Join tokens are scoped to one room and expire", _manual("process control: show the token-grant audit from the access service"))]},
    {"id": "T7", "trait": "card-data", "needs": ("caller-speech",), "stride": "Information disclosure", "threat": "Callers read out card numbers that land in recordings and transcripts, pulling the platform into PCI scope",
     "controls": [("C-logs", "Transcript logs redacted, customer key, short retention", _ctl_logs), ("C-scope-qsa", "Assessor has scoped the recording path", _manual("process control: attach the assessor's scoping memo"))]},
)

SAMPLES = {
    "agent-platform": "Customer-deployed voice agents: an LLM agent joins a WebRTC room for each call across multiple tenants, uses tools to look up orders, reads caller speech transcripts and stores recordings. It calls a third-party model provider with a shared key.",
    "recording-export": "Recording export: every night a job archives each tenant's call recordings and sends a download link by email to the tenant's compliance team.",
    "payments-line": "Payments line: callers read out their card number to a voice agent, the transcript is stored for review and a model provider summarises each call.",
}


def traits_of(text: str) -> list[str]:
    return [t for t, rx in TRAITS.items() if re.search(rx, text, re.I)]


def review(text: str, state: State) -> dict:
    traits = traits_of(text)
    threats = []
    for t in LIBRARY:
        if t["trait"] not in traits or any(n not in traits for n in t["needs"]):
            continue
        ctrls = []
        for cid, label, fn in t["controls"]:
            ok, ev = fn(state)
            ctrls.append({"id": cid, "control": label, "status": "needs-evidence" if ok is None else "met" if ok else "gap", "evidence": ev})
        gaps = sum(c["status"] == "gap" for c in ctrls)
        threats.append({"id": t["id"], "stride": t["stride"], "threat": t["threat"], "controls": ctrls, "gaps": gaps})
    return {"traits": traits, "threats": threats, "gaps": sum(t["gaps"] for t in threats), "needs_evidence": sum(c["status"] == "needs-evidence" for t in threats for c in t["controls"])}
