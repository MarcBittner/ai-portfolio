"""Deterministic question -> tool-call plan. Code decides what is called; the model never does."""

import re
from dataclasses import dataclass, field

_NODE = re.compile(r"\bgpu-n\d\b", re.I)
_MODEL = re.compile(r"\b(3|8|70)\s?b\b", re.I)
_VRAM = re.compile(r"(\d{1,3})\s?gb\b", re.I)
_CTX = re.compile(r"\b(\d{1,3})\s?k\b|\b(\d{4,6})\s?(?:tokens|ctx|context)", re.I)
_QUANT = re.compile(r"\b(q3_k_m|q4_k_m|q5_k_m|q6_k|q8_0|f16)\b", re.I)
_PAR = re.compile(r"(\d{1,2})\s?(?:parallel|slots|concurrent)", re.I)
_GPU_WORDS = ("gpu", "cuda", "xid", "ecc", "thermal", "throttl", "node", "fleet", "nvidia")
_SEC_WORDS = ("who can", "which projects", "audit", "posture", "egress", "outbound")


@dataclass
class Step:
    tool: str
    args: dict


@dataclass
class Plan:
    steps: list[Step] = field(default_factory=list)
    abstain: str | None = None


def _ctx(question: str) -> int:
    m = _CTX.search(question)
    if not m:
        return 4096
    return int(m.group(1)) * 1024 if m.group(1) else int(m.group(2))


def plan(question: str, principal: str) -> Plan:
    low = " " + question.lower()
    words = re.findall(r"[a-z0-9_-]+", low)
    node, model = _NODE.search(question), _MODEL.search(question)
    if model and any(k in low for k in ("fit", "quant", "gguf", "vram", "gb", "context")):
        vram = _VRAM.search(question)
        if not vram:
            return Plan(abstain="Tell me the GPU memory, for example 24 GB, and I will size it.")
        quant = _QUANT.search(question)
        par = _PAR.search(question)
        args = {"model": model.group(1) + "b", "context": _ctx(question),
                "vram_gb": float(vram.group(1)),
                "quant": quant.group(1).upper() if quant else "Q4_K_M"}
        if par:
            args["parallel"] = int(par.group(1))
        return Plan([Step("quant_fit", args)])
    if node or any(w.startswith(k) for w in words for k in _GPU_WORDS):
        return Plan([Step("gpu_health", {"node": node.group(0).lower()} if node else {})])
    if any(k in low for k in _SEC_WORDS):
        return Plan([Step("security_posture", {})])
    return Plan([Step("search_docs", {"query": question, "principal": principal, "limit": 3})])


def follow_up(step: Step, result: dict, principal: str, done: int) -> Step | None:
    """After a GPU diagnosis, fetch the runbook for the most severe finding."""
    if step.tool != "gpu_health" or done > 1 or not result.get("findings"):
        return None
    top = result["findings"][0]
    return Step("search_docs", {"query": top["runbook_query"], "principal": principal, "limit": 2})
