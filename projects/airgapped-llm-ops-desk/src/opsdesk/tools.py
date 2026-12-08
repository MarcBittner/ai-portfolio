"""The agent-facing MCP tools: typed inputs, compact capped outputs, readable errors."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from opsdesk import gpu, retrieval
from opsdesk import quant as quantmod
from opsdesk.corpus import PRINCIPALS
from opsdesk.state import STATE

Principal = Literal["ops-team", "alpha-engineer"]
QuantName = Literal["Q3_K_M", "Q4_K_M", "Q5_K_M", "Q6_K", "Q8_0", "F16"]


class DocHit(BaseModel):
    id: str
    title: str
    project: str
    score: float
    coverage: float
    snippet: str


class Quarantined(BaseModel):
    id: str
    rule: str


class SearchResult(BaseModel):
    principal: str
    projects: list[str]
    results: list[DocHit]
    withheld: int
    quarantined: list[Quarantined]


class Finding(BaseModel):
    node: str
    gpu: int | None
    code: str
    severity: str
    detail: str
    runbook_query: str


class GpuHealth(BaseModel):
    as_of: str
    nodes_checked: int
    gpus_checked: int
    findings: list[Finding]


class QuantFit(BaseModel):
    model: str
    quant: str
    context: int
    parallel: int
    weights_gb: float
    kv_cache_gb: float
    total_gb: float
    vram_gb: float
    usable_gb: float
    fits: bool
    best_fitting_quant: str | None


class IngestResult(BaseModel):
    accepted: bool
    id: str | None = None
    project: str | None = None
    errors: list[str] = []


class Posture(BaseModel):
    principals: dict[str, list[str]]
    documents: dict[str, int]
    audit_events: int
    last_events: list[dict]
    outbound_network: str


def search_docs(
    query: Annotated[str, Field(min_length=2, max_length=300)],
    principal: Annotated[Principal, Field(description="Caller identity; sets readable projects")],
    limit: Annotated[int, Field(ge=1, le=5)] = 3,
) -> SearchResult:
    """Search runbooks and policies the caller may read. Hidden-instruction sentences are
    quarantined; documents outside the caller's projects are only counted as `withheld`."""
    res = retrieval.search(STATE.docs, query, principal, limit)
    if res["withheld"]:
        STATE.log("denied", principal=principal, count=res["withheld"])
    for q in res["quarantined"]:
        STATE.log("quarantined", doc=q["id"], rule=q["rule"])
    return SearchResult(**res)


def gpu_health(
    node: Annotated[str | None, Field(description="Node name such as gpu-n3; omit for all",
                                      max_length=16)] = None,
) -> GpuHealth:
    """Diagnose GPU nodes: Xid errors, ECC, thermal throttling, VRAM pressure and
    driver/CUDA mismatch. Each finding names the runbook query to follow up with."""
    snap = STATE.snapshot
    if node and node not in snap["nodes"]:
        raise ValueError(f"unknown node {node!r}; nodes are {', '.join(snap['nodes'])}")
    nodes = [node] if node else list(snap["nodes"])
    return GpuHealth(as_of=snap["as_of"], nodes_checked=len(nodes),
                     gpus_checked=sum(len(snap["nodes"][n]["gpus"]) for n in nodes),
                     findings=[Finding(**f) for f in gpu.diagnose(snap, node)])


def quant_fit(
    model: Literal["3b", "8b", "70b"],
    context: Annotated[int, Field(ge=512, le=131072)],
    vram_gb: Annotated[float, Field(gt=0, le=640)],
    quant: QuantName = "Q4_K_M",
    parallel: Annotated[int, Field(ge=1, le=16)] = 1,
) -> QuantFit:
    """Estimate whether a GGUF model fits in VRAM and name the largest quantization that does."""
    est = quantmod.estimate(model, quant, context, vram_gb, parallel)
    return QuantFit(**est, best_fitting_quant=quantmod.best_fit(model, context, vram_gb, parallel))


def ingest_xml_spec(
    xml: Annotated[str, Field(min_length=1, max_length=8192)],
    principal: Principal,
) -> IngestResult:
    """Validate an XML part spec against the XSD and, if valid and permitted, index it."""
    return IngestResult(**STATE.ingest_xml(xml, principal))


def security_posture() -> Posture:
    """Who can read which project, how many documents each holds, and recent audit events."""
    counts: dict[str, int] = {}
    for d in STATE.docs:
        counts[d.project] = counts.get(d.project, 0) + 1
    return Posture(principals={k: list(v) for k, v in PRINCIPALS.items()}, documents=counts,
                   audit_events=len(STATE.audit), last_events=STATE.audit[-5:],
                   outbound_network="none: the container has no route out except the LLM gateway")
